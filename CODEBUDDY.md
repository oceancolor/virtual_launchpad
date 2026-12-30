# CODEBUDDY.md

项目说明与开发约定，供 CodeBuddy 在每次对话开始时加载。产品与玩法介绍见 @README.md。

## 项目概况

**Virtual Launchpad**：浏览器里的 8×8 虚拟 Launchpad 现场演奏台，也是「激光投影栅格音序器」的软件原型。8 列 = 8 小节，8 行 = 8 声部；纯 Web Audio API 实时合成，音频床、字体与纹理全部 base64 内嵌，成品为单个可离线打开的 HTML 文件（约 0.9–1 MB）。无包管理器、无构建步骤、无前端框架。

当前两条曲目线：
- **圣诞版**（主交付）：`christmas-live-virtual-launchpad.html`，《We Wish You a Merry Christmas》G 大调 / 135 BPM，圣诞红绿金主题。
- **Shimokawa island 版**：`shimokawa-live-stage.html`，★﹌BENJAMIN 原曲 90 BPM → 135 BPM trance 改编。

## 目录速查

| 路径 | 说明 |
| --- | --- |
| `christmas-live-virtual-launchpad.html` / `shimokawa-live-stage.html` | 成品单文件 HTML（内嵌 `BED_B64`，直接双击打开） |
| `christmas_live_template.html` / `live_stage_template.html` | 源码模板，含 `__BED_B64__` 占位符；修改样式与逻辑从这里入手 |
| `make_christmas.py` | 确定性合成圣诞 135 BPM 音频，并把 8 小节循环床注入模板生成成品 |
| `patch_theme.py` / `gen_tartan.py` | 主题补丁（保留现有 `BED_B64` 重建成品）与苏格兰毛呢格纹生成 |
| `make_live_assets.py` / `remix_trance.py` / `verify_mix.py` | Shimokawa 版素材提取、WSOLA 改编与混音校验 |
| `analyze_*.py` | 原曲 BPM / 调性 / 分段分析 |
| `shimokawa-grid-demo.html` | 最早 P0 屏幕原型 |
| `share/` | 海报、截图、二维码与 CDP 截图脚本 `shoot.mjs` |
| `publish-live-stage/` / `publish-christmas-launchpad/` / `deploy-music/` | 发布目录（`.gitignore` 排除，含线上 analytics 标签） |

## 常用命令

```bash
# 圣诞版完整重建（确定性合成，约数分钟；仅需 numpy + stdlib wave）
python make_christmas.py

# 只改主题/样式时用补丁脚本，不重跑音频渲染
python patch_theme.py
python gen_tartan.py       # 仅在需要重新生成格纹时

# JS 语法检查（从模板或成品抽 <script> 内容交给 node --check）
node --check <extracted-script>.js

# 线上截图 / 播放态烟测（需先启动带 --remote-debugging-port=9333 的 Edge）
node share/shoot.mjs
```

依赖：`numpy`（已装在 Python 3.15.2，当前 2.6.0）；旧 Shimokawa 脚本还需 `soundfile` 与本机原曲文件，路径为绝对路径，迁移机器时需先改 `HERE` / `TPL` / `SRC`。

**本机路径（2026-12-30 迁移）**：Python 已迁至 `D:\Python315\python.exe`，临时目录 `TMP`/`TEMP` 与 pip 缓存均在 `D:\Temp`（`py` 启动器、系统 PATH 与用户 TMP/TEMP 已指向 D 盘）。CodeBuddy 当前会话继承了旧环境变量，因此在工具终端里请显式调用 `D:\Python315\python.exe` 并先设置 `$env:TMP='D:\Temp'; $env:TEMP='D:\Temp'`；新开的终端会自动使用 D 盘配置。

## 架构与不变量

- **时间网格**：BPM 135，1 拍 = 0.4444 s，1 小节 = 1.7778 s，8 小节 = 14.2222 s = 16 分步进 × 64；内嵌循环床必须严格等于 8 小节，保证与栅格零漂移对齐。
- **量化手感**：播放中点格子写 `pending[c][r]`，只在该列下一次被调度时提交到 `state[c][r]`（虚线待命 → 下一小节边界生效），不可立即改变当前正在发声的小节。
- **声部与配色**：8 行固定顺序（底鼓 / 滚动低音 / 晶莹贝斯 / 琶音 / 镲组 / 拍手 / 铃铛旋律 / FX）；圣诞版行色 `ROW_RGB` 红 4 / 绿 3 / 金 1，银色只用于闪粉与待命虚线。
- **音频链路**：`master → compressor → destination`；`duck` 随底鼓 sidechain，低音与晶莹贝斯共用；琶音走乒乓延迟 + 混响；晶莹贝斯为 FM 玻璃合成（正弦载波 + ×3.5 调制、调制指数指数衰减 + 低八度 sub），按 `GLASS_PAT` 16 分触发。
- **播放态视觉**：`body.playing` 触发 `.bloom` 辉光、暗角加深、闪粉提亮与逐列扫光；`paint()` 必须用 `classList.toggle` 而非重置 `className`，以免打断 CSS 动画。
- **响应式**：`.grid` 使用 `grid-template-columns: 88px repeat(8, minmax(0, 1fr))`，`1fr` 的 `auto` 下限会在部分内核下导致最右列溢出；`390px` 宽度下 8 列仍需可点按。

