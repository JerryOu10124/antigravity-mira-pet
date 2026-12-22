# Mira for Antigravity

[简体中文](README.zh-CN.md) · **[Download v1.0.0 for Windows & macOS](https://github.com/JerryOu10124/antigravity-mira-pet/releases/download/v1.0.0/antigravity-mira-pet-1.0.0.zip)** · [All 29 animations](docs/animations.md) · [Install](#install)

Mira sits above your prompt box with a tiny floating companion. She takes out a laptop when the agent edits code, sets up an easel for image tools and raises her hand when a tool asks you a question. Leave them alone for a while and they fall asleep together.

<p align="center">
  <img src="plugin/assets/states/coding.webp" width="23%" alt="Mira types on her laptop">
  <img src="plugin/assets/states/drawing.webp" width="23%" alt="Mira paints at an easel">
  <img src="plugin/assets/states/ask.webp" width="23%" alt="Mira raises her hand to ask for input">
  <img src="plugin/assets/states/sleep.webp" width="23%" alt="Mira and her companion take a nap">
</p>

Mira runs as a **transparent, always-on-top desktop window**. Drag her into place once. She remembers her screen position and size, stays visible over other apps and leaves your Antigravity theme alone. If you move the app window, drag her again.

## Install

You need **Google Antigravity App for desktop** with global plugins, hooks and sidecars enabled. The launcher scripts target Windows and macOS. You also need [64-bit Python](https://www.python.org/downloads/) 3.10–3.14 with `venv`. Python 3.12 is a good default.

1. Download the ZIP above or get it from [Releases](https://github.com/JerryOu10124/antigravity-mira-pet/releases/latest). Extract the **whole** archive. Open the folder containing `setup_pet.py`.
2. Quit Antigravity completely. Run the installer for your computer under your regular account. The first run downloads PySide6 Essentials and its dependencies from PyPI.

   | System | Double-click | Or run in this folder |
   | --- | --- | --- |
   | Windows | `Install-Windows.cmd` | `py -3.12 setup_pet.py` |
   | macOS | `Install-macOS.command` | `python3 setup_pet.py` |

3. When the installer prints `Installed at`, reopen the desktop app. Go to **Plugins → Installed → Mira · 猫爪** and enable it if needed. Check the plugin's **Automations** tab for Mira.
4. Drag Mira so her slippers rest on the top edge of the prompt box. Start a **new conversation** to test activity.

The installer creates local launch commands for each computer. Run it on each machine. Copying the `plugin` folder alone skips this step. There is no `/theme` command to run.

**Want a preview first?** Add `--preview` to the terminal command above. This sets up the local Python environment and plays sample clips without installing the plugin or listening to agent events. Right-click and choose **退出预览** to quit.

## See it work

In a project containing a README, ask the agent to “Use the file reader to open README.md and summarize it in one sentence.” Hover over Mira to check the last event time. A file read can be very short, so the timestamp is a better test than waiting for a particular pose.

The app sends six [hook events](https://antigravity.google/docs/hooks/). [Mira's state engine](plugin/scripts/engine.py) selects one animation for all local sessions. Tool names, file extensions and command patterns help distinguish actions. A model call can look like thinking even while the model is generating a text reply. Writing code in chat alone may never trigger the typing animation. A permission prompt may not trigger the raised hand.

[See the animated guide and the signal behind each pose →](docs/animations.md)

## Controls

Drag with the left mouse button. Right-click for the menu. This edition uses Chinese menu labels.

| Menu item | Action |
| --- | --- |
| 显示大小 | Choose one of five widths, from 138 to 368 pixels |
| 试播动作 · 5 秒 | Try a single pose for five seconds. A live event can interrupt it |
| 恢复自动切换 | Return to automatic switching |
| 暂停动画 / 继续动画 | Pause or resume animation |
| 重置位置 | Bring Mira back onto the current display |
| 关闭本次浮窗 | Close the window for this session |

## What runs locally

- [Setup](setup_pet.py) writes the plugin to `~/.gemini/config/plugins/mira-paw/`. Its own `hooks.json` and `sidecars/mira/sidecar.json` are generated during installation. It leaves global hooks and themes untouched.
- The [hook](plugin/scripts/hook.py) receives event data from Antigravity, which can include sensitive input. It inspects selected fields in memory. Each temporary event contains a timestamp, event and state names, hashed identifiers and an optional failure flag. It omits raw prompts, output, commands, code and file paths. The hook returns `{}` and never runs the command it sees.
- The [player](plugin/scripts/pet.py) consumes and removes events under `~/.mira-paw/events/`. Unread events can remain until a later cleanup. The private Python environment and saved window position also live under `~/.mira-paw/`. Mira has no telemetry, API key or external service at runtime.

## Troubleshooting and removal

| Symptom | Try this |
| --- | --- |
| No window | Test `--preview`. If it works, check the desktop plugin and its Automations tab. Toggle the plugin off and on after closing the floating window. |
| Always idle | Start a fresh local session and trigger a real tool. Check the last event time. A managed device may restrict plugins or hooks. |
| Python not found | Check `py -0p` on Windows or `python3 --version` on macOS. Select a supported version. If the Windows launcher is missing, try `python setup_pet.py` with a supported Python on your PATH. |
| Download failed | Verify your Python version and access to PyPI. Retry on an approved network. |
| Already installed | This installer can refresh two earlier stock animation sets. It leaves customized sets alone and does not upgrade existing program files. |

To remove Mira, disable the plugin and quit Antigravity. Remove only `~/.gemini/config/plugins/mira-paw/` and `~/.mira-paw/` if you also want to discard the runtime and preferences. On Windows, `~` means `%USERPROFILE%`. Keep the parent folders.

## Project notes

Run `python tests/test_mira.py` from this folder for the standard-library tests. The state engine and playback have been checked with simulated events and a headless Qt player. End-to-end testing inside the desktop app on Windows and macOS is still pending. When reporting a problem, include your OS, app and Python versions, and whether preview works. Remove personal paths, keys and conversation content.

**Independent community project.** You are welcome to download, install and run Mira with Antigravity. The character art was made with AI assistance. The floating companion takes its shape from the Antigravity logo. This project is unaffiliated with Google.

[Plugins](https://antigravity.google/docs/plugins/) · [Hooks](https://antigravity.google/docs/hooks/) · [Sidecars](https://antigravity.google/docs/sidecars/) · [PySide6 Essentials](https://pypi.org/project/PySide6-Essentials/)
