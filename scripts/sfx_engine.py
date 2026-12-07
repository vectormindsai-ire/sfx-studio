"""
sfx_engine.py - procedural sound-effect synthesizer.

Renders a JSON "recipe" (layers of oscillators / noise / FM / plucks, shaped by
envelopes, sweeping filters and effects) into a stereo float array.
Only needs numpy + scipy.  See references/recipe-format.md for the schema.
"""
from __future__ import annotations

import math
import numpy as np
from scipy import signal

DEFAULT_SR = 48000  # video standard; recipes may override with "sample_rate"


# --------------------------------------------------------------------------
# parameter curves
# --------------------------------------------------------------------------
def curve(spec, n: int, dur: float, mode: str = "lin") -> np.ndarray:
    """Turn a parameter spec into a per-sample array of length n.

    spec can be:
      5.0                      -> constant
      [a, b]                   -> glide from a to b over the layer
      [[t0, v0], [t1, v1] ...] -> breakpoints, t in seconds from layer start
    mode "exp" interpolates geometrically (good for frequencies)."""
    if n <= 0:
        return np.zeros(0)
    if isinstance(spec, (int, float)):
        return np.full(n, float(spec))
    spec = list(spec)
    if len(spec) == 0:
        return np.zeros(n)
    if isinstance(spec[0], (list, tuple)):
        ts = np.array([float(p[0]) for p in spec])
        vs = np.array([float(p[1]) for p in spec])
    else:
        vs = np.array([float(v) for v in spec])
        ts = np.linspace(0, dur, len(vs))
    t = np.arange(n) / n * dur
    if mode == "exp" and np.all(vs > 0):
        return np.exp(np.interp(t, ts, np.log(vs)))
    return np.interp(t, ts, vs)


def _rng(seed):
    return np.random.default_rng(None if seed is None else int(seed))


# --------------------------------------------------------------------------
# generators
# --------------------------------------------------------------------------
def _phase(freq: np.ndarray, sr: int) -> np.ndarray:
    return np.cumsum(freq / sr) % 1.0


def _wave(shape: str, ph: np.ndarray) -> np.ndarray:
    if shape == "sine":
        return np.sin(2 * np.pi * ph)
    if shape == "square":
        return np.sign(np.sin(2 * np.pi * ph))
    if shape == "saw":
        return 2.0 * ph - 1.0
    if shape == "triangle":
        return 2.0 * np.abs(2.0 * ph - 1.0) - 1.0
    raise ValueError(f"unknown wave '{shape}'")


def gen_tone(L, n, dur, sr, rng):
    freq = curve(L.get("freq", 440), n, dur, "exp")
    vib = L.get("vibrato")
    if vib:
        rate = curve(vib.get("rate", 6), n, dur)
        depth = curve(vib.get("depth", 0.3), n, dur)  # semitones
        freq = freq * 2 ** (depth * np.sin(2 * np.pi * np.cumsum(rate / sr)) / 12)
    voices = int(L.get("unison", 1))
    detune = float(L.get("detune", 12))  # cents spread
    out = np.zeros(n)
    for v in range(voices):
        cents = 0 if voices == 1 else detune * (v / (voices - 1) - 0.5) * 2
        ph = (_phase(freq * 2 ** (cents / 1200), sr) + rng.random()) % 1.0
        out += _wave(L.get("wave", "sine"), ph)
    return out / max(1, voices) ** 0.5


def _colored_noise(color, n, rng):
    w = rng.standard_normal(n)
    if color == "white":
        return w
    spec = np.fft.rfft(w)
    f = np.arange(len(spec), dtype=float)
    f[0] = 1.0
    power = {"pink": 0.5, "brown": 1.0, "blue": -0.5, "violet": -1.0}.get(color, 0)
    spec /= f ** power
    x = np.fft.irfft(spec, n)
    return x / (np.std(x) + 1e-12)


def gen_noise(L, n, dur, sr, rng):
    x = _colored_noise(L.get("color", "white"), n, rng)
    return x / 3.0


def gen_fm(L, n, dur, sr, rng):
    fc = curve(L.get("freq", 220), n, dur, "exp")
    ratio = curve(L.get("ratio", 2.0), n, dur)
    index = curve(L.get("index", 3.0), n, dur)
    mod = np.sin(2 * np.pi * _phase(fc * ratio, sr))
    ph = np.cumsum(fc / sr) + index * mod / (2 * np.pi)
    return np.sin(2 * np.pi * ph)


