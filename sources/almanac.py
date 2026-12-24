"""Локальный расчёт Солнца и Луны. Сеть не нужна.

Две роли: второй способ проверить чужие числа (восход, расстояние до Луны)
и астрономический расчёт дат: когда вернётся солнце, когда Луна была ближе.
"""
import datetime as dt
import math

import ephem
from astral import Observer
from astral.sun import sun as astral_sun

AU_KM = 149597870.7
UTC = dt.timezone.utc
RISE_ALT = math.radians(-0.8333)  # верхний край диска с обычной рефракцией


def _e(when):
    return ephem.Date(when.astimezone(UTC).replace(tzinfo=None))


def _d(e):
    return ephem.Date(e).datetime().replace(tzinfo=UTC)


def moon_km(when):
    return ephem.Moon(_e(when)).earth_distance * AU_KM


def sun_km(when):
    return ephem.Sun(_e(when)).earth_distance * AU_KM


def altitude(body, lat, lon, when):
    """Высота над горизонтом в градусах, без рефракции."""
    o = ephem.Observer()
    o.lat, o.lon, o.pressure, o.date = str(lat), str(lon), 0, _e(when)
    b = {"sun": ephem.Sun, "moon": ephem.Moon}[body]()
    b.compute(o)
    return math.degrees(b.alt)


def moon_phase(when):
    """Освещённая доля диска, от 0 до 1."""
    m = ephem.Moon(_e(when))
    return m.phase / 100.0


def sunrise_sunset(lat, lon, day, tz):
    """Восход, закат и начало гражданских сумерек по astral."""
    s = astral_sun(Observer(lat, lon), date=day, tzinfo=tz)
    return s["sunrise"], s["sunset"], s["dawn"]


def _sun_up(lat, lon, when):
    return altitude("sun", lat, lon, when) >= math.degrees(RISE_ALT)


def _daily_extreme(lat, lon, day0, highest):
    """Самая высокая (или низкая) точка Солнца за сутки, считая от day0."""
    pick = max if highest else min
    alts = [(altitude("sun", lat, lon, day0 + dt.timedelta(minutes=10 * i)), i) for i in range(144)]
    a, i = pick(alts)
    # уточнение золотым сечением: у границы полярной ночи решают доли секунды дуги
    sign = -1 if highest else 1
    lo, hi = day0 + dt.timedelta(minutes=10 * i - 10), day0 + dt.timedelta(minutes=10 * i + 10)
    g = (math.sqrt(5) - 1) / 2
    for _ in range(24):
        c, e = hi - (hi - lo) * g, lo + (hi - lo) * g
        if sign * altitude("sun", lat, lon, c) < sign * altitude("sun", lat, lon, e):
            hi = e
        else:
            lo = c
    t = lo + (hi - lo) / 2
    return altitude("sun", lat, lon, t), t


def polar(lat, lon, now, limit=230):
    """Полярная ночь или день: когда началось и когда закончится. Иначе None.

    Сутки отсчитываются по местному Солнцу: искомая точка (полдень для ночи,
    полночь для дня) всегда стоит в середине окна, а не на его краю.
    """
    edge_alt = math.degrees(RISE_ALT)
    noon = (12 - lon / 15) % 24

    def window(highest):
        t = now.replace(hour=0, minute=0, second=0, microsecond=0)
        t += dt.timedelta(hours=(noon - 12) % 24 if highest else noon)
        while t > now:
            t -= dt.timedelta(days=1)
        return t

    hi, _ = _daily_extreme(lat, lon, window(True), True)
    lo, _ = _daily_extreme(lat, lon, window(False), False)
    if hi < edge_alt:
        state, highest = "night", True
    elif lo > edge_alt:
        state, highest = "day", False
    else:
        return None
    base = window(highest)

    def edge(sign):
        for n in range(1, limit):
            a, t = _daily_extreme(lat, lon, base + sign * dt.timedelta(days=n), highest)
            if (a >= edge_alt) if highest else (a <= edge_alt):
                # пересечение горизонта — между этой точкой и нашей стороной
                near, far = t, t - sign * dt.timedelta(hours=12)
                want = _sun_up(lat, lon, near)
                for _ in range(24):
                    mid = near + (far - near) / 2
                    if _sun_up(lat, lon, mid) == want:
                        near = mid
                    else:
                        far = mid
                return near
        return None

    return {"state": state, "since": edge(-1), "until": edge(+1)}


def pole(north, now):
    """Восход или закат на полюсе: раз в полгода."""
    lat = 89.999 if north else -89.999
    up = _sun_up(lat, 0, now)

    def edge(sign):
        t = now
        while True:
            n = t + sign * dt.timedelta(hours=6)
            if _sun_up(lat, 0, n) != up:
                a, b = (t, n)
                for _ in range(20):
                    mid = a + (b - a) / 2
                    if _sun_up(lat, 0, mid) == up:
                        a = mid
                    else:
                        b = mid
                return b
            t = n

    return {"state": "day" if up else "night", "since": edge(-1), "until": edge(+1)}


def _perigee_near(t):
    """Точный минимум расстояния до Луны рядом с моментом t (эпоха ephem)."""
    a, b = t - 0.6, t + 0.6
    f = lambda x: ephem.Moon(ephem.Date(x)).earth_distance * AU_KM  # noqa: E731
    g = (math.sqrt(5) - 1) / 2
    for _ in range(40):
        c, d = b - g * (b - a), a + g * (b - a)
        if f(c) < f(d):
            b = d
        else:
            a = c
    x = (a + b) / 2
    return f(x), x


def perigees(start, days):
    """Все перигеи от start на days суток вперёд (или назад, если days < 0)."""
    f = lambda x: ephem.Moon(ephem.Date(x)).earth_distance  # noqa: E731
    step = 0.5 if days > 0 else -0.5
    x0 = float(_e(start))
    prev2, prev1 = f(x0), f(x0 + step)
    out, i = [], 2
    while abs(i * step) < abs(days):
        cur = f(x0 + i * step)
        if prev1 < prev2 and prev1 <= cur:
            km, x = _perigee_near(x0 + (i - 1) * step)
            out.append((km, _d(x)))
        prev2, prev1 = prev1, cur
        i += 1
    return out


def rare_perigee(now, within_days=2.5):
    """Последний перигей и то, когда Луна была и будет ещё ближе."""
    recent = perigees(now - dt.timedelta(days=30), 31)
    recent = [p for p in recent if p[1] <= now]
    if not recent:
        return None
    km, at = recent[-1]
    if now - at > dt.timedelta(days=within_days):
        return None
    before = next((p for p in perigees(at - dt.timedelta(days=3), -366 * 12) if p[0] < km), None)
    after = next((p for p in perigees(at + dt.timedelta(days=3), 366 * 25) if p[0] < km), None)
    return {"km": km, "at": at, "closer_before": before, "closer_after": after}


def perihelion(now):
    """Ближайшая к Солнцу точка орбиты: ближайший январь."""
    year = now.year + (1 if now.month > 1 or now.day > 10 else 0)
    t0 = dt.datetime(year, 1, 1, tzinfo=UTC)
    best = min((sun_km(t0 + dt.timedelta(hours=h)), t0 + dt.timedelta(hours=h)) for h in range(0, 24 * 7))
    return {"km": best[0], "at": best[1]}
