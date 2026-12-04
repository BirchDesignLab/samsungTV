# Find Samsung Tizen TVs on the LAN.
# Scans a /24 for the TV's local API ports, then reads the device-info endpoint.
#   8001  = REST/websocket API (http)      8002 = same, TLS
#   26101 = sdb (developer mode debug bridge)
# Read-only: only does TCP connects + one HTTP GET per hit.
param(
    [string]$Subnet = '192.168.1',
    [int[]]$Ports = @(8001, 8002, 26101),
    [int]$TimeoutMs = 900
)

$probes = foreach ($i in 1..254) {
    $ip = "$Subnet.$i"
    foreach ($p in $Ports) {
        $c = New-Object System.Net.Sockets.TcpClient
        [pscustomobject]@{ IP = $ip; Port = $p; Client = $c; Task = $c.ConnectAsync($ip, $p) }
    }
}
Start-Sleep -Milliseconds $TimeoutMs

$open = $probes | Where-Object { $_.Task.Status -eq 'RanToCompletion' -and $_.Client.Connected }
$probes | ForEach-Object { $_.Client.Close() }

if (-not $open) { Write-Output "No hosts with ports $($Ports -join ',') open on $Subnet.0/24"; return }

$open | Group-Object IP | ForEach-Object {
    $ip = $_.Name
    # not $ports: PowerShell vars are case-insensitive and $Ports is typed [int[]]
    $openPorts = ($_.Group.Port | Sort-Object) -join ','
    Write-Output "== $ip  open: $openPorts"
    if ($_.Group.Port -contains 8001) {
        try {
            $info = Invoke-RestMethod -Uri "http://${ip}:8001/api/v2/" -TimeoutSec 4
            $info | ConvertTo-Json -Depth 6
        } catch {
            Write-Output "   8001 open but /api/v2/ failed: $($_.Exception.Message)"
        }
    }
}
