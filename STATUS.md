# Статус Grafana (VPN-матрица)

Дата сверки: 7 декабря 2026. PR [#2](https://github.com/DukerDenial/maks/pull/2).

---

## Сделано

### Почему панели были «No data»

- `POST /api/ds/query` → `status: 200`, `frames: []` значит: плагин не нашёл item’ов, а не «нет точек за час».
- Datasource Zabbix: `alexanderzobnin-zabbix-datasource`, uid `eg36e43lolfy8a`.
- Grafana Bearer **не** подходит для прямого `http://zabbix.brighttech.ru/api_jsonrpc.php` (`Not authorized`). Обход: `POST /api/datasources/uid/eg36e43lolfy8a/resources/zabbix-api`.
- Хосты `VPN-MATRIX-*` есть, группа `Network / VPN channels matrix`, `status: 0`. API-пользователь datasource группу видит.
- Плагин фильтрует Host по **видимому имени** (`name`), не по техническому `host`.
  - не работает: `VPN-MATRIX-vpn-16-17-MSK`
  - работает: `MSK → ZEL · ISP1` или `/MSK.*ZEL.*ISP1/`
- Проверка Metrics по этому хосту (`hostid` 11524) вернула кадры.

### Item’ы канала MSK → ZEL · ISP1

| name (фильтр Item в Grafana) | key | lastvalue |
|---|---|---|
| ICMP | `icmpping[10.255.255.17,…]` | 1 |
| Потери | `icmppingloss[…]` | 0 |
| RTT мин. | `icmppingsec[…,min]` | ~5.3 мс |
| RTT сред. | `icmppingsec[…,avg]` | ~6.6 мс |
| RTT макс. | `icmppingsec[…,max]` | ~7.8 мс |

В панелях: Group = `Network / VPN channels matrix`, Host = видимое имя, Item = видимое имя (`ICMP`, не `key_`).

### JSON дашборда (в git, не в инстансе)

uid `vpn-matrix`, файлы `grafana/`:

| Файл | Куда |
|---|---|
| `vpn-matrix-dashboard.json` | UI: Dashboards → Import |
| `vpn-matrix-import-body.json` | `POST /api/dashboards/db` |
| `build_vpn_matrix_dashboard.py` | пересборка |
| `import-vpn-matrix.sh` | обёртка API |

Панели: квадратная матрица 5×5 как в Zabbix (APR/MSK/ZEL/KRG/DLP), в ячейке ISP1 и ISP2 (Потери %), диагональ «—», ниже графики `$channel`.

Сырой JSON:  
https://raw.githubusercontent.com/DukerDenial/maks/cursor/vpn-matrix-dashboard-f398/grafana/vpn-matrix-dashboard.json

---

## Нужно доделать

### Блокер — дашборда нет в Grafana Brighttech

| Попытка | Результат |
|---|---|
| `POST /api/dashboards/db` тем же токеном, что `/api/ds/query` | `Access denied`: нужны `dashboards:create` / `dashboards:write` |
| `GET /api/user` + service account | `Unauthorized` (для SA так и есть) |
| Новая SSH-сессия | `GTOKEN` пуст |
| `GET /api/org` без токена | 200, орг Brighttech → anonymous Viewer на localhost |
| `read -s` / вставка нескольких команд | длина токена 0 |
| `GTOKEN=$(tr … < /tmp/.gtoken)` | файла нет |

Импорт сделает человек с **Editor/Admin**:

1. UI → Import → `vpn-matrix-dashboard.json` (не `*-import-body.json`).
2. Или SA с ролью Editor + API-тело.
3. Проверка: https://grafana.brighttech.ru/d/vpn-matrix — сетка ICMP не пустая, `MSK → ZEL · ISP1` = UP.

Токен в чат не класть. Файл токена: `nano /tmp/.gtoken` → вставить → `Ctrl+O` Enter → `Ctrl+X` → `ls -l` (size > 0).

### Остальной Grafana (не блокер этого дашборда)

- `vpn-sa-src` вкладка 1: группа матрицы не покрывает `VPN-EXTERNAL-TEST-*` / ASA; `build_vpn_sa_tab1.py` на сервере не меняли. Host там тоже должен быть видимым именем.
- Вкладки 2–10 Zabbix id=47 не переносились.
- `vpn_alerts.py --apply` не запускали.
- В `grafana_monitoring_overview(1).md` прокси Alertmanager всё ещё Helsinki и там пароль — расходится с VPN-схемой (DE `:9444`).
- Отозвать старый Zabbix API token из чата, если ещё жив.

---

## Коротко

| | |
|---|---|
| Диагноз No data | готово |
| Запрос Metrics по матрице | данные есть |
| JSON `vpn-matrix` | в git |
| Дашборд в Grafana | **нет** — нет Editor и не сохранён токен |
| Клон SA на 10 вкладок | не делался |
