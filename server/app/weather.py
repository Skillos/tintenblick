"""Wetter von Open-Meteo (kein API-Schlüssel nötig) und Wetterbildschirm."""
import json
import urllib.parse
import urllib.request
from datetime import datetime, timedelta

import numpy as np
from matplotlib.patches import FancyBboxPatch, Rectangle, Circle

from common import W, canvas, to_png, theme, header, footer, long_date, message_screen

API = "https://api.open-meteo.com/v1/forecast"

# WMO-Wettercodes -> (Text, Symbol)
WMO = {
    0: ("Klar", "☀"), 1: ("Überwiegend klar", "☀"), 2: ("Teils bewölkt", "sun+cloud"), 3: ("Bedeckt", "☁"),
    45: ("Nebel", "≡"), 48: ("Reifnebel", "≡"),
    51: ("Leichter Niesel", "☂"), 53: ("Niesel", "☂"), 55: ("Starker Niesel", "☂"),
    56: ("Gefrierender Niesel", "☂"), 57: ("Gefrierender Niesel", "☂"),
    61: ("Leichter Regen", "☂"), 63: ("Regen", "☂"), 65: ("Starker Regen", "☂"),
    66: ("Gefrierender Regen", "☂"), 67: ("Gefrierender Regen", "☂"),
    71: ("Leichter Schneefall", "❄"), 73: ("Schneefall", "❄"), 75: ("Starker Schneefall", "❄"),
    77: ("Schneegriesel", "❄"), 80: ("Regenschauer", "☂"), 81: ("Regenschauer", "☂"),
    82: ("Heftige Schauer", "☂"), 85: ("Schneeschauer", "❄"), 86: ("Schneeschauer", "❄"),
    95: ("Gewitter", "⚡"), 96: ("Gewitter mit Hagel", "⚡"), 99: ("Gewitter mit Hagel", "⚡"),
}
DIRS = ["N", "NO", "O", "SO", "S", "SW", "W", "NW"]
DAYS = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]


def fetch(cfg):
    q = {
        "latitude": cfg.lat, "longitude": cfg.lon, "timezone": cfg.tz,
        "current": "temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,"
                   "wind_speed_10m,wind_gusts_10m,wind_direction_10m",
        "minutely_15": "precipitation", "forecast_minutely_15": 8,
        "hourly": "temperature_2m,precipitation_probability", "forecast_hours": 24,
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,sunrise,sunset",
        "forecast_days": 5,
    }
    url = API + "?" + urllib.parse.urlencode(q)
    with urllib.request.urlopen(url, timeout=20) as r:
        return json.load(r)


def wmo(code):
    return WMO.get(int(code), ("–", "☁"))


def symbol(ax, x, y, sym, size, FG, GREY):
    """Wettersymbol zeichnen. DejaVu Sans hat kein ⛅, daher aus ☀ und ☁ zusammengesetzt."""
    if sym == "sun+cloud":
        px = size * 100 / 72
        ax.text(x + px * 0.16, y - px * 0.16, "☀", fontsize=size * 0.75, ha="center", color=GREY,
                fontfamily="DejaVu Sans")
        ax.text(x - px * 0.06, y + px * 0.02, "☁", fontsize=size * 1.0, ha="center", color=FG,
                fontfamily="DejaVu Sans")
        return
    ax.text(x, y, sym, fontsize=size, ha="center", color=FG, fontfamily="DejaVu Sans")


def nowcast(d, now):
    """Nächste Stunde aus 15-Minuten-Werten (mm je 15 min -> mm/h). Liefert Slots (Start, mm/h)."""
    m = d["minutely_15"]
    slots = []
    for ts, v in zip(m["time"], m["precipitation"]):
        end = datetime.fromisoformat(ts)
        start = end - timedelta(minutes=15)
        if end <= now:
            continue
        slots.append((start, (v or 0) * 4))
        if len(slots) == 4:
            break
    return slots


