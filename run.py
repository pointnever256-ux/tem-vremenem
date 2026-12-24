#!/usr/bin/env python3
"""Единая точка входа для GitHub Actions.

Режим приходит из переменной MODE (ручной запуск) или из файла
trigger/mode.txt (запуск коммитом). По расписанию режим всегда auto.
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))


def trigger_mode():
    path = os.path.join(ROOT, "trigger", "mode.txt")
    if not os.path.exists(path):
        return "auto"
    with open(path, encoding="utf-8") as f:
        words = f.read().split()
    return words[0] if words else "auto"


def main():
    mode = (os.environ.get("MODE") or "auto").strip() or "auto"
    event = os.environ.get("EVENT", "")
    if mode == "auto" and event == "push":
        mode = trigger_mode()
    print(f"режим: {mode}, событие: {event}", flush=True)

    if mode == "preflight":
        return subprocess.call([sys.executable, os.path.join(ROOT, "preflight", "preflight.py")])

    air = os.path.join(ROOT, "pipeline", "air.py")
    if os.path.exists(air):
        return subprocess.call([sys.executable, air, mode])

    print("пайплайн ещё не собран, выхожу")
    return 0


if __name__ == "__main__":
    sys.exit(main())
