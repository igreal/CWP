---
id: ORG-SUBACUATICO
tipo: paquete-organizacion
nombre: Subacuático.com — Medio, Estudio Sintético y Agencia de Buceo
plataforma_destino: CWP
version: 1.0.0
fecha: 2026-09-27
estado: borrador para importación
idioma: es-ES
---

# Subacuático.com — Paquete de organización para CWP

Paquete para instanciar en **CWP** una empresa de **generación de [[contenidos]] sintéticos y agencia especializada en buceo**, construida sobre el medio **[[subacuatico]].com** (blog de puntos de inmersión, especies marinas y centros de buceo, y su canal de YouTube). La operan **Digital Workers (DW)** supervisados por un equipo humano reducido con responsabilidad editorial, creativa y científica.

Todo es Markdown con *frontmatter* YAML homogéneo, pensado para que el importador de CWP lea los metadatos y cargue el cuerpo como instrucciones o conocimiento.

## Estructura

| Carpeta | Contenido | Se importa en CWP como |
|---|---|---|
| `00-organizacion/` | Empresa, organigrama, roles humanos, gobierno y guardarraíles, orquestación, arquitectura | Conocimiento global + políticas de plataforma |
| `01-agentes/` | 18 fichas de Digital Worker (DW-00 … DW-17) | Agentes |
| `02-skills/` | Catálogo y 57 skills `SK-*` | Skills compartidas |
| `03-mcp/` | Catálogo y 20 servidores `MCP-*` con tools y matriz de acceso | Conectores / MCP |
| `04-conocimiento/` | Ontología, glosario, normativa, guías de estilo editorial y visual, estándares de seguridad y ética del buceo, puntos y especies de referencia, servicios, KPIs | Base de conocimiento global (RAG) |
| `05-procedimientos/` | SOPs de producción, cliente, directorio, retirada de contenidos y licencias | Conocimiento + flujos de orquestación |
| `06-plantillas/` | Etiquetas de transparencia IA, briefs, mensajes, informes | Conocimiento (plantillas) |
| `07-implantacion/` | Hoja de ruta, configuración de modelos y GPU, checklist de importación | Documentación de proyecto (no se importa) |

## Convenciones

- **IDs estables**: `DW-nn` agentes, `HUM-nn` roles humanos, `SK-xxx` skills, `MCP-xxx` servidores MCP, `KB-xxx` conocimiento, `SOP-nn` procedimientos, `TPL-nn` plantillas.
- **Niveles de autonomía** `N0`–`N3` en `00-organizacion/04-gobierno-y-guardarrailes.md`. Nada se publica, se envía a un cliente, gasta presupuesto publicitario ni se licencia sin la aprobación humana que marque su tipo de pieza.
- **Contenido sintético siempre trazable**: toda imagen, vídeo o audio generado lleva metadatos de procedencia firmados, marca de agua y, cuando proceda, etiqueta visible (Reglamento UE 2024/1689, art. 50).
- **Normativa** revisada a 27/09/2026; lo que depende de desarrollo pendiente va marcado con `⚠ verificar`.

## Orden de lectura recomendado

1. `00-organizacion/01-empresa.md`
2. `00-organizacion/04-gobierno-y-guardarrailes.md`
3. `04-conocimiento/05-estandares-seguridad-etica-buceo.md`
4. `00-organizacion/05-orquestacion.md`
5. `01-agentes/` (empezar por DW-00)
6. `07-implantacion/01-hoja-de-ruta.md`

## Notas relacionadas
- [[paquetes/subacuatico/paquete/00-organizacion/01-empresa|01-empresa]]
- [[paquetes/subacuatico/paquete/00-organizacion/03-roles-humanos|03-roles-humanos]]
- [[paquetes/subacuatico/paquete/00-organizacion/04-gobierno-y-guardarrailes|04-gobierno-y-guardarrailes]]
- [[03-checklist-importacion]]
