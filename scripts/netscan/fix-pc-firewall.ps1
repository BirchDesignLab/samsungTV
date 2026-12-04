#Requires -Version 5.1
<#
Firewall cleanup for this PC, from netscan/2026-11-17/report.md (findings P2 and P4).

  .\scripts\netscan\fix-pc-firewall.ps1                    dry run: lists what would change, changes nothing, no admin
  .\scripts\netscan\fix-pc-firewall.ps1 -Apply             makes the changes (elevated PowerShell)
  .\scripts\netscan\fix-pc-firewall.ps1 -Undo <undo.json>  puts every touched rule back (elevated)
  ... -Only Sharing,Stale                                  run only some sections

It never deletes a rule. It disables rules or narrows their profile, exports the whole firewall policy first
(restore with: netsh advfirewall import <file.wfw>) and writes an undo log. Only inbound allow rules are touched.

Sections
  Sharing   File and Printer Sharing + Network Discovery stop applying on the Public profile (the LAN is Public).
            The PC stops answering SMB/NetBIOS/WSD/SSDP/LLMNR from the LAN. Private (Tailscale) is left alone.
  Stale     Fixed-port rules for things no longer running, the any-port adguardhome rule (the two scoped
            "AdGuard Home DNS (LAN)" rules stay), and the sdb.exe rule (the debug bridge only connects outward).
  Missing   Allow rules whose program no longer exists on disk (uninstalled games and tools).
  DevTools  Any-port, any-address rules for interpreters and dev servers stop applying on Public. A server bound
            to 0.0.0.0 is then not reachable from the LAN until you add a one-port rule (pattern:
            scripts\brain\allow-brain.ps1). Private (Tailscale) access is kept.
#>
[CmdletBinding()]
param(
    [switch]$Apply,
    [string]$Undo,
    [ValidateSet('Sharing', 'Stale', 'Missing', 'DevTools')][string[]]$Only = @('Sharing', 'Stale', 'Missing', 'DevTools'),
    [string[]]$DevPrograms = @('python.exe', 'pythonw.exe', 'node.exe', 'code.exe', 'ollama.exe', 'mailpit.exe', 'com.docker.backend.exe'),
    [string[]]$StaleNames = @('solacePro server (TCP 3000)', 'Locally Uncensored Remote'),
    [string]$Alias = 'Ethernet',
    [string]$Out = (Join-Path $PSScriptRoot '..\..\netscan\firewall-fix')
)
$ErrorActionPreference = 'Stop'

function Test-Admin {
    $id = [Security.Principal.WindowsIdentity]::GetCurrent()
    (New-Object Security.Principal.WindowsPrincipal $id).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}
function Get-Leaf([string]$p) { if ($p -and $p -notin 'Any', 'System') { Split-Path $p -Leaf } else { '' } }

New-Item -ItemType Directory -Force $Out | Out-Null
$Out = (Resolve-Path $Out).Path
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'

if ($Undo) {
    if (-not (Test-Admin)) { throw 'Run -Undo from an elevated PowerShell.' }
    foreach ($c in (Get-Content -LiteralPath $Undo -Raw -Encoding UTF8 | ConvertFrom-Json)) {
        try {
            if ($c.Action -eq 'Disable') { Set-NetFirewallRule -Name $c.Id -Enabled True }
            else { Set-NetFirewallRule -Name $c.Id -Profile $c.OldProfile }
            "restored  $($c.DisplayName)"
        } catch { "FAILED    $($c.DisplayName): $($_.Exception.Message)" }
    }
    return
}

'Reading firewall rules...'
$rules = @(Get-NetFirewallRule -Direction Inbound -Action Allow -Enabled True)
$prog = @{}; Get-NetFirewallApplicationFilter -All | ForEach-Object { $prog[$_.InstanceID] = $_.Program }
# Port and address filters cannot be listed in bulk without admin, so they are fetched per rule, only where needed.
$portCache = @{}; $addrCache = @{}
function Get-Ports($r) { if (-not $portCache.ContainsKey($r.Name)) { $portCache[$r.Name] = $r | Get-NetFirewallPortFilter }; $portCache[$r.Name] }
function Get-Addrs($r) { if (-not $addrCache.ContainsKey($r.Name)) { $addrCache[$r.Name] = $r | Get-NetFirewallAddressFilter }; $addrCache[$r.Name] }

$plan = New-Object System.Collections.Generic.List[object]
$seen = @{}
function Add-Change($r, [string]$section, [string]$action, [string]$newProfile, [string]$why) {
    if ($seen.ContainsKey($r.Name)) { return }
    $seen[$r.Name] = $true
    $plan.Add([pscustomobject]@{
            Section = $section; Action = $action; DisplayName = $r.DisplayName; Program = $prog[$r.Name]
            Protocol = "$((Get-Ports $r).Protocol)"; LocalPort = ((Get-Ports $r).LocalPort -join ',')
            Remote = ((Get-Addrs $r).RemoteAddress -join ','); OldProfile = "$($r.Profile)"; NewProfile = $newProfile
            Why = $why; Id = $r.Name
        })
}

# Stop a rule applying on the Public profile: narrow it if it also covers other profiles, disable it if Public-only.
function Remove-Public($r, [string]$section, [string]$why) {
    $p = [int]$r.Profile
    if ($p -eq 0) { Add-Change $r $section 'SetProfile' 'Domain, Private' $why }
    elseif ($p -band 4) {
        $names = @(); if ($p -band 1) { $names += 'Domain' }; if ($p -band 2) { $names += 'Private' }
        if ($names.Count) { Add-Change $r $section 'SetProfile' ($names -join ', ') $why }
        else { Add-Change $r $section 'Disable' '' $why }
    }
}

