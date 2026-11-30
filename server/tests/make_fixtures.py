"""Erzeugt Testdaten im Format von Open-Meteo und der HA-REST-API (P3C Bridge)."""
import json, sys
from datetime import datetime, timedelta
out = sys.argv[1]
base = datetime(2026, 11, 30, 11, 0)
m_times = [(base + timedelta(minutes=15 * i)).isoformat(timespec="minutes") for i in range(1, 9)]
weather = {
    "current": {"temperature_2m": 3.6, "apparent_temperature": 0.8, "relative_humidity_2m": 89,
                "weather_code": 3, "wind_speed_10m": 17.5, "wind_gusts_10m": 34.0, "wind_direction_10m": 230},
    "minutely_15": {"time": m_times, "precipitation": [0.0, 0.0, 0.15, 0.6, 0.35, 0.1, 0.0, 0.0]},
    "hourly": {"time": [(base + timedelta(hours=i)).isoformat(timespec="minutes") for i in range(24)],
               "temperature_2m": [3.6, 4.2, 4.8, 5.1, 4.9, 4.2, 3.5, 3.0, 2.6, 2.2, 1.9, 1.5] + [1.2] * 12,
               "precipitation_probability": [10, 60, 75, 40, 30, 25, 20, 15, 10, 10, 5, 5] + [5] * 12},
    "daily": {"time": [(base + timedelta(days=i)).date().isoformat() for i in range(5)],
              "weather_code": [61, 63, 3, 0, 71], "temperature_2m_max": [5.2, 6.1, 4.8, 2.9, 1.2],
              "temperature_2m_min": [0.4, 2.0, 0.8, -3.1, -4.4],
              "sunrise": [], "sunset": []},
}
json.dump(weather, open(f"{out}/weather.json", "w"), indent=1)

def raw(k, v, changed="2026-11-30T10:31:00+01:00"):
    return {"entity_id": f"sensor.p3c_bridge_{k}", "state": v, "last_changed": changed}

printing = {"status": "Druckt", "auftrag": "Toploader-Kachel_2x3_v4", "fortschritt": "63", "restzeit": "102",
            "fertig_um": "2026-11-30T11:52:00+00:00", "schicht": "142", "schichten_gesamt": "226",
            "duse_aktiv": "219.6", "duse_aktiv_ziel": "220.0", "bett": "65.0", "bett_ziel": "65.0",
            "geschwindigkeit": "Standard", "aktiver_slot": "1", "hms_meldungen": "0", "druckfehler": "off",
            "ams_luftfeuchte": "36.0"}
slots = {1: ("PLA Basic", 76), 2: ("PLA Basic", 63), 3: ("PLA Basic", 37), 4: ("Generic PETG", 4),
         5: ("Generic PETG", 52), 6: ("Leer", None), 7: ("Leer", None)}
for i, (f, p) in slots.items():
    printing[f"slot_{i}_filament"] = f
    printing[f"slot_{i}_rest_prozent"] = str(p) if p is not None else "unknown"
printing["_raw"] = {"status": raw("status", "Druckt")}
json.dump(printing, open(f"{out}/printer_printing.json", "w"), indent=1)
fin = dict(printing, status="Fertig", fortschritt="100", restzeit="0", fertig_um="unknown", aktiver_slot="unknown")
fin["_raw"] = {"status": raw("status", "Fertig", "2026-11-30T10:52:00+01:00")}
json.dump(fin, open(f"{out}/printer_finished.json", "w"), indent=1)
idle = dict(fin, status="Bereit")
idle["_raw"] = {"status": raw("status", "Bereit", "2026-11-30T09:00:00+01:00")}
json.dump(idle, open(f"{out}/printer_idle.json", "w"), indent=1)
print("ok")
