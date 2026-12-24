#!/usr/bin/env python3
"""Проверка связи. Ничего не публикует.

Проверяет токен бота, права бота в канале, ключ модели и доступность
источников данных. Секреты не печатаются и не сохраняются.
Результат пишется в data/preflight.json.
"""
import datetime as dt
import json
import os
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "preflight.json")
UA = "tem-vremenem/0.1 (+https://github.com/pointnever256-ux/tem-vremenem)"

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
KEY = os.environ.get("ANTHROPIC_API_KEY", "").strip()


def read_channel():
    env = os.environ.get("TELEGRAM_CHANNEL", "").strip()
    if env:
        return env
    path = os.path.join(ROOT, "config", "channel.txt")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return f.read().strip()
    return ""


def http(url, data=None, headers=None, timeout=40):
    """Возвращает (код, тело).

    Текст исключения наружу не отдаётся: в нём может оказаться адрес с токеном.
    """
    h = {"User-Agent": UA}
    h.update(headers or {})
    req = urllib.request.Request(url, data=data, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        try:
            body = e.read()
        except Exception:
            body = b""
        return e.code, body
    except Exception as e:  # noqa: BLE001
        return 0, type(e).__name__.encode()


def tg(method, **params):
    url = f"https://api.telegram.org/bot{TOKEN}/{method}"
    data = urllib.parse.urlencode(params).encode() if params else None
    code, body = http(url, data=data)
    try:
        j = json.loads(body)
    except Exception:
        j = {"ok": False, "description": "ответ не в формате JSON"}
    return code, j


def check_telegram(channel):
    res = {"token_present": bool(TOKEN), "channel": channel, "ok": False}
    if not TOKEN:
        res["error"] = "секрет TELEGRAM_BOT_TOKEN пуст или не задан"
        return res

    code, me = tg("getMe")
    res["getMe"] = {"http": code, "ok": bool(me.get("ok")), "error": me.get("description")}
    if not me.get("ok"):
        res["error"] = "токен бота не принят Telegram"
        return res
    bot = me["result"]
    res["bot_username"] = bot.get("username")

    if not channel:
        res["error"] = "адрес канала не задан"
        return res

    code, chat = tg("getChat", chat_id=channel)
    c = chat.get("result") or {}
    res["getChat"] = {
        "http": code,
        "ok": bool(chat.get("ok")),
        "type": c.get("type"),
        "title": c.get("title"),
        "username": c.get("username"),
        "error": chat.get("description"),
    }
    if not chat.get("ok"):
        res["error"] = "бот не видит канал: проверь адрес и что бот добавлен"
        return res

    code, mem = tg("getChatMember", chat_id=channel, user_id=bot["id"])
    m = mem.get("result") or {}
    res["bot_in_channel"] = {
        "http": code,
        "ok": bool(mem.get("ok")),
        "status": m.get("status"),
        "can_post_messages": m.get("can_post_messages"),
        "can_edit_messages": m.get("can_edit_messages"),
        "can_delete_messages": m.get("can_delete_messages"),
        "can_change_info": m.get("can_change_info"),
        "error": mem.get("description"),
    }
    is_admin = m.get("status") in ("administrator", "creator")
    can_post = m.get("status") == "creator" or bool(m.get("can_post_messages"))
    res["ok"] = bool(mem.get("ok") and is_admin and can_post)
    if not res["ok"]:
        res["error"] = "бот в канале, но без права публиковать сообщения"
    return res


def check_model():
    res = {"key_present": bool(KEY), "ok": False}
    if not KEY:
        res["error"] = "секрет ANTHROPIC_API_KEY пуст или не задан"
        return res
    headers = {
        "x-api-key": KEY,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    }
    code, body = http("https://api.anthropic.com/v1/models?limit=100", headers=headers)
    ids = []
    try:
        ids = [m.get("id") for m in json.loads(body).get("data", [])]
    except Exception:
        pass
    res["models_http"] = code
    res["models"] = ids[:80]

    tried = {}
    for model in ("claude-sonnet-5-6",):
        payload = json.dumps(
            {
                "model": model,
                "max_tokens": 16,
                "messages": [{"role": "user", "content": "Ответь одним словом: связь."}],
            }
        ).encode()
        code, body = http("https://api.anthropic.com/v1/messages", data=payload, headers=headers)
        try:
            j = json.loads(body)
        except Exception:
            j = {}
        err = j.get("error") or {}
        tried[model] = {
            "http": code,
            "ok": code == 200,
            "error_type": err.get("type"),
            "error": (err.get("message") or "")[:200],
            "usage": j.get("usage"),
        }
    res["messages"] = tried
    res["ok"] = any(v["ok"] for v in tried.values())
    if not res["ok"]:
        res["error"] = "ключ не принят или модель недоступна"
    return res


def horizons_url(command, start, stop):
    params = {
        "format": "json",
        "COMMAND": f"'{command}'",
        "OBJ_DATA": "'NO'",
        "MAKE_EPHEM": "'YES'",
        "EPHEM_TYPE": "'OBSERVER'",
        "CENTER": "'500@399'",
        "START_TIME": f"'{start}'",
        "STOP_TIME": f"'{stop}'",
        "STEP_SIZE": "'1 d'",
        "QUANTITIES": "'20,21'",
    }
    return "https://ssd.jpl.nasa.gov/api/horizons.api?" + urllib.parse.urlencode(
        params, quote_via=urllib.parse.quote
    )


def check_sources():
    today = dt.datetime.now(dt.timezone.utc).date()
    start = (today - dt.timedelta(days=1)).isoformat()
    stop = (today + dt.timedelta(days=1)).isoformat()
    urls = {
        "open_meteo_forecast_moscow": (
            "https://api.open-meteo.com/v1/forecast?latitude=55.7558&longitude=37.6173"
            "&current=temperature_2m,wind_speed_10m,cloud_cover,snowfall,weather_code"
            "&daily=sunrise,sunset,daylight_duration&timezone=Europe%2FMoscow"
            "&past_days=1&forecast_days=2&wind_speed_unit=ms"
        ),
        "open_meteo_forecast_tromso": (
            "https://api.open-meteo.com/v1/forecast?latitude=69.65&longitude=18.96"
            "&current=temperature_2m&daily=sunrise,sunset,daylight_duration"
            "&timezone=auto&forecast_days=3"
        ),
        "open_meteo_forecast_vostok": (
            "https://api.open-meteo.com/v1/forecast?latitude=-78.46&longitude=106.84"
            "&current=temperature_2m,wind_speed_10m&daily=sunrise,sunset,daylight_duration"
            "&timezone=auto&forecast_days=2&wind_speed_unit=ms"
        ),
        "open_meteo_marine_nemo": (
            "https://marine-api.open-meteo.com/v1/marine?latitude=-48.88&longitude=-123.39"
            "&current=wave_height,wave_period,wave_direction"
        ),
        "jpl_horizons_voyager1": horizons_url("-31", start, stop),
        "jpl_horizons_moon": horizons_url("301", start, stop),
        "swpc_kp": "https://services.swpc.noaa.gov/products/noaa-planetary-k-index.json",
        "swpc_kp_1m": "https://services.swpc.noaa.gov/json/planetary_k_index_1m.json",
        "swpc_solar_wind": "https://services.swpc.noaa.gov/products/summary/solar-wind-speed.json",
        "usgs_quakes_4_5_day": "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/4.5_day.geojson",
    }
    out = {}
    for name, url in urls.items():
        code, body = http(url)
        text = body.decode("utf-8", "replace")
        sample = text[:1200]
        if "$$SOE" in text:
            i = text.index("$$SOE")
            sample = text[max(0, i - 900): i + 700]
        tail = text[-400:] if len(text) > 2000 else ""
        out[name] = {
            "http": code,
            "ok": code == 200,
            "bytes": len(body),
            "url": url,
            "sample": sample,
            "tail": tail,
        }
    return out


def main():
    channel = read_channel()
    result = {
        "checked_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "telegram": check_telegram(channel),
        "model": check_model(),
        "sources": check_sources(),
    }
    sources_ok = [k for k, v in result["sources"].items() if v["ok"]]
    result["summary"] = {
        "telegram_ok": result["telegram"]["ok"],
        "model_ok": result["model"]["ok"],
        "sources_ok": len(sources_ok),
        "sources_total": len(result["sources"]),
        "ready": bool(result["telegram"]["ok"] and result["model"]["ok"] and len(sources_ok) >= 3),
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print(json.dumps(result["summary"], ensure_ascii=False))
    for name, v in result["sources"].items():
        print(f"  {name}: {v['http']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
