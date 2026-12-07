param([Parameter(Mandatory)][string]$HomeDirectory,[int]$Port=8765)
Write-Output "Open http://127.0.0.1:$Port/device on this laptop."
& "$PSScriptRoot\python\python.exe" -m ila.device run $HomeDirectory --port $Port
exit $LASTEXITCODE
