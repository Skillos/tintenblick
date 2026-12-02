# Hinweise für Claude: Tintenblick

Oben steht, was nur für dieses Projekt gilt. Darunter folgen die allgemeinen Regeln. Sie sind in allen meinen Repos gleich, die Vorlage liegt in `Skillos/project-wiki` unter `_vorlagen/claude-allgemein.md`.

## Dieses Projekt

- Gejailbreakter Kindle Paperwhite 3 als E-Ink-Wandanzeige: Sternenhimmel über Boos, Wetter, 3D-Drucker.
- Der Mac Mini rendert die Bilder, der Kindle zeigt sie nur an. Logik gehört auf den Server.
- Server auf dem Mac Mini unter `/home/pf/docker/tintenblick`, Port 8088, Proxy-Pfad `/tintenblick/` (Vorschau). Der Kindle nutzt den Port direkt.
- **Das Repo ist öffentlich.** Keine Geheimnisse, keine HA-Tokens, keine persönlichen Daten.
- Wiki-Seite: `projekte/tintenblick.md`.

## Sprache und Stil

- Antworten, Code-Kommentare, Commit-Nachrichten und Doku auf Deutsch.
- Keine Gedankenstriche (– oder —) in Texten. Stattdessen Punkt, Komma, Doppelpunkt oder Klammern verwenden.
- Schlicht und minimalistisch: klare Oberflächen, schlanker Code, keine unnötigen Abhängigkeiten.

## Mac Mini (Heimserver)

- Hostname `macmini`, IP `192.168.1.138`, Benutzer `pf`, Login per `ssh pf@macmini`.
- Betriebssystem ist **Ubuntu**, nicht macOS. Alle Befehle für Linux schreiben.
- Jede App läuft als Docker-Compose-Projekt unter `/home/pf/docker/<app>`.
- Standard in jeder `docker-compose.yml`: `restart: unless-stopped`, `TZ=Europe/Berlin`, ein `mem_limit`, Daten in `./data`.
- Nur im Heimnetz. Kein Zugriff von außen, keine Portfreigaben, kein Tailscale.
- Backup: nachts um 03:30 per `/usr/local/bin/backup-projekte.sh` nach `/srv/backup`. Bei einer neuen App prüfen, ob ihre Daten mitgesichert werden.

## Deployment über GitHub

- Jede App hat ein eigenes privates Repo unter `Skillos/<app>`, Branch `main`.
- Der Mac Mini holt sich den Code selbst: Deploy-Key (nur Lesezugriff) unter `/root/.ssh/<app>_deploy`, SSH-Host-Alias `github-<app>` in `/root/.ssh/config`.
- Jedes Repo bringt ein `update.sh` mit. Es läuft per `/etc/cron.d/<app>`, prüft alle 5 Minuten `origin/main` und baut bei Änderungen mit `docker compose up -d --build` neu. Protokoll unter `/var/log/<app>-update.log`.
- Nach der Ersteinrichtung gilt: committen und pushen reicht, der Mac Mini aktualisiert sich selbst.
- Vorlage für neue Apps: die vorhandenen Repos (z. B. `Skillos/gif-sammlung`).

## Befehle

- Immer die genauen, kopierfertigen Linux-Befehle angeben, die ich auf dem Mac Mini ausführen muss.
- Dazu sagen, wo sie laufen (auf dem Mac Mini per SSH oder lokal) und in welchem Ordner (`cd ...` mit angeben).
- `sudo` mit angeben, wo es nötig ist.
- Platzhalter nur, wenn es nicht anders geht, und dann erklären, was einzusetzen ist.
- Zum Schluss einen Befehl nennen, mit dem ich prüfen kann, ob es geklappt hat (z. B. `docker ps`, `curl`, Log ansehen).

## Reverse Proxy (Caddy)

- Repo `Skillos/macmini-proxy`, läuft unter `/home/pf/docker/macmini-proxy`, Ports 80 und 443.
- Jede neue Web-App bekommt den Pfad `/<appname>/`, also `http://macmini/<appname>/` bzw. `https://macmini/<appname>/`.
- Die App nur mit relativen Pfaden bauen (`api/...` statt `/api/...`), damit sie unter dem Unterpfad läuft.
- Schritte für eine neue App:
  1. Freien Port wählen. Belegte Ports stehen in der Tabelle im README des Proxy-Repos.
  2. In `conf/Caddyfile` einen Block mit `redir` und `handle_path` ergänzen.
  3. In `site/index.html` in der Liste `SERVICES` eine Kachel ergänzen.
  4. Die Tabelle im README ergänzen.
  5. Committen und pushen.
- Die App bleibt zusätzlich direkt über ihren Port erreichbar.

## Projekt-Wiki

- Repo `Skillos/project-wiki`. Vor jeder Änderung dort `CONVENTIONS.md` lesen.
- Hat das Projekt eine Wiki-Seite, wird sie nach jeder relevanten Änderung aktualisiert (Skill `projekt-wiki`). Das gehört zum Abschluss jeder Aufgabe dazu.
- Neue Projektseiten nur anlegen, wenn ich ausdrücklich darum bitte. Nicht jedes Projekt soll ins Wiki. Bei einem neuen Projekt einmal kurz fragen, ob es eine Seite bekommen soll.
- Läuft eine App auf dem Mac Mini, wird `infrastruktur/mac-mini.md` immer ergänzt (Ordner, Port, Deploy-Key, Cron), auch wenn die App selbst keine eigene Seite hat.

## Neue allgemeine Erkenntnisse

- Ergibt sich bei der Arbeit etwas, das für alle Projekte gilt (neue Konvention, Fallstrick am Mac Mini, geänderter Ablauf), wird es ohne Nachfrage in die Vorlage `_vorlagen/claude-allgemein.md` im Wiki aufgenommen.
- Nur dauerhafte Regeln aufnehmen, keine Einzelfälle. Projektspezifisches gehört in den oberen Abschnitt der CLAUDE.md des jeweiligen Repos, nicht in die Vorlage.
- Am Ende der Antwort in einer Zeile sagen, was aufgenommen wurde, damit ich es zurücknehmen kann.
- Angleichen der Repos: Zu Beginn der Arbeit in einem Repo den allgemeinen Teil der CLAUDE.md mit der Vorlage vergleichen und bei Abweichung mit `python3 _vorlagen/claude-sync.py <Repo-Ordner>` angleichen (eigener Commit). Alle Repos auf einmal nur, wenn ich darum bitte.

## Sicherheit

- Niemals Geheimnisse (API-Keys, Tokens, Passwörter) committen, weder im App-Repo noch im Wiki.
- Geheimnisse liegen in `/home/pf/docker/<app>/.env` auf dem Mac Mini. Im Repo nur eine `.env.example`, und `.env` steht in `.gitignore`.
