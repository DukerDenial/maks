# Статус: схема VPN и дашборд Grafana

Дата сверки: 7 декабря 2026. Источники: `vpn-scheme-2026-12-03.md`, живые запросы к Grafana/Zabbix с `zel-pl-graf`, PR [#2](https://github.com/DukerDenial/maks/pull/2).

---

## Сделано

### Схема VPN (документ на 3 декабря)

- Разобрана двуххоповая схема: RU relay `193.233.112.89` → DE `43.245.226.95` (VLESS+XHTTP).
- Helsinki (`31.76.19.123` и старые `152.234.227.x`) в VPN-схеме не участвует.
- Зафиксированы ufw, ACME (сертификат на IP релея, shortlived до **9 декабря 22:04 GMT**), клиентский профиль бота (`LINK_SNI=none`, `LINK_INSECURE=0`, path `/gl-assets`).
- Отчёт по схеме: canvas [Анализ VPN-схемы 3 декабря 2026](https://cursor.com/canvas/store-bf7f64af-99fc-46a1-a646-368aa477751c/f542953a-5f71-41a6-ad2d-7259fdd936ba).

### Почему Grafana давала `frames: []`

- `status: 200` + пустые кадры = плагин не нашёл **item’ов**, а не «нет истории за час».
- Прямой `host.get` на `zabbix.brighttech.ru` без Zabbix-токена: `Not authorized` (Grafana `GTOKEN` туда не подходит).
- Через Grafana resource `zabbix-api` хосты матрицы **видны**, группа `Network / VPN channels matrix`, `status: 0`.
- Хост `VPN-MATRIX-vpn-16-17-MSK` существует (`hostid` 11524), видимое имя **`MSK → ZEL · ISP1`**.
- Плагин фильтрует `host.filter` по **видимому `name`**, не по техническому `host`. Запрос с `VPN-MATRIX-vpn-16-17-MSK` → пусто; с `/MSK.*ZEL.*ISP1/` → данные.
- На 11524 пять живых item’ов:

  | name | key | lastvalue (на момент проверки) |
  |---|---|---|
  | ICMP | `icmpping[10.255.255.17,…]` | 1 (up) |
  | Потери | `icmppingloss[…]` | 0 |
  | RTT мин. | `icmppingsec[…,min]` | ~5.3 мс |
  | RTT сред. | `icmppingsec[…,avg]` | ~6.6 мс |
  | RTT макс. | `icmppingsec[…,max]` | ~7.8 мс |

- Overlay `10.255.255.17` — сторона ZEL туннеля `vpn-16-17`, не WAN.

### Дашборд в репозитории (ещё не в Grafana)

Файлы в `grafana/`:

| Файл | Назначение |
|---|---|
| `vpn-matrix-dashboard.json` | Импорт через **UI** |
| `vpn-matrix-import-body.json` | Импорт через **API** (`POST /api/dashboards/db`) |
| `build_vpn_matrix_dashboard.py` | Пересборка JSON |
| `import-vpn-matrix.sh` | Обёртка API-импорта |

Состав uid `vpn-matrix`:

- обзор ICMP / потери / RTT сред. по всем каналам (`host` regex `/→/`);
- переменная **Канал** (по умолчанию `MSK → ZEL · ISP1`);
- детализация ICMP, потери, три RTT + графики.

PR: https://github.com/DukerDenial/maks/pull/2  
Сырой JSON: `https://raw.githubusercontent.com/DukerDenial/maks/cursor/vpn-matrix-dashboard-f398/grafana/vpn-matrix-dashboard.json`

---

## Нужно доделать

### Блокер: дашборд не создан в Grafana

Попытка `POST /api/dashboards/db` с тем же токеном, что для `/api/ds/query`:

`Access denied` — нужны `dashboards:create` или `dashboards:write` (роль **Editor/Admin**, не Viewer).

Дальше:

- `/api/user` + service account → `Unauthorized` (так и должно быть).
- Новая SSH-сессия: `GTOKEN` пуст.
- `/api/org` без токена → **200**, орг Brighttech: на localhost включён **anonymous Viewer**.
- `read -s` / вставка блока команд → длина токена 0.
- `GTOKEN=$(tr … < /tmp/.gtoken)` → файла нет: `cat`/`nano` с токеном не сохранили.

**Что сделать человеку с правом Editor:**

1. Grafana UI → Dashboards → Import → `vpn-matrix-dashboard.json` (не `*-import-body.json`).
2. Либо service account **Editor** + `POST /api/dashboards/db` с `vpn-matrix-import-body.json`.
3. Открыть https://grafana.brighttech.ru/d/vpn-matrix и проверить сетку ICMP (не пустая) и канал `MSK → ZEL · ISP1` = UP.

Токен в чат не класть. В nano: вставить токен → `Ctrl+O` Enter → `Ctrl+X` → потом `ls -l /tmp/.gtoken` (size > 0).

### Grafana / Zabbix (не матрица)

- Вкладка 1 «VPN · SA и источники» (`vpn-sa-src`): хосты `VPN-EXTERNAL-TEST-*`, ASA и т.д. **не** в группе матрицы — нужен другой group-фильтр или `/.*/`; заголовки без itemid → text. Скрипт `build_vpn_sa_tab1.py` на сервере не правили.
- Вкладки 2–10 Zabbix dashboard id=47 — не переносились.
- В Host-фильтрах нельзя подставлять технические `VPN-MATRIX-*` из `item_hosts.json`.
- `vpn_alerts.py --apply` не запускали.
- Токен Zabbix API, который светился в чате (`0dcc046b…`) — отозвать, если ещё не отозван.

### Расхождение мониторинга и VPN-схемы

- В схеме `:9444` релея → `43.245.226.95`.
- В `grafana_monitoring_overview(1).md` цепочка Telegram-прокси всё ещё Helsinki `31.76.19.123`, плюс в том файле лежит пароль прокси — убрать из git и сверить nginx `proxy.conf` на debian12.

### Операционка VPN-схемы (чеклист из документа, не выполнялся здесь)

- [ ] Закомментировать `panel.conf`, панель 3x-ui не открывается снаружи.
- [ ] Сменить `webBasePath` в x-ui.
- [ ] SSH: `PasswordAuthentication no`, fail2ban, ограничить `:22`.
- [ ] 7–8 декабря: `certbot certificates` (notAfter 9 дек 22:04 GMT).
- [ ] Алерт на сертификат &lt; 36 часов в Grafana/Alertmanager.
- [ ] Раздать новые ссылки из бота.
- [ ] Проверить ПК с Kaspersky.

---

## Коротко

| Тема | Состояние |
|---|---|
| Понимание VPN-схемы | Готово |
| Причина No data в Grafana | Готово (видимое имя vs `host`) |
| Данные матрицы Zabbix | Живые (проверено на 16–17 MSK) |
| JSON дашборда `vpn-matrix` | В git / PR #2 |
| Дашборд в Grafana Brighttech | **Нет** — нет прав записи и не введён токен |
| Клон 10 вкладок Zabbix SA | Не делался |
| Харденинг VPN / сертификат | По чеклисту схемы, не закрыто |
