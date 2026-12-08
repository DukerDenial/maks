#!/usr/bin/env python3
"""Grafana 1-в-1 к вкладке Zabbix «VPN · ИНТЕРФЕЙСЫ ASA / SNMP ifOperStatus»."""

from __future__ import annotations

import json
import re
from pathlib import Path

DS_NAME = "eg36e43lolfy8a"
DOT = "\u00b7"
ARROW = "\u2192"

# Видимые имена ASA (vpn-overview). В запросе — regex по стволу, чтобы поймать :1.
FW_RE = {
    "APR": r"/APR-WH-DC-FW/",
    "MSK": r"/MSK-TW-DC-FW/",
    "ZEL": r"/ZEL-PL1-DC-F1-FW/",
    "KRG": r"/KRG-PL1-DC-FW/",
    "DLP": r"/DLP-PL1\.5-DC-FW/",
}

SITES = ["APR", "MSK", "ZEL", "KRG", "DLP"]
PEERS = {
    "APR": ["MSK", "ZEL", "KRG", "DLP"],
    "MSK": ["APR", "ZEL", "KRG", "DLP"],
    "ZEL": ["APR", "MSK", "KRG", "DLP"],
    "KRG": ["APR", "MSK", "ZEL", "DLP"],
    "DLP": ["APR", "MSK", "ZEL", "KRG"],
}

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
    "APR": "APR \u00b7 \u0438\u043d\u0442\u0435\u0440\u0444\u0435\u0439\u0441\u044b VPN \u00b7 \u043e\u043a\u043d\u043e 60 \u0441",
    "MSK": "MSK \u00b7 \u0438\u043d\u0442\u0435\u0440\u0444\u0435\u0439\u0441\u044b VPN \u00b7 \u043e\u043a\u043d\u043e 2 \u043c\u0438\u043d",
    "ZEL": "ZEL \u00b7 \u0438\u043d\u0442\u0435\u0440\u0444\u0435\u0439\u0441\u044b VPN \u00b7 \u043e\u043a\u043d\u043e 2 \u043c\u0438\u043d",
    "KRG": "KRG \u00b7 \u0438\u043d\u0442\u0435\u0440\u0444\u0435\u0439\u0441\u044b VPN \u00b7 \u043e\u043a\u043d\u043e 2 \u043c\u0438\u043d",
    "DLP": "DLP \u00b7 \u0438\u043d\u0442\u0435\u0440\u0444\u0435\u0439\u0441\u044b VPN \u00b7 \u043e\u043a\u043d\u043e 2 \u043c\u0438\u043d",
}

GREEN = "#0d4a3c"
RED = "#8b1e1e"
GRAY = "#2a3544"
SNMP_BG = "#1a2332"


def rx_or(*parts: str) -> str:
    return "/" + "|".join(parts) + "/"


def item_filter(site: str, peer: str, isp: int, ip: str) -> str:
    """Имя виджета Zabbix + TEST-шаблон + IP (плагин фильтрует по name)."""
    label = f"{peer} {DOT} ISP{isp} {DOT} {ip}"
    tooltip = f"{peer} {ARROW} {site} {DOT} ISP{isp}"
    test_a = f"TEST {DOT} {peer} ISP{isp}"
    test_b = f"TEST {DOT} {site} {peer} ISP{isp}"
    return rx_or(
        re.escape(label),
        re.escape(tooltip),
        re.escape(test_a),
        re.escape(test_b),
        re.escape(ip),
    )


def caption(peer: str, isp: int, ip: str) -> str:
    return f"{peer} {DOT} ISP{isp} {DOT} {ip}"


def zbx_query(host: str, item: str, mapping: bool = True) -> dict:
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
                        "showDisabledItems": True,
                        "skipEmptyValues": False,
                        "useTrends": "default",
                        "useZabbixValueMapping": mapping,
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


