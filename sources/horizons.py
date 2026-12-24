"""JPL Horizons: где сейчас то, что улетело далеко.

Расстояние приходит в астрономических единицах, время хода света в минутах.
Просьба сервиса — не слать запросы параллельно, поэтому идём по одному.
"""
import datetime as dt
import re

from .net import SourceError, build, get_json

BASE = "https://ssd.jpl.nasa.gov/api/horizons.api"
AU_KM = 149597870.7

BODIES = {
    "voyager1": "-31",
    "voyager2": "-32",
    "pioneer10": "-23",
    "newhorizons": "-98",
    "halley": "DES=1P;CAP;NOFRAG",
    "moon": "301",
    "sun": "10",
    "jupiter": "599",
    "saturn": "699",
    "uranus": "799",
    "neptune": "899",
    "pluto": "999",
}

ROW = re.compile(
    r"^\s*(\d{4}-[A-Z][a-z]{2}-\d{2} \d{2}:\d{2})\s+(\d+\.\d+)\s+(-?\d+\.\d+)\s+(\d+\.\d+)\s*$"
)


def body(name, now):
    """Строки за сутки до текущей минуты: первая — вчера, последняя — сейчас."""
    stop = now.replace(second=0, microsecond=0)
    start = stop - dt.timedelta(days=1)
    url = build(
        BASE,
        format="json",
        COMMAND=f"'{BODIES[name]}'",
        OBJ_DATA="'NO'",
        MAKE_EPHEM="'YES'",
        EPHEM_TYPE="'OBSERVER'",
        CENTER="'500@399'",
        START_TIME=f"'{start:%Y-%m-%d %H:%M}'",
        STOP_TIME=f"'{stop:%Y-%m-%d %H:%M}'",
        STEP_SIZE="'4 h'",
        QUANTITIES="'20,21'",
    )
    text = get_json(url, timeout=60).get("result", "")
    if "$$SOE" not in text:
        raise SourceError("в ответе нет таблицы")
    rows = []
    for line in text.split("$$SOE")[1].split("$$EOE")[0].splitlines():
        m = ROW.match(line)
        if m:
            at = dt.datetime.strptime(m[1], "%Y-%b-%d %H:%M").replace(tzinfo=dt.timezone.utc)
            rows.append(
                {
                    "at": at.isoformat(),
                    "km": float(m[2]) * AU_KM,
                    "km_s": float(m[3]),
                    "light_s": float(m[4]) * 60,
                }
            )
    if len(rows) < 2:
        raise SourceError("таблица не разобрана")
    # Читателю та же таблица, но текстом и в километрах.
    link = url.replace("format=json", "format=text") + "&RANGE_UNITS=%27KM%27"
    return {"url": url, "link": link, "rows": rows}
