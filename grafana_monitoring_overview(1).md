# Мониторинг Grafana — принцип работы и настройки

## Инфраструктура

| Параметр | Значение |
|---|---|
| Сервер | `zel-pl-graf` (10.103.4.36) |
| Пользователь | `graf` |
| Каталог | `~/grafana-host` |
| Grafana | Enterprise, `grafana.brighttech.ru` (443→3000) |
| Compose | `~/grafana-host/docker-compose.yml` |

### Контейнеры Docker

| Контейнер | Образ | Роль |
|---|---|---|
| grafana | Grafana Enterprise | UI, дашборды, alerting |
| prometheus | Prometheus 3.14 | Сбор метрик |
| alertmanager | Alertmanager 0.34.1 | Маршрутизация алертов |
| blackbox | blackbox_exporter | ICMP/HTTP-пробы |
| snmp_exporter | snmp_exporter | SNMP (ИБП, сетевое) |
| idrac_exporter | idrac_exporter | iDRAC Dell-серверов |

---

## Принцип работы мониторинга

```
                ┌───────────────────────────────────────────────────┐
                │                   ИСТОЧНИКИ ДАННЫХ                │
                │                                                   │
  VMware ESXi / vCenter ──► vmware_exporter                        │
  Windows/Linux ──────────► windows_exporter / node_exporter       │
  Dell iDRAC ─────────────► idrac_exporter                         │
  ИБП (SNMP) ─────────────► snmp_exporter                          │
  ICMP-пробы ─────────────► blackbox_exporter (job=site_ping)      │
  Exchange, Veeam ─────────► custom exporters                      │
  Zabbix ──────────────────► Zabbix datasource plugin (Grafana)    │
                └───────────────────────────────────────────────────┘
                                    │
                                    ▼
                             PROMETHEUS (scrape)
                                    │
                        ┌───────────┴───────────┐
                        │                       │
                        ▼                       ▼
                   ПРАВИЛА АЛЕРТОВ         GRAFANA DASHBOARDS
                   (rules/*.yml)           (визуализация)
                        │
                        ▼
                   ALERTMANAGER
                        │
           ┌────────────┼────────────┐
           ▼            ▼            ▼
      Telegram       Telegram       Email
      (основной)     (сеть)        (KRG UPS)
```

---

## Alertmanager

### Файлы

| Файл | Описание |
|---|---|
| `~/grafana-host/alertmanager/alertmanager.yml` | Основной конфиг |
| `~/grafana-host/alertmanager/telegram_token` | Токен основного бота (nobody:root, 440) |
| `~/grafana-host/alertmanager/telegram_token_network` | Токен сетевого бота (nobody:root, 440) |
| `~/grafana-host/alertmanager/telegram.tmpl` | Шаблон сообщения |
| `~/grafana-host/alertmanager/smtp_password` | Пароль SMTP |

### Получатели (receivers)

| Receiver | Назначение | Прокси |
|---|---|---|
| `telegram` | Критичные и warning (основной канал) | 193.233.112.89:9444 |
| `telegram-quiet` | Warning без звука | то же |
| `telegram-krg` | Канал KRG (ИБП, power) | то же |
| `telegram-krg-quiet` | KRG warning | то же |
| `email-krg-ups` | Почта для ИБП KRG | SMTP |
| `telegram-network` | Сетевые алерты (`@bt_grafana_network_alerts_bot`) | то же |

### Маршруты (routes) — ключевые

```yaml
route:
  receiver: telegram-quiet    # дефолт
  routes:
    # Сеть → только сетевой бот
    - matchers: ['system="network"']
      receiver: telegram-network
    # KRG power → KRG канал + почта
    - matchers: [site="KRG", system="power"]
      receiver: telegram-krg
      continue: true
    - matchers: [site="KRG", system="power"]
      receiver: email-krg-ups
    # Критичные → основной бот
    - matchers: [severity="critical"]
      receiver: telegram
```

### Прокси для Telegram

