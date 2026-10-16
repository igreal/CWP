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
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from shared import google_client as G  # noqa: E402

import select  # noqa: E402
import threading  # noqa: E402
from http.server import BaseHTTPRequestHandler, HTTPServer  # noqa: E402
from urllib.parse import parse_qs, urlparse  # noqa: E402

OK_HTML = ("<html><body style='font-family:sans-serif'><h2>Kiril ya tiene la autorización de Google.</h2>"
           "<p>Puedes cerrar esta ventana.</p></body></html>").encode()


def esperar_respuesta(port: int, timeout_s: int = 600) -> str:
    """URL de retorno con ?code= o ?error=: la recibe un servidor local (ignora conexiones vacías,
    favicon y precargas del navegador) o la pega la persona en la terminal."""
    resultado: dict[str, str] = {}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            q = parse_qs(urlparse(self.path).query)
            if "code" in q or "error" in q:
                resultado["url"] = f"http://localhost:{port}{self.path}"
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(OK_HTML)
            else:
                self.send_response(204)
                self.end_headers()

        def log_message(self, *_a):
            pass

    srv = HTTPServer(("0.0.0.0", port), Handler)
    srv.timeout = 1
    parar = threading.Event()

    def servir() -> None:
        while "url" not in resultado and not parar.is_set():
            srv.handle_request()  # una conexión vacía o una precarga no detiene la espera

    threading.Thread(target=servir, daemon=True).start()
    fin = time.time() + timeout_s
    interactivo = sys.stdin is not None and sys.stdin.isatty()
    while "url" not in resultado and time.time() < fin:
        if interactivo:
            listo, _, _ = select.select([sys.stdin], [], [], 1)
            if listo:
                linea = sys.stdin.readline().strip()
                if "code=" in linea or "error=" in linea:
                    resultado["url"] = linea
        else:
            time.sleep(1)
    parar.set()
    if "url" not in resultado:
        sys.exit("✖ No llegó la respuesta de Google en 10 minutos. Repite el comando.")
    return resultado["url"]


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
    redirect = f"http://localhost:{port}/"
    flow = InstalledAppFlow.from_client_secrets_file(str(cred), G.scopes(), redirect_uri=redirect)
    url, state = flow.authorization_url(access_type="offline", prompt="consent")
    print("\nAbre esta URL en el navegador del Mac, elige la cuenta y acepta los permisos:\n")
    print(url)
    print("\nEsperando la vuelta del navegador (hasta 10 minutos)… Si el navegador muestra un error de")
    print("conexión en localhost:8765, copia la URL completa de la barra de direcciones y pégala aquí.\n")
    respuesta = esperar_respuesta(port, timeout_s=600)
    q = parse_qs(urlparse(respuesta).query)
    if q.get("error"):
        sys.exit(f"✖ Google denegó la autorización: {q['error'][0]} (¿la cuenta está en «Usuarios de prueba»?)")
    if q.get("state", [""])[0] != state:
        sys.exit("✖ El parámetro state no coincide (URL de otro intento): repite el comando.")
    os.environ.setdefault("OAUTHLIB_INSECURE_TRANSPORT", "1")  # retorno http://localhost, permitido por Google
    flow.fetch_token(authorization_response=respuesta.replace("http://127.0.0.1", "http://localhost"))
    creds = flow.credentials
    G.token_path().write_text(creds.to_json(), encoding="utf-8")
    os.chmod(G.token_path(), 0o600)
    print(f"✔ Token guardado en {G.token_path()}")
    if G.perfil() == "medios":
        try:
            ch = G.service("youtube", "v3").channels().list(part="snippet", mine=True).execute()
            nombres = [c["snippet"]["title"] for c in ch.get("items", [])]
            print(f"✔ Canal de YouTube autorizado: {', '.join(nombres) or '(la cuenta no tiene canal)'}")
        except Exception as exc:  # noqa: BLE001
            print(f"⚠ Token guardado, pero la prueba con YouTube falló: {exc}")
        return
    try:
        perfil = G.service("gmail", "v1").users().getProfile(userId="me").execute()
        print(f"✔ Cuenta autorizada: {perfil.get('emailAddress')}")
    except Exception as exc:  # noqa: BLE001
        print(f"⚠ Token guardado, pero la prueba con Gmail falló: {exc}")


if __name__ == "__main__":
    main()
