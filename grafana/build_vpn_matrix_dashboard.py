#!/usr/bin/env python3
"""Сборка JSON дашборда Grafana «VPN · Матрица каналов».

Сетка как в Zabbix: строка = филиал-источник, столбец = филиал-назначение,
в ячейке два квадрата ISP1 / ISP2 (item «Потери», %).
Host-фильтр — видимое имя Zabbix (MSK → ZEL · ISP1), не технический host.
"""

from __future__ import annotations

import json
from pathlib import Path

DS = {
    "type": "alexanderzobnin-zabbix-datasource",
    "uid": "eg36e43lolfy8a",
}

GROUP = "Network / VPN channels matrix"
HOSTS_CHANNELS = "/→/"
HOST_SELECTED = "$channel"
ARROW = "\u2192"
DOT = "\u00b7"

# Как на виджете Zabbix «строка филиал»: 5 площадок, в ячейке ISP 1 и 2.
SITES = [
    {"id": "APR", "title": "APR", "sub": "1 Ростелеком 2 Mosline"},
    {"id": "MSK", "title": "MSK", "sub": "1 Citytelecom 2 MTC"},
    {"id": "ZEL", "title": "ZEL", "sub": "1 Mastertel 2 Dataplanet"},
    {"id": "KRG", "title": "KRG", "sub": "1 Ростелеком 2 MTC"},
    {"id": "DLP", "title": "DLP", "sub": "1 Ростелеком 2 Naukanet"},
]

LABEL_W = 4
CELL_W = 4
ISP_W = 2
CELL_H = 5
HEADER_H = 3
N = len(SITES)


def vis_name(src: str, dst: str, isp: int) -> str:
    return f"{src} {ARROW} {dst} {DOT} ISP{isp}"


def set_alias(alias: str) -> dict:
    return {
        "def": {
            "category": "Alias",
            "defaultParams": [],
            "name": "setAlias",
            "params": [{"name": "alias", "type": "string"}],
        },
        "params": [alias],
        "text": f"setAlias({alias})",
    }


def zbx_target(
    ref: str,
    host_filter: str,
    item_filter: str,
    alias: str | None = None,
) -> dict:
    return {
        "refId": ref,
        "datasource": DS,
        "queryType": "0",
        "resultFormat": "time_series",
        "mode": 0,
        "group": {"filter": GROUP},
        "host": {"filter": host_filter},
        "item": {"filter": item_filter},
        "itemTag": {"filter": ""},
        "application": {"filter": ""},
        "functions": [set_alias(alias)] if alias else [],
        "options": {
            "showDisabledItems": False,
            "skipEmptyValues": False,
            "disableDataAlignment": False,
            "useZabbixValueMapping": False,
        },
        "table": {"skipEmptyValues": False},
        "tags": {"filter": ""},
        "trigger": {"filter": ""},
        "proxy": {"filter": ""},
    }


def text_panel(pid: int, x: int, y: int, w: int, h: int, md: str) -> dict:
    return {
        "id": pid,
        "type": "text",
        "title": "",
        "transparent": True,
        "gridPos": {"h": h, "w": w, "x": x, "y": y},
        "options": {"mode": "markdown", "code": {"language": "plaintext", "showLineNumbers": False, "showMiniMap": False}, "content": md},
        "pluginVersion": "11.0.0",
    }


def dash_panel(pid: int, x: int, y: int) -> dict:
    return text_panel(pid, x, y, CELL_W, CELL_H, "\n\n# —")


def isp_square(pid: int, x: int, y: int, src: str, dst: str, isp: int) -> dict:
    host = vis_name(src, dst, isp)
    return {
        "id": pid,
        "type": "stat",
        "title": str(isp),
        "description": host,
        "datasource": DS,
        "gridPos": {"h": CELL_H, "w": ISP_W, "x": x, "y": y},
        "targets": [zbx_target("A", host, "Потери")],
        "fieldConfig": {
            "defaults": {
                "displayName": str(isp),
                "unit": "percent",
                "decimals": 0,
                "min": 0,
                "max": 100,
                "noValue": "нет данных",
                "thresholds": {
                    "mode": "absolute",
                    "steps": [
                        {"color": "green", "value": None},
                        {"color": "orange", "value": 5},
                        {"color": "red", "value": 20},
                    ],
                },
                "color": {"mode": "thresholds"},
            },
            "overrides": [],
        },
        "options": {
            "reduceOptions": {
                "calcs": ["lastNotNull"],
                "fields": "",
                "values": False,
            },
            "orientation": "auto",
            "textMode": "value",
            "colorMode": "background",
            "graphMode": "area",
            "justifyMode": "center",
            "wideLayout": False,
            "showPercentChange": False,
        },
    }


