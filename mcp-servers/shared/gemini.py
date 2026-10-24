"""Generación de imagen, vídeo (Veo) y voz con la API de Gemini (misma clave que usa CWP).

Modelos configurables (.env.mac):
  GEMINI_MODELO_IMAGEN   por defecto gemini-nano-banana-2.1
  GEMINI_MODELO_VIDEO    por defecto veo-3.1-generate-preview
  GEMINI_MODELO_VOZ      por defecto gemini-3.8-flash-tts

Imagen y voz usan la Interactions API (``/v1beta/interactions``); si el modelo no la admite se
reintenta con ``generateContent``. Veo usa ``predictLongRunning`` y se consulta la operación.
"""
from __future__ import annotations

import base64
import io
import os
import struct
import time
import wave
from collections.abc import Callable, Iterator
from typing import Any

import httpx

BASE = os.getenv("GEMINI_BASE_URL", "https://generativelanguage.googleapis.com/v1beta")
_TRANSPORT: httpx.BaseTransport | None = None


class GeminiNoConfigurado(RuntimeError):
    pass


def _key() -> str:
    k = os.getenv("GEMINI_API_KEY", "").strip()
    if not k:
        raise GeminiNoConfigurado("Falta GEMINI_API_KEY (la misma clave de ./cwp-mac.sh clave gemini).")
    return k


def _client(timeout: float = 120) -> httpx.Client:
    return httpx.Client(timeout=timeout, transport=_TRANSPORT, headers={"x-goog-api-key": _key(), "Content-Type": "application/json"})


def modelo(tipo: str) -> str:
    por_defecto = {"imagen": "gemini-nano-banana-2.1", "video": "veo-3.1-generate-preview", "voz": "gemini-3.8-flash-tts"}
    return os.getenv(f"GEMINI_MODELO_{tipo.upper()}", por_defecto[tipo])


def buscar_medios(obj: Any, prefijo: str) -> Iterator[tuple[str, bytes]]:
    """Recorre la respuesta y devuelve (mime, bytes) de cada bloque base64 cuyo mime empiece por prefijo.
    Sirve para Interactions (steps[].content[] / output_*) y para generateContent (inlineData)."""
    if isinstance(obj, dict):
        mime = obj.get("mime_type") or obj.get("mimeType") or ""
        data = obj.get("data")
        if isinstance(data, str) and str(mime).startswith(prefijo) and len(data) > 64:
            yield mime, base64.b64decode(data)
        for v in obj.values():
            yield from buscar_medios(v, prefijo)
    elif isinstance(obj, list):
        for v in obj:
            yield from buscar_medios(v, prefijo)


def _post(path: str, body: dict[str, Any], timeout: float = 120) -> dict[str, Any]:
    with _client(timeout) as c:
        r = c.post(f"{BASE}/{path}", json=body)
    if r.status_code >= 400:
        raise RuntimeError(f"Gemini {r.status_code}: {r.text[:500]}")
    return r.json()


def generar_imagen(prompt: str, aspecto: str = "16:9", referencias: list[tuple[str, bytes]] | None = None,
                   tamano: str = "2K") -> tuple[str, bytes]:
    m = modelo("imagen")
    entrada: list[dict[str, Any]] = [{"type": "text", "text": prompt}]
    for mime, data in referencias or []:
        entrada.append({"type": "image", "mime_type": mime, "data": base64.b64encode(data).decode()})
    try:
        resp = _post("interactions", {"model": m, "input": entrada,
                                      "response_format": {"type": "image", "mime_type": "image/png", "aspect_ratio": aspecto, "image_size": tamano}})
    except RuntimeError as exc:
        if " 404" not in str(exc) and " 400" not in str(exc):
            raise
        partes: list[dict[str, Any]] = [{"text": prompt}] + [{"inlineData": {"mimeType": mi, "data": base64.b64encode(d).decode()}}
                                                             for mi, d in referencias or []]
        resp = _post(f"models/{m}:generateContent", {"contents": [{"parts": partes}],
                                                     "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": aspecto}}})
    for mime, data in buscar_medios(resp, "image/"):
        return mime, data
    raise RuntimeError(f"Gemini no devolvió imagen (posible bloqueo por políticas): {str(resp)[:400]}")


def pcm_a_wav(pcm: bytes, rate: int = 24000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm)
    return buf.getvalue()


