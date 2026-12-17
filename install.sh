#!/usr/bin/env bash
set -Eeuo pipefail

APP_DIR=/opt/ite8295fn-rgb
SOURCE_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)

if [[ $EUID -ne 0 ]]; then
    echo "Run: sudo $0" >&2
    exit 1
fi

if ! command -v apt-get >/dev/null 2>&1 || ! command -v systemctl >/dev/null 2>&1; then
    echo "This installer requires APT and systemd." >&2
    exit 1
fi

missing=()
for package in python3 i2c-tools; do
    if ! dpkg-query -W -f='${Status}' "$package" 2>/dev/null | grep -q "install ok installed"; then
        missing+=("$package")
    fi
done
if (("${#missing[@]}" > 0)); then
    apt-get update
    DEBIAN_FRONTEND=noninteractive apt-get install -y "${missing[@]}"
fi

kernel=$(uname -r | cut -d. -f1-2)
if [[ $(printf '%s\n' 6.15 "$kernel" | sort -V | head -n1) != 6.15 ]]; then
    echo "Linux kernel 6.15 or newer is required (running $(uname -r))." >&2
    exit 1
fi

install -d -m 0755 "$APP_DIR"
install -m 0644 "$SOURCE_DIR/ite8295fn-rgb.py" "$APP_DIR/ite8295fn-rgb.py"
install -m 0644 "$SOURCE_DIR/ite8295fn-rgb.service" /etc/systemd/system/ite8295fn-rgb.service

temporary_bin=$(mktemp)
cat > "$temporary_bin" <<'WRAPPER'
#!/usr/bin/env bash
set -Eeuo pipefail
if [[ $EUID -ne 0 ]]; then
    exec sudo /usr/bin/python3 /opt/ite8295fn-rgb/ite8295fn-rgb.py "$@"
fi
exec /usr/bin/python3 /opt/ite8295fn-rgb/ite8295fn-rgb.py "$@"
WRAPPER
install -o root -g root -m 0755 "$temporary_bin" /usr/local/bin/ite8295fn-rgb
rm -f "$temporary_bin"

if [[ ! -e /etc/ite8295fn-rgb.conf ]]; then
    printf 'MODE=rainbow\nCOLOR=8000FF\nSPEED=0.08\nBRIGHTNESS=keep\n' > /etc/ite8295fn-rgb.conf
    chmod 0644 /etc/ite8295fn-rgb.conf
fi

modprobe i2c-dev
systemctl daemon-reload
systemctl enable --now ite8295fn-rgb.service
echo "ITE8295FN RGB installed. Run: ite8295fn-rgb blue"
