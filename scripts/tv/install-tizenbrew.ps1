# Installs TizenBrew (launcher for TizenTube, an ad-free YouTube client) on
# the TV. Owner's OK 2026-12-04. No admin needed.
#   1. downloads the pinned release .wgt from github.com/reisxd/TizenBrew
#      into tools\download\tizenbrew\ and checks its SHA-256 (from the
#      GitHub release API on 2026-12-04); a mismatch stops the script
#   2. installs it over the debug bridge, as released (-Resign: re-sign with
#      our "homeshell" profile first, if the TV refuses the released one)
# Needs: Tizen CLI at ~\tizen-studio, TV on, Developer Mode on, Host PC IP =
# this PC (192.168.1.88).
# AFTER install TizenBrew needs Host PC IP = 127.0.0.1 on the TV (Apps > 12345)
# and a reboot (hold power). Set it back to 192.168.1.88 before deploy-shell.ps1.
# Remove: TV Apps > Settings > TizenBrew > Delete.
param([string]$TvIp = '192.168.1.77', [switch]$Resign)
$ErrorActionPreference = 'Stop'
$tag  = 'v2.0.5'
$name = 'TizenBrewStandalone-Old.wgt'      # the build for Tizen 3-5.5 TVs
$sha  = '4ff4f1d7e400b13ab40e56d928c714e0a0858a818ada180f6c90719398503fbc'
$url  = "https://github.com/reisxd/TizenBrew/releases/download/$tag/$name"
$root = Resolve-Path "$PSScriptRoot\..\.."
$dir  = "$root\tools\download\tizenbrew"
$wgt  = "$dir\$name"
$ts    = "$env:USERPROFILE\tizen-studio"
$tizen = "$ts\tools\ide\bin\tizen.bat"
$sdb   = "$ts\tools\sdb.exe"
$serial = "${TvIp}:26101"

New-Item -ItemType Directory -Force $dir | Out-Null
if (-not (Test-Path $wgt)) { [Net.ServicePointManager]::SecurityProtocol = 'Tls12'; Invoke-WebRequest $url -OutFile $wgt -UseBasicParsing }
$got = (Get-FileHash $wgt -Algorithm SHA256).Hash.ToLower()
if ($got -ne $sha) { Remove-Item $wgt -Force; throw "SHA-256 mismatch for $name ($got). File deleted, nothing installed." }
"Verified $name $tag ($([math]::Round((Get-Item $wgt).Length / 1KB)) KB, SHA-256 ok)"

$target = $wgt
if ($Resign) {
    cmd /c "`"$tizen`" cli-config `"profiles.path=$env:USERPROFILE\tizen-studio-data\profile\profiles.xml`"" | Out-Null
    $out = "$dir\resigned"; New-Item -ItemType Directory -Force $out | Out-Null
    & $tizen package -t wgt -s homeshell -o $out -- $wgt
    $target = "$out\$name"
    if (-not (Test-Path $target)) { throw 'Re-signing produced no .wgt' }
}
& $sdb connect $serial
& $tizen install -s $serial -n (Split-Path $target -Leaf) -- (Split-Path $target)
''
'Next, on the TV: Apps > type 12345 > Host PC IP = 127.0.0.1 > OK, then hold the power button until it restarts. Open TizenBrew > TizenTube.'
