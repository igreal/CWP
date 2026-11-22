#!/usr/bin/env python3
"""Autoriza a CWP a publicar en la cuenta de X (OAuth 2.0 con PKCE).

    python servers/x_autorizar.py

Requisitos (una vez), en developer.x.com:
1. Crea un proyecto y una app; en «User authentication settings» activa OAuth 2.0
   tipo «Web App» y permisos de lectura y escritura.
2. Callback URI: la de X_REDIRECT_URI (p. ej. https://www.subacuatico.com/x-callback;
   puede devolver 404: solo hay que copiar la URL a la que vuelve el navegador).
3. X_CLIENT_ID y X_CLIENT_SECRET en .env.mac.
En el plan gratuito de la API solo se publican posts de texto (100/mes); la
subida de imágenes exige plan de pago.
"""
from __future__ import annotations

import base64
import hashlib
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

SCOPES = "tweet.read tweet.write users.read offline.access media.write"


def main() -> None:
    cid, secret = os.getenv("X_CLIENT_ID", ""), os.getenv("X_CLIENT_SECRET", "")
    redirect = os.getenv("X_REDIRECT_URI", "")
    if not (cid and secret and redirect):
        sys.exit("✖ Faltan X_CLIENT_ID, X_CLIENT_SECRET o X_REDIRECT_URI en .env.mac")
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    state = secrets.token_urlsafe(16)
    url = "https://x.com/i/oauth2/authorize?" + urlencode(
        {"response_type": "code", "client_id": cid, "redirect_uri": redirect,
         "scope": SCOPES, "state": state, "code_challenge": challenge, "code_challenge_method": "S256"})
    print("\n1. Abre esta URL en el navegador, entra con la cuenta de X y autoriza:\n")
    print(url)
    print("\n2. Pega aquí la URL completa a la que te ha devuelto el navegador:")
    vuelta = input("> ").strip()
    q = parse_qs(urlparse(vuelta).query)
    if q.get("state", [""])[0] != state:
        sys.exit("✖ El parámetro state no coincide; repite el proceso.")
    code = q.get("code", [""])[0]
    if not code:
        sys.exit(f"✖ No hay código en la URL: {q.get('error_description') or q}")
    basic = base64.b64encode(f"{cid}:{secret}".encode()).decode()
    r = httpx.post("https://api.x.com/2/oauth2/token",
                   data={"grant_type": "authorization_code", "code": code,
                         "redirect_uri": redirect, "code_verifier": verifier},
                   headers={"Authorization": f"Basic {basic}",
                            "Content-Type": "application/x-www-form-urlencoded"}, timeout=30)
    r.raise_for_status()
    d = r.json()
    if "access_token" not in d:
        sys.exit(f"✖ X no devolvió token: {d}")
    cred = {"access_token": d["access_token"], "refresh_token": d.get("refresh_token", ""),
            "expira": (S.ahora_utc() + timedelta(seconds=int(d.get("expires_in", 7200)))).isoformat()}
    me = httpx.get("https://api.x.com/2/users/me", headers={"Authorization": f"Bearer {d['access_token']}"},
                   params={"user.fields": "id,name,username"}, timeout=30).json().get("data") or {}
    if me.get("username"):
        cred["usuario"] = me["username"]
        cred["nombre"] = me.get("name", "")
    S.guardar_cred("x", cred)
    print(f"\n✔ Cuenta @{cred.get('usuario', '?')} autorizada; token en {S.cred_path('x')}.")


if __name__ == "__main__":
    main()
