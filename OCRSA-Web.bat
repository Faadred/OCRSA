@echo off
rem Launch the modern OCRSA Web UI (works solo on a laptop or shared on an office LAN with --lan).
cd /d "%~dp0"
set "PYTHONIOENCODING=utf-8"
set "HF_HOME=%~dp0models\hf"
if not exist ".venv\Scripts\python.exe" (
  echo The app isn't set up yet. In PowerShell, in this folder, run:  . .\env.ps1 -Setup
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m ocrsa web %*
