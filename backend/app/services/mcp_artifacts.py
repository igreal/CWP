"""Puente entre tools MCP que producen/leen ficheros y el registro de la plataforma.

El binario viaja por el canal MCP (SSE), nunca por el modelo. CWP hidrata
``file_id`` → ``content_base64`` antes de llamar, y si la respuesta trae
``_cwp_artifact`` lo registra (ciclo o conversación) y deja solo la referencia.

Las filas de un Excel de trabajo siguen la misma regla: el modelo nombra el paso
(``hojas_ref`` / ``paso:N``); CWP inyecta ``hojas_payload`` por el canal MCP.

Los argumentos de entrada también: el modelo nombra ``{desde: paso:N, columna}``
y CWP sustituye por los valores reales. No sabe qué es cada columna; solo
resuelve «la columna X del paso N».
"""
from __future__ import annotations

import base64
import json
import re
from typing import Any

from sqlalchemy.orm import Session

from app.core.logger import get_logger
from app.models.agent import Agent
from app.models.agent_run import AgentRun, AgentRunStep
from app.models.conversation import ConversationSession
from app.services.conversation_file_service import (
    conversation_file_ref,
    get_conversation_file,
    load_conversation_file_content,
    save_conversation_file,
)
from app.services.run_file_service import (
    file_ref,
    get_run_file,
    load_run_file_content,
    save_run_file,
)
from app.services.run_file_storage import RunFileStorageError, get_run_file_storage

logger = get_logger(__name__)

ARTIFACT_KEY = "_cwp_artifact"
CONTENT_B64_KEY = "content_base64"
HOJAS_PAYLOAD_KEY = "hojas_payload"
HIDDEN_RESULT_KEYS = (ARTIFACT_KEY, CONTENT_B64_KEY, "_content_base64", HOJAS_PAYLOAD_KEY)
HIDDEN_ARG_KEYS = {
    CONTENT_B64_KEY,
    "_content_base64",
    HOJAS_PAYLOAD_KEY,
    "hojas_json",
    "contenido_texto",
    "contenido_base64",
    "plantilla_base64",
    "cwp_ctx",
}

_ARG_REF_SKIP = {
    "hojas_ref",
    "hojas_json",
    HOJAS_PAYLOAD_KEY,
    CONTENT_B64_KEY,
    "_content_base64",
    "file_id",
    "plantilla_file_id",
    ARTIFACT_KEY,
    "contenido_texto",
    "contenido_base64",
    "plantilla_base64",
}

_PASO_RE = re.compile(r"^paso\s*:\s*(\d+)$", re.IGNORECASE)


def _is_run(owner: Any) -> bool:
    return isinstance(owner, AgentRun)


def _is_session(owner: Any) -> bool:
    return isinstance(owner, ConversationSession)


def tool_result_storage_ref(run_id: str, seq: int) -> str:
    return f"runs/{run_id}/pasos/{seq}.json"


def store_tool_result(run: AgentRun, seq: int, content: str) -> None:
    """Guarda el JSON completo del resultado. La traza solo ve el resumen."""
    if not getattr(run, "id", None) or not seq:
        return
    try:
        get_run_file_storage().save(
            tool_result_storage_ref(str(run.id), int(seq)),
            content.encode("utf-8"),
        )
    except Exception as exc:
        logger.warning("No se pudo guardar el resultado del paso %s: %s", seq, exc)


def load_tool_result(run: AgentRun, seq: int) -> dict[str, Any] | None:
    try:
        raw = get_run_file_storage().load(tool_result_storage_ref(str(run.id), int(seq)))
    except RunFileStorageError:
        return None
    try:
        parsed = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError, TypeError):
        return None
    return parsed if isinstance(parsed, dict) else None


def parse_paso_ref(desde: Any) -> int | None:
    token = str(desde or "").strip()
    if not token:
        return None
    match = _PASO_RE.match(token)
    if match:
        return int(match.group(1))
    if token.isdigit():
        return int(token)
    return None


TABLE_RESULT_KEYS = ("filas", "celdas", "rows")


def locate_result_table(payload: Any) -> tuple[dict[str, Any], str, list[Any]] | None:
    """Contenedor, clave y filas. Misma forma que query / excel_rango."""
    if not isinstance(payload, dict):
        return None
    inner = payload.get("data") if isinstance(payload.get("data"), dict) else payload
    if not isinstance(inner, dict):
        return None
    for key in TABLE_RESULT_KEYS:
        val = inner.get(key)
        if isinstance(val, list):
            return inner, key, val
    return None


def extract_filas(payload: Any) -> list[Any] | None:
    """Misma forma que las tools de query / excel_rango: filas, celdas o rows."""
    located = locate_result_table(payload)
    return None if located is None else located[2]


AVAILABLE_COLUMNS_CAP = 20

def header_offset_read_hint(filas: list[Any], columna: str) -> str:
    """Si la primera fila parece título, no cabecera, pide releer el rango que diga la skill."""
    names = result_column_names(filas)
    if not names:
        return ""
    first = str(names[0]).strip()
    first_l = first.lower()
    looks_title = (
        " " in first_l
        or len(first_l) > 40
        or first_l in {"particularidades", "particularidad", "titulo", "título", "plazo"}
    )
    if not looks_title:
        return ""
    return (
        f" La primera fila no parece cabecera (empieza por «{first}»). "
        f"La columna {columna} suele estar más abajo. "
        "Vuelve a leer el Excel con el «desde» que indique la skill antes de referenciarla."
    )


def anexo1_read_hint(filas: list[Any], columna: str) -> str:
    """Compat: el hint ya no nombra un proceso; delega al heurístico de forma."""
    return header_offset_read_hint(filas, columna)


def normalize_excel_hoja(value: Any) -> str | int:
    """Coerce hoja antes de llamar a excel_rango (el MCP acepta str | int)."""
    if value is None or value == "":
        return ""
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return str(value).strip()


def result_column_names(filas: list[Any]) -> list[str]:
    """Nombres de columna en el orden del resultado. Vacío si no hay tabla."""
    if not filas:
        return []
    if all(isinstance(row, dict) for row in filas):
        keys: list[Any] = list(filas[0].keys())
        for row in filas[1:]:
            for key in row:
                if key not in keys:
                    keys.append(key)
        return [str(k) for k in keys]
    header = filas[0]
    if isinstance(header, dict):
        return [str(k) for k in header]
    if isinstance(header, (list, tuple)):
        return [str(c) if c is not None else "" for c in header]
    return [str(header)]


