# 53 animations · 53 种动作

[English guide](../README.md) · [中文安装说明](../README.zh-CN.md)

These are the actual transparent clips the app plays. Open the right-click menu and select **Preview for 5 seconds** to preview any one of them. Short events can overlap or be skipped. The [classifier](../plugin/scripts/routes.py) and [state engine](../plugin/scripts/engine.py) determine which animation wins.

下方展示的是插件实际播放的透明动画。在桌宠的右键菜单中选「试播动作 · 5 秒」可单独查看。多个事件可能重叠，较短的动作有时会跳过。工具名称和命令特征用于推断当前动作。

## New in 1.1 · 新增动作

**Waiting for the model** can cycle through several poses. The pose alone does not identify the task. **Just finished** marks a recent tool replay.

「模型调用中」的几种姿势只表示等待模型返回。「刚刚完成」指短命令回放。指令提示、工具调用和模型等待的区别见[中文说明](../README.zh-CN.md)。

| Animation · 动画 | Example trigger | 触发示例 |
| :---: | --- | --- |
| <img src="../plugin/assets/states/install.webp" width="138" alt="Install · 拆箱装依赖"><br>**Install** · 拆箱装依赖 | `npm ci`, `uv pip install` | 安装软件包或依赖 |
| <img src="../plugin/assets/states/build.webp" width="138" alt="Build · 搭积木"><br>**Build** · 搭积木 | `npm run build`, `cargo build` | 编译或构建项目 |
| <img src="../plugin/assets/states/download.webp" width="138" alt="Download · 接收文件"><br>**Download** · 接收文件 | `wget`, `curl -o` | 文件下载 |
| <img src="../plugin/assets/states/upload.webp" width="138" alt="Upload · 放纸飞机"><br>**Upload** · 放纸飞机 | `curl -T`, `upload_file` | 文件上传 |
| <img src="../plugin/assets/states/sheets.webp" width="138" alt="Spreadsheets · 按计算器"><br>**Spreadsheets** · 按计算器 | Spreadsheet tools or .xlsx | 操作表格或读取 CSV |
| <img src="../plugin/assets/states/slides.webp" width="138" alt="Slides · 展示图表"><br>**Slides** · 展示图表 | Presentation tools or .pptx | 处理演示文稿 |
| <img src="../plugin/assets/states/database.webp" width="138" alt="Database · 文件柜归档"><br>**Database** · 文件柜归档 | `sqlite3`, `execute_sql` | 数据库查询或脚本 |
| <img src="../plugin/assets/states/camera.webp" width="138" alt="Screenshot · 拍照"><br>**Screenshot** · 拍照 | `browser_take_screenshot` | 浏览器截屏 |
| <img src="../plugin/assets/states/audio.webp" width="138" alt="Audio · 听音乐"><br>**Audio** · 听音乐 | Audio or transcription tools | 音频、转写及语音工具 |
| <img src="../plugin/assets/states/terminal.webp" width="138" alt="Console · 操作老电脑"><br>**Console** · 操作老电脑 | `manage_task` with `send_input` | 向后台任务输入内容 |
| <img src="../plugin/assets/states/clean.webp" width="138" alt="Clean · 扫地"><br>**Clean** · 扫地 | `Remove-Item`, `npm uninstall` | 文件清理或卸载软件包 |
| <img src="../plugin/assets/states/server.webp" width="138" alt="Server · 接网线"><br>**Server** · 接网线 | `python -m http.server`, `npm run dev` | 启动本地服务 |
| <img src="../plugin/assets/states/notes.webp" width="138" alt="Notes · 记笔记"><br>**Notes** · 记笔记 | Model wait or note tool | 模型等待变体或笔记工具 |
| <img src="../plugin/assets/states/puzzle.webp" width="138" alt="Puzzle · 拼图"><br>**Puzzle** · 拼图 | Model wait | 模型等待变体 |
| <img src="../plugin/assets/states/idea.webp" width="138" alt="Idea · 点亮灯泡"><br>**Idea** · 点亮灯泡 | Model wait | 模型等待变体 |
| <img src="../plugin/assets/states/orb.webp" width="138" alt="Crystal ball · 看水晶球"><br>**Crystal ball** · 看水晶球 | Model wait | 模型等待变体 |
| <img src="../plugin/assets/states/folders.webp" width="138" alt="Folders · 整理文件夹"><br>**Folders** · 整理文件夹 | `mkdir`, `Copy-Item` | 新建或移动文件 |
| <img src="../plugin/assets/states/inspect.webp" width="138" alt="Review · 批改长卷"><br>**Review** · 批改长卷 | `ruff check`, `tsc --noEmit` | 静态检查或代码审阅 |
| <img src="../plugin/assets/states/archive.webp" width="138" alt="Archive · 压行李箱"><br>**Archive** · 压行李箱 | `tar`, `7z`, `Compress-Archive` | 压缩或解压 |
| <img src="../plugin/assets/states/map.webp" width="138" alt="Maps · 看地图"><br>**Maps** · 看地图 | Geocoding or directions | 地图地点或路线查询 |
| <img src="../plugin/assets/states/tools.webp" width="138" alt="Configuration · 翻工具箱"><br>**Configuration** · 翻工具箱 | Configuration edit, e.g. .toml | 调整配置 |
| <img src="../plugin/assets/states/tea.webp" width="138" alt="Tea · 喝茶"><br>**Tea** · 喝茶 | Idle for about 38 seconds | 空闲约 38 秒，90 秒后转为打盹 |
| <img src="../plugin/assets/states/cloud.webp" width="138" alt="Cloud · 抱云朵"><br>**Cloud** · 抱云朵 | `docker compose up`, `kubectl` | 容器、部署或云端工具 |
| <img src="../plugin/assets/states/tablet.webp" width="138" alt="Design · 用数位板"><br>**Design** · 用数位板 | Image edits, `magick`, Figma | 有原图输入的绘图、设计工具 |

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
| <img src="../plugin/assets/states/tests.webp" width="138" alt="Testing · 运行测试"><br>**Testing** · 运行测试 | Use a test runner such as `pytest` or `npm test`. | 运行 `pytest`、`npm test` 等测试命令。 |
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
