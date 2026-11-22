#!/usr/bin/env python3
"""Autoriza a CWP a publicar en el perfil de LinkedIn (OAuth 2.0, OpenID + w_member_social).

    python servers/linkedin_autorizar.py

Requisitos (una vez), en developer.linkedin.com:
1. Crea una app; en «Products» activa «Share on LinkedIn» y «Sign In with LinkedIn
   using OpenID Connect».
2. Redirect URL autorizada: la de LINKEDIN_REDIRECT_URI (p. ej.
   https://www.subacuatico.com/linkedin-callback; puede devolver 404: solo hay que
   copiar la URL a la que vuelve el navegador).
3. LINKEDIN_CLIENT_ID y LINKEDIN_CLIENT_SECRET en .env.mac.
Publica en el PERFIL de la persona que autoriza (w_member_social). Para una página
de empresa hace falta w_organization_social (producto Community Management).
"""
from __future__ import annotations

import os
import secrets
import sys
from datetime import timedelta
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import httpx
from shared import subacuatico as S

SCOPES = "openid profile email w_member_social"


def main() -> None:
    cid, secret = os.getenv("LINKEDIN_CLIENT_ID", ""), os.getenv("LINKEDIN_CLIENT_SECRET", "")
    redirect = os.getenv("LINKEDIN_REDIRECT_URI", "")
    if not (cid and secret and redirect):
        sys.exit("✖ Faltan LINKEDIN_CLIENT_ID, LINKEDIN_CLIENT_SECRET o LINKEDIN_REDIRECT_URI en .env.mac")
    state = secrets.token_urlsafe(16)
    url = "https://www.linkedin.com/oauth/v2/authorization?" + urlencode(
        {"response_type": "code", "client_id": cid, "redirect_uri": redirect, "scope": SCOPES, "state": state})
    print("\n1. Abre esta URL en el navegador, entra con la cuenta de LinkedIn y autoriza:\n")
    print(url)
    print("\n2. Pega aquí la URL completa a la que te ha devuelto el navegador:")
    vuelta = input("> ").strip()
    q = parse_qs(urlparse(vuelta).query)
    if q.get("state", [""])[0] != state:
        sys.exit("✖ El parámetro state no coincide; repite el proceso.")
    code = q.get("code", [""])[0]
    if not code:
        sys.exit(f"✖ No hay código en la URL: {q.get('error_description') or q}")
    r = httpx.post("https://www.linkedin.com/oauth/v2/accessToken",
                   data={"grant_type": "authorization_code", "code": code,
                         "redirect_uri": redirect, "client_id": cid, "client_secret": secret}, timeout=30)
    r.raise_for_status()
    d = r.json()
    if "access_token" not in d:
        sys.exit(f"✖ LinkedIn no devolvió token: {d}")
    cred = {"access_token": d["access_token"], "refresh_token": d.get("refresh_token", ""),
            "expira": (S.ahora_utc() + timedelta(seconds=int(d.get("expires_in", 5184000)))).isoformat()}
    me = httpx.get("https://api.linkedin.com/v2/userinfo",
                   headers={"Authorization": f"Bearer {d['access_token']}"}, timeout=30).json()
    if me.get("sub"):
        cred["persona"] = me["sub"]
        cred["nombre"] = me.get("name", "")
        cred["email"] = me.get("email", "")
    S.guardar_cred("linkedin", cred)
    print(f"\n✔ Perfil «{cred.get('nombre', '?')}» autorizado; token en {S.cred_path('linkedin')}.")


if __name__ == "__main__":
    main()
