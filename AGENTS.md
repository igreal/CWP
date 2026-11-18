# Notas del proyecto CWP10

## Origen
Implementación **desde cero** de la especificación unificada
(`Obsidian Vault/CWP10.md`). No comparte código con CWP9 — es una plataforma nueva.

## Regla de datos
La plataforma arranca **limpia**: sin empresas, usuarios ni agentes de ejemplo.
El primer arranque muestra el wizard `/setup`. No añadir seeds ni fixtures.

## Motor agnóstico
El motor no conoce procesos de negocio concretos: semántica de dominio vive en
skills/knowledge/arquetipos por empresa. Igual que en CWP9.

## Entornos
- PRE/local: `docker compose up -d` en el Mac (puertos 5450/8210/8000/5180).
- Profile `observability`: otel-collector + Tempo + Prometheus + Grafana.
- PRO: aún no definido; preservar siempre volúmenes y datos.

## Pendientes conocidos
- RF-EVAL (suites, harness, regresión) — prereqs stub en lifecycle.
- RF-ML (mcp-insight) — endpoint stub + job worker sin implementar.
- Motor de ejecución de ciclos (runs, tools MCP reales, chat) — no implementado.
- Grafo de dependencias (RF-IMPACT) y exportación de evidencia.
