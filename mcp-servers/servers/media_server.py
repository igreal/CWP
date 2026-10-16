#!/usr/bin/env python3
"""MCP Estudio de medios · carpeta de cada pieza y producción visual de Subacuático.

- Carpeta de la pieza (``datos/subacuatico/piezas/<SUB-AAAA-nnnn>/``): listar, guardar y leer textos
  (guion, metadatos, pies de foto) y ver los ficheros generados.
- Generación con IA (Gemini): imágenes, clips de vídeo (Veo) y locución.
- Banco de imágenes y vídeos reales con licencia (Pexels), con créditos.
- Composición: portada, imagen central, miniaturas de YouTube y Shorts (Pillow).
- Montaje: vídeo de YouTube (16:9, ~3 min) y Short/Reel/TikTok (9:16, ~30 s) con texto sobreimpreso,
  locución y música (ffmpeg).

Lo largo (clips de Veo, locución, montaje) son trabajos en segundo plano: la tool espera hasta
~90 s y, si no ha terminado, devuelve el id para consultarlo con ``media_trabajo``.

Gobierno recomendado en CWP:
  read   pieza_listar, pieza_leer_texto, media_info, media_trabajo, media_buscar_stock
  write  pieza_guardar_texto, media_generar_imagen, media_generar_clip, media_locucion,
         media_descargar_stock, media_componer_imagen, media_montar_video
(«write»: producen ficheros en la carpeta de la pieza, nada sale fuera de Subacuático; la generación
con IA tiene coste: se registra en ia.json de la pieza.)
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Optional

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import httpx
from mcp.server.fastmcp import FastMCP

from shared import gemini as GM
from shared import montaje as MT
from shared import subacuatico as S
from shared.tenant_ctx import tenant_tool

mcp = FastMCP("Medios", host=os.getenv("MCP_HOST", "0.0.0.0"), port=int(os.getenv("MCP_MEDIA_PORT", "8126")))

ASPECTOS = {"16:9", "9:16", "1:1", "4:5", "3:2", "2:3", "4:3", "3:4", "21:9", "5:4"}
TEXTO_EXT = (".md", ".txt", ".json", ".html", ".srt", ".csv", ".vtt")
# Reglas que se añaden a todo prompt visual (KB-GUIA-VISUAL): veracidad y buenas prácticas de buceo.
REGLAS_PROMPT = ("Underwater scene with realistic, physically plausible lighting and colour loss with depth. "
                 "Divers (if any) show correct buoyancy and trim, hands off the reef and wildlife, complete equipment "
                 "(mask, regulator in mouth, BCD, gauge/computer, fins), no touching, chasing or feeding animals, no gloves on reef. "
                 "No text, no logos, no watermarks, no real brand names.")


def _json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)


def _err(exc: Exception) -> str:
    return _json(S.error_payload(exc))


def _registrar_ia(pieza: str, tipo: str, fichero: str, prompt: str, modelo: str) -> None:
    p = S.carpeta_pieza(pieza) / "ia.json"
    data = json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
    data.append({"tipo": tipo, "fichero": fichero, "modelo": modelo, "prompt": prompt, "en": S.ahora_utc().isoformat()})
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    S.actualizar_metadatos(pieza, {"ia": True})


def _lanzar_y_esperar(tipo: str, desc: str, fn, pieza: str, esperar: int = 85) -> dict[str, Any]:
    t = S.lanzar_trabajo(tipo, desc, fn, pieza=pieza)
    t = S.esperar_trabajo(t["id"], esperar)
    out = {"ok": t["estado"] != "error", "trabajo": t["id"], "estado": t["estado"], "progreso": t.get("progreso")}
    if t["estado"] == "terminado":
        out.update(t.get("resultado") or {})
    elif t["estado"] == "error":
        out["error"] = t.get("error")
    else:
        out["siguiente"] = f"media_trabajo('{t['id']}') hasta estado=terminado"
    return out


def _extension_libre(nombre: str, exts: tuple[str, ...]) -> str:
    if not nombre.lower().endswith(exts):
        raise ValueError(f"El nombre debe terminar en {', '.join(exts)}")
    return nombre


# ─────────────────────────── carpeta de la pieza ───────────────────────────


@mcp.tool(name="pieza_listar")
@tenant_tool
def pieza_listar(pieza: str) -> str:
    """Ficheros de la carpeta de la pieza (tamaño, duración de vídeos/audios) y sus metadatos
    (WordPress, publicaciones, afiliación, IA). Úsala antes de producir para no repetir trabajo."""
    try:
        d = S.carpeta_pieza(pieza)
        fich = []
        for p in sorted(d.iterdir()):
            if p.is_file():
                f = {"nombre": p.name, "bytes": p.stat().st_size}
                if p.suffix.lower() in (".mp4", ".mov", ".wav", ".mp3", ".m4a"):
                    f["duracion_s"] = round(MT.duracion(p), 1)
                fich.append(f)
        return _json({"ok": True, "pieza": S.validar_pieza(pieza), "carpeta": f"datos/subacuatico/piezas/{d.name}",
                      "ficheros": fich, "metadatos": S.metadatos(pieza)})
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


@mcp.tool(name="pieza_guardar_texto")
@tenant_tool
def pieza_guardar_texto(pieza: str, nombre: str, contenido: str) -> str:
    """Guarda un texto en la carpeta de la pieza: guion.md, escenas-youtube.json, escenas-short.json,
    textos-redes.md, ficha-afiliacion.md, revision.md, locucion-youtube.txt… (no articulo.html: lo escribe
    wp_crear_borrador). Si es metadatos-extra.json se mezcla con metadatos.json."""
    try:
        _extension_libre(nombre, TEXTO_EXT)
        if nombre in ("metadatos.json", "ia.json"):
            raise ValueError(f"{nombre} lo gestiona el sistema.")
        if nombre.endswith(".json"):
            json.loads(contenido)
        p = S.ruta_en_pieza(pieza, nombre)
        p.write_text(contenido, encoding="utf-8")
        if nombre == "metadatos-extra.json":
            S.actualizar_metadatos(pieza, json.loads(contenido))
        return _json({"ok": True, "fichero": p.name, "bytes": p.stat().st_size})
    except json.JSONDecodeError as exc:
        return _json({"ok": False, "error": f"JSON no válido: {exc}"})
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


@mcp.tool(name="pieza_leer_texto")
@tenant_tool
def pieza_leer_texto(pieza: str, nombre: str, max_caracteres: int = 60000) -> str:
    """Lee un texto de la carpeta de la pieza (articulo.html, guion.md, revision.md, metadatos.json…)."""
    try:
        _extension_libre(nombre, TEXTO_EXT)
        p = S.ruta_en_pieza(pieza, nombre, debe_existir=True)
        t = p.read_text(encoding="utf-8")
        n = max(1000, min(int(max_caracteres or 60000), 200000))
        return _json({"ok": True, "fichero": p.name, "contenido": t[:n], "truncado": len(t) > n})
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


@mcp.tool(name="media_info")
@tenant_tool
def media_info(pieza: str, fichero: str) -> str:
    """Dimensiones, duración, códecs y tamaño de una imagen, audio o vídeo de la pieza."""
    try:
        p = S.resolver_fichero(pieza, fichero)
        if p.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"):
            from PIL import Image

            with Image.open(p) as im:
                return _json({"ok": True, "fichero": p.name, "ancho": im.width, "alto": im.height, "bytes": p.stat().st_size})
        return _json({"ok": True, "fichero": p.name, **MT.info(p)})
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


@mcp.tool(name="media_trabajo")
@tenant_tool
def media_trabajo(id_trabajo: str, esperar_segundos: int = 90) -> str:
    """Estado de un trabajo largo (clip de Veo, locución, montaje). Espera hasta 100 s si sigue en curso."""
    try:
        return _json({"ok": True, **S.esperar_trabajo(id_trabajo, esperar_segundos)})
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


# ─────────────────────────── generación con IA ───────────────────────────


@mcp.tool(name="media_generar_imagen")
@tenant_tool
def media_generar_imagen(pieza: str, nombre: str, prompt: str, aspecto: str = "16:9", referencias: str = "",
                         aplicar_reglas_buceo: bool = True) -> str:
    """Genera una imagen con IA y la guarda como <nombre> (.png o .jpg) en la carpeta de la pieza.
    prompt en inglés, concreto: sujeto, especie con nombre científico, entorno, luz, encuadre, estilo
    fotográfico. NUNCA para presentar un lugar real concreto como si fuera una foto de ese lugar ni para
    mostrar un producto de marca. referencias: ficheros de la pieza separados por comas (estilo o
    composición). La pieza queda marcada como contenido con IA."""
    try:
        if aspecto not in ASPECTOS:
            raise ValueError(f"aspecto: {sorted(ASPECTOS)}")
        _extension_libre(nombre, (".png", ".jpg", ".jpeg"))
        destino = S.ruta_en_pieza(pieza, nombre)
        refs = []
        for r in [x.strip() for x in referencias.split(",") if x.strip()]:
            p = S.resolver_fichero(pieza, r)
            refs.append(("image/png" if p.suffix.lower() == ".png" else "image/jpeg", p.read_bytes()))
        texto = f"{prompt.strip()}\n\n{REGLAS_PROMPT}" if aplicar_reglas_buceo else prompt
        mime, data = GM.generar_imagen(texto, aspecto, refs)
        if nombre.lower().endswith((".jpg", ".jpeg")) and mime != "image/jpeg":
            import io

            from PIL import Image

            Image.open(io.BytesIO(data)).convert("RGB").save(destino, "JPEG", quality=92)
        else:
            destino.write_bytes(data)
        _registrar_ia(pieza, "imagen", destino.name, texto, GM.modelo("imagen"))
        return _json({"ok": True, "fichero": destino.name, "bytes": destino.stat().st_size, "modelo": GM.modelo("imagen")})
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


@mcp.tool(name="media_generar_clip")
@tenant_tool
def media_generar_clip(pieza: str, nombre: str, prompt: str, aspecto: str = "9:16", duracion_s: int = 8,
                       imagen_inicial: str = "", aplicar_reglas_buceo: bool = True) -> str:
    """Genera un clip de vídeo con Veo (4, 6 u 8 s; 16:9 o 9:16) y lo guarda como <nombre>.mp4.
    imagen_inicial: fichero de la pieza para animarlo (image-to-video). Tarda 1-6 minutos: devuelve un
    trabajo. Úsalo con mesura (coste alto por segundo): 2-4 clips por pieza como máximo."""
    try:
        if aspecto not in ("16:9", "9:16"):
            raise ValueError("Veo admite 16:9 o 9:16.")
        _extension_libre(nombre, (".mp4",))
        destino = S.ruta_en_pieza(pieza, nombre)
        img = None
        if imagen_inicial:
            p = S.resolver_fichero(pieza, imagen_inicial)
            img = ("image/png" if p.suffix.lower() == ".png" else "image/jpeg", p.read_bytes())
        texto = f"{prompt.strip()}\n\n{REGLAS_PROMPT}" if aplicar_reglas_buceo else prompt

        def fn(progreso):
            op = GM.iniciar_video(texto, aspecto, int(duracion_s or 8), img, negativo="text, watermark, logo, distorted fins, extra limbs")
            progreso(f"operación {op}")
            destino.write_bytes(GM.esperar_video(op, progreso))
            _registrar_ia(pieza, "video", destino.name, texto, GM.modelo("video"))
            return {"fichero": destino.name, "bytes": destino.stat().st_size, "duracion_s": round(MT.duracion(destino), 1)}

        return _json(_lanzar_y_esperar("veo", f"Clip {nombre} ({pieza})", fn, S.validar_pieza(pieza), 20))
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


@mcp.tool(name="media_locucion")
@tenant_tool
def media_locucion(pieza: str, nombre: str, texto: str, voz: str = "Kore",
                   estilo: str = "Lee en español de España, tono cercano y entusiasta de divulgador de buceo, ritmo natural") -> str:
    """Locución sintética (WAV) del texto. Para el vídeo de 3 min: 380-450 palabras; para el Short:
    60-75 palabras. voz: Kore, Puck, Charon, Zephyr, Aoede… Se declara como voz generada con IA."""
    try:
        _extension_libre(nombre, (".wav",))
        destino = S.ruta_en_pieza(pieza, nombre)

        def fn(progreso):
            destino.write_bytes(GM.locucion(texto, voz, estilo, progreso))
            _registrar_ia(pieza, "voz", destino.name, f"[{voz}] {texto[:400]}", GM.modelo("voz"))
            return {"fichero": destino.name, "duracion_s": round(MT.duracion(destino), 1), "palabras": len(texto.split())}

        return _json(_lanzar_y_esperar("voz", f"Locución {nombre} ({pieza})", fn, S.validar_pieza(pieza)))
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


# ─────────────────────────── banco de imágenes (Pexels) ───────────────────────────

_TRANSPORT: Optional[httpx.BaseTransport] = None


def _pexels(path: str, params: dict[str, Any]) -> dict[str, Any]:
    key = os.getenv("PEXELS_API_KEY", "").strip()
    if not key:
        raise RuntimeError("Falta PEXELS_API_KEY en .env.mac (gratuita en pexels.com/api).")
    with httpx.Client(timeout=30, transport=_TRANSPORT, headers={"Authorization": key}) as c:
        r = c.get(f"https://api.pexels.com{path}", params=params)
    r.raise_for_status()
    return r.json()


@mcp.tool(name="media_buscar_stock")
@tenant_tool
def media_buscar_stock(consulta: str, tipo: str = "foto", orientacion: str = "landscape", max_resultados: int = 12) -> str:
    """Busca fotos o vídeos REALES con licencia libre en Pexels (consulta en inglés: «manta ray», «coral
    reef red sea», «scuba diver descending»). orientacion: landscape, portrait o square. Preferible a la
    IA cuando la pieza habla de un lugar o especie concretos."""
    try:
        n = max(1, min(int(max_resultados or 12), 40))
        if tipo == "video":
            d = _pexels("/videos/search", {"query": consulta, "orientation": orientacion, "per_page": n})
            out = []
            for v in d.get("videos", []):
                mejor = sorted([f for f in v.get("video_files", []) if f.get("width")], key=lambda f: f["width"] or 0)
                hd = next((f for f in mejor if (f["width"] or 0) >= 1080), mejor[-1] if mejor else None)
                out.append({"id": v["id"], "url": v.get("url"), "duracion_s": v.get("duration"), "ancho": v.get("width"),
                            "alto": v.get("height"), "autor": (v.get("user") or {}).get("name"), "descarga": hd and hd.get("link")})
        else:
            d = _pexels("/v1/search", {"query": consulta, "orientation": orientacion, "per_page": n})
            out = [{"id": p["id"], "url": p.get("url"), "ancho": p.get("width"), "alto": p.get("height"),
                    "autor": p.get("photographer"), "descripcion": p.get("alt"), "descarga": (p.get("src") or {}).get("original")}
                   for p in d.get("photos", [])]
        return _json({"ok": True, "consulta": consulta, "tipo": tipo, "resultados": out,
                      "licencia": "Pexels: uso gratuito, sin atribución obligatoria (se acredita igualmente)."})
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


@mcp.tool(name="media_descargar_stock")
@tenant_tool
def media_descargar_stock(pieza: str, nombre: str, url_descarga: str, autor: str, url_origen: str) -> str:
    """Descarga a la pieza una foto o vídeo de Pexels (url_descarga de media_buscar_stock) y anota el
    crédito (autor y URL) en creditos.json para citarlo en el artículo y la descripción."""
    try:
        host = httpx.URL(url_descarga).host or ""
        if not (host.endswith("pexels.com") or host.endswith("vimeo.com") or host.endswith("vimeocdn.com")):
            raise ValueError("Solo se descargan medios de Pexels.")
        _extension_libre(nombre, (".jpg", ".jpeg", ".png", ".mp4"))
        destino = S.ruta_en_pieza(pieza, nombre)
        with httpx.Client(timeout=110, follow_redirects=True, transport=_TRANSPORT) as c:
            r = c.get(url_descarga)
        r.raise_for_status()
        destino.write_bytes(r.content)
        cp = S.carpeta_pieza(pieza) / "creditos.json"
        creditos = json.loads(cp.read_text(encoding="utf-8")) if cp.exists() else []
        creditos.append({"fichero": destino.name, "autor": autor, "fuente": "Pexels", "url": url_origen, "licencia": "Pexels License"})
        cp.write_text(json.dumps(creditos, ensure_ascii=False, indent=2), encoding="utf-8")
        return _json({"ok": True, "fichero": destino.name, "bytes": destino.stat().st_size, "credito": f"Foto/vídeo: {autor} (Pexels)"})
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


# ─────────────────────────── composición y montaje ───────────────────────────


@mcp.tool(name="media_componer_imagen")
@tenant_tool
def media_componer_imagen(pieza: str, nombre: str, formato: str, base: str = "", titulo: str = "", etiqueta: str = "",
                          rotulo_ia: bool = False, con_logo: bool = True) -> str:
    """Compone una imagen final a partir de una base de la pieza: formato youtube (miniatura 1280×720),
    short (portada 1080×1920), blog (destacada 1200×675), central (1600×900), instagram (1080×1350) o
    cuadrado. titulo: 3-6 palabras de impacto (miniaturas). etiqueta: distintivo corto («GUÍA 2026»,
    «TOP 5»). rotulo_ia=true si la base es generada con IA y realista."""
    try:
        _extension_libre(nombre, (".jpg", ".jpeg"))
        b = S.resolver_fichero(pieza, base) if base else None
        logo = S.base_dir() / "marca" / "logo.png"
        res = MT.componer_imagen(b, S.ruta_en_pieza(pieza, nombre), formato, titulo, etiqueta,
                                 logo if con_logo else None, rotulo_ia, S.base_dir())
        return _json({"ok": True, **res})
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


@mcp.tool(name="media_montar_video")
@tenant_tool
def media_montar_video(pieza: str, nombre: str, formato: str, escenas_json: str, locucion: str = "", musica: str = "",
                       rotulo_ia: bool = False, ajustar_a_locucion: bool = True) -> str:
    """Monta un vídeo. formato: youtube (1920×1080, objetivo ~180 s) o short (1080×1920, ≤ 30 s para
    Shorts/Reels/TikTok). escenas_json: lista [{"visual": "central.jpg" | "clip1.mp4" | "color:#0a4f70",
    "texto": "idea sobreimpresa (≤ 18 palabras)", "duracion": 8, "titulo": false, "posicion": "abajo"}].
    locucion: .wav de la pieza (las duraciones se ajustan a su longitud). musica: musica/<pista> con
    licencia. rotulo_ia: rótulo permanente «Imágenes generadas con IA». Devuelve un trabajo."""
    try:
        _extension_libre(nombre, (".mp4",))
        escenas = json.loads(escenas_json) if isinstance(escenas_json, str) else escenas_json
        if not isinstance(escenas, list) or not escenas:
            raise ValueError("escenas_json debe ser una lista JSON de escenas.")
        if formato == "short" and not locucion and sum(float(e.get("duracion") or 6) for e in escenas) > 60:
            raise ValueError("Un short debe durar ≤ 60 s (objetivo 30 s).")
        for e in escenas:
            v = str(e.get("visual") or "")
            if v and not v.startswith("color:"):
                S.resolver_fichero(pieza, v)
            if len(str(e.get("texto", "")).split()) > 30:
                raise ValueError("Texto de escena demasiado largo (≤ 30 palabras; ideal ≤ 18).")
        destino = S.ruta_en_pieza(pieza, nombre)
        loc = S.resolver_fichero(pieza, locucion) if locucion else None
        mus = S.resolver_fichero(pieza, musica) if musica else None
        logo = S.base_dir() / "marca" / "logo.png"

        def fn(progreso):
            res = MT.montar_video(escenas, lambda r: S.resolver_fichero(pieza, r), destino, formato, loc, mus, rotulo_ia,
                                  logo if logo.exists() else None, ajustar_a_locucion, S.base_dir(), progreso)
            S.actualizar_metadatos(pieza, {"videos": {destino.name: res}})
            return res

        return _json(_lanzar_y_esperar("montaje", f"Montaje {nombre} ({pieza})", fn, S.validar_pieza(pieza), 60))
    except json.JSONDecodeError as exc:
        return _json({"ok": False, "error": f"escenas_json no es JSON válido: {exc}"})
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


if __name__ == "__main__":
    mcp.run(transport="sse")
