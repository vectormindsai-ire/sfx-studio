# Recipe format & sound-design cheat sheet

A recipe is JSON. `sfx.py render recipe.json -o out.wav` turns it into audio.

```json
{
  "name": "scifi_door",
  "seed": 4,                     // same seed = same sound; change for variations
  "duration": 2.0,               // optional - otherwise derived from layers + tails
  "sample_rate": 48000,          // optional - default 48000 (video standard)
  "layers": [ { ...layer... } ],
  "master": { ...master chain... }
}
```

## Parameter values that can move over time
Any field marked *(curve)* accepts:
- `440` - constant
- `[2000, 200]` - glide start -> end across the layer (frequencies glide exponentially)
- `[[0, 300], [0.4, 4000], [0.9, 500]]` - breakpoints `[seconds-from-layer-start, value]`

## Layer
| field | meaning |
|---|---|
| `type` | `tone`, `noise`, `fm`, `pluck`, `click` |
| `start` | seconds into the sound (default 0) |
| `duration` | seconds (required) |
| `gain` *(curve)* | 0-1ish linear level (default 0.8) |
| `pan` *(curve)* | -1 left ... 1 right; `[-0.6, 0.6]` = moves left to right |
| `envelope` | `{attack, hold, decay, sustain, release, shape:"exp"/"lin"}` or breakpoints `[[t, amp], ...]` |
| `filter` | `{type: lowpass/highpass/bandpass/notch, cutoff (curve, Hz), q, poles: 2/4}` |
| `filters` | list of extra filters applied after `filter` |
| `effects` | list, see below |
| `repeat` | `{count, interval, jitter, pitch_jitter (semitones), gain_jitter (0-1), pan_spread (0-1), accel}` - for steps, rain drops, typing, ticks. `accel` < 1 speeds up each repeat. |

Type-specific:
- **tone**: `wave` sine/square/saw/triangle, `freq` *(curve)*, `unison` (voices), `detune` (cents), `vibrato {rate, depth (semitones)}`
- **noise**: `color` white/pink/brown/blue/violet
- **fm**: `freq` *(curve)* carrier, `ratio` *(curve)* modulator ratio, `index` *(curve)* brightness. Integer ratios = musical/bell-ish, non-integer (1.41, 3.5) = metallic/clangy.
- **pluck**: `freq`, `decay` (0.99-0.999), `brightness` (0-1). Strings, twangs, wooden hits at low freq.
- **click**: `width` seconds of noise burst - transients, ticks, raindrops, keys.

## Effects (layer `effects` list)
- `{"type":"distortion","drive":3}` - grit, weight, loudness
- `{"type":"bitcrush","bits":6,"downsample":8}` - retro/8-bit/glitch
- `{"type":"tremolo","rate":8,"depth":0.5}` - pulsing, rumbling, helicopter-ish (rate/depth are curves)
- `{"type":"ringmod","freq":120}` - robotic, electric, alien
- `{"type":"gate","rate":30,"duty":0.4}` - stutter, crackle, chopped

## Master chain
`{"filter":{...}, "echo":{"time":0.25,"feedback":0.4,"repeats":4,"pingpong":true}, "reverb":{"time":1.5,"mix":0.25,"damping":6000,"predelay":0.01}, "width":1.3, "normalize":-1.0, "fade_in":0.002, "fade_out":0.02, "limit":true, "trim":true}`
- reverb `time` = room size (0.3 small room, 1.5 hall, 3+ cavern/cathedral); lower `damping` = darker/further away.
- `width` 0 = mono, >1 = wider stereo.

## Translating prompt words into parameters
| prompt says | do this |
|---|---|
| heavy, big, huge, cinematic | add a sine layer 30-80 Hz, distortion 1.5-3, longer reverb (2-3s), width 1.3 |
| small, tiny, cute | higher freqs (x2-x4), short decay (<0.15s), little/no reverb |
| sci-fi, futuristic, robotic | FM with non-integer ratio, ringmod, square waves, echo |
| retro, 8-bit, arcade, game | square/triangle waves, bitcrush, stepped notes (separate layers per note), no reverb |
| magical, dreamy, fairy | high sine chimes (2-6 kHz) scattered with random starts, long reverb (2s+, mix 0.35) |
| scary, horror, eerie | detuned low saws (unison 5, detune 30-50 cents), slow tremolo, dark reverb (damping 1500) |
| electric, shock | gated bandpassed noise + ringmod |
| wet, water, bubbles | sine with fast upward pitch blip (500 -> 1400 Hz in 80 ms), repeat with pitch_jitter |
| air, swish, fast movement | pink noise through a bandpass whose cutoff rises then falls, envelope peaking ~55% in, pan sweep |
| far away, muffled, next room | lowpass 600-1500 Hz on the master, more reverb mix, lower gain |
| metal, clang | FM ratio 1.41 or 3.5, index 5-10 falling to 0, long decay |
| wood, knock, thud | brown noise bandpass 150-400 Hz, decay < 0.1s |
| impact, hit, slam | short click + noise burst + falling sine 150 -> 40 Hz, all starting at once |
| build-up, tension, riser | everything rising: filter cutoff, pitch, tremolo rate, envelope ramp; end abruptly |
| fail, sad, deflate | falling pitch (sine/saw), slow-ish (0.6-1.5s) |
| success, win, unlock | rising major arpeggio (ratios 1, 5/4, 3/2, 2), triangle/square |

## Layering rule of thumb
Most good effects are 2-4 layers: **transient** (click/noise burst, first 10-30 ms) + **body** (tone/FM/filtered noise carrying the pitch) + **tail** (noise/reverb). Get each layer right on its own, then balance gains.

## Cue sheet (for `sequence` / `add-to-video`)
```json
{"cues": [
  {"at": 0.0, "preset": "whoosh", "seed": 3},
  {"at": 1.2, "preset": "impact", "length": 1.2, "gain_db": -3},
  {"at": 2.5, "recipe": "scifi_door.json"},
  {"at": 4.0, "file": "dog_bark.wav", "gain_db": -6}
]}
```
`recipe` may be a filename (relative to the cue sheet) or an inline recipe object. `file` can be any audio ffmpeg reads (e.g. output of `ai_sfx.py`).
