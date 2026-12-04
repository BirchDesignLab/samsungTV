#Requires -RunAsAdministrator
# Run once from an elevated PowerShell. Does exactly three things:
#   1. Copies config\AdGuardHome.yaml to tools\AdGuardHome\ (only if none is there yet).
#   2. Registers and starts the "AdGuardHome" Windows service (starts with Windows).
#   3. Adds two inbound firewall rules: DNS (UDP+TCP 53) to this PC's LAN address,
#      from the local subnet only, for AdGuardHome.exe only.
# Undo with uninstall-service.ps1.
param([string]$LanIp = '192.168.1.88')
$ErrorActionPreference = 'Stop'
$root = Split-Path (Split-Path $PSScriptRoot)
$agh = Join-Path $root 'tools\AdGuardHome'
$exe = Join-Path $agh 'AdGuardHome.exe'
if (-not (Test-Path $exe)) { throw 'AdGuardHome.exe missing. Run scripts\adguard\get-adguard.ps1 first.' }

$yaml = Join-Path $agh 'AdGuardHome.yaml'
if (-not (Test-Path $yaml)) {
    (Get-Content (Join-Path $root 'config\AdGuardHome.yaml') -Raw).Replace('192.168.1.88', $LanIp) |
        Set-Content $yaml -Encoding ascii -NoNewline
    "Config copied to $yaml"
} else { "Existing config kept: $yaml" }

if (Get-Service AdGuardHome -ErrorAction SilentlyContinue) {
    & $exe -s restart
} else {
    & $exe -s install
}

foreach ($proto in 'UDP', 'TCP') {
    $name = "AdGuard Home DNS (LAN) $proto"
    Get-NetFirewallRule -DisplayName $name -ErrorAction SilentlyContinue | Remove-NetFirewallRule
    New-NetFirewallRule -DisplayName $name -Direction Inbound -Action Allow -Protocol $proto `
        -LocalPort 53 -LocalAddress $LanIp -RemoteAddress LocalSubnet -Program $exe -Profile Any | Out-Null
    "Firewall rule added: $name"
}

Start-Sleep -Seconds 5
& (Join-Path $PSScriptRoot 'check-adguard.ps1') -LanIp $LanIp -Refresh
