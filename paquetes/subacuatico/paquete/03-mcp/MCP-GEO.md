---
id: MCP-GEO
tipo: mcp
nombre: Geografía y batimetría
version: 1.0.0
estado: borrador
origen: "Adaptar (OpenStreetMap/Nominatim, EMODnet Bathymetry, capas oficiales de espacios protegidos)"
agentes_autorizados: [DW-02, DW-04, DW-05, DW-12]
requiere_aprobacion: no
---

# MCP-GEO · Geografía y batimetría

## Propósito
Geocodificación, batimetría, áreas marinas protegidas.

## Origen e implementación
- **Origen**: Adaptar (OpenStreetMap/Nominatim, EMODnet Bathymetry, capas oficiales de espacios protegidos)
- **Implementación sugerida**: Cliente MCP.

## Tools

| Tool | Descripción | Token de aprobación humana |
|---|---|---|
| `geocodificar` | Direcciones y lugares | No |
| `batimetria.leer` | Profundidades | No |
| `areas_protegidas.leer` | Límites y figuras de protección | No |

## Agentes autorizados
Los *scopes* concretos de cada agente están en su ficha (sección *MCP y permisos*).

- DW-02 · Investigador Documentalista
- DW-04 · Verificador Científico y de Seguridad
- DW-05 · Director de Arte Sintético
- DW-12 · Directorio de Centros

## Skills que lo utilizan
[[SK-INVESTIGAR-PUNTO-INMERSION]], [[SK-INVESTIGAR-DESTINO]], [[SK-ESQUEMA-PUNTO-INMERSION]], [[SK-FICHA-CENTRO-BUCEO]]

## Seguridad
- Coordenadas sensibles se almacenan con acceso restringido.
- Toda llamada se registra en la auditoría de CWP con `agente_id`, `tarea_id`, `pieza_id`, parámetros (con datos sensibles enmascarados) y resultado.

## Notas relacionadas
- [[DW-02-investigador-documentalista]]
- [[DW-04-verificador-cientifico-seguridad]]
- [[DW-05-director-arte-sintetico]]
- [[DW-12-directorio-centros]]
- [[MCP-BIODIVERSIDAD]]
- [[MCP-OCEANO]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-RAG|MCP-RAG]]
- [[MCP-WEB]]
