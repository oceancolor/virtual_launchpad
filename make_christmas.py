# -*- coding: utf-8 -*-
"""We Wish You a Merry Christmas (G 大调, 原曲 3/4) -> 135 BPM trance/techno
输出:
  1) christmas_trance135.wav            81 小节 / 144 s / 44.1k 立体声完整改编
  2) christmas-live-virtual-launchpad.html   8x8 现场栅格演奏台（内嵌 8 小节铃铛循环）
"""
import numpy as np, base64, io, os, time, wave

def wav_bytes(x, sr):
    y = np.clip(x, -1.0, 1.0)
    pcm = (y * 32767.0).astype('<i2')
    bio = io.BytesIO()
    with wave.open(bio, 'wb') as w:
        w.setnchannels(1 if pcm.ndim == 1 else pcm.shape[1])
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())
    return bio.getvalue()

t_start = time.time()
SR = 44100
BPM = 135.0
BEAT = 60.0 / BPM
BAR = 4 * BEAT
STEP = BAR / 16.0
LOOP_BARS = 8

HERE = os.path.dirname(os.path.abspath(__file__))
TPL = os.path.join(HERE, "christmas_live_template.html")
OUT_HTML = os.path.join(HERE, "christmas-live-virtual-launchpad.html")
OUT_WAV = os.path.join(HERE, "christmas_trance135.wav")

mtof = lambda m: 440.0 * 2 ** ((m - 69) / 12.0)

# 8 小节循环: G | C | A7 | D7 | B7 | Em | D7 | G   (原曲下行五度卡农, G 大调)
CHORDS = [
    ("G",  [55, 59, 62, 67], 43),
    ("C",  [48, 52, 55, 60], 48),
    ("A7", [57, 61, 64, 67], 45),
    ("D7", [50, 54, 57, 60], 50),
    ("B7", [47, 51, 54, 57], 47),
    ("Em", [52, 55, 59, 64], 52),
    ("D7", [50, 54, 57, 60], 50),
    ("G",  [55, 59, 62, 67], 43),
]

# 旋律（原曲 3/4 改写为 4/4，每句 2 小节）: (bar, step16, midi, dur_steps)
MEL = [
    (0, 0, 62, 4), (0, 4, 67, 4), (0, 8, 67, 2), (0, 10, 69, 2), (0, 12, 67, 2), (0, 14, 66, 2),  # We wish you a mer-ry
    (1, 0, 64, 4), (1, 4, 64, 4),                                                                    # Christ-mas
    (2, 0, 62, 4), (2, 4, 69, 4), (2, 8, 69, 2), (2, 10, 71, 2), (2, 12, 69, 2), (2, 14, 67, 2),  # we wish you a mer-ry
    (3, 0, 66, 4), (3, 4, 62, 4),                                                                    # Christ-mas
    (4, 0, 62, 4), (4, 4, 71, 4), (4, 8, 71, 2), (4, 10, 72, 2), (4, 12, 71, 2), (4, 14, 69, 2),  # we wish you a mer-ry
    (5, 0, 67, 4), (5, 4, 64, 4),                                                                    # Christ-mas
    (6, 0, 62, 2), (6, 2, 62, 2), (6, 4, 64, 2), (6, 6, 69, 2), (6, 8, 66, 2),                       # and a hap-py new
    (7, 0, 67, 10),                                                                                  # year
]

SLEIGH_PATTERN = [0.55, 0.18, 0.32, 0.18, 0.50, 0.18, 0.32, 0.18,
                  0.55, 0.18, 0.32, 0.18, 0.50, 0.18, 0.36, 0.24]

# ---------------------------------------------------------------- primitives
def fft_filter(x, lo=None, hi=None):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    m = np.ones_like(f)
    if hi:
        m *= 1.0 / (1.0 + (f / hi) ** 2)
    if lo:
        m *= 1.0 - 1.0 / (1.0 + (f / lo) ** 2)
    return np.fft.irfft(X * m, n=len(x))

def env_exp(n, tau, attack=0.002):
    t = np.arange(n) / SR
    a = np.exp(-t / tau)
    na = max(1, int(attack * SR))
    a[:na] *= np.linspace(0, 1, na)
    return a

def saw(freq, n, phase0=0.0):
    return 2.0 * ((np.arange(n) * freq / SR + phase0) % 1.0) - 1.0

BELL_PARTS = [(1.00, 1.00, 0.55), (2.00, 0.38, 0.36), (2.76, 0.24, 0.24),
              (4.00, 0.13, 0.18), (5.40, 0.08, 0.12), (8.90, 0.035, 0.07)]