def stat_ifoper(pid: int, host: str, item: str, label: str) -> dict:
    return {
        "kind": "Panel",
        "spec": {
            "id": pid,
            "title": "",
            "description": label,
            "links": [],
            "data": {
                "kind": "QueryGroup",
                "spec": {
                    "queries": [zbx_query(host, item, True)],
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
                        "text": {"titleSize": 11, "valueSize": 14},
                    },
                    "fieldConfig": {
                        "defaults": {
                            "displayName": label,
                            "unit": "none",
                            "noValue": "нет данных",
                            "mappings": [
                                {
                                    "type": "value",
                                    "options": {
                                        "0": {
                                            "text": "DOWN",
                                            "color": RED,
                                            "index": 0,
                                        },
                                        "1": {
                                            "text": "\u0418\u043d\u0442\u0435\u0440\u0444\u0435\u0439\u0441 UP (1)",
                                            "color": GREEN,
                                            "index": 1,
                                        },
                                        "2": {
                                            "text": "DOWN (2)",
                                            "color": RED,
                                            "index": 2,
                                        },
                                    },
                                }
                            ],
                            "thresholds": {
                                "mode": "absolute",
                                "steps": [
                                    {"value": None, "color": GRAY},
                                    {"value": 0, "color": RED},
                                    {"value": 1, "color": GREEN},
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
    label = f"{site} {DOT} \u0437\u0430\u043f\u0440\u043e\u0441\u044b SNMP / 2 \u043c\u0438\u043d"
    item = rx_or(
        re.escape(label),
        re.escape(f"{site} {DOT} запросы SNMP"),
        "запросы SNMP",
    )
    return {
        "kind": "Panel",
        "spec": {
            "id": pid,
            "title": "",
            "description": label,
            "links": [],
            "data": {
                "kind": "QueryGroup",
                "spec": {
                    "queries": [zbx_query(host, item, False)],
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
                        "text": {"titleSize": 11, "valueSize": 18},
                    },
                    "fieldConfig": {
                        "defaults": {
                            "displayName": label,
                            "unit": "none",
                            "noValue": "нет данных",
                            "thresholds": {
                                "mode": "absolute",
                                "steps": [{"value": None, "color": SNMP_BG}],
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

elements["panel-1"] = text_el(
    pid,
    "<div style=\"text-align:center\">"
    "<b>VPN \u00b7 \u0418\u041d\u0422\u0415\u0420\u0424\u0415\u0419\u0421\u042b ASA / SNMP ifOperStatus</b><br>"
    "APR: \u043e\u043a\u043d\u043e 60 \u0441 \u00b7 MSK/ZEL/KRG/DLP: \u043e\u043a\u043d\u043e 2 \u043c\u0438\u043d"
    "</div>",
)
items.append(grid_item("panel-1", 0, 0, 24, 2))
pid += 1

CELL_H = 3
HEAD_H = 2
y = 2

for site in SITES:
    peers = PEERS[site]
    has_snmp = site != "APR"
    col_w = 5 if has_snmp else 6
    host = FW_RE[site]

    hname = f"panel-{pid}"
    elements[hname] = text_el(
        pid,
        f"<div style=\"text-align:center\"><b>{SITE_TITLE[site]}</b></div>",
    )
    items.append(grid_item(hname, 0, y, col_w * 4, HEAD_H))
    pid += 1
    y += HEAD_H

    snmp_y = y
    for isp in (1, 2):
        for ci, peer in enumerate(peers):
            ip = IP[(site, peer, isp)]
            label = caption(peer, isp, ip)
            name = f"panel-{pid}"
            elements[name] = stat_ifoper(
                pid, host, item_filter(site, peer, isp, ip), label
            )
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
    "<div style=\"text-align:center\">"
    "\u0421\u0435\u0440\u044b\u0439 \u2014 \u043d\u0435\u0442 \u0434\u043e\u0441\u0442\u043e\u0432\u0435\u0440\u043d\u044b\u0445 \u0434\u0430\u043d\u043d\u044b\u0445. "
    "UP \u0438\u043d\u0442\u0435\u0440\u0444\u0435\u0439\u0441\u0430 \u043d\u0435 \u043f\u043e\u0434\u0442\u0432\u0435\u0440\u0436\u0434\u0430\u0435\u0442 IPsec SA \u0438\u043b\u0438 VPN."
    "</div>",
)
items.append(grid_item(f"panel-{pid}", 0, y, 24, 2))

dashboard = {
    "apiVersion": "dashboard.grafana.app/v2",
    "kind": "Dashboard",
    "metadata": {"name": "vpn-asa-ifoper", "namespace": "default"},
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
        "layout": {"kind": "GridLayout", "spec": {"items": items}},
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
        "title": "VPN \u00b7 \u0418\u041d\u0422\u0415\u0420\u0424\u0415\u0419\u0421\u042b ASA / SNMP ifOperStatus",
        "variables": [],
    },
}

out = Path(__file__).with_name("vpn-asa-ifoper-dashboard.json")
out.write_text(
    json.dumps(dashboard, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
)
print(f"wrote {out} panels={len(elements)}")
