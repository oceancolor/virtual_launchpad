"""Build the Christmas seed project from the deterministic synthesis constants.

Parses only literal constants from make_christmas.py (no synthesis is executed),
so the seed project stays in sync with the existing 81-bar arrangement.
"""
from __future__ import annotations

import ast
import json
import os
from pathlib import Path

from .config import REPO_ROOT, settings
from .schemas import (
    Arrangement, BarSlot, ChordSlot, EffectCue, Pattern, PatternEvent,
    Project, ProjectMeta, Section, Voice,
)

WORKSPACE = Path(os.environ.get("VLP_WORKSPACE") or settings.workspace_dir or REPO_ROOT)
MAKE_CHRISTMAS = WORKSPACE / "make_christmas.py"
SHIMOKAWA_OGG = Path(os.environ["VLP_SHIMOKAWA_OGG"]) if os.environ.get("VLP_SHIMOKAWA_OGG") else (
    settings.shimokawa_ogg or (Path.home() / "Music" / "★﹌BENJAMIN - Shimokawa island_L.ogg")
)

ROW_RGB = [
    "200,52,64", "44,150,112", "96,206,168", "205,74,88",
    "66,168,132", "214,92,84", "238,201,112", "150,40,52", "215,225,235",
]
VOICE_DEFS = [
    ("kick", "底鼓", "kick"),
    ("rolling_bass", "滚动低音", "rolling_bass"),
    ("glass_bass", "晶莹贝斯", "glass_bass"),
    ("arp", "琶音", "arp"),
    ("hats", "镲组", "hats"),
    ("clap", "拍手", "clap"),
    ("bell", "铃铛旋律", "bell"),
    ("fx", "FX 打击点", "fx"),
    ("vocal", "人声", None),
]
SECTIONS = [
    ("intro", 0, 8, -22.5, "#8f2234"),
    ("build", 8, 24, -18.0, "#d39a33"),
    ("main", 24, 48, -17.2, "#e6c27c"),
    ("break", 48, 60, -21.8, "#123a2c"),
    ("drop", 60, 75, -15.1, "#d85560"),
    ("outro", 75, 81, -23.6, "#a6947c"),
]
GLASS_PAT = [0, None, 12, None, 7, None, 12, 10, None, 12, None, 14, 12, None, 7, 10]
GLASS_VEL = [1.0, 0, .78, 0, .88, 0, .80, .74, 0, .86, 0, .76, .90, 0, .82, .72]


def _load_constants() -> tuple[float, list, list]:
    if not MAKE_CHRISTMAS.exists():
        return 135.0, [("G", [55, 59, 62, 67], 43), ("C", [48, 52, 55, 60], 48),
                       ("A7", [57, 61, 64, 67], 45), ("D7", [50, 54, 57, 60], 50),
                       ("B7", [47, 51, 54, 57], 47), ("Em", [52, 55, 59, 64], 52),
                       ("D7", [50, 54, 57, 60], 50), ("G", [55, 59, 62, 67], 43)], []
    tree = ast.parse(MAKE_CHRISTMAS.read_text(encoding="utf-8"))
    consts = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
            if name in ("BPM", "CHORDS", "MEL"):
                try:
                    consts[name] = ast.literal_eval(node.value)
                except ValueError:
                    pass
    return float(consts["BPM"]), consts["CHORDS"], consts["MEL"]


def section_of(bar: int) -> str:
    for name, b0, b1, *_ in SECTIONS:
        if b0 <= bar < b1:
            return name
    return "outro"


