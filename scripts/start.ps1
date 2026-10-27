$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
if (-not (Test-Path 'dist/index.html') -or -not (Test-Path '.venv/Scripts/python.exe')) {
    throw 'Run .\scripts\setup.ps1 first.'
}
try { & "$PSScriptRoot/start-intelligence.ps1" } catch { Write-Host 'Optional local AI is not running. You can still edit, transcribe, and export; check Intelligence in Settings for setup.' }
Write-Host 'Cliploom: http://127.0.0.1:8765 (Ctrl+C to stop)'
& .venv/Scripts/python.exe -m uvicorn backend.app:app --host 127.0.0.1 --port 8765
