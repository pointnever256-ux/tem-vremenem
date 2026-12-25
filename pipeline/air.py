#!/usr/bin/env python3
"""Эфир. Один выпуск проходит семь этапов, здесь они стоят подряд.

Режимы:
  auto             день запуска — цикл по слотам, потом один выпуск в 23:00
  issue <слот>     один выпуск в заданный слот (вызывается циклом)
  once             один выпуск прямо сейчас
  dry [N]          N выпусков подряд без публикации, результат в data/dry/
  setup            описание канала и закреп
  stats            статистика и отчёт
"""
import datetime as dt
import os
import re
import subprocess
import sys
import time
import zlib

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pipeline import base, correct, edit, misfit, model, picture, publish, repo, verify, write  # noqa: E402
from pipeline.base import PUBLISHED, REJECTED, RUNS, SETTINGS, append, iso, msk, parse_msk, rows, utcnow  # noqa: E402
from pipeline.collect import collect  # noqa: E402
from pipeline.derive import derive  # noqa: E402

JOB_LIMIT = 335 * 60  # job живёт 350 минут, уходим раньше сами
DONE = ("published", "skipped")


def say(*a):
    print(f"[{msk():%H:%M:%S}]", *a, flush=True)


def slot_id(t):
    return f"{t.astimezone(base.TZ):%Y-%m-%dT%H:%M}"


# --- один выпуск -----------------------------------------------------------

def open_facts(facts, recent):
    """Уровень 3 модерации заранее: что уже было за пять выпусков, писателю не показываем."""
    last = recent[-SETTINGS["repeat_window"]:]
    told = {r["there_id"] for r in recent[-SETTINGS["fact_window"]:]}  # сам факт молчит дольше, чем место
    places, metrics = {r["there_place"] for r in last}, {r["there_metric"] for r in last}
    here_metrics = {r["here_metric"] for r in last}
    rubric = recent[-1]["rubric"] if recent else None  # рубрика не повторяется два выпуска подряд
    there = [f for f in facts if f["side"] == "there" and f["id"] not in told and f["place"] not in places
             and f["metric"] not in metrics and f["rubric"] != rubric]
    here = [f for f in facts if f["side"] == "here" and f["metric"] not in here_metrics]
    return there, here


def choose(facts, recent, slot, log):
    """Этапы 3–5: писатель, проверка, редактор. До трёх заходов, до шести вызовов."""
    there, here = open_facts(facts, recent)
    log["open"] = {"there": len(there), "here": len(here)}
    if not there or not here:
        return None, "не осталось фактов «там» или «здесь»"
    by_id = {f["id"]: f for f in facts}
    shown = [dict(zip(("there", "here"), correct.text_of(r))) for r in recent[-6:]]
    tail = [r.get("junction") for r in recent[-2:]]
    same = tail[0] if len(tail) == 2 and tail[0] == tail[1] else None  # два одинаковых стыка подряд
    # Первый заход — без рубрик двух последних выпусков, чтобы эфир не качался между двумя темами.
    # Слот рассвета — исключение, ему открыто всё.
    lately = {r["rubric"] for r in recent[-2:]}
    if any(f["id"] == "here_sunrise_now" for f in here):
        lately = set()
    notes, calls, burnt = [], 0, set()
    limit = SETTINGS["model"]["max_calls_per_issue"]

    def refuse(p, stage, code, reason):
        log["refused"].append({
            "at": iso(utcnow()), "slot": slot, "stage": stage, "code": code, "reason": reason,
            "there": p.get("there"), "here": p.get("here"),
            "there_id": p.get("there_id"), "here_id": p.get("here_id"),
        })

    for turn in range(3):
        if calls + 1 > limit:
            break
        t_open = [f for f in there if f["id"] not in burnt]
        if not t_open:
            return None, "факты «там» закончились"
        if turn == 0:
            rare = [f for f in t_open if f["rubric"] not in lately]
            t_open = rare if len({f["rubric"] for f in rare}) > 1 else t_open
        calls += 1
        try:
            pairs, left = write.write(t_open, here, shown, msk(), slot, notes, same)
        except model.ModelError as e:
            log["errors"].append(f"писатель: {e}")
            continue
        log["drafts"] += len(pairs)
        log["left"].append(left)
        good = []
        for p in pairs:
            try:
                good.append(verify.check_pair(p, by_id, recent))
            except verify.Reject as e:
                refuse(p, "скрипт", e.code, e.reason)
                notes.append(f"Там. {p['there']} Здесь. {p['here']} — {e.reason}.")
                say("скрипт:", e.code, "|", p["there"], "|", p["here"])
        if not good:
            continue
        if calls + 1 > limit:
            break
        calls += 1
        try:
            choice, verdicts, why = edit.edit(good, by_id, shown, slot)
        except model.ModelError as e:
            log["errors"].append(f"редактор: {e}")
            continue
        for n, p in enumerate(good, 1):
            v = verdicts.get(n, {})
            if n == choice:
                continue
            bad = v.get("verdict") == "брак"
            kind = v.get("defect") if v.get("defect") not in (None, "нет") else "брак"
            refuse(p, "редактор", kind if bad else "не выбрана", v.get("reason") or why)
            if bad:
                notes.append(f"Там. {p['there_tpl']} Здесь. {p['here_tpl']} — {v.get('reason')}")
                burnt.add(p["there_id"])
            say("редактор:", "брак" if bad else "не выбрана", "|", p["there"], "|", p["here"], "|", v.get("reason"))
        if choice:
            p = good[choice - 1]
            p["between"] = verdicts.get(choice, {}).get("between")
            p["why"] = why
            log["calls"] = calls
            return p, why
    log["calls"] = calls
    return None, "ни одна пара не прошла проверку"


