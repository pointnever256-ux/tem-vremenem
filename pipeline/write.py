"""Этап 3. Выбор и черновик. Исполнитель: ИИ-писатель.

Писатель получает текст editorial/voice.md и то, что пришло этой ночью.
Он приносит три разные пары. Формат ответа задаёт схема, в голосе её нет.
"""
from . import model
from .base import SETTINGS, read_text

OCCASIONS = ["расстояние", "отсутствие", "ожидание", "возвращение", "медленность", "предел",
             "событие без свидетелей"]
JUNCTIONS = {
    "контраст": "там солнце не взошло, здесь день прибавил",
    "эхо": "там сигнал идёт сутки, здесь до рассвета несколько часов",
    "масштаб": "там миллиарды километров, здесь один метр в секунду",
}


def schema(there, here):
    lim = SETTINGS["limits"]
    return {
        "type": "object",
        "additionalProperties": False,
        "required": ["pairs", "left"],
        "properties": {
            "pairs": {
                "type": "array",
                "description": "Три пары. Все разные: у каждой свой факт «там» и свой факт «здесь». "
                               "Первая — та, в которой осталось больше всего. Хорошо, когда и отвечают они по-разному.",
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["there_id", "here_id", "there", "here", "occasion", "junction"],
                    "properties": {
                        "there_id": {"type": "string", "enum": [f["id"] for f in there]},
                        "here_id": {"type": "string", "enum": [f["id"] for f in here]},
                        "there": {
                            "type": "string",
                            "description": "Строка «там», без самого слова «Там.». Одно или два коротких "
                                           "предложения; место можно назвать отдельно, перед ними. Место, которое знают не все, "
                                           "названо вместе со страной, островом или океаном, как в факте. "
                                           "Числа, даты, время и имена с цифрами стоят "
                                           "подстановками в фигурных скобках, взятыми из выбранного факта "
                                           "буква в букву. Не все подстановки обязательны, хотя бы одна "
                                           f"нужна. Вместе со значениями до {lim['there']} знаков.",
                        },
                        "here": {
                            "type": "string",
                            "description": "Строка «здесь», без самого слова «Здесь.» и без слова «Москва». "
                                           "Одно короткое предложение с подстановкой из выбранного факта. "
                                           f"Вместе со значением до {lim['here']} знаков.",
                        },
                        "occasion": {"type": "string", "enum": OCCASIONS,
                                     "description": "Что осталось в этом факте."},
                        "junction": {"type": "string", "enum": list(JUNCTIONS),
                                     "description": "Чем строка «здесь» отвечает строке «там». "
                                                    + "; ".join(f"{k}: {v}" for k, v in JUNCTIONS.items()) + "."},
                    },
                },
            },
            "left": {
                "type": "string",
                "description": "Одним предложением: что из пришедшего осталось лежать и почему.",
            },
        },
    }


def brief(there, here, recent, now_msk, notes=(), same=None):
    """Что пришло этой ночью. Сами числа стоят отдельно от строк."""
    out = [f"сейчас {now_msk:%H:%M}.", "", "что пришло", "", "там", ""]
    out += [f"{f['id']} — {f['line']}" for f in there]
    out += ["", "здесь", ""]
    out += [f"{f['id']} — {f['line']}" for f in here]
    out += ["", "что сейчас стоит в скобках", ""]
    seen = {}
    for f in there + here:
        seen.update(f["values"])
    out += [f"{{{k}}} — {v}" for k, v in seen.items()]
    if recent:
        out += ["", "что уже стояло недавно. так больше не ставлю", ""]
        out += [f"Там. {r['there']} Здесь. {r['here']}" for r in recent]
    if same:
        other = " или ".join(k for k in JUNCTIONS if k != same)
        out += ["", f"между строками несколько раз подряд было одно и то же: {same}. "
                    f"сейчас ищу другое, {other}. если его нет — не натягиваю."]
    if notes:
        out += ["", "что я пробовал сейчас и почему это не стоит", ""]
        out += list(notes)
    out += ["", "ставлю три раза. каждый раз другое."]
    return "\n".join(out)


def write(there, here, recent, now_msk, slot, notes=(), same=None):
    ans = model.call(
        "writer",
        read_text("editorial", "voice.md"),
        brief(there, here, recent, now_msk, notes, same),
        schema(there, here),
        SETTINGS["model"]["writer_effort"],
        slot,
    )
    return ans["pairs"][:3], ans.get("left", "")