Цепочка: `zel-pl-graf` → `debian12 (193.233.112.89:9444)` → VPN-сервер Хельсинки `(31.76.19.123:9444)`

- Порт 9444 на debian12 открыт только с IP `83.69.212.38` (zel-pl-graf)
- nginx на debian12: `/etc/nginx/proxy.conf` — `listen 9444; proxy_pass 31.76.19.123:9444;`
- В `alertmanager.yml`: `proxy_url: http://user:Fq%2Cjkbn66@193.233.112.89:9444`

> ⚠️ Пароль `Fq,jkbn66` — запятая URL-закодирована как `%2C`, это намеренно.

---

## Telegram-боты

| Бот | Назначение | chat_id |
|---|---|---|
| Основной (`telegram`) | Алерты VM, ИБП, DNS, Exchange, Veeam | (personal) |
| `@bt_grafana_network_alerts_bot` | Сетевые алерты (каналы связи) | 499418552 |

---

## Prometheus — правила алертов

Каталог: `~/grafana-host/prometheus/rules/`

| Файл | Алерты |
|---|---|
| `vm.yml` / `vmware.yml` | ВМ (down, CPU, RAM, диск), ESXi, vCenter |
| `ups.yml` | ИБП (OnBattery, LowBattery, OutOfTolerance) |
| `dns.yml` | DnsRecursiveFailuresHigh (порог 50%) |
| `links.yml` | Каналы связи (ICMP blackbox) |
| `idrac.yml` | iDRAC Dell (критичные события) |
| `veeam.yml` | Задания Veeam Backup |
| `exchange.yml` | Exchange (очередь, сертификаты) |

### Метки алертов

| Метка | Значения | Роль |
|---|---|---|
| `severity` | `critical`, `warning` | Уровень |
| `system` | `network`, `power`, `vmware`, `backup`, ... | Подсистема |
| `site` | `ZEL`, `APR`, `MSK`, `DLP`, `KRG` | Площадка |

---

## Дашборды Grafana

| Дашборд | Папка | uid |
|---|---|---|
| Виртуальные машины | — | — |
| Каналы связи | Доступность | `links` |
| VPN · SA и источники | VPN | `vpn-sa-src` |
| VPN · Матрица каналов | VPN | `vpn-matrix` |

### Datasources

| Datasource | Type | uid | URL |
|---|---|---|---|
| Prometheus | prometheus | `efz47dpahrv9cf` | http://prometheus:9090 |
| Zabbix | alexanderzobnin-zabbix-datasource | `eg36e43lolfy8a` | http://zabbix.brighttech.ru/api_jsonrpc.php |

---

## Telegram-бот мониторинга (tg_bot)

| Параметр | Значение |
|---|---|
| Скрипт | `~/grafana-host/tg_bot/tg_bot.py` |
| Env | `~/grafana-host/tg_bot/tg_bot.env` |
| Systemd | `tg-bot.service` |
| Утренний отчёт | `~/grafana-host/scripts/morning_report.py` |

### Возможности бота

- `/menu` → навигация по функциям
- Отчёт по площадке (ZEL/APR/KRG/DLP/MSK) за 6/12/24/72ч + текущие проблемы → HTML-документ
- Фильтрация алертов по метке `site`

---

## Сетевой контур (Доступность)

### Мониторинг каналов связи

- **Job**: `site_ping` (blackbox ICMP)
- **Таргеты**: шлюзы площадок по ISP1 и ISP2

### Алерты (`links.yml`)

| Алерт | Условие | Метки |
|---|---|---|
| `MonitoringGatewayDown` | Шлюз мониторинга недоступен | `system=network` |
| `SiteUnreachable` | Площадка недоступна | `system=network` |
| `SitePacketLoss` | Потери пакетов | `system=network` |
| `SiteLatencyHigh` | Высокая задержка | `system=network` |
| `InternetDown` | Интернет недоступен | `system=network` |

Все алерты → `receiver: telegram-network` (без дублирования в основной бот).

`SiteUnreachable` подавляет остальные алерты по той же площадке (inhibit_rules).

