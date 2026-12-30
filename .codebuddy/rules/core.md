---
description: Virtual Launchpad 核心约束：单文件离线交付、8×8 量化与 135 BPM 网格、文件职责边界
alwaysApply: true
enabled: true
---

# 核心项目约束

- **单文件交付**：面向用户的成品是单个自包含 HTML（音频床、字体、纹理均 base64 内嵌，离线可双击打开）。不要引入 CDN、外部字体、构建工具或运行时网络依赖。
- **源码与产物分离**：修改样式/交互改 `*_template.html` 的 `__BED_B64__` 以外内容，再注入已有 `BED_B64` 重建成品；不要直接手改 900KB 的成品 HTML，除非只是同步已确定的注入结果。
- **时间不变量**：BPM 135，1 小节 = 16 分 × 16 步 = 1.7778 s，8 小节 = 14.2222 s。循环床长度必须精确等于 8 小节；`CHORDS` 固定 8 列、`ROWS` 固定 8 行。
- **量化手感**：播放中点格子只写 `pending`，在下一小节/列边界提交到 `state`；禁止立即修改当前正在发声的小节。
- **音频安全**：合成输出峰值 ≤ -1.00 dBFS、无削波；随机噪声使用固定种子保证确定性可复现。
- **仓库卫生**：`.gitignore` 已排除 `*.wav`、`*.bak-*`、`publish-*/`、`deploy-music/`、`share/edge-profile/`、`.workbuddy/`、`*.genie`、`*.miora`；不要提交生成的大音频或发布快照。

正例：改圣诞版页首题字 → 改 `christmas_live_template.html` → 用 `patch_theme.py` 复用成品 `BED_B64` 重建。
反例：直接编辑 `christmas-live-virtual-launchpad.html` 里的 CSS，或把修改过的模板留着不重建成品。
