"""Map tool metadata to Mira clips. No shell execution, network, transcripts, or logs."""

import json
import re

# A single, explicit slash directive is a visual hint, never a tool observation.
INTENTS = {
    "plan": "plan",
    "todo": "plan",
    "brainstorm": "idea",
    "think": "puzzle",
    "research": "search",
    "search": "search",
    "browse": "browse",
    "web": "browse",
    "review": "inspect",
    "code_review": "inspect",
    "explain": "notes",
    "fix": "fix",
    "debug": "fix",
    "code": "coding",
    "edit": "coding",
    "run": "terminal",
    "tests": "tests",
    "test": "tests",
    "lint": "inspect",
    "git": "git",
    "commit": "git",
    "pr": "git",
    "deploy": "cloud",
    "build": "build",
    "image": "drawing",
    "imagine": "drawing",
    "draw": "drawing",
    "generate_image": "drawing",
    "video": "video",
    "audio": "audio",
    "design": "tablet",
    "theme": "tablet",
    "slides": "slides",
    "ppt": "slides",
    "sheet": "sheets",
    "excel": "sheets",
    "pdf": "writing",
    "write": "writing",
    "doc": "writing",
    "summary": "notes",
    "summarize": "notes",
    "compact": "archive",
    "compress": "archive",
    "agent": "team",
    "subagent": "team",
    "automation": "schedule",
    "schedule": "schedule",
    "skill": "tools",
    "skill_creator": "tools",
    "mcp": "mcp",
    "mcp_app_development": "tools",
    "screenshot": "camera",
    "install": "install",
    "download": "download",
    "upload": "upload",
}


def intent(value):
    if isinstance(value, str):
        m = re.match(r"\s*/([a-zA-Z][a-zA-Z0-9_-]{0,40})(?=\s|$)", value[:64])
        if m:
            return INTENTS.get(m[1].lower().replace("-", "_"))


def canonical(name):
    if not isinstance(name, str):
        return ""
    name = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1_\2", name[:320])
    name = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", name)
    return re.sub("[^a-z0-9]+", "_", name.lower()).strip("_")


def record(obj):
    if isinstance(obj, str) and len(obj) <= 4_194_304:
        try:
            obj = json.loads(obj)
        except (ValueError, RecursionError):
            return {}
    if not isinstance(obj, dict):
        return {}
    return {canonical(k).replace("_", ""): v for k, v in obj.items() if len(k) < 128}


def field(obj, *keys, default=""):
    return next((obj[k] for k in keys if obj.get(k) is not None and obj[k] != ""), default)


def file_state(path, write=True):
    if not isinstance(path, str):
        path = ""
    leaf = re.split(r"[/\\]", path[-1024:].lower().split("?")[0])[-1].strip("'\"> ")
    stem, _, ext = leaf.partition(".")
    if write and stem in {"implementation_plan", "plan", "task", "tasks", "todo", "roadmap"}:
        return "plan"
    ext = ext.split(".")[-1]
    groups = {
        "sheets": "xls xlsx xlsm csv tsv ods parquet feather numbers",
        "slides": "ppt pptx odp key",
        "database": "sql db sqlite sqlite3 duckdb",
        "archive": "zip 7z tar gz bz2 rar xz tgz zst",
        "audio": "mp3 wav m4a flac ogg aac opus midi",
        "video": "webm mp4 avi mkv mov m4v",
        "tablet": "svg png jpg jpeg avif gif webp heic psd fig",
        "tools": "toml ini conf cfg env properties",
        "writing": "md mdx doc docx rtf tex odt txt adoc rst pdf epub",
    }
    for state, extensions in groups.items():
        if ext in extensions.split():
            if not write and state in ("writing", "tools"):
                return "read"
            return state
    if write and leaf in {"dockerfile", "makefile", "package.json", "tsconfig.json", ".gitignore"}:
        return "tools"
    return "coding" if write else "read"


