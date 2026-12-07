#!/bin/bash
# Импорт дашборда vpn-matrix в Grafana на zel-pl-graf.
# GTOKEN — Grafana service account (не Zabbix API token).
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
BODY="$ROOT/vpn-matrix-import-body.json"
GRAFANA_URL="${GRAFANA_URL:-https://localhost}"

if [[ -z "${GTOKEN:-}" ]]; then
  echo "Задайте GTOKEN (Grafana Bearer) и повторите." >&2
  exit 1
fi

# Viewer/datasource-токен проходит /api/ds/query, но не создаёт дашборды.
# Нужна роль Editor или Admin (dashboards:create / dashboards:write).

if [[ ! -f "$BODY" ]]; then
  python3 "$ROOT/build_vpn_matrix_dashboard.py"
fi

curl -sk -X POST "$GRAFANA_URL/api/dashboards/db" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $GTOKEN" \
  -d @"$BODY"
echo
