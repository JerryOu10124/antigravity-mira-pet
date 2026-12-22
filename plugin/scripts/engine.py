"""A local state reducer. One root can have several simultaneous agents and tools."""

import json
import time
from collections import Counter, deque

from hook import EVENT_DIR, EVENTS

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
                    and ("hint" not in e or e["hint"] in LABELS)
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
    """Prioritize live calls. Replay a bounded tail of fast tools over generic model waits."""

    def __init__(self, now=None):
        self.created = now if now is not None else time.time()
        self.last = self.created
        self.last_event = 0
        self.calls = {}
        self.phases = {}
        self.hints = {}
        self.variants = {}
        self.flashes = {}
        self.closed = {}
        self.stopped = {}
        self.began = {}
        self.recent = deque(maxlen=10)
        self.pending = deque(maxlen=3)
        self.counts = Counter()
        self.seen = 0
        self.current = "idle"
        self.caption = "当前状态"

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

    def observe(self, at, state):
        if state in {"other", "mcp", "run"}:
            self.counts["generic"] += 1
        self.recent.append((at, state))

    def enqueue(self, who, at, state, orphan):
        if state == "ask":
            return
        if self.pending and self.pending[-1][:2] == (who, state):
            self.pending[-1][2] = at
            return
        self.pending.append([who, state, at, None, orphan])

    def feed(self, e):
        r, a, t, k, s = e["root"], e["agent"], e["at"], e["kind"], e["state"]
        who = (r, a)
        self.last = max(t, self.last)
        self.last_event = max(t, self.last_event)
        self.seen += 1
        if t < max(self.stopped.get((r, r), 0), self.stopped.get(who, 0)):
            return
        self.counts[k] += 1
        if k == "Stop":
            if t < self.began.get(who, 0):
                return
            self.stopped[who] = t

            def here(key):
                return key[0] == r and (r == a or key[1] == a)

            for group in (self.calls, self.phases, self.flashes):
                for key in list(group):
                    if here(key) and group[key][0] <= t:
                        del group[key]
                        self.hints.pop(key[:2], None)
                        self.variants.pop(key[:2], None)
            # Retain just the last instant action before a normal completion.
            tail = None
            for item in list(self.pending):
                if here(item[0]) and item[2] <= t:
                    self.pending.remove(item)
                    if s == "done" and t - item[2] < 0.65:
                        tail = item
            if tail:
                self.pending.append(tail)
            if s == "background":
                self.phases[who] = (t, s)
            elif a == r or s in {"error", "limited"}:
                self.flashes[who] = (
                    t,
                    s,
                    t + {"error": 7, "limited": 7, "stopped": 3, "paused": 3}.get(s, 3.2),
                )
            return
        if k in ("PreInvocation", "SessionStart", "PreToolUse"):
            self.began[who] = max(t, self.began.get(who, 0))
            if self.flashes.get(who, (0, "", 0))[1] in ENDS and t >= self.flashes[who][0]:
                self.flashes.pop(who, None)
        if k in ("PreToolUse", "PostToolUse"):
            tool = (r, a, e.get("call", ""))
            if k == "PreToolUse":
                if t <= self.closed.get(tool, -1) or tool in self.calls:
                    return
                self.calls[tool] = (t, s)
                self.observe(t, s)
            else:
                if t <= self.closed.get(tool, -1) or (
                    tool in self.calls and t < self.calls[tool][0]
                ):
                    return
                self.closed[tool] = t
                started = self.calls.pop(tool, None)
                if started:
                    if s in {"other", "run", "mcp"} or started[1] not in {"other", "run", "mcp"}:
                        s = started[1]
                else:
                    self.observe(t, s)
                if e.get("failed"):
                    self.flashes[who] = (t, "error", t + 1.55)
                    self.pending = deque([p for p in self.pending if p[0] != who], maxlen=3)
                elif not started or t - started[0] < 1.3 or self.current != s:
                    self.enqueue(who, t, s, not started)
            s = "review"
        if t >= self.phases.get(who, (-1, ""))[0]:
            self.phases[who] = (t, s)
            self.hints.pop(who, None)
            self.variants.pop(who, None)
            if s == "thinking" and type(e.get("variant")) is int:
                self.variants[who] = e["variant"]
            if s == "thinking" and e.get("hint") in LABELS:
                self.hints[who] = e["hint"]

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
                if age > limit + 60 or (s == "startup" and age > 5):
                    del group[key]
                    self.hints.pop(key, None)
                    self.variants.pop(key, None)
                elif age > limit or (s == "review" and age > 12):
                    stale = True
                else:
                    priority = PRIO.get(s, 65)
                    choices.append((priority, at, s, key[:2]))
        for key, (at, s, end) in list(self.flashes.items()):
            if t >= end:
                del self.flashes[key]
            else:
                choices.append((PRIO.get(s, 18), at, s, key))
        if choices:
            priority, at, state, who = max(choices)
        else:
            priority, at, who = 0, t, None
            age = t - self.last
            state = "stale" if stale else "sleep" if age >= 90 else "tea" if age >= 38 else "idle"
        caption = "当前状态"
        # Never interrupt an ongoing tool, question, error, cancellation or limit.
        while self.pending:
            item = self.pending[0]
            owner, clip, end, start, orphan = item
            if t - end > 5.5 or (start is None and t - end > (0.95 if orphan else 3.5)):
                self.pending.popleft()
                continue
            if priority > 35 or state == "paused":
                break
            showing_model = state == "thinking"
            duration = 1.18 if len(self.pending) > 1 else (2.65 if showing_model else 1.3)
            if start is not None and t - start >= duration:
                self.pending.popleft()
                continue
            if start is None:
                item[3] = t
            state = clip
            caption = "刚刚完成" if not showing_model else "刚刚完成 · 模型调用中"
            break
        if state == "thinking":
            age = max(0, t - at)
            if who in self.hints and age < 4.5:
                state = self.hints[who]
                caption = "指令提示 · 模型调用中"
            else:
                state = MODEL[(int(age / 3.2) + self.variants.get(who, 0)) % len(MODEL)]
                caption = "模型调用中"
        self.current = state
        self.caption = caption
        return state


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
