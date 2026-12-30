---
description: 交付前验证 HTML/JS 语法、播放态烟测、响应式溢出与音频指标时参考
alwaysApply: false
enabled: true
---

# 验证流程

## 静态与语法
- 从成品或模板提取 `<script>...</script>` 内容后用 `node --check` 检查；改 Python 脚本后先 `python -m py_compile <file>`。
- 检查模板中仅剩 `__BED_B64__` 一个占位符，成品中 `const BED_B64 = "..."` 非空。

## 浏览器烟测（无头 Edge + CDP）
- 启动 `msedge.exe --headless=new --remote-debugging-port=9333`，使用 Node 内建 WebSocket（Node 22+）通过 CDP 连接 `http://127.0.0.1:9333/json/list`；`share/shoot.mjs` 是可复用范例。
- 必测项：console/pageerror 为空；点击 `#play` 后 `body.playing === true`；1→2 小节推进与和弦显示正确；视口 1280 / 936 / 800 / 640 / 420 / 390 下 `documentElement.scrollWidth <= clientWidth` 且最右格 `right < panelRight`。

## 音频指标（改合成时）
- `verify_mix.py` 检查：峰值与削波样本数、DC 偏移、低频 onset 自相关周期 ≈ 444 ms（135 BPM）、各段落 RMS。
- 没有本机试听条件时，以频谱/响度/节拍网格校验为准，并在结论中说明局限。
