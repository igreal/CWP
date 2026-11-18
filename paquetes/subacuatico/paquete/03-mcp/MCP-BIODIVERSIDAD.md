---
id: MCP-BIODIVERSIDAD
tipo: mcp
nombre: Biodiversidad
version: 1.0.0
estado: borrador
origen: "Adaptar (APIs públicas de WoRMS, GBIF, OBIS, iNaturalist)"
agentes_autorizados: [DW-02, DW-04, DW-08, DW-15]
requiere_aprobacion: no
---

# MCP-BIODIVERSIDAD · Biodiversidad

## Propósito
Taxonomía, nombres vernáculos, distribución y observaciones de especies.

## Origen e implementación
- **Origen**: Adaptar (APIs públicas de WoRMS, GBIF, OBIS, iNaturalist)
- **Implementación sugerida**: Cliente MCP con caché y registro de consultas.

## Tools

| Tool | Descripción | Token de aprobación humana |
|---|---|---|
| `worms.*` | Nombre aceptado, sinónimos, clasificación, vernáculos | No |
| `gbif.* / obis.*` | Ocurrencias y distribución | No |
| `inaturalist.leer` | Observaciones ciudadanas | No |

## Agentes autorizados
Los *scopes* concretos de cada agente están en su ficha (sección *MCP y permisos*).

- DW-02 · Investigador Documentalista
- DW-04 · Verificador Científico y de Seguridad
- DW-08 · Localización
- DW-15 · Gestor de Activos

## Skills que lo utilizan
[[SK-INVESTIGAR-PUNTO-INMERSION]], [[SK-INVESTIGAR-ESPECIE]], [[SK-VERIFICAR-ESPECIES]], [[SK-TRADUCIR-ADAPTAR]], [[SK-CATALOGAR-ACTIVO]]

## Seguridad
- Respetar términos de uso y citar conjuntos de datos.
- Toda llamada se registra en la auditoría de CWP con `agente_id`, `tarea_id`, `pieza_id`, parámetros (con datos sensibles enmascarados) y resultado.

## Notas relacionadas
- [[DW-02-investigador-documentalista]]
- [[DW-04-verificador-cientifico-seguridad]]
- [[DW-08-localizacion]]
- [[DW-15-gestor-activos]]
- [[MCP-ADS]]
- [[MCP-GEO]]
- [[MCP-OCEANO]]
- [[MCP-WEB]]
