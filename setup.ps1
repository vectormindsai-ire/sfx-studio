# sfx-generator one-time Windows setup: Python env + PyTorch (CUDA) + Stable Audio Open access
$ErrorActionPreference = "Continue"
Set-Location $PSScriptRoot
Start-Transcript -Path "$PSScriptRoot\setup-log.txt" -Force | Out-Null
$env:HF_HUB_CACHE = "$PSScriptRoot\models"   # keep the ~5 GB model on F:, not C:

function Step($t) { Write-Host "`n==== $t ====" -ForegroundColor Cyan }

Step "1/6 NVIDIA card"
if (Get-Command nvidia-smi -ErrorAction SilentlyContinue) {
    nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv
} else { Write-Host "nvidia-smi not found - update the NVIDIA driver (NVIDIA App / nvidia.com) if the check below fails." -ForegroundColor Yellow }

Step "2/6 Python"
$py = $null
foreach ($v in @("-3.12", "-3.13", "-3.11", "-3")) {
    if (Get-Command py -ErrorAction SilentlyContinue) {
        $out = cmd /c "py $v -c `"import sys;print(sys.version_info[:2]>=(3,10))`" 2>nul"
        if ($out -eq "True") { $py = @("py", $v); break }
    }
}
if (-not $py -and (Get-Command python -ErrorAction SilentlyContinue)) {
    $out = cmd /c "python -c `"import sys;print(sys.version_info[:2]>=(3,10))`" 2>nul"
    if ($out -eq "True") { $py = @("python", "-u") }
}
if (-not $py) {
    Write-Host "Python 3.10+ not found. Installing Python 3.12 with winget (answer any prompts)..." -ForegroundColor Yellow
    winget install -e --id Python.Python.3.12
    Write-Host "`nPython installed. CLOSE this window and double-click setup.bat again to continue." -ForegroundColor Green
    Stop-Transcript | Out-Null; Read-Host "Press Enter to close"; exit
}
Write-Host "Using: $($py -join ' ')"; & $py[0] $py[1] --version

Step "3/6 Virtual environment (sfx-env)"
if (-not (Test-Path "sfx-env\Scripts\python.exe")) { & $py[0] $py[1] -m venv sfx-env }
$vpy = "$PSScriptRoot\sfx-env\Scripts\python.exe"
& $vpy -m pip install --upgrade pip --quiet

Step "4/6 PyTorch with CUDA (~3 GB download, be patient)"
& $vpy -c "import sys,importlib.util as u;sys.exit(0 if u.find_spec('torch') and __import__('torch').cuda.is_available() else 1)"
if ($LASTEXITCODE -ne 0) {
    & $vpy -m pip install torch --index-url https://download.pytorch.org/whl/cu126
} else { Write-Host "already installed with CUDA" }
& $vpy -c "import torch;print('torch',torch.__version__,'| CUDA available:',torch.cuda.is_available(),'|',torch.cuda.get_device_name(0) if torch.cuda.is_available() else '')"

Step "5/6 Audio + AI libraries"
& $vpy -m pip install diffusers transformers accelerate torchsde soundfile numpy scipy huggingface_hub --quiet
& $vpy -m pip install imageio-ffmpeg --quiet   # bundled ffmpeg, no admin needed
& $vpy -c "import imageio_ffmpeg;print('ffmpeg:',imageio_ffmpeg.get_ffmpeg_exe())"

Step "6/6 Hugging Face login"
& $vpy -c "from huggingface_hub import get_token;import sys;sys.exit(0 if get_token() else 1)"
if ($LASTEXITCODE -ne 0) {
    Write-Host "Paste your Hugging Face READ token when asked (it stays hidden while you paste - just press Enter)." -ForegroundColor Green
    Write-Host "If asked 'Add token as git credential?' answer n." -ForegroundColor Green
    & "$PSScriptRoot\sfx-env\Scripts\hf.exe" auth login
} else { Write-Host "already logged in" }

Step "Final check"
& $vpy scripts\ai_sfx.py --check
Stop-Transcript | Out-Null
Write-Host "`nDone. If the check above says READY you can make sounds:  ai-sfx.bat ""dog barking"" -o sounds\dog.wav" -ForegroundColor Green
Read-Host "Press Enter to close"
