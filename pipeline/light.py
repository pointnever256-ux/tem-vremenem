"""Свет выпуска: сколько солнечного света там и сколько здесь в минуту публикации.

Обе половины считаются в одной шкале, в люксах. На Земле — по высоте Солнца над
горизонтом (формула USNO Circular 171, ясное небо), в космосе — по обратному
квадрату расстояния до Солнца. Из этого собраны обложка и полоса выпусков:
верх — там, низ — здесь, граница между ними — горизонт. Картинок ИИ здесь нет.
"""
import datetime as dt
import json
import math
import os

import ephem

from sources import almanac

from . import base
from .base import HERE, PLACES, PUBLISHED, rows

SPACE_LUX = 133000.0  # освещённость Солнцем на расстоянии одной а. е.
FLOOR, CEIL = math.log10(6.5e-4), math.log10(133000.0)

FIT = [  # высота от, до; коэффициенты для x = h / 90
    (20, 90, (3.74, 3.97, -4.07, 1.47)),
    (5, 20, (3.05, 13.28, -45.98, 64.33)),
    (-0.8, 5, (2.88, 22.26, -207.64, 1034.30)),
    (-5, -0.8, (2.88, 21.81, -258.11, -858.36)),
    (-12, -5, (2.70, 12.17, -431.69, -1899.83)),
    (-18, -12, (13.84, 262.72, 1447.42, 2797.93)),
]


def lux_at(altitude):
    if altitude < -18:
        return 6.5e-4
    x = altitude / 90
    for lo, hi, (a, b, c, d) in FIT:
        if lo <= altitude <= hi:
            return 10 ** (a + b * x + c * x * x + d * x ** 3)
    return 10 ** 5.11


def level(lux):
    """Свет в долях шкалы: 0 — глубокая ночь, 1 — солнце без атмосферы на орбите Земли."""
    return max(0.0, min(1.0, (math.log10(max(lux, 1e-9)) - FLOOR) / (CEIL - FLOOR)))


def fact_of(row):
    p = base.path("data", "candidates", row["slot"].replace(":", "") + ".json")
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            for x in json.load(f)["facts"]:
                if x["id"] == row["there_id"]:
                    return x
    return {}


def there_lux(row):
    at = dt.datetime.fromisoformat(row["at"])
    place = row["there_place"] or ""
    if place in PLACES:
        return lux_at(almanac.altitude("sun", PLACES[place]["latitude"], PLACES[place]["longitude"], at))
    if place in ("north_pole", "south_pole"):
        return lux_at(almanac.altitude("sun", 89.99 if place == "north_pole" else -89.99, 0, at))
    basis = fact_of(row).get("basis", {})
    if place.startswith("quake:") and "lat" in basis:
        return lux_at(almanac.altitude("sun", basis["lat"], basis["lon"], at))
    planet = {"pluto": ephem.Pluto, "neptune": ephem.Neptune, "uranus": ephem.Uranus,
              "saturn": ephem.Saturn, "jupiter": ephem.Jupiter}.get(place)
    if planet:
        au = planet(ephem.Date(at.replace(tzinfo=None))).sun_distance
    elif "km" in basis and basis["km"] > 1e9:
        au = basis["km"] / almanac.AU_KM  # для дальних аппаратов разница с расстоянием до Солнца меньше процента
    else:
        au = 1.0
    return SPACE_LUX / au ** 2


def here_lux(row):
    at = dt.datetime.fromisoformat(row["at"])
    return lux_at(almanac.altitude("sun", HERE["latitude"], HERE["longitude"], at))


def strip():
    """Свет всех вышедших выпусков, кроме «не вышло»."""
    out = []
    for r in rows(PUBLISHED):
        if r["rubric"] == "не вышло":
            continue
        t, h = there_lux(r), here_lux(r)
        out.append({"n": r["n"], "slot": r["slot"], "there": round(level(t), 4), "here": round(level(h), 4),
                    "there_lux": float(f"{t:.4g}"), "here_lux": float(f"{h:.4g}")})
    return out
