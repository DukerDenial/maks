"""Общие вызовы Zabbix и Grafana. Токены только из окружения."""

from __future__ import annotations

import json
import os
import ssl
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent
CACHE_DIR = ROOT / "cache"
INVENTORY_PATH = CACHE_DIR / "zabbix_inventory.json"
DASHBOARD_PATH = CACHE_DIR / "vpn_sa_overview.json"

SITES = ("APR", "MSK", "ZEL", "KRG", "DLP")

# Подписи ISP как на вкладке Zabbix «VPN - ОБЗОР ПЛОЩАДОК»
SITE_ISP_LABELS = {
    "APR": ("1 Ростел", "2 Mosline"),
    "MSK": ("1 Citytel", "2 МТС"),
    "ZEL": ("1 Mastert", "2 Dataplan"),
    "KRG": ("1 Ростел", "2 МТС"),
    "DLP": ("1 Ростел", "2 Naukanet"),
}

GROUP_MATRIX = "Network / VPN channels matrix"


def load_dotenv(path: Path | None = None) -> None:
    """Подхватывает KEY=VAL из .env, не перезаписывая уже заданные переменные."""
    env_path = path or ROOT / ".env"
    if not env_path.is_file():
        return
    for raw in env_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip("'").strip('"')
        os.environ.setdefault(key, value)


def require_env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise SystemExit(
            f"Не задан {name}. Скопируйте .env.example в .env и заполните токены."
        )
    return value


def _ssl_ctx(insecure: bool) -> ssl.SSLContext | None:
    if not insecure:
        return None
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    return ctx


def http_json(
    url: str,
    body: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    *,
    insecure: bool = False,
    timeout: int = 60,
) -> Any:
    data = None if body is None else json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="GET" if data is None else "POST")
    req.add_header("Accept", "application/json")
    if data is not None:
        req.add_header("Content-Type", "application/json")
    for key, value in (headers or {}).items():
        req.add_header(key, value)
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=_ssl_ctx(insecure)) as resp:
            raw = resp.read()
            if not raw:
                raise SystemExit(f"Пустой ответ от {url} (HTTP {resp.status})")
            return json.loads(raw.decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:800]
        raise SystemExit(f"HTTP {exc.code} {url}: {detail}") from exc
    except json.JSONDecodeError as exc:
        raise SystemExit(
            f"Ответ {url} не JSON. Для Grafana это обычно HTML логина — нет Bearer-токена."
        ) from exc


def zabbix_call(method: str, params: dict[str, Any]) -> Any:
    url = require_env("ZABBIX_URL")
    token = require_env("ZABBIX_TOKEN")
    payload = {"jsonrpc": "2.0", "method": method, "params": params, "id": 1}
    data = http_json(
        url,
        payload,
        {
            "Content-Type": "application/json-rpc",
            "Authorization": f"Bearer {token}",
        },
    )
    if "error" in data:
        raise SystemExit(f"Zabbix API error: {json.dumps(data['error'], ensure_ascii=False)}")
    return data["result"]


def grafana_headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {require_env('GRAFANA_TOKEN')}"}


def grafana_insecure() -> bool:
    return os.environ.get("GRAFANA_INSECURE", "1").strip() not in {"0", "false", "no"}


def grafana_get(path: str) -> Any:
    base = require_env("GRAFANA_URL").rstrip("/")
    return http_json(f"{base}{path}", headers=grafana_headers(), insecure=grafana_insecure())


def grafana_post(path: str, body: dict[str, Any]) -> Any:
    base = require_env("GRAFANA_URL").rstrip("/")
    return http_json(
        f"{base}{path}",
        body,
        grafana_headers(),
        insecure=grafana_insecure(),
    )


def ds_uid() -> str:
    return os.environ.get("GRAFANA_DS_UID", "eg36e43lolfy8a")


def ds_type() -> str:
    return os.environ.get("GRAFANA_DS_TYPE", "alexanderzobnin-zabbix-datasource")
