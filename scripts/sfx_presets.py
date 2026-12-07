"""
sfx_presets.py - ready-made recipes for common sound effects.

Every preset is a function (rng, dur_scale) -> recipe dict, so the same preset
gives a fresh variation per seed.  Use them as-is or as starting points
for a custom recipe (`sfx.py preset NAME --dump`).
"""
import numpy as np


def _u(rng, a, b):
    return float(rng.uniform(a, b))


def whoosh(rng, k=1.0):
    d = 0.7 * k
    peak = _u(rng, 0.45, 0.6) * d
    return {"layers": [
        {"type": "noise", "color": "pink", "duration": d,
         "filter": {"type": "bandpass", "q": 1.2,
                    "cutoff": [[0, 300], [peak, _u(rng, 2500, 4000)], [d, 500]]},
         "envelope": [[0, 0], [peak, 1], [d, 0]], "gain": 1.0,
         "pan": [-0.6, 0.6]}],
        "master": {"reverb": {"time": 0.6, "mix": 0.12}}}


def swoosh_fast(rng, k=1.0):
    r = whoosh(rng, 0.45 * k)
    r["layers"][0]["filter"]["q"] = 2.0
    return r


def riser(rng, k=1.0):
    d = 2.5 * k
    return {"layers": [
        {"type": "noise", "color": "white", "duration": d,
         "filter": {"type": "bandpass", "q": 1.5, "cutoff": [400, 9000]},
         "envelope": [[0, 0], [d * 0.95, 1], [d, 0]], "gain": 0.8},
        {"type": "tone", "wave": "saw", "unison": 5, "detune": 25, "duration": d,
         "freq": [110, 880], "filter": {"type": "lowpass", "cutoff": [400, 6000]},
         "envelope": [[0, 0], [d * 0.95, 1], [d, 0]], "gain": 0.45,
         "effects": [{"type": "tremolo", "rate": [4, 24], "depth": 0.6}]}],
        "master": {"reverb": {"time": 1.2, "mix": 0.2}, "width": 1.4}}


def downer(rng, k=1.0):
    d = 1.4 * k
    return {"layers": [
        {"type": "tone", "wave": "sine", "duration": d, "freq": [900, 40],
         "envelope": {"attack": 0.005, "decay": d, "sustain": 0.0}, "gain": 0.9},
        {"type": "noise", "color": "pink", "duration": d,
         "filter": {"type": "lowpass", "cutoff": [6000, 200]},
         "envelope": {"attack": 0.005, "decay": d * 0.7, "sustain": 0}, "gain": 0.5}],
        "master": {"reverb": {"time": 1.0, "mix": 0.2}}}


def impact(rng, k=1.0):
    return {"layers": [
        {"type": "tone", "wave": "sine", "duration": 1.2 * k,
         "freq": [[0, _u(rng, 120, 160)], [0.15, 45], [1.2 * k, 35]],
         "envelope": {"attack": 0.001, "decay": 1.0 * k, "sustain": 0}, "gain": 1.0,
         "effects": [{"type": "distortion", "drive": 2.5}]},
        {"type": "noise", "color": "brown", "duration": 0.6 * k,
         "filter": {"type": "lowpass", "cutoff": [5000, 150]},
         "envelope": {"attack": 0.001, "decay": 0.4 * k, "sustain": 0}, "gain": 0.7},
        {"type": "click", "duration": 0.02, "width": 0.004, "gain": 0.6}],
        "master": {"reverb": {"time": 1.8, "mix": 0.18, "damping": 3000}}}


def explosion(rng, k=1.0):
    d = 3.0 * k
    return {"layers": [
        {"type": "noise", "color": "brown", "duration": d,
         "filter": {"type": "lowpass", "cutoff": [[0, 8000], [0.3, 1200], [d, 120]]},
         "envelope": {"attack": 0.002, "decay": d * 0.8, "sustain": 0}, "gain": 1.0,
         "effects": [{"type": "distortion", "drive": 3}]},
        {"type": "tone", "wave": "sine", "duration": 1.5 * k, "freq": [80, 28],
         "envelope": {"attack": 0.002, "decay": 1.3 * k, "sustain": 0}, "gain": 0.9},
        {"type": "noise", "color": "white", "start": 0.08, "duration": 1.5 * k,
         "filter": {"type": "highpass", "cutoff": 2500},
         "envelope": {"attack": 0.01, "decay": 1.2 * k, "sustain": 0}, "gain": 0.12,
         "effects": [{"type": "gate", "rate": _u(rng, 25, 45), "duty": 0.3}]}],
        "master": {"reverb": {"time": 2.5, "mix": 0.25, "damping": 2500}, "width": 1.3}}


