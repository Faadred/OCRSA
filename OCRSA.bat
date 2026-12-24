@echo off
rem OCRSA desktop app. First time: run  . .\env.ps1 -Setup  in PowerShell (creates .venv).
cd /d "%~dp0"
set "PYTHONIOENCODING=utf-8"
set "HF_HOME=%~dp0models\hf"
if not exist ".venv\Scripts\pythonw.exe" (
  echo The app isn't set up yet. In PowerShell, in this folder, run:  . .\env.ps1 -Setup
  pause
  exit /b 1
)
start "" ".venv\Scripts\pythonw.exe" -m ocrsa.ui.app %*
