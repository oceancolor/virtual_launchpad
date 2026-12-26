# 把圣诞主题（配色 + 毛呢格纹 + 播放辉光 + 银闪）打进模板，再重建最终 HTML（保留已内嵌的音频）。
import re, os

HERE = os.path.dirname(os.path.abspath(__file__))
TPL = os.path.join(HERE, "christmas_live_template.html")
OUT = os.path.join(HERE, "christmas-live-virtual-launchpad.html")

tartan = open(os.path.join(HERE, "tartan_tile.b64")).read().strip()

NEW_CSS = r"""
  :root {
    --ink: #f3e7d2;
    --mute: #a6947c;
    --crimson: #8f2234;
    --crimson-hi: #d85560;
    --pine: #123a2c;
    --pine-hi: #2f8f6b;
    --brown: #2b1a11;
    --ginger: #d39a33;
    --gold: #e6c27c;
    --silver: #dbe3e8;
    --line: rgba(230, 194, 124, 0.16);
  }
  * { box-sizing: border-box; }
  html { background: #0c0705; }
  body {
    margin: 0; min-height: 100vh; background: transparent; color: var(--ink);
    font-family: ui-sans-serif, system-ui, "Segoe UI", "Microsoft YaHei", sans-serif;
    display: flex; flex-direction: column; position: relative; overflow-x: hidden;
  }
  /* 苏格兰毛呢格纹底（可平铺，2/2 斜纹） */
  body::before {
    content: ""; position: fixed; inset: 0; z-index: -2; pointer-events: none;
    background: url("data:image/png;base64,__TARTAN__") center / 384px 384px repeat;
    opacity: .40; filter: saturate(.9) brightness(.84);
  }
  /* 暗角：播放时四周收得更沉（gloom） */
  body::after {
    content: ""; position: fixed; inset: 0; z-index: -1; pointer-events: none;
    background: radial-gradient(135% 100% at 50% 44%, rgba(12,7,5,.26) 0%, rgba(10,6,4,.62) 54%, rgba(7,4,3,.93) 100%);
  }
  body.playing::after {
    background: radial-gradient(135% 100% at 50% 44%, rgba(12,7,5,.42) 0%, rgba(9,6,4,.76) 50%, rgba(5,3,2,.96) 100%);
  }
  /* 播放时的辉光（bloom / glow）：绛红主导 + 姜黄 + 墨绿，屏幕混合 */
  .bloom {
    position: fixed; inset: 0; z-index: 0; pointer-events: none;
    mix-blend-mode: screen; opacity: 0; transition: opacity 1.1s ease;
    background:
      radial-gradient(56% 46% at 50% 52%, rgba(198, 56, 68, .30), rgba(198, 56, 68, 0) 70%),
      radial-gradient(40% 36% at 16% 78%, rgba(211, 154, 51, .15), rgba(211, 154, 51, 0) 72%),
      radial-gradient(40% 36% at 84% 20%, rgba(47, 143, 107, .16), rgba(47, 143, 107, 0) 72%);
    animation: bloomBreathe 4.2s ease-in-out infinite alternate;
  }
  body.playing .bloom { opacity: 1; }
  @keyframes bloomBreathe {
    from { filter: brightness(.82) saturate(.95); }
    to   { filter: brightness(1.16) saturate(1.05); }
  }
  /* 银/金闪粉 */
  .sparkles { position: fixed; inset: 0; z-index: 0; pointer-events: none; overflow: hidden; opacity: .45; transition: opacity 1.2s ease; }
  body.playing .sparkles { opacity: 1; }
  .sparkles i {
    position: absolute; display: block; width: var(--s, 3px); height: var(--s, 3px); border-radius: 50%;
    background: radial-gradient(circle, #ffffff 0%, rgba(219,227,232,.85) 42%, rgba(219,227,232,0) 72%);
    opacity: 0; animation: twinkle var(--t, 3.4s) ease-in-out var(--dl, 0s) infinite;
  }
  .sparkles i.g { background: radial-gradient(circle, #fff6dd 0%, rgba(230,194,124,.9) 45%, rgba(230,194,124,0) 74%); }
  .sparkles i.big::before, .sparkles i.big::after {
    content: ""; position: absolute; left: 50%; top: 50%; transform: translate(-50%, -50%);
  }
  .sparkles i.big::before { width: calc(var(--s, 6px) * 2.8); height: 1px; background: linear-gradient(90deg, transparent, rgba(244,249,252,.95), transparent); }
  .sparkles i.big::after { width: 1px; height: calc(var(--s, 6px) * 2.8); background: linear-gradient(180deg, transparent, rgba(244,249,252,.95), transparent); }
  @keyframes twinkle {
    0%, 100% { opacity: 0; transform: scale(.35); }
    50%      { opacity: var(--o, .8); transform: scale(1); }
  }
  header { padding: 22px 28px 6px; position: relative; z-index: 1; }
  h1 { font-size: 15px; font-weight: 500; margin: 0; letter-spacing: .05em; color: var(--ink); text-shadow: 0 1px 12px rgba(0,0,0,.6); }
  .sub { font-size: 12px; color: var(--mute); margin-top: 7px; line-height: 1.7; max-width: 760px; }
  .sub b { color: var(--gold); font-weight: 500; }
  main { flex: 1; display: flex; align-items: center; justify-content: center; padding: 8px 28px 16px; position: relative; z-index: 1; }
  .wrap {
    width: 100%; max-width: 840px; padding: 16px 18px 18px; border-radius: 16px;
    background: linear-gradient(160deg, rgba(44, 27, 18, .72), rgba(16, 34, 26, .70) 56%, rgba(40, 20, 17, .76));
    border: 1px solid rgba(230, 194, 124, .22);
    box-shadow: 0 26px 64px rgba(0, 0, 0, .55), inset 0 1px 0 rgba(255, 238, 205, .06);
    backdrop-filter: blur(7px) saturate(1.05);
    -webkit-backdrop-filter: blur(7px) saturate(1.05);
  }
  .transport { display: flex; align-items: center; gap: 12px; margin-bottom: 14px; flex-wrap: wrap; }
  button {
    font: inherit; font-size: 12px; color: var(--ink); cursor: pointer;
    background: rgba(43, 26, 17, .62); border: 1px solid rgba(230, 194, 124, .24);
    padding: 7px 14px; border-radius: 999px; transition: background .15s, border-color .15s, box-shadow .15s;
  }
  button:hover { background: rgba(143, 34, 52, .42); border-color: rgba(230, 194, 124, .6); }
  button.primary {
    border-color: rgba(230, 194, 124, .62); color: #fbe9c2;
    background: linear-gradient(180deg, rgba(156, 38, 56, .62), rgba(92, 20, 33, .66));
    box-shadow: 0 0 18px rgba(198, 56, 68, .28), inset 0 1px 0 rgba(255, 220, 190, .18);
  }
  .meta { font-size: 11px; color: var(--mute); letter-spacing: .06em; font-variant-numeric: tabular-nums; }
  .meta b { color: var(--gold); font-weight: 500; }
  .grid { display: grid; grid-template-columns: 92px repeat(8, 1fr); gap: 6px; }
  .lbl { font-size: 10.5px; color: var(--mute); display: flex; align-items: center; padding-right: 8px; aspect-ratio: 1 / 1; }
  .colhd {
    font-size: 10px; color: rgba(230, 194, 124, .85); text-align: center; padding-bottom: 3px;
    font-variant-numeric: tabular-nums; letter-spacing: .04em; text-shadow: 0 1px 8px rgba(0,0,0,.5);
  }
  .colhd span { color: var(--ginger); margin-left: 2px; }
  .cell {
    position: relative; aspect-ratio: 1 / 1; border-radius: 7px; cursor: pointer;
    border: 1px solid rgba(230, 194, 124, .14);
    background: linear-gradient(180deg, rgba(255, 240, 215, .035), rgba(255, 240, 215, .015));
    transition: background .14s, border-color .14s, box-shadow .18s, filter .18s;
  }
  .cell:hover { border-color: rgba(230, 194, 124, .48); }
  .cell.armed {
    background: rgba(var(--rgb, 214, 176, 92), .46);
    border-color: rgba(var(--rgb, 214, 176, 92), .94);
    box-shadow: 0 0 12px rgba(var(--rgb, 214, 176, 92), .42), inset 0 0 10px rgba(255, 245, 225, .24);
  }
  /* 已点亮的格子边角闪一点银光 */
  .cell.armed::after {
    content: ""; position: absolute; top: 12%; right: 12%; width: 5px; height: 5px; border-radius: 50%;
    background: radial-gradient(circle, #ffffff 0%, rgba(219, 227, 232, .9) 38%, rgba(219, 227, 232, 0) 72%);
    opacity: .45; animation: glint 3.6s ease-in-out var(--d, 0s) infinite;
  }
  body.playing .cell.armed { animation: cellGlow 1.778s ease-in-out var(--d, 0s) infinite; }
  @keyframes cellGlow {
    0%, 100% { filter: brightness(1); }
    10%      { filter: brightness(1.38) saturate(1.08); }
    34%      { filter: brightness(1); }
  }
  @keyframes glint {
    0%, 100% { opacity: .2; transform: scale(.7); filter: blur(0); }
    50%      { opacity: 1; transform: scale(1.3); filter: blur(.3px); }
  }
  .cell.arming {
    border-style: dashed; border-color: rgba(var(--rgb, 230, 194, 124), .88);
    background: rgba(var(--rgb, 230, 194, 124), .14);
    animation: armPulse .9s ease-in-out infinite alternate;
  }
  @keyframes armPulse { from { box-shadow: 0 0 0 rgba(var(--rgb, 230, 194, 124), 0); } to { box-shadow: 0 0 14px rgba(var(--rgb, 230, 194, 124), .34); } }
  .cell.disarming { border-style: dashed; border-color: rgba(219, 227, 232, .62); background: rgba(219, 227, 232, .06); }
  .cell.col { background: rgba(230, 194, 124, .08); border-color: rgba(230, 194, 124, .36); box-shadow: inset 0 0 0 1px rgba(230, 194, 124, .10); }
  .cell.col.armed { background: rgba(var(--rgb, 214, 176, 92), .62); border-color: rgba(255, 240, 210, .95); }
  body.playing .cell.col { animation: colScan 1.778s ease-out var(--cd, 0s) both; }
  @keyframes colScan {
    0%   { box-shadow: inset 0 0 0 1px rgba(255, 228, 176, .65), 0 0 24px rgba(230, 194, 124, .24); }
    100% { box-shadow: inset 0 0 0 1px rgba(230, 194, 124, .16), 0 0 0 rgba(230, 194, 124, 0); }
  }
  footer { padding: 0 28px 24px; font-size: 11px; color: var(--mute); line-height: 1.8; position: relative; z-index: 1; }
""".replace("__TARTAN__", tartan)

