import numpy as np, soundfile as sf

P = r"C:\Users\Administrator\WorkBuddy\2026-12-07-02-55-31\shimokawa_trance135.wav"
x, sr = sf.read(P, always_2d=True)
m = x.mean(axis=1)
print(f"len {len(x)/sr:.2f}s  sr {sr}  peak {20*np.log10(np.max(np.abs(x))):.2f} dBFS")
print(f"clipped samples: {int(np.sum(np.abs(x) > 0.999))}")
print(f"DC offset: {np.mean(m):+.5f}")
l, r = x[:, 0], x[:, 1]
print(f"stereo corr: {np.corrcoef(l, r)[0,1]:.3f}")

# 低频 onset -> 确认 135 BPM 网格
N, H = 2048, 256
fr = np.arange(N)[None, :] + H*np.arange(1 + (len(m)-N)//H)[:, None]
S = np.abs(np.fft.rfft(m[fr]*np.hanning(N), axis=1))
f = np.fft.rfftfreq(N, 1/sr)
low = S[:, (f >= 35) & (f <= 130)].sum(axis=1)
env = np.diff(low, prepend=low[0])
env = np.maximum(env, 0)
env -= env.mean()
ac = np.correlate(env, env, mode="full")[len(env)-1:]
ac /= ac[0]
rate = sr / H
lo, hi = int(0.3*rate), int(0.8*rate)
peak_lag = lo + int(np.argmax(ac[lo:hi]))
print(f"low-band period {peak_lag/rate*1000:.1f} ms -> {60/(peak_lag/rate):.2f} BPM")

# 段落响度
BAR = 4*60/135
print("\nsection            bars      RMS    peak")
for name, b0, b1 in [("intro",0,8),("build",8,24),("main",24,48),("breakdown",48,60),("drop2",60,75),("outro",75,81)]:
    i0, i1 = int(b0*BAR*sr), int(min(b1,81)*BAR*sr)
    seg = m[i0:i1]
    print(f"{name:<18} {b0:>2}-{b1:<2}  {20*np.log10(np.sqrt(np.mean(seg**2))+1e-12):6.1f}  {20*np.log10(np.max(np.abs(seg))+1e-12):6.1f}")

# 与原始素材的相似度（确认原曲确实被用上了）
src, _ = sf.read(r"C:\Users\Administrator\Music\★﹌BENJAMIN - Shimokawa island_L.ogg", always_2d=True)
sm = src.mean(axis=1)
print(f"\nsource {len(sm)/44100:.1f}s, remix {len(m)/sr:.1f}s")
