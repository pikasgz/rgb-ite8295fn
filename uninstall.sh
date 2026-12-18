#!/usr/bin/env bash
set -Eeuo pipefail

APP_DIR=/opt/rgb-ite8295fn
SERVICE=rgb-ite8295fn.service

if [[ $EUID -ne 0 ]]; then
    echo "Run: sudo $0" >&2
    exit 1
fi

systemctl disable --now "$SERVICE" 2>/dev/null || true
rm -f "/etc/systemd/system/$SERVICE"
rm -f /usr/local/bin/rgb-ite8295fn
rm -f /etc/rgb-ite8295fn.conf
rm -rf -- "$APP_DIR"
systemctl daemon-reload
systemctl reset-failed "$SERVICE" 2>/dev/null || true

echo "ITE8295FN RGB uninstalled."
