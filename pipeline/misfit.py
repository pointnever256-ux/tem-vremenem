"""Рубрика «не вышло». Канал показывает собственный брак.

Скрипт считает отказы, ИИ-редактор выбирает из журнала одну забракованную пару,
она выходит зачёркнутой, вместе с причиной. Записи журнала при этом не меняются.
"""
import collections
import datetime as dt
import html
import json
import os

from . import base, model, publish, ru
from .base import REJECTED, RUNS, SETTINGS, UTC, msk, rows, utcnow
from .verify import SLOT

JOURNAL = "https://github.com/pointnever256-ux/tem-vremenem/blob/main/data/rejected.jsonl"

# Как причина называется в эфире.
SAY = {
    "цифра от ИИ": "цифра не из данных", "число словом": "число словом", "чужое имя": "место не из данных",
    "чужая подстановка": "число от другого факта", "нет числа": "нет числа", "формат": "лишнее предложение",
    "длина": "слишком длинно", "стоп-слово": "красивое слово", "местоимение": "обращение к читателю",
    "запрещённый знак": "лишний знак", "повтор": "повтор", "латиница": "латиница", "удалено": "удалил человек",
    "вне данных": "сказано больше, чем в данных", "оценка или метафора": "красиво",
    "строка объясняет строку": "одна строка объясняет другую", "случайная пара": "случайная пара",
    "неясно": "неясно", "ошибка языка": "ошибка в языке", "похоже на недавнее": "похоже на недавнее",
}

ROLE = """Ты редактор канала «Тем временем». Каждый выпуск канала — две строки: что там и что здесь. Раз в неделю выходит рубрика «не вышло»: канал показывает одну забракованную пару, зачёркнутой, с причиной. Это не шутка и не покаяние, а след работы.

Выбери из журнала одну пару. Хороша та, где промах виден с первого взгляда и человеку, который видит канал впервые, а сама пара всё-таки чего-то стоила. Не бери пару, где промах технический и читателю ничего не скажет.

Причину напиши заново: до шести слов, сухо, без цифр, без кавычек и точки в конце. Так, чтобы её можно было прочесть после слова «Причина»."""


def filled(r):
    """Забракованный текст с настоящими значениями того запуска."""
    p = base.path("data", "candidates", r["slot"].replace(":", "") + ".json")
    values = {}
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            for fact in json.load(f)["facts"]:
                values.update(fact["values"])
    out = []
    for side in ("there", "here"):
        t = (r.get(side) or "").strip()
        for word in ("Там.", "Здесь."):
            t = t.removeprefix(word).strip()
        t = SLOT.sub(lambda m: values.get(m[1], "{" + m[1] + "}"), t)
        out.append(t)
    return out


def compose(slot, days):
    since = (utcnow() - dt.timedelta(days=days)).astimezone(UTC).isoformat()
    rej = [r for r in rows(REJECTED) if r["at"] >= since and r["code"] != "не выбрана"]
    runs = [r for r in rows(RUNS) if r.get("started", "") >= since and r.get("mode") in ("issue", "once")]
    written = sum(r.get("drafts", 0) for r in runs)
    options = []
    for r in rej:
        there, here = filled(r)
        if there and here and "{" not in there + here and len(there) <= 200 and len(here) <= 140:
            options.append((r, there, here))
    if len(rej) < 3 or not options:
        return None
    options = options[-30:]
    listing = []
    for n, (r, there, here) in enumerate(options, 1):
        listing += [f"{n}. Там. {there} Здесь. {here}", f"   {SAY.get(r['code'], r['code'])}: {r['reason']}", ""]
    ans = model.call(
        "editor", ROLE, "\n".join(listing),
        {
            "type": "object", "additionalProperties": False, "required": ["number", "reason"],
            "properties": {
                "number": {"type": "integer", "enum": list(range(1, len(options) + 1))},
                "reason": {"type": "string", "description": "Причина, до шести слов, без цифр и точки."},
            },
        },
        SETTINGS["model"]["editor_effort"], slot,
    )
    r, there, here = options[ans["number"] - 1]
    reason = ans["reason"].strip().rstrip(".")
    if any(c.isdigit() for c in reason) or not reason or len(reason) > 80:
        reason = SAY.get(r["code"], r["code"])
    top = collections.Counter(SAY.get(x["code"], x["code"]) for x in rej).most_common(3)
    e = lambda s: html.escape(s, quote=False)  # noqa: E731
    span = "За сутки" if days <= 1 else "За неделю"
    causes = ", ".join(f"{name} — {ru.num(k)}" for name, k in top)
    text = (
        f"Не вышло.\n\n<s>Там. {e(there)}</s>\n\n<s>Здесь. {e(here)}</s>\n\nПричина: {e(reason)}.\n\n"
        f"{span} написано {ru.num(written)}{ru.NB}{ru.plural(written, 'пара', 'пары', 'пар')}, "
        f"отклонено {ru.num(len(rej))}. Чаще всего: {e(causes)}.\n\n"
        f"не вышло · {msk():%d.%m, %H:%M} · <a href=\"{JOURNAL}\">журнал брака</a>"
    )
    return {"text": text, "there": there, "here": here, "reason": reason, "refused": len(rej), "written": written,
            "of": {"slot": r["slot"], "stage": r["stage"], "code": r["code"]}}


def due(slot):
    """Сколько суток охватывает рубрика в этом слоте; None — обычный выпуск."""
    if slot == SETTINGS["launch"].get("misfit_slot"):
        return 1
    t = base.parse_msk(slot)
    c = SETTINGS["regular"]
    if t > base.parse_msk(SETTINGS["launch"]["until"]) and t.weekday() == c["misfit_weekday"]:
        return 7
    return None


def send(m):
    return publish.send(m["text"], m["there"][:40])
