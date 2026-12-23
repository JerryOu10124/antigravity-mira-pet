"""A local state reducer. One root can have several simultaneous agents and tools."""

import json
import os
import time
from collections import Counter, deque
from copy import copy
from heapq import heappop, heappush, merge
from itertools import chain, islice
from typing import NamedTuple

from hook import EVENT_DIR, EVENTS, key as call_digest
from routes import MCP_WRAPPERS, READERS, SHELLS, TABLE, WRITERS, tool_action

LABELS = {
    "install": "安装依赖 · 拆包",
    "build": "构建项目 · 搭积木",
    "download": "下载文件",
    "upload": "上传文件",
    "sheets": "处理表格",
    "slides": "制作或查看演示",
    "database": "数据库操作",
    "camera": "截取画面",
    "audio": "处理音频",
    "terminal": "操作终端",
    "clean": "清理文件",
    "server": "服务与网络",
    "notes": "整理笔记",
    "puzzle": "拼图推演",
    "idea": "灵光一闪",
    "orb": "推敲思路",
    "folders": "整理目录",
    "inspect": "检查与审阅",
    "archive": "压缩与解压",
    "map": "地图与路线",
    "tools": "调整配置",
    "tea": "喝茶休息",
    "cloud": "容器与部署",
    "tablet": "处理图像与设计",
    "idle": "发呆",
    "sleep": "打盹",
    "startup": "会话启动",
    "thinking": "思考 · 模型调用中",
    "review": "模型返回 · 整理中",
    "read": "阅读文件",
    "search": "查找资料",
    "browse": "浏览网页",
    "plan": "写计划",
    "writing": "写文档",
    "coding": "写代码 · 编辑文件",
    "drawing": "作图",
    "video": "处理视频",
    "run": "执行命令",
    "tests": "运行测试",
    "fix": "调试修复",
    "git": "版本管理",
    "mcp": "调用外部工具",
    "team": "协作 · 子任务",
    "schedule": "设置定时任务",
    "ask": "等你回答",
    "background": "后台任务",
    "other": "使用工具",
    "done": "本轮完成",
    "error": "出现错误",
    "limited": "达到本轮上限",
    "stopped": "已取消",
    "paused": "本轮停止",
    "stale": "状态待更新",
}
GENERIC = {"other", "mcp", "run"}
ENDS = {"done", "error", "limited", "stopped", "paused"}
PRIO = {
    "ask": 100,
    "error": 90,
    "limited": 90,
    "stopped": 85,
    "drawing": 76,
    "video": 75,
    "tests": 74,
    "fix": 73,
    "coding": 72,
    "team": 54,
    "background": 48,
    "thinking": 35,
    "review": 30,
    "startup": 26,
}


MODEL = ("thinking", "puzzle", "notes", "orb", "idea")
GROUPS = {
    "思考和日常": "startup thinking puzzle notes orb idea review idle tea sleep",
    "开发和终端": "coding run terminal install build tests inspect fix git server tools cloud",
    "文件和数据": "read writing plan folders clean archive database sheets slides download upload",
    "浏览和创作": "browse search map camera drawing tablet audio video",
    "协作和结果": "team schedule ask mcp background other done error limited stopped paused stale",
}


def drain(folder=EVENT_DIR, now=None):
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    if folder.is_symlink():
        return []
    now = time.time() if now is None else now
    messages = list(folder.glob("m-*.json"))
    if not messages:
        return []
    if os.name != "nt":
        # Only one POSIX reader can successfully unlink each queue entry.
        return _consume(messages, now)
    # Windows may report a successful delete to two readers while the file
    # is still pending deletion. Claim the directory across threads/processes.
    # The OS removes the claim on close, including when a reader exits early.
    try:
        handle = os.open(folder / ".mira-reader", os.O_CREAT | os.O_EXCL | os.O_TEMPORARY | os.O_RDWR)
    except OSError:
        return []
    try:
        return _consume(messages, now)
    finally:
        os.close(handle)


