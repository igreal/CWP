#!/usr/bin/env python3
"""Guarda el token de Instagram para MCP-META con el inicio de sesión UNIFICADO (vía Facebook).

    python servers/meta_autorizar_fb.py <TOKEN> [--usuario subacuatico_web]

Las apps nuevas de Meta ya no ofrecen «API setup with Instagram login»; usan la configuración
«API de Instagram (inicio de sesión unificado)» con token de usuario del sistema (no caduca).
Ese token es de Facebook: se usa contra graph.facebook.com y el id es el de la cuenta de
Instagram Business vinculada a una página de Facebook del portfolio comercial.

Cómo obtener el token: developers.facebook.com → app «CWP Subacuatico» → Casos de uso →
API de Instagram → API setup with Unified login → 2. Generar tokens de acceso → Agregar cuenta.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import httpx
from shared import subacuatico as S

FB = "https://graph.facebook.com"
IG = "https://graph.instagram.com"
VERSION = "v25.0"
# Portfolios: Subacuatico.com (dueño de @subacuatico_web) y CWP Subacuatico (dueño de la app)
BUSINESS_IDS = ("1460697249318753", "1132827176383504")


def _cuentas_fb(token: str) -> list[dict]:
    r = httpx.get(f"{FB}/{VERSION}/me/accounts", params={"fields": "name,instagram_business_account{id,username}",
                                                          "limit": 100, "access_token": token}, timeout=30)
    if r.status_code >= 400:
        return []
    return [{"id": p["instagram_business_account"]["id"], "usuario": p["instagram_business_account"].get("username"),
             "pagina": p.get("name")} for p in r.json().get("data", []) if p.get("instagram_business_account")]


def _get(path: str, token: str, **params) -> tuple[int, dict]:
    r = httpx.get(f"{FB}/{VERSION}/{path}", params={**params, "access_token": token}, timeout=30)
    try:
        return r.status_code, r.json()
    except Exception:  # noqa: BLE001
        return r.status_code, {"raw": r.text[:200]}


def _ig_de(id_: str, token: str) -> dict | None:
    """Devuelve la cuenta si id_ es una cuenta de Instagram, o la de la página si id_ es una página."""
    st, d = _get(id_, token, fields="id,username")
    if st < 400 and d.get("username"):
        return {"id": str(d["id"]), "usuario": d["username"], "pagina": None}
    st, d = _get(id_, token, fields="name,instagram_business_account{id,username}")
    if st < 400 and d.get("instagram_business_account"):
        ig = d["instagram_business_account"]
        return {"id": str(ig["id"]), "usuario": ig.get("username"), "pagina": d.get("name")}
    return None


def _cuentas_debug(token: str, candidatos: list[str]) -> tuple[list[dict], str]:
    """Token de usuario del sistema: /me/accounts puede venir vacío y debug_token exige token de app.
    Probamos los portfolios conocidos y los ids candidatos (cuenta de IG o página)."""
    diag = []
    st, me = _get("me", token, fields="id,name")
    diag.append(f"/me {st}: {me}")
    cuentas: list[dict] = []
    for c in candidatos:
        x = _ig_de(c, token)
        if x:
            return [x], ""
    for biz in BUSINESS_IDS:
        for ep in ("owned_instagram_accounts", "instagram_accounts", "client_instagram_accounts"):
            st, d = _get(f"{biz}/{ep}", token, fields="id,username", limit=50)
            if st < 400:
                cuentas += [{"id": str(x["id"]), "usuario": x.get("username"), "pagina": None} for x in d.get("data", [])]
            else:
                diag.append(f"{biz}/{ep} {st}: {str(d)[:160]}")
    for c in candidatos:
        x = _ig_de(c, token)
        if x:
            cuentas.append(x)
        else:
            st, d = _get(c, token, fields="id,username")
            diag.append(f"id {c} {st}: {str(d)[:200]}")
    vistos, unicas = set(), []
    for c in cuentas:
        if c["id"] not in vistos:
            vistos.add(c["id"]); unicas.append(c)
    return unicas, " | ".join(diag)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("token")
    ap.add_argument("--usuario", default="subacuatico_web")
    ap.add_argument("--ig-id", action="append", default=[], help="id de la cuenta de IG o de su página (se puede repetir)")
    a = ap.parse_args()
    token = a.token.strip()

    cuentas = _cuentas_fb(token)
    diag = ""
    if not cuentas:
        cuentas, diag = _cuentas_debug(token, a.ig_id + ["17841439151747451", "1335665302974167"])
    if cuentas:
        elegida = next((c for c in cuentas if (c["usuario"] or "").lower() == a.usuario.lower()), None)
        if not elegida:
            sys.exit(f"✖ El token no da acceso a @{a.usuario}. Cuentas visibles: "
                     + ", ".join(f"@{c['usuario']} (página {c['pagina']})" for c in cuentas))
        S.guardar_cred("instagram", {"access_token": token, "ig_user_id": str(elegida["id"]), "usuario": elegida["usuario"],
                                     "api": FB, "login": "unificado", "pagina": elegida["pagina"]})
        print(f"✔ Instagram autorizado (unificado): @{elegida['usuario']} · página «{elegida['pagina'] or '—'}» · "
              f"token sin caducidad en {S.cred_path('instagram')}")
        return

    # Algunos flujos de «Agregar cuenta» devuelven un token de Instagram (graph.instagram.com).
    r = httpx.get(f"{IG}/me", params={"fields": "user_id,username,account_type", "access_token": token}, timeout=30)
    if r.status_code >= 400:
        sys.exit("✖ Ni Facebook ni Instagram aceptan el token (@%s).\n  Facebook: %s\n  Instagram: %s"
                 % (a.usuario, diag or "sin cuentas en /me/accounts", r.text[:300]))
    me = r.json()
    S.guardar_cred("instagram", {"access_token": token, "ig_user_id": str(me["user_id"]), "usuario": me.get("username"),
                                 "api": IG, "login": "instagram",
                                 "expira": (S.ahora_utc() + __import__("datetime").timedelta(days=60)).isoformat()})
    print(f"✔ Instagram autorizado (token de Instagram): @{me.get('username')} · en {S.cred_path('instagram')}")


if __name__ == "__main__":
    main()