# Quoted text stays within an argument. Only explicit shell wrappers open a new command.
TOKEN = re.compile(r"""(?:"(?:[^"\\]|\\.)*"|'[^']*'|[^\s"';&|]+|[;&|\n])""")
SEPARATORS = {";", "&&", "|", "&", "\n"}
WRAPPERS = set(
    "env sudo time command exec nohup nice timeout cross-env npx bunx uvx pipx corepack call".split()
)
MANAGERS = set(
    "npm pnpm yarn bun pip pip3 conda mamba poetry uv pipenv cargo go dotnet mvn mvnw gradle gradlew composer gem bundle flutter dart mix deno brew winget choco apt apt-get dnf pacman yarnpkg scoop conan vcpkg".split()
)


def basename(exe):
    return re.sub(r"\.(?:exe|cmd|bat|ps1|com)$", "", re.split(r"[/\\]", exe)[-1])


def script_activity(script):
    # Infer a script's purpose only from an explicit executable or script file name.
    parts = set(canonical(basename(script)).split("_"))
    for state, names in [
        ("tests", "test tests pytest spec vitest jest unittest e2e"),
        ("inspect", "check lint typecheck review verify eslint ruff mypy"),
        ("slides", "ppt pptx pptxgenjs slides presentation deck"),
        ("sheets", "xlsx xls excel sheets spreadsheet csv pandas"),
        ("writing", "docx word pdf report docs pandoc"),
        ("camera", "screenshot snapshot screencapture"),
        ("drawing", "imagegen images draw plot chart"),
        ("tablet", "design canvas render svg"),
        ("video", "ffmpeg video movie"),
        ("audio", "audio music tts"),
        ("server", "server serve devserver httpserver uvicorn"),
        ("database", "db sql migrate migration sqlite"),
        ("cloud", "deploy publish release"),
        ("build", "build compile bundle"),
        ("install", "install setup"),
        ("clean", "clean cleanup"),
        ("download", "download fetch"),
        ("upload", "upload"),
        ("archive", "archive zip package"),
        ("fix", "debug debugger fix"),
    ]:
        if parts.intersection(names.split()):
            return state


