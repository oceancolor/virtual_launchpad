---
description: 修改 HTML 模板、CSS 播放态动画与 Web Audio 合成链路时参考
alwaysApply: false
enabled: true
---

# HTML / CSS / Web Audio 实现约定

## 布局与动画
- `.grid` 必须保留 `grid-template-columns: 88px repeat(8, minmax(0, 1fr))` 与 `.cell{min-width:0;width:100%}`；不要改回 `repeat(8, 1fr)`，否则在部分内核下最右列溢出面板。
- 播放态由 `body.playing` 统一控制（`.bloom` 辉光、`body::after` 暗角、`.sparkles` 闪粉、`.cell.armed` 脉动）；`paint()` 只用 `classList.toggle`，不要重置 `className`。
- 窄屏（≤640px）需重排行标签列与字号，390px 下 8 列保持正方形且可点按；花体题字使用 `width:max-content` 防止 `background-clip:text` 裁切。

## Web Audio
- 路由：`master → compressor → destination`；`duck` 由底鼓驱动 sidechain，滚动低音与晶莹贝斯共用 `duck`。
- 晶莹贝斯 `glassBass(t, midi, vel)`：正弦载波 + ×3.5 非谐波 FM 调制（调制指数由 2.8 指数衰减至 0.1），低八度正弦 sub 保底，走 `glassBus → duck`，按 `GLASS_PAT` 16 分触发。
- 16 分 lookahead 调度（40ms 间隔、0.3s lookahead）；`bedSrc` 循环播放与 `ctx.currentTime - startT` 的小节计数对齐。
- 预设 `PRESETS`（intro / build / drop）通过 `setPattern()` 写入 `state` 并清空 `pending`。

## 音频合成脚本
- `make_christmas.py` 用 numpy + stdlib `wave`（不依赖 soundfile），`wav_bytes()` 写 PCM16；改旋律表 `MEL` 或和弦 `CHORDS` 时须同步模板中的 `CHORDS` 与文案。
- Shimokawa 线（`remix_trance.py` / `make_live_assets.py` / `verify_mix.py`）依赖 soundfile 和本机原曲绝对路径，跨平台运行前先改路径常量。
