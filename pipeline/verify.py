"""Этап 4. Проверка фактов и формата. Исполнитель: скрипт.

Главное правило: ИИ не пишет ни одной цифры. Любой символ 0–9 вне подстановок —
отказ. Значения вставляет скрипт, поэтому выдуманное число в эфир не попадёт.
"""
import re

from .base import SETTINGS
from .derive import COMMON_NAMES

SLOT = re.compile(r"\{([^{}]*)\}")
NUMBER_WORDS = re.compile(
    r"\b(?:ноль|нул[яьюе]\w*|од(?:ин|на|но|ного|ной|ному|ним)|дв(?:а|е|ух|умя|ум)|тр(?:и|ёх|ех|емя|ём)|"
    r"четыр\w+|пят(?:ь|и|ью)|шест(?:ь|и|ью)|сем(?:ь|и|ью)|вос(?:емь|ьми)\w*|девят(?:ь|и|ью)|десят\w*|"
    r"\w+надцат\w*|двадцат\w*|тридцат\w*|сорок\w*|пятьдесят\w*|шестьдесят\w*|семьдесят\w*|"
    r"восемьдесят\w*|девяност\w*|ст(?:о|а)|двести|триста|тысяч\w*|миллион\w*|миллиард\w*|"
    r"вдвое|втрое|дважды|трижды|пол(?:овин\w*|тор\w*)|перв(?:ый|ая|ое|ые|ого|ой)|втор(?:ой|ая|ое|ые|ого)|"
    r"трет(?:ий|ья|ье|ьи|ьего))\b",
    re.I,
)
# «Ниже нуля» и «через ноль» — физика, а не число.
ZERO_OK = re.compile(r"\b(?:ниже|выше|через|около)\s+нул[яь]|\bчерез ноль\b", re.I)

STOP_STEMS = [
    # список гайда
    "уютн", "волшебн", "невероятн", "удивительн", "бескрайн", "вечн", "загадочн", "таинственн",
    "завораживающ", "безмолвн",
    # того же рода
    "красив", "прекрасн", "грандиозн", "величествен", "потрясающ", "впечатля", "огромн", "крошечн",
    "бесконечн", "одинок", "одиночеств", "тишин", "грустн", "печальн", "нежн", "хрупк", "мрачн",
    "словно", "будто", "подобно", "кажется", "наверное", "возможно", "может быть", "всего лишь",
    "целых", "уникальн", "рекорд", "сердц", "душ", "мечт", "шепч", "дышит", "дремл",
]
PRONOUNS = re.compile(r"\b(?:я|мы|вы|ты|нас|вас|нам|вам|нами|вами|мне|меня|тебя|тебе|наш\w*|ваш\w*|мой|моя|моё|мои|твой|твоя)\b", re.I)
BAD_MARKS = re.compile(r"[!?…#*_<>@&]|\.\.|[\U0001F000-\U0001FAFF\u2600-\u27BF]")
LATIN = re.compile(r"[A-Za-z]")


class Reject(Exception):
    """Пара не прошла. code — короткая причина для статистики."""

    def __init__(self, code, reason):
        super().__init__(reason)
        self.code, self.reason = code, reason


def clean(s):
    """Модель иногда ставит слово «Там.» сама: снимаем, это не ошибка смысла."""
    s = re.sub(r"\s+", " ", s or "").strip()
    return re.sub(r"^(?:Там|Здесь)\.\s*", "", s)


def fill(text, values):
    return SLOT.sub(lambda m: values[m[1]], text)


VERBISH = re.compile(r"\w+(?:л|ло|ла|ли|лся|лась|лось|лись|ет|ит|ют|ят|ат|ут|ется|ится)$")


def is_place(sentence, fact):
    """«К югу от островов Фиджи.» — место, а не предложение: без подстановок и глагола, с именем из факта."""
    s = sentence.strip().rstrip(".").lower().replace("ё", "е")
    title = fact.get("line", "").split(". ")[0].lower().replace("ё", "е")
    if "{" in s or not s:
        return False
    if s in title and "{" not in title:
        return True
    words = re.findall(r"[а-я]+", s)
    names = [n.lower().replace("ё", "е") for n in fact["names"]]
    rest = [w for w in words if not any(w.startswith(n) for n in names)]
    return len(rest) < len(words) <= 7 and not any(
        w in ("не", "нет", "ни") or (VERBISH.match(w) and w != "хребет") for w in rest)


