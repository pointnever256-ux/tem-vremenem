"""Подставные ответы источников для проверки без сети. Числа здесь условные и в эфир не идут."""
import datetime as dt
import json

UTC = dt.timezone.utc


def horizons(url, now):
    vals = {"-31": (173.51, 10.0, 1443.05), "-32": (143.9, 9.0, 1196.8), "-23": (139.1, 8.0, 1156.9),
            "-98": (64.2, 9.0, 533.9), "DES": (35.6, -20.0, 296.1), "301": (0.0023868, 0.0149, 0.01985),
            "10": (0.98353, 0.0, 8.18), "599": (4.55, -15.0, 37.8), "699": (9.4, 25.0, 78.2),
            "799": (18.7, 20.0, 155.5), "899": (30.05, 28.0, 249.9), "999": (36.5, 5.0, 303.6)}
    key = next(k for k in sorted(vals, key=len, reverse=True) if f"%27{k}" in url or f"'{k}" in url)
    d, v, lt = vals[key]
    lines = []
    for h in range(0, 25, 4):
        t = now.replace(second=0, microsecond=0) - dt.timedelta(hours=24 - h)
        dd = d if key != "301" else d - (24 - h) * 1.0e-7
        lines.append(f" {t:%Y-%b-%d %H:%M}     {dd:.13f}  {v:.7f}  {lt:.8f}")
    return {"result": "x\n$$SOE\n" + "\n".join(lines) + "\n$$EOE\n"}


def here(now):
    tz = dt.timezone(dt.timedelta(hours=3))
    n = now.astimezone(tz)
    first = (n - dt.timedelta(days=31)).replace(hour=0, minute=0, second=0, microsecond=0)
    hours = [first + dt.timedelta(hours=i) for i in range(33 * 24)]
    days = [(first + dt.timedelta(days=i)).date() for i in range(33)]

    def k(h):
        return (n - h).total_seconds() / 3600

    return {
        "utc_offset_seconds": 10800,
        "current": {"time": f"{n:%Y-%m-%dT%H}:00", "temperature_2m": -0.7, "wind_speed_10m": 2.06,
                    "cloud_cover": 100, "snowfall": 0.02, "precipitation": 0.0, "weather_code": 71},
        "hourly": {
            "time": [f"{h:%Y-%m-%dT%H:%M}" for h in hours],
            "temperature_2m": [0.8 if k(h) > 5 else -0.6 for h in hours],
            "snowfall": [0.1 if 0 <= k(h) < 5 else 0 for h in hours],
            "snow_depth": [0.11] * len(hours),
            "cloud_cover": [100 if k(h) < 61 else 40 for h in hours],
            "visibility": [2400] * len(hours),
        },
        "daily": {
            "time": [d.isoformat() for d in days],
            "sunrise": [f"{d}T08:59" for d in days], "sunset": [f"{d}T16:00" for d in days],
            "daylight_duration": [25237.13 - 22.85 * (31 - i) for i in range(33)],
            "sunshine_duration": [0 if i > 20 else 3600.0 for i in range(33)],
        },
    }


def perigee():
    t0, lines = dt.datetime(2026, 12, 24, 8, 4, tzinfo=UTC), []
    for i in range(31):
        t = t0 + dt.timedelta(minutes=2 * i)
        km = 356647.66 + ((t - dt.datetime(2026, 12, 24, 8, 38, tzinfo=UTC)).total_seconds() / 600) ** 2 * 0.5
        lines.append(f" {t:%Y-%b-%d %H:%M}     {km / 149597870.7:.14f}  0.0000363  0.01982800")
    return {"result": "$$SOE\n" + "\n".join(lines) + "\n$$EOE"}


def respond(url, now):
    n = now.astimezone(UTC)
    if "horizons.api" in url and "%272%20m%27" in url:
        return perigee()
    if "horizons.api" in url:
        return horizons(url, n)
    if "marine-api" in url:
        return {"utc_offset_seconds": 0, "current": {
            "time": f"{n:%Y-%m-%dT%H}:00", "wave_height": 2.68, "wave_period": 7.9,
            "sea_surface_temperature": 8.1, "ocean_current_velocity": 0.6}}
    if "past_days=31" in url:
        return here(n)
    if "past_days=92" in url:
        return {"daily": {"precipitation_sum": [0.0] * 93}}
    if "api.open-meteo.com" in url:
        south, polar = "latitude=-78" in url, any(x in url for x in ("69.65", "78.22", "77.72"))
        days = [(n + dt.timedelta(days=i)).date().isoformat() for i in range(2)]
        light = 86400.0 if south else 0.0 if polar else 20000.0
        return {"utc_offset_seconds": 0, "current": {
            "time": f"{n:%Y-%m-%dT%H}:00", "temperature_2m": -25.7 if south else -44.0, "wind_speed_10m": 5.4},
            "daily": {"time": days, "daylight_duration": [light] * 2, "sunrise": [], "sunset": []}}
    if "k-index" in url:
        t = n.replace(hour=n.hour // 3 * 3, minute=0, second=0, microsecond=0) - dt.timedelta(hours=27)
        return [{"time_tag": f"{t + dt.timedelta(hours=3 * i):%Y-%m-%dT%H:%M:%S}", "Kp": kp}
                for i, kp in enumerate((3.0, 4.0, 4.67, 5.33, 5.67, 3.67, 3.33, 2.67, 4.0))]
    if "solar-wind-speed" in url:
        return [{"proton_speed": 688, "time_tag": f"{n:%Y-%m-%dT%H:%M:%S}Z"}]
    if "4.5_day" in url:
        ms = int((n - dt.timedelta(hours=5)).timestamp() * 1000)
        base = {"felt": None, "tsunami": 0, "alert": None, "type": "earthquake", "url": "https://earthquake.usgs.gov/x"}
        return {"features": [
            {"id": "a", "properties": {"mag": 5.0, "place": "Southwest Indian Ridge", "time": ms, **base},
             "geometry": {"coordinates": [58.4, -31.2, 10]}},
            {"id": "b", "properties": {"mag": 5.1, "place": "130 km S of Kokopo, Papua New Guinea", "time": ms, **base},
             "geometry": {"coordinates": [152, -5, 40]}},
            {"id": "c", "properties": {"mag": 5.9, "place": "Banda Sea", "time": ms, **base},
             "geometry": {"coordinates": [129, -6, 300]}}]}
    if "cad.api" in url:
        t = n - dt.timedelta(hours=3)
        return {"count": 1, "fields": ["des", "orbit_id", "jd", "cd", "dist", "t_sigma_f", "h"],
                "data": [["2026 YC3", "1", "0", f"{t:%Y-%b-%d %H:%M}", "0.0129", "00:01", "26.9"]]}
    raise RuntimeError("неизвестный адрес " + url)


def install(now=None):
    from sources import net

    def get(url, **kw):
        return json.dumps(respond(url, now or dt.datetime.now(UTC))).encode()

    net.get = get
