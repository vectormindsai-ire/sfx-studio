#!/usr/bin/env python3
"""
ai_sfx.py - realistic AI sound effects from a text prompt, on your own NVIDIA GPU,
using Stability AI's Stable Audio Open 1.0 (generates 44.1 kHz stereo, up to 47 s;
saved as 48 kHz / 24-bit WAV by default to match video timelines).

License: Stability AI Community License - free for non-commercial use and for commercial
use (e.g. monetised YouTube) by individuals/organisations under USD $1M annual revenue.
Check https://stability.ai/license for the current terms.

One-time setup (see references/ai-setup.md):
  1. free Hugging Face account, accept the model terms at
     https://huggingface.co/stabilityai/stable-audio-open-1.0
  2. pip install torch --index-url https://download.pytorch.org/whl/cu126
     pip install diffusers transformers accelerate torchsde soundfile numpy scipy
  3. hf auth login            (paste a READ token - you type it, never share it)
  4. python ai_sfx.py --check

Use:
  python ai_sfx.py "glass bottle shattering on concrete floor" -o glass.wav --seconds 3 --variations 3
  python ai_sfx.py --batch prompts.json        # [{"prompt": "...", "out": "x.wav", "seconds": 2}, ...]

Memory: works on 4 GB cards via fp16 + CPU offload (default --vram auto).
First run downloads ~5 GB of weights into the Hugging Face cache (once).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

import numpy as np

# transformers 5.x loads weights from a thread pool; on Windows (seen with Python 3.15)
# that crashed with an access violation while loading the T5 text encoder.
# Sequential loading is barely slower for a model this size.
os.environ.setdefault("HF_DEACTIVATE_ASYNC_LOAD", "1")

MODEL = "stabilityai/stable-audio-open-1.0"
NEGATIVE = "low quality, distorted, muffled, music, melody, speech, talking, singing, background noise, hiss"
MAX_SECONDS = 47.0


# --------------------------------------------------------------------------
class _Tee:
    """Copy console output to a log file (keeps progress bars on screen)."""
    def __init__(self, stream, f):
        self.stream, self.f = stream, f
    def write(self, s):
        self.stream.write(s)
        self.f.write(s)
        self.f.flush()
    def flush(self):
        self.stream.flush()
    def __getattr__(self, k):
        return getattr(self.stream, k)


def gpu_info():
    import torch
    if torch.cuda.is_available():
        i = torch.cuda.current_device()
        p = torch.cuda.get_device_properties(i)
        return "cuda", p.name, p.total_memory / 1024 ** 3
    if getattr(torch.backends, "mps", None) and torch.backends.mps.is_available():
        return "mps", "Apple Silicon", 0.0
    return "cpu", "CPU", 0.0


def check():
    ok = True
    try:
        import torch
        print(f"[ok] torch {torch.__version__}")
    except ImportError:
        print("[!!] torch missing - see references/ai-setup.md step 3"); return False
    dev, name, vram = gpu_info()
    if dev == "cuda":
        print(f"[ok] GPU: {name} ({vram:.1f} GB) - CUDA {torch.version.cuda}")
        if torch.cuda.device_count() > 1:
            print(f"     ({torch.cuda.device_count()} CUDA GPUs found, using #{torch.cuda.current_device()})")
    elif dev == "mps":
        print("[ok] Apple Silicon GPU (mps)")
    else:
        ok = False
        print("[!!] No CUDA GPU visible to PyTorch. On an NVIDIA laptop this usually means the CPU-only")
        print("     torch was installed. Reinstall: pip install torch --index-url https://download.pytorch.org/whl/cu126")
    for mod in ("diffusers", "transformers", "accelerate", "soundfile", "scipy", "torchsde"):
        try:
            m = __import__(mod)
            print(f"[ok] {mod} {getattr(m, '__version__', '')}")
        except ImportError:
            ok = False
            print(f"[!!] {mod} missing - pip install {mod}")
    try:
        from huggingface_hub import get_token, model_info
        if not get_token():
            ok = False
            print("[!!] Not logged in to Hugging Face - run:  hf auth login")
        else:
            try:
                model_info(MODEL, token=get_token())
                print(f"[ok] Hugging Face login works and {MODEL} is reachable")
            except Exception as e:  # gated / not accepted
                ok = False
                print(f"[!!] Can't access {MODEL}: {type(e).__name__}. Accept the terms at")
                print(f"     https://huggingface.co/{MODEL} while logged in, then retry.")
    except ImportError:
        ok = False
        print("[!!] huggingface_hub missing - pip install huggingface_hub")
    print("READY" if ok else "NOT READY - fix the [!!] lines above")
    return ok


# --------------------------------------------------------------------------
def load_pipeline(vram_mode: str):
    import torch
    from diffusers import StableAudioPipeline

    dev, name, vram = gpu_info()
    if dev == "cpu":
        print("warning: no GPU found - running on CPU, expect several minutes per sound", file=sys.stderr)
    dtype = torch.float16 if dev == "cuda" else torch.float32
    t0 = time.time()
    print(f"loading model ({dev}, {name}, {vram:.1f} GB VRAM)...", file=sys.stderr, flush=True)
    try:  # diffusers >= 0.36 renamed torch_dtype -> dtype
        pipe = StableAudioPipeline.from_pretrained(MODEL, dtype=dtype)
    except TypeError:
        pipe = StableAudioPipeline.from_pretrained(MODEL, torch_dtype=dtype)

    print("model loaded into RAM, placing on GPU...", file=sys.stderr, flush=True)
    if vram_mode == "auto":
        vram_mode = "full" if (dev != "cuda" or vram >= 10) else ("offload" if vram >= 3.5 else "sequential")
    if dev == "cuda" and vram_mode == "offload":
        pipe.enable_model_cpu_offload()        # keeps only the active part on the GPU
    elif dev == "cuda" and vram_mode == "sequential":
        pipe.enable_sequential_cpu_offload()   # slowest, lowest memory
    else:
        pipe = pipe.to(dev)
    print(f"loaded {MODEL} on {name} [{vram_mode}] in {time.time() - t0:.0f}s", file=sys.stderr)
    return pipe


def tidy(audio: np.ndarray, sr: int, peak_db: float = -1.0, trim: bool = True) -> np.ndarray:
    """audio: (channels, samples). Remove DC, trim silence, normalise, fade edges."""
    x = audio.astype(np.float64)
    if x.ndim == 1:
        x = np.stack([x, x])
    x = x - x.mean(axis=1, keepdims=True)
    if trim:
        env = np.max(np.abs(x), axis=0)
        thr = np.max(env) * 10 ** (-45 / 20)
        idx = np.where(env > thr)[0]
        if len(idx):
            s = max(0, idx[0] - int(0.005 * sr))
            e = min(x.shape[1], idx[-1] + int(0.05 * sr))
            x = x[:, s:e]
    pk = np.max(np.abs(x)) + 1e-12
    x = x / pk * 10 ** (peak_db / 20)
    fi, fo = min(int(0.003 * sr), x.shape[1] // 4), min(int(0.03 * sr), x.shape[1] // 4)
    if fi:
        x[:, :fi] *= np.linspace(0, 1, fi)
    if fo:
        x[:, -fo:] *= np.linspace(1, 0, fo)
    return x


def resample(x: np.ndarray, sr_in: int, sr_out: int) -> np.ndarray:
    if sr_in == sr_out:
        return x
    from scipy.signal import resample_poly
    g = np.gcd(sr_in, sr_out)
    return resample_poly(x, sr_out // g, sr_in // g, axis=1)


def save(path: str, x: np.ndarray, sr: int, bits: int = 24):
    import soundfile as sf
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    ext = os.path.splitext(path)[1].lower()
    x = np.clip(x, -1, 1)
    if ext in (".wav", ".flac"):
        sf.write(path, x.T, sr, subtype={16: "PCM_16", 24: "PCM_24", 32: "FLOAT"}[bits])
    elif ext == ".ogg":
        sf.write(path, x.T, sr)
    else:  # mp3 etc via ffmpeg
        import subprocess, tempfile
        from sfx import find_ffmpeg
        tmp = tempfile.mktemp(suffix=".wav")
        sf.write(tmp, x.T, sr, subtype="PCM_24")
        subprocess.run([find_ffmpeg() or "ffmpeg", "-y", "-loglevel", "error", "-i", tmp,
                        "-b:a", "320k", path], check=True)
        os.remove(tmp)


def generate(pipe, prompt, out, seconds=4.0, variations=1, steps=100, guidance=7.0,
             seed=None, negative=NEGATIVE, trim=True, out_sr=48000, bits=24):
    import torch
    seconds = float(min(max(seconds, 0.5), MAX_SECONDS))
    sr = int(getattr(pipe.vae.config, "sampling_rate", 44100))
    seed = int.from_bytes(os.urandom(2), "little") if seed is None else int(seed)
    base, ext = os.path.splitext(out)
    paths = []
    for i in range(variations):  # one at a time: lower VRAM than num_waveforms_per_prompt
        g = torch.Generator("cpu").manual_seed(seed + i)
        t0 = time.time()
        audio = pipe(prompt, negative_prompt=negative, num_inference_steps=steps,
                     guidance_scale=guidance, audio_end_in_s=seconds, generator=g).audios[0]
        x = resample(audio.float().cpu().numpy().astype(np.float64), sr, out_sr)
        x = tidy(x, out_sr, trim=trim)
        path = out if variations == 1 else f"{base}_{i + 1:02d}{ext or '.wav'}"
        save(path, x, out_sr, bits)
        paths.append(path)
        print(f"wrote {path}  ({x.shape[1] / out_sr:.2f}s, {out_sr // 1000} kHz/{bits}-bit, "
              f"seed {seed + i}, {time.time() - t0:.0f}s)")
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    return paths


# --------------------------------------------------------------------------
def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("prompt", nargs="?")
    p.add_argument("-o", "--output", default="ai_sfx.wav")
    p.add_argument("--seconds", type=float, default=4.0, help=f"length, max {MAX_SECONDS:.0f}")
    p.add_argument("--variations", type=int, default=1)
    p.add_argument("--steps", type=int, default=100, help="50 = fast draft, 100 = good, 200 = best")
    p.add_argument("--guidance", type=float, default=7.0, help="how literally to follow the prompt")
    p.add_argument("--seed", type=int)
    p.add_argument("--negative", default=NEGATIVE)
    p.add_argument("--no-trim", action="store_true", help="keep full length (for loops/ambience)")
    p.add_argument("--vram", choices=["auto", "full", "offload", "sequential"], default="auto")
    p.add_argument("--batch", help="JSON list of {prompt, out, seconds?, variations?, seed?}")
    p.add_argument("--check", action="store_true", help="verify GPU, packages and HF access")
    p.add_argument("--sample-rate", type=int, default=48000, help="output rate (model generates 44100)")
    p.add_argument("--bits", type=int, choices=[16, 24, 32], default=24)
    p.add_argument("--log", help="also write all output to this file")
    a = p.parse_args()

    if a.log:
        os.makedirs(os.path.dirname(os.path.abspath(a.log)) or ".", exist_ok=True)
        lf = open(a.log, "w", encoding="utf-8")
        sys.stdout, sys.stderr = _Tee(sys.stdout, lf), _Tee(sys.stderr, lf)
        import faulthandler  # record native crashes (no Python traceback) in the log too
        faulthandler.enable(file=lf, all_threads=False)

    if a.check:
        sys.exit(0 if check() else 1)
    if not a.prompt and not a.batch:
        p.error("give a prompt, --batch file, or --check")

    try:
        pipe = load_pipeline(a.vram)
    except ImportError as e:
        sys.exit(f"{e}\nRun:  python ai_sfx.py --check")
    except Exception as e:
        msg = str(e)
        if "401" in msg or "403" in msg or "gated" in msg.lower() or "access" in msg.lower():
            sys.exit(f"Hugging Face refused access to {MODEL}.\n"
                     f"Log in (hf auth login) and accept the terms at https://huggingface.co/{MODEL}")
        raise

    jobs = []
    if a.batch:
        with open(a.batch) as f:
            jobs = json.load(f)
    else:
        jobs = [{"prompt": a.prompt, "out": a.output}]
    for j in jobs:  # model loads once, reused for every job
        try:
            generate(pipe, j["prompt"], j.get("out", a.output), j.get("seconds", a.seconds),
                     j.get("variations", a.variations), j.get("steps", a.steps),
                     j.get("guidance", a.guidance), j.get("seed", a.seed), a.negative,
                     trim=not (a.no_trim or j.get("no_trim")),
                     out_sr=j.get("sample_rate", a.sample_rate), bits=j.get("bits", a.bits))
        except RuntimeError as e:
            if "out of memory" in str(e).lower():
                sys.exit("GPU out of memory. Try: shorter --seconds, or --vram sequential, "
                         "and close games/browsers using the GPU.")
            raise


if __name__ == "__main__":
    main()