def new_log(slot, mode):
    return {
        "slot": slot, "mode": mode, "started": iso(utcnow()),
        "github_run": os.environ.get("GITHUB_RUN_ID"), "event": os.environ.get("EVENT"),
        "errors": [], "refused": [], "left": [], "drafts": 0, "calls": 0,
    }


def gather(slot, log, folder="data/candidates"):
    now = utcnow()
    raw, status = collect(now)
    facts, dropped = derive(raw, now)
    failed = {k: v for k, v in status.items() if v != "ok"}
    log["sources"] = {"ok": len(status) - len(failed), "total": len(status), "failed": failed}
    log["candidates"] = {
        "there": sum(f["side"] == "there" for f in facts),
        "here": sum(f["side"] == "here" for f in facts),
    }
    base.write_json(f"{folder}/{slot.replace(':', '')}.json",
                    {"slot": slot, "at": iso(now), "sources": status, "dropped": dropped, "facts": facts})
    say(f"источники {log['sources']['ok']} из {log['sources']['total']}, фактов", log["candidates"])
    return raw, facts


def finish(log, outcome, reason=None, **extra):
    refused = log.pop("refused")
    for r in refused:
        append(REJECTED, r)
    spend = [r for r in rows(base.SPEND) if r["slot"] == log["slot"] and r["at"] >= log["started"]]
    log.update(
        outcome=outcome, reason=reason, refused=len(refused), finished=iso(utcnow()),
        tokens={"in": sum(r["in"] for r in spend), "out": sum(r["out"] for r in spend)},
        usd=round(sum(r["usd"] for r in spend), 5), **extra,
    )
    append(RUNS, log)
    say("итог:", outcome, reason or "", extra.get("link", ""))


def quiet_since(recent):
    """Сколько секунд прошло с прошлого выпуска — по журналу и по самому каналу."""
    issued = {r["message_id"] for r in recent}
    times = [dt.datetime.fromisoformat(r["at"]) for r in recent]
    for p in publish.safe_page() or []:
        if p["at"] and p["text"].startswith(("Там", "Не вышло")) and p["id"] not in issued:
            times.append(p["at"])
    return (utcnow() - max(times)).total_seconds() if times else 1e9