def gen_pluck(L, n, dur, sr, rng):
    """Karplus-Strong string / drum-ish pluck."""
    f = float(L.get("freq", 220))
    decay = float(L.get("decay", 0.996))
    bright = float(L.get("brightness", 0.5))
    period = max(2, int(sr / f))
    buf = rng.uniform(-1, 1, period)
    out = np.zeros(n)
    # one period at a time: averaging neighbours damps highs (string-like decay)
    for start in range(0, n, period):
        end = min(n, start + period)
        out[start:end] = buf[: end - start]
        buf = decay * (bright * buf + (1 - bright) * 0.5 * (buf + np.roll(buf, -1)))
    return out


def gen_click(L, n, dur, sr, rng):
    out = np.zeros(n)
    width = max(1, int(float(L.get("width", 0.002)) * sr))
    out[:width] = rng.uniform(-1, 1, min(width, n)) * np.linspace(1, 0, min(width, n))
    return out


GENERATORS = {
    "tone": gen_tone,
    "noise": gen_noise,
    "fm": gen_fm,
    "pluck": gen_pluck,
    "click": gen_click,
}


# --------------------------------------------------------------------------
# shaping
# --------------------------------------------------------------------------
def envelope(spec, n, sr) -> np.ndarray:
    if spec is None:
        spec = {}
    if isinstance(spec, list):  # breakpoints [[t, amp], ...]
        return curve(spec, n, n / sr)
    a = float(spec.get("attack", 0.005))
    h = float(spec.get("hold", 0.0))
    d = float(spec.get("decay", 0.0))
    s = float(spec.get("sustain", 1.0))
    r = float(spec.get("release", 0.02))
    shape = spec.get("shape", "exp")
    t = np.arange(n) / sr
    dur = n / sr
    env = np.ones(n) * s
    na = t < a
    env[na] = t[na] / max(a, 1e-6)
    nh = (t >= a) & (t < a + h)
    env[nh] = 1.0
    nd = (t >= a + h) & (t < a + h + d)
    if d > 0:
        k = (t[nd] - a - h) / d
        env[nd] = (s + (1 - s) * np.exp(-5 * k)) if shape == "exp" else (1 - k * (1 - s))
    rel_start = max(0.0, dur - r)
    nr = t >= rel_start
    if r > 0:
        k = (t[nr] - rel_start) / r
        fall = np.exp(-5 * k) * (1 - k) if shape == "exp" else (1 - k)
        env[nr] = env[nr] * fall
    return np.clip(env, 0, 1)


def _biquad(ftype, fc, q, sr):
    fc = min(max(fc, 10.0), sr * 0.49)
    w0 = 2 * math.pi * fc / sr
    alpha = math.sin(w0) / (2 * q)
    c = math.cos(w0)
    if ftype == "lowpass":
        b = [(1 - c) / 2, 1 - c, (1 - c) / 2]
    elif ftype == "highpass":
        b = [(1 + c) / 2, -(1 + c), (1 + c) / 2]
    elif ftype == "bandpass":
        b = [alpha, 0, -alpha]
    elif ftype == "notch":
        b = [1, -2 * c, 1]
    else:
        raise ValueError(f"unknown filter '{ftype}'")
    a = [1 + alpha, -2 * c, 1 - alpha]
    return np.array(b) / a[0], np.array(a) / a[0]


def apply_filter(x, spec, sr, dur):
    if not spec:
        return x
    ftype = spec.get("type", "lowpass")
    q = float(spec.get("q", 0.707))
    cut = curve(spec.get("cutoff", 2000), len(x), dur, "exp")
    block = 128
    y = np.zeros_like(x)
    zi = np.zeros(2)
    for s in range(0, len(x), block):
        e = min(len(x), s + block)
        b, a = _biquad(ftype, float(cut[s]), q, sr)
        y[s:e], zi = signal.lfilter(b, a, x[s:e], zi=zi)
    if spec.get("poles", 2) == 4:  # steeper: run twice
        return apply_filter(y, {**spec, "poles": 2}, sr, dur)
    return y


