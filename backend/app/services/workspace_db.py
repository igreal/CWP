"""Workspace DB · tablas reales que los agentes crean/consultan sin Excel.

Capa genérica del motor: el agente da nombre + columnas + filas (JSON); el
servicio materializa una tabla real en el schema ``dw`` con DDL/CRUD
parametrizado — nunca SQL crudo del modelo. El scoping empresa/departamento se
guarda en la tabla de metadatos ``dw_tables`` (NULL = general, visible a todos).

Límites de seguridad: identificadores whitelist, tipos cerrados, filas y
columnas acotadas — el modelo no puede inyectar DDL ni tocar otros schemas.
"""
from __future__ import annotations

import re
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

_SCHEMA = "dw"
_IDENT = re.compile(r"^[a-z][a-z0-9_]{0,60}$")
_TYPES = {"texto": "text", "numero": "numeric", "fecha": "date",
          "bool": "boolean", "json": "jsonb"}
_MAX_COLS, _MAX_ROWS, _MAX_LIMIT = 60, 500, 2000


def _ident(v: str, qué: str = "identificador") -> str:
    s = (v or "").strip().lower()
    if not _IDENT.match(s):
        raise ValueError(f"{qué} inválido «{v}» — minúsculas, dígitos y _, empieza por letra")
    return s


def _table(slug: str, tenant_id: str) -> str:
    short = tenant_id.replace("-", "")[:12]
    return f"{_SCHEMA}.t_{short}_{_ident(slug, 'tabla')}"


def ensure(dw: Session) -> None:
    """Crea la tabla de metadatos si falta (idempotente).

    El schema ``dw`` se crea en el despliegue (el rol app tiene CREATE solo
    sobre el schema, no sobre la BD).
    """
    exists = dw.execute(text(
        "SELECT 1 FROM information_schema.schemata WHERE schema_name = :s"),
        {"s": _SCHEMA}).first()
    if not exists:
        dw.execute(text(f"CREATE SCHEMA IF NOT EXISTS {_SCHEMA}"))
    dw.execute(text(f"""
        CREATE TABLE IF NOT EXISTS {_SCHEMA}.dw_tables (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id uuid NOT NULL,
            department_id uuid NULL,
            slug varchar(80) NOT NULL,
            nombre varchar(200) NOT NULL,
            descripcion text NOT NULL DEFAULT '',
            columnas jsonb NOT NULL DEFAULT '[]',
            created_by varchar(120) NOT NULL DEFAULT '',
            created_at timestamp NOT NULL DEFAULT now(),
            UNIQUE (tenant_id, department_id, slug))"""))
    dw.commit()


def _meta(dw: Session, slug: str, tenant_id: str, dept_id: Optional[str]) -> Optional[dict]:
    row = dw.execute(text(f"""SELECT id, tenant_id, department_id, slug, nombre,
        descripcion, columnas, created_by, created_at
        FROM {_SCHEMA}.dw_tables
        WHERE tenant_id = :t AND slug = :s
          AND (department_id IS NULL OR department_id::text = :d)
        ORDER BY created_at LIMIT 1"""),
        {"t": tenant_id, "s": slug, "d": dept_id or ""}).mappings().first()
    if not row:
        return None
    if row["department_id"] is not None and not dept_id:
        return None  # tabla de departamento sin dept_id → inaccesible
    return dict(row)


def _meta_out(m: dict) -> dict:
    return {"slug": m["slug"], "nombre": m["nombre"], "descripcion": m["descripcion"],
            "department_id": str(m["department_id"]) if m["department_id"] else None,
            "columnas": m["columnas"], "creado_por": m["created_by"],
            "created_at": str(m["created_at"])}


def list_tables(dw: Session, tenant_id: str, dept_id: Optional[str]) -> list[dict]:
    rows = dw.execute(text(f"""
        SELECT * FROM {_SCHEMA}.dw_tables WHERE tenant_id = :t
        AND (department_id IS NULL OR department_id::text = :d)
        ORDER BY created_at"""),
        {"t": tenant_id, "d": dept_id or ""}).mappings().all()
    return [_meta_out(dict(r)) for r in rows]


def create_table(dw: Session, tenant_id: str, dept_id: Optional[str], nombre: str,
                 columnas: list[dict], descripcion: str = "", created_by: str = "") -> dict:
    ensure(dw)
    slug = _ident(re.sub(r"[^a-z0-9_]+", "_", nombre.strip().lower()), "nombre de tabla")
    if _meta(dw, slug, tenant_id, dept_id):
        raise ValueError(f"Ya existe la tabla «{slug}»")
    cols = [{"nombre": _ident(c.get("nombre", ""), "columna"),
             "tipo": _TYPES.get((c.get("tipo") or "texto").lower(), "text")}
            for c in (columnas or [])][:_MAX_COLS]
    if not cols:
        raise ValueError("La tabla necesita al menos una columna")
    ddl = ", ".join(f"{c['nombre']} {c['tipo']}" for c in cols)
    dw.execute(text(f"""CREATE TABLE {_table(slug, tenant_id)} (
        id bigserial PRIMARY KEY, created_at timestamp DEFAULT now(),
        updated_at timestamp DEFAULT now(), {ddl})"""))
    dw.execute(text(f"""INSERT INTO {_SCHEMA}.dw_tables
        (tenant_id, department_id, slug, nombre, descripcion, columnas, created_by)
        VALUES (:t, :d, :s, :n, :ds, CAST(:cs AS jsonb), :cb)"""),
        {"t": tenant_id, "d": dept_id, "s": slug, "n": nombre, "ds": descripcion,
         "cs": __import__("json").dumps(cols), "cb": created_by})
    dw.commit()
    return _meta_out(_meta(dw, slug, tenant_id, dept_id))


