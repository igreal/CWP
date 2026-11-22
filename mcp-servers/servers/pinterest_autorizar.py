#!/usr/bin/env python3
"""Autoriza a CWP a publicar pines en la cuenta de Pinterest (OAuth 2.0, API v5).

    python servers/pinterest_autorizar.py

Requisitos (una vez), en developers.pinterest.com:
1. Crea una app (prueba en «trial» hasta que la aprueben para estándar).
2. Redirect URI: la de PINTEREST_REDIRECT_URI (p. ej.
   https://www.subacuatico.com/pinterest-callback; puede devolver 404: solo hay
   que copiar la URL a la que vuelve el navegador).
3. PINTEREST_APP_ID y PINTEREST_APP_SECRET en .env.mac.
En modo trial Pinterest solo deja publicar en la cuenta dueña de la app.
"""
from __future__ import annotations

import base64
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

SCOPES = "boards:read,boards:write,pins:read,pins:write,user_accounts:read"


def main() -> None:
    cid, secret = os.getenv("PINTEREST_APP_ID", ""), os.getenv("PINTEREST_APP_SECRET", "")
    redirect = os.getenv("PINTEREST_REDIRECT_URI", "")
    if not (cid and secret and redirect):
        sys.exit("✖ Faltan PINTEREST_APP_ID, PINTEREST_APP_SECRET o PINTEREST_REDIRECT_URI en .env.mac")
    state = secrets.token_urlsafe(16)
    url = "https://www.pinterest.com/oauth/?" + urlencode(
        {"response_type": "code", "client_id": cid, "redirect_uri": redirect, "scope": SCOPES, "state": state})
    print("\n1. Abre esta URL en el navegador, entra con la cuenta de Pinterest y autoriza:\n")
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
    r = httpx.post("https://api.pinterest.com/v5/oauth/token",
                   data={"grant_type": "authorization_code", "code": code, "redirect_uri": redirect},
                   headers={"Authorization": f"Basic {basic}",
                            "Content-Type": "application/x-www-form-urlencoded"}, timeout=30)
    r.raise_for_status()
    d = r.json()
    if "access_token" not in d:
        sys.exit(f"✖ Pinterest no devolvió token: {d}")
    cred = {"access_token": d["access_token"], "refresh_token": d.get("refresh_token", ""),
            "expira": (S.ahora_utc() + timedelta(seconds=int(d.get("expires_in", 2592000)))).isoformat()}
    me = httpx.get("https://api.pinterest.com/v5/user_account",
                   headers={"Authorization": f"Bearer {d['access_token']}"}, timeout=30).json()
    if me.get("username"):
        cred["usuario"] = me["username"]
        cred["nombre"] = me.get("business_name") or me.get("username", "")
    boards = httpx.get("https://api.pinterest.com/v5/boards",
                       headers={"Authorization": f"Bearer {d['access_token']}"},
                       params={"page_size": 100}, timeout=30).json().get("items") or []
    if boards:
        print("\nTableros disponibles:")
        for i, b in enumerate(boards, 1):
            print(f"  {i}. {b.get('name')}")
        elegido = input("Nº del tablero por defecto para los pines [1]: ").strip() or "1"
        try:
            b = boards[max(0, min(int(elegido) - 1, len(boards) - 1))]
            cred["tablero_id"], cred["tablero"] = str(b["id"]), b.get("name", "")
        except (ValueError, IndexError, KeyError):
            pass
    S.guardar_cred("pinterest", cred)
    print(f"\n✔ Cuenta «{cred.get('nombre', '?')}» autorizada; token en {S.cred_path('pinterest')}."
          + (f" Tablero por defecto: {cred.get('tablero')}." if cred.get("tablero") else ""))


if __name__ == "__main__":
    main()
