"""Install Mira in the current user's Antigravity App. No user config patching."""

import argparse
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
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
    if len(files) not in {29, 53} or any(p.is_symlink() or not p.is_file() for p in files):
        return None
    return sha256(
        b"".join(p.name.encode() + sha256(p.read_bytes()).digest() for p in files)
    ).hexdigest()


CURRENT_ART = "40a413d0e403cb36677eeb88e283686a1556339c0eed9c71e1e5f4b86dee35b5"
V110_PLAYER = "08a6308b2898c0e22a983569687255596171bae725dfdd4627a9553f49c72d2b"
STOCK_HOOK = "057f671944b2d53f3e93cbfdef53ebe94a142a935e91a8345974fcc14993ecb2"
STOCK_ROUTES = "f856f81f345d48c67210e2885403dc482b87895dcb9402f620caf89b2feec35e"
V110_UI = {
    "scripts/hook.py": STOCK_HOOK,
    "scripts/routes.py": STOCK_ROUTES,
    "plugin.json": "a8ce0e1a04be6b4a54a104ccbc278dc38577f1e9c9c947a9362bb6f0f3274212",
    "scripts/pet.py": "0df7c1140b92dd0beeb7285f32638b44b22c5d5c98f316913d90f90418eebf0e",
    "scripts/control.py": "b100c6d5a6d78aac877e8d533ced518cc96f73221cdc7da6298117027ea15315",
    "scripts/panel.py": "03d21acbdce1ea3d0a671745c42a1afd74855797a693b416b5f3876d3b5e3d20",
    "scripts/panel.html": "e45688b6c30e0fc3440116c8c76a95a4dbda067a693f13d48dd44f81293d3f55",
    "scripts/engine.py": "c97c32baa0034a04e2c823741f19ec5f2bca3bd309c40a3e7f9faba524f74603",
}
V120_UI = {
    "scripts/hook.py": STOCK_HOOK,
    "scripts/routes.py": STOCK_ROUTES,
    "plugin.json": "8509835699e756ff73a2c463a3fe796134cdd1abf0ff22139805a7fda561d9dd",
    "scripts/pet.py": "1c907c684bae8dfd369fe7e88749646913880ddec36ae1c992689aa04f20a3eb",
    "scripts/control.py": "db681d46b61febfd20a7bdfe07acfbd534b4cda8c3e349b5358e0cafcd2ac2f9",
    "scripts/panel.py": "aa5d477a24964aeb62a99479a662287748d04b68598ee87a1c95808e030b57dd",
    "scripts/panel.html": "b4f045b1bcf5abbf303f1c3ad19410d8e390d89bc54109a40b12a0dffc27b693",
    "scripts/engine.py": "b6d0aaf27bf68224014c91693929c3c02b8fced8ec2a9ba9de44b08a4404ff33",
}
# Checksums for the two original distributions in order engine, hook, player.
LEGACY = {
    (
        "8ee19f29202bafc1dbe1b1163a8a8aa2444ddcf089cc750c4a7d7a506661d0f5",
        "8738dc2d1d5173d6f51fb848023c6dae046f12377e5f3b5f8844bcc515f8fc4c",
        "1177f04a3263417cbf846715c5da47b449c5f0d8970573e6b99fcdca4697c8fb",
    ),
    (
        "25966df6d10b10a6e611968f37ac5b57584a12e6b05be36e561f24eb66d9ae30",
        "6e312d39dd9301d75d37033cd6463071306cdbf9e43074ac2f94c59dc623fd81",
        "e431dea04102d3c87a11fef85285792349bc7b06bc3453e7412485fb628201a1",
    ),
}
MANIFEST = "044d38d0f021f136d60fa55a3dde57635904619ec9c64118d644c94cc67a6eb3"
SCRIPTS = ("scripts/engine.py", "scripts/hook.py", "scripts/pet.py")
CONFIGS = ("hooks.json", "sidecars/mira/sidecar.json")


def fingerprint(path):
    return sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def inventory(folder):
    if folder.is_symlink() or not folder.is_dir():
        raise RuntimeError("Unexpected plugin location.")
    files = set()
    for f in folder.rglob("*"):
        if f.is_symlink() or getattr(f, "is_junction", lambda: False)():
            raise RuntimeError("Mira contains a link. Files unchanged.")
        if f.is_dir() or f.name in (".DS_Store", "Thumbs.db") or "__pycache__" in f.parts:
            continue
        if not f.is_file():
            raise RuntimeError("Unexpected plugin contents. Files unchanged.")
        files.add(f.relative_to(folder).as_posix())
    return files


