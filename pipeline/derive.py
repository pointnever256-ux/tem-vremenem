"""Этап 2. Производные факты. Исполнитель: скрипт.

Из сырых ответов собираются факты-кандидаты. У факта есть место, время, число
и повод. Нет повода, вышел за диапазон, устарел, не сошёлся со вторым расчётом —
факт не создаётся, а причина пишется в журнал.

Число живёт только в values: ИИ видит подстановку {имя} и значение рядом,
а в текст вписывает подстановку.
"""
import datetime as dt
import math
import re

from sources import almanac, horizons

from . import ru
from .base import HERE, PLACES, SEISMIC, TZ, UTC, msk

LAT, LON = HERE["latitude"], HERE["longitude"]

# Имена, которые можно писать в любом выпуске.
COMMON_NAMES = ["Земл", "Солнц", "Лун", "Москв"]


class Drop(Exception):
    """Факт не создан, причина в тексте."""


def need(ok, why):
    if not ok:
        raise Drop(why)


def in_range(x, lo, hi, what):
    need(x is not None, f"{what}: нет значения")
    need(lo <= x <= hi, f"{what}: {x} вне диапазона {lo}…{hi}")
    return x


def fresh(at, now, minutes, what):
    age = (now - at).total_seconds() / 60
    need(-10 <= age <= minutes, f"{what}: данным {int(age)} мин, допустимо {minutes}")


def om_time(j, s):
    """Местное время Open-Meteo в UTC."""
    return dt.datetime.fromisoformat(s).replace(
        tzinfo=dt.timezone(dt.timedelta(seconds=j["utc_offset_seconds"]))
    ).astimezone(UTC)


class Desk:
    """Стол, на который ложатся факты."""

    def __init__(self, raw, now):
        self.raw, self.now, self.msk = raw, now, msk(now)
        self.facts, self.dropped = [], {}

    def add(self, id, side, rubric, place, metric, occasions, line, values, source, link, at,
            kind, names=(), basis=None):
        self.facts.append(
            {
                "id": id,
                "side": side,
                "rubric": rubric,
                "place": place,
                "metric": metric,
                "occasions": list(occasions),
                "line": line,
                "values": values,
                "source": source,
                "link": link,
                "at": at.astimezone(UTC).isoformat(timespec="seconds"),
                "kind": kind,
                "names": list(names),
                "basis": basis or {},
            }
        )

    def run(self, fn, *args):
        try:
            fn(self, *args)
        except Drop as e:
            self.dropped[fn.__name__ + "".join(f":{a}" for a in args if isinstance(a, str))] = str(e)
        except KeyError as e:
            self.dropped[fn.__name__ + "".join(f":{a}" for a in args if isinstance(a, str))] = f"нет данных {e}"
        except Exception as e:  # noqa: BLE001
            self.dropped[fn.__name__] = f"{type(e).__name__}: {e}"[:160]


# --- там: далеко -----------------------------------------------------------

CRAFT = {
    "voyager1": ("«Вояджера-1»", "«Вояджеру-1»", ["Вояджер"]),
    "voyager2": ("«Вояджера-2»", "«Вояджеру-2»", ["Вояджер"]),
    "newhorizons": ("«Новых горизонтов»", "«Новым горизонтам»", ["Новы", "Горизонт"]),
}


def craft_distance(d, key):
    h = d.raw[f"horizons_{key}"]
    r = h["rows"][-1]
    in_range(r["km"], 5e9, 4e10, key)
    gen, dat, names = CRAFT[key]
    arrive = d.msk + dt.timedelta(seconds=r["light_s"])
    d.add(
        f"{key}_distance", "there", "далеко", key, "расстояние", ["расстояние", "ожидание"],
        f"до {{{key}}} {{{key}_km}}. сигнал идёт туда {{{key}_light}}.",
        {key: gen, f"{key}_km": ru.km(r["km"]), f"{key}_light": ru.duration(r["light_s"], "acc")},
        "JPL Horizons", h["link"], d.now, "расчёт", names, {"km": r["km"], "light_s": r["light_s"]},
    )
    d.add(
        f"{key}_arrival", "there", "далеко", key, "ход сигнала", ["ожидание", "медленность"],
        f"сигнал к {{{key}_to}}, если отправить его сейчас, придёт {{{key}_arrival}}.",
        {f"{key}_to": dat, f"{key}_arrival": ru.day_clock(arrive, d.msk)},
        "JPL Horizons", h["link"], d.now, "расчёт", names, {"light_s": r["light_s"]},
    )


