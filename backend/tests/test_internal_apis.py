"""Seguridad de /api/internal/* — token fail-closed y aislamiento de la workspace DB."""
from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
from fastapi import HTTPException


class TestInternalToken:
    def test_sin_token_rechaza(self):
        from app.core.internal_auth import check_internal

        with pytest.raises(HTTPException) as exc:
            check_internal(None)
        assert exc.value.status_code == 403

    def test_token_dev_rechazado(self):
        from app.core.internal_auth import check_internal

        with pytest.raises(HTTPException):
            check_internal("cwp-internal")

    def test_token_vacio_rechaza(self):
        with patch("app.core.internal_auth.INTERNAL_TOKEN", ""):
            from app.core.internal_auth import check_internal

            with pytest.raises(HTTPException):
                check_internal("cualquiera")

    def test_token_correcto_pasa(self):
        with patch("app.core.internal_auth.INTERNAL_TOKEN", "tok-123"):
            from app.core.internal_auth import check_internal

            check_internal("tok-123")  # no lanza


class TestWorkspaceDbIsolation:
    """La empresa B no ve ni toca tablas de la empresa A."""

    def _meta_params(self):
        """Captura el SQL/params que _meta manda a la BD."""
        from app.services import workspace_db as WDB

        calls = []
        dw = MagicMock()
        dw.execute.side_effect = lambda *a, **k: calls.append((a, k)) or MagicMock(
            mappings=lambda: MagicMock(first=lambda: None))
        WDB._meta(dw, "clientes", "tenant-A", "dept-1")
        args, kwargs = calls[0]
        sql = str(args[0])
        params = args[1] if len(args) > 1 else kwargs
        return sql, params

    def test_meta_filtra_tenant_y_departamento(self):
        sql, params = self._meta_params()
        assert "tenant_id = :t" in sql
        assert "slug = :s" in sql
        assert "department_id IS NULL OR department_id::text = :d" in sql
        assert params.get("t") == "tenant-A" and params.get("d") == "dept-1"

    def test_meta_sin_dept_no_devuelve_tabla_departamento(self):
        from app.services import workspace_db as WDB

        row = {"id": "x", "department_id": "dept-B", "slug": "s",
               "nombre": "n", "descripcion": "", "columnas": [], "created_by": "", "created_at": None}
        dw = MagicMock()
        dw.execute.return_value.mappings.return_value.first.return_value = row
        assert WDB._meta(dw, "s", "tA", None) is None  # tabla de dept sin dept → inaccesible

    def test_nombre_fisico_incluye_tenant(self):
        from app.services.workspace_db import _table

        assert _table("clientes", "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee") == \
            "dw.t_aaaaaaaabbbb_clientes"
        assert _table("clientes", "tenant-B") != _table("clientes", "tenant-A")
