# Запуск ПО APT (титратор Hanon T960) без прав администратора

## Описание задачи

- Заявитель: Морозов Вячеслав Вадимович.
- ПК: Z4802 (локальный ПК лаборатории).
- ПО: Hanon T960, программа APT. Пути запуска:
  - `C:\Program Files (x86)\APT960-2\APT.exe`
  - `C:\Program Files (x86)\APT960\APT.exe`
- Проблема: при апробации методики ПО приходится перезапускать, а запуск возможен только от имени администратора. Нужно настроить запуск без этого шага.

## Почему так происходит

Причина обычно одна из двух:

1. В манифесте `APT.exe` указано `requireAdministrator`, поэтому Windows всегда требует повышение прав (UAC).
2. Программа пишет в защищённые места: свою папку в `Program Files (x86)`, ветки `HKLM` в реестре, `C:\ProgramData`. Без прав администратора эти записи падают с ошибкой доступа.

Эти причины можно устранить, не делая пользователя администратором. Для этого нужно:

1. Выдать пользователям права на ту папку и ветки реестра, куда программа пишет.
2. Отключить принудительное повышение прав для `APT.exe` флагом совместимости `RUNASINVOKER`.

Если пользователь уже входит в локальные администраторы и мешает только запрос UAC, подойдёт вариант Б (задача планировщика).

## Шаг 0. Диагностика (5-10 минут)

Выполнять на ПК Z4802 под администратором.

1. Проверить, что именно требует манифест. Использовать `sigcheck` из Sysinternals:

   ```powershell
   sigcheck.exe -m "C:\Program Files (x86)\APT960\APT.exe" | findstr /i "requestedExecutionLevel"
   ```

   Если значение `requireAdministrator`, понадобится флаг совместимости из варианта А.

2. Найти, куда программа пишет и где получает отказ. Использовать Process Monitor (Sysinternals):
   - Фильтр: `Process Name is APT.exe`, `Result is ACCESS DENIED`.
   - Запустить `APT.exe` от администратора, повторить действия, из-за которых нужны права (запуск методики, сохранение результатов, перезапуск ПО).
   - Выписать пути с `ACCESS DENIED`. Это файлы и папки внутри `Program Files (x86)\APT960*`, `ProgramData` и ветки `HKLM\SOFTWARE\WOW6432Node\...`.

3. Узнать, под какой учётной записью работает пользователь и входит ли он в группу администраторов:

   ```powershell
   whoami /groups | findstr /i "S-1-5-32-544"
   ```

   Если строка найдена, пользователь администратор, и подходит вариант Б. Если нет, нужен вариант А.

## Вариант А (рекомендуется): пользователь без прав администратора

Скрипт запускается один раз на ПК от администратора в PowerShell. Он выдаёт права «Изменение» группе «Пользователи» на папки программы и включает запуск без повышения прав.

```powershell
$ErrorActionPreference = 'Stop'

$appDirs = @(
    'C:\Program Files (x86)\APT960',
    'C:\Program Files (x86)\APT960-2'
)

foreach ($dir in $appDirs) {
    if (-not (Test-Path $dir)) { continue }

    # S-1-5-32-545 - встроенная группа "Пользователи" (SID не зависит от языка ОС)
    icacls $dir /grant '*S-1-5-32-545:(OI)(CI)M' /T /C | Out-Null

    $exe = Join-Path $dir 'APT.exe'
    if (Test-Path $exe) {
        $layers = 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\AppCompatFlags\Layers'
        if (-not (Test-Path $layers)) { New-Item -Path $layers -Force | Out-Null }
        New-ItemProperty -Path $layers -Name $exe -Value '~ RUNASINVOKER' `
            -PropertyType String -Force | Out-Null
    }
}

# Если Process Monitor показал отказ в других местах, добавить их сюда.
$extraDirs = @(
    # 'C:\ProgramData\APT960'
)
foreach ($dir in $extraDirs) {
    if (Test-Path $dir) {
        icacls $dir /grant '*S-1-5-32-545:(OI)(CI)M' /T /C | Out-Null
    }
}
```

Если в Process Monitor есть отказы на ветки реестра, выдать права так (путь заменить на найденный):

```powershell
$key = 'HKLM:\SOFTWARE\WOW6432Node\<производитель>\APT960'
$acl = Get-Acl $key
$rule = New-Object System.Security.AccessControl.RegistryAccessRule(
    (New-Object System.Security.Principal.SecurityIdentifier 'S-1-5-32-545'),
    'FullControl', 'ContainerInherit', 'None', 'Allow')
