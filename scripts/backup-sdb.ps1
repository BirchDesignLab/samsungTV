# Second half of a TV snapshot: what the developer-mode debug bridge (sdb,
# port 26101) reports. Read-only queries through scripts/sdb-probe.py.
#   sdb-capability.txt  bridge capabilities (root off, platform version, ...)
#   sdb-applist.txt     every package on the TV, including system ones
#   sdb-info.txt        DUID and the sideload install path
# Needs Developer Mode on the TV with Host PC IP = this PC's LAN address.
# Existing files are kept unless -Force is given.
#
# Usage:  .\scripts\backup-sdb.ps1 -Ip 192.168.1.77 [-Out backup\2026-11-16] [-Force]
param(
    [Parameter(Mandatory)][string]$Ip,
    [string]$Out,
    [switch]$Force
)

if (-not $Out) { $Out = Join-Path $PSScriptRoot ('..\backup\{0}' -f (Get-Date -Format 'yyyy-MM-dd')) }
$probe = Join-Path $PSScriptRoot 'sdb-probe.py'

$jobs = [ordered]@{
    'sdb-capability.txt' = @('capability:')
    'sdb-applist.txt'    = @('shell:0 applist')
    'sdb-info.txt'       = @('shell:0 getduid', 'shell:0 getappinstallpath')
}

New-Item -ItemType Directory -Force $Out | Out-Null
foreach ($name in $jobs.Keys) {
    $target = Join-Path $Out $name
    if ((Test-Path $target) -and -not $Force) {
        "skip   $name (exists; -Force to overwrite)"
        continue
    }
    $services = $jobs[$name]
    $lines = @(python -u $probe $Ip $services)
    if ($LASTEXITCODE -ne 0 -or $lines.Count -eq 0 -or $lines[0] -notlike 'handshake: CNXN*') {
        "FAILED $name (exit $LASTEXITCODE) - nothing written"
        continue
    }
    $lines | Out-File -Encoding utf8 $target
    'wrote  {0} ({1} lines)' -f $name, $lines.Count
}
"-> $Out"
