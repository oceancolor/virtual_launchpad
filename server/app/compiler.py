"""Compile a Project + ThemePack + vocal stem into a single-file offline live page and bundle."""
from __future__ import annotations

import base64
import html
import io
import json
import wave
import zipfile
from pathlib import Path

import numpy as np
import soundfile as sf

from .analyzer import wsola
from .config import ROOT, settings
from .schemas import Project, ThemePack

TEMPLATE = ROOT / "app" / "templates" / "live_runtime.html"


def _wav_bytes(x: np.ndarray, sr: int) -> bytes:
    pcm = (np.clip(x, -1, 1) * 32767).astype("<i2")
    bio = io.BytesIO()
    with wave.open(bio, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())
    return bio.getvalue()


def _vocal_b64(project: Project) -> str:
    stem = settings.stems_dir / f"{project.meta.project_id}.wav"
    if not stem.exists():
        return ""
    x, sr = sf.read(stem, dtype="float32")
    if x.ndim == 2:
        x = x.mean(axis=1)
    factor = project.meta.tempo_ratio
    if abs(factor - 1.0) > 0.01:
        x = wsola(x.astype(np.float64), factor, sr=int(sr))
    return base64.b64encode(_wav_bytes(x, int(sr))).decode("ascii")


def _json_for_script(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")


def compile_bundle(project: Project, theme: ThemePack) -> dict:
    pid = project.meta.project_id
    palette = theme.palette
    fx = theme.light_fx or {}
    bloom_colors = fx.get("bloom_colors") or ["#e6c27c", "#c63844", "#2f8f6b"]
    grad = ", ".join(
        f"radial-gradient(52% 44% at {x}% {y}%, {c}55, transparent 70%)"
        for c, x, y in zip(bloom_colors, (50, 30, 70), (52, 42, 62))
    )
    title = html.escape(project.meta.title)
    sub = html.escape(f"{project.meta.artist or 'Virtual Launchpad'} · {theme.name} · {project.meta.key or ''}")
    tpl = TEMPLATE.read_text(encoding="utf-8")
    replacements = {
        "__TITLE__": title,
        "__SUB__": sub,
        "__INK__": palette.get("ink", "#f3e7d2"),
        "__MUTE__": palette.get("mute", "#a6947c"),
        "__DEEP__": palette.get("deep", palette.get("brown", "#0c0705")),
        "__GOLD__": palette.get("gold", palette.get("sand", "#e6c27c")),
        "__ACCENT__": bloom_colors[0],
        "__BLOOM_GRAD__": grad,
        "__PROJECT_JSON__": _json_for_script(project.model_dump(mode="json")),
        "__THEME_JSON__": _json_for_script(theme.model_dump(mode="json")),
        "__VOCAL_B64__": _vocal_b64(project),
    }
    for k, v in replacements.items():
        tpl = tpl.replace(k, v)

    out_html = settings.bundles_dir / f"{pid}-live.html"
    out_html.write_text(tpl, encoding="utf-8")
    effects = {
        "project_id": pid,
        "target_bpm": project.meta.target_bpm,
        "total_bars": project.meta.total_bars,
        "theme_id": theme.theme_id,
        "cues": [c.model_dump(mode="json") for c in project.effects],
        "protocol": "browser-effects-v1; osc/dmx/websocket reserved",
    }
    out_effects = settings.bundles_dir / f"{pid}-effects.json"
    out_effects.write_text(json.dumps(effects, ensure_ascii=False, indent=2), encoding="utf-8")

    out_zip = settings.bundles_dir / f"{pid}-bundle.zip"
    with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(out_html, "index.html")
        z.write(out_effects, "effects.json")
        z.writestr("project.json", json.dumps(project.model_dump(mode="json"), ensure_ascii=False, indent=2))
        z.writestr("theme.json", json.dumps(theme.model_dump(mode="json"), ensure_ascii=False, indent=2))
        z.writestr("README.txt", f"{project.meta.title}\n单文件离线演奏页 index.html，双击即可演奏。\n"
                                 f"原曲 {project.meta.original_bpm} BPM → 演奏 {project.meta.target_bpm} BPM，"
                                 f"{project.meta.total_bars} 小节。\neffects.json 为光效 cue，预留 OSC/DMX/WebSocket。\n")
    return {
        "project_id": pid,
        "live_html": f"/api/v1/bundles/{out_html.name}",
        "bundle_zip": f"/api/v1/bundles/{out_zip.name}",
        "html_bytes": out_html.stat().st_size,
        "zip_bytes": out_zip.stat().st_size,
    }