def misfit_issue(slot, at, days):
    """Рубрика «не вышло». Если показать нечего, слот отдаётся обычному выпуску."""
    log = new_log(slot, "misfit")
    try:
        m = misfit.compose(slot, days)
    except (model.ModelError, model.BudgetError) as e:
        say("«не вышло» не собралась:", e)
        return False
    if not m:
        say("для «не вышло» мало брака")
        return False
    if at and at > utcnow():
        time.sleep(max(0, (at - utcnow()).total_seconds()))
        m["text"] = re.sub(r"не вышло · \d\d\.\d\d, \d\d:\d\d", f"не вышло · {msk():%d.%m, %H:%M}", m["text"])
    recent = rows(PUBLISHED)
    if quiet_since(recent) < SETTINGS["min_gap_minutes"] * 60 - 60:
        finish(log, "skipped", "с прошлого выпуска не прошло тридцати минут")
        return True
    drawn = {"slot": m["of"]["slot"], "there_id": m["of"]["there_id"], "here_id": m["of"]["here_id"],
             "there": m["there"], "here": m["here"]}
    sheet = picture.make(drawn, base.parse_msk(drawn["slot"]), struck=True) if picture.on() else None
    try:
        mid, with_sheet = misfit.send(m, sheet)
    except publish.TelegramError as e:
        finish(log, "failed", str(e))
        return True
    append(PUBLISHED, {
        "n": len(recent) + 1, "slot": slot, "at": iso(utcnow()), "message_id": mid, "link": publish.link(mid),
        "rubric": "не вышло", "there": m["there"], "here": m["here"], "reason": m["reason"],
        "there_id": None, "there_place": None, "there_metric": None, "here_id": None, "here_metric": None,
        "occasion": None, "junction": None, "shows": m["of"], "text": m["text"], "refused": m["refused"], "written": m["written"],
        "sources": [{"side": "журнал", "name": "журнал брака", "kind": "журнал", "link": misfit.JOURNAL}],
        "github_run": os.environ.get("GITHUB_RUN_ID"),
    })
    if with_sheet:
        picture.keep({**drawn, "slot": slot}, mid, sheet, "вышел с постом")
    finish(log, "published", None, message_id=mid, link=publish.link(mid))
    return True


def issue(slot, at=None, mode="issue"):
    """Полный выпуск. at — момент публикации: ждём его, чтобы время в посте было ровным."""
    if slot in closed_slots():
        say("слот уже отработан:", slot)
        return 0
    days = misfit.due(slot)
    if days and misfit_issue(slot, at, days):
        return 0
    log = new_log(slot, mode)
    say("слот", slot, "проверок в автотесте:", verify.selftest())
    if picture.on():
        picture.make({"slot": slot, "there_id": "x", "there": "5", "here_id": "x", "here": "1"}, utcnow(), {})  # прогрев
    try:
        raw, facts = gather(slot, log)
        if at and at > utcnow():
            # Что перестанет быть правдой к минуте выхода, писателю не предлагаем.
            later = {f["id"] for f in derive(raw, at)[0]}
            facts = [f for f in facts if f["id"] in later]
        recent = [r for r in rows(PUBLISHED) if r["rubric"] != "не вышло"]
        pair, why = choose(facts, recent, slot, log)
    except model.BudgetError as e:
        finish(log, "skipped", str(e))
        return 0
    if not pair:
        finish(log, "skipped", why)
        return 0

    if at and at > utcnow():
        time.sleep(max(0, (at - utcnow()).total_seconds()))

    # Время идёт: «до рассвета» пересчитывается на момент отправки.
    now = utcnow()
    facts, _ = derive(raw, now)
    by_id = {f["id"]: f for f in facts}
    t, h = by_id.get(pair["there_id"]), by_id.get(pair["here_id"])
    if not t or not h:
        finish(log, "skipped", "факт устарел, пока собирался выпуск")
        return 0
    try:
        pair["there"] = verify.check_line(pair["there_tpl"], t, "there")
        pair["here"] = verify.check_line(pair["here_tpl"], h, "here")
    except verify.Reject as e:
        finish(log, "skipped", f"после пересчёта: {e.reason}")
        return 0

    # Последний взгляд на сам канал: не вышло ли что-то меньше получаса назад.
    everything = rows(PUBLISHED)
    if quiet_since(everything) < SETTINGS["min_gap_minutes"] * 60 - 60:
        finish(log, "skipped", "с прошлого выпуска не прошло тридцати минут")
        return 0

    at_msk = msk()
    text = publish.compose(pair, t["rubric"], at_msk, t["link"], h["link"])
    drawn = {"slot": slot, "there_id": t["id"], "there_place": t["place"], "there": pair["there"], "here_id": h["id"],
             "here": pair["here"]}
    sheet = picture.make(drawn, now, t["basis"]) if picture.on() else None
    try:
        mid, with_sheet = publish.send(text, pair["there"][:40], sheet)
    except publish.TelegramError as e:
        finish(log, "failed", str(e))
        return 0
    append(PUBLISHED, {
        "n": len(everything) + 1, "slot": slot, "at": iso(utcnow()), "message_id": mid, "link": publish.link(mid),
        "rubric": t["rubric"], "there": pair["there"], "here": pair["here"],
        "there_tpl": pair["there_tpl"], "here_tpl": pair["here_tpl"],
        "there_id": t["id"], "there_place": t["place"], "there_metric": t["metric"],
        "here_id": h["id"], "here_metric": h["metric"],
        "occasion": pair["occasion"], "junction": pair["junction"], "between": pair.get("between"),
        "editor": pair.get("why"),
        "sources": [{"side": "там", "name": t["source"], "kind": t["kind"], "link": t["link"]},
                    {"side": "здесь", "name": h["source"], "kind": h["kind"], "link": h["link"]}],
        "github_run": os.environ.get("GITHUB_RUN_ID"),
    })
    if with_sheet:
        picture.keep(drawn, mid, sheet, "вышел с постом")
    finish(log, "published", None, message_id=mid, link=publish.link(mid))
    return 0


