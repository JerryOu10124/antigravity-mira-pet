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
    def test_previously_seen_model_start_cannot_replace_live_turn(self):
        m = Engine(0)
        for start, steps in [(1, 3), (3, 6)]:
            m.feed(ev("PreInvocation", start, invocationNum=0, initialNumSteps=steps))
            m.feed(ev("Stop", start + 1, terminationReason="USER_CANCELED"))
        m.feed(ev("PreInvocation", 5, invocationNum=0, initialNumSteps=12, lastUserInput="/build"))
        for t, old in [(5.1, 3), (5.2, 6)]:
            m.feed(ev("PreInvocation", t, invocationNum=0, initialNumSteps=old))
            self.assertEqual(m.pick(t), "build")
        self.assertEqual(m.counts["PreInvocation"], 3)
        m.feed(ev("PostInvocation", 5.3, invocationNum=0, initialNumSteps=12))
        self.assertEqual(m.pick(5.4), "review")
        m.feed(ev("PreInvocation", 6, invocationNum=0, initialNumSteps=3, agent="other"))
        self.assertEqual(m.counts["PreInvocation"], 4)

    def test_known_canceled_model_stays_closed_with_partial_metadata(self):
        m = Engine(0)
        old = dict(invocationNum=0, initialNumSteps=3)
        m.feed(ev("PreInvocation", 1, **old))
        m.feed(ev("Stop", 2, terminationReason="USER_CANCELED"))
        m.feed(ev("PreInvocation", 2.1, **old))
        self.assertEqual(m.pick(2.2), "stopped")
        m.feed(ev("PreInvocation", 3, invocationNum=0, lastUserInput="/build"))
        m.feed(ev("PreInvocation", 3.1, **old))
        m.feed(ev("PostInvocation", 3.2, **old))
        self.assertEqual(m.pick(3.3), "build")
        self.assertEqual(m.counts["PreInvocation"], 2)
        m.feed(ev("PostInvocation", 3.4, invocationNum=0))
        self.assertEqual(m.pick(3.5), "review")
        m.feed(ev("SessionStart", 4))
        m.feed(ev("PreInvocation", 5, **old))
        self.assertEqual(m.pick(5.1), "thinking")
        self.assertEqual(m.counts["PreInvocation"], 3)

    def test_parent_and_child_stops_cannot_undo_cancellation(self):
        for cancel, done in [("r1", "kid"), ("kid", "r1"), ("r1", "r1")]:
            for reverse in (False, True):
                with self.subTest(cancel=cancel, done=done, reverse=reverse):
                    m = Engine(0)
                    m.feed(ev("PreToolUse", 1, "write_file", agent="kid"))
                    stops = [
                        ev("Stop", 2, agent=cancel, terminationReason="USER_CANCELED"),
                        ev("Stop", 2.1, agent=done, terminationReason="NO_TOOL_CALL", fullyIdle=True),
                    ]
                    for item in reversed(stops) if reverse else stops:
                        m.feed(item)
                    m.feed(ev("PostToolUse", 2.2, "read_file", agent="kid", uid="late"))
                    self.assertEqual(m.counts["PostToolUse"], 0)
                    self.assertEqual(m.pick(6), "idle")
                    m.feed(ev("PreToolUse", 7, "write_file", agent="kid", uid="new"))
                    m.feed(ev("PostToolUse", 7.1, "write_file", agent="kid", uid="new"))
                    self.assertEqual(m.counts["PostToolUse"], 1)

    def test_only_new_child_can_report_just_a_result_after_root_restart(self):
        m = Engine(0)
        m.feed(ev("PostToolUse", 1, "read_file", agent="earlier"))
        m.feed(ev("PreToolUse", 1.1, "write_file", agent="running"))
        m.feed(ev("Stop", 2, terminationReason="USER_CANCELED"))
        m.feed(ev("PostToolUse", 2.1, "read_file", agent="before-restart"))
        m.feed(ev("PreInvocation", 3))
        for child in ("earlier", "running", "before-restart"):
            m.feed(ev("PostToolUse", 3.1, "read_file", agent=child, uid="late"))
        self.assertEqual(m.pick(3.2), "thinking")
        self.assertEqual(m.counts["PostToolUse"], 1)
        m.feed(ev("PostToolUse", 3.3, "write_file", agent="new", uid="first"))
        self.assertEqual(m.pick(3.4), "coding")
        m.feed(ev("PostToolUse", 3.5, "read_file", agent="new", uid="second"))
        self.assertEqual(m.counts["PostToolUse"], 3)

    def test_new_child_tool_beats_prior_root_cancel(self):
        m = Engine(0)
        m.feed(ev("PreToolUse", 1, "read_file", agent="old"))
        m.feed(ev("Stop", 2, terminationReason="USER_CANCELED"))
        m.feed(ev("PreToolUse", 3, "write_file", agent="new"))
        self.assertEqual(m.pick(3.1), "coding")
        self.assertEqual(len(m.calls), 1)

    def test_post_only_child_survives_late_cancel_from_an_older_turn(self):
        m = Engine(0)
        m.feed(ev("PreInvocation", 3))
        m.feed(ev("PostToolUse", 3.1, "write_file", agent="new"))
        m.feed(ev("Stop", 2, terminationReason="USER_CANCELED"))
        self.assertEqual(m.pick(3.2), "coding")
        m.feed(ev("PostToolUse", 3.3, "read_file", agent="new", uid="next"))
        self.assertEqual(m.counts["PostToolUse"], 2)

    def test_anonymous_parallel_tools_finish_individually(self):
        def command(kind, t, cmd):
            call = {"name": "run_command", "args": {"CommandLine": cmd}}
            return simplify({"hookEventName": kind, "toolCall": call}, t)

        build, test = "npm run build", "pytest -q"
        for second, completed, remains in [
            (test, build, "tests"), (test, test, "build"), (build, build, "build"), (test, "", "tests")
        ]:
            with self.subTest(second=second, completed=completed):
                m = Engine(0)
                m.feed(command("PreToolUse", 1, build))
                m.feed(command("PreToolUse", 1.1, second))
                self.assertEqual(m.counts["PreToolUse"], 2)
                self.assertEqual(len(m.calls), 2)
                m.feed(command("PostToolUse", 3, completed))
                self.assertEqual(len(m.calls), 1)
                self.assertEqual(m.pick(3.1), remains)
                m.feed(command("PostToolUse", 4, test if remains == "tests" else build))
                self.assertFalse(m.calls)
                self.assertEqual(m.counts["PostToolUse"], 2)

    def test_anonymous_completion_with_no_arguments_uses_start_order(self):
        m = Engine(0)
        for t, path in [(1, "notes.md"), (1.1, "app.py")]:
            call = {"name": "write_file", "args": {"Path": path}}
            m.feed(simplify({"hookEventName": "PreToolUse", "toolCall": call}, t))
        self.assertEqual(len(m.calls), 2)
        for t, args, left in [(2, "{}", ["coding"]), (3, {}, [])]:
            call = {"name": "write_file", "args": args}
            m.feed(simplify({"hookEventName": "PostToolUse", "toolCall": call}, t))
            self.assertEqual([state for _, state in m.calls.values()], left)

    def test_cancel_rejects_orphan_results_until_a_new_start(self):
        for agent in ("r1", "child"):
            for delayed in (False, True):
                with self.subTest(agent=agent, delayed=delayed):
                    m = Engine(0)
                    m.feed(ev("PreInvocation", 1))
                    stop = ev("Stop", 2, terminationReason="USER_CANCELED")
                    result = ev("PostToolUse", 2.1, "read_file", agent=agent)
                    for item in ([result, stop] if delayed else [stop, result]):
                        m.feed(item)
                    self.assertEqual(m.pick(2.2), "stopped")
                    self.assertEqual(m.pick(5.5), "idle")
                    self.assertEqual(m.pick(20), "idle")
                    m.feed(ev("PreInvocation", 21, agent=agent))
                    m.feed(ev("PostToolUse", 21.1, "write_file", agent=agent, uid="new"))
                    self.assertEqual(m.pick(21.2), "coding")

    def test_delayed_stop_cleans_old_tools_without_overriding_new_activity(self):
        for agent in ("r1", "child"):
            for reason in ("USER_CANCELED", "NO_TOOL_CALL", "ERROR"):
                with self.subTest(agent=agent, reason=reason):
                    m = Engine(0)
                    m.feed(ev("PreToolUse", 1, "read_file", agent=agent))
                    m.feed(ev("PreInvocation", 3, lastUserInput="/build"))
                    m.feed(ev("Stop", 2, terminationReason=reason, fullyIdle=True))
                    self.assertEqual(m.pick(3.1), "build")
                    self.assertEqual(len(m.calls), 0)
                    m.feed(ev("PostToolUse", 3.2, "read_file", agent=agent))
                    self.assertEqual(m.pick(3.3), "build")
                    self.assertEqual(m.counts["PostToolUse"], 0)

    def test_delayed_root_cancel_does_not_mask_a_newer_child_call(self):
        m = Engine(0)
        m.feed(ev("PreToolUse", 1, "read_file", agent="old"))
        m.feed(ev("PreToolUse", 3, "write_file", agent="new"))
        m.feed(ev("Stop", 2, terminationReason="USER_CANCELED"))
        self.assertEqual(m.pick(3.1), "coding")
        self.assertEqual(len(m.calls), 1)

    def test_old_model_reply_cannot_replace_newer_invocation(self):
        for first, second in [(1, 2), (0, 5)]:
            with self.subTest(first=first, second=second):
                m = Engine(0)
                m.feed(ev("PreInvocation", 1, invocationNum=first))
                m.feed(ev("Stop", 2, terminationReason="USER_CANCELED"))
                m.feed(ev("PreInvocation", 3, invocationNum=second, lastUserInput="/build"))
                m.feed(ev("PostInvocation", 3.1, invocationNum=first))
                self.assertEqual(m.pick(3.2), "build")
                m.feed(ev("PostInvocation", 3.3, invocationNum=second))
                self.assertEqual(m.pick(3.4), "review")

    def test_model_number_can_restart_at_zero_for_a_new_turn(self):
        m = Engine(0)
        m.feed(ev("PreInvocation", 1, invocationNum=0, initialNumSteps=3))
        m.feed(ev("Stop", 2, terminationReason="USER_CANCELED"))
        m.feed(ev("PreInvocation", 3, invocationNum=0, initialNumSteps=8))
        m.feed(ev("PostInvocation", 3.1, invocationNum=0, initialNumSteps=3))
        self.assertEqual(m.pick(3.2), "thinking")
        self.assertEqual(m.counts["PreInvocation"], 2)
        m.feed(ev("PostInvocation", 3.3, invocationNum=0, initialNumSteps=8))
        self.assertEqual(m.pick(3.4), "review")

    def test_model_start_replay_after_another_call_is_ignored(self):
        m = Engine(0)
        first = ev("PreInvocation", 1)
        m.feed(first)
        m.feed(ev("PostInvocation", 1.1))
        m.feed(ev("PreInvocation", 2, lastUserInput="/build"))
        m.feed(first)
        self.assertEqual(m.counts["PreInvocation"], 2)
        self.assertEqual(m.pick(2.1), "build")

    def test_duplicate_model_starts_with_new_delivery_times(self):
        m = Engine(0)
        for t, number in [(1, 0), (2, 1), (2.2, 1), (2.3, 0)]:
            m.feed(ev("PreInvocation", t, invocationNum=number, initialNumSteps=12))
        self.assertEqual(m.counts["PreInvocation"], 2)
        self.assertEqual(m.pick(2.4), "puzzle")
        m.feed(ev("Stop", 3, terminationReason="NO_TOOL_CALL", fullyIdle=True))
        m.feed(ev("PreInvocation", 4, invocationNum=0, initialNumSteps=12))
        self.assertEqual(m.counts["PreInvocation"], 3)
        self.assertEqual(m.pick(4.1), "thinking")

    def test_background_root_preserves_running_child_until_completion(self):
        m = Engine(0)
        m.feed(ev("PreToolUse", 1, "write_file", agent="kid"))
        m.feed(ev("Stop", 2, fullyIdle=False, terminationReason="NO_TOOL_CALL"))
        self.assertEqual(m.pick(2.2), "coding")
        m.feed(ev("PostToolUse", 3, "write_file", agent="kid"))
        self.assertEqual(m.counts["PostToolUse"], 1)
        self.assertEqual(m.pick(3.1), "background")
        m.feed(ev("Stop", 4, fullyIdle=True, terminationReason="NO_TOOL_CALL"))
        self.assertEqual(m.pick(4.1), "done")

    def test_unidentified_tool_results_are_not_all_the_same_call(self):
        for extra, expected in [({}, 2), ({"stepIdx": 0}, 1)]:
            with self.subTest(extra=extra):
                m = Engine(0)
                for t in (1, 2):
                    m.feed(ev("PostToolUse", t, "read_file", uid="", **extra))
                self.assertEqual(m.counts["PostToolUse"], expected)
                self.assertEqual(len(m.recent), expected)
                m.feed(ev("PreToolUse", 3, "read_file", uid="", **extra))
                m.feed(ev("PostToolUse", 4, "read_file", uid="", **extra))
                self.assertEqual(m.counts["PostToolUse"], expected + 1)
                self.assertFalse(m.calls)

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
        # A late start must produce the same short replay as an ordered pair.
        self.assertEqual(m.pick(5), "coding")
        self.assertEqual(list(m.recent), [(3, "coding")])
        self.assertEqual(m.pick(5.5), "review")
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
