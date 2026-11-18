#!/usr/bin/env python3
"""MCP Imágenes · generación local con ComfyUI (FLUX.1-schnell) dentro de Docker.

Sin APIs externas ni coste: el motor es el servicio ``comfyui`` del compose
(GPU del anfitrión). Los PNG caen en ``/data/imagenes`` (= ./datos/imagenes del
repo), accesibles al resto del stack por el volumen compartido.

Flujo: workflow JSON → POST /prompt → poll /history/{id} → fichero en output.

Tools: estado, generar, listar.
Gobierno recomendado: read → imagen_estado/imagen_listar · write → imagen_generar.
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mcp.server.fastmcp import FastMCP
from shared.tenant_ctx import tenant_tool

mcp = FastMCP("Imagenes", host=os.getenv("MCP_HOST", "0.0.0.0"),
              port=int(os.getenv("MCP_IMAGENES_PORT", "8131")))

COMFY = os.getenv("COMFYUI_URL", "http://comfyui:8188").rstrip("/")
IMAGEN_DIR = Path(os.getenv("IMAGEN_DIR", "/data/imagenes"))
CKPT = os.getenv("IMAGEN_CKPT_FILE", "flux1-schnell-fp8.safetensors")
POLL_TIMEOUT_S = int(os.getenv("IMAGEN_TIMEOUT_S", "240"))

# Aspectos → tamaño del lienzo (latentes). SDXL/FLUX trabajan bien ~1 Mpx.
ASPECTOS: dict[str, tuple[int, int]] = {
    "1:1": (1024, 1024),
    "16:9": (1344, 768),
    "9:16": (768, 1344),
    "4:3": (1152, 864),
    "3:4": (864, 1152),
    "3:2": (1216, 832),
    "2:3": (832, 1216),
    "4:5": (896, 1120),
    "21:9": (1536, 640),
}


def _http(method: str, path: str, payload: dict | None = None, timeout: int = 30) -> dict:
    url = f"{COMFY}/{path.lstrip('/')}"
    body = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(
        url, data=body, method=method, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return {"ok": True, **(json.loads(r.read() or b"{}") or {})}
    except urllib.error.HTTPError as e:
        try:
            detail = json.loads(e.read() or b"{}")
        except Exception:
            detail = {}
        return {"ok": False, "error": f"HTTP {e.code}", "detalle": detail or None}
    except Exception as e:
        return {"ok": False, "error": str(e)[:200]}


def _workflow(prompt: str, negative: str, width: int, height: int, seed: int, steps: int, prefix: str) -> dict:
    return {
        "4": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": CKPT}},
        "5": {"class_type": "EmptyLatentImage", "inputs": {"width": width, "height": height, "batch_size": 1}},
        "6": {"class_type": "CLIPTextEncode", "inputs": {"text": prompt, "clip": ["4", 1]}},
        "7": {"class_type": "CLIPTextEncode", "inputs": {"text": negative, "clip": ["4", 1]}},
        "3": {"class_type": "KSampler", "inputs": {
            "seed": seed, "steps": steps, "cfg": 1.0,
            "sampler_name": "euler", "scheduler": "simple", "denoise": 1.0,
            "model": ["4", 0], "positive": ["6", 0], "negative": ["7", 0], "latent_image": ["5", 0],
        }},
        "8": {"class_type": "VAEDecode", "inputs": {"samples": ["3", 0], "vae": ["4", 2]}},
        "9": {"class_type": "SaveImage", "inputs": {"filename_prefix": prefix, "images": ["8", 0]}},
    }


@mcp.tool()
@tenant_tool
def imagen_estado() -> dict[str, Any]:
    """Estado del motor local: ComfyUI vivo, GPU, cola y ficheros generados."""
    stats = _http("GET", "/system_stats", timeout=10)
    queue = _http("GET", "/queue", timeout=10)
    ficheros = sorted(IMAGEN_DIR.glob("*.png")) if IMAGEN_DIR.exists() else []
    return {
        "ok": bool(stats.get("ok")),
        "comfyui": COMFY,
        "sistema": stats.get("system") or stats.get("devices") or stats,
        "cola_pendiente": (queue.get("queue_running") or []) and (queue.get("queue_pending") or [])
            and {
                "en_curso": len(queue.get("queue_running") or []),
                "pendientes": len(queue.get("queue_pending") or []),
            } or {"en_curso": 0, "pendientes": 0},
        "checkpoint": CKPT,
        "carpeta": str(IMAGEN_DIR),
        "ficheros": len(ficheros),
        "aspectos": list(ASPECTOS),
        "error": stats.get("error") or queue.get("error"),
    }


@mcp.tool()
@tenant_tool
def imagen_generar(
    prompt: str,
    aspecto: str = "1:1",
    negative_prompt: str = "",
    seed: int = 0,
    steps: int = 4,
) -> dict[str, Any]:
    """Genera una imagen con FLUX.1-schnell en la GPU local.

    - prompt: descripción (inglés suele dar mejor resultado; la tool no traduce).
    - aspecto: 1:1, 16:9, 9:16, 4:3, 3:4, 3:2, 2:3, 4:5 o 21:9.
    - negative_prompt: qué evitar (schnell le da poco peso; opcional).
    - seed: 0 = aleatoria. Devuelve la seed usada para reproducir variaciones.
    - steps: 4 es lo nativo de schnell; subir a 8 mejora detalles finos.
    """
    prompt = (prompt or "").strip()
    if not prompt:
        return {"ok": False, "error": "Falta el prompt."}
    if aspecto not in ASPECTOS:
        return {"ok": False, "error": f"Aspecto '{aspecto}' no válido. Valores: {', '.join(ASPECTOS)}."}
    width, height = ASPECTOS[aspecto]
    seed = int(seed) if seed else int.from_bytes(os.urandom(4), "big") % (2**31)
    steps = max(1, min(int(steps or 4), 28))
    prefix = f"cwp-{time.strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6]}"

    wf = _workflow(prompt, negative_prompt.strip(), width, height, seed, steps, prefix)
    t0 = time.time()
    res = _http("POST", "/prompt", {"prompt": wf}, timeout=30)
    if not res.get("ok") or "prompt_id" not in res:
        return {"ok": False, "error": res.get("error") or "ComfyUI no aceptó el trabajo.", "detalle": res.get("detalle")}
    pid = res["prompt_id"]

    deadline = t0 + POLL_TIMEOUT_S
    while time.time() < deadline:
        time.sleep(1.5)
        hist = _http("GET", f"/history/{pid}", timeout=15)
        entry = hist.get(pid) if isinstance(hist, dict) else None
        if not entry:
            continue
        status = entry.get("status") or {}
        if status.get("status_str") == "error" or status.get("completed") is False and status.get("messages"):
            return {"ok": False, "error": "ComfyUI falló generando.", "detalle": status}
        if status.get("completed") or status.get("status_str") == "success":
            outputs = entry.get("outputs") or {}
            files = []
            for node_out in outputs.values():
                for img in node_out.get("images") or []:
                    files.append(img)
            if not files:
                return {"ok": False, "error": "Terminó sin devolver imágenes."}
            saved = []
            for img in files:
                fname = img.get("filename", "")
                sub = img.get("subfolder", "")
                src = IMAGEN_DIR / sub / fname if sub else IMAGEN_DIR / fname
                meta = {
                    "prompt": prompt,
                    "negative_prompt": negative_prompt.strip(),
                    "aspecto": aspecto,
                    "size": [width, height],
                    "seed": seed,
                    "steps": steps,
                    "checkpoint": CKPT,
                    "elapsed_s": round(time.time() - t0, 1),
                }
                if src.exists():
                    src.with_suffix(src.suffix + ".json").write_text(json.dumps(meta, ensure_ascii=False, indent=2))
                saved.append({"fichero": str(src), "nombre": fname, **meta})
            return {"ok": True, "imagenes": saved, "elapsed_s": round(time.time() - t0, 1)}
    return {"ok": False, "error": f"Tiempo de espera agotado ({POLL_TIMEOUT_S}s). La cola puede estar saturada.", "prompt_id": pid}


@mcp.tool()
@tenant_tool
def imagen_listar(limite: int = 20) -> dict[str, Any]:
    """Lista las imágenes generadas (más recientes primero), con su metadato."""
    if not IMAGEN_DIR.exists():
        return {"ok": True, "imagenes": [], "carpeta": str(IMAGEN_DIR)}
    items = []
    for f in sorted(IMAGEN_DIR.glob("**/*.png"), key=lambda p: p.stat().st_mtime, reverse=True)[: max(1, min(int(limite), 100))]:
        meta_file = f.with_suffix(f.suffix + ".json")
        meta = json.loads(meta_file.read_text()) if meta_file.exists() else {}
        items.append({
            "fichero": str(f),
            "nombre": f.name,
            "bytes": f.stat().st_size,
            "modificado": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(f.stat().st_mtime)),
            "prompt": meta.get("prompt"),
            "seed": meta.get("seed"),
        })
    return {"ok": True, "imagenes": items, "carpeta": str(IMAGEN_DIR)}


if __name__ == "__main__":
    mcp.run(transport="sse")