def dry(n):
    """Несколько выпусков подряд без публикации: смотрим, как звучит."""
    stamp = f"{msk():%Y-%m-%dT%H%M}"
    out, recent = [], [r for r in rows(PUBLISHED) if r["rubric"] != "не вышло"]
    log = new_log(f"dry-{stamp}", "dry")
    say("автотест:", verify.selftest())
    raw, facts = gather(f"dry-{stamp}", log, "data/dry")
    for k in range(n):
        one = new_log(f"dry-{stamp}", "dry")
        try:
            pair, why = choose(facts, recent, f"dry-{stamp}", one)
        except model.BudgetError as e:
            say(e)
            break
        by_id = {f["id"]: f for f in facts}
        if pair:
            t, h = by_id[pair["there_id"]], by_id[pair["here_id"]]
            say(f"{k + 1}. Там. {pair['there']} Здесь. {pair['here']}")
            recent = recent + [{**pair, "rubric": t["rubric"], "there_place": t["place"], "there_metric": t["metric"],
                                "here_metric": h["metric"], "message_id": None, "at": iso(utcnow())}]
        else:
            say(f"{k + 1}. пусто:", why)
        out.append({"pair": pair, "why": why, "refused": one["refused"], "left": one["left"],
                    "errors": one["errors"], "calls": one["calls"]})
        base.write_json(f"data/dry/result-{stamp}.json", out)
    say("потрачено сегодня, долларов:", round(model.spent_today(), 4))
    return 0


# --- расписание ------------------------------------------------------------

def launch_slots():
    """Слоты дня запуска. Если слот пропущен, через полчаса открывается ещё один:
    это новый выпуск на новых данных, а не досылка старого."""
    c = SETTINGS["launch"]
    t, end = parse_msk(c["first_slot"]), parse_msk(c["until"])
    out = []
    while t <= end:
        out.append(t)
        t += dt.timedelta(minutes=c["interval_minutes"])
    lost = {r["slot"] for r in rows(RUNS) if r["outcome"] != "published"}
    half = dt.timedelta(minutes=SETTINGS["min_gap_minutes"])
    if c["interval_minutes"] >= 2 * SETTINGS["min_gap_minutes"]:
        out += [t + half for t in out if slot_id(t) in lost and t + half < end]
    return sorted(out)


