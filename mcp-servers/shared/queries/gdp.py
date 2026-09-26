"""Consultas GDP (ALS_GDP) — ocupación, posesión e informes."""
from __future__ import annotations

from datetime import date
from typing import Any

from shared.config import db_name
from shared.db import DatabaseError, database_exists, fetch_all, fetch_one, table_exists
from shared.pii import attach_pii_stats, mask_record_with_stats, mask_records_with_stats, merge_pii_stats
from shared.prinex import extract_codigo, normalize_codigo, match_order_sql, match_priority_case, sql_like_patterns, where_params


def _database() -> str:
    database = db_name("DB_GDP", "ALS_GDP")
    if not database_exists(database):
        raise DatabaseError(f"Base [{database}] no disponible en SQL Server.")
    return database


def _prinex_params(codigo_prinex: str) -> tuple[str, str, str]:
    extracted = extract_codigo(codigo_prinex) or normalize_codigo(codigo_prinex)
    return sql_like_patterns(extracted)


def _inmueble_where(alias: str = "i") -> str:
    col = f"CAST({alias}.ID_PRINEX AS NVARCHAR(200))"
    return f"({col} = ? OR {col} LIKE ? OR {col} LIKE ?)"


def _posesion_join_sql() -> str:
    return """
    FROM dbo.INMUEBLE i
    INNER JOIN dbo.POSESION p ON p.ID_INMUEBLE = i.ID_INMUEBLE
    LEFT JOIN dbo.ESTADO_POSESION ep ON ep.ID_ESTADO_POSESION = p.ID_ESTADO_POSESION
    LEFT JOIN dbo.CAUSA_OCUPACION co ON co.ID_CAUSA_OCUPACION = p.ID_CAUSA_OCUPACION
    LEFT JOIN dbo.TIEMPO_OCUPACION tocc ON tocc.ID_TIEMPO_OCUPACION = p.ID_TIEMPO_OCUPACION
    LEFT JOIN dbo.ESTADO_NEGOCIACION en ON en.ID_ESTADO_NEGOCIACION = p.ID_ESTADO_NEGOCIACION
    LEFT JOIN dbo.AMBIENTE_MEDIACION am ON am.ID_AMBIENTE_MEDIACION = p.ID_AMBIENTE_MEDIACION
    LEFT JOIN dbo.FORMA_CONTACTO fc ON fc.ID_FORMA_CONTACTO = p.ID_FORMA_CONTACTO
    LEFT JOIN dbo.ESTADO_OCUPACIONAL_LANZAMIENTO eol
        ON eol.ID_ESTADO_OCUPACIONAL_LANZAMIENTO = p.ID_ESTADO_OCUPACIONAL_LANZAMIENTO
    LEFT JOIN dbo.TIPO_INDICIO_DELICTIVO tid
        ON tid.ID_TIPO_INDICIO_DELICTIVO = p.ID_TIPO_INDICIO_DELICTIVO
    """


def _propuesta_apply_sql(database: str) -> str:
    if not table_exists(database, "dbo", "PROPUESTA_SANCION"):
        return ""
    return """
    OUTER APPLY (
        SELECT TOP 1
            ps.ID_PROPUESTA,
            ps.ID_ESTADO_PROPUESTA,
            ps.FECHA_ESTADO,
            ps.DESCRIPCION,
            ps.INCENTIVO,
            ps.INCENTIVO_COMITE,
            ps.INCENTIVO_FORMALIZACION,
            ps.CON_INCENTIVO,
            ps.FECHA_LANZAMIENTO AS PS_FECHA_LANZAMIENTO,
            ps.FECHA_DESALOJO,
            ps.OBSERVACIONES AS PS_OBSERVACIONES
        FROM dbo.PROPUESTA_SANCION ps
        WHERE ps.ID_POSESION = p.ID_POSESION OR ps.ID_INMUEBLE = i.ID_INMUEBLE
        ORDER BY ps.FECHA_ESTADO DESC
    ) ps
    """