def available_columns_hint(filas: list[Any], *, cap: int = AVAILABLE_COLUMNS_CAP) -> str:
    names = [name for name in result_column_names(filas) if name]
    if not names:
        return ""
    shown = names[:cap]
    extra = len(names) - len(shown)
    tail = f" (+{extra})" if extra else ""
    return "columnas disponibles: " + ", ".join(shown) + tail


def missing_columns_error(missing: list[str], filas: list[Any], *, prefix: str) -> str:
    msg = f"{prefix}: {', '.join(missing)}"
    hint = available_columns_hint(filas)
    extra = (
        "si no están en este paso, tráelas con cruzar (otro paso) "
        "o créalas con derivadas (de / constante); no las pidas solo en columnas"
    )
    parts = [msg]
    if hint:
        parts.append(hint)
    parts.append(extra)
    return ". ".join(parts)


def project_filas(filas: list[Any], columnas: list[str] | None = None) -> list[list[Any]]:
    wanted = [str(c).strip() for c in (columnas or []) if str(c).strip()]
    if not filas:
        return [wanted] if wanted else []
    if all(isinstance(row, dict) for row in filas):
        keys = result_column_names(filas)
        headers = wanted or keys
        lookup = {str(k): k for k in filas[0].keys()}
        for row in filas[1:]:
            for key in row:
                lookup.setdefault(str(key), key)
        missing = [h for h in headers if h not in lookup]
        if missing:
            raise ValueError(
                missing_columns_error(missing, filas, prefix="columnas no presentes en el resultado")
            )
        return [headers] + [[row.get(lookup[h]) for h in headers] for row in filas]
    matrix = [list(row) if isinstance(row, (list, tuple)) else [row] for row in filas]
    if not wanted:
        return matrix
    header = [str(c) if c is not None else "" for c in (matrix[0] if matrix else [])]
    index: dict[str, int] = {}
    for i, name in enumerate(header):
        index.setdefault(name, i)
    missing = [c for c in wanted if c not in index]
    if missing:
        raise ValueError(
            missing_columns_error(missing, filas, prefix="columnas no presentes en el resultado")
        )
    return [[row[index[c]] if index[c] < len(row) else None for c in wanted] for row in matrix]


def _first_index(header: list[str]) -> dict[str, int]:
    """Nombre → posición. Con cabeceras repetidas manda la primera (la de la izquierda)."""
    index: dict[str, int] = {}
    for i, name in enumerate(header):
        index.setdefault(name, i)
    return index


def _cell_text(value: Any) -> str:
    if value is None:
        return ""
    return str(value)


def parse_filtro(filtro: Any) -> dict[str, list[str]] | None:
    if filtro is None or filtro == "" or filtro == {}:
        return None
    if not isinstance(filtro, dict):
        raise ValueError("filtro debe ser un objeto {columna: valor o [valores]}")
    parsed: dict[str, list[str]] = {}
    for key, raw in filtro.items():
        name = str(key)
        if not name:
            raise ValueError("filtro: hay una clave vacía")
        if isinstance(raw, (list, tuple)):
            parsed[name] = [_cell_text(item) for item in raw]
        else:
            parsed[name] = [_cell_text(raw)]
    return parsed or None


def data_row_count(filas: list[Any]) -> int:
    if not filas:
        return 0
    if all(isinstance(row, dict) for row in filas):
        return len(filas)
    return max(0, len(filas) - 1)


_FILTER_VALUE_CAP = 6


def _column_value_sample(filas: list[Any], col: str, *, cap: int = _FILTER_VALUE_CAP) -> str:
    if not filas:
        return "(ninguno)"
    seen: list[str] = []
    extra = 0
    if all(isinstance(row, dict) for row in filas):
        lookup = {str(k): k for row in filas for k in row}
        key = lookup.get(col)

        def _val(row: Any) -> Any:
            return row.get(key) if key is not None else None

        rows = filas
    else:
        header = [
            str(c) if c is not None else ""
            for c in (filas[0] if isinstance(filas[0], (list, tuple)) else [])
        ]
        idx = header.index(col) if col in header else -1
        rows = filas[1:]

        def _val(row: Any) -> Any:
            if not isinstance(row, (list, tuple)) or idx < 0 or idx >= len(row):
                return None
            return row[idx]

    known: set[str] = set()
    for row in rows:
        text = _cell_text(_val(row))
        if text in known:
            continue
        known.add(text)
        if len(seen) < cap:
            seen.append(text)
        else:
            extra += 1
    if not seen:
        return "(ninguno)"
    shown = ", ".join(repr(v) for v in seen)
    return f"{shown} (+{extra})" if extra else shown


def empty_filter_error(filas_antes: list[Any], filtro: Any, n_in: int) -> str:
    parsed = parse_filtro(filtro) or {}
    bits = [
        f"{col} pedido {wanted} · en el paso: {_column_value_sample(filas_antes, col)}"
        for col, wanted in parsed.items()
    ]
    detalle = "; ".join(bits) if bits else "filtro vacío"
    return (
        f"el filtro no dejó filas ({n_in} de entrada, 0 de salida). "
        f"Comparación exacta de texto. {detalle}. "
        f"Quita el filtro o usa el literal tal cual aparece en el paso."
    )


def assert_filtro_dejo_filas(filas_antes: list[Any], filas_despues: list[Any], filtro: Any) -> None:
    n_in = data_row_count(filas_antes)
    n_out = data_row_count(filas_despues)
    if n_in > 0 and n_out == 0 and parse_filtro(filtro) is not None:
        raise ValueError(empty_filter_error(filas_antes, filtro, n_in))


def _filtro_column_names(filas: list[Any]) -> set[str] | None:
    names = result_column_names(filas)
    return set(names) if names else None


_DERIVADA_KEYS = frozenset({"nombre", "de", "separar", "parte", "constante", "mapa"})
_MAPA_SAMPLE_CAP = 6


