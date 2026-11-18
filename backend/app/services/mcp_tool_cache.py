"""Cache Redis de respuestas MCP por tool+argumentos (TTL configurable)."""
from __future__ import annotations

import hashlib
import json
from typing import Any

from app.core.config import settings
from app.core.logger import get_logger

logger = get_logger(__name__)

# v2: invalida entradas previas; dossier compuesto excluido del cache
# v3: la clave incluye el departamento (CWP 9: mismos agentes y llamadas en varios departamentos)
_CACHE_VERSION = "v3"

# Orquestadores / búsquedas: no cachear (composición multi-fuente o resultados amplios)
TOOLS_SKIP_CACHE = frozenset(
    {
        "get_asset_full_dossier",
        "search_activos",
        "resolve_asset_id",
        "excel_escribir",
        "fs_listar",
        "fs_depositar",
        "fs_renombrar",
        "fs_recoger",
        "inv_fecha",  # la fecha y hora no se pueden servir de una caché de 15 min
        "listar_destinos",
    }
)

# Prefijos sin cache: ficheros (fs_) y afiliación (af_), cuyo estado local cambia
# (programas.yaml, catálogo, enlaces, ingresos) y debe leerse siempre en vivo; y el estado
# editorial de MCP-CONTENIDOS (backlog, piezas, registros, cuentas, publicaciones) y la carpeta
# de pieza de MCP-MEDIA, que los agentes leen justo después de escribir.
TOOL_PREFIXES_SKIP_CACHE = (
    "fs_", "af_",
    "pieza_", "backlog_", "registro_", "serie_", "cuenta_", "publicacion_", "contenidos_",
)


def _redis():
    try:
        from app.core.security import get_redis_client

        return get_redis_client()
    except Exception:
        return None


def should_cache_tool(tool_name: str) -> bool:
    if not settings.MCP_TOOL_CACHE_ENABLED:
        return False
    name = (tool_name or "").strip()
    if name in TOOLS_SKIP_CACHE or name.startswith(TOOL_PREFIXES_SKIP_CACHE):
        return False
    return True


def _tenant_key() -> str:
    from app.core.tenancy import current_tenant_id

    tid = current_tenant_id()
    return str(tid) if tid else "-"


def _department_key() -> str:
    """Las tools de dominio reciben el departamento en cwp_ctx, que no forma parte de los
    argumentos: sin esto, dos departamentos con la misma llamada compartirían respuesta."""
    from app.core.tenancy import current_department_id

    did = current_department_id()
    return str(did) if did else "-"


def cache_key(server_slug: str, tool_name: str, arguments: dict[str, Any]) -> str:
    payload = json.dumps(
        {
            "v": _CACHE_VERSION,
            "tenant": _tenant_key(),
            "department": _department_key(),
            "server": server_slug,
            "tool": tool_name,
            "args": {k: v for k, v in arguments.items() if k != "cwp_ctx"},
        },
        sort_keys=True,
        ensure_ascii=False,
        default=str,
    )
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return f"mcp:tool:{_CACHE_VERSION}:{digest}"


def get_cached(server_slug: str, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any] | None:
    if not should_cache_tool(tool_name):
        return None
    client = _redis()
    if not client:
        return None
    try:
        raw = client.get(cache_key(server_slug, tool_name, arguments))
        if not raw:
            return None
        data = json.loads(raw)
        if isinstance(data, dict):
            data["_from_cache"] = True
        return data
    except Exception as exc:
        logger.debug("MCP cache read skip", extra_data={"error": str(exc)})
        return None


def set_cached(server_slug: str, tool_name: str, arguments: dict[str, Any], result: dict[str, Any]) -> None:
    if not should_cache_tool(tool_name):
        return
    if not result.get("ok"):
        return
    client = _redis()
    if not client:
        return
    try:
        to_store = {k: v for k, v in result.items() if k != "_from_cache"}
        client.setex(
            cache_key(server_slug, tool_name, arguments),
            settings.MCP_TOOL_CACHE_TTL_SECONDS,
            json.dumps(to_store, ensure_ascii=False, default=str),
        )
    except Exception as exc:
        logger.debug("MCP cache write skip", extra_data={"error": str(exc)})


def clear_all_mcp_tool_cache() -> int:
    """Elimina claves mcp:tool:* (útil tras cambios de schema MCP)."""
    client = _redis()
    if not client:
        return 0
    deleted = 0
    for key in client.scan_iter(match="mcp:tool:*"):
        client.delete(key)
        deleted += 1
    return deleted
