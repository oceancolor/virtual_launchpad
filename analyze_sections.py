import numpy as np, soundfile as sf

PATH = r"C:\Users\Administrator\Music\★﹌BENJAMIN - Shimokawa island_L.ogg"
x, sr = sf.read(PATH, always_2d=True)
mono = x.mean(axis=1).astype(np.float64)
BPM = 90.0
bar = 4 * 60 / BPM  # 2.6667 s
N, H = 4096, 1024
win = np.hanning(N)
n_frames = 1 + (len(mono) - N) // H
idx = np.arange(N)[None, :] + H * np.arange(n_frames)[:, None]
spec = np.abs(np.fft.rfft(mono[idx] * win, axis=1))
freqs = np.fft.rfftfreq(N, 1 / sr)
times = np.arange(n_frames) * H / sr

NAMES = ["C","C#","D","D#","E","F","F#","G","G#","A","A#","B"]

def chroma_of(lo, hi):
    m = (freqs >= lo) & (freqs <= hi)
    f, S = freqs[m], spec[:, m]
    pc = ((np.round(12 * np.log2(f / 440.0)).astype(int)) + 9) % 12
    out = np.zeros((n_frames, 12))
    for p in range(12):
        sel = pc == p
        if np.any(sel):
            out[:, p] = S[:, sel].sum(axis=1)
    return out / (out.sum(axis=1, keepdims=True) + 1e-12)

CH_ALL = chroma_of(110, 2000)
CH_BASS = chroma_of(45, 140)

TPL = {
    "maj":  [0, 4, 7], "min": [0, 3, 7], "sus4": [0, 5, 7],
    "maj7": [0, 4, 7, 11], "min7": [0, 3, 7, 10], "7": [0, 4, 7, 10],
    "add9": [0, 4, 7, 2], "m7b5": [0, 3, 6, 10],
}

def best_chord(v):
    v = v / (v.sum() + 1e-12)
    best = (-9, "", 0)
    for root in range(12):
        for name, iv in TPL.items():
            pcs = [(root + i) % 12 for i in iv]
            inside = v[pcs].sum()
            outside = v.sum() - inside
            score = inside - 0.85 * outside
            if score > best[0]:
                best = (score, name, root)
    return best, NAMES

print(f"{'bar':>4} {'t(s)':>6} {'rms':>6}  {'bass':>5}  {'chord':<8} {'top3'}")
for b in range(int(len(mono) / sr / bar)):
    t0, t1 = b * bar, (b + 1) * bar
    f0, f1 = int(t0 * sr / H), int(t1 * sr / H)
    if f1 > n_frames: break
    seg = mono[int(t0*sr):int(t1*sr)]
    r = 20*np.log10(np.sqrt(np.mean(seg**2)) + 1e-12)
    ca = CH_ALL[f0:f1].mean(axis=0)
    cb = CH_BASS[f0:f1].mean(axis=0)
    bass_pc = NAMES[int(np.argmax(cb))]
    (sc, nm, rt), _ = best_chord(ca)
    top = np.argsort(ca)[::-1][:3]
    tops = " ".join(NAMES[i] for i in top)
    print(f"{b:>4} {t0:6.1f} {r:6.1f}  {bass_pc:>5}  {NAMES[rt]+' '+nm:<8} {tops}")