def build_seed_project() -> Project:
    bpm, chords, mel = _load_constants()
    total_bars = 81
    voices = [
        Voice(id=vid, name=name, kind="vocal" if synth is None else "synth",
              synth=synth, color_rgb=rgb, bus="master")
        for (vid, name, synth), rgb in zip(VOICE_DEFS, ROW_RGB)
    ]
    harmony = []
    for bar in range(total_bars):
        cname, notes, bass = chords[bar % 8]
        harmony.append(ChordSlot(bar=bar, name=cname, root=bass, voicing=notes))

    patterns: list[Pattern] = []
    def add_pattern(pid: str, voice: str, events: list[PatternEvent]) -> None:
        patterns.append(Pattern(id=pid, voice=voice, events=events))

    add_pattern("kick_4x", "kick", [PatternEvent(step=s, velocity=0.9) for s in (0, 4, 8, 12)])
    add_pattern("kick_2x", "kick", [PatternEvent(step=s, velocity=0.7) for s in (0, 8)])
    add_pattern("hats_16", "hats", [PatternEvent(step=s, velocity=0.20 if s % 2 else 0.13) for s in range(16)])
    add_pattern("clap_24", "clap", [PatternEvent(step=s, velocity=0.32) for s in (4, 12)])
    add_pattern("fx_bar", "fx", [PatternEvent(step=0, velocity=0.8, duration_steps=4)])

    for idx, (_, notes, bass) in enumerate(chords):
        add_pattern(f"bass_{idx}", "rolling_bass", [
            PatternEvent(step=s, midi=bass + (12 if s in (4, 12) else 0),
                         velocity=0.45 if s % 2 else 0.65)
            for s in range(16)
        ])
        add_pattern(f"glass_{idx}", "glass_bass", [
            PatternEvent(step=s, midi=bass + off, velocity=vel)
            for s, (off, vel) in enumerate(zip(GLASS_PAT, GLASS_VEL)) if off is not None
        ])
        add_pattern(f"arp_{idx}", "arp", [
            PatternEvent(step=s, midi=notes[s % len(notes)] + (12 if s >= 8 else 0),
                         velocity=0.55)
            for s in range(16)
        ])
        bell_events = [
            PatternEvent(step=step, midi=midi, velocity=0.7, duration_steps=dsteps)
            for (mb, step, midi, dsteps) in mel if mb == idx
        ]
        add_pattern(f"bell_{idx}", "bell", bell_events)

    bars: list[BarSlot] = []
    for bar in range(total_bars):
        idx = bar % 8
        sec = section_of(bar)
        pats = {
            "rolling_bass": f"bass_{idx}",
            "glass_bass": f"glass_{idx}",
            "arp": f"arp_{idx}",
            "bell": f"bell_{idx}",
        }
        if sec in ("build", "main", "drop"):
            pats["kick"] = "kick_4x"
            pats["hats"] = "hats_16"
            pats["clap"] = "clap_24"
        elif sec == "break":
            pats["kick"] = "kick_2x"
        elif sec == "intro":
            pats["hats"] = "hats_16" if bar >= 4 else "kick_2x"
        elif sec == "outro":
            pats["kick"] = "kick_2x"
        if bar in (0, 24, 48, 60):
            pats["fx"] = "fx_bar"
        bars.append(BarSlot(bar=bar, patterns=pats))

    effects = [
        EffectCue(bar=b0, kind="palette", intensity=0.8, params={"section": name, "color": color})
        for name, b0, _, _, color in SECTIONS
    ] + [
        EffectCue(bar=b0, kind="bloom", intensity=1.0, params={"section": name})
        for name, b0, *_ in SECTIONS if name in ("main", "drop")
    ]

    return Project(
        meta=ProjectMeta(
            project_id="christmas-merry-135",
            title="We Wish You a Merry Christmas",
            artist="Traditional / arranged by Benjamin",
            original_bpm=bpm,
            target_bpm=bpm,
            beats_per_bar=4,
            steps_per_bar=16,
            total_bars=total_bars,
            key="G major",
        ),
        sections=[Section(name=n, start_bar=b0, end_bar=b1, energy_db=db, color=c)
                  for n, b0, b1, db, c in SECTIONS],
        harmony=harmony,
        voices=voices,
        arrangement=Arrangement(patterns=patterns, bars=bars),
        theme_id="christmas-foil",
        effects=effects,
        analysis_summary={"origin": "seeded from make_christmas.py", "source": "public domain carol"},
    )


