@echo off
cd /d "%~dp0"
echo This installs optional local vision dependencies and pulls the default language model.
echo The language model download is about 3.3 GB. Install Ollama first if it is missing.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\setup-intelligence.ps1" -PullModel
echo.
pause
