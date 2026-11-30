"""3D-Drucker über die Home-Assistant-REST-API (Entitäten der P3C Bridge) und Druckerbildschirm."""
import json
import urllib.request
from datetime import datetime, timezone

from matplotlib.patches import FancyBboxPatch, Rectangle, Wedge

from common import W, canvas, to_png, theme, header, footer, long_date, message_screen

DONE = {"fertig", "abgeschlossen", "finish", "finished"}
IDLE = {"bereit", "leerlauf", "idle", "unbekannt", "unknown"}
FAILED = {"fehler", "abgebrochen", "failed", "error"}
PAUSED = {"pausiert", "pause", "paused"}


def fetch(cfg):
    req = urllib.request.Request(cfg.ha_url.rstrip("/") + "/api/states",
                                 headers={"Authorization": f"Bearer {cfg.ha_token}"})
    with urllib.request.urlopen(req, timeout=15) as r:
        states = json.load(r)
    p = cfg.printer_prefix
    out = {"_raw": {}}
    for s in states:
        eid = s["entity_id"]
        if eid.startswith(f"sensor.{p}") or eid.startswith(f"binary_sensor.{p}"):
            key = eid.split(".", 1)[1][len(p):]
            out["_raw"][key] = s
            out[key] = s["state"]
    return out


def num(d, key, default=None):
    try:
        return float(d.get(key))
    except (TypeError, ValueError):
        return default


def phase(d):
    """'printing' | 'paused' | 'finished' | 'failed' | 'idle' | 'offline'"""
    if not d or d.get("status") in (None, "unavailable"):
        return "offline"
    st = str(d.get("status", "")).strip().lower()
    if st in PAUSED:
        return "paused"
    if st in DONE:
        return "finished"
    if st in FAILED or d.get("druckfehler") == "on":
        return "failed"
    prog, rest = num(d, "fortschritt", 0), num(d, "restzeit", 0)
    if st in IDLE:
        return "idle"
    if 0 < prog < 100 or rest > 0 or st:
        return "printing"
    return "idle"


def finished_since(d):
    raw = d.get("_raw", {}).get("status")
    if not raw:
        return None
    return datetime.fromisoformat(raw["last_changed"])


def _filament(d):
    slot = d.get("aktiver_slot")
    if slot and slot not in ("unknown", "unavailable"):
        name = d.get(f"slot_{slot}_filament")
        if name:
            return name
    return d.get("kopf_1_filament", "")


def short(text, n):
    return text if len(text) <= n else text[: n - 1].rstrip("-_ ") + "…"


def _slot_row(ax, t, d, y):
    """Kompakte Reihe der AMS-Slots: Nummer, Material, Restmenge; aktiver Slot schwarz hinterlegt."""
    FG, BG = t["FG"], t["BG"]
    slots = []
    for i in range(1, 9):
        name = d.get(f"slot_{i}_filament")
        if name is None or name == "Leer":
            continue
        mat = d.get(f"slot_{i}_material") or name.split()[-1]
        slots.append((i, mat, num(d, f"slot_{i}_rest_prozent")))
    if not slots:
        return
    active = str(d.get("aktiver_slot", ""))
    ax.text(70, y - 14, "FILAMENT", fontsize=15, fontweight="bold", color=t["GREY"])
    n = len(slots)
    gap = 12
    cw = (W - 140 - gap * (n - 1)) / n
    for k, (i, mat, pct) in enumerate(slots):
        x = 70 + k * (cw + gap)
        on = active == str(i)
        ax.add_patch(FancyBboxPatch((x, y), cw, 96, boxstyle="round,pad=0,rounding_size=12",
                                    fc=FG if on else BG, ec=FG, lw=2.4))
        c = BG if on else FG
        ax.text(x + cw / 2, y + 38, f"{i} · {mat}", fontsize=16, fontweight="bold", ha="center", color=c)
        ax.text(x + cw / 2, y + 76, "–" if pct is None else f"{pct:.0f} %" + (" !" if pct < 10 else ""),
                fontsize=20, ha="center", color=c, fontweight="bold" if pct is not None and pct < 10 else "normal")


