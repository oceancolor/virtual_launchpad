"""Stage cue timeline and reserved OSC / DMX / WebSocket protocol schema.

Cues are derived from Project.effects and synchronized to the same bar/step
clock as the audio engine, so a hardware controller can consume them offline.
"""
from __future__ import annotations

from .schemas import Project

PROTOCOL = {
    "version": "vlp-cues-v1",
    "clock": "bar/step @ target_bpm, origin = audio startT (bar 0, step 0)",
    "transports": {
        "browser": "built-in light effects (bloom, col scan, sparkles, palette)",
        "websocket": "/ws/cues/{project_id}: JSON cue frames {type:'cue', time_s, bar, step, kind, intensity, params}",
        "osc": "UDP /vlp/cue <bar:i> <step:i> <kind:s> <intensity:f> <params:s> (opt-in via VLP_OSC_HOST)",
        "dmx": "Art-Net UDP universe 0, 512 channels (opt-in via VLP_DMX_HOST)",
    },
}


def build_cue_timeline(project: Project) -> dict:
    bar_dur = 4 * 60 / project.meta.target_bpm
    step_dur = bar_dur / project.meta.steps_per_bar
    cues = []
    for cue in project.effects:
        cues.append({
            "bar": cue.bar,
            "step": cue.step,
            "time_s": round(cue.bar * bar_dur + cue.step * step_dur, 4),
            "kind": cue.kind,
            "intensity": cue.intensity,
            "params": cue.params,
        })
    cues.sort(key=lambda c: (c["time_s"], c["kind"]))
    return {
        "protocol": PROTOCOL,
        "project_id": project.meta.project_id,
        "target_bpm": project.meta.target_bpm,
        "total_bars": project.meta.total_bars,
        "duration_s": round(project.meta.total_bars * bar_dur, 3),
        "cues": cues,
    }
