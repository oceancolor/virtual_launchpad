# Virtual Launchpad

浏览器里的 **虚拟 Launchpad 现场演奏台**，也是「激光投影栅格音序器」概念的软件原型：用一片会发光的格子做界面，点亮格子就是写入音符，播放时整页随节拍进入辉光状态。单文件 HTML，内嵌音频、字体与背景图，离线也能跑。

> Live demo: https://christmas-live-grid.app.workbuddy.host/?sharecode=GSHWFH64MC

![分享海报](share/share-poster.png)

## 在线演示

| 曲目 | 版本说明 | 在线地址 |
| --- | --- | --- |
| **We Wish You a Merry Christmas** | G 大调，135 BPM，8 小节循环。圣诞配色（绛红 / 墨绿 / 深棕 / 姜黄 / 金 / 银闪）+ 苏格兰毛呢格纹底 + 烫金花体题字 + 手机端适配 | https://christmas-live-grid.app.workbuddy.host/?sharecode=GSHWFH64MC |
| **Shimokawa island**（★﹌BENJAMIN） | 原曲 90 BPM / F 大调 → 135 BPM trance 改编，最早的 8×8 栅格演奏台版本 | https://shimokawa-live-grid.app.workbuddy.host/?sharecode=UR7PQL67WO |

桌面端播放态：

![desktop playing](share/live-desktop-playing.png)

手机端（微信内置浏览器）播放态：

<img src="share/live-mobile-playing.png" width="360" alt="mobile playing">

## 怎么玩

- **8 列 = 8 小节**：列头是这一小节的和弦，例如圣诞版为 `1 G · 2 C · 3 A7 · 4 D7 · 5 B7 · 6 Em · 7 D7 · 8 G`。
- **8 行 = 8 个声部**：底鼓、滚动低音、晶莹贝斯、琶音、镲组、拍手、铃铛旋律、FX 打击点。
- 播放中点任意格子会先显示 **虚线待命（armed）**，到**下一小节边界**才真正生效——这样现场即兴不会打乱正在响的小节。
- 预设按钮：`前奏 / 铺底 / 全开`，`清空` 清空全部格子；`▶ 播放` 开始，再点停止。
- 背景音乐循环与 8 小节零漂移对齐（内嵌 WAV 长 14.2222 s = 8 bars @ 135 BPM）。

## 声音与实现

- **纯 Web Audio API 合成**：FM 玻璃贝斯（正弦载波 + ×3.5 调制、指数衰减调制指数 + 低八度 sub）、16 分滚动低音与琶音、底鼓 / 拍手 / 镲 / 铃铛 / FX 均实时合成；低音与玻璃贝斯挂在同一条 sidechain 曲线上随底鼓呼吸。
- **内嵌素材**：循环氛围床（WAV → base64）、`Great Vibes` 花体（woff2 → base64）、可平铺毛呢格纹（PNG → base64），所以最终产物只有一个 HTML 文件。
- **视觉**：`background-clip: text` + 金属拉丝斜纹 + 流光动画做烫金题字；播放态 `body.playing` 触发 `.bloom` 辉光、暗角、36 颗金/银闪粉和逐列扫描。
- **响应式**：窄屏（≤640px）重新排布行标签列与字号，390px 宽度下 8 列仍可点按，适合在微信里直接打开。

## 目录

| 文件 | 作用 |
| --- | --- |
| `christmas-live-virtual-launchpad.html` | **成品**：圣诞版单文件演奏台（可直接双击打开） |
| `christmas_live_template.html` | 圣诞版模板（含 `__BED_B64__` 占位符，样式与逻辑源码） |
| `make_christmas.py` | 从零合成《We Wish You a Merry Christmas》trance 版：输出 `christmas_trance135.wav`，并把循环床注入模板生成成品 HTML |
| `gen_tartan.py` | 生成可平铺的苏格兰毛呢格纹 `tartan_tile.png` / `.b64` |
| `patch_theme.py` | 早期配色主题补丁脚本（保留作改动记录） |
| `shimokawa-live-stage.html` / `live_stage_template.html` / `make_live_assets.py` | Shimokawa island 版演奏台、模板与素材脚本 |
| `shimokawa-grid-demo.html` | 最早的 P0 屏幕原型 |
| `analyze_shimokawa.py` / `analyze_sections.py` / `analyze_key.py` | 原曲分析：BPM（90.06）、小节数（81）、调性（F 大调）与分段结构 |
| `remix_trance.py` / `verify_mix.py` | WSOLA 变速 90→135 BPM 的 trance 改编脚本与混音校验（节拍网格 / 响度 / 削波） |
| `share/` | 分享物料：朋友圈海报 `share-poster.png`（1080×1360，含二维码）、播放态截图、二维码与 CDP 截图脚本 `shoot.mjs` |

## 重新生成

```bash
pip install numpy soundfile
python gen_tartan.py        # 只需重新生成格纹时
python make_christmas.py    # 重新合成音频并注入模板 → christmas-live-virtual-launchpad.html
```

- 脚本里的路径按本机目录写成相对当前目录，若移动目录请先改 `HERE` / `TPL` 等常量。
- `make_christmas.py` 是确定性合成（固定随机种子可复现），需要几分钟。
- 只改页面样式/排版时：改 `christmas_live_template.html`，再把现有成品里的 `const BED_B64 = "..."` 填回 `__BED_B64__` 重新写出即可，无需重算音频。

## 硬件路线（激光投影虚拟 Launchpad）

软件层已经把「格子坐标 ↔ 小节 / 声部」的映射与时间量化做完了，替换显示与输入层即可落到实体场地：

- 适合**固定场地、观众不参与、预算 ¥500 以内**的投影方案：激光/普通投影仪把栅格投到墙面或幕布，主机用便宜板卡（ESP32 / Arduino / 树莓派）跑输入检测，浏览器页面作为音源与状态机。
- 现场命中检测常见路线是红外光幕 + 摄像头（或投影 + 摄像头视觉定位），再把命中的格坐标换算成 8×8 矩阵坐标发给页面；格子的待命 / 下一小节生效逻辑可直接复用。

## 许可

个人创作与学习用途，代码与曲目改编请署名 **Benjamin**。原曲《Shimokawa island》为 ★﹌BENJAMIN 作品；《We Wish You a Merry Christmas》为传统民谣。