def executable(words, depth):
    if depth > 5 or not words:
        return "run"
    i = 0
    while i < len(words):
        exe = basename(words[i])
        if exe in WRAPPERS or re.match(r"^(?:\$env:)?[a-z_]\w*=", words[i]):
            i += 1
            while i < len(words) and (words[i].startswith("-") or words[i].isdecimal()):
                i += 1
        else:
            break
    if i >= len(words):
        return "run"
    args = words[i + 1 :]
    if exe in {"sh", "bash", "dash", "zsh", "fish", "pwsh", "powershell", "cmd", "cmd32", "wsl"}:
        for j, w in enumerate(args):
            if w in {
                "-command",
                "-c",
                "-lc",
                "-ic",
                "-ec",
                "-e",
                "-exec",
                "--exec",
                "/c",
                "/k",
                "-commandwithargs",
            } or re.fullmatch("-[elix]+c", w):
                return shell(" ".join(args[j + 1 :]), depth + 1)
            if w == "-file" and len(args) > j + 1:
                return script_activity(args[j + 1]) or "terminal"
        if exe == "wsl" and args:
            return executable(args, depth + 1)
        return "terminal"
    if exe in {"echo", "write-host", "write-output", "printf", "rem", "::", "#", "true", "exit"}:
        return "run"
    if exe in {"git", "gh", "git-lfs", "glab", "hg", "svn", "jj"}:
        return "git"
    if exe in {
        "cd",
        "pushd",
        "popd",
        "set-location",
        "sl",
        "export",
        "set",
        "pwd",
        "get-location",
        "chdir",
    }:
        return "folders"
    if exe in {
        "docker",
        "podman",
        "docker-compose",
        "nerdctl",
        "kubectl",
        "helm",
        "minikube",
        "terraform",
        "pulumi",
        "aws",
        "gcloud",
        "az",
        "vercel",
        "netlify",
        "flyctl",
        "firebase",
        "wrangler",
        "rsync",
        "scp",
        "sftp",
    }:
        if exe in {"docker", "podman", "docker-compose"}:
            if "build" in args or "buildx" in args:
                return "build"
            if "pull" in args:
                return "download"
            if "push" in args:
                return "upload"
        return "cloud"
    if exe in {
        "curl",
        "wget",
        "aria2c",
        "iwr",
        "irm",
        "invoke-webrequest",
        "invoke-restmethod",
        "start-bitstransfer",
        "http",
        "httpie",
    }:
        if set(args) & {
            "-t",
            "--upload-file",
            "-f",
            "--form",
            "put",
            "-infile",
            "-infilepath",
        } and ("-f" not in args or any("=@" in a for a in args)):
            return "upload"
        if (
            exe in {"wget", "aria2c", "start-bitstransfer"}
            or set(args) & {"--output", "-outfile", "--remote-name"}
            or any(re.fullmatch("-[flksso]*o[flkso]*", a) for a in args)
        ):
            return "download"
        return "browse"
    if exe in {
        "node",
        "nodejs",
        "tsx",
        "ts-node",
        "python",
        "pythonw",
        "py",
        "ruby",
        "php",
        "perl",
        "rscript",
        "julia",
    } or re.fullmatch(r"python[23](?:\.\d+)?", exe):
        if "-m" in args:
            j = args.index("-m") + 1
            if j < len(args):
                return executable(args[j:], depth + 1)
        if "--test" in args:
            return "tests"
        if set(args) & {"--inspect", "--inspect-brk"}:
            return "fix"
        if "-c" in args or "-e" in args or "--eval" in args:
            return "run"
        program = next((a for a in args if not a.startswith(("-", "<"))), "")
        return script_activity(program) or "run"
    if exe in {"uv", "poetry", "pipenv", "pnpm", "yarn", "bun", "npm", "bundle", "deno"}:
        if (
            exe in ("yarn", "pnpm", "bun")
            and args
            and args[0]
            in {
                "vitest",
                "jest",
                "mocha",
                "playwright",
                "cypress",
                "eslint",
                "prettier",
                "tsc",
                "vite",
                "webpack",
                "next",
                "prisma",
                "turbo",
            }
        ):
            return executable(args, depth + 1)
        if args and args[0] in ("run", "exec", "dlx", "x", "run-script", "pip"):
            rest = [w for w in args[1:] if not w.startswith("-")]
            if args[0] == "pip":
                return executable(["pip"] + rest, depth + 1)
            if rest:
                first = rest[0].split(":")[0]
                if first in {"dev", "serve", "start", "preview", "watch"}:
                    return "server"
                if first in {"test", "spec", "e2e", "coverage"}:
                    return "tests"
                if first in {"build", "compile", "bundle", "dist"}:
                    return "build"
                if first in {"lint", "check", "typecheck", "type-check", "format"}:
                    return "fix" if "--fix" in args else "inspect"
                result = executable(rest, depth + 1)
                return script_activity(rest[0]) or result if result == "run" else result
    if exe in MANAGERS or re.fullmatch(r"pip[23](?:\.\d+)?", exe):
        sub = {a.split(":")[0] for a in args if not a.startswith("-")}
        if sub & {
            "test",
            "tests",
            "testdebugunittest",
            "e2e",
            "verify",
            "spec",
            "coverage",
            "checktest",
        }:
            return "tests"
        if "--fix" in args or sub & {"fix", "repair"}:
            return "fix"
        if sub & {
            "lint",
            "typecheck",
            "type-check",
            "format",
            "check",
            "fmt",
            "audit",
            "clippy",
            "vet",
            "doctor",
        }:
            return "inspect"
        if sub & {
            "build",
            "bundle",
            "dist",
            "publishlocal",
            "assemble",
            "assembledebug",
            "compile",
            "package",
            "war",
            "jar",
            "wheel",
            "pack",
        }:
            return "build"
        if sub & {"serve", "dev", "start", "preview", "watch"}:
            return "server"
        if sub & {"deploy", "publish", "release"}:
            return "cloud"
        if sub & {"clean", "prune", "uninstall", "remove", "rm"}:
            return "clean"
        if sub & {
            "install",
            "ci",
            "i",
            "add",
            "sync",
            "update",
            "upgrade",
            "get",
            "restore",
            "init",
            "lock",
            "rebuild",
            "require",
            "venv",
            "create",
            "tidy",
            "fetch",
        } or (not args and exe in {"yarn", "pnpm"}):
            return "install"
        if sub & {"ls", "list", "show", "tree", "outdated", "info", "why", "freeze"}:
            return "search"
        if sub & {"download"}:
            return "download"
        return "run"
    if exe in {
        "vite",
        "next",
        "nuxt",
        "astro",
        "webpack",
        "rollup",
        "esbuild",
        "parcel",
        "angular",
        "ng",
        "turbo",
        "nx",
    }:
        if "test" in args:
            return "tests"
        if exe in {"vite", "next", "nuxt", "astro", "ng", "parcel"} and "build" not in args:
            return "server"
        return "build"
    if exe in {"make", "gmake", "cmake", "ninja", "bazel", "xcodebuild", "msbuild"}:
        if set(args) & {"test", "tests", "check", "--test"}:
            return "tests"
        if "clean" in args:
            return "clean"
        if "install" in args:
            return "install"
        return "build"
    if exe in {
        "eslint",
        "prettier",
        "ruff",
        "mypy",
        "pylint",
        "flake8",
        "black",
        "isort",
        "stylelint",
        "biome",
        "gofmt",
        "rustfmt",
        "pyright",
        "shellcheck",
        "tsc",
        "clang-format",
        "bandit",
        "hadolint",
    }:
        if set(args) & {"--fix", "--write", "-w", "--fix-only"}:
            return "fix"
        return "build" if exe == "tsc" and "--noemit" not in args else "inspect"
    if exe in {"playwright", "cypress", "puppeteer"}:
        if "screenshot" in args:
            return "camera"
        if "install" in args:
            return "install"
        return "tests" if set(args) & {"test", "run"} else "browse"
    if exe in {"ffmpeg", "ffprobe", "yt-dlp"}:
        return "audio" if args and file_state(args[-1]) == "audio" else "video"
    if exe in {
        "cat",
        "head",
        "tail",
        "more",
        "less",
        "bat",
        "type",
        "get-content",
        "gc",
        "get-item",
        "out-string",
        "jq",
        "yq",
        "wc",
        "stat",
        "file",
        "strings",
        "show",
        "get-help",
    }:
        return file_state(args[-1] if args else "", False)
    if exe in {
        "touch",
        "tee",
        "out-file",
        "set-content",
        "add-content",
        "new-item",
        "sc",
        "ac",
        "sed",
        "awk",
        "patch",
        "apply_patch",
        "vim",
        "nvim",
        "nano",
        "emacs",
        "code",
        "notepad",
    }:
        if exe == "new-item" and set(args) & {"directory", "dir"}:
            return "folders"
        if exe in ("sed", "awk") and not any(a.startswith("-i") for a in args):
            return "read"
        target = next(
            (
                args[i + 1]
                for i, w in enumerate(args[:-1])
                if w in ("-path", "-literalpath", "-filepath")
            ),
            args[0] if args else "",
        )
        return file_state(target)
    for state, names in EXECUTABLES.items():
        if exe in names:
            return state
    if exe.endswith((".py", ".js", ".ts", ".sh", ".mjs", ".rb", ".pl")) or words[i].endswith(
        (".ps1", ".cmd", ".bat")
    ):
        return script_activity(exe) or "run"
    return "run"


