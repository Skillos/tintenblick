#!/bin/sh
# Entfernt den automatischen Start wieder.
mntroot rw
rm -f /etc/upstart/tintenblick.conf
mntroot ro
eips 2 40 "Tintenblick-Autostart ist AUS" >/dev/null 2>&1
