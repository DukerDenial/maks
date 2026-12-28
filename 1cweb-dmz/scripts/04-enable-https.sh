#!/usr/bin/env bash
# Выпуск или подключение сертификата и включение nginx на 443.

set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=scripts/lib.sh
source "$SCRIPT_DIR/lib.sh"

need_root
load_inventory

SSL_CERT=""
SSL_KEY=""

if [[ "$CERT_MODE" == "letsencrypt" ]]; then
    [[ -n "${LE_EMAIL:-}" ]] || die "для Let's Encrypt заполните LE_EMAIL"
    apt-get update
    apt-get install -y certbot
    mkdir -p /var/www/acme

    # Временный сайт только для проверки ACME на порту 80.
    cat > /etc/nginx/sites-available/1cweb-acme <<EOF
server {
    listen 80;
    listen [::]:80;
    server_name ${DOMAIN};
    location /.well-known/acme-challenge/ { root /var/www/acme; }
    location / { return 404; }
}
EOF
    ln -sfn /etc/nginx/sites-available/1cweb-acme /etc/nginx/sites-enabled/1cweb-acme
    nginx -t
    systemctl reload nginx

    certbot certonly --webroot -w /var/www/acme -d "$DOMAIN" \
        --email "$LE_EMAIL" --agree-tos --non-interactive
    SSL_CERT="/etc/letsencrypt/live/${DOMAIN}/fullchain.pem"
    SSL_KEY="/etc/letsencrypt/live/${DOMAIN}/privkey.pem"
    rm -f /etc/nginx/sites-enabled/1cweb-acme
else
    [[ -f "${CERT_FILE:-}" ]] || die "CERT_MODE=files: нет файла CERT_FILE"
    [[ -f "${KEY_FILE:-}" ]] || die "CERT_MODE=files: нет файла KEY_FILE"
    SSL_CERT="$CERT_FILE"
    SSL_KEY="$KEY_FILE"
fi

render "$ROOT_DIR/configs/nginx-1cweb.conf.template" /etc/nginx/sites-available/1cweb "$SSL_CERT" "$SSL_KEY"
ln -sfn /etc/nginx/sites-available/1cweb /etc/nginx/sites-enabled/1cweb
nginx -t
systemctl reload nginx

echo "HTTPS включён: https://${DOMAIN}/${PUBLISH_NAME}/"
echo "Проверка: scripts/check.sh"
