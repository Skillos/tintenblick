"""Tintenblick-Server: wählt den passenden Bildschirm und liefert ihn als PNG aus.

Endpunkte
  GET /api/state          -> "<screen> <hash> <poll_s>"   (für den Kindle, leicht per Shell lesbar)
  GET /api/frame.png      -> aktuelles Bild
  GET /api/tap?zone=left|right|center
  GET /preview/<screen>.png, GET /  -> Vorschau im Browser
"""
import hashlib
import logging
import os
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timezone, timedelta
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
from zoneinfo import ZoneInfo

import json
import stars
import weather
import printer
import common
from common import SCREENS

log = logging.getLogger("tintenblick")


@dataclass
class Config:
    place: str = os.getenv("PLACE", "Boos")
    lat: float = float(os.getenv("LAT", "50.0"))
    lon: float = float(os.getenv("LON", "7.4"))
    tz: str = os.getenv("TZ", "Europe/Berlin")
    dark: bool = os.getenv("THEME", "light") == "dark"
    ha_url: str = os.getenv("HA_URL", "")
    ha_token: str = os.getenv("HA_TOKEN", "")
    printer_prefix: str = os.getenv("PRINTER_PREFIX", "p3c_bridge_")
    printer_name: str = os.getenv("PRINTER_NAME", "Bambu Lab P3C")
    manual_minutes: int = int(os.getenv("MANUAL_MINUTES", "10"))
    finished_hours: float = float(os.getenv("FINISHED_HOURS", "3"))
    fixtures: str = os.getenv("FIXTURES", "")          # Ordner mit Testdaten statt echter Abrufe
    fake_now: str = os.getenv("FAKE_NOW", "")          # z. B. 2026-11-30T11:10 für Tests

    @property
    def printer_enabled(self):
        return bool((self.ha_url and self.ha_token) or self.fixtures)


cfg = Config()
TZ = ZoneInfo(cfg.tz)


def now_local():
    if cfg.fake_now:
        return datetime.fromisoformat(cfg.fake_now).replace(tzinfo=TZ)
    return datetime.now(TZ)


class Source:
    """Holt Daten höchstens alle `ttl` Sekunden; behält bei Fehlern die letzten guten Daten."""

    def __init__(self, name, fn, ttl):
        self.name, self.fn, self.ttl = name, fn, ttl
        self.data, self.at, self.lock = None, 0.0, threading.Lock()

    def get(self):
        with self.lock:
            if time.time() - self.at > self.ttl:
                try:
                    if cfg.fixtures:
                        with open(os.path.join(cfg.fixtures, f"{self.name}.json")) as f:
                            self.data = json.load(f)
                    else:
                        self.data = self.fn(cfg)
                except Exception as e:  # noqa: BLE001
                    log.warning("%s: Abruf fehlgeschlagen: %s", self.name, e)
                    if time.time() - self.at > 3 * 3600:
                        self.data = None
                self.at = time.time()
            return self.data


WEATHER = Source("weather", weather.fetch, 600)
PRINTER = Source("printer", printer.fetch, 30)


class State:
    def __init__(self):
        self.manual = None
        self.manual_until = None
        # Quittierung gilt pro Druckauftrag, nicht pro HA-Zustandswechsel: Startet die
        # Bridge neu, springt der Status kurz auf "unavailable" und last_changed ändert sich.
        self.last_active = None       # zuletzt "druckt/pausiert" gesehen
        self.finish_seen = None       # Beginn des aktuellen "fertig"-Zustands
        self.acked_at = None          # Zeitpunkt der Quittierung
        self.lock = threading.Lock()

    FIELDS = ("last_active", "finish_seen", "acked_at")

    def load(self, path):
        try:
            with open(path) as f:
                data = json.load(f)
            for k in self.FIELDS:
                if data.get(k):
                    setattr(self, k, datetime.fromisoformat(data[k]))
        except FileNotFoundError:
            pass
        except Exception as e:  # kaputte Datei: neu anfangen
            log.warning("Zustand nicht lesbar: %s", e)

    def save(self, path):
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            tmp = path + ".tmp"
            with open(tmp, "w") as f:
                json.dump({k: getattr(self, k).isoformat() if getattr(self, k) else None
                           for k in self.FIELDS}, f)
            os.replace(tmp, path)
        except Exception as e:
            log.warning("Zustand nicht speicherbar: %s", e)


STATE_FILE = os.getenv("STATE_FILE", "/data/state.json")
ST = State()
ST.load(STATE_FILE)


def available():
    return [s for s in SCREENS if s != "printer" or cfg.printer_enabled]


def observe(pd, now):
    """Merkt sich Druckbeginn/-ende über Neustarts und kurze Ausfälle hinweg."""
    ph = printer.phase(pd) if pd else "offline"
    changed = False
    with ST.lock:
        if ph in ("printing", "paused"):
            if not ST.last_active or now - ST.last_active > timedelta(minutes=5):
                changed = True
            ST.last_active = now
        elif ph in ("finished", "failed"):
            new_job = ST.finish_seen is None or (ST.last_active and ST.finish_seen < ST.last_active)
            if new_job:
                ST.finish_seen = printer.finished_since(pd) or now
                changed = True
        if changed:
            ST.save(STATE_FILE)
    return ph


def printer_wants_screen(pd, now):
    ph = observe(pd, now)
    if ph in ("printing", "paused"):
        return True
    if ph in ("finished", "failed") and ST.finish_seen:
        acked = ST.acked_at and ST.acked_at >= ST.finish_seen
        if not acked and now - ST.finish_seen < timedelta(hours=cfg.finished_hours):
            return True
    return False


