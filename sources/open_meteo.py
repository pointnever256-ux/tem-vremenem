"""Open-Meteo: погода и свет в Москве и в дальних местах, волна в океане.

Это значения погодных моделей для точки, а не показания приборов на месте.
"""
from .net import SourceError, build, get_json

FORECAST = "https://api.open-meteo.com/v1/forecast"
MARINE = "https://marine-api.open-meteo.com/v1/marine"


def here(cfg):
    """Одно окно: текущая погода, почасовая история и свет за месяц."""
    url = build(
        FORECAST,
        latitude=cfg["latitude"],
        longitude=cfg["longitude"],
        current="temperature_2m,wind_speed_10m,cloud_cover,snowfall,precipitation,weather_code",
        hourly="temperature_2m,snowfall,snow_depth,cloud_cover,visibility",
        daily="sunrise,sunset,daylight_duration,sunshine_duration",
        timezone=cfg["timezone"],
        past_days=31,
        forecast_days=2,
        wind_speed_unit="ms",
    )
    j = get_json(url)
    if "current" not in j or "daily" not in j:
        raise SourceError("в ответе нет нужных полей")
    # Короткая ссылка для читателя: те же текущие значения без месячной истории.
    link = build(
        FORECAST,
        latitude=cfg["latitude"],
        longitude=cfg["longitude"],
        current="temperature_2m,wind_speed_10m,cloud_cover,snowfall",
        daily="sunrise,sunset,daylight_duration",
        timezone=cfg["timezone"],
        past_days=1,
        forecast_days=2,
        wind_speed_unit="ms",
    )
    return {"url": url, "link": link, "data": j}


def place(p):
    """Дальнее место: температура, ветер, свет."""
    url = build(
        FORECAST,
        latitude=p["latitude"],
        longitude=p["longitude"],
        current="temperature_2m,wind_speed_10m",
        daily="sunrise,sunset,daylight_duration",
        timezone="auto",
        forecast_days=2,
        wind_speed_unit="ms",
    )
    j = get_json(url)
    if "current" not in j:
        raise SourceError("в ответе нет текущих значений")
    return {"url": url, "link": url, "data": j}


def dry_days(p):
    """Осадки по дням за 92 дня: нужно, чтобы посчитать дни без дождя."""
    url = build(
        FORECAST,
        latitude=p["latitude"],
        longitude=p["longitude"],
        daily="precipitation_sum",
        timezone="auto",
        past_days=92,
        forecast_days=1,
    )
    j = get_json(url)
    if "daily" not in j:
        raise SourceError("в ответе нет осадков")
    return {"url": url, "link": url, "data": j}


def sea(p):
    """Океан: высота и период волны, температура воды, течение."""
    url = build(
        MARINE,
        latitude=p["latitude"],
        longitude=p["longitude"],
        current="wave_height,wave_period,sea_surface_temperature,ocean_current_velocity",
    )
    j = get_json(url)
    if (j.get("current") or {}).get("wave_height") is None:
        raise SourceError("в ответе нет высоты волны")
    return {"url": url, "link": url, "data": j}
