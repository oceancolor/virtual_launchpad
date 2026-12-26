import numpy as np, soundfile as sf

PATH = r"C:\Users\Administrator\Music\★﹌BENJAMIN - Shimokawa island_L.ogg"
x, sr = sf.read(PATH, always_2d=True)
mono = x.mean(axis=1).astype(np.float64)
BPM = 90.0
bar = 4 * 60 / BPM
N, H = 4096, 1024
win = np.hanning(N)
n_frames = 1 + (len(mono) - N) // H
idx = np.arange(N)[None, :] + H * np.arange(n_frames)[:, None]
spec = np.abs(np.fft.rfft(mono[idx] * win, axis=1))
freqs = np.fft.rfftfreq(N, 1 / sr)

m = (freqs >= 100) & (freqs <= 2500)
f, S = freqs[m], spec[:, m]
pc = ((np.round(12 * np.log2(f / 440.0)).astype(int)) + 9) % 12
CH = np.zeros((n_frames, 12))
for p in range(12):
    sel = pc == p
    if np.any(sel):
        CH[:, p] = S[:, sel].sum(axis=1)
CH /= (CH.sum(axis=1, keepdims=True) + 1e-12)

# 只在前 12 个大小调里做全调搜索，给出可复现的调性判据
MAJ = np.array([6.35,2.23,3.48,2.33,4.38,4.09,2.52,5.19,2.39,3.66,2.29,2.88])
MIN = np.array([6.33,2.68,3.52,5.38,2.60,3.53,2.54,4.75,3.98,2.69,3.34,3.17])
NAMES = ["C","C#","D","D#","E","F","F#","G","G#","A","A#","B"]
avg = CH.mean(axis=0)
rows = []
for t in range(12):
    rows.append((np.corrcoef(np.roll(MAJ, t), avg)[0,1], NAMES[t]+" major"))
    rows.append((np.corrcoef(np.roll(MIN, t), avg)[0,1], NAMES[t]+" minor"))
rows.sort(reverse=True)
print("key ranking:")
for r, n in rows[:5]:
    print(f"  {r:.3f}  {n}")

# C 小调自然音和弦（含 C7、Fm7、Ab maj7）
CHORDS = {
    "Cm":[0,3,7], "Cm7":[0,3,7,10], "Fm":[5,8,0], "Fm7":[5,8,0,3],
    "Ab":[8,0,3], "Abmaj7":[8,0,3,7], "Bb":[10,2,5], "Bbsus":[10,2,5],
    "Eb":[3,7,10], "Gm":[7,10,2], "C7":[0,4,7,10], "Ab6":[8,0,3,5],
}
names = list(CHORDS)

def score(v, iv):
    v = v / (v.sum() + 1e-12)
    root = iv[0]
    s = sum(v[(x + iv[0]) % 12] for x in [0])
    pcs = [i % 12 for i in iv]
    inside = v[pcs].sum()
    outside = v.sum() - inside
    bass = v[iv[0] % 12]
    return inside - 0.9 * outside + 0.35 * bass

print("\n2-bar windows:")
for b in range(0, 80, 2):
    t0, t1 = b*bar, (b+2)*bar
    f0, f1 = int(t0*sr/H), int(t1*sr/H)
    if f1 > n_frames: break
    v = CH[f0:f1].mean(axis=0)
    best = max(names, key=lambda n: score(v, CHORDS[n]))
    seg = mono[int(t0*sr):int(t1*sr)]
    r = 20*np.log10(np.sqrt(np.mean(seg**2))+1e-12)
    print(f"  bar {b:>2}-{b+1}  {t0:6.1f}s  {r:6.1f}dB  {best}")