def apply_effects(x, effects, sr, dur, rng):
    for fx in effects or []:
        kind = fx.get("type")
        if kind == "distortion":
            drive = float(fx.get("drive", 4))
            x = np.tanh(x * drive) / np.tanh(drive)
        elif kind == "bitcrush":
            bits = int(fx.get("bits", 8))
            ds = int(fx.get("downsample", 1))
            if ds > 1:
                x = np.repeat(x[::ds], ds)[: len(x)]
            levels = 2 ** (bits - 1)
            x = np.round(x * levels) / levels
        elif kind == "tremolo":
            rate = curve(fx.get("rate", 8), len(x), dur)
            depth = curve(fx.get("depth", 0.5), len(x), dur)
            lfo = 0.5 * (1 + np.sin(2 * np.pi * np.cumsum(rate / sr)))
            x = x * (1 - depth * lfo)
        elif kind == "ringmod":
            f = curve(fx.get("freq", 30), len(x), dur, "exp")
            x = x * np.sin(2 * np.pi * np.cumsum(f / sr))
        elif kind == "gate":  # choppy stutter
            rate = float(fx.get("rate", 16))
            duty = float(fx.get("duty", 0.5))
            ph = (np.arange(len(x)) / sr * rate) % 1.0
            x = x * (ph < duty)
        else:
            raise ValueError(f"unknown effect '{kind}'")
    return x


def pan_stereo(x, pan):
    pan = np.clip(pan, -1, 1)
    ang = (pan + 1) * math.pi / 4
    return np.stack([x * np.cos(ang), x * np.sin(ang)], axis=0)


# --------------------------------------------------------------------------
# layer rendering
# --------------------------------------------------------------------------
def render_layer(L, sr, rng):
    dur = float(L["duration"])
    n = max(1, int(dur * sr))
    kind = L.get("type", "tone")
    if kind not in GENERATORS:
        raise ValueError(f"unknown layer type '{kind}' (use {list(GENERATORS)})")
    x = GENERATORS[kind](L, n, dur, sr, rng)
    x = apply_filter(x, L.get("filter"), sr, dur)
    for extra in L.get("filters", []):
        x = apply_filter(x, extra, sr, dur)
    x = apply_effects(x, L.get("effects"), sr, dur, rng)
    x = x * envelope(L.get("envelope"), n, sr)
    gain = L.get("gain", 0.8)
    x = x * curve(gain, n, dur)
    pan = curve(L.get("pan", 0.0), n, dur)
    return pan_stereo(x, pan)


def _mix_into(bus, clip, start_sample):
    if start_sample >= bus.shape[1]:
        return
    end = min(bus.shape[1], start_sample + clip.shape[1])
    bus[:, start_sample:end] += clip[:, : end - start_sample]


def render(recipe: dict) -> tuple[np.ndarray, int]:
    sr = int(recipe.get("sample_rate", DEFAULT_SR))
    rng = _rng(recipe.get("seed"))
    layers = recipe["layers"]
    # total duration: explicit or derived from layers (+ repeats + tails)
    def layer_end(L):
        rep = L.get("repeat") or {}
        cnt = int(rep.get("count", 1))
        return float(L.get("start", 0)) + float(L["duration"]) + (cnt - 1) * float(rep.get("interval", 0.2)) * 1.3
    total = float(recipe.get("duration", max(layer_end(L) for L in layers)))
    master = recipe.get("master", {})
    tail = 0.0
    if master.get("reverb"):
        tail += float(master["reverb"].get("time", 1.5))
    if master.get("echo"):
        e = master["echo"]
        tail += float(e.get("time", 0.25)) * int(e.get("repeats", 4))
    if not recipe.get("duration"):
        total += tail
    N = int(total * sr) + 1
    bus = np.zeros((2, N))

    for L in layers:
        rep = L.get("repeat") or {"count": 1}
        cnt = int(rep.get("count", 1))
        interval = float(rep.get("interval", 0.2))
        jitter = float(rep.get("jitter", 0.0))
        pj = float(rep.get("pitch_jitter", 0.0))  # semitones
        gj = float(rep.get("gain_jitter", 0.0))
        accel = float(rep.get("accel", 1.0))  # <1 speeds up, >1 slows down
        t = float(L.get("start", 0))
        for i in range(cnt):
            Li = dict(L)
            if pj and "freq" in L:
                f = L["freq"]
                mult = 2 ** (rng.uniform(-pj, pj) / 12)
                if isinstance(f, (int, float)):
                    Li["freq"] = f * mult
                elif f and isinstance(f[0], (list, tuple)):
                    Li["freq"] = [[p[0], p[1] * mult] for p in f]
                else:
                    Li["freq"] = [v * mult for v in f]
            if gj:
                g = L.get("gain", 0.8)
                if isinstance(g, (int, float)):
                    Li["gain"] = g * (1 - rng.uniform(0, gj))
            if "pan_spread" in rep:
                Li["pan"] = float(rng.uniform(-1, 1) * rep["pan_spread"])
            clip = render_layer(Li, sr, rng)
            start = t + (rng.uniform(-jitter, jitter) if jitter else 0.0)
            _mix_into(bus, clip, max(0, int(start * sr)))
            t += interval
            interval *= accel

    bus = apply_master(bus, master, sr, rng)
    return bus, sr


