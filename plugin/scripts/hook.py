"""Native Antigravity hook. Never changes tool requests, permissions or results."""

import hashlib
import json
import os
import re
import sys
import tempfile
import time
from pathlib import Path

EVENTS = ("SessionStart", "PreInvocation", "PostInvocation", "PreToolUse", "PostToolUse", "Stop")
BASE = Path.home() / ".mira-paw"
EVENT_DIR = BASE / "events"


def key(value):
    return hashlib.blake2s(str(value).encode("utf-8", "replace"), digest_size=10).hexdigest()


def classify(name, args):
    name = str(name or "").strip().lower()
    args = args if isinstance(args, dict) else {}
    mcp = name.startswith("mcp_") or name == "call_mcp_tool"
    if name == "call_mcp_tool":
        name = str(args.get("ToolName") or args.get("tool_name") or "").lower()
        if isinstance(args.get("Arguments"), dict):
            args = args["Arguments"]
    if re.search(
        r"generate_image|image_gen|text_to_image|create_image|edit_image|draw_image|render_image|generate_art|create_chart|draw_chart|create_diagram",
        name,
    ):
        return "drawing"
    if re.search(r"generate_video|create_video|text_to_video|video_gen|render_video", name):
        return "video"
    if name in (
        "ask_question",
        "ask_user",
        "request_user_input",
        "ask_user_question",
        "request_user_feedback",
        "request_confirmation",
    ):
        return "ask"
    if name in (
        "invoke_subagent",
        "define_subagent",
        "manage_subagents",
        "send_message",
        "teamwork",
        "swarm",
        "run_workflow",
        "spawn_agent",
        "delegate_task",
    ):
        return "team"
    if name in ("schedule", "create_schedule", "set_timer", "schedule_task"):
        return "schedule"
    if name in (
        "manage_task",
        "command_status",
        "wait_for_task",
        "wait_for_command",
        "wait",
        "task_status",
    ):
        return "background"
    if (
        "browser_" in name
        or "playwright" in name
        or name.startswith(("read_url", "open_url", "visit_url", "web_fetch", "fetch_url"))
    ):
        return "browse"
    if re.search(r"(?:^|_)(search|find|grep|list_dir|list_files)(?:_|$)", name):
        return "search"
    if name == "list_resources" or name == "read_resource":
        return "mcp"
    if name.startswith(
        (
            "read_file",
            "view_file",
            "read_notebook",
            "view_code",
            "view_content",
            "view_image",
            "read_document",
        )
    ):
        return "read"
    if name in (
        "write_file",
        "edit_file",
        "write_to_file",
        "replace_file_content",
        "multi_replace_file_content",
        "apply_patch",
        "edit_notebook",
        "create_file",
    ):
        p = (
            str(args.get("Path") or args.get("TargetFile") or args.get("path") or "")
            .lower()
            .replace(chr(92), "/")
        )
        if re.search(r"(?:^|/)(?:implementation_plan|plan|task|todo)(?:\.|$)", p):
            return "plan"
        if p.endswith(
            (
                ".md",
                ".txt",
                ".docx",
                ".rst",
                ".pptx",
                ".xlsx",
                ".odt",
                ".csv",
                ".tex",
                ".rtf",
                ".pdf",
                ".adoc",
            )
        ):
            return "writing"
        return "coding"
    if name in (
        "run_command",
        "execute_command",
        "shell",
        "execute_shell",
        "terminal",
        "run_terminal_command",
    ):
        # Only inspect executable names/flags. Never execute or record these arguments.
        cmd = str(args.get("CommandLine") or args.get("command") or "")[:2048].lower()
        if re.search(
            r"\b(pytest|vitest|jest|mocha|unittest|ctest|rspec|ruff|eslint|mypy|lint|playwright test)\b|\b(?:npm|pnpm|yarn|cargo|go|dotnet|node|bun|mvn|gradle)\s+(?:run\s+)?(?:--)?test\b",
            cmd,
        ):
            return "tests"
        if re.search(r"(?:^|[ &|;/])(?:git|gh)(?:\.exe)?\s", cmd):
            return "git"
        if re.search(r"\b(?:debugpy|gdb|lldb|pdb|dlv|pudb)\b|--fix\b", cmd):
            return "fix"
        if re.match(r"^\s*(rg|grep|find|fd|ls|dir|select-string|get-childitem)(\s|$)", cmd):
            return "search"
        if re.match(r"^\s*(cat|head|tail|type|get-content)(\s|$)", cmd):
            return "read"
        if re.match(r"^\s*(ffmpeg|ffprobe)(\.exe)?\s", cmd):
            return "video"
        return "run"
    if name in (
        "plan",
        "update_plan",
        "write_plan",
        "create_plan",
        "task_boundary",
        "todo_write",
        "update_todos",
    ):
        return "plan"
    if name.startswith(("git_", "github_")):
        return "git"
    if name.startswith(("run_test", "test_", "lint_", "validate_")):
        return "tests"
    if name.startswith(("debug", "fix_", "repair_")):
        return "fix"
    if name.startswith(("write_doc", "create_doc", "write_note", "edit_doc")):
        return "writing"
    return "mcp" if mcp else "other"


def simplify(data, now=None):
    kind = data.get("hookEventName")
    if kind not in EVENTS:
        return None
    conv = data.get("conversationId") or data.get("rootConversationId") or "local"
    root = data.get("rootConversationId") or conv
    msg = dict(at=time.time() if now is None else now, kind=kind, root=key(root), agent=key(conv))
    if kind in ("PreToolUse", "PostToolUse"):
        call = data.get("toolCall") or {}
        msg["call"] = key(call.get("id") or str(call.get("name")) + str(data.get("stepIdx", "")))
        msg["state"] = classify(call.get("name"), call.get("args"))
        if kind == "PostToolUse" and data.get("error"):
            msg["failed"] = True
    elif kind == "Stop":
        why = str(data.get("terminationReason", "")).upper()
        if why == "USER_CANCELED":
            state = "stopped"
        elif why in ("MAX_INVOCATIONS", "MAX_FORCED_INVOCATIONS", "MAX_TOKEN_BUDGET_EXCEEDED"):
            state = "limited"
        elif why == "ERROR" or data.get("error"):
            state = "error"
        elif data.get("fullyIdle") is False:
            state = "background"
        elif why == "NO_TOOL_CALL" and data.get("fullyIdle") is True:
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
