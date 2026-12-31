"""Real-time stage cue transports: WebSocket frames, OSC/UDP, Art-Net DMX/UDP.

All transports consume the same cue timeline from cues.build_cue_timeline.
Targets are opt-in via environment variables so nothing is sent by default.
"""
from __future__ import annotations

import asyncio
import json
import socket
import struct
import time
from typing import Any

from .config import settings
from .cues import build_cue_timeline
from .schemas import Project

DMX_CHANNEL_MAP = {
    1: "master intensity (0-255)",
    2: "bloom intensity (0-255)",
    3: "col scan speed (0-255)",
    4: "sparkle density (0-255)",
    5: "palette color R",
    6: "palette color G",
    7: "palette color B",
    8: "strobe / FX trigger (0 or 255)",
}


def _pad4(b: bytes) -> bytes:
    return b + b"\x00" * ((4 - len(b) % 4) % 4)


def osc_message(address: str, args: list[tuple[str, Any]]) -> bytes:
    """Build an OSC packet (no external dependency)."""
    addr = _pad4(address.encode("ascii"))
    tags = "," + "".join(t for t, _ in args)
    out = bytearray(addr + _pad4(tags.encode("ascii")))
    for t, v in args:
        if t == "i":
            out += struct.pack(">i", int(v))
        elif t == "f":
            out += struct.pack(">f", float(v))
        elif t == "s":
            out += _pad4(str(v).encode("utf-8"))
        else:
            raise ValueError(f"unsupported OSC tag {t}")
    return bytes(out)


def cue_to_osc(cue: dict) -> bytes:
    return osc_message("/vlp/cue", [
        ("i", cue["bar"]), ("i", cue["step"]),
        ("s", cue["kind"]), ("f", cue["intensity"]),
        ("s", json.dumps(cue.get("params", {}), ensure_ascii=False)),
    ])


def _hex_to_rgb(value: Any) -> tuple[int, int, int]:
    if isinstance(value, str) and value.startswith("#") and len(value) == 7:
        try:
            return tuple(int(value[i:i + 2], 16) for i in (1, 3, 5))
        except ValueError:
            pass
    return (230, 194, 124)


def cue_to_artnet(cue: dict, sequence: int = 0, universe: int = 0) -> bytes:
    """Build an ArtDMX UDP packet with 512 channels per DMX_CHANNEL_MAP."""
    data = bytearray(512)
    intensity = max(0, min(1, float(cue.get("intensity", 1.0))))
    data[0] = int(intensity * 255)
    data[1] = int(intensity * 255) if cue["kind"] == "bloom" else int(intensity * 128)
    data[2] = 128 if cue["kind"] == "palette" else 64
    data[3] = 36 if cue["kind"] == "sparkle" else 12
    rgb = _hex_to_rgb(cue.get("params", {}).get("color"))
    data[4], data[5], data[6] = rgb
    data[7] = 255 if cue["kind"] in ("strobe", "laser") else 0
    header = b"Art-Net\x00" + struct.pack("<H", 0x5000) + struct.pack(">H", 14)
    header += struct.pack("<BBH", sequence & 0xFF, 0, universe & 0x0FFF)
    header += struct.pack(">H", len(data))
    return header + bytes(data)


def _udp_send(host: str, port: int, payload: bytes) -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.sendto(payload, (host, port))


def send_cue_outside(cue: dict, sequence: int = 0) -> dict:
    """Send one cue to configured OSC/DMX targets; no-op when unset."""
    sent = []
    osc_host = settings.osc_host
    dmx_host = settings.dmx_host
    if osc_host:
        _udp_send(osc_host, settings.osc_port, cue_to_osc(cue))
        sent.append("osc")
    if dmx_host:
        _udp_send(dmx_host, settings.dmx_port, cue_to_artnet(cue, sequence))
        sent.append("artnet")
    return {"sent": sent, "cue": cue}


async def stream_cues(project: Project, websocket, start_bar: int = 0, speed: float = 1.0) -> None:
    """Stream cue frames over WebSocket, synchronized to the audio bar clock."""
    timeline = build_cue_timeline(project)
    t0 = time.monotonic()
    origin = start_bar * (4 * 60 / project.meta.target_bpm)
    seq = 0
    for cue in timeline["cues"]:
        if cue["time_s"] < origin:
            continue
        wait = (cue["time_s"] - origin) / max(0.1, speed)
        if wait > 0:
            await asyncio.sleep(wait)
        if websocket.client_state and str(websocket.client_state).endswith("DISCONNECTED"):
            break
        frame = {"type": "cue", "seq": seq, "time_s": cue["time_s"], **cue}
        await websocket.send_text(json.dumps(frame, ensure_ascii=False))
        send_cue_outside(cue, seq)
        seq += 1
    await websocket.send_text(json.dumps({"type": "end", "count": seq}, ensure_ascii=False))
