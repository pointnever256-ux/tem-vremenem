"""Русские числа, единицы и даты. Всё, что в выпуске является цифрой, рождается здесь."""
import datetime as dt

NB = "\u00a0"  # неразрывный пробел: число не отрывается от единицы
MINUS = "\u2212"

MONTHS = (
    "января февраля марта апреля мая июня июля августа сентября октября ноября декабря".split()
)


def plural(n, one, few, many):
    n = abs(int(n))
    if n % 10 == 1 and n % 100 != 11:
        return one
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return few
    return many


def num(x, nd=0):
    """1234567.8 → «1 234 567,8». Четыре цифры не разбиваются."""
    r = round(abs(x), nd)
    s = f"{r:.{nd}f}"
    whole, _, frac = s.partition(".")
    if len(whole) > 4:
        groups = []
        while whole:
            groups.insert(0, whole[-3:])
            whole = whole[:-3]
        whole = NB.join(groups)
    sign = MINUS if x < 0 and r != 0 else ""
    return sign + whole + ("," + frac if frac else "")


def trim(x, nd):
    """Число без хвостовых нулей: 2.0 → «2», 2.68 → «2,7»."""
    s = num(x, nd)
    return s.rstrip("0").rstrip(",") if "," in s else s


UNITS = {
    # именительный: «до рассвета 7 часов 41 минута»
    "nom": {
        "s": ("секунда", "секунды", "секунд"),
        "m": ("минута", "минуты", "минут"),
        "h": ("час", "часа", "часов"),
        "d": ("день", "дня", "дней"),
    },
    # винительный: «на 21 секунду», «идёт 24 часа 3 минуты»
    "acc": {
        "s": ("секунду", "секунды", "секунд"),
        "m": ("минуту", "минуты", "минут"),
        "h": ("час", "часа", "часов"),
        "d": ("день", "дня", "дней"),
    },
}


def count(n, unit, case="nom"):
    return f"{num(n)}{NB}{plural(n, *UNITS[case][unit])}"


def duration(seconds, case="nom"):
    """Часы и минуты; меньше часа — минуты; меньше минуты — секунды."""
    seconds = int(round(seconds))
    if seconds < 60:
        return count(seconds, "s", case)
    minutes = int(round(seconds / 60))
    h, m = divmod(minutes, 60)
    parts = []
    if h:
        parts.append(count(h, "h", case))
    if m:
        parts.append(count(m, "m", case))
    return " ".join(parts)


def min_sec(seconds, case="acc"):
    """Прирост дня: «23 секунды», «1 минуту 5 секунд»."""
    seconds = int(round(seconds))
    m, s = divmod(seconds, 60)
    parts = []
    if m:
        parts.append(count(m, "m", case))
    if s or not m:
        parts.append(count(s, "s", case))
    return " ".join(parts)


def km(x):
    """Расстояние: километры как есть, дальше миллионы и миллиарды."""
    if x >= 1e9:
        return f"{num(x / 1e9, 2)}{NB}млрд{NB}км"
    if x >= 1e6:
        return f"{num(x / 1e6, 1)}{NB}млн{NB}км"
    return f"{num(x)}{NB}км"


def temp(x):
    r = int(round(x))
    return f"{MINUS if r < 0 else ''}{abs(r)}{NB}°C"


def day_month(d, now=None):
    """«15 января»; год добавляется, если до даты больше полугода."""
    s = f"{d.day}{NB}{MONTHS[d.month - 1]}"
    if now is not None and abs((d - now).days) > 183:
        s += f" {d.year}{NB}года"
    return s


def clock(t):
    return f"{t:%H:%M}"


def day_clock(t, now):
    """Момент рядом с «сейчас»: «в 04:03», «вчера в 22:40», «26 декабря в 04:03»."""
    if t.date() == now.date():
        return f"в{NB}{clock(t)}"
    if t.date() == now.date() - dt.timedelta(days=1):
        return f"вчера в{NB}{clock(t)}"
    return f"{day_month(t)} в{NB}{clock(t)}"
