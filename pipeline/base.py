"""Пути, настройки, время, журналы. Состояние проекта хранится в самом репозитории."""
import datetime as dt
import json
import os
from zoneinfo import ZoneInfo

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UTC = dt.timezone.utc


def path(*parts):
    return os.path.join(ROOT, *parts)


def load_yaml(*parts):
    with open(path(*parts), encoding="utf-8") as f:
        return yaml.safe_load(f)


def read_text(*parts):
    with open(path(*parts), encoding="utf-8") as f:
        return f.read()


SETTINGS = load_yaml("config", "settings.yaml")
HERE = load_yaml("config", "here.yaml")
PLACES = load_yaml("config", "places.yaml")
SEISMIC = load_yaml("config", "seismic_ru.yaml")
CHANNEL = read_text("config", "channel.txt").strip()
TZ = ZoneInfo(HERE["timezone"])

PUBLISHED = "data/published.jsonl"
REJECTED = "data/rejected.jsonl"
RUNS = "data/runs.jsonl"
SPEND = "data/spend.jsonl"


def utcnow():
    return dt.datetime.now(UTC)


def msk(when=None):
    return (when or utcnow()).astimezone(TZ)


def iso(when):
    return when.astimezone(UTC).isoformat(timespec="seconds")


def parse_msk(s):
    """«2026-12-25T04:00» по московскому времени."""
    return dt.datetime.fromisoformat(s).replace(tzinfo=TZ)


def append(rel, row):
    p = path(rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def rows(rel):
    p = path(rel)
    if not os.path.exists(p):
        return []
    with open(p, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def write_json(rel, obj):
    p = path(rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
