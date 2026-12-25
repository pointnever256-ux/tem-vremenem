"""Весь путь выпуска без сети: подставные источники, модель и Telegram.

Запускать на копии репозитория: python3 tests/test_air.py /tmp/копия
"""
import datetime as dt
import os
import shutil
import sys

SRC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DST = sys.argv[1] if len(sys.argv) > 1 else "/tmp/tem-vremenem-test"
shutil.rmtree(DST, ignore_errors=True)
shutil.copytree(SRC, DST, ignore=shutil.ignore_patterns(".git", "data", "docs", "__pycache__"))
sys.path.insert(0, DST)
sys.path.insert(0, os.path.join(DST, "tests"))
os.chdir(DST)

import fake  # noqa: E402

from pipeline import air, base, model, publish  # noqa: E402

UTC = dt.timezone.utc
fake.install()
sent, calls, answers = [], [], []


def api(method, **p):
    if method == "sendMessage":
        sent.append(p["text"])
        return {"message_id": 10 + len(sent)}
    return True


def call(role, system, user, schema, effort, slot):
    calls.append(role)
    a = answers.pop(0)
    if isinstance(a, Exception):
        raise a
    return a


publish.api, publish.page, model.call = api, lambda: [], call


def pair(t, h, there, here):
    return {"there_id": t, "here_id": h, "there": there, "here": here, "occasion": "ожидание", "junction": "эхо"}


def verdict(n, choice, bad=()):
    return {"pairs": [{"number": i, "outside_data": "", "between": "", "language": "",
                       "verdict": "брак" if i in bad else "годится",
                       "defect": "случайная пара" if i in bad else "нет", "reason": "проверка"} for i in range(1, n + 1)],
            "choice": choice, "why": "проверка"}


ok1 = pair("north_pole", "here_wind", "Северный полюс. До рассвета {north_pole_left}.", "Ветер {wind}.")
ok2 = pair("pioneer10_silence", "here_temp", "Там. До {pioneer10} {pioneer10_km}.", "Здесь. {temp}.")
ok3 = pair("solar_wind", "here_day_gain", "Мимо Земли идёт солнечный ветер, {solar_wind}.", "День длиннее вчерашнего на {day_gain}.")
digit = pair("nemo_wave", "here_temp", "В точке Немо волна 3 метра.", "{temp}.")
alien = pair("nemo_wave", "here_temp", "В точке Немо волна {nemo_wave}, рядом Чили.", "{temp}.")

# 1. обычный выпуск: одна пара с цифрой отсеяна, редактор выбрал вторую из оставшихся
answers[:] = [{"pairs": [digit, ok1, ok2], "left": "x"}, verdict(2, 2)]
air.issue("2026-12-25T03:00")
r = base.rows(base.RUNS)[-1]
assert r["outcome"] == "published" and r["calls"] == 2 and r["refused"] == 2, r
assert sent[-1].startswith("Там. До «Пионера-10»") and "источники: <a href=" in sent[-1], sent[-1]
print(sent[-1], "\n")

# 2. тот же слот второй раз не выходит
n = len(sent)
air.issue("2026-12-25T03:00")
assert len(sent) == n

# 3. меньше получаса с прошлого — пропуск
answers[:] = [{"pairs": [ok1, ok3, digit], "left": "x"}, verdict(2, 1)]
air.issue("2026-12-25T03:10")
assert base.rows(base.RUNS)[-1]["outcome"] == "skipped" and len(sent) == n, base.rows(base.RUNS)[-1]

# 4. три захода без годной пары — пропуск, шесть вызовов
calls.clear()
answers[:] = [{"pairs": [ok1, ok3, alien], "left": "x"}, verdict(2, 0, (1, 2)),
              {"pairs": [digit, digit, alien], "left": "x"},
              {"pairs": [ok3, digit, alien], "left": "x"}, verdict(1, 0, (1,))]
air.issue("2026-12-25T05:00")
r = base.rows(base.RUNS)[-1]
assert r["outcome"] == "skipped" and len(calls) <= 6, r
print("пропуск:", r["reason"], "| вызовов", len(calls), "| отказов", r["refused"])

