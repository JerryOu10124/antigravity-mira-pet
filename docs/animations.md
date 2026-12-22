# 29 animations · 29 种动作

[English guide](../README.md) · [中文安装说明](../README.zh-CN.md)

These are the actual transparent clips the app plays. Open the right-click menu and select **试播动作 · 5 秒** to preview any one of them. Short events can overlap or be skipped. The [classifier](../plugin/scripts/hook.py) and [state engine](../plugin/scripts/engine.py) determine which animation wins.

下方展示的是插件实际播放的透明动画。在桌宠的右键菜单中选「试播动作 · 5 秒」可单独查看。多个事件可能重叠，较短的动作有时会跳过。工具名称和命令特征用于推断当前动作。

## Getting started · 开始工作

| Animation · 动画 | Example trigger | 触发示例 |
| :---: | --- | --- |
| <img src="../plugin/assets/states/startup.webp" width="138" alt="Session start · 会话启动"><br>**Session start** · 会话启动 | A new session sends `SessionStart`. | 新会话发出 `SessionStart`。 |
| <img src="../plugin/assets/states/thinking.webp" width="138" alt="Thinking · 思考"><br>**Thinking** · 思考 | `PreInvocation` marks a model call. | 收到 `PreInvocation`，模型调用开始。 |
| <img src="../plugin/assets/states/review.webp" width="138" alt="Review · 整理"><br>**Review** · 整理 | After `PostInvocation` or a tool finishes. | 模型返回结果，或工具执行结束。 |
| <img src="../plugin/assets/states/plan.webp" width="138" alt="Planning · 写计划"><br>**Planning** · 写计划 | A planning tool or an edit to a file such as `plan.md`. | 调用计划工具，或编辑 `plan.md` 等文件。 |
| <img src="../plugin/assets/states/read.webp" width="138" alt="Reading · 阅读"><br>**Reading** · 阅读 | Read a file or run a recognized file viewer. | 读取文件或使用可识别的查看命令。 |
| <img src="../plugin/assets/states/search.webp" width="138" alt="Searching · 查找"><br>**Searching** · 查找 | Search, list files or run `grep`. | 搜索内容、列出文件或执行 `grep`。 |
| <img src="../plugin/assets/states/browse.webp" width="138" alt="Browsing · 浏览"><br>**Browsing** · 浏览 | Use a browser or a URL-reading tool. | 调用浏览器或网页读取工具。 |

## Making things · 创作与开发

| Animation · 动画 | Example trigger | 触发示例 |
| :---: | --- | --- |
| <img src="../plugin/assets/states/coding.webp" width="138" alt="Coding · 写代码"><br>**Coding** · 写代码 | Write or edit a file or apply a patch. Known document and plan paths have their own poses. | 写入文件或应用补丁。已识别的文档、计划另有动作。 |
| <img src="../plugin/assets/states/writing.webp" width="138" alt="Writing · 写文档"><br>**Writing** · 写文档 | Edit a document such as `.md`, `.docx` or `.txt`. | 编辑 Markdown、Word 或文本等文档。 |
| <img src="../plugin/assets/states/drawing.webp" width="138" alt="Drawing · 作图"><br>**Drawing** · 作图 | Call an image or chart tool such as `generate_image`. | 调用 `generate_image` 或可识别的绘图工具。 |
| <img src="../plugin/assets/states/video.webp" width="138" alt="Video · 处理视频"><br>**Video** · 处理视频 | Run a video tool or an `ffmpeg` command. | 调用视频工具或执行 `ffmpeg` 命令。 |
| <img src="../plugin/assets/states/run.webp" width="138" alt="Running a command · 执行命令"><br>**Running a command** · 执行命令 | Run a shell command with no more specific match. | 执行未归入其他类别的终端命令。 |
| <img src="../plugin/assets/states/tests.webp" width="138" alt="Testing · 运行测试"><br>**Testing** · 运行测试 | Use a test runner or linter such as `pytest` or `npm test`. | 运行 `pytest`、`npm test` 等测试或检查命令。 |
| <img src="../plugin/assets/states/fix.webp" width="138" alt="Debugging · 调试修复"><br>**Debugging** · 调试修复 | Use a recognized debugger, repair tool or fix flag. | 调用调试器、修复工具或使用修复参数。 |
| <img src="../plugin/assets/states/git.webp" width="138" alt="Version control · 版本管理"><br>**Version control** · 版本管理 | Recognized Git or GitHub tools and commands. | 使用可识别的 Git 或 GitHub 工具及命令。 |

