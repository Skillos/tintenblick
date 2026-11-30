#!/bin/sh
# Startet die Anzeige im Hintergrund (losgelöst von KUAL, das gleich mit der Oberfläche beendet wird).
DIR="$(cd "$(dirname "$0")/.." && pwd)"
[ -f /tmp/kd.pid ] && kill -0 "$(cat /tmp/kd.pid)" 2>/dev/null && exit 0
rm -f /tmp/kd.stop /tmp/tintenblick.userstop
nohup sh "$DIR/bin/display.sh" > /tmp/tintenblick.log 2>&1 &
