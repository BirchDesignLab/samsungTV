# What this PC has for the project. Read-only; the only network-related step is
# reading the local neighbour (ARP) table.
#   - IPv4 addresses per interface (which one the TV can reach)
#   - default gateway
#   - CLI tools on PATH and the Python modules the scripts need
#   - Tizen Studio folders
#   - LAN neighbours seen on the given interface
#
# Usage:  .\scripts\check-tooling.ps1 [-Interface Ethernet] [-Subnet 192.168.1]
param(
    [string]$Interface = 'Ethernet',
    [string]$Subnet = '192.168.1'
)

'--- IPv4 addresses'
Get-NetIPAddress -AddressFamily IPv4 |
    Where-Object { $_.IPAddress -ne '127.0.0.1' } |
    Select-Object InterfaceAlias, IPAddress, PrefixLength |
    Format-Table -AutoSize

'--- default gateway'
Get-NetRoute -DestinationPrefix '0.0.0.0/0' |
    Select-Object InterfaceAlias, NextHop, RouteMetric |
    Format-Table -AutoSize

'--- tools on PATH'
foreach ($name in 'python', 'py', 'node', 'npm', 'git', 'ffmpeg', 'magick', 'sdb', 'tizen', 'adb', 'nmap') {
    $cmd = Get-Command $name -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($cmd) { '{0,-8} {1}' -f $name, $cmd.Source } else { '{0,-8} -' -f $name }
}

'--- python modules'
python -c "import importlib.util as u; [print(label, bool(u.find_spec(mod))) for label, mod in (('websocket-client', 'websocket'), ('websockets', 'websockets'), ('pillow_heif', 'pillow_heif'))]"

'--- Tizen Studio folders'
foreach ($dir in 'C:\tizen-studio', 'C:\tizen-studio-data', "$env:USERPROFILE\tizen-studio", "$env:USERPROFILE\tizen-studio-data", 'C:\Program Files\Tizen Studio') {
    '{0}  exists={1}' -f $dir, (Test-Path $dir)
}

"--- LAN neighbours on $Interface ($Subnet.x)"
Get-NetNeighbor -AddressFamily IPv4 -InterfaceAlias $Interface |
    Where-Object { $_.State -ne 'Unreachable' -and $_.LinkLayerAddress -ne 'FF-FF-FF-FF-FF-FF' -and $_.IPAddress -like "$Subnet.*" } |
    Sort-Object { [int]($_.IPAddress.Split('.')[-1]) } |
    Select-Object IPAddress, LinkLayerAddress, State |
    Format-Table -AutoSize
