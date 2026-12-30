"""Deterministic arrangement + theme generation from analysis and a style prompt.

No API keys required: style keywords map to BPM/theme/density decisions and
analysis features drive the 16th-step pattern library.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from .analyzer import AnalysisResult
from .config import settings
from .schemas import (
    Arrangement, BarSlot, ChordSlot, EffectCue, Pattern, PatternEvent,
    Project, ProjectMeta, Section, ThemePack, Voice,
)

DEFAULT_ROW_RGB = [
    "210,64,82", "52,164,158", "96,140,210", "224,168,72",
    "70,196,180", "220,104,96", "180,130,225", "150,60,72", "226,232,240",
]
THEME_PRESETS = {
    "christmas": {
        "theme_id": "christmas-foil", "name": "圣诞烫金 · 苏格兰毛呢",
        "palette": {"ink": "#f3e7d2", "mute": "#a6947c", "crimson": "#8f2234",
                    "pine": "#123a2c", "brown": "#2b1a11", "ginger": "#d39a33",
                    "gold": "#e6c27c", "silver": "#dbe3e8"},
        "row_rgb": ["200,52,64", "44,150,112", "96,206,168", "205,74,88",
                    "66,168,132", "214,92,84", "238,201,112", "150,40,52", "215,225,235"],
        "title_font": "Great Vibes", "title_text": "Live Grid Performance",
        "light_fx": {"bloom": "screen", "bloom_colors": ["#c63844", "#d39a33", "#2f8f6b"],
                     "sparkles": 36, "col_scan": True, "vignette_playing": True},
    },
    "island": {
        "theme_id": "shimokawa-island", "name": "下北泽海岛 · 夜色霓虹",
        "palette": {"ink": "#e8f4f4", "mute": "#8fb2bd", "deep": "#0b1c2c",
                    "teal": "#34a4a0", "blue": "#608cc8", "sand": "#e0ac48", "silver": "#dbe8ef"},
        "row_rgb": ["210,64,82", "52,164,158", "96,140,210", "224,168,72",
                    "70,196,180", "220,104,96", "180,130,225", "150,60,72", "226,232,240"],
        "title_font": "Great Vibes", "title_text": "Live Grid Performance",
        "light_fx": {"bloom": "screen", "bloom_colors": ["#34a4a0", "#608cc8", "#e0ac48"],
                     "sparkles": 28, "col_scan": True, "vignette_playing": True},
    },
    "warm": {
        "theme_id": "warm-sunset", "name": "暖色落日",
        "palette": {"ink": "#fff1df", "mute": "#c59f7e", "deep": "#24120c",
                    "amber": "#e07b39", "rose": "#c94f5c", "gold": "#f2c86b", "silver": "#f4e6d8"},
        "row_rgb": DEFAULT_ROW_RGB,
        "title_font": "Great Vibes", "title_text": "Live Grid Performance",
        "light_fx": {"bloom": "screen", "bloom_colors": ["#e07b39", "#c94f5c", "#f2c86b"],
                     "sparkles": 32, "col_scan": True, "vignette_playing": True},
    },
    "neon": {
        "theme_id": "neon-pulse", "name": "霓虹脉冲",
        "palette": {"ink": "#eaf6ff", "mute": "#8aa4c0", "deep": "#08121f",
                    "cyan": "#2fd6e8", "violet": "#9b6df0", "pink": "#f05a9c", "gold": "#f0c46b"},
        "row_rgb": DEFAULT_ROW_RGB,
        "title_font": "Great Vibes", "title_text": "Live Grid Performance",
        "light_fx": {"bloom": "screen", "bloom_colors": ["#2fd6e8", "#9b6df0", "#f05a9c"],
                     "sparkles": 30, "col_scan": True, "vignette_playing": True},
    },
}

VOICE_DEFS = [
    ("kick", "底鼓", "kick"),
    ("rolling_bass", "滚动低音", "rolling_bass"),
    ("glass_bass", "晶莹贝斯", "glass_bass"),
    ("arp", "琶音", "arp"),
    ("hats", "镲组", "hats"),
    ("clap", "拍手", "clap"),
    ("lead", "主旋律", "bell"),
    ("fx", "FX 打击点", "fx"),
    ("vocal", "人声", None),
]
GLASS_PAT = [0, None, 12, None, 7, None, 12, 10, None, 12, None, 14, 12, None, 7, 10]


def parse_style(prompt: str) -> dict:
    p = prompt or ""
    bpm = None
    m = re.search(r"(\d{2,3})\s*(?:BPM|bpm|拍)", p)
    if m:
        v = float(m.group(1))
        if 60 <= v <= 200:
            bpm = v
    if any(k in p for k in ("圣诞", "红金", "毛呢", "Christmas")):
        theme_key = "christmas"
    elif any(k in p for k in ("海岛", "海", "青蓝", "青绿", "夜色", "霓虹海岛")):
        theme_key = "island"
    elif any(k in p for k in ("暖", "落日", "夕阳", "琥珀", "复古")):
        theme_key = "warm"
    else:
        theme_key = "neon"
    if any(k in p for k in ("加厚", "全开", "强烈", "炸", "猛烈", "高能")):
        density = "full"
    elif any(k in p for k in ("轻柔", "安静", "稀疏", "极简", "慢燃")):
        density = "sparse"
    else:
        density = "balanced"
    return {"bpm": bpm, "theme_key": theme_key, "density": density, "prompt": p}


def _slug(title: str, seed: str) -> str:
    base = re.sub(r"[^a-zA-Z0-9\u4e00-\u9fff]+", "-", title).strip("-").lower()[:36]
    h = hashlib.sha1(seed.encode("utf-8")).hexdigest()[:6]
    return f"{base or 'song'}-{h}"


def make_theme(preset_key: str, title: str, prompt: str) -> ThemePack:
    cfg = dict(THEME_PRESETS[preset_key])
    cfg["title_text"] = title[:48]
    cfg["prompt"] = prompt
    return ThemePack(**cfg)


def build_project(analysis: AnalysisResult, title: str, prompt: str,
                  audio_ref: str, target_bpm: float | None = None) -> tuple[Project, ThemePack]:
    style = parse_style(prompt)
    bpm = target_bpm or style["bpm"] or analysis.bpm
    bpm = round(float(bpm), 2)
    theme = make_theme(style["theme_key"], title, prompt)
    pid = _slug(title, audio_ref + prompt)
    total = analysis.total_bars

    voices = [
        Voice(id=vid, name=name, kind="vocal" if synth is None else "synth",
              synth=synth, color_rgb=rgb, bus="master")
        for (vid, name, synth), rgb in zip(VOICE_DEFS, theme.row_rgb)
    ]
    sections = [Section(name=s["name"], start_bar=s["start_bar"], end_bar=s["end_bar"],
                        energy_db=s["energy_db"]) for s in analysis.sections]
    harmony = [ChordSlot(bar=c["bar"], name=c["name"], root=c["root"])
               for c in analysis.chords[:total]]
    while len(harmony) < total:
        harmony.append(ChordSlot(bar=len(harmony), name="C", root=48))

    patterns: list[Pattern] = []
    def add(pid_: str, voice: str, events: list[PatternEvent]) -> None:
        patterns.append(Pattern(id=pid_, voice=voice, events=events))

    add("kick_4x", "kick", [PatternEvent(step=s, velocity=0.9) for s in (0, 4, 8, 12)])
    add("kick_2x", "kick", [PatternEvent(step=s, velocity=0.7) for s in (0, 8)])
    add("hats_16", "hats", [PatternEvent(step=s, velocity=0.20 if s % 2 else 0.13) for s in range(16)])
    add("clap_24", "clap", [PatternEvent(step=s, velocity=0.32) for s in (4, 12)])
    add("fx_bar", "fx", [PatternEvent(step=0, velocity=0.8, duration_steps=4)])
    add("vocal_full", "vocal", [])

    # Chord-specific patterns keyed by bar index (analysis gives per-bar chords)
    for bar in range(total):
        root = harmony[bar].root or 48
        notes = [root, root + 3 if "m" in harmony[bar].name else root + 4,
                 root + 7, root + 10]
        add(f"bass_{bar}", "rolling_bass", [
            PatternEvent(step=s, midi=root + (12 if s in (4, 12) else 0),
                         velocity=0.45 if s % 2 else 0.65) for s in range(16)])
        add(f"glass_{bar}", "glass_bass", [
            PatternEvent(step=s, midi=root + off, velocity=vel)
            for s, (off, vel) in enumerate(zip(GLASS_PAT, [1.0, 0, .78, 0, .88, 0, .80, .74,
                                                           0, .86, 0, .76, .90, 0, .82, .72]))
            if off is not None])
        add(f"arp_{bar}", "arp", [
            PatternEvent(step=s, midi=notes[s % 4] + 12, velocity=0.5) for s in range(16)])
        add(f"lead_{bar}", "lead", [
            PatternEvent(step=0, midi=notes[2] + 12, velocity=0.6, duration_steps=4),
            PatternEvent(step=6, midi=notes[1] + 12, velocity=0.5, duration_steps=4),
            PatternEvent(step=12, midi=notes[3] + 12, velocity=0.55, duration_steps=4)])

    bars: list[BarSlot] = []
    for bar in range(total):
        sec = next((s["name"] for s in analysis.sections if s["start_bar"] <= bar < s["end_bar"]), "main")
        dense = style["density"] == "full" or (style["density"] == "balanced" and sec in ("main", "A", "B", "C", "drop"))
        pats = {"rolling_bass": f"bass_{bar}", "glass_bass": f"glass_{bar}",
                "arp": f"arp_{bar}", "lead": f"lead_{bar}", "vocal": "vocal_full"}
        if dense:
            pats.update({"kick": "kick_4x", "hats": "hats_16", "clap": "clap_24"})
        elif sec in ("intro", "break", "outro"):
            pats["kick"] = "kick_2x"
        if bar in (0, total // 3, (total * 2) // 3):
            pats["fx"] = "fx_bar"
        bars.append(BarSlot(bar=bar, patterns=pats))

    effects = [
        EffectCue(bar=s["start_bar"], kind="palette", intensity=0.8,
                  params={"section": s["name"], "color": theme.palette.get("gold", "#e6c27c")})
        for s in analysis.sections
    ] + [
        EffectCue(bar=s["start_bar"], kind="bloom", intensity=1.0, params={"section": s["name"]})
        for s in analysis.sections if s["name"] in ("main", "drop", "A")
    ]

    project = Project(
        meta=ProjectMeta(
            project_id=pid, title=title, artist=None,
            original_bpm=analysis.bpm, target_bpm=bpm,
            beats_per_bar=4, steps_per_bar=16, total_bars=total,
            beat0_offset=analysis.beat0_offset, key=analysis.key,
            source_audio_ref=audio_ref,
        ),
        sections=sections, harmony=harmony, voices=voices,
        arrangement=Arrangement(patterns=patterns, bars=bars),
        theme_id=theme.theme_id, effects=effects,
        analysis_summary={
            "origin": "server deterministic analyzer",
            "style_prompt": prompt, "style": style,
            "duration_s": analysis.duration, "bar_duration_s": analysis.bar_duration,
            "vocal_stem": "approx mid/side + bandpass + harmonic",
        },
    )
    return project, theme