def parse_derivadas(derivadas: Any) -> list[dict[str, Any]] | None:
    """None/[] = sin derivadas. Tres formas: copia, segmento o constante."""
    if derivadas is None or derivadas == "" or derivadas == []:
        return None
    if not isinstance(derivadas, list):
        raise ValueError("derivadas debe ser una lista")
    parsed: list[dict[str, Any]] = []
    for i, item in enumerate(derivadas):
        if not isinstance(item, dict):
            raise ValueError(f"derivadas[{i}] debe ser un objeto")
        extra = [str(k) for k in item if k not in _DERIVADA_KEYS]
        if extra:
            raise ValueError(
                f"derivadas[{i}]: claves no soportadas ({', '.join(extra)}). "
                "Solo {nombre, de}, {nombre, de, separar, parte}, {nombre, de, mapa} o {nombre, constante}"
            )
        nombre = str(item.get("nombre") or "").strip()
        if not nombre:
            raise ValueError(f"derivadas[{i}] no tiene «nombre»")
        has_de = "de" in item
        has_sep = "separar" in item
        has_parte = "parte" in item
        has_const = "constante" in item
        has_mapa = "mapa" in item
        if has_const:
            if has_de or has_sep or has_parte or has_mapa:
                raise ValueError(
                    f"derivadas[{i}] ({nombre}): constante no se combina con de/separar/parte/mapa"
                )
            parsed.append({"nombre": nombre, "constante": item.get("constante")})
            continue
        if not has_de:
            raise ValueError(f"derivadas[{i}] ({nombre}): falta «de» o «constante»")
        fuente = str(item.get("de") or "").strip()
        if not fuente:
            raise ValueError(f"derivadas[{i}] ({nombre}): «de» está vacío")
        if has_mapa:
            if has_sep or has_parte:
                raise ValueError(
                    f"derivadas[{i}] ({nombre}): mapa no se combina con separar/parte"
                )
            parsed.append({"nombre": nombre, "de": fuente, "mapa": _parse_mapa(item.get("mapa"), i, nombre)})
            continue
        if has_sep or has_parte:
            if not has_sep or not has_parte:
                raise ValueError(f"derivadas[{i}] ({nombre}): separar y parte van juntos")
            sep = item.get("separar")
            if not isinstance(sep, str) or sep == "":
                raise ValueError(
                    f"derivadas[{i}] ({nombre}): separar debe ser un texto no vacío"
                )
            raw_parte = item.get("parte")
            if isinstance(raw_parte, bool) or not isinstance(raw_parte, int):
                raise ValueError(
                    f"derivadas[{i}] ({nombre}): parte debe ser un entero ≥ 1"
                )
            if raw_parte < 1:
                raise ValueError(
                    f"derivadas[{i}] ({nombre}): parte es 1-based y debe ser ≥ 1"
                )
            parsed.append({
                "nombre": nombre, "de": fuente, "separar": sep, "parte": raw_parte,
            })
            continue
        parsed.append({"nombre": nombre, "de": fuente})
    return parsed or None


def _mapa_key(value: Any) -> str:
    """Clave de comparación del mapa: texto con los espacios de los extremos fuera."""
    return _cell_text(value).strip()


def _parse_mapa(raw: Any, i: int, nombre: str) -> dict[str, Any]:
    if not isinstance(raw, dict) or not raw:
        raise ValueError(
            f"derivadas[{i}] ({nombre}): mapa debe ser un objeto no vacío {{valor_origen: valor_destino}}"
        )
    out: dict[str, Any] = {}
    for key, val in raw.items():
        k = _mapa_key(key)
        if not k:
            raise ValueError(f"derivadas[{i}] ({nombre}): el mapa tiene una clave vacía")
        if k in out and out[k] != val:
            raise ValueError(f"derivadas[{i}] ({nombre}): el mapa repite «{k}» con destinos distintos")
        out[k] = val
    return out


def _assert_mapa_completo(valores: list[Any], spec: dict[str, Any]) -> None:
    """Un valor sin traducción no se estima: error con los valores que faltan."""
    faltan: list[str] = []
    n = 0
    for raw in valores:
        key = _mapa_key(raw)
        if key in spec["mapa"]:
            continue
        n += 1
        if key not in faltan:
            faltan.append(key)
    if not faltan:
        return
    shown = ", ".join(repr(v) for v in faltan[:_MAPA_SAMPLE_CAP])
    extra = len(faltan) - min(len(faltan), _MAPA_SAMPLE_CAP)
    tail = f" (+{extra})" if extra else ""
    raise ValueError(
        f"derivadas: «{spec['nombre']}» no tiene traducción para {n} fila(s) de «{spec['de']}»: "
        f"{shown}{tail}. No se estima un valor: amplía el mapa con la fuente de negocio o escala."
    )


def _split_part(value: Any, separar: str, parte: int, *, fila: int, nombre: str) -> str:
    text = _cell_text(value)
    if separar not in text:
        raise ValueError(
            f"derivadas: «{nombre}» no puede partir el valor {text!r} de la fila {fila}: "
            f"no aparece el separador {separar!r}"
        )
    parts = text.split(separar)
    if parte > len(parts):
        raise ValueError(
            f"derivadas: «{nombre}» pide la parte {parte} de {text!r} (fila {fila}), "
            f"que solo tiene {len(parts)} segmento(s) al partir por {separar!r}"
        )
    return parts[parte - 1]


