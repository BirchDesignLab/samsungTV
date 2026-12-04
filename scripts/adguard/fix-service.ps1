# Run from an ELEVATED PowerShell. Fixes the DNS filter being down after a
# reboot (found 2026-12-03: the service died ~9 s into two boots, most likely
# because it starts before DHCP has given this PC 192.168.1.88, and nothing
# restarted it). Does three things to the AdGuardHome service only:
#   1. start type -> Automatic (Delayed Start)
#   2. restart on failure: after 30 s, 60 s, then every 2 min (counter resets daily)
#   3. start it now, then check that it answers and blocks
# Touches no blocklist, AdGuard setting, firewall rule, router or TV setting.
# Undo:  sc.exe config AdGuardHome start= auto
#        sc.exe failure AdGuardHome reset= 0 actions= ""
#        sc.exe failureflag AdGuardHome 0
param([string]$LanIp = '192.168.1.88')
$admin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $admin) { 'Not elevated. Open PowerShell with "Run as administrator" and run this again.'; exit 1 }
if (-not (Get-Service AdGuardHome -ErrorAction SilentlyContinue)) { 'Service AdGuardHome is not installed: run install-service.ps1 instead.'; exit 1 }
if (-not (Get-NetIPAddress -IPAddress $LanIp -ErrorAction SilentlyContinue)) { "This PC does not have $LanIp right now (lease changed?). Stopping: the filter binds to that address."; exit 1 }

'Before:'; sc.exe qc AdGuardHome | Select-String 'START_TYPE'; sc.exe qfailure AdGuardHome | Select-String 'RESET|RESTART'

sc.exe config AdGuardHome start= delayed-auto | Out-Null;                                         if ($LASTEXITCODE) { 'config failed'; exit 1 }
sc.exe failure AdGuardHome reset= 86400 actions= restart/30000/restart/60000/restart/120000 | Out-Null; if ($LASTEXITCODE) { 'failure actions failed'; exit 1 }
sc.exe failureflag AdGuardHome 1 | Out-Null   # also restart when it exits with an error code

'After:'; sc.exe qc AdGuardHome | Select-String 'START_TYPE'; sc.exe qfailure AdGuardHome | Select-String 'RESET|RESTART'

if ((Get-Service AdGuardHome).Status -ne 'Running') { Start-Service AdGuardHome }
Start-Sleep -Seconds 5
$svc = Get-Service AdGuardHome
"Service: $($svc.Status)"
if ($svc.Status -ne 'Running') {
    'Still not running. Last lines AdGuard Home wrote (if any):'
    Get-WinEvent -FilterHashtable @{LogName = 'Application'; StartTime = (Get-Date).AddMinutes(-5) } -ErrorAction SilentlyContinue |
        Where-Object { $_.ProviderName -match 'AdGuard' } | Select-Object -First 10 | ForEach-Object { "  $($_.TimeCreated)  $($_.Message)" }
    "Try by hand to see the error:  & '$PSScriptRoot\..\..\tools\AdGuardHome\AdGuardHome.exe' --no-check-update -v"
    exit 1
}
''
& "$PSScriptRoot\diagnose.ps1" -LanIp $LanIp
''
'Left for you:'
"  - TV: Settings > General > Network > Network Status > IP Settings > DNS = $LanIp (manual)."
"  - Gateway (192.168.1.254): reserve $LanIp for this PC so the address never changes."
