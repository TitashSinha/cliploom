param(
    [Parameter(Mandatory=$true)][string]$BaseUrl,
    [Parameter(Mandatory=$true)][string]$Model
)
$ErrorActionPreference = 'Stop'
$endpoint = $null
if (-not [Uri]::TryCreate($BaseUrl, [UriKind]::Absolute, [ref]$endpoint) -or $endpoint.Scheme -ne 'https' -or $endpoint.UserInfo -or $endpoint.Query -or $endpoint.Fragment) {
    throw 'Use your trusted provider HTTPS API base URL without credentials, query parameters, or fragments.'
}
$secret = Read-Host 'API key (masked; used only by this local server session)' -AsSecureString
$secretPointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secret)
$previousKey = $env:CLIPLOOM_API_KEY
$previousBase = $env:CLIPLOOM_API_BASE_URL
$previousModel = $env:CLIPLOOM_API_MODEL
try {
    $env:CLIPLOOM_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($secretPointer)
    $env:CLIPLOOM_API_BASE_URL = $BaseUrl
    $env:CLIPLOOM_API_MODEL = $Model
    Write-Host 'API analysis is configured. Cliploom still defaults to Local; API calls require your explicit selection in the studio.'
    & "$PSScriptRoot/start.ps1"
} finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($secretPointer)
    $secret.Dispose()
    $env:CLIPLOOM_API_KEY = $previousKey
    $env:CLIPLOOM_API_BASE_URL = $previousBase
    $env:CLIPLOOM_API_MODEL = $previousModel
}
