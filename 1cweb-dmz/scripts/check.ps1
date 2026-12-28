# Проверка v-1c-web: IIS, модуль 1С, связь с v-zeus.

$ErrorActionPreference = "Continue"
$root = Split-Path -Parent $PSScriptRoot
$inventory = Join-Path $root "inventory.ps1"
if (Test-Path $inventory) { . $inventory } else { . (Join-Path $root "inventory.ps1.example") }

$fail = 0
function Write-Check {
    param([string]$Title, [bool]$Ok)
    if ($Ok) { Write-Host "OK  $Title" } else { Write-Host "FAIL  $Title"; $script:fail = 1 }
}

Write-Check "имя v-1c-web" ($env:COMPUTERNAME -eq "v-1c-web")
Write-Check "адрес 172.17.50.115" ((Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.IPAddress -eq "172.17.50.115" }) -ne $null)
Write-Check "модуль wsisapi.dll" (Test-Path "C:\Program Files\1cv8\8.3.27.1989\bin\wsisapi.dll")
Write-Check "webinst.exe" (Test-Path "C:\Program Files\1cv8\8.3.27.1989\bin\webinst.exe")

$ping = Test-Connection -ComputerName "172.17.50.71" -Count 2 -Quiet
Write-Check "ping v-zeus" $ping

$port = Test-NetConnection -ComputerName "172.17.50.71" -Port 1540 -WarningAction SilentlyContinue
Write-Check "порт 1540 на v-zeus" $port.TcpTestSucceeded

if ($PublishName -and $PublishName -ne "CHANGE_ME") {
    try {
        $response = Invoke-WebRequest "http://127.0.0.1/$PublishName/" -UseBasicParsing -MaximumRedirection 0 -ErrorAction Stop
        Write-Host "Публикация HTTP $($response.StatusCode)"
    } catch {
        $code = $_.Exception.Response.StatusCode.value__
        if ($code -in 301, 302, 401) {
            Write-Host "Публикация HTTP $code"
        } else {
            Write-Host "FAIL  публикация: $($_.Exception.Message)"
            $fail = 1
        }
    }
}

exit $fail