def bell(midi, dur=1.30, bright=1.0, seed=0):
    f = mtof(midi)
    n = int(dur * SR)
    t = np.arange(n) / SR
    s = np.zeros(n)
    for ratio, amp, tau in BELL_PARTS:
        fr = f * ratio
        if fr > 15000:
            continue
        a = amp * (bright if ratio > 1 else 1.0)
        s += a * np.sin(2 * np.pi * fr * t) * np.exp(-t / tau)
    na = max(1, int(0.0018 * SR))
    s[:na] *= np.linspace(0, 1, na)
    s += np.random.default_rng(seed * 31 + int(midi) % 97).standard_normal(n) * np.exp(-t / 0.0035) * 0.035
    nf = int(0.03 * SR)
    s[-nf:] *= np.linspace(1, 0, nf)
    return s / 2.1

def make_sleigh(seed):
    rng = np.random.default_rng(seed)
    n = int(0.30 * SR)
    out = np.zeros(n)
    for k in range(6):
        off = rng.uniform(0.0, 0.026)
        fc = rng.uniform(4200, 10000)
        tau = rng.uniform(0.010, 0.028)
        amp = rng.uniform(0.45, 1.0)
        i0 = int(off * SR)
        m = n - i0
        tt = np.arange(m) / SR
        out[i0:] += amp * (np.sin(2 * np.pi * fc * tt) * np.exp(-tt / tau)
                           + 0.5 * rng.standard_normal(m) * np.exp(-tt / (tau * 0.5)))
    out = fft_filter(out, lo=3200, hi=14000)
    nf = int(0.01 * SR)
    out[-nf:] *= np.linspace(1, 0, nf)
    return out / (np.max(np.abs(out)) + 1e-9)

def make_kick():
    n = int(0.42 * SR)
    t = np.arange(n) / SR
    f = 46 + 120 * np.exp(-t / 0.028)
    ph = np.cumsum(2 * np.pi * f / SR)
    a = np.exp(-t / 0.15)
    na = int(0.0015 * SR)
    a[:na] *= np.linspace(0, 1, na)
    s = np.sin(ph) * a
    click = np.random.randn(n) * np.exp(-t / 0.003) * 0.25
    s = s + click
    return s / np.max(np.abs(s))

def make_clap():
    n = int(0.28 * SR)
    t = np.arange(n) / SR
    a = np.zeros(n)
    for off in (0.0, 0.009, 0.019):
        a += np.exp(-np.maximum(t - off, 0) / 0.035) * (t >= off)
    s = np.random.randn(n) * a
    s = fft_filter(s, lo=900, hi=4500)
    return s / (np.max(np.abs(s)) + 1e-9)

def make_hat(decay):
    n = int((decay * 4) * SR)
    t = np.arange(n) / SR
    s = np.random.randn(n) * np.exp(-t / decay)
    s = fft_filter(s, lo=7000, hi=None)
    return s / (np.max(np.abs(s)) + 1e-9)

def noise_riser(n_bars, f_start=400, f_end=8000, gain=0.30):
    n = int(n_bars * BAR * SR)
    t = np.arange(n) / SR
    noise = np.random.randn(n)
    out = np.zeros(n)
    bands = 5
    for k in range(bands):
        fc = f_start * (f_end / f_start) ** (k / (bands - 1))
        b = fft_filter(noise, lo=fc * 0.7, hi=fc * 1.4)
        center = k / bands
        shape = np.exp(-((t / (n / SR) - center) ** 2) / (2 * 0.11 ** 2))
        out += b * shape
    out *= np.linspace(0.05, 1.0, n)
    return out / (np.max(np.abs(out)) + 1e-9) * gain

def sub_drop(f0=55.0, dur=1.6):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = f0 * (0.4 + 0.6 * np.exp(-t / 0.35))
    ph = np.cumsum(2 * np.pi * f / SR)
    a = np.exp(-t / 0.55)
    s = np.sin(ph) * a
    return s / (np.max(np.abs(s)) + 1e-9)

# ---------------------------------------------------------------- 1) 8 小节铃铛循环（内嵌）
print("bed: 8-bar bell loop ...", flush=True)
L = int(round(LOOP_BARS * BAR * SR))       # 627200 = 32 拍 * 19600
assert L == LOOP_BARS * 16 * int(round(STEP * SR)), (L, STEP * SR)
bed = np.zeros(L)

