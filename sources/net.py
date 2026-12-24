"""Общий HTTP-запрос: повторы, пауза, понятная ошибка. Ничего не выдумывает."""
import json
import time
import urllib.error
import urllib.parse
import urllib.request

# Заголовки только латиницей: на кириллице запрос падает до отправки.
UA = "tem-vremenem/1.0 (+https://github.com/pointnever256-ux/tem-vremenem)"


class SourceError(Exception):
    """Источник не ответил или ответил не тем."""


def get(url, timeout=40, tries=3, pause=3):
    last = "нет ответа"
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code}"
            if e.code in (400, 401, 403, 404):
                break
        except Exception as e:  # noqa: BLE001
            last = type(e).__name__
        if attempt + 1 < tries:
            time.sleep(pause * (attempt + 1))
    raise SourceError(last)


def get_json(url, **kw):
    body = get(url, **kw)
    try:
        return json.loads(body)
    except Exception:
        raise SourceError("ответ не в формате JSON") from None


def build(base, **params):
    return base + "?" + urllib.parse.urlencode(params, quote_via=urllib.parse.quote, safe=",/:")
