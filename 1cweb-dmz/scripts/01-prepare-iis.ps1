# Подготовка v-1c-web: IIS, hosts, firewall.
# Запускать в PowerShell от администратора на Windows Server 2019.

$ErrorActionPreference = "Stop"

$os = Get-CimInstance Win32_OperatingSystem
if ($os.Caption -notlike "*Windows Server 2019*") {
    throw "Нужна Windows Server 2019, сейчас: $($os.Caption)"
}

$hostname = $env:COMPUTERNAME
if ($hostname -ne "v-1c-web") {
    Write-Host "Текущее имя $hostname. Переименовываю в v-1c-web, потребуется перезагрузка."
    Rename-Computer -NewName "v-1c-web" -Force
}

$hosts = "$env:SystemRoot\System32\drivers\etc\hosts"
$hostsText = Get-Content $hosts -Raw
if ($hostsText -notmatch "(?m)^\s*172\.17\.50\.71\s+v-zeus(\s|$)") {
    Add-Content -Path $hosts -Value "172.17.50.71`tv-zeus"
    Write-Host "В hosts добавлено: 172.17.50.71 v-zeus"
}

Write-Host "Установка роли IIS и ISAPI"
Install-WindowsFeature -Name Web-Server, Web-ISAPI-Ext, Web-ISAPI-Filter, Web-Mgmt-Console, Web-Http-Redirect | Out-Null

function Set-WebFirewallRule {
    param(
        [string]$DisplayName,
        [int]$Port
    )
    $existing = Get-NetFirewallRule -DisplayName $DisplayName -ErrorAction SilentlyContinue
    if ($existing) {
        $existing | Set-NetFirewallRule -Enabled True -Action Allow
        Write-Host "Обновлено правило: $DisplayName"
    } else {
        New-NetFirewallRule -DisplayName $DisplayName -Direction Inbound -Protocol TCP -LocalPort $Port -Action Allow -Profile Any | Out-Null
        Write-Host "Создано правило: $DisplayName"
    }
}

Set-WebFirewallRule -DisplayName "1C web HTTP 80" -Port 80
Set-WebFirewallRule -DisplayName "1C web HTTPS 443" -Port 443

Write-Host "IIS подготовлен. Дальше установите платформу 8.3.27.1989 с компонентом модулей расширения веб-сервера."
if ($hostname -ne "v-1c-web") {
    Write-Host "Перезагрузите сервер, чтобы применилось имя v-1c-web."
}
