#!/usr/bin/env python3
"""Собирает вкладку «VPN · ОБЗОР ПЛОЩАДОК» под макет Zabbix dashboard id=47."""

from __future__ import annotations

import json
import re
from typing import Any

from lib import (
    CACHE_DIR,
    DASHBOARD_PATH,
    GROUP_MATRIX,
    INVENTORY_PATH,
    SITE_ISP_LABELS,
    SITES,
    ds_type,
    ds_uid,
    load_dotenv,
)


VALUE_TYPE_NUMERIC = {"0", "3"}  # float, uint
PANEL_H = 4
HEADER_H = 3


def load_inventory() -> dict[str, Any]:
    if not INVENTORY_PATH.is_file():
        raise SystemExit(f"Нет {INVENTORY_PATH}. Сначала: python3 discover_zabbix.py")
    return json.loads(INVENTORY_PATH.read_text(encoding="utf-8"))


def zbx_target(group: str, host: str, item: str, ref: str = "A") -> dict[str, Any]:
    """Запрос плагина. host — visible name, если он отличается от technical host."""
    return {
        "refId": ref,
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


def host_query_name(inv_host: dict[str, Any] | None, fallback: str) -> str:
    if not inv_host:
        return fallback
    # Плагин фильтрует по visible name.
    return inv_host.get("name") or inv_host.get("host") or fallback


def host_group(inv_host: dict[str, Any] | None) -> str:
    if not inv_host:
        return "*"
    groups = inv_host.get("groups") or []
    if GROUP_MATRIX in groups:
        return GROUP_MATRIX
    return groups[0] if groups else "*"


def find_host(inventory: dict[str, Any], technical: str) -> dict[str, Any] | None:
    for host in inventory["hosts"]:
        if host["host"] == technical:
            return host
    return None


def items_of(inventory: dict[str, Any], technical: str) -> list[dict[str, Any]]:
    return [it for it in inventory["items"] if it.get("host") == technical]


def pick_item(items: list[dict[str, Any]], *patterns: str) -> dict[str, Any] | None:
    compiled = [re.compile(p, re.I) for p in patterns]
    for pattern in compiled:
        for item in items:
            blob = f"{item.get('name', '')} {item.get('key_', '')}"
            if pattern.search(blob):
                return item
    return None


def item_filter(item: dict[str, Any] | None, fallback: str) -> str:
    if not item:
        return fallback
    # Точное имя надёжнее regex: плагин режет слишком широкие /.*/ .
    return item["name"]


def text_panel(pid: int, title: str, content: str, x: int, y: int, w: int, h: int) -> dict:
    return {
        "id": pid,
        "type": "text",
        "title": "",
        "gridPos": {"x": x, "y": y, "w": w, "h": h},
        "transparent": True,
        "options": {
            "mode": "markdown",
            "content": f"**{content}**" if title == "" else f"**{title}**\n\n{content}",
        },
        "pluginVersion": "11.0.0",
    }


def header_panel(pid: int, text: str, x: int, y: int, w: int) -> dict:
    return text_panel(pid, "", text, x, y, w, HEADER_H)


def stat_panel(
    pid: int,
    title: str,
    x: int,
    y: int,
    w: int,
    h: int,
    group: str,
    host: str,
    item: str,
    *,
    mappings: list | None = None,
    unit: str = "none",
    thresholds: list | None = None,
    text_mode: str = "value",
) -> dict:
    steps = thresholds or [
        {"color": "semi-dark-red", "value": None},
        {"color": "semi-dark-green", "value": 1},
    ]
    return {
        "id": pid,
        "type": "stat",
        "title": title,
        "gridPos": {"x": x, "y": y, "w": w, "h": h},
        "datasource": {"type": ds_type(), "uid": ds_uid()},
        "targets": [zbx_target(group, host, item)],
        "fieldConfig": {
            "defaults": {
                "unit": unit,
                "color": {"mode": "thresholds"},
                "thresholds": {"mode": "absolute", "steps": steps},
                "mappings": mappings or [],
                "noValue": "нет данных",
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
            "textMode": text_mode,
            "colorMode": "background",
            "graphMode": "none",
            "justifyMode": "center",
            "showPercentChange": False,
        },
        "transparent": False,
    }


def parse_arrow_item(name: str) -> tuple[str, str, str] | None:
    match = re.search(
        r"(APR|MSK|ZEL|KRG|DLP)\s*→\s*(APR|MSK|ZEL|KRG|DLP)\s*[·•.\-]\s*ISP\s*([12])",
        name,
        re.I,
    )
    if not match:
        return None
    return match.group(1).upper(), match.group(2).upper(), match.group(3)


def parse_tunnel_hosts(inventory: dict[str, Any]) -> dict[tuple[str, str, str], dict]:
    """
    Ключ (src, dst, isp) → хост+итем для клетки матрицы.
    Сначала итемы с «ZEL → APR · ISP1», иначе пары VPN-MATRIX-vpn-XX-YY-SITE.
    """
    cells: dict[tuple[str, str, str], dict] = {}
    for item in inventory["items"]:
        parsed = parse_arrow_item(item.get("name", ""))
        if not parsed:
            continue
        src, dst, isp = parsed
        host = find_host(inventory, item["host"])
        cells[(src, dst, isp)] = {
            "host": host_query_name(host, item.get("host_name") or item["host"]),
            "group": host_group(host),
            "item": item["name"],
            "technical": item["host"],
        }

    # Запасной разбор по technical host, если стрелок нет.
    pair_sites: dict[str, list[str]] = {}
    for host in inventory["hosts"]:
        match = re.match(r"VPN-MATRIX-vpn-(\d+-\d+)-([A-Z]+)", host["host"])
        if not match:
            continue
        pair_sites.setdefault(match.group(1), []).append(match.group(2))

    isp_guess: dict[tuple[str, str], list[str]] = {}
    for pair, sites in pair_sites.items():
        uniq = sorted(set(sites))
        if len(uniq) != 2:
            continue
        a, b = uniq
        # Два туннеля между теми же площадками → ISP1 затем ISP2 по номеру пары.
        key = (a, b)
        isp_guess.setdefault(key, [])
        if pair not in isp_guess[key]:
            isp_guess[key].append(pair)

    if not cells:
        for host in inventory["hosts"]:
            match = re.match(r"VPN-MATRIX-vpn-(\d+-\d+)-([A-Z]+)", host["host"])
            if not match:
                continue
            pair, site = match.group(1), match.group(2)
            others = [s for s in pair_sites.get(pair, []) if s != site]
            if len(others) != 1:
                continue
            peer = others[0]
            key = tuple(sorted((site, peer)))
            pairs = isp_guess.get(key, [])
            isp = "1"
            if pair in pairs:
                isp = "1" if pairs.index(pair) % 2 == 0 else "2"
            icmp = pick_item(items_of(inventory, host["host"]), r"^ICMP$", r"ICMP")
            cells[(site, peer, isp)] = {
                "host": host_query_name(host, host["host"]),
                "group": host_group(host),
                "item": item_filter(icmp, "ICMP"),
                "technical": host["host"],
            }
    return cells


def classify_tab1(inventory: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {"sites": {}, "matrix": parse_tunnel_hosts(inventory)}
    status_items = items_of(inventory, "VPN-MATRIX-STATUS")
    status_host = find_host(inventory, "VPN-MATRIX-STATUS")

    for site in SITES:
        ext_tech = f"VPN-EXTERNAL-TEST-{site}"
        ext_host = find_host(inventory, ext_tech)
        ext_items = items_of(inventory, ext_tech)

        google = pick_item(ext_items, r"google", r"8\.8\.8\.8", r"dns.google")
        cloudflare = pick_item(ext_items, r"cloudflare|\bcf\b", r"1\.1\.1\.1")

        source = pick_item(
            status_items,
            rf"{site}.*(source|источник|router|роутер|proxy)",
            rf"(source|источник).*{site}",
        )
        age = pick_item(
            status_items,
            rf"{site}.*(age|возраст|fresh|минут)",
            rf"(age|возраст|fresh).*{site}",
        )

        wan_host = None
        wan_items: list[dict[str, Any]] = []
        for host in inventory["hosts"]:
            blob = f"{host['host']} {host['name']}"
            if re.search(rf"{site}.*(FW-1|WH-FW|DC-FW|DC-R-1)", blob, re.I):
                wan_host = host
                wan_items = items_of(inventory, host["host"])
                break
        isp1 = pick_item(wan_items, r"ISP\s*1", r"isp1", r"WAN.*1")
        isp2 = pick_item(wan_items, r"ISP\s*2", r"isp2", r"WAN.*2")

        result["sites"][site] = {
            "ext_host": ext_host,
            "ext_tech": ext_tech,
            "google": google,
            "cloudflare": cloudflare,
            "status_host": status_host,
            "source": source,
            "age": age,
            "wan_host": wan_host,
            "isp1": isp1,
            "isp2": isp2,
        }
    return result


def build_dashboard(inventory: dict[str, Any]) -> dict[str, Any]:
    classified = classify_tab1(inventory)
    panels: list[dict[str, Any]] = []
    pid = 1

    # Шапка верхней таблицы как в Zabbix.
    layout = [
        ("Филиал", 0, 2),
        ("Источник", 2, 3),
        ("Возраст proxy", 5, 3),
        ("Интернет · ответ до 10 минут", 8, 8),
        ("WAN · статус интерфейса", 16, 8),
    ]
    for title, x, w in layout:
        panels.append(header_panel(pid, title, x, 0, w))
        pid += 1
    panels.append(header_panel(pid, "Google", 8, HEADER_H, 4))
    pid += 1
    panels.append(header_panel(pid, "CF", 12, HEADER_H, 4))
    pid += 1
    panels.append(header_panel(pid, "ISP1", 16, HEADER_H, 4))
    pid += 1
    panels.append(header_panel(pid, "ISP2", 20, HEADER_H, 4))
    pid += 1

    y = HEADER_H * 2
    up_down = [
        {
            "type": "value",
            "options": {
                "0": {"text": "DOWN", "color": "semi-dark-red", "index": 0},
                "1": {"text": "UP", "color": "semi-dark-green", "index": 1},
            },
        }
    ]

    for site in SITES:
        info = classified["sites"][site]
        ext = info["ext_host"]
        st = info["status_host"]
        wan = info["wan_host"]

        panels.append(text_panel(pid, "", site, 0, y, 2, PANEL_H))
        pid += 1

        panels.append(
            stat_panel(
                pid,
                "",
                2,
                y,
                3,
                PANEL_H,
                host_group(st),
                host_query_name(st, "VPN-MATRIX-STATUS"),
                item_filter(info["source"], f"/{site}.*(source|источник|router|роутер)/"),
                mappings=[],
                text_mode="value",
                thresholds=[
                    {"color": "semi-dark-blue", "value": None},
                    {"color": "semi-dark-green", "value": 0},
                ],
            )
        )
        pid += 1
        panels.append(
            stat_panel(
                pid,
                "",
                5,
                y,
                3,
                PANEL_H,
                host_group(st),
                host_query_name(st, "VPN-MATRIX-STATUS"),
                item_filter(info["age"], f"/{site}.*(age|возраст|fresh)/"),
                unit="none",
                thresholds=[
                    {"color": "semi-dark-green", "value": None},
                    {"color": "semi-dark-orange", "value": 10},
                    {"color": "semi-dark-red", "value": 30},
                ],
            )
        )
        pid += 1

        for col_x, item, fallback in (
            (8, info["google"], "/Google|google/"),
            (12, info["cloudflare"], "/Cloudflare|CF|1\\.1\\.1\\.1/"),
        ):
            panels.append(
                stat_panel(
                    pid,
                    "",
                    col_x,
                    y,
                    4,
                    PANEL_H,
                    host_group(ext),
                    host_query_name(ext, info["ext_tech"]),
                    item_filter(item, fallback),
                    mappings=up_down,
                    unit="none",
                )
            )
            pid += 1

        for col_x, item, fallback in (
            (16, info["isp1"], "/ISP\\s*1|isp1/"),
            (20, info["isp2"], "/ISP\\s*2|isp2/"),
        ):
            panels.append(
                stat_panel(
                    pid,
                    "",
                    col_x,
                    y,
                    4,
                    PANEL_H,
                    host_group(wan) if wan else "*",
                    host_query_name(wan, f"{site}-DC-FW-1") if wan else f"/{site}.*FW/",
                    item_filter(item, fallback),
                    mappings=up_down,
                )
            )
            pid += 1
        y += PANEL_H

    note = (
        "Интернет: контрольные пробы до 10 мин; отсутствие ping — нет данных. "
        "Маршруты ISP не подтверждены; WAN UP не гарантирует VPN."
    )
    panels.append(text_panel(pid, "", note, 0, y, 24, 3))
    pid += 1
    y += 3

    panels.append(header_panel(pid, "МЕЖПЛОЩАДОЧНЫЙ ICMP · 1/2 — линки на обоих концах", 0, y, 24))
    pid += 1
    y += HEADER_H

    # Матрица 6×6: угол + 5 площадок, в клетке две панели ISP.
    col_w = 4
    panels.append(text_panel(pid, "", "СТРОКА / ФИЛИАЛ", 0, y, col_w, PANEL_H + 1))
    pid += 1
    for i, dst in enumerate(SITES):
        isp1, isp2 = SITE_ISP_LABELS[dst]
        panels.append(
            text_panel(
                pid,
                "",
                f"{dst}\n{isp1}\n{isp2}",
                col_w * (i + 1),
                y,
                col_w,
                PANEL_H + 1,
            )
        )
        pid += 1
    y += PANEL_H + 1

    cells = classified["matrix"]
    cell_h = 5
    for src in SITES:
        isp1, isp2 = SITE_ISP_LABELS[src]
        panels.append(text_panel(pid, "", f"{src}\n{isp1}\n{isp2}", 0, y, col_w, cell_h))
        pid += 1
        for i, dst in enumerate(SITES):
            x = col_w * (i + 1)
            if src == dst:
                panels.append(text_panel(pid, "", "—", x, y, col_w, cell_h))
                pid += 1
                continue
            for j, isp in enumerate(("1", "2")):
                cell = cells.get((src, dst, isp))
                if not cell:
                    panels.append(
                        text_panel(pid, "", f"{isp}", x + j * 2, y, 2, cell_h)
                    )
                    pid += 1
                    continue
                panels.append(
                    stat_panel(
                        pid,
                        f"{isp} {SITE_ISP_LABELS[dst][j].split(' ', 1)[-1]}",
                        x + j * 2,
                        y,
                        2,
                        cell_h,
                        cell["group"],
                        cell["host"],
                        cell["item"],
                        mappings=up_down,
                    )
                )
                pid += 1
        y += cell_h

    return {
        "annotations": {"list": []},
        "editable": True,
        "fiscalYearStartMonth": 0,
        "graphTooltip": 0,
        "links": [],
        "liveNow": False,
        "panels": panels,
        "refresh": "1m",
        "schemaVersion": 39,
        "tags": ["vpn", "zabbix"],
        "templating": {"list": []},
        "time": {"from": "now-1h", "to": "now"},
        "timepicker": {},
        "timezone": "Europe/Moscow",
        "title": "VPN · SA и источники",
        "uid": "vpn-sa-src",
        "weekStart": "monday",
    }, classified


def write_mapping_report(classified: dict[str, Any]) -> None:
    path = CACHE_DIR / "mapping_report.txt"
    lines = ["Сопоставление панелей вкладки 1", ""]
    for site, info in classified["sites"].items():
        lines.append(f"[{site}]")
        for key in ("google", "cloudflare", "source", "age", "isp1", "isp2"):
            item = info.get(key)
            host = info.get("ext_host") if key in {"google", "cloudflare"} else None
            if key in {"source", "age"}:
                host = info.get("status_host")
            if key in {"isp1", "isp2"}:
                host = info.get("wan_host")
            host_s = f"{host['host']} / {host['name']}" if host else "ХОСТ НЕ НАЙДЕН"
            item_s = f"{item['name']} ({item['key_']})" if item else "ИТЕМ НЕ НАЙДЕН — будет regex-fallback"
            lines.append(f"  {key:12} host={host_s}")
            lines.append(f"               item={item_s}")
        lines.append("")
    lines.append(f"Клеток матрицы с итемом: {len(classified['matrix'])}")
    for (src, dst, isp), cell in sorted(classified["matrix"].items()):
        lines.append(f"  {src} → {dst} ISP{isp}: {cell['technical']} :: {cell['item']}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Отчёт сопоставления: {path}")


def main() -> None:
    load_dotenv()
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    inventory = load_inventory()
    dashboard, classified = build_dashboard(inventory)
    DASHBOARD_PATH.write_text(json.dumps(dashboard, ensure_ascii=False, indent=2), encoding="utf-8")
    write_mapping_report(classified)
    missing = []
    for site, info in classified["sites"].items():
        for key in ("google", "cloudflare", "source", "age", "isp1", "isp2"):
            if not info.get(key):
                missing.append(f"{site}.{key}")
        if not info.get("wan_host"):
            missing.append(f"{site}.wan_host")
    print(f"Дашборд: {DASHBOARD_PATH}  панелей: {len(dashboard['panels'])}")
    print(f"Матрица: {len(classified['matrix'])} клеток с запросом")
    if missing:
        print("Не сопоставлено (смотрите mapping_report.txt):")
        for row in missing:
            print(f"  - {row}")
        print("Regex-fallback останется в JSON; после discover поправьте имена итемов.")
    else:
        print("Все поля вкладки 1 сопоставлены с конкретными итемами.")


if __name__ == "__main__":
    main()