def _count_menores(rows: list[dict[str, Any]]) -> int:
    today = date.today()
    menores = 0
    for row in rows:
        born = row.get("FECHA_NACIMIENTO")
        if born and hasattr(born, "year"):
            age = today.year - born.year - ((today.month, today.day) < (born.month, born.day))
            if age < 18:
                menores += 1
    return menores


def _fetch_ocupantes(database: str, exact: str, like_full: str, like_suffix: str) -> dict[str, Any]:
    if not table_exists(database, "dbo", "OCUPANTE_POSESION"):
        return {"total_ocupantes": None, "menores_detectados": None, "ocupantes": [], "pii_enmascarados": {}}

    rows = fetch_all(
        database,
        f"""
        SELECT TOP 50
            op.ID_POSESION,
            op.NOMBRE,
            op.PRIMER_APELLIDO,
            op.SEGUNDO_APELLIDO,
            op.FECHA_NACIMIENTO,
            op.OCUPANTE_PRINCIPAL,
            op.FECHA_BAJA,
            i.ID_PRINEX
        FROM dbo.OCUPANTE_POSESION op
        INNER JOIN dbo.POSESION p ON p.ID_POSESION = op.ID_POSESION
        INNER JOIN dbo.INMUEBLE i ON i.ID_INMUEBLE = p.ID_INMUEBLE
        WHERE op.FECHA_BAJA IS NULL
          AND {_inmueble_where("i")}
        ORDER BY op.OCUPANTE_PRINCIPAL DESC, op.ID_NUM_OOCUPANTE
        """,
        (exact, like_full, like_suffix),
    )
    ocupantes, stats = mask_records_with_stats(rows)
    return {
        "total_ocupantes": len(rows),
        "menores_detectados": _count_menores(rows),
        "ocupantes": ocupantes,
        "pii_enmascarados": stats,
    }


def _ultima_observacion_text(row: dict[str, Any] | None) -> str | None:
    if not row:
        return None
    parts: list[str] = []
    for key in (
        "CONCLUSIONES",
        "OBSERVACIONES_VISITA",
        "INDICACIONES_INFORME",
        "INFORMACION_ADICIONAL",
        "OBSERVACIONES_EMPRESA",
    ):
        val = row.get(key)
        if val and str(val).strip():
            parts.append(str(val).strip())
    return " · ".join(parts) if parts else None


