# No admin needed. Sets how long AdGuard Home keeps the query log and the
# statistics. Default was 7 days, rolling; raised to 90 on 2026-11-22 so the
# TV's first week (from 11-16) is not dropped. Changes only the interval;
# every other field is sent back as read. Lengthening keeps existing entries;
# shortening deletes anything older than the new window.
#   -Days   retention in days (default 90)
param([int]$Days = 90)
$api = 'http://127.0.0.1:3000/control'
$ms = [int64]$Days * 86400000
foreach ($kind in 'querylog', 'stats') {
    try { $c = Invoke-RestMethod "$api/$kind/config" -TimeoutSec 10 }
    catch { "AdGuard Home UI not answering on 127.0.0.1:3000: $($_.Exception.Message)"; exit 1 }
    $before = $c.interval / 86400000
    $c.interval = $ms
    Invoke-RestMethod "$api/$kind/config/update" -Method Put -ContentType 'application/json' -Body ($c | ConvertTo-Json -Compress) -TimeoutSec 10 | Out-Null
    $after = (Invoke-RestMethod "$api/$kind/config" -TimeoutSec 10).interval / 86400000
    "{0,-9} {1} days -> {2} days" -f $kind, $before, $after
}
