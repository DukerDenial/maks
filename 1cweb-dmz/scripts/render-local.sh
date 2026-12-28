#!/usr/bin/env bash
# Собрать конфиги из шаблонов без установки. Нужен для проверки комплекта.

set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=scripts/lib.sh
source "$SCRIPT_DIR/lib.sh"

OUT_DIR="${1:-$ROOT_DIR/out}"
load_inventory
mkdir -p "$OUT_DIR"

SSL_CERT="${CERT_FILE:-/etc/letsencrypt/live/${DOMAIN}/fullchain.pem}"
SSL_KEY="${KEY_FILE:-/etc/letsencrypt/live/${DOMAIN}/privkey.pem}"

render "$ROOT_DIR/configs/default.vrd.template" "$OUT_DIR/default.vrd"
render "$ROOT_DIR/configs/apache-1c-publication.conf.template" "$OUT_DIR/1c-publish.conf"
render "$ROOT_DIR/configs/nginx-1cweb.conf.template" "$OUT_DIR/nginx-1cweb.conf" "$SSL_CERT" "$SSL_KEY"
render "$ROOT_DIR/configs/hosts.zeus.template" "$OUT_DIR/hosts.zeus"
cp "$ROOT_DIR/configs/apache-ports.conf" "$OUT_DIR/apache-ports.conf"
cp "$ROOT_DIR/configs/apache-security.conf" "$OUT_DIR/apache-security.conf"

echo "Конфиги собраны в $OUT_DIR"
