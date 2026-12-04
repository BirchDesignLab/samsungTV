# Print a readable summary of one TV snapshot (made by backup-tv.py and
# backup-sdb.ps1). Reads local files only.
#
# Usage:  .\scripts\summarize-backup.ps1 [-Dir backup\2026-11-16]
#         (no -Dir = newest folder under backup\)
param(
    [string]$Dir
)

if (-not $Dir) {
    $root = Join-Path $PSScriptRoot '..\backup'
    $latest = Get-ChildItem -Directory $root | Sort-Object Name | Select-Object -Last 1
    if (-not $latest) { throw "No snapshots under $root" }
    $Dir = $latest.FullName
}
"snapshot: $Dir"

function Read-Json($name) {
    $path = Join-Path $Dir $name
    if (-not (Test-Path $path)) { return $null }
    Get-Content $path -Raw -Encoding UTF8 | ConvertFrom-Json
}

'--- device'
$info = Read-Json 'device-info.json'
if ($info) {
    $info.device |
        Select-Object modelName, model, OS, ip, networkType, resolution, developerMode, developerIP, wifiMac |
        Format-List
}

'--- apps in the Apps screen'
$installed = Read-Json 'apps-installed.json'
$detail = Read-Json 'apps-detail.json'
if ($installed) {
    $installed.data | ForEach-Object {
        $d = $null
        if ($detail) { $d = $detail.($_.appId) }
        [pscustomobject]@{ Name = $_.name; AppId = $_.appId; Type = $_.app_type; Version = $d.version; Running = $d.running }
    } | Sort-Object Name | Format-Table -AutoSize
}

# not $home: that name is PowerShell's read-only home-directory variable
$homeBar = Read-Json 'apps-home.json'
if ($homeBar) {
    '--- Smart Hub home bar'
    $homeBar.data | ForEach-Object {
        $rows = 0
        $tiles = 0
        if ($_.accelerators) {
            $rows = @($_.accelerators).Count
            $tiles = ($_.accelerators | ForEach-Object { @($_.appDatas).Count } | Measure-Object -Sum).Sum
        }
        [pscustomobject]@{ Pos = $_.position; Name = $_.name; AppId = $_.appId; Rows = $rows; Tiles = $tiles }
    } | Format-Table -AutoSize

    '--- home feed rows (app, row title, tiles)'
    $homeBar.data | Where-Object { $_.accelerators } | ForEach-Object {
        $app = $_.name
        $_.accelerators | ForEach-Object { '{0,-16} {1,-34} {2}' -f $app, $_.title, @($_.appDatas).Count }
    }

    ''
    '--- one deep-link sample per app (app | target app id | payload)'
    $homeBar.data | Where-Object { $_.accelerators } | ForEach-Object {
        $app = $_.name
        $tile = $_.accelerators | ForEach-Object { $_.appDatas } | Select-Object -First 1
        if ($tile) {
            $payload = [string]$tile.action_play_url
            if ($payload.Length -gt 160) { $payload = $payload.Substring(0, 160) + '...' }
            '{0} | {1} | {2}' -f $app, $tile.appId, $payload
        }
    }
}

$applist = Join-Path $Dir 'sdb-applist.txt'
if (Test-Path $applist) {
    ''
    '--- system packages'
    # entry lines look like:  'Name'   'app.id'
    $entries = @(Select-String -Path $applist -Encoding UTF8 -Pattern "^\s*'.*'\s+'[^']+'\s*$")
    "total packages: $($entries.Count)"
    'ad / tracking-looking by name:'
    $entries |
        Where-Object { $_.Line -match 'acr-|analytic|ADPlayer|ADAgent|advertise|canalysis|content-grab' } |
        ForEach-Object { '  ' + $_.Line.Trim() }
}

$ports = Read-Json 'open-ports.json'
if ($ports) {
    ''
    '--- open TCP ports'
    $ports.open.PSObject.Properties | ForEach-Object {
        $probe = $_.Value.http
        if (-not $probe) { $probe = $_.Value.https }
        [pscustomobject]@{ Port = [int]$_.Name; Status = $probe.status; Server = $probe.server }
    } | Sort-Object Port | Format-Table -AutoSize
}