def get_possession_status(codigo_prinex: str) -> dict[str, Any]:
    """Estado posesorio completo: ocupación, servicios, riesgos, negociación e incentivos."""
    database = _database()
    exact, like_full, like_suffix = _prinex_params(codigo_prinex)
    params = where_params(exact, like_full, like_suffix)

    if not table_exists(database, "dbo", "INMUEBLE") or not table_exists(database, "dbo", "POSESION"):
        raise DatabaseError(f"Tablas INMUEBLE/POSESION no disponibles en [{database}].")

    propuesta_apply = _propuesta_apply_sql(database)
    row = fetch_one(
        database,
        f"""
        SELECT TOP 1
            i.ID_PRINEX,
            i.ID_INMUEBLE,
            i.CODIGO_POSTAL,
            i.NOMBRE_VIA,
            i.NUMERO,
            i.ID_MUNICIPIO,
            i.REFERENCIA_CATASTRAL,
            i.NUMERO_FINCA_REGISTRAL,
            i.FECHA_INSCRIPCION,
            i.FECHA_INSCRIP_REGISTRO,
            i.SUPERFICIE,
            i.ID_TIPOLOGIA_INMUEBLE,
            i.PERIMETRO_ESPECIAL,
            i.ESTADO_TECNICO_COMERCIAL,
            i.ESTADO_JURIDICO_ADMINISTRATIVO,
            i.POSESION AS INMUEBLE_EN_POSESION,
            p.ID_POSESION,
            p.FECHA_ENTRADA,
            p.FECHA_CIERRE,
            p.FECHA_LANZAMIENTO,
            p.FECHA_VISTA,
            p.NUMERO_FAMILIAS,
            p.AGUA,
            p.ELECTRICIDAD,
            p.SUMINISTRO_LEGAL,
            p.CONDICIONES_HABITABILIDAD,
            p.CONDICIONES_INSALUBRIDAD,
            p.CONDICIONES_INSEGURIDAD,
            p.RIESGO_EXCLUSION_SOCIAL,
            p.RIESGO_MEDIATICO,
            p.VIOLENCIA_GENERO,
            p.OCUPANTES_CONFLICTIVOS,
            p.RENTA_ALQUILER,
            p.INGRESOS_UNIDAD_FAMILIAR,
            p.EXISTEN_INDICIOS_DELICTIVOS,
            ep.DESC_ESTADO_POSESION,
            co.DESCRIPCION AS DESC_CAUSA_OCUPACION,
            tocc.DESC_TIEMPO_OCUPACION,
            en.DESC_ESTADO_NEGOCIACION,
            am.DESCRIPCION AS DESC_AMBIENTE_MEDIACION,
            fc.DESC_FORMA_CONTACTO,
            eol.DESC_ESTADO_OCUPACIONAL_LANZAMIENTO,
            tid.DESC_TIPO_INDICIO_DELICTIVO,
            hist.NUM_OCUPACIONES,
            hist.FECHA_ULTIMA_OCUPACION
            {", ps.ID_PROPUESTA, ps.ID_ESTADO_PROPUESTA, ps.FECHA_ESTADO AS FECHA_ESTADO_PROPUESTA, ps.DESCRIPCION AS DESC_PROPUESTA, ps.INCENTIVO, ps.INCENTIVO_COMITE, ps.INCENTIVO_FORMALIZACION, ps.CON_INCENTIVO, ps.PS_FECHA_LANZAMIENTO, ps.FECHA_DESALOJO, ps.PS_OBSERVACIONES" if propuesta_apply else ""}
        {_posesion_join_sql()}
        {propuesta_apply}
        OUTER APPLY (
            SELECT
                COUNT(*) AS NUM_OCUPACIONES,
                MAX(p2.FECHA_ENTRADA) AS FECHA_ULTIMA_OCUPACION
            FROM dbo.POSESION p2
            WHERE p2.ID_INMUEBLE = i.ID_INMUEBLE
        ) hist
        WHERE {_inmueble_where("i")}
        ORDER BY {match_priority_case("i.ID_PRINEX")}, p.FECHA_ENTRADA DESC
        """,
        params,
    )

    ocupantes = _fetch_ocupantes(database, exact, like_full, like_suffix)
    posesion, posesion_stats = mask_record_with_stats(row) if row else (None, {})

    propuesta_sancion = None
    propuesta_stats: dict[str, int] = {}
    if row and propuesta_apply and row.get("ID_PROPUESTA") is not None:
        propuesta_sancion, propuesta_stats = mask_record_with_stats(
            {
                "id_propuesta": row.get("ID_PROPUESTA"),
                "id_estado": row.get("ID_ESTADO_PROPUESTA"),
                "fecha_estado": row.get("FECHA_ESTADO_PROPUESTA"),
                "descripcion": row.get("DESC_PROPUESTA"),
                "incentivo_ofrecido": row.get("INCENTIVO") or row.get("INCENTIVO_COMITE"),
                "incentivo_formalizacion": row.get("INCENTIVO_FORMALIZACION"),
                "con_incentivo": row.get("CON_INCENTIVO"),
                "fecha_lanzamiento_propuesta": row.get("PS_FECHA_LANZAMIENTO"),
                "fecha_desalojo": row.get("FECHA_DESALOJO"),
                "observaciones": row.get("PS_OBSERVACIONES"),
            }
        )
        if posesion:
            for key in (
                "ID_PROPUESTA",
                "ID_ESTADO_PROPUESTA",
                "FECHA_ESTADO_PROPUESTA",
                "DESC_PROPUESTA",
                "INCENTIVO",
                "INCENTIVO_COMITE",
                "INCENTIVO_FORMALIZACION",
                "CON_INCENTIVO",
                "PS_FECHA_LANZAMIENTO",
                "FECHA_DESALOJO",
                "PS_OBSERVACIONES",
            ):
                posesion.pop(key, None)

    return attach_pii_stats(
        {
            "source": database,
            "codigo_prinex": exact,
            "posesion": posesion,
            "ocupantes": {
                "total": ocupantes["total_ocupantes"],
                "menores": ocupantes["menores_detectados"],
                "familias": (posesion or {}).get("NUMERO_FAMILIAS"),
                "detalle_enmascarado": ocupantes["ocupantes"],
            },
            "propuesta_sancion": propuesta_sancion,
            "message": None if row else "Sin datos de posesión para el activo.",
        },
        merge_pii_stats(ocupantes, posesion_stats, propuesta_stats),
    )


