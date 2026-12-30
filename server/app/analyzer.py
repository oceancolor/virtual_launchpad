"""Server-side audio analysis and vocal stem extraction (numpy only).

Produces BPM, beat phase, key, per-bar chords, sections, band features and an
approximate vocal stem (mid/side + bandpass + time-smoothed HPSS).
"""
from __future__ import annotations

import io
import math
import wave
from dataclasses import dataclass

import numpy as np
import soundfile as sf

NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
MAJ = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
MIN = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])
CHORD_TPL = {
    "": [0, 4, 7], "m": [0, 3, 7], "7": [0, 4, 7, 10],
    "m7": [0, 3, 7, 10], "maj7": [0, 4, 7, 11], "sus4": [0, 5, 7],
}


@dataclass
class AnalysisResult:
    sample_rate: int
    duration: float
    bpm: float
    beat0_offset: float
    key: str
    total_bars: int
    bar_duration: float
    sections: list[dict]
    chords: list[dict]
    features: list[dict]
    vocal_wav: bytes


def _decimate2(x: np.ndarray) -> np.ndarray:
    n = (len(x) // 2) * 2
    return 0.5 * (x[:n:2] + x[1:n:2])


def _stft(x: np.ndarray, n_fft: int = 2048, hop: int = 512) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    n_frames = 1 + max(0, (len(x) - n_fft) // hop)
    idx = np.arange(n_fft)[None, :] + hop * np.arange(n_frames)[:, None]
    frames = x[idx] * np.hanning(n_fft)[None, :]
    spec = np.abs(np.fft.rfft(frames, axis=1))
    freqs = np.fft.rfftfreq(n_fft, 1 / 22050)
    times = np.arange(n_frames) * hop / 22050
    return spec, freqs, times


def _chroma(spec: np.ndarray, freqs: np.ndarray, lo: float = 110.0, hi: float = 2000.0) -> np.ndarray:
    m = (freqs >= lo) & (freqs <= hi)
    f, s = freqs[m], spec[:, m]
    pc = ((np.round(12 * np.log2(f / 440.0)).astype(int)) + 9) % 12
    out = np.zeros((len(spec), 12), dtype=np.float64)
    for p in range(12):
        sel = pc == p
        if np.any(sel):
            out[:, p] = s[:, sel].sum(axis=1)
    return out / (out.sum(axis=1, keepdims=True) + 1e-12)


def _estimate_bpm(flux: np.ndarray, hop_s: float) -> tuple[float, float]:
    env = np.maximum(0, flux - flux.mean())
    env = env / (env.std() + 1e-12)
    # Use the first 90 seconds for tempo estimation (fast and robust)
    env = env[: int(90 / hop_s)]
    env = env - env.mean()
    ac = np.correlate(env, env, mode="full")[len(env) - 1:]
    ac /= ac[0] + 1e-12
    rate = 1 / hop_s
    lo, hi = int(rate * 60 / 180), int(rate * 60 / 60)
    best = lo + int(np.argmax(ac[lo:hi]))
    if 0 < best < len(ac) - 1:
        a, b, c = ac[best - 1], ac[best], ac[best + 1]
        denom = a - 2 * b + c
        if abs(denom) > 1e-9:
            best += 0.5 * (a - c) / denom
    bpm = 60 / (best / rate)
    period_s = 60 / bpm
    # Beat phase: maximize onset energy on the beat grid over the first 16 beats
    times = np.arange(len(env)) * hop_s
    best_phase, best_score = 0.0, -1e18
    for phase in np.linspace(0, period_s, 40, endpoint=False):
        idx = np.clip((np.arange(16) * period_s + phase) / hop_s).astype(int)
        idx = idx[idx < len(env)]
        score = float(env[idx].sum())
        if score > best_score:
            best_score, best_phase = score, float(phase)
    return round(float(bpm), 2), round(best_phase, 4)


def _key_from_chroma(c: np.ndarray) -> str:
    avg = c.mean(axis=0)
    rows = [(float(np.corrcoef(np.roll(MAJ, t), avg)[0, 1]), NAMES[t] + " major") for t in range(12)]
    rows += [(float(np.corrcoef(np.roll(MIN, t), avg)[0, 1]), NAMES[t] + " minor") for t in range(12)]
    rows.sort(reverse=True)
    return rows[0][1]


def _chord_from_chroma(c: np.ndarray) -> str:
    best, best_score = "N", -1e9
    for root in range(12):
        for suffix, iv in CHORD_TPL.items():
            tpl = np.zeros(12)
            tpl[(root + np.array(iv)) % 12] = 1.0
            score = float(np.dot(c, tpl))
            if score > best_score:
                best_score, best = score, NAMES[root] + suffix
    return best


def _bar_features(mono: np.ndarray, chroma: np.ndarray, flux: np.ndarray, times: np.ndarray,
                  bar_dur: float, total_bars: int) -> tuple[list[dict], list[dict]]:
    sr = 22050
    chords, feats = [], []
    for bar in range(total_bars):
        i0, i1 = int(bar * bar_dur * sr), int((bar + 1) * bar_dur * sr)
        seg = mono[i0:min(i1, len(mono))]
        rms = float(np.sqrt(np.mean(seg ** 2) + 1e-12))
        t0, t1 = bar * bar_dur, (bar + 1) * bar_dur
        m = (times >= t0) & (times < t1)
        ch = chroma[m].mean(axis=0) if np.any(m) else chroma.mean(axis=0)
        fl = float(flux[m].mean()) if np.any(m) else 0.0
        low = float(ch[[5, 6, 7, 8, 9, 10, 11]].sum())  # rough bass chroma proxy
        chords.append({"bar": bar, "name": _chord_from_chroma(ch),
                       "root": int(np.argmax(ch)) + 36})
        feats.append({"bar": bar, "rms_db": round(20 * math.log10(rms + 1e-12), 2),
                      "flux": round(fl, 4), "bass_energy": round(low, 4)})
    return chords, feats


def _segment_sections(feats: list[dict]) -> list[dict]:
    n = len(feats)
    if n <= 12:
        return [{"name": "main", "start_bar": 0, "end_bar": max(1, n), "energy_db": feats[0]["rms_db"] if feats else -18.0}]
    rms = np.array([f["rms_db"] for f in feats])
    # novelty = absolute difference of smoothed RMS
    k = 3
    sm = np.convolve(rms, np.ones(k) / k, mode="same")
    nov = np.abs(np.diff(sm, prepend=sm[0]))
    thr = np.percentile(nov, 72)
    cuts = [0]
    for i in range(4, n - 4):
        if nov[i] >= thr and i - cuts[-1] >= 6:
            cuts.append(i)
    if n - cuts[-1] < 4 and len(cuts) > 1:
        cuts.pop()
    cuts.append(n)
    cuts = sorted(set(cuts))
    med = float(np.median(rms))
    names = []
    for j in range(len(cuts) - 1):
        b0, b1 = cuts[j], cuts[j + 1]
        e = float(rms[b0:b1].mean())
        if j == 0:
            name = "intro"
        elif j == len(cuts) - 2:
            name = "outro"
        elif e < med - 3:
            name = "break"
        elif e > med + 2:
            name = "drop" if any(x == "drop" for x in names) else "main"
        else:
            name = "build" if not any(x == "build" for x in names) else "A"
        names.append(name)
        # fill unused energy labels
    return [{"name": name, "start_bar": cuts[j], "end_bar": cuts[j + 1],
             "energy_db": round(float(rms[cuts[j]:cuts[j + 1]].mean()), 1)}
            for j, name in enumerate(names)]


def _vocal_stem(stereo: np.ndarray, sr: int = 22050) -> bytes:
    """Approximate vocal stem: mid channel, 300-3400 Hz band, time-smoothed harmonic."""
    mid = stereo.mean(axis=1).astype(np.float64) if stereo.ndim == 2 else stereo.astype(np.float64)
    mid = mid / (np.max(np.abs(mid)) + 1e-9)
    n_fft, hop = 2048, 512
    n_frames = 1 + max(0, (len(mid) - n_fft) // hop)
    idx = np.arange(n_fft)[None, :] + hop * np.arange(n_frames)[:, None]
    win = np.hanning(n_fft)[None, :]
    S = np.abs(np.fft.rfft(mid[idx] * win, axis=1))
    freqs = np.fft.rfftfreq(n_fft, 1 / sr)
    band = ((freqs >= 300) & (freqs <= 3400)).astype(np.float64)[None, :]
    # Fast harmonic emphasis: moving average along time axis via cumsum
    w = 9
    cs = np.cumsum(np.pad(S, ((1, 0), (0, 0))), axis=0)
    harm = (cs[w:] - cs[:-w]) / w
    harm = np.pad(harm, ((w // 2, w - 1 - w // 2), (0, 0)), mode="edge")
    harm = harm[:n_frames]
    mask = band * np.clip(harm / (S + 1e-6) - 0.85, 0, 1)
    X = np.fft.rfft(mid[idx] * win, axis=1) * mask
    y = np.zeros(len(mid) + n_fft, dtype=np.float64)
    wsum = np.zeros(len(mid) + n_fft, dtype=np.float64)
    for f in range(n_frames):
        o = f * hop
        y[o:o + n_fft] += np.fft.irfft(X[f], n=n_fft) * win[0]
        wsum[o:o + n_fft] += win[0] ** 2
    y /= np.maximum(wsum, 1e-6)
    y = np.clip(y[:len(mid)], -1, 1)
    peak = np.max(np.abs(y)) + 1e-9
    pcm = (y / peak * 0.9 * 32767).astype("<i2")
    bio = io.BytesIO()
    with wave.open(bio, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return bio.getvalue()


def wsola(x: np.ndarray, factor: float, sr: int = 22050, L: int = 1024, Hs: int = 256) -> np.ndarray:
    """Pitch-preserving time stretch; factor > 1 speeds up (target/original BPM)."""
    if abs(factor - 1.0) < 0.01:
        return x
    Ha = int(round(Hs * factor))
    ov = L - Hs
    out_len = int(len(x) / factor) + L
    y = np.zeros(out_len, dtype=np.float64)
    wsum = np.zeros(out_len, dtype=np.float64)
    win = np.hanning(L)
    n_out = max(1, (out_len - L) // Hs)
    search, step = 32, 4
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
                c = float(np.dot(ref, x[cand:cand + ov]))
                if c > best:
                    best, pos = c, cand
        pos = min(pos, len(x) - L)
        y[o:o + L] += x[pos:pos + L] * win
        wsum[o:o + L] += win
    y /= np.maximum(wsum, 1e-6)
    return y


def analyze_file(path: str, target_bpm: float | None = None) -> AnalysisResult:
    x, sr = sf.read(path, dtype="float32", always_2d=True)
    if sr != 22050:
        # simple 2x decimation for 44.1k -> 22.05k; otherwise linear interpolation
        if sr == 44100:
            x = _decimate2(x)
        else:
            n = int(len(x) * 22050 / sr)
            xp = np.linspace(0, len(x) - 1, n)
            x = np.stack([np.interp(xp, np.arange(len(x)), x[:, c]) for c in range(x.shape[1])], axis=1)
        sr = 22050
    mono = x.mean(axis=1).astype(np.float64)
    duration = len(mono) / sr

    spec, freqs, times = _stft(mono)
    logspec = np.log1p(spec * 10)
    flux = np.sum(np.maximum(0, np.diff(logspec, axis=0)), axis=1)
    flux = np.concatenate([[0.0], flux])
    flux = flux - flux.mean()
    bpm, beat0 = _estimate_bpm(flux, hop_s=512 / sr)
    bar_dur = 4 * 60 / bpm
    total_bars = max(1, int(duration / bar_dur))
    chroma = _chroma(spec, freqs)
    key = _key_from_chroma(chroma)
    chords, feats = _bar_features(mono, chroma, flux, times, bar_dur, total_bars)
    sections = _segment_sections(feats)
    vocal_wav = _vocal_stem(x, sr=sr)
    return AnalysisResult(sample_rate=sr, duration=round(duration, 2), bpm=bpm, beat0_offset=beat0,
                          key=key, total_bars=total_bars, bar_duration=round(bar_dur, 4),
                          sections=sections, chords=chords, features=feats, vocal_wav=vocal_wav)
