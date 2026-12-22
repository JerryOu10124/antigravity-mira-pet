# Mira for Antigravity 1.2.0

[简体中文](README.zh-CN.md) · **[One-command install](#install-and-open-with-one-command)** · [53 animations](docs/animations.md) · [Install](#install)

Mira is a desktop pet for Google Antigravity. Click **Mira · 猫爪** in the sidebar to call her back. She opens a box when dependencies install, stacks blocks during a build, and brings out a calculator for spreadsheets. Her rainbow companion follows along.

<p align="center">
  <img src="plugin/assets/states/install.webp" width="23%" alt="Mira unboxes a package">
  <img src="plugin/assets/states/drawing.webp" width="23%" alt="Mira paints at an easel">
  <img src="plugin/assets/states/build.webp" width="23%" alt="Mira builds a tower">
  <img src="plugin/assets/states/sleep.webp" width="23%" alt="Mira and her companion take a nap">
</p>

Mira runs as a **transparent, always-on-top desktop window**. Drag her into place once. She remembers her screen position and size, stays visible over other apps and leaves your Antigravity theme alone. If you move the app window, drag her again.

## New in 1.2

Right-click Mira and choose **Language / 语言 → English**, or select **English** in the sidebar. Mira starts in Chinese and remembers your choice.

## New in 1.1

Mira now has **53 animations**, including 24 new poses. Fast commands can briefly replay while the model responds. The sidebar shows recent tool activity and lets you try each animation. If the panel is unavailable, the **Open-Mira** launcher still works.

## Install

### Install and open with one command

macOS requires version 12 or later, or 13 or later with Python 3.14. If the original Python was removed, the installer backs up the broken environment under `~/.mira-paw/runtime-backup-*/` and rebuilds it.

On Windows or macOS with Node.js 18+, npm and Git, run this in a terminal. If PowerShell blocks scripts, use `npx.cmd` in place of `npx`.

```sh
npx --yes github:JerryOu10124/antigravity-mira-pet
```

Or paste this into Antigravity:

> Install and open the latest main branch of https://github.com/JerryOu10124/antigravity-mira-pet using the one-command npx instructions in the README. Check the player status after installation.

Antigravity may ask you to approve the command. Some terminals close the player when the command finishes. Restart Antigravity or double-click Open-Mira in `~/.mira-paw/` to bring it back without reinstalling. On Windows, paste `%USERPROFILE%\.mira-paw` into File Explorer.

The installer reuses a compatible Python. If needed, it downloads and verifies uv from PyPI and uses it to install private Python 3.12 from GitHub in `~/.mira-paw/python`. It leaves your system PATH alone. Qt comes from PyPI. After the window opens, **restart Antigravity and start a new conversation** for agent events. Enable Mira in Plugins → Installed if needed.

The installer saves a reusable Open-Mira launcher in `~/.mira-paw/`. Append `--no-open` to install only or `--preview` to try the animations without installing the plugin. For upgrades, close Mira and Antigravity first and run the command from a separate terminal. See backup and rollback instructions below.

**For agents helping with installation** — Run the command above as the current user when asked to install. From a complete checkout, use `node install.cjs` directly. If Node is unavailable but compatible Python is installed, run `python3 setup_pet.py --open` (Windows `py -3 setup_pet.py --open`) in the checkout. Wait for confirmation that Mira is open. Report any failure and the restart step. Do not terminate the host, overwrite custom plugins or change security settings.

### Manual installation (optional)

You need **Google Antigravity App for desktop** with global plugins, hooks and sidecars enabled. The launcher scripts target Windows and macOS. You also need [64-bit Python](https://www.python.org/downloads/) 3.10–3.14 with `venv`. Python 3.12 is a good default.

1. [Download the v1.2.0 ZIP for Windows and macOS](https://github.com/JerryOu10124/antigravity-mira-pet/releases/download/v1.2.0/antigravity-mira-pet-1.2.0.zip) or get it from the [v1.2.0 release](https://github.com/JerryOu10124/antigravity-mira-pet/releases/tag/v1.2.0). Extract the entire archive. Open the folder containing `setup_pet.py`.
2. Close Mira via its right-click menu, then quit Antigravity completely. Run the installer for your computer under your regular account. The first run downloads PySide6 Essentials and its dependencies from PyPI.

   | System | Double-click | Or run in this folder |
   | --- | --- | --- |
   | Windows | `Install-Windows.cmd` | `py -3.12 setup_pet.py` |
   | macOS | `Install-macOS.command` | `python3 setup_pet.py` |

3. When the installer prints `Installed at`, reopen the desktop app. Go to **Plugins → Installed → Mira · 猫爪** and enable it if needed. Check the plugin's **Automations** tab for Mira.
4. Drag Mira so her slippers rest on the top edge of the prompt box. Start a **new conversation** to test activity.

The installer creates local launch commands for each computer. Run it on each machine. Copying the `plugin` folder alone skips this step. There is no `/theme` command to run.

**Want a preview first?** Add `--preview` to the terminal command above. This sets up the local Python environment and plays sample clips without installing the plugin or listening to agent events. Right-click and choose **退出预览** to quit.

**Upgrade from 1.0 or 1.1**　Run the installer in the extracted folder. It verifies the installed files, backs up a stock plugin to `~/.gemini/config/.mira-backup-*/mira-paw/` and preserves `~/.mira-paw/position.json`. If custom files are detected, the installer stops. Move the old plugin outside the plugins folder and keep it safe before trying again. To roll back, close both apps, move the new plugin out and return the backup to its original location.

## Open Mira again

- In the left sidebar under **Plugins → ⋯ → Show in Sidebar**, select **Mira · 猫爪**. Click the new item to summon Mira. If its panel is already open, use **显示 Mira**. You can also open the panel from the conversation side panel’s + menu on supported clients.
- To hide Mira temporarily, choose **隐藏到托盘**. Use her rainbow tray icon to show her again when supported.
- Copy `Open-Mira.cmd` on Windows or `Open-Mira.command` on macOS to the desktop. After installation, double-click it to start or recall the player. A manually started player can stay open when Antigravity closes. Keep the plugin enabled for live updates.

The panel uses [MCP Apps](https://antigravity.google/docs/mcp-apps/) on compatible Antigravity App 2.34.0+ clients. If the entry is missing, check the `mira` server under **Plugins → Installed → Mira · 猫爪 → MCP**. Restart the server from its ⋯ menu and reopen the sidebar menu. Managed devices may restrict these features.

## See it work

In a project containing a README, ask the agent to “Use the file reader to open README.md and summarize it in one sentence.” Hover over Mira to check the last event time. A file read can be very short, so the timestamp is a better test than waiting for a particular pose.

The app sends six [hook events](https://antigravity.google/docs/hooks/). [Mira's state engine](plugin/scripts/engine.py) selects one animation for all local sessions. Tool names, file extensions and command patterns help distinguish actions. A model call can look like thinking even while the model is generating a text reply. Writing code in chat alone may never trigger the typing animation. A permission prompt may not trigger the raised hand.

Check **最近动作** in the panel or **最近动作与联动诊断** on the pet. Model calls, tool starts and tool completions are counted separately. Generic actions mean a tool was observed but its specific purpose was unclear. The menu shows up to ten recent tool actions.

Short tool actions can be replayed over a model wait. The replay holds up to three recent actions and labels them **刚刚完成**. A single quick tool can stay visible for about 2.65 seconds into the next model call. Repeated actions coalesce and urgent events can interrupt. During longer model waits you may see a puzzle, notes, a crystal ball or a light bulb. These are alternate waiting poses. The **指令提示** label marks an inferred intent from a recognized leading slash directive when present in the event. Mira adds no slash commands of its own. The [mapper](plugin/scripts/routes.py) chooses one action for a composite shell command. It cannot see unreported events, the internals of generic scripts, standalone terminals or activities on another computer.

[See the animated guide and the signal behind each pose →](docs/animations.md)

## Controls

Drag with the left mouse button. Right-click for the menu. This edition uses Chinese menu labels.

| Menu item | Action |
| --- | --- |
| 最近动作与联动诊断 | Check counts and recent actions |
| 隐藏到托盘 / 隐藏浮窗 | Hide and keep receiving events |
| 显示大小 | Choose one of five widths, from 138 to 368 pixels |
| 试播动作 · 5 秒 | Try a single pose for five seconds. A live event can interrupt it |
| 恢复自动切换 | Return to automatic switching |
| 暂停动画 / 继续动画 | Pause or resume animation |
| 重置位置 | Bring Mira back onto the current display |
| 关闭本次浮窗 | Close the window for this session |

## What runs locally

- [Setup](setup_pet.py) writes the plugin to `~/.gemini/config/plugins/mira-paw/`. Its own `hooks.json`, `mcp_config.json` and `sidecars/mira/sidecar.json` are generated during installation. It leaves global hooks and themes untouched.
- The [hook](plugin/scripts/hook.py) receives event data from Antigravity, which can include sensitive input. It inspects selected fields in memory, including the leading slash directive if present. Each temporary event contains a timestamp, event and state names, hashed identifiers, an optional action hint or animation index and an optional failure flag. It omits raw prompts, output, commands, code and file paths. The hook returns `{}` and never runs the command it sees.
- The [player](plugin/scripts/pet.py) consumes and removes events under `~/.mira-paw/events/`. Unread events can remain until a later cleanup. The private Python environment and saved window position also live under `~/.mira-paw/`. Mira has no telemetry, API key or external service at runtime.

- The sidebar server uses local stdio and short-lived requests in `~/.mira-paw/controls/`. Only window controls, status and known previews are accepted. The local activity list contains times, counts and action labels. The player clears stale requests when running.

## Troubleshooting and removal

| Symptom | Try this |
| --- | --- |
| No window | Test `--preview`. If it works, check the desktop plugin and its Automations tab. Use the Open-Mira launcher to recall the window. |
| Always idle | Start a fresh local session and trigger a real tool. Check the last event time. A managed device may restrict plugins or hooks. |
| Python not found | Check `py -0p` on Windows or `python3 --version` on macOS. Select a supported version. If the Windows launcher is missing, try `python setup_pet.py` with a supported Python on your PATH. |
| Download failed | Verify your Python version and access to PyPI. Retry on an approved network. |
| Already installed | Close the player and the app before upgrading. See the instructions for customized installs above. |

To remove Mira, close the floating window, disable the plugin and quit Antigravity. Remove only `~/.gemini/config/plugins/mira-paw/` and `~/.mira-paw/` if you also want to discard the runtime and preferences. On Windows, `~` means `%USERPROFILE%`. Keep the parent folders. Old backups and desktop launchers can be removed separately.

## Project notes

Run `python -m unittest discover -s tests` from this folder for the standard-library tests. The state engine and playback have been checked with simulated events and a headless Qt player. End-to-end testing inside the desktop app on Windows and macOS is still pending. When reporting a problem, include your OS, app and Python versions, and whether preview works. Remove personal paths, keys and conversation content.

**Independent community project.** You are welcome to download, install and run Mira with Antigravity. The character art was made with AI assistance. The floating companion takes its shape from the Antigravity logo. This project is unaffiliated with Google.

[Plugins](https://antigravity.google/docs/plugins/) · [Hooks](https://antigravity.google/docs/hooks/) · [Sidecars](https://antigravity.google/docs/sidecars/) · [PySide6 Essentials](https://pypi.org/project/PySide6-Essentials/)
