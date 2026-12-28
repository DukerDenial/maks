#!/usr/bin/env bash
# Публикация базы zeus на Apache. Наружу сервисы по умолчанию закрыты.

set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=scripts/lib.sh
source "$SCRIPT_DIR/lib.sh"

need_root
load_inventory

[[ -x "$PLATFORM_DIR/webinst" ]] || die "сначала выполните 02-install-platform-ws.sh"
[[ -f "$PLATFORM_DIR/wsap24.so" ]] || die "нет модуля $PLATFORM_DIR/wsap24.so"

echo "==> Проверка доступности кластера с 1cweb"
timeout 3 bash -c "echo >/dev/tcp/${ZEUS_IP}/1540" || die "с 1cweb не открывается ${ZEUS_IP}:1540"
timeout 3 bash -c "echo >/dev/tcp/${ZEUS_IP}/1541" || die "с 1cweb не открывается ${ZEUS_IP}:1541"

echo "==> Каталог публикации"
mkdir -p "$PUBLISH_DIR"
render "$ROOT_DIR/configs/default.vrd.template" "$PUBLISH_DIR/default.vrd"
chown -R www-data:www-data /var/www/1c
chmod 0644 "$PUBLISH_DIR/default.vrd"

echo "==> Конфиг Apache"
render "$ROOT_DIR/configs/apache-1c-publication.conf.template" /etc/apache2/conf-available/1c-publish.conf
a2enconf 1c-publish
apache2ctl configtest
systemctl restart apache2

echo "==> Локальная проверка публикации"
sleep 1
code="$(curl -s -o /tmp/1c-publish-check.out -w '%{http_code}' "http://127.0.0.1:8080/${PUBLISH_NAME}/" || true)"
echo "HTTP-код Apache: ${code:-нет ответа}"
if [[ "$code" != "200" && "$code" != "401" && "$code" != "302" ]]; then
    echo "Публикация пока не отвечает как рабочая. Смотрите /var/log/apache2/error.log" >&2
    tail -n 40 /var/log/apache2/error.log >&2 || true
    exit 1
fi

echo "Публикация отвечает локально. Дальше: 04-enable-https.sh"
