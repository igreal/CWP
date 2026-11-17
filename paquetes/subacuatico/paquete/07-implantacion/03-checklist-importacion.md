---
id: IMP-03
tipo: documentacion-proyecto
nombre: Checklist de importación en CWP
version: 1.0.0
estado: borrador
---

# Checklist de importación en CWP

## Mapeo de tipos

| `tipo` en frontmatter | Entidad CWP | Carpeta |
|---|---|---|
| `agente` | Agente (Digital Worker) | `01-agentes/` |
| `skill` | Skill compartida | `02-skills/` |
| `mcp` | Conector MCP | `03-mcp/` |
| `conocimiento-global`, `politica`, `catalogo`, `plantillas`, `procedimiento` | Conocimiento global (RAG) | `00-organizacion/`, `04-`, `05-`, `06-` |
| `politica-plataforma` | Guardarraíles inyectados en todos los agentes | `00-organizacion/04-*`, `05-*` |
| `documentacion-proyecto` | No se importa | `07-implantacion/` |

## Campos del agente

| Campo | Acción |
|---|---|
| `id`, `nombre`, `alias` | Identidad; nombre visible = `alias` |
| `supervisor_humano` | Usuario de CWP con ese rol |
| `autonomia_maxima` / `autonomia_inicial` | Techo y valor inicial (N0) |
| `derecho_de_veto` | Habilitar veto en `cumplimiento`/`verificaciones` (DW-04, DW-09) |
| `skills`, `mcp`, `conocimiento` | Vinculaciones; *scopes* según la tabla del cuerpo |
| Sección *System prompt* | Instrucciones; CWP antepone KB-ORG-04, KB-SEGURIDAD-ETICA y KB-ONTOLOGIA |

## Pasos

- [ ] Roles humanos HUM-01 … HUM-06 (HUM-06 como colaborador externo con acceso solo a su bandeja).
- [ ] Guardarraíles globales: KB-ORG-04, KB-ORG-05, KB-SEGURIDAD-ETICA.
- [ ] Conocimiento global y embeddings (colecciones: organización, normativa, guías, puntos-especies, procedimientos, plantillas).
- [ ] 20 MCP (fase 1 activos; resto `pendiente`).
- [ ] 57 skills.
- [ ] 18 agentes en N0.
- [ ] Suscripciones del bus (KB-ORG-05 §4).
- [ ] Reglas: pieza con veto no aprobable; publicación/entrega solo de activos `marcado`.
- [ ] Juego de regresión y prueba de humo por agente.
- [ ] Búsqueda de la palabra "TODO" / `⚠` y asignación de cada pendiente a un responsable.

## Validación automática (realizada al generar el paquete)

Todo ID referenciado existe; toda skill la usa al menos un agente; todo MCP requerido por una skill está concedido al agente que la usa.

## Notas relacionadas
- [[DW-00-coordinador-de-operaciones-digitales]]
- [[paquetes/fincas/paquete/07-implantacion/01-puesta-en-marcha|01-puesta-en-marcha]]
- [[importacion-eiac]]
- [[paquetes/subacuatico/paquete/07-implantacion/01-hoja-de-ruta|01-hoja-de-ruta]]
