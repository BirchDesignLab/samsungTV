# No admin needed. Shows whether the DNS filter is up, what it has loaded,
# whether it blocks/allows the right names, and what the TV has been asking for.
#   -Refresh   force a blocklist download first
#   -TvIp      client to show queries for (default: the TV)
param([string]$LanIp = '192.168.1.88', [string]$TvIp = '192.168.1.77', [switch]$Refresh, [int]$Last = 40)
$api = 'http://127.0.0.1:3000/control'
try { $s = Invoke-RestMethod "$api/status" -TimeoutSec 5 }
catch { "AdGuard Home UI not answering on 127.0.0.1:3000: $($_.Exception.Message)"; exit 1 }
"AdGuard Home $($s.version)  running=$($s.running)  protection=$($s.protection_enabled)"

if ($Refresh) {
    $r = Invoke-RestMethod "$api/filtering/refresh" -Method Post -ContentType 'application/json' -Body '{"whitelist":false}'
    "Blocklists refreshed: $($r.updated) updated"
}
$f = Invoke-RestMethod "$api/filtering/status"
$f.filters | ForEach-Object { "  list: {0,-24} rules={1,-7} updated={2}" -f $_.name, $_.rules_count, $_.last_updated }
"  custom rules: $($f.user_rules.Count)"

''
'Resolution through the filter (0.0.0.0 = blocked):'
foreach ($n in 'tvx.adgrx.com', 'log-config.samsungacr.com', 'ads.samsungads.com', 'netflix.com', 'www.youtube.com') {
    try {
        $a = Resolve-DnsName $n -Server $LanIp -Type A -DnsOnly -ErrorAction Stop | Where-Object Type -eq A | Select-Object -First 1
        "  {0,-28} {1}" -f $n, $a.IPAddress
    } catch { "  {0,-28} ERROR {1}" -f $n, $_.Exception.Message }
}

''
$q = Invoke-RestMethod "$api/querylog?search=$TvIp&limit=500"
$rows = @($q.data | Where-Object { $_.client -eq $TvIp })
if (-not $rows) { "No queries from the TV ($TvIp) yet. Either its DNS is not set to $LanIp, or it is off."; exit 0 }
$blocked = @($rows | Where-Object { $_.reason -like 'Filtered*' })
"TV ($TvIp): $($rows.Count) recent queries, $($blocked.Count) blocked"
'Most-blocked names:'
$blocked | Group-Object { $_.question.name } | Sort-Object Count -Descending | Select-Object -First 15 |
    ForEach-Object { "  {0,4}  {1}" -f $_.Count, $_.Name }
"Last $Last queries:"
$rows | Select-Object -First $Last | ForEach-Object {
    "  {0}  {1,-9} {2}" -f ([datetime]$_.time).ToString('HH:mm:ss'), $(if ($_.reason -like 'Filtered*') { 'BLOCKED' } else { 'ok' }), $_.question.name
}