def apply_derivadas(filas: list[Any], derivadas: Any) -> list[Any]:
    """Añade columnas derivadas. Después de filtro, antes de columnas. Sin sobrescribir."""
    parsed = parse_derivadas(derivadas)
    if parsed is None:
        return list(filas)
    if not filas:
        if any(spec.get("de") for spec in parsed):
            raise ValueError(
                "derivadas: no hay filas en el resultado (0). "
                "Si acabas de filtrar, el filtro dejó el conjunto vacío; "
                "no falta la columna de origen. "
                "Quita el filtro o usa el literal exacto del paso."
            )
        return []
    names = result_column_names(filas)
    originales = set(names)
    seen = set(names)
    for spec in parsed:
        nombre = spec["nombre"]
        if nombre in seen:
            raise ValueError(
                f"derivadas: «{nombre}» ya existe en el resultado; no se sobrescribe"
            )
        fuente = spec.get("de")
        if fuente is not None and fuente not in originales:
            raise ValueError(
                missing_columns_error(
                    [fuente],
                    filas,
                    prefix="derivadas: columna «de» no presente en el resultado",
                )
            )
        seen.add(nombre)
    if all(isinstance(row, dict) for row in filas):
        lookup = {str(k): k for row in filas for k in row}
        for spec in parsed:
            if "mapa" in spec:
                _assert_mapa_completo([row.get(lookup[spec["de"]]) for row in filas], spec)
        out: list[Any] = []
        for i, row in enumerate(filas, start=1):
            new_row = dict(row)
            for spec in parsed:
                nombre = spec["nombre"]
                if "constante" in spec:
                    new_row[nombre] = spec["constante"]
                    continue
                raw = row.get(lookup[spec["de"]])
                if "mapa" in spec:
                    new_row[nombre] = spec["mapa"][_mapa_key(raw)]
                elif "separar" in spec:
                    new_row[nombre] = _split_part(
                        raw, spec["separar"], spec["parte"], fila=i, nombre=nombre
                    )
                else:
                    new_row[nombre] = raw
            out.append(new_row)
        return out
    matrix = [list(row) if isinstance(row, (list, tuple)) else [row] for row in filas]
    header = [str(c) if c is not None else "" for c in (matrix[0] if matrix else [])]
    index = _first_index(header)
    new_header = header + [spec["nombre"] for spec in parsed]
    for spec in parsed:
        if "mapa" in spec:
            col = index[spec["de"]]
            _assert_mapa_completo([row[col] if col < len(row) else None for row in matrix[1:]], spec)
    out_rows: list[Any] = [new_header]
    for i, row in enumerate(matrix[1:], start=1):
        extra: list[Any] = []
        for spec in parsed:
            if "constante" in spec:
                extra.append(spec["constante"])
                continue
            raw = row[index[spec["de"]]] if index[spec["de"]] < len(row) else None
            if "mapa" in spec:
                extra.append(spec["mapa"][_mapa_key(raw)])
            elif "separar" in spec:
                extra.append(
                    _split_part(
                        raw, spec["separar"], spec["parte"], fila=i, nombre=spec["nombre"]
                    )
                )
            else:
                extra.append(raw)
        out_rows.append(list(row) + extra)
    return out_rows


_CRUZAR_KEYS = frozenset({"desde", "clave_izq", "clave_der", "traer"})


def parse_cruzar(raw: Any) -> dict[str, Any] | None:
    """None/{} = sin cruce. Join izq=paso actual, der=otro paso, traer columnas."""
    if raw is None or raw == "" or raw == {}:
        return None
    if not isinstance(raw, dict):
        raise ValueError("cruzar debe ser un objeto {desde, clave_izq, clave_der, traer}")
    extra = [str(k) for k in raw if k not in _CRUZAR_KEYS]
    if extra:
        raise ValueError(
            f"cruzar: claves no soportadas ({', '.join(extra)}). "
            "Solo {desde, clave_izq, clave_der, traer}"
        )
    desde = str(raw.get("desde") or "").strip()
    clave_izq = str(raw.get("clave_izq") or "").strip()
    clave_der = str(raw.get("clave_der") or "").strip()
    if not desde:
        raise ValueError("cruzar no tiene «desde»")
    if not clave_izq:
        raise ValueError("cruzar no tiene «clave_izq»")
    if not clave_der:
        raise ValueError("cruzar no tiene «clave_der»")
    traer_raw = raw.get("traer")
    if not isinstance(traer_raw, list):
        raise ValueError("cruzar.traer debe ser una lista de columnas")
    traer = [str(c).strip() for c in traer_raw if str(c).strip()]
    if not traer:
        raise ValueError("cruzar.traer está vacío")
    return {
        "desde": desde,
        "clave_izq": clave_izq,
        "clave_der": clave_der,
        "traer": traer,
    }


def _join_key(value: Any) -> str:
    """Clave de cruce: 312661, 312661.0 y ' 312661 ' son la misma. El resto, texto literal."""
    if value is None or isinstance(value, bool):
        return "" if value is None else str(value)
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def _sample_keys(keys: list[str], cap: int = _FILTER_VALUE_CAP) -> str:
    uniq: list[str] = []
    for key in keys:
        if key and key not in uniq:
            uniq.append(key)
    shown = ", ".join(repr(k) for k in uniq[:cap])
    extra = len(uniq) - min(len(uniq), cap)
    return (f"{shown} (+{extra})" if extra else shown) or "(ninguna)"


def _assert_cruce(
    left_keys: list[str],
    lookup: dict[str, list[Any]],
    spec: dict[str, Any],
    stats: dict[str, int] | None,
) -> None:
    con_clave = [k for k in left_keys if k]
    sin_pareja = [k for k in con_clave if k not in lookup]
    if stats is not None:
        stats["cruzar_sin_pareja"] = len(sin_pareja)
    if con_clave and len(sin_pareja) == len(con_clave):
        raise ValueError(
            f"cruzar: ninguna fila cruza ({len(con_clave)} de entrada, 0 con pareja). "
            f"{spec['clave_izq']} en este paso: {_sample_keys(con_clave)} · "
            f"{spec['clave_der']} en {spec['desde']}: {_sample_keys(list(lookup))}. "
            "Revisa que el paso derecho sea el correcto y que lo leíste desde su fila de cabecera."
        )


