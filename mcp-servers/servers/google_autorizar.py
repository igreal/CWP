#!/usr/bin/env python3
"""Autoriza a CWP a usar la cuenta de Google del despacho (Gmail, Sheets, Docs, Drive).

Se ejecuta UNA vez dentro del contenedor, publicando el puerto del retorno OAuth:

    ./cwp-mac.sh google-autorizar          (Mac)
    ./cwp.sh google-autorizar              (ZGX)

Requisitos: ``credentials.json`` (cliente OAuth «Aplicación de escritorio») en la carpeta
``GOOGLE_AUTH_DIR``. Abre la URL que se imprime, acepta los permisos y el token queda en
``token.json``. Los MCP lo leen en cada llamada: no hace falta reiniciarlos.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from shared import google_client as G  # noqa: E402


def main() -> None:
    from google_auth_oauthlib.flow import InstalledAppFlow

    cred = G.credentials_path()
    if not cred.exists():
        sys.exit(
            f"Falta {cred}.\n"
            "1. https://console.cloud.google.com → crea un proyecto.\n"
            "2. Habilita Gmail API, Google Sheets API, Google Docs API y Google Drive API.\n"
            "3. Pantalla de consentimiento OAuth: tipo Externo, añade tu cuenta como usuario de prueba\n"
            "   (o publica la app para que el token no caduque a los 7 días).\n"
            "4. Credenciales → Crear ID de cliente OAuth → Aplicación de escritorio → Descargar JSON.\n"
            "5. Guárdalo como credentials.json en la carpeta datos/google de CWP y repite."
        )
    port = int(os.getenv("GOOGLE_OAUTH_PORT", "8765"))
    flow = InstalledAppFlow.from_client_secrets_file(str(cred), G.SCOPES)
    creds = flow.run_local_server(
        host="localhost", bind_addr="0.0.0.0", port=port, open_browser=False,
        authorization_prompt_message=(
            "\nAbre esta URL en el navegador del Mac, elige la cuenta del despacho y acepta:\n\n{url}\n"
        ),
        success_message="CWP ya puede usar Gmail, Sheets y Docs. Puedes cerrar esta ventana.",
        access_type="offline", prompt="consent",
    )
    G.token_path().write_text(creds.to_json(), encoding="utf-8")
    os.chmod(G.token_path(), 0o600)
    print(f"✔ Token guardado en {G.token_path()}")
    try:
        perfil = G.service("gmail", "v1").users().getProfile(userId="me").execute()
        print(f"✔ Cuenta autorizada: {perfil.get('emailAddress')}")
    except Exception as exc:  # noqa: BLE001
        print(f"⚠ Token guardado, pero la prueba con Gmail falló: {exc}")


if __name__ == "__main__":
    main()
