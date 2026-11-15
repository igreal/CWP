# CWP native · macOS Apple Silicon

Aplicación macOS nativa que lleva CWP a un `.app` autocontenido (estrategia **B · híbrida**):
el **backend Python sigue intacto** y corre embebido como procesos hijos; la **UI nativa
SwiftUI** consume la API REST existente, con la consola web (WKWebView) como fallback.

## Arquitectura

```
CWP.app
├── Contents/MacOS/CWPApp            binario SwiftUI (este paquete)
├── Contents/Runtime/
│   ├── postgres/bin                 binarios PostgreSQL (initdb en 1er arranque)
│   ├── redis/bin/redis-server
│   ├── python/                      runtime Python embebido (python-build-standalone)
│   └── app/                         backend/ + mcp-servers/ del repo
└── Contents/Resources/Info.plist    LSUIElement (app de barra de menú + ventanas)

Datos: ~/Library/Application Support/CWP/
    pgdata/  redis.rdb?  datos/  logs/  .env.local
Secretos: Keychain (cwp.native.*) — nunca en plist ni en .env legible por otros procesos.
```

- `StackManager` levanta en orden: postgres → redis → backend (uvicorn :8003) → MCPs
  (FastMCP SSE) → opcional `mlx_lm.server` (perfil LLM local) → worker.
- `APIClient` habla con `http://127.0.0.1:8003` (`/health`, `/api/inbox/*`,
  `/api/mensajeria/*`, `/api/dashboard/*`). Auth: JWT de login, guardado en Keychain.
- Superficies nativas v1: **Menú/lifecycle** (MenuBarExtra), **Onboarding**,
  **Inbox + chat** (consumo de tokens visible), **Centro de mando** (Swift Charts).
- Consola completa: WKWebView → `http://127.0.0.1:5179` mientras no todo sea nativo.

## Compilar

```bash
cd native
swift build -c release            # ejecutable de desarrollo en .build/release/CWPApp
scripts/make-app.sh               # monta CWP.app en native/dist/ (firma ad-hoc)
```

Requiere: Command Line Tools (Swift 6.3+), macOS 14+ (Sonoma), arm64.

## Fases

| Fase | Contenido | Estado |
|---|---|---|
| 0 | Esqueleto SPM: stack manager, APIClient, menú, WKWebView, pantallas base | Esta |
| 1 | Runtime embebido real: binarios PG/Redis/Python en `Runtime/` + provisioning | ⏳ |
| 2 | Inbox/chat/mando funcionales contra la API (SSE para streaming) | ⏳ |
| 3 | MLX: descarga de modelos (HF) + `mlx_lm.server` + registro `local:*` | ⏳ |
| 4 | Onboarding nativo + alta empresa + generador | ⏳ |
| 5 | Notarizado + Sparkle updates + .dmg | ⏳ |
