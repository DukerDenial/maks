#!/usr/bin/env python3
"""Дашборд Grafana «VPN · ИНТЕРФЕЙСЫ ASA / SNMP ifOperStatus».

Перенос виджета Zabbix: по строке — firewall площадки, в ячейке
ifOperStatus туннеля к пиру (ISP1/ISP2) по overlay 10.255.255.x.
Host — видимое имя ASA из уже рабочего vpn-overview.
Item — regex по overlay-IP (уникален в имени/подписи Zabbix).
"""

from __future__ import annotations

import json
from pathlib import Path

DS_NAME = "eg36e43lolfy8a"

# Видимые имена ASA — как в vpn-overview (вкладка тест WAN ifOperStatus).
FW = {
    "APR": "APR-WH-DC-FW-1:1",
    "MSK": "MSK-TW-DC-FW-1",
    "ZEL": "ZEL-PL1-DC-F1-FW-1:1",
    "KRG": "KRG-PL1-DC-FW:1",
    "DLP": "DLP-PL1.5-DC-FW-1:1",
}

SITES = ["APR", "MSK", "ZEL", "KRG", "DLP"]
PEERS = {
    "APR": ["MSK", "ZEL", "KRG", "DLP"],
    "MSK": ["APR", "ZEL", "KRG", "DLP"],
    "ZEL": ["APR", "MSK", "KRG", "DLP"],
    "KRG": ["APR", "MSK", "ZEL", "DLP"],
    "DLP": ["APR", "MSK", "ZEL", "KRG"],
}

# Overlay IP на стороне строки (локальный ASA), со скрина Zabbix.
# (площадка, пир, isp) -> 10.255.255.x
IP = {
    ("APR", "MSK", 1): "10.255.255.32",
    ("APR", "MSK", 2): "10.255.255.34",
    ("APR", "ZEL", 1): "10.255.255.21",
    ("APR", "ZEL", 2): "10.255.255.23",
    ("APR", "KRG", 1): "10.255.255.65",
    ("APR", "KRG", 2): "10.255.255.67",
    ("APR", "DLP", 1): "10.255.255.44",
    ("APR", "DLP", 2): "10.255.255.46",
    ("MSK", "APR", 1): "10.255.255.33",
    ("MSK", "APR", 2): "10.255.255.35",
    ("MSK", "ZEL", 1): "10.255.255.16",
    ("MSK", "ZEL", 2): "10.255.255.18",
    ("MSK", "KRG", 1): "10.255.255.70",
    ("MSK", "KRG", 2): "10.255.255.68",
    ("MSK", "DLP", 1): "10.255.255.83",
    ("MSK", "DLP", 2): "10.255.255.85",
    ("ZEL", "APR", 1): "10.255.255.20",
    ("ZEL", "APR", 2): "10.255.255.22",
    ("ZEL", "MSK", 1): "10.255.255.17",
    ("ZEL", "MSK", 2): "10.255.255.19",
    ("ZEL", "KRG", 1): "10.255.255.77",
    ("ZEL", "KRG", 2): "10.255.255.79",
    ("ZEL", "DLP", 1): "10.255.255.48",
    ("ZEL", "DLP", 2): "10.255.255.50",
    ("KRG", "APR", 1): "10.255.255.64",
    ("KRG", "APR", 2): "10.255.255.66",
    ("KRG", "MSK", 1): "10.255.255.71",
    ("KRG", "MSK", 2): "10.255.255.69",
    ("KRG", "ZEL", 1): "10.255.255.76",
    ("KRG", "ZEL", 2): "10.255.255.78",
    ("KRG", "DLP", 1): "10.255.255.72",
    ("KRG", "DLP", 2): "10.255.255.74",
    ("DLP", "APR", 1): "10.255.255.45",
    ("DLP", "APR", 2): "10.255.255.47",
    ("DLP", "MSK", 1): "10.255.255.82",
    ("DLP", "MSK", 2): "10.255.255.84",
    ("DLP", "ZEL", 1): "10.255.255.49",
    ("DLP", "ZEL", 2): "10.255.255.51",
    ("DLP", "KRG", 1): "10.255.255.73",
    ("DLP", "KRG", 2): "10.255.255.75",
}

SITE_TITLE = {
    "APR": "APR · интерфейсы VPN · окно 60 с",
    "MSK": "MSK · интерфейсы VPN · окно 2 мин",
    "ZEL": "ZEL · интерфейсы VPN · окно 2 мин",
    "KRG": "KRG · интерфейсы VPN · окно 2 мин",
    "DLP": "DLP · интерфейсы VPN · окно 2 мин",
}


