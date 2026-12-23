"""Exercise the real Qt player on virtual monitors, without touching user settings."""

import importlib.util
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

SCRIPTS = Path(__file__).resolve().parents[1] / "plugin" / "scripts"


@unittest.skipUnless(importlib.util.find_spec("PySide6"), "Requires the Mira Qt runtime")
class DisplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication

        cls.scales = (1, 1.25, 1.5, 1.75, 2, 2.5)
        cls.screens = [
            dict(
                name=f"screen{i}",
                x=i * 1920,
                y=0,
                width=1920,
                height=1080,
                logicalDpi=int(96 * scale),
                logicalBaseDpi=96,
                dpr=1,
            )
            for i, scale in enumerate(cls.scales)
        ]
        # Qt splits platform arguments at colons, including Windows drive letters.
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ):
            for key in ("QT_SCREEN_SCALE_FACTORS", "QT_FONT_DPI", "QT_SCALE_FACTOR"):
                os.environ.pop(key, None)
            os.environ["QT_SCALE_FACTOR_ROUNDING_POLICY"] = "PassThrough"
            original = Path.cwd()
            try:
                os.chdir(folder)
                Path("screens.json").write_text(json.dumps({"screens": cls.screens}))
                cls.app = QApplication(["mira-test", "-platform", "offscreen:configfile=screens.json"])
            finally:
                os.chdir(original)

    def test_hidden_tray_tracks_events_and_language(self):
        with patch.object(sys, "path", [str(SCRIPTS), *sys.path]):
            import control
            import pet
            from hook import simplify

        with (
            tempfile.TemporaryDirectory() as folder,
            patch.object(control, "INBOX", Path(folder) / "controls"),
            patch.object(pet, "SETTINGS", Path(folder) / "position.json"),
            patch.object(pet, "drain", return_value=[]) as drain,
            patch.object(pet.QSystemTrayIcon, "isSystemTrayAvailable", return_value=False),
        ):
            window = pet.Mira()
            window.timer.stop()
            window.tray = Mock()
            window.tray_menu = pet.QMenu(window)
            try:
                window.show()
                window.command("hide")
                event = simplify({"hookEventName": "PreToolUse", "toolCall": {"name": "edit_file"}})
                drain.side_effect = [[event], [], []]
                window.update_status()
                status = window.command("language", "en")
                self.assertFalse(status["visible"])
                self.assertIn("Editing code", status["caption"])
                tooltip = window.tray.setToolTip.call_args.args[0]
                self.assertIn("Editing code", tooltip)
                self.assertNotRegex(tooltip, "[一-鿿]")
                self.assertEqual(window.tray_menu.actions()[0].text(), "Show Mira")
                self.assertEqual(window.command("show")["state"], "coding")
            finally:
                window.close()

    def test_paused_frame_follows_monitor_and_size(self):
        from PySide6.QtCore import QPoint, Qt
        from PySide6.QtGui import QImage, QImageReader

        with patch.object(sys, "path", [str(SCRIPTS), *sys.path]):
            from pet import ART, SIZES, Mira

        app, screens, scales = self.app, self.screens, self.scales
        pet = Mira(showcase=True)
        self.addCleanup(pet.close)
        pet.timer.stop()
        pet.resize_pet(184)
        pet.show()
        pet.play("build")
        pet.command("pause")
        native = QImageReader(str(ART / "build.webp")).read().convertToFormat(
            QImage.Format.Format_ARGB32_Premultiplied
        )
        self.assertEqual(len(app.screens()), len(scales))
        for i in (*range(len(scales)), 0):
            pet.move(screens[i]["x"] + 200, 100)
            app.processEvents()
            self.assertEqual(pet.devicePixelRatioF(), scales[i])
            # Check the move first, before a resize can cause a second repaint.
            for width in (pet.width(), *SIZES):
                with self.subTest(scale=scales[i], width=width):
                    anchor = pet.pos() + QPoint(pet.width() // 2, pet.height())
                    if width != pet.width():
                        pet.resize_pet(width)
                        app.processEvents()
                    self.assertEqual(pet.width(), width)
                    self.assertEqual(pet.pos() + QPoint(width // 2, pet.height()), anchor)
                    self.assertTrue(pet.paused)
                    self.assertEqual(pet.movie_now.currentFrameNumber(), 0)
                    actual = pet.grab().toImage()
                    self.assertEqual(actual.size(), pet.size() * scales[i])
                    expected = native.scaled(
                        actual.size(),
                        Qt.AspectRatioMode.IgnoreAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                    actual.setDevicePixelRatio(1)
                    self.assertEqual(actual, expected)


if __name__ == "__main__":
    unittest.main()
