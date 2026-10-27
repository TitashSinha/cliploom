param([switch]$PullModel, [string]$Model = 'qwen3.5:4b')
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
if (-not (Test-Path '.venv/Scripts/python.exe')) { throw 'Run Setup Cliploom.cmd first.' }
& .venv/Scripts/python.exe -m pip install -r requirements-intelligence.txt
if ($LASTEXITCODE -ne 0) { throw 'Optional intelligence dependencies could not be installed. Basic editing still works.' }
& .venv/Scripts/python.exe -m backend.setup_vision
if ($LASTEXITCODE -ne 0) { throw 'Vision model setup failed. Manual framing still works.' }
if ($PullModel) {
    if ($Model -notmatch '^[a-zA-Z0-9_.:/-]+$' -or $Model -match '(?i)cloud') { throw 'Choose an explicit local Ollama model name.' }
    & "$PSScriptRoot/start-intelligence.ps1"
    # Calling the local pull endpoint downloads model weights; it does not run paid inference.
    $body = @{ model=$Model; stream=$false } | ConvertTo-Json
    Write-Host "Downloading $Model to the local Ollama service. This can take several minutes."
    $result = Invoke-RestMethod 'http://127.0.0.1:11434/api/pull' -Method Post -ContentType 'application/json' -Body $body -TimeoutSec 3600
    if ($result.status -ne 'success') { throw 'Local language model download did not complete.' }
}
Write-Host 'Vision setup is complete. For local text analysis, start Ollama and install a local model.'
Write-Host 'To install the default model: .\scripts\setup-intelligence.ps1 -PullModel'
Write-Host 'Refresh Intelligence status in Cliploom Settings after setup.'
