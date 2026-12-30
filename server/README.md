# Virtual Launchpad Server

核心服务端：解码/分析、AI 编排、主题生成、现场包编译。代码随仓库分发（`server/`），运行密钥只存服务器环境变量，**不要提交 `.env` 或 `data/`**。

## 本地启动

```powershell
cd server
$env:TMP='D:\Temp'; $env:TEMP='D:\Temp'
& 'D:\Python315\python.exe' -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

复制 `.env.example` 为 `.env` 并填写 `HY_API_KEY` / `HUNYUAN_IMAGE_API_KEY`（密钥仅存服务器环境变量，不入库）。路径默认为仓库根与 `server/data`，可通过 `VLP_WORKSPACE`、`VLP_DATA_DIR`、`VLP_SHIMOKAWA_OGG` 覆盖，便于部署到 Linux 服务器。

## P0 内容

- `app/schemas.py`：`Project` / `ThemePack` / `EffectCue` / `BundleManifest` v1 数据契约，所有音乐位置以 bar/step 存储，与 BPM 解耦。
- `app/seed.py`：从 `make_christmas.py` 常量解析生成 81 小节圣诞种子工程（6 段落、8 小节和弦循环、8 合成声部 + 人声轨、光效 cue）。
- `app/main.py`：`/health`、`/api/v1/projects`、`/api/v1/themes/{id}`。

## 无密钥最小闭环（已通）

在 `http://127.0.0.1:8000/` 页面上传音频或填直链 + 风格描述 → 生成工程 → 导出演奏台；或直接调 API：

```
POST /api/v1/projects/import   multipart: file 或 url, style, title?, target_bpm?
POST /api/v1/projects/{id}/export   编译单文件离线 HTML + 现场 ZIP
GET  /live/project/{id}             预览编译出的演奏台
GET  /api/v1/bundles/{filename}     下载 HTML / ZIP
```

- `app/analyzer.py`：numpy STFT/BPM 自相关、调性与逐小节和弦、RMS 分段、mid/side + 带通 + 时间平滑 HPSS 人声近似分离、WSOLA 变速。
- `app/arrange.py`：风格关键词解析（BPM/主题/密度）→ 确定性 16 分 pattern 编排与主题包。
- `app/compiler.py` + `app/templates/live_runtime.html`：内嵌工程、主题与变速人声 stem，编译成单文件离线演奏页（场景条 + 全曲时间轴 + 8×8 窗口 + 人声轨 + 光效），附 `effects.json` 与 ZIP。

实测 Shimokawa 原曲 ogg：分析+编排+导出约 2.5 s，89.8 BPM → 135 BPM，80 小节，C minor，主题 shimokawa-island，HTML 8.7 MB / ZIP 5.2 MB。

后续阶段：P2 LLM（hy4.1-flash）编排 Agent；P3 主题工坊（hunyuan-image-3.5）；P4 现场包 OSC/DMX/WebSocket cue 接口。
