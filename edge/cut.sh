#!/usr/bin/env bash
# "Tombol putus" uji gangguan B5 (Peran 2). Jalankan dari mana saja: bash edge/cut.sh stop|start|restart|status
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
compose() { docker compose -f "$ROOT/docker-compose.yml" --project-directory "$ROOT" "$@"; }

case "${1:-status}" in
    stop)    compose stop mosquitto ;;
    start)   compose start mosquitto ;;
    restart) compose restart mosquitto ;;
    status)  compose ps mosquitto ;;
    *)       echo "pakai: $0 {stop|start|restart|status}" >&2; exit 2 ;;
esac
