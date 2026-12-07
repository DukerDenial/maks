#!/usr/bin/env python3
"""Снимает группы, хосты и итемы Zabbix для вкладки «VPN · обзор площадок»."""

from __future__ import annotations

import json
import re
from collections import defaultdict

from lib import (
    CACHE_DIR,
    GROUP_MATRIX,
    INVENTORY_PATH,
    SITES,
    load_dotenv,
    zabbix_call,
)


def main() -> None:
    load_dotenv()
    CACHE_DIR.mkdir(parents=True, exist_ok=True)

    groups = zabbix_call(
        "hostgroup.get",
        {
            "output": ["groupid", "name"],
            "selectHosts": ["hostid", "host", "name"],
        },
    )

    hosts = zabbix_call(
        "host.get",
        {
            "output": ["hostid", "host", "name", "status"],
            "selectGroups": ["groupid", "name"],
            "selectInterfaces": ["ip", "dns", "port", "type"],
        },
    )
    host_by_id = {h["hostid"]: h for h in hosts}

    # Итемы снимаем пачками по hostid интересующих хостов, не весь Zabbix.
    interesting_ids = []
    for host in hosts:
        technical = host["host"]
        visible = host["name"]
        groups_names = [g["name"] for g in host.get("groups", [])]
        if GROUP_MATRIX in groups_names:
            interesting_ids.append(host["hostid"])
            continue
        blob = f"{technical} {visible}"
        if re.search(r"VPN-EXTERNAL-TEST|VPN-MATRIX|FW-1|WH-FW|DC-FW|DC-R-1", blob):
            interesting_ids.append(host["hostid"])

    items = []
    chunk = 80
    for i in range(0, len(interesting_ids), chunk):
        part = interesting_ids[i : i + chunk]
        items.extend(
            zabbix_call(
                "item.get",
                {
                    "hostids": part,
                    "output": [
                        "itemid",
                        "hostid",
                        "name",
                        "key_",
                        "value_type",
                        "lastvalue",
                        "units",
                        "status",
                        "state",
                        "delay",
                    ],
                    "filter": {"status": 0},
                    "webitems": True,
                },
            )
        )

    for item in items:
        host = host_by_id.get(item["hostid"], {})
        item["host"] = host.get("host", "")
        item["host_name"] = host.get("name", "")
        item["host_groups"] = [g["name"] for g in host.get("groups", [])]

    inventory = {
        "groups": [{"groupid": g["groupid"], "name": g["name"]} for g in groups],
        "hosts": [
            {
                "hostid": h["hostid"],
                "host": h["host"],
                "name": h["name"],
                "status": h["status"],
                "groups": [g["name"] for g in h.get("groups", [])],
            }
            for h in hosts
            if h["hostid"] in set(interesting_ids)
        ],
        "items": items,
    }
    INVENTORY_PATH.write_text(json.dumps(inventory, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Записано {INVENTORY_PATH}")
    print(f"Хостов: {len(inventory['hosts'])}, итемов: {len(items)}")
    print()
    _print_overview(inventory)


def _print_overview(inventory: dict) -> None:
    print("=== Хосты группы", GROUP_MATRIX, "===")
    matrix_hosts = [h for h in inventory["hosts"] if GROUP_MATRIX in h["groups"]]
    for host in sorted(matrix_hosts, key=lambda x: x["host"]):
        mark = "" if host["host"] == host["name"] else f"  visible={host['name']!r}"
        print(f"  {host['host']}{mark}")

    items_by_host: dict[str, list] = defaultdict(list)
    for item in inventory["items"]:
        items_by_host[item["host"]].append(item)

    print("\n=== VPN-EXTERNAL-TEST-* (интернет) ===")
    for site in SITES:
        host = f"VPN-EXTERNAL-TEST-{site}"
        _print_items(host, items_by_host.get(host, []))

    print("\n=== VPN-MATRIX-STATUS ===")
    _print_items("VPN-MATRIX-STATUS", items_by_host.get("VPN-MATRIX-STATUS", []))

    print("\n=== Кандидаты WAN (FW / router) ===")
    for host, items in sorted(items_by_host.items()):
        if re.search(r"FW|DC-R-1|WH-", host, re.I):
            _print_items(host, items)

    print("\n=== Итемы с «→» или ISP (матрица каналов) ===")
    arrow = [
        it
        for it in inventory["items"]
        if "→" in it["name"] or re.search(r"ISP\s*[12]", it["name"], re.I)
    ]
    for it in sorted(arrow, key=lambda x: (x["host"], x["name"]))[:80]:
        print(
            f"  {it['host']:40}  {it['name']:40}  key={it['key_']}  last={it.get('lastvalue', '')!s:.20}"
        )
    if len(arrow) > 80:
        print(f"  … ещё {len(arrow) - 80}")


def _print_items(host: str, items: list) -> None:
    print(f"  {host}  ({len(items)} итемов)")
    for it in sorted(items, key=lambda x: x["name"])[:40]:
        last = str(it.get("lastvalue", ""))[:40]
        print(f"      {it['name']!r:45} key={it['key_']!r:40} last={last!r}")
    if len(items) > 40:
        print(f"      … ещё {len(items) - 40}")


if __name__ == "__main__":
    main()
