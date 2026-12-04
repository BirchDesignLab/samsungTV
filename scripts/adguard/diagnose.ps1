# Read-only. No admin needed (run elevated to also read AdGuard Home's own
# files). Answers "why does the TV still show ads / why no blocked requests":
#   1 service + port 53   2 query log + stats   3 is the TV there
#   4 other DNS paths     5 blocklists
# Written 2026-12-03 after the service was found stopped since 12-01 20:22
# (crashed ~9 s into boot, twice; no restart-on-failure configured).
# Changes nothing. Sends a few DNS lookups to this PC and pings the TV.
param([string]$LanIp = '192.168.1.88', [string]$TvIp = '192.168.1.77', [string]$TvMac)
# TV MAC: taken from the newest snapshot (backup\ is not in git) unless given.
if (-not $TvMac) {
    $di = Get-ChildItem (Join-Path $PSScriptRoot '..\..\backup\*\device-info.json') -ErrorAction SilentlyContinue | Sort-Object FullName | Select-Object -Last 1
    if ($di -and ((Get-Content $di.FullName -Raw) -match '"wifiMac"\s*:\s*"([0-9A-Fa-f:]{17})"')) { $TvMac = $Matches[1].ToUpper() -replace ':', '-' }
}
$api = 'http://127.0.0.1:3000/control'
$ErrorActionPreference = 'SilentlyContinue'

'== 1. Service and port 53'
$svc = Get-CimInstance Win32_Service -Filter "Name='AdGuardHome'"
if (-not $svc) { '  service AdGuardHome: NOT INSTALLED' }
else { "  service: $($svc.State)  start=$($svc.StartMode)  delayed=$($svc.DelayedAutoStart)  lastExit=$($svc.ExitCode)" }
$udp = @(Get-NetUDPEndpoint -LocalPort 53)
$tcp = @(Get-NetTCPConnection -State Listen -LocalPort 53)
"  listening on 53: udp=[$(($udp.LocalAddress | Sort-Object -Unique) -join ', ')] tcp=[$(($tcp.LocalAddress | Sort-Object -Unique) -join ', ')]"
"  this PC has ${LanIp}: $([bool](Get-NetIPAddress -IPAddress $LanIp))   last boot: $((Get-CimInstance Win32_OperatingSystem).LastBootUpTime)"
'  service events (System log):'
Get-WinEvent -FilterHashtable @{LogName = 'System'; ProviderName = 'Service Control Manager'; StartTime = (Get-Date).AddDays(-30) } |
    Where-Object { $_.Message -match 'AdGuard' } | Sort-Object TimeCreated |
    ForEach-Object { "    {0:MM-dd HH:mm:ss}  {1}  {2}" -f $_.TimeCreated, $_.Id, (($_.Message -split "`r?`n")[0]) }
'  boots (6005) in the same window:'
Get-WinEvent -FilterHashtable @{LogName = 'System'; Id = 6005; StartTime = (Get-Date).AddDays(-30) } | Sort-Object TimeCreated |
    ForEach-Object { "    {0:MM-dd HH:mm:ss}" -f $_.TimeCreated }
'  failure actions:'; (sc.exe qfailure AdGuardHome) | Select-Object -Skip 2 | ForEach-Object { "    $_" }

''
'== 2. Query log and stats'
$up = $false
try { $s = Invoke-RestMethod "$api/status" -TimeoutSec 5 -ErrorAction Stop; $up = $true } catch { "  API not answering on 127.0.0.1:3000 (service down): no live stats." }
if ($up) {
    "  AdGuard Home $($s.version) running=$($s.running) protection=$($s.protection_enabled)"
    $st = Invoke-RestMethod "$api/stats"
    "  stats window: queries=$($st.num_dns_queries) blocked=$($st.num_blocked_filtering)"
    '  top clients:'; $st.top_clients | Select-Object -First 5 | ForEach-Object { $_.PSObject.Properties | ForEach-Object { "    $($_.Name)  $($_.Value)" } }
    foreach ($h in 24, 168) {
        $since = (Get-Date).AddHours(-$h); $rows = @(); $older = $null
        do {
            $u = "$api/querylog?search=$TvIp&limit=1000" + $(if ($older) { "&older_than=$older" })
            $q = Invoke-RestMethod $u; $page = @($q.data | Where-Object { $_.client -eq $TvIp -and [datetime]$_.time -ge $since })
            $rows += $page; $older = $q.oldest
        } while ($page.Count -and $q.data.Count -eq 1000)
        $b = @($rows | Where-Object { $_.reason -like 'Filtered*' }).Count
        "  TV last ${h}h: queries=$($rows.Count) blocked=$b"
    }
    $n = (Invoke-RestMethod "$api/querylog?search=$TvIp&limit=1").data | Select-Object -First 1
    "  newest TV entry: $($n.time)  $($n.question.name)  $($n.reason)"
}
$dir = Join-Path $PSScriptRoot '..\..\tools\AdGuardHome\data'
$files = Get-ChildItem $dir -ErrorAction SilentlyContinue
if ($files) { '  files on disk:'; $files | ForEach-Object { "    {0,-18} {1,10}  {2:MM-dd HH:mm}" -f $_.Name, $_.Length, $_.LastWriteTime } }
else { '  data folder not readable (Administrators only): rerun elevated to see querylog.json size/time.' }