EXECUTABLES = {
    "tests": "pytest py.test unittest nose nosetests tox nox hypothesis coverage vitest jest mocha ava tap jasmine karma rspec ctest phpunit bats behave newman robolectric",
    "fix": "debugpy gdb lldb pdb ipdb dlv pudb jdb strace dtruss",
    "search": "rg rga ripgrep grep egrep fgrep ag ack sift find fd fdfind ls ll dir tree du which where where.exe whereis locate findstr select-string sls get-childitem gci get-command get-unique test-path get-filehash diff fc cmp compare-object",
    "folders": "mkdir md rmdir cp copy xcopy robocopy mv move ln rename ren copy-item move-item rename-item resolve-path split-path join-path expand-path open-file explorer",
    "clean": "rm del erase trash unlink clear-content remove-item clear-host clear cls git-clean",
    "archive": "zip tar gzip unzip gunzip rar unrar 7z 7za xz bzip2 zstd ditto compress-archive expand-archive",
    "install": "venv ensurepip get-pip install-module install-package pip-compile pip-sync",
    "database": "psql mysql mysqldump mariadb sqlite3 sqlite duckdb sqlcmd pg_dump pg_restore redis-cli mongosh mongo prisma alembic sequelize dbt sqlplus",
    "build": "gcc g++ clang clang++ cl rustc ld javac javap swiftc kotlinc pyinstaller nuitka py_compile compileall build cython rollup",
    "server": "uvicorn gunicorn flask http.server simplehttpserver http-server serve rails nodemon ssh nginx systemctl netstat ping lsof nslookup dig ss netsh test-netconnection get-nettcpconnection",
    "background": "ps top htop jobs sleep start-sleep get-process tasklist kill taskkill killall pkill wait wait-process stop-process start-process start-job get-job receive-job fg bg tmux",
    "camera": "screencapture scrot grim gnome-screenshot snippingtool",
    "audio": "sox afplay say espeak ffplay whisper flac lame",
    "tablet": "magick convert identify sips inkscape rsvg-convert cwebp jpegoptim optipng mogrify",
    "writing": "pandoc pdflatex xelatex lualatex libreoffice soffice pdftotext pdftoppm typst wkhtmltopdf",
    "sheets": "csvkit csvstat xsv qsv duckpipe",
    "schedule": "crontab schtasks register-scheduledtask",
    "tools": "chmod chown chgrp icacls reg set-executionpolicy get-executionpolicy setx source export-modulemember import-module",
    "browse": "open-url chrome msedge chromium firefox safari",
    "terminal": "cmdlet wt conhost invoke-expression iex",
}
EXECUTABLES = {k: set(v.split()) for k, v in EXECUTABLES.items()}


