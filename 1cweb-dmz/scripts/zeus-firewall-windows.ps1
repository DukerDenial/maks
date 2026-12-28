# Правила firewall на zeus (Windows Server 2019).
# Открывает порты кластера 1С только для адреса 1cweb.
# Запускать в PowerShell от администратора.
# Пример:
#   .\zeus-firewall-windows.ps1 -OnecwebIp 172.17.51.10

param(
    [Parameter(Mandatory = $true)]
    [string]$OnecwebIp,
    [int]$RphPortFrom = 1560,
    [int]$RphPortTo = 1591
)

$ErrorActionPreference = "Stop"

if ($OnecwebIp -notmatch "^172\.17\.51\.\d{1,3}$") {
    throw "Ожидается адрес 1cweb из сети 172.17.51.0/24, получено: $OnecwebIp"
}

function Set-OnecFirewallRule {
    param(
        [string]$DisplayName,
        [string]$LocalPort
    )

    $existing = Get-NetFirewallRule -DisplayName $DisplayName -ErrorAction SilentlyContinue
    if ($existing) {
        $existing | Set-NetFirewallRule -RemoteAddress $OnecwebIp -Action Allow -Enabled True
        $existing | Get-NetFirewallPortFilter | Set-NetFirewallPortFilter -Protocol TCP -LocalPort $LocalPort
        Write-Host "Обновлено правило: $DisplayName"
    } else {
        New-NetFirewallRule -DisplayName $DisplayName -Direction Inbound -Protocol TCP -LocalPort $LocalPort -RemoteAddress $OnecwebIp -Action Allow -Profile Any | Out-Null
        Write-Host "Создано правило: $DisplayName"
    }
}

Set-OnecFirewallRule -DisplayName "1C cluster from 1cweb 1540" -LocalPort "1540"
Set-OnecFirewallRule -DisplayName "1C cluster from 1cweb 1541" -LocalPort "1541"
Set-OnecFirewallRule -DisplayName "1C rph from 1cweb" -LocalPort "$RphPortFrom-$RphPortTo"

Write-Host ""
Write-Host "Текущие правила для 1cweb:"
Get-NetFirewallRule -DisplayName "1C * from 1cweb*" |
    ForEach-Object {
        $addr = ($_ | Get-NetFirewallAddressFilter).RemoteAddress
        $port = ($_ | Get-NetFirewallPortFilter).LocalPort
        [PSCustomObject]@{
            Name          = $_.DisplayName
            Enabled       = $_.Enabled
            LocalPort     = ($port -join ",")
            RemoteAddress = ($addr -join ",")
        }
    } |
    Format-Table -AutoSize

Write-Host "Порт 1545 (RAS) для 1cweb не открывается: веб-серверу он не нужен."
Write-Host "Если на zeus уже есть правила 1С с RemoteAddress=Any, их лучше сузить отдельно: иначе порты кластера останутся доступны шире, чем с 1cweb."
