#!/usr/bin/env python3
"""
sfx.py - generate sound effects from recipes or presets, and lay them onto video.

  python sfx.py list
  python sfx.py preset whoosh -o whoosh.wav [--seed 3] [--length 1.5] [--variations 4]
  python sfx.py preset explosion --dump > explosion.json     # recipe to tweak
  python sfx.py render recipe.json -o out.wav                # custom recipe
  python sfx.py sequence cues.json -o track.wav              # many sfx on one timeline
  python sfx.py add-to-video in.mp4 cues.json -o out.mp4     # mix sfx under a video

Output: 48 kHz, 24-bit WAV by default (--sample-rate / --bits to change); .mp3/.ogg/.m4a use ffmpeg.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile

import numpy as np
from scipy.io import wavfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sfx_engine as engine  # noqa: E402
import sfx_presets as presets  # noqa: E402


def find_ffmpeg():
    """ffmpeg on PATH, else the copy bundled with the imageio-ffmpeg pip package."""
    ff = shutil.which("ffmpeg")
    if ff:
        return ff
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def probe(path):
    """(duration_seconds, has_audio) using only ffmpeg."""
    import re
    err = subprocess.run([find_ffmpeg(), "-hide_banner", "-i", path], capture_output=True,
                         text=True, errors="replace").stderr
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", err)
    dur = int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]) if m else 0.0
    return dur, bool(re.search(r"Stream #.*Audio:", err))


# --------------------------------------------------------------------------
def _write_wav(path, bus, sr, bits=24):
    """Write float stereo (2, n) as PCM WAV/FLAC; 24-bit via soundfile, 16-bit scipy fallback."""
    x = np.clip(bus.T, -1, 1)
    try:
        import soundfile as sf
        sf.write(path, x, sr, subtype={16: "PCM_16", 24: "PCM_24", 32: "FLOAT"}[bits])
    except ImportError:
        if bits != 16:
            print("soundfile not installed - writing 16-bit (pip install soundfile for 24-bit)", file=sys.stderr)
        wavfile.write(path, sr, (x * 32767).astype(np.int16))


def write_audio(path: str, bus: np.ndarray, sr: int, bits: int = 24):
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    ext = os.path.splitext(path)[1].lower()
    if ext in ("", ".wav", ".flac"):
        _write_wav(path if ext else path + ".wav", bus, sr, bits)
        return
    ff = find_ffmpeg()
    if not ff:
        alt = os.path.splitext(path)[0] + ".wav"
        _write_wav(alt, bus, sr, bits)
        print(f"ffmpeg not found - wrote {alt} instead", file=sys.stderr)
        return
    with tempfile.TemporaryDirectory() as td:
        tmp = os.path.join(td, "t.wav")
        _write_wav(tmp, bus, sr, 24)
        codec = {".mp3": ["-c:a", "libmp3lame", "-b:a", "320k"],
                 ".ogg": ["-c:a", "libvorbis", "-q:a", "8"],
                 ".m4a": ["-c:a", "aac", "-b:a", "256k"]}.get(ext, [])
        subprocess.run([ff, "-y", "-loglevel", "error", "-i", tmp, *codec, path], check=True)


def read_audio(path: str, sr: int = engine.DEFAULT_SR) -> np.ndarray:
    """Read any audio file to stereo float (uses ffmpeg for non-wav)."""
    if path.lower().endswith((".wav", ".flac")):
        try:
            import soundfile as sf
            data, file_sr = sf.read(path, dtype="float64", always_2d=True)
            x = data
        except ImportError:
            file_sr, data = wavfile.read(path)
            x = data.astype(np.float64)
            if data.dtype == np.int16:
                x /= 32768
            elif data.dtype == np.int32:
                x /= 2 ** 31
            if x.ndim == 1:
                x = x[:, None]
        if x.shape[1] == 1:
            x = np.repeat(x, 2, axis=1)
        x = x[:, :2].T
        if file_sr != sr:
            from scipy.signal import resample_poly
            g = np.gcd(file_sr, sr)
            x = resample_poly(x, sr // g, file_sr // g, axis=1)
        return x
    ff = find_ffmpeg()
    if not ff:
        raise SystemExit(f"need ffmpeg to read {path}")
    raw = subprocess.run([ff, "-loglevel", "error", "-i", path, "-f", "s16le", "-ac", "2",
                          "-ar", str(sr), "-"], capture_output=True, check=True).stdout
    x = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768
    return x.reshape(-1, 2).T


def describe(path, bus, sr):
    peak = 20 * np.log10(np.max(np.abs(bus)) + 1e-12)
    rms = 20 * np.log10(np.sqrt(np.mean(bus ** 2)) + 1e-12)
    print(f"wrote {path}  ({bus.shape[1] / sr:.2f}s, peak {peak:.1f} dBFS, rms {rms:.1f} dBFS)")


def _numbered(path, i, total):
    if total == 1:
        return path
    base, ext = os.path.splitext(path)
    return f"{base}_{i + 1:02d}{ext or '.wav'}"


# --------------------------------------------------------------------------
def cmd_list(_):
    for name in presets.PRESETS:
        print(f"  {name:<16} {presets.DESCRIPTIONS.get(name, '')}")


def cmd_preset(a):
    seed0 = a.seed if a.seed is not None else int.from_bytes(os.urandom(2), "little")
    if a.dump:
        print(json.dumps(presets.build(a.name, seed0, a.length), indent=2,
                         default=lambda o: o.item() if hasattr(o, "item") else str(o)))
        return
    out = a.output or f"{a.name}.wav"
    for i in range(a.variations):
        recipe = presets.build(a.name, seed0 + i, a.length)
        recipe["sample_rate"] = a.sample_rate
        bus, sr = engine.render(recipe)
        path = _numbered(out, i, a.variations)
        write_audio(path, bus, sr, a.bits)
        describe(path, bus, sr)


def cmd_render(a):
    with open(a.recipe) as f:
        recipe = json.load(f)
    if a.seed is not None:
        recipe["seed"] = a.seed
    out = a.output or os.path.splitext(a.recipe)[0] + ".wav"
    base_seed = recipe.get("seed") or int.from_bytes(os.urandom(2), "little")
    for i in range(a.variations):
        recipe["seed"] = base_seed + i
        if a.sample_rate:
            recipe["sample_rate"] = a.sample_rate
        bus, sr = engine.render(recipe)
        path = _numbered(out, i, a.variations)
        write_audio(path, bus, sr, a.bits)
        describe(path, bus, sr)


def _cue_audio(cue, sr, base_dir):
    """A cue is {"at": seconds, and one of "preset"/"recipe"/"file", "gain_db", "seed", "length"}."""
    if "preset" in cue:
        r = presets.build(cue["preset"], cue.get("seed"), cue.get("length", 1.0))
        bus, _ = engine.render({**r, "sample_rate": sr})
    elif "recipe" in cue:
        r = cue["recipe"]
        if isinstance(r, str):
            with open(os.path.join(base_dir, r)) as f:
                r = json.load(f)
        r = {**r, "sample_rate": sr}
        bus, _ = engine.render(r)
    elif "file" in cue:
        bus = read_audio(os.path.join(base_dir, cue["file"]), sr)
    else:
        raise SystemExit(f"cue needs preset, recipe or file: {cue}")
    return bus * 10 ** (float(cue.get("gain_db", 0)) / 20)


def build_sequence(cues_path, sr=engine.DEFAULT_SR, min_len=0.0):
    with open(cues_path) as f:
        spec = json.load(f)
    cues = spec["cues"] if isinstance(spec, dict) else spec
    base_dir = os.path.dirname(os.path.abspath(cues_path))
    clips = [(float(c["at"]), _cue_audio(c, sr, base_dir)) for c in cues]
    total = max([min_len] + [t + b.shape[1] / sr for t, b in clips])
    bus = np.zeros((2, int(total * sr) + 1))
    for t, b in clips:
        s = int(t * sr)
        bus[:, s:s + b.shape[1]] += b[:, : bus.shape[1] - s]
    pk = np.max(np.abs(bus))
    if pk > 0.98:  # keep overlaps from clipping
        bus *= 0.98 / pk
    return bus


def cmd_sequence(a):
    bus = build_sequence(a.cues, sr=a.sample_rate, min_len=a.min_length)
    out = a.output or os.path.splitext(a.cues)[0] + ".wav"
    write_audio(out, bus, a.sample_rate, a.bits)
    describe(out, bus, a.sample_rate)


def cmd_add_to_video(a):
    ff = find_ffmpeg()
    if not ff:
        raise SystemExit("add-to-video needs ffmpeg: pip install imageio-ffmpeg")
    vdur, has_audio = probe(a.video)
    bus = build_sequence(a.cues, min_len=vdur)
    bus = bus * 10 ** (a.sfx_db / 20)
    out = a.output or os.path.splitext(a.video)[0] + "_sfx.mp4"
    with tempfile.TemporaryDirectory() as td:
        track = os.path.join(td, "sfx.wav")
        write_audio(track, bus, engine.DEFAULT_SR)
        if has_audio:
            fc = (f"[0:a]volume={10 ** (a.voice_db / 20):.4f}[v];"
                  f"[v][1:a]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[a]")
            maps = ["-filter_complex", fc, "-map", "0:v", "-map", "[a]"]
        else:
            maps = ["-map", "0:v", "-map", "1:a", "-shortest"]
        subprocess.run([ff, "-y", "-loglevel", "error", "-i", a.video, "-i", track, *maps,
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-ar", str(engine.DEFAULT_SR), out], check=True)
    print(f"wrote {out}")


# --------------------------------------------------------------------------
def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list", help="list presets").set_defaults(fn=cmd_list)

    s = sub.add_parser("preset", help="render a preset")
    s.add_argument("name")
    s.add_argument("-o", "--output")
    s.add_argument("--seed", type=int)
    s.add_argument("--length", type=float, default=1.0, help="duration multiplier")
    s.add_argument("--variations", type=int, default=1)
    s.add_argument("--dump", action="store_true", help="print the recipe JSON instead")
    s.add_argument("--sample-rate", type=int, default=engine.DEFAULT_SR)
    s.add_argument("--bits", type=int, choices=[16, 24, 32], default=24)
    s.set_defaults(fn=cmd_preset)

    s = sub.add_parser("render", help="render a recipe JSON")
    s.add_argument("recipe")
    s.add_argument("-o", "--output")
    s.add_argument("--seed", type=int)
    s.add_argument("--variations", type=int, default=1)
    s.add_argument("--sample-rate", type=int, default=None, help="default: recipe's, else 48000")
    s.add_argument("--bits", type=int, choices=[16, 24, 32], default=24)
    s.set_defaults(fn=cmd_render)

    s = sub.add_parser("sequence", help="place many sfx on one timeline")
    s.add_argument("cues")
    s.add_argument("-o", "--output")
    s.add_argument("--min-length", type=float, default=0.0)
    s.add_argument("--sample-rate", type=int, default=engine.DEFAULT_SR)
    s.add_argument("--bits", type=int, choices=[16, 24, 32], default=24)
    s.set_defaults(fn=cmd_sequence)

    s = sub.add_parser("add-to-video", help="mix a cue sheet of sfx under a video")
    s.add_argument("video")
    s.add_argument("cues")
    s.add_argument("-o", "--output")
    s.add_argument("--sfx-db", type=float, default=-8.0, help="sfx level vs full scale")
    s.add_argument("--voice-db", type=float, default=0.0, help="original audio level change")
    s.set_defaults(fn=cmd_add_to_video)

    a = p.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
