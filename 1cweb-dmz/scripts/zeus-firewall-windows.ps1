# Правила firewall на zeus, если сервер 1С работает на Windows.
# Запускать в PowerShell от администратора.
# Пример: .\zeus-firewall-windows.ps1 -OnecwebIp 172.17.51.x

param(
    [Parameter(Mandatory = $true)]
    [string]$OnecwebIp,
    [int]$RphPortFrom = 1560,
    [int]$RphPortTo = 1591
)

New-NetFirewallRule -DisplayName "1C cluster from 1cweb 1540" -Direction Inbound -Protocol TCP -LocalPort 1540 -RemoteAddress $OnecwebIp -Action Allow
New-NetFirewallRule -DisplayName "1C cluster from 1cweb 1541" -Direction Inbound -Protocol TCP -LocalPort 1541 -RemoteAddress $OnecwebIp -Action Allow
New-NetFirewallRule -DisplayName "1C rph from 1cweb" -Direction Inbound -Protocol TCP -LocalPort "$RphPortFrom-$RphPortTo" -RemoteAddress $OnecwebIp -Action Allow

Get-NetFirewallRule -DisplayName "1C * from 1cweb*" | Format-Table DisplayName, Enabled, Direction, Action