def pioneer(d):
    h = d.raw["horizons_pioneer10"]
    r = h["rows"][-1]
    in_range(r["km"], 1e10, 4e10, "pioneer10")
    d.add(
        "pioneer10_silence", "there", "далеко", "pioneer10", "молчание",
        ["отсутствие", "расстояние"],
        "до {pioneer10} {pioneer10_km}. последний сигнал от него пришёл {pioneer10_last}.",
        {"pioneer10": "«Пионера-10»", "pioneer10_km": ru.km(r["km"]),
         "pioneer10_last": f"23{ru.NB}января 2003{ru.NB}года"},
        "JPL Horizons, NASA", h["link"], d.now, "расчёт", ["Пионер"],
        {"km": r["km"], "last_signal": "https://science.nasa.gov/mission/pioneer-10/"},
    )


def halley(d):
    h = d.raw["horizons_halley"]
    r = h["rows"][-1]
    in_range(r["km"], 3e9, 6e9, "halley")
    d.add(
        "halley_return", "there", "далеко", "halley", "возвращение",
        ["возвращение", "ожидание", "расстояние"],
        "комета галлея в {halley_km} от земли. она летит обратно и будет у солнца {halley_back}.",
        {"halley_km": ru.km(r["km"]).replace("млрд", "млрд"), "halley_back": f"28{ru.NB}июля 2061{ru.NB}года"},
        "JPL Horizons", h["link"], d.now, "расчёт", ["Галле"], {"km": r["km"]},
    )


PLANETS = {
    "pluto": ("плутона", "Плутон"),
    "neptune": ("нептуна", "Нептун"),
    "uranus": ("урана", "Уран"),
    "saturn": ("сатурна", "Сатурн"),
    "jupiter": ("юпитера", "Юпитер"),
}


def planet_light(d, key):
    h = d.raw[f"horizons_{key}"]
    r = h["rows"][-1]
    in_range(r["light_s"], 1500, 25000, key)
    gen, name = PLANETS[key]
    arrive = d.msk + dt.timedelta(seconds=r["light_s"])
    d.add(
        f"{key}_light", "there", "далеко", key, "ход света", ["ожидание", "расстояние"],
        f"свет от {gen} идёт сюда {{{key}_light}}. тот, что вышел сейчас, придёт {{{key}_arrival}}.",
        {f"{key}_light": ru.duration(r["light_s"], "acc"), f"{key}_arrival": ru.day_clock(arrive, d.msk)},
        "JPL Horizons", h["link"], d.now, "расчёт", [name[:-1] if name.endswith("н") else name, name],
        {"light_s": r["light_s"]},
    )


# --- там: небо -------------------------------------------------------------

def moon_checked(d):
    h = d.raw["horizons_moon"]
    r = h["rows"]
    mine = almanac.moon_km(d.now)
    gap = abs(r[-1]["km"] - mine) / mine
    need(gap <= 0.005, f"Луна: Horizons и ephem расходятся на {gap:.2%}")
    return h, r, mine


def moon_step(d):
    h, r, mine = moon_checked(d)
    now_km, was_km = r[-1]["km"], r[0]["km"]
    delta = now_km - was_km
    need(abs(delta) >= 50, "Луна почти не сдвинулась за сутки")
    word = "дальше" if delta > 0 else "ближе"
    d.add(
        "moon_step", "there", "небо", "moon", "шаг луны",
        ["расстояние", "медленность" if abs(delta) < 3000 else "возвращение"],
        f"луна в {{moon_km}} от земли. за сутки она стала {word} на {{moon_step}}.",
        {"moon_km": ru.km(now_km), "moon_step": ru.km(abs(delta))},
        "JPL Horizons", h["link"], d.now, "расчёт", [],
        {"km": now_km, "km_yesterday": was_km, "ephem_km": mine},
    )


def moon_closest(d):
    moon_checked(d)
    p = almanac.rare_perigee(d.now)
    need(p, "перигей был давно")
    after, before = p["closer_after"], p["closer_before"]
    need(after and (after[1] - p["at"]).days > 300, "обычный перигей, не редкость")
    h = d.raw["horizons_perigee"]
    km = h["min"]["km"]
    need(abs(km - p["km"]) <= 50, f"перигей: Horizons {km:.0f} и ephem {p['km']:.0f} расходятся")
    # Соперник, который ближе всего лишь на погрешность, сделал бы слово «ближе» неправдой.
    need(after[0] < km - 15 and (not before or before[0] < km - 15), "другой перигей слишком похож")
    at = p["at"].astimezone(TZ)
    when = {0: "сегодня", 1: "вчера", 2: "позавчера"}.get((d.msk.date() - at.date()).days)
    need(when, "перигей был давно")
    line = f"{when} луна была в {{moon_min}} от земли. ближе она подойдёт {{moon_closer}}."
    values = {"moon_min": ru.km(km), "moon_closer": ru.day_month(after[1].astimezone(TZ), d.msk)}
    if before:
        line += " так близко она не была с {moon_before}."
        b = before[1].astimezone(TZ)
        values["moon_before"] = f"{ru.MONTHS[b.month - 1]} {b.year}{ru.NB}года"
    d.add(
        "moon_closest", "there", "небо", "moon", "предел луны", ["предел", "ожидание", "возвращение"],
        line, values, "JPL Horizons, расчёт ephem", h["link"], p["at"], "расчёт", [],
        {"km": km, "ephem_km": p["km"], "at": p["at"].isoformat(), "closer_after_km": after[0],
         "closer_before_km": before and before[0]},
    )