def laser(rng, k=1.0):
    f0 = _u(rng, 1800, 2600)
    return {"layers": [
        {"type": "tone", "wave": "square", "duration": 0.35 * k, "freq": [f0, f0 / 8],
         "filter": {"type": "lowpass", "cutoff": 6000},
         "envelope": {"attack": 0.001, "decay": 0.3 * k, "sustain": 0}, "gain": 0.5},
        {"type": "fm", "duration": 0.3 * k, "freq": [f0 * 0.5, f0 / 10], "ratio": 1.5,
         "index": [6, 0], "envelope": {"attack": 0.001, "decay": 0.25 * k, "sustain": 0},
         "gain": 0.5}],
        "master": {"echo": {"time": 0.09, "feedback": 0.35, "repeats": 3}}}


def zap(rng, k=1.0):
    return {"layers": [
        {"type": "noise", "duration": 0.4 * k,
         "filter": {"type": "bandpass", "q": 4, "cutoff": [[0, 3000], [0.4 * k, 800]]},
         "effects": [{"type": "gate", "rate": _u(rng, 40, 70), "duty": 0.4},
                     {"type": "ringmod", "freq": 120}],
         "envelope": {"attack": 0.002, "decay": 0.35 * k, "sustain": 0}, "gain": 1.0}]}


def coin(rng, k=1.0):
    f = _u(rng, 950, 1100)
    return {"layers": [
        {"type": "tone", "wave": "square", "duration": 0.07, "freq": f,
         "envelope": {"attack": 0.001, "sustain": 1, "release": 0.005}, "gain": 0.35},
        {"type": "tone", "wave": "square", "start": 0.07, "duration": 0.35 * k,
         "freq": f * 4 / 3, "envelope": {"attack": 0.001, "decay": 0.3 * k, "sustain": 0},
         "gain": 0.35}]}


def powerup(rng, k=1.0):
    base = _u(rng, 260, 330)
    steps = [1, 5 / 4, 3 / 2, 2, 5 / 2, 3, 4]
    layers = [{"type": "tone", "wave": "triangle", "start": i * 0.06 * k,
               "duration": 0.09 * k, "freq": base * s,
               "envelope": {"attack": 0.002, "decay": 0.08, "sustain": 0.4, "release": 0.02},
               "gain": 0.6} for i, s in enumerate(steps)]
    return {"layers": layers, "master": {"echo": {"time": 0.12, "feedback": 0.3, "repeats": 3}}}


def jump(rng, k=1.0):
    f = _u(rng, 200, 280)
    return {"layers": [
        {"type": "tone", "wave": "square", "duration": 0.25 * k, "freq": [f, f * 3.5],
         "filter": {"type": "lowpass", "cutoff": 4000},
         "envelope": {"attack": 0.002, "decay": 0.22 * k, "sustain": 0}, "gain": 0.5}]}


def ui_click(rng, k=1.0):
    return {"layers": [
        {"type": "click", "duration": 0.03, "width": 0.0015,
         "filter": {"type": "bandpass", "cutoff": _u(rng, 2500, 4000), "q": 3}, "gain": 1.0},
        {"type": "tone", "wave": "sine", "duration": 0.04, "freq": [1800, 900],
         "envelope": {"attack": 0.0005, "decay": 0.03, "sustain": 0}, "gain": 0.3}],
        "master": {"reverb": False}}


def pop(rng, k=1.0):
    f = _u(rng, 400, 700)
    return {"layers": [
        {"type": "tone", "wave": "sine", "duration": 0.12 * k, "freq": [f * 2.2, f],
         "envelope": {"attack": 0.001, "decay": 0.1 * k, "sustain": 0}, "gain": 1.0},
        {"type": "click", "duration": 0.01, "width": 0.002, "gain": 0.4}]}


def ding(rng, k=1.0):
    f = _u(rng, 1300, 1600)
    return {"layers": [
        {"type": "fm", "duration": 1.6 * k, "freq": f, "ratio": 3.5, "index": [2.5, 0.2],
         "envelope": {"attack": 0.002, "decay": 1.5 * k, "sustain": 0}, "gain": 0.6},
        {"type": "tone", "wave": "sine", "duration": 1.6 * k, "freq": f * 2.0,
         "envelope": {"attack": 0.002, "decay": 0.8 * k, "sustain": 0}, "gain": 0.2}],
        "master": {"reverb": {"time": 1.2, "mix": 0.2}}}