def cadd(start, sig, gain=1.0):
    start = int(round(start)) % L
    n = len(sig)
    if n > L:
        sig = sig[:L]; n = L
    a = min(n, L - start)
    bed[start:start + a] += sig[:a] * gain
    if a < n:
        bed[:n - a] += sig[a:] * gain

SLEIGHS = [make_sleigh(s) for s in range(5)]

for (mb, step, midi, dsteps) in MEL:
    t0 = (mb * 16 + step) * STEP
    cadd(t0 * SR, bell(midi, dur=1.35), 0.52)
    cadd(t0 * SR, bell(midi + 12, dur=0.80, bright=0.75, seed=3), 0.125)

for mb in range(LOOP_BARS):
    for step in range(16):
        g = SLEIGH_PATTERN[step] * 0.20
        cadd((mb * 16 + step) * STEP * SR, SLEIGHS[(mb * 16 + step) % len(SLEIGHS)], g)

def soft_pad(f, dur):
    n = int(dur * SR)
    t = np.arange(n) / SR
    s = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * 2 * f * t) + 0.12 * np.sin(2 * np.pi * 3 * f * t)
    env = np.minimum(t / 0.28, 1.0) * np.minimum((dur - t) / 0.35, 1.0)
    return s * np.clip(env, 0, 1)

for mb in range(LOOP_BARS):
    voic = CHORDS[mb][1]
    for k, m in enumerate(voic):
        sig = soft_pad(mtof(m), BAR * 1.01)
        cadd(mb * BAR * SR, sig, 0.058)

peak = np.max(np.abs(bed))
bed *= 0.86 / peak
print(f"  bed len {L} ({L/SR:.6f}s), seam |x0-xN| {abs(bed[0]-bed[-1]):.5f}")

bed22 = bed[::2].astype(np.float32)        # 313600 samples @ 22050
ne = int(0.006 * 22050)
bed22[:ne] *= np.linspace(0, 1, ne, dtype=np.float32)
bed22[-ne:] *= np.linspace(1, 0, ne, dtype=np.float32)
buf = io.BytesIO()
wavbytes = wav_bytes(bed22, 22050)
b64 = base64.b64encode(wavbytes).decode()
print(f"  bed wav {len(wavbytes)/1024:.0f} KB -> b64 {len(b64)/1024:.0f} KB")

# ---------------------------------------------------------------- 2) 81 小节完整改编
print("remix: 81 bars ...", flush=True)
BARS = 81
N = int(round(BARS * BAR * SR))
master = np.zeros((N, 2))

def add(i, sig, gain=1.0, pan=0.0):
    n = len(sig)
    if i >= N:
        return
    m = min(n, N - i)
    if m <= 0:
        return
    gl = gain * np.sqrt(0.5 * (1 - pan))
    gr = gain * np.sqrt(0.5 * (1 + pan))
    master[i:i + m, 0] += sig[:m] * gl
    master[i:i + m, 1] += sig[:m] * gr

def bar_i(b):
    return int(round(b * BAR * SR))

def gain_env(points):
    xs = np.array([p[0] for p in points], float)
    ys = np.array([p[1] for p in points], float)
    return np.interp(np.arange(N) / SR / BAR, xs, ys)

kick = make_kick()
clap = make_clap()
hat_c, hat_o = make_hat(0.010), make_hat(0.075)
riser4 = noise_riser(4)
riser3 = noise_riser(3)
drop_a, drop_b = sub_drop(), sub_drop(49.0)

bells = {m: bell(m) for m in set([x[2] for x in MEL] + [x[2] + 12 for x in MEL])}

# --- 铃铛主旋律
for b in range(BARS):
    for (mb, step, midi, dsteps) in MEL:
        if mb != (b % 8):
            continue
        i = bar_i(b) + int(round(step * STEP * SR))
        if b < 8:
            g = 0.50
        elif b < 24:
            g = 0.42
        elif b < 48:
            g = 0.42
        elif b < 60:
            g = 0.50
        elif b < 75:
            g = 0.44
        else:
            g = 0.48
        add(i, bells[midi], g, pan=-0.08)
        if 24 <= b < 75:
            add(i, bells[midi + 12], g * 0.20, pan=0.22)

# --- 雪橇铃
for b in range(BARS):
    if b < 4 or 8 <= b < 60 or b >= 75:
        if b < 4 or b >= 75:
            gg = 0.12
        else:
            gg = 0.08
    elif b < 24:
        gg = 0.14
    elif b < 48:
        gg = 0.18
    else:
        gg = 0.20
    for step in range(16):
        i = bar_i(b) + int(round(step * STEP * SR))
        add(i, SLEIGHS[(b * 16 + step) % len(SLEIGHS)], SLEIGH_PATTERN[step] * gg, pan=0.28 if step % 2 else -0.22)

