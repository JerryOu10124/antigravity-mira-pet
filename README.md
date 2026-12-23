# Mira for Antigravity 1.2.1

[简体中文](README.zh-CN.md) · **[One-command install](#install-and-open-with-one-command)** · [Open Mira again](#open-mira-again) · [53 animations](docs/animations.md) · [Install](#install)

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

In 1.2.1, **Reconnect** checks the connection without showing a hidden window. When events arrive out of order, Mira corrects the animation, recent activity and counters together. Late results from a canceled turn no longer interrupt a new one when the timestamps distinguish the two.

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

1. [Download the v1.2.1 ZIP for Windows and macOS](https://github.com/JerryOu10124/antigravity-mira-pet/releases/download/v1.2.1/antigravity-mira-pet-1.2.1.zip) or get it from the [v1.2.1 release](https://github.com/JerryOu10124/antigravity-mira-pet/releases/tag/v1.2.1). Extract the entire archive. Open the folder containing `setup_pet.py`.
2. If Mira is running, right-click her and choose **Quit Mira**, then quit Antigravity completely. Run the installer for your computer under your regular account. The first run downloads PySide6 Essentials and its dependencies from PyPI.

   | System | Double-click | Or run in this folder |
   | --- | --- | --- |
   | Windows | `Install-Windows.cmd` | `py -3.12 setup_pet.py` |
   | macOS | `Install-macOS.command` | `python3 setup_pet.py` |

3. When the installer prints `Installed at`, reopen the desktop app. Go to **Plugins → Installed → Mira · 猫爪** and enable it if needed. Check the plugin's **Automations** tab for Mira.
4. Drag Mira so her slippers rest on the top edge of the prompt box. Start a **new conversation** to test activity.

The installer creates local launch commands for each computer. Run it on each machine. Copying the `plugin` folder alone skips this step. There is no `/theme` command to run.

**Want a preview first?** Add `--preview` to the terminal command above. This sets up the local Python environment and plays sample clips without installing the plugin or listening to agent events. Right-click and choose **Exit preview** to quit.

**Upgrade from 1.0, 1.1 or 1.2.0**　Run the installer in the extracted folder. It verifies the installed files, backs up a stock plugin to `~/.gemini/config/.mira-backup-*/mira-paw/` and keeps your window size and position in `~/.mira-paw/position.json`. If custom files are detected, the installer stops. Move the old plugin outside the plugins folder and keep it safe before trying again. To roll back, close both apps, move the new plugin out and return the backup to its original location.

## Open Mira again

- **Sidebar** — Under **Plugins → ⋯ → Show in Sidebar**, select **Mira · 猫爪** (or **Mira · Paw**) once. Click Mira in the sidebar to reopen her, or choose **Show Mira** if the panel is already open. On supported clients, the conversation panel’s **+** menu also opens the controls.
- **System tray** — Right-click Mira and choose **Hide in tray**. Click the rainbow tray icon to show her again.
- **Desktop shortcut** — Copy `Open-Mira.cmd` (Windows) or `Open-Mira.command` (macOS) to your desktop. Double-click it to reopen Mira without reinstalling, even without a sidebar. The window can stay open after Antigravity closes. Keep the plugin enabled to receive agent events.
- **Wrong screen** — Click **Recenter** in the panel to bring Mira back to the current display.

The panel uses [MCP Apps](https://antigravity.google/docs/mcp-apps/) on compatible Antigravity App 2.34.0+ clients. If the entry is missing, check the `mira` server under **Plugins → Installed → Mira · 猫爪 → MCP**. Restart the server from its ⋯ menu and reopen the sidebar menu. Managed devices may restrict these features.

## See it work

Start a new conversation in a project that has a README. Ask the agent to “Use the file reader to open README.md, then list the project directory.” Hover over Mira to check the last event time. A file read can finish before you notice the animation.

**If Mira keeps thinking**, compare the counts before and after the test in **Recent activity** in the sidebar or right-click Mira and choose **Recent activity and diagnostics**.

- If only **Model calls** increases, Mira received no tool events for that turn.
- If the tool counts and **Generic actions** increase together, Mira received a tool event but could only assign a general category.

When reporting this issue, share the counts and a sanitized description of the command type. Leave out the full command.

The app sends six [hook events](https://antigravity.google/docs/hooks/). [Mira's state engine](plugin/scripts/engine.py) selects one animation for all local sessions. Tool names, file extensions and command patterns help distinguish actions. A model call can look like thinking even while the model is generating a text reply. Writing code in chat alone may never trigger the typing animation. A permission prompt may not trigger the raised hand.

Short tool actions can be replayed over a model wait. The replay holds up to three recent actions and labels them **Just finished**. A single quick tool can stay visible for about 2.65 seconds into the next model call. Repeated actions coalesce and urgent events can interrupt. During longer model waits you may see a puzzle, notes, a crystal ball or a light bulb. These are alternate waiting poses. The **From your prompt** label marks an inferred intent from a recognized leading slash directive when present in the event. Mira adds no slash commands of its own. The [mapper](plugin/scripts/routes.py) chooses one action for a composite shell command. It cannot see unreported events, the internals of generic scripts, standalone terminals or activities on another computer.

[See the animated guide and the signal behind each pose →](docs/animations.md)

## Controls

Drag with the left mouse button. Right-click for the menu.

| Menu item | Action |
| --- | --- |
| Language / 语言 | Switch between English and Chinese |
| Recent activity and diagnostics | Check event counts and up to ten recent tool actions |
| Hide in tray / Hide Mira | Hide and keep receiving events |
| Window size | Choose one of five widths, from 138 to 368 pixels |
| Preview for 5 seconds | Try a single pose for five seconds. A live event can interrupt it |
| Resume automatic switching | Return to automatic switching |
| Pause / Resume | Pause or resume animation |
| Reset position | Bring Mira back onto the current display |
| Quit Mira | Close the window for this session |

## What runs locally

Mira keeps the last ten minutes of sanitized events in memory to put late arrivals back in order. It keeps running totals and the information needed to recognize existing tasks and duplicate replies across that interval. This history ends when you quit Mira.

For parallel calls without IDs or step numbers, Mira uses the tool and action when available. If the details are missing, it matches the earliest compatible start. Calls with identical timestamps and no distinguishing details have no recoverable order.

When upgrading from 1.2.0, a queued event can use the same identifier for a tool name, a numbered step or a call ID. Mira checks the action before combining those events. If a canceled result could be anonymous, Mira filters a later repeat when the new event supplies the matching call ID and action without a new start. Anonymous results remain independent. Older events with identical details can still be indistinguishable.

- [Setup](setup_pet.py) writes the plugin to `~/.gemini/config/plugins/mira-paw/`. Its own `hooks.json`, `mcp_config.json` and `sidecars/mira/sidecar.json` are generated during installation. It leaves global hooks and themes untouched.
- The [hook](plugin/scripts/hook.py) receives event data from Antigravity, which can include sensitive input. It inspects selected fields in memory, including the leading slash directive if present. Temporary events contain a timestamp, event and state names, and hashed identifiers. They may also include a model invocation number, a hash of the initial step count, an action hint, and flags indicating failure, a missing call ID or an uncertain action classification. They omit raw prompts, output, commands, code and file paths. The hook returns `{}` and never runs the command it sees.
- The [player](plugin/scripts/pet.py) consumes and removes events under `~/.mira-paw/events/`. Unread events can remain until a later cleanup. The private Python environment and saved language, window size and position also live under `~/.mira-paw/`. Mira has no telemetry, API key or external service at runtime.

- The sidebar server uses local stdio and short-lived requests in `~/.mira-paw/controls/`. Only window controls, language changes, status and known previews are accepted. The local activity list contains times, counts and action labels. The player clears stale requests when running.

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

Run `python -m unittest discover -s tests` from this folder for the standard-library tests. Run with PySide6 to include display tests. With Playwright and Chrome installed, set `MIRA_BROWSER_CHANNEL=chrome` to include sidebar reconnection. These tests simulate host events. They do not start an Antigravity conversation. When reporting a problem, include your OS, app and Python versions, and whether preview works. Remove personal paths, keys and conversation content.

**Independent community project.** You are welcome to download, install and run Mira with Antigravity. The character art was made with AI assistance. The floating companion takes its shape from the Antigravity logo. This project is unaffiliated with Google.

[Plugins](https://antigravity.google/docs/plugins/) · [Hooks](https://antigravity.google/docs/hooks/) · [Sidecars](https://antigravity.google/docs/sidecars/) · [PySide6 Essentials](https://pypi.org/project/PySide6-Essentials/)
