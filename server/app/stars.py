"""Sternenhimmel: stereografische Rundumkarte (Zenit in der Mitte, Norden oben, Osten links)."""
import json
import math
import os
from pathlib import Path

import numpy as np
from matplotlib.patches import Circle
from astropy.time import Time
from astropy.coordinates import EarthLocation, AltAz, get_body, get_sun, solar_system_ephemeris
import astropy.units as u
from astropy.utils import iers
import warnings

iers.conf.auto_download = False      # keine Downloads zur Laufzeit; Genauigkeit reicht für eine Sternkarte
iers.conf.auto_max_age = None        # sonst Fehler, sobald die eingebaute IERS-Tabelle älter als 30 Tage ist
if hasattr(iers.conf, "iers_degraded_accuracy"):
    iers.conf.iers_degraded_accuracy = "ignore"   # auch für Zeitpunkte nach Tabellenende rechnen
warnings.filterwarnings("ignore", module="astropy")
warnings.filterwarnings("ignore", module="erfa")
warnings.filterwarnings("ignore", message=".*NonRotationTransformation.*")

from common import W, canvas, to_png, theme, header, long_date, footer

DATA = Path(__file__).parent / "data"
STARS = np.array(json.load(open(DATA / "stars.json")))          # [hip, ra(-180..180), dec, mag]
HIP = {int(r[0]): (r[1] % 360, r[2]) for r in STARS}
LINES = json.load(open(DATA / "constellations.lines.json"))["features"]

# Bekannte Figuren für Einsteiger: Name, Linienzüge (HIP-Nummern), gestrichelt?, Beschriftung oben?
FIGURES = [
    ("Großer Wagen", [[67301, 65378, 62956, 59774, 58001, 53910, 54061, 59774]], False, False),
    ("Kassiopeia", [[746, 3179, 4427, 6686, 8886]], False, False),
    ("Orion", [[27989, 25336], [27989, 26727, 27366], [25336, 25930, 24436], [25930, 26311, 26727]], False, False),
    ("Pegasus-Quadrat", [[113963, 113881, 677, 1067, 113963]], False, False),
    ("Löwe", [[49669, 49583, 50583, 50335, 48455, 47908], [49669, 54879, 57632, 54872, 50583]], False, False),
    ("Schwan", [[102098, 100453, 98110, 95947], [102488, 100453, 97165]], False, False),
    ("Kleiner Wagen", [[11767, 85822, 82080, 77055, 79822, 75097, 72607, 77055]], False, False),
    ("Sommerdreieck", [[91262, 102098, 97649, 91262]], True, True),
    ("Wintersechseck", [[32349, 37279, 37826, 24608, 21421, 24436, 32349]], True, True),
]
SIGNPOSTS = [("Polarstern", 11767), ("Plejaden", 17702), ("Sirius", 32349), ("Wega", 91262),
             ("Arktur", 69673), ("Kapella", 24608)]
PLANETS = {"venus": "Venus", "mars": "Mars", "jupiter": "Jupiter", "saturn": "Saturn"}

CX, CY, R = W / 2, 742, 478
MAGLIM = 4.6
# "featured": nur die bekannten Figuren (ruhiger, besser lesbar); "all": zusätzlich alle Sternbilder dezent
STAR_LINES = os.getenv("STAR_LINES", "featured")


def sun_altitude(now_utc, lat, lon):
    t = Time(now_utc)
    loc = EarthLocation(lat=lat * u.deg, lon=lon * u.deg)
    return get_sun(t).transform_to(AltAz(obstime=t, location=loc)).alt.deg


