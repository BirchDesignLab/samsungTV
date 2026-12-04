# Exports this PC's enabled inbound ALLOW firewall rules (read-only, no admin) and matches them to listening ports.
#   .\scripts\netscan\pc-firewall-rules.ps1 -Out netscan\<date>\raw
# Writes pc-firewall-inbound.csv (all enabled inbound allow rules) and pc-listeners.csv, prints the ones that matter:
# rules that apply to the profile the LAN adapter is in, excluding Store-app (AppContainer) rules.
param([Parameter(Mandatory)][string]$Out, [string]$Alias = 'Ethernet')
$ErrorActionPreference = 'SilentlyContinue'
New-Item -ItemType Directory -Force $Out | Out-Null
$cat = (Get-NetConnectionProfile -InterfaceAlias $Alias).NetworkCategory
$bit = @{ 'DomainAuthenticated' = 1; 'Private' = 2; 'Public' = 4 }["$cat"]
$proto = @{ 6 = 'TCP'; 17 = 'UDP'; 1 = 'ICMPv4'; 58 = 'ICMPv6'; 256 = 'Any' }
$fw = New-Object -ComObject HNetCfg.FwPolicy2
$rules = $fw.Rules | Where-Object { $_.Enabled -and $_.Direction -eq 1 -and $_.Action -eq 1 } | ForEach-Object {
    [pscustomobject]@{
        Name     = $_.Name
        Proto    = $(if ($proto[[int]$_.Protocol]) { $proto[[int]$_.Protocol] } else { "$($_.Protocol)" })
        LPorts   = $_.LocalPorts
        Remote   = $_.RemoteAddresses
        App      = $_.ApplicationName
        Service  = $_.ServiceName
        Profiles = $_.Profiles
        OnLan    = [bool]($_.Profiles -band $bit)
        Edge     = $_.EdgeTraversal
        Group    = $_.Grouping
        Store    = ($_.Name -like '@{*' -or $_.Grouping -like '@{*')
    }
}
$rules | Export-Csv "$Out\pc-firewall-inbound.csv" -NoTypeInformation -Encoding utf8

$listen = Get-NetTCPConnection -State Listen | ForEach-Object {
    $p = Get-Process -Id $_.OwningProcess
    [pscustomobject]@{ Proto = 'TCP'; Addr = $_.LocalAddress; Port = $_.LocalPort; Proc = $p.ProcessName; Path = $p.Path }
}
$listen += Get-NetUDPEndpoint | ForEach-Object {
    $p = Get-Process -Id $_.OwningProcess
    [pscustomobject]@{ Proto = 'UDP'; Addr = $_.LocalAddress; Port = $_.LocalPort; Proc = $p.ProcessName; Path = $p.Path }
}
$listen | Sort-Object Proto, Port, Addr | Export-Csv "$Out\pc-listeners.csv" -NoTypeInformation -Encoding utf8

"LAN adapter '$Alias' is in the $cat profile. Enabled inbound allow rules: $(@($rules).Count) total, $(@($rules | Where-Object OnLan).Count) on this profile, $(@($rules | Where-Object { $_.OnLan -and -not $_.Store }).Count) of those not Store-app rules."
$rules | Where-Object { $_.OnLan -and -not $_.Store } |
    Select-Object @{n = 'Name'; e = { if ($_.Name.Length -gt 58) { $_.Name.Substring(0, 58) } else { $_.Name } } }, Proto, LPorts, Remote,
        @{n = 'App'; e = { if ($_.App) { Split-Path $_.App -Leaf } } }, Service, Edge |
    Sort-Object App, Name, Proto, LPorts -Unique | Format-Table -AutoSize | Out-String -Width 200