def choose(now):
    pd = PRINTER.get() if cfg.printer_enabled else None
    with ST.lock:
        if ST.manual and ST.manual_until and now < ST.manual_until:
            return ST.manual, pd
        ST.manual = None
    if pd and printer_wants_screen(pd, now):
        return "printer", pd
    try:
        night = stars.sun_altitude(now.astimezone(timezone.utc), cfg.lat, cfg.lon) < -6
    except Exception as e:  # Astronomie darf die Bildschirmwahl nie lahmlegen
        log.warning("Sonnenstand nicht berechenbar: %s", e)
        night = not (8 <= now.hour < 17)
    return ("stars" if night else "weather"), pd


def render_key(screen, now, pd):
    return _render_key(screen, now, pd) + f"-b{common.STATUS['battery']}{int(common.STATUS['charging'])}"


def _render_key(screen, now, pd):
    if screen == "stars":
        return f"stars-{now:%Y%m%d%H}-{now.minute // 15}"
    if screen == "weather":
        return f"weather-{WEATHER.at:.0f}-{now:%Y%m%d%H}-{now.minute // 15}"
    raw = {k: v for k, v in (pd or {}).items() if k != "_raw"}
    active = pd and printer.phase(pd) in ("printing", "paused")
    tick = f"{now:%H%M}" if active else f"{now:%H}-{now.minute // 15}"
    return "printer-" + hashlib.sha1(json.dumps(raw, sort_keys=True).encode()).hexdigest()[:10] + "-" + tick


_cache = {}
_render_lock = threading.Lock()


def render(screen, now, pd=None):
    key = render_key(screen, now, pd)
    with _render_lock:
        if key in _cache:
            return key, _cache[key]
        if screen == "stars":
            png = stars.render(now, now.astimezone(timezone.utc), cfg, cfg.dark)
        elif screen == "weather":
            png = weather.render(WEATHER.get(), now.replace(tzinfo=None), cfg, cfg.dark)
        else:
            png = printer.render(pd if pd is not None else PRINTER.get(), now, cfg, cfg.dark)
        _cache.clear() if len(_cache) > 12 else None
        _cache[key] = png
        return key, png


def poll_seconds(screen, pd):
    if screen == "printer" and pd and printer.phase(pd) in ("printing", "paused"):
        return 60
    return 30


def tap(zone, now):
    pd = PRINTER.get() if cfg.printer_enabled else None
    current, _ = choose(now)
    with ST.lock:
        if pd and printer.phase(pd) in ("finished", "failed"):
            ST.acked_at = now
            ST.save(STATE_FILE)
        scr = available()
        if zone in ("left", "right") and current in scr:
            i = scr.index(current) + (1 if zone == "right" else -1)
            ST.manual = scr[i % len(scr)]
            ST.manual_until = now + timedelta(minutes=cfg.manual_minutes)


INDEX = """<!doctype html><meta charset=utf-8><title>Tintenblick</title>
<style>body{font-family:system-ui;margin:24px;background:#eee}img{height:80vh;margin:8px;border:1px solid #999;
background:#fff}</style><h1>Tintenblick</h1><p>Aktuell auf dem Kindle: <b>%s</b></p>
<img src="preview/stars.png"><img src="preview/weather.png">%s"""


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):  # noqa: N802
        u = urlparse(self.path)
        q = parse_qs(u.query)
        now = now_local()
        try:
            if u.path == "/api/state":
                try:  # Akkustand vom Kindle: ?bat=87&chg=1
                    if "bat" in q:
                        common.STATUS["battery"] = max(0, min(100, int(q["bat"][0])))
                        common.STATUS["charging"] = q.get("chg", ["0"])[0] == "1"
                except ValueError:
                    pass
                screen, pd = choose(now)
                key, _ = render(screen, now, pd)
                h = hashlib.sha1(key.encode()).hexdigest()[:10]
                return self._send(200, f"{screen} {h} {poll_seconds(screen, pd)}\n".encode(), "text/plain")
            if u.path == "/api/frame.png":
                screen, pd = choose(now)
                return self._send(200, render(screen, now, pd)[1], "image/png")
            if u.path == "/api/tap":
                tap(q.get("zone", ["center"])[0], now)
                return self._send(200, b"ok\n", "text/plain")
            if u.path.startswith("/preview/") and u.path.endswith(".png"):
                screen = u.path[9:-4]
                if screen not in available():
                    return self._send(404, b"unknown screen\n", "text/plain")
                return self._send(200, render(screen, now)[1], "image/png")
            if u.path == "/":
                screen, _ = choose(now)
                extra = '<img src="preview/printer.png">' if cfg.printer_enabled else ""
                return self._send(200, (INDEX % (screen, extra)).encode(), "text/html; charset=utf-8")
            if u.path == "/health":
                return self._send(200, b"ok\n", "text/plain")
            self._send(404, b"not found\n", "text/plain")
        except Exception as e:  # noqa: BLE001
            log.exception("Fehler bei %s", self.path)
            self._send(500, f"error: {e}\n".encode(), "text/plain")

    def log_message(self, fmt, *args):
        log.debug(fmt, *args)


def main():
    logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"), format="%(asctime)s %(levelname)s %(message)s")
    port = int(os.getenv("PORT", "8088"))
    log.info("Tintenblick auf Port %s · %s (%.2f, %.2f) · Drucker %s", port, cfg.place, cfg.lat, cfg.lon,
             "an" if cfg.printer_enabled else "aus")
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()


if __name__ == "__main__":
    main()