tpl = open(TPL, encoding="utf-8").read()

# 1) 替换整段样式
a = tpl.index("<style>") + len("<style>")
b = tpl.index("</style>")
tpl = tpl[:a] + NEW_CSS + tpl[b:]

# 2) 插入辉光层与闪粉层
old = "<body>\n"
assert tpl.count(old) == 1
tpl = tpl.replace(old, "<body>\n<div class=\"bloom\" aria-hidden=\"true\"></div>\n<div class=\"sparkles\" id=\"sparkles\" aria-hidden=\"true\"></div>\n", 1)

# 3) 页脚补一句配色说明
old = "  低音与 Pad 挂在同一张 sidechain 曲线上，随每个底鼓呼吸。页面自包含离线素材，约 1 MB。\n"
assert old in tpl
tpl = tpl.replace(old, old.rstrip("\n") + "\n  配色：绛红 / 墨绿 / 深棕为底，姜黄与金收边，银闪点缀；背景为苏格兰毛呢格纹。播放时整页进入辉光（glow）状态。\n", 1)

# 4) 行配色表
old = "  const ROWS = ['底鼓', '滚动低音', '超锯 Pad', '琶音', '镲组', '拍手', '铃铛旋律', 'FX 打击点'];\n"
assert old in tpl
tpl = tpl.replace(old, old + "  // 每行一个强调色（RGB），来自圣诞色板\n  const ROW_RGB = ['200,52,64', '196,138,66', '47,143,107', '224,185,85', '207,216,222', '208,78,72', '242,193,78', '170,88,52'];\n", 1)

