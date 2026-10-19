"""CWP 5.0 · la marca vuelve a ser CWP: «Kiril» → «CWP» en los textos ya guardados que leen
los agentes y las personas (misiones, reglas, skills, organigrama, procesos, conectores, canales,
roles y nombre de la empresa por defecto). El histórico (mensajes, eventos, auditoría) no se toca.
Los documentos del almacén de conocimiento los cambia backend/scripts/marca_cwp.py.

Revision ID: 028_marca_cwp
Revises: 027_departamentos
"""
from __future__ import annotations

import json
from typing import Any, Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "028_marca_cwp"
down_revision: Union[str, None] = "027_departamentos"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

PAIRS = [("CWP 5.0 (Kiril)", "CWP 5.0"), ("CWP 4.0 (Kiril)", "CWP 4.0"), ("Kiril (CWP 5.0)", "CWP 5.0"),
         ("Kiril (CWP 4.0)", "CWP 4.0"), ("Kiril", "CWP"), ("KIRIL", "CWP")]

COLUMNS: dict[str, list[str]] = {
    "agents": ["name", "mission", "reglas", "owner"],
    "skills": ["name", "summary", "description", "flujo", "reglas"],
    "skill_areas": ["name"],
    "knowledge_areas": ["name", "description"],
    "knowledge_docs": ["name", "summary", "excerpt"],
    "org_units": ["name", "description"],
    "org_positions": ["title", "mission", "description", "responsibilities"],
    "org_processes": ["name", "description"],
    "org_process_steps": ["name", "description"],
    "mcp_servers": ["name", "domain"],
    "mcp_tools": ["description"],
    "agent_bus_channels": ["name", "description"],
    "roles": ["description"],
}


def _fix(v: Any) -> Any:
    if isinstance(v, str):
        for a, b in PAIRS:
            v = v.replace(a, b)
        return v
    if isinstance(v, (dict, list)):
        raw = json.dumps(v, ensure_ascii=False)
        new = _fix(raw)
        return json.loads(new) if new != raw else v
    return v


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    meta = sa.MetaData()
    for table, cols in COLUMNS.items():
        if not insp.has_table(table):
            continue
        t = sa.Table(table, meta, autoload_with=bind)
        cols = [c for c in cols if c in t.c]
        if not cols or "id" not in t.c:
            continue
        cond = sa.or_(*[sa.cast(t.c[c], sa.UnicodeText()).like("%Kiril%") for c in cols]
                      + [sa.cast(t.c[c], sa.UnicodeText()).like("%KIRIL%") for c in cols])
        rows = bind.execute(sa.select(t.c.id, *[t.c[c] for c in cols]).where(cond)).fetchall()
        for row in rows:
            values = {c: _fix(row._mapping[c]) for c in cols}
            changed = {c: v for c, v in values.items() if v != row._mapping[c]}
            if changed:
                bind.execute(t.update().where(t.c.id == row._mapping["id"]).values(**changed))
    if insp.has_table("tenants"):
        bind.execute(sa.text("UPDATE tenants SET name = 'Cognition Workers' WHERE name = 'Kiril'"))


def downgrade() -> None:
    pass  # cambio de textos: no se revierte
