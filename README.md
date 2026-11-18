# CWP 10.0 — Cognition Workers Platform

Implementación **desde cero** de la especificación CWP10 (vault: `Obsidian Vault/CWP10.md`).
No es evolución de CWP9: dominio, UX y gobierno nuevos.

## Qué es

Plataforma que **ejecuta** digital workers **y** los gobierna: ciclo de vida con gates y
firmas, telemetría OTel, evidencia, coste tokens+€ visible, perfiles y Key Vault.

## Arranque

```bash
docker compose up -d          # postgres :5450 · vault :8210 · backend :8000 · frontend :5180
```

La BD arranca **limpia**: primer acceso → wizard `/setup` (primera empresa + admin).

```bash
docker compose --profile observability up -d   # + otel-collector, tempo, prometheus, grafana
```

## Arquitectura

```
backend/   FastAPI + SQLAlchemy · JWT · perfiles admin/keyuser/user
           lifecycle (releases·gates·firmas RN-CDV) · usage € · VaultProvider · OTel opt-in
frontend/  React + MUI · paleta CWP10 (#ff6a00 #ffb26b #fff1e3 #3a3a3a #111111)
           menús: Ejecución · Supervisión · Diseño · Configuración · stage board · UsageBadge
deploy/    otel-collector (fanout híbrida: Tempo local + OTLP cliente) · tempo.yaml
```

## Reglas de dominio clave

- Ninguna etapa se salta: promoción = gate con prerequisitos auto-verificados + firmas
- risk_score sobre umbral → bloquea la release en producción (re-gate para reactivar)
- Lectura forzada: `instructions_hash` + acuse antes de trabajar
- Delegación acotada: agente ⊆ accesos del humano que lo crea
- Toda interacción muestra tokens + acumulado del mes en € (USD→€ fijo por empresa)
- Gates opt-in por empresa; retención 1 mes..7 años; vault embebido por defecto

---

## Estado actual (rebase sobre CWP9)

CWP10 = código CWP9 completo + capa de gobierno CWP10. Arranque PRE:

```bash
cp .env.example .env   # o usar el .env generado (secrets ya creados)
docker compose -f docker-compose.yml -f docker-compose.mac.yml up -d postgres redis backend worker frontend
```

- Frontend: http://localhost:5179 · API: http://localhost:8003
- BD limpia: sin empresas/usuarios/agentes → wizard primer superadmin → `/api/setup` crea la primera empresa
- Cambios CWP10 ya aplicados: `CWP_DEFAULT_TENANT` vacío permitido, fallback monoempresa en middleware, bootstrap sin roles, `status=active` en setup, paleta naranja (#ff6a00) en designTokens + Sonny
