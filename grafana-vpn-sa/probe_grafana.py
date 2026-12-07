#!/usr/bin/env python3
"""Проверяет, что /api/ds/query с Bearer реально возвращает кадры, а не пустой 200."""

from __future__ import annotations

import json
import sys

from lib import (
    GROUP_MATRIX,
    ds_type,
    ds_uid,
    grafana_get,
    grafana_post,
    load_dotenv,
    require_env,
)


def zabbix_query(group: str, host: str, item: str) -> dict:
    return {
        "refId": "A",
        "datasource": {"type": ds_type(), "uid": ds_uid()},
        "schema": 13,
        "queryType": "0",
        "group": {"filter": group},
        "host": {"filter": host},
        "application": {"filter": ""},
        "itemTag": {"filter": ""},
        "item": {"filter": item},
        "functions": [],
        "mode": 0,
        "options": {
            "showDisabledItems": False,
            "skipEmptyValues": False,
            "disableDataAlignment": False,
            "useZabbixValueMapping": True,
        },
        "table": {"skipEmptyValues": False},
        "resultFormat": "time_series",
    }


def run_query(title: str, group: str, host: str, item: str) -> int:
    body = {
        "queries": [zabbix_query(group, host, item)],
        "from": "now-1h",
        "to": "now",
    }
    data = grafana_post("/api/ds/query", body)
    frames = data.get("results", {}).get("A", {}).get("frames") or []
    status = data.get("results", {}).get("A", {}).get("status")
    print(f"--- {title}")
    print(f"    group={group!r} host={host!r} item={item!r}")
    print(f"    status={status} frames={len(frames)}")
    if frames:
        frame0 = frames[0]
        schema = frame0.get("schema", {})
        fields = schema.get("fields") or []
        names = [f.get("name") for f in fields]
        print(f"    fields={names}")
        meta = schema.get("meta") or {}
        if meta:
            print(f"    meta.custom={json.dumps(meta.get('custom'), ensure_ascii=False)[:300]}")
    else:
        print("    пусто: либо фильтр не совпал, либо /.*/ отброшен плагином")
    return len(frames)


def main() -> None:
    load_dotenv()
    require_env("GRAFANA_TOKEN")

    me = grafana_get("/api/user")
    login = me.get("login") or me.get("name") or me
    print(f"Grafana user: {login}")

    cases = [
        (
            "как в прошлом curl — слишком широкий item, часто 0 кадров",
            GROUP_MATRIX,
            "VPN-MATRIX-vpn-16-17-MSK",
            "/.*/",
        ),
        (
            "тот же хост, узкий item ICMP",
            GROUP_MATRIX,
            "VPN-MATRIX-vpn-16-17-MSK",
            "ICMP",
        ),
        (
            "regex ICMP",
            GROUP_MATRIX,
            "VPN-MATRIX-vpn-16-17-MSK",
            "/ICMP/",
        ),
        (
            "интернет APR, широкая группа, узкий item",
            GROUP_MATRIX,
            "VPN-EXTERNAL-TEST-APR",
            "/Google|google|ICMP/",
        ),
        (
            "интернет APR, любая группа",
            "*",
            "VPN-EXTERNAL-TEST-APR",
            "/Google|google|Yandex|Cloudflare|CF|ICMP/",
        ),
        (
            "Explore-имя как host (это имя итема, не хоста)",
            GROUP_MATRIX,
            "/ZEL → APR/",
            "ICMP",
        ),
    ]

    total = 0
    for title, group, host, item in cases:
        total += run_query(title, group, host, item)

    if total == 0:
        print(
            "\nНи один запрос не дал кадров. Проверьте: 1) GRAFANA_TOKEN, "
            "2) visible name хоста (discover_zabbix.py), 3) точное имя итема."
        )
        sys.exit(2)
    print(f"\nИтого кадров по всем пробам: {total}")


if __name__ == "__main__":
    main()
