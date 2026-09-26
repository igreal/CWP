"""Orquestador de ficha completa del activo (POC)."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable

from shared.pii import attach_pii_stats, merge_pii_stats
from shared.queries import asset_resolver, gdp, newmmt, prinex, sae


def _safe_call(fn: Callable[[], dict[str, Any]], label: str) -> tuple[str, dict[str, Any] | None, str | None]:
    try:
        return label, fn(), None
    except Exception as exc:
        return label, None, str(exc)


def get_asset_full_dossier(query: str) -> dict[str, Any]:
    """Compone la ficha en bloques (propiedad, estado, judicial, registro)."""
    resolved = asset_resolver.resolve_asset_id(query)
    codigo = resolved.get("normalized_id")
    if not codigo and resolved.get("matches"):
        codigo = str(resolved["matches"][0].get("Codigo") or "").strip()
    if not codigo:
        payload = {
            "query": query,
            "codigo_prinex": None,
            "exists": False,
            "resolucion": resolved,
            "message": resolved.get("message") or "Activo no encontrado.",
        }
        if resolved.get("ok") is False:
            payload["ok"] = False
            payload["error"] = resolved.get("error") or payload["message"]
        return payload

    tasks = {
        "general": lambda: newmmt.get_asset_general(codigo),
        "cartera": lambda: prinex.get_cartera_activo(codigo),
        "registro": lambda: gdp.get_asset_registro_catastro(codigo),
        "posesion": lambda: gdp.get_possession_status(codigo),
        "informes": lambda: gdp.get_occupancy_reports(codigo),
        "judicial": lambda: sae.list_expedientes_sae(codigo),
        "alquiler": lambda: prinex.get_tenant_contract(codigo),
    }

    results: dict[str, dict[str, Any] | None] = {}
    errors: dict[str, str] = {}
    with ThreadPoolExecutor(max_workers=len(tasks)) as pool:
        futures = {pool.submit(_safe_call, fn, name): name for name, fn in tasks.items()}
        for future in futures:
            label, data, err = future.result()
            results[label] = data
            if err:
                errors[label] = err

    general = results.get("general") or {}
    cartera = results.get("cartera") or {}
    posesion = results.get("posesion") or {}
    informes = results.get("informes") or {}
    judicial = results.get("judicial") or {}

    bloques = {
        "informacion_propiedad": {
            "datos_generales": general.get("ficha"),
            "cartera": cartera.get("carteras"),
            "posesion_resumen": {
                "estado_posesion": (posesion.get("posesion") or {}).get("DESC_ESTADO_POSESION"),
                "numero_familias": (posesion.get("posesion") or {}).get("NUMERO_FAMILIAS"),
                "estado_negociacion": (posesion.get("posesion") or {}).get("DESC_ESTADO_NEGOCIACION"),
                "incentivo": (posesion.get("propuesta_sancion") or {}).get("incentivo_ofrecido"),
            },
        },
        "estado_inmueble": {
            "ultima_observacion": informes.get("ultima_observacion"),
            "ultimo_informe": informes.get("ultimo_informe"),
            "historico": informes.get("informes"),
        },
        "datos_judiciales": {
            "expedientes": judicial.get("expedientes_muestra"),
            "count": judicial.get("count"),
            "tiene_expedientes": judicial.get("tiene_expedientes"),
            "message": judicial.get("message") or judicial.get("error"),
        },
        "registro_catastro": (results.get("registro") or {}).get("registro_catastro"),
        "ex_tenant": (results.get("alquiler") or {}).get("contrato"),
    }

    fuentes_ok = [k for k, v in results.items() if v and not (isinstance(v, dict) and v.get("error"))]
    fuentes_ko = list(errors.keys())

    return attach_pii_stats(
        {
            "query": query,
            "codigo_prinex": codigo,
            "exists": True,
            "resolucion": resolved,
            "bloques": bloques,
            "fuentes_consultadas": fuentes_ok,
            "fuentes_no_disponibles": fuentes_ko,
            "errores": errors,
            "message": None,
        },
        merge_pii_stats(resolved, *results.values()),
    )
