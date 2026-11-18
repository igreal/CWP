"""Resume seguro del resultado de una tool para la traza del ciclo.

El JSON de una tool puede traer miles de filas de negocio y ``content_base64``
de ficheros enteros. Aquí solo salen ``ok``, el error saneado, la duración y
la referencia del artefacto. Respeta ``HIDDEN_RESULT_KEYS``.
"""
from __future__ import annotations

import json
from typing import Any

from app.services.mcp_artifacts import ARTIFACT_KEY, HIDDEN_RESULT_KEYS
from app.services.pii_policy import mask_person_patterns_in_text
from app.services.untrusted_input import sanitize_untrusted_text

TOOL_ERROR_MAX_CHARS = 300
SUMMARY_LIST_MAX = 30
SUMMARY_COUNT_KEYS = ("total", "ids_pedidos")


def _parse_tool_json(content: str) -> dict[str, Any]:
    try:
        parsed = json.loads(content)
    except (json.JSONDecodeError, TypeError):
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _inner_payload(parsed: dict[str, Any]) -> dict[str, Any]:
    """El cliente MCP envuelve el JSON de la tool en ``data``. Las internas no."""
    data = parsed.get("data")
    return data if isinstance(data, dict) else parsed


def _stringify_error(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, (list, dict)):
        return json.dumps(value, ensure_ascii=False, default=str)
    return str(value)


def _safe_error_text(value: Any) -> str | None:
    raw = _stringify_error(value).strip()
    if not raw:
        return None
    cleaned = sanitize_untrusted_text(raw, max_chars=TOOL_ERROR_MAX_CHARS)
    cleaned = mask_person_patterns_in_text(cleaned)
    return cleaned or None


def _artifact_ref(payload: dict[str, Any]) -> dict[str, str] | None:
    """Nombre y file_id. Nunca el binario ni claves de ``HIDDEN_RESULT_KEYS``."""
    candidates: list[dict[str, Any]] = []
    fichero = payload.get("fichero")
    if isinstance(fichero, dict):
        candidates.append(fichero)
    raw = payload.get(ARTIFACT_KEY)
    if isinstance(raw, dict):
        candidates.append(raw)

    for item in candidates:
        nombre = item.get("nombre") or item.get("filename")
        file_id = item.get("file_id") or item.get("id")
        ref: dict[str, str] = {}
        if nombre:
            ref["nombre"] = str(nombre)
        if file_id:
            ref["file_id"] = str(file_id)
        if ref:
            return ref
    return None


def summarize_tool_result(
    content: str,
    *,
    duration_ms: int | None = None,
    raised: BaseException | None = None,
) -> dict[str, Any]:
    """Campos seguros del resultado. ``ok`` es el de la tool, no el del transporte.

    Si el JSON trae ``ok`` (en ``data`` o en la raíz), se usa ese valor. Si no,
    ``true`` cuando no hubo excepción. El error se sanea y se trunca: viene de
    fuera y puede arrastrar contenido del bucket.
    """
    parsed = _parse_tool_json(content)
    payload = _inner_payload(parsed)

    if raised is not None:
        ok = False
        error = _safe_error_text(raised)
    elif "ok" in payload:
        ok = bool(payload["ok"])
        error = _safe_error_text(payload.get("error") or parsed.get("error")) if not ok else None
    elif "ok" in parsed:
        ok = bool(parsed["ok"])
        error = _safe_error_text(parsed.get("error") or payload.get("error")) if not ok else None
    else:
        ok = True
        error = None

    artifact = (_artifact_ref(payload) or _artifact_ref(parsed)) if ok else None

    out: dict[str, Any] = {"ok": ok}
    if error:
        out["error"] = error
    if duration_ms is not None:
        out["duration_ms"] = max(0, int(duration_ms))
    if artifact:
        out["artifact"] = artifact
    out.update(_result_counts(payload) or _result_counts(parsed))
    # Defensa: por si alguien añade campos del payload más adelante.
    for hidden in HIDDEN_RESULT_KEYS:
        out.pop(hidden, None)
        if isinstance(out.get("artifact"), dict):
            out["artifact"].pop(hidden, None)
    return out


def _result_counts(payload: dict[str, Any]) -> dict[str, Any]:
    """total / sin_resultado / warning: el resumen que la traza puede enseñar."""
    extra: dict[str, Any] = {}
    for key in SUMMARY_COUNT_KEYS:
        val = payload.get(key)
        if isinstance(val, bool) or not isinstance(val, (int, float)):
            continue
        extra[key] = int(val)
    warning = _safe_error_text(payload.get("warning"))
    if warning:
        extra["warning"] = warning
    refs = payload.get("referencias")
    if isinstance(refs, list):
        clean_refs: list[dict[str, Any]] = []
        for item in refs:
            if not isinstance(item, dict):
                continue
            ref = {
                k: item[k]
                for k in (
                    "hoja", "desde", "columnas", "filtro", "derivadas",
                    "filas_entrada", "filas_salida", "derivadas_n",
                )
                if item.get(k) not in (None, "", [])
            }
            if ref:
                clean_refs.append(ref)
        if clean_refs:
            extra["referencias"] = clean_refs
    if payload.get("truncado") is True:
        extra["truncado"] = True
    aviso = _safe_error_text(payload.get("aviso"))
    if aviso:
        extra["aviso"] = aviso
    missing = payload.get("sin_resultado")
    if isinstance(missing, list):
        items = [_safe_error_text(item) or str(item) for item in missing[:SUMMARY_LIST_MAX]]
        extra["sin_resultado"] = items
        extra["sin_resultado_total"] = len(missing)
    return extra


def audit_tool_detail(name: str, outcome: dict[str, Any]) -> str:
    """Texto de auditoría: ``excel_escribir · ok`` o ``excel_escribir · ERROR: …``."""
    if outcome.get("ok"):
        return f"{name} · ok"
    error = outcome.get("error") or "sin detalle"
    return f"{name} · ERROR: {error}"