$acl.AddAccessRule($rule)
Set-Acl -Path $key -AclObject $acl
```

Проверка:

1. Войти на ПК пользователем без прав администратора.
2. Запустить `APT.exe` обычным двойным щелчком. Запрос UAC не должен появляться.
3. Выполнить рабочий цикл: запуск, методика, сохранение результатов, закрытие и повторный запуск ПО.
4. Если какая-то операция падает с ошибкой доступа, снова посмотреть Process Monitor, добавить недостающий путь и повторить.

Откат:

```powershell
$layers = 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\AppCompatFlags\Layers'
Remove-ItemProperty -Path $layers -Name 'C:\Program Files (x86)\APT960\APT.exe' -ErrorAction SilentlyContinue
Remove-ItemProperty -Path $layers -Name 'C:\Program Files (x86)\APT960-2\APT.exe' -ErrorAction SilentlyContinue
icacls 'C:\Program Files (x86)\APT960' /remove:g '*S-1-5-32-545' /T /C
icacls 'C:\Program Files (x86)\APT960-2' /remove:g '*S-1-5-32-545' /T /C
```

Ограничения варианта А:

- `RUNASINVOKER` лишь отключает запрос повышения прав. Если ПО действительно выполняет административные действия (установка драйвера, служба, запись в системные каталоги), эти действия по-прежнему будут падать. Тогда нужно либо выдать права на конкретные ресурсы по результатам Process Monitor, либо использовать вариант Б.
- Права на `Program Files (x86)` ослабляют защиту папки. Для лабораторного ПК с одним приложением это приемлемо, но решение нужно согласовать с ИБ.

## Вариант Б: пользователь входит в администраторы, мешает только UAC

Создаётся задача планировщика с наивысшими правами. Пользователь запускает её ярлыком, и окно UAC не появляется. Выполнять от администратора под учётной записью того пользователя, который будет работать с ПО.

```powershell
$taskName = 'APT960'
$exe = 'C:\Program Files (x86)\APT960\APT.exe'

$action = New-ScheduledTaskAction -Execute $exe -WorkingDirectory (Split-Path $exe)
$principal = New-ScheduledTaskPrincipal `
    -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive -RunLevel Highest
$settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew

Register-ScheduledTask -TaskName $taskName -Action $action `
    -Principal $principal -Settings $settings -Force
```

Для второй версии ПО создать такую же задачу с именем `APT960-2` и своим путём.

Ярлык для пользователя на рабочем столе:

- Объект: `C:\Windows\System32\schtasks.exe /run /tn "APT960"`
- Значок: из `APT.exe`
- Режим запуска: «Свёрнутое окно», чтобы не мелькала консоль.

Проверка: запуск ярлыка открывает `APT.exe` без запроса UAC. Процесс виден в диспетчере задач как «с повышенными правами». Повторный запуск после закрытия ПО работает так же.

Откат:

```powershell
Unregister-ScheduledTask -TaskName 'APT960' -Confirm:$false
```

Ограничения варианта Б:

- Работает только для пользователя, указанного в задаче, и только для локальных администраторов.
- Окно программы появляется в сеансе пользователя только при типе входа `Interactive`. Не запускать задачу от `SYSTEM`, иначе GUI окажется в изолированном сеансе 0 и не будет виден.
- Все действия программы выполняются с правами администратора.

## Что не рекомендуется

- Отключать UAC целиком или ставить «Повышать без запроса» для администраторов (`ConsentPromptBehaviorAdmin = 0`). Это снижает безопасность всего ПК.
- Делать рядовых пользователей локальными администраторами только ради одной программы.

## Порядок действий для администратора

1. Выполнить шаг 0 и определить причину (манифест, права на папки и реестр) и тип учётной записи пользователя.
2. Применить вариант А для обычного пользователя или вариант Б для локального администратора.
3. Проверить рабочий цикл на ПК Z4802 вместе с заявителем (запуск, методика, сохранение результатов, перезапуск).
4. Зафиксировать на ПК выданные права и созданные записи реестра или задачи, чтобы можно было откатить.
5. Закрыть заявку.

## Шаблон ответа заявителю

> Вячеслав Вадимович, на ПК Z4802 настроен запуск ПО APT (`APT960`, `APT960-2`) без прав администратора. Теперь ПО можно запускать и перезапускать обычным ярлыком, запрос на повышение прав не появляется. Прошу проверить рабочий цикл и сообщить, если какая-то операция по-прежнему выдаёт ошибку доступа.