def sun_near(d):
    h = d.raw["horizons_sun"]
    r = h["rows"][-1]
    in_range(r["km"], 1.46e8, 1.53e8, "Солнце")
    p = almanac.perihelion(d.now)
    days = (p["at"] - d.now).days
    need(0 <= days <= 25, "до перигелия далеко")
    d.add(
        "sun_near", "there", "небо", "sun", "расстояние до солнца", ["предел", "возвращение"],
        "до солнца {sun_km}. ближе всего за год земля подойдёт к нему {perihelion}.",
        {"sun_km": ru.km(r["km"]), "perihelion": ru.day_month(p["at"].astimezone(TZ))},
        "JPL Horizons", h["link"], d.now, "расчёт", [], {"km": r["km"]},
    )


def solar_wind(d):
    s = d.raw["swpc_solar_wind"]
    in_range(s["km_s"], 200, 3000, "солнечный ветер")
    at = dt.datetime.fromisoformat(s["at"].replace("Z", "").replace(" ", "T")[:19]).replace(tzinfo=UTC)
    fresh(at, d.now, 120, "солнечный ветер")
    d.add(
        "solar_wind", "there", "небо", "space", "солнечный ветер",
        ["событие без свидетелей", "предел"] if s["km_s"] >= 500 else ["событие без свидетелей"],
        "мимо земли идёт солнечный ветер, {solar_wind}.",
        {"solar_wind": f"{ru.num(s['km_s'])}{ru.NB}км/с"},
        "NOAA SWPC", s["link"], at, "наблюдение", [], {"km_s": s["km_s"]},
    )


def magnetic(d):
    """Буря по шкале NOAA начинается с Kp 5− (4,67). Часы — вся буря подряд, индекс — её вершина."""
    k = d.raw["swpc_kp"]
    step = dt.timedelta(hours=3)
    line = sorted((dt.datetime.fromisoformat(r["at"][:19]).replace(tzinfo=UTC), r["kp"]) for r in k["rows"])
    need(line, "нет индекса")
    runs = []
    for at, kp in line:
        in_range(kp, 0, 9, "Kp")
        if kp < 4.66:
            continue
        if runs and at - runs[-1][-1][0] == step:
            runs[-1].append((at, kp))
        else:
            runs.append([(at, kp)])
    runs = [r for r in runs if r[-1][0] >= d.now - dt.timedelta(hours=30) and max(x for _, x in r) >= 5]
    need(runs, f"магнитное поле спокойно, последний Kp {line[-1][1]}")
    run = runs[-1]
    top, going = max(x for _, x in run), run[-1][0] == line[-1][0]
    a, b = run[0][0].astimezone(TZ), (run[-1][0] + step).astimezone(TZ)
    word = lambda t: {0: "сегодня", 1: "вчера", 2: "позавчера"}.get((d.msk.date() - t.date()).days)  # noqa: E731
    need(word(a) and word(b), "буря слишком давно")
    index = f"индекс {'доходил до ' if len(run) > 1 else ''}{{storm_kp}} из {{storm_max}}."
    vals = {"storm_from": ru.clock(a), "storm_kp": ru.trim(top, 1), "storm_max": "9"}
    if going:  # последний известный отрезок ещё буря: когда кончится, неизвестно
        text = f"{word(a)} в {{storm_from}} над землёй началась магнитная буря. "
    else:
        vals["storm_to"] = ru.clock(b)
        same = (b - dt.timedelta(minutes=1)).date() == a.date()
        text = (f"{word(a)} с {{storm_from}} до {{storm_to}} над землёй шла магнитная буря. " if same else
                f"над землёй прошла магнитная буря. началась {word(a)} в {{storm_from}}, "
                f"закончилась {word(b)} в {{storm_to}}. ")
    d.add(
        "magnetic_storm", "there", "небо", "space", "магнитная буря", ["событие без свидетелей", "предел"],
        text + index, vals, "NOAA SWPC", k["link"], run[-1][0], "наблюдение", [],
        {"kp": top, "from": run[0][0].isoformat(), "to": (run[-1][0] + step).isoformat(), "going": going},
    )