def apply_cruzar(
    left: list[Any],
    right: list[Any],
    spec: dict[str, Any],
    stats: dict[str, int] | None = None,
) -> list[Any]:
    """Left join: añade columnas de otro paso. No explota filas.

    Una fila sin pareja queda con celdas vacías y se cuenta en ``stats``.
    Si NINGUNA fila cruza, es un error: las claves no casan y el resultado
    saldría con columnas vacías en silencio.
    """
    left_names = result_column_names(left)
    right_names = result_column_names(right)
    if spec["clave_izq"] not in left_names:
        raise ValueError(
            missing_columns_error(
                [spec["clave_izq"]],
                left,
                prefix="cruzar: clave_izq no presente en el resultado",
            )
        )
    if spec["clave_der"] not in right_names:
        raise ValueError(
            missing_columns_error(
                [spec["clave_der"]],
                right,
                prefix="cruzar: clave_der no presente en el paso derecho",
            )
        )
    missing_traer = [c for c in spec["traer"] if c not in right_names]
    if missing_traer:
        raise ValueError(
            missing_columns_error(
                missing_traer,
                right,
                prefix="cruzar: columna a traer no presente en el paso derecho",
            )
        )
    collision = [c for c in spec["traer"] if c in left_names]
    if collision:
        raise ValueError(
            f"cruzar: «{collision[0]}» ya existe en el resultado izquierdo; no se sobrescribe"
        )

    right_rows = project_filas(right, [spec["clave_der"]] + spec["traer"])
    lookup: dict[str, list[Any]] = {}
    for row in right_rows[1:]:
        key = _join_key(row[0] if row else None)
        if key and key not in lookup:
            lookup[key] = list(row[1:])

    empty = [None] * len(spec["traer"])
    if all(isinstance(row, dict) for row in left):
        left_lookup = {str(k): k for row in left for k in row}
        izq = left_lookup[spec["clave_izq"]]
        left_keys = [_join_key(row.get(izq)) for row in left]
        _assert_cruce(left_keys, lookup, spec, stats)
        out: list[Any] = []
        for row in left:
            new_row = dict(row)
            key = _join_key(row.get(izq))
            values = lookup.get(key, empty)
            for i, col in enumerate(spec["traer"]):
                new_row[col] = values[i] if i < len(values) else None
            out.append(new_row)
        return out

    matrix = [list(row) if isinstance(row, (list, tuple)) else [row] for row in left]
    header = [str(c) if c is not None else "" for c in (matrix[0] if matrix else [])]
    idx = header.index(spec["clave_izq"])
    left_keys = [_join_key(row[idx] if idx < len(row) else None) for row in matrix[1:]]
    _assert_cruce(left_keys, lookup, spec, stats)
    new_header = header + spec["traer"]
    out_rows: list[Any] = [new_header]
    for row in matrix[1:]:
        padded = list(row) + [None] * max(0, len(header) - len(row))
        key = _join_key(padded[idx] if idx < len(padded) else None)
        values = lookup.get(key, empty)
        out_rows.append(padded[: len(header)] + list(values))
    return out_rows


def filter_filas(filas: list[Any], filtro: Any) -> list[Any]:
    parsed = parse_filtro(filtro)
    if parsed is None:
        return list(filas)
    names = _filtro_column_names(filas)
    missing = list(parsed) if names is None else [col for col in parsed if col not in names]
    if missing:
        raise ValueError(
            missing_columns_error(missing, filas, prefix="filtro: columna no presente en el resultado")
        )
    if all(isinstance(row, dict) for row in filas):
        lookup = {str(k): k for row in filas for k in row}
        kept = []
        for row in filas:
            values = {col: row.get(lookup[col]) for col in parsed}
            if all(_cell_text(values.get(col)) in allowed for col, allowed in parsed.items()):
                kept.append(row)
        return kept
    matrix = [list(row) if isinstance(row, (list, tuple)) else [row] for row in filas]
    header = [str(c) if c is not None else "" for c in (matrix[0] if matrix else [])]
    index = _first_index(header)
    kept: list[Any] = [filas[0]]
    for original, row in zip(filas[1:], matrix[1:]):
        values = {col: row[index[col]] if index[col] < len(row) else None for col in parsed}
        if all(_cell_text(values.get(col)) in allowed for col, allowed in parsed.items()):
            kept.append(original)
    return kept


def _parse_hojas_ref(raw: Any) -> list[dict[str, Any]] | str:
    if raw is None or raw == "":
        return []
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except json.JSONDecodeError:
            return "hojas_ref debe ser una lista JSON"
    if not isinstance(raw, list):
        return "hojas_ref debe ser una lista JSON"
    refs: list[dict[str, Any]] = []
    for i, item in enumerate(raw):
        if not isinstance(item, dict):
            return f"hojas_ref[{i}] debe ser un objeto {{hoja, desde}}"
        hoja = str(item.get("hoja") or item.get("nombre") or "").strip()
        desde = str(item.get("desde") or "").strip()
        if not hoja:
            return f"hojas_ref[{i}] no tiene nombre de hoja"
        if not desde:
            return f"hojas_ref[{i}] no tiene «desde»"
        cols = item.get("columnas")
        if cols is not None and not isinstance(cols, list):
            return f"hojas_ref[{i}].columnas debe ser una lista"
        raw_filtro = item.get("filtro")
        if raw_filtro not in (None, "", {}):
            try:
                parse_filtro(raw_filtro)
            except ValueError as exc:
                return f"hojas_ref[{i}].{exc}"
            if not isinstance(raw_filtro, dict):
                return f"hojas_ref[{i}].filtro debe ser un objeto"
            filtro: dict[str, Any] | None = raw_filtro
        else:
            filtro = None
        raw_der = item.get("derivadas")
        if raw_der not in (None, "", []):
            try:
                parsed_der = parse_derivadas(raw_der)
            except ValueError as exc:
                return f"hojas_ref[{i}].{exc}"
            derivadas: list[dict[str, Any]] | None = parsed_der
        else:
            derivadas = None
        raw_cruzar = item.get("cruzar")
        if raw_cruzar not in (None, "", {}):
            try:
                cruzar = parse_cruzar(raw_cruzar)
            except ValueError as exc:
                return f"hojas_ref[{i}].{exc}"
        else:
            cruzar = None
        try:
            cabecera_fila = _parse_cabecera_fila(item.get("cabecera_fila"))
        except ValueError as exc:
            return f"hojas_ref[{i}].{exc}"
        try:
            encabezado = _parse_encabezado_ref(item.get("encabezado"))
        except ValueError as exc:
            return f"hojas_ref[{i}].{exc}"
        try:
            formato_fecha = _parse_formato_fecha(item.get("formato_fecha"))
        except ValueError as exc:
            return f"hojas_ref[{i}].{exc}"
        refs.append({
            "hoja": hoja,
            "desde": desde,
            "columnas": [str(c).strip() for c in (cols or []) if str(c).strip()] or None,
            "filtro": filtro,
            "derivadas": derivadas,
            "cruzar": cruzar,
            "cabecera_fila": cabecera_fila,
            "encabezado": encabezado,
            "formato_fecha": formato_fecha,
        })
    return refs


def _parse_cabecera_fila(raw: Any) -> int | None:
    if raw is None or raw == "":
        return None
    if isinstance(raw, str) and raw.strip().isdigit():
        raw = int(raw.strip())
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        raise ValueError("cabecera_fila debe ser un entero ≥ 1")
    row_n = int(raw)
    if row_n < 1 or raw != row_n:
        raise ValueError("cabecera_fila debe ser un entero ≥ 1")
    return row_n


