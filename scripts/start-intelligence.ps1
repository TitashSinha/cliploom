param([string]$OllamaPath = '')
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path $PSScriptRoot -Parent
try {
    $version = Invoke-RestMethod 'http://127.0.0.1:11434/api/version' -TimeoutSec 2
    if ($version.version) { Write-Host 'Local Ollama is already running on port 11434.'; return }
} catch { }
$portableRoot = Join-Path (Split-Path $projectRoot -Parent) 'cliploom-runtime'
if (-not $OllamaPath) {
    $installedCommand = Get-Command ollama -ErrorAction SilentlyContinue
    if ($installedCommand) { $OllamaPath = $installedCommand.Source }
    elseif (Test-Path (Join-Path $portableRoot 'ollama/ollama.exe')) { $OllamaPath = Join-Path $portableRoot 'ollama/ollama.exe' }
    elseif (Test-Path (Join-Path $env:LOCALAPPDATA 'Programs/Ollama/ollama.exe')) { $OllamaPath = Join-Path $env:LOCALAPPDATA 'Programs/Ollama/ollama.exe' }
}
if (-not $OllamaPath -or -not (Test-Path -LiteralPath $OllamaPath)) {
    throw 'Install Ollama from https://ollama.com/download/windows or supply -OllamaPath to its executable.'
}
$env:OLLAMA_HOST = '127.0.0.1:11434'
$env:OLLAMA_NO_CLOUD = '1'
if (-not $env:OLLAMA_MODELS -and $OllamaPath.StartsWith($portableRoot, [StringComparison]::OrdinalIgnoreCase)) {
    $env:OLLAMA_MODELS = Join-Path $portableRoot 'ollama-models'
}
$logDirectory = Join-Path $projectRoot 'data'
New-Item -ItemType Directory -Force $logDirectory | Out-Null
$server = Start-Process -FilePath $OllamaPath -ArgumentList @('serve') -WindowStyle Hidden -WorkingDirectory $projectRoot -RedirectStandardOutput (Join-Path $logDirectory 'ollama.log') -RedirectStandardError (Join-Path $logDirectory 'ollama-error.log') -PassThru
for ($attempt=0; $attempt -lt 20; $attempt++) {
    Start-Sleep -Milliseconds 500
    if ($server.HasExited) { throw 'Ollama exited before becoming ready. Check data/ollama-error.log.' }
    try { $version = Invoke-RestMethod 'http://127.0.0.1:11434/api/version' -TimeoutSec 1; if ($version.version) { Write-Host "Local-only Ollama is ready (process $($server.Id))."; return } } catch { }
}
throw 'Ollama has not become ready yet. Check data/ollama-error.log before retrying.'
