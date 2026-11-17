---
id: MCP-OCEANO
tipo: mcp
nombre: Datos oceanográficos
version: 1.0.0
estado: borrador
origen: "Adaptar (Copernicus Marine, Open-Meteo Marine, Puertos del Estado)"
agentes_autorizados: [DW-02, DW-04]
requiere_aprobacion: no
---

# MCP-OCEANO · Datos oceanográficos

## Propósito
Temperatura del agua, oleaje, corrientes: climatología y previsión.

## Origen e implementación
- **Origen**: Adaptar (Copernicus Marine, Open-Meteo Marine, Puertos del Estado)
- **Implementación sugerida**: Cliente MCP con agregación mensual.

## Tools

| Tool | Descripción | Token de aprobación humana |
|---|---|---|
| `climatologia.leer` | Series multianuales | No |
| `prevision.leer` | Previsión | No |

## Agentes autorizados
Los *scopes* concretos de cada agente están en su ficha (sección *MCP y permisos*).

- DW-02 · Investigador Documentalista
- DW-04 · Verificador Científico y de Seguridad

## Skills que lo utilizan
[[SK-INVESTIGAR-PUNTO-INMERSION]], [[SK-INVESTIGAR-DESTINO]], [[SK-DATOS-OCEANOGRAFICOS]]

## Seguridad
- Toda llamada se registra en la auditoría de CWP con `agente_id`, `tarea_id`, `pieza_id`, parámetros (con datos sensibles enmascarados) y resultado.

## Notas relacionadas
- [[DW-02-investigador-documentalista]]
- [[DW-04-verificador-cientifico-seguridad]]
- [[MCP-BIODIVERSIDAD]]
- [[MCP-GEO]]
- [[MCP-NEWSLETTER]]
- [[MCP-WEB]]