def _parse_formato_fecha(raw: Any) -> str | None:
    """Formato Excel opt-in. Vacío = Utils no convierte ni pinta fechas."""
    if raw is None or raw == "":
        return None
    if isinstance(raw, bool) or isinstance(raw, (list, dict)):
        raise ValueError("formato_fecha debe ser un texto de formato Excel (p. ej. DD/MM/YYYY)")
    text = str(raw).strip()
    if not text:
        return None
    if len(text) > 64:
        raise ValueError("formato_fecha es demasiado largo")
    return text


def _parse_encabezado_ref(raw: Any) -> dict[str, Any] | None:
    """Bloque superior desde otro paso: {desde: paso:N, filas: K}."""
    if raw in (None, "", {}):
        return None
    if isinstance(raw, list):
        return {"filas_literal": raw}
    if not isinstance(raw, dict):
        raise ValueError("encabezado debe ser {desde, filas} o una lista de filas")
    if "desde" not in raw:
        if "filas" in raw and isinstance(raw.get("filas"), list):
            return {"filas_literal": raw["filas"]}
        raise ValueError("encabezado no tiene «desde»")
    desde = str(raw.get("desde") or "").strip()
    if not desde:
        raise ValueError("encabezado no tiene «desde»")
    count = raw.get("filas", raw.get("hasta_fila"))
    if count is None:
        raise ValueError("encabezado no tiene «filas»")
    if isinstance(count, str) and count.strip().isdigit():
        count = int(count.strip())
    if isinstance(count, bool) or not isinstance(count, int) or count < 1:
        raise ValueError("encabezado.filas debe ser un entero ≥ 1")
    return {"desde": desde, "filas": count}


def assert_columnas_conservan_derivadas(
    columnas: list[str] | None,
    derivadas: list[dict[str, Any]] | None,
) -> None:
    if not columnas or not derivadas:
        return
    wanted = {str(c).strip() for c in columnas if str(c).strip()}
    missing = [
        str(item.get("nombre") or "").strip()
        for item in derivadas
        if str(item.get("nombre") or "").strip() not in wanted
    ]
    missing = [name for name in missing if name]
    if missing:
        raise ValueError(
            "columnas no incluye las derivadas «"
            + ", ".join(missing)
            + "». Orden: filtro → cruzar → derivadas → columnas. "
            "«columnas» es lo que se escribe; incluye los nombres derivados, "
            "no solo las columnas de origen."
        )


def _encabezado_rows(filas: list[Any], count: int) -> list[list[Any]]:
    matrix = project_filas(filas, None)
    return [list(row) if isinstance(row, (list, tuple)) else [row] for row in matrix[:count]]


def load_step_filas(
    db: Session, run: AgentRun, seq: int
) -> tuple[list[Any] | None, str | None]:
    """Filas del paso N. Error explícito si no existe, falló o no devolvió filas."""
    step = (
        db.query(AgentRunStep)
        .filter(AgentRunStep.run_id == run.id, AgentRunStep.seq == seq)
        .first()
    )
    if step is None:
        return None, f"no existe el paso {seq} en este ciclo"
    detail = step.detail if isinstance(step.detail, dict) else {}
    if step.kind == "error" or detail.get("ok") is False:
        err = detail.get("error") or step.title or "falló"
        return None, f"el paso {seq} falló: {err}"
    stored = load_tool_result(run, seq)
    if stored is None:
        return None, f"el paso {seq} no tiene resultado almacenado"
    inner = stored.get("data") if isinstance(stored.get("data"), dict) else stored
    if isinstance(inner, dict) and inner.get("ok") is False:
        err = inner.get("error") or stored.get("error") or "falló"
        return None, f"el paso {seq} falló: {err}"
    if isinstance(stored, dict) and stored.get("ok") is False and not isinstance(stored.get("data"), dict):
        return None, f"el paso {seq} falló: {stored.get('error') or 'sin detalle'}"
    filas = extract_filas(stored)
    if filas is None:
        return None, f"el paso {seq} no devolvió filas"
    return filas, None


def parse_arg_ref(raw: Any) -> dict[str, str] | None | str:
    """None = literal. dict = {desde, columna}. str = error de forma."""
    val = raw
    if isinstance(raw, str):
        text = raw.strip()
        if text.startswith("{") and "desde" in text:
            try:
                parsed = json.loads(text)
            except json.JSONDecodeError:
                return None
            val = parsed
        else:
            return None
    if not isinstance(val, dict) or "desde" not in val:
        return None
    desde = str(val.get("desde") or "").strip()
    columna = str(val.get("columna") or "").strip()
    if not desde:
        return "la referencia no tiene «desde»"
    if not columna:
        return "la referencia no tiene «columna»"
    return {"desde": desde, "columna": columna}


def extract_column_values(filas: list[Any], columna: str) -> list[str]:
    """Valores de una columna, sin cabecera ni celdas vacías. Conserva el orden."""
    rows = project_filas(filas, [columna])
    values: list[str] = []
    for row in rows[1:]:
        if not row:
            continue
        text = "" if row[0] is None else str(row[0]).strip()
        if text:
            values.append(text)
    return values


def resolve_column_ref(
    db: Session, run: AgentRun, ref: dict[str, str]
) -> tuple[list[str] | None, str | None]:
    """Columna X del paso N → lista de valores. Nunca una lista vacía."""
    seq = parse_paso_ref(ref["desde"])
    if seq is None:
        return None, f"«desde» no es una referencia de paso: {ref['desde']!r}"
    filas, err = load_step_filas(db, run, seq)
    if err:
        return None, err
    assert filas is not None
    try:
        values = extract_column_values(filas, ref["columna"])
    except ValueError as exc:
        hint = header_offset_read_hint(filas, ref["columna"])
        return None, f"el paso {seq}: {exc}{hint}"
    if not values:
        return None, f"el paso {seq} no tiene valores en la columna {ref['columna']}"
    return values, None


