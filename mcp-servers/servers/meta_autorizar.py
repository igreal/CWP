#!/usr/bin/env python3
"""Guarda el token de Instagram para MCP-META.

    python servers/meta_autorizar.py <TOKEN> [--app-secret SECRETO]

Cómo obtener el token (una vez):
1. developers.facebook.com → Crear app → tipo «Empresa» → producto «Instagram» →
   «API setup with Instagram login».
2. Añade la cuenta profesional @subacuatico_web como tester (Roles) y acéptalo en Instagram
   (Configuración → Apps y sitios web → Invitaciones de tester).
3. En «Generate access tokens» pulsa «Generate token» para la cuenta: es un token de larga
   duración (60 días) con instagram_business_basic, instagram_business_content_publish,
   instagram_business_manage_comments e instagram_business_manage_insights.
Si pegas un token de corta duración, añade --app-secret (Instagram → App secret) para canjearlo.
El conector lo renueva solo antes de que caduque.
"""
from __future__ import annotations

import argparse
import sys
from datetime import timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import httpx  # noqa: E402

from shared import subacuatico as S  # noqa: E402

API = "https://graph.instagram.com"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("token")
    ap.add_argument("--app-secret", default="")
    a = ap.parse_args()
    token, expira = a.token.strip(), 60 * 86400
    if a.app_secret:
        r = httpx.get(f"{API}/access_token", params={"grant_type": "ig_exchange_token", "client_secret": a.app_secret,
                                                     "access_token": token}, timeout=30)
        r.raise_for_status()
        token, expira = r.json()["access_token"], int(r.json().get("expires_in", expira))
    r = httpx.get(f"{API}/me", params={"fields": "user_id,username,account_type", "access_token": token}, timeout=30)
    if r.status_code >= 400:
        sys.exit(f"✖ Instagram rechazó el token: {r.text[:300]}")
    me = r.json()
    S.guardar_cred("instagram", {"access_token": token, "ig_user_id": str(me["user_id"]), "usuario": me.get("username"),
                                 "expira": (S.ahora_utc() + timedelta(seconds=expira)).isoformat()})
    print(f"✔ Instagram autorizado: @{me.get('username')} ({me.get('account_type')}) · token en {S.cred_path('instagram')}")


if __name__ == "__main__":
    main()
