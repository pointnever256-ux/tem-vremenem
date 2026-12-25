"""Рубрика «не вышло». Канал показывает собственный брак.

Скрипт считает отказы, ИИ-редактор выбирает из журнала одну забракованную пару,
она выходит зачёркнутой, вместе с причиной. Записи журнала при этом не меняются.
"""
import collections
import datetime as dt
import html
import json
import os

import yaml

from . import base, model, publish, ru, verify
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


def facts_of(slot):
    """Факты того запуска, из которых писались пары."""
    p = base.path("data", "candidates", slot.replace(":", "") + ".json")
    if not os.path.exists(p):
        return {}
    with open(p, encoding="utf-8") as f:
        return {x["id"]: x for x in json.load(f)["facts"]}


def overturned(r):
    """Отказ по негодному правилу: по нынешним правилам эта пара проходит. Запись в журнале остаётся."""
    if r["stage"] != "скрипт" or r["code"] in ("повтор", "нет факта", "нет повода"):
        return False
    facts = facts_of(r["slot"])
    t, h = facts.get(r["there_id"]), facts.get(r["here_id"])
    if not t or not h:
        return False
    try:
        verify.check_line(verify.clean(r["there"]), t, "there")
        verify.check_line(verify.clean(r["here"]), h, "here")
    except verify.Reject:
        return False
    return True


def filled(r):
    """Забракованный текст с настоящими значениями того запуска."""
    values = {}
    for fact in facts_of(r["slot"]).values():
        values.update(fact["values"])
    out = []
    for side in ("there", "here"):
        t = (r.get(side) or "").strip()
        for word in ("Там.", "Здесь."):
            t = t.removeprefix(word).strip()
        t = SLOT.sub(lambda m: values.get(m[1], "{" + m[1] + "}"), t)
        out.append(t)
    return out


def by_hand(slot, options):
    """Выбор редакции из editorial/misfit.yaml. Нет записи на этот слот или пары в журнале — выбирает ИИ-редактор."""
    try:
        with open(base.path("editorial", "misfit.yaml"), encoding="utf-8") as f:
            want = (yaml.safe_load(f) or {}).get(slot)
    except (OSError, yaml.YAMLError):
        return None
    if not isinstance(want, dict):
        return None
    for n, (r, _, _) in enumerate(options, 1):
        if r["slot"] == want.get("slot") and r["there_id"] == want.get("there_id"):
            return {"number": n, "reason": str(want.get("reason") or r["reason"])}
    return None


def compose(slot, days):
    since = (utcnow() - dt.timedelta(days=days)).astimezone(UTC).isoformat()
    rej = [r for r in rows(REJECTED) if r["at"] >= since and r["code"] != "не выбрана"]
    runs = [r for r in rows(RUNS) if r.get("started", "") >= since and r.get("mode") in ("issue", "once")]
    written = sum(r.get("drafts", 0) for r in runs)
    wrong = [r for r in rej if overturned(r)]
    fair = [r for r in rej if r not in wrong]
    options = []
    for r in fair:
        there, here = filled(r)
        if there and here and "{" not in there + here and len(there) <= 200 and len(here) <= 140:
            options.append((r, there, here))
    if len(rej) < 3 or not options:
        return None
    hand = by_hand(slot, options)
    options = options if hand else options[-30:]
    listing = []
    for n, (r, there, here) in enumerate(options, 1):
        listing += [f"{n}. Там. {there} Здесь. {here}", f"   {SAY.get(r['code'], r['code'])}: {r['reason']}", ""]
    ans = hand or model.call(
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
    top = collections.Counter(SAY.get(x["code"], x["code"]) for x in fair).most_common(3)
    e = lambda s: html.escape(s, quote=False)  # noqa: E731
    span = "За сутки" if days <= 1 else "За неделю"
    t = base.parse_msk(r["slot"]) if len(r["slot"]) == 16 else utcnow()
    when = f"в {msk(t):%H:%M}" if days <= 1 else ru.day_month(msk(t))
    causes = ", ".join(f"{name} — {ru.num(k)}" for name, k in top)
    text = (
        f"Не вышло {when}.\n\n<s>Там. {e(there)}</s>\n\n<s>Здесь. {e(here)}</s>\n\nПричина: {e(reason)}.\n\n"
        f"{span} {ru.plural(written, 'написана', 'написано', 'написано')} {ru.num(written)}{ru.NB}{ru.plural(written, 'пара', 'пары', 'пар')}, "
        f"{ru.plural(len(rej), 'отклонена', 'отклонено', 'отклонено')} {ru.num(len(rej))}"
        + (f", из них {ru.num(len(wrong))} по ошибке самого скрипта" if wrong else "")
        + f". {'Чаще всего' if top[0][1] > 1 else 'Причины'}: {e(causes)}.\n\n"
        f"не вышло · {msk():%d.%m, %H:%M} · <a href=\"{JOURNAL}\">журнал брака</a>"
    )
    return {"text": text, "there": there, "here": here, "reason": reason, "refused": len(rej), "written": written,
            "by_mistake": len(wrong),
            "chosen_by": "редакция" if hand else "ИИ-редактор",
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
