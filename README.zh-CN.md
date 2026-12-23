# Mira 1.2.1 · Antigravity 猫爪桌宠

[English](README.md) · **[一键安装](#一条命令安装并打开)** · [重新打开](#以后怎么打开) · [53 种动作图鉴](docs/animations.md) · [安装和升级](#安装)

在 Antigravity 左侧点 **Mira · 猫爪** 就能叫回浮窗。Mira 收到安装依赖的命令会拆箱，构建时搭积木，处理表格时按计算器。她的小伙伴也会帮忙接文件、亮灯和打拍子。保留了白色四角星发卡和纯白猫爪拖鞋。

<p align="center">
  <img src="plugin/assets/states/install.webp" width="23%" alt="Mira 拆箱安装依赖">
  <img src="plugin/assets/states/drawing.webp" width="23%" alt="Mira 在画架前作画">
  <img src="plugin/assets/states/build.webp" width="23%" alt="Mira 搭积木构建项目">
  <img src="plugin/assets/states/sleep.webp" width="23%" alt="Mira 和小伙伴一起打盹">
</p>

Mira 是一个**透明置顶浮窗**，保留你原有的主题。把她拖到输入框上沿，她会记住屏幕坐标和大小。切换到其他应用时她仍然可见，移动 Antigravity 窗口后需要手动调整位置。

## 1.2 新功能

右键点击 Mira，选择 **Language / 语言 → English**，也可以在侧栏顶部切换语言。默认中文，重启后保留上次选择。

在 1.2.1 中，点击「重新连接」只检查连接，已隐藏的浮窗会保持隐藏。事件乱序到达时，Mira 会同步修正动画、最近动作和计数。只要时间戳能区分前后两轮，取消后的旧结果就不会打断新任务。

## 1.1 新功能

新增 24 种动作，共 **53 种**。短命令会在模型等待期间短暂回放。侧栏面板可以找回桌宠、查看最近动作、试播动画。如果侧栏暂不可用，双击对应系统的 **Open-Mira** 启动器也能打开浮窗。

## 安装

### 一条命令安装并打开

macOS 最低版本为 12，使用 Python 3.14 时需要 macOS 13 或更高版本。若原 Python 已卸载，安装器会把失效环境备份到 `~/.mira-paw/runtime-backup-*/` 后重建。

Windows 或 macOS 上已有 Node.js 18+、npm 和 Git 时，打开终端运行下面这条命令。Windows PowerShell 如果限制脚本执行，把 `npx` 换成 `npx.cmd` 即可。

```sh
npx --yes github:JerryOu10124/antigravity-mira-pet
```

也可以直接把这句话发给 Antigravity：

> 请安装并打开 https://github.com/JerryOu10124/antigravity-mira-pet 的 main 分支最新版。按 README 的 npx 一键安装方式执行，完成后确认浮窗状态。

Antigravity 可能会请你批准安装命令。部分终端在命令结束时会关闭浮窗。此时重启 Antigravity，或在文件管理器中打开 `~/.mira-paw/`，双击 Open-Mira 即可，无需重装。Windows 可在资源管理器地址栏输入 `%USERPROFILE%\.mira-paw`。

安装器优先复用本机 Python。缺少合适版本时，会从 PyPI 下载并校验 uv，再从 GitHub 下载专用 Python 3.12 到 `~/.mira-paw/python`，无需修改系统 PATH。首次安装还会从 PyPI 下载 Qt。浮窗打开后，**重启 Antigravity 并新建会话**，让插件接收事件。必要时在 Plugins → Installed 启用 Mira。

启动器 Open-Mira 保存在 `~/.mira-paw/`，以后可以双击打开。只安装不打开可在命令末尾加 `--no-open`，只试播加 `--preview`。升级前先关闭 Mira 和 Antigravity，再从独立终端运行。备份与回退方法见下文。

### 手动安装（备用）

请使用支持全局插件、Hooks 和 Sidecars 的 **Google Antigravity 桌面 App**。安装脚本适用于 Windows 和 macOS。电脑需要 [64 位 Python](https://www.python.org/downloads/) 3.10 至 3.14 和 `venv`，建议选 Python 3.12。

1. [下载 v1.2.1 安装包（Windows 和 macOS）](https://github.com/JerryOu10124/antigravity-mira-pet/releases/download/v1.2.1/antigravity-mira-pet-1.2.1.zip)，或前往[版本发布页](https://github.com/JerryOu10124/antigravity-mira-pet/releases/tag/v1.2.1)下载安装包。完整解压后，打开能看到 `setup_pet.py` 的那层文件夹。
2. 若桌宠正在运行，右键 Mira 选择「关闭本次浮窗」，完全退出 Antigravity，用当前账户运行对应的安装程序。首次安装会从 PyPI 下载 PySide6 Essentials 和所需组件。

   | 系统 | 双击运行 | 也可在当前目录打开终端执行 |
   | --- | --- | --- |
   | Windows | `Install-Windows.cmd` | `py -3.12 setup_pet.py` |
   | macOS | `Install-macOS.command` | `python3 setup_pet.py` |

3. 看到 `Installed at` 后，重新打开桌面 App。进入 **Plugins → Installed → Mira · 猫爪**，确认插件已启用。插件详情中的 **Automations** 页应显示 Mira。
4. 拖动 Mira，让白色拖鞋刚好搭在输入框的上沿。松开鼠标即可保存位置。打开**新会话**测试联动。

安装器会为当前电脑生成启动命令。多台电脑请分别安装，只复制 `plugin` 文件夹会缺少这些命令。无需输入 `/theme`。

**想先看看动作？** 在上表的终端命令后加 ` --preview`。例如 Windows 运行 `py -3.12 setup_pet.py --preview`。预览会准备独立 Python 环境、循环演示常用动作，不安装插件，也不接收 Agent 事件。右键选择「退出预览」即可关闭。

**从旧版升级**　可以直接运行上面的安装程序。安装器会识别原装的 Mira-Pet 和公开的 1.0.0、1.1.0、1.2.0 版本，验证程序文件、动画和本地配置，备份旧目录到 `~/.gemini/config/.mira-backup-*/mira-paw/`，再整体更新。原来的位置和大小保存在 `~/.mira-paw/position.json`。若提示装过自定义版，先退出程序，把原插件目录完整移到插件目录之外留存，再安装。回退时退出两端，把当前 Mira 文件夹移出插件目录，再把备份中的 `mira-paw` 文件夹放回原处。

## 以后怎么打开

- **侧栏**　进入左侧 **Plugins → ⋯ → Show in Sidebar**，勾选一次 **Mira · 猫爪**（英文界面可能显示 **Mira · Paw**）。之后点击左侧 Mira 入口即可唤回浮窗。面板已打开时，直接点「显示 Mira」。支持的版本也可从对话右侧的加号打开面板。
- **系统托盘**　临时让开屏幕时，右键桌宠选择「隐藏到托盘」。Windows 通知区域或 macOS 菜单栏支持托盘时，用彩色小伙伴图标重新显示。系统可能将图标收进折叠菜单。
- **桌面**　把 Windows 的 `Open-Mira.cmd` 或 macOS 的 `Open-Mira.command` 单独复制到桌面。即使没有侧栏入口，也能双击启动，无需重复安装。退出 Antigravity 后，单独启动的浮窗可继续运行。插件禁用时只能显示浮窗，启用后才能接收联动事件。
- **找回位置**　如果 Mira 跑到了其他屏幕，点击侧栏面板的「找回位置」即可移回当前屏幕。

侧栏依赖 [MCP Apps](https://antigravity.google/docs/mcp-apps/) 的全局入口，适用于支持该功能的 Antigravity App 2.34.0 及以后版本。找不到入口时，检查 **Plugins → Installed → Mira · 猫爪 → MCP** 里名为 `mira` 的服务是否在运行，可在服务的 ⋯ 中选择 Restart，然后重新打开侧栏菜单。组织策略或客户端差异可能导致入口不可用。

## 怎么判断联动成功

在有 README 的本地项目里新建会话，让 Agent「用文件读取工具打开 README.md，再列出项目目录」。读取文件的动作可能一闪而过，把鼠标悬停在 Mira 上可以查看最近事件时间。

**如果 Mira 一直在思考**，打开侧栏「最近动作」，或右键 Mira 选择「最近动作与联动诊断」，对比测试前后的计数。

- 只有「模型调用」增加，说明 Mira 没收到这一轮的工具事件。
- 工具计数和「通用动作」一起增加，说明 Mira 收到了工具事件，但只能识别出大致类别。

反馈这类问题时，提供上述计数和脱敏后的命令类型即可，请勿发送完整命令。

Mira 接收六类 [Hooks 事件](https://antigravity.google/docs/hooks/)，再根据工具名、文件扩展名及命令特征选择动作。同一台电脑上的多个会话共用一个浮窗，优先显示提问、错误和正在执行的工具。

短命令结束后，最多保留最近 3 个动作，回放时会标「刚刚完成」。下一轮模型调用期间，单个短动作可延续约 2.65 秒。连续相同动作会合并，密集任务、并行任务和紧急事件可能跳过部分回放。

模型调用中，Mira 会在托腮、拼图、记笔记、看水晶球和举灯泡之间切换。它们都是等待动画。仅在输入以已知斜杠指令开头，且客户端把它随模型事件传过来时，才显示「指令提示」。这不代表已执行该指令，也不会给 Antigravity 新增命令。聊天中给出代码、仅限界面的操作和系统授权弹窗未必产生工具事件，独立终端和其他电脑的活动也无法看到。

命令识别会检查可执行程序、文件名和开关，支持常见 PowerShell、cmd、Bash 组合命令及嵌套 MCP 工具。复合命令只选一个主要动作。通用脚本内部执行的具体工作和服务端未上报的工具无法还原。

[打开动作图鉴，查看每个动作的触发条件 →](docs/animations.md)

## 操作

左键拖动，右键打开菜单。

| 菜单 | 用法 |
| --- | --- |
| Language / 语言 | 切换中文或英文 |
| 最近动作与联动诊断 | 查看本次运行的事件计数及最多 10 次近期工具动作 |
| 隐藏到托盘或隐藏浮窗 | 暂时收起，保留联动 |
| 显示大小 | 从 138 到 368 像素，共五档宽度 |
| 试播动作 · 5 秒 | 单独查看一个动作，真实事件到来时自动结束试播 |
| 恢复自动切换 | 立即回到自动联动 |
| 暂停动画 / 继续动画 | 暂停或恢复播放 |
| 重置位置 | 把 Mira 移回当前屏幕 |
| 关闭本次浮窗 | 本次使用期间关闭桌宠 |

## 本地数据与隐私

Mira 在内存中保留最近 10 分钟的脱敏事件，按发生时间补入迟到的通知。累计计数、识别已有任务和重复回复所需的信息会跨过这段时间继续保留。退出 Mira 后，这些内存记录随之清除。

多个工具并行运行且缺少调用编号和步骤号时，Mira 优先根据工具和动作配对。信息不足时，优先匹配最早开始的同名任务。时间戳和其他可用信息完全相同时，无法还原真实先后顺序。

从 1.2.0 升级时，旧队列里的工具名、带步骤号的工具名和调用编号可能对应同一个标识。Mira 会先核对动作，再决定是否合并。取消后收到的旧结果如果也可能是匿名调用，只有新版随后给出相符的调用编号和动作、且没有新的开始通知时，Mira 才会过滤这次重发。新的匿名结果仍会单独计数。旧记录中的信息完全相同时，仍可能无法区分不同调用。

- [安装器](setup_pet.py) 在 `~/.gemini/config/plugins/mira-paw/` 中生成插件专属的 `hooks.json`、`mcp_config.json` 和 `sidecars/mira/sidecar.json`，不改动现有全局钩子或主题。
- [事件处理程序](plugin/scripts/hook.py) 会接收 Antigravity 传入的数据，其中可能含有敏感内容。程序在内存中检查工具信息和输入开头的斜杠指令。临时文件保存时间、事件类型、状态代号和散列后的标识符，按需记录模型调用序号、初始步骤数的散列值、指令对应的动作代号，以及失败、缺少调用编号或动作分类不确定的标记。不会将提示词、回复、代码、原始命令或文件路径写入事件文件。程序只返回 `{}`，不会执行读到的命令。
- [浮窗](plugin/scripts/pet.py) 读取 `~/.mira-paw/events/` 下的临时事件后将其删除，未读事件可能保留到后续清理。独立 Python 环境、语言偏好、浮窗大小和位置也保存在 `~/.mira-paw/`。桌宠运行期间不上传数据，不需要 API Key。

- 侧栏使用本机标准输入输出和 `~/.mira-paw/controls/` 下的短时控制文件，只接受显示、隐藏、移回屏幕、尺寸、语言切换、暂停、恢复、试播、恢复自动切换和查询状态。侧栏请求不接受脚本或任意路径。诊断只显示动作、时间与计数。已经处理的消息会被移除，意外中断的消息在桌宠继续运行时清除。

## 排查与卸载

| 遇到的问题 | 建议操作 |
| --- | --- |
| 看不到桌宠 | 先试 `--preview`。如果可以预览，检查桌面 App 中的插件和 Automations。也可双击对应的 Open-Mira 启动器。 |
| 一直发呆 | 在新会话中触发一次真实的工具调用，检查「最近事件」时间。受管理的设备可能限制插件或 Hooks。 |
| 找不到 Python | Windows 可用 `py -0p` 查看已安装版本，macOS 可用 `python3 --version`。Windows 没装 py 启动器时，可在确认 Python 版本后运行 `python setup_pet.py`。 |
| 下载依赖失败 | 检查 Python 版本和 PyPI 连接，在允许的网络环境下重试。 |
| 已经装过 | 直接安装可升级原版，遇到自定义文件会停下。请参考上面的「从旧版升级」。 |

卸载前，先关闭浮窗、禁用插件并退出 Antigravity。移除 `~/.gemini/config/plugins/mira-paw/`。如果也要清除运行库和偏好，再移除 `~/.mira-paw/`。Windows 的 `~` 代表 `%USERPROFILE%`。旧版备份及手动放到桌面的启动器可按需保留。请保留这两个目录的上级文件夹。

## 测试与反馈

在项目根目录运行 `python -m unittest discover -s tests` 可检查状态判断与安装配置，无需安装 Qt。安装 PySide6 后可同时检查浮窗显示。已安装 Playwright 和 Chrome 时，设置环境变量 `MIRA_BROWSER_CHANNEL=chrome` 可加测侧栏断线重连。测试使用模拟事件，不会发起 Antigravity 对话。反馈时请注明操作系统、App 版本、Python 版本和预览是否正常。请隐去个人路径、密钥和对话内容。

这是独立社区项目，欢迎下载、安装并在 Antigravity 中使用。角色美术由 AI 辅助制作，漂浮小伙伴的造型参考了 Antigravity 标志。项目与 Google 无隶属关系。

[插件说明](https://antigravity.google/docs/plugins/) · [Hooks 事件](https://antigravity.google/docs/hooks/) · [Sidecars 后台进程](https://antigravity.google/docs/sidecars/) · [PySide6 Essentials](https://pypi.org/project/PySide6-Essentials/)