def _consume(messages, now):
    out = []
    for p in messages:
        try:
            # A Windows file lock may block either read or removal. Consume a
            # message only after both succeed, otherwise retry on the next tick.
            raw = p.read_bytes() if not p.is_symlink() and p.stat().st_size < 1000 else None
            p.unlink()
        except OSError:
            continue
        if raw is None:
            continue
        try:
            e = json.loads(raw)
            if (
                isinstance(e, dict)
                and e.get("kind") in EVENTS
                and e.get("state") in LABELS
                and type(e.get("at")) in (int, float)
                and now - WINDOW < e["at"] <= now + 2
                and all(isinstance(e.get(n), str) for n in ("root", "agent"))
                and all(
                    isinstance(e.get(n, ""), str)
                    for n in ("call", "step", "initial", "group", "target", "server")
                )
                and all(type(e.get(n, 0)) is int for n in ("invocation", "variant"))
                and ("hint" not in e or e["hint"] in LABELS)
            ):
                out.append(e)
        except (ValueError, TypeError):
            pass
    return sorted(out, key=lambda e: e["at"])


# Use the same clock as drain(). A hook timestamp can be up to 2 s ahead.
WINDOW = 600


def _legacy_default(name):
    # Some names alone (e.g. pytest) are enough to identify the action.
    state, specific, _, _ = tool_action(name, {})
    return "" if specific else state


# Version 1.2.0 used the digest of the tool name as its fallback call ID.
# Recognize the exact fallback keys of supported tools, including JSON null.
_LEGACY_NAMES = {
    call_digest(name + suffix): (call_digest(name), _legacy_default(name))
    for name in set(TABLE).union(SHELLS, READERS, WRITERS, MCP_WRAPPERS)
    for suffix in ("", "None")
}
_ORDER = {
    "SessionStart": 0,
    "PreInvocation": 1,
    "PreToolUse": 2,
    "PostInvocation": 4,
    "PostToolUse": 5,
    "Stop": 6,
}


class _Event(NamedTuple):
    """Only sanitized hook fields. Tuple order also breaks ties across files."""

    at: float
    order: int
    root: str
    agent: str
    kind: str
    call: str
    mode: str
    invocation: int
    initial: str
    state: str
    hint: str
    variant: int
    failed: bool
    target: str
    server: str
    legacy_call: str
    partial: bool

    @classmethod
    def from_hook(cls, msg):
        kind, state = msg["kind"], msg["state"]
        # At a tie, cancel any starts before considering their results.
        order = 3 if kind == "Stop" and state == "stopped" else _ORDER[kind]
        call = msg.get("call", "")
        legacy_call = ""
        if msg.get("anonymous") in ("name", "action"):
            mode = msg["anonymous"]
            call = msg.get("group", call)
        elif msg.get("step"):
            mode = "step:" + msg["step"]
        elif msg.get("v") != 2 and call in _LEGACY_NAMES:
            legacy_call = call
            call, default = _LEGACY_NAMES[call]
            mode = "name" if state == default else "action"
        else:
            mode = "id" if msg.get("v") == 2 else "legacy"
        return cls(
            msg["at"], order, msg["root"], msg["agent"], kind, call, mode,
            msg.get("invocation", -1), msg.get("initial", ""), state, msg.get("hint", ""),
            msg.get("variant", 0), msg.get("failed") is True, msg.get("target", ""), msg.get("server", ""),
            legacy_call, msg.get("partial") is True,
        )


class _Tool(NamedTuple):
    owner: tuple
    call: str
    mode: str
    serial: int = 0
    target: str = ""
    server: str = ""
    legacy_call: str = ""
    legacy_state: str = ""

    def belongs_to(self, owner, call):
        return self.owner == owner and self.call == call and self.mode in ("name", "action", "legacy")


class _Result(NamedTuple):
    at: float
    action: str
    target: str
    server: str
    serial: int


class _Agent(NamedTuple):
    # Keep these small facts across the history cutoff. A real session start
    # resets them. Expiring an animation must never reopen its model call.
    began: float = -1
    stop: float = -1
    reason: str = ""
    canceled: float = -1
    model_at: float = -1
    invocation: int = -1
    initial: str = ""
    replied: bool = False


class _Clip(NamedTuple):
    owner: tuple
    state: str
    at: float
    start: float
    end: float
    serial: int


