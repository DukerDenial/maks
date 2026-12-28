# Сводка по серверу 1С zeus на Windows Server 2019.
# Запускать в PowerShell на самом zeus. Права администратора нужны для правил firewall.
# Скрипт ничего не меняет.

$ErrorActionPreference = "Continue"

Write-Host "=== ОС ==="
Get-CimInstance Win32_OperatingSystem | Select-Object Caption, Version, OSArchitecture | Format-List
Write-Host ("Имя компьютера: {0}" -f $env:COMPUTERNAME)
try {
    $fqdn = [System.Net.Dns]::GetHostEntry($env:COMPUTERNAME).HostName
    Write-Host ("FQDN: {0}" -f $fqdn)
} catch {
    Write-Host "FQDN: не удалось определить"
}

Write-Host ""
Write-Host "=== Адреса ==="
Get-NetIPAddress -AddressFamily IPv4 |
    Where-Object { $_.IPAddress -notlike "127.*" } |
    Select-Object IPAddress, InterfaceAlias, PrefixLength |
    Format-Table -AutoSize

Write-Host "=== Установленные платформы 1С ==="
$roots = @(
    "${env:ProgramFiles}\1cv8",
    "${env:ProgramFiles(x86)}\1cv8"
)
$versions = @()
foreach ($root in $roots) {
    if (Test-Path $root) {
        $versions += Get-ChildItem $root -Directory |
            Where-Object { $_.Name -match "^8\.3\.\d+\.\d+$" } |
            Select-Object -ExpandProperty Name
    }
}
$versions = $versions | Sort-Object -Unique
if ($versions.Count -eq 0) {
    Write-Host "Каталоги C:\Program Files\1cv8\8.3.* не найдены"
} else {
    $versions | ForEach-Object { Write-Host $_ }
    Write-Host ("Для 1cweb нужен Linux-дистрибутив той же версии: setup-full-{0}-x86_64.run" -f $versions[-1])
}

Write-Host ""
Write-Host "=== Службы агента 1С ==="
Get-Service |
    Where-Object { $_.DisplayName -like "*1C:Enterprise*" -or $_.Name -like "*1C*" } |
    Select-Object Status, Name, DisplayName |
    Format-Table -AutoSize

Write-Host "=== Кто слушает порты кластера ==="
Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue |
    Where-Object { $_.LocalPort -in 1540, 1541, 1545 -or ($_.LocalPort -ge 1560 -and $_.LocalPort -le 1591) } |
    Select-Object LocalAddress, LocalPort, OwningProcess |
    Sort-Object LocalPort |
    Format-Table -AutoSize

Write-Host "=== Правила firewall, где встречаются порты 1С ==="
Get-NetFirewallPortFilter -Protocol TCP -ErrorAction SilentlyContinue |
    Where-Object {
        $ports = @($_.LocalPort)
        $ports -contains "1540" -or $ports -contains "1541" -or
        ($ports | Where-Object { $_ -like "1560-*" -or $_ -eq "1560" })
    } |
    ForEach-Object {
        $rule = $_ | Get-NetFirewallRule
        [PSCustomObject]@{
            Name          = $rule.DisplayName
            Enabled       = $rule.Enabled
            Direction     = $rule.Direction
            Action        = $rule.Action
            LocalPort     = $_.LocalPort
            RemoteAddress = (($rule | Get-NetFirewallAddressFilter).RemoteAddress -join ",")
        }
    } |
    Format-Table -AutoSize

Write-Host "Имя кластера для строки соединения обычно совпадает с именем компьютера или FQDN."
Write-Host "Имя базы смотрите в консоли кластера: кластер -> Информационные базы -> поле Имя."
