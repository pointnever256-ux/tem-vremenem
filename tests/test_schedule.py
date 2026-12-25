"""Штатный режим: когда бы ни пришёл запуск, выпуск в сутки один. Без сети."""
import datetime as dt
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import air, base  # noqa: E402

clock = [None]
done, slept = set(), []


def run_at(s, already=()):
    """Что сделает запуск, пришедший в этот момент по Москве."""
    clock[0] = base.parse_msk(s)
    done.clear()
    done.update(already)
    slept.clear()
    out = []
    air.utcnow = lambda: clock[0].astimezone(base.UTC)
    air.msk = lambda when=None: (when or clock[0]).astimezone(base.TZ)
    air.closed_slots = lambda: set(done)
    air.run_issue = lambda t: out.append(air.slot_id(t))
    air.repo.pull = air.fix = lambda: None
    air.say = lambda *a: None

    def sleep(sec):
        slept.append(sec)
        clock[0] += dt.timedelta(seconds=sec)

    air.time.sleep = sleep
    air.regular()
    return out[0] if out else None, round(sum(slept) / 60)


cases = [
    ("2026-12-25T14:37", (), None, 0),                       # эфир дня запуска закончился, рано
    ("2026-12-25T17:37", (), None, 0),                       # ещё слишком рано ждать
    ("2026-12-25T17:52", (), "2026-12-25T23:00", 304),       # пришёл вечером один раз и дождался
    ("2026-12-25T21:37", (), "2026-12-25T23:00", 79),        # ждёт слот
    ("2026-12-25T22:59", (), "2026-12-25T23:00", 0),         # как раз
    ("2026-12-26T01:40", (), "2026-12-25T23:00", 0),         # опоздал на часы, но слот открыт
    ("2026-12-26T01:40", ("2026-12-25T23:00",), None, 0),    # уже вышло
    ("2026-12-26T02:30", (), None, 0),                       # слот закрыт, задним числом не выпускаем
    ("2026-12-26T22:07", ("2026-12-25T23:00",), "2026-12-26T23:00", 49),
]
for when, already, want, wait in cases:
    got, waited = run_at(when, already)
    assert got == want and waited == wait, (when, got, waited)
    print(f"{when[5:].replace('T', ' ')}  ->  {got or 'ничего'}, ожидание {waited} мин")
print("расписание сходится")
