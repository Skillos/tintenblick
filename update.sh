#!/bin/sh
# Auto-Update für den Mac Mini: holt neue Commits von GitHub und baut den Container neu.
#   sudo ./update.sh            sofort prüfen
#   sudo ./update.sh --install  Cron-Job anlegen (alle 5 Minuten als root)
set -e
cd "$(dirname "$(readlink -f "$0")")"
LOG=/var/log/tintenblick-update.log

if [ "$1" = "--install" ]; then
  echo "*/5 * * * * root $(pwd)/update.sh >> $LOG 2>&1" > /etc/cron.d/tintenblick
  chmod 644 /etc/cron.d/tintenblick
  echo "Cron eingerichtet: /etc/cron.d/tintenblick (Protokoll: $LOG)"
  exit 0
fi

git fetch -q origin main
[ "$(git rev-parse HEAD)" = "$(git rev-parse origin/main)" ] && exit 0
echo "$(date '+%F %T') Update $(git rev-parse --short HEAD) -> $(git rev-parse --short origin/main)"
git merge -q --ff-only origin/main
docker compose up -d --build
echo "$(date '+%F %T') fertig"