def check_target(staged):
    existing = inventory(TARGET)
    incoming = inventory(staged)
    if existing == incoming:
        changed = {
            f for f in incoming if (TARGET / f).read_bytes() != (staged / f).read_bytes()
        }
        # Git checkouts and archives can differ only in text line endings.
        changed = {
            f for f in changed
            if not f.endswith((".svg", ".html", ".py", ".json"))
            or fingerprint(TARGET / f) != fingerprint(staged / f)
        }
        if not changed:
            return "same"
        # Verify one complete stock build, never a mix of versions.
        for stock in (V120_UI, V110_UI, {**V110_UI, "scripts/pet.py": V110_PLAYER}):
            if changed <= stock.keys() <= existing and all(
                fingerprint(TARGET / name) == digest for name, digest in stock.items()
            ):
                return "legacy"
    legacy = {"plugin.json", *SCRIPTS, *CONFIGS}
    extras = {
        f
        for f in existing - legacy
        if not (f.startswith("assets/states/") and f.endswith(".webp") and f.count("/") == 2)
    }
    if (
        not legacy.issubset(existing)
        or extras
        or fingerprint(TARGET / "plugin.json") != MANIFEST
        or tuple(fingerprint(TARGET / f) for f in SCRIPTS) not in LEGACY
        or art_digest(TARGET / "assets/states") not in {ORIGINAL_ART, SMALL_PIN_ART, WHITE_PIN_ART}
        or any(
            json.loads((staged / f).read_text("utf-8"))
            != json.loads((TARGET / f).read_text("utf-8"))
            for f in CONFIGS
        )
    ):
        raise RuntimeError(
            "Unknown or modified installation. Files unchanged. See README.zh-CN.md."
        )
    return "legacy"


def _place_plugin(source):
    # Windows can briefly hold a newly scanned folder open. Retry both the
    # switch and rollback, but never replace a new occupant of the target.
    for delay in (0.05, 0.15, 0.3, 0):
        try:
            source.rename(TARGET)
            return
        except PermissionError as exc:
            if not WIN or getattr(exc, "winerror", None) not in (5, 32) or not delay:
                raise
            if TARGET.exists() or TARGET.is_symlink():
                raise
            time.sleep(delay)


def switch(staged):
    if not TARGET.exists() and not TARGET.is_symlink():
        _place_plugin(staged)
        return
    if check_target(staged) == "same":
        print("Mira 1.2.1 is already installed.")
        return
    # Outside the plugin discovery tree and on the same volume. Keep the backup.
    backup = Path(tempfile.mkdtemp(prefix=".mira-backup-", dir=ROOT.parent)) / "mira-paw"
    TARGET.rename(backup)
    try:
        _place_plugin(staged)
    except BaseException:
        if not TARGET.exists():
            _place_plugin(backup)
        raise
    print("Original plugin backed up at", backup)


