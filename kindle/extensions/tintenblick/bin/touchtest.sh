#!/bin/sh
# Zeigt 20 Sekunden lang die erkannten Tipps an. Oben links tippen sollte etwa "tap 50 50" ergeben,
# unten rechts etwa "tap 950 950". Sonst TOUCH_FLAGS in display.conf anpassen (-s / -x / -y).
DIR="$(cd "$(dirname "$0")/.." && pwd)"
. "$DIR/display.conf"
# FAT-Speicher kennt keine Ausführungsrechte: Touch-Tool nach /tmp kopieren
cp "$DIR/bin/kdtouch" /tmp/kdtouch && chmod +x /tmp/kdtouch
KDTOUCH=/tmp/kdtouch
say() { eips "$1" "$2" "$3" >/dev/null 2>&1; }

sleep 2
eips -c >/dev/null 2>&1
say 2 4 "TINTENBLICK TOUCH-TEST (20 Sekunden)"
say 2 6 "1. Tippe einmal OBEN LINKS in die Ecke"
say 2 7 "2. Tippe einmal UNTEN RECHTS in die Ecke"
say 2 8 "3. Tippe einmal in die MITTE"
row=11
"$KDTOUCH" $TOUCH_FLAGS 2>/dev/null | while read -r line; do
  say 2 $row "$line                    "
  echo "$line" >> /tmp/tintenblick-touch.log
  row=$((row + 1)); [ $row -gt 30 ] && row=11
done &
sleep 20
killall kdtouch 2>/dev/null
say 2 33 "Fertig. Bildschirm wird gleich neu aufgebaut."
sleep 3
# Kindle-Oberfläche neu zeichnen lassen
lipc-set-prop com.lab126.appmgrd start app://com.lab126.booklet.home >/dev/null 2>&1