def ip_regex(ip: str) -> str:
    return "/" + ip.replace(".", r"\.") + "/"


def zbx_query(host: str, item: str) -> dict:
    return {
        "kind": "PanelQuery",
        "spec": {
            "query": {
                "kind": "DataQuery",
                "group": "alexanderzobnin-zabbix-datasource",
                "version": "v0",
                "datasource": {"name": DS_NAME},
                "spec": {
                    "application": {"filter": ""},
                    "countTriggersBy": "",
                    "evaltype": "0",
                    "functions": [],
                    "group": {"filter": "/.*/"},
                    "host": {"filter": host},
                    "item": {"filter": item},
                    "itemTag": {"filter": ""},
                    "macro": {"filter": ""},
                    "options": {
                        "count": False,
                        "disableDataAlignment": False,
                        "showDisabledItems": False,
                        "skipEmptyValues": False,
                        "useTrends": "default",
                        "useZabbixValueMapping": False,
                    },
                    "proxy": {"filter": ""},
                    "queryType": "0",
                    "resultFormat": "time_series",
                    "schema": 13,
                    "table": {"skipEmptyValues": False},
                    "tags": {"filter": ""},
                    "textFilter": "",
                    "trigger": {"filter": ""},
                },
            },
            "refId": "A",
            "hidden": False,
        },
    }


def text_el(pid: int, md: str) -> dict:
    return {
        "kind": "Panel",
        "spec": {
            "id": pid,
            "title": "",
            "description": "",
            "links": [],
            "data": {
                "kind": "QueryGroup",
                "spec": {"queries": [], "transformations": [], "queryOptions": {}},
            },
            "vizConfig": {
                "kind": "VizConfig",
                "group": "text",
                "version": "13.0.1",
                "spec": {
                    "options": {
                        "code": {
                            "language": "plaintext",
                            "showLineNumbers": False,
                            "showMiniMap": False,
                        },
                        "content": md,
                        "mode": "markdown",
                    },
                    "fieldConfig": {"defaults": {}, "overrides": []},
                },
            },
        },
    }


def stat_ifoper(pid: int, host: str, item: str, title: str, description: str) -> dict:
    return {
        "kind": "Panel",
        "spec": {
            "id": pid,
            "title": title,
            "description": description,
            "links": [],
            "data": {
                "kind": "QueryGroup",
                "spec": {
                    "queries": [zbx_query(host, item)],
                    "transformations": [],
                    "queryOptions": {},
                },
            },
            "vizConfig": {
                "kind": "VizConfig",
                "group": "stat",
                "version": "13.0.1",
                "spec": {
                    "options": {
                        "colorMode": "background",
                        "graphMode": "none",
                        "justifyMode": "center",
                        "orientation": "auto",
                        "percentChangeColorMode": "standard",
                        "reduceOptions": {
                            "calcs": ["lastNotNull"],
                            "fields": "",
                            "values": False,
                        },
                        "showPercentChange": False,
                        "textMode": "value",
                        "wideLayout": True,
                    },
                    "fieldConfig": {
                        "defaults": {
                            "unit": "none",
                            "noValue": "нет данных",
                            "mappings": [
                                {
                                    "type": "value",
                                    "options": {
                                        "0": {
                                            "text": "DOWN",
                                            "color": "red",
                                            "index": 0,
                                        },
                                        "1": {
                                            "text": "Интерфейс UP (1)",
                                            "color": "green",
                                            "index": 1,
                                        },
                                        "2": {
                                            "text": "DOWN (2)",
                                            "color": "red",
                                            "index": 2,
                                        },
                                    },
                                }
                            ],
                            "thresholds": {
                                "mode": "absolute",
                                "steps": [
                                    {"value": 0, "color": "red"},
                                    {"value": 1, "color": "green"},
                                ],
                            },
                            "color": {"mode": "thresholds"},
                        },
                        "overrides": [],
                    },
                },
            },
        },
    }


def stat_snmp(pid: int, host: str, site: str) -> dict:
    return {
        "kind": "Panel",
        "spec": {
            "id": pid,
            "title": f"{site} · запросы SNMP / 2 мин",
            "description": host,
            "links": [],
            "data": {
                "kind": "QueryGroup",
                "spec": {
                    "queries": [zbx_query(host, "/запросы SNMP/")],
                    "transformations": [],
                    "queryOptions": {},
                },
            },
            "vizConfig": {
                "kind": "VizConfig",
                "group": "stat",
                "version": "13.0.1",
                "spec": {
                    "options": {
                        "colorMode": "background",
                        "graphMode": "none",
                        "justifyMode": "center",
                        "orientation": "auto",
                        "percentChangeColorMode": "standard",
                        "reduceOptions": {
                            "calcs": ["lastNotNull"],
                            "fields": "",
                            "values": False,
                        },
                        "showPercentChange": False,
                        "textMode": "value_and_name",
                        "wideLayout": True,
                    },
                    "fieldConfig": {
                        "defaults": {
                            "unit": "none",
                            "noValue": "нет данных",
                            "thresholds": {
                                "mode": "absolute",
                                "steps": [{"value": 0, "color": "#1b2838"}],
                            },
                            "color": {"mode": "thresholds"},
                        },
                        "overrides": [],
                    },
                },
            },
        },
    }