def ensure_pip(py):
    # pip --version prints the full installation path, even when redirected.
    python = [str(py), "-I", "-X", "utf8"]
    probe = [*python, "-m", "pip", "--version"]
    quiet = dict(stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if subprocess.run(probe, **quiet).returncode == 0:
        return
    # With orphaned metadata, ensurepip treats the broken copy as installed.
    # Its nested pip process can also fail to print a non-ANSI Windows path.
    metadata = "Lib/site-packages/pip-*.dist-info" if WIN else "lib/python*/site-packages/pip-*.dist-info"
    if not any(py.parent.parent.glob(metadata)):
        subprocess.run([*python, "-m", "ensurepip", "--upgrade"], check=True)
        if subprocess.run(probe, **quiet).returncode == 0:
            return
    repair = """
import ensurepip, pathlib, runpy, sys
wheel = next((pathlib.Path(ensurepip.__file__).parent / '_bundled').glob('pip-*.whl'))
sys.path.insert(0, str(wheel))
sys.argv = ['pip', '--isolated', 'install', '--no-index', '--no-deps', '--ignore-installed', str(wheel)]
runpy.run_module('pip', run_name='__main__', alter_sys=True)
"""
    subprocess.run([*python, "-c", repair], check=True)
    subprocess.run(probe, check=True)


def prepare_runtime():
    if not (3, 10) <= sys.version_info[:2] < (3, 15):
        raise RuntimeError("Choose Python 3.10 to 3.14, preferably 3.12.")
    if PRIVATE.is_symlink() or BIN.is_symlink():
        raise RuntimeError("Unexpected linked runtime path.")
    PRIVATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    py = BIN / ("Scripts/python.exe" if WIN else "bin/python3")
    if BIN.exists():
        if not (BIN / "pyvenv.cfg").is_file():
            raise RuntimeError(
                "Existing runtime directory has an unexpected format. Nothing was replaced."
            )
        # A venv launcher can survive removal of its base Python.
        try:
            healthy = subprocess.run(
                [str(py), "-I", "-c", "import sys; sys.exit(not (3,10) <= sys.version_info[:2] < (3,15))"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            ).returncode == 0
        except OSError as error:
            if not isinstance(error, FileNotFoundError) and getattr(error, "winerror", None) not in (193, 216):
                raise
            healthy = False
        if not healthy:
            backup = Path(tempfile.mkdtemp(prefix="runtime-backup-", dir=PRIVATE)) / "runtime"
            BIN.rename(backup)
            print("Unusable Python environment backed up at", backup)
    if not py.is_file():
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
        minor = int(subprocess.check_output([str(py), "-I", "-c", "import sys; print(sys.version_info.minor)"]))
        version = "6.9.3" if minor < 14 else "6.11.1"
        ensure_pip(py)
        print("Downloading the Qt window runtime from PyPI...", flush=True)
        subprocess.run(
            [
                str(py),
                "-I",
                "-X",
                "utf8",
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
    panel = {
        "mcpServers": {
            "mira": {
                "command": str(py),
                "args": ["-B", "-I", "-S", "-u", "${PLUGIN_ROOT}/scripts/panel.py"],
            }
        }
    }
    (folder / "mcp_config.json").write_text(
        json.dumps(panel, ensure_ascii=False, indent=2), encoding="utf-8"
    )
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
    inventory(PLUGIN)
    if ROOT.is_symlink() or TARGET.is_symlink():
        raise RuntimeError("Unexpected linked plugin path.")
    if (PRIVATE / "display.lock").exists():
        probe = "from PySide6.QtCore import QLockFile; import sys; l=QLockFile(sys.argv[1]);sys.exit(0 if l.tryLock(0) else 1)"
        if subprocess.run([str(py), "-I", "-c", probe, str(PRIVATE / "display.lock")]).returncode:
            raise RuntimeError("Close Mira and Antigravity before upgrading. Files unchanged.")
    ROOT.mkdir(parents=True, exist_ok=True)
    # Stage away from the discovered plugin roots, then rename the directory once.
    with tempfile.TemporaryDirectory(prefix=".mira-stage-", dir=ROOT.parent) as tmp:
        staged = Path(tmp) / "mira-paw"
        shutil.copytree(PLUGIN, staged, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        configure(staged, py)
        meta = json.loads((staged / "plugin.json").read_text(encoding="utf-8"))
        if (
            meta["name"] != "mira-paw"
            or meta["version"] != "1.2.1"
            or art_digest(staged / "assets/states") != CURRENT_ART
            or not {
                "scripts/panel.py",
                "scripts/panel.html",
                "scripts/control.py",
                "scripts/routes.py",
                "assets/logo.svg",
                *SCRIPTS,
            }.issubset(inventory(staged))
        ):
            raise RuntimeError("Incomplete plugin. Please extract the whole ZIP before installing.")
        subprocess.run(
            [str(py), "-B", "-E", "-s", str(staged / "scripts/pet.py"), "--preview", "--check"],
            check=True,
        )
        switch(staged)
    print("Installed at", TARGET)
    print("Restart Antigravity App. Open Plugins > Installed and enable Mira if needed.")
    launcher = HERE / ("Open-Mira.cmd" if WIN else "Open-Mira.command")
    if launcher.is_file():
        local = PRIVATE / launcher.name
        if not local.exists() and not local.is_symlink():
            shutil.copy2(launcher, local)
            if not WIN:
                local.chmod(0o700)
        print("Open Mira again with", local)
    print("Pin Mira via Plugins > ... > Show in Sidebar.")
    print("Start a new conversation to check the events. Drag the pet onto the input box.")


def main():
    a = argparse.ArgumentParser()
    mode = a.add_mutually_exclusive_group()
    mode.add_argument("--open", action="store_true", help="Open Mira after installation.")
    mode.add_argument(
        "--preview",
        action="store_true",
        help="Play sample animations without installing the plugin.",
    )
    args = a.parse_args()
    py = prepare_runtime()
    if args.preview:
        subprocess.run(
            [str(py), "-B", "-E", "-s", str(PLUGIN / "scripts/pet.py"), "--preview"], check=True
        )
    else:
        install(py)
        if args.open:
            subprocess.run(
                [str(py), "-B", "-E", "-s", str(TARGET / "scripts/control.py")], check=True
            )
            print("Mira is open. Restart Antigravity to enable agent events.")


if __name__ == "__main__":
    if WIN and not sys.stdout.isatty():
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        main()
    except Exception as e:
        print("Mira setup failed:", str(e), file=sys.stderr)
        print("See README.md for Python, network, and troubleshooting steps.", file=sys.stderr)
        sys.exit(1)