class _Activity:
    """Fold events in timestamp order. Neither frames nor delivery times are inputs."""

    def __init__(self, now):
        self.last = now
        self.last_event = 0
        self.seen = 0
        self.counts = Counter()
        self.recent = deque(maxlen=10)
        self.pending = deque(maxlen=3)
        self.agents = {}
        self.model_starts = {}
        self.calls = {}
        self.provisional = {}
        self.closed = {}
        self.canceled_names = set()
        self.partial_calls = set()
        self.legacy_digests = set()
        self.phases = {}
        self.flashes = {}
        self.time = float("-inf")
        self.expirations = []

    def clone(self):
        # All entries in the containers are immutable. Never share the containers.
        other = copy(self)
        other.__dict__ = {k: copy(v) for k, v in vars(self).items()}
        return other

    def _remember(self, table, key, value, until):
        getattr(self, table)[key] = value
        heappush(self.expirations, (until, self.seen, table, key, value))

    def advance(self, now):
        self.time = max(now, self.time)
        while self.expirations and self.expirations[0][0] < self.time:
            _, _, table, key, value = heappop(self.expirations)
            entries = getattr(self, table)
            if entries.get(key) == value:
                del entries[key]
        while self.pending and self.pending[0].end <= self.time:
            self.pending.popleft()

    def _observe(self, t, state):
        if state in GENERIC:
            self.counts["generic"] += 1
        self.recent.append((t, state))

    def _enqueue(self, who, t, state):
        if state == "ask":
            return
        # Anchor each clip to its completion, including when a batch is replayed.
        # A full queue keeps the last three clips, never an ever-growing delay.
        if self.pending and self.pending[-1][:2] == (who, state):
            self.pending.pop()
        if len(self.pending) == self.pending.maxlen:
            self.pending.popleft()
            next_start = self.pending[0].at
            for i, clip in enumerate(self.pending):
                start = max(clip.at, next_start)
                self.pending[i] = clip._replace(start=start, end=start + 1.18)
                next_start = start + 1.18
        start = t
        if self.pending:
            tail = self.pending[-1]
            self.pending[-1] = tail._replace(end=tail.start + 1.18)
            start = max(t, self.pending[-1].end)
        self.pending.append(_Clip(who, state, t, start, start + 1.3, self.seen))

    def _model(self, e, who, actor, stopped, canceled):
        t, number, steps = e.at, e.invocation, e.initial
        live = actor.model_at > stopped
        numbered = number >= 0 and actor.invocation >= 0
        distinct = steps and actor.initial and steps != actor.initial
        # One high-water mark per turn, even for a long series of model calls.
        identity = (who, steps) if steps and number >= 0 else None
        if identity is not None:
            previous = self.model_starts.get(identity)
            if previous is not None and number <= previous[1] and (
                previous[0] <= canceled or (previous[0] < actor.model_at and steps != actor.initial)
            ):
                return None
        if e.kind == "PostInvocation":
            if live and (distinct or (numbered and number != actor.invocation)):
                return None
            if not live and numbered and not distinct and number > actor.invocation:
                return actor._replace(invocation=number, initial=steps, replied=True)
            if actor.replied:
                return None
            if not live:
                return actor._replace(invocation=number, initial=steps, replied=True)
            return actor._replace(replied=True)
        if t == actor.model_at and steps == actor.initial and number == actor.invocation:
            return None
        if live and numbered and steps == actor.initial and number <= actor.invocation:
            return None
        if identity is not None:
            self.model_starts[identity] = t, number
        return actor._replace(model_at=t, invocation=number, initial=steps, replied=False)

    @staticmethod
    def _candidates(result, starts):
        """Prefer strong evidence; when it is missing keep chronological FIFO."""
        for key, (since, action) in starts.items():
            if since > result.at:
                continue
            if key.target and result.target and key.target != result.target:
                continue
            if key.server and result.server and key.server != result.server:
                continue
            exact = key.mode == "action" and action not in GENERIC
            if exact and result.action and action != result.action:
                continue
            yield (
                bool(result.target and not key.target),
                bool(result.server and not key.server),
                bool(result.action and not exact),
                since, key.serial, key,
            )

    def _match_anonymous(self, e, who):
        free = {k: v for k, v in self.calls.items() if k.belongs_to(who, e.call)}
        if not free:
            return None
        old = {k: v for k, v in self.provisional.items() if k.belongs_to(who, e.call)}
        paired = {k: v[0] for k, v in old.items()}
        action = e.state if e.mode == "action" and e.state not in GENERIC else ""
        new = _Result(e.at, action, e.target, e.server, self.seen + 1)
        if not old:
            choices = list(self._candidates(new, free))
            if not choices:
                return None
            # No earlier ambiguity, and every possible start is equivalent.
            # A long build shouldn't retain a history of unrelated short tests.
            if len({(k.mode, k.target, k.server, free[k][1]) for *_, k in choices}) == 1:
                return min(choices)[-1]

        # Find the shortest chain of compatible reassignments. For example,
        # two partial writes may have taken the starts that a later path
        # identifies. A result can only move to a start that existed then.
        queue = deque([None])
        parent = {}
        while queue:
            previous = queue.popleft()
            result = new if previous is None else old[previous][1]
            best = min(self._candidates(result, free), default=None)
            if best is not None:
                slot = best[-1]
                break
            for *_, key in sorted(self._candidates(result, paired)):
                if key not in parent:
                    parent[key] = previous
                    queue.append(key)
        else:
            return None

        # A start newer than all partial receipts can't resolve an earlier
        # ambiguity. Commit its exact action if every alternative can also
        # take any future result for this start, including nested MCP calls.
        if (
            previous is None and len(free) > 1 and action and slot.mode == "action"
            and free[slot][1] == action
            and all(receipt.at < free[slot][0] for _, receipt in old.values())
        ):
            alternatives = chain(self._candidates(new, free), self._candidates(new, paired))
            if all(
                (not k.target or k.target == slot.target) and (not k.server or k.server == slot.server)
                for *_, k in alternatives
            ):
                return slot

        # Walk back to the start paired with this completion. Preserve the
        # original playback time if a previous clip is still on screen.
        started = self.calls.pop(slot)
        while previous is not None:
            prior, receipt = old[previous]
            self.provisional[slot] = (started, receipt)
            for i, clip in enumerate(self.pending):
                if clip.serial == receipt.serial:
                    self.pending[i] = clip._replace(state=receipt.action or started[1])
            slot, started = previous, prior
            previous = parent[previous]
        self.provisional[slot] = (started, new)
        self.calls[slot] = started
        return slot

    def _legacy_match(self, e, who, entries):
        """A 1.2.0 digest can denote a name, an ID, or a name plus step."""
        digest = e.legacy_call or e.call
        incoming_old = e.mode == "legacy" or bool(e.legacy_call)
        if not incoming_old and (who, digest) not in self.legacy_digests:
            return None
        best = None
        for key, (at, state) in entries.items():
            if key.owner != who or (key.legacy_call or key.call) != digest:
                continue
            if not incoming_old and key.mode != "legacy" and not key.legacy_call:
                continue  # Two typed identities must agree exactly.
            if incoming_old and key.serial and e.kind == "PreToolUse":
                continue  # Independent anonymous starts must remain separate.
            weak = e.partial or key in self.partial_calls or e.state in GENERIC or state in GENERIC
            # 1.2.0 couldn't mark the default classification of a pathless
            # read/write. Permit it as a last resort for a result, never as
            # evidence for merging two different starts.
            if e.kind == "PostToolUse" and (
                e.mode == "name" or key.mode == "name"
                or (e.mode == "legacy" and e.state in ("coding", "read"))
                or (key.mode == "legacy" and state in ("coding", "read"))
            ):
                weak = True
            if e.state != state and not weak:
                continue
            rank = (e.state != state and e.state not in GENERIC, weak, at, key.serial, key)
            if best is None or rank < best:
                best = rank
        return best[-1] if best else None

    @staticmethod
    def _identity(e, who):
        # Different old calls may share the same digest. Keep the action
        # separate only for old identities, never split a known ID or step.
        return _Tool(who, e.call, e.mode, legacy_state=e.state if e.mode == "legacy" else "")

    def _tool(self, e, who):
        key = self._identity(e, who)
        result = e.kind == "PostToolUse"
        if e.mode in ("name", "action"):
            if e.legacy_call:
                known = self._legacy_match(e, who, self.calls)
                if known is not None and not known.serial:
                    return known
            if result:
                matched = self._match_anonymous(e, who)
                if matched is not None:
                    return matched
                if e.legacy_call:
                    known = self._legacy_match(e, who, self.closed)
                    if known is not None:
                        return known
            return key._replace(serial=self.seen + 1, target=e.target, server=e.server,
                                legacy_call=e.legacy_call)
        if key in self.calls:
            return key
        match = self._legacy_match(e, who, self.calls)
        if e.mode == "legacy":
            if match is None and result:
                match = self._legacy_match(e, who, self.closed)
            return match or key
        if match is not None:
            # Upgrade the matched start. Future typed calls with the same
            # 1.2.0 digest can then proceed independently.
            self.calls[key] = self._remove_call(match)
        elif result:
            if key in self.closed:
                return key
            legacy = self._legacy_match(e, who, self.closed)
            if legacy is not None:
                return legacy
            if e.mode == "id" and (who, e.call, e.state) in self.canceled_names:
                return None
        return key

    def _remove_call(self, key):
        started = self.calls.pop(key, None)
        self.partial_calls.discard(key)
        # A typed event can identify the last anonymous start just as a
        # completion can. Neither case needs any prior assignments after that.
        if started and self.provisional and key.mode in ("name", "action", "legacy"):
            if not any(k.belongs_to(key.owner, key.call) for k in self.calls):
                for k in list(self.provisional):
                    if k.belongs_to(key.owner, key.call):
                        del self.provisional[k]
        return started

    def _close(self, key, t, state=""):
        started = self._remove_call(key)
        if not key.serial:
            # Call identity belongs to the session, not the animation timer.
            action = started[1] if started and started[1] not in GENERIC else state
            self.closed[key] = t, action

    def _clear(self, who, include_children, t, reason):
        def affected(owner):
            return owner == who or (include_children and owner[0] == who[0])

        for key in list(self.calls):
            if affected(key.owner):
                if reason == "stopped" and key.legacy_call:
                    self.canceled_names.add((key.owner, key.legacy_call, self.calls[key][1]))
                self._close(key, t)
        for key in list(self.provisional):
            if affected(key.owner):
                del self.provisional[key]
        for entries in (self.phases, self.flashes):
            for owner in list(entries):
                if affected(owner):
                    del entries[owner]
        tail = None
        for clip in list(self.pending):
            if affected(clip.owner):
                self.pending.remove(clip)
                if reason == "done" and t - clip.at < 0.65:
                    tail = clip
        if tail:
            self.pending.append(tail)
        if reason == "startup":
            self.canceled_names = {item for item in self.canceled_names if not affected(item[0])}
            self.legacy_digests = {item for item in self.legacy_digests if not affected(item[0])}
            for owner in list(self.agents):
                if affected(owner):
                    del self.agents[owner]
            for key in list(self.model_starts):
                if affected(key[0]):
                    del self.model_starts[key]
            for key in list(self.closed):
                if affected(key.owner):
                    del self.closed[key]

    def apply(self, e):
        t, kind, state = e.at, e.kind, e.state
        self.advance(t)
        who, parent = (e.root, e.agent), (e.root, e.root)
        root = who == parent
        if kind == "SessionStart":
            self._clear(who, root, t, "startup")
        if kind in ("PreToolUse", "PostToolUse") and (e.mode == "legacy" or e.legacy_call):
            self.legacy_digests.add((who, e.legacy_call or e.call))
        actor = self.agents.get(who)
        leader = self.agents.get(parent, _Agent())
        if actor is None:
            # Even a rejected message is evidence of when a child first appeared.
            # The first notification need not be a tool completion.
            actor = _Agent()
            if not root and leader.canceled < leader.began <= t:
                actor = actor._replace(began=leader.began)
            self.agents[who] = actor
        stopped = actor.stop
        if leader.reason != "background":
            stopped = max(stopped, leader.stop)
        canceled = max(actor.canceled, leader.canceled)
        if kind == "Stop" and state == "stopped":
            if t <= canceled:
                return
            actor = actor._replace(canceled=t)
        elif canceled >= 0 and canceled >= actor.began and kind in ("PostInvocation", "PostToolUse", "Stop"):
            if kind == "PostToolUse":
                if e.legacy_call:
                    # This old record could also be an anonymous result. Only
                    # suppress a later explicit ID with the same action.
                    self.canceled_names.add((who, e.legacy_call, state))
                elif e.mode not in ("name", "action"):
                    self.closed[self._identity(e, who)] = t, state
            return
        if kind == "PostInvocation" and stopped >= 0 and stopped >= actor.began:
            return

        if kind in ("PreInvocation", "PostInvocation"):
            actor = self._model(e, who, actor, stopped, canceled)
            if actor is None:
                return
        if kind in ("PreToolUse", "PostToolUse"):
            tool = self._tool(e, who)
            if tool is None:
                return
            if kind == "PreToolUse":
                if tool in self.calls or t <= self.closed.get(tool, (-1, ""))[0]:
                    return
            elif tool in self.closed and tool not in self.calls:
                return

        self.last = max(t, self.last)
        self.last_event = t
        self.seen += 1
        self.counts[kind] += 1
        if kind == "Stop":
            self.agents[who] = actor._replace(stop=t, reason=state)
            self._clear(who, root and state != "background", t, state)
            if state == "background":
                self._remember("phases", who, (t, state, "", 0), t + 1860)
            elif root or state in ("error", "limited"):
                duration = {"error": 7, "limited": 7, "stopped": 3, "paused": 3}.get(state, 3.2)
                self._remember("flashes", who, (t, state, t + duration), t + duration)
            return

        if kind in ("PreInvocation", "PreToolUse", "SessionStart"):
            if stopped >= 0 and stopped >= actor.began:
                for item in list(self.pending):
                    if (item.owner == who or (root and item.owner[0] == e.root)) and item.at <= stopped:
                        self.pending.remove(item)
            actor = actor._replace(began=t)
            if not root and self.flashes.get(parent, (None,))[0] == leader.stop:
                self.flashes.pop(parent, None)
            flash_at, result, _ = self.flashes.get(who, (-1, "", 0))
            if not (kind == "PreInvocation" and result == "error" and flash_at > stopped):
                self.flashes.pop(who, None)
            # A short tool can remain visible into a model wait. Never extend
            # an expired clip, or restart the timer on the next invocation.
            if kind == "PreInvocation" and self.pending and self.pending[-1].owner == who:
                tail = self.pending[-1]
                self.pending[-1] = tail._replace(end=tail.start + 2.65)
        self.agents[who] = actor
        if kind == "PreToolUse":
            self.calls[tool] = t, state
            if e.partial:
                self.partial_calls.add(tool)
            self._observe(t, state)
            state = "review"
        elif kind == "PostToolUse":
            started = self.calls.get(tool)
            self._close(tool, t, state)
            if started:
                if state in GENERIC or (started[1] not in GENERIC and tool.mode != "name"):
                    state = started[1]
            else:
                self._observe(t, state)
            if e.failed:
                self._remember("flashes", who, (t, "error", t + 1.55), t + 1.55)
                self.pending = deque((p for p in self.pending if p.owner != who), maxlen=3)
            elif not started or t - started[0] < 1.3:
                self._enqueue(who, t, state)
            state = "review"

        variant = e.invocation if e.invocation >= 0 else e.variant
        lifetime = {"startup": 5, "review": 660}.get(state, 1860)
        self._remember("phases", who, (t, state, e.hint, variant), t + lifetime)

    def display(self, t):
        choices = []
        stale = False
        for at, state in self.calls.values():
            if t - at > 1860:
                continue
            if t - at > 1800:
                stale = True
            else:
                choices.append((PRIO.get(state, 65), at, state, "", 0))
        for at, state, hint, variant in self.phases.values():
            if t - at > (12 if state == "review" else 1800):
                stale = True
            else:
                choices.append((PRIO.get(state, 65), at, state, hint, variant))
        for at, state, end in self.flashes.values():
            if t < end:
                choices.append((PRIO.get(state, 18), at, state, "", 0))
        if choices:
            priority, at, state, hint, variant = max(choices)
        else:
            age = t - self.last
            priority = 0
            state = "stale" if stale else "sleep" if age >= 90 else "tea" if age >= 38 else "idle"

        if self.pending and priority <= 35 and state != "paused":
            clip = self.pending[0]
            if clip.start <= t < clip.end:
                return clip.state, "刚刚完成 · 模型调用中" if state == "thinking" else "刚刚完成"
        if state == "thinking":
            age = max(0, t - at)
            if hint and age < 4.5:
                return hint, "指令提示 · 模型调用中"
            return MODEL[(int(age / 3.2) + variant) % len(MODEL)], "模型调用中"
        return state, "当前状态"