# --- drums
for b in list(range(8, 48)) + list(range(60, 75)):
    base = bar_i(b)
    for beat in range(4):
        add(base + int(round(beat * BEAT * SR)), kick, 0.84)

for b in list(range(16, 48)) + list(range(60, 75)):
    base = bar_i(b)
    for beat in (1, 3):
        add(base + int(round(beat * BEAT * SR)), clap, 0.32, pan=0.08)

for b in list(range(12, 48)) + list(range(52, 60)) + list(range(60, 75)):
    base = bar_i(b)
    for step in range(16):
        i = base + int(round(step * STEP * SR))
        if step % 4 == 2:
            add(i, hat_o, 0.20, pan=-0.25)
        else:
            add(i, hat_c, 0.13 + 0.035 * (step % 2), pan=0.30)

# --- bass (16 分滚动)
bass_tr = np.zeros((N, 2))
for b in list(range(8, 48)) + list(range(60, 75)):
    bass = CHORDS[b % 8][2]
    base = bar_i(b)
    for step in range(16):
        i = base + int(round(step * STEP * SR))
        n = int(0.16 * SR)
        t = np.arange(n) / SR
        f0 = mtof(bass)
        sig = saw(f0, n) * 0.6 + saw(f0, n, 0.33) * 0.4
        sig = fft_filter(sig, lo=None, hi=260 + 900 * np.exp(-t[0] / 0.1))
        sig = sig * env_exp(n, 0.075, attack=0.004)
        accent = 1.0 if step % 4 == 0 else (0.78 if step % 2 == 0 else 0.62)
        n2 = min(n, N - i)
        if n2 > 0:
            g = 0.36 * accent
            bass_tr[i:i + n2, 0] += sig[:n2] * g * 0.7071
            bass_tr[i:i + n2, 1] += sig[:n2] * g * 0.7071

def duck_curve(depth=0.62, tau=0.085):
    d = np.ones(N)
    n = int(0.22 * SR)
    t = np.arange(n) / SR
    shape = 1 - depth * np.exp(-t / tau)
    for k in range(BARS * 4):
        i = int(round(k * BEAT * SR))
        if i >= N:
            break
        m = min(n, N - i)
        d[i:i + m] = np.minimum(d[i:i + m], shape[:m])
    return d

duck = duck_curve()
bass_tr *= duck[:, None]
master += bass_tr
del bass_tr

# --- pad (supersaw)
pad_tr = np.zeros((N, 2))
def pad_gain(b):
    if b < 8: return 0.52
    if b < 24: return 0.74
    if b < 48: return 0.95
    if b < 60: return 0.74
    if b < 75: return 0.85
    return 0.5

for b in range(BARS):
    voic = CHORDS[b % 8][1]
    base = bar_i(b)
    dur = BAR * 1.02
    n = int(dur * SR)
    t = np.arange(n) / SR
    a = np.clip(np.minimum(t / 0.22, 1.0) * np.minimum((dur - t) / 0.35, 1.0), 0, 1)
    gmul = pad_gain(b)
    for vi, m in enumerate(voic):
        f0 = mtof(m)
        sig = np.zeros(n)
        for c in (-14, -7, 0, 7, 14):
            sig += saw(f0 * 2 ** (c / 1200), n, phase0=vi * 0.17 + c * 0.01)
        sig /= 5
        sig = fft_filter(sig, lo=180, hi=3200)
        n2 = min(n, N - base)
        if n2 <= 0:
            continue
        g = 0.052 * gmul
        pan = -0.35 if vi % 2 else 0.35
        pad_tr[base:base + n2, 0] += sig[:n2] * a[:n2] * g * np.sqrt(0.5 * (1 - pan))
        pad_tr[base:base + n2, 1] += sig[:n2] * a[:n2] * g * np.sqrt(0.5 * (1 + pan))

pad_tr *= duck[:, None] * 0.85 + 0.15
master += pad_tr
del pad_tr

