#!/usr/bin/env python3
"""CWP Spider: campaña de demostración en la empresa por defecto (CWP_SEED_SPIDER_DEMO=1).

Crea la organización ficticia de facturas, la campaña de demo (datos inventados), la sincroniza,
simula el etiquetado, la analiza y deja propuestas pendientes. También instala la unidad de
Transformación (DW-T1…T4) con el administrador como responsable. Idempotente: si ya hay una
campaña de demostración, no hace nada.
"""
from __future__ import annotations

import sys
from pathlib import Path

_BACKEND = Path(__file__).resolve().parents[1]
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))

from app.core.config import settings
from app.core.database import SessionLocal
from app.core.tenancy import require_tenant_id
from app.models.discovery import DiscoveryCampaign
from app.models.tenant import Tenant
from app.models.user import User


def main() -> None:
    db = SessionLocal()
    try:
        tenant = db.get(Tenant, require_tenant_id())
        if tenant is None or tenant.slug != settings.CWP_DEFAULT_TENANT:
            return
        if db.query(DiscoveryCampaign).filter(DiscoveryCampaign.name.like("Demostración%")).first():
            print("Spider: la campaña de demostración ya existe, omitiendo.")
            return
        import os

        email = os.getenv("CWP_ADMIN_EMAIL", "")
        admin = (db.query(User).filter(User.email == email).first() if email else None) or \
            db.query(User).filter(User.is_superadmin.is_(True)).first()
        from app.services.discovery.demo_flow import run_demo
        from app.services.discovery.unit import install

        res = run_demo(db, admin)
        install(db, admin.id if admin else None)
        db.commit()
        print(f"Spider: demo creada · {res['mineria']} · hallazgos {res['hallazgos']} · propuestas {res['propuestas']}")
    finally:
        db.close()


if __name__ == "__main__":
    from app.services.tenant_service import each_tenant_main

    each_tenant_main(main)
