"""Этап 1. Сбор. Исполнитель: скрипт.

Каждый источник опрашивается отдельно. Не ответил — выпадает из выпуска,
сбой уходит в журнал. Ничего не подменяется и не додумывается.
"""
from sources import almanac, cad, horizons, open_meteo, swpc, usgs

from .base import HERE, PLACES


def plan(now):
    jobs = [("open_meteo_here", lambda: open_meteo.here(HERE))]
    for key, p in PLACES.items():
        if p.get("sea"):
            jobs.append((f"open_meteo_sea_{key}", lambda p=p: open_meteo.sea(p)))
        else:
            jobs.append((f"open_meteo_{key}", lambda p=p: open_meteo.place(p)))
    jobs.append(("open_meteo_dry_atacama", lambda: open_meteo.dry_days(PLACES["atacama"])))
    for body in horizons.BODIES:
        jobs.append((f"horizons_{body}", lambda b=body: horizons.body(b, now)))
    near = almanac.rare_perigee(now)
    if near:
        jobs.append(("horizons_perigee", lambda: horizons.moon_perigee(near["at"])))
    jobs.append(("swpc_kp", swpc.kp))
    jobs.append(("swpc_solar_wind", swpc.solar_wind))
    jobs.append(("usgs_quakes", usgs.quakes))
    jobs.append(("cneos_flybys", lambda: cad.flybys(now)))
    return jobs


def collect(now):
    raw, status = {}, {}
    for name, job in plan(now):
        try:
            raw[name] = job()
            status[name] = "ok"
        except Exception as e:  # noqa: BLE001
            status[name] = f"{type(e).__name__}: {e}"[:160]
    return raw, status