def error_buzz(rng, k=1.0):
    return {"layers": [
        {"type": "tone", "wave": "saw", "start": i * 0.18, "duration": 0.14,
         "freq": 110 + i * -8, "filter": {"type": "lowpass", "cutoff": 1500},
         "envelope": {"attack": 0.003, "sustain": 1, "release": 0.02}, "gain": 0.5,
         "effects": [{"type": "distortion", "drive": 3}]} for i in range(2)]}


def heartbeat(rng, k=1.0):
    beats = int(4 * k) or 1
    layers = []
    for i in range(beats):
        t = i * 0.85
        for j, (off, g) in enumerate([(0, 1.0), (0.22, 0.7)]):
            layers.append({"type": "tone", "wave": "sine", "start": t + off, "duration": 0.18,
                           "freq": [70, 45],
                           "envelope": {"attack": 0.005, "decay": 0.15, "sustain": 0},
                           "gain": g, "effects": [{"type": "distortion", "drive": 1.5}]})
    return {"layers": layers, "master": {"filter": {"type": "lowpass", "cutoff": 400}}}


def footsteps(rng, k=1.0):
    n = max(2, int(6 * k))
    return {"layers": [
        {"type": "noise", "color": "brown", "duration": 0.12,
         "filter": {"type": "bandpass", "cutoff": 500, "q": 1.0},
         "envelope": {"attack": 0.003, "decay": 0.09, "sustain": 0}, "gain": 1.0,
         "repeat": {"count": n, "interval": 0.48, "jitter": 0.03, "gain_jitter": 0.3,
                    "pan_spread": 0.15}},
        {"type": "click", "duration": 0.02, "width": 0.002,
         "filter": {"type": "highpass", "cutoff": 2000}, "gain": 0.25,
         "repeat": {"count": n, "interval": 0.48, "jitter": 0.03}}],
        "master": {"reverb": {"time": 0.5, "mix": 0.1}}}


def rain(rng, k=1.0):
    d = 6.0 * k
    return {"layers": [
        {"type": "noise", "color": "pink", "duration": d,
         "filter": {"type": "highpass", "cutoff": 900}, "gain": 0.5,
         "envelope": {"attack": 0.8, "sustain": 1, "release": 0.8}},
        {"type": "click", "duration": 0.01, "width": 0.0008,
         "filter": {"type": "bandpass", "cutoff": 3000, "q": 2}, "gain": 0.5,
         "repeat": {"count": int(140 * k), "interval": d / (140 * k), "jitter": 0.04,
                    "gain_jitter": 0.8, "pan_spread": 0.9}}],
        "master": {"reverb": {"time": 0.8, "mix": 0.15}, "width": 1.5}}


def wind(rng, k=1.0):
    d = 6.0 * k
    pts = [[t, _u(rng, 250, 900)] for t in np.linspace(0, d, 7)]
    amp = [[t, _u(rng, 0.4, 1.0)] for t in np.linspace(0, d, 7)]
    amp[0][1] = 0; amp[-1][1] = 0
    return {"layers": [
        {"type": "noise", "color": "pink", "duration": d,
         "filter": {"type": "bandpass", "cutoff": pts, "q": 3}, "envelope": amp,
         "gain": 1.0, "pan": [-0.4, 0.4]},
        {"type": "noise", "color": "brown", "duration": d,
         "filter": {"type": "lowpass", "cutoff": 200}, "envelope": amp, "gain": 0.5}],
        "master": {"width": 1.4}}


def thunder(rng, k=1.0):
    d = 5.0 * k
    return {"layers": [
        {"type": "noise", "color": "white", "duration": 0.25,
         "filter": {"type": "highpass", "cutoff": 1500},
         "envelope": {"attack": 0.001, "decay": 0.2, "sustain": 0}, "gain": 0.6,
         "effects": [{"type": "gate", "rate": 30, "duty": 0.5}]},
        {"type": "noise", "color": "brown", "start": 0.1, "duration": d,
         "filter": {"type": "lowpass", "cutoff": [[0, 2000], [0.6, 400], [d, 80]]},
         "envelope": [[0, 0], [0.15, 1], [1.0, 0.6], [2.0, 0.8], [d, 0]], "gain": 1.0,
         "effects": [{"type": "tremolo", "rate": _u(rng, 3, 6), "depth": 0.5}]}],
        "master": {"reverb": {"time": 3.0, "mix": 0.3, "damping": 1500}, "width": 1.5}}


