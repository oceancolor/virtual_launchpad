import sys, json, math
import numpy as np
import soundfile as sf

PATH = r"C:\Users\Administrator\Music\★﹌BENJAMIN - Shimokawa island_L.ogg"
if len(sys.argv) > 1:
    PATH = sys.argv[1]

x, sr = sf.read(PATH, always_2d=True)
ch = x.shape[1]
mono = x.mean(axis=1).astype(np.float64)
dur = len(mono) / sr
print(f"file      : {PATH}")
print(f"sr        : {sr} Hz, channels {ch}, duration {dur:.2f}s ({int(dur//60)}:{dur%60:05.2f})")
print(f"peak      : {20*np.log10(np.max(np.abs(mono))+1e-12):.2f} dBFS")
rms_all = 20*np.log10(np.sqrt(np.mean(mono**2))+1e-12)
print(f"rms       : {rms_all:.2f} dBFS")

# ---------- STFT ----------
N = 2048
H = 512
win = np.hanning(N)
n_frames = 1 + max(0, (len(mono) - N) // H)
idx = np.arange(N)[None, :] + H * np.arange(n_frames)[:, None]
frames = mono[idx] * win
spec = np.abs(np.fft.rfft(frames, axis=1))
freqs = np.fft.rfftfreq(N, 1/sr)
times = np.arange(n_frames) * H / sr
print(f"stft      : {n_frames} frames, hop {H}, win {N}")

# ---------- onset envelope (spectral flux) ----------
logspec = np.log1p(spec * 10)
flux = np.sum(np.maximum(0, np.diff(logspec, axis=0)), axis=1)
flux = np.concatenate([[0], flux])
flux = flux - np.mean(flux)
if np.std(flux) > 0:
    flux = flux / np.std(flux)

env_rate = sr / H

def autocorr_peak(sig, min_lag, max_lag):
    s = sig - sig.mean()
    ac = np.correlate(s, s, mode="full")[len(s)-1:]
    ac = ac / (ac[0] + 1e-12)
    lo, hi = int(min_lag*env_rate), min(int(max_lag*env_rate), len(ac)-2)
    seg = ac[lo:hi]
    best = int(np.argmax(seg)) + lo
    # parabolic refine
    if 0 < best < len(ac)-1:
        a, b, c = ac[best-1], ac[best], ac[best+1]
        denom = (a - 2*b + c)
        off = 0.5*(a - c)/denom if abs(denom) > 1e-9 else 0
    else:
        off = 0
    period = (best + off) / env_rate
    return period, ac[best]

bpm_cands = []
for lo, hi in [(60, 100), (80, 140), (110, 180), (130, 200)]:
    p, conf = autocorr_peak(flux, 60.0/hi, 60.0/lo)
    bpm = 60.0/p
    bpm_cands.append((round(bpm, 2), round(float(conf), 3), f"{lo}-{hi}"))
print("\n--- tempo candidates (autocorr of spectral flux) ---")
for b, c, rng in bpm_cands:
    print(f"  {b:7.2f} BPM   corr={c:.3f}   search {rng}")

# ---------- chroma / key ----------
fmin, fmax = 55.0, 2000.0
mask = (freqs >= fmin) & (freqs <= fmax)
fsel = freqs[mask]
S = spec[:, mask]
midi_offset = np.round(12 * np.log2(fsel / 440.0)).astype(int)
pitch_class = (midi_offset + 9) % 12  # A4 -> 9, so index 0 = C
chroma = np.zeros((n_frames, 12))
for pc in range(12):
    sel = pitch_class == pc
    if np.any(sel):
        chroma[:, pc] = S[:, sel].sum(axis=1)
chroma = chroma / (chroma.sum(axis=1, keepdims=True) + 1e-12)

MAJ = np.array([6.35,2.23,3.48,2.33,4.38,4.09,2.52,5.19,2.39,3.66,2.29,2.88])
MIN = np.array([6.33,2.68,3.52,5.38,2.60,3.53,2.54,4.75,3.98,2.69,3.34,3.17])
NAMES = ["C","C#","D","D#","E","F","F#","G","G#","A","A#","B"]

avg = chroma.mean(axis=0)
best = None
for tonic in range(12):
    for prof, mode in ((MAJ, "major"), (MIN, "minor")):
        r = np.corrcoef(np.roll(prof, tonic), avg)[0, 1]
        if best is None or r > best[0]:
            best = (r, tonic, mode)
print(f"\n--- key ---")
print(f"  est: {NAMES[best[1]]} {best[2]}  (r={best[0]:.3f})")
order = np.argsort(avg)[::-1]
print("  chroma top: " + ", ".join(f"{NAMES[i]}={avg[i]:.3f}" for i in order[:6]))

# ---------- loudness curve per 4 bars ----------
print(f"\n--- energy curve (RMS per 4s window) ---")
w = int(4 * sr)
for i in range(0, len(mono), w):
    seg = mono[i:i+w]
    if len(seg) < w // 2: break
    r = 20*np.log10(np.sqrt(np.mean(seg**2))+1e-12)
    print(f"  {i/sr:6.1f}s  {r:6.1f} dB  {'#' * max(1, int((r+50)/1.4))}")

# ---------- brightness ----------
cent = (freqs[None, :] * spec).sum(axis=1) / (spec.sum(axis=1) + 1e-12)
print(f"\n--- tonal centroid --- mean {np.mean(cent):.0f} Hz, median {np.median(cent):.0f} Hz")