def render(d, now, cfg, dark=False):
    t = theme(dark)
    FG, GREY = t["FG"], t["GREY"]
    ph = phase(d)
    title = "3D-Drucker"
    if ph == "offline":
        return message_screen(t, title, cfg.printer_name, "Drucker offline",
                              "Keine Daten von Home Assistant", 2)
    fig, ax = canvas(t)
    sub = {"printing": "druckt", "paused": "pausiert", "finished": "fertig", "failed": "Fehler",
           "idle": "bereit"}[ph]
    header(ax, t, title, f"{cfg.printer_name} · {sub}", 2)
    job = d.get("auftrag") or "–"

    if ph in ("printing", "paused"):
        ax.text(70, 255, short(job, 36), fontsize=24, fontweight="bold", color=FG)
        speed = d.get("geschwindigkeit") or ""
        ax.text(70, 292, " · ".join(x for x in (_filament(d), speed) if x), fontsize=18, color=GREY)
        pct = int(num(d, "fortschritt", 0))
        RX, RY, RR = W / 2, 610, 250
        ax.add_patch(Wedge((RX, RY), RR + 17, 0, 360, width=34, fc=t["FILL"], ec="none"))
        ax.add_patch(Wedge((RX, RY), RR + 17, -90, -90 + pct * 3.6, width=34, fc=FG, ec="none"))
        ax.text(RX, RY + 28, f"{pct} %", fontsize=96, fontweight="bold", ha="center", color=FG)
        lay, tot = num(d, "schicht"), num(d, "schichten_gesamt")
        if lay is not None and tot:
            ax.text(RX, RY + 85, f"Schicht {int(lay)} / {int(tot)}", fontsize=20, ha="center", color=GREY)
        if ph == "paused":
            ax.text(RX, RY - 95, "PAUSIERT", fontsize=20, fontweight="bold", ha="center", color=FG)

        rest = int(num(d, "restzeit", 0))
        rest_txt = f"{rest // 60} h {rest % 60:02d} min" if rest >= 60 else f"{rest} min"
        end_txt = "–"
        if d.get("fertig_um") not in (None, "unknown", "unavailable"):
            end_txt = datetime.fromisoformat(d["fertig_um"]).astimezone(now.tzinfo).strftime("%H:%M Uhr")

        def temp(a, b):
            v, z = num(d, a), num(d, b)
            return f"{v:.0f} / {z:.0f} °C" if v is not None and z is not None else "–"

        cells = [("Restzeit", rest_txt), ("Fertig um", end_txt),
                 ("Düse", temp("duse_aktiv", "duse_aktiv_ziel")), ("Druckbett", temp("bett", "bett_ziel"))]
        GX, GY, CW, CH = 70, 950, (W - 140) / 2, 140
        for i, (k, v) in enumerate(cells):
            x, y = GX + (i % 2) * CW, GY + (i // 2) * CH
            ax.add_patch(FancyBboxPatch((x + 8, y), CW - 16, CH - 20, boxstyle="round,pad=0,rounding_size=14",
                                        fc=t["BG"], ec=FG, lw=2.4))
            ax.text(x + 32, y + 42, k, fontsize=17, color=GREY)
            ax.text(x + 32, y + 92, v, fontsize=28, fontweight="bold", color=FG)
        _slot_row(ax, t, d, 1262)
        hms = int(num(d, "hms_meldungen", 0) or 0)
        if hms:
            ax.text(70, 1400, f"⚠ {hms} Meldung(en) am Drucker", fontsize=18, color=FG, fontweight="bold")

    elif ph in ("finished", "failed"):
        ok = ph == "finished"
        ax.text(W / 2, 560, "✓" if ok else "✕", fontsize=170, ha="center", color=FG, fontfamily="DejaVu Sans")
        ax.text(W / 2, 700, "Druck fertig" if ok else "Druck abgebrochen", fontsize=52, fontweight="bold",
                ha="center", color=FG)
        ax.text(W / 2, 765, short(job, 44), fontsize=20, ha="center", color=GREY)
        since = finished_since(d)
        if since:
            ax.text(W / 2, 815, f"seit {since.astimezone(now.tzinfo):%H:%M} Uhr", fontsize=18, ha="center",
                    color=GREY)
        ax.text(W / 2, 1000, "Tippen zum Ausblenden", fontsize=16, ha="center", color=t["MUTED"])
        _ams(ax, t, d, 1120)

    else:  # idle
        ax.text(70, 270, "Bereit", fontsize=44, fontweight="bold", color=FG)
        ax.text(70, 318, f"Letzter Auftrag: {short(job, 40)}", fontsize=18, color=GREY)
        _ams(ax, t, d, 400, big=True)
    footer(ax, t, f"Stand {now:%H:%M}")
    return to_png(fig, t)


def _ams(ax, t, d, y0, big=False):
    """Filament-Übersicht der Slots (Material + Restmenge)."""
    FG, GREY = t["FG"], t["GREY"]
    slots = []
    for i in range(1, 9):
        mat = d.get(f"slot_{i}_filament")
        if mat is None:
            continue
        slots.append((i, mat, num(d, f"slot_{i}_rest_prozent")))
    if not slots:
        return
    ax.text(70, y0, "FILAMENT", fontsize=14, fontweight="bold", color=GREY)
    hum = num(d, "ams_luftfeuchte")
    if hum is not None:
        ax.text(W - 70, y0, f"AMS {hum:.0f} % Luftfeuchte", fontsize=13, color=GREY, ha="right")
    rowh = 105 if big else 42
    for k, (i, mat, pct) in enumerate(slots):
        y = y0 + 40 + k * rowh
        if big:
            ax.text(70, y + 40, f"{i}", fontsize=26, fontweight="bold", color=FG)
            ax.text(130, y + 28, mat, fontsize=20, fontweight="bold", color=FG if mat != "Leer" else GREY)
            if pct is not None:
                ax.add_patch(Rectangle((130, y + 48), 640, 14, fc=t["FILL"], ec="none"))
                ax.add_patch(Rectangle((130, y + 48), 640 * pct / 100, 14, fc=FG, ec="none"))
                warn = "  ⚠ fast leer" if pct < 10 else ""
                ax.text(800, y + 62, f"{pct:.0f} %{warn}", fontsize=17, color=FG,
                        fontweight="bold" if warn else "normal")
        else:
            label = f"{i}  {mat}" + (f"  ·  {pct:.0f} %" if pct is not None else "")
            ax.text(70 + (k % 2) * 470, y0 + 45 + (k // 2) * 40, label, fontsize=15, color=FG)
