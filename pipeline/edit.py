"""Этап 5. Редактура. Исполнитель: ИИ-редактор, отдельный вызов.

Редактор получает гайд, данные и готовые тексты. Рассуждений писателя,
названного им повода и типа стыка он не видит.
"""
from . import model
from .base import SETTINGS, read_text

KINDS = ["нет", "вне данных", "оценка или метафора", "строка объясняет строку", "случайная пара",
         "неясно", "ошибка языка", "похоже на недавнее"]

ROLE = """

---

Ты редактор канала. Тебе принесли готовые пары и данные, из которых они собраны. Числа, даты и имена с цифрами подставил скрипт, они верны.

По каждой паре реши, годится ли она в эфир, и выбери одну. Если не годится ни одна, не выбирай никакую: пропущенный выпуск лучше фальшивого.

Бракуй пару, если:
- в ней есть утверждение, которого нет в данных и которое из них прямо не следует. Очевидные следствия допустимы: свет идёт больше суток, Луна отошла, лето в Антарктиде;
- есть оценка, метафора, сравнение, олицетворение, вывод или объяснение;
- строка «здесь» комментирует строку «там» или повторяет её смысл словами;
- между строками ничего не происходит: рядом стоят два случайных показания приборов;
- есть ошибка в русском языке, неясно, о чём речь, или непонятно, что измеряет число.

Из годных выбирай ту, где чувство возникает само, без единого слова о нём, и которую поймёт человек, впервые открывший канал. Не бойся простоты и не проси украсить.

Причины пиши по-русски, одной короткой фразой, по делу: её прочтёт писатель и увидит читатель отчёта."""


def schema(n):
    return {
        "type": "object",
        "additionalProperties": False,
        "required": ["pairs", "choice", "why"],
        "properties": {
            "pairs": {
                "type": "array",
                "description": "Разбор каждой пары по порядку.",
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["number", "outside_data", "between", "language", "verdict", "defect", "reason"],
                    "properties": {
                        "number": {"type": "integer", "enum": list(range(1, n + 1))},
                        "outside_data": {"type": "string", "description": "Утверждение вне данных, цитатой. Если нет — пусто."},
                        "between": {"type": "string", "description": "Что происходит между строками, до десяти слов. Если ничего — пусто."},
                        "language": {"type": "string", "description": "Ошибка языка или неясность. Если нет — пусто."},
                        "verdict": {"type": "string", "enum": ["годится", "брак"]},
                        "defect": {"type": "string", "enum": KINDS,
                                   "description": "Вид брака. Для годной пары — «нет»."},
                        "reason": {"type": "string", "description": "Причина решения, одной фразой до 120 знаков."},
                    },
                },
            },
            "choice": {"type": "integer", "enum": list(range(0, n + 1)),
                       "description": "Номер пары для эфира. 0, если не годится ни одна."},
            "why": {"type": "string", "description": "Почему выбрана эта пара или почему не выбрана никакая, одной фразой."},
        },
    }


def edit(drafts, facts, recent, slot):
    out = []
    for n, p in enumerate(drafts, 1):
        t, h = facts[p["there_id"]], facts[p["here_id"]]
        out += [f"Пара {n}", "", f"Там. {p['there']}", f"Здесь. {p['here']}", "", "Данные:"]
        for f in (t, h):
            line = f["line"]
            for k, v in f["values"].items():
                line = line.replace("{" + k + "}", v)
            out.append(f"— {line} Источник: {f['source']}, {f['kind']}.")
        out.append("")
    if recent:
        out += ["Последние выпуски канала, чтобы не повторяться:", ""]
        out += [f"Там. {r['there']} Здесь. {r['here']}" for r in recent]
    ans = model.call(
        "editor", read_text("editorial", "guide.md") + ROLE, "\n".join(out), schema(len(drafts)),
        SETTINGS["model"]["editor_effort"], slot,
    )
    notes = {p["number"]: p for p in ans["pairs"]}
    choice = ans["choice"]
    if choice and notes.get(choice, {}).get("verdict") == "брак":
        choice = 0
    return choice, notes, ans["why"]
