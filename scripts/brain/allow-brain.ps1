#Requires -RunAsAdministrator
# Run once from an elevated PowerShell. Adds ONE inbound firewall rule so the TV
# (and only the TV) can reach the shell's helper on this PC: TCP 8787 to the
# PC's LAN address. Remove with:  .\allow-brain.ps1 -Remove
param([string]$LanIp = '192.168.1.88', [string]$TvIp = '192.168.1.77', [int]$Port = 8787, [switch]$Remove)
$name = 'TV shell brain (LAN)'
Get-NetFirewallRule -DisplayName $name -ErrorAction SilentlyContinue | Remove-NetFirewallRule
if ($Remove) { 'Firewall rule removed.'; return }
New-NetFirewallRule -DisplayName $name -Direction Inbound -Action Allow -Protocol TCP `
    -LocalPort $Port -LocalAddress $LanIp -RemoteAddress $TvIp -Profile Any | Out-Null
"Firewall rule added: $name (TCP $Port, from $TvIp only)"
"Start the helper for the TV with:  python brain\server.py --host $LanIp"
