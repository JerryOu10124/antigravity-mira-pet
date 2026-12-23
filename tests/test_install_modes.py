"""Check installer modes without modifying the current user's plugin."""
import sys
import subprocess
import venv
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import setup_pet


class InstallModes(unittest.TestCase):
    def test_restore_pip_and_select_qt_for_target_interpreter(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            folder = home / "runtime"
            py = folder / ("Scripts/python.exe" if setup_pet.WIN else "bin/python3")
            py.parent.mkdir(parents=True)
            py.touch()
            (folder / "pyvenv.cfg").touch()
            with (
                patch.object(setup_pet, "PRIVATE", home),
                patch.object(setup_pet, "BIN", folder),
                patch.object(setup_pet.subprocess, "check_output", return_value=b"14\n") as version,
                patch.object(setup_pet.subprocess, "run") as run,
            ):
                run.side_effect = [
                    setup_pet.subprocess.CompletedProcess([], rc) for rc in (0, 1, 1, 0, 0, 0, 0)
                ]
                setup_pet.prepare_runtime()
                self.assertEqual(version.call_args.args[0][0], str(py))
                self.assertIn("ensurepip", run.call_args_list[3].args[0])
                self.assertIn("PySide6-Essentials==6.11.1", run.call_args_list[5].args[0])

    def test_orphaned_pip_metadata_requires_verified_repair(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "Mira 🐾"
            venv.EnvBuilder(with_pip=True).create(folder)
            py = folder / ("Scripts/python.exe" if setup_pet.WIN else "bin/python3")
            site = next(folder.glob("**/site-packages/pip")).parent
            self.assertTrue(list(site.glob("pip-*.dist-info")))
            (site / "pip").rename(site / "pip-missing")
            setup_pet.ensure_pip(py)
            subprocess.run([str(py), "-I", "-X", "utf8", "-m", "pip", "--version"], check=True)

    def test_missing_base_python_preserves_old_environment(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            folder = home / "runtime"
            folder.mkdir()
            (folder / "pyvenv.cfg").write_text("home = missing")
            with (
                patch.object(setup_pet, "PRIVATE", home),
                patch.object(setup_pet, "BIN", folder),
                patch.object(setup_pet.venv.EnvBuilder, "create", side_effect=OSError("offline")),
            ):
                with self.assertRaisesRegex(OSError, "offline"):
                    setup_pet.prepare_runtime()
            saved = list(home.glob("runtime-backup-*/runtime/pyvenv.cfg"))
            self.assertEqual(len(saved), 1)
            self.assertEqual(saved[0].read_text(), "home = missing")

    def invoke(self, *args):
        with (
            patch.object(sys, "argv", ["setup_pet.py", *args]),
            patch.object(setup_pet, "prepare_runtime", return_value="python"),
            patch.object(setup_pet, "install") as install,
            patch.object(setup_pet.subprocess, "run") as run,
        ):
            setup_pet.main()
            return install, run

    def test_manual_install_still_does_not_launch(self):
        install, run = self.invoke()
        install.assert_called_once_with("python")
        run.assert_not_called()

    def test_open_uses_installed_copy(self):
        install, run = self.invoke("--open")
        install.assert_called_once_with("python")
        run.assert_called_once_with(
            ["python", "-B", "-E", "-s", str(setup_pet.TARGET / "scripts/control.py")],
            check=True,
        )

    def test_preview_does_not_install(self):
        install, run = self.invoke("--preview")
        install.assert_not_called()
        self.assertEqual(run.call_args.args[0][-1], "--preview")
