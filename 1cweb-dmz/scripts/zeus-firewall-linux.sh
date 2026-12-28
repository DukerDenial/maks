#!/usr/bin/env bash
# Правила ufw на zeus, если сервер 1С работает на Linux.
# Запускать на zeus от root. Адрес 1cweb передаётся первым аргументом.

set -euo pipefail

ONECWEB_IP="${1:-}"
RPH_PORT_FROM="${2:-1560}"
RPH_PORT_TO="${3:-1591}"

[[ -n "$ONECWEB_IP" ]] || { echo "Использование: $0 <ONECWEB_IP> [RPH_PORT_FROM] [RPH_PORT_TO]" >&2; exit 1; }
[[ "$(id -u)" -eq 0 ]] || { echo "Запустите от root" >&2; exit 1; }

ufw allow from "$ONECWEB_IP" to any port 1540 proto tcp
ufw allow from "$ONECWEB_IP" to any port 1541 proto tcp
ufw allow from "$ONECWEB_IP" to any port "${RPH_PORT_FROM}:${RPH_PORT_TO}" proto tcp
ufw status numbered
