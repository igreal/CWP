"""Compositor de bloques visuales a partir de respuestas MCP (modo híbrido)."""
from __future__ import annotations

from typing import Any

from app.models.agent import Agent
from app.services.presentation_config import (
    DEFAULT_RESPONSE_CONFIG,
    DOSSIER_SECTIONS,
    FIELD_LABELS,
    resolve_tool_bindings,
)


def _unwrap_tool_payload(payload: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(payload, dict):
        return {}
    if payload.get("ok") and isinstance(payload.get("data"), dict):
        return payload["data"]
    return payload


def _label(key: str) -> str:
    return FIELD_LABELS.get(key, key.replace("_", " ").strip().title())


def _row(label: str, value: Any) -> dict[str, str] | None:
    if value is None or value == "":
        return None
    text = str(value).strip()
    if "superficie" in label.lower():
        try:
            text = f"{float(text.replace(',', '.')):.2f}"
        except ValueError:
            pass
    return {"label": label, "value": text}


def _dict_to_rows(data: dict[str, Any], keys: list[str] | None = None) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    items = keys or list(data.keys())
    for key in items:
        if key not in data:
            continue
        row = _row(_label(key), data.get(key))
        if row:
            rows.append(row)
    return rows


def _section_block(title: str, accent: str, rows: list[dict[str, str]], bullets: list[str] | None = None) -> dict[str, Any]:
    block: dict[str, Any] = {
        "type": "section",
        "template": "section_card",
        "title": title,
        "accent": accent,
    }
    if rows:
        block["rows"] = rows
    if bullets:
        block["bullets"] = bullets
    return block


def _compose_dossier(data: dict[str, Any]) -> list[dict[str, Any]]:
    bloques = data.get("bloques") or {}
    if not bloques:
        return []
    out: list[dict[str, Any]] = []
    for spec in DOSSIER_SECTIONS:
        key = spec["key"]
        raw = bloques.get(key)
        if raw is None:
            continue
        rows: list[dict[str, str]] = []
        bullets: list[str] = []
        if key == "informacion_propiedad" and isinstance(raw, dict):
            ficha = raw.get("datos_generales") or {}
            rows.extend(
                _dict_to_rows(
                    ficha,
                    ["ID_PRINEX", "NOMBRE_VIA", "NUMERO", "CODIGO_POSTAL", "SUPERFICIE", "ID_TIPOLOGIA_INMUEBLE"],
                )
            )
            resumen = raw.get("posesion_resumen") or {}
            rows.extend(_dict_to_rows(resumen, list(resumen.keys())))
        elif key == "estado_inmueble" and isinstance(raw, dict):
            if raw.get("ultima_observacion"):
                bullets.append(str(raw["ultima_observacion"]))
            ultimo = raw.get("ultimo_informe") or {}
            if isinstance(ultimo, dict) and ultimo.get("FECHA_INFORME"):
                bullets.append(f"Informe del {ultimo.get('FECHA_INFORME')}")
        elif key == "datos_judiciales" and isinstance(raw, dict):
            count = raw.get("count")
            if count is not None:
                rows.append({"label": "Expedientes", "value": str(count)})
            bullets.extend(_judicial_bullets(raw, max_items=5))
        elif key == "registro_catastro" and isinstance(raw, dict):
            rows.extend(_dict_to_rows(raw, ["REFERENCIA_CATASTRAL", "NUMERO_FINCA_REGISTRAL"]))
        elif key == "ex_tenant" and raw:
            rows.append({"label": "Contrato", "value": "Disponible" if raw else "Sin datos"})
        if rows or bullets:
            out.append(_section_block(spec["title"], spec["accent"], rows, bullets or None))
    return out


def _format_expediente_line(exp: dict[str, Any]) -> str:
    parts = [
        str(exp.get("tipo_procedimiento") or exp.get("Descripcion") or exp.get("IDExpediente") or "").strip(),
        str(exp.get("fase") or "").strip(),
        str(exp.get("juzgado") or "").strip(),
        str(exp.get("FechaAlta") or exp.get("FechaUltimaFase") or "").strip(),
    ]
    return " · ".join(p for p in parts if p)


def _judicial_bullets(raw: dict[str, Any], *, max_items: int = 5) -> list[str]:
    items = raw.get("expedientes_muestra") or raw.get("expedientes") or []
    total = raw.get("count")
    if total is None and items:
        total = len(items)
    seen: set[str] = set()
    bullets: list[str] = []
    for exp in items:
        if not isinstance(exp, dict):
            continue
        line = _format_expediente_line(exp)
        if not line or line in seen:
            continue
        seen.add(line)
        bullets.append(line)
        if len(bullets) >= max_items:
            break
    if total and int(total) > len(bullets):
        rest = int(total) - len(bullets)
        bullets.append(f"… y {rest} expediente(s) más (consulta detalle si lo necesitas)")
    return bullets


def _compose_judicial_list(data: dict[str, Any]) -> list[dict[str, Any]]:
    count = data.get("count", 0)
    rows = [_row("Total expedientes", count)] if count is not None else []
    bullets = _judicial_bullets(data, max_items=5)
    if not rows and not bullets:
        return []
    return [_section_block("Datos judiciales", "violet", [r for r in rows if r], bullets or None)]


def _compose_possession(data: dict[str, Any]) -> list[dict[str, Any]]:
    posesion = data.get("posesion") or {}
    if not isinstance(posesion, dict):
        return []
    keys = [
        "DESC_ESTADO_POSESION",
        "NUM_OCUPANTES_TOTALES",
        "NUMERO_FAMILIAS",
        "FECHA_ENTRADA",
        "DESC_ESTADO_NEGOCIACION",
    ]
    rows = _dict_to_rows(posesion, keys)
    if not rows:
        return []
    return [_section_block("Estado de posesión", "amber", rows)]


def _compose_asset_ficha(data: dict[str, Any]) -> list[dict[str, Any]]:
    ficha = data.get("ficha") or {}
    if not isinstance(ficha, dict):
        return []
    rows = _dict_to_rows(
        ficha,
        ["ID_PRINEX", "NOMBRE_VIA", "NUMERO", "CODIGO_POSTAL", "SUPERFICIE", "REFERENCIA_CATASTRAL"],
    )
    if not rows:
        return []
    return [_section_block("Datos del activo", "teal", rows)]


def _compose_occupancy_reports(data: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, str]] = []
    bullets: list[str] = []
    if data.get("ultima_observacion"):
        bullets.append(str(data["ultima_observacion"]))
    ultimo = data.get("ultimo_informe") or {}
    if isinstance(ultimo, dict):
        rows.extend(_dict_to_rows(ultimo, ["FECHA_INFORME", "OBSERVACIONES"]))
    for inf in (data.get("informes") or [])[:3]:
        if isinstance(inf, dict) and inf.get("OBSERVACIONES"):
            fecha = inf.get("FECHA_INFORME") or ""
            obs = str(inf.get("OBSERVACIONES")).strip()[:120]
            bullets.append(f"{fecha}: {obs}" if fecha else obs)
    if not rows and not bullets:
        return []
    return [_section_block("Informes de ocupación", "amber", rows, bullets or None)]


