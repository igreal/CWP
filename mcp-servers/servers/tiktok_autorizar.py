#!/usr/bin/env python3
"""Autoriza a CWP a publicar en la cuenta de TikTok de Subacuático (Login Kit + Content Posting API).

    python servers/tiktok_autorizar.py

Requisitos (una vez), en developers.tiktok.com:
1. Crea una app, añade los productos «Login Kit» y «Content Posting API» (activa Direct Post).
2. Scopes: user.info.basic, video.publish, video.upload, video.list.
3. Redirect URI de Login Kit: la de TIKTOK_REDIRECT_URI (p. ej. https://www.subacuatico.com/tiktok-callback;
   puede devolver 404: solo hay que copiar la URL a la que vuelve el navegador).
4. TIKTOK_CLIENT_KEY y TIKTOK_CLIENT_SECRET en .env.mac.
Hasta que TikTok audite la app, las publicaciones solo pueden ser privadas (SELF_ONLY).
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

import httpx  # noqa: E402

from shared import subacuatico as S  # noqa: E402

SCOPES = "user.info.basic,video.publish,video.upload,video.list"


def main() -> None:
    key, secret = os.getenv("TIKTOK_CLIENT_KEY", ""), os.getenv("TIKTOK_CLIENT_SECRET", "")
    redirect = os.getenv("TIKTOK_REDIRECT_URI", "")
    if not (key and secret and redirect):
        sys.exit("✖ Faltan TIKTOK_CLIENT_KEY, TIKTOK_CLIENT_SECRET o TIKTOK_REDIRECT_URI en .env.mac")
    state = secrets.token_urlsafe(16)
    url = "https://www.tiktok.com/v2/auth/authorize/?" + urlencode(
        {"client_key": key, "scope": SCOPES, "response_type": "code", "redirect_uri": redirect, "state": state})
    print("\n1. Abre esta URL en el navegador, entra con la cuenta de TikTok de Subacuático y autoriza:\n")
    print(url)
    print("\n2. Pega aquí la URL completa a la que te ha devuelto el navegador:")
    vuelta = input("> ").strip()
    q = parse_qs(urlparse(vuelta).query)
    if q.get("state", [""])[0] != state:
        sys.exit("✖ El parámetro state no coincide; repite el proceso.")
    code = q.get("code", [""])[0]
    if not code:
        sys.exit(f"✖ No hay código en la URL: {q.get('error_description') or q}")
    r = httpx.post("https://open.tiktokapis.com/v2/oauth/token/",
                   data={"client_key": key, "client_secret": secret, "code": code, "grant_type": "authorization_code",
                         "redirect_uri": redirect},
                   headers={"Content-Type": "application/x-www-form-urlencoded"}, timeout=30)
    d = r.json()
    if "access_token" not in d:
        sys.exit(f"✖ TikTok no dio el token: {d}")
    S.guardar_cred("tiktok", {"access_token": d["access_token"], "refresh_token": d.get("refresh_token"),
                              "open_id": d.get("open_id"), "scope": d.get("scope"),
                              "expira": (S.ahora_utc() + timedelta(seconds=int(d.get("expires_in", 86400)))).isoformat()})
    print(f"✔ TikTok autorizado (scopes: {d.get('scope')}) · token en {S.cred_path('tiktok')}")


if __name__ == "__main__":
    main()