def render(now_local, now_utc, cfg, dark=False):
    t_ = theme(dark)
    FG, BG = t_["FG"], t_["BG"]
    t = Time(now_utc)
    lat, lon = cfg.lat, cfg.lon
    loc = EarthLocation(lat=lat * u.deg, lon=lon * u.deg, height=200 * u.m)
    lst = t.sidereal_time("apparent", longitude=lon * u.deg).deg
    phi = math.radians(lat)

    def altaz(ra, dec):
        ra, dec = np.radians(np.asarray(ra, float)), np.radians(np.asarray(dec, float))
        ha = np.radians(lst) - ra
        alt = np.arcsin(np.clip(np.sin(dec) * np.sin(phi) + np.cos(dec) * np.cos(phi) * np.cos(ha), -1, 1))
        az = np.arctan2(-np.cos(dec) * np.sin(ha), np.sin(dec) * np.cos(phi) - np.cos(dec) * np.sin(phi) * np.cos(ha))
        return np.degrees(alt), np.degrees(az) % 360

    def px(alt, az):
        r = np.tan(np.radians(90 - np.asarray(alt)) / 2)
        a = np.radians(az)
        return CX - r * np.sin(a) * R, CY - r * np.cos(a) * R

    placed = []   # bereits belegte Textflächen (x0, y0, x1, y1)

    def box(x, y, text, size, ha="left"):
        spx = size * 100 / 72          # Punkt -> Pixel bei 100 dpi
        w = len(text) * spx * 0.58
        h = spx * 1.25
        x0 = x - w / 2 if ha == "center" else x
        return (x0, y - h, x0 + w, y + 4)

    def free(b):
        return all(b[2] < p[0] or b[0] > p[2] or b[3] < p[1] or b[1] > p[3] for p in placed)

    def label(x, y, text, size, candidates, **kw):
        """Setzt einen Text an die erste freie Position aus candidates (dx, dy, ha)."""
        for dx, dy, ha in candidates:
            b = box(x + dx, y + dy, text, size, ha)
            if free(b):
                break
        placed.append(b)
        ax.text(x + dx, y + dy, text, fontsize=size, ha=ha, color=FG, zorder=9,
                bbox=dict(fc=BG, ec="none", pad=1.5, alpha=0.9), **kw)

    fig, ax = canvas(t_)
    header(ax, t_, f"Himmel über {cfg.place}", f"{long_date(now_local)} · {now_local:%H:%M} Uhr", 0)
    clip = Circle((CX, CY), R, transform=ax.transData)
    ax.add_patch(Circle((CX, CY), R, fill=False, ec=FG, lw=3, zorder=8))

    # Planeten und Mond vorab berechnen, damit Beschriftungen ihnen ausweichen
    frame = AltAz(obstime=t, location=loc)
    bodies = []
    with solar_system_ephemeris.set("builtin"):
        for key, name in PLANETS.items():
            aa = get_body(key, t, loc).transform_to(frame)
            if aa.alt.deg > 0:
                bodies.append((name, *px(aa.alt.deg, aa.az.deg)))
        moon = get_body("moon", t, loc)
        sun = get_sun(t)
        illum = (1 - math.cos(moon.separation(sun).rad)) / 2
        waxing = ((moon.ra.deg - sun.ra.deg) % 360) < 180
        malt = moon.transform_to(frame)
    for _, bx, by in bodies:
        placed.append((bx - 30, by - 30, bx + 30, by + 30))
    if malt.alt.deg > 0:
        mx, my = px(malt.alt.deg, malt.az.deg)
        placed.append((mx - 24, my - 24, mx + 24, my + 24))

    # alle Sternbilder dezent
    for f in (LINES if STAR_LINES == "all" else []):
        for seg in f["geometry"]["coordinates"]:
            seg = np.array(seg)
            a, z = altaz(seg[:, 0] % 360, seg[:, 1])
            if (a < 0).all():
                continue
            x, y = px(np.maximum(a, -3), z)
            ln, = ax.plot(x, y, color=t_["LINE"], lw=1.5)
            ln.set_clip_path(clip)

    # bekannte Figuren kräftig
    for name, paths, dashed, label_top in FIGURES:
        alts, xs, ys = [], [], []
        for p in paths:
            c = np.array([HIP[i] for i in p])
            a, z = altaz(c[:, 0], c[:, 1])
            x, y = px(np.maximum(a, -3), z)
            ln, = ax.plot(x, y, color=FG, lw=3 if dashed else 4.5, zorder=2,
                          ls=(0, (6, 4)) if dashed else "-", solid_joinstyle="round")
            ln.set_clip_path(clip)
            alts.append(a); xs.append(x); ys.append(y)
        a = np.concatenate(alts); x = np.concatenate(xs); y = np.concatenate(ys)
        vis = a > 4
        if vis.sum() >= 2:
            cx, top, bot = x[vis].mean(), y[vis].min(), y[vis].max()
            label(cx, 0, name, 18, [(0, top - 16, "center"), (0, bot + 36, "center")][::(1 if label_top else -1)],
                  fontweight="bold")

    # Sterne
    m = STARS[:, 3] < MAGLIM
    a, z = altaz(STARS[m, 1] % 360, STARS[m, 2])
    mg = STARS[m, 3]
    v = a > 0
    x, y = px(a[v], z[v])
    s = (MAGLIM + 1.0 - mg[v]) ** 2.2 * 3.0 + 8
    ax.scatter(x, y, s=s + 30, c=BG, lw=0, zorder=3)
    ax.scatter(x, y, s=s, c=FG, lw=0, zorder=4)

    for name, hip in SIGNPOSTS:
        aa, zz = altaz(*HIP[hip])
        if aa > 4:
            x, y = px(aa, zz)
            label(x, y, name, 16, [(14, 28, "left"), (14, -12, "left"), (-16 - len(name) * 12.5, 28, "left")])

    # Planeten und Mond zeichnen
    visible = [b[0] for b in bodies]
    for name, x, y in bodies:
        ax.scatter([x], [y], s=160, c=FG, ec=BG, lw=2, zorder=6)
        ax.scatter([x], [y], s=420, facecolors="none", ec=FG, lw=1.6, zorder=6)
        label(x, y, name, 18, [(32, 8, "left"), (-34 - len(name) * 15, 8, "left"), (0, -34, "center"),
                               (0, 50, "center")], fontweight="bold")
    if malt.alt.deg > 0:
        x, y = px(malt.alt.deg, malt.az.deg)
        ax.add_patch(Circle((x, y), 20, fc=FG, ec=BG, lw=2, zorder=6))
        label(x, y, "Mond", 16, [(28, 7, "left"), (-95, 7, "left"), (0, -28, "center")], fontweight="bold")

    for lbl, az in (("N", 0), ("O", 90), ("S", 180), ("W", 270)):
        ax.text(CX - (R + 30) * math.sin(math.radians(az)), CY - (R + 30) * math.cos(math.radians(az)),
                lbl, color=FG, fontsize=24, fontweight="bold", ha="center", va="center")

    # Infozeilen
    phase = "zunehmend" if waxing else "abnehmend"
    if illum > 0.97:
        phase = "Vollmond"
    elif illum < 0.03:
        phase = "Neumond"
    moon_txt = f"Mond {illum * 100:.0f} % · {phase}" + ("" if malt.alt.deg > 0 else " · noch nicht zu sehen"
                                                      if (malt.az.deg < 180) else " · untergegangen")
    ax.text(70, 1300, moon_txt, color=t_["GREY"], fontsize=19)
    ax.text(70, 1340, "Planeten: " + (", ".join(visible) if visible else "gerade keine über dem Horizont"),
            color=t_["GREY"], fontsize=19)
    footer(ax, t_, "Karte über den Kopf halten · Norden oben, Osten links")
    return to_png(fig, t_)
