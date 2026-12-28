#!/usr/bin/env bash
# Общие функции комплекта 1cweb.

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
INVENTORY="${INVENTORY:-$ROOT_DIR/inventory.env}"

die() {
    echo "Ошибка: $*" >&2
    exit 1
}

need_root() {
    [[ "$(id -u)" -eq 0 ]] || die "запустите скрипт от root"
}

load_inventory() {
    [[ -f "$INVENTORY" ]] || die "нет файла $INVENTORY — скопируйте inventory.env.example в inventory.env и заполните"
    # inventory.env заполняется на сервере и в репозиторий не входит.
    set -a
    # shellcheck disable=SC1090,SC1091
    source "$INVENTORY"
    set +a

    local required=(
        ONECWEB_HOSTNAME ONECWEB_IP ZEUS_IP ZEUS_NAME PLATFORM_VERSION
        IB_REF PUBLISH_NAME DOMAIN ADMIN_SSH_CIDR
        RPH_PORT_FROM RPH_PORT_TO CERT_MODE
    )
    local key
    for key in "${required[@]}"; do
        [[ -n "${!key:-}" ]] || die "в inventory.env пустое поле $key"
        [[ "${!key}" != *CHANGE_ME* ]] || die "заполните поле $key в inventory.env"
    done

    [[ "$ONECWEB_HOSTNAME" == "v-1c-web" ]] || die "ONECWEB_HOSTNAME должен быть v-1c-web"
    [[ "$ONECWEB_IP" == "192.168.55.12" ]] || die "ONECWEB_IP должен быть 192.168.55.12"
    [[ "$PLATFORM_VERSION" =~ ^8\.3\.[0-9]+\.[0-9]+$ ]] || die "PLATFORM_VERSION должен быть вида 8.3.xx.xxxx"
    [[ "$PUBLISH_NAME" =~ ^[A-Za-z][A-Za-z0-9_-]*$ ]] || die "PUBLISH_NAME: латиница, начинается с буквы"
    [[ "$IB_REF" =~ ^[A-Za-z0-9_][A-Za-z0-9_-]*$ ]] || die "IB_REF: допустимы латиница, цифры, _ и -"
    [[ "$CERT_MODE" == "letsencrypt" || "$CERT_MODE" == "files" ]] || die "CERT_MODE: letsencrypt или files"

    PLATFORM_DIR="/opt/1cv8/x86_64/${PLATFORM_VERSION}"
    PUBLISH_DIR="/var/www/1c/${PUBLISH_NAME}"
    ZEUS_CONN_NAME="${ZEUS_FQDN:-$ZEUS_NAME}"
    export PLATFORM_DIR PUBLISH_DIR ZEUS_CONN_NAME
}

render() {
    local src="$1"
    local dst="$2"
    local ssl_cert="${3:-}"
    local ssl_key="${4:-}"
    local zeus_fqdn_suffix=""
    if [[ -n "${ZEUS_FQDN:-}" ]]; then
        zeus_fqdn_suffix=" ${ZEUS_FQDN}"
    fi

    sed \
        -e "s|__PLATFORM_VERSION__|${PLATFORM_VERSION}|g" \
        -e "s|__PUBLISH_NAME__|${PUBLISH_NAME}|g" \
        -e "s|__ZEUS_CONN_NAME__|${ZEUS_CONN_NAME}|g" \
        -e "s|__IB_REF__|${IB_REF}|g" \
        -e "s|__ENABLE_CLIENT__|$(xml_bool "${ENABLE_CLIENT:-1}")|g" \
        -e "s|__ENABLE_WS__|$(xml_bool "${ENABLE_WS:-0}")|g" \
        -e "s|__ENABLE_HTTP_SERVICES__|$(xml_bool "${ENABLE_HTTP_SERVICES:-0}")|g" \
        -e "s|__ENABLE_ODATA__|$(xml_bool "${ENABLE_ODATA:-0}")|g" \
        -e "s|__DOMAIN__|${DOMAIN}|g" \
        -e "s|__SSL_CERT__|${ssl_cert}|g" \
        -e "s|__SSL_KEY__|${ssl_key}|g" \
        -e "s|__ZEUS_IP__|${ZEUS_IP}|g" \
        -e "s|__ZEUS_NAME__|${ZEUS_NAME}|g" \
        -e "s|__ZEUS_FQDN_SUFFIX__|${zeus_fqdn_suffix}|g" \
        "$src" > "$dst"
}

xml_bool() {
    if [[ "$1" == "1" || "$1" == "true" ]]; then
        echo "true"
    else
        echo "false"
    fi
}
