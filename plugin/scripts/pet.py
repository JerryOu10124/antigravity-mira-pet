"""Transparent desktop player for pre-rendered motion clips. Uses no network or browser."""

import json
import sys
import time
from pathlib import Path

from control import SIZES, inbox, language, process_controls, save_language
from engine import GROUPS, LABELS, Engine, drain, translate
from hook import BASE
from PySide6.QtCore import QLockFile, QPoint, Qt, QTimer
from PySide6.QtGui import QCursor, QGuiApplication, QIcon, QMovie, QPainter
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon, QWidget

ART = Path(__file__).resolve().parents[1] / "assets" / "states"
SETTINGS = BASE / "position.json"
FLAGS = (
    Qt.WindowType.FramelessWindowHint
    | Qt.WindowType.Tool
    | Qt.WindowType.WindowStaysOnTopHint
    | Qt.WindowType.WindowDoesNotAcceptFocus
    | Qt.WindowType.NoDropShadowWindowHint
)
INTRO = "startup puzzle notes idea install build download upload coding terminal inspect archive audio clean map tea".split()
DEMO = tuple(INTRO + [k for k in LABELS if k not in INTRO])
ICON = ART.parent / "logo.svg"


class Mira(QWidget):
    def __init__(self, showcase=False):
        super().__init__(None, FLAGS)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow, True)
        self.language = language()
        self.setWindowTitle(self.t("Mira · 猫爪"))
        self.setWindowIcon(QIcon(str(ICON)))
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
        self.timer.setInterval(120)
        self.timer.timeout.connect(self.update_status)
        self.update_status()
        self.timer.start()
        self.tray = None
        if not showcase:
            inbox()
            self.timer.timeout.connect(self.handle_commands)
            if QSystemTrayIcon.isSystemTrayAvailable():
                self.tray = QSystemTrayIcon(QIcon(str(ICON)), self)
                self.tray_menu = QMenu(self)
                self.populate_tray()
                self.tray.setContextMenu(self.tray_menu)
                self.tray.activated.connect(self.tray_click)
                self.tray.setToolTip(self.t("Mira · 猫爪"))
                self.tray.show()

    def t(self, text):
        return translate(text, self.language)

    def populate_tray(self):
        self.tray_menu.clear()
        for label, token in [
            (self.t("显示 Mira"), "show"),
            (self.t("隐藏"), "hide"),
            (self.t("移回当前屏幕"), "home"),
        ]:
            self.tray_menu.addAction(label, lambda _=False, cmd=token: self.command(cmd))
        self.tray_menu.addSeparator()
        self.tray_menu.addAction(self.t("退出浮窗"), QApplication.quit)

    def tray_click(self, kind):
        if kind == QSystemTrayIcon.ActivationReason.Trigger:
            self.command("show" if self.isHidden() else "hide")

    def handle_commands(self):
        try:
            process_controls(self.command)
        except OSError:
            pass

    def command(self, action, value=None):
        if action == "language":
            if not self.showcase:
                save_language(value)
            self.language = value
            self.setWindowTitle(self.t("Mira · 猫爪"))
            if self.tray:
                self.populate_tray()
            self.update_status()
        if action == "home":
            self.home()
            self.save()
        if action in ("show", "home", "preview"):
            if not any(
                screen.availableGeometry().contains(self.geometry().center())
                for screen in QGuiApplication.screens()
            ):
                self.home()
            self.showNormal()
            self.raise_()
        elif action == "hide":
            self.hide()
        elif action == "resize":
            self.resize_pet(value)
        elif action == "auto":
            self.custom = None
        if action == "preview":
            self.custom = value
            self.end = time.time() + 5
        if action in ("pause", "resume", "preview"):
            self.paused = action == "pause"
            self.movie_now.setPaused(self.paused)
        if action in ("auto", "preview", "show", "hide", "home"):
            self.update_status()
        return {
            "running": True,
            "language": self.language,
            "visible": self.isVisible(),
            "paused": self.paused,
            "width": self.user_width,
            "state": self.state if self.isVisible() else self.engine.current,
            "caption": self.status_label(),
            "recent": self.engine.diagnostics(self.language),
        }

    def status_label(self):
        if self.isHidden() and not self.showcase:
            return self.t("已隐藏") + " · " + self.t(LABELS[self.engine.current])
        title = self.t("动作预览") if self.showcase or self.custom else self.t(self.engine.caption)
        if self.state == "thinking":
            return self.t(LABELS[self.state])
        return title + " · " + self.t(LABELS[self.state])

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
        if persist:
            self.move(point - QPoint(self.width() // 2, self.height()))
            self.save()

    def paintEvent(self, event):
        if not self.movie_now:
            return
        # Keep the native movie frame. A screen change can repaint even a paused frame.
        ratio = self.devicePixelRatioF()
        image = self.movie_now.currentImage().scaled(
            self.size() * ratio,
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        image.setDevicePixelRatio(ratio)
        with QPainter(self) as painter:
            painter.drawImage(0, 0, image)

    def play(self, state):
        if state == self.state:
            return
        new = QMovie(str(ART / (state + ".webp")))
        if not new.isValid():
            raise RuntimeError("Invalid motion clip " + state)
        if self.movie_now:
            self.movie_now.stop()
            self.movie_now.deleteLater()
        self.movie_now = new
        new.frameChanged.connect(self.update)
        new.start()
        if self.paused:
            new.setPaused(True)
        self.state = state

    def update_status(self):
        t = time.time()
        if self.showcase:
            target = DEMO[int((t - self.engine.created) / 3.2) % len(DEMO)]
        else:
            batch = drain(now=t)
            if batch:
                self.engine.feed_many(batch)
                self.custom = None
            target = self.engine.pick(t)
        if self.custom and t < self.end:
            target = self.custom
        else:
            self.custom = None
        # Hidden windows still need fresh status text, but no new movie.
        if not self.isHidden() or not self.movie_now:
            self.play(target)
        if self.movie_now:
            if self.paused or self.isHidden():
                if self.movie_now.state() == QMovie.MovieState.Running:
                    self.movie_now.setPaused(True)
            elif self.movie_now.state() == QMovie.MovieState.Paused:
                self.movie_now.setPaused(False)
        if getattr(self, "tray", None):
            self.tray.setToolTip("Mira · " + self.status_label())
        if self.showcase or self.custom:
            status = self.t("演示中")
        elif not self.engine.seen:
            status = self.t("已启动，等候本机首个事件")
        else:
            status = self.t("最近收到事件") + "  " + time.strftime(
                "%H:%M:%S", time.localtime(self.engine.last_event)
            )
        self.setToolTip(self.status_label() + "\n" + status + "\n" + self.t("拖动定位   右键菜单"))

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
            (self.t("演示") if self.showcase or self.custom else "Mira") + " · " + self.t(LABELS[self.state])
        )
        head.setEnabled(False)
        if not self.showcase:
            live = menu.addAction(
                (self.t("最近事件") + "  " + time.strftime("%H:%M:%S", time.localtime(self.engine.last_event)))
                if self.engine.seen
                else self.t("等待本机首个事件")
            )
            live.setEnabled(False)
            log = menu.addMenu(self.t("最近动作与联动诊断"))
            for line in self.engine.diagnostics(self.language):
                log.addAction(line).setEnabled(False)
        menu.addSeparator()
        languages = menu.addMenu("Language / 语言")
        language_actions = {}
        for code, name in (("zh", "中文"), ("en", "English")):
            option = languages.addAction(name)
            option.setCheckable(True)
            option.setChecked(code == self.language)
            language_actions[option] = code
        sizes = menu.addMenu(self.t("显示大小"))
        choices = {
            sizes.addAction(str(n) + " px" + ("    ✓" if n == self.user_width else "")): n
            for n in SIZES
        }
        preview = menu.addMenu(self.t("试播动作 · 5 秒"))
        opts = {}
        for title, keys in GROUPS.items():
            group = preview.addMenu(self.t(title))
            for k in keys.split():
                opts[group.addAction(self.t(LABELS[k]))] = k
        back = menu.addAction(self.t("恢复自动切换"))
        hold = menu.addAction(self.t("继续动画") if self.paused else self.t("暂停动画"))
        reset = menu.addAction(self.t("重置位置"))
        menu.addSeparator()
        hide = (
            menu.addAction(self.t("隐藏到托盘") if self.tray else self.t("隐藏浮窗")) if not self.showcase else None
        )
        leave = menu.addAction(self.t("退出预览") if self.showcase else self.t("关闭本次浮窗"))
        picked = menu.exec(self.mapToGlobal(point))
        if picked in language_actions:
            self.command("language", language_actions[picked])
        elif picked in choices:
            self.resize_pet(choices[picked])
        elif picked in opts:
            self.command("preview", opts[picked])
        elif picked == back:
            self.custom = None
            self.update_status()
        elif picked == hold:
            self.paused = not self.paused
            self.movie_now.setPaused(self.paused)
        elif picked == reset:
            self.home()
            self.save()
        elif hide and picked == hide:
            self.command("hide")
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
        app.setQuitOnLastWindowClosed(False)
        lock = QLockFile(str(BASE / "display.lock"))
        if not lock.tryLock(0):
            sys.exit(0)
    pet = Mira(preview)
    pet.show()
    pet.update_status()
    if "--check" in sys.argv:
        QTimer.singleShot(950, app.quit)
    sys.exit(app.exec())