def wav_pcm(data: bytes) -> tuple[bytes, int]:
    """(pcm, sample_rate) de un WAV, o el propio dato si ya es PCM crudo (24 kHz)."""
    if data[:4] == b"RIFF":
        with wave.open(io.BytesIO(data)) as w:
            return w.readframes(w.getnframes()), w.getframerate()
    return data, 24000


def trocear_texto(texto: str, maximo: int = 1400) -> list[str]:
    parrafos = [p.strip() for p in texto.replace("\r", "").split("\n") if p.strip()]
    trozos, actual = [], ""
    for p in parrafos:
        if len(actual) + len(p) + 1 > maximo and actual:
            trozos.append(actual)
            actual = ""
        while len(p) > maximo:
            corte = p.rfind(". ", 0, maximo)
            corte = corte + 1 if corte > maximo // 3 else maximo
            trozos.append(p[:corte].strip())
            p = p[corte:].strip()
        actual = f"{actual}\n{p}".strip()
    if actual:
        trozos.append(actual)
    return trozos


def locucion(texto: str, voz: str = "Kore", estilo: str = "", progreso: Callable[[str], None] = lambda _m: None) -> bytes:
    """WAV mono 24 kHz con la locución completa (trocea textos largos y concatena)."""
    m = modelo("voz")
    pcm_total, rate = b"", 24000
    trozos = trocear_texto(texto)
    for i, t in enumerate(trozos, 1):
        progreso(f"locución {i}/{len(trozos)}")
        prompt = f"{estilo.strip()}: {t}" if estilo else t
        try:
            resp = _post("interactions", {"model": m, "input": prompt, "response_format": {"type": "audio"},
                                          "generation_config": {"speech_config": [{"voice": voz}]}}, timeout=110)
        except RuntimeError as exc:
            if " 404" not in str(exc) and " 400" not in str(exc):
                raise
            resp = _post(f"models/{m}:generateContent", {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {
                "responseModalities": ["AUDIO"], "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voz}}}}}, timeout=110)
        audio = next(buscar_medios(resp, "audio/"), None)
        if audio is None:
            raise RuntimeError(f"Gemini no devolvió audio: {str(resp)[:300]}")
        pcm, rate = wav_pcm(audio[1])
        pcm_total += pcm + b"\x00\x00" * int(rate * 0.35)
    return pcm_a_wav(pcm_total, rate)


def iniciar_video(prompt: str, aspecto: str = "9:16", duracion: int = 8, imagen: tuple[str, bytes] | None = None,
                  resolucion: str = "720p", negativo: str = "") -> str:
    inst: dict[str, Any] = {"prompt": prompt}
    if imagen:
        inst["image"] = {"bytesBase64Encoded": base64.b64encode(imagen[1]).decode(), "mimeType": imagen[0]}
    params: dict[str, Any] = {"aspectRatio": aspecto, "durationSeconds": str(duracion if duracion in (4, 6, 8) else 8),
                              "resolution": resolucion, "personGeneration": "allow_adult"}
    if negativo:
        params["negativePrompt"] = negativo
    resp = _post(f"models/{modelo('video')}:predictLongRunning", {"instances": [inst], "parameters": params})
    return resp["name"]


def estado_video(operacion: str) -> dict[str, Any]:
    with _client(60) as c:
        r = c.get(f"{BASE}/{operacion}")
    r.raise_for_status()
    return r.json()


def esperar_video(operacion: str, progreso: Callable[[str], None], limite_s: int = 900) -> bytes:
    fin = time.time() + limite_s
    while time.time() < fin:
        op = estado_video(operacion)
        if op.get("error"):
            raise RuntimeError(f"Veo: {op['error']}")
        if op.get("done"):
            muestras = (((op.get("response") or {}).get("generateVideoResponse") or {}).get("generatedSamples") or [])
            if not muestras:
                raise RuntimeError(f"Veo no devolvió vídeo (posible filtro de seguridad): {str(op.get('response'))[:300]}")
            uri = muestras[0]["video"]["uri"]
            with httpx.Client(timeout=300, transport=_TRANSPORT, follow_redirects=True, headers={"x-goog-api-key": _key()}) as c:
                r = c.get(uri)
            r.raise_for_status()
            return r.content
        progreso("Veo generando…")
        time.sleep(10)
    raise RuntimeError("Veo no terminó en 15 minutos.")


def _silencio_wav(segundos: float, rate: int = 24000) -> bytes:
    return pcm_a_wav(struct.pack("<h", 0) * int(rate * segundos), rate)