def shell(command, depth=0):
    if depth > 5:
        return "run"
    if isinstance(command, list):
        return executable([w[:2048].lower() for w in command[:180] if isinstance(w, str)], depth)
    if not isinstance(command, str):
        return "run"
    command = command[:8192].lower().strip()
    if not command:
        return "run"
    words = []
    states = []
    pipeline = False

    def flush():
        if words:
            if not (
                pipeline
                and basename(words[0])
                in {
                    "tee",
                    "tee-object",
                    "out-file",
                    "out-string",
                    "out-null",
                    "set-content",
                    "add-content",
                    "format-table",
                    "ft",
                    "format-list",
                    "fl",
                    "select-object",
                    "select",
                    "sort-object",
                    "more",
                    "head",
                    "tail",
                    "less",
                    "wc",
                    "measure-object",
                }
            ):
                states.append(executable(words, depth))
            words.clear()

    # Pipelines typically finish with a formatter. Prefer the producer over that formatter.
    for m in TOKEN.finditer(command):
        raw = m[0]
        if raw in SEPARATORS:
            flush()
            pipeline = raw == "|"
            if len(states) >= 24:
                break
        elif raw.startswith("#") and not words:
            break
        else:
            words.append(raw[1:-1] if raw[0] in ("'", '"') else raw)
            if len(words) > 220:
                break
    flush()
    if not states:
        return "run"
    # Prefer a substantive action over setup, printing or a trailing wait.
    score = {"folders": 0, "run": 1, "terminal": 2, "background": 2, "read": 3, "search": 4}
    return max(reversed(states), key=lambda state: score.get(state, 5))


