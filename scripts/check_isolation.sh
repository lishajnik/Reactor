#!/usr/bin/env bash

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

cd "$ROOT"

command -v bwrap >/dev/null || {
    echo "Bubblewrap не установлен"
    exit 1
}

SANDBOX_DIR="$(mktemp -d)"

trap 'rm -rf -- "$SANDBOX_DIR"' EXIT

mkdir -p "$SANDBOX_DIR/scripts"

cp playwright_compat.py "$SANDBOX_DIR/"
cp scripts/check_browser_sandbox.py "$SANDBOX_DIR/scripts/"
cp -a .playwright-driver "$SANDBOX_DIR/"

echo "Запуск изолированного Chromium"

bwrap \
    --ro-bind /usr /usr \
    --ro-bind /etc /etc \
    --symlink usr/lib /lib \
    --symlink usr/lib64 /lib64 \
    --symlink usr/bin /bin \
    --proc /proc \
    --dev /dev \
    --tmpfs /tmp \
    --tmpfs /home \
    --dir /home/reactor \
    --ro-bind "$SANDBOX_DIR" /app \
    --unshare-net \
    --unshare-pid \
    --unshare-ipc \
    --unshare-uts \
    --die-with-parent \
    --new-session \
    --clearenv \
    --setenv HOME /home/reactor \
    --setenv PATH /usr/bin:/bin \
    --setenv PYTHONPATH /app \
    --setenv LANG C.UTF-8 \
    --chdir /app \
    /usr/bin/python3 \
    /app/scripts/check_browser_sandbox.py

echo "Sandbox: OK"
