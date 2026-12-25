"""Этап 6. Публикация. Исполнитель: скрипт.

Токен живёт только в адресе запроса, поэтому адрес нигде не печатается.
"""
import datetime as dt
import html
import json
import os
import re
import time
import urllib.error
import urllib.request

from .base import CHANNEL, SETTINGS, UTC, utcnow

NAME = CHANNEL.lstrip("@")


class TelegramError(Exception):
    pass


def api(method, **params):
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        raise TelegramError("нет токена")
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/{method}",
        data=json.dumps(params).encode(), headers={"content-type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            return json.loads(r.read())["result"]
    except urllib.error.HTTPError as e:
        try:
            j = json.loads(e.read())
        except Exception:  # noqa: BLE001
            j = {}
        err = TelegramError(f"{method}: HTTP {e.code}, {str(j.get('description'))[:120]}")
        err.code = e.code
        err.wait = (j.get("parameters") or {}).get("retry_after")
        raise err from None
    except Exception as e:  # noqa: BLE001
        err = TelegramError(f"{method}: {type(e).__name__}")
        err.code, err.wait = 0, None
        raise err from None


def set_photo(path):
    """Аватар канала. Вызывается, только если он назван в config/settings.yaml."""
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        raise TelegramError("нет токена")
    with open(path, "rb") as f:
        photo = f.read()
    edge = "temvremenem" + str(int(time.time()))
    body = (f'--{edge}\r\nContent-Disposition: form-data; name="chat_id"\r\n\r\n{CHANNEL}\r\n'
            f'--{edge}\r\nContent-Disposition: form-data; name="photo"; filename="avatar.png"\r\n'
            "Content-Type: image/png\r\n\r\n").encode() + photo + f"\r\n--{edge}--\r\n".encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{token}/setChatPhoto", data=body,
                                 headers={"content-type": f"multipart/form-data; boundary={edge}"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return bool(json.loads(r.read()).get("ok"))
    except urllib.error.HTTPError as e:
        raise TelegramError(f"setChatPhoto: HTTP {e.code}") from None
    except Exception as e:  # noqa: BLE001
        raise TelegramError(f"setChatPhoto: {type(e).__name__}") from None


def page():
    """Открытая страница канала: что реально видит читатель. Номер, время, просмотры."""
    req = urllib.request.Request(f"https://t.me/s/{NAME}", headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        body = r.read().decode("utf-8", "replace")
    out = []
    for chunk in body.split('data-post="')[1:]:
        m = re.match(re.escape(NAME) + r"/(\d+)\"", chunk, re.I)
        if not m:
            continue
        t = re.search(r'<time[^>]*datetime="([^"]+)"', chunk)
        v = re.search(r'tgme_widget_message_views">([^<]+)<', chunk)
        x = re.search(r'tgme_widget_message_text[^>]*>(.*?)</div>', chunk, re.S)
        out.append({
            "id": int(m[1]),
            "at": dt.datetime.fromisoformat(t[1]).astimezone(UTC) if t else None,
            "views": v[1].strip() if v else None,
            "text": html.unescape(re.sub(r"<[^>]+>", " ", x[1])).strip() if x else "",
        })
    return out


def safe_page():
    try:
        return page()
    except Exception as e:  # noqa: BLE001
        print("страница канала не открылась:", type(e).__name__, flush=True)
        return None


def compose(pair, rubric, at_msk, there_link, here_link):
    e = html.escape
    return (
        f"Там. {e(pair['there'], quote=False)}\n\n"
        f"Здесь. {e(pair['here'], quote=False)}\n\n"
        f"{rubric} · {at_msk:%d.%m, %H:%M} · источники: "
        f"<a href=\"{e(there_link)}\">там</a>, <a href=\"{e(here_link)}\">здесь</a>"
    )


def send(text, marker):
    """До трёх попыток. Если связь оборвалась, сначала смотрим, не вышел ли пост."""
    last = None
    for attempt in range(3):
        try:
            m = api(
                "sendMessage", chat_id=CHANNEL, text=text, parse_mode="HTML",
                link_preview_options={"is_disabled": True},
                disable_notification=bool(SETTINGS["telegram"]["silent"]),
            )
            return m["message_id"]
        except TelegramError as e:
            last = e
            if getattr(e, "code", 0) == 0:
                time.sleep(6)
                for p in reversed(safe_page() or []):
                    if marker and marker in p["text"] and p["at"] and (utcnow() - p["at"]).total_seconds() < 600:
                        return p["id"]
            if getattr(e, "code", 0) in (400, 401, 403):
                break
            time.sleep(getattr(e, "wait", None) or 10 * (attempt + 1))
    raise last


def link(message_id):
    return f"https://t.me/{NAME}/{message_id}"