# Order matters. A screenshot via Playwright is more specific than a browser visit.
ROUTES = (
    (
        "ask",
        "ask_question ask_user ask_user_question request_user_input request_user_feedback request_confirmation notify_user request_approval",
    ),
    (
        "team",
        "invoke_subagent define_subagent spawn_subagent manage_subagents send_message teamwork swarm run_workflow spawn_agent delegate_task delegate_to_agent launch_agent wait_for_agent task_agent",
    ),
    (
        "schedule",
        "schedule create_schedule set_timer schedule_task create_reminder schedule_job calendar_event",
    ),
    (
        "background",
        "command_status wait_for_task wait_for_command wait task_status list_tasks get_process list_processes read_terminal get_terminal_output",
    ),
    (
        "plan",
        "plan update_plan write_plan create_plan task_boundary todo_write write_todos update_todos todowrite exit_plan_mode enter_plan_mode create_task_list",
    ),
    (
        "camera",
        "take_screenshot screenshot screen_capture capture_screenshot browser_take_screenshot snapshot_page capture_screen",
    ),
    (
        "video",
        "generate_video create_video text_to_video video_gen render_video edit_video video_generation",
    ),
    ("audio", "audio speech transcribe synthesize_speech generate_music tts text_to_speech"),
    ("slides", "presentation presentations slide slides slideshow powerpoint ppt pptx slide_deck"),
    ("sheets", "spreadsheet spreadsheets sheet sheets excel xlsx csv workbook google_sheets"),
    (
        "drawing",
        "generate_image image_gen imagegen image_generate imagegen_generate text_to_image create_image edit_image draw_image render_image generate_art image_generation generate_images create_chart draw_chart create_diagram",
    ),
    ("tablet", "figma design_frame image_resize resize_image edit_graphic canvas vector_graphic"),
    ("archive", "zip unzip compress decompress compress_files extract_archive create_archive"),
    ("install", "install install_package install_dependencies add_dependency update_dependencies"),
    (
        "clean",
        "delete_file delete_directory delete_files remove_file remove_directory clean_workspace cleanup",
    ),
    (
        "folders",
        "create_directory create_folder move_file move_files copy_file rename_file move_item rename_folder organize_files",
    ),
    (
        "database",
        "database postgres postgresql sqlite mysql mongodb supabase redis sql execute_sql execute_query run_query db_query list_tables describe_table",
    ),
    ("map", "maps geocode geocoding directions route_planner search_places nearby_places"),
    (
        "git",
        "git github gitlab create_branch push_files pull_request pull_requests get_commit create_commit list_commits get_repo",
    ),
    ("download", "download download_file download_url"),
    ("upload", "upload upload_file upload_files"),
    ("cloud", "deploy publish docker kubernetes vercel netlify cloud_run cloud_build"),
    (
        "server",
        "start_server dev_server get_ports list_ports server_status open_preview preview_server",
    ),
    (
        "browse",
        "browser playwright puppeteer open_url read_url visit_url web_fetch fetch_url open_browser navigate_to_url",
    ),
    ("tests", "run_tests run_test tests unit_test test_runner pytest test_coverage"),
    ("fix", "debug fix repair diagnose fix_errors"),
    (
        "inspect",
        "code_review review_code lint lint_code validate check_errors diagnostics get_diagnostics list_errors get_problems typecheck verify",
    ),
    (
        "writing",
        "write_doc write_document create_doc create_document write_note edit_doc edit_document google_docs create_pdf write_pdf export_pdf",
    ),
    ("notes", "add_note create_note update_note save_memory write_memory memory_create summarize"),
    ("tools", "configure setup set_config update_settings edit_config settings"),
    (
        "search",
        "search find grep glob list_dir list_directory list_files list_folders ripgrep find_by_name codebase_search search_codebase list_directory_with_sizes search_files search_web websearch file_search search_for_pattern",
    ),
)
SHELLS = "run_command run_terminal_command execute_command shell execute_shell execute_shell_command run_shell_command shell_command exec_command terminal run_terminal terminal_command execute_terminal_command run_in_terminal execute_code run_code run_script terminal_exec bash powershell command cmd".split()
READERS = "read read_file read_files read_file_range read_file_contents read_file_lines read_file_chunk view_file read_many_files read_multiple_files view_file_outline read_text_file read_media_file read_notebook view_code view_code_item view_content view_image read_document get_file_contents get_file read_range read_artifact open_file".split()
WRITERS = "write edit write_file append_file edit_file write_to_file replace_file_content multi_replace_file_content apply_patch edit_notebook create_file create_or_update_file replace_in_file replace_string_in_file patch_file update_file batch_edit str_replace write_text_file notebook_edit multi_edit multiedit insert_content edit_code".split()
TABLE = {item: state for state, names in ROUTES for item in names.split()}
MCP_WRAPPERS = {"call_mcp_tool", "use_mcp_tool", "mcp_call_tool"}