def row_band(pid: int, title: str, y: int, collapsed: bool = False) -> dict:
    return {
        "id": pid,
        "type": "row",
        "title": title,
        "collapsed": collapsed,
        "gridPos": {"h": 1, "w": 24, "x": 0, "y": y},
        "panels": [],
    }


panels: list[dict] = []
pid = 1

panels.append(row_band(pid, "Матрица филиалов (строка → столбец)", 0))
pid += 1

y0 = 1
panels.append(
    text_panel(
        pid,
        0,
        y0,
        LABEL_W,
        HEADER_H,
        "**СТРОКА ФИЛИАЛ**",
    )
)
pid += 1
for j, col in enumerate(SITES):
    panels.append(
        text_panel(
            pid,
            LABEL_W + j * CELL_W,
            y0,
            CELL_W,
            HEADER_H,
            f"**{col['title']}**  \n{col['sub']}",
        )
    )
    pid += 1

for i, src in enumerate(SITES):
    y = y0 + HEADER_H + i * CELL_H
    panels.append(
        text_panel(
            pid,
            0,
            y,
            LABEL_W,
            CELL_H,
            f"**{src['title']}**  \n{src['sub']}",
        )
    )
    pid += 1
    for j, dst in enumerate(SITES):
        x = LABEL_W + j * CELL_W
        if i == j:
            panels.append(dash_panel(pid, x, y))
            pid += 1
            continue
        panels.append(isp_square(pid, x, y, src["id"], dst["id"], 1))
        pid += 1
        panels.append(isp_square(pid, x + ISP_W, y, src["id"], dst["id"], 2))
        pid += 1

legend_y = y0 + HEADER_H + N * CELL_H
panels.append(
    text_panel(
        pid,
        0,
        legend_y,
        24,
        2,
        "Зелёный — ответ (потери &lt; 5%). Оранжевый — качество (5–20%). "
        "Красный — нет ICMP / потери ≥ 20%. Серый — нет данных. "
        "Значение в квадрате — **Потери, %**. Цифра сверху — ISP1 / ISP2. "
        "Хост Zabbix: `{строка} → {столбец} · ISPn`.",
    )
)
pid += 1

graphs_y = legend_y + 2
panels.append(row_band(pid, "Графики канала $channel", graphs_y))
pid += 1
gy = graphs_y + 1

def stat_metric(pid: int, x: int, w: int, title: str, item: str, unit: str, thresholds: list) -> dict:
    return {
        "id": pid,
        "type": "stat",
        "title": title,
        "datasource": DS,
        "gridPos": {"h": 4, "w": w, "x": x, "y": gy},
        "targets": [zbx_target("A", HOST_SELECTED, item)],
        "fieldConfig": {
            "defaults": {
                "unit": unit,
                "thresholds": {"mode": "absolute", "steps": thresholds},
                "color": {"mode": "thresholds"},
            },
            "overrides": [],
        },
        "options": {
            "reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False},
            "orientation": "auto",
            "textMode": "auto",
            "colorMode": "background",
            "graphMode": "area",
            "justifyMode": "auto",
        },
    }


panels.append(
    stat_metric(
        pid,
        0,
        4,
        "ICMP",
        "ICMP",
        "none",
        [{"color": "red", "value": None}, {"color": "green", "value": 1}],
    )
)
pid += 1
panels.append(
    stat_metric(
        pid,
        4,
        5,
        "Потери",
        "Потери",
        "percent",
        [
            {"color": "green", "value": None},
            {"color": "orange", "value": 5},
            {"color": "red", "value": 20},
        ],
    )
)
pid += 1
for x, title, item in (
    (9, "RTT мин.", "RTT мин."),
    (14, "RTT сред.", "RTT сред."),
    (19, "RTT макс.", "RTT макс."),
):
    panels.append(
        stat_metric(
            pid,
            x,
            5,
            title,
            item,
            "s",
            [
                {"color": "green", "value": None},
                {"color": "yellow", "value": 0.05},
                {"color": "red", "value": 0.1},
            ],
        )
    )
    pid += 1

