# Текущая схема работы почты (Exchange)

Составлено по данным из чата (скриншоты Grafana, вывод PowerShell). Что неизвестно, помечено **«уточнить»**. Актуальность: 03.12.2026.

## 1. Общая схема

```mermaid
flowchart TB
    subgraph AD["Active Directory: indukern.local"]
        direction TB
        subgraph DAG01["DAG01 (witness: v-rdlic1, C:\\WitnessDAG01)"]
            VEX1["V-EX1<br/>10 активных БД"]
            VEX3["V-EX3<br/>10 активных БД"]
            VMSK["V-MSK-EX1"]
            VT02["V-TEST02 (тест)<br/>PAM на момент настройки"]
        end
        subgraph DAGKRG["DAG-KRG1 (witness: krg-ex-witness, C:\\DAG-KRG1)"]
            KEX2["KRG-EX2<br/>KRG1 Mounted (активная)"]
            KEX1["KRG-EX1<br/>KRG1: FailedAndSuspended"]
            VT03["V-TEST03 (тест)<br/>KRG1: FailedAndSuspended"]
        end
    end

    KEX2 -. репликация логов .-> KEX1
    KEX2 -. репликация логов .-> VT03

    MON["Grafana + Prometheus<br/>(zel-pl-graf)"] -. метрики .-> DAG01
    MON -. метрики .-> DAGKRG
```

## 2. Группы доступности (DAG)

| DAG | Серверы | Witness | Активный менеджер (PAM) |
|---|---|---|---|
| DAG01 | V-EX1, V-EX3, V-MSK-EX1, V-TEST02 (тест) | v-rdlic1, `C:\WitnessDAG01` | V-TEST02 (на момент настройки) |
| DAG-KRG1 | KRG-EX1, KRG-EX2, V-TEST03 (тест) | krg-ex-witness, `C:\DAG-KRG1` | KRG-EX2 (на момент настройки) |

- Состав задан правилом `exchange:expected_server` в файле `exchange-map.yml`.
- Проверка: `Get-DatabaseAvailabilityGroup -Status`.
- Управляющая сессия PowerShell подключается к `v-ex1.indukern.local`.

## 3. Базы данных

| База | Где активна | Копии | Состояние |
|---|---|---|---|
| KRG1 | KRG-EX2 (Mounted) | KRG-EX1, V-TEST03 | обе пассивные копии FailedAndSuspended |
| базы DAG01 | на V-EX1 и V-EX3 по 10 активных БД (по дашборду) | **уточнить** | **уточнить** |

Подробности по KRG1:

- KRG-EX2: Mounted, CopyQueue 0, ReplayQueue 0.
- KRG-EX1: очередь копирования около 1,7 млн логов, reseed оборвался по таймауту связи с KRG-EX2.
- V-TEST03: очередь около 267 тыс. логов, копия сломана с 13.11.2026 и требует reseed.
- **Избыточности у KRG1 сейчас нет**: при отказе KRG-EX2 переключаться некуда.

## 4. Домены и адресация

| Домен | Использование |
|---|---|
| velpharm-m.ru | основные SMTP-адреса пользователей (например, `m.kochubeeva@velpharm-m.ru`) |
| velpharm.ru | общий ящик `privacy@velpharm.ru` |
| indukern.local | внутренний домен AD |

Общий ящик `privacy@velpharm.ru`:

- Полный доступ (FullAccess) у `a.samokhvalova`, `s.krylovetsky`, `m.kochubeeva`, а также у группы `INDUKERN\Exchange Mailbox Administrators`.
- Для трёх пользователей Automapping отключается пересозданием права с `-AutoMapping $false`.

## 5. Интеграции с почтой

- **Sherpa Orchestrator** (`zel-pl-orchestr`): IMAP-триггер к почтовому серверу `v-ex3` / `outlook.brightway.ru`, порт 993. Ранее была ошибка сертификата IMAP, по ней есть заявка.

## 6. Мониторинг

- Grafana (`zel-pl-graf`) и Prometheus, дашборд Exchange с панелями: серверы online, здоровье копий БД, copy/replay queue, очереди почты, состояние серверов, копии баз.
- На дашборде строки «Dismounted» для KRG1 расходятся с реальным статусом (база смонтирована): возможны дубли или устаревшие серии метрики.
- Очередь почты на дашборде: 210 (из них 204 на krg-ex2) на момент скриншота.

## 7. Известные проблемы и риски

1. **KRG1 без избыточности**: обе пассивные копии FailedAndSuspended. Нужно проверить связь с KRG-EX2 (порт 64327, MTU/offload, firewall) и сделать reseed.
2. **PAM DAG01 на тестовом сервере V-TEST02**: стоит проверить фактического владельца и перенести на боевой узел.
3. **Тестовые серверы в боевых DAG** (V-TEST02, V-TEST03) влияют на кворум при отключении или перезагрузке.
4. **Дашборд** показывает ложные «Dismounted»: нужно исправить запрос.

## 8. Что нужно уточнить для полной схемы

- Входящая и исходящая почта: MX-записи, внешний шлюз или антиспам, Edge Transport, коннекторы отправки и приёма.
- Клиентский доступ: имена Autodiscover, OWA/EWS/ActiveSync, балансировщик или reverse proxy, сертификаты.
- Размещение баз DAG01 и их копий, версия Exchange.
- Связь между сайтами (DAG01 и DAG-KRG1), сеть репликации.
- Резервное копирование Exchange.
