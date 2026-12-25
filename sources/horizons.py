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


def table(text):
    """Строки таблицы между $$SOE и $$EOE: время, расстояние, скорость, ход света."""
    if "$$SOE" not in text:
        raise SourceError("в ответе нет таблицы")
    rows = []
    for line in text.split("$$SOE")[1].split("$$EOE")[0].splitlines():
        m = ROW.match(line)
        if m:
            at = dt.datetime.strptime(m[1], "%Y-%b-%d %H:%M").replace(tzinfo=dt.timezone.utc)
            rows.append({"at": at.isoformat(), "km": float(m[2]) * AU_KM, "km_s": float(m[3]),
                         "light_s": float(m[4]) * 60})
    if len(rows) < 2:
        raise SourceError("таблица не разобрана")
    return rows


def for_reader(url):
    """Читателю та же таблица, но текстом и в километрах."""
    return url.replace("format=json", "format=text") + "&RANGE_UNITS=%27KM%27"


def moon_perigee(at):
    """Луна поминутно вокруг перигея: само число берём отсюда, а не из своего расчёта."""
    a = at.replace(second=0, microsecond=0) - dt.timedelta(minutes=30)
    url = build(
        BASE, format="json", COMMAND="'301'", OBJ_DATA="'NO'", MAKE_EPHEM="'YES'", EPHEM_TYPE="'OBSERVER'",
        CENTER="'500@399'", START_TIME=f"'{a:%Y-%m-%d %H:%M}'",
        STOP_TIME=f"'{a + dt.timedelta(minutes=60):%Y-%m-%d %H:%M}'", STEP_SIZE="'2 m'", QUANTITIES="'20,21'",
    )
    rows = table(get_json(url, timeout=60).get("result", ""))
    return {"url": url, "link": for_reader(url), "rows": rows, "min": min(rows, key=lambda r: r["km"])}


def sun_edge_link(lat, lon, at):
    """Страница, где видно, в какой день солнце пересекает горизонт в этом месте."""
    a, b = at - dt.timedelta(days=2), at + dt.timedelta(days=2)
    common = dict(
        format="text", COMMAND="'10'", OBJ_DATA="'NO'", MAKE_EPHEM="'YES'", EPHEM_TYPE="'OBSERVER'",
        CENTER="'coord@399'", COORD_TYPE="'GEODETIC'", SITE_COORD=f"'{lon},{lat},0'",
        START_TIME=f"'{a:%Y-%m-%d}'", STOP_TIME=f"'{b:%Y-%m-%d}'", QUANTITIES="'4'",
    )
    if abs(lat) >= 90:
        return build(BASE, **common, STEP_SIZE="'3 h'", APPARENT="'REFRACTED'")
    return build(BASE, **common, STEP_SIZE="'1 m GEO'", R_T_S_ONLY="'YES'")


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
    rows = table(get_json(url, timeout=60).get("result", ""))
    return {"url": url, "link": for_reader(url), "rows": rows}
