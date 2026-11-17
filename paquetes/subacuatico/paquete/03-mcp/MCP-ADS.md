---
id: MCP-ADS
tipo: mcp
nombre: Publicidad
version: 1.0.0
estado: borrador
origen: "Adaptar (APIs oficiales)"
agentes_autorizados: [DW-11]
requiere_aprobacion: si
---

# MCP-ADS · Publicidad

## Propósito
Campañas en Meta Ads y Google Ads.

## Origen e implementación
- **Origen**: Adaptar (APIs oficiales)
- **Implementación sugerida**: Cuentas publicitarias con límites de gasto configurados en la propia plataforma.

## Tools

| Tool | Descripción | Token de aprobación humana |
|---|---|---|
| `campanas.crear_borrador` | Borrador | No |
| `campanas.activar` | Activar | **Sí** |
| `campanas.optimizar` | Pujas/segmentos dentro de presupuesto | No |
| `campanas.pausar` | Pausar | No |
| `presupuesto.modificar` | Cambiar presupuesto | **Sí** |
| `informes.leer` | Métricas | No |

## Agentes autorizados
Los *scopes* concretos de cada agente están en su ficha (sección *MCP y permisos*).

- DW-11 · Rendimiento y Paid Media

## Skills que lo utilizan
SK-INFORME-RENDIMIENTO, [[SK-CAMPANA-PAGO]]

## Seguridad
- Doble límite: token CWP + tope en plataforma.
- Toda llamada se registra en la auditoría de CWP con `agente_id`, `tarea_id`, `pieza_id`, parámetros (con datos sensibles enmascarados) y resultado.

## Notas relacionadas
- [[DW-11-rendimiento-paid-media]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-ANALITICA|MCP-ANALITICA]]
- [[MCP-NEWSLETTER]]
- [[MCP-REDES]]
- [[MCP-SEO]]
