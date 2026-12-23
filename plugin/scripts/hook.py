"""Native Antigravity hook. Never changes tool requests, permissions or results."""

import hashlib
import json
import os
import sys
import tempfile
import time
from pathlib import Path

# Hooks run with -I -S. Resolve the bundled mapper independent of the host cwd.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from routes import canonical, classify, field, intent, record, tool_action

EVENTS = ("SessionStart", "PreInvocation", "PostInvocation", "PreToolUse", "PostToolUse", "Stop")
BASE = Path.home() / ".mira-paw"
EVENT_DIR = BASE / "events"


def key(value):
    return hashlib.blake2s(str(value).encode("utf-8", "replace"), digest_size=10).hexdigest()


def simplify(data, now=None):
    data = record(data)
    event = canonical(field(data, "hookeventname", "event", "eventname")).replace("_", "")
    kind = next((k for k in EVENTS if k.lower() == event), None)
    if not kind:
        return None
    conv = field(data, "conversationid", "sessionid", "rootconversationid", default="local")
    root = field(data, "rootconversationid", default=conv)
    msg = dict(v=2, at=time.time() if now is None else now, kind=kind, root=key(root), agent=key(conv))
    if kind in ("PreToolUse", "PostToolUse"):
        call = record(field(data, "toolcall", "tool", "functioncall"))
        fn = record(call.get("function"))
        name = field(
            call, "name", "toolname", default=fn.get("name") or field(data, "toolname", "name")
        )
        args = field(
            call,
            "args",
            "arguments",
            "input",
            "toolinput",
            default=fn.get("arguments")
            or field(data, "toolinput", "args", "arguments", "toolargs"),
        )
        uid = field(
            call, "id", "toolcallid", "tooluseid", default=field(data, "toolcallid", "tooluseid")
        )
        step = field(data, "stepidx")
        # Keep the 1.2.0 key readable in both upgrade directions. A separate
        # step key disambiguates e.g. "tool1" + 2 from "tool" + 12.
        msg["call"] = key(uid if uid != "" else canonical(name) + str(data.get("stepidx", "")))
        msg["state"], specific, target, server = tool_action(name, args)
        if not specific and (uid != "" or step != ""):
            # The action may be a default, e.g. a write with no file path.
            msg["partial"] = True
        if uid == "":
            if step == "":
                msg["anonymous"] = "action" if specific else "name"
                if data.get("stepidx", "") is None:
                    msg["group"] = key(canonical(name))
                if target:
                    msg["target"] = key(target)
                if server:
                    msg["server"] = key(server)
            else:
                msg["step"] = key((canonical(name), step))
        if kind == "PostToolUse" and (
            data.get("error") or data.get("iserror") is True or call.get("error")
        ):
            msg["failed"] = True
    elif kind == "Stop":
        why = str(data.get("terminationreason", "")).upper()
        if why in ("USER_CANCELED", "USER_CANCELLED"):
            state = "stopped"
        elif why in ("MAX_INVOCATIONS", "MAX_FORCED_INVOCATIONS", "MAX_TOKEN_BUDGET_EXCEEDED"):
            state = "limited"
        elif why == "ERROR" or data.get("error"):
            state = "error"
        elif data.get("fullyidle") is False:
            state = "background"
        elif why == "NO_TOOL_CALL" and data.get("fullyidle") is True:
            state = "done"
        else:
            state = "paused"
        msg["state"] = state
    else:
        msg["state"] = {
            "SessionStart": "startup",
            "PreInvocation": "thinking",
            "PostInvocation": "review",
        }[kind]
    if kind in ("PreInvocation", "PostInvocation"):
        turn = data.get("invocationnum")
        steps = data.get("initialnumsteps")
        if type(turn) is int and turn >= 0:
            msg["invocation"] = turn
        if type(steps) is int and steps >= 0:
            msg["initial"] = key(steps)
    if kind == "PreInvocation":
        hint = intent(data.get("lastuserinput"))
        if hint:
            msg["hint"] = hint
    return msg


def emit(message, folder=EVENT_DIR):
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    if folder.is_symlink():
        return
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=folder, prefix="m-", suffix=".tmp", delete=False
    ) as f:
        json.dump(message, f, separators=(",", ":"))
    target = Path(f.name).with_suffix(".json")
    os.replace(f.name, target)
    # Bound local queue size even if no desktop process is running.
    if message["kind"] in ("SessionStart", "Stop") or os.urandom(1)[0] < 10:
        cutoff = time.time() - 600
        for p in folder.glob("m-*"):
            if p.suffix in (".tmp", ".json"):
                try:
                    if p.stat().st_mtime < cutoff:
                        p.unlink()
                except OSError:
                    pass


def main():
    try:
        # Ignore unrelated prompt, result and transcript fields. No model output is saved.
        data = json.loads(sys.stdin.buffer.read(32 * 1024 * 1024))
        event = simplify(data)
        if event:
            emit(event)
    except Exception:
        pass
    print("{}", flush=True)


if __name__ == "__main__":
    main()