class Engine:
    """Keep a checkpoint at the queue cutoff and a rewindable suffix."""

    _BLOCK = 1024

    def __init__(self, now=None):
        self.created = now if now is not None else time.time()
        self._checkpoint = _Activity(self.created)
        self._history = deque()
        self._prefix = 0
        self._shortcut = None
        self._live = _Activity(self.created)
        self.current = "idle"
        self.caption = "当前状态"

    @property
    def calls(self):
        return self._live.calls

    @property
    def recent(self):
        return self._live.recent

    @property
    def seen(self):
        return self._live.seen

    @property
    def counts(self):
        return self._live.counts

    @property
    def last_event(self):
        return self._live.last_event

    def feed(self, event):
        self.feed_many((event,))

    def feed_many(self, events):
        batch = sorted(_Event.from_hook(e) for e in events if e["at"] > self._checkpoint.time)
        if not batch:
            return
        offset = len(self._history)
        if batch[0].at < self._live.time or (self._history and batch[0] < self._history[-1]):
            # A rejected event can become valid once a previous start arrives.
            # Rebuild counters, recents and playback together, once per Qt tick.
            if self._shortcut and (
                batch[0].at < self._shortcut.time or batch[0] < self._history[self._prefix - 1]
            ):
                self._prefix = 0
                self._shortcut = None
            offset = self._prefix
            self._history = deque(merge(self._history, batch))
            self._live = (self._shortcut or self._checkpoint).clone()
            batch = islice(self._history, offset, None)
        else:
            self._history.extend(batch)
        # Most late writes miss a single tick. Keep at most one extra snapshot
        # so a busy ten-minute window needn't be replayed for each such write.
        blocks = (len(self._history) - self._prefix - 1) // self._BLOCK
        split = self._prefix + blocks * self._BLOCK
        for i, event in enumerate(batch, offset):
            if blocks and i == split:
                self._prefix = i
                self._shortcut = self._live.clone()
            self._live.apply(event)

    def pick(self, now=None):
        t = time.time() if now is None else now
        cutoff = t - WINDOW
        while self._history and self._history[0].at <= cutoff:
            self._checkpoint.apply(self._history.popleft())
            if self._prefix:
                self._prefix -= 1
                if not self._prefix:
                    self._shortcut = None
        self._checkpoint.advance(cutoff)
        self._live.advance(t)
        self.current, self.caption = self._live.display(t)
        return self.current

    def diagnostics(self, language="zh"):
        c = self.counts
        items = [
            f"模型调用 {c['PreInvocation']} 次",
            f"工具开始 {c['PreToolUse']} 次 · 结束 {c['PostToolUse']} 次",
            f"通用动作 {c['generic']} 次",
        ]
        if language == "en":
            items = [
                f"Model calls: {c['PreInvocation']}",
                f"Tools started: {c['PreToolUse']} · Finished: {c['PostToolUse']}",
                f"Generic actions: {c['generic']}",
            ]
        if not self.seen:
            items.append("等待首次事件 · 请打开新会话")
        elif not c["PreToolUse"] and not c["PostToolUse"]:
            items.append("尚未收到工具事件")
        elif not c["PreToolUse"]:
            items.append("只收到工具结束事件")
        return [translate(item, language) for item in items] + [
            time.strftime("%H:%M:%S", time.localtime(t)) + "  " + translate(LABELS[s], language)
            for t, s in reversed(self.recent)
        ]


