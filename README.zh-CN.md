# Mira · Antigravity 猫爪桌宠

[English](README.md) · **[下载 v1.0.0 安装包（Windows 和 macOS）](https://github.com/JerryOu10124/antigravity-mira-pet/releases/download/v1.0.0/antigravity-mira-pet-1.0.0.zip)** · [29 种动作图鉴](docs/animations.md) · [安装步骤](#安装)

Agent 改代码时，Mira 抱起笔记本敲键盘。调用绘图工具时，她架起画板。需要你回答时，她会举手，旁边的小伙伴也跟着举起问号。闲下来一会儿，两只就一起打盹。

<p align="center">
  <img src="plugin/assets/states/coding.webp" width="23%" alt="Mira 抱着电脑写代码">
  <img src="plugin/assets/states/drawing.webp" width="23%" alt="Mira 在画架前作画">
  <img src="plugin/assets/states/ask.webp" width="23%" alt="Mira 举手等你回答">
  <img src="plugin/assets/states/sleep.webp" width="23%" alt="Mira 和小伙伴一起打盹">
</p>

Mira 是一个**透明置顶浮窗**，保留你原有的主题。把她拖到输入框上沿，她会记住屏幕坐标和大小。切换到其他应用时她仍然可见，移动 Antigravity 窗口后需要手动调整位置。

## 安装

请使用支持全局插件、Hooks 和 Sidecars 的 **Google Antigravity 桌面 App**。安装脚本适用于 Windows 和 macOS。电脑需要 [64 位 Python](https://www.python.org/downloads/) 3.10 至 3.14 和 `venv`，建议选 Python 3.12。

1. 点击上方链接下载安装包，或前往[版本发布页](https://github.com/JerryOu10124/antigravity-mira-pet/releases/latest)下载。完整解压后，打开能看到 `setup_pet.py` 的那层文件夹。
2. 完全退出 Antigravity，用当前账户运行对应的安装程序。首次安装会从 PyPI 下载 PySide6 Essentials 和所需组件。

   | 系统 | 双击运行 | 也可在当前目录打开终端执行 |
   | --- | --- | --- |
   | Windows | `Install-Windows.cmd` | `py -3.12 setup_pet.py` |
   | macOS | `Install-macOS.command` | `python3 setup_pet.py` |

3. 看到 `Installed at` 后，重新打开桌面 App。进入 **Plugins → Installed → Mira · 猫爪**，确认插件已启用。插件详情中的 **Automations** 页应显示 Mira。
4. 拖动 Mira，让白色拖鞋刚好搭在输入框的上沿。松开鼠标即可保存位置。打开**新会话**测试联动。

安装器会为当前电脑生成启动命令。多台电脑请分别安装，只复制 `plugin` 文件夹会缺少这些命令。无需输入 `/theme`。

**想先看看动作？** 在上表的终端命令后加 ` --preview`。例如 Windows 运行 `py -3.12 setup_pet.py --preview`。预览会准备独立 Python 环境、循环演示常用动作，不安装插件，也不接收 Agent 事件。右键选择「退出预览」即可关闭。

## 怎么判断联动成功

在有 README 的本地项目里新建会话，让 Agent「请用文件读取工具打开 README.md，用一句话概括它」。鼠标悬停在 Mira 上，查看最近事件时间。读取文件可能只用一瞬间，检查时间比等某个动作出现更可靠。

Mira 接收六类 [Hooks 事件](https://antigravity.google/docs/hooks/)，再根据工具名、文件扩展名及命令特征选择动作。同一台电脑上的多个会话共用一个浮窗，优先显示提问、错误和正在执行的工具。

「思考」表示模型调用中，可能包含等待或生成文字。只在聊天里给出代码时，Mira 可能仍然托着腮。系统权限弹窗也未必能触发举手。

[打开动作图鉴，查看每个动作的触发条件 →](docs/animations.md)

## 操作

左键拖动，右键打开菜单。

| 菜单 | 用法 |
| --- | --- |
| 显示大小 | 从 138 到 368 像素，共五档宽度 |
| 试播动作 · 5 秒 | 单独查看一个动作，真实事件到来时自动结束试播 |
| 恢复自动切换 | 立即回到自动联动 |
| 暂停动画 / 继续动画 | 暂停或恢复播放 |
| 重置位置 | 把 Mira 移回当前屏幕 |
| 关闭本次浮窗 | 本次使用期间关闭桌宠 |

## 本地数据与隐私

- [安装器](setup_pet.py) 在 `~/.gemini/config/plugins/mira-paw/` 中生成插件专属的 `hooks.json` 和 `sidecars/mira/sidecar.json`，不改动现有全局钩子或主题。
- [事件处理程序](plugin/scripts/hook.py) 会接收 Antigravity 传入的数据，其中可能含有敏感内容。程序在内存中检查部分字段，临时文件只保存时间、事件类型、状态代号、散列后的标识符和可选的失败标记。不会将提示词、回复、代码、原始命令或文件路径写入事件文件。程序只返回 `{}`，不会执行读到的命令。
- [浮窗](plugin/scripts/pet.py) 读取 `~/.mira-paw/events/` 下的临时事件后将其删除，未读事件可能保留到后续清理。独立 Python 环境和位置偏好也保存在 `~/.mira-paw/`。桌宠运行期间不上传数据，不需要 API Key。

## 排查与卸载

| 遇到的问题 | 建议操作 |
| --- | --- |
| 看不到桌宠 | 先试 `--preview`。如果可以预览，检查桌面 App 中的插件和 Automations。曾关闭本次浮窗时，可禁用再启用插件。 |
| 一直发呆 | 在新会话中触发一次真实的工具调用，检查「最近事件」时间。受管理的设备可能限制插件或 Hooks。 |
| 找不到 Python | Windows 可用 `py -0p` 查看已安装版本，macOS 可用 `python3 --version`。Windows 没装 py 启动器时，可在确认 Python 版本后运行 `python setup_pet.py`。 |
| 下载依赖失败 | 检查 Python 版本和 PyPI 连接，在允许的网络环境下重试。 |
| 已经装过 | 安装器可将两个早期彩色发卡版本的原装动画换成白色发卡版。已有程序文件和自定义动画不会自动更新。 |

卸载前，先禁用插件并退出 Antigravity。移除 `~/.gemini/config/plugins/mira-paw/`。如果也要清除运行库和偏好，再移除 `~/.mira-paw/`。Windows 的 `~` 代表 `%USERPROFILE%`。请保留这两个目录的上级文件夹。

## 测试与反馈

在项目根目录运行 `python tests/test_mira.py` 可检查状态判断与安装配置，无需安装 Qt。已使用模拟事件和无显示器的 Qt 环境验证状态切换和动画播放。Windows、macOS 上的 Antigravity 客户端实机联动仍待验证。反馈时请注明操作系统、App 版本、Python 版本和预览是否正常。请隐去个人路径、密钥和对话内容。

这是独立社区项目，欢迎下载、安装并在 Antigravity 中使用。角色美术由 AI 辅助制作，漂浮小伙伴的造型参考了 Antigravity 标志。项目与 Google 无隶属关系。

[插件说明](https://antigravity.google/docs/plugins/) · [Hooks 事件](https://antigravity.google/docs/hooks/) · [Sidecars 后台进程](https://antigravity.google/docs/sidecars/) · [PySide6 Essentials](https://pypi.org/project/PySide6-Essentials/)
