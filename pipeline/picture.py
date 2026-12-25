"""Рисунок к выпуску. Исполнитель: скрипт, рисует pipeline/draw.py.

Рисунок никогда не мешает выпуску: не получился — выходит один текст.
Уже вышедшему посту рисунок добавляет бот, время поста не меняется.
"""
import datetime as dt
import importlib
import os
import subprocess
import sys

from sources import almanac

from . import base, correct, misfit, publish
from .base import HERE, PUBLISHED, SETTINGS, append, iso, msk, rows, utcnow

DONE = "data/pictures.jsonl"
NEED = ["opencv-python-headless==5.0.0.93", "numpy"]


def on():
    return bool(SETTINGS["telegram"].get("pictures"))


def ready():
    """Библиотеки для рисунка. Долгий запуск мог начаться раньше, чем они понадобились."""
    try:
        return importlib.import_module("pipeline.draw")
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", *NEED], timeout=240, check=False)
        importlib.invalidate_caches()
        return importlib.import_module("pipeline.draw")


def make(row, at, basis=None, struck=False):
    """Лист для выпуска в JPEG или None. Одни и те же факты дают один и тот же лист."""
    try:
        draw = ready()
        if basis is None:
            basis = (misfit.facts_of(row["slot"]).get(row["there_id"]) or {}).get("basis")
        alt = almanac.altitude("sun", HERE["latitude"], HERE["longitude"], at)
        im = draw.sheet(row["there_id"], row.get("there_place") or "", row["there"], row["here_id"], row["here"],
                        basis or {}, at, alt, row["slot"], struck)
        ok, buf = draw.cv2.imencode(".jpg", im, [draw.cv2.IMWRITE_JPEG_QUALITY, 86])
        return buf.tobytes() if ok else None
    except Exception as e:  # noqa: BLE001
        print("рисунок не получился:", type(e).__name__, str(e)[:160], flush=True)
        return None


def keep(row, mid, data, how):
    """Запись о рисунке. Листы дня запуска остаются в репозитории."""
    append(DONE, {"at": iso(utcnow()), "message_id": mid, "slot": row["slot"], "there_id": row["there_id"],
                  "here_id": row["here_id"], "bytes": len(data), "how": how})
    if row["slot"][:10] == SETTINGS["launch"]["until"][:10]:
        p = base.path("docs", "sheets", row["slot"][:10] + "-" + row["slot"][11:].replace(":", "") + ".jpg")
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(data)


def has(message_id):
    return any(r["message_id"] == message_id for r in rows(DONE))


def as_drawn(r):
    """Строка журнала в том виде, в каком её рисуют. У «не вышло» рисуется забракованная пара."""
    if r["rubric"] != "не вышло":
        there, here = correct.text_of(r)
        return {**r, "there": there, "here": here}, dt.datetime.fromisoformat(r["at"]), False
    of = r.get("shows") or {}
    return ({"slot": of["slot"], "there_id": of["there_id"], "here_id": of["here_id"], "there": r["there"],
             "here": r["here"]}, base.parse_msk(of["slot"]), True)


def dress():
    """Добавляет рисунки вышедшим постам, у которых их нет. Возвращает, сколько добавлено."""
    if not on() or not SETTINGS["telegram"].get("dress_published"):
        return 0
    n = 0
    for r in rows(PUBLISHED):
        if has(r["message_id"]):
            continue
        try:
            d, at, struck = as_drawn(r)
        except KeyError:
            continue
        data = make(d, at, struck=struck)
        if not data:
            continue
        if struck:
            text = r.get("text")
            if not text:
                continue
        else:
            text = publish.compose(d, r["rubric"], msk(at), r["sources"][0]["link"], r["sources"][1]["link"])
        publish.dress(r["message_id"], data, text)
        keep({**d, "slot": r["slot"]}, r["message_id"], data, "добавлен к посту")
        n += 1
    return n