def check_line(text, fact, side):
    lim = SETTINGS["limits"][side]
    label = "там" if side == "there" else "здесь"
    if not text:
        raise Reject("пустая строка", f"строка «{label}» пустая")

    slots = SLOT.findall(text)
    bare = SLOT.sub(" ", text)
    if re.search(r"[0-9]", bare) or re.search(r"[{}]", bare):
        raise Reject("цифра от ИИ", f"в строке «{label}» цифра набрана руками, а не подстановкой")
    unknown = [s for s in slots if s not in fact["values"]]
    if unknown:
        raise Reject("чужая подстановка", f"подстановки {{{unknown[0]}}} нет в выбранном факте")
    if not slots:
        raise Reject("нет числа", f"в строке «{label}» нет ни одной подстановки")
    if NUMBER_WORDS.search(ZERO_OK.sub(" ", bare)):
        word = NUMBER_WORDS.search(ZERO_OK.sub(" ", bare))[0]
        raise Reject("число словом", f"в строке «{label}» число словом: «{word}»")
    if LATIN.search(bare):
        raise Reject("латиница", f"в строке «{label}» латиница вне подстановок")
    if BAD_MARKS.search(bare):
        raise Reject("запрещённый знак", f"в строке «{label}» запрещённый знак")
    if PRONOUNS.search(bare):
        raise Reject("местоимение", f"в строке «{label}» обращение или «я»: «{PRONOUNS.search(bare)[0]}»")
    low = bare.lower().replace("ё", "е")
    for stem in STOP_STEMS:
        if re.search(r"\b" + re.escape(stem.replace("ё", "е")), low):
            raise Reject("стоп-слово", f"в строке «{label}» стоп-слово: «{stem}…»")

    # Собственные имена — только те, что есть в факте.
    allowed = [n.lower().replace("ё", "е") for n in list(fact["names"]) + COMMON_NAMES]
    for sentence in re.split(r"(?<=[.:])\s+", bare):
        words = re.findall(r"[А-ЯЁа-яё-]+", sentence)
        for n, w in enumerate(words):
            for part in w.split("-"):
                if part[:1].isupper() and n > 0:
                    if not any(part.lower().replace("ё", "е").startswith(a[: max(3, len(a))]) for a in allowed):
                        raise Reject("чужое имя", f"имени «{w}» нет в выбранном факте")

    full = fill(text, fact["values"])
    if not re.search(r"[.]$", full):
        full += "."
    sentences = [s for s in re.split(r"(?<=[.])\s+(?=[А-ЯЁ«])", full) if s.strip()]
    # «место. что. сколько»: название места, стоящее отдельно в начале, в счёт не идёт.
    first = re.split(r"(?<=[.])\s+", text)[0]
    if side == "there" and len(sentences) > 1 and is_place(first, fact):
        sentences = sentences[1:]
    if side == "there" and len(sentences) > 2:
        raise Reject("формат", "в строке «там» больше двух предложений, не считая места")
    if side == "here" and len(sentences) > 1:
        raise Reject("формат", "в строке «здесь» больше одного предложения")
    if len(full) > lim:
        raise Reject("длина", f"строка «{label}»: {len(full)} знаков, можно {lim}")
    return full


def check_pair(pair, facts, recent):
    """Возвращает готовую пару или бросает Reject."""
    t, h = facts.get(pair["there_id"]), facts.get(pair["here_id"])
    if not t or not h or t["side"] != "there" or h["side"] != "here":
        raise Reject("нет факта", "выбран факт, которого нет среди пришедших")
    if not t["occasions"]:
        raise Reject("нет повода", "у факта нет повода")
    window = SETTINGS["repeat_window"]
    for r in recent[-window:]:
        if t["place"] == r["there_place"]:
            raise Reject("повтор", "это место уже было за последние пять выпусков")
        if t["metric"] == r["there_metric"]:
            raise Reject("повтор", "эта метрика уже была за последние пять выпусков")
        if h["metric"] == r["here_metric"]:
            raise Reject("повтор", "такая строка «здесь» уже была за последние пять выпусков")
    there_tpl, here_tpl = clean(pair["there"]), clean(pair["here"])
    there = check_line(there_tpl, t, "there")
    here = check_line(here_tpl, h, "here")
    return {
        "there": there, "here": here, "there_tpl": there_tpl, "here_tpl": here_tpl,
        "there_id": t["id"], "here_id": h["id"],
        "occasion": pair.get("occasion"), "junction": pair.get("junction"),
    }


def selftest():
    """Автотест перед каждым запуском: если проверка сломана, в эфир ничего не идёт."""
    fact = {"values": {"x": "12 м"}, "names": ["Немо"], "occasions": ["предел"]}
    bad = [
        ("Волна 12 м.", "цифра от ИИ"),
        ("Волна {x}, период 8 секунд.", "цифра от ИИ"),
        ("Волна двадцать метров, {x}.", "число словом"),
        ("Волна {y}.", "чужая подстановка"),
        ("Волна.", "нет числа"),
        ("Бескрайний океан, волна {x}.", "стоп-слово"),
        ("Волна {x}!", "запрещённый знак"),
        ("Мы видим волну {x}.", "местоимение"),
        ("Волна {x} у острова Буве.", "чужое имя"),
    ]
    for text, code in bad:
        try:
            check_line(text, fact, "there")
        except Reject as e:
            if e.code != code:
                raise RuntimeError(f"автотест: «{text}» отклонён как «{e.code}», ждали «{code}»") from None
        else:
            raise RuntimeError(f"автотест: «{text}» прошёл проверку, а не должен") from None
    if check_line("В точке Немо волна {x}.", fact, "there") != "В точке Немо волна 12 м.":
        raise RuntimeError("автотест: подстановка не сработала")
    place = {**fact, "line": "точка немо. волна {x}. суши нет."}
    if check_line("Точка Немо. Волна {x}. Суши нет.", place, "there") != "Точка Немо. Волна 12 м. Суши нет.":
        raise RuntimeError("автотест: место отдельной строкой отклонено")
    inside = {"values": {"m": "5,0"}, "names": ["Фидж"], "occasions": ["предел"],
              "line": "землетрясение магнитудой {m} к югу от островов Фиджи. сообщений от очевидцев нет."}
    check_line("К югу от островов Фиджи. Землетрясение магнитудой {m}. Сообщений от очевидцев нет.", inside, "there")
    for text, f in (("Волна {x}. Суши нет. Ветра нет.", place),
                    ("Землетрясение магнитудой {m}. Фиджи рядом нет. Сообщений нет.", inside)):
        try:
            check_line(text, f, "there")
        except Reject as e:
            if e.code != "формат":
                raise RuntimeError(f"автотест: «{text}» отклонён как «{e.code}», ждали «формат»") from None
        else:
            raise RuntimeError("автотест: прошло три предложения")
    return len(bad) + 5
