import numpy as np, soundfile as sf, time

SRC = r"C:\Users\Administrator\Music\★﹌BENJAMIN - Shimokawa island_L.ogg"
OUT = r"C:\Users\Administrator\WorkBuddy\2026-12-07-02-55-31\shimokawa_trance135.wav"

SR = 44100
BPM_O, BPM_T = 90.0, 135.0
FACTOR = BPM_T / BPM_O
BAR = 4 * 60 / BPM_T
BARS = 81
SPB = 60.0 / BPM_T  # seconds per beat

t_start = time.time()

# ---------------- load ----------------
x, sr = sf.read(SRC, always_2d=True)
assert sr == SR, sr
src = x.astype(np.float64)
mono = src.mean(axis=1)
print(f"src {len(src)/SR:.2f}s  {src.shape}")

# ---------------- WSOLA time-stretch ----------------
def wsola(x, factor, L=2048, Hs=512):
    # factor = 播放速度倍数 (1.5 = 提速 50%，音高不变)
    Ha = int(round(Hs * factor))
    ov = L - Hs
    out_len = int(len(x) / factor) + L
    y = np.zeros(out_len, dtype=np.float64)
    wsum = np.zeros(out_len, dtype=np.float64)
    win = np.hanning(L)
    search = 128
    step = 4
    n_out = max(1, (out_len - L) // Hs)
    for i in range(n_out):
        ideal = int(i * Ha)
        o = i * Hs
        if i == 0:
            pos = 0
        else:
            ref = y[o:o + ov]
            best, pos = -1e18, ideal
            lo = max(0, ideal - search)
            hi = min(len(x) - L, ideal + search)
            for cand in range(lo, hi + 1, step):
                c = np.dot(ref, x[cand:cand + ov])
                if c > best:
                    best, pos = c, cand
        pos = min(pos, len(x) - L)
        y[o:o + L] += x[pos:pos + L] * win
        wsum[o:o + L] += win
        if i % 2000 == 0:
            print(f"  stretch {i}/{n_out}", flush=True)
    y /= np.maximum(wsum, 1e-6)
    return y

print("time-stretch 90 -> 135 ...")
st = np.zeros((int(len(mono) / FACTOR), 2))
for ch in range(2):
    st[:, ch] = wsola(src[:, ch], FACTOR)[:len(st)]
print(f"  stretched {len(st)/SR:.2f}s in {time.time()-t_start:.1f}s")

TOTAL = int(BARS * BAR * SR) + SR
N = TOTAL

def fft_filter(x, lo=None, hi=None):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    m = np.ones_like(f)
    if hi:
        m *= 1.0 / (1.0 + (f / hi) ** 2)
    if lo:
        m *= 1.0 - 1.0 / (1.0 + (f / lo) ** 2)
    return np.fft.irfft(X * m, n=len(x))

# tame the source, give the groove the low end
print("filter source ...")
st2 = np.zeros_like(st)
for ch in range(2):
    st2[:, ch] = fft_filter(st[:, ch], lo=110, hi=2600)
src_tr = st2
src_tr /= (np.max(np.abs(src_tr)) + 1e-9)

# ---------------- harmony ----------------
# 8 小节循环，取自分析结果：Cm7 - Ab - Fm7 - Bb
CH = [
    ("Cm7", [48, 55, 58, 63], 36),
    ("Ab",  [56, 60, 63, 68], 32),
    ("Fm7", [53, 56, 60, 63], 41),
    ("Bb",  [58, 62, 65, 70], 34),
]
def chord_of(b): return CH[(b % 8) % 4] if (b % 8) < 4 else CH[(b % 8) - 4]

mtof = lambda m: 440.0 * 2 ** ((m - 69) / 12)

master = np.zeros((N, 2), dtype=np.float64)

def add(track, i, buf, gain, pan=0.0):
    n = len(buf)
    if i + n > len(track): n = len(track) - i
    if n <= 0: return
    gl = gain * np.sqrt(0.5 * (1 - pan))
    gr = gain * np.sqrt(0.5 * (1 + pan))
    track[i:i+n, 0] += buf[:n] * gl
    track[i:i+n, 1] += buf[:n] * gr

def env_exp(n, tau, attack=0.002):
    t = np.arange(n) / SR
    a = np.exp(-t / tau)
    na = max(1, int(attack * SR))
    a[:na] *= np.linspace(0, 1, na)
    return a

def saw(freq, n, phase0=0.0):
    return 2.0 * ((np.arange(n) * freq / SR + phase0) % 1.0) - 1.0

# section map (bars)
INTRO, BUILD, MAIN, BREAK, DROP, OUTRO = (0, 8), (8, 24), (24, 48), (48, 60), (60, 75), (75, 81)

def gain_env(points):
    xs = np.array([p[0] for p in points], dtype=float)
    ys = np.array([p[1] for p in points], dtype=float)
    t = np.arange(N) / SR
    b = t / BAR
    return np.interp(b, xs, ys)

# ---------------- source bed ----------------
src_gain = gain_env([
    (0, 0.45), (8, 0.32), (24, 0.26), (47, 0.24),
    (48, 0.52), (59, 0.48), (60, 0.24), (74, 0.22), (75, 0.40), (81, 0.0),
])
for ch in range(2):
    m = min(len(src_tr), N)
    master[:m, ch] += src_tr[:m, ch] * src_gain[:m]

# ---------------- drums ----------------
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

kick = make_kick()

def make_clap():
    n = int(0.28 * SR)
    t = np.arange(n) / SR
    a = np.zeros(n)
    for off in (0.0, 0.009, 0.019):
        a += np.exp(-np.maximum(t - off, 0) / 0.035) * (t >= off)
    s = np.random.randn(n) * a
    s = fft_filter(s, lo=900, hi=4500)
    return s / (np.max(np.abs(s)) + 1e-9)

clap = make_clap()

def make_hat(decay):
    n = int((decay * 4) * SR)
    t = np.arange(n) / SR
    s = np.random.randn(n) * np.exp(-t / decay)
    s = fft_filter(s, lo=7000, hi=None)
    return s / (np.max(np.abs(s)) + 1e-9)

hat_c, hat_o = make_hat(0.010), make_hat(0.075)

def bar_i(b): return int(round(b * BAR * SR))

kick_on = set(range(8, 48)) | set(range(60, 75))
clap_on = set(range(16, 48)) | set(range(60, 75))
hat_on = set(range(12, 48)) | set(range(52, 60)) | set(range(60, 75))

print("drums ...")
for b in sorted(kick_on):
    base = bar_i(b)
    for beat in range(4):
        add(master, base + int(beat * SPB * SR), kick, 0.78)

for b in sorted(clap_on):
    base = bar_i(b)
    for beat in (1, 3):
        add(master, base + int(beat * SPB * SR), clap, 0.30, pan=0.08)

for b in sorted(hat_on):
    base = bar_i(b)
    for step in range(16):
        i = base + int(step * SPB / 4 * SR)
        if step % 4 == 2:
            add(master, i, hat_o, 0.16, pan=-0.25)
        else:
            add(master, i, hat_c, 0.10 + 0.03 * (step % 2), pan=0.3)

# ---------------- bass ----------------
print("bass ...")
bass_tr = np.zeros((N, 2), dtype=np.float64)
bass_on = [(8, 48), (60, 75)]
for (b0, b1) in bass_on:
    for b in range(b0, b1):
        name, voic, root = chord_of(b)
        base = bar_i(b)
        for step in range(16):
            i = base + int(step * SPB / 4 * SR)
            if b >= 24 and step % 2 == 1 and b < 48:
                pass
            n = int(0.16 * SR)
            t = np.arange(n) / SR
            f0 = mtof(root + 12)
            sig = saw(f0, n) * 0.6 + saw(f0, n, 0.33) * 0.4
            sig = fft_filter(sig, lo=None, hi=260 + 900 * np.exp(-t[0] / 0.1))
            e = env_exp(n, 0.075, attack=0.004)
            sig = sig * e
            accent = 1.0 if step % 4 == 0 else (0.78 if step % 2 == 0 else 0.62)
            add(bass_tr, i, sig, 0.34 * accent, pan=0.0)

# sidechain
def duck_curve(depth=0.62, tau=0.085):
    d = np.ones(N)
    total_beats = int(BARS * 4)
    n = int(0.22 * SR)
    t = np.arange(n) / SR
    shape = 1 - depth * np.exp(-t / tau)
    for k in range(total_beats):
        i = int(k * SPB * SR)
        if i >= N: break
        m = min(n, N - i)
        d[i:i+m] = np.minimum(d[i:i+m], shape[:m])
    return d

duck = duck_curve()
bass_tr *= duck[:, None]
master += bass_tr
del bass_tr

# ---------------- pad (supersaw) ----------------
print("pad ...")
pad_tr = np.zeros((N, 2), dtype=np.float64)
pad_on = [(0, 8, 0.55), (8, 48, 0.85), (48, 60, 1.0), (60, 75, 0.8), (75, 81, 0.5)]
for (b0, b1, gmul) in pad_on:
    for b in range(b0, b1):
        name, voic, root = chord_of(b)
        base = bar_i(b)
        dur = BAR * 1.02
        n = int(dur * SR)
        t = np.arange(n) / SR
        a = np.minimum(t / 0.22, 1.0) * np.minimum((dur - t) / 0.35, 1.0)
        a = np.clip(a, 0, 1)
        for vi, m in enumerate(voic):
            f0 = mtof(m)
            cents = [-14, -7, 0, 7, 14]
            sig = np.zeros(n)
            for c in cents:
                sig += saw(f0 * 2 ** (c / 1200), n, phase0=vi * 0.17 + c * 0.01)
            sig /= len(cents)
            sig = fft_filter(sig, lo=180, hi=3200)
            add(pad_tr, base, sig * a, 0.062 * gmul, pan=(-0.35 if vi % 2 else 0.35))

pad_tr *= duck[:, None] * 0.85 + 0.15
master += pad_tr
del pad_tr

# ---------------- arp ----------------
print("arp ...")
arp_tr = np.zeros((N, 2), dtype=np.float64)
arp_on = [(16, 48), (48, 60), (60, 75)]
for (b0, b1) in arp_on:
    for b in range(b0, b1):
        name, voic, root = chord_of(b)
        base = bar_i(b)
        notes = [v + 12 for v in voic] + [voic[0] + 24]
        for step in range(16):
            i = base + int(step * SPB / 4 * SR)
            m = notes[(step * 3 + b) % len(notes)]
            n = int(0.13 * SR)
            t = np.arange(n) / SR
            sig = saw(mtof(m), n, phase0=0.21) * 0.7 + saw(mtof(m) * 2, n) * 0.3
            sig = fft_filter(sig, lo=None, hi=5200)
            e = env_exp(n, 0.035, attack=0.002)
            acc = 1.0 if step % 4 == 0 else 0.7
            add(arp_tr, i, sig * e, 0.075 * acc, pan=0.2 if step % 2 else -0.2)

# ping-pong delay
dly = np.zeros_like(arp_tr)
for dly_t, g, pan in ((0.222, 0.34, 0.45), (0.333, 0.22, -0.45), (0.444, 0.13, 0.5)):
    off = int(dly_t * SR)
    for ch, gg in ((0, g if pan > 0 else g * 0.6), (1, g if pan < 0 else g * 0.6)):
        dly[off:, ch] += arp_tr[:-off, ch] * gg
master += arp_tr * 0.9 + dly
del arp_tr, dly

# ---------------- risers / breaks ----------------
print("fx ...")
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

for (b0, nb) in ((4, 4), (44, 4), (56, 4), (72, 3)):
    r = noise_riser(nb)
    add(master, bar_i(b0), r, 0.55, pan=0.0)

# break: reversed pad tail + sub drop
def sub_drop(f0=55.0, dur=1.6):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = f0 * (0.4 + 0.6 * np.exp(-t / 0.35))
    ph = np.cumsum(2 * np.pi * f / SR)
    a = np.exp(-t / 0.55)
    s = np.sin(ph) * a
    return s / (np.max(np.abs(s)) + 1e-9)

add(master, bar_i(48), sub_drop(), 0.5)
add(master, bar_i(60), sub_drop(49.0), 0.42)

# ---------------- master ----------------
print("master ...")
t_all = np.arange(N) / SR
fade = np.ones(N)
fade[:int(0.6 * SR)] = np.linspace(0, 1, int(0.6 * SR))
fo = int(3.0 * SR)
fade[-fo:] *= np.linspace(1, 0, fo) ** 1.6
master *= fade[:, None]

# 段落动态：build 收一点，第二段 drop 抬起来
sec = gain_env([(0, 1.0), (7, 0.95), (8, 0.86), (24, 1.0), (47, 1.0),
                (48, 0.98), (59, 0.98), (60, 1.16), (74, 1.16), (75, 1.0), (81, 1.0)])
master *= sec[:, None]

master *= 0.42
master = np.tanh(master) * 0.98
peak = np.max(np.abs(master))
master *= (10 ** (-1.0 / 20)) / peak

sf.write(OUT, master.astype(np.float32), SR, subtype="PCM_16")
print(f"written {OUT}  {len(master)/SR:.2f}s  peak {20*np.log10(np.max(np.abs(master))):.2f} dBFS")

# ---------------- verify ----------------
def ascii_spectrogram(sig, rows=8):
    edges = [40, 90, 180, 350, 700, 1400, 3000, 6000, 14000]
    n = 2048
    hop = int(SR * 1.5)
    cols = []
    for i in range(0, len(sig) - n, hop):
        s = np.abs(np.fft.rfft(sig[i:i+n] * np.hanning(n)))
        f = np.fft.rfftfreq(n, 1/SR)
        band = [20*np.log10(s[(f >= edges[k]) & (f < edges[k+1])].mean() + 1e-9) for k in range(len(edges)-1)]
        cols.append(band)
    cols = np.array(cols).T
    cols = (cols - cols.min()) / (cols.max() - cols.min() + 1e-9)
    chars = " .:-=+*#%@"
    print("\nfreq/1.5s  " + "".join(str((i//10)%10) for i in range(cols.shape[1])))
    labels = ["<90", "90-180", "180-350", "350-700", "700-1.4k", "1.4-3k", "3-6k", "6-14k"]
    for r in range(cols.shape[0]):
        line = "".join(chars[min(len(chars)-1, int(v * (len(chars)-1)))] for v in cols[r])
        print(f"{labels[r]:>9} |{line}|")

ascii_spectrogram(master.mean(axis=1))

print("\nper-bar RMS:")
for b in range(0, BARS, 4):
    i0, i1 = bar_i(b), bar_i(min(b+4, BARS))
    seg = master[i0:i1]
    r = 20*np.log10(np.sqrt(np.mean(seg**2)) + 1e-12)
    print(f"  bar {b:>2}-{b+3:<2} {r:6.1f} dB  {'#'*max(1,int((r+30)/1.2))}")
print(f"\ntotal {time.time()-t_start:.1f}s")
