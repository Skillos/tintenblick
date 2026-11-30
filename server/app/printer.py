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
        ax.text(70, 255, job[:38], fontsize=24, fontweight="bold", color=FG)
        speed = d.get("geschwindigkeit") or ""
        ax.text(70, 292, " · ".join(x for x in (_filament(d), speed) if x), fontsize=18, color=GREY)
        pct = int(num(d, "fortschritt", 0))
        RX, RY, RR = W / 2, 610, 250
        ax.add_patch(Wedge((RX, RY), RR + 17, 0, 360, width=34, fc=t["FILL"], ec="none"))
        ax.add_patch(Wedge((RX, RY), RR + 17, -90, -90 + pct * 3.6, width=34, fc=FG, ec="none"))
        ax.text(RX, RY + 25, f"{pct} %", fontsize=84, fontweight="bold", ha="center", color=FG)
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
        ax.add_patch(Rectangle((70, 1280), W - 140, 20, fc=t["FILL"], ec="none"))
        ax.add_patch(Rectangle((70, 1280), (W - 140) * pct / 100, 20, fc=FG, ec="none"))
        hms = int(num(d, "hms_meldungen", 0) or 0)
        ax.text(70, 1360, "Keine Fehler gemeldet" if hms == 0 else f"⚠ {hms} Meldung(en) am Drucker",
                fontsize=16, color=FG, fontweight="normal" if hms == 0 else "bold")

    elif ph in ("finished", "failed"):
        ok = ph == "finished"
        ax.text(W / 2, 560, "✓" if ok else "✕", fontsize=170, ha="center", color=FG, fontfamily="DejaVu Sans")
        ax.text(W / 2, 700, "Druck fertig" if ok else "Druck abgebrochen", fontsize=52, fontweight="bold",
                ha="center", color=FG)
        ax.text(W / 2, 765, job[:46], fontsize=20, ha="center", color=GREY)
        since = finished_since(d)
        if since:
            ax.text(W / 2, 815, f"seit {since.astimezone(now.tzinfo):%H:%M} Uhr", fontsize=18, ha="center",
                    color=GREY)
        ax.text(W / 2, 1000, "Tippen zum Ausblenden", fontsize=16, ha="center", color=t["MUTED"])
        _ams(ax, t, d, 1120)

    else:  # idle
        ax.text(70, 270, "Bereit", fontsize=44, fontweight="bold", color=FG)
        ax.text(70, 318, f"Letzter Auftrag: {job[:40]}", fontsize=16, color=GREY)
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
