"""Статистика: docs/stats.json и docs/REPORT.md.

Считается по журналам. Аудитория снимается с открытой страницы канала как есть.
Удалённый человеком пост уходит в журнал брака с этапом «человек».
"""
import collections
import datetime as dt
import os
import sys

from . import base, publish
from .base import PUBLISHED, REJECTED, RUNS, SPEND, append, iso, msk, rows, utcnow
from .misfit import overturned

AUDIENCE = "data/audience.jsonl"


def number(s):
    """«1.2K» на странице Telegram → 1200."""
    if not s:
        return None
    s = s.strip().upper().replace(" ", "")
    k = {"K": 1e3, "M": 1e6}.get(s[-1:], 1)
    try:
        return int(float(s.rstrip("KM")) * k)
    except ValueError:
        return None


def audience():
    """Подписчики и просмотры на эту минуту. Одна строка в data/audience.jsonl."""
    snap = {"at": iso(utcnow()), "members": None, "views": {}}
    try:
        snap["members"] = publish.api("getChatMemberCount", chat_id=base.CHANNEL)
    except publish.TelegramError as e:
        snap["error"] = str(e)
    page = publish.safe_page()
    if page is not None:
        ours = {r["message_id"] for r in rows(PUBLISHED)}
        snap["views"] = {str(p["id"]): number(p["views"]) for p in page if p["id"] in ours}
        note_deleted({p["id"] for p in page}, page)
    append(AUDIENCE, snap)
    return snap


def note_deleted(seen, page):
    """Пост был в журнале, а на странице его нет, хотя соседние видны: удалил человек."""
    if not page:
        return
    low = min(seen)
    known = {r.get("message_id") for r in rows(REJECTED) if r["stage"] == "человек"}
    for r in rows(PUBLISHED):
        mid, age = r["message_id"], utcnow() - dt.datetime.fromisoformat(r["at"])
        if mid > low and mid not in seen and mid not in known and age > dt.timedelta(minutes=10):
            append(REJECTED, {
                "at": iso(utcnow()), "slot": r["slot"], "stage": "человек", "code": "удалено",
                "reason": "пост удалён из канала", "there": r["there"], "here": r["here"],
                "there_id": r["there_id"], "here_id": r["here_id"], "message_id": mid,
            })


def build():
    runs, pub, rej, spend = rows(RUNS), rows(PUBLISHED), rows(REJECTED), rows(SPEND)
    count = collections.Counter
    air = [r for r in runs if r.get("mode") in ("issue", "once", "misfit")]
    by_out = count(r["outcome"] for r in air)
    drafts = sum(r.get("drafts", 0) for r in air)
    gone = {r.get("message_id") for r in rej if r["stage"] == "человек"}

    sources = {}
    for r in air:
        failed = (r.get("sources") or {}).get("failed", {})
        for name in candidates_sources(r["slot"]):
            s = sources.setdefault(name, {"asked": 0, "failed": 0, "last_error": None})
            s["asked"] += 1
            if name in failed:
                s["failed"] += 1
                s["last_error"] = failed[name]

    live = [s for s in spend if not s["slot"].startswith("dry")]
    snaps = rows(AUDIENCE)
    last = snaps[-1] if snaps else {}
    views = {k: v for k, v in (last.get("views") or {}).items() if v is not None}
    facts = [r["candidates"]["there"] + r["candidates"]["here"] for r in air if r.get("candidates")]

    return {
        "updated": iso(utcnow()),
        "updated_msk": f"{msk():%d.%m.%Y %H:%M}",
        "issues": {
            "published": len(pub), "deleted_by_human": len(gone), "in_channel": len(pub) - len(gone),
            "skipped": by_out.get("skipped", 0), "failed": by_out.get("failed", 0),
            "from_github_actions": sum(1 for r in pub if r.get("github_run")),
            "first": pub[0]["at"] if pub else None, "last": pub[-1]["at"] if pub else None,
        },
        "funnel": {
            "facts": sum(facts), "facts_per_issue": round(sum(facts) / len(facts), 1) if facts else 0,
            "pairs_written": drafts,
            "refused_by_script": sum(1 for r in rej if r["stage"] == "скрипт"),
            "refused_by_mistake": sum(1 for r in rej if overturned(r)),
            "refused_by_editor": sum(1 for r in rej if r["stage"] == "редактор" and r["code"] != "не выбрана"),
            "passed_but_not_chosen": sum(1 for r in rej if r["code"] == "не выбрана"),
            "deleted_by_human": len(gone),
            "published": len(pub),
        },
        "refusals": {
            "script": dict(count(r["code"] for r in rej if r["stage"] == "скрипт").most_common()),
            "editor": dict(count(r["code"] for r in rej if r["stage"] == "редактор" and r["code"] != "не выбрана").most_common()),
        },
        "rubrics": dict(count(r["rubric"] for r in pub).most_common()),
        "occasions": dict(count(r["occasion"] for r in pub if r.get("occasion")).most_common()),
        "junctions": dict(count(r["junction"] for r in pub if r.get("junction")).most_common()),
        "sources": sources,
        "model": {
            "calls": len(live), "writer": sum(s["role"] == "writer" for s in live),
            "editor": sum(s["role"] == "editor" for s in live),
            "tokens_in": sum(s["in"] for s in live), "tokens_out": sum(s["out"] for s in live),
            "usd": round(sum(s["usd"] for s in live), 4),
            "usd_per_issue": round(sum(s["usd"] for s in live) / len(pub), 4) if pub else None,
            "usd_dry_runs": round(sum(s["usd"] for s in spend) - sum(s["usd"] for s in live), 4),
        },
        "audience": {
            "at": last.get("at"), "members": last.get("members"),
            "views_total": sum(views.values()), "views_by_post": views,
            "views_per_post": round(sum(views.values()) / len(views), 1) if views else None,
        },
    }


def candidates_sources(slot):
    p = base.path("data", "candidates", slot.replace(":", "") + ".json")
    if not os.path.exists(p):
        return []
    import json

    with open(p, encoding="utf-8") as f:
        return list(json.load(f)["sources"])


def main():
    audience()
    s = build()
    base.write_json("docs/stats.json", s)
    if "freeze" in sys.argv:
        base.write_json("docs/stats-frozen.json", s)
    from . import report, strip

    report.write(s)
    strip.write()
    print("статистика:", s["issues"], s["funnel"], flush=True)
    return 0
