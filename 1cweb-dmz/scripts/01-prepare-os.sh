#!/usr/bin/env bash
# Подготовка Ubuntu 24.04: пакеты, имя zeus, Apache на localhost, nginx, firewall.

set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=scripts/lib.sh
source "$SCRIPT_DIR/lib.sh"

need_root
load_inventory

# Комплект рассчитан на ubuntu-24.04.2-live-server-amd64 и последующие обновления 24.04.
# shellcheck disable=SC1091
source /etc/os-release
[[ "${ID:-}" == "ubuntu" && "${VERSION_ID:-}" == "24.04" ]] || die "нужна Ubuntu 24.04, сейчас: ${PRETTY_NAME:-неизвестно}"

echo "==> Имя сервера ${ONECWEB_HOSTNAME}"
hostnamectl set-hostname "$ONECWEB_HOSTNAME"
if ! grep -qE "[[:space:]]${ONECWEB_HOSTNAME}([[:space:]]|$)" /etc/hosts; then
    echo "127.0.1.1 ${ONECWEB_HOSTNAME}" >> /etc/hosts
fi

export DEBIAN_FRONTEND=noninteractive

echo "==> Обновление пакетов"
apt-get update
# На Ubuntu 24.04 библиотека GLib называется libglib2.0-0t64, пакета libglib2.0-0 нет.
apt-get install -y --no-install-recommends \
    apache2 nginx ufw curl ca-certificates openssl iproute2 \
    libfreetype6 libgsf-1-114 libgsf-1-common \
    libglib2.0-0t64 libodbc2 libkrb5-3 libgssapi-krb5-2 \
    fontconfig

echo "==> Имя сервера 1С в /etc/hosts"
if ! grep -qE "[[:space:]]${ZEUS_NAME}([[:space:]]|$)" /etc/hosts; then
    render "$ROOT_DIR/configs/hosts.zeus.template" /tmp/hosts.zeus
    cat /tmp/hosts.zeus >> /etc/hosts
fi
getent hosts "$ZEUS_CONN_NAME" >/dev/null || die "имя $ZEUS_CONN_NAME не резолвится"

echo "==> Apache только на 127.0.0.1:8080"
install -m 0644 "$ROOT_DIR/configs/apache-ports.conf" /etc/apache2/ports.conf
install -m 0644 "$ROOT_DIR/configs/apache-security.conf" /etc/apache2/conf-available/1cweb-security.conf
a2enconf 1cweb-security
a2enmod headers deflate
a2dissite 000-default >/dev/null || true
mkdir -p /var/www/1c /var/www/acme
chown -R www-data:www-data /var/www/1c
apache2ctl configtest
systemctl enable --now apache2
systemctl reload apache2

echo "==> nginx пока без сайта 1С: сертификата ещё нет"
rm -f /etc/nginx/sites-enabled/default
systemctl enable --now nginx

echo "==> firewall 1cweb"
ufw --force reset
ufw default deny incoming
ufw default allow outgoing
ufw allow from "$ADMIN_SSH_CIDR" to any port 22 proto tcp
ufw allow 80/tcp
ufw allow 443/tcp
ufw --force enable
ufw status verbose

echo "Готово. Дальше: положите дистрибутив платформы и запустите 02-install-platform-ws.sh"
