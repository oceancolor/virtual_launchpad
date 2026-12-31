"""Virtual Launchpad server (FastAPI).

Audio analysis, deterministic/AI arrangement, theme generation and bundle
compilation all run here; secrets stay in server-side environment variables.
"""
from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path
import httpx
from fastapi import Depends, FastAPI, File, Form, HTTPException, Header, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from .ai_agent import arrange_with_llm
from .analyzer import analyze_file
from .arrange import build_project
from .compiler import compile_bundle
from .cue_transports import DMX_CHANNEL_MAP, send_cue_outside, stream_cues
from .cues import PROTOCOL as CUE_PROTOCOL, build_cue_timeline
from .theme_ai import generate_theme
from .config import ROOT, settings
from .schemas import Project, ThemePack
from .seed import write_seed

app = FastAPI(title="Virtual Launchpad Server", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

SEED_ID = "christmas-merry-135"
WORKSPACE = Path(os.environ.get("VLP_WORKSPACE") or settings.workspace_dir)
LIVE_PAGES = {
    "christmas": WORKSPACE / "christmas-live-virtual-launchpad.html",
    "shimokawa": WORKSPACE / "shimokawa-live-stage.html",
}


def require_token(x_vlp_token: str | None = Header(default=None)) -> None:
    if settings.api_token and x_vlp_token != settings.api_token:
        raise HTTPException(status_code=401, detail="invalid token")


def _project_path(project_id: str):
    if "/" in project_id or "\\" in project_id or ".." in project_id:
        raise HTTPException(status_code=400, detail="invalid project_id")
    return settings.projects_dir / f"{project_id}.project.json"


@app.on_event("startup")
def _startup() -> None:
    for pid in (SEED_ID, "shimokawa-island"):
        if not _project_path(pid).exists():
            write_seed(project_id=pid)


@app.get("/")
def studio() -> FileResponse:
    return FileResponse(ROOT / "app" / "static" / "index.html")


@app.get("/live/{song}")
def live_page(song: str) -> FileResponse:
    p = LIVE_PAGES.get(song)
    if not p or not p.exists():
        raise HTTPException(status_code=404, detail="live page not found")
    return FileResponse(p)


@app.get("/health")
def health() -> dict:
    return {
        "ok": True,
        "phase": "P0",
        "llm_model": settings.hy_model,
        "image_model": settings.hunyuan_image_model,
        "llm_configured": bool(settings.hy_api_key),
        "image_configured": bool(settings.hunyuan_image_api_key),
    }


@app.get("/api/v1/projects")
def list_projects(_=Depends(require_token)) -> list[dict]:
    out = []
    for p in sorted(settings.projects_dir.glob("*.project.json")):
        data = json.loads(p.read_text(encoding="utf-8"))
        out.append({"project_id": data["meta"]["project_id"],
                    "title": data["meta"]["title"],
                    "target_bpm": data["meta"]["target_bpm"],
                    "total_bars": data["meta"]["total_bars"]})
    return out


@app.get("/api/v1/projects/{project_id}")
def get_project(project_id: str, _=Depends(require_token)) -> Project:
    p = _project_path(project_id)
    if not p.exists():
        raise HTTPException(status_code=404, detail="project not found")
    return Project.model_validate_json(p.read_text(encoding="utf-8"))


@app.put("/api/v1/projects/{project_id}")
def put_project(project_id: str, project: Project, _=Depends(require_token)) -> dict:
    if project.meta.project_id != project_id:
        raise HTTPException(status_code=400, detail="project_id mismatch")
    p = _project_path(project_id)
    p.write_text(json.dumps(project.model_dump(mode="json"), ensure_ascii=False, indent=2), encoding="utf-8")
    return {"saved": project_id, "total_bars": project.meta.total_bars}


@app.get("/api/v1/themes/{theme_id}")
def get_theme(theme_id: str, _=Depends(require_token)) -> ThemePack:
    if "/" in theme_id or "\\" in theme_id or ".." in theme_id:
        raise HTTPException(status_code=400, detail="invalid theme_id")
    p = settings.themes_dir / f"{theme_id}.theme.json"
    if not p.exists():
        raise HTTPException(status_code=404, detail="theme not found")
    return ThemePack.model_validate_json(p.read_text(encoding="utf-8"))


def _import_audio(path: Path, title: str, style: str, target_bpm: float | None) -> dict:
    try:
        analysis = analyze_file(str(path), target_bpm=target_bpm)
    except Exception as e:
        raise HTTPException(status_code=422, detail=f"audio decode/analysis failed: {e}")
    project, theme = build_project(analysis, title, style, str(path), target_bpm=target_bpm)
    (settings.projects_dir / f"{project.meta.project_id}.project.json").write_text(
        json.dumps(project.model_dump(mode="json"), ensure_ascii=False, indent=2), encoding="utf-8")
    (settings.themes_dir / f"{theme.theme_id}.theme.json").write_text(
        json.dumps(theme.model_dump(mode="json"), ensure_ascii=False, indent=2), encoding="utf-8")
    (settings.stems_dir / f"{project.meta.project_id}.wav").write_bytes(analysis.vocal_wav)
    return {
        "project_id": project.meta.project_id,
        "title": project.meta.title,
        "original_bpm": analysis.bpm,
        "target_bpm": project.meta.target_bpm,
        "total_bars": project.meta.total_bars,
        "key": analysis.key,
        "sections": project.sections,
        "theme_id": theme.theme_id,
        "analysis_summary": project.analysis_summary,
    }


@app.post("/api/v1/projects/import")
async def import_project(
    file: UploadFile | None = File(default=None),
    url: str | None = Form(default=None),
    style: str = Form(default=""),
    title: str | None = Form(default=None),
    target_bpm: float | None = Form(default=None),
    _=Depends(require_token),
) -> dict:
    if not file and not url:
        raise HTTPException(status_code=400, detail="provide file or url")
    if file and url:
        raise HTTPException(status_code=400, detail="provide either file or url")
    stem = Path(title or file.filename or url or "song").stem[:60]
    ext = Path(file.filename).suffix.lower() if file else ".mp3"
    if ext not in (".mp3", ".wav", ".ogg", ".flac", ".m4a", ".aiff"):
        raise HTTPException(status_code=400, detail=f"unsupported audio extension: {ext}")
    dest = settings.uploads_dir / f"tmp_{abs(hash((stem, style, str(url))))}{ext}"
    try:
        if file:
            dest.write_bytes(await file.read())
        else:
            if not url.startswith(("http://", "https://")):
                raise HTTPException(status_code=400, detail="invalid url")
            async with httpx.AsyncClient(timeout=60, follow_redirects=True) as client:
                r = await client.get(url)
                r.raise_for_status()
                dest.write_bytes(r.content)
        return _import_audio(dest, stem, style, target_bpm)
    finally:
        if dest.exists():
            dest.unlink()


@app.post("/api/v1/projects/{project_id}/export")
def export_project(project_id: str, _=Depends(require_token)) -> dict:
    p = _project_path(project_id)
    if not p.exists():
        raise HTTPException(status_code=404, detail="project not found")
    project = Project.model_validate_json(p.read_text(encoding="utf-8"))
    tp = settings.themes_dir / f"{project.theme_id or 'neon-pulse'}.theme.json"
    if not tp.exists():
        raise HTTPException(status_code=404, detail="theme not found")
    theme = ThemePack.model_validate_json(tp.read_text(encoding="utf-8"))
    return compile_bundle(project, theme)


@app.get("/api/v1/bundles/{filename}")
def download_bundle(filename: str, _=Depends(require_token)) -> FileResponse:
    if "/" in filename or "\\" in filename or ".." in filename or not re.fullmatch(r"[A-Za-z0-9_.\-\u4e00-\u9fff]+", filename):
        raise HTTPException(status_code=400, detail="invalid filename")
    p = settings.bundles_dir / filename
    if not p.exists():
        raise HTTPException(status_code=404, detail="bundle not found")
    return FileResponse(p, media_type="application/zip" if filename.endswith(".zip") else "text/html")


@app.post("/api/v1/projects/{project_id}/arrange")
async def arrange_project(project_id: str, style: str = Form(default=""), _=Depends(require_token)) -> dict:
    p = _project_path(project_id)
    if not p.exists():
        raise HTTPException(status_code=404, detail="project not found")
    project = Project.model_validate_json(p.read_text(encoding="utf-8"))
    result = await arrange_with_llm(project, style)
    updated = result.pop("project", project)
    # keep a snapshot before overwriting
    versions = settings.projects_dir / "versions" / project_id
    versions.mkdir(parents=True, exist_ok=True)
    (versions / f"{int(time.time() * 1000)}.json").write_text(
        p.read_text(encoding="utf-8"), encoding="utf-8")
    p.write_text(json.dumps(updated.model_dump(mode="json"), ensure_ascii=False, indent=2), encoding="utf-8")
    return {"project_id": project_id, "target_bpm": updated.meta.target_bpm, **result}


@app.post("/api/v1/themes/generate")
async def generate_project_theme(project_id: str = Form(...), style: str = Form(default=""),
                                 _=Depends(require_token)) -> dict:
    p = _project_path(project_id)
    if not p.exists():
        raise HTTPException(status_code=404, detail="project not found")
    project = Project.model_validate_json(p.read_text(encoding="utf-8"))
    result = await generate_theme(project_id, project.meta.title, style or project.meta.title)
    theme = result["theme"]
    project.theme_id = theme.theme_id
    p.write_text(json.dumps(project.model_dump(mode="json"), ensure_ascii=False, indent=2), encoding="utf-8")
    return {"project_id": project_id, **result}


@app.get("/api/v1/projects/{project_id}/cues")
def project_cues(project_id: str, _=Depends(require_token)) -> dict:
    p = _project_path(project_id)
    if not p.exists():
        raise HTTPException(status_code=404, detail="project not found")
    return build_cue_timeline(Project.model_validate_json(p.read_text(encoding="utf-8")))


@app.get("/api/v1/cues/protocol")
def cue_protocol(_=Depends(require_token)) -> dict:
    return {**CUE_PROTOCOL, "dmx_channel_map": DMX_CHANNEL_MAP,
            "outputs": {"osc": bool(settings.osc_host), "artnet": bool(settings.dmx_host),
                        "osc_target": f"{settings.osc_host}:{settings.osc_port}" if settings.osc_host else None,
                        "artnet_target": f"{settings.dmx_host}:{settings.dmx_port}" if settings.dmx_host else None}}


@app.post("/api/v1/projects/{project_id}/cues/send")
def send_project_cues(project_id: str, bar: int = Form(default=0), _=Depends(require_token)) -> dict:
    p = _project_path(project_id)
    if not p.exists():
        raise HTTPException(status_code=404, detail="project not found")
    timeline = build_cue_timeline(Project.model_validate_json(p.read_text(encoding="utf-8")))
    matched = [c for c in timeline["cues"] if c["bar"] == bar]
    if not matched:
        raise HTTPException(status_code=404, detail="no cue at bar")
    return {"results": [send_cue_outside(c, i) for i, c in enumerate(matched)], "bar": bar}


@app.websocket("/ws/cues/{project_id}")
async def ws_cues(websocket: WebSocket, project_id: str, start_bar: int = 0, speed: float = 1.0) -> None:
    p = _project_path(project_id)
    if not p.exists():
        await websocket.close(code=1008)
        return
    await websocket.accept()
    try:
        await stream_cues(Project.model_validate_json(p.read_text(encoding="utf-8")),
                          websocket, start_bar=start_bar, speed=speed)
    except WebSocketDisconnect:
        pass


@app.get("/live/project/{project_id}")
def preview_compiled_live(project_id: str) -> FileResponse:
    p = settings.bundles_dir / f"{project_id}-live.html"
    if not p.exists():
        raise HTTPException(status_code=404, detail="compile first via /api/v1/projects/{id}/export")
    return FileResponse(p)