SHIMOKAWA_CHORDS = [
    ("Ab",  [56, 60, 63, 68], 32),
    ("Ab",  [56, 60, 63, 68], 32),
    ("Cm7", [48, 55, 58, 63], 36),
    ("Cm7", [48, 55, 58, 63], 36),
    ("Fm7", [53, 56, 60, 63], 41),
    ("Fm7", [53, 56, 60, 63], 41),
    ("Cm7", [48, 55, 58, 63], 36),
    ("Cm7", [48, 55, 58, 63], 36),
]
SHIMOKAWA_SECTIONS = [
    ("intro", 0, 8, -21.0, "#2b6f8a"),
    ("A", 8, 24, -13.0, "#3fa7a0"),
    ("transition", 24, 33, -15.0, "#d39a33"),
    ("B", 33, 48, -12.0, "#7bc8c0"),
    ("break", 48, 60, -27.0, "#1b3a5c"),
    ("C", 60, 76, -11.0, "#e6c27c"),
    ("outro", 76, 81, -25.0, "#2b6f8a"),
]
SHIMOKAWA_ROW_RGB = [
    "210,64,82", "52,164,158", "96,140,210", "224,168,72",
    "70,196,180", "220,104,96", "180,130,225", "150,60,72", "226,232,240",
]
SHIMOKAWA_VOICES = [
    ("kick", "底鼓", "kick"),
    ("rolling_bass", "滚动低音", "rolling_bass"),
    ("supersaw_pad", "超锯 Pad", "supersaw_pad"),
    ("arp", "琶音", "arp"),
    ("hats", "镲组", "hats"),
    ("clap", "拍手", "clap"),
    ("lead", "主旋律", "bell"),
    ("fx", "FX 打击点", "fx"),
    ("vocal", "人声", None),
]


