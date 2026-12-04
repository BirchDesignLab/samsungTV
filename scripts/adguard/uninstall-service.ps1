#Requires -RunAsAdministrator
# Undoes install-service.ps1: stops and removes the AdGuardHome service and the
# two firewall rules. Leaves tools\AdGuardHome (config, query log) in place.
# Set the TV's DNS back to automatic BEFORE running this, or the TV loses internet.
$ErrorActionPreference = 'Stop'
$root = Split-Path (Split-Path $PSScriptRoot)
$exe = Join-Path $root 'tools\AdGuardHome\AdGuardHome.exe'
if (Get-Service AdGuardHome -ErrorAction SilentlyContinue) { & $exe -s uninstall }
foreach ($proto in 'UDP', 'TCP') {
    Get-NetFirewallRule -DisplayName "AdGuard Home DNS (LAN) $proto" -ErrorAction SilentlyContinue | Remove-NetFirewallRule
}
'Service and firewall rules removed.'