def get_occupancy_reports(codigo_prinex: str, limit: int = 10) -> dict[str, Any]:
    """Informes ocupacionales con observaciones, fechas, informador y última observación."""
    database = _database()
    exact, like_full, like_suffix = _prinex_params(codigo_prinex)
    limit = min(max(limit, 1), 25)

    if not table_exists(database, "dbo", "INFORME_OCUPACIONAL"):
        return {
            "source": database,
            "codigo_prinex": exact,
            "ultima_observacion": None,
            "ultimo_informe": None,
            "informes": [],
            "message": "Tabla INFORME_OCUPACIONAL no disponible.",
        }

    visitador_join = ""
    visitador_col = "NULL AS VISITADOR_DENOMINACION"
    if table_exists(database, "dbo", "ASPNETUSERS"):
        visitador_join = "LEFT JOIN dbo.ASPNETUSERS u ON u.ID = io.ID_VISITADOR"
        visitador_col = "u.DENOMINACION AS VISITADOR_DENOMINACION"

    rows = fetch_all(
        database,
        f"""
        SELECT TOP ({limit})
            io.ID_INFORME_OCUPACIONAL,
            io.ID_INFORME,
            io.FECHA_INFORME,
            io.FECHA_EMISION_INFORME,
            io.ID_ESTADO_INFORME,
            io.NUMERO_FAMILIAS,
            io.NUM_OCUPANTES_TOTALES,
            io.MENORES_EDAD_0_5,
            io.MENORES_EDAD_6_10,
            io.MENORES_EDAD_11_15,
            io.MENORES_EDAD_16_18,
            io.CONCLUSIONES,
            io.OBSERVACIONES_VISITA,
            io.INDICACIONES_INFORME,
            io.INFORMACION_ADICIONAL,
            io.OBSERVACIONES_EMPRESA,
            io.ESTADO_OCUPACIONAL,
            io.HABITADO,
            io.ID_VISITADOR,
            {visitador_col},
            i.ID_PRINEX
        FROM dbo.INFORME_OCUPACIONAL io
        INNER JOIN dbo.POSESION p ON p.ID_POSESION = io.ID_POSESION
        INNER JOIN dbo.INMUEBLE i ON i.ID_INMUEBLE = p.ID_INMUEBLE
        {visitador_join}
        WHERE {_inmueble_where("i")}
        ORDER BY io.FECHA_INFORME DESC, io.ID_INFORME_OCUPACIONAL DESC
        """,
        (exact, like_full, like_suffix),
    )

    informes, informes_stats = mask_records_with_stats(rows)
    ultimo_raw = rows[0] if rows else None
    ultimo = informes[0] if informes else None

    return attach_pii_stats(
        {
            "source": database,
            "codigo_prinex": exact,
            "ultima_observacion": _ultima_observacion_text(ultimo_raw),
            "ultimo_informe": ultimo,
            "informes": informes,
            "total": len(informes),
            "message": None if informes else "Sin informes ocupacionales para el activo.",
        },
        informes_stats,
    )


