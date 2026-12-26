import numpy as np, soundfile as sf, base64, io

SRC = r"C:\Users\Administrator\Music\★﹌BENJAMIN - Shimokawa island_L.ogg"
TPL = r"C:\Users\Administrator\WorkBuddy\2026-12-07-02-55-31\live_stage_template.html"
OUT = r"C:\Users\Administrator\WorkBuddy\2026-12-07-02-55-31\shimokawa-live-stage.html"

SR = 44100
BPM0, BPM1 = 90.0, 135.0
FACTOR = BPM1 / BPM0
BAR0 = 4 * 60 / BPM0

def wsola(x, factor, L=2048, Hs=512):
    Ha = int(round(Hs * factor))
    ov = L - Hs
    out_len = int(len(x) / factor) + L
    y = np.zeros(out_len); wsum = np.zeros(out_len)
    win = np.hanning(L)
    n_out = max(1, (out_len - L) // Hs)
    for i in range(n_out):
        ideal = int(i * Ha)
        o = i * Hs
        if i == 0:
            pos = 0
        else:
            ref = y[o:o + ov]
            best, pos = -1e18, ideal
            lo = max(0, ideal - 128)
            hi = min(len(x) - L, ideal + 128)
            for cand in range(lo, hi + 1, 4):
                c = np.dot(ref, x[cand:cand + ov])
                if c > best: best, pos = c, cand
        pos = min(pos, len(x) - L)
        y[o:o + L] += x[pos:pos + L] * win
        wsum[o:o + L] += win
    y /= np.maximum(wsum, 1e-6)
    return y

def fft_filter(x, lo=None, hi=None):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    m = np.ones_like(f)
    if hi: m *= 1.0 / (1.0 + (f / hi) ** 2)
    if lo: m *= 1.0 - 1.0 / (1.0 + (f / lo) ** 2)
    return np.fft.irfft(X * m, n=len(x))

x, sr = sf.read(SRC, always_2d=True)
mono = x.mean(axis=1).astype(np.float64)

# 原曲第 9-16 小节（bars 8..16，Ab-Cm7-Fm7-Cm7 段，-13dB 最稳的主段）
i0, i1 = int(8 * BAR0 * sr), int(16 * BAR0 * sr)
seg = mono[i0:i1]
print(f"slice bars 8..16: {len(seg)/sr:.3f}s")

st = wsola(seg, FACTOR)
# 裁到恰好 8 小节 @135 BPM，保证与走带网格零漂移
target = int(8 * 4 * 60 / BPM1 * SR)
st = st[:target]
print(f"trimmed to {target/SR:.6f}s (= 8 bars @135)")
st = fft_filter(st, lo=110, hi=2600)
st /= (np.max(np.abs(st)) + 1e-9) / 0.7

# 首尾 8ms 淡入淡出，消除循环接缝爆点
ne = int(0.008 * SR)
st[:ne] *= np.linspace(0, 1, ne)
st[-ne:] *= np.linspace(1, 0, ne)

# 44100 -> 22050（内容已限 2.6kHz，直接二抽）
bed = st[::2].astype(np.float32)
print(f"bed: {len(bed)/22050:.3f}s, target 8 bars @135 = {8*4*60/BPM1:.3f}s")

buf = io.BytesIO()
sf.write(buf, bed, 22050, subtype="PCM_16", format="WAV")
wav = buf.getvalue()
b64 = base64.b64encode(wav).decode()
print(f"wav {len(wav)/1024:.0f} KB -> b64 {len(b64)/1024:.0f} KB")

html = open(TPL, encoding="utf-8").read()
assert '__BED_B64__' in html
html = html.replace('__BED_B64__', b64, 1)
open(OUT, "w", encoding="utf-8").write(html)
print(f"written {OUT}  ({len(html)/1024/1024:.2f} MB)")
