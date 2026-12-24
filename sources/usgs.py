"""USGS: землетрясения магнитудой от 4,5 за сутки."""
from .net import SourceError, get_json

FEED = "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/4.5_day.geojson"


def quakes():
    j = get_json(FEED)
    if "features" not in j:
        raise SourceError("в ответе нет событий")
    out = []
    for f in j["features"]:
        p, c = f["properties"], f["geometry"]["coordinates"]
        out.append(
            {
                "id": f["id"],
                "mag": p.get("mag"),
                "place": p.get("place") or "",
                "time_ms": p.get("time"),
                "felt": p.get("felt"),
                "tsunami": p.get("tsunami"),
                "alert": p.get("alert"),
                "type": p.get("type"),
                "url": p.get("url"),
                "lon": c[0],
                "lat": c[1],
                "depth_km": c[2],
            }
        )
    return {"url": FEED, "link": FEED, "events": out}
