"""Репозиторий как память. Внутри GitHub Actions — git, на своей машине ничего не делает."""
import json
import os
import subprocess
import time
import urllib.request

from .base import ROOT

IN_ACTIONS = os.environ.get("GITHUB_ACTIONS") == "true"


def git(*args, check=False):
    r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, timeout=180)
    if check and r.returncode:
        raise RuntimeError(f"git {args[0]}: {r.stderr.strip()[-200:]}")
    return r


def head():
    return git("rev-parse", "HEAD").stdout.strip()


def save(message):
    """Кладёт журналы в репозиторий. До пяти попыток, чужие коммиты не теряются."""
    if not IN_ACTIONS:
        return False
    git("config", "user.name", "tem-vremenem")
    git("config", "user.email", "tem-vremenem@users.noreply.github.com")
    for d in ("data", "docs"):
        if os.path.isdir(os.path.join(ROOT, d)):
            git("add", "-A", d)
    if git("diff", "--cached", "--quiet").returncode:
        git("commit", "-m", message, check=True)
    for attempt in range(5):
        if git("pull", "--rebase").returncode == 0 and git("push").returncode == 0:
            return True
        git("rebase", "--abort")
        time.sleep(4 * (attempt + 1))
    print("журналы не ушли в репозиторий, попробую в следующий раз", flush=True)
    return False


def pull():
    if IN_ACTIONS:
        r = git("pull", "--rebase")
        if r.returncode:
            git("rebase", "--abort")
            print("git pull не прошёл, работаю на прежней версии", flush=True)


def dispatch(mode="auto"):
    """Ставит в очередь следующий запуск. Он ждёт, пока закончится или упадёт этот."""
    token, repo = os.environ.get("GH_TOKEN"), os.environ.get("GITHUB_REPOSITORY")
    if not (IN_ACTIONS and token and repo):
        return False
    req = urllib.request.Request(
        f"https://api.github.com/repos/{repo}/actions/workflows/air.yml/dispatches",
        data=json.dumps({"ref": "main", "inputs": {"mode": mode}}).encode(),
        headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                 "User-Agent": "tem-vremenem"},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status in (200, 204)
    except Exception as e:  # noqa: BLE001
        print("дублёр не поставлен:", type(e).__name__, flush=True)
        return False