## Coordination · 协作与等待

| Animation · 动画 | Example trigger | 触发示例 |
| :---: | --- | --- |
| <img src="../plugin/assets/states/mcp.webp" width="138" alt="MCP · 外部工具"><br>**MCP** · 外部工具 | MCP tools or resources with no more specific match. | 未归入具体动作的 MCP 工具或资源。 |
| <img src="../plugin/assets/states/team.webp" width="138" alt="Collaboration · 协作"><br>**Collaboration** · 协作 | Delegate to another agent, run a workflow or send a message. | 委派子任务、执行工作流或发消息。 |
| <img src="../plugin/assets/states/schedule.webp" width="138" alt="Scheduling · 设置定时任务"><br>**Scheduling** · 设置定时任务 | Create or schedule a task using a recognized tool. | 调用可识别的定时任务工具。 |
| <img src="../plugin/assets/states/ask.webp" width="138" alt="Needs input · 等你回答"><br>**Needs input** · 等你回答 | An explicit question tool such as `ask_question`. | 调用 `ask_question` 等提问工具。 |
| <img src="../plugin/assets/states/background.webp" width="138" alt="Background activity · 后台任务"><br>**Background activity** · 后台任务 | Check task status, wait for a task or stop with `fullyIdle=false`. | 查看后台任务、等待任务或本轮结束时仍有后台活动。 |
| <img src="../plugin/assets/states/other.webp" width="138" alt="Other tools · 使用工具"><br>**Other tools** · 使用工具 | An unrecognized tool starts. | 调用尚未识别的工具。 |

## Results and rest · 结束与休息

| Animation · 动画 | Example trigger | 触发示例 |
| :---: | --- | --- |
| <img src="../plugin/assets/states/done.webp" width="138" alt="Turn complete · 本轮完成"><br>**Turn complete** · 本轮完成 | `Stop` with `NO_TOOL_CALL` and `fullyIdle=true`. | 本轮正常结束，且没有待完成的任务。 |
| <img src="../plugin/assets/states/error.webp" width="138" alt="Error · 出错"><br>**Error** · 出错 | The tool reports an error or the turn ends with an error. | 工具或本轮任务明确返回错误。 |
| <img src="../plugin/assets/states/limited.webp" width="138" alt="Limit reached · 达到上限"><br>**Limit reached** · 达到上限 | The reported reason is a token or invocation limit. | 停止原因是令牌或调用次数达到上限。 |
| <img src="../plugin/assets/states/stopped.webp" width="138" alt="Cancelled · 已取消"><br>**Cancelled** · 已取消 | Antigravity reports `USER_CANCELED`. | 收到用户取消的事件。 |
| <img src="../plugin/assets/states/paused.webp" width="138" alt="Stopped · 本轮停止"><br>**Stopped** · 本轮停止 | A different or unknown stop reason. | 其他或未知的停止原因。 |
| <img src="../plugin/assets/states/stale.webp" width="138" alt="Waiting for status · 状态待更新"><br>**Waiting for status** · 状态待更新 | The expected follow-up event has not arrived. | 长时间没有收到预期的后续事件。 |
| <img src="../plugin/assets/states/idle.webp" width="138" alt="Idle · 发呆"><br>**Idle** · 发呆 | No active work or result to display. | 没有正在进行的任务或待显示的结果。 |
| <img src="../plugin/assets/states/sleep.webp" width="138" alt="Sleeping · 打盹"><br>**Sleeping** · 打盹 | About 90 seconds of inactivity with no active state. | 没有进行中的工作，且已闲置约 90 秒。 |
