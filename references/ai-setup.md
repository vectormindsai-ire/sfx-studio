# One-time setup: AI sound effects (Stable Audio Open) on a Windows laptop with an NVIDIA card

Takes about 20-30 minutes, mostly downloads (~3 GB of PyTorch + ~5 GB of model weights).
Works on 4 GB NVIDIA cards (e.g. RTX 3050 / 2050 laptop GPUs) - the script automatically
uses low-memory mode. A second AMD Radeon GPU is simply ignored; that's fine.

## 1. Hugging Face account + model access (in your browser)
1. Sign up free at https://huggingface.co/join and confirm your email.
2. Open https://huggingface.co/stabilityai/stable-audio-open-1.0 while logged in, read the
   license, fill in the short form and click **Agree**. Access is usually granted instantly.
3. Settings -> Access Tokens (https://huggingface.co/settings/tokens) -> **Create new token**,
   type **Read**, any name. Copy it. Treat it like a password: don't paste it into chats or files.

## 2. Python
- Install Python **3.12** from https://www.python.org/downloads/ - tick **"Add python.exe to PATH"**.
- Make sure the NVIDIA driver is recent: GeForce Experience / NVIDIA App -> Drivers, or nvidia.com.
  Check in PowerShell: `nvidia-smi` should list your RTX card.

## 3. Install (PowerShell, inside the folder that holds the skill's `scripts`)
```powershell
python -m venv sfx-env
.\sfx-env\Scripts\Activate.ps1          # if blocked: Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
pip install torch --index-url https://download.pytorch.org/whl/cu126
pip install diffusers transformers accelerate torchsde soundfile numpy scipy
```
If `nvidia-smi` shows a very new driver you can use `cu130` instead of `cu126`; the official
selector at https://pytorch.org/get-started/locally/ shows the current options.

## 4. Log in to Hugging Face
```powershell
hf auth login
```
Paste the Read token when asked (it won't show while you type). Answer `n` to the git-credential question.

## 5. Check everything
```powershell
python scripts\ai_sfx.py --check
```
Every line should say `[ok]` and the last line `READY`.

## 6. First sound
```powershell
python scripts\ai_sfx.py "a large wooden door creaking open slowly, old castle" -o door.wav --seconds 4 --variations 3
```
The first run downloads the model (~5 GB, once). After that, expect somewhere around a minute
per short sound on a 4 GB laptop GPU in low-memory mode (it varies by card). `--steps 50` is about
twice as fast for drafts; `--batch` loads the model once for many sounds, which saves a lot of time.

## Troubleshooting
| problem | fix |
|---|---|
| `No CUDA GPU visible` | CPU-only torch got installed: `pip uninstall torch` then step 3's torch line again |
| `out of memory` | shorter `--seconds`; `--vram sequential`; close Chrome/games (they use VRAM) |
| `401` / `403` / `gated` | not logged in (step 4) or didn't click Agree on the model page (step 1.2) |
| Laptop uses the AMD chip | NVIDIA Control Panel -> Manage 3D settings -> Program settings -> python.exe -> High-performance NVIDIA processor |
| very slow | plug the laptop in (GPUs throttle on battery); use Windows "Best performance" power mode |

## Writing good prompts (Stable Audio Open)
- Describe the **source, action, material, space**: "heavy metal chain dropped on concrete floor, warehouse echo".
- Add sound-design words it learned from Freesound tags: "close-up", "foley", "isolated", "one shot", "stereo", "high quality".
- For loops/ambience use `--no-trim --seconds 20`: "rain on a tin roof, steady, ambience loop".
- It's weak at speech, singing and specific melodies - those are blocked by the default negative prompt anyway.
- Generate 3 variations and pick; change `--seed` to explore more.