def get_posesion(codigo_prinex: str) -> dict[str, Any]:
    """Retrocompat: devuelve solo el bloque posesion."""
    data = get_possession_status(codigo_prinex)
    return attach_pii_stats(
        {
            "source": data["source"],
            "codigo_prinex": data["codigo_prinex"],
            "posesion": data.get("posesion"),
            "message": data.get("message"),
        },
        data.get("pii_enmascarados") or {},
    )


def list_informes_ocupacionales(codigo_prinex: str) -> dict[str, Any]:
    """Retrocompat: lista informes sin metadatos extendidos."""
    data = get_occupancy_reports(codigo_prinex)
    return attach_pii_stats(
        {
            "source": data["source"],
            "codigo_prinex": data["codigo_prinex"],
            "table": "dbo.INFORME_OCUPACIONAL",
            "informes": data.get("informes") or [],
            "ultima_observacion": data.get("ultima_observacion"),
            "message": data.get("message"),
        },
        data.get("pii_enmascarados") or {},
    )


def list_ocupantes(codigo_prinex: str) -> dict[str, Any]:
    """Retrocompat: recuento de ocupantes."""
    database = _database()
    exact, like_full, like_suffix = _prinex_params(codigo_prinex)
    ocupantes = _fetch_ocupantes(database, exact, like_full, like_suffix)
    posesion = get_posesion(codigo_prinex).get("posesion") or {}
    familias = posesion.get("NUMERO_FAMILIAS") if ocupantes["total_ocupantes"] else posesion.get("NUMERO_FAMILIAS")

    return attach_pii_stats(
        {
            "source": database,
            "codigo_prinex": exact,
            "total_ocupantes": ocupantes["total_ocupantes"],
            "menores_detectados": ocupantes["menores_detectados"],
            "familias": familias,
            "ocupantes": ocupantes["ocupantes"],
            "message": None if ocupantes["ocupantes"] else "Sin ocupantes registrados para el activo.",
        },
        ocupantes.get("pii_enmascarados") or {},
    )


def get_inmueble_general(codigo_prinex: str) -> dict[str, Any]:
    """Datos generales del inmueble desde GDP INMUEBLE (fallback NewMMT)."""
    database = _database()
    exact, like_full, like_suffix = _prinex_params(codigo_prinex)
    params = where_params(exact, like_full, like_suffix)
    row = fetch_one(
        database,
        f"""
        SELECT TOP 1
            i.ID_PRINEX,
            i.NOMBRE_VIA,
            i.NUMERO,
            i.CODIGO_POSTAL,
            i.ID_MUNICIPIO,
            i.REFERENCIA_CATASTRAL,
            i.NUMERO_FINCA_REGISTRAL,
            i.SUPERFICIE,
            i.ID_TIPOLOGIA_INMUEBLE,
            i.PRECIO_OFICIAL_VENTA,
            i.PRECIO_OFICIAL_ALQUILER,
            i.PRECIO_MIN,
            i.ESTADO_TECNICO_COMERCIAL,
            i.ESTADO_JURIDICO_ADMINISTRATIVO,
            i.PERIMETRO_ESPECIAL,
            i.FECHA_INSCRIPCION,
            i.NEGOCIO,
            i.INTERES_COMERCIAL,
            i.POSESION
        FROM dbo.INMUEBLE i
        WHERE {_inmueble_where("i")}
        {match_order_sql("i.ID_PRINEX")}
        """,
        params,
    )
    if not row:
        return attach_pii_stats({"source": database, "codigo_prinex": exact, "ficha": None}, {})
    ficha, stats = mask_record_with_stats(row)
    return attach_pii_stats(
        {
            "source": database,
            "source_table": "dbo.INMUEBLE",
            "codigo_prinex": exact,
            "ficha": ficha,
            "match_quality": "exact" if normalize_codigo(str(row.get("ID_PRINEX") or "")) == exact else "partial",
        },
        stats,
    )