# --------------------------------------------------------------------------
# master chain
# --------------------------------------------------------------------------
def reverb(bus, spec, sr, rng):
    time = float(spec.get("time", 1.5))
    mix = float(spec.get("mix", 0.25))
    damp = float(spec.get("damping", 6000))
    pre = float(spec.get("predelay", 0.01))
    n = int(time * sr)
    t = np.arange(n) / sr
    decay = np.exp(-6.9 * t / time)  # -60 dB at `time`
    wet = np.zeros_like(bus)
    for ch in range(2):
        ir = rng.standard_normal(n) * decay
        b, a = _biquad("lowpass", damp, 0.707, sr)
        ir = signal.lfilter(b, a, ir)
        ir = np.concatenate([np.zeros(int(pre * sr)), ir])
        ir /= np.sqrt(np.sum(ir ** 2)) + 1e-12
        wet[ch] = signal.fftconvolve(bus[ch], ir)[: bus.shape[1]]
    return (1 - mix) * bus + mix * wet


def echo(bus, spec, sr):
    d = int(float(spec.get("time", 0.25)) * sr)
    fb = float(spec.get("feedback", 0.4))
    reps = int(spec.get("repeats", 4))
    pingpong = bool(spec.get("pingpong", True))
    out = bus.copy()
    g = 1.0
    for i in range(1, reps + 1):
        g *= fb
        shift = d * i
        if shift >= bus.shape[1]:
            break
        src = bus[::-1] if (pingpong and i % 2) else bus
        out[:, shift:] += g * src[:, : bus.shape[1] - shift]
    return out


def apply_master(bus, master, sr, rng):
    if master.get("filter"):
        dur = bus.shape[1] / sr
        bus = np.stack([apply_filter(bus[c], master["filter"], sr, dur) for c in range(2)])
    if master.get("echo"):
        bus = echo(bus, master["echo"], sr)
    if master.get("reverb"):
        bus = reverb(bus, master["reverb"], sr, rng)
    if master.get("width") is not None:  # 0 = mono, 1 = as is, >1 wider
        w = float(master["width"])
        mid = (bus[0] + bus[1]) / 2
        side = (bus[0] - bus[1]) / 2 * w
        bus = np.stack([mid + side, mid - side])
    # remove DC, soft limit, normalise
    bus = bus - bus.mean(axis=1, keepdims=True)
    peak_db = float(master.get("normalize", -1.0))
    if master.get("limit", True):
        pk = np.max(np.abs(bus)) + 1e-12
        bus = np.tanh(bus / pk * 1.2) / np.tanh(1.2)
    pk = np.max(np.abs(bus)) + 1e-12
    bus = bus / pk * (10 ** (peak_db / 20))
    # short anti-click fades
    fi = int(float(master.get("fade_in", 0.002)) * sr)
    fo = int(float(master.get("fade_out", 0.02)) * sr)
    if fi > 0:
        bus[:, :fi] *= np.linspace(0, 1, fi)
    if fo > 0:
        bus[:, -fo:] *= np.linspace(1, 0, fo)
    # trim trailing silence
    if master.get("trim", True):
        thresh = 10 ** (-60 / 20)
        idx = np.where(np.max(np.abs(bus), axis=0) > thresh)[0]
        if len(idx):
            end = min(bus.shape[1], idx[-1] + int(0.02 * sr))
            bus = bus[:, :end]
    return bus
