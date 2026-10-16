"""Convierte tools MCP de CWP en schemas OpenAI function calling."""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

from app.core.mcp_governance import is_offered_to_model
from app.models.agent import Agent
from app.models.mcp_server import McpServer
from app.models.mcp_tool import McpTool
from app.services.published_examples import EXAMPLE_CODE_FORMAT

_CODIGO_PARAM = {
    "type": "string",
    "description": (
        f"ID Prinex del activo inmobiliario. Formato: {EXAMPLE_CODE_FORMAT} "
        "(último segmento puede ser alfanumérico). Lo aporta el usuario o el contexto; no hay códigos fijos."
    ),
}

_EXTRA_PARAMS: dict[str, dict[str, Any]] = {
    "resolve_asset_id": {
        "query": {
            "type": "string",
            "description": "ID Prinex, fragmento, referencia catastral o dirección postal (calle, ej. «Gran Vía 12, Madrid»).",
        },
        "limit": {
            "type": "integer",
            "description": "Máximo de coincidencias (1-50).",
        },
    },
    "get_asset_full_dossier": {
        "query": {
            "type": "string",
            "description": "ID Prinex o consulta de activo para componer la ficha completa.",
        },
    },
    "search_activos": {
        "codigo_fragment": {
            "type": "string",
            "description": (
                "Fragmento opcional del ID Prinex (último o penúltimo segmento, o sufijo numérico). "
                "Lo aporta el usuario o el contexto; no hay fragmento fijo."
            ),
        },
        "prefijo": {
            "type": "string",
            "description": "Prefijo Prinex de familia: AP (Parking) o VI (Vivienda).",
        },
        "tipologia": {
            "type": "string",
            "description": "Término natural: parking/plaza/garaje → AP; vivienda/piso/casa → VI.",
        },
        "provincia": {
            "type": "string",
            "description": "Provincia del activo (ej. VALLADOLID, MADRID). Combinable con prefijo y fragmento.",
        },
        "cp": {
            "type": "string",
            "description": "Código postal del activo (5 dígitos).",
        },
        "localidad": {
            "type": "string",
            "description": "Localidad o municipio (texto en dirección).",
        },
        "calle": {
            "type": "string",
            "description": "Nombre de calle o dirección postal (ej. Gran Vía, Calle Mayor 12). Combinable con localidad/provincia/CP.",
        },
        "codigo_match": {
            "type": "string",
            "description": "Modo de coincidencia del fragmento: contains (default), suffix (acaba en), prefix.",
        },
        "count_only": {
            "type": "boolean",
            "description": "Si true, devuelve solo el total sin listar activos.",
        },
        "limit": {
            "type": "integer",
            "description": "Máximo de resultados (1-50).",
        },
    },
    "get_occupancy_reports": {
        "codigo_prinex": _CODIGO_PARAM,
        "limit": {
            "type": "integer",
            "description": "Máximo de informes (1-25).",
        },
    },
    "get_expediente_sae": {
        "expediente_id": {
            "type": "string",
            "description": "Identificador o número del expediente judicial en SAE.",
        }
    },
    "excel_metadatos": {
        "file_id": {"type": "string", "description": "file_id del Excel en el contexto del ciclo."},
    },
    "excel_rango": {
        "file_id": {"type": "string", "description": "file_id del Excel en el contexto del ciclo."},
        "hoja": {
            "type": "string",
            "description": (
                "Nombre de hoja o índice 0-based (0 = primera). Si se omite, la primera. "
                "No envíes cadena vacía."
            ),
        },
        "desde": {
            "type": "string",
            "description": (
                "Celda inicial en notación A1 (default A1). "
                "Si la skill dice que la cabecera no está en la fila 1, usa esa celda."
            ),
        },
        "hasta": {
            "type": "string",
            "description": "Celda final en notación A1. Vacío = final de hoja, acotado por presupuesto de celdas.",
        },
    },
    "excel_validar": {
        "file_id": {"type": "string", "description": "file_id del Excel en el contexto del ciclo."},
        "plantilla": {
            "type": "string",
            "description": (
                "Preset estructural: perimetro, tres_pestanas, tubo, stock. "
                "No fija nombres de columna. tres_pestanas/stock: 3 u 1 hojas, "
                "bloque superior, filas 3-4 vacías, cabecera en fila 5. "
                "tubo: 1 hoja, cabecera en fila 1. Las columnas se piden con columnas_json."
            ),
        },
        "hojas_min": {"type": "integer", "description": "Mínimo de hojas si no usas plantilla."},
        "columnas_json": {
            "type": "string",
            "description": "Lista JSON de columnas exigidas en la fila de cabecera (no siempre A1).",
        },
        "cabecera_fila": {
            "type": "integer",
            "description": "Fila 1-based donde debe estar la cabecera. Sobrescribe el preset.",
        },
        "filas_vacias_json": {
            "type": "string",
            "description": "Lista JSON de filas que deben estar vacías (ej. [3,4]).",
        },
        "columnas_exactas": {
            "type": "boolean",
            "description": "Si true, la cabecera debe coincidir en orden con columnas_json.",
        },
    },
    "excel_escribir": {
        "nombre": {"type": "string", "description": "Nombre del .xlsx (ej. tubo.xlsx)."},
        "hojas_ref": {
            "type": "string",
            "description": (
                "Lista JSON de referencias a tools anteriores del mismo ciclo: "
                '[{"hoja":"Datos","desde":"paso:7","columnas":["ID",...],'
                '"filtro":{"COL":"valor"},'
                '"cruzar":{"desde":"paso:6","clave_izq":"ID_IZQ","clave_der":"ID_DER",'
                '"traer":["COL_A","COL_B"]},'
                '"derivadas":[{"nombre":"DEST","de":"ORIG"},'
                '{"nombre":"P1","de":"ORIG","separar":"-","parte":1},'
                '{"nombre":"FIJO","constante":"x"}],'
                '"cabecera_fila":5,'
                '"encabezado":{"desde":"paso:4","filas":4}}]. '
                "El modelo nombra la hoja, el paso, un filtro, un cruce y derivadas opcionales; "
                "Kiril inyecta las filas. "
                "filtro: clave = columna del resultado, valor = literal o lista (OR); "
                "varias claves, AND. Comparación exacta de texto. "
                "cruzar: left join con otro paso (clave_izq del actual = clave_der del otro); "
                "traer añade esas columnas. Sin match, celdas vacías. No explota filas. "
                "derivadas (tres formas, ni una más): {nombre, de} copia; "
                "{nombre, de, separar, parte} parte por el separador y toma el segmento N "
                "(1-based); {nombre, constante} valor fijo. "
                "Orden: filtro, cruzar, derivadas, columnas. "
                "«columnas» es la proyección que se escribe: si hay derivadas, "
                "inclúyelas por nombre; si solo pones las de origen, las derivadas no salen "
                "y la tool falla. Sin columnas, todas en el orden del resultado. "
                "cabecera_fila: fila 1-based donde aterriza la cabecera de la tabla "
                "(1 = A1; 5 = bloque superior + 2 vacías + cabecera). "
                "encabezado: {desde:paso:N, filas:K} copia las K primeras filas de otro paso "
                "encima de la tabla (bloque de título u otras filas previas a la cabecera). "
                "Sin encabezado, se rellenan filas vacías hasta cabecera_fila."
            ),
        },
        "hojas_json": {
            "type": "string",
            "description": (
                "Tablas pequeñas que construyes tú: "
                "[{nombre, filas: [[encabezados], [fila], ...], cabecera_fila, encabezado}]. "
                "cabecera_fila/encabezado igual que en hojas_ref (encabezado aquí es lista de filas). "
                "No copies el resultado de otra tool: usa hojas_ref."
            ),
        },
        "key": {"type": "string", "description": "Clave del contexto donde queda la referencia."},
        "kind": {"type": "string", "description": "producto o evidencia."},
        "plantilla_file_id": {
            "type": "string",
            "description": (
                "file_id de un .xlsx de plantilla (traído con obtener_fichero_conocimiento). "
                "Se rellena ese libro conservando colores, anchos, formatos de número y "
                "autofiltro. Sin él, se crea un libro en blanco."
            ),
        },
    },
    "fs_listar": {
        "ruta": {"type": "string", "description": "Ruta relativa al sandbox (inbox, work, deposito)."},
    },
    "fs_depositar": {
        "file_id": {"type": "string", "description": "file_id del fichero del ciclo a depositar."},
        "nombre": {"type": "string", "description": "Nombre de destino en deposito/."},
    },
    "fs_recoger": {
        "ruta": {"type": "string", "description": "Ruta relativa del fichero o ZIP en el sandbox."},
        "key": {"type": "string", "description": "Clave del contexto para la evidencia (sha256)."},
    },
    "fs_sanear_nombre": {
        "nombre": {"type": "string", "description": "Nombre a normalizar."},
    },
    "fs_renombrar": {
        "origen": {"type": "string", "description": "Ruta relativa en inbox/ o work/."},
        "destino": {"type": "string", "description": "Nueva ruta relativa en inbox/ o work/."},
    },
    "query_bucket_vays": {
        "ids_sareb": {
            "type": "string",
            "description": (
                "IDs SAREB del perímetro (columna A), separados por coma. "
                "Formato: entero de 4 a 8 dígitos. Los aporta el perímetro del ciclo; "
                "no hay IDs fijos. La query es fija: solo cambian los IDs."
            ),
        },
    },
    "datos_basicos_inmueble": {
        "codigos_inmueble": {
            "type": "string",
            "description": (
                "Códigos de inmueble completos (salen del bucket), separados por coma. "
                f"Formato: {EXAMPLE_CODE_FORMAT}. Los aporta el bucket del ciclo; "
                "no hay códigos fijos. Pestaña PS."
            ),
        },
    },
}