def get_asset_registro_catastro(codigo_prinex: str) -> dict[str, Any]:
    """Datos registrales/catastrales desde GDP INMUEBLE (POC)."""
    database = _database()
    exact, like_full, like_suffix = _prinex_params(codigo_prinex)
    params = where_params(exact, like_full, like_suffix)
    row = fetch_one(
        database,
        f"""
        SELECT TOP 1
            i.ID_PRINEX,
            i.REFERENCIA_CATASTRAL,
            i.NUMERO_FINCA_REGISTRAL,
            i.FECHA_INSCRIPCION,
            i.FECHA_INSCRIP_REGISTRO,
            i.ESTADO_JURIDICO_ADMINISTRATIVO,
            i.PERIMETRO_ESPECIAL
        FROM dbo.INMUEBLE i
        WHERE {_inmueble_where("i")}
        {match_order_sql("i.ID_PRINEX")}
        """,
        params,
    )
    registro, stats = mask_record_with_stats(row) if row else (None, {})
    return attach_pii_stats(
        {
            "source": database,
            "codigo_prinex": exact,
            "registro_catastro": registro,
            "message": None if row else "Sin datos registrales/catastrales en GDP.",
        },
        stats,
    )


def _codigo_plano(codigo: str) -> str:
    return normalize_codigo(str(codigo or "")).replace("-", "").replace(" ", "").upper()


def _as_text(value: Any) -> str:
    """El modelo suele mandar CP como int (46600). FastMCP/Pydantic lo rechazaba como str."""
    if value is None or isinstance(value, bool):
        return ""
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def _as_limite(value: Any, *, default: int = 50, lo: int = 1, hi: int = 100) -> int:
    try:
        n = int(value)
    except (TypeError, ValueError):
        n = default
    return min(max(n, lo), hi)


_POSESION_LOTE_SELECT = """
        SELECT
            CAST(i.ID_PRINEX AS NVARCHAR(200)) AS ID_PRINEX,
            i.ID_INMUEBLE,
            p.ID_POSESION,
            p.FECHA_ENTRADA,
            p.FECHA_CIERRE,
            p.NUMERO_FAMILIAS,
            ep.DESC_ESTADO_POSESION
        FROM dbo.INMUEBLE i
        LEFT JOIN dbo.POSESION p ON p.ID_INMUEBLE = i.ID_INMUEBLE
        LEFT JOIN dbo.ESTADO_POSESION ep ON ep.ID_ESTADO_POSESION = p.ID_ESTADO_POSESION
"""


def _aggregate_posesion_rows(
    rows: list[dict[str, Any]],
) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
    posesiones: dict[str, dict[str, Any]] = {}
    id_inmueble_by_plano: dict[str, Any] = {}
    for row in rows:
        key = _codigo_plano(row.get("ID_PRINEX") or row.get("CODIGO_PLANO") or "")
        if not key:
            continue
        if row.get("ID_INMUEBLE") is not None:
            id_inmueble_by_plano.setdefault(key, row["ID_INMUEBLE"])
        agg = posesiones.setdefault(
            key,
            {"en_gdp": True, "abierta": False, "familias": None, "ultima_entrada": None, "estado": None},
        )
        if row.get("ID_POSESION") is None:
            continue
        entrada = row.get("FECHA_ENTRADA")
        if entrada and (agg["ultima_entrada"] is None or entrada > agg["ultima_entrada"]):
            agg["ultima_entrada"] = entrada
            agg["estado"] = row.get("DESC_ESTADO_POSESION")
        if row.get("FECHA_CIERRE") is None:
            agg["abierta"] = True
            familias = row.get("NUMERO_FAMILIAS")
            if familias is not None:
                agg["familias"] = max(agg["familias"] or 0, int(familias))
    return posesiones, id_inmueble_by_plano


