"""LLM-assisted arrangement agent (hy4.1-flash, OpenAI-compatible endpoint).

The LLM only emits a constrained JSON patch; deterministic code in
arrange.py applies it so timing and musical structure stay valid.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from typing import Literal

import httpx
from pydantic import BaseModel, Field

from .config import settings
from .schemas import Project


class ArrangementPatch(BaseModel):
    target_bpm: float | None = Field(default=None, ge=60, le=200)
    density_by_section: dict[str, Literal["sparse", "balanced", "full"]] = Field(default_factory=dict)
    fx_bars: list[int] = Field(default_factory=list)
    bloom_intensity: float | None = Field(default=None, ge=0, le=1.5)
    creative_brief: str = ""


def llm_available() -> bool:
    return bool(settings.hy_api_key and settings.hy_base_url)


def _extract_json(text: str) -> dict:
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.S)
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError("LLM response did not contain JSON")
    return json.loads(m.group(0))


async def call_llm(system: str, user: str, max_tokens: int = 1200) -> str:
    if not llm_available():
        raise RuntimeError("HY_API_KEY / HY_BASE_URL 未配置")
    url = settings.hy_base_url.rstrip("/") + "/chat/completions"
    headers = {"Authorization": f"Bearer {settings.hy_api_key}", "Content-Type": "application/json"}
    payload = {
        "model": settings.hy_model,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "temperature": 0.7,
        "max_tokens": max_tokens,
    }
    async with httpx.AsyncClient(timeout=90) as client:
        r = await client.post(url, headers=headers, json=payload)
        r.raise_for_status()
        data = r.json()
    return data["choices"][0]["message"]["content"]


def build_prompt(project: Project, style: str) -> tuple[str, str]:
    m = project.meta
    sections = [f"{s.name}:{s.start_bar}-{s.end_bar}({s.energy_db}dB)" for s in project.sections]
    chords = ",".join(dict.fromkeys(c.name for c in project.harmony))[:400]
    voices = ",".join(v.name for v in project.voices)
    system = (
        "你是电子舞曲现场编曲助手。只输出一个 JSON 对象，不要输出解释或 Markdown。"
        "字段限定：target_bpm(60-200 数字或 null)、density_by_section(段落名 -> sparse/balanced/full)、"
        "fx_bars(0..total_bars-1 的整数数组)、bloom_intensity(0-1.5 或 null)、creative_brief(简短中文说明)。"
    )
    user = (
        f"曲名: {m.title}\n原曲 BPM: {m.original_bpm}, 当前目标 BPM: {m.target_bpm}\n"
        f"调性: {m.key}, 总小节: {m.total_bars}\n段落: {'; '.join(sections)}\n"
        f"和弦集合: {chords}\n声部: {voices}\n用户风格要求: {style}\n"
        "请给出适合现场演奏的编曲调整 patch。"
    )
    return system, user


def apply_patch(project: Project, patch: ArrangementPatch) -> Project:
    if patch.target_bpm is not None:
        project.meta.target_bpm = patch.target_bpm
    total = project.meta.total_bars
    pat_map = {p.id: p for p in project.arrangement.patterns}
    for slot in project.arrangement.bars:
        sec = next((s.name for s in project.sections if s.start_bar <= slot.bar < s.end_bar), "main")
        density = patch.density_by_section.get(sec)
        if density == "full":
            slot.patterns["kick"] = "kick_4x"
            slot.patterns["hats"] = "hats_16"
            slot.patterns["clap"] = "clap_24"
        elif density == "sparse":
            slot.patterns["kick"] = "kick_2x"
            slot.patterns.pop("clap", None)
            slot.patterns.pop("hats", None)
        elif density == "balanced":
            slot.patterns["kick"] = "kick_4x"
            slot.patterns["hats"] = "hats_16"
            slot.patterns.pop("clap", None)
    if "fx_bar" in pat_map:
        for slot in project.arrangement.bars:
            slot.patterns.pop("fx", None)
        for bar in patch.fx_bars:
            if 0 <= bar < total:
                project.arrangement.bars[bar].patterns["fx"] = "fx_bar"
    if patch.bloom_intensity is not None:
        for cue in project.effects:
            if cue.kind == "bloom":
                cue.intensity = patch.bloom_intensity
    project.analysis_summary = project.analysis_summary or {}
    project.analysis_summary["ai_brief"] = patch.creative_brief
    project.analysis_summary["ai_patch"] = patch.model_dump(mode="json")
    project.analysis_summary["ai_updated_at"] = datetime.now(timezone.utc).isoformat()
    project.meta.updated_at = datetime.now(timezone.utc)
    return project


async def arrange_with_llm(project: Project, style: str) -> dict:
    if not llm_available():
        return {"mode": "deterministic", "applied": False,
                "reason": "HY_API_KEY / HY_BASE_URL 未配置，沿用确定性编排"}
    system, user = build_prompt(project, style)
    raw = await call_llm(system, user)
    patch = ArrangementPatch.model_validate(_extract_json(raw))
    updated = apply_patch(project, patch)
    return {"mode": "llm", "applied": True, "model": settings.hy_model,
            "patch": patch.model_dump(mode="json"), "project": updated}