def closed_slots():
    """Слот закрыт, если выпуск вышел, пропущен или дважды сломался."""
    fails, done = {}, set()
    for r in rows(RUNS):
        if r["outcome"] in DONE:
            done.add(r["slot"])
        else:
            fails[r["slot"]] = fails.get(r["slot"], 0) + 1
    return done | {s for s, n in fails.items() if n >= 2}


def pending_slot():
    """Ближайший незакрытый слот дня запуска. Слот открыт ещё двадцать минут после начала."""
    done = closed_slots()
    for t in launch_slots():
        if slot_id(t) not in done and utcnow() < t + dt.timedelta(minutes=20):
            return t
    return None


def run_issue(t):
    env = dict(os.environ, AIR_AT=iso(t))
    why = None
    try:
        r = subprocess.run([sys.executable, os.path.abspath(__file__), "issue", slot_id(t)], env=env, timeout=1500)
        if r.returncode:
            why = f"скрипт упал, код {r.returncode}"
    except subprocess.TimeoutExpired:
        why = "выпуск завис и снят"
    if why:
        say(why, slot_id(t))
        append(RUNS, {"slot": slot_id(t), "mode": "issue", "outcome": "failed", "reason": why,
                      "finished": iso(utcnow()), "github_run": os.environ.get("GITHUB_RUN_ID")})
        time.sleep(20)
    count()
    repo.save(f"эфир: слот {slot_id(t)}")


def count(*args):
    """Статистика после каждого выпуска. Её сбой выпуску не мешает."""
    try:
        subprocess.run([sys.executable, os.path.abspath(__file__), "stats", *args], timeout=300)
    except Exception as e:  # noqa: BLE001
        say("статистика не посчитана:", type(e).__name__)


def maybe_freeze():
    """В 13:30 цифры аудитории фиксируются как есть."""
    at = SETTINGS["launch"].get("freeze_at")
    if at and utcnow() >= parse_msk(at) and not os.path.exists(base.path("docs/stats-frozen.json")):
        count("freeze")
        repo.save("статистика зафиксирована")


def fix():
    """Вносит исправления, если человек их записал."""
    try:
        if correct.apply():
            count()
            repo.save("исправление вышедшего выпуска")
    except Exception as e:  # noqa: BLE001
        say("исправление не внесено:", type(e).__name__, str(e)[:160])
    try:
        if picture.dress():
            repo.save("рисунки к вышедшим выпускам")
    except Exception as e:  # noqa: BLE001
        say("рисунок к посту не добавлен:", type(e).__name__, str(e)[:160])
        repo.save("рисунки к вышедшим выпускам")
    if os.path.exists(base.path("data/channel.json")) and base.load_yaml("data", "channel.json").get("texts") != texts():
        try:
            setup()
        except Exception as e:  # noqa: BLE001
            say("описание и закреп не обновлены:", type(e).__name__, str(e)[:160])
    avatar = SETTINGS["telegram"].get("avatar")
    state = base.load_yaml("data", "channel.json") if os.path.exists(base.path("data/channel.json")) else {}
    if avatar and state.get("avatar") != avatar:
        try:
            publish.set_photo(base.path(avatar))
            state["avatar"] = avatar
            base.write_json("data/channel.json", state)
            repo.save("канал: аватар")
        except (publish.TelegramError, OSError) as e:
            say("аватар не поставлен:", e)


def loop():
    """День запуска: один job ждёт слоты и выпускает. После каждого слота берёт свежий код."""
    t0 = float(os.environ.setdefault("AIR_T0", str(time.time())))
    if not os.environ.get("AIR_STANDBY"):
        os.environ["AIR_STANDBY"] = "1"
        say("дублёр в очереди:", repo.dispatch("auto"))
    if not os.path.exists(base.path("data/channel.json")):
        try:
            setup()
        except Exception as e:  # noqa: BLE001
            say("закреп не поставлен:", type(e).__name__, e)
    fix()
    lead = dt.timedelta(minutes=SETTINGS["lead_minutes"])
    t = pending_slot()
    if t is None:
        say("слотов дня запуска больше нет")
        return 0
    if (t - utcnow()).total_seconds() + 900 > JOB_LIMIT - (time.time() - t0):
        say("время job заканчивается, дальше дублёр")
        return 0
    say("жду слот", slot_id(t))
    seen, tick = repo.head(), 0
    while utcnow() < t - lead:
        time.sleep(min(30, max(1, (t - lead - utcnow()).total_seconds())))
        maybe_freeze()
        tick += 1
        if tick % 8 == 0:
            repo.pull()
            if repo.head() != seen:
                os.execv(sys.executable, [sys.executable, os.path.abspath(__file__), "loop"])
    repo.pull()
    run_issue(t)
    os.execv(sys.executable, [sys.executable, os.path.abspath(__file__), "loop"])