_QUERY_ONLY_TOOLS = {"resolve_asset_id", "get_asset_full_dossier"}


_HIDDEN_TOOL_PARAMS = {
    "content_base64",
    "_content_base64",
    "_cwp_artifact",
    "hojas_payload",
    "plantilla_base64",
    "cwp_ctx",
}
_PASO_REF_SKIP_PARAMS = {
    *_HIDDEN_TOOL_PARAMS,
    "file_id",
    "plantilla_file_id",
    "hojas_ref",
    "hojas_json",
    "desde",
    "hasta",
}

_PASO_REF_OBJECT = {
    "type": "object",
    "description": (
        "Referencia a un paso anterior del mismo ciclo. "
        "Kiril inyecta los valores de esa columna; no copies el resultado."
    ),
    "properties": {
        "desde": {
            "type": "string",
            "description": "paso:N del mismo ciclo (N = seq del paso que devolvió las filas).",
        },
        "columna": {
            "type": "string",
            "description": "Nombre de la columna en el resultado de ese paso.",
        },
    },
    "required": ["desde", "columna"],
    "additionalProperties": False,
}


def _with_paso_ref_alt(schema: dict[str, Any]) -> dict[str, Any]:
    """El modelo puede pasar el literal o {desde, columna}. CWP resuelve lo segundo."""
    props = schema.get("properties")
    if not isinstance(props, dict):
        return schema
    updated: dict[str, Any] = {}
    changed = False
    for name, spec in props.items():
        if name in _PASO_REF_SKIP_PARAMS or not isinstance(spec, dict):
            updated[name] = spec
            continue
        if spec.get("type") != "string" and "anyOf" not in spec and "oneOf" not in spec:
            updated[name] = spec
            continue
        if spec.get("type") != "string":
            updated[name] = spec
            continue
        updated[name] = {
            "anyOf": [
                {k: v for k, v in spec.items()},
                _PASO_REF_OBJECT,
            ]
        }
        changed = True
    if not changed:
        return schema
    return {**schema, "properties": updated}