def _compose_tenant_contract(data: dict[str, Any]) -> list[dict[str, Any]]:
    contrato = data.get("contrato") or {}
    if not isinstance(contrato, dict) or not contrato:
        msg = data.get("message")
        if msg:
            row = _row("Estado", msg)
            return [_section_block("Alquiler / ex-inquilino", "blue", [row] if row else [])]
        return []
    keys = [k for k in ("Fecha_Inicio_Contrato", "Fecha_Fin_Contrato", "Renta", "Estado") if k in contrato]
    rows = _dict_to_rows(contrato, keys or list(contrato.keys())[:6])
    if not rows:
        rows = [_row("Contrato", "Registrado")]
    return [_section_block("Alquiler / ex-inquilino", "blue", rows)]


_RENDERERS = {
    "dossier": _compose_dossier,
    "judicial_list": _compose_judicial_list,
    "possession": _compose_possession,
    "asset_ficha": _compose_asset_ficha,
    "occupancy_reports": _compose_occupancy_reports,
    "tenant_contract": _compose_tenant_contract,
}


def compose_content_blocks(
    agent: Agent | None,
    tool_results: list[tuple[str, dict[str, Any]]],
) -> list[dict[str, Any]]:
    """Genera bloques visuales según response_config del agente y bindings de tools."""
    cfg = {**DEFAULT_RESPONSE_CONFIG, **(getattr(agent, "response_config", None) or {})}
    mode = str(cfg.get("mode") or "prose").lower()
    if mode not in ("hybrid", "structured"):
        return []

    bindings = resolve_tool_bindings(cfg)
    allowed = set(cfg.get("presentation_tools") or list(bindings.keys()))
    blocks: list[dict[str, Any]] = []
    seen_templates: set[str] = set()
    has_dossier_in_turn = any(
        name == "get_asset_full_dossier" and name in allowed for name, _ in tool_results
    )

    for tool_name, raw_payload in tool_results:
        if tool_name not in allowed:
            continue
        template = bindings.get(tool_name)
        if not template or template in seen_templates:
            continue
        if template == "judicial_list" and has_dossier_in_turn:
            continue
        renderer = _RENDERERS.get(template)
        if not renderer:
            continue
        data = _unwrap_tool_payload(raw_payload)
        rendered = renderer(data)
        if rendered:
            blocks.extend(rendered)
            if template == "dossier":
                seen_templates.add("dossier")
                seen_templates.add("judicial_list")
            else:
                seen_templates.add(template)

    return blocks
