import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "plugin" / "scripts")]
from engine import LABELS, Engine, drain
from hook import classify, emit, simplify

import setup_pet as setup


def ev(kind, at, name="", agent="r1", root="r1", uid="1", **kwargs):
    return simplify(
        dict(
            hookEventName=kind,
            conversationId=agent,
            rootConversationId=root,
            toolCall=dict(id=uid, name=name, args={}),
            **kwargs,
        ),
        at,
    )


class StateTests(unittest.TestCase):
    def test_every_tool_route(self):
        matrix = {
            "read_file": "read",
            "view_file": "read",
            "write_file": "coding",
            "edit_file": "coding",
            "generate_image": "drawing",
            "edit_image": "drawing",
            "generate_video": "video",
            "invoke_subagent": "team",
            "send_message": "team",
            "manage_subagents": "team",
            "define_subagent": "team",
            "manage_task": "background",
            "ask_question": "ask",
            "search_web": "search",
            "browser_open": "browse",
            "schedule": "schedule",
            "read_resource": "mcp",
            "list_resources": "mcp",
            "call_mcp_tool": "mcp",
            "mcp_docs_get_block": "mcp",
            "list_dir": "search",
            "grep_search": "search",
            "plan": "plan",
            "run_command": "run",
            "new_unknown": "other",
        }
        for name, expected in matrix.items():
            with self.subTest(tool=name):
                self.assertEqual(classify(name, {}), expected)
        self.assertEqual(classify("call_mcp_tool", {"ToolName": "generate_image"}), "drawing")
        for cmd, expected in [
            ("npm run test", "tests"),
            ("pytest -q", "tests"),
            ("git status", "git"),
            ("rg name", "search"),
            ("python -m pdb example.py", "fix"),
            ("ffmpeg -i sample.mp4", "video"),
        ]:
            self.assertEqual(classify("run_command", {"CommandLine": cmd}), expected)
        self.assertEqual(classify("edit_file", {"Path": "a/main.c"}), "coding")
        self.assertEqual(classify("write_file", {"Path": "a/notes.md"}), "writing")
        self.assertEqual(classify("edit_file", {"Path": "a/implementation_plan.md"}), "plan")

    def test_flow(self):
        m = Engine(1)
        for i, (kind, tool, state) in enumerate(
            [
                ("SessionStart", "", "startup"),
                ("PreInvocation", "", "thinking"),
                ("PostInvocation", "", "review"),
                ("PreToolUse", "generate_image", "drawing"),
                ("PostToolUse", "generate_image", "review"),
                ("PreInvocation", "", "thinking"),
                ("PreToolUse", "ask_question", "ask"),
                ("PostToolUse", "ask_question", "review"),
            ]
        ):
            t = 1 + i * 2
            m.feed(ev(kind, t, tool, uid=("2" if i >= 6 else "1")))
            self.assertEqual(m.pick(t), state)
        m.feed(ev("Stop", 17, fullyIdle=True, terminationReason="NO_TOOL_CALL"))
        self.assertEqual(m.pick(17), "done")
        self.assertEqual(m.pick(21), "idle")
        self.assertEqual(m.pick(108), "sleep")

    def test_stop_matrix(self):
        for why, state in [
            ("ERROR", "error"),
            ("USER_CANCELED", "stopped"),
            ("MAX_INVOCATIONS", "limited"),
            ("MAX_FORCED_INVOCATIONS", "limited"),
            ("MAX_TOKEN_BUDGET_EXCEEDED", "limited"),
            ("NO_TOOL_CALL", "done"),
            ("TERMINAL_STEP_TYPE", "paused"),
            ("TERMINAL_CUSTOM_HOOK", "paused"),
            ("INJECTED_RESPONSE", "paused"),
            ("", "paused"),
        ]:
            self.assertEqual(ev("Stop", 2, terminationReason=why, fullyIdle=True)["state"], state)
        self.assertEqual(
            ev("Stop", 2, terminationReason="NO_TOOL_CALL", fullyIdle=False)["state"], "background"
        )
        self.assertNotEqual(ev("Stop", 2, terminationReason="NO_TOOL_CALL")["state"], "done")

    def test_parallel(self):
        m = Engine(0)
        m.feed(ev("PreToolUse", 2, "write_file"))
        m.feed(ev("PreToolUse", 3, "generate_image", "kid", uid="b"))
        m.feed(ev("PreToolUse", 4, "ask_question", "r2", "r2"))
        self.assertEqual(m.pick(5), "ask")
        m.feed(
            ev("Stop", 6, agent="r2", root="r2", terminationReason="NO_TOOL_CALL", fullyIdle=True)
        )
        self.assertEqual(m.pick(6), "drawing")
        m.feed(ev("Stop", 7, agent="kid", terminationReason="NO_TOOL_CALL", fullyIdle=True))
        self.assertEqual(m.pick(7), "coding")
        m.feed(ev("Stop", 8, terminationReason="NO_TOOL_CALL", fullyIdle=False))
        self.assertEqual(m.pick(8), "background")
        m.feed(ev("Stop", 10, terminationReason="NO_TOOL_CALL", fullyIdle=True))
        self.assertEqual(m.pick(10), "done")

    def test_out_of_order_and_unknown(self):
        m = Engine(0)
        m.feed(ev("PostToolUse", 4, "edit_file"))
        m.feed(ev("PreToolUse", 3, "edit_file"))
        self.assertEqual(m.pick(5), "review")
        m.feed(ev("Stop", 7, terminationReason="USER_CANCELED"))
        m.feed(ev("PreToolUse", 6, "generate_image", uid="b"))
        self.assertEqual(m.pick(8), "stopped")
        m.feed(ev("PreToolUse", 10, "unknown_tool", uid="k"))
        self.assertEqual(m.pick(11), "other")
        self.assertEqual(m.pick(1820), "stale")
        self.assertEqual(m.pick(1920), "sleep")

    def test_transient(self):
        m = Engine(0)
        m.feed(ev("PreToolUse", 3, "edit_file"))
        m.feed(ev("PostToolUse", 3.01, "edit_file"))
        self.assertEqual(m.pick(3.12), "coding")
        self.assertEqual(m.pick(4.5), "review")
        m.feed(ev("PostToolUse", 5, "read_file", uid="a", error="example"))
        self.assertEqual(m.pick(5), "error")
        self.assertEqual(m.pick(7), "review")

    def test_filter(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            example = {
                "hookEventName": "PostToolUse",
                "conversationId": "dummy-content",
                "toolCall": {
                    "name": "write_file",
                    "args": {"Content": "dummy-content", "Path": "dummy-content.md"},
                },
                "lastUserInput": "dummy-content",
                "result": "dummy-content",
                "error": "dummy-content",
            }
            emit(simplify(example, 111), p)
            meta = next(p.glob("m-*.json")).read_text()
            self.assertNotIn("dummy-content", meta)
            self.assertEqual(len(drain(p, 112)), 1)
            self.assertFalse(list(p.glob("m-*")))

    def test_portable_manifests(self):
        for win in (False, True):
            with tempfile.TemporaryDirectory() as d, patch.object(setup, "WIN", win):
                root = Path(d)
                setup.configure(
                    root,
                    "C:/Users/Example Name/python.exe" if win else "/Users/Example Name/python3",
                )
                spec = json.loads((root / "hooks.json").read_text())["mira-paw"]
                self.assertEqual(set(spec), set(setup.EVENTS))
                for key, parts in spec.items():
                    specitem = parts[0]["hooks"][0] if "Tool" in key else parts[0]
                    self.assertTrue(specitem["command"].endswith("./scripts/hook.py"))
                side = json.loads(
                    (root / "sidecars/mira/sidecar.json").read_text(encoding="utf-8")
                )
                self.assertNotIn("agent_permissions", side)

    def test_noop(self):
        for sample in ("{}", "invalid", '{"hookEventName":"Unknown"}'):
            out = subprocess.run(
                [sys.executable, "-I", "-S", str(ROOT / "plugin/scripts/hook.py")],
                input=sample,
                text=True,
                capture_output=True,
                check=True,
            )
            self.assertEqual(out.stdout.strip(), "{}")

    def test_animation_inventory(self):
        paths = list((ROOT / "plugin/assets/states").glob("*.webp"))
        self.assertEqual(set(LABELS), {path.stem for path in paths})
        self.assertTrue(all(b"ANIM" in path.read_bytes()[:100] for path in paths))


if __name__ == "__main__":
    unittest.main(verbosity=2)
