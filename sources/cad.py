"""JPL CNEOS: астероиды, которые прошли мимо Земли. Обычно их никто не видит."""
import datetime as dt

from .net import SourceError, build, get_json

BASE = "https://ssd-api.jpl.nasa.gov/cad.api"


def flybys(now):
    url = build(
        BASE,
        **{
            "date-min": (now - dt.timedelta(days=1)).strftime("%Y-%m-%d"),
            "date-max": (now + dt.timedelta(days=2)).strftime("%Y-%m-%d"),
            "dist-max": "0.05",
            "sort": "date",
        },
    )
    j = get_json(url)
    if "data" not in j and str(j.get("count", "0")) != "0":
        raise SourceError("в ответе нет таблицы")
    fields = j.get("fields", [])
    rows = [dict(zip(fields, r)) for r in j.get("data", [])]
    return {"url": url, "link": url, "rows": rows}
