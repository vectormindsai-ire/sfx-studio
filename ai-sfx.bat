@echo off
set "HF_HUB_CACHE=%~dp0models"
"%~dp0sfx-env\Scripts\python.exe" "%~dp0scripts\ai_sfx.py" %*
