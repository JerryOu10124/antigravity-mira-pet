"""A local state reducer. One root can have several simultaneous agents and tools."""

import json
import time

from hook import EVENT_DIR, EVENTS

LABELS = {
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


def drain(folder=EVENT_DIR, now=None):
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    if folder.is_symlink():
        return []
    now = time.time() if now is None else now
    out = []
    for p in folder.glob("m-*.json"):
        try:
            if not p.is_symlink() and p.stat().st_size < 1000:
                e = json.loads(p.read_bytes())
                if (
                    isinstance(e, dict)
                    and e.get("kind") in EVENTS
                    and e.get("state") in LABELS
                    and isinstance(e.get("at"), (int, float))
                    and now - 600 < e["at"] <= now + 2
                    and all(isinstance(e.get(n), str) for n in ("root", "agent"))
                    and isinstance(e.get("call", ""), str)
                ):
                    out.append(e)
        except (ValueError, OSError, TypeError):
            pass
        finally:
            try:
                p.unlink()
            except OSError:
                pass
    return sorted(out, key=lambda e: e["at"])


class Engine:
    def __init__(self, now=None):
        self.created = now if now is not None else time.time()
        self.last = self.created
        self.last_event = 0
        self.calls = {}
        self.phases = {}
        self.flashes = {}
        self.closed = {}
        self.stopped = {}
        self.began = {}
        self.active_since = self.created
        self.current = "idle"
        self.until = 0
        self.seen = 0

    def feed(self, e):
        r, a, t, k, s = e["root"], e["agent"], e["at"], e["kind"], e["state"]
        who = (r, a)
        self.last = max(t, self.last)
        self.last_event = max(t, self.last_event)
        self.seen += 1
        if t < max(self.stopped.get((r, r), 0), self.stopped.get(who, 0)):
            return
        if k == "Stop":
            if t < self.began.get(who, 0):
                return
            self.stopped[who] = t
            for group in (self.calls, self.phases, self.flashes):
                for key in list(group):
                    if key[0] == r and (r == a or key[1] == a) and group[key][0] <= t:
                        del group[key]
            if s == "background":
                self.phases[who] = (t, s)
            elif a == r or s in {"error", "limited"}:
                self.flashes[who] = (
                    t,
                    s,
                    t + ({"error": 7, "limited": 7, "stopped": 3, "paused": 3}.get(s, 3.2)),
                )
            return
        if k in ("PreInvocation", "SessionStart", "PreToolUse"):
            self.began[who] = max(t, self.began.get(who, 0))
            if self.flashes.get(who, (0, "", 0))[1] in ENDS and t >= self.flashes[who][0]:
                self.flashes.pop(who, None)
        if k in ("PreToolUse", "PostToolUse"):
            tool = (r, a, e.get("call", ""))
            if k == "PreToolUse":
                if t > self.closed.get(tool, 0):
                    self.calls[tool] = (t, s)
            else:
                self.closed[tool] = t
                started = self.calls.pop(tool, None)
                if e.get("failed"):
                    self.flashes[who] = (t, "error", t + 1.55)
                elif s != "ask" and started and t - started[0] < 0.92:
                    self.flashes[who] = (t, s, started[0] + 0.92)
            s = "review"
        if t >= self.phases.get(who, (0, ""))[0]:
            self.phases[who] = (t, s)

    def pick(self, now=None):
        t = time.time() if now is None else now
        for g in (self.stopped, self.closed, self.began):
            for x in list(g):
                if g[x] < t - 1800:
                    del g[x]
        choices = []
        stale = False
        for group in (self.phases, self.calls):
            for key, (at, s) in list(group.items()):
                age = t - at
                limit = 600 if s in ("review", "startup") else 1800
                if age > limit + 60:
                    del group[key]
                elif age > limit:
                    stale = True
                elif s == "startup" and age > 5:
                    del group[key]
                elif s == "review" and age > 12:
                    if not any(o[:2] == key for o in self.calls):
                        stale = True
                else:
                    choices.append((PRIO.get(s, 65), at, s))
        for key, (at, s, end) in list(self.flashes.items()):
            if t >= end:
                del self.flashes[key]
            else:
                choices.append((PRIO.get(s, 18 if s in ENDS else 64), at, s))
        if choices:
            next_state = max(choices)[2]
        elif stale:
            next_state = "stale"
        elif t - self.last >= 90:
            next_state = "sleep"
        else:
            next_state = "idle"
        if next_state != self.current:
            if (
                t < self.until
                and next_state not in ENDS | {"ask", "drawing", "video"}
                and self.current not in ENDS | {"ask", "idle", "sleep", "stale"}
            ):
                return self.current
            self.active_since = t
            self.current = next_state
            self.until = t + (0.12 if next_state in ("review", "thinking") else 0.46)
        return self.current