ty = gy + 4
panels.append(
    {
        "id": pid,
        "type": "timeseries",
        "title": "$channel · ICMP и потери",
        "datasource": DS,
        "gridPos": {"h": 8, "w": 12, "x": 0, "y": ty},
        "targets": [
            zbx_target("A", HOST_SELECTED, "ICMP", alias="$__zbx_item"),
            zbx_target("B", HOST_SELECTED, "Потери", alias="$__zbx_item"),
        ],
        "fieldConfig": {
            "defaults": {
                "custom": {
                    "drawStyle": "line",
                    "lineInterpolation": "smooth",
                    "lineWidth": 1,
                    "fillOpacity": 10,
                    "showPoints": "never",
                    "spanNulls": False,
                    "axisPlacement": "auto",
                },
                "color": {"mode": "palette-classic"},
            },
            "overrides": [
                {
                    "matcher": {"id": "byName", "options": "Потери"},
                    "properties": [
                        {"id": "unit", "value": "percent"},
                        {"id": "custom.axisPlacement", "value": "right"},
                    ],
                }
            ],
        },
        "options": {
            "legend": {
                "displayMode": "list",
                "placement": "bottom",
                "showLegend": True,
                "calcs": ["lastNotNull"],
            },
            "tooltip": {"mode": "multi", "sort": "none"},
        },
    }
)
pid += 1
panels.append(
    {
        "id": pid,
        "type": "timeseries",
        "title": "$channel · RTT",
        "datasource": DS,
        "gridPos": {"h": 8, "w": 12, "x": 12, "y": ty},
        "targets": [zbx_target("A", HOST_SELECTED, "/^RTT /", alias="$__zbx_item")],
        "fieldConfig": {
            "defaults": {
                "unit": "s",
                "custom": {
                    "drawStyle": "line",
                    "lineInterpolation": "smooth",
                    "lineWidth": 1,
                    "fillOpacity": 8,
                    "showPoints": "never",
                    "spanNulls": False,
                    "axisPlacement": "auto",
                },
                "color": {"mode": "palette-classic"},
            },
            "overrides": [],
        },
        "options": {
            "legend": {
                "displayMode": "list",
                "placement": "bottom",
                "showLegend": True,
                "calcs": ["lastNotNull", "max"],
            },
            "tooltip": {"mode": "multi", "sort": "none"},
        },
    }
)

dashboard = {
    "uid": "vpn-matrix",
    "title": "VPN · Матрица каналов",
    "description": (
        "Квадратная матрица как в Zabbix: строка филиал → столбец филиал, "
        "в ячейке ISP1 и ISP2 (Потери %). Host — видимое имя "
        "(MSK → ZEL · ISP1), группа Network / VPN channels matrix."
    ),
    "tags": ["vpn", "zabbix", "matrix"],
    "timezone": "Europe/Moscow",
    "schemaVersion": 39,
    "version": 2,
    "editable": True,
    "graphTooltip": 1,
    "refresh": "30s",
    "time": {"from": "now-6h", "to": "now"},
    "timepicker": {"refresh_intervals": ["10s", "30s", "1m", "5m"]},
    "fiscalYearStartMonth": 0,
    "liveNow": False,
    "weekStart": "",
    "annotations": {
        "list": [
            {
                "builtIn": 1,
                "datasource": {"type": "grafana", "uid": "-- Grafana --"},
                "enable": True,
                "hide": True,
                "iconColor": "rgba(0, 211, 255, 1)",
                "name": "Annotations & Alerts",
                "type": "dashboard",
            }
        ]
    },
    "templating": {
        "list": [
            {
                "name": "channel",
                "label": "Канал",
                "type": "query",
                "datasource": DS,
                "definition": "Zabbix - host",
                "hide": 0,
                "includeAll": False,
                "multi": False,
                "refresh": 1,
                "regex": "",
                "skipUrlSync": False,
                "sort": 1,
                "current": {
                    "selected": True,
                    "text": f"MSK {ARROW} ZEL {DOT} ISP1",
                    "value": f"MSK {ARROW} ZEL {DOT} ISP1",
                },
                "query": {
                    "queryType": "host",
                    "group": GROUP,
                    "host": HOSTS_CHANNELS,
                    "application": "",
                    "item": "",
                    "itemTag": "",
                },
            }
        ]
    },
    "panels": panels,
}

payload = {
    "dashboard": dashboard,
    "overwrite": True,
    "message": "VPN matrix: квадратные ячейки ISP1/ISP2 как в Zabbix",
}

out_dash = Path(__file__).with_name("vpn-matrix-dashboard.json")
out_api = Path(__file__).with_name("vpn-matrix-import-body.json")
out_dash.write_text(
    json.dumps(dashboard, ensure_ascii=False, indent=2) + "\n",
    encoding="utf-8",
)
out_api.write_text(
    json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
    encoding="utf-8",
)
print(f"wrote {out_dash} ({len(panels)} panels) and {out_api}")
