#!/bin/sh
# Beendet die Anzeige und stellt die normale Kindle-Oberfläche wieder her.
touch /tmp/kd.stop
touch /tmp/tintenblick.userstop
[ -f /tmp/kd.touchpid ] && kill "$(cat /tmp/kd.touchpid)" 2>/dev/null
[ -f /tmp/kd.pid ] && kill "$(cat /tmp/kd.pid)" 2>/dev/null
killall kdtouch 2>/dev/null
rm -f /tmp/kd.pid /tmp/kd.touchpid
lipc-set-prop com.lab126.powerd preventScreenSaver 0 2>/dev/null
start lab126_gui 2>/dev/null || start framework 2>/dev/null
