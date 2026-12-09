param(
    [Parameter(Mandatory = $true)]
    [string]$Distribution,
    [string]$Command = "systemctl start ssh prometheus-node-exporter jalatantra-reverse-tunnel"
)

wsl.exe -d $Distribution -u root -- bash -lc $Command
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}

Write-Host "Keeping WSL distribution '$Distribution' alive. Press Ctrl+C to stop."
wsl.exe -d $Distribution -u root -- bash -lc 'exec sleep infinity'
exit $LASTEXITCODE