''
'== 3. The TV'
$null = Test-Connection $TvIp -Count 1
$nb = Get-NetNeighbor -IPAddress $TvIp
"  $TvIp  mac=$($nb.LinkLayerAddress)  state=$($nb.State)  expected mac=$TvMac  match=$($nb.LinkLayerAddress -eq $TvMac)"
$other = Get-NetNeighbor -AddressFamily IPv4 | Where-Object { $_.LinkLayerAddress -eq $TvMac -and $_.IPAddress -ne $TvIp }
if ($other) { "  TV MAC also seen at: $($other.IPAddress -join ', ')" }
try { $d = (Invoke-RestMethod "http://${TvIp}:8001/api/v2/" -TimeoutSec 4 -ErrorAction Stop).device; "  LAN API: $($d.modelName) power=$($d.PowerState) ip=$($d.ip)" }
catch { '  LAN API :8001 not answering (TV in standby or off).' }
'  The TV''s own DNS setting cannot be read from here: Settings > General > Network > Network Status > IP Settings.'

''
'== 4. Other DNS paths'
"  DNS this PC got from the gateway (what DHCP hands every device):"
Get-DnsClientServerAddress -InterfaceAlias Ethernet | ForEach-Object { "    $(if ($_.AddressFamily -eq 2) {'IPv4'} else {'IPv6'}): $(if ($_.ServerAddresses) { $_.ServerAddresses -join ', ' } else { '(none)' })" }
"  IPv6 on this LAN: $(@(Get-NetIPAddress -AddressFamily IPv6 -InterfaceAlias Ethernet | Where-Object { $_.IPAddress -notlike 'fe80*' }).Count) global address(es) on Ethernet"
'  Does the filter answer on the LAN address?'
foreach ($n in 'ads.samsungads.com', 'tvx.adgrx.com', 'log-config.samsungacr.com', 'www.youtube.com') {
    try { $a = Resolve-DnsName $n -Server $LanIp -Type A -DnsOnly -QuickTimeout -ErrorAction Stop | Where-Object Type -eq A | Select-Object -First 1; "    {0,-28} {1}" -f $n, $a.IPAddress }
    catch { "    {0,-28} NO ANSWER ({1})" -f $n, $_.Exception.Message }
}
'  Same names via the gateway (what the TV gets on automatic DNS):'
foreach ($n in 'ads.samsungads.com', 'tvx.adgrx.com') {
    try { $a = Resolve-DnsName $n -Server 192.168.1.254 -Type A -DnsOnly -QuickTimeout -ErrorAction Stop | Where-Object Type -eq A | Select-Object -First 1; "    {0,-28} {1}" -f $n, $a.IPAddress }
    catch { "    {0,-28} no answer" -f $n }
}

''
'== 5. Blocklists'
if ($up) {
    $f = Invoke-RestMethod "$api/filtering/status"
    "  filtering enabled=$($f.enabled) update interval=$($f.interval)h"
    $f.filters | ForEach-Object { "    {0,-24} on={1} rules={2,-7} updated={3}" -f $_.name, $_.enabled, $_.rules_count, $_.last_updated }
    "    custom rules: $($f.user_rules.Count)"
} else {
    '  API down. Starting config (config\AdGuardHome.yaml) lists:'
    Select-String -Path (Join-Path $PSScriptRoot '..\..\config\AdGuardHome.yaml') -Pattern '^\s+name:|^\s+- ''\|\|' | ForEach-Object { "    $($_.Line.Trim())" }
    $fl = Get-ChildItem (Join-Path $dir 'filters') -ErrorAction SilentlyContinue
    if ($fl) { $fl | ForEach-Object { "    {0,-12} {1,9}  downloaded {2:MM-dd HH:mm}" -f $_.Name, $_.Length, $_.LastWriteTime } }
    else { '    list files not readable without admin; lists only refresh while the service runs.' }
}
