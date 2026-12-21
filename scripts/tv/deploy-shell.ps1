# Package shell/ as a signed .wgt and install + launch it on the TV.
# Needs: Tizen CLI unpacked at ~\tizen-studio (see README), the "homeshell"
# signing profile (author cert password in secrets\tizen-author-password.txt),
# and the TV in Developer Mode with Host PC IP = this PC's LAN address.
#
# Usage:  .\scripts\tv\deploy-shell.ps1 [-TvIp 192.168.1.77] [-NoRun]
param([string]$TvIp = '192.168.1.77', [switch]$NoRun)
$ErrorActionPreference = 'Stop'
$root  = Resolve-Path "$PSScriptRoot\..\.."
$ts    = "$env:USERPROFILE\tizen-studio"
$tizen = "$ts\tools\ide\bin\tizen.bat"
$sdb   = "$ts\tools\sdb.exe"
$src   = "$root\build\wgt-src"
$appId = 'QuietHome0.Home'
$serial = "${TvIp}:26101"

# 1. Clean copy of the shell without mockups/renders (keeps the package small).
if (Test-Path $src) { Remove-Item -Recurse -Force $src }
New-Item -ItemType Directory -Force $src | Out-Null
Get-ChildItem "$root\shell" -Force | Where-Object { $_.Name -notin 'mockups', 'config.local.js' } |
    Copy-Item -Destination $src -Recurse -Force

# 2. Point the CLI at our signing profiles (idempotent), then package + sign.
cmd /c "`"$tizen`" cli-config `"profiles.path=$env:USERPROFILE\tizen-studio-data\profile\profiles.xml`"" | Out-Null
Get-ChildItem $src -Filter *.wgt | Remove-Item -Force
& $tizen package -t wgt -s homeshell -- $src
$wgt = Get-ChildItem $src -Filter *.wgt | Select-Object -First 1
if (-not $wgt) { throw 'Packaging produced no .wgt' }
New-Item -ItemType Directory -Force "$root\build" | Out-Null
Copy-Item $wgt.FullName "$root\build\Home.wgt" -Force
"Packaged: build\Home.wgt ($([math]::Round($wgt.Length / 1KB)) KB)"

# 3. Install on the TV and launch.
& $sdb connect $serial
& $tizen install -s $serial -n $wgt.Name -- $src
if (-not $NoRun) { & $tizen run -s $serial -p $appId }