def glitch(rng, k=1.0):
    layers = []
    t = 0.0
    for _ in range(int(8 * k)):
        dd = _u(rng, 0.02, 0.09)
        layers.append({"type": rng.choice(["tone", "noise", "fm"]), "wave": "square",
                       "start": t, "duration": dd, "freq": _u(rng, 80, 3000),
                       "ratio": _u(rng, 0.5, 7), "index": _u(rng, 1, 10),
                       "effects": [{"type": "bitcrush", "bits": int(rng.integers(3, 7)),
                                    "downsample": int(rng.integers(2, 12))}],
                       "envelope": {"attack": 0.001, "sustain": 1, "release": 0.003},
                       "gain": 0.5, "pan": _u(rng, -0.8, 0.8)})
        t += dd + _u(rng, 0, 0.03)
    return {"layers": layers}


def typing(rng, k=1.0):
    n = int(18 * k)
    return {"layers": [
        {"type": "click", "duration": 0.03, "width": 0.003,
         "filter": {"type": "bandpass", "cutoff": 2200, "q": 1.5}, "gain": 1.0,
         "repeat": {"count": n, "interval": 0.11, "jitter": 0.04, "gain_jitter": 0.5,
                    "pan_spread": 0.3}},
        {"type": "noise", "color": "brown", "duration": 0.04,
         "filter": {"type": "lowpass", "cutoff": 600},
         "envelope": {"attack": 0.001, "decay": 0.03, "sustain": 0}, "gain": 0.4,
         "repeat": {"count": n, "interval": 0.11, "jitter": 0.04}}],
        "master": {"reverb": {"time": 0.3, "mix": 0.08}}}


def camera_shutter(rng, k=1.0):
    return {"layers": [
        {"type": "noise", "duration": 0.035, "filter": {"type": "bandpass", "cutoff": 3500, "q": 1.2},
         "envelope": {"attack": 0.001, "decay": 0.03, "sustain": 0}, "gain": 1.0},
        {"type": "noise", "start": 0.09, "duration": 0.05,
         "filter": {"type": "bandpass", "cutoff": 2500, "q": 1.2},
         "envelope": {"attack": 0.001, "decay": 0.04, "sustain": 0}, "gain": 0.8},
        {"type": "tone", "wave": "sine", "start": 0.09, "duration": 0.06, "freq": [300, 150],
         "envelope": {"attack": 0.001, "decay": 0.05, "sustain": 0}, "gain": 0.3}]}


def sub_drop(rng, k=1.0):
    d = 2.0 * k
    return {"layers": [
        {"type": "tone", "wave": "sine", "duration": d, "freq": [[0, 90], [d, 30]],
         "envelope": {"attack": 0.005, "decay": d, "sustain": 0, "shape": "lin"},
         "gain": 1.0, "effects": [{"type": "distortion", "drive": 1.8}]}]}


def magic_sparkle(rng, k=1.0):
    d = 1.6 * k
    n = int(22 * k)
    layers = [{"type": "tone", "wave": "sine", "start": _u(rng, 0, d * 0.7),
               "duration": 0.35, "freq": _u(rng, 2000, 6000),
               "envelope": {"attack": 0.002, "decay": 0.3, "sustain": 0},
               "gain": _u(rng, 0.15, 0.4), "pan": _u(rng, -0.9, 0.9)} for _ in range(n)]
    layers.append({"type": "noise", "duration": d,
                   "filter": {"type": "highpass", "cutoff": [3000, 9000]},
                   "envelope": [[0, 0], [0.2, 1], [d, 0]], "gain": 0.1})
    return {"layers": layers, "master": {"reverb": {"time": 2.0, "mix": 0.35}, "width": 1.5}}


def alarm(rng, k=1.0):
    d = 3.0 * k
    return {"layers": [
        {"type": "tone", "wave": "saw", "duration": d,
         "freq": 700, "vibrato": {"rate": 2.0, "depth": 7},
         "filter": {"type": "lowpass", "cutoff": 3000},
         "envelope": {"attack": 0.02, "sustain": 1, "release": 0.1}, "gain": 0.5}],
        "master": {"reverb": {"time": 1.0, "mix": 0.2}}}