def headline(slots):
    wet = [r > 0.1 for _, r in slots]
    if not any(wet):
        return "Die nächste Stunde bleibt trocken", None
    if wet[0]:
        if all(wet):
            return "Es regnet – hält vorerst an", "Regenschirm einpacken"
        end = slots[wet.index(False)][0]
        return f"Regen bis ca. {end:%H:%M}", "Danach erst mal trocken"
    start = slots[wet.index(True)][0]
    peak = max(slots, key=lambda s: s[1])
    return f"Regen ab ca. {start:%H:%M}", f"am stärksten gegen {peak[0]:%H:%M}"


def render(d, now, cfg, dark=False):
    t = theme(dark)
    FG, GREY, LIGHT = t["FG"], t["GREY"], t["LIGHT"]
    if not d:
        return message_screen(t, f"Wetter in {cfg.place}", long_date(now), "Keine Wetterdaten",
                              "Open-Meteo ist gerade nicht erreichbar", 1)
    c = d["current"]
    fig, ax = canvas(t)
    header(ax, t, f"Wetter in {cfg.place}", f"{long_date(now)} · {now:%H:%M} Uhr", 1)

    text, sym = wmo(c["weather_code"])
    ax.text(70, 345, f"{round(c['temperature_2m'])}°", fontsize=110, fontweight="bold", color=FG)
    ax.text(370, 262, text, fontsize=26, fontweight="bold", color=FG)
    wdir = DIRS[int((c["wind_direction_10m"] + 22.5) % 360 // 45)]
    ax.text(370, 302, f"gefühlt {round(c['apparent_temperature'])}° · Wind {round(c['wind_speed_10m'])} km/h {wdir}",
            fontsize=18, color=GREY)
    ax.text(370, 334, f"Luftfeuchte {round(c['relative_humidity_2m'])} % · Böen bis {round(c['wind_gusts_10m'])} km/h",
            fontsize=18, color=GREY)
    # Sonnenauf- bzw. -untergang als dritte Zeile
    try:
        sr = datetime.fromisoformat(d["daily"]["sunrise"][0]); ss = datetime.fromisoformat(d["daily"]["sunset"][0])
        sun = f"Sonnenaufgang {sr:%H:%M}" if now < sr else (f"Sonnenuntergang {ss:%H:%M}" if now < ss else
              f"Sonnenaufgang morgen {datetime.fromisoformat(d['daily']['sunrise'][1]):%H:%M}")
        ax.text(370, 366, sun, fontsize=18, color=GREY)
    except (KeyError, IndexError, ValueError):
        pass
    symbol(ax, W - 110, 330, sym, 96, FG, GREY)

    # --- Nächste Stunde ---
    slots = nowcast(d, now)
    title, sub = headline(slots)
    dry = sub is None
    PX0, PY0, PW = 70, 410, W - 140
    PH = 190 if dry else 500
    ax.add_patch(FancyBboxPatch((PX0, PY0), PW, PH, boxstyle="round,pad=0,rounding_size=22",
                                fc=t["BG"], ec=FG, lw=2.4))
    ax.text(PX0 + 40, PY0 + 62, "NÄCHSTE STUNDE", fontsize=16, fontweight="bold", color=GREY)
    ax.text(PX0 + 40, PY0 + 125, title, fontsize=34 if dry else 36, fontweight="bold", color=FG)
    if not dry:
        ax.text(PX0 + 40, PY0 + 170, sub, fontsize=17, color=GREY)
        BX0, BX1, BASE, BH = PX0 + 60, PX0 + PW - 90, PY0 + 395, 180

        def by(v):
            return BASE - min(v, 4.0) / 4.0 * BH

        for v, lbl in ((0.5, "leicht"), (2.0, "mäßig"), (4.0, "stark")):
            ax.plot([BX0, BX1], [by(v), by(v)], color=LIGHT, lw=1.4, ls=(0, (3, 4)))
            ax.text(BX1 + 8, by(v) + 5, lbl, fontsize=14, color=GREY)
        step = (BX1 - BX0) / max(len(slots), 1)
        bw = step * 0.6
        for i, (st, v) in enumerate(slots):
            x = BX0 + i * step + (step - bw) / 2
            if v <= 0.1:
                ax.add_patch(Circle((x + bw / 2, BASE - 6), 6, fc=LIGHT, ec="none"))
            else:
                h = BASE - by(v)
                col = FG if v >= 2.0 else "#555555" if v >= 0.5 else "#999999"
                ax.add_patch(FancyBboxPatch((x, BASE - h), bw, h, boxstyle="round,pad=0,rounding_size=10",
                                            fc=col, ec="none"))
            ax.text(x + bw / 2, BASE + 38, "jetzt" if i == 0 else f"{st:%H:%M}", fontsize=14, ha="center",
                    color=FG if i == 0 else GREY, fontweight="bold" if i == 0 else "normal")
        ax.plot([BX0, BX1], [BASE + 4, BASE + 4], color=FG, lw=1.5)
        if slots and slots[0][1] <= 0.1:
            ax.text(PX0 + 40, PY0 + PH - 30, "☂  Schirm mitnehmen, wenn du gleich los willst",
                    fontsize=15, color=FG, fontweight="bold")

    # --- Stundenkurve ---
    hy = PY0 + PH + 55
    ax.text(70, hy, "Nächste 12 Stunden", fontsize=18, fontweight="bold", color=FG)
    hh = d["hourly"]
    times = [datetime.fromisoformat(x) for x in hh["time"]]
    idx = [i for i, ts in enumerate(times) if ts >= now.replace(minute=0, second=0, microsecond=0)][:12]
    temps = np.array([hh["temperature_2m"][i] for i in idx])
    probs = np.array([hh["precipitation_probability"][i] or 0 for i in idx])
    CY0 = hy + 45
    CH = max(150, min(1180 - CY0, 340))
    X0, X1 = 110, W - 90
    n = len(idx)
    xs = X0 + np.arange(n) / max(n - 1, 1) * (X1 - X0)
    for x, p in zip(xs, probs):
        h = p / 100 * CH
        ax.add_patch(Rectangle((x - 16, CY0 + CH - h), 32, h, fc=t["FILL"], ec="none"))
    lo, hi = temps.min() - 1, temps.max() + 1
    ty = CY0 + CH - (temps - lo) / max(hi - lo, 1) * CH * 0.8 - 14
    ax.plot(xs, ty, color=FG, lw=4, solid_joinstyle="round")
    ax.scatter(xs, ty, s=40, c=FG, zorder=3)
    for x, v, y in zip(xs, temps, ty):
        ax.text(x, y - 18, f"{round(v)}°", fontsize=19, ha="center", color=FG, fontweight="bold")
    for k, (x, i) in enumerate(zip(xs, idx)):
        if k % 2 == 0:
            ax.text(x, CY0 + CH + 34, f"{times[i]:%H} Uhr", fontsize=16, ha="center", color=GREY)
    ax.plot([X0 - 25, X1 + 25], [CY0 + CH, CY0 + CH], color=FG, lw=2)
    ax.text(X1 + 25, hy, "graue Balken: Regenrisiko", fontsize=14, ha="right", color=GREY)

    # --- 4 Tage ---
    dd = d["daily"]
    DY = 1268
    cw = (W - 140) / 4
    ax.plot([70, W - 70], [DY - 42, DY - 42], color=LIGHT, lw=1.5)
    for k in range(1, min(5, len(dd["time"]))):
        day = datetime.fromisoformat(dd["time"][k])
        cx = 70 + cw * (k - 0.5)
        ax.text(cx, DY, DAYS[day.weekday()], fontsize=20, ha="center", fontweight="bold", color=FG)
        symbol(ax, cx, DY + 66, wmo(dd["weather_code"][k])[1], 46, FG, GREY)
        ax.text(cx - 8, DY + 116, f"{round(dd['temperature_2m_max'][k])}°", fontsize=24, ha="right",
                fontweight="bold", color=FG)
        ax.text(cx + 8, DY + 116, f"{round(dd['temperature_2m_min'][k])}°", fontsize=24, ha="left", color=GREY)
    footer(ax, t, "Daten: Open-Meteo.com")
    return to_png(fig, t)
