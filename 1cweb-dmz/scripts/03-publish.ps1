# Публикация базы v-zeus в IIS на v-1c-web.
# Запускать в PowerShell от администратора после установки платформы 8.3.27.1989.

$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
$inventory = Join-Path $root "inventory.ps1"
if (-not (Test-Path $inventory)) {
    throw "Нет файла inventory.ps1. Скопируйте inventory.ps1.example в inventory.ps1 и заполните имя базы."
}
. $inventory

if ($IbRef -eq "CHANGE_ME" -or $PublishName -eq "CHANGE_ME") {
    throw "Заполните IbRef и PublishName в inventory.ps1"
}
if ($PublishName -notmatch "^[A-Za-z][A-Za-z0-9_-]*$") {
    throw "PublishName: латиница, начинается с буквы"
}
if ($PlatformVersion -ne "8.3.27.1989") {
    throw "Ожидается платформа 8.3.27.1989"
}

$bin = "C:\Program Files\1cv8\$PlatformVersion\bin"
$webinst = Join-Path $bin "webinst.exe"
$wsisapi = Join-Path $bin "wsisapi.dll"
if (-not (Test-Path $webinst)) { throw "Нет $webinst. Сначала установите модули расширения веб-сервера." }
if (-not (Test-Path $wsisapi)) { throw "Нет $wsisapi. Сначала установите модули расширения веб-сервера." }

$cluster = Test-NetConnection -ComputerName $ZeusIp -Port 1540 -WarningAction SilentlyContinue
if (-not $cluster.TcpTestSucceeded) {
    throw "С v-1c-web не открывается $($ZeusIp):1540. Сначала выполните zeus-firewall-windows.ps1 на v-zeus."
}

$publishDir = "C:\inetpub\1c\$PublishName"
New-Item -ItemType Directory -Force -Path $publishDir | Out-Null

$conn = "Srvr=`"$ZeusName`";Ref=`"$IbRef`";"
& $webinst -publish -iis -wsdir $PublishName -dir $publishDir -connstr $conn
if ($LASTEXITCODE -ne 0) {
    throw "webinst завершился с кодом $LASTEXITCODE"
}

$vrd = @"
<?xml version="1.0" encoding="UTF-8"?>
<point xmlns="http://v8.1c.ru/8.3/virtual-resource-system"
		xmlns:xs="http://www.w3.org/2001/XMLSchema"
		xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
		base="/$PublishName"
		ib="Srvr=&quot;$ZeusName&quot;;Ref=&quot;$IbRef&quot;;"
		enable="true">
	<ws enable="false"
			pointEnableCommon="false"
			publishExtensionsByDefault="false"/>
	<httpServices publishByDefault="false"
			publishExtensionsByDefault="false"/>
	<standardOdata enable="false"
			reuseSessions="autouse"
			sessionMaxAge="20"
			poolSize="10"
			poolTimeout="5"/>
	<debug enable="false"/>
</point>
"@
Set-Content -Path (Join-Path $publishDir "default.vrd") -Value $vrd -Encoding UTF8

Import-Module WebAdministration
Restart-WebAppPool -Name "DefaultAppPool" -ErrorAction SilentlyContinue

Write-Host "Публикация создана: http://127.0.0.1/$PublishName/"
Write-Host "Проверка: scripts\check.ps1"