def grid_item(name: str, x: int, y: int, w: int, h: int) -> dict:
    return {
        "kind": "GridLayoutItem",
        "spec": {
            "x": x,
            "y": y,
            "width": w,
            "height": h,
            "element": {"kind": "ElementReference", "name": name},
        },
    }


elements: dict = {}
items: list = []
pid = 1

# Шапка
elements["panel-1"] = text_el(
    pid,
    "**VPN · ИНТЕРФЕЙСЫ ASA / SNMP ifOperStatus**  \n"
    "APR: окно 60 с · MSK/ZEL/KRG/DLP: окно 2 мин",
)
items.append(grid_item("panel-1", 0, 0, 24, 2))
pid += 1

CELL_H = 4
HEAD_H = 2
y = 2

for site in SITES:
    peers = PEERS[site]
    has_snmp = site != "APR"
    col_w = 5 if has_snmp else 6
    host = FW[site]

    hname = f"panel-{pid}"
    elements[hname] = text_el(pid, f"**{SITE_TITLE[site]}**")
    items.append(grid_item(hname, 0, y, col_w * 4, HEAD_H))
    pid += 1
    y += HEAD_H

    snmp_y = y
    for isp in (1, 2):
        for ci, peer in enumerate(peers):
            ip = IP[(site, peer, isp)]
            title = f"{peer} · ISP{isp} · {ip}"
            desc = f"{site} {host} → {peer} ISP{isp} overlay {ip}"
            name = f"panel-{pid}"
            elements[name] = stat_ifoper(pid, host, ip_regex(ip), title, desc)
            items.append(grid_item(name, ci * col_w, y, col_w, CELL_H))
            pid += 1
        y += CELL_H

    if has_snmp:
        name = f"panel-{pid}"
        elements[name] = stat_snmp(pid, host, site)
        items.append(grid_item(name, 20, snmp_y, 4, CELL_H * 2))
        pid += 1

elements[f"panel-{pid}"] = text_el(
    pid,
    "Серый — нет достоверных данных. "
    "UP интерфейса не подтверждает IPsec SA или VPN. "
    "Значение 1 = ifOperStatus up. Host — ASA площадки-строки.",
)
items.append(grid_item(f"panel-{pid}", 0, y, 24, 2))

dashboard = {
    "apiVersion": "dashboard.grafana.app/v2",
    "kind": "Dashboard",
    "metadata": {
        "name": "vpn-asa-ifoper",
        "namespace": "default",
    },
    "spec": {
        "annotations": [
            {
                "kind": "AnnotationQuery",
                "spec": {
                    "query": {
                        "kind": "DataQuery",
                        "group": "grafana",
                        "version": "v0",
                        "datasource": {"name": "-- Grafana --"},
                        "spec": {},
                    },
                    "enable": True,
                    "hide": True,
                    "iconColor": "rgba(0, 211, 255, 1)",
                    "name": "Annotations & Alerts",
                    "builtIn": True,
                },
            }
        ],
        "cursorSync": "Off",
        "editable": True,
        "elements": elements,
        "layout": {
            "kind": "GridLayout",
            "spec": {"items": items},
        },
        "links": [],
        "liveNow": False,
        "preload": False,
        "tags": ["vpn", "zabbix", "asa", "snmp"],
        "timeSettings": {
            "timezone": "browser",
            "from": "now-6h",
            "to": "now",
            "autoRefresh": "30s",
            "autoRefreshIntervals": [
                "5s",
                "10s",
                "30s",
                "1m",
                "5m",
                "15m",
                "30m",
                "1h",
                "2h",
                "1d",
            ],
            "hideTimepicker": False,
            "fiscalYearStartMonth": 0,
        },
        "title": "VPN · ИНТЕРФЕЙСЫ ASA / SNMP ifOperStatus",
        "variables": [],
    },
}

out = Path(__file__).with_name("vpn-asa-ifoper-dashboard.json")
out.write_text(json.dumps(dashboard, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(f"wrote {out} panels={len(elements)}")
