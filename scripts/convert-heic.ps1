# Convert an iPhone HEIC photo to JPG with ffmpeg.
# Two passes on purpose: ffmpeg assembles HEIC tiles with a complex filtergraph,
# and a -vf scale in the same command fails ("Simple and complex filtering
# cannot be used together"), so the resize is a second step.
#
# Usage:  .\scripts\convert-heic.ps1 -In photo.HEIC -Out photo.jpg [-Width 1800] [-Force]
param(
    [Parameter(Mandatory)][string]$In,
    [Parameter(Mandatory)][string]$Out,
    [int]$Width = 1800,
    [switch]$Force
)

if (-not (Test-Path -LiteralPath $In)) { throw "Input not found: $In" }
if ((Test-Path -LiteralPath $Out) -and -not $Force) { throw "Output exists (use -Force to overwrite): $Out" }

$outDir = Split-Path -Parent $Out
if ($outDir) { New-Item -ItemType Directory -Force $outDir | Out-Null }

# full-size intermediate, unique name, removed afterwards
$tmp = Join-Path ([IO.Path]::GetTempPath()) ('heic-full-{0}.jpg' -f [guid]::NewGuid().ToString('N'))
try {
    ffmpeg -hide_banner -loglevel error -y -i $In -frames:v 1 -update 1 -q:v 3 $tmp
    if ($LASTEXITCODE -ne 0) { throw "ffmpeg decode failed (exit $LASTEXITCODE)" }
    ffmpeg -hide_banner -loglevel error -y -i $tmp -vf "scale=${Width}:-2" -q:v 3 $Out
    if ($LASTEXITCODE -ne 0) { throw "ffmpeg resize failed (exit $LASTEXITCODE)" }
}
finally {
    if (Test-Path -LiteralPath $tmp) { Remove-Item -LiteralPath $tmp -Confirm:$false }
}

Get-Item -LiteralPath $Out | Select-Object FullName, Length
