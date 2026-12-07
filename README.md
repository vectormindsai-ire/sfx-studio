# sfx-studio

The `sfx-generator` Claude skill. Generate sound effects from a text prompt — fully in Python, free, on your own computer.
Built as a [Claude skill](https://docs.claude.com/en/docs/agents-and-tools/agent-skills/overview):
describe a sound ("a heavy sci-fi door hissing open") and Claude designs it, renders it and
can lay it onto your video. Works great alongside faceless-shorts style video pipelines.

All output is **48 kHz / 24-bit stereo WAV** by default (the standard for video), or 320 kbps MP3.

Two engines:

| | **Synth** (`scripts/sfx.py`) | **AI** (`scripts/ai_sfx.py`) |
|---|---|---|
| How | procedural synthesis from a JSON "recipe" of layers | [Stable Audio Open 1.0](https://huggingface.co/stabilityai/stable-audio-open-1.0) text-to-audio |
| Best for | whooshes, risers, impacts, transitions, UI clicks, 8-bit/game, sci-fi, magic, glitches | real-world sounds: animals, glass, doors, crowds, rain, engines, foley |
| Needs | Python + numpy + scipy, any machine | NVIDIA GPU (4 GB+ works), free Hugging Face account |
| Speed | instant | ~a minute per sound on a laptop RTX 3050 |

## Quick start (synth, any OS)

```bash
pip install -r requirements.txt
python scripts/sfx.py list                                   # 30 presets
python scripts/sfx.py preset whoosh -o whoosh.wav --variations 3
python scripts/sfx.py preset transition_hit -o hit.mp3
python scripts/sfx.py render examples/scifi-door.recipe.json -o door.wav
```

Presets: whoosh, swoosh_fast, riser, downer, impact, explosion, laser, zap, coin, powerup, jump,
ui_click, pop, ding, error_buzz, heartbeat, footsteps, rain, wind, thunder, glitch, typing,
camera_shutter, sub_drop, magic_sparkle, alarm, clock_tick, bubbles, knock, transition_hit.

Custom sounds are JSON recipes — layers of tones / noise / FM / plucks / clicks, shaped by
envelopes, sweeping filters and effects (distortion, bitcrush, tremolo, ring-mod, gate, echo, reverb).
See [`references/recipe-format.md`](references/recipe-format.md).

## AI sounds (Stable Audio Open)

**Windows + NVIDIA:** double-click `setup.bat`. It creates a Python environment in `sfx-env\`,
installs PyTorch with CUDA and the AI libraries, logs you in to Hugging Face, and runs a check.
Full walkthrough and troubleshooting: [`references/ai-setup.md`](references/ai-setup.md).

Before running it: create a free Hugging Face account and click **Agree** on the
[model page](https://huggingface.co/stabilityai/stable-audio-open-1.0).

```bat
ai-sfx.bat "glass bottle shattering on a concrete floor, close-up, isolated, high quality" -o sounds\glass.wav --seconds 3 --variations 3
ai-sfx.bat --batch examples\realistic-prompts.json
```

Other OSes: `pip install -r requirements-ai.txt` (install a CUDA build of torch first), `hf auth login`,
then `python scripts/ai_sfx.py --check`. The model (~5 GB) downloads on first use; `ai-sfx.bat`
keeps it in `models\` next to the scripts.

## Sound effects on a video

```json
{"cues": [
  {"at": 0.0, "preset": "whoosh", "seed": 3},
  {"at": 1.2, "preset": "impact", "gain_db": -3},
  {"at": 2.5, "recipe": "examples/scifi-door.recipe.json"},
  {"at": 4.0, "file": "sounds/glass.wav", "gain_db": -6}
]}
```

```bash
python scripts/sfx.py add-to-video my_short.mp4 cues.json -o my_short_sfx.mp4 --sfx-db -8
python scripts/sfx.py sequence cues.json -o sfx_track.wav      # standalone track instead
```

The video stream is copied untouched; effects are mixed under the existing narration.
ffmpeg is found on PATH or via the bundled `imageio-ffmpeg` package.

## Using it as a Claude skill

The repository root is the skill (it contains `SKILL.md`). Either:

- **Claude Code:** clone into your skills folder:
  `git clone https://github.com/vectormindsai-ire/sfx-studio ~/.claude/skills/sfx-generator`
- **Claude app:** download the repo as a ZIP and upload it under Settings → Capabilities → Skills
  (where your plan/organization allows custom skills).

Then just ask: *"make me a cartoonish boing sound"*, *"add whooshes on every scene cut in this short"*.

## Licenses

- This code: MIT — see [LICENSE](LICENSE).
- Sounds made with the synth engine are yours.
- Stable Audio Open 1.0 weights are **not** included and are covered by the
  [Stability AI Community License](https://stability.ai/license): free for research, non-commercial use,
  and commercial use by individuals/organizations under USD $1M annual revenue. Check the current
  terms yourself before monetising.
