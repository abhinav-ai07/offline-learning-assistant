param([Parameter(Mandatory)][string]$HomeDirectory,[string]$Enrollment,[switch]$Update)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$manifest = Get-Content -Raw -LiteralPath manifest.json | ConvertFrom-Json
foreach ($file in $manifest.hashes.PSObject.Properties) {
    if ((Get-FileHash -LiteralPath $file.Name -Algorithm SHA256).Hash -ne $file.Value) { throw "Integrity check failed for $($file.Name)" }
}
$server = Join-Path $PSScriptRoot '.ila/runtime/llama-server.exe'
& $server --version
if ($LASTEXITCODE -ne 0) {
    throw 'Local llama.cpp could not start. Verify the x64 kit and install the Microsoft Visual C++ x64 runtime from trusted offline media before retrying.'
}
$python = Join-Path $PSScriptRoot 'python/python.exe'
& $python -c "import fastapi, uvicorn, faster_whisper, sklearn, bcrypt, sounddevice, ila.device"
if ($LASTEXITCODE) { throw 'Dependency verification failed' }
if ($Update) {
    $configPath = Join-Path $HomeDirectory 'device.json'
    $config = Get-Content -Raw -LiteralPath $configPath | ConvertFrom-Json
    $config.models = "$PSScriptRoot\.ila\models"
    $temp = "$configPath.$([guid]::NewGuid()).tmp"
    [IO.File]::WriteAllText($temp, ($config | ConvertTo-Json -Depth 8))
    [IO.File]::Replace($temp,$configPath,"$configPath.$([guid]::NewGuid()).before-update")
} else {
    if (!$Enrollment) { throw 'Supply the enrollment JSON for this device' }
    $secret = Read-Host -Prompt 'New local portal password (8+ characters)' -AsSecureString
    $OutputEncoding = [Text.UTF8Encoding]::new($false)
    $address = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secret)
    try {
        [Runtime.InteropServices.Marshal]::PtrToStringBSTR($address) | & $python -m ila.device install $Enrollment $HomeDirectory "$PSScriptRoot\.ila\models" --password-stdin
    } finally {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($address)
    }
    if ($LASTEXITCODE) { throw 'Device installation failed' }
}
Write-Output "Start the device using start-device.ps1 from this kit."
