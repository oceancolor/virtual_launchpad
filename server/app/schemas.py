"""Versioned data contracts for Virtual Launchpad (schema v1).

All musical positions are stored in bar/step units so that target_bpm can
change without re-analyzing audio or rewriting arrangement data.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal
from pydantic import BaseModel, Field, model_validator


SCHEMA_VERSION = "1.0"


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ProjectMeta(BaseModel):
    schema_version: str = SCHEMA_VERSION
    project_id: str
    title: str
    artist: str | None = None
    original_bpm: float = Field(gt=0)
    target_bpm: float = Field(gt=0)
    beats_per_bar: int = 4
    steps_per_bar: int = 16
    total_bars: int = Field(gt=0)
    beat0_offset: float = 0.0
    key: str | None = None
    source_audio_ref: str | None = None  # server-side only, stripped on export
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)

    @property
    def tempo_ratio(self) -> float:
        return self.target_bpm / self.original_bpm


class Section(BaseModel):
    name: str
    start_bar: int = Field(ge=0)
    end_bar: int = Field(gt=0)  # exclusive
    energy_db: float | None = None
    color: str | None = None

    @model_validator(mode="after")
    def _check_order(self) -> "Section":
        if self.end_bar <= self.start_bar:
            raise ValueError("end_bar must be greater than start_bar")
        return self


class ChordSlot(BaseModel):
    bar: int = Field(ge=0)
    name: str
    root: int | None = None  # MIDI note number
    voicing: list[int] = Field(default_factory=list)


class Voice(BaseModel):
    id: str
    name: str
    kind: Literal["synth", "vocal"] = "synth"
    synth: str | None = None  # kick | rolling_bass | glass_bass | arp | hats | clap | bell | fx
    color_rgb: str | None = None  # "r,g,b"
    bus: str | None = None
    stem_file: str | None = None  # relative path under data/stems for vocal kind


class PatternEvent(BaseModel):
    step: int = Field(ge=0, le=15)
    midi: int | None = None
    velocity: float = Field(default=1.0, ge=0.0, le=1.0)
    duration_steps: int = Field(default=1, ge=1, le=16)


class Pattern(BaseModel):
    id: str
    voice: str
    events: list[PatternEvent] = Field(default_factory=list)


class BarSlot(BaseModel):
    bar: int = Field(ge=0)
    patterns: dict[str, str] = Field(default_factory=dict)  # voice_id -> pattern_id
    overrides: list[tuple[str, PatternEvent]] = Field(default_factory=list)


class Arrangement(BaseModel):
    patterns: list[Pattern] = Field(default_factory=list)
    bars: list[BarSlot] = Field(default_factory=list)


class EffectCue(BaseModel):
    """Stage cue shared by browser light effects and future OSC/DMX/WebSocket."""
    bar: int = Field(ge=0)
    step: int = Field(default=0, ge=0, le=15)
    kind: Literal["palette", "bloom", "scan", "sparkle", "strobe", "laser"] = "bloom"
    intensity: float = Field(default=1.0, ge=0.0, le=1.0)
    params: dict = Field(default_factory=dict)


class Project(BaseModel):
    meta: ProjectMeta
    sections: list[Section] = Field(default_factory=list)
    harmony: list[ChordSlot] = Field(default_factory=list)
    voices: list[Voice] = Field(default_factory=list)
    arrangement: Arrangement = Field(default_factory=Arrangement)
    theme_id: str | None = None
    effects: list[EffectCue] = Field(default_factory=list)
    analysis_summary: dict | None = None  # server-produced features, stripped on export

    @model_validator(mode="after")
    def _check_bars(self) -> "Project":
        total = self.meta.total_bars
        for s in self.sections:
            if s.end_bar > total:
                raise ValueError(f"section {s.name} exceeds total_bars={total}")
        for c in self.harmony:
            if c.bar >= total:
                raise ValueError(f"chord bar {c.bar} exceeds total_bars={total}")
        for b in self.arrangement.bars:
            if b.bar >= total:
                raise ValueError(f"arrangement bar {b.bar} exceeds total_bars={total}")
        return self


class ThemePack(BaseModel):
    theme_id: str
    name: str
    palette: dict[str, str] = Field(default_factory=dict)
    row_rgb: list[str] = Field(default_factory=list)
    title_font: str | None = None
    title_text: str | None = None
    background_ref: str | None = None
    light_fx: dict = Field(default_factory=dict)
    prompt: str | None = None  # AI generation prompt, server-side only


class BundleManifest(BaseModel):
    bundle_id: str
    project_id: str
    theme_id: str | None = None
    target_bpm: float
    total_bars: int
    files: dict[str, str] = Field(default_factory=dict)  # relpath -> sha256
    created_at: datetime = Field(default_factory=utcnow)
