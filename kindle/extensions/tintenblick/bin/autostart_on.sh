#!/bin/sh
# Richtet den automatischen Start nach dem Einschalten ein (Upstart-Job).
# Sicherheitsnetz: Liegt im Kindle-Hauptverzeichnis eine Datei TINTENBLICK_AUS, startet nichts.
mntroot rw
cat > /etc/upstart/tintenblick.conf <<'CONF'
# Tintenblick: startet die Wandanzeige nach dem Hochfahren
start on started lab126_gui or started framework
task
script
  [ -f /mnt/us/TINTENBLICK_AUS ] && exit 0
  # nach "Beenden" (Ecke oben links) bis zum nächsten Neustart nicht wieder anspringen
  [ -f /tmp/tintenblick.userstop ] && exit 0
  [ -f /tmp/kd.pid ] && kill -0 "$(cat /tmp/kd.pid)" 2>/dev/null && exit 0
  sleep 60
  [ -f /tmp/tintenblick.userstop ] && exit 0
  sh /mnt/us/extensions/tintenblick/bin/start.sh
end script
CONF
mntroot ro
eips 2 40 "Tintenblick-Autostart ist AN (startet 1 Min. nach dem Hochfahren)" >/dev/null 2>&1