def regular():
    """Штатный режим: один выпуск в 23:00. Запуск раньше времени ждёт, опоздавший выходит сразу."""
    c = SETTINGS["regular"]
    hh, mm = map(int, c["time"].split(":"))
    now = msk()
    for day in (now.date() - dt.timedelta(days=1), now.date()):
        t = dt.datetime(day.year, day.month, day.day, hh, mm, tzinfo=base.TZ)
        if t < parse_msk(SETTINGS["launch"]["until"]):
            continue
        early, late = t - dt.timedelta(minutes=c["wait_minutes"]), t + dt.timedelta(minutes=c["grace_minutes"])
        if early <= now <= late and slot_id(t) not in closed_slots():
            lead = t - dt.timedelta(minutes=SETTINGS["lead_minutes"])
            if utcnow() < lead:
                say("жду слот", slot_id(t))
                time.sleep((lead - utcnow()).total_seconds())
                repo.pull()
            run_issue(t)
            return 0
    fix()
    say("слот не открыт, выхожу")
    return 0


def texts():
    """Метка текста описания и закрепа: изменился файл — изменится и канал."""
    return zlib.crc32((base.read_text("editorial", "about.txt") + base.read_text("editorial", "pinned.html")).encode())


def setup():
    """Описание канала и закреп «Как это устроено»."""
    about = base.read_text("editorial", "about.txt").strip()
    pinned = base.read_text("editorial", "pinned.html").strip()
    state = {}
    if os.path.exists(base.path("data/channel.json")):
        state = base.load_yaml("data", "channel.json") or {}
    try:
        publish.api("setChatDescription", chat_id=base.CHANNEL, description=about)
        say("описание поставлено")
    except publish.TelegramError as e:
        say("описание:", e)
    if state.get("pinned_id"):
        try:
            publish.api("editMessageText", chat_id=base.CHANNEL, message_id=state["pinned_id"], text=pinned,
                        parse_mode="HTML", link_preview_options={"is_disabled": True})
            say("закреп обновлён")
        except publish.TelegramError as e:
            say("закреп:", e)
    else:
        mid, _ = publish.send(pinned, "Как это устроено")
        state["pinned_id"] = mid
        base.write_json("data/channel.json", state)
        publish.api("pinChatMessage", chat_id=base.CHANNEL, message_id=mid, disable_notification=True)
        say("закреп поставлен:", publish.link(mid))
    state["about"], state["at"], state["texts"] = about, iso(utcnow()), texts()
    base.write_json("data/channel.json", state)
    repo.save("канал: описание и закреп")
    return 0


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "auto"
    args = sys.argv[2:]
    if mode == "auto":
        until = parse_msk(SETTINGS["launch"]["until"]) + dt.timedelta(minutes=20)
        mode = "loop" if utcnow() < until and pending_slot() else "regular"
    if mode == "loop":
        return loop()
    if mode == "regular":
        return regular()
    if mode == "issue":
        at = os.environ.get("AIR_AT")
        return issue(args[0], dt.datetime.fromisoformat(at) if at else None)
    if mode == "once":
        return issue(slot_id(msk()), mode="once")
    if mode == "dry":
        return dry(int(args[0]) if args and args[0].isdigit() else 3)
    if mode == "setup":
        return setup()
    if mode in ("stats", "report"):
        from pipeline import stats

        return stats.main()
    say("неизвестный режим:", mode)
    return 1


if __name__ == "__main__":
    sys.exit(main())
