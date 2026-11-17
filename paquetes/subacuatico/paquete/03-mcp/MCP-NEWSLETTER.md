---
id: MCP-NEWSLETTER
tipo: mcp
nombre: Newsletter
version: 1.0.0
estado: borrador
origen: "Adaptar (gestor autoalojado con API)"
agentes_autorizados: [DW-10, DW-11]
requiere_aprobacion: si
---

# MCP-NEWSLETTER · Newsletter

## Propósito
Listas, campañas y métricas de la newsletter.

## Origen e implementación
- **Origen**: Adaptar (gestor autoalojado con API)
- **Implementación sugerida**: Instancia autoalojada; SMTP transaccional.

## Tools

| Tool | Descripción | Token de aprobación humana |
|---|---|---|
| `campanas.crear` | Crear | No |
| `campanas.programar` | Programar envío | **Sí** |
| `informes.leer` | Métricas | No |

## Agentes autorizados
Los *scopes* concretos de cada agente están en su ficha (sección *MCP y permisos*).

- DW-10 · Publicación y Comunidad
- DW-11 · Rendimiento y Paid Media

## Skills que lo utilizan
[[SK-NEWSLETTER]]

## Seguridad
- Datos de suscriptores sin exportación a agentes.
- Toda llamada se registra en la auditoría de CWP con `agente_id`, `tarea_id`, `pieza_id`, parámetros (con datos sensibles enmascarados) y resultado.

## Notas relacionadas
- [[DW-10-publicacion-comunidad]]
- [[DW-11-rendimiento-paid-media]]
- [[MCP-ADS]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-ANALITICA|MCP-ANALITICA]]
- [[MCP-REDES]]
- [[MCP-SEO]]