---

## Перенос дашборда VPN·SA из Zabbix

**Источник**: Zabbix 7.0.28, dashboard id=47 «VPN · SA и источники», 10 вкладок

### Статус вкладок

| Вкладка | Статус |
|---|---|
| 1. Обзор · тест | В процессе (40 панелей Stat, проблема с group-фильтром) |
| 2–10. Остальные | Не начаты |

### Скрипты

| Скрипт | Путь | Роль |
|---|---|---|
| `build_vpn_sa_tab1.py` | `~/grafana-host/` | Вкладка 1 (Stat-панели) |
| `vpn_alerts.py` | `~/grafana-host/scripts/` | Правила алертов VPN (20 каналов ISP1/ISP2) |

### Проблема «No data»

Причина: `group_filter = "Network / VPN channels matrix"` подходит только для хостов `VPN-MATRIX-*`. Хосты вкладки 1 (`VPN-EXTERNAL-TEST-*`, `APR-WH-*`, etc.) — в другой группе Zabbix.

**Исправление**: поменять `group_filter` на `"*"` для не-MATRIX хостов; заголовочные панели (без реального itemid) → тип `text`.

Плагин Zabbix в Grafana фильтрует Host по **видимому имени** (`name`), не по техническому `host`. `VPN-MATRIX-vpn-16-17-MSK` в Host даёт `frames: []`; нужно `MSK → ZEL · ISP1`.

Рабочий дашборд матрицы (ICMP / потери / RTT по всем каналам группы): uid `vpn-matrix`, JSON `grafana/vpn-matrix-dashboard.json`.

Импорт через API требует роль Editor/Admin (`dashboards:create` или `dashboards:write`). Токен, которым ходили в `/api/ds/query`, для записи дашборда недостаточен.

Через API (токен Editor):

```bash
curl -sk -X POST "https://localhost/api/dashboards/db" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $GTOKEN" \
  -d @grafana/vpn-matrix-import-body.json
```

Через UI: Dashboards → New → Import → файл `grafana/vpn-matrix-dashboard.json` (не `*-import-body.json`).

### Данные item_hosts.json

Файл `/home/graf/item_hosts.json` — 419 itemid с полями `host`, `name`, `item`, `key`.

Ключевые группы хостов:

| Хост-паттерн | Роль в дашборде |
|---|---|
| `VPN-MATRIX-*` | Данные по каналам (матрица ISP1/ISP2) |
| `VPN-EXTERNAL-TEST-*` | Интернет-доступность по площадкам |
| `*-DC-FW-1`, `*-DC-R-1` | ASA/интерфейсы (SA-объекты, ICMP AS) |
| `VPN-MESH-SOURCES` | Источники VPN |
| `VPN-WAN-IP-FROM-*` | WAN IP площадок |

---

## Алерты VPN-каналов (vpn_alerts.py)

- **20 каналов** ISP1/ISP2 между всеми площадками
- Данные из Zabbix через Grafana datasource
- Метка: `system="vpn"`
- Ссылается на дашборд `https://grafana.brighttech.ru/d/vpn-zbx`
- Подключается к Alertmanager напрямую
- Статус: **готов к запуску** (`python3 vpn_alerts.py --apply`)

---

## Pending задачи

| # | Задача | Статус |
|---|---|---|
| 1 | Исправить group-фильтр в `build_vpn_sa_tab1.py` и проверить данные | ⏳ |
| 2 | Завершить смену прокси alertmanager (xray на 31.76.19.123:9444) | ⏳ |
| 3 | `vpn_alerts.py --apply` — создать правила алертов VPN | ⏳ |
| 4 | Отозвать токен Zabbix API (0dcc046b… светился в чате) | ❗ |
| 5 | Запрос данных у сетевиков (9 пунктов) | ⏳ |
| 6 | Добавить вкладки 2–10 в дашборд VPN·SA | ⏳ |
| 7 | Мониторинг Trassir-серверов (HTTP /health, ICMP, exporter) | 📋 |

