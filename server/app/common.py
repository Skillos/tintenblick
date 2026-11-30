"""Gemeinsame Zeichenhelfer: Leinwand, Kopfzeile, Speichern als 8-Bit-Graustufen-PNG."""
import io
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Rectangle, FancyBboxPatch
from PIL import Image

plt.rcParams["font.family"] = ["Inter", "DejaVu Sans"]

W, H = 1072, 1448  # Kindle Paperwhite 3 (7. Gen.), Hochformat
SCREENS = ["stars", "weather", "printer"]

WEEKDAYS = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]
MONTHS = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August",
          "September", "Oktober", "November", "Dezember"]


def theme(dark=False):
    if dark:
        return dict(BG="black", FG="white", GREY="#c8c8c8", MUTED="#888888", LINE="#8a8a8a",
                    LIGHT="#555555", FILL="#3a3a3a")
    # E-Ink hat nur 16 Graustufen und wenig Kontrast: lieber dunkler und kräftiger
    return dict(BG="white", FG="black", GREY="#2e2e2e", MUTED="#505050", LINE="#606060",
                LIGHT="#7a7a7a", FILL="#a8a8a8")


def canvas(t):
    fig = plt.figure(figsize=(W / 100, H / 100), dpi=100, facecolor=t["BG"])
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, W)
    ax.set_ylim(H, 0)
    ax.axis("off")
    return fig, ax


def to_png(fig, t):
    buf = io.BytesIO()
    fig.savefig(buf, facecolor=t["BG"], format="png")
    plt.close(fig)
    buf.seek(0)
    out = io.BytesIO()
    Image.open(buf).convert("L").save(out, format="PNG", optimize=True)
    return out.getvalue()


def long_date(now):
    return f"{WEEKDAYS[now.weekday()]}, {now.day}. {MONTHS[now.month - 1]}"


def page_dots(ax, t, active, x=None, y=95):
    x = W - 130 if x is None else x
    for i in range(len(SCREENS)):
        ax.add_patch(Circle((x + i * 30, y), 7, fc=t["FG"] if i == active else t["BG"], ec=t["FG"], lw=1.5))


# Vom Kindle gemeldeter Akkustand (wird von main.py bei /api/state gesetzt)
STATUS = {"battery": None, "charging": False}


def battery(ax, t, x_right=W - 70, y=150):
    """Kleines Akkusymbol mit Prozentzahl, rechtsbündig."""
    b = STATUS.get("battery")
    if b is None:
        return
    FG = t["FG"]
    w, h = 44, 22
    x0 = x_right - w - 4
    ax.add_patch(FancyBboxPatch((x0, y - h), w, h, boxstyle="round,pad=0,rounding_size=4", fc=t["BG"], ec=FG, lw=2))
    ax.add_patch(Rectangle((x0 + w, y - h * 0.7), 4, h * 0.4, fc=FG, ec="none"))
    ax.add_patch(Rectangle((x0 + 4, y - h + 4), (w - 8) * max(0, min(b, 100)) / 100, h - 8, fc=FG, ec="none"))
    txt = f"{b} %" + (" ⚡" if STATUS.get("charging") else "")
    ax.text(x0 - 10, y - 2, txt, fontsize=17, ha="right", color=FG, fontfamily=["Inter", "DejaVu Sans"])


def header(ax, t, title, sub, active):
    ax.text(70, 105, title, fontsize=34, fontweight="bold", color=t["FG"])
    ax.text(70, 150, sub, fontsize=18, color=t["GREY"])
    page_dots(ax, t, active)
    battery(ax, t)
    ax.plot([70, W - 70], [185, 185], color=t["FG"], lw=2.2)


def footer(ax, t, text):
    ax.text(W - 70, 1418, text, fontsize=13, ha="right", color=t["MUTED"])


def message_screen(t, title, sub, big, detail, active):
    """Einfacher Bildschirm für Zustände wie 'offline' oder 'keine Daten'."""
    fig, ax = canvas(t)
    header(ax, t, title, sub, active)
    ax.text(W / 2, 700, big, fontsize=46, fontweight="bold", ha="center", color=t["FG"])
    ax.text(W / 2, 770, detail, fontsize=18, ha="center", color=t["GREY"])
    return to_png(fig, t)