def flybys(d):
    c = d.raw["cneos_flybys"]
    n = 0
    for idx, r in enumerate(c["rows"], 1):
        # cd — динамическое время, оно впереди UTC на 69 секунд
        at = dt.datetime.strptime(r["cd"], "%Y-%b-%d %H:%M").replace(tzinfo=UTC) - dt.timedelta(seconds=69)
        hours = (d.now - at).total_seconds() / 3600
        if not (0.25 <= hours <= 20 or -12 <= hours <= -0.25):
            continue
        sigma = r.get("t_sigma_f", "")
        if not (sigma.startswith("<") or sigma in ("00:01", "00:02", "00:03", "00:04", "00:05")):
            continue
        km = float(r["dist"]) * almanac.AU_KM
        if not 1e4 <= km <= 7.5e6:
            continue
        n += 1
        k = f"rock{idx}"
        d.add(
            f"flyby_{idx}", "there", "небо", f"asteroid:{r['des']}", "пролёт",
            ["событие без свидетелей", "расстояние"],
            f"астероид {{{k}}} прошёл мимо земли {{{k}_at}}. до него было {{{k}_km}}." if hours > 0 else
            f"астероид {{{k}}} пройдёт мимо земли {{{k}_at}}. до него будет {{{k}_km}}.",
            {k: r["des"].replace(" ", ru.NB), f"{k}_at": ru.day_clock(at.astimezone(TZ), d.msk),
             f"{k}_km": ru.km(km)},
            "JPL CNEOS", c["link"], at, "расчёт", [], {"km": km, "h": r.get("h"), "sigma": sigma},
        )
        if n >= 4:
            break
    need(n, "за последние часы никто не пролетал")


# --- там: вода -------------------------------------------------------------

def sea(d, key):
    p, s = PLACES[key], d.raw[f"open_meteo_sea_{key}"]
    c = s["data"]["current"]
    at = om_time(s["data"], c["time"])
    fresh(at, d.now, 120, p["title"])
    h = in_range(c["wave_height"], 0.1, 20, "волна")
    t = in_range(c["wave_period"], 1, 30, "период")
    extra, vals, path = "", {}, None
    if p.get("land_km"):
        # Волна на глубокой воде уносит энергию со скоростью g·T/4π (групповая скорость).
        path = p["land_km"] * 1000 / (9.80665 * t / (4 * math.pi)) / 3600
        extra = f" до ближайшей суши {{{key}_land}}, волне идти туда {{{key}_path}}."
        vals = {f"{key}_land": f"{ru.num(p['land_km'])}{ru.NB}км",
                f"{key}_path": ru.count(round(path / 24), "d", "acc") if path >= 48 else ru.count(round(path), "h", "acc")}
    d.add(
        f"{key}_wave", "there", "вода", key, "высота волны",
        ["событие без свидетелей", "отсутствие"] + (["расстояние", "ожидание", "медленность"] if vals else [])
        + (["предел"] if h >= 5 else []),
        f"{p['title']}. волна {{{key}_wave}}.{extra}",
        {f"{key}_wave": f"{ru.trim(h, 1)}{ru.NB}м", **vals},
        "Open-Meteo Marine", s["link"], at, "модель", p["names"],
        {"m": h, "period_s": t, "path_h": path, "land": p.get("land_source")},
    )
    if key in ("nemo", "bouvet"):
        d.add(
            f"{key}_period", "there", "вода", key, "период волны", ["медленность", "ожидание"],
            f"{p['title']}. между двумя волнами {{{key}_period}}.",
            {f"{key}_period": ru.count(round(t), "s")},
            "Open-Meteo Marine", s["link"], at, "модель", p["names"], {"s": t},
        )
    v = c.get("ocean_current_velocity")
    if key in ("drake", "tristan") and v is not None and 0.1 <= v <= 12:
        d.add(
            f"{key}_current", "there", "вода", key, "течение", ["медленность"],
            f"{p['title']}. вода идёт со скоростью {{{key}_current}}.",
            {f"{key}_current": f"{ru.trim(v, 1)}{ru.NB}км/ч"},
            "Open-Meteo Marine", s["link"], at, "модель", p["names"], {"km_h": v},
        )


# --- там: свет -------------------------------------------------------------

