"""Проверка без сети: python3 tests/test_facts.py"""
import datetime as dt
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fake  # noqa: E402

from pipeline import derive, verify  # noqa: E402
from pipeline.collect import collect  # noqa: E402

UTC = dt.timezone.utc


def facts_at(now):
    fake.install(now)
    raw, status = collect(now)
    bad = {k: v for k, v in status.items() if v != "ok"}
    assert not bad, bad
    return derive.derive(raw, now)


def show(now):
    facts, dropped = facts_at(now)
    print("\n===", now, "там", sum(f["side"] == "there" for f in facts), "здесь", sum(f["side"] == "here" for f in facts))
    for f in facts:
        line = f["line"]
        for k, v in f["values"].items():
            line = line.replace("{" + k + "}", v)
        assert "{" not in line, (f["id"], line)
        print(f"  {f['id']:22} {line}")
    print("  отброшено:", dropped)
    ids = [f["id"] for f in facts]
    assert len(ids) == len(set(ids)), "повтор id"
    slots = [k for f in facts for k in f["values"]]
    clash = {k for k in slots if len({f["values"][k] for f in facts if k in f["values"]}) > 1}
    assert not clash, clash


if __name__ == "__main__":
    print("автотест:", verify.selftest())
    show(dt.datetime(2026, 12, 25, 1, 0, tzinfo=UTC))
    show(dt.datetime(2026, 12, 25, 8, 30, tzinfo=UTC))