ENGLISH = {
    "安装依赖 · 拆包": "Installing dependencies",
    "构建项目 · 搭积木": "Building a project",
    "下载文件": "Downloading files",
    "上传文件": "Uploading files",
    "处理表格": "Working with spreadsheets",
    "制作或查看演示": "Working with slides",
    "数据库操作": "Working with databases",
    "截取画面": "Taking a screenshot",
    "处理音频": "Processing audio",
    "操作终端": "Using the terminal",
    "清理文件": "Cleaning up files",
    "服务与网络": "Managing network services",
    "整理笔记": "Organizing notes",
    "拼图推演": "Solving a puzzle",
    "灵光一闪": "Having an idea",
    "推敲思路": "Thinking it through",
    "整理目录": "Organizing folders",
    "检查与审阅": "Reviewing work",
    "压缩与解压": "Packing or unpacking files",
    "地图与路线": "Planning a route",
    "调整配置": "Adjusting settings",
    "喝茶休息": "Tea break",
    "容器与部署": "Deploying containers",
    "处理图像与设计": "Editing images and designs",
    "发呆": "Daydreaming",
    "打盹": "Napping",
    "会话启动": "Starting a session",
    "思考 · 模型调用中": "Waiting for the model",
    "模型返回 · 整理中": "Reviewing the response",
    "阅读文件": "Reading files",
    "查找资料": "Searching for information",
    "浏览网页": "Browsing the web",
    "写计划": "Writing a plan",
    "写文档": "Writing a document",
    "写代码 · 编辑文件": "Editing code",
    "作图": "Drawing",
    "处理视频": "Processing video",
    "执行命令": "Running a command",
    "运行测试": "Running tests",
    "调试修复": "Debugging",
    "版本管理": "Managing versions",
    "调用外部工具": "Calling an external tool",
    "协作 · 子任务": "Working with teammates",
    "设置定时任务": "Scheduling a task",
    "等你回答": "Waiting for your reply",
    "后台任务": "Running a background task",
    "使用工具": "Using a tool",
    "本轮完成": "Turn complete",
    "出现错误": "Something went wrong",
    "达到本轮上限": "Turn limit reached",
    "已取消": "Canceled",
    "本轮停止": "Turn stopped",
    "状态待更新": "Waiting for an update",
    "思考和日常": "Thinking and breaks",
    "开发和终端": "Development and terminal",
    "文件和数据": "Files and data",
    "浏览和创作": "Browsing and media",
    "协作和结果": "Collaboration and results",
    "当前状态": "Now",
    "刚刚完成": "Just finished",
    "刚刚完成 · 模型调用中": "Just finished · Waiting for the model",
    "指令提示 · 模型调用中": "From your prompt · Waiting for the model",
    "模型调用中": "Waiting for the model",
    "等待首次事件 · 请打开新会话": "Start a new session to see activity",
    "尚未收到工具事件": "No tool activity yet",
    "只收到工具结束事件": "Only tool completions received",
    "Mira · 猫爪": "Mira · Paw",
    "显示 Mira": "Show Mira",
    "隐藏": "Hide",
    "移回当前屏幕": "Move to this screen",
    "退出浮窗": "Quit Mira",
    "已隐藏": "Hidden",
    "动作预览": "Preview",
    "演示中": "Previewing",
    "已启动，等候本机首个事件": "Ready, waiting for activity",
    "最近收到事件": "Last event",
    "拖动定位   右键菜单": "Drag to move · Right-click for options",
    "演示": "Preview",
    "最近事件": "Last event",
    "等待本机首个事件": "Waiting for activity",
    "最近动作与联动诊断": "Recent activity and diagnostics",
    "显示大小": "Window size",
    "试播动作 · 5 秒": "Preview for 5 seconds",
    "恢复自动切换": "Resume automatic switching",
    "继续动画": "Resume",
    "暂停动画": "Pause",
    "重置位置": "Reset position",
    "隐藏到托盘": "Hide in tray",
    "隐藏浮窗": "Hide Mira",
    "退出预览": "Exit preview",
    "关闭本次浮窗": "Quit Mira",
    "Mira 未启动": "Mira is not running",
    "未能联系 Mira，请用安装包里的 Open-Mira 启动浮窗。": "Could not reach Mira. Run Open-Mira from the installation package.",
}


def translate(text, language):
    return ENGLISH.get(text, text) if language == "en" else text
