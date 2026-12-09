#!/usr/bin/env bash

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

if [ "$#" -ne 2 ]; then
    echo "Usage: $0 input.json output_directory" >&2
    exit 1
fi

INPUT="$(realpath -e "$1")"

mkdir -p "$2"

OUTPUT="$(realpath -e "$2")"

SANDBOX_DIR="$(mktemp -d)"

trap 'rm -rf -- "$SANDBOX_DIR"' EXIT

cd "$ROOT"

cp render_worker.py "$SANDBOX_DIR/"
cp playwright_compat.py "$SANDBOX_DIR/"
cp offline_renderer.py "$SANDBOX_DIR/"
cp page_analysis.py "$SANDBOX_DIR/"
cp investigation_limits.py "$SANDBOX_DIR/"

cp -a .playwright-driver "$SANDBOX_DIR/"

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
    --ro-bind "$INPUT" /input.json \
    --bind "$OUTPUT" /output \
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
    /app/render_worker.py \
    --input /input.json \
    --output /output
