"""Composición de imágenes (Pillow) y montaje de vídeo (ffmpeg) para las piezas de Subacuático.

- Portadas y miniaturas: imagen base recortada al formato + degradado + título + etiqueta + logo.
- Vídeos: escenas (imagen con zoom lento, clip de vídeo o color) con el texto sobreimpreso,
  locución y música opcionales, rótulo permanente «Imágenes generadas con IA» si procede.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Callable, Optional

from PIL import Image, ImageDraw, ImageFilter, ImageFont

FORMATOS_VIDEO = {"youtube": (1920, 1080), "short": (1080, 1920), "cuadrado": (1080, 1080)}
FORMATOS_IMAGEN = {
    "youtube": (1280, 720),        # miniatura de YouTube (< 2 MB)
    "short": (1080, 1920),         # portada de Short / Reel / TikTok
    "blog": (1200, 675),           # imagen destacada 16:9 (Open Graph)
    "instagram": (1080, 1350),     # publicación 4:5
    "cuadrado": (1080, 1080),
    "central": (1600, 900),        # imagen central del artículo
}
FPS = 30
COLOR_MARCA = os.getenv("SUBACUATICO_COLOR", "#0a4f70")


def _fuente(tamano: int, negrita: bool = True, base: Optional[Path] = None) -> ImageFont.FreeTypeFont:
    candidatos = []
    if base:
        candidatos += [base / "marca" / ("fuente-negrita.ttf" if negrita else "fuente.ttf")]
    candidatos += [Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if negrita else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")]
    for c in candidatos:
        if c.exists():
            return ImageFont.truetype(str(c), tamano)
    return ImageFont.load_default(size=tamano)


def _envolver(draw: ImageDraw.ImageDraw, texto: str, fuente, ancho_max: int) -> list[str]:
    lineas: list[str] = []
    for parrafo in (texto or "").split("\n"):
        palabras, actual = parrafo.split(), ""
        for p in palabras:
            prueba = f"{actual} {p}".strip()
            if draw.textlength(prueba, font=fuente) <= ancho_max or not actual:
                actual = prueba
            else:
                lineas.append(actual)
                actual = p
        if actual:
            lineas.append(actual)
    return lineas


def recortar(img: Image.Image, w: int, h: int) -> Image.Image:
    img = img.convert("RGB")
    escala = max(w / img.width, h / img.height)
    img = img.resize((max(w, round(img.width * escala)), max(h, round(img.height * escala))), Image.LANCZOS)
    x, y = (img.width - w) // 2, (img.height - h) // 2
    return img.crop((x, y, x + w, y + h))


def _hex(c: str, a: int = 255) -> tuple[int, int, int, int]:
    c = c.lstrip("#")
    return int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16), a


def componer_imagen(base_img: Optional[Path], destino: Path, formato: str, titulo: str = "", etiqueta: str = "",
                    logo: Optional[Path] = None, rotulo_ia: bool = False, raiz: Optional[Path] = None) -> dict[str, Any]:
    if formato not in FORMATOS_IMAGEN:
        raise ValueError(f"formato: {', '.join(FORMATOS_IMAGEN)}")
    w, h = FORMATOS_IMAGEN[formato]
    img = recortar(Image.open(base_img), w, h) if base_img else Image.new("RGB", (w, h), _hex(COLOR_MARCA)[:3])
    capa = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(capa)
    if titulo:
        # degradado inferior para legibilidad
        alto = int(h * 0.55)
        grad = Image.new("L", (1, alto))
        for y in range(alto):
            grad.putpixel((0, y), int(210 * (y / alto) ** 1.6))
        capa.paste(Image.new("RGBA", (w, alto), (0, 12, 24, 255)), (0, h - alto), grad.resize((w, alto)))
        d = ImageDraw.Draw(capa)
        tam = int(min(w, h) * (0.105 if formato in ("youtube", "blog") else 0.08))
        f = _fuente(tam, True, raiz)
        margen = int(w * 0.06)
        lineas = _envolver(d, titulo.upper() if formato == "youtube" else titulo, f, w - 2 * margen)[:4]
        interlinea = int(tam * 1.12)
        y = h - margen - interlinea * len(lineas)
        for ln in lineas:
            d.text((margen, y), ln, font=f, fill=(255, 255, 255, 255), stroke_width=max(2, tam // 18), stroke_fill=(0, 0, 0, 220))
            y += interlinea
    if etiqueta:
        f = _fuente(int(min(w, h) * 0.045), True, raiz)
        tw = int(d.textlength(etiqueta.upper(), font=f))
        m = int(w * 0.04)
        d.rounded_rectangle((m, m, m + tw + 40, m + int(f.size * 1.7)), radius=12, fill=_hex("#f2b705"))
        d.text((m + 20, m + int(f.size * 0.3)), etiqueta.upper(), font=f, fill=(10, 20, 30, 255))
    if rotulo_ia:
        f = _fuente(max(16, int(min(w, h) * 0.022)), False, raiz)
        t = "Imagen generada con IA"
        tw = int(d.textlength(t, font=f))
        d.text((w - tw - 18, 14), t, font=f, fill=(255, 255, 255, 200), stroke_width=1, stroke_fill=(0, 0, 0, 160))
    if logo and logo.exists():
        lg = Image.open(logo).convert("RGBA")
        lw = int(w * 0.14)
        lg = lg.resize((lw, int(lg.height * lw / lg.width)), Image.LANCZOS)
        capa.alpha_composite(lg, (w - lw - int(w * 0.04), h - lg.height - int(h * 0.05)) if not titulo else (w - lw - int(w * 0.04), int(h * 0.05)))
    out = Image.alpha_composite(img.convert("RGBA"), capa).convert("RGB")
    calidad = 90
    out.save(destino, "JPEG", quality=calidad, optimize=True)
    while formato == "youtube" and destino.stat().st_size > 2 * 1024 * 1024 and calidad > 50:
        calidad -= 10
        out.save(destino, "JPEG", quality=calidad, optimize=True)
    return {"fichero": destino.name, "ancho": w, "alto": h, "bytes": destino.stat().st_size}


def capa_texto(w: int, h: int, texto: str, posicion: str = "abajo", titulo: bool = False, rotulo_ia: bool = False,
               logo: Optional[Path] = None, raiz: Optional[Path] = None) -> Image.Image:
    capa = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(capa)
    vertical = h > w
    if texto:
        tam = int(min(w, h) * (0.085 if titulo else (0.052 if vertical else 0.048)))
        f = _fuente(tam, True, raiz)
        margen = int(w * (0.07 if vertical else 0.06))
        lineas = _envolver(d, texto, f, w - 2 * margen - 40)[:6]
        inter = int(tam * 1.25)
        alto_caja = inter * len(lineas) + 40
        if titulo or posicion == "centro":
            y0 = (h - alto_caja) // 2
        elif posicion == "arriba":
            y0 = int(h * (0.12 if vertical else 0.08))
        else:
            y0 = h - alto_caja - int(h * (0.16 if vertical else 0.08))
        ancho = max(int(d.textlength(l, font=f)) for l in lineas) + 40
        x0 = (w - ancho) // 2 if (titulo or vertical) else margen
        d.rounded_rectangle((x0, y0, x0 + ancho, y0 + alto_caja), radius=18, fill=(0, 20, 35, 170))
        y = y0 + 20
        for ln in lineas:
            lw = int(d.textlength(ln, font=f))
            x = (w - lw) // 2 if (titulo or vertical) else x0 + 20
            d.text((x, y), ln, font=f, fill=(255, 255, 255, 255))
            y += inter
    if rotulo_ia:
        f = _fuente(max(18, int(min(w, h) * 0.024)), False, raiz)
        t = "Imágenes generadas con IA"
        tw = int(d.textlength(t, font=f))
        d.text((w - tw - 24, 20), t, font=f, fill=(255, 255, 255, 190), stroke_width=1, stroke_fill=(0, 0, 0, 150))
    if logo and logo.exists():
        lg = Image.open(logo).convert("RGBA")
        lw = int(w * (0.18 if vertical else 0.1))
        lg = lg.resize((lw, int(lg.height * lw / lg.width)), Image.LANCZOS)
        capa.alpha_composite(lg, (24, 20))
    return capa


def _ff(args: list[str]) -> None:
    r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"ffmpeg: {r.stderr[-800:]}")


def duracion(fichero: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(fichero)],
                       capture_output=True, text=True)
    try:
        return float(json.loads(r.stdout)["format"]["duration"])
    except (KeyError, ValueError, json.JSONDecodeError):
        return 0.0


def info(fichero: Path) -> dict[str, Any]:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration,size:stream=codec_type,codec_name,width,height,r_frame_rate",
                        "-of", "json", str(fichero)], capture_output=True, text=True)
    return json.loads(r.stdout or "{}")


def _segmento(i: int, escena: dict[str, Any], visual: Optional[Path], w: int, h: int, dur: float, capa: Path, tmp: Path) -> Path:
    out = tmp / f"seg{i:03d}.mp4"
    n = max(1, int(round(dur * FPS)))
    ajuste = f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1"
    comunes = ["-c:v", "libx264", "-preset", os.getenv("SUBACUATICO_X264_PRESET", "veryfast"), "-crf", "21",
               "-pix_fmt", "yuv420p", "-r", str(FPS), "-an", str(out)]
    if visual is None:
        color = (escena.get("visual") or "color:" + COLOR_MARCA).split(":", 1)[1].lstrip("#")
        _ff(["-f", "lavfi", "-i", f"color=c=0x{color}:s={w}x{h}:d={dur}:r={FPS}", "-i", str(capa),
             "-filter_complex", "[0][1]overlay=0:0,format=yuv420p", "-t", f"{dur:.3f}", *comunes])
    elif visual.suffix.lower() in (".mp4", ".mov", ".webm", ".mkv"):
        _ff(["-stream_loop", "-1", "-i", str(visual), "-i", str(capa),
             "-filter_complex", f"[0:v]{ajuste},fps={FPS}[v];[v][1]overlay=0:0,format=yuv420p", "-t", f"{dur:.3f}", *comunes])
    else:
        zoom = "in" if i % 2 == 0 else "out"
        z = "min(1+0.0007*on,1.15)" if zoom == "in" else "max(1.15-0.0007*on,1)"
        _ff(["-i", str(visual), "-i", str(capa), "-filter_complex",
             f"[0:v]scale={w * 2}:{h * 2}:force_original_aspect_ratio=increase,crop={w * 2}:{h * 2},"
             f"zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={n}:s={w}x{h}:fps={FPS},setsar=1[v];"
             f"[v][1]overlay=0:0,format=yuv420p", "-frames:v", str(n), *comunes])
    return out


def montar_video(escenas: list[dict[str, Any]], resolver: Callable[[str], Path], destino: Path, formato: str,
                 locucion: Optional[Path] = None, musica: Optional[Path] = None, rotulo_ia: bool = False,
                 logo: Optional[Path] = None, ajustar_a_locucion: bool = True, raiz: Optional[Path] = None,
                 progreso: Callable[[str], None] = lambda _m: None) -> dict[str, Any]:
    if formato not in FORMATOS_VIDEO:
        raise ValueError(f"formato: {', '.join(FORMATOS_VIDEO)}")
    if not escenas:
        raise ValueError("Sin escenas.")
    if not shutil.which("ffmpeg"):
        raise RuntimeError("ffmpeg no está instalado en el contenedor (usa la imagen Dockerfile.media).")
    w, h = FORMATOS_VIDEO[formato]
    durs = [max(1.5, float(e.get("duracion") or 6)) for e in escenas]
    dur_voz = duracion(locucion) if locucion else 0.0
    if locucion and ajustar_a_locucion and dur_voz > 0:
        factor = (dur_voz + 1.2) / sum(durs)
        durs = [d * factor for d in durs]
    tmp = Path(tempfile.mkdtemp(prefix="montaje-"))
    try:
        segs = []
        for i, (e, d) in enumerate(zip(escenas, durs)):
            progreso(f"escena {i + 1}/{len(escenas)}")
            capa = tmp / f"capa{i:03d}.png"
            capa_texto(w, h, e.get("texto", ""), e.get("posicion", "abajo"), bool(e.get("titulo")), rotulo_ia, logo, raiz).save(capa)
            v = str(e.get("visual") or "")
            visual = None if (not v or v.startswith("color:")) else resolver(v)
            segs.append(_segmento(i, e, visual, w, h, d, capa, tmp))
        lista = tmp / "lista.txt"
        lista.write_text("".join(f"file '{s}'\n" for s in segs), encoding="utf-8")
        mudo = tmp / "mudo.mp4"
        progreso("uniendo escenas")
        _ff(["-f", "concat", "-safe", "0", "-i", str(lista), "-c", "copy", str(mudo)])
        total = duracion(mudo)
        progreso("audio")
        entradas, filtros, n = ["-i", str(mudo)], [], 1
        etiquetas = []
        if locucion:
            entradas += ["-i", str(locucion)]
            filtros.append(f"[{n}:a]aresample=48000,apad,volume=1.0[voz]")
            etiquetas.append("[voz]")
            n += 1
        if musica:
            entradas += ["-stream_loop", "-1", "-i", str(musica)]
            vol = 0.10 if locucion else 0.35
            filtros.append(f"[{n}:a]aresample=48000,volume={vol},afade=t=out:st={max(0, total - 2.5):.2f}:d=2.5[mus]")
            etiquetas.append("[mus]")
            n += 1
        if not etiquetas:
            entradas += ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
            filtros.append(f"[{n}:a]anull[sil]")
            etiquetas.append("[sil]")
        mezcla = (f"{''.join(etiquetas)}amix=inputs={len(etiquetas)}:duration=longest:normalize=0[a]" if len(etiquetas) > 1
                  else f"{etiquetas[0]}anull[a]")
        _ff([*entradas, "-filter_complex", ";".join(filtros + [mezcla]), "-map", "0:v", "-map", "[a]", "-c:v", "copy",
             "-c:a", "aac", "-b:a", "160k", "-ac", "2", "-t", f"{total:.3f}", "-movflags", "+faststart", str(destino)])
        return {"fichero": destino.name, "formato": formato, "ancho": w, "alto": h, "duracion_s": round(duracion(destino), 1),
                "escenas": len(escenas), "bytes": destino.stat().st_size, "locucion_s": round(dur_voz, 1)}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