def polar(d, key):
    p, s = PLACES[key], d.raw[f"open_meteo_{key}"]
    j = s["data"]
    today = d.now.astimezone(dt.timezone(dt.timedelta(seconds=j["utc_offset_seconds"]))).date().isoformat()
    i = j["daily"]["time"].index(today)
    light = j["daily"]["daylight_duration"][i]
    a = almanac.polar(p["latitude"], p["longitude"], d.now)
    state = {0: "night", 86400: "day"}.get(round(light))
    need(state, f"{p['title']}: обычный день, {light} с")
    need(a and a["state"] == state, f"{p['title']}: Open-Meteo и ephem не согласны")
    offset = dt.timezone(dt.timedelta(seconds=j["utc_offset_seconds"]))
    since, until = a["since"].astimezone(offset), a["until"].astimezone(offset)
    days = (dt.date.fromisoformat(today) - since.date()).days
    left = (until.date() - dt.date.fromisoformat(today)).days
    need(days >= 1 and left >= 1, "граница сегодня")
    word = "взойдёт" if state == "night" else "сядет"
    head = "солнца нет" if state == "night" else "солнце не заходит"
    link = horizons.sun_edge_link(p["latitude"], p["longitude"], a["until"])
    d.add(
        f"{key}_sun", "there", "свет", key, "полярная ночь" if state == "night" else "полярный день",
        ["отсутствие", "ожидание", "возвращение"] if state == "night" else ["предел", "медленность", "ожидание"],
        f"{p['title']}. {head} {{{key}_days}}. {word} {{{key}_until}}.",
        {f"{key}_days": ru.count(days, "d", "acc"), f"{key}_until": ru.day_month(until)},
        "JPL Horizons, Open-Meteo, расчёт ephem", link, d.now, "расчёт", p["names"],
        {"since": a["since"].isoformat(), "until": a["until"].isoformat(), "daylight_s": light},
    )
    if state == "night":
        d.add(
            f"{key}_today", "there", "свет", key, "полярная ночь", ["отсутствие", "ожидание"],
            f"{p['title']}. солнце сегодня не поднимется над горизонтом. следующий восход {{{key}_until}}.",
            {f"{key}_until": ru.day_month(until)},
            "JPL Horizons, Open-Meteo, расчёт ephem", link, d.now, "расчёт", p["names"],
            {"until": a["until"].isoformat(), "daylight_s": light},
        )


def pole(d, north):
    a = almanac.pole(north, d.now)
    key = "north_pole" if north else "south_pole"
    title = "северный полюс" if north else "южный полюс"
    left = (a["until"].astimezone(TZ).date() - d.msk.date()).days
    need(left >= 2, "граница рядом")
    names = ["Север" if north else "Южн", "Полюс"]
    link = horizons.sun_edge_link(90 if north else -90, 0, a["until"])
    basis = {"since": a["since"].isoformat(), "until": a["until"].isoformat()}
    if a["state"] == "night":
        d.add(
            key, "there", "свет", key, "ожидание солнца", ["ожидание", "отсутствие", "возвращение"],
            f"{title}. до рассвета {{{key}_left}}. солнце село {{{key}_since}}.",
            {f"{key}_left": ru.count(left, "d"), f"{key}_since": ru.day_month(a["since"].astimezone(TZ))},
            "JPL Horizons, расчёт ephem", link, d.now, "расчёт", names, basis,
        )
    else:
        d.add(
            key, "there", "свет", key, "ожидание заката", ["медленность", "ожидание", "предел"],
            f"{title}. солнце взошло {{{key}_since}} и сядет {{{key}_until}}.",
            {f"{key}_since": ru.day_month(a["since"].astimezone(TZ)),
             f"{key}_until": ru.day_month(a["until"].astimezone(TZ))},
            "JPL Horizons, расчёт ephem", link, d.now, "расчёт", names, basis,
        )


# --- там: земля ------------------------------------------------------------

def cold(d, key):
    p, s = PLACES[key], d.raw[f"open_meteo_{key}"]
    c = s["data"]["current"]
    at = om_time(s["data"], c["time"])
    fresh(at, d.now, 120, p["title"])
    t = in_range(c["temperature_2m"], -92, 50, "температура")
    season = ""
    if key == "vostok":
        need(t <= -15, "для Востока слишком тепло")
        season = " лето." if d.msk.month in (12, 1, 2) else ""
        occ = ["предел"]
    else:
        need(t <= -25, f"{p['title']}: {t} °C, обычная зима")
        occ = ["предел"]
    d.add(
        f"{key}_cold", "there", "земля", key, "температура там", occ,
        f"{p['title']}.{season} {{{key}_temp}}.",
        {f"{key}_temp": ru.temp(t)},
        "Open-Meteo", s["link"], at, "модель", p["names"], {"c": t},
    )