def classify(name, args, _depth=0, server=""):
    return tool_action(name, args, _depth, server)[0]


def tool_action(name, args, _depth=0, server=""):
    """Resolve the action and its evidence from the same nested tool."""
    n = canonical(name)
    a = record(args)
    if n in MCP_WRAPPERS:
        if _depth > 1:
            return "mcp", False, "", ""
        return tool_action(
            field(a, "toolname", "tool", "name"),
            field(a, "arguments", "args", "toolinput", "input", default={}),
            _depth + 1,
            canonical(field(a, "servername", "server")) or server,
        )
    action, specific = _route(n, a, _depth, server)
    return action, specific, n if _depth else "", server


def _route(n, a, _depth, server):
    if n == "generate_image" and a.get("imagepaths"):
        return "tablet", True
    if n == "generate_image":
        return "drawing", False
    if n == "manage_task":
        action = canonical(a.get("action"))
        return ("terminal" if action == "send_input" else "background"), bool(action)
    if n in (
        "list_resources",
        "read_resource",
        "list_mcp_resources",
        "read_mcp_resource",
        "list_mcp_resource_templates",
    ):
        return "mcp", False
    mcp = _depth > 0 or n.startswith("mcp_")

    def matches(items):
        return n in items or (mcp and any(n.endswith("_" + item) for item in items))

    if matches(SHELLS):
        state = shell(
            field(a, "commandline", "command", "cmd", "script", "argv", "code", "input", "commands")
        )
        return state, state != "run"
    full = "_" + server + "_" + n + "_"
    if n in {
        "read_url_content",
        "webfetch",
        "open_browser_url",
        "get_web_page",
        "fetch_webpage",
        "read_web_page",
        "click_browser_element",
    }:
        return "browse", True
    if n in {
        "read_url_content_chunk",
        "view_content_chunk",
        "get_file_content",
        "view_file_content",
        "read_code",
        "read_text",
        "read_pdf",
    }:
        return "read", True
    if n in {"browser_screenshot", "screenshot_browser", "capture_page", "capture_viewport"}:
        return "camera", True
    if n in {
        "execute_sql_query",
        "run_sql_query",
        "get_schema",
        "list_databases",
        "execute_database_query",
    }:
        return "database", True
    if n in {"generate_presentation", "create_slide_deck", "build_ppt", "create_pptx"}:
        return "slides", True
    if n in {"write_to_artifact", "edit_artifact", "update_artifact"}:
        path = field(a, "path", "artifactpath", "targetfile", "filepath")
        return file_state(path or "output.md"), isinstance(path, str) and bool(path.strip())
    if n in TABLE and not server:
        return TABLE[n], True
    # A generic read/write on a specialized remote service inherits its context.
    if mcp or n.startswith(("browser_", "playwright_", "github_", "git_")):
        for state, names in ROUTES:
            if state in ("search", "notes", "tools"):
                continue
            if any("_" + word + "_" in full for word in names.split() if word != "plan"):
                return state, True
    if matches(READERS) or matches(WRITERS):
        p = field(
            a,
            "path",
            "targetfile",
            "filepath",
            "file",
            "absolutepath",
            "filename",
            "uri",
            "notebookpath",
            "destination",
        )
        if not p and isinstance(a.get("paths"), list) and a["paths"]:
            p = a["paths"][0]
        if not p and n == "apply_patch":
            patch = field(a, "patch", "input", "diff")
            m = (
                re.search(r"(?im)^\*\*\* (?:add|update|delete) file: (.+)$", patch[:2048])
                if isinstance(patch, str)
                else None
            )
            if m:
                p = m[1].strip()
        return file_state(p, matches(WRITERS)), isinstance(p, str) and bool(p.strip())
    if n in TABLE:
        return TABLE[n], True
    for state, commands in ROUTES:
        if any("_" + word + "_" in full for word in commands.split()):
            return state, True
    if n.startswith("test_"):
        return "tests", True
    return ("mcp" if mcp or n == "mcp" else "other"), False
