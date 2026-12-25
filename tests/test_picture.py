"""Рисунки: каждый вид факта рисуется, пост выходит с рисунком, без рисунка выходит текст. Без сети."""
import datetime as dt
import glob
import json
import os
import shutil
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from pipeline import base, draw, picture, publish  # noqa: E402

at = dt.datetime(2026, 12, 25, 9, 0, tzinfo=dt.timezone.utc)
facts = json.load(open(sorted(glob.glob(os.path.join(ROOT, "data/candidates/*.json")))[-1], encoding="utf-8"))["facts"]


def line(f):
    out = f["line"]
    for k, v in f["values"].items():
        out = out.replace("{" + k + "}", v)
    return out


here = [f for f in facts if f["side"] == "here"]
n = 0
for i, f in enumerate(x for x in facts if x["side"] == "there"):
    h = here[i % len(here)]
    im = draw.sheet(f["id"], f["place"], line(f), h["id"], line(h), f["basis"] or {}, at, (10, -30, -3)[i % 3], "т")
    assert im.shape == (1350, 1080, 3) and 25 < im.mean() < 215 and im.std() > 8, f["id"]
    n += 1
print("видов фактов нарисовано:", n)

# во временной копии журналов
tmp = tempfile.mkdtemp()
shutil.copytree(os.path.join(ROOT, "data"), os.path.join(tmp, "data"))
real, base.ROOT = base.ROOT, tmp
sent = []
publish.time.sleep = lambda s: None
publish.api = lambda method, **p: sent.append((method, p)) or {"message_id": 900}
publish.upload = lambda method, name, data, **p: sent.append((method, p, len(data))) or {"message_id": 901}
assert publish.send("Там. x", "x", b"\xff\xd8jpg") == (901, True) and sent[-1][0] == "sendPhoto"
assert publish.send("Там. x", "x") == (900, False) and sent[-1][0] == "sendMessage"


def refuse(method, name, data, **p):
    e = publish.TelegramError("sendPhoto: HTTP 400")
    e.code, e.wait = 400, None
    raise e


ok, publish.upload = publish.upload, refuse
assert publish.send("Там. x", "x", b"\xff\xd8jpg") == (900, False), "без рисунка должен выйти текст"
publish.upload = ok

s = base.SETTINGS["telegram"]
assert picture.dress() == 0, "выключено — значит выключено"
s["pictures"] = s["dress_published"] = True
log = os.path.join(tmp, "data", "pictures.jsonl")
if os.path.exists(log):
    os.remove(log)  # в копии: как будто рисунков ещё нет
total = sum(1 for r in base.rows(base.PUBLISHED) if not picture.has(r["message_id"]))
assert total
sent.clear()
assert picture.dress() == total and len(sent) == total and picture.dress() == 0
for method, p, size in sent:
    m = p["media"]
    assert method == "editMessageMedia" and len(m["caption"]) < 1024 and size > 50000, (method, size)
print("рисунков добавлено к вышедшим постам:", total, "| один лист весит", sent[0][2] // 1024, "КБ")
base.ROOT = real
print("рисунки сходятся")
