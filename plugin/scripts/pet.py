"""Transparent desktop player for pre-rendered motion clips. Uses no network or browser."""

import json
import sys
import time
from pathlib import Path

from engine import LABELS, Engine, drain
from hook import BASE
from PySide6.QtCore import QLockFile, QPoint, Qt, QTimer
from PySide6.QtGui import QCursor, QGuiApplication, QMovie
from PySide6.QtWidgets import QApplication, QLabel, QMenu

ART = Path(__file__).resolve().parents[1] / "assets" / "states"
SETTINGS = BASE / "position.json"
FLAGS = (
    Qt.WindowType.FramelessWindowHint
    | Qt.WindowType.Tool
    | Qt.WindowType.WindowStaysOnTopHint
    | Qt.WindowType.WindowDoesNotAcceptFocus
    | Qt.WindowType.NoDropShadowWindowHint
)
DEMO = (
    "startup",
    "thinking",
    "read",
    "coding",
    "drawing",
    "browse",
    "run",
    "tests",
    "ask",
    "done",
    "idle",
    "sleep",
)
SIZES = (138, 184, 230, 276, 368)


class Mira(QLabel):
    def __init__(self, showcase=False):
        super().__init__(None, FLAGS)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow, True)
        self.setAlignment(Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignHCenter)
        self.setWindowTitle("Mira · 猫爪")
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self.menu)
        self.showcase = showcase
        self.engine = Engine()
        self.custom = None
        self.end = 0
        self.drag = None
        self.movie_now = None
        self.state = ""
        self.paused = False
        self.user_width = 184
        if not showcase:
            try:
                prefs = json.loads(SETTINGS.read_text("utf-8"))
                if prefs["width"] in SIZES:
                    self.user_width = prefs["width"]
                dest = QPoint(int(prefs["x"]), int(prefs["y"]))
            except (ValueError, KeyError, TypeError, OSError, OverflowError):
                dest = None
        else:
            self.user_width = 276
            dest = None
        self.resize_pet(self.user_width, False)
        if dest is None or not any(
            screen.availableGeometry().contains(
                dest + QPoint(self.width() // 2, self.height() // 2)
            )
            for screen in QGuiApplication.screens()
        ):
            self.home()
        else:
            self.move(dest)
        self.timer = QTimer(self)
        self.timer.setInterval(160)
        self.timer.timeout.connect(self.update_status)
        self.update_status()
        self.timer.start()

    def home(self):
        s = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        available = s.availableGeometry()
        self.move(
            available.center().x() + min(190, available.width() // 6) - self.width() // 2,
            available.bottom() - self.height() - 131,
        )

    def save(self):
        if self.showcase:
            return
        try:
            SETTINGS.write_text(
                json.dumps(dict(x=self.x(), y=self.y(), width=self.user_width)), encoding="utf-8"
            )
        except OSError:
            pass

    def resize_pet(self, width, persist=True):
        point = self.pos() + QPoint(self.width() // 2, self.height())
        self.user_width = width
        self.setFixedSize(width, round(width * 288 / 368))
        if self.movie_now:
            self.movie_now.setScaledSize(self.size())
        if persist:
            self.move(point - QPoint(self.width() // 2, self.height()))
            self.save()

    def play(self, state):
        if state == self.state:
            return
        new = QMovie(str(ART / (state + ".webp")))
        if not new.isValid():
            raise RuntimeError("Invalid motion clip " + state)
        new.setScaledSize(self.size())
        if self.movie_now:
            self.movie_now.stop()
            self.movie_now.deleteLater()
        self.movie_now = new
        self.setMovie(new)
        new.start()
        if self.paused:
            new.setPaused(True)
        self.state = state

    def update_status(self):
        t = time.time()
        if self.showcase:
            target = DEMO[int((t - self.engine.created) / 3.2) % len(DEMO)]
        else:
            for msg in drain(now=t):
                self.engine.feed(msg)
                self.custom = None
            target = self.engine.pick(t)
        if self.custom and t < self.end:
            target = self.custom
        else:
            self.custom = None
        self.play(target)
        prefix = "动作预览" if self.showcase or self.custom else "当前状态"
        if self.showcase or self.custom:
            status = "演示中"
        elif not self.engine.seen:
            status = "已启动，等候本机首个事件"
        else:
            status = "最近收到事件  " + time.strftime(
                "%H:%M:%S", time.localtime(self.engine.last_event)
            )
        self.setToolTip(prefix + " · " + LABELS[target] + "\n" + status + "\n拖动定位   右键菜单")

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag = event.globalPosition().toPoint() - self.pos()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)

    def mouseMoveEvent(self, event):
        if self.drag is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self.drag)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag = None
            self.setCursor(Qt.CursorShape.OpenHandCursor)
            self.save()

    def menu(self, point):
        menu = QMenu(self)
        head = menu.addAction(
            ("演示" if self.showcase or self.custom else "Mira") + " · " + LABELS[self.state]
        )
        head.setEnabled(False)
        if not self.showcase:
            live = menu.addAction(
                ("最近事件  " + time.strftime("%H:%M:%S", time.localtime(self.engine.last_event)))
                if self.engine.seen
                else "等待本机首个事件"
            )
            live.setEnabled(False)
        menu.addSeparator()
        sizes = menu.addMenu("显示大小")
        choices = {
            sizes.addAction(str(n) + " px" + ("    ✓" if n == self.user_width else "")): n
            for n in SIZES
        }
        preview = menu.addMenu("试播动作 · 5 秒")
        opts = {preview.addAction(LABELS[k]): k for k in LABELS}
        back = menu.addAction("恢复自动切换")
        hold = menu.addAction("继续动画" if self.paused else "暂停动画")
        reset = menu.addAction("重置位置")
        menu.addSeparator()
        leave = menu.addAction("退出预览" if self.showcase else "关闭本次浮窗")
        picked = menu.exec(self.mapToGlobal(point))
        if picked in choices:
            self.resize_pet(choices[picked])
        elif picked in opts:
            self.custom = opts[picked]
            self.end = time.time() + 5
            self.update_status()
        elif picked == back:
            self.custom = None
            self.update_status()
        elif picked == hold:
            self.paused = not self.paused
            self.movie_now.setPaused(self.paused)
        elif picked == reset:
            self.home()
            self.save()
        elif picked == leave:
            QApplication.quit()
        menu.deleteLater()

    def closeEvent(self, event):
        self.save()
        super().closeEvent(event)


if __name__ == "__main__":
    preview = "--preview" in sys.argv
    BASE.mkdir(mode=0o700, parents=True, exist_ok=True)
    app = QApplication(sys.argv)
    app.setApplicationName("Mira")
    if not preview:
        lock = QLockFile(str(BASE / "display.lock"))
        if not lock.tryLock(0):
            sys.exit(0)
    pet = Mira(preview)
    pet.show()
    if "--check" in sys.argv:
        QTimer.singleShot(950, app.quit)
    sys.exit(app.exec())