def build_shimokawa_project() -> Project:
    """81-bar Shimokawa island project: original 90.06 BPM, target 135 BPM."""
    total_bars = 81
    voices = [
        Voice(id=vid, name=name, kind="vocal" if synth is None else "synth",
              synth=synth, color_rgb=rgb, bus="master")
        for (vid, name, synth), rgb in zip(SHIMOKAWA_VOICES, SHIMOKAWA_ROW_RGB)
    ]
    harmony = []
    for bar in range(total_bars):
        cname, notes, root = SHIMOKAWA_CHORDS[bar % 8]
        harmony.append(ChordSlot(bar=bar, name=cname, root=root, voicing=notes))

    patterns: list[Pattern] = []
    def add(pid: str, voice: str, events: list[PatternEvent]) -> None:
        patterns.append(Pattern(id=pid, voice=voice, events=events))

    add("kick_4x", "kick", [PatternEvent(step=s, velocity=0.9) for s in (0, 4, 8, 12)])
    add("kick_2x", "kick", [PatternEvent(step=s, velocity=0.7) for s in (0, 8)])
    add("hats_16", "hats", [PatternEvent(step=s, velocity=0.20 if s % 2 else 0.13) for s in range(16)])
    add("clap_24", "clap", [PatternEvent(step=s, velocity=0.32) for s in (4, 12)])
    add("fx_bar", "fx", [PatternEvent(step=0, velocity=0.8, duration_steps=4)])
    add("vocal_full", "vocal", [])  # stem playback marker; quantized per bar by runtime

    for idx, (_, notes, root) in enumerate(SHIMOKAWA_CHORDS):
        add(f"s_bass_{idx}", "rolling_bass", [
            PatternEvent(step=s, midi=root + (12 if s in (4, 12) else 0),
                         velocity=0.45 if s % 2 else 0.65)
            for s in range(16)
        ])
        add(f"s_pad_{idx}", "supersaw_pad", [
            PatternEvent(step=0, midi=m, velocity=0.35, duration_steps=16) for m in notes
        ])
        add(f"s_arp_{idx}", "arp", [
            PatternEvent(step=s, midi=notes[s % len(notes)] + 12, velocity=0.5)
            for s in range(16)
        ])
        add(f"s_lead_{idx}", "lead", [
            PatternEvent(step=0, midi=notes[2] + 12, velocity=0.6, duration_steps=4),
            PatternEvent(step=6, midi=notes[1] + 12, velocity=0.5, duration_steps=4),
            PatternEvent(step=12, midi=notes[3] + 12, velocity=0.55, duration_steps=4),
        ])

    def sec_of(bar: int) -> str:
        for name, b0, b1, *_ in SHIMOKAWA_SECTIONS:
            if b0 <= bar < b1:
                return name
        return "outro"

    bars: list[BarSlot] = []
    for bar in range(total_bars):
        idx = bar % 8
        sec = sec_of(bar)
        pats = {
            "rolling_bass": f"s_bass_{idx}",
            "supersaw_pad": f"s_pad_{idx}",
            "arp": f"s_arp_{idx}",
            "lead": f"s_lead_{idx}",
            "vocal": "vocal_full",  # resolved by the vocal stem player, quantized per bar
        }
        if sec in ("A", "B", "C", "transition"):
            pats["kick"] = "kick_4x"
            pats["hats"] = "hats_16"
            pats["clap"] = "clap_24"
        elif sec == "break":
            pats["kick"] = "kick_2x"
            pats["supersaw_pad"] = f"s_pad_{idx}"
        elif sec == "intro":
            pats["hats"] = "hats_16" if bar >= 4 else "kick_2x"
        elif sec == "outro":
            pats["kick"] = "kick_2x"
        if bar in (0, 33, 48, 60):
            pats["fx"] = "fx_bar"
        bars.append(BarSlot(bar=bar, patterns=pats))

    effects = [
        EffectCue(bar=b0, kind="palette", intensity=0.8, params={"section": name, "color": color})
        for name, b0, _, _, color in SHIMOKAWA_SECTIONS
    ] + [
        EffectCue(bar=b0, kind="bloom", intensity=1.0, params={"section": name})
        for name, b0, *_ in SHIMOKAWA_SECTIONS if name in ("B", "C")
    ]

    return Project(
        meta=ProjectMeta(
            project_id="shimokawa-island",
            title="Shimokawa island",
            artist="★﹌BENJAMIN",
            original_bpm=90.06,
            target_bpm=135.0,
            beats_per_bar=4,
            steps_per_bar=16,
            total_bars=total_bars,
            beat0_offset=0.0,
            key="C minor / F major",
            source_audio_ref=str(SHIMOKAWA_OGG) if SHIMOKAWA_OGG.exists() else None,
        ),
        sections=[Section(name=n, start_bar=b0, end_bar=b1, energy_db=db, color=c)
                  for n, b0, b1, db, c in SHIMOKAWA_SECTIONS],
        harmony=harmony,
        voices=voices,
        arrangement=Arrangement(patterns=patterns, bars=bars),
        theme_id="shimokawa-island",
        effects=effects,
        analysis_summary={
            "origin": "seeded from live_stage_template.html + 原曲实测",
            "bpm_autocorr": 0.708,
            "source_duration_s": 216.02,
            "section_ranges": {n: [b0, b1] for n, b0, b1, *_ in SHIMOKAWA_SECTIONS},
        },
    )


def write_seed(path: Path | None = None, project_id: str = "christmas-merry-135") -> Path:
    from .config import settings
    target = path or (settings.projects_dir / f"{project_id}.project.json")
    project = build_seed_project() if project_id == "christmas-merry-135" else build_shimokawa_project()
    target.write_text(json.dumps(project.model_dump(mode="json"), ensure_ascii=False, indent=2), encoding="utf-8")
    return target


def write_all_seeds() -> list[Path]:
    return [write_seed(project_id=pid) for pid in ("christmas-merry-135", "shimokawa-island")]

