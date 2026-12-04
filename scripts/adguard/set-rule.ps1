# No admin needed. Adds or removes ONE custom rule in the running AdGuard Home
# and leaves every other custom rule as it was (reads the list, changes one
# line, writes it back). Without -Add/-Remove it just lists the custom rules.
#   .\set-rule.ps1 -Add    '||example.com^'
#   .\set-rule.ps1 -Remove '||example.com^'
# First use 2026-12-04: test block of the Samsung TV Plus ad-clip host
#   ||unified-ad-segment-cdn-ak-us-east-1.akamaized.net^
# If TV Plus channels freeze at ad breaks, -Remove that rule.
param([string]$Add, [string]$Remove)
$api = 'http://127.0.0.1:3000/control'
try { $rules = @((Invoke-RestMethod "$api/filtering/status" -TimeoutSec 10).user_rules) }
catch { "AdGuard Home UI not answering on 127.0.0.1:3000: $($_.Exception.Message)"; exit 1 }
$new = @($rules)
if ($Add -and $new -notcontains $Add) { $new += $Add }
if ($Remove) { $new = @($new | Where-Object { $_ -ne $Remove }) }
if (($Add -or $Remove) -and (($new -join "`n") -ne ($rules -join "`n"))) {
    Invoke-RestMethod "$api/filtering/set_rules" -Method Post -ContentType 'application/json' -Body (@{ rules = $new } | ConvertTo-Json -Compress) -TimeoutSec 10 | Out-Null
    $rules = @((Invoke-RestMethod "$api/filtering/status" -TimeoutSec 10).user_rules)
    "Changed. Custom rules now ($($rules.Count)):"
} else { "No change. Custom rules ($($rules.Count)):" }
$rules | ForEach-Object { "  $_" }
