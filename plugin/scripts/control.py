"""One user-local channel shared by the tray, launcher and sidebar. No TCP port."""

import json
import os
import re
import secrets
import subprocess
import sys
import time
from pathlib import Path

from engine import LABELS

SIZES = (138, 184, 230, 276, 368)
INBOX = Path.home() / ".mira-paw" / "controls"
ACTIONS = ("show", "hide", "home", "pause", "resume", "status", "resize", "preview", "auto", "language")
HERE = Path(__file__).resolve().parent


def checked(action, value=None):
    if action not in ACTIONS:
        raise ValueError("Unknown control")
    if action == "resize":
        if type(value) is not int or value not in SIZES:
            raise ValueError("Invalid size")
    elif action == "language":
        if value not in ("zh", "en"):
            raise ValueError("Invalid language")
    elif action == "preview":
        if not isinstance(value, str) or value not in LABELS:
            raise ValueError("Unknown animation")
    elif value is not None:
        raise ValueError("Unexpected argument")
    return {"action": action, "value": value}


def inbox():
    INBOX.mkdir(mode=0o700, parents=True, exist_ok=True)
    if INBOX.is_symlink() or INBOX.parent.is_symlink():
        raise RuntimeError("Unexpected link in control directory")


def publish(path, value):
    tmp = path.with_suffix("." + secrets.token_hex(8) + ".tmp")
    with tmp.open("x", encoding="utf-8") as f:
        json.dump(value, f, ensure_ascii=False)
    os.replace(tmp, path)


def language():
    try:
        return "en" if json.loads((INBOX.parent / "language.json").read_bytes()) == "en" else "zh"
    except (OSError, ValueError):
        return "zh"


def save_language(value):
    checked("language", value)
    inbox()
    publish(INBOX.parent / "language.json", value)


def process_controls(handler):
    # Do not replay requests from a previous launch. No paths or executable payloads.
    for item in INBOX.iterdir():
        if not re.fullmatch("[0-9a-f]{24}\\.(?:ask|reply|[0-9a-f]{16}\\.tmp)", item.name):
            continue
        try:
            if item.is_symlink() or not item.is_file():
                continue
            if time.time() - item.stat().st_mtime > 10:
                item.unlink(missing_ok=True)
                continue
            if item.suffix != ".ask":
                continue
            try:
                if item.stat().st_size > 512:
                    raise ValueError
                request = checked(**json.loads(item.read_bytes()))
                result = handler(**request)
            except (TypeError, ValueError, KeyError):
                result = {"error": "Invalid control"}
            item.unlink(missing_ok=True)
            publish(item.with_suffix(".reply"), result)
        except OSError:
            continue


def control(action, value=None):
    request = checked(action, value)
    inbox()
    path = INBOX / (secrets.token_hex(12) + ".ask")
    reply = path.with_suffix(".reply")
    publish(path, request)
    try:
        attempts = 110
        for i in range(attempts):
            try:
                if reply.is_file() and not reply.is_symlink() and reply.stat().st_size < 16384:
                    return json.loads(reply.read_bytes())
            except PermissionError:
                # A Windows sharing lock can outlive the rename. Wait within the
                # same timeout, without resending the action or starting Mira.
                if i == attempts - 1:
                    raise
                time.sleep(0.05)
                continue
            if i == 11:
                if action not in ("show", "home", "preview"):
                    if action == "language":
                        save_language(value)
                    return {"running": False, "visible": False, "language": language()}
                # A second player exits if the first one already holds the lock.
                start_player()
            time.sleep(0.05)
        raise RuntimeError("Mira did not respond. Reopen Antigravity.")
    finally:
        path.unlink(missing_ok=True)
        reply.unlink(missing_ok=True)


def start_player():
    py = Path(sys.executable)
    kwargs = {"start_new_session": True}
    if os.name == "nt":
        if py.with_name("pythonw.exe").is_file():
            py = py.with_name("pythonw.exe")
        kwargs = {
            "creationflags": subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
        }
    # Always launch only the bundled local player. Never pass through user input.
    return subprocess.Popen(
        [str(py), "-B", "-E", "-s", str(HERE / "pet.py")],
        cwd=HERE,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        **kwargs,
    )


if __name__ == "__main__":
    control("show")
