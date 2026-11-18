"""CWP 3.0 Spider: descubrimiento de procesos reales y transformación, con RLS por empresa.

Revision ID: 024_spider
Revises: 023_expedientes
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

from app.core.db_types import GUID, PortableJSON

revision: str = "024_spider"
down_revision: Union[str, None] = "023_expedientes"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

POLICY = "cwp_tenant_isolation"


def _tables():
    # Las tablas se crean desde los modelos (una sola definición) en orden de dependencias.
    from app.models import discovery as D

    return [
        D.DiscoveryCampaign.__table__,
        D.DiscoverySource.__table__,
        D.DiscoveryActor.__table__,
        D.DiscoveryActorKey.__table__,
        D.DiscoveryActivity.__table__,
        D.DiscoveryVariant.__table__,
        D.DiscoveryCase.__table__,
        D.DiscoveryArtifact.__table__,
        D.DiscoveryEvent.__table__,
        D.DiscoveryLink.__table__,
        D.DiscoveryFinding.__table__,
        D.DiscoveryOpportunity.__table__,
        D.DiscoveryLabel.__table__,
        D.TransformationProposal.__table__,
        D.TransformationEvaluation.__table__,
    ]


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)

    # Columnas nuevas en el mapa de procesos.
    proc_cols = {c["name"] for c in insp.get_columns("org_processes")}
    if "discovered_campaign_id" not in proc_cols:
        op.add_column("org_processes", sa.Column("discovered_campaign_id", GUID(), nullable=True))
    step_cols = {c["name"] for c in insp.get_columns("org_process_steps")}
    if "medido" not in step_cols:
        op.add_column("org_process_steps", sa.Column("medido", PortableJSON(), nullable=True))

    tables = _tables()
    # CWP 5.0: los modelos ya llevan department_id (FK a departments, que crea la 027).
    # En una instalación nueva se crea una tabla provisional y luego se quita la columna;
    # la 027 la añade con su definición completa.
    stub = not insp.has_table("departments")
    if stub:
        op.create_table("departments", sa.Column("id", GUID(), primary_key=True))
    for table in tables:
        table.create(bind, checkfirst=True)
    if stub:
        insp2 = sa.inspect(bind)
        for table in tables:
            if "department_id" not in {c["name"] for c in insp2.get_columns(table.name)}:
                continue
            for fk in insp2.get_foreign_keys(table.name):
                if fk.get("referred_table") == "departments" and fk.get("name"):
                    op.drop_constraint(fk["name"], table.name, type_="foreignkey")
            for ix in insp2.get_indexes(table.name):
                if ix.get("column_names") == ["department_id"]:
                    op.drop_index(ix["name"], table_name=table.name)
            op.drop_column(table.name, "department_id")
        op.drop_table("departments")

    insp = sa.inspect(bind)
    existing = {ix["name"] for ix in insp.get_indexes("discovery_events")}
    if "ix_discovery_events_campaign_ts" not in existing:
        op.create_index("ix_discovery_events_campaign_ts", "discovery_events", ["tenant_id", "campaign_id", "ts"])

    if bind.dialect.name.startswith("postgres"):
        cond = (
            "(current_setting('app.bypass_rls', true) = 'on' "
            "OR tenant_id::text = current_setting('app.tenant_id', true))"
        )
        for table in tables:
            name = table.name
            bind.execute(sa.text(
                "DO $$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'cwp_app') "
                f"THEN GRANT SELECT, INSERT, UPDATE, DELETE ON {name} TO cwp_app; END IF; END $$;"
            ))
            bind.execute(sa.text(f"ALTER TABLE {name} ENABLE ROW LEVEL SECURITY"))
            bind.execute(sa.text(f"ALTER TABLE {name} FORCE ROW LEVEL SECURITY"))
            bind.execute(sa.text(f"DROP POLICY IF EXISTS {POLICY} ON {name}"))
            bind.execute(sa.text(f"CREATE POLICY {POLICY} ON {name} USING {cond} WITH CHECK {cond}"))


def downgrade() -> None:
    bind = op.get_bind()
    for table in reversed(_tables()):
        table.drop(bind, checkfirst=True)
    op.drop_column("org_process_steps", "medido")
    op.drop_column("org_processes", "discovered_campaign_id")
