"""CWP10 · F2: artefactos Office (ONLYOFFICE) con binario versionado.

ALTER ``workspace_artifacts.file_id`` y ``workspace_artifact_versions.file_id`` →
``conversation_files`` (el binario de cada versión queda custodiado como fichero de la conversación).

Revision ID: 034_workspace_office
Revises: 033_agent_workspace
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

from app.core.db_types import GUID

revision: str = "034_workspace_office"
down_revision: Union[str, None] = "033_agent_workspace"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    for table in ("workspace_artifacts", "workspace_artifact_versions"):
        op.add_column(table, sa.Column("file_id", GUID(), sa.ForeignKey("conversation_files.id", ondelete="SET NULL"),
                                       nullable=True))


def downgrade() -> None:
    for table in ("workspace_artifact_versions", "workspace_artifacts"):
        op.drop_column(table, "file_id")
