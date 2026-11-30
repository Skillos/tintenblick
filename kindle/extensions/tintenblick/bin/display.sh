#!/bin/sh
# Hauptschleife: fragt den Server nach dem aktuellen Bild, zeichnet bei Änderungen neu, verarbeitet Tipps.
DIR="$(cd "$(dirname "$0")/.." && pwd)"
. "$DIR/display.conf"
# FAT-Speicher kennt keine Ausführungsrechte: Touch-Tool nach /tmp kopieren
cp "$DIR/bin/kdtouch" /tmp/kdtouch && chmod +x /tmp/kdtouch
KDTOUCH=/tmp/kdtouch
echo $$ > /tmp/kd.pid
IMG=/tmp/kd.png
WAKE=/tmp/kd.wake

log() { echo "$(date '+%H:%M:%S') $*"; }
light() { lipc-set-prop com.lab126.powerd flIntensity "$1" 2>/dev/null; }

cleanup() {
  [ -f /tmp/kd.touchpid ] && kill "$(cat /tmp/kd.touchpid)" 2>/dev/null
  killall kdtouch 2>/dev/null
  rm -f /tmp/kd.pid /tmp/kd.touchpid
  exit 0
}
trap cleanup TERM INT

# --- Kindle vorbereiten: Bildschirmschoner aus, Oberfläche anhalten, WLAN an, Licht aus ---
lipc-set-prop com.lab126.powerd preventScreenSaver 1 2>/dev/null
sleep 2
stop lab126_gui 2>/dev/null || stop framework 2>/dev/null
lipc-set-prop com.lab126.cmd wirelessEnable 1 2>/dev/null
sleep 3
light 0
eips -c >/dev/null 2>&1

# --- Touch: Mitte = Licht, links/rechts bzw. Wischen = Bildschirm wechseln ---
(
  "$KDTOUCH" $TOUCH_FLAGS | while read -r kind a b; do
    zone=center
    if [ "$kind" = "swipe" ]; then
      [ "$a" = "left" ] && zone=right || zone=left      # nach links wischen = weiter
    elif [ "$kind" = "tap" ]; then
      # oberste linke Ecke = Anzeige beenden und normale Kindle-Oberfläche zurückholen
      if [ "$a" -lt 120 ] && [ "$b" -lt 80 ]; then
        log "Ecke oben links -> beenden"
        sh "$DIR/bin/stop.sh"; exit 0
      fi
      if [ "$a" -lt 300 ]; then zone=left; elif [ "$a" -gt 700 ]; then zone=right; fi
    fi
    log "touch $kind $a $b -> $zone"
    wget -q -O /dev/null "$SERVER/api/tap?zone=$zone" 2>/dev/null
    if [ "$zone" = "center" ]; then
      token=$(date +%s)
      echo "$token" > /tmp/kd.light
      light "$LIGHT_LEVEL"
      ( sleep "$LIGHT_SECONDS"; [ "$(cat /tmp/kd.light 2>/dev/null)" = "$token" ] && light 0 ) &
    fi
    touch "$WAKE"
  done
) &
echo $! > /tmp/kd.touchpid

# --- Hauptschleife ---
last=""; last_screen=""; draws=0; fails=0
while [ ! -f /tmp/kd.stop ]; do
  bat=$(lipc-get-prop com.lab126.powerd battLevel 2>/dev/null)
  chg=$(lipc-get-prop com.lab126.powerd isCharging 2>/dev/null)
  state=$(wget -q -O - "$SERVER/api/state?bat=${bat:-}&chg=${chg:-0}" 2>/dev/null)
  poll=30
  if [ -n "$state" ]; then
    fails=0
    set -- $state
    screen=$1; hash=$2; poll=${3:-30}
    if [ "$hash" != "$last" ] && wget -q -O "$IMG.new" "$SERVER/api/frame.png" 2>/dev/null; then
      mv "$IMG.new" "$IMG"
      draws=$((draws + 1))
      if [ "$screen" != "$last_screen" ] || [ $((draws % FULL_REFRESH_EVERY)) -eq 0 ]; then
        eips -f -g "$IMG" >/dev/null 2>&1
      else
        eips -g "$IMG" >/dev/null 2>&1
      fi
      log "neu gezeichnet: $screen ($hash)"
      last=$hash; last_screen=$screen
    fi
  else
    fails=$((fails + 1))
    log "Server nicht erreichbar ($fails)"
    [ $fails -eq 3 ] && eips 1 58 " Server nicht erreichbar - versuche es weiter ... " >/dev/null 2>&1
    lipc-set-prop com.lab126.cmd wirelessEnable 1 2>/dev/null
  fi
  # schlafen, aber bei Berührung sofort weitermachen
  i=0
  while [ $i -lt "$poll" ] && [ ! -f "$WAKE" ] && [ ! -f /tmp/kd.stop ]; do sleep 1; i=$((i + 1)); done
  [ -f "$WAKE" ] && { rm -f "$WAKE"; sleep 1; }
done
cleanup