def insert_rows(dw: Session, tenant_id: str, dept_id: Optional[str],
                slug: str, filas: list[dict]) -> dict:
    meta = _meta(dw, slug, tenant_id, dept_id)
    if not meta:
        raise ValueError(f"Tabla «{slug}» no encontrada o no visible")
    cols = {c["nombre"] for c in meta["columnas"]}
    done = 0
    for fila in filas[:_MAX_ROWS]:
        data = {k: v for k, v in fila.items() if k in cols}
        if not data:
            continue
        ks = ", ".join(data); vs = ", ".join(f":{k}" for k in data)
        dw.execute(text(f"INSERT INTO {_table(slug, tenant_id)} ({ks}) VALUES ({vs})"), data)
        done += 1
    dw.commit()
    return {"ok": True, "insertadas": done}


def read_rows(dw: Session, tenant_id: str, dept_id: Optional[str], slug: str,
              filtro: Optional[dict] = None, limite: int = 200) -> dict:
    meta = _meta(dw, slug, tenant_id, dept_id)
    if not meta:
        raise ValueError(f"Tabla «{slug}» no encontrada o no visible")
    cols = {c["nombre"] for c in meta["columnas"]} | {"id", "created_at", "updated_at"}
    where, params = "", {}
    for k, v in (filtro or {}).items():
        if k in cols:
            params[k] = v
    if params:
        where = "WHERE " + " AND ".join(f"{k} = :{k}" for k in params)
    rows = dw.execute(text(f"SELECT * FROM {_table(slug, tenant_id)} {where} "
                           f"ORDER BY id DESC LIMIT :lim"),
                      {**params, "lim": min(limite, _MAX_LIMIT)}).mappings().all()
    return {"tabla": slug, "columnas": meta["columnas"], "filas": [dict(r) for r in rows],
            "total": len(rows)}


def update_rows(dw: Session, tenant_id: str, dept_id: Optional[str], slug: str,
                filtro: dict, cambios: dict) -> dict:
    meta = _meta(dw, slug, tenant_id, dept_id)
    if not meta:
        raise ValueError(f"Tabla «{slug}» no encontrada o no visible")
    cols = {c["nombre"] for c in meta["columnas"]}
    sets = {k: v for k, v in (cambios or {}).items() if k in cols}
    wheres = {f"w_{k}": v for k, v in (filtro or {}).items() if k in cols}
    if not sets:
        raise ValueError("Sin columnas válidas que actualizar")
    if not wheres:
        raise ValueError("El filtro es obligatorio — sin filtro se actualizaría todo")
    set_sql = ", ".join(f"{k} = :s_{k}" for k in sets)
    where_sql = " AND ".join(f"{k[2:]} = :{k}" for k in wheres)
    params = {f"s_{k}": v for k, v in sets.items()} | wheres
    r = dw.execute(text(f"UPDATE {_table(slug, tenant_id)} SET {set_sql}, "
                        f"updated_at = now() WHERE {where_sql}"), params)
    dw.commit()
    return {"ok": True, "actualizadas": r.rowcount}


def delete_rows(dw: Session, tenant_id: str, dept_id: Optional[str], slug: str, filtro: dict) -> dict:
    meta = _meta(dw, slug, tenant_id, dept_id)
    if not meta:
        raise ValueError(f"Tabla «{slug}» no encontrada o no visible")
    cols = {c["nombre"] for c in meta["columnas"]}
    wheres = {f"w_{k}": v for k, v in (filtro or {}).items() if k in cols}
    if not wheres:
        raise ValueError("El filtro es obligatorio — sin filtro se borraría todo")
    where_sql = " AND ".join(f"{k[2:]} = :{k}" for k in wheres)
    r = dw.execute(text(f"DELETE FROM {_table(slug, tenant_id)} WHERE {where_sql}"), wheres)
    dw.commit()
    return {"ok": True, "borradas": r.rowcount}


def drop_table(dw: Session, tenant_id: str, dept_id: Optional[str], slug: str) -> dict:
    meta = _meta(dw, slug, tenant_id, dept_id)
    if not meta:
        raise ValueError(f"Tabla «{slug}» no encontrada o no visible")
    dw.execute(text(f"DROP TABLE IF EXISTS {_table(slug, tenant_id)}"))
    dw.execute(text(f"DELETE FROM {_SCHEMA}.dw_tables WHERE id = :i"), {"i": meta["id"]})
    dw.commit()
    return {"ok": True, "eliminada": slug}