def _fetch_posesiones_lote(database: str, raws: list[str]) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
    """Primero IN exacto (sargable). REPLACE solo para códigos que no cruzaron."""
    if not raws:
        return {}, {}
    planos = [_codigo_plano(r) for r in raws]
    placeholders = ",".join("?" for _ in raws)
    rows = fetch_all(
        database,
        f"{_POSESION_LOTE_SELECT} WHERE CAST(i.ID_PRINEX AS NVARCHAR(200)) IN ({placeholders})",
        tuple(raws),
    )
    posesiones, ids = _aggregate_posesion_rows(rows)
    missing = [p for p in planos if p not in posesiones]
    if missing:
        codigo_plano_sql = "REPLACE(REPLACE(CAST(i.ID_PRINEX AS NVARCHAR(200)), '-', ''), ' ', '')"
        ph2 = ",".join("?" for _ in missing)
        rows2 = fetch_all(
            database,
            f"{_POSESION_LOTE_SELECT} WHERE {codigo_plano_sql} IN ({ph2})",
            tuple(missing),
        )
        extra_pos, extra_ids = _aggregate_posesion_rows(rows2)
        posesiones.update(extra_pos)
        ids.update(extra_ids)
    return posesiones, ids


def _fetch_ocupantes_lote(database: str, id_inmueble_by_plano: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    ocupantes_zona: dict[str, list[dict[str, Any]]] = {}
    if not id_inmueble_by_plano or not table_exists(database, "dbo", "OCUPANTE_POSESION"):
        return ocupantes_zona
    ids = list(id_inmueble_by_plano.values())
    plano_by_id = {v: k for k, v in id_inmueble_by_plano.items()}
    placeholders = ",".join("?" for _ in ids)
    for row in fetch_all(
        database,
        f"""
        SELECT
            i.ID_INMUEBLE,
            op.FECHA_NACIMIENTO
        FROM dbo.OCUPANTE_POSESION op
        INNER JOIN dbo.POSESION p ON p.ID_POSESION = op.ID_POSESION
        INNER JOIN dbo.INMUEBLE i ON i.ID_INMUEBLE = p.ID_INMUEBLE
        WHERE op.FECHA_BAJA IS NULL
          AND p.FECHA_CIERRE IS NULL
          AND i.ID_INMUEBLE IN ({placeholders})
        """,
        tuple(ids),
    ):
        key = plano_by_id.get(row.get("ID_INMUEBLE"))
        if key:
            ocupantes_zona.setdefault(key, []).append(row)
    return ocupantes_zona


def resumen_ocupacion_zona(
    localidad: str | int = "",
    provincia: str | int = "",
    cp: str | int = "",
    limite: int | str = 50,
) -> dict[str, Any]:
    """Ocupación agregada de una zona: filas por activo (aptas para hojas_ref) + resumen con % de ocupados.

    La zona se resuelve en NewMMT (RealEstates tiene geografía); el estado
    posesorio sale de GDP en una sola pasada por lote. Es la vía por zona:
    no recibe lista de códigos ni sustituye a get_possession_status por activo.
    """
    from shared.queries.search_filters import append_newmmt_zona_lote_conditions

    database = _database()
    localidad = _as_text(localidad)
    provincia = _as_text(provincia)
    cp = _as_text(cp)
    limite = _as_limite(limite)
    if not (localidad or provincia or cp):
        return {"ok": False, "error": "Indica localidad, provincia o CP.", "filas": [], "resumen": None}

    newmmt_db = db_name("DB_NEWMMT", "ALS_NEWMMT")
    if not database_exists(newmmt_db) or not table_exists(newmmt_db, "dbo", "RealEstates"):
        raise DatabaseError(f"Base [{newmmt_db}] o tabla RealEstates no disponible para resolver la zona.")

    conditions = ["IsDeleted = 0"]
    params: list[Any] = []
    append_newmmt_zona_lote_conditions(conditions, params, provincia=provincia, cp=cp, localidad=localidad)
    where = " AND ".join(conditions)
    fetch_n = limite + 1
    activos = fetch_all(
        newmmt_db,
        f"""
        SELECT TOP ({fetch_n})
            CAST(Code AS NVARCHAR(200)) AS CODIGO_PRINEX,
            Address AS DIRECCION,
            PostalCode AS CP,
            Province AS PROVINCIA
        FROM dbo.RealEstates
        WHERE {where}
        ORDER BY Code
        """,
        tuple(params),
    )
    hay_mas = len(activos) > limite
    activos = activos[:limite]
    filtro = {"localidad": localidad or None, "provincia": provincia or None, "cp": cp or None}
    if not activos:
        return {
            "source": f"{newmmt_db} + {database}",
            "filtro": filtro,
            "filas": [],
            "resumen": {"TOTAL_ZONA": 0, "ANALIZADOS": 0, "HAY_MAS": False},
            "message": "Sin activos para ese filtro de zona.",
        }

    raws = [str(a.get("CODIGO_PRINEX") or "").strip() for a in activos]
    planos = [_codigo_plano(r) for r in raws]
    posesiones, id_inmueble_by_plano = _fetch_posesiones_lote(database, [r for r in raws if r])
    ocupantes_zona = _fetch_ocupantes_lote(database, id_inmueble_by_plano)

    filas: list[dict[str, Any]] = []
    ocupados = con_menores = sin_datos = 0
    for activo, plano in zip(activos, planos):
        agg = posesiones.get(plano)
        occ_rows = ocupantes_zona.get(plano, [])
        menores = _count_menores(occ_rows)
        if agg is None:
            estado_ocupacion = "sin datos"
            sin_datos += 1
        elif agg["abierta"]:
            estado_ocupacion = "SI"
            ocupados += 1
            if menores:
                con_menores += 1
        else:
            estado_ocupacion = "NO"
        filas.append(
            {
                "CODIGO_PRINEX": activo.get("CODIGO_PRINEX"),
                "DIRECCION": activo.get("DIRECCION"),
                "CP": activo.get("CP"),
                "PROVINCIA": activo.get("PROVINCIA"),
                "OCUPADO": estado_ocupacion,
                "TOTAL_OCUPANTES": len(occ_rows) if agg is not None else None,
                "MENORES": menores if agg is not None else None,
                "FAMILIAS": (agg or {}).get("familias"),
                "ESTADO_POSESION": (agg or {}).get("estado"),
                "FECHA_ULTIMA_OCUPACION": (agg or {}).get("ultima_entrada"),
            }
        )

    analizados = len(filas)
    con_datos = analizados - sin_datos
    filas_masked, stats = mask_records_with_stats(filas)
    return attach_pii_stats(
        {
            "source": f"{newmmt_db} + {database}",
            "filtro": filtro,
            "filas": filas_masked,
            "resumen": {
                "TOTAL_ZONA": analizados,
                "ANALIZADOS": analizados,
                "HAY_MAS": hay_mas,
                "CON_DATOS_GDP": con_datos,
                "OCUPADOS": ocupados,
                "PCT_OCUPADOS": round(ocupados * 100.0 / con_datos, 1) if con_datos else None,
                "CON_MENORES": con_menores,
                "SIN_DATOS": sin_datos,
            },
            "message": (
                f"Muestra de {analizados} activos; hay más en la zona (no se cuenta el total para no bloquear)."
                if hay_mas
                else None
            ),
        },
        stats,
    )