# 5) 格子创建时写入行色与动画相位
old = """        el.className = 'cell';
        el.addEventListener('click', () => onCell(c, r));"""
assert old in tpl
tpl = tpl.replace(old, """        el.className = 'cell';
        el.style.setProperty('--rgb', ROW_RGB[r]);
        el.style.setProperty('--d', ((c * 0.11 + r * 0.19) % 1.7).toFixed(2) + 's');
        el.addEventListener('click', () => onCell(c, r));""", 1)

# 6) paint 改为逐类切换（不重置 className，避免动画被反复打断）
old_paint = """  function paint() {
    for (let r = 0; r < ROWS.length; r++) {
      for (let c = 0; c < COLS; c++) {
        const el = cells[r][c];
        el.className = 'cell';
        if (state[c][r]) el.classList.add('armed');
        if (pending[c][r] === true) el.classList.add('arming');
        if (pending[c][r] === false) el.classList.add('disarming');
        if (c === curCol) el.classList.add('col');
      }
    }
  }"""
assert old_paint in tpl
tpl = tpl.replace(old_paint, """  function paint() {
    for (let r = 0; r < ROWS.length; r++) {
      for (let c = 0; c < COLS; c++) {
        const el = cells[r][c];
        el.classList.toggle('armed', !!state[c][r]);
        el.classList.toggle('arming', pending[c][r] === true);
        el.classList.toggle('disarming', pending[c][r] === false);
        el.classList.toggle('col', c === curCol);
      }
    }
  }""", 1)