def dry(d):
    p, s = PLACES["atacama"], d.raw["open_meteo_dry_atacama"]
    day = s["data"]["daily"]
    sums = [x for x in day["precipitation_sum"] if x is not None][:-1]
    need(len(sums) >= 60, "мало дней в ряду")
    n = 0
    for x in reversed(sums):
        if x >= 0.1:
            break
        n += 1
    need(n >= 20, f"дождь был {n} дней назад")
    whole = n == len(sums)
    d.add(
        "atacama_dry", "there", "земля", "atacama", "без дождя", ["отсутствие", "ожидание", "предел"],
        f"{p['title']}. дождя нет {{atacama_dry}}.",
        {"atacama_dry": ("больше " + ru.num(n) + ru.NB + "дней") if whole else ru.count(n, "d", "acc")},
        "Open-Meteo", s["link"], d.now, "модель", p["names"], {"days": n, "window": len(sums)},
    )


def stems(phrase):
    """Собственные имена из названия места без окончаний: «Индийском» → «Индийск». Падеж выбирает ИИ."""
    words = [w.strip(",.") for w in phrase.replace("-", " ").split() if w[:1].isupper()]
    ends = r"(?:ого|его|ому|ему|ыми|ими|ом|ем|ым|им|ых|их|ой|ей|ая|яя|ый|ий|ое|ее|[аеиоуыэюя])$"
    return [re.sub(ends, "", w) if len(w) >= 5 else w for w in words]


def quakes(d):
    q = d.raw["usgs_quakes"]
    n = 0
    for idx, e in enumerate(sorted(q["events"], key=lambda e: -(e["time_ms"] or 0)), 1):
        at = dt.datetime.fromtimestamp(e["time_ms"] / 1000, UTC)
        phrase = SEISMIC.get(e["place"])
        # Стоп-лист: жертвы и ущерб исключены. Магнитуда ниже 5,5, никто не почувствовал,
        # нет цунами и тревоги, рядом нет людей.
        if (not phrase or e["type"] != "earthquake" or e["felt"] or e["tsunami"] or e["alert"]
                or not 4.4 <= (e["mag"] or 0) < 5.5):
            continue
        n += 1
        k = f"quake{idx}"
        d.add(
            f"quake_{idx}", "there", "земля", f"quake:{e['place']}", "землетрясение",
            ["событие без свидетелей"] + (["предел"] if e["depth_km"] >= 300 else []),
            f"землетрясение магнитудой {{{k}_mag}} {phrase}, {{{k}_at}}. глубина {{{k}_depth}}. "
            "сообщений от очевидцев нет.",
            {f"{k}_mag": ru.num(e["mag"], 1), f"{k}_at": ru.day_clock(at.astimezone(TZ), d.msk),
             f"{k}_depth": ru.km(e["depth_km"])},
            "USGS", e["url"], at, "наблюдение",
            stems(phrase),
            {"mag": e["mag"], "depth_km": e["depth_km"], "place": e["place"], "lat": e["lat"], "lon": e["lon"]},
        )
        if n >= 4:
            break
    need(n, "нет подходящих землетрясений")


# --- здесь -----------------------------------------------------------------