# --- arp (乒乓延迟)
arp_tr = np.zeros((N, 2))
for b in list(range(16, 48)) + list(range(48, 60)) + list(range(60, 75)):
    voic = CHORDS[b % 8][1]
    base = bar_i(b)
    notes = [v + 12 for v in voic] + [voic[0] + 24]
    for step in range(16):
        i = base + int(round(step * STEP * SR))
        m = notes[(step * 3 + b) % len(notes)]
        n = int(0.13 * SR)
        sig = saw(mtof(m), n, phase0=0.21) * 0.7 + saw(mtof(m) * 2, n) * 0.3
        sig = fft_filter(sig, lo=None, hi=5200)
        e = env_exp(n, 0.035, attack=0.002)
        acc = 1.0 if step % 4 == 0 else 0.7
        n2 = min(n, N - i)
        if n2 <= 0:
            continue
        g = 0.085 * acc
        pan = 0.2 if step % 2 else -0.2
        arp_tr[i:i + n2, 0] += sig[:n2] * e[:n2] * g * np.sqrt(0.5 * (1 - pan))
        arp_tr[i:i + n2, 1] += sig[:n2] * e[:n2] * g * np.sqrt(0.5 * (1 + pan))

dly = np.zeros_like(arp_tr)
for dly_t, g, pan in ((0.222, 0.34, 0.45), (0.333, 0.22, -0.45), (0.444, 0.13, 0.5)):
    off = int(dly_t * SR)
    for ch, gg in ((0, g if pan > 0 else g * 0.6), (1, g if pan < 0 else g * 0.6)):
        dly[off:, ch] += arp_tr[:-off, ch] * gg
master += arp_tr * 0.9 + dly
del arp_tr, dly

# --- fx
for (b0, r, nb) in ((4, riser4, 4), (20, riser4, 4), (44, riser4, 4), (56, riser4, 4), (72, riser3, 3)):
    add(bar_i(b0), r, 0.55)
add(bar_i(48), drop_a, 0.5)
add(bar_i(60), drop_b, 0.42)

# --- master
fade = np.ones(N)
fi = int(0.6 * SR)
fade[:fi] = np.linspace(0, 1, fi)
fo = int(3.0 * SR)
fade[-fo:] *= np.linspace(1, 0, fo) ** 1.6
master *= fade[:, None]

sec = gain_env([(0, 1.0), (7, 0.95), (8, 0.86), (24, 1.0), (47, 1.0),
                (48, 0.88), (59, 0.90), (60, 1.24), (74, 1.24), (75, 1.0), (81, 1.0)])
master *= sec[:, None]

master *= 0.42
master = np.tanh(master) * 0.98
master *= (10 ** (-1.0 / 20)) / np.max(np.abs(master))

open(OUT_WAV, "wb").write(wav_bytes(master, SR))
print(f"written {OUT_WAV}  {len(master)/SR:.2f}s  peak {20*np.log10(np.max(np.abs(master))):.2f} dBFS")

# ---------------------------------------------------------------- 3) 校验
print("\nper-section RMS:")
for name, (b0, b1) in (("intro", (0, 8)), ("build", (8, 24)), ("main", (24, 48)),
                       ("break", (48, 60)), ("drop", (60, 75)), ("outro", (75, 81))):
    seg = master[bar_i(b0):bar_i(b1)]
    r = 20 * np.log10(np.sqrt(np.mean(seg ** 2)) + 1e-12)
    print(f"  {name:6s} bars {b0:>2}-{b1:<2} {r:6.1f} dB")

print("\nper-8-bar RMS:")
for b in range(0, BARS, 8):
    seg = master[bar_i(b):bar_i(min(b + 8, BARS))]
    r = 20 * np.log10(np.sqrt(np.mean(seg ** 2)) + 1e-12)
    print(f"  bar {b:>2}-{min(b+7,80):<2} {r:6.1f} dB  {'#'*max(1,int((r+30)/1.2))}")

# 频谱带能量（看低频/高频平衡）
mono = master.mean(axis=1)
X = np.abs(np.fft.rfft(mono))
f = np.fft.rfftfreq(len(mono), 1 / SR)
tot = np.sum(X ** 2)
for lo, hi in ((20, 120), (120, 400), (400, 1200), (1200, 4000), (4000, 12000), (12000, 20000)):
    e = np.sum(X[(f >= lo) & (f < hi)] ** 2)
    print(f"  band {lo:>5}-{hi:<5} {10*np.log10(e/tot+1e-12):6.1f} dB")

# ---------------------------------------------------------------- 4) 注入 HTML
html = open(TPL, encoding="utf-8").read()
assert "__BED_B64__" in html
html = html.replace("__BED_B64__", b64, 1)
open(OUT_HTML, "w", encoding="utf-8").write(html)
print(f"\nwritten {OUT_HTML}  ({len(html)/1024/1024:.2f} MB)")
print(f"total {time.time()-t_start:.1f}s")
