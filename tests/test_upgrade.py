"""Local, deterministic checks. Examples are input strings, never executed."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "plugin" / "scripts")]
import control
import panel
from engine import GROUPS, LABELS, MODEL, Engine, translate
from hook import simplify
from routes import INTENTS, TABLE, classify, shell

import setup_pet


def event(kind, t, uid="1", name="run_command", args=None, **kwargs):
    return simplify(
        dict(
            hookEventName=kind,
            conversationId="a",
            toolCall={"id": uid, "name": name, "args": args or {}},
            **kwargs,
        ),
        t,
    )


CASES = {
    "install": [
        "npm ci",
        "npm install --save foo",
        "pnpm add -D pytest",
        "yarn install",
        "uv pip install -r req.txt",
        "python3 -m pip install Pillow",
        "py -3.12 -m pip install anything",
        "pip3.12 install foo",
        "conda install x",
        "poetry install",
        "brew install node",
        "dotnet restore",
        "winget install Example",
        "cargo add foo",
        "python -m venv x",
    ],
    "build": [
        "cd ui && npm run build",
        "pnpm run build:prod",
        "yarn build",
        "bun run build",
        "go build ./...",
        "cargo build --release",
        "cmake --build .",
        "npx tsc -p .",
        "mvn package",
        "./gradlew assembleDebug",
        "docker compose build",
        "python -m build",
        "bash -lc 'cd /proj && npm run build'",
        'cmd.exe /d /s /c "npm run build"',
        'pwsh.exe -NoProfile -Command "cd test; npm run build"',
        "make -j4",
        "set A=B && corepack pnpm run build",
        "env NODE_ENV=production npm run build",
        "./build.sh",
        "tsc && vite build",
    ],
    "search": [
        "rg -n test .",
        "grep 'abc' file",
        "Get-ChildItem -Recurse",
        "find . -name x",
        "dir /B",
        "Select-String -Pattern x -Path t",
        "ls -la | head -10",
        "cd repo && rg --files | sort",
        "fd foo",
        "gitless && ls",
    ],
    "read": [
        "sed -n '1,80p' file.py",
        "cat app.js | head",
        "type README.md",
        "Get-Content -Raw file.md",
        "tail -n 20 file",
        'powershell -NoProfile -Command "Get-Content src/app.ts"',
    ],
    "tests": [
        "npm test",
        "pnpm run test:unit",
        "npx playwright test",
        "uv run pytest -q",
        "poetry run python -m unittest discover",
        "node --test test.js",
        "go test ./...",
        "mvn test",
        "cargo test",
        "yarn vitest run",
        "pytest -q | tee results.log",
        "python -m pytest",
        "python tests/test_routes.py",
        "./gradlew test",
        "npm run build && npm test",
        "bun test",
        "dotnet test",
        "jest --ci",
        "npx vitest run",
        "python -m unittest",
    ],
    "inspect": [
        "ruff check .",
        "eslint src",
        "npx tsc --noEmit",
        "python -m mypy .",
        "npm run typecheck",
        "cargo clippy",
        "prettier --check ui",
        "go vet ./...",
    ],
    "fix": [
        "python -m pdb example.py",
        "npx eslint . --fix",
        "ruff check --fix .",
        "gdb foo",
        "dlv debug",
        "python -m debugpy app.py",
    ],
    "git": [
        "git -C project status",
        "gh pr list",
        "git log --oneline | head",
        'git commit -m "npm run build"',
        "git.exe checkout main",
        "cd a && git diff --stat",
        "& 'C:\\Program Files\\Git\\bin\\git.exe' status",
        "bash -c 'git status'",
    ],
    "folders": [
        "mkdir -p out",
        "mv before after",
        "cp -r src dest",
        "Rename-Item old new",
        "New-Item -ItemType Directory src",
        "Copy-Item a b",
    ],
    "server": [
        "npm run dev",
        "python3 -m http.server",
        "npx vite",
        "uvicorn server:app",
        "pnpm start",
        "netstat -ano",
        "node server.js",
    ],
    "database": [
        "sqlite3 data.db",
        "mysql --version",
        "psql -c 'select 1'",
        "npx prisma migrate dev",
        "python migrate_db.py",
    ],
    "cloud": [
        "docker compose up -d",
        "kubectl get pods",
        "terraform plan",
        "npx vercel deploy",
        "npm publish",
    ],
    "download": [
        "curl -fsSL -o out url",
        "Invoke-WebRequest url -OutFile map",
        "wget url",
        "docker pull example",
    ],
    "upload": ["curl -T file url", "curl -F file=@test url", "docker push example"],
    "browse": ["curl -s https://example.com", "Invoke-RestMethod https://example.com"],
    "audio": ["ffmpeg -i a.mp4 out.mp3", "sox a.wav out.wav", "say Hello"],
    "video": ["ffmpeg -i movie.mp4", "ffprobe movie.mov"],
    "archive": [
        "tar -czf out.tgz app",
        "unzip demo.zip",
        "7z x a.7z",
        "Compress-Archive -Path a -DestinationPath a.zip",
    ],
    "clean": [
        "rm -rf tmp",
        "Remove-Item -Recurse test",
        "del temp.txt",
        "npm uninstall foo",
        "make clean",
    ],
    "writing": [
        "pandoc report.md -o report.docx",
        "Set-Content -Path x.md -Value abc",
        "python generate_report.py",
    ],
    "sheets": ["python export_excel.py", "node make_xlsx.js", "Get-Content x.csv"],
    "slides": ["python build_slides.py", "node generate_pptx.mjs"],
    "tablet": ["magick a.png b.png", "sips -Z 10 a.png"],
    "camera": ["screencapture -x foo.png", "npx playwright screenshot url shot.png"],
    "run": [
        "echo 'git status'",
        "python -c \"print('npm test')\"",
        "node app.js",
        "python main.py",
        'echo "hello && npm run build"',
        "custom_tool --test",
        "printf 'pytest'",
    ],
}
TOOL_CASES = {
    "team": "invoke_subagent define_subagent manage_subagents send_message spawn_agent",
    "search": "search_web grep_search list_dir find_by_name searchFiles glob list_directory",
    "read": "read_file view_file readTextFile read_file_range view_file_outline",
    "coding": "write_file editFile apply_patch write_to_file multi_replace_file_content replace_file_content",
    "browse": "read_url_content browser_subagent mcp__playwright__browser_click web_fetch browser_get_dom",
    "install": "install_package installDependencies",
    "drawing": "generate_image imageGen text_to_image mcp__imagegen__generate_image",
    "camera": "browser_take_screenshot mcp__playwright__browser_take_screenshot",
    "mcp": "read_resource list_resources call_mcp_tool mcp_thing_unknown",
    "plan": "task_boundary todoWrite update_plan",
    "ask": "ask_question request_user_input",
    "schedule": "schedule schedule_task",
    "slides": "mcp__google_slides__get_presentation create_slides",
    "sheets": "mcp_google_sheets_get_values create_spreadsheet",
    "database": "mcp_postgres_query execute_sql",
    "git": "mcp__github__list_commits github_create_pull_request",
    "background": "manage_task command_status wait_for_command",
    "audio": "transcribe_audio text_to_speech",
    "video": "generate_video render_video",
    "map": "mcp_maps_geocode search_places",
    "tablet": "mcp_figma_get_design_context",
    "other": "unrecognized_tool",
}


class RouteTests(unittest.TestCase):
    def test_shell(self):
        for state, commands in CASES.items():
            for cmd in commands:
                with self.subTest(command=cmd):
                    self.assertEqual(shell(cmd), state)

    def test_tools(self):
        for state, tools in TOOL_CASES.items():
            for tool in tools.split():
                with self.subTest(tool=tool):
                    self.assertEqual(classify(tool, {}), state)

    def test_path(self):
        for path, state in [
            ("plan.md", "plan"),
            ("D:\\work\\a.xlsx", "sheets"),
            ("out.pptx", "slides"),
            ("docs/a.md", "writing"),
            ("schema.sql", "database"),
            ("v.svg", "tablet"),
            ("abc.ts", "coding"),
            ("foo.mp3", "audio"),
            ("package.json", "tools"),
        ]:
            self.assertEqual(classify("writeToFile", {"target_file": path}), state)
        self.assertEqual(
            classify("apply_patch", {"patch": "*** Update File: notes.md\n"}), "writing"
        )

    def test_nested_tools(self):
        cases = [
            (
                {
                    "hook_event_name": "pre_tool_use",
                    "tool_name": "runCommand",
                    "tool_input": '{"command_line":"npm ci"}',
                },
                "install",
            ),
            (
                {
                    "hookEventName": "PreToolUse",
                    "tool_call": {
                        "name": "callMcpTool",
                        "args": {"serverName": "postgres", "toolName": "query", "arguments": "{}"},
                    },
                },
                "database",
            ),
            (
                {
                    "hookEventName": "PreToolUse",
                    "toolCall": {
                        "name": "call_mcp_tool",
                        "args": json.dumps(
                            {
                                "ToolName": "run_command",
                                "Arguments": json.dumps({"cmd": "pnpm run build"}),
                            }
                        ),
                    },
                },
                "build",
            ),
            (
                {
                    "hookEventName": "PreToolUse",
                    "toolCall": {
                        "function": {
                            "name": "ExecuteCommand",
                            "arguments": '{"commandLine":["bash","-lc","npm run test"]}',
                        }
                    },
                },
                "tests",
            ),
            (
                {
                    "hookEventName": "PreToolUse",
                    "toolCall": {"name": "manage_task", "args": {"Action": "send_input"}},
                },
                "terminal",
            ),
        ]
        for raw, want in cases:
            self.assertEqual(simplify(raw)["state"], want)
        self.assertEqual(classify("call_mcp_tool", {"Arguments": "{"}), "mcp")

    def test_hint(self):
        self.assertTrue(set(INTENTS.values()) | set(TABLE.values()) <= set(LABELS))
        for name, clip in INTENTS.items():
            e = event("PreInvocation", 10, lastUserInput="/" + name + " private_stuff")
            self.assertNotIn("private_stuff", json.dumps(e))
            self.assertEqual(e.get("hint"), clip)
        for value in ["请画一下", "/users/test", "text /plan", "/unknown private_stuff"]:
            self.assertNotIn("hint", event("PreInvocation", 10, lastUserInput=value))

    def test_inventory(self):
        flat = " ".join(GROUPS.values()).split()
        self.assertEqual(len(flat), len(set(flat)))
        self.assertEqual(set(flat), set(LABELS))
        self.assertEqual(
            set(LABELS), {f.stem for f in (ROOT / "plugin/assets/states").glob("*.webp")}
        )
        self.assertEqual(setup_pet.art_digest(ROOT / "plugin/assets/states"), setup_pet.CURRENT_ART)


class Replay(unittest.TestCase):
    def test_duplicate_notifications_do_not_inflate_activity(self):
        m = Engine(0)
        for kind, at in (("PreInvocation", 1), ("PreToolUse", 2), ("PostToolUse", 3)):
            item = event(kind, at, name="read_file")
            m.feed(item)
            m.feed(item)
            self.assertEqual(m.counts[kind], 1)
        self.assertEqual(len(m.recent), 1)
        m.feed(event("PostToolUse", 3.2, name="read_file"))
        self.assertEqual(m.counts["PostToolUse"], 1)
        m.feed(event("PreToolUse", 4, name="read_file"))
        m.feed(event("PostToolUse", 5, name="read_file"))
        self.assertEqual(m.counts["PostToolUse"], 2)

    def test_late_completion_after_cancel_does_not_restart_the_turn(self):
        m = Engine(0)
        m.feed(event("PreToolUse", 2, name="read_file"))
        m.feed(event("Stop", 3, terminationReason="USER_CANCELED"))
        m.feed(event("PostToolUse", 3.1, name="read_file"))
        m.feed(event("PostInvocation", 3.2))
        self.assertEqual(m.pick(3.3), "stopped")
        self.assertEqual(m.pick(7), "idle")
        self.assertEqual(m.pick(25), "idle")
        m.feed(event("PreInvocation", 26))
        m.feed(event("PostToolUse", 26.05, name="read_file"))
        self.assertEqual(m.pick(26.06), "thinking")
        m.feed(event("PostToolUse", 26.1, uid="next", name="write_file"))
        self.assertEqual(m.pick(26.2), "coding")

    def test_canceled_child_cannot_disrupt_sibling_with_same_call_id(self):
        m = Engine(0)

        def child(agent, kind, at, tool):
            item = event(kind, at, name=tool, terminationReason="USER_CANCELED")
            item["agent"] = agent
            m.feed(item)

        child("a", "PreToolUse", 1, "read_file")
        child("b", "PreToolUse", 1.1, "write_file")
        child("a", "Stop", 2, "")
        child("a", "PreInvocation", 3, "")
        child("a", "PostToolUse", 3.1, "read_file")
        self.assertEqual(m.pick(3.2), "coding")
        child("b", "PostToolUse", 3.3, "write_file")
        self.assertEqual(m.counts["PostToolUse"], 1)

    def test_distinct_post_only_calls_survive_a_turn_boundary(self):
        m = Engine(0)
        m.feed(event("PostToolUse", 1, uid="one", name="read_file"))
        m.feed(event("Stop", 2, terminationReason="NO_TOOL_CALL", fullyIdle=True))
        m.feed(event("PostToolUse", 3, uid="two", name="write_file"))
        self.assertEqual(m.pick(3.1), "coding")
        self.assertEqual(m.counts["PostToolUse"], 2)

    def test_new_turn_drops_previous_replay(self):
        m = Engine(0)
        m.feed(event("PreToolUse", 1, name="read_file"))
        m.feed(event("PostToolUse", 1.02, name="read_file"))
        m.feed(event("Stop", 1.1, terminationReason="NO_TOOL_CALL", fullyIdle=True))
        self.assertEqual(m.pick(1.12), "read")
        m.feed(event("PreInvocation", 1.2, lastUserInput="/build"))
        self.assertEqual(m.pick(1.25), "build")

    def test_error_survives_immediate_model_retry(self):
        m = Engine(0)
        m.feed(event("PostToolUse", 1, error="failed"))
        m.feed(event("PreInvocation", 1.01))
        self.assertEqual(m.pick(1.05), "error")
        self.assertEqual(m.pick(2.6), "thinking")
        m.feed(event("Stop", 3, terminationReason="ERROR"))
        m.feed(event("PreInvocation", 3.1))
        self.assertEqual(m.pick(3.2), "thinking")

    def test_short_model_cycles(self):
        m = Engine(0)
        for n in range(10):
            m.feed(event("PreInvocation", 1 + n, invocationNum=n))
            self.assertEqual(m.pick(1.2 + n), MODEL[n % len(MODEL)])
            m.feed(event("PostInvocation", 1.4 + n))
        m.feed(event("PreInvocation", 12, lastUserInput="/review README"))
        self.assertEqual(m.pick(12.2), "inspect")
        self.assertIn("指令提示", m.caption)
        self.assertEqual(classify("generate_image", {"ImagePaths": ["a.png"]}), "tablet")

    def test_long_wait(self):
        m = Engine(0)
        m.feed(event("PreInvocation", 1))
        self.assertEqual([m.pick(1.1 + 3.2 * i) for i in range(5)], list(MODEL))
        self.assertEqual(m.caption, "模型调用中")
        m.feed(event("PreToolUse", 15, name="write_file"))
        self.assertEqual(m.pick(15), "coding")
        m.feed(event("PreInvocation", 16, lastUserInput="/draw"))
        self.assertEqual(m.pick(20), "coding")

    def test_burst(self):
        m = Engine(0)
        for i, cmd in enumerate(["npm ci", "npm run build", "npm test"]):
            m.feed(event("PreToolUse", 1 + i * 0.02, str(i), args={"CommandLine": cmd}))
            m.feed(event("PostToolUse", 1.01 + i * 0.02, str(i)))
        m.feed(event("PreInvocation", 1.1))
        self.assertEqual([m.pick(t) for t in (1.12, 2.4, 3.62)], ["install", "build", "tests"])
        self.assertIn("刚刚", m.caption)
        self.assertIn(m.pick(7), MODEL)
        self.assertEqual(len(m.recent), 3)
        self.assertNotIn("npm", str(m.diagnostics()))

    def test_post_only_and_stop(self):
        m = Engine(0)
        m.feed(event("PostToolUse", 21, name="generate_image"))
        self.assertEqual(m.pick(21.1), "drawing")
        m.feed(event("Stop", 21.2, terminationReason="USER_CANCELED"))
        self.assertEqual(m.pick(21.3), "stopped")
        m.feed(event("PreToolUse", 21.35, name="ask_question", uid="two"))
        self.assertEqual(m.pick(21.36), "ask")

    def test_new_tool_beats_replay(self):
        m = Engine(0)
        m.feed(event("PreToolUse", 13, args={"cmd": "pytest"}))
        m.feed(event("PostToolUse", 13.1))
        m.feed(event("PreInvocation", 13.2))
        self.assertEqual(m.pick(13.3), "tests")
        m.feed(event("PreToolUse", 13.31, "other", "read_file"))
        self.assertEqual(m.pick(13.32), "read")
        m.feed(event("PostToolUse", 13.33, "other", "read_file", error="example"))
        self.assertEqual(m.pick(13.34), "error")

    def test_end_of_turn(self):
        m = Engine(0)
        m.feed(event("PreToolUse", 1, name="write_file"))
        m.feed(event("PostToolUse", 1.01, name="write_file"))
        m.feed(event("Stop", 1.05, terminationReason="NO_TOOL_CALL", fullyIdle=True))
        self.assertEqual(m.pick(1.08), "coding")
        self.assertEqual(m.pick(2.5), "done")
        self.assertEqual(m.pick(5), "idle")
        self.assertEqual(m.pick(50), "tea")


class Integration(unittest.TestCase):
    def test_panel_metadata_follows_language_without_server_restart(self):
        for lang, title in (("zh", "Mira · 猫爪"), ("en", "Mira · Paw"), ("zh", "Mira · 猫爪")):
            with patch.object(panel, "language", return_value=lang):
                tool = panel.dispatch("tools/list", {})["tools"][0]
                self.assertEqual(tool["title"], title)
                entries = tool["_meta"]["com.google.antigravity/ui"]["entrypoints"]
                self.assertEqual({item["title"] for item in entries}, {title})
                self.assertEqual(panel.dispatch("resources/list", {})["resources"][0]["name"], title)

    def test_line_endings_are_ignored_only_in_text(self):
        with tempfile.TemporaryDirectory() as d:
            target, staged = Path(d) / "installed", Path(d) / "incoming"
            for folder, ending in ((target, b"\r\n"), (staged, b"\n")):
                (folder / "scripts").mkdir(parents=True)
                (folder / "scripts/control.py").write_bytes(b"print(1)" + ending)
                (folder / "plugin.json").write_bytes(b"{}" + ending)
                (folder / "clip.webp").write_bytes(b"bytes\n")
            with patch.object(setup_pet, "TARGET", target):
                self.assertEqual(setup_pet.check_target(staged), "same")
                (target / "clip.webp").write_bytes(b"bytes\r\n")
                with self.assertRaises(RuntimeError):
                    setup_pet.check_target(staged)

    def test_local_stdio(self):
        cmds = ["initialize", "tools/list", "resources/list", "ping"]
        lines = [
            json.dumps({"jsonrpc": "2.0", "id": i, "method": cmd, "params": {}})
            for i, cmd in enumerate(cmds)
        ]
        out = subprocess.run(
            [sys.executable, "-I", "-S", "-B", str(ROOT / "plugin/scripts/panel.py")],
            input="\n".join(lines) + "\n",
            text=True,
            capture_output=True,
            encoding="utf-8",
            check=True,
        )
        values = [json.loads(x)["result"] for x in out.stdout.splitlines()]
        meta = values[1]["tools"][0]["_meta"]
        self.assertEqual(meta["ui"]["visibility"], ["app"])
        self.assertEqual(meta["ui"]["resourceUri"], values[2]["resources"][0]["uri"])
        self.assertEqual(
            {e["type"] for e in meta["com.google.antigravity/ui"]["entrypoints"]},
            {"global", "aux_pane"},
        )
        self.assertLess(len(panel.page().encode()), 10 * 1024 * 1024)

    def test_app_clip_size(self):
        import base64

        for name in LABELS:
            with patch.object(
                panel, "control", return_value={"state": name, "visible": True, "running": True}
            ):
                response = panel.dispatch(
                    "tools/call",
                    {"name": "mira_control", "arguments": {"action": "status", "shown": ""}},
                )
                self.assertLess(len(json.dumps(response).encode()), 1024 * 1024)
                data = response["structuredContent"]["art"]
                self.assertIn(b"WEBP", base64.b64decode(data.split(",")[1])[:16])
        with self.assertRaises(ValueError):
            panel.clip("../../test")

    def test_invalid(self):
        for action, value in [
            ("exec", "anything"),
            ("preview", "../test"),
            ("resize", 0),
            ("show", "x"),
        ]:
            with self.assertRaises(ValueError):
                control.checked(action, value)
        with self.assertRaises(ValueError):
            panel.dispatch("resources/read", {"uri": "file:///anything"})

    def test_messages(self):
        with tempfile.TemporaryDirectory() as d, patch.object(control, "INBOX", Path(d)):
            path = Path(d) / ("0" * 24 + ".ask")
            control.publish(path, control.checked("preview", "idea"))
            control.process_controls(lambda **args: args)
            self.assertEqual(json.loads(path.with_suffix(".reply").read_bytes())["value"], "idea")
            self.assertFalse(path.exists())

    def test_locked_reply_retries_the_read_without_sending_another_command(self):
        def respond(path, request):
            path.with_suffix(".reply").touch()

        with (
            tempfile.TemporaryDirectory() as d,
            patch.object(control, "INBOX", Path(d)),
            patch.object(control, "publish", side_effect=respond) as send,
            patch.object(control.time, "sleep"),
            patch.object(control, "start_player") as launch,
        ):
            for action in ("auto", "preview"):
                reads = [PermissionError()] * 16 + [b'{"running":true}']
                with patch.object(Path, "read_bytes", side_effect=reads):
                    arg = "idea" if action == "preview" else None
                    self.assertEqual(control.control(action, arg), {"running": True})
                self.assertEqual(list(Path(d).iterdir()), [])
            launch.assert_not_called()
            self.assertEqual(send.call_count, 2)
            with patch.object(Path, "read_bytes", side_effect=PermissionError):
                with self.assertRaises(PermissionError):
                    control.control("hide")
            self.assertEqual(send.call_count, 3)
            self.assertEqual(list(Path(d).iterdir()), [])

    def test_language_preference(self):
        with tempfile.TemporaryDirectory() as d, patch.object(control, "INBOX", Path(d) / "controls"):
            self.assertEqual(control.language(), "zh")
            control.save_language("en")
            self.assertEqual(control.language(), "en")
            self.assertIn('let lang="en"', panel.page())
            for invalid in ("fr", "", None, 1, []):
                with self.assertRaises(ValueError):
                    control.save_language(invalid)
            self.assertEqual(control.language(), "en")
            control.save_language("zh")
            self.assertEqual(control.language(), "zh")
            (Path(d) / "language.json").write_bytes(b"bad")
            self.assertEqual(control.language(), "zh")

    def test_english_activity(self):
        for label in [*LABELS.values(), *GROUPS]:
            self.assertEqual(translate(label, "zh"), label)
            self.assertNotRegex(translate(label, "en"), "[一-鿿]")
        engine = Engine()
        engine.recent.append((1, "coding"))
        self.assertTrue(engine.diagnostics("en")[-1].endswith("Editing code"))
        self.assertTrue(engine.diagnostics()[-1].endswith(LABELS["coding"]))
        self.assertNotRegex(" ".join(engine.diagnostics("en")), "[一-鿿]")

    def test_stock_player_upgrade(self):
        with tempfile.TemporaryDirectory() as d:
            target, staged = Path(d) / "installed", Path(d) / "incoming"
            for folder in (target, staged):
                (folder / "scripts").mkdir(parents=True)
                (folder / "scripts/pet.py").write_bytes(b"old player")
                (folder / "scripts/panel.html").write_bytes(b"panel\n")
                (folder / "mcp_config.json").write_bytes(b"{}")
            old = target / "scripts/pet.py"
            (target / "scripts/panel.html").write_bytes(b"panel\r\n")
            with (
                patch.object(setup_pet, "TARGET", target),
                patch.object(setup_pet, "V110_UI", {
                    "scripts/pet.py": setup_pet.fingerprint(old),
                    "scripts/panel.html": setup_pet.fingerprint(target / "scripts/panel.html"),
                }),
                patch.object(setup_pet, "V110_PLAYER", setup_pet.fingerprint(old)),
            ):
                self.assertEqual(setup_pet.check_target(staged), "same")
                (staged / "scripts/pet.py").write_bytes(b"new player")
                self.assertEqual(setup_pet.check_target(staged), "legacy")
                (staged / "scripts/panel.html").write_bytes(b"new panel")
                self.assertEqual(setup_pet.check_target(staged), "legacy")
                for name in ("scripts/pet.py", "scripts/panel.html", "mcp_config.json"):
                    path = target / name
                    original = path.read_bytes()
                    path.write_bytes(b"custom")
                    with self.subTest(name=name), self.assertRaises(RuntimeError):
                        setup_pet.check_target(staged)
                    path.write_bytes(original)

    def test_windows_busy_stage_and_restore(self):
        rename = Path.rename
        for persistent in (False, True):
            with self.subTest(persistent=persistent), tempfile.TemporaryDirectory() as folder:
                root = Path(folder) / "plugins"
                target, staged = root / "mira-paw", Path(folder) / "stage"
                target.mkdir(parents=True)
                staged.mkdir()
                (target / "version").write_text("old")
                (staged / "version").write_text("new")
                blocked = set()

                def busy(path, destination):
                    if destination == target and (path not in blocked or (persistent and path == staged)):
                        blocked.add(path)
                        exc = PermissionError("in use")
                        exc.winerror = 5 if path == staged else 32
                        raise exc
                    return rename(path, destination)

                with (
                    patch.object(setup_pet, "ROOT", root), patch.object(setup_pet, "TARGET", target),
                    patch.object(setup_pet, "WIN", True),
                    patch.object(setup_pet, "check_target", return_value="legacy"),
                    patch.object(Path, "rename", busy), patch("time.sleep"),
                ):
                    if persistent:
                        with self.assertRaises(PermissionError):
                            setup_pet.switch(staged)
                        self.assertEqual((target / "version").read_text(), "old")
                    else:
                        setup_pet.switch(staged)
                        self.assertEqual((target / "version").read_text(), "new")
                        backup, = Path(folder).glob(".mira-backup-*/mira-paw")
                        self.assertEqual((backup / "version").read_text(), "old")

    def test_rollback(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / "plugins"
            target = root / "mira-paw"
            target.mkdir(parents=True)
            (target / "custom").write_text("kept")
            staged = Path(d) / "missing"
            with patch.object(setup_pet, "ROOT", root), patch.object(setup_pet, "TARGET", target):
                staged.mkdir()
                with self.assertRaises(RuntimeError):
                    setup_pet.switch(staged)
                staged.rmdir()
                with (
                    patch.object(setup_pet, "check_target", return_value="legacy"),
                    self.assertRaises(OSError),
                ):
                    setup_pet.switch(staged)
                self.assertEqual((target / "custom").read_text(), "kept")


if __name__ == "__main__":
    unittest.main()
