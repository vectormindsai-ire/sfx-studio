---
name: sfx-generator
description: Generate sound effects from a text prompt fully in Python code - whooshes, impacts, risers, lasers, UI clicks, game sounds, ambiences, transitions - free and local, as WAV/MP3, and optionally mix them onto a video at given timestamps. Use whenever someone asks for a sound effect, SFX, foley, a game sound, a notification sound, transition sounds for a short/reel/TikTok, or wants sound effects added to a video.
---

# SFX Generator

Turns a description ("a heavy sci-fi door hissing open", "cute bubbly pop", "8-bit coin")
into audio by synthesis. You (Claude) are the sound designer: read the prompt, pick a preset
or write a JSON recipe of layers, render it, check it, deliver it.

Everything lives in `scripts/` next to this file (use the skill's base directory):
- `sfx.py` - the CLI (needs `numpy`, `scipy`; ffmpeg for mp3/video - found on PATH or via the `imageio-ffmpeg` pip package)
- `sfx_engine.py` - synth engine, `sfx_presets.py` - 30 presets
- `ai_sfx.py` - realistic AI text-to-audio with Stable Audio Open 1.0 (runs on 4 GB+ NVIDIA GPUs)
- `references/recipe-format.md` - recipe schema + a prompt-word -> parameter cheat sheet. **Read it before writing a custom recipe.**
- `references/ai-setup.md` - one-time setup for the AI model (Hugging Face account, PyTorch+CUDA, login) and prompt tips.
- `examples/` - a sample recipe and a sample `--batch` prompt file.
- Windows helpers at the root: `setup.bat` (one-click install into `sfx-env\` + HF login + check, logs to `setup-log.txt`),
  `ai-sfx.bat` / `sfx.bat` (run the scripts with that environment; `ai-sfx.bat` keeps the model in `models\`).

## Output format
Everything is written as **48 kHz / 24-bit stereo WAV** by default (the video standard - drops onto an edit timeline
without conversion). The AI model generates at 44.1 kHz and is resampled. Change with `--sample-rate 44100` / `--bits 16`
when a target needs it (e.g. some game engines or CD masters). MP3 output is 320 kbps. Higher rates (96 kHz) add nothing
audible here and platforms re-encode uploads anyway, so don't upscale.

## Two engines - pick per sound
| | Synth (`sfx.py`) | AI (`ai_sfx.py`) |
|---|---|---|
| best for | whooshes, risers, hits, UI, game/8-bit, sci-fi, magic, glitches, transitions | real-world sounds: animals, glass, doors, crowds, engines, water, footsteps on gravel, foley |
| speed | instant, any machine | ~a minute per sound on a 4 GB GPU, needs one-time setup |
| control | exact, editable recipe | prompt + seed; pick from variations |

When both could work, use the synth for stylised edit sounds and the AI for anything that should sound recorded.
Before the first AI run on a machine, run `python ai_sfx.py --check`; if it isn't READY, walk the user
through `references/ai-setup.md` (they do the account, the license click-through and typing the token themselves).
License: Stability AI Community License - commercial use (incl. monetised YouTube) is allowed for
individuals/organisations under USD $1M annual revenue. Mention this once if the user plans to monetise.

## Where to run
- Synth sounds: run in your own workspace shell when you have one (`pip install -r requirements.txt`), then send the files.
- AI sounds need the user's NVIDIA GPU, so they run on the user's Windows machine, not in a cloud or Linux VM shell.
  A device shell on their computer may be a Linux VM that can't see the GPU or run `.bat` files: use it to write files
  (prompt batches, cue sheets) into their project folder, then ask the user to double-click a small `.bat`
  that calls `ai-sfx.bat --batch ...` and tees output to a log you can read back. Terminals usually can't be typed into
  with computer control.
- Never ask for or handle the user's Hugging Face token; `setup.bat` lets them log in themselves.

## Workflow
1. **Interpret the prompt.** Note: what the sound is, size/weight, mood, length, style
   (realistic / cartoon / retro / cinematic), and where it's going (short video, game, app UI).
   Don't ask questions for a single sound - make a good guess and offer variations.
2. **Choose the source:**
   - A preset matches -> `python sfx.py preset NAME -o out.wav --variations 3` (`python sfx.py list` shows them; `--length 1.5` stretches).
   - Preset is close but not right -> `python sfx.py preset NAME --dump > my.json`, edit, render.
   - Nothing fits -> write a recipe JSON from scratch using the cheat sheet (transient + body + tail layers).
   - The sound should sound recorded (animals, glass breaking, car engines, crowds, doors, water, foley) -> `python ai_sfx.py "detailed prompt" -o name.wav --seconds 3 --variations 3`.
     Expand the user's words into a full prompt: source + action + material + space + "close-up, isolated, high quality"
     (e.g. "dog barks" -> "medium dog barking twice, close-up, outdoors, isolated, high quality").
     For many sounds at once write a batch JSON and use `--batch` (model loads once). If the AI isn't set up, give the best
     synthesized approximation and point to `references/ai-setup.md`.
3. **Render variations** (`--variations 3`, different seeds) so the user can pick.
4. **Check before delivering** - you can't hear it, so look:
   - the CLI prints duration / peak / RMS: peaks should be about -1 dBFS; an RMS under -35 dBFS usually means something is too quiet or mostly silence.
   - for custom recipes, plot a spectrogram (matplotlib `specgram`) and confirm the shape matches the intent
     (a whoosh should swell and fade, a riser should climb, an impact should be loud at t=0 then decay).
5. **Deliver** 48 kHz / 24-bit WAV (or MP3 if asked) and save the recipe JSON next to it, so tweaks are easy ("make it deeper" -> lower freqs, more sub, more reverb time).

## Sound effects for a video (shorts / reels)
1. Get timestamps: from the user, from the script/captions (e.g. faceless-shorts word timings: put a `whoosh` on each scene cut, `pop` when a caption/emoji appears, `impact`/`transition_hit` on reveals, `riser` ending on the big moment).
2. Write a cue sheet (`{"cues":[{"at":1.2,"preset":"whoosh","seed":3}, {"at":2.0,"recipe":"door.json"}, {"at":3.1,"file":"bark.wav","gain_db":-6}]}`).
3. `python sfx.py add-to-video in.mp4 cues.json -o out_sfx.mp4 --sfx-db -8`
   The video stream is copied; SFX are mixed under existing narration (`--voice-db` adjusts it).
   Keep SFX below the voice: -8 to -12 dB is a good start. Don't put an effect on every word - aim for one every 2-4 s at most.
   `python sfx.py sequence cues.json -o sfx_track.wav` makes a standalone SFX track instead.

## Quality tips
- Layer: a 10-30 ms click/noise transient makes almost anything punchier.
- Weight comes from 30-80 Hz sine + mild distortion; air from noise above 3 kHz.
- Use breakpoints for filter cutoff and pitch - movement is what makes synthetic sound alive.
- Use `repeat` with jitter for anything made of many small events (steps, rain, typing, sparkles).
- Short UI sounds: under 150 ms, no reverb. Cinematic hits: 1.5-3 s reverb tail.