def window(d):
    """Одно окно. Все факты строки «здесь»."""
    s = d.raw["open_meteo_here"]
    j, c = s["data"], s["data"]["current"]
    at = om_time(j, c["time"])
    fresh(at, d.now, 90, "погода здесь")
    now, today = d.msk, d.msk.date()
    link, month_link = s["link"], s["url"]

    def put(id, metric, line, values, occ=(), link=link, kind="модель", basis=None, at=at):
        d.add(id, "here", "", "here", metric, occ, "москва. " + line, values, "Open-Meteo", link, at,
              kind, [], basis)

    daily = j["daily"]
    i = daily["time"].index(today.isoformat())
    rise = dt.datetime.fromisoformat(daily["sunrise"][i]).replace(tzinfo=TZ)
    fall = dt.datetime.fromisoformat(daily["sunset"][i]).replace(tzinfo=TZ)

    # Второй способ: восход и закат по astral, допуск 3 минуты.
    a_rise, a_fall, a_dawn = almanac.sunrise_sunset(LAT, LON, today, TZ)
    sun_ok = abs((rise - a_rise).total_seconds()) <= 180 and abs((fall - a_fall).total_seconds()) <= 180
    if not sun_ok:
        d.dropped["window:sun"] = "восход: Open-Meteo и astral расходятся больше чем на 3 минуты"
    else:
        basis = {"open_meteo": rise.isoformat(), "astral": a_rise.isoformat()}
        if now < rise - dt.timedelta(minutes=5):
            put("here_to_sunrise", "восход", "до рассвета {to_sunrise}, солнце взойдёт в {sunrise_at}.",
                {"to_sunrise": ru.duration((rise - now).total_seconds()), "sunrise_at": ru.clock(rise)},
                ["ожидание"], kind="расчёт", basis=basis)
            y_fall = dt.datetime.fromisoformat(daily["sunset"][i - 1]).replace(tzinfo=TZ)
            put("here_night", "длина ночи", "эта ночь длится {night_length}.",
                {"night_length": ru.duration((rise - y_fall).total_seconds(), "acc")},
                ["медленность"], kind="расчёт")
            if now < a_dawn - dt.timedelta(minutes=5):
                put("here_dawn", "восход", "светать начнёт в {dawn_at}.", {"dawn_at": ru.clock(a_dawn)},
                    ["ожидание"], kind="расчёт")
        if rise - dt.timedelta(minutes=5) <= now < rise + dt.timedelta(minutes=10):
            # Слот в час рассвета. Факты собраны за минуты до восхода, пост выйдет в минуту восхода:
            # сказано так, чтобы это было правдой и тогда, и тогда.
            hidden = (c["cloud_cover"] or 0) >= 99
            put("here_sunrise_now", "рассвет сейчас",
                "сейчас, в {sunrise_at}, восход" + (", солнца не видно, облачность {cloud}." if hidden else "."),
                {"sunrise_at": ru.clock(rise), **({"cloud": f"{ru.num(c['cloud_cover'])}{ru.NB}%"} if hidden else {})},
                ["возвращение", "ожидание"], kind="расчёт", basis=basis)
        if rise - dt.timedelta(minutes=5) <= now < rise + dt.timedelta(hours=2):
            y_fall = dt.datetime.fromisoformat(daily["sunset"][i - 1]).replace(tzinfo=TZ)
            put("here_night_was", "длина ночи", "ночь длилась {night_length}.",
                {"night_length": ru.duration((rise - y_fall).total_seconds(), "acc")}, ["медленность"], kind="расчёт")
        if rise <= now < fall:
            if dt.timedelta(minutes=10) <= now - rise < dt.timedelta(hours=3):
                put("here_sunrise_was", "восход", "солнце взошло в {sunrise_at}.", {"sunrise_at": ru.clock(rise)},
                    ["возвращение"], kind="расчёт", basis=basis)
            put("here_to_sunset", "закат", "до заката {to_sunset}.",
                {"to_sunset": ru.duration((fall - now).total_seconds())}, ["ожидание"], kind="расчёт")
        gain = daily["daylight_duration"][i] - daily["daylight_duration"][i - 1]
        y_rise, y_fall2, _ = almanac.sunrise_sunset(LAT, LON, today - dt.timedelta(days=1), TZ)
        a_gain = (a_fall - a_rise).total_seconds() - (y_fall2 - y_rise).total_seconds()
        if abs(gain) >= 1 and abs(gain - a_gain) <= 15:
            put("here_day_gain", "прирост дня",
                f"день {'длиннее' if gain > 0 else 'короче'} вчерашнего на {{day_gain}}.",
                {"day_gain": ru.min_sec(abs(gain))}, ["медленность", "возвращение"], kind="расчёт",
                basis={"open_meteo_s": gain, "astral_s": a_gain})
        noon = rise + (fall - rise) / 2
        if now < noon:
            alt = almanac.altitude("sun", LAT, LON, noon.astimezone(UTC))
            put("here_noon", "высота солнца", "в полдень солнце поднимется над горизонтом на {noon_alt}.",
                {"noon_alt": f"{ru.num(alt)}{ru.NB}{ru.plural(round(alt), 'градус', 'градуса', 'градусов')}"},
                ["предел"], kind="расчёт", basis={"deg": alt})

    t = in_range(c["temperature_2m"], -45, 40, "температура здесь")
    put("here_temp", "температура", "{temp}.", {"temp": ru.temp(t)}, basis={"c": t})
    w = in_range(c["wind_speed_10m"], 0, 40, "ветер здесь")
    put("here_wind", "ветер", "ветер {wind}.", {"wind": f"{ru.num(w)}{ru.NB}м/с"}, basis={"m_s": w})

    # Почасовой ряд до текущего часа включительно.
    hours = [dt.datetime.fromisoformat(x).replace(tzinfo=TZ) for x in j["hourly"]["time"]]
    k = max(n for n, x in enumerate(hours) if x <= now)
    series = {name: j["hourly"][name][: k + 1] for name in ("temperature_2m", "snowfall", "snow_depth", "cloud_cover", "visibility")}

    cloud = in_range(c["cloud_cover"], 0, 100, "облачность")
    run = 0
    for x in reversed(series["cloud_cover"]):
        if x is None or x < 99:
            break
        run += 1
    if cloud >= 99 and run >= 6:
        put("here_overcast", "облака", "сплошные облака, без просвета {overcast}.",
            {"overcast": ru.count(run, "h", "acc")}, ["отсутствие"], link=month_link, basis={"hours": run})
        if almanac.altitude("moon", LAT, LON, d.now) > 8:
            put("here_moon_hidden", "облака", "луна над горизонтом, но её не видно, облачность {cloud}.",
                {"cloud": f"{ru.num(cloud)}{ru.NB}%"}, ["отсутствие"])
    elif cloud <= 20:
        put("here_clear", "облака", "ясно, облачность {cloud}.", {"cloud": f"{ru.num(cloud)}{ru.NB}%"})

    run = 0
    for x in reversed(series["snowfall"]):
        if not x or x <= 0:
            break
        run += 1
    if (c.get("snowfall") or 0) > 0 and run >= 2:
        put("here_snow", "снег", "снег идёт {snow_hours}.", {"snow_hours": ru.count(run, "h", "acc")},
            ["медленность"], link=month_link, basis={"hours": run})
    depth = series["snow_depth"][-1]
    if depth is not None and 0.02 <= depth <= 1.5:
        put("here_snow_depth", "снег на земле", "снега на земле {snow_depth}.",
            {"snow_depth": f"{ru.num(depth * 100)}{ru.NB}см"}, link=month_link, basis={"m": depth})
    vis = series["visibility"][-1]
    if vis is not None and vis < 6000:
        put("here_visibility", "видимость", "видимость {visibility}.",
            {"visibility": f"{ru.trim(vis / 1000, 1)}{ru.NB}км" if vis >= 1000 else f"{ru.num(round(vis, -1))}{ru.NB}м"},
            ["предел"], link=month_link, basis={"m": vis})

    # Последний переход через ноль за полтора суток.
    ts = series["temperature_2m"]
    for n in range(len(ts) - 1, max(len(ts) - 36, 1), -1):
        if ts[n] is None or ts[n - 1] is None:
            break
        if (ts[n] < 0) != (ts[n - 1] < 0) and (ts[n] < 0) == (t < 0):
            word = "опустилась ниже нуля" if ts[n] < 0 else "поднялась выше нуля"
            put("here_zero", "ноль", f"температура {word} {{zero_at}}.", {"zero_at": ru.day_clock(hours[n], now)},
                ["предел"], link=month_link, basis={"before": ts[n - 1], "after": ts[n]})
            break

    # Сколько дней не показывалось солнце и сколько часов оно светило за месяц.
    shine = [(dt.date.fromisoformat(x), v) for x, v in zip(daily["time"], daily["sunshine_duration"])]
    past = [(x, v) for x, v in shine if x < today and v is not None]
    n = 0
    for x, v in reversed(past):
        if v >= 60:
            break
        n += 1
    if n >= 2 and (now < rise or cloud >= 90):
        put("here_sunless", "дни без солнца", "солнца не видно {sunless}.", {"sunless": ru.count(n, "d", "acc")},
            ["отсутствие", "ожидание"], link=month_link, basis={"days": n})
    month = [v for x, v in past if x.month == today.month and x.year == today.year]
    if len(month) >= 10:
        total = sum(month)
        put("here_month_sun", "солнце за месяц",
            f"с начала {ru.MONTHS[today.month - 1]} солнце светило {{month_sun}}.",
            {"month_sun": ru.count(round(total / 3600), "h", "acc") if total >= 5400 else ru.duration(total, "acc")},
            ["отсутствие", "предел"], link=month_link, basis={"s": total, "days": len(month)})


def derive(raw, now):
    d = Desk(raw, now)
    for key in CRAFT:
        d.run(craft_distance, key)
    d.run(pioneer)
    d.run(halley)
    for key in PLANETS:
        d.run(planet_light, key)
    for fn in (moon_closest, moon_step, sun_near, solar_wind, magnetic, flybys):
        d.run(fn)
    for key, p in PLACES.items():
        if p.get("sea"):
            d.run(sea, key)
    for key in ("tromso", "longyearbyen", "chelyuskin", "vostok"):
        d.run(polar, key)
    d.run(pole, True)
    d.run(pole, False)
    for key in ("vostok", "oymyakon", "chelyuskin", "longyearbyen"):
        d.run(cold, key)
    d.run(dry)
    d.run(quakes)
    d.run(window)
    return d.facts, d.dropped
