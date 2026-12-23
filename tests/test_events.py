"""Arrival order, cancellation and matching at the actual hook/queue boundary."""

import itertools
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugin" / "scripts"))
from engine import Engine, drain
from hook import emit, simplify


def event(kind, at, who="root", **values):
    return simplify(dict(hookEventName=kind, conversationId=who, rootConversationId="root", **values), at)


def start(at, who="root", steps=3, hint=""):
    return event("PreInvocation", at, who, initialNumSteps=steps, invocationNum=0, lastUserInput=hint)


def cancel(at, who="root"):
    return event("Stop", at, who, terminationReason="USER_CANCELED", fullyIdle=True)


def tool(kind, at, who="root", name="write_file", uid="", **args):
    return event(kind + "ToolUse", at, who, toolCall=dict(name=name, id=uid, args=args))


def command(kind, at, cmd):
    return tool(kind, at, name="run_command", CommandLine=cmd)


def delivered(*events):
    m = Engine(0)
    for e in events:
        m.feed(e)
    return m


def snapshot(m, at):
    state = m.pick(at)
    return (state, m.caption, dict(m.counts), list(m.recent), dict(m.calls), m.seen, m.last_event)


class EventOrder(unittest.TestCase):
    def across_files(self, *batches):
        m = Engine(0)
        with tempfile.TemporaryDirectory() as d:
            for now, events in batches:
                for e in events:
                    emit(e, Path(d))
                rows = drain(Path(d), now)
                self.assertEqual(len(rows), len(events))
                for row in rows:
                    m.feed(row)
                m.pick(now)
        return m

    def test_result_during_canceled_gap_cannot_cover_a_new_turn(self):
        for who in ("root", "kid"):
            with self.subTest(agent=who):
                prior = [start(1, who), cancel(2)]
                new = start(4, who, 12, "/build")
                old = tool("Post", 3.9, who, uid="unknown")
                m = self.across_files((2.1, prior), (4.02, [new]), (4.15, [old]))
                self.assertEqual(m.pick(4.2), "build")
                self.assertEqual(m.counts["PostToolUse"], 0)
                self.assertEqual(snapshot(m, 4.2), snapshot(delivered(*prior, old, new), 4.2))

    def test_first_completion_can_arrive_before_its_parent_restart(self):
        prior = [start(1), cancel(2)]
        a = tool("Post", 3.01, "fresh", uid="a")
        b = tool("Post", 3.2, "fresh", "read_file", "b")
        turn = start(3, steps=12)
        m = self.across_files((2.1, prior), (3.05, [a]), (3.17, [turn]), (3.3, [b]))
        self.assertEqual(m.counts["PostToolUse"], 2)
        self.assertEqual([s for _, s in m.recent], ["coding", "read"])
        self.assertEqual(snapshot(m, 3.35), snapshot(delivered(*prior, turn, a, b), 3.35))

    def test_repeated_reply_needs_a_new_invocation(self):
        def reply(t):
            return event("PostInvocation", t, initialNumSteps=23, invocationNum=0)

        m = delivered(start(1, steps=23), reply(1.1))
        self.assertEqual(m.pick(14), "stale")
        m.feed(reply(14.1))
        self.assertEqual(m.pick(14.2), "stale")
        self.assertEqual(m.counts["PostInvocation"], 1)
        self.assertEqual(m.last_event, 1.1)
        m.feed(event("Stop", 15, terminationReason="NO_TOOL_CALL", fullyIdle=True))
        m.feed(start(16, steps=23))
        m.feed(reply(16.1))
        self.assertEqual(m.pick(16.2), "review")
        self.assertEqual(m.counts["PostInvocation"], 2)

    def test_parallel_commands_complete_even_if_start_was_read_last(self):
        a = command("Pre", 1, "npm run build")
        b = command("Pre", 2, "pytest -q")
        c = command("Post", 2.01, "pytest -q")
        d = command("Post", 2.35, "npm run build")
        m = self.across_files((1.1, [a]), (2.03, [c]), (2.15, [b]), (2.4, [d]))
        self.assertFalse(m.calls)
        self.assertEqual(m.counts["PostToolUse"], 2)
        self.assertEqual(snapshot(m, 2.5), snapshot(delivered(a, b, c, d), 2.5))
        self.assertEqual(m.pick(1800), "sleep")

    def test_late_cancel_retracts_completion_from_every_view(self):
        for who, name in itertools.product(("root", "kid"), ("write_file", "unknown")):
            with self.subTest(agent=who, tool=name):
                done = tool("Post", 2.01, who, name, "late")
                m = delivered(start(1), done)
                self.assertEqual(m.pick(2.02), done["state"])
                m.feed(cancel(2))
                self.assertEqual(m.pick(2.15), "stopped")
                self.assertEqual(m.counts["PostToolUse"], 0)
                self.assertEqual(m.counts["generic"], 0)
                self.assertFalse(m.recent)
                self.assertEqual(m.diagnostics("en"), delivered(start(1), cancel(2)).diagnostics("en"))
                self.assertEqual(m.pick(6), "idle")

    def test_nonempty_but_uninformative_args_use_start_order(self):
        first = tool("Pre", 1, Path="notes.md")
        other = tool("Pre", 1.1, Path="app.py")
        for args in ({"Content": "text"}, {"Path": " ", "Content": "text"}, {"Overwrite": True}):
            with self.subTest(fields=list(args)):
                partial = tool("Post", 2, **args)
                self.assertFalse(delivered(first, partial).calls)
                pair = delivered(first, other, partial)
                self.assertEqual(list(pair.calls.values()), [(1.1, "coding")])
        with_path = tool("Post", 2, Path="app.py")
        self.assertEqual(list(delivered(first, other, with_path).calls.values()), [(1, "writing")])

    def test_ties_have_a_stable_order_even_with_no_step_or_id(self):
        starts = (tool("Pre", 1, Path="notes.md"), tool("Pre", 1, Path="app.py"))
        result = tool("Post", 2, Content="unrelated")
        for order in itertools.permutations((*starts, result)):
            m = delivered(*order)
            # Same clock time, so canonical action name breaks this tie.
            self.assertEqual(list(m.calls.values()), [(1, "writing")])
            self.assertEqual(list(m.recent), [(1, "coding"), (1, "writing")])
        for order in itertools.permutations((start(1), tool("Post", 1), cancel(1))):
            m = delivered(*order)
            self.assertEqual(m.pick(1.1), "stopped")
            self.assertEqual(m.counts["PostToolUse"], 0)

    def test_unrelated_late_events_never_restart_a_clip(self):
        m = delivered(tool("Post", 2), start(2.1))
        self.assertEqual(m.pick(2.2), "coding")
        m.feed(event("SessionStart", 1, "other"))
        self.assertEqual(m.pick(4.6), "coding")
        self.assertEqual(m.pick(4.7), "thinking")
        m.feed(event("SessionStart", 1.1, "another"))
        self.assertEqual(m.pick(4.8), "thinking")
        self.assertEqual(m.counts["PostToolUse"], 1)

    def test_cutoff_uses_read_time_including_future_tolerance(self):
        m = self.across_files(
            (2, [start(1), cancel(2)]),
            (602, [start(604, steps=10)]),
            (602.05, [tool("Post", 2.1, uid="gap"), start(2.08, steps=7)]),
        )
        self.assertEqual(m.counts["PreInvocation"], 3)
        self.assertEqual(m.counts["PostToolUse"], 1)
        self.assertEqual(m.pick(604.1), "thinking")

    def test_checkpoint_keeps_rejected_evidence_and_running_calls(self):
        m = delivered(start(1), cancel(2), tool("Post", 2.1, "old", uid="a"))
        m.pick(603)
        m.feed(tool("Post", 603.1, "fresh", uid="b"))
        m.pick(603.12)
        m.feed(start(603, steps=6))
        m.feed(tool("Post", 603.2, "old", uid="c"))
        self.assertEqual(list(m.recent), [(603.1, "coding")])
        m.feed(tool("Pre", 604, Path="notes.md"))
        self.assertEqual(m.pick(1205), "writing")
        m.feed(tool("Post", 1205.1, Content="done"))
        m.feed(event("SessionStart", 1204, "another"))
        self.assertFalse(m.calls)
        self.assertEqual(m.counts["PostToolUse"], 2)
        self.assertEqual(m.counts["PreToolUse"], 1)

    def test_reply_identity_lasts_until_new_call_or_session(self):
        def reply(t):
            return event("PostInvocation", t, initialNumSteps=23, invocationNum=0)

        m = delivered(start(1, steps=23), reply(1.1))
        self.assertEqual(m.pick(2100), "sleep")
        m.feed(reply(2101))
        self.assertEqual(m.pick(2101.1), "sleep")
        self.assertEqual(m.counts["PostInvocation"], 1)
        m.feed(event("SessionStart", 2102))
        m.feed(start(2103, steps=23))
        m.feed(reply(2103.1))
        self.assertEqual(m.counts["PostInvocation"], 2)
        self.assertEqual(m.pick(2103.2), "review")

    def test_queue_upgrade_and_rollback_keep_legacy_identity(self):
        from hook import key

        for uid, step in (("some-id", None), ("", 0), ("", None)):
            with self.subTest(uid=uid, step=step):
                props = {} if step is None else {"stepIdx": step}
                call = dict(name="write_file", id=uid, args={"Path": "notes.md"})
                begin, end = [
                    event(k, t, toolCall=call, **props)
                    for k, t in [("PreToolUse", 1), ("PostToolUse", 2)]
                ]
                v1_call = key(uid or "write_file" + str(props.get("stepIdx", "")))
                self.assertEqual(begin["call"], v1_call)
                self.assertEqual(end["call"], v1_call)
                for legacy in (begin, end):
                    prev = {k: legacy[k] for k in ("kind", "call", "agent", "root", "at", "state")}
                    events = [prev, end] if legacy is begin else [begin, prev]
                    m = delivered(*reversed(events))
                    self.assertEqual((len(m.calls), len(m.recent)), (0, 1))
                    self.assertEqual(m.counts["PostToolUse"], 1)

    def test_distinct_steps_and_identifiers_do_not_collide(self):
        def item(kind, at, name, step=None, uid=""):
            return event(kind + "ToolUse", at, toolCall=dict(id=uid, name=name), stepIdx=step)

        m = delivered(item("Pre", 1, "tool1", 2), item("Pre", 2, "tool", 12),
                      item("Pre", 3, "tool", uid="tool12"))
        self.assertEqual(len(m.calls), 3)
        for i, e in enumerate([item("Post", 4, "tool", 12), item("Post", 5, "tool1", 2),
                               item("Post", 6, "tool", uid="tool12")]):
            m.feed(e)
            self.assertEqual(len(m.calls), 2 - i)

    def test_legacy_duplicate_result_cannot_double_count_an_identified_call(self):
        for props in ({"stepIdx": 0}, {"toolCallId": "x"}):
            with self.subTest(ids=list(props)):
                pair = [event(k, t, toolName="write_file", **props)
                        for k, t in [("PreToolUse", 1), ("PostToolUse", 2)]]
                old = {k: pair[1][k] for k in ("kind", "call", "agent", "root", "state")}
                for a, b in ((pair[1], old), (old, pair[1])):
                    m = delivered(pair[0], dict(a, at=2), dict(b, at=2.01))
                    self.assertEqual(m.counts["PostToolUse"], 1)
                    self.assertEqual(len(m.recent), 1)

    def test_canceled_invocations_are_not_revived_by_cleanup(self):
        m = delivered(start(1), cancel(2))
        m.pick(2000)
        m.feed(start(2001))
        self.assertEqual(m.counts["PreInvocation"], 1)
        self.assertEqual(m.pick(2001.1), "sleep")
        m.feed(start(2002, steps=7, hint="/build"))
        m.feed(start(2003))
        self.assertEqual(m.pick(2003.1), "build")

    def test_identifiable_post_only_model_calls_are_distinct(self):
        m = Engine(0)
        for i, n in enumerate((0, 0, 1, 2, 1, 2)):
            m.feed(event("PostInvocation", 1 + i, invocationNum=n, initialNumSteps=3))
        self.assertEqual(m.counts["PostInvocation"], 3)
        self.assertEqual(m.last_event, 4)

    def test_later_path_can_disambiguate_an_earlier_anonymous_completion(self):
        first, second = tool("Pre", 1, Path="notes.md"), tool("Pre", 1.1, Path="app.py")
        end = tool("Post", 1.2, Content="unknown")
        m = delivered(first, second, end)
        self.assertEqual(list(m.calls.values()), [(1.1, "coding")])
        m.feed(tool("Post", 1.3, Path="notes.md"))
        self.assertFalse(m.calls)
        self.assertEqual(len(m.recent), 2)
        # A call which started after the ambiguous result is not eligible.
        m = delivered(first, end, tool("Pre", 1.25, Path="app.py"), tool("Post", 1.3, Path="notes.md"))
        self.assertEqual(list(m.calls.values()), [(1.25, "coding")])

    def test_every_split_and_read_order_converges(self):
        events = [
            start(1), cancel(2), start(3, steps=12), tool("Post", 3.01, "fresh", uid="a"),
            tool("Post", 3.2, "fresh", "read_file", "b"),
        ]
        expected = snapshot(delivered(*events), 3.5)
        for order in itertools.permutations(events):
            for split in range(1, len(events)):
                m = Engine(0)
                m.feed_many(order[:split])
                m.pick(3.3)
                m.feed_many(order[split:])
                self.assertEqual(snapshot(m, 3.5), expected)

    def test_rewind_on_both_sides_of_the_recent_snapshot(self):
        m = Engine(0)
        m._BLOCK = 4
        events = [tool("Post", t, uid=str(t)) for t in range(1, 12)]
        m.feed_many(events)
        m.pick(601.5)
        for t in (10.5, 3.5, 11.5, 7.5):
            late = tool("Post", t, name="read_file", uid=str(t))
            events.append(late)
            m.feed(late)
            chronological = sorted(events, key=lambda e: e["at"])
            self.assertEqual(snapshot(m, 601.6), snapshot(delivered(*chronological), 601.6))
        m.pick(2500)
        self.assertEqual(m.counts["PostToolUse"], len(events))
        self.assertFalse(m._history)
        self.assertIsNone(m._shortcut)
        self.assertFalse(m._live.expirations)
        self.assertFalse(m._checkpoint.expirations)

    def test_partial_parameters_and_nested_calls_store_no_payload(self):
        marker = "user-secret"
        for args in ({"Content": marker}, {"Path": " ", "Content": marker}):
            message = tool("Post", 1, name="call_mcp_tool", toolName="write_file", arguments=args)
            self.assertEqual(message["anonymous"], "name")
        messages = [
            message,
            command("Pre", 2, "npm run build " + marker),
            tool("Pre", 3, Path=marker + ".md", Content=marker),
            tool("Post", 4, Content=marker),
        ]
        m = delivered(*messages)
        self.assertNotIn(marker, str((messages, m._history, m.diagnostics())))
        self.assertNotIn("npm", str(m._history))

    def test_bad_optional_fields_cannot_break_the_next_batch(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            for fields in (dict(initial={}), dict(invocation="0"), dict(step=[]), dict(hint={})):
                emit(dict(start(1), **fields), folder)
            emit(start(2, hint="/build"), folder)
            m = Engine(0)
            m.feed_many(drain(folder, 2.1))
            self.assertEqual(m.pick(2.1), "build")
            self.assertEqual(m.seen, 1)

    def test_rejected_id_cannot_reappear_after_cancel_without_a_start(self):
        for who in ("root", "child"):
            with self.subTest(who=who):
                m = delivered(start(1, who), cancel(2), start(4, who, 12, "/build"))
                m.feed(tool("Post", 3.9, who, uid="old"))
                m.feed(tool("Post", 4.19, who, uid="old"))
                self.assertEqual(m.pick(4.2), "build")
                self.assertFalse(m.recent)
                m.feed(tool("Post", 4.3, who, uid="other"))
                self.assertEqual(m.counts["PostToolUse"], 1)
                m.feed(tool("Pre", 4.4, who, uid="old"))
                m.feed(tool("Post", 4.5, who, uid="old"))
                self.assertEqual(m.counts["PostToolUse"], 2)
                self.assertFalse(m.calls)

    def test_closed_ids_last_past_the_animation_timeout(self):
        for end, count in [(cancel(2), 0), (tool("Post", 2, uid="x"), 1)]:
            with self.subTest(reason=end["kind"]):
                m = delivered(tool("Pre", 1, uid="x"), end)
                m.pick(1801.2)
                m.feed(start(1801.9, steps=7, hint="/build"))
                m.feed(tool("Post", 1802.1, uid="x"))
                self.assertEqual(m.pick(1802.2), "build")
                self.assertEqual(m.counts["PostToolUse"], count)
                m.feed(tool("Pre", 1802.3, uid="x"))
                m.feed(tool("Post", 1802.4, uid="x"))
                self.assertEqual(m.counts["PostToolUse"], count + 1)
                m.feed(event("SessionStart", 1803))
                m.feed(tool("Post", 1803.1, uid="x"))
                self.assertEqual(m.counts["PostToolUse"], count + 2)

    def test_long_calls_outlive_their_animation(self):
        for uid in ("", "x"):
            with self.subTest(uid=uid):
                m = delivered(tool("Pre", 1, uid=uid, Path="notes.md"))
                self.assertEqual(m.pick(1801.1), "stale")
                self.assertEqual(m.pick(1861.1), "sleep")
                m.feed(tool("Post", 1861.2, uid=uid, Content="ok"))
                self.assertEqual(list(m.recent), [(1, "writing")])
                self.assertEqual(m.pick(1861.3), "review")
                self.assertFalse(m.calls)

    def test_first_child_message_can_be_a_model_response(self):
        for first, count in [(2.9, 0), (3.005, 2)]:
            with self.subTest(first=first):
                m = delivered(start(1), cancel(2), event("PostInvocation", first, "kid"),
                              start(3, steps=7), tool("Post", 3.01, "kid", uid="one"),
                              tool("Post", 3.2, "kid", uid="two"))
                self.assertEqual(m.counts["PostToolUse"], count)
                self.assertEqual(len(m.recent), count)

    def test_anonymous_matches_can_require_more_than_one_correction(self):
        for initial in ({"Path": "notes.md"}, {}):
            for third in (False, True):
                with self.subTest(initial=initial, third=third):
                    sequence = [
                        tool("Pre", 1, **initial), tool("Pre", 1.1, Path="app.py"),
                        tool("Post", 1.2, Content="unknown"),
                    ]
                    if third:
                        sequence += [tool("Pre", 1.3, Path="a.xlsx"), tool("Post", 1.4, Content="data")]
                    sequence.append(tool("Post", 1.5, Path="notes.md"))
                    m = delivered(*reversed(sequence))
                    self.assertFalse(m.calls)
                    self.assertEqual(len(m.recent), 2 + third)
                    self.assertEqual(m.counts["PostToolUse"], 2 + third)
                    self.assertEqual(m.pick(20), "stale")

    def test_nested_tools_match_on_inner_name_before_guessing_from_arguments(self):
        def wrapped(stage, at, name, **args):
            return tool(stage, at, name="call_mcp_tool", toolName=name, arguments=args)
        a = wrapped("Pre", 1, "read_file", Path="f.md")
        b = wrapped("Pre", 1.1, "write_file", Path="notes.md")
        c = wrapped("Post", 1.2, "write_file", Content="private")
        m = delivered(a, b, c)
        self.assertEqual(list(m.calls.values()), [(1, "read")])
        self.assertNotIn("write_file", str(c))
        m.feed(wrapped("Post", 1.3, "read_file"))
        self.assertFalse(m.calls)

    def test_late_unrelated_model_does_not_revive_an_expired_action(self):
        m = delivered(tool("Post", 2))
        self.assertEqual(m.pick(3.4), "review")
        other = [event(kind, t, "other") for t, kind in [(2.1, "PreInvocation"), (2.2, "PostInvocation")]]
        for e in other:
            e["root"] = e["agent"]
        m.feed_many(other)
        self.assertEqual(m.pick(3.5), "review")
        self.assertEqual(delivered(tool("Post", 2), start(2.1)).pick(3.5), "coding")

    def test_null_step_round_trips_across_versions(self):
        from hook import key

        events = [event(kind, t, toolName="write_file", stepIdx=None)
                  for kind, t in [("PreToolUse", 1), ("PostToolUse", 1.1)]]
        for leg in (0, 1):
            mixed = list(events)
            mixed[leg] = self.legacy(mixed[leg])
            mixed[leg]["call"] = key("write_fileNone")
            self.assertFalse(delivered(*mixed).calls)
            self.assertEqual(events[leg]["call"], key("write_fileNone"))
        self.assertFalse(delivered(events[0], tool("Post", 1.1)).calls)

    @staticmethod
    def legacy(entry):
        return {k: entry[k] for k in ("kind", "call", "agent", "root", "at", "state")}

    def test_legacy_result_prefers_matching_action(self):
        a = command("Pre", 1, "npm run build")
        b = command("Pre", 2, "pytest")
        c = self.legacy(command("Post", 2.01, "pytest"))
        m = delivered(a, b, c)
        self.assertEqual(list(m.calls.values()), [(1, "build")])
        m.feed(command("Post", 2.35, "npm run build"))
        self.assertFalse(m.calls)
        self.assertEqual(len(m.recent), 2)

    def test_distinguishable_legacy_starts_survive_upgrade(self):
        a = self.legacy(command("Pre", 1, "npm run build"))
        b = self.legacy(command("Pre", 2, "pytest"))
        m = delivered(a, b, command("Post", 2.01, "pytest"), command("Post", 2.35, "npm run build"))
        self.assertEqual(m.counts["PreToolUse"], 2)
        self.assertEqual(list(m.recent), [(1, "build"), (2, "tests")])
        self.assertFalse(m.calls)
        # Re-delivery with a known explicit ID still describes a single start.
        m = delivered(tool("Pre", 1, uid="x"), tool("Pre", 2, uid="x", Path="notes.md"))
        self.assertEqual(m.counts["PreToolUse"], 1)

    def test_a_long_anonymous_call_does_not_accumulate_unrelated_matches(self):
        m = delivered(command("Pre", 1, "npm run build"))
        for i in range(1600):
            t = 2 + i
            m.feed(command("Pre", t, "pytest"))
            m.feed(command("Post", t + 0.1, "pytest"))
            m.pick(t + 0.2)
        self.assertEqual(list(m.calls.values()), [(1, "build")])
        self.assertFalse(m._live.provisional)
        self.assertFalse(m._checkpoint.provisional)
        m.feed(command("Post", 1603, "npm run build"))
        self.assertEqual(m.counts["PostToolUse"], 1601)
        self.assertFalse(m.calls)

    def test_locked_queue_file_is_delivered_once_after_retry(self):
        from unittest.mock import patch

        for operation in ("read_bytes", "unlink"):
            with self.subTest(operation=operation), tempfile.TemporaryDirectory() as folder:
                path = Path(folder)
                row = tool("Post", 1, Path="notes.md")
                emit(row, path)
                with patch.object(Path, operation, side_effect=PermissionError("in use")):
                    self.assertEqual(drain(path, 1.1), [])
                self.assertEqual(drain(path, 1.2), [row])
                self.assertEqual(drain(path, 1.3), [])
                self.assertFalse(list(path.glob("m-*")))

    def test_identified_start_can_be_repeated_across_an_upgrade(self):
        for identity in ({"toolCallId": "call-123"}, {"stepIdx": 0}, {"stepIdx": 5}):
            def row(kind, at, old):
                item = event(kind + "ToolUse", at, toolName="run_command",
                             args={"CommandLine": "npm run build"}, **identity)
                return self.legacy(item) if old else item

            for first, second, end in itertools.product((False, True), repeat=3):
                with self.subTest(identity=identity, versions=(first, second, end)):
                    begin = row("Pre", 1, first)
                    repeat = row("Pre", 1.1, second)
                    finish = row("Post", 1.2, end)
                    for order in ((begin, repeat, finish), (finish, repeat, begin),
                                  (begin, dict(repeat, at=1), finish)):
                        m = delivered(*order)
                        self.assertEqual(m.counts["PreToolUse"], 1)
                        self.assertEqual(m.counts["PostToolUse"], 1)
                        self.assertFalse(m.calls)
                        self.assertEqual(list(m.recent), [(1, "build")])
                        m.feed(row("Post", 1.3, not end))
                        self.assertEqual(m.counts["PostToolUse"], 1)
                        m.feed(row("Pre", 2, not first))
                        m.feed(row("Post", 3, first))
                        self.assertEqual(m.counts["PostToolUse"], 2)
                        self.assertEqual(m.counts["PreToolUse"], 2)
                        self.assertFalse(m.calls)

    def test_concurrent_consumers_do_not_duplicate_anonymous_events(self):
        import os
        from concurrent.futures import ThreadPoolExecutor
        from threading import Event
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            row = tool("Post", 1, Content="ok")
            emit(row, folder)
            emit(row, folder)
            reading, resume = Event(), Event()
            read = Path.read_bytes

            def hold_first(path):
                data = read(path)
                if not reading.is_set():
                    reading.set()
                    self.assertTrue(resume.wait(10))
                return data

            with ThreadPoolExecutor(2) as pool, patch.object(Path, "read_bytes", hold_first):
                first = pool.submit(drain, folder, 2)
                try:
                    self.assertTrue(reading.wait(10))
                    second = pool.submit(drain, folder, 2).result(timeout=5)
                    if os.name == "nt":
                        self.assertEqual(second, [])
                finally:
                    resume.set()
                self.assertEqual(first.result(timeout=5) + second, [row, row])
            self.assertEqual(drain(folder, 2), [])
            self.assertFalse(list(folder.iterdir()))
            emit(row, folder)
            self.assertEqual(drain(folder, 2), [row])

    def test_repeated_start_preserves_strong_identity_for_later_calls(self):
        def row(kind, t, name, **identity):
            return event(kind + "ToolUse", t, toolName=name, **identity)

        first = row("Pre", 1, "tool1", stepIdx=2)
        m = delivered(self.legacy(first), dict(first, at=1.1),
                      row("Pre", 2, "tool", stepIdx=12), row("Pre", 3, "tool", toolCallId="tool12"))
        self.assertEqual(m.counts["PreToolUse"], 3)
        self.assertEqual(len(m.calls), 3)
        m.feed_many([row("Post", 4, "tool", stepIdx=12), row("Post", 5, "tool1", stepIdx=2),
                     row("Post", 6, "tool", toolCallId="tool12")])
        self.assertFalse(m.calls)
        self.assertEqual(m.counts["PostToolUse"], 3)

    def test_legacy_digest_may_also_be_an_explicit_id(self):
        # 1.2.0 did not distinguish a tool-name fallback from a real ID.
        first = tool("Pre", 1, uid="write_file", Path="notes.md")
        last = tool("Post", 1.2, uid="write_file", Path="notes.md")
        for a, b in ((self.legacy(first), last), (first, self.legacy(last))):
            for repeat in (False, True):
                m = delivered(a)
                if repeat:
                    m.feed(dict(first, at=1.1))
                m.feed(b)
                m.feed(dict(last, at=1.3))
                self.assertFalse(m.calls)
                self.assertEqual(m.counts["PreToolUse"], 1)
                self.assertEqual(m.counts["PostToolUse"], 1)
                self.assertEqual(list(m.recent), [(1, "writing")])
        # A known anonymous 1.2.1 task must remain independent.
        m = delivered(first, tool("Pre", 1.1, Path="app.py"), last)
        self.assertEqual(list(m.calls.values()), [(1.1, "coding")])

    def test_late_exact_matches_do_not_expand_an_earlier_ambiguity(self):
        for start in (
            [tool("Pre", 1, name="run_command")],
            [command("Pre", 1, "npm run build"), command("Pre", 1.1, "git status"),
             tool("Post", 1.2, name="run_command")],
        ):
            m = delivered(*start)
            initial = len(m._live.provisional)
            for i in range(100):
                m.feed_many([command("Pre", 2 + i, "pytest"), command("Post", 2.1 + i, "pytest")])
            self.assertEqual(len(m._live.provisional), initial)
            m.feed(command("Post", 102, "npm run build"))
            self.assertFalse(m.calls)
            self.assertFalse(m._live.provisional)

        # A start that predates the ambiguous receipt can still be needed
        # by that receipt. Keep the option of moving a later exact match.
        m = delivered(command("Pre", 1, "npm run build"), command("Pre", 1.1, "pytest"),
                      tool("Post", 1.2, name="run_command"), command("Pre", 1.3, "pytest"),
                      command("Post", 1.4, "pytest"), command("Post", 1.5, "npm run build"))
        self.assertFalse(m.calls)
        self.assertEqual(len(m.recent), 3)

    @staticmethod
    def shell_row(kind, at, action, old=False, **identity):
        row = event(kind + "ToolUse", at, toolName="run_command",
                    args={"CommandLine": action}, **identity)
        return EventOrder.legacy(row) if old else row

    def test_old_results_choose_actions_among_colliding_ids_and_steps(self):
        for step, uid in ((0, "run_command0"), (11, "run_command11"), (None, "run_command")):
            build = {} if step is None else {"stepIdx": step}
            test = {"toolCallId": uid}
            for reverse in (False, True):
                first, second = ("pytest", test), ("npm run build", build)
                if reverse:
                    first, second = second, first
                events = [
                    self.shell_row("Pre", 1, "npm run build", **build),
                    self.shell_row("Pre", 1.1, "pytest", **test),
                    self.shell_row("Post", 1.2, first[0], True, **first[1]),
                    self.shell_row("Post", 1.3, second[0], **second[1]),
                ]
                self.assertEqual(len({e["call"] for e in events}), 1)
                interim = delivered(*events[:3])
                self.assertEqual([s for _, s in interim.calls.values()], ["tests" if reverse else "build"])
                if first[1]:  # An anonymous result may represent another call.
                    interim.feed(dict(events[2], at=1.21))
                    self.assertEqual(interim.counts["PostToolUse"], 1)
                for order in itertools.permutations(events):
                    m = delivered(*order)
                    self.assertFalse(m.calls)
                    self.assertEqual(m.counts["PostToolUse"], 2)
                    self.assertEqual(list(m.recent), [(1, "build"), (1.1, "tests")])
                    self.assertEqual(m.pick(20), "stale")

    def test_distinct_starts_with_the_same_old_digest_stay_separate(self):
        for step in (None, 0):
            build = {} if step is None else {"stepIdx": step}
            test = {"toolCallId": "run_command" + ("" if step is None else str(step))}
            for first, second, reverse_start, reverse_end in itertools.product((False, True), repeat=4):
                starts = [("npm run build", first, build), ("pytest", second, test)]
                ends = list(starts)
                if reverse_start:
                    starts.reverse()
                if reverse_end:
                    ends.reverse()
                seq = [self.shell_row("Pre", 1 + i / 10, cmd, old, **meta)
                       for i, (cmd, old, meta) in enumerate(starts)]
                seq += [self.shell_row("Post", 2 + i / 10, cmd, **meta)
                        for i, (cmd, _, meta) in enumerate(ends)]
                with self.subTest(step=step, first=first, second=second, starts=reverse_start, ends=reverse_end):
                    for order in itertools.permutations(seq):
                        m = delivered(*order)
                        self.assertEqual(m.counts["PreToolUse"], 2)
                        self.assertEqual(m.counts["PostToolUse"], 2)
                        self.assertFalse(m.calls)
                        self.assertEqual(list(m.recent), [(e["at"], e["state"]) for e in seq[:2]])

    @staticmethod
    def nested_command(kind, t, cmd="", server="runner"):
        return tool(kind, t, name="call_mcp_tool", toolName="run_command", serverName=server,
                    arguments={"CommandLine": cmd} if cmd else {})

    def test_resolved_mcp_results_do_not_accumulate_behind_a_partial_command(self):
        nested = self.nested_command
        m = delivered(nested("Pre", 1))
        for i in range(900):
            t = 2 + i
            # With one possible server, omitting its name need not keep the pair alive.
            server = "runner" if i % 2 else ""
            m.feed_many([nested("Pre", t, "pytest"), nested("Post", t + 0.1, "pytest", server)])
        m.pick(2600)
        self.assertFalse(m._history)
        for view in (m._live, m._checkpoint):
            self.assertEqual(len(view.calls), 1)
            self.assertEqual(len(view.provisional), 0)
        m.feed(nested("Post", 2600.1, "npm run build"))
        self.assertFalse(m.calls)
        self.assertEqual(m.counts["PostToolUse"], 901)

    def test_mcp_with_incomplete_server_still_allows_later_correction(self):
        nested = self.nested_command
        m = delivered(nested("Pre", 1, "pytest", "a"), nested("Pre", 1.1, "pytest", "b"),
                      nested("Post", 1.2, "pytest", ""), nested("Post", 1.3, "pytest", "a"))
        self.assertEqual(len(m.recent), 2)
        self.assertFalse(m.calls)
        self.assertFalse(m._live.provisional)

    def test_canceled_name_digest_needs_new_id_and_action_to_block_redelivery(self):
        identity = {"toolCallId": "run_command"}
        old = self.shell_row("Post", 3.9, "pytest", True, **identity)
        self.assertEqual(old, self.shell_row("Post", 3.9, "pytest", True))
        restart = start(4, steps=12, hint="/build")
        retry = self.shell_row("Post", 4.19, "pytest", **identity)
        for order in itertools.permutations((start(1), cancel(2), restart, old, retry)):
            m = delivered(*order)
            self.assertEqual(m.pick(4.2), "build")
            self.assertFalse(m.recent)
            self.assertEqual(m.counts["PostToolUse"], 0)
        for fresh in (command("Post", 4.21, "pytest"),
                      self.shell_row("Post", 4.21, "pytest", toolCallId="fresh"),
                      self.shell_row("Post", 4.21, "git status", **identity),
                      self.shell_row("Post", 4.21, "pytest", True)):
            m = delivered(start(1), cancel(2), old, restart, fresh)
            self.assertEqual(m.counts["PostToolUse"], 1)
        m = delivered(start(1), cancel(2), old, restart)
        m.pick(2000)
        m.feed(dict(retry, at=2000.1))
        self.assertFalse(m.recent)
        m.feed(self.shell_row("Pre", 2001, "pytest", **identity))
        m.feed(dict(retry, at=2002))
        self.assertEqual(m.counts["PostToolUse"], 1)
        self.assertFalse(m.calls)
        m.feed(event("SessionStart", 2003))
        m.feed(dict(retry, at=2004))
        self.assertEqual(m.counts["PostToolUse"], 2)

    def test_unknown_legacy_tool_and_file_results_with_missing_arguments(self):
        for name, args in (("write_file", {"Path": "notes.md"}), ("read_file", {"Path": "a.xlsx"}),
                           ("custom_unknown_tool", {})):
            for identity in ({"toolCallId": "known"}, {"stepIdx": 0}, {}):
                for first in (0, 1):
                    rows = [event("PreToolUse", 1, toolName=name, args=args, **identity),
                            event("PostToolUse", 1.1, toolName=name, args={"Content": "done"}, **identity)]
                    rows[first] = self.legacy(rows[first])
                    m = delivered(*reversed(rows))
                    self.assertFalse(m.calls, (name, identity, first))
                    self.assertEqual(len(m.recent), 1)
                    self.assertEqual(m.counts["PostToolUse"], 1)

    def test_old_result_prefers_a_specific_action_over_a_generic_alias(self):
        for step in (None, 0):
            build = {} if step is None else {"stepIdx": step}
            uid = {"toolCallId": "run_command" + ("" if step is None else str(step))}
            a = self.shell_row("Pre", 1, "", **uid)
            b = self.shell_row("Pre", 1.1, "npm run build", **build)
            end = self.shell_row("Post", 1.2, "npm run build", True, **build)
            m = delivered(a, b, end)
            self.assertEqual(list(m.calls.values()), [(1, "run")])
            m.feed(self.shell_row("Post", 1.3, "pytest", **uid))
            self.assertFalse(m.calls)
            self.assertEqual(len(m.recent), 2)

    def test_old_builtin_tool_name_does_not_absorb_an_unrelated_id(self):
        for name, args in (("add_dependency", {}), ("pytest", {}), ("read_file", {"Path": "app.py"}),
                           ("write_file", {"Path": "app.py"})):
            for t1, t2 in ((1, 1.1), (1.1, 1)):
                a = self.legacy(tool("Pre", t1, name=name, **args))
                b = self.shell_row("Pre", t2, "npm run build", toolCallId=name)
                m = delivered(a, b)
                self.assertEqual(len(m.calls), 2, name)
                m.feed(self.legacy(tool("Post", 1.2, name=name, **args)))
                self.assertEqual(list(m.calls.values()), [(t2, "build")])
                m.feed(self.shell_row("Post", 1.3, "npm run build", toolCallId=name))
                self.assertFalse(m.calls)
                self.assertEqual(len(m.recent), 2)

    def test_old_canceled_name_is_scoped_to_the_agent_and_only_explicit_ids(self):
        for who in ("root", "kid"):
            row = tool("Post", 3.9, who, name="run_command", uid="run_command", CommandLine="pytest")
            retry = dict(row, at=4.19)
            m = delivered(start(1, who), cancel(2), self.legacy(row), start(4, who, 9, "/build"), retry)
            self.assertEqual(m.pick(4.2), "build")
            self.assertFalse(m.recent)
            other = "other"
            m.feed(start(4.3, other))
            m.feed(tool("Post", 4.4, other, name="run_command", uid="run_command", CommandLine="pytest"))
            m.feed(tool("Post", 4.5, who, name="run_command", CommandLine="pytest"))
            self.assertEqual(m.counts["PostToolUse"], 2)

    def test_promoted_last_anonymous_start_releases_its_partial_receipts(self):
        m = delivered(self.shell_row("Pre", 1, "npm run build", True),
                      self.shell_row("Pre", 1.1, "pytest", True, toolCallId="run_command"),
                      self.shell_row("Post", 1.15, "", True),
                      self.shell_row("Post", 1.2, "pytest", toolCallId="run_command"))
        m.pick(2600)
        self.assertFalse(m.calls)
        self.assertEqual(m.counts["PostToolUse"], 2)
        for view in (m._live, m._checkpoint):
            self.assertEqual(len(view.provisional), 0)

    def test_partial_repeats_of_closed_legacy_steps_do_not_become_new_tasks(self):
        for initial, repeat in (("npm run build", ""), ("", "npm run build")):
            m = delivered(self.shell_row("Pre", 1, initial, True, stepIdx=0),
                          self.shell_row("Post", 1.2, "npm run build", True, stepIdx=0),
                          self.shell_row("Post", 1.3, repeat, stepIdx=0))
            self.assertEqual(m.counts["PostToolUse"], 1)
            m.feed(self.shell_row("Post", 1.4, "pytest", toolCallId="run_command0"))
            self.assertEqual(m.counts["PostToolUse"], 2)
            self.assertFalse(m.calls)
