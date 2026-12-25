"""Исправления вышедших выпусков: открыто, с причиной, без смены времени поста."""
import datetime as dt

from . import base, publish, ru
from .base import PUBLISHED, append, iso, msk, rows, utcnow

DONE = "data/corrections.jsonl"


def _nb(s):
    return s.replace(" ", ru.NB)


def text_of(row, upto=None):
    """Строки выпуска с учётом внесённых исправлений."""
    out = {"there": row["there"], "here": row["here"]}
    for c in rows(DONE):
        if c["message_id"] == row["message_id"]:
            out[c["line"]] = out[c["line"]].replace(c["was"], c["now"])
    return out["there"], out["here"]


def apply():
    """Вносит новые исправления из editorial/corrections.yaml. Возвращает их число."""
    done = {(c["message_id"], c["line"], c["was"]) for c in rows(DONE)}
    n = 0
    for c in base.load_yaml("editorial", "corrections.yaml") or []:
        was, now = _nb(c["was"]), _nb(c["now"])
        row = next((r for r in rows(PUBLISHED) if r["message_id"] == c["message_id"]), None)
        if not row or row["rubric"] == "не вышло":
            continue
        there, here = text_of(row)
        pair = {"there": there, "here": here}
        # В тексте между словами обычные пробелы, внутри чисел неразрывные: пробуем оба вида.
        for a, b in ((was, now), (c["was"], c["now"])):
            if (c["message_id"], c["line"], a) in done:
                break
            if a in pair[c["line"]]:
                pair[c["line"]] = pair[c["line"]].replace(a, b)
                at = msk(dt.datetime.fromisoformat(row["at"]))
                text = publish.compose(pair, row["rubric"], at, row["sources"][0]["link"], row["sources"][1]["link"])
                if any(p["message_id"] == row["message_id"] for p in rows("data/pictures.jsonl")):
                    publish.api("editMessageCaption", chat_id=base.CHANNEL, message_id=row["message_id"], caption=text,
                                parse_mode="HTML")
                else:
                    publish.api("editMessageText", chat_id=base.CHANNEL, message_id=row["message_id"], text=text,
                                parse_mode="HTML", link_preview_options={"is_disabled": True})
                append(DONE, {"at": iso(utcnow()), "message_id": row["message_id"], "slot": row["slot"],
                              "line": c["line"], "was": a, "now": b, "why": c["why"]})
                n += 1
                break
    return n
