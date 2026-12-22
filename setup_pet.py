"""Install Mira in the current user's Antigravity App. No user config patching."""

import argparse
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import venv
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLUGIN = HERE / "plugin"
PRIVATE = Path.home() / ".mira-paw"
BIN = PRIVATE / "runtime"
ROOT = Path.home() / ".gemini" / "config" / "plugins"
TARGET = ROOT / "mira-paw"
EVENTS = ("SessionStart", "PreInvocation", "PostInvocation", "PreToolUse", "PostToolUse", "Stop")
WIN = os.name == "nt"
ORIGINAL_ART = "d2442c27b3b9a27c1726b03212ddbb4e95207705e3ac13c8096e908b638435a8"
SMALL_PIN_ART = "941afbe974d03d01fa5e00156e63da47e634d53a0cc4aa8656866a3135943285"
WHITE_PIN_ART = "af53542084daf0ac2eb55fa19c0a8b70962a4d7c2cf84008692bf44149f31802"


def art_digest(folder):
    files = sorted(folder.glob("*.webp"))
    if len(files) != 29 or any(p.is_symlink() or not p.is_file() for p in files):
        return None
    return sha256(
        b"".join(p.name.encode() + sha256(p.read_bytes()).digest() for p in files)
    ).hexdigest()


def update_art():
    """Apply this visual revision to an unmodified animation set only."""
    assets = TARGET / "assets"
    current = assets / "states"
    if any(
        p.is_symlink() or not p.is_dir() or p.resolve() != p.absolute()
        for p in (TARGET, assets, current)
    ):
        raise RuntimeError("Unexpected Mira location. No changes made.")
    if json.loads((TARGET / "plugin.json").read_text("utf-8")).get("name") != "mira-paw":
        raise RuntimeError("Different plugin at this location. No changes made.")
    version = art_digest(current)
    if version == WHITE_PIN_ART:
        print("Mira already uses the classic white star pin.")
        return
    if version not in (ORIGINAL_ART, SMALL_PIN_ART):
        raise RuntimeError("Unrecognized or customized animations. No changes made.")
    source = PLUGIN / "assets" / "states"
    if art_digest(source) != WHITE_PIN_ART:
        raise RuntimeError("Incomplete update. Extract the entire ZIP first.")
    tmp = Path(tempfile.mkdtemp(prefix=".mira-art-", dir=assets))
    staged = tmp / "new"
    backup = tmp / "old"
    try:
        staged.mkdir()
        for p in source.glob("*.webp"):
            shutil.copyfile(p, staged / p.name)
        for p in current.iterdir():
            if p.name in (".DS_Store", "Thumbs.db") and p.is_file() and not p.is_symlink():
                shutil.copy2(p, staged / p.name)
            elif not (staged / p.name).is_file():
                raise RuntimeError("Extra files in the animation folder. No changes made.")
        if art_digest(staged) != WHITE_PIN_ART or art_digest(current) != version:
            raise RuntimeError("Animation verification failed. No changes made.")
        current.rename(backup)
        try:
            staged.rename(current)
        except BaseException:
            backup.rename(current)
            raise
    finally:
        # Leave originals available if the OS also refused the rollback.
        if not backup.exists() or not staged.exists():
            shutil.rmtree(tmp, ignore_errors=True)
    print("Mira animations updated. Restart Antigravity. Your settings are unchanged.")


