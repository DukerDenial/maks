#!/usr/bin/env python3
"""Сборка JSON дашборда Grafana «VPN · Матрица каналов».

Фильтры завязаны на видимые имена Zabbix (name), не на технические host:
плагин alexanderzobnin-zabbix-datasource ищет host.filter по name.
"""

from __future__ import annotations

import json
from pathlib import Path

DS = {
    "type": "alexanderzobnin-zabbix-datasource",
    "uid": "eg36e43lolfy8a",
}

GROUP = "Network / VPN channels matrix"
# Видимые имена каналов содержат стрелку; STATUS и TEST-FRESHNESS отсекаются.
HOSTS_CHANNELS = "/→/"
HOST_SELECTED = "$channel"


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


def row(panel_id: int, title: str, y: int) -> dict:
    return {
        "id": panel_id,
        "type": "row",
        "title": title,
        "collapsed": False,
        "gridPos": {"h": 1, "w": 24, "x": 0, "y": y},
        "panels": [],
    }


dashboard = {
    "uid": "vpn-matrix",
    "title": "VPN · Матрица каналов",
    "description": (
        "Рабочий дашборд по группе Zabbix «Network / VPN channels matrix». "
        "Host-фильтр — видимое имя (MSK → ZEL · ISP1), не VPN-MATRIX-*. "
        "Проверено 7 декабря 2026 запросом Metrics по MSK → ZEL · ISP1."
    ),
    "tags": ["vpn", "zabbix", "matrix"],
    "timezone": "Europe/Moscow",
    "schemaVersion": 39,
    "version": 1,
    "editable": True,
    "graphTooltip": 1,
    "refresh": "30s",
    "time": {"from": "now-6h", "to": "now"},
    "timepicker": {
        "refresh_intervals": ["10s", "30s", "1m", "5m"],
    },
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
                    "text": "MSK → ZEL · ISP1",
                    "value": "MSK → ZEL · ISP1",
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
    "panels": [
        row(1, "Все каналы матрицы", 0),
        {
            "id": 2,
            "type": "stat",
            "title": "ICMP · last (1 = up)",
            "description": (
                "Один запрос: группа матрицы, host /→/, item ICMP. "
                "Подпись серии — labels.host (видимое имя)."
            ),
            "datasource": DS,
            "gridPos": {"h": 10, "w": 24, "x": 0, "y": 1},
            "targets": [zbx_target("A", HOSTS_CHANNELS, "ICMP")],
            "fieldConfig": {
                "defaults": {
                    "displayName": "${__field.labels.host}",
                    "unit": "none",
                    "decimals": 0,
                    "min": 0,
                    "max": 1,
                    "mappings": [
                        {
                            "type": "value",
                            "options": {
                                "0": {"text": "DOWN", "color": "red", "index": 0},
                                "1": {"text": "UP", "color": "green", "index": 1},
                            },
                        }
                    ],
                    "thresholds": {
                        "mode": "absolute",
                        "steps": [
                            {"color": "red", "value": None},
                            {"color": "green", "value": 1},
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
                "textMode": "value_and_name",
                "colorMode": "background",
                "graphMode": "none",
                "justifyMode": "auto",
                "wideLayout": True,
                "showPercentChange": False,
            },
        },
        {
            "id": 3,
            "type": "bargauge",
            "title": "Потери, % · last",
            "datasource": DS,
            "gridPos": {"h": 10, "w": 12, "x": 0, "y": 11},
            "targets": [zbx_target("A", HOSTS_CHANNELS, "Потери")],
            "fieldConfig": {
                "defaults": {
                    "displayName": "${__field.labels.host}",
                    "unit": "percent",
                    "min": 0,
                    "max": 100,
                    "decimals": 1,
                    "thresholds": {
                        "mode": "absolute",
                        "steps": [
                            {"color": "green", "value": None},
                            {"color": "yellow", "value": 5},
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
                "orientation": "horizontal",
                "displayMode": "gradient",
                "valueMode": "color",
                "namePlacement": "auto",
                "showUnfilled": True,
                "sizing": "auto",
                "minVizWidth": 8,
                "minVizHeight": 16,
                "maxVizHeight": 300,
            },
        },
        {
            "id": 4,
            "type": "bargauge",
            "title": "RTT сред., last",
            "datasource": DS,
            "gridPos": {"h": 10, "w": 12, "x": 12, "y": 11},
            "targets": [zbx_target("A", HOSTS_CHANNELS, "RTT сред.")],
            "fieldConfig": {
                "defaults": {
                    "displayName": "${__field.labels.host}",
                    "unit": "s",
                    "decimals": 1,
                    "min": 0,
                    "thresholds": {
                        "mode": "absolute",
                        "steps": [
                            {"color": "green", "value": None},
                            {"color": "yellow", "value": 0.05},
                            {"color": "red", "value": 0.1},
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
                "orientation": "horizontal",
                "displayMode": "gradient",
                "valueMode": "color",
                "namePlacement": "auto",
                "showUnfilled": True,
                "sizing": "auto",
                "minVizWidth": 8,
                "minVizHeight": 16,
                "maxVizHeight": 300,
            },
        },
        row(10, "Выбранный канал: $channel", 21),
        {
            "id": 11,
            "type": "stat",
            "title": "ICMP",
            "datasource": DS,
            "gridPos": {"h": 5, "w": 4, "x": 0, "y": 22},
            "targets": [zbx_target("A", HOST_SELECTED, "ICMP")],
            "fieldConfig": {
                "defaults": {
                    "displayName": "ICMP",
                    "mappings": [
                        {
                            "type": "value",
                            "options": {
                                "0": {"text": "DOWN", "color": "red", "index": 0},
                                "1": {"text": "UP", "color": "green", "index": 1},
                            },
                        }
                    ],
                    "thresholds": {
                        "mode": "absolute",
                        "steps": [
                            {"color": "red", "value": None},
                            {"color": "green", "value": 1},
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
                "textMode": "auto",
                "colorMode": "background",
                "graphMode": "none",
                "justifyMode": "auto",
            },
        },
        {
            "id": 12,
            "type": "stat",
            "title": "Потери",
            "datasource": DS,
            "gridPos": {"h": 5, "w": 5, "x": 4, "y": 22},
            "targets": [zbx_target("A", HOST_SELECTED, "Потери")],
            "fieldConfig": {
                "defaults": {
                    "unit": "percent",
                    "decimals": 2,
                    "thresholds": {
                        "mode": "absolute",
                        "steps": [
                            {"color": "green", "value": None},
                            {"color": "yellow", "value": 5},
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
                "textMode": "auto",
                "colorMode": "background",
                "graphMode": "area",
                "justifyMode": "auto",
            },
        },
        {
            "id": 13,
            "type": "stat",
            "title": "RTT мин.",
            "datasource": DS,
            "gridPos": {"h": 5, "w": 5, "x": 9, "y": 22},
            "targets": [zbx_target("A", HOST_SELECTED, "RTT мин.")],
            "fieldConfig": {
                "defaults": {
                    "unit": "s",
                    "decimals": 2,
                    "thresholds": {
                        "mode": "absolute",
                        "steps": [
                            {"color": "green", "value": None},
                            {"color": "yellow", "value": 0.05},
                            {"color": "red", "value": 0.1},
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
                "textMode": "auto",
                "colorMode": "background",
                "graphMode": "area",
                "justifyMode": "auto",
            },
        },
        {
            "id": 14,
            "type": "stat",
            "title": "RTT сред.",
            "datasource": DS,
            "gridPos": {"h": 5, "w": 5, "x": 14, "y": 22},
            "targets": [zbx_target("A", HOST_SELECTED, "RTT сред.")],
            "fieldConfig": {
                "defaults": {
                    "unit": "s",
                    "decimals": 2,
                    "thresholds": {
                        "mode": "absolute",
                        "steps": [
                            {"color": "green", "value": None},
                            {"color": "yellow", "value": 0.05},
                            {"color": "red", "value": 0.1},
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
                "textMode": "auto",
                "colorMode": "background",
                "graphMode": "area",
                "justifyMode": "auto",
            },
        },
        {
            "id": 15,
            "type": "stat",
            "title": "RTT макс.",
            "datasource": DS,
            "gridPos": {"h": 5, "w": 5, "x": 19, "y": 22},
            "targets": [zbx_target("A", HOST_SELECTED, "RTT макс.")],
            "fieldConfig": {
                "defaults": {
                    "unit": "s",
                    "decimals": 2,
                    "thresholds": {
                        "mode": "absolute",
                        "steps": [
                            {"color": "green", "value": None},
                            {"color": "yellow", "value": 0.05},
                            {"color": "red", "value": 0.1},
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
                "textMode": "auto",
                "colorMode": "background",
                "graphMode": "area",
                "justifyMode": "auto",
            },
        },
        {
            "id": 16,
            "type": "timeseries",
            "title": "$channel · ICMP и потери",
            "datasource": DS,
            "gridPos": {"h": 9, "w": 12, "x": 0, "y": 27},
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
                        "matcher": {
                            "id": "byName",
                            "options": "Потери",
                        },
                        "properties": [
                            {
                                "id": "unit",
                                "value": "percent",
                            },
                            {
                                "id": "custom.axisPlacement",
                                "value": "right",
                            },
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
        },
        {
            "id": 17,
            "type": "timeseries",
            "title": "$channel · RTT",
            "datasource": DS,
            "gridPos": {"h": 9, "w": 12, "x": 12, "y": 27},
            "targets": [
                zbx_target("A", HOST_SELECTED, "/^RTT /", alias="$__zbx_item")
            ],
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
        },
    ],
}

payload = {
    "dashboard": dashboard,
    "overwrite": True,
    "message": "VPN matrix: видимые имена Zabbix, группа Network / VPN channels matrix",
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
print(f"wrote {out_dash} and {out_api}")
