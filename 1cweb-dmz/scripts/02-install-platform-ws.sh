#!/usr/bin/env bash
# Установка модуля расширения веб-сервера 1С той же версии, что на zeus.

set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=scripts/lib.sh
source "$SCRIPT_DIR/lib.sh"

need_root
load_inventory

PLATFORM_INSTALLER="${PLATFORM_INSTALLER:-/root/setup-full-${PLATFORM_VERSION}-x86_64.run}"
[[ -f "$PLATFORM_INSTALLER" ]] || die "нет дистрибутива $PLATFORM_INSTALLER — скачайте с releases.1c.ru версию $PLATFORM_VERSION"

echo "==> Установка компонента ws, версия $PLATFORM_VERSION"
chmod +x "$PLATFORM_INSTALLER"
# На отдельном веб-сервере кластер не нужен, достаточно модуля веб-сервера.
"$PLATFORM_INSTALLER" --mode unattended --enable-components ws

[[ -f "$PLATFORM_DIR/wsap24.so" ]] || die "после установки нет $PLATFORM_DIR/wsap24.so"
[[ -x "$PLATFORM_DIR/webinst" ]] || die "после установки нет $PLATFORM_DIR/webinst"

missing="$(ldd "$PLATFORM_DIR/wsap24.so" | grep "not found" || true)"
if [[ -n "$missing" ]]; then
    die "у модуля 1С не хватает библиотек: $missing"
fi

echo "Модуль: $PLATFORM_DIR/wsap24.so"
echo "Дальше: 03-publish.sh"
