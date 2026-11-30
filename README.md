# Tintenblick

Tintenblick macht einen alten Kindle zur E-Ink-Wandanzeige mit drei Bildschirmen: **Sternenhimmel**, **Wetter** und **3D-Drucker**.

Der Mac Mini rendert die Bilder, der Kindle zeigt sie nur an. Die ganze Logik liegt also im Container, und der Kindle bleibt dumm und stabil.

```
Mac Mini (Docker)                          Kindle Paperwhite 3
┌──────────────────────────┐   WLAN   ┌────────────────────────────┐
│ server/  Python-Renderer │ ◀─────── │ display.sh fragt alle 30 s │
│  • Sterne (astropy)      │  /api/…  │ nach dem Bild und zeichnet │
│  • Wetter (Open-Meteo)   │ ───────▶ │ mit eips. kdtouch liest    │
│  • Drucker (Home Assist.)│   PNG    │ Tipps (Licht, Blättern).   │
└──────────────────────────┘          └────────────────────────────┘
```

## Welcher Bildschirm wann?

| Situation | Anzeige |
|---|---|
| Druck läuft oder ist pausiert | Drucker (Aktualisierung jede Minute) |
| Druck fertig oder abgebrochen | Drucker mit „Druck fertig ✓“, bis jemand tippt (höchstens 3 h) |
| Tagsüber | Wetter |
| Nachts (Sonne mehr als 6° unter dem Horizont) | Sternenhimmel |
| Links oder rechts getippt bzw. gewischt | der gewählte Bildschirm, für 10 Minuten |

**Bedienung am Kindle**
- Mitte antippen: Licht für 30 Sekunden an
- Links oder rechts antippen bzw. wischen: Bildschirm wechseln
- Ganz oben links in die Ecke tippen: Anzeige beenden, normale Kindle-Oberfläche kommt zurück

---

## 1. Server auf dem Mac Mini

Der Mac Mini holt den Code aus dem privaten Repo `Skillos/tintenblick` über einen eigenen Deploy-Key (nur Lesen) und aktualisiert sich per Cron selbst.

```bash
ssh pf@macmini

# Deploy-Key nur für dieses Repo
sudo ssh-keygen -t ed25519 -N "" -C "macmini tintenblick" -f /root/.ssh/tintenblick_deploy
sudo cat /root/.ssh/tintenblick_deploy.pub   # GitHub: Skillos/tintenblick > Settings > Deploy keys, "Allow write access" NICHT anhaken
sudo tee -a /root/.ssh/config >/dev/null <<'CONF'
Host github-tintenblick
    HostName github.com
    User git
    IdentityFile /root/.ssh/tintenblick_deploy
    IdentitiesOnly yes
CONF

cd ~/docker
sudo git clone git@github-tintenblick:Skillos/tintenblick.git tintenblick
cd tintenblick
sudo cp .env.example .env && sudo nano .env    # HA_URL, HA_TOKEN, Standort
sudo docker compose up -d --build
sudo ./update.sh --install                      # Auto-Update alle 5 Minuten
```

Dann `http://macmini/tintenblick/` (über den Proxy) oder direkt `http://macmini:8088` öffnen: Vorschau aller drei Bildschirme und welcher gerade auf dem Kindle wäre.

- **HA-Token:** Home Assistant > Profil > Sicherheit > *Langlebige Zugriffstoken*
- **Drucker:** liest `sensor.p3c_bridge_*` der P3C Bridge (Status, Fortschritt, Restzeit, Fertig um, Schicht, Temperaturen, AMS-Slots)
- **Wetter:** Open-Meteo, kein Schlüssel nötig; Regenvorschau aus 15-Minuten-Werten
- **Updates:** `sudo ./update.sh` prüft sofort, Protokoll in `/var/log/tintenblick-update.log`

## 2. Kindle vorbereiten (einmalig)

1. **Jailbreak** mit WinterBreak2 (Firmware 5.16.2), siehe kindlemodding.org. Den Kindle bis dahin im Flugmodus lassen.
2. **Hotfix:** `Update_hotfix_universal.bin` ins Hauptverzeichnis kopieren, dann *Einstellungen → ⋮ → Kindle aktualisieren*. Danach das Buch *Run Hotfix* in der Bibliothek öffnen. Erst damit laufen Scriptlets.
3. Den Ordner `kindle/extensions/tintenblick` nach `extensions/` auf den Kindle kopieren und die beiden Skripte aus `kindle/documents/` nach `documents/`. KUAL wird nicht gebraucht: Tintenblick startet als Scriptlet direkt aus der Bibliothek. Mit KUAL taucht es zusätzlich dort im Menü auf.
4. In `extensions/tintenblick/display.conf` die **IP des Mac Mini** eintragen, z. B. `SERVER="http://192.168.1.138:8088"`.
5. Auswerfen, dann in der Bibliothek **Tintenblick Touch-Test** öffnen. Oben links tippen sollte etwa `tap 100 50` ergeben, unten rechts etwa `tap 900 950`. Falls X und Y vertauscht oder gespiegelt sind, `TOUCH_FLAGS` anpassen (`-s` tauscht, `-x` und `-y` spiegeln).
6. In der Bibliothek **Tintenblick** öffnen.

Wenn mal etwas hängt: Den Power-Knopf etwa 10 Sekunden halten, dann startet der Kindle neu und ganz normal. Die Anzeige startet (noch) nicht automatisch.

Das Log steht in `/tmp/tintenblick.log` auf dem Kindle (per SSH mit USBNetwork erreichbar).

## Entwicklung

```bash
cd server
python3 tests/make_fixtures.py tests/fixtures
python3 tests/render_all.py           # rendert alle Zustände nach tests/out/
cd app && FIXTURES=../tests/fixtures FAKE_NOW=2026-11-30T11:10 python3 main.py
```

`kdtouch` neu bauen (statisch für ARMv7): `pip install ziglang && kindle/build.sh`

## API

| Endpunkt | Zweck |
|---|---|
| `GET /api/state` | `<screen> <hash> <poll_s>`. Der Kindle zeichnet nur neu, wenn sich der Hash ändert. |
| `GET /api/frame.png` | aktuelles Bild, 1072×1448, 8-Bit-Graustufen |
| `GET /api/tap?zone=left\|right\|center` | Tipp melden: blättern bzw. „fertig“ quittieren |
| `GET /preview/{stars,weather,printer}.png` | einzelne Bildschirme |

## Datenquellen und Lizenzen

- Sternkatalog und Sternbildlinien: [d3-celestial](https://github.com/ofrohn/d3-celestial) (BSD-3-Clause, siehe `server/app/data/LICENSE.d3-celestial`)
- Planeten und Mond: astropy mit eingebauter Ephemeride, offline
- Wetter: [Open-Meteo](https://open-meteo.com) (CC BY 4.0, Quellenangabe auf dem Bildschirm)
