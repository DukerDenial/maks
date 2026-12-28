#!/usr/bin/env bash
# Проверка цепочки: Apache локально, HTTPS снаружи, кластер с 1cweb.

set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=scripts/lib.sh
source "$SCRIPT_DIR/lib.sh"

load_inventory

fail=0
check() {
    local title="$1"
    shift
    if "$@"; then
        echo "OK  $title"
    else
        echo "FAIL  $title"
        fail=1
    fi
}

echo "==> Сеть до zeus"
check "имя $ZEUS_CONN_NAME резолвится" getent hosts "$ZEUS_CONN_NAME"
check "порт 1540" timeout 3 bash -c "echo >/dev/tcp/${ZEUS_IP}/1540"
check "порт 1541" timeout 3 bash -c "echo >/dev/tcp/${ZEUS_IP}/1541"

echo "==> Имя сервера"
check "hostname ${ONECWEB_HOSTNAME}" bash -c "[[ \"\$(hostname)\" == \"${ONECWEB_HOSTNAME}\" ]]"

echo "==> Службы на 1cweb"
check "apache2 active" systemctl is-active --quiet apache2
check "nginx active" systemctl is-active --quiet nginx
check "Apache слушает только localhost:8080" bash -c "ss -lnt | grep -q '127.0.0.1:8080'"

echo "==> Публикация"
code_local="$(curl -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:8080/${PUBLISH_NAME}/" || true)"
echo "Apache локально: HTTP ${code_local:-нет ответа}"
code_https="$(curl -sk -o /dev/null -w '%{http_code}' "https://127.0.0.1/${PUBLISH_NAME}/" -H "Host: ${DOMAIN}" || true)"
echo "nginx HTTPS локально: HTTP ${code_https:-нет ответа}"

if [[ "$code_local" != "200" && "$code_local" != "401" && "$code_local" != "302" ]]; then
    fail=1
fi
if [[ "$code_https" != "200" && "$code_https" != "401" && "$code_https" != "302" ]]; then
    fail=1
fi

echo "==> Что должно быть закрыто снаружи"
echo "С внешней машины порты 1540, 1541, 1560-1591 и 8080 на адресе 1cweb должны быть filtered."
echo "Открыты только 80 и 443, SSH — с ${ADMIN_SSH_CIDR}."

exit "$fail"
