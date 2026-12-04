# Downloads the latest official AdGuard Home release for Windows x64 from
# GitHub (AdguardTeam/AdGuardHome), verifies its SHA-256 against the release's
# checksums.txt, and unpacks it to tools\AdGuardHome. Installs nothing.
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$root = Split-Path (Split-Path $PSScriptRoot)
$dest = Join-Path $root 'tools'
$dl = Join-Path $dest 'download'
New-Item -ItemType Directory -Force $dl | Out-Null

$headers = @{ 'User-Agent' = 'adguard-fetch' }
$rel = Invoke-RestMethod 'https://api.github.com/repos/AdguardTeam/AdGuardHome/releases/latest' -Headers $headers
$name = 'AdGuardHome_windows_amd64.zip'
$zip = $rel.assets | Where-Object name -eq $name
$sums = $rel.assets | Where-Object name -eq 'checksums.txt'
if (-not $zip -or -not $sums) { throw "Release $($rel.tag_name) lacks $name or checksums.txt" }
"Release: $($rel.tag_name)  published $($rel.published_at)"
"File:    $name  $([math]::Round($zip.size/1MB,1)) MB"
"Source:  $($zip.browser_download_url)"

$zipPath = Join-Path $dl $name
Invoke-WebRequest $zip.browser_download_url -OutFile $zipPath -Headers $headers
$sumText = (Invoke-WebRequest $sums.browser_download_url -Headers $headers -UseBasicParsing).Content
if ($sumText -is [byte[]]) { $sumText = [Text.Encoding]::UTF8.GetString($sumText) }
$line = $sumText -split "`n" | Where-Object { $_ -match [regex]::Escape($name) + '\s*$' } | Select-Object -First 1
if (-not $line) { throw 'No checksum line for the zip' }
$expected = ($line -split '\s+')[0].ToLower()
$actual = (Get-FileHash $zipPath -Algorithm SHA256).Hash.ToLower()
if ($expected -ne $actual) { Remove-Item $zipPath; throw "SHA-256 mismatch: expected $expected got $actual" }
"SHA-256: $actual (matches checksums.txt)"

Expand-Archive $zipPath -DestinationPath $dest -Force
"Unpacked: $(Join-Path $dest 'AdGuardHome')"
& (Join-Path $dest 'AdGuardHome\AdGuardHome.exe') --version