def clock_tick(rng, k=1.0):
    n = int(8 * k)
    return {"layers": [
        {"type": "click", "duration": 0.02, "width": 0.001, "gain": 1.0,
         "filter": {"type": "bandpass", "cutoff": 4500, "q": 4},
         "repeat": {"count": (n + 1) // 2, "interval": 1.0}},
        {"type": "click", "start": 0.5, "duration": 0.02, "width": 0.001, "gain": 0.8,
         "filter": {"type": "bandpass", "cutoff": 3200, "q": 4},
         "repeat": {"count": n // 2, "interval": 1.0}}],
        "master": {"reverb": {"time": 0.4, "mix": 0.15}}}


def bubbles(rng, k=1.0):
    n = int(10 * k)
    return {"layers": [
        {"type": "tone", "wave": "sine", "duration": 0.08,
         "freq": [[0, 500], [0.08, 1400]],
         "envelope": {"attack": 0.002, "decay": 0.07, "sustain": 0}, "gain": 0.6,
         "repeat": {"count": n, "interval": 0.13, "jitter": 0.06, "pitch_jitter": 6,
                    "gain_jitter": 0.5, "pan_spread": 0.6}}],
        "master": {"reverb": {"time": 0.6, "mix": 0.2}}}


def knock(rng, k=1.0):
    return {"layers": [
        {"type": "noise", "color": "brown", "duration": 0.1,
         "filter": {"type": "bandpass", "cutoff": 220, "q": 2},
         "envelope": {"attack": 0.001, "decay": 0.08, "sustain": 0}, "gain": 1.0,
         "repeat": {"count": 3, "interval": 0.22, "jitter": 0.01, "gain_jitter": 0.2}}],
        "master": {"reverb": {"time": 0.7, "mix": 0.2, "damping": 2500}}}


def transition_hit(rng, k=1.0):
    """riser that slams into an impact - the classic shorts transition."""
    r = riser(rng, 0.6 * k)
    i = impact(rng, k)
    d = r["layers"][0]["duration"]
    for L in i["layers"]:
        L["start"] = d
    return {"layers": r["layers"] + i["layers"],
            "master": {"reverb": {"time": 1.6, "mix": 0.2}, "width": 1.3}}


PRESETS = {f.__name__: f for f in [
    whoosh, swoosh_fast, riser, downer, impact, explosion, laser, zap, coin, powerup,
    jump, ui_click, pop, ding, error_buzz, heartbeat, footsteps, rain, wind, thunder,
    glitch, typing, camera_shutter, sub_drop, magic_sparkle, alarm, clock_tick,
    bubbles, knock, transition_hit]}


DESCRIPTIONS = {
    "whoosh": "air swish past the camera - text/scene movement",
    "swoosh_fast": "short, sharp swish - quick cuts, swipes",
    "riser": "noise + saw build-up, ~2.5s - tension before a reveal",
    "downer": "falling pitch sweep - fail, power-down, 'wait what'",
    "impact": "deep boom hit - reveals, titles slamming in",
    "explosion": "big rumbling blast with crackle tail",
    "laser": "sci-fi pew, falling square + FM",
    "zap": "electric crackle / shock",
    "coin": "8-bit two-note pickup",
    "powerup": "rising arpeggio - level up, success",
    "jump": "8-bit upward boing",
    "ui_click": "tiny UI tap / button press",
    "pop": "bubbly pop - emoji/text appearing",
    "ding": "bell notification / correct answer",
    "error_buzz": "double buzzer - wrong answer, denied",
    "heartbeat": "lub-dub thumps - suspense, medical",
    "footsteps": "steps on a hard floor",
    "rain": "steady rain with droplets (ambience)",
    "wind": "gusting wind (ambience)",
    "thunder": "crack plus long rolling rumble",
    "glitch": "digital stutter / bitcrushed glitch",
    "typing": "keyboard typing",
    "camera_shutter": "photo snap",
    "sub_drop": "deep sub bass drop for beat hits",
    "magic_sparkle": "twinkling chimes - magic, reveal, 'aha'",
    "alarm": "wailing siren",
    "clock_tick": "tick-tock clock - countdowns",
    "bubbles": "underwater bubble blips",
    "knock": "three knocks on a wooden door",
    "transition_hit": "riser slamming into an impact - classic shorts transition",
}


def build(name, seed=None, length=1.0):
    if name not in PRESETS:
        raise KeyError(f"unknown preset '{name}'. Available: {', '.join(PRESETS)}")
    rng = np.random.default_rng(seed)
    recipe = PRESETS[name](rng, float(length))
    recipe["seed"] = seed
    recipe.setdefault("name", name)
    return recipe