## 工作流约定

1. 改页面样式/逻辑 → 编辑对应 `*_template.html` 的 `__BED_B64__` 以外部分；用 `patch_theme.py` 的思路把成品中的 `const BED_B64 = "..."` 填回占位符重建成品，避免重复渲染音频。
2. 改合成音色/旋律 → 编辑 `make_christmas.py` 后完整重跑，保持固定随机种子与峰值 ≤ -1 dBFS、无削波。
3. 发布前用无头 Edge/CDP 跑桌面与手机视口检查：无 console 异常、无横向溢出、播放态小节推进正常。
4. 提交到 `origin`（`https://github.com/oceancolor/virtual_launchpad.git`，分支 `main`），本地身份 Benjamin（GitHub noreply 邮箱 oceancolor / users.noreply.github.com）；不要提交大 WAV、`publish-*/`、`deploy-music/` 与浏览器 profile。

更细的规则按需见 `.codebuddy/rules/`；历史项目决策保存在 CodeBuddy 项目记忆中。

## 下一代架构（2026-12-30 起）

从「8 小节循环演奏页」升级为「服务端 AI 编曲平台 + 可下载现场演出包」：

- **服务端目录 `server/`**（随本仓库提交；`server/.env` 与 `server/data/` 不入库）：Python FastAPI + numpy，承载解码/分析、人声近似分离、WSOLA 变速、LLM 编排（HY4.1-flash）、主题生图（hunyuan-image-3.5）与现场包编译；密钥只走服务器环境变量（`.env`），路径通过 `VLP_WORKSPACE` / `VLP_DATA_DIR` / `VLP_SHIMOKAWA_OGG` 覆盖以便部署到 Linux。
- **数据契约**：`project.json` v1（bar/step 为单位，`original_bpm` / `target_bpm` 解耦，含 sections、harmony、voices、patterns、effects、人声轨），`theme.json`（色板/美术字/背景/光效参数）。
- **编曲台（在线）**：上传原曲 → 服务端分析 → 全曲时间轴与 8 小节窗口精编 → AI 对话式编排 → 导出工程。
- **演奏页（导出后单文件离线）**：场景条 + 全曲迷你时间轴 + 8×8 当前窗口栅格 + 人声轨 + 浏览器光效，预留 OSC/DMX/WebSocket cue；现场控制器下载含特效与工程的整包离线运行。
- 种子工程两张：`christmas-merry-135`（135 BPM / 81 小节）与 `shimokawa-island`（原曲 90.06 BPM → 135 / 81 小节，含 7 段落、人声轨及原曲 ogg 引用 `C:\Users\Administrator\Music\★﹌BENJAMIN - Shimokawa island_L.ogg`），配套主题包 `christmas-foil`、`shimokawa-island`。
- 无密钥最小闭环已通（2026-12-30）：`POST /api/v1/projects/import`（mp3/wav/ogg/flac 上传或音频直链 + 风格描述 + 可选目标 BPM）→ `app/analyzer.py`（BPM/拍相位/调性/逐小节和弦/段落/人声近似分离）→ `app/arrange.py`（确定性编排与主题）→ `POST /api/v1/projects/{id}/export`（`app/compiler.py` + `app/templates/live_runtime.html`，人声 WSOLA 变速对齐）→ 单文件离线演奏页 HTML 与现场 ZIP。端到端实测 Shimokawa 原曲约 2.5 s，编译 HTML 8.7 MB（含人声 stem）。
- 开发服务：`cd server; D:\Python315\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000`（`TMP`/`TEMP` 设 `D:\Temp`），将来部署到 `152.136.49.204`。详见 `server/README.md`。

## 迁移记录

2026-12-29 从 WorkBuddy 迁移至 CodeBuddy：原 `.workbuddy/memory/` 的已确认项目结论已迁移为 CodeBuddy 项目记忆；`.workbuddy/` 原目录保留作历史存档，不再作为活跃配置使用。
