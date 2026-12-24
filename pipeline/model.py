"""Вызов модели. Считает токены и доллары, следит за дневным пределом.

Ключ берётся из окружения, в сообщения об ошибках и журналы не попадает.
"""
import json
import os
import time
import urllib.error
import urllib.request

from .base import SETTINGS, SPEND, append, iso, msk, rows, utcnow

CFG = SETTINGS["model"]
URL = "https://api.anthropic.com/v1/messages"


class ModelError(Exception):
    """Модель не дала пригодного ответа."""


class BudgetError(Exception):
    """Дневной предел расходов исчерпан."""


def usd(usage):
    p = CFG["usd_per_mtok"]
    return (
        usage.get("input_tokens", 0) * p["input"]
        + usage.get("output_tokens", 0) * p["output"]
        + (usage.get("cache_creation_input_tokens") or 0) * p["cache_write"]
        + (usage.get("cache_read_input_tokens") or 0) * p["cache_read"]
    ) / 1e6


def spent_today():
    today = msk().date().isoformat()
    return sum(r["usd"] for r in rows(SPEND) if r["day"] == today)


def _post(body):
    key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if not key:
        raise ModelError("нет ключа ANTHROPIC_API_KEY")
    req = urllib.request.Request(
        URL,
        data=json.dumps(body).encode(),
        headers={"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        try:
            j = json.loads(e.read())
        except Exception:  # noqa: BLE001
            j = {}
        return e.code, j
    except Exception as e:  # noqa: BLE001
        return 0, {"error": {"type": type(e).__name__, "message": "сеть"}}


def call(role, system, user, schema, effort, slot):
    """Один вызов. При сбое API — ещё до двух попыток с паузой."""
    if spent_today() >= CFG["daily_usd_limit"]:
        raise BudgetError(f"дневной предел {CFG['daily_usd_limit']} доллара исчерпан")
    body = {
        "model": CFG[role],
        "max_tokens": CFG["max_tokens"],
        "system": system,
        "messages": [{"role": "user", "content": user}],
        "output_config": {"effort": effort, "format": {"type": "json_schema", "schema": schema}},
    }
    last = ""
    for attempt in range(3):
        code, j = _post(body)
        if code == 200:
            usage = j.get("usage") or {}
            append(SPEND, {
                "at": iso(utcnow()), "day": msk().date().isoformat(), "slot": slot, "role": role,
                "model": j.get("model", CFG[role]), "in": usage.get("input_tokens", 0),
                "out": usage.get("output_tokens", 0), "usd": round(usd(usage), 6),
                "stop": j.get("stop_reason"),
            })
            if j.get("stop_reason") != "end_turn":
                raise ModelError(f"ответ остановлен: {j.get('stop_reason')}")
            text = "".join(b.get("text", "") for b in j.get("content", []) if b.get("type") == "text")
            try:
                return json.loads(text)
            except Exception:  # noqa: BLE001
                raise ModelError("ответ не разобран") from None
        err = j.get("error") or {}
        last = f"HTTP {code}, {err.get('type')}: {(err.get('message') or '')[:160]}"
        if code in (400, 401, 403, 404):
            break
        time.sleep(8 * (attempt + 1))
    raise ModelError(last)