def prepare_runtime():
    if not (3, 10) <= sys.version_info[:2] < (3, 15):
        raise RuntimeError("Choose Python 3.10 to 3.14, preferably 3.12.")
    if PRIVATE.is_symlink() or BIN.is_symlink():
        raise RuntimeError("Unexpected linked runtime path.")
    PRIVATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    py = BIN / ("Scripts/python.exe" if WIN else "bin/python3")
    if not py.is_file():
        if BIN.exists() and not (BIN / "pyvenv.cfg").exists():
            raise RuntimeError(
                "Existing runtime directory has an unexpected format. Nothing was replaced."
            )
        print("Creating isolated local Python environment...", flush=True)
        venv.EnvBuilder(with_pip=True, symlinks=not WIN).create(BIN)
    if not py.exists():
        raise RuntimeError("Could not create virtual environment.")
    check = [
        str(py),
        "-I",
        "-c",
        "from PySide6.QtWidgets import QApplication; from PySide6.QtGui import QMovie",
    ]
    if subprocess.run(check, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode:
        version = "6.9.3" if sys.version_info[:2] < (3, 14) else "6.11.1"
        print("Downloading the Qt window runtime from PyPI...", flush=True)
        subprocess.run(
            [
                str(py),
                "-I",
                "-m",
                "pip",
                "install",
                "--only-binary=:all:",
                "--disable-pip-version-check",
                "PySide6-Essentials==" + version,
            ],
            check=True,
        )
    subprocess.run(check, check=True)
    return py


def configure(folder, py):
    # Native hooks are run by cmd.exe on Windows and /bin/sh on macOS.
    if WIN and "%" in str(py):
        raise RuntimeError("Cannot safely quote percent signs in a Windows Python path.")
    exe = '"' + str(py) + '"' if WIN else shlex.quote(str(py))
    handler = {"type": "command", "command": exe + " -I -S ./scripts/hook.py", "timeout": 3}
    hooks = {
        e: (
            [{"matcher": "*", "hooks": [handler]}]
            if e in ("PreToolUse", "PostToolUse")
            else [handler]
        )
        for e in EVENTS
    }
    (folder / "hooks.json").write_text(json.dumps({"mira-paw": hooks}, indent=2), encoding="utf-8")
    gui = Path(py)
    if WIN and gui.with_name("pythonw.exe").is_file():
        gui = gui.with_name("pythonw.exe")
    meta = {
        "display_name": "Mira · 猫爪",
        "description": "Transparent desktop companion showing local agent activity.",
        "command": str(gui),
        "args": ["-B", "-E", "-s", "../../scripts/pet.py"],
        "restart_policy": "never",
    }
    side = folder / "sidecars" / "mira"
    side.mkdir(parents=True, exist_ok=True)
    (side / "sidecar.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def install(py):
    if TARGET.exists() or TARGET.is_symlink():
        raise RuntimeError("Plugin already exists. Existing files were not changed.")
    ROOT.mkdir(parents=True, exist_ok=True)
    # Stage away from the discovered plugin roots, then rename the directory once.
    with tempfile.TemporaryDirectory(prefix=".mira-stage-", dir=ROOT.parent) as tmp:
        staged = Path(tmp) / "mira-paw"
        shutil.copytree(PLUGIN, staged, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        configure(staged, py)
        meta = json.loads((staged / "plugin.json").read_text(encoding="utf-8"))
        if (
            meta["name"] != "mira-paw"
            or len(list((staged / "assets/states").glob("*.webp"))) != 29
        ):
            raise RuntimeError(
                "Incomplete plugin. Please extract the whole ZIP before installing."
            )
        subprocess.run(
            [str(py), "-B", "-E", "-s", str(staged / "scripts/pet.py"), "--preview", "--check"],
            check=True,
        )
        if TARGET.exists():
            raise RuntimeError("Plugin appeared during installation. Stopping.")
        staged.rename(TARGET)
    print("Installed at", TARGET)
    print("Restart Antigravity App. Open Plugins > Installed and enable Mira if needed.")
    print("Start a new conversation to check the events. Drag the pet onto the input box.")


def main():
    a = argparse.ArgumentParser()
    a.add_argument(
        "--preview",
        action="store_true",
        help="Play sample animations without installing the plugin.",
    )
    args = a.parse_args()
    if not args.preview and (TARGET.exists() or TARGET.is_symlink()):
        update_art()
        return
    py = prepare_runtime()
    if args.preview:
        subprocess.run(
            [str(py), "-B", "-E", "-s", str(PLUGIN / "scripts/pet.py"), "--preview"], check=True
        )
    else:
        install(py)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("Mira setup failed:", str(e), file=sys.stderr)
        print("See README.md for Python, network, and troubleshooting steps.", file=sys.stderr)
        sys.exit(1)