def _schema_from_discover(tool: McpTool) -> dict[str, Any] | None:
    raw = getattr(tool, "input_schema", None)
    if not isinstance(raw, dict):
        return None
    if raw.get("type") == "object" and isinstance(raw.get("properties"), dict):
        return _strip_hidden_params(raw)
    if isinstance(raw.get("properties"), dict):
        return _strip_hidden_params({"type": "object", **raw})
    return None


def _strip_hidden_params(schema: dict[str, Any]) -> dict[str, Any]:
    """El modelo no debe ver el canal de binarios entre CWP y el MCP."""
    props = schema.get("properties")
    if not isinstance(props, dict):
        return schema
    cleaned = {k: v for k, v in props.items() if k not in _HIDDEN_TOOL_PARAMS}
    out = {**schema, "properties": cleaned}
    required = schema.get("required")
    if isinstance(required, list):
        out["required"] = [k for k in required if k not in _HIDDEN_TOOL_PARAMS]
    return out


def required_string_arg_problems(
    tool: McpTool, args: dict[str, Any]
) -> tuple[list[str], list[str]]:
    """Obligatorios ausentes y obligatorios que llegan como cadena vacía."""
    schema = tool_parameters(tool)
    required = schema.get("required") or []
    missing: list[str] = []
    empty: list[str] = []
    for key in required:
        if key not in args or args[key] is None:
            missing.append(str(key))
            continue
        val = args[key]
        if isinstance(val, str) and val.strip() == "":
            empty.append(str(key))
    return missing, empty


def empty_required_string_args(tool: McpTool, args: dict[str, Any]) -> list[str]:
    """Nombres de argumentos obligatorios ausentes o en cadena vacía."""
    missing, empty = required_string_arg_problems(tool, args)
    return missing + empty


