"""AI-assisted theme pack generation (hy4.1-flash spec + hunyuan-image-3.5 art).

Falls back to the deterministic preset theme when keys are absent.
"""
from __future__ import annotations

import base64
import json
import re
from pathlib import Path

import httpx

from .ai_agent import call_llm, llm_available, _extract_json
from .arrange import make_theme, parse_style
from .config import settings
from .schemas import ThemePack


def image_available() -> bool:
    return bool(settings.hunyuan_image_api_key and settings.hunyuan_image_base_url)


async def generate_theme(project_id: str, title: str, style: str) -> dict:
    style_info = parse_style(style)
    base = make_theme(style_info["theme_key"], title, style)

    spec = {}
    if llm_available():
        system = ("你是视觉主题设计助手。只输出 JSON，字段：name、palette(颜色名->#RRGGBB)、"
                  "title_text、prompt(用于图像生成的英文提示词)、bloom_colors(3个十六进制色数组)。")
        user = f"曲名: {title}\n风格描述: {style}\n请设计一套现场演奏台主题配色与背景提示词。"
        try:
            spec = _extract_json(await call_llm(system, user, max_tokens=800))
        except Exception:
            spec = {}
    if spec:
        palette = {**base.palette, **{k: v for k, v in spec.get("palette", {}).items()
                                     if isinstance(v, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", v)}}
        fx = dict(base.light_fx)
        if isinstance(spec.get("bloom_colors"), list) and spec["bloom_colors"]:
            fx["bloom_colors"] = spec["bloom_colors"][:3]
        base = ThemePack(
            theme_id=f"{project_id}-ai",
            name=spec.get("name") or base.name,
            palette=palette,
            row_rgb=base.row_rgb,
            title_font=base.title_font,
            title_text=spec.get("title_text") or base.title_text,
            background_ref=base.background_ref,
            light_fx=fx,
            prompt=spec.get("prompt") or style,
        )
    else:
        base = ThemePack(**{**base.model_dump(), "theme_id": f"{project_id}-preset"})

    image_file = None
    if image_available() and base.prompt:
        url = settings.hunyuan_image_base_url.rstrip("/")
        headers = {"Authorization": f"Bearer {settings.hunyuan_image_api_key}",
                   "Content-Type": "application/json"}
        payload = {"model": settings.hunyuan_image_model, "prompt": base.prompt,
                   "size": "1024x1024", "n": 1}
        try:
            async with httpx.AsyncClient(timeout=120) as client:
                r = await client.post(url, headers=headers, json=payload)
                r.raise_for_status()
                data = r.json()
            item = (data.get("data") or [{}])[0]
            b64 = item.get("b64_json")
            if b64:
                assets = settings.themes_dir / "assets"
                assets.mkdir(parents=True, exist_ok=True)
                image_file = assets / f"{base.theme_id}.png"
                image_file.write_bytes(base64.b64decode(b64))
                base.background_ref = f"assets/{image_file.name}"
            elif item.get("url"):
                base.background_ref = item["url"]
        except Exception:
            image_file = None

    (settings.themes_dir / f"{base.theme_id}.theme.json").write_text(
        json.dumps(base.model_dump(mode="json"), ensure_ascii=False, indent=2), encoding="utf-8")
    return {
        "mode": "ai" if (llm_available() or image_available()) else "deterministic",
        "theme": base,
        "image_generated": bool(image_file),
        "llm_configured": llm_available(),
        "image_configured": image_available(),
    }
