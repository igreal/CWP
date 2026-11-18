"""Bindings tool → plantilla de presentación (config sincronizable, no hardcode por agente)."""

from __future__ import annotations

from typing import Any

TOOL_PRESENTATION: dict[str, str] = {
    "get_asset_full_dossier": "dossier",
    "list_expedientes_sae": "judicial_list",
    "get_possession_status": "possession",
    "get_asset_general": "asset_ficha",
    "get_ficha_activo": "asset_ficha",
    "get_occupancy_reports": "occupancy_reports",
    "get_tenant_contract": "tenant_contract",
}

PRESENTATION_MODES = ("hybrid", "structured", "prose")

DOSSIER_SECTIONS: list[dict[str, str]] = [
    {"key": "informacion_propiedad", "title": "Información sobre la propiedad", "accent": "teal"},
    {"key": "estado_inmueble", "title": "Estado del inmueble", "accent": "amber"},
    {"key": "datos_judiciales", "title": "Datos judiciales", "accent": "violet"},
    {"key": "registro_catastro", "title": "Registro y catastro", "accent": "teal"},
    {"key": "ex_tenant", "title": "Alquiler / ex-inquilino", "accent": "blue"},
]

FIELD_LABELS: dict[str, str] = {
    "ID_PRINEX": "Código Prinex",
    "NOMBRE_VIA": "Vía",
    "NUMERO": "Número",
    "CODIGO_POSTAL": "Código postal",
    "REFERENCIA_CATASTRAL": "Referencia catastral",
    "SUPERFICIE": "Superficie (m²)",
    "ID_TIPOLOGIA_INMUEBLE": "Tipología",
    "DESC_ESTADO_POSESION": "Estado de posesión",
    "NUMERO_FAMILIAS": "Familias",
    "NUM_OCUPANTES_TOTALES": "Ocupantes totales",
    "DESC_ESTADO_NEGOCIACION": "Negociación",
    "Descripcion": "Descripción",
    "FechaAlta": "Fecha de alta",
    "Observaciones": "Observaciones",
    "ultima_observacion": "Última observación",
    "tipo_procedimiento": "Tipo procedimiento",
    "fase": "Fase",
    "juzgado": "Juzgado",
    "procurador": "Procurador",
    "gestor_judicial": "Gestor judicial",
    "FECHA_INFORME": "Fecha informe",
    "Fecha_Inicio_Contrato": "Inicio contrato",
    "Fecha_Fin_Contrato": "Fin contrato",
}

DEFAULT_RESPONSE_CONFIG: dict[str, Any] = {
    "mode": "hybrid",
    "show_trace_in_html": True,
    "presentation_tools": list(TOOL_PRESENTATION.keys()),
    "presentation_bindings": {},
}


def resolve_tool_bindings(response_config: dict[str, Any] | None) -> dict[str, str]:
    cfg = response_config or {}
    custom = cfg.get("presentation_bindings") or {}
    if not isinstance(custom, dict):
        custom = {}
    return {**TOOL_PRESENTATION, **{k: str(v) for k, v in custom.items() if v}}


def merge_response_config(existing: dict[str, Any] | None, script_defaults: dict[str, Any]) -> dict[str, Any]:
    """Merge script defaults preservando overrides de consola."""
    base = {**DEFAULT_RESPONSE_CONFIG, **script_defaults}
    current = existing or {}
    preserved_keys = ("mode", "show_trace_in_html", "presentation_tools", "presentation_bindings")
    merged = {**base}
    for key in preserved_keys:
        if key in current and current[key] is not None:
            merged[key] = current[key]
    return merged