# --- Sharing -------------------------------------------------------------------------------------------------
if ('Sharing' -in $Only) {
    $cat = "$((Get-NetConnectionProfile -InterfaceAlias $Alias).NetworkCategory)"
    if ($cat -ne 'Public') {
        Write-Warning "Adapter '$Alias' is in the $cat profile, not Public: Sharing section skipped."
    } else {
        foreach ($r in $rules | Where-Object { $_.DisplayGroup -like 'File and Printer Sharing*' -or $_.DisplayGroup -eq 'Network Discovery' }) {
            Remove-Public $r 'Sharing' 'sharing/discovery should not answer on a Public network'
        }
    }
}

# --- Stale ---------------------------------------------------------------------------------------------------
if ('Stale' -in $Only) {
    $scopedDns = @($rules | Where-Object { $_.DisplayName -like 'AdGuard Home DNS (LAN)*' }).Count
    if ($scopedDns -lt 2) { Write-Warning 'The scoped "AdGuard Home DNS (LAN)" rules are missing: leaving the broad adguardhome rule alone.' }
    foreach ($r in $rules) {
        $leaf = Get-Leaf $prog[$r.Name]
        if ($r.DisplayName -in $StaleNames) { Add-Change $r 'Stale' 'Disable' '' 'fixed port left open for something no longer running' }
        elseif ($leaf -eq 'sdb.exe') { Add-Change $r 'Stale' 'Disable' '' 'debug bridge only makes outbound connections to the TV' }
        elseif ($leaf -eq 'adguardhome.exe' -and $scopedDns -ge 2 -and $r.DisplayName -notlike 'AdGuard Home DNS (LAN)*' -and (Get-Ports $r).LocalPort -contains 'Any') {
            Add-Change $r 'Stale' 'Disable' '' 'any-port rule; the scoped DNS rules already cover port 53 from the LAN'
        }
    }
}

# --- Missing -------------------------------------------------------------------------------------------------
if ('Missing' -in $Only) {
    foreach ($r in $rules) {
        $p = $prog[$r.Name]
        if (-not $p -or $p -in 'Any', 'System') { continue }
        $path = [Environment]::ExpandEnvironmentVariables($p)
        if ($path -notmatch '^[A-Za-z]:\\' -or $path -match '\\WindowsApps\\') { continue }   # packaged apps: not checkable
        if (-not (Test-Path -LiteralPath $path.Substring(0, 3))) { continue }                  # drive not attached
        if (-not (Test-Path -LiteralPath $path)) { Add-Change $r 'Missing' 'Disable' '' 'program no longer exists at this path' }
    }
}

# --- DevTools ------------------------------------------------------------------------------------------------
if ('DevTools' -in $Only) {
    foreach ($r in $rules) {
        $leaf = Get-Leaf $prog[$r.Name]
        if ($leaf -and $leaf -in $DevPrograms -and (Get-Ports $r).LocalPort -contains 'Any' -and (Get-Addrs $r).RemoteAddress -contains 'Any') {
            Remove-Public $r 'DevTools' 'any port from any address: every server this program starts is reachable from the LAN'
        }
    }
}

# --- Report --------------------------------------------------------------------------------------------------
$planFile = Join-Path $Out "plan-$stamp.txt"
$plan | Sort-Object Section, DisplayName |
    Format-Table Section, Action, DisplayName, Protocol, LocalPort, Remote, OldProfile, NewProfile, Why, Program -AutoSize |
    Out-String -Width 400 | Set-Content -LiteralPath $planFile -Encoding UTF8
"{0}: {1} of {2} enabled inbound allow rules would change." -f $(if ($Apply) { 'APPLY' } else { 'DRY RUN' }), $plan.Count, $rules.Count
$plan | Group-Object Section, Action | Sort-Object Name | ForEach-Object { '  {0,-22} {1,4}' -f $_.Name, $_.Count }
"Full list: $planFile"
if (-not $Apply) { 'Nothing was changed. Re-run with -Apply from an elevated PowerShell to make these changes.'; return }

if (-not (Test-Admin)) { throw 'Run -Apply from an elevated PowerShell.' }
$backup = Join-Path $Out "firewall-backup-$stamp.wfw"
netsh advfirewall export "$backup" | Out-Null
if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $backup)) { throw 'Policy backup failed. Nothing was changed.' }
$done = New-Object System.Collections.Generic.List[object]
$undoFile = Join-Path $Out "undo-$stamp.json"
try {
    foreach ($c in $plan) {
        try {
            if ($c.Action -eq 'Disable') { Set-NetFirewallRule -Name $c.Id -Enabled False }
            else { Set-NetFirewallRule -Name $c.Id -Profile $c.NewProfile }
            $done.Add($c)
        } catch { Write-Warning "skipped '$($c.DisplayName)': $($_.Exception.Message)" }
    }
} finally {
    ConvertTo-Json -InputObject @($done) -Depth 4 | Set-Content -LiteralPath $undoFile -Encoding UTF8
}
"Changed $($done.Count) rules."
"Backup: $backup"
"Undo:   .\scripts\netscan\fix-pc-firewall.ps1 -Undo `"$undoFile`""