# 7) 起停时切换 body.playing（驱动辉光 / 扫列 / 闪粉）
old = "    playing = true;\n"
assert tpl.count(old) == 1
tpl = tpl.replace(old, "    playing = true;\n    document.body.classList.add('playing');\n", 1)
old = "    playing = false;\n"
assert tpl.count(old) == 1
tpl = tpl.replace(old, "    playing = false;\n    document.body.classList.remove('playing');\n", 1)

# 8) 生成闪粉
old = "  buildGrid();\n  setPattern(PRESETS.build);"
assert old in tpl
tpl = tpl.replace(old, """  function buildSparkles() {
    const box = document.getElementById('sparkles');
    for (let i = 0; i < 36; i++) {
      const s = document.createElement('i');
      const big = i % 7 === 0;
      if (i % 3 === 0) s.className = 'g';
      if (big) s.classList.add('big');
      s.style.left = (2 + Math.random() * 96).toFixed(2) + '%';
      s.style.top = (2 + Math.random() * 96).toFixed(2) + '%';
      s.style.setProperty('--s', (big ? 6 + Math.random() * 5 : 2 + Math.random() * 3).toFixed(1) + 'px');
      s.style.setProperty('--t', (2.6 + Math.random() * 3.6).toFixed(2) + 's');
      s.style.setProperty('--dl', (-(Math.random() * 6)).toFixed(2) + 's');
      s.style.setProperty('--o', (big ? 0.55 + Math.random() * 0.35 : 0.35 + Math.random() * 0.5).toFixed(2));
      box.appendChild(s);
    }
  }

  buildSparkles();
  buildGrid();
  setPattern(PRESETS.build);""", 1)

open(TPL, "w", encoding="utf-8").write(tpl)

# 9) 用模板 + 现有成品里的音频重建最终 HTML
built = open(OUT, encoding="utf-8").read()
m = re.search(r'const BED_B64 = "([A-Za-z0-9+/=]+)";', built)
assert m, "BED_B64 not found in built html"
assert "__BED_B64__" in tpl
out_html = tpl.replace("__BED_B64__", m.group(1), 1)
open(OUT, "w", encoding="utf-8").write(out_html)
print("template", len(tpl) // 1024, "KB -> built", len(out_html) // 1024, "KB; bed b64 kept", len(m.group(1)) // 1024, "KB")
