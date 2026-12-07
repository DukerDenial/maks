# VPN · обзор площадок в Grafana

Скрипты для хоста `zel-pl-graf` (`~/grafana-host` можно положить рядом).
Цель — вкладка как в Zabbix dashboard id=47 «VPN - ОБЗОР ПЛОЩАДОК», без «No data».

## Почему Explore живой, а дашборд и curl пустые

1. **`/api/ds/query` без Grafana Bearer** часто отвечает HTTP 200 и `"frames": []`.
   Это не «в Zabbix нет данных». Nginx на 443 → контейнер Grafana (не `:3000`).
2. **Фильтр итема `/.*/`** плагин alexanderzobnin часто отбрасывает как слишком широкий.
   В Explore вы выбирали конкретный ICMP — поэтому там кадры были.
3. Поле Host в Explore для канала — это **имя итема** (`ZEL → APR · ISP1`), не technical host.
   Technical host вида `VPN-MATRIX-vpn-16-17-MSK`. Плагин в дашборде фильтрует по **visible name**.
4. `VPN-EXTERNAL-TEST-*` **есть** в группе `Network / VPN channels matrix`.
   Пустые кадры на них были из‑за п.1–2, а не только из‑за «другой группы».
   Файрволы WAN (`APR-WH-FW-1` и т.п.) по-прежнему могут быть в другой группе — для них group=`*` или имя их группы.

Grafana слушает `0.0.0.0:443→3000`. Запросы только на `https://localhost` (или `https://grafana.brighttech.ru`).

## Токены

Токен Zabbix, который светился в чате, **отозвать** и выпустить новый (только read).
В репозиторий токены не класть.

```bash
cd grafana-vpn-sa
cp .env.example .env
# ZABBIX_TOKEN  — API token Zabbix
# GRAFANA_TOKEN — Administration → Service accounts → Admin → Add token
```

## Порядок на zel-pl-graf

```bash
cd grafana-vpn-sa
python3 discover_zabbix.py
# cache/zabbix_inventory.json + печать итемов EXTERNAL-TEST / STATUS / FW / «→»

python3 probe_grafana.py
# должен показать frames>0 на узком item ICMP, и 0 на /.*/

python3 build_overview_dashboard.py
# cache/vpn_sa_overview.json
# cache/mapping_report.txt  — что не сопоставилось

python3 apply_dashboard.py
```

Откройте дашборд `VPN · SA и источники`, диапазон **Last 1 hour**, uid `vpn-sa-src`.

Если в `mapping_report.txt` есть `ИТЕМ НЕ НАЙДЕН` — допишите точное `name` итема в
`build_overview_dashboard.py` (`pick_item` / `item_filter`) и соберите снова.

## Макет вкладки

Верх: филиал · источник (VPN-MATRIX-STATUS) · возраст proxy · Google · CF · WAN ISP1 · WAN ISP2.

Низ: межплощадочный ICMP 5×5, в клетке ISP1/ISP2. Подписи провайдеров как в Zabbix
(APR Ростелеком/Mosline, MSK Citytelecom/МТС, ZEL Mastertel/Dataplanet,
KRG Ростелеком/МТС, DLP Ростелеком/Naukanet).

Яндекс в Zabbix на этой вкладке нет — в Grafana его не рисуем.

## Проверка одного запроса вручную

```bash
# GRAFANA_TOKEN уже в окружении
python3 - <<'PY'
from lib import grafana_post, load_dotenv, ds_uid, ds_type
load_dotenv()
print(grafana_post("/api/ds/query", {
  "from": "now-1h", "to": "now",
  "queries": [{
    "refId": "A",
    "datasource": {"type": ds_type(), "uid": ds_uid()},
    "schema": 13, "queryType": "0",
    "group": {"filter": "Network / VPN channels matrix"},
    "host": {"filter": "VPN-MATRIX-vpn-16-17-MSK"},
    "item": {"filter": "ICMP"},
    "application": {"filter": ""}, "itemTag": {"filter": ""},
    "functions": [], "mode": 0,
    "options": {"showDisabledItems": False, "skipEmptyValues": False,
                "disableDataAlignment": False, "useZabbixValueMapping": True},
    "resultFormat": "time_series",
  }],
}))
PY
```

Если и это пусто — в выводе `discover_zabbix.py` возьмите **visible name** хоста
и точное имя итема и подставьте их в `host.filter` / `item.filter`.