# 5. модель не отвечает — пропуск без падения
answers[:] = [model.ModelError("HTTP 529")] * 3
air.issue("2026-12-25T06:00")
print("сбой модели:", base.rows(base.RUNS)[-1]["outcome"], base.rows(base.RUNS)[-1]["errors"])

# 6. Telegram не отвечает — сбой записан
rows = base.rows(base.PUBLISHED)
rows[-1]["at"] = "2026-12-24T00:00:00+00:00"
os.remove(base.path(base.PUBLISHED))
for x in rows:
    base.append(base.PUBLISHED, x)


def broken(method, **p):
    e = publish.TelegramError("sendMessage: HTTP 502")
    e.code, e.wait = 502, 0.01
    raise e


publish.api = broken
real_sleep = publish.time.sleep
publish.time.sleep = lambda s: None
answers[:] = [{"pairs": [ok1, ok3, digit], "left": "x"}, verdict(2, 1)]
air.issue("2026-12-25T07:00")
assert base.rows(base.RUNS)[-1]["outcome"] == "failed"
print("сбой Telegram:", base.rows(base.RUNS)[-1]["reason"])

# 6а. с временем выхода: ждём минуту, числа пересчитаны, устаревшие факты не предложены
publish.api = api
soon = base.utcnow() + dt.timedelta(seconds=3)
answers[:] = [{"pairs": [ok3, ok1, digit], "left": "x"}, verdict(2, 1)]
n = len(sent)
shown = []
real_write = air.write.write
air.write.write = lambda there, here, *a: (shown.append((there, here, a)), real_write(there, here, *a))[1]
publish.time.sleep = real_sleep
air.quiet_since, quiet = (lambda recent: 1e9), air.quiet_since
air.issue("2026-12-25T07:30", soon)
air.quiet_since, air.write.write = quiet, real_write
r = base.rows(base.RUNS)[-1]
assert r["outcome"] == "published" and len(sent) == n + 1 and base.utcnow() >= soon, r
later = {f["id"] for f in air.derive(air.collect(soon)[0], soon)[0]}
assert shown and {f["id"] for f in shown[0][0] + shown[0][1]} <= later, "предложен факт, который не доживёт"
print("слот со временем выхода:", sent[-1].splitlines()[0])
rows = base.rows(base.PUBLISHED)
rows[-1]["at"] = "2026-12-24T00:00:00+00:00"
os.remove(base.path(base.PUBLISHED))
for x in rows:
    base.append(base.PUBLISHED, x)

# 7. рубрика «не вышло»: зачёркнутая пара, причина и счёт
publish.api = api
fresh = base.rows(base.PUBLISHED)
answers[:] = [{"number": 1, "reason": "два случайных показания"}]
air.issue("2026-12-25T13:00")
r = base.rows(base.RUNS)[-1]
assert r["outcome"] == "published" and r["mode"] == "misfit", r
assert "<s>Там." in sent[-1] and "{" not in sent[-1], sent[-1]
print("\n" + sent[-1] + "\n")

# 8. исправление вышедшего выпуска
import yaml  # noqa: E402

from pipeline import correct  # noqa: E402

mid = base.rows(base.PUBLISHED)[0]["message_id"]
with open(base.path("editorial/corrections.yaml"), "w", encoding="utf-8") as f:
    yaml.safe_dump([{"message_id": mid, "line": "there", "was": "20,81 млрд км", "now": "20,80 млрд км", "why": "тест"}], f, allow_unicode=True)
edits = []
publish.api = lambda method, **p: edits.append((method, p["text"]))
assert correct.apply() == 1 and correct.apply() == 0
assert "20,80" in edits[0][1] and edits[0][0] == "editMessageText"
assert "20,80" in correct.text_of(base.rows(base.PUBLISHED)[0])[0]
print("исправление внесено один раз")

# 9. расписание: пропущенный слот открывает ещё один через полчаса
slots = [air.slot_id(t) for t in air.launch_slots()]
print("слоты:", " ".join(s[-5:] for s in slots))
assert "2026-12-25T05:30" in slots and "2026-12-25T03:30" not in slots
print("причины брака:", [x["code"] for x in base.rows(base.REJECTED)])
print("всё сходится")
