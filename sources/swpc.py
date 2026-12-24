"""NOAA SWPC: магнитное поле Земли и солнечный ветер. Это наблюдения."""
from .net import SourceError, get_json

KP = "https://services.swpc.noaa.gov/products/noaa-planetary-k-index.json"
WIND = "https://services.swpc.noaa.gov/products/summary/solar-wind-speed.json"


def kp():
    j = get_json(KP)
    rows = []
    for r in j:
        # Формат менялся в 2026 году: раньше приходили списки, теперь словари.
        if isinstance(r, dict) and "Kp" in r:
            rows.append({"at": r["time_tag"], "kp": float(r["Kp"])})
        elif isinstance(r, list) and r and r[0][:2] == "20":
            rows.append({"at": r[0].replace(" ", "T")[:19], "kp": float(r[1])})
    if not rows:
        raise SourceError("индекс не разобран")
    return {"url": KP, "link": KP, "rows": rows[-24:]}


def solar_wind():
    j = get_json(WIND)
    r = j[0] if isinstance(j, list) else j
    speed = r.get("proton_speed", r.get("WindSpeed"))
    at = r.get("time_tag", r.get("TimeStamp"))
    if speed is None or at is None:
        raise SourceError("скорость не разобрана")
    return {"url": WIND, "link": WIND, "km_s": float(speed), "at": str(at)}
