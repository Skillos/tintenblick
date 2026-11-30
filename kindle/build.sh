#!/bin/sh
# Baut kdtouch statisch für ARMv7 (läuft auf Kindle Paperwhite 2/3/4 u. a., egal ob armel oder armhf-Firmware).
# Voraussetzung: pip install ziglang
set -e
cd "$(dirname "$0")"
mkdir -p extensions/tintenblick/bin
python3 -m ziglang cc -target arm-linux-musleabi -mcpu=generic+v7a -Os -s -static \
  -o extensions/tintenblick/bin/kdtouch src/kdtouch.c
file extensions/tintenblick/bin/kdtouch 2>/dev/null || true
