#!/usr/bin/env python3
"""Публикует собранный JSON в Grafana (overwrite uid vpn-sa-src)."""

from __future__ import annotations

import json

from lib import DASHBOARD_PATH, grafana_post, load_dotenv


def main() -> None:
    load_dotenv()
    if not DASHBOARD_PATH.is_file():
        raise SystemExit(f"Нет {DASHBOARD_PATH}. Сначала: python3 build_overview_dashboard.py")
    dashboard = json.loads(DASHBOARD_PATH.read_text(encoding="utf-8"))
    payload = {
        "dashboard": dashboard,
        "overwrite": True,
        "message": "Вкладка обзор площадок: запросы Zabbix по видимым именам хостов",
    }
    # id=null — Grafana сам привяжет существующий uid.
    dashboard["id"] = None
    result = grafana_post("/api/dashboards/db", payload)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    url = result.get("url")
    if url:
        print(f"Откройте дашборд: {url}")


if __name__ == "__main__":
    main()