def resolve_hojas_ref(
    db: Session, run: AgentRun, refs: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]], str | None]:
    """Resuelve paso:N → filas reales. Error explícito si el paso no existe o falló."""
    hojas: list[dict[str, Any]] = []
    for spec in refs:
        seq = parse_paso_ref(spec["desde"])
        if seq is None:
            return [], f"«desde» no es una referencia de paso: {spec['desde']!r}"
        filas, err = load_step_filas(db, run, seq)
        if err:
            return [], err
        assert filas is not None
        n_in = data_row_count(filas)
        try:
            if spec.get("filtro") is not None:
                filtradas = filter_filas(filas, spec["filtro"])
                assert_filtro_dejo_filas(filas, filtradas, spec["filtro"])
                filas = filtradas
                spec["filas_entrada"] = n_in
                spec["filas_salida"] = data_row_count(filas)
            if spec.get("cruzar"):
                other_seq = parse_paso_ref(spec["cruzar"]["desde"])
                if other_seq is None:
                    return [], (
                        f"cruzar.desde no es una referencia de paso: "
                        f"{spec['cruzar']['desde']!r}"
                    )
                right, right_err = load_step_filas(db, run, other_seq)
                if right_err:
                    return [], right_err
                assert right is not None
                cruce_stats: dict[str, int] = {}
                filas = apply_cruzar(filas, right, spec["cruzar"], cruce_stats)
                spec["cruzar_n"] = len(spec["cruzar"]["traer"])
                spec["cruzar_sin_pareja"] = cruce_stats.get("cruzar_sin_pareja", 0)
            if spec.get("derivadas"):
                filas = apply_derivadas(filas, spec["derivadas"])
                spec["derivadas_n"] = len(spec["derivadas"])
            columnas = spec.get("columnas")
            if spec.get("derivadas"):
                assert_columnas_conservan_derivadas(columnas, spec["derivadas"])
            rows = project_filas(filas, columnas)
        except ValueError as exc:
            return [], f"el paso {seq}: {exc}"
        try:
            encabezado_rows = _resolve_encabezado_rows(db, run, spec.get("encabezado"))
        except ValueError as exc:
            msg = str(exc)
            return [], msg if msg.startswith("encabezado") else f"encabezado: {msg}"
        hoja: dict[str, Any] = {"nombre": spec["hoja"], "filas": rows}
        if spec.get("cabecera_fila"):
            hoja["cabecera_fila"] = spec["cabecera_fila"]
        if encabezado_rows:
            hoja["encabezado"] = encabezado_rows
        if spec.get("formato_fecha"):
            hoja["formato_fecha"] = spec["formato_fecha"]
        hojas.append(hoja)
    return hojas, None


def _resolve_encabezado_rows(
    db: Session, run: AgentRun, spec: dict[str, Any] | None
) -> list[list[Any]] | None:
    if not spec:
        return None
    if spec.get("filas_literal") is not None:
        raw = spec["filas_literal"]
        return [list(row) if isinstance(row, (list, tuple)) else [row] for row in raw]
    enc_seq = parse_paso_ref(str(spec.get("desde") or ""))
    if enc_seq is None:
        raise ValueError(f"encabezado.desde no es una referencia de paso: {spec.get('desde')!r}")
    enc_filas, enc_err = load_step_filas(db, run, enc_seq)
    if enc_err:
        raise ValueError(f"encabezado: {enc_err}")
    assert enc_filas is not None
    return _encabezado_rows(enc_filas, int(spec["filas"]))


def sanitize_trace_args(args: dict[str, Any] | None) -> dict[str, Any]:
    """La traza guarda referencias y nombres, nunca filas ni binarios."""
    if not isinstance(args, dict):
        return {}
    return {k: v for k, v in args.items() if k not in HIDDEN_ARG_KEYS}


def _is_paso_ref_value(value: Any) -> bool:
    parsed = parse_arg_ref(value)
    if isinstance(parsed, dict):
        return True
    return isinstance(value, dict) and bool(value.get("desde")) and bool(value.get("columna"))


def classify_args_via(args: dict[str, Any] | None) -> dict[str, str]:
    """Cada argumento visible: referencia (paso anterior) o literal (lo escribió el modelo)."""
    if not isinstance(args, dict):
        return {}
    out: dict[str, str] = {}
    for key, value in args.items():
        if key in HIDDEN_ARG_KEYS:
            continue
        if key in {"hojas_ref", "file_id", "plantilla_file_id"} or _is_paso_ref_value(value):
            out[key] = "referencia"
        else:
            out[key] = "literal"
    return out


def trace_args_fields(args: dict[str, Any] | None) -> dict[str, Any]:
    """Bloque de traza: args saneados + vía de cada uno."""
    return {
        "args": sanitize_trace_args(args),
        "args_via": classify_args_via(args if isinstance(args, dict) else {}),
    }


def _annotate_trace_ref(args: dict[str, Any], key: str, ref: dict[str, str], n: int) -> None:
    """La traza ve la referencia y el recuento, no los valores inyectados."""
    marker = {
        "desde": ref["desde"],
        "columna": ref["columna"],
        "valores": n,
        "via": "referencia",
    }
    current = args.get(key)
    if isinstance(current, dict):
        current["valores"] = n
        current["via"] = "referencia"
        return
    args[key] = marker


def _load_owner_file(
    db: Session, owner: AgentRun | ConversationSession, file_id: str
) -> tuple[bytes | None, str | None, str | None]:
    """Carga un fichero del ciclo o de la conversación. Devuelve (bytes, nombre, error)."""
    if _is_run(owner):
        stored = get_run_file(db, owner, file_id)
        load = load_run_file_content
        scope = "ciclo"
    elif _is_session(owner):
        stored = get_conversation_file(db, owner, file_id)
        load = load_conversation_file_content
        scope = "conversación"
    else:
        return None, None, "workspace de ficheros no reconocido"
    if stored is None:
        return None, None, f"no existe el fichero {file_id} en este {scope}"
    try:
        content = load(stored)
    except RunFileStorageError as exc:
        return None, None, str(exc)
    return content, stored.filename, None