def coerce_tool_args(tool: McpTool | None, args: dict[str, Any]) -> dict[str, Any]:
    """El modelo manda a menudo CP o códigos como número. Si el schema pide string, coerciona."""
    if tool is None or not args:
        return args
    props = (tool_parameters(tool).get("properties") or {})
    out = dict(args)
    for key, value in args.items():
        spec = props.get(key)
        if not isinstance(spec, dict):
            continue
        expected = spec.get("type")
        types = expected if isinstance(expected, list) else [expected]
        if "string" in types and isinstance(value, (int, float)) and not isinstance(value, bool):
            if isinstance(value, float) and value.is_integer():
                out[key] = str(int(value))
            elif isinstance(value, int):
                out[key] = str(value)
        elif "integer" in types and isinstance(value, str) and value.strip().lstrip("-").isdigit():
            out[key] = int(value.strip())
        elif "integer" in types and isinstance(value, float) and value.is_integer():
            out[key] = int(value)
    return out


def required_args_error(tool: McpTool, args: dict[str, Any]) -> str | None:
    """Mensaje en castellano. None si no falta nada."""
    missing, empty = required_string_arg_problems(tool, args)
    if not missing and not empty:
        return None
    if len(missing) == 1 and not empty:
        return f"{missing[0]} es obligatorio"
    if len(empty) == 1 and not missing:
        return f"{empty[0]} es obligatorio y no puede estar vacío"
    if missing and not empty:
        return f"Faltan argumentos obligatorios: {', '.join(missing)}"
    if empty and not missing:
        return f"Argumentos obligatorios vacíos: {', '.join(empty)}"
    return f"Faltan argumentos obligatorios: {', '.join(missing + empty)}"


def tool_parameters(tool: McpTool) -> dict[str, Any]:
    if tool.name in _QUERY_ONLY_TOOLS:
        props = dict(_EXTRA_PARAMS[tool.name])
        required = [k for k in props if k != "limit"]
        return {"type": "object", "properties": props, "required": required}
    if tool.name in _EXTRA_PARAMS:
        props = dict(_EXTRA_PARAMS[tool.name])
        optional = {
            "limit", "count_only", "codigo_match",
            "hoja", "desde", "hasta",
            "plantilla", "hojas_min", "columnas_json",
            "cabecera_fila", "filas_vacias_json", "columnas_exactas",
            "key", "kind", "ruta", "nombre",
        }
        if tool.name == "search_activos":
            optional = set(props.keys())
        if tool.name == "excel_escribir":
            optional = {"key", "kind", "hojas_json", "hojas_ref", "plantilla_file_id"}
        if tool.name == "fs_listar":
            optional = set(props.keys())
        if tool.name == "fs_sanear_nombre":
            optional = set()
        required = [k for k in props if k not in optional]
        return {"type": "object", "properties": props, "required": required}
    discovered = _schema_from_discover(tool)
    if discovered is not None:
        return discovered
    props: dict[str, Any] = {"codigo_prinex": _CODIGO_PARAM}
    required = ["codigo_prinex"]
    extra = _EXTRA_PARAMS.get(tool.name, {})
    props.update(extra)
    required.extend(k for k in extra if k not in required and k != "limit")
    return {"type": "object", "properties": props, "required": required}


def tool_to_openai_schema(tool: McpTool) -> dict[str, Any]:
    return {
        "type": "function",
        "function": {
            "name": tool.name,
            "description": tool.description or tool.name,
            "parameters": _with_paso_ref_alt(tool_parameters(tool)),
        },
    }


def build_openai_tools(
    servers: dict[str, McpServer],
    agent: Agent | None = None,
    is_tool_allowed: Callable[[McpTool, McpServer], bool] | None = None,
) -> tuple[list[dict[str, Any]], dict[str, McpServer], set[str]]:
    """Devuelve schemas OpenAI, mapa tool_name → servidor MCP y tools recortadas por permiso."""
    schemas: list[dict[str, Any]] = []
    registry: dict[str, McpServer] = {}
    restricted: set[str] = set()
    seen: set[str] = set()
    for server in servers.values():
        for tool in server.tools:
            if tool.name in seen:
                continue
            if not is_offered_to_model(tool.governance):
                continue
            if is_tool_allowed is not None and not is_tool_allowed(tool, server):
                restricted.add(tool.name)
                continue
            seen.add(tool.name)
            schemas.append(tool_to_openai_schema(tool))
            registry[tool.name] = server
    return schemas, registry, restricted