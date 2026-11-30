"""Rendert alle Bildschirme mit Testdaten nach tests/out/."""
import json, os, sys
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))
os.environ.setdefault("FIXTURES", "x")
import main, stars, weather, printer
here = os.path.dirname(__file__); fx = os.path.join(here, "fixtures"); out = os.path.join(here, "out")
os.makedirs(out, exist_ok=True)
tz = ZoneInfo("Europe/Berlin"); cfg = main.cfg
def w(name, png): open(os.path.join(out, name), "wb").write(png); print(name, len(png))
night = datetime(2026, 11, 30, 21, 0, tzinfo=tz)
w("stars.png", stars.render(night, night.astimezone(timezone.utc), cfg))
w("stars_dark.png", stars.render(night, night.astimezone(timezone.utc), cfg, dark=True))
day = datetime(2026, 11, 30, 11, 10)
wd = json.load(open(f"{fx}/weather.json"))
w("weather.png", weather.render(wd, day, cfg))
dry = json.loads(json.dumps(wd)); dry["minutely_15"]["precipitation"] = [0] * 8
w("weather_dry.png", weather.render(dry, day, cfg))
w("weather_none.png", weather.render(None, day, cfg))
nowa = day.replace(tzinfo=tz)
for k in ("printing", "finished", "idle"):
    w(f"printer_{k}.png", printer.render(json.load(open(f"{fx}/printer_{k}.json")), nowa, cfg))
w("printer_offline.png", printer.render({}, nowa, cfg))