def hydrate_tool_args(
    db: Session, owner: AgentRun | ConversationSession, args: dict[str, Any]
) -> tuple[dict[str, Any], str | None]:
    """file_id → content_base64; plantilla_file_id → plantilla_base64; hojas_ref → hojas_payload."""
    out = dict(args)
    fid = str(out.get("file_id") or "").strip()
    if fid and not out.get(CONTENT_B64_KEY):
        content, filename, err = _load_owner_file(db, owner, fid)
        if err:
            return out, err
        assert content is not None
        out[CONTENT_B64_KEY] = base64.b64encode(content).decode("ascii")
        if filename:
            out.setdefault("nombre", filename)

    plantilla_fid = str(out.get("plantilla_file_id") or "").strip()
    if plantilla_fid and not out.get("plantilla_base64"):
        content, _filename, err = _load_owner_file(db, owner, plantilla_fid)
        if err:
            return out, err
        assert content is not None
        out["plantilla_base64"] = base64.b64encode(content).decode("ascii")

    for key, raw in list(out.items()):
        if key in _ARG_REF_SKIP:
            continue
        parsed = parse_arg_ref(raw)
        if parsed is None:
            continue
        if isinstance(parsed, str):
            return out, f"{key}: {parsed}"
        if not _is_run(owner):
            return out, "las referencias «desde: paso:N» solo están disponibles en un ciclo"
        values, err = resolve_column_ref(db, owner, parsed)
        if err:
            return out, err
        assert values is not None
        out[key] = ",".join(values)
        _annotate_trace_ref(args, key, parsed, len(values))

    raw_ref = out.get("hojas_ref")
    if raw_ref not in (None, "", []):
        if not _is_run(owner):
            return out, "hojas_ref solo está disponible en un ciclo"
        refs = _parse_hojas_ref(raw_ref)
        if isinstance(refs, str):
            return out, refs
        if not refs:
            return out, "hojas_ref está vacío"
        hojas, err = resolve_hojas_ref(db, owner, refs)
        if err:
            return out, err
        out[HOJAS_PAYLOAD_KEY] = json.dumps(hojas, ensure_ascii=False, default=str)
        out["hojas_ref"] = json.dumps(_serialize_hojas_ref(refs), ensure_ascii=False)
    if "hoja" in out:
        out["hoja"] = normalize_excel_hoja(out["hoja"])
    return out, None


def _serialize_hojas_ref(refs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """hoja/desde/columnas/filtro/derivadas y recuentos. Sin filas ni valores calculados."""
    out: list[dict[str, Any]] = []
    for ref in refs:
        item: dict[str, Any] = {"hoja": ref["hoja"], "desde": ref["desde"]}
        if ref.get("columnas"):
            item["columnas"] = ref["columnas"]
        if ref.get("filtro") is not None:
            item["filtro"] = ref["filtro"]
        if ref.get("derivadas"):
            item["derivadas"] = ref["derivadas"]
        if ref.get("cruzar"):
            item["cruzar"] = ref["cruzar"]
        if ref.get("cabecera_fila"):
            item["cabecera_fila"] = ref["cabecera_fila"]
        if ref.get("encabezado"):
            enc = ref["encabezado"]
            if isinstance(enc, dict) and enc.get("desde"):
                item["encabezado"] = {"desde": enc["desde"], "filas": enc.get("filas")}
        if ref.get("formato_fecha"):
            item["formato_fecha"] = ref["formato_fecha"]
        for key in ("filas_entrada", "filas_salida", "derivadas_n", "cruzar_n", "cruzar_sin_pareja"):
            if key in ref:
                item[key] = ref[key]
        out.append(item)
    return out


def ingest_mcp_result(
    db: Session,
    owner: AgentRun | ConversationSession,
    _agent: Agent | None,
    result: dict[str, Any],
) -> dict[str, Any]:
    """Registra un artefacto MCP y sustituye el binario por la ref."""
    payload = result.get("data") if isinstance(result.get("data"), dict) else result
    if not isinstance(payload, dict):
        return result
    raw = payload.get(ARTIFACT_KEY)
    if not isinstance(raw, dict):
        return result

    filename = str(raw.get("filename") or raw.get("nombre") or "artefacto")
    kind = raw.get("kind") if raw.get("kind") in ("producto", "evidencia", "aportacion") else "producto"
    key = str(raw.get("context_key") or raw.get("key") or "").strip() or None
    custodiar = raw.get("custodiar", True)
    content: bytes | None = None
    sha_hint = str(raw.get("sha256") or "").strip()

    b64 = raw.get(CONTENT_B64_KEY) or raw.get("_content_base64")
    if custodiar and b64:
        try:
            content = base64.b64decode(str(b64), validate=True)
        except Exception:
            payload.pop(ARTIFACT_KEY, None)
            payload["ok"] = False
            payload["error"] = "El artefacto de la tool no es base64 válido"
            return result
    elif custodiar:
        payload.pop(ARTIFACT_KEY, None)
        payload["ok"] = False
        payload["error"] = "La tool marcó un artefacto para custodiar pero no envió contenido"
        return result

    try:
        if _is_run(owner):
            rf = save_run_file(
                db, owner,
                filename=filename,
                content=content,
                content_type=raw.get("content_type"),
                kind=kind,
                origin="agente",
                context_key=key,
            )
            ref = file_ref(rf)
            if key:
                owner.context = {**(owner.context or {}), key: ref}
        elif _is_session(owner):
            rf = save_conversation_file(
                db, owner,
                filename=filename,
                content=content,
                content_type=raw.get("content_type"),
                origin="agente",
            )
            ref = conversation_file_ref(rf)
        else:
            payload.pop(ARTIFACT_KEY, None)
            payload["ok"] = False
            payload["error"] = "workspace de ficheros no reconocido"
            return result
    except (ValueError, RunFileStorageError) as exc:
        payload.pop(ARTIFACT_KEY, None)
        payload["ok"] = False
        payload["error"] = str(exc)
        return result

    if content is None and sha_hint and not rf.sha256:
        rf.sha256 = sha_hint[:64]
        rf.size_bytes = int(raw.get("size_bytes") or 0)

    payload.pop(ARTIFACT_KEY, None)
    payload["ok"] = True
    payload["fichero"] = ref
    return result


def sanitize_mcp_result(result: Any) -> Any:
    """Quita binarios reservados para que no lleguen al modelo ni a la caché."""
    if isinstance(result, dict):
        return {
            k: sanitize_mcp_result(v)
            for k, v in result.items()
            if k not in HIDDEN_RESULT_KEYS
        }
    if isinstance(result, list):
        return [sanitize_mcp_result(v) for v in result]
    return result
