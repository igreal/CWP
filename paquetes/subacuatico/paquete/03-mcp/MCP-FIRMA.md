---
id: MCP-FIRMA
tipo: mcp
nombre: Firma electrónica
version: 1.0.0
estado: borrador
origen: "Adaptar (solución de firma autoalojada)"
agentes_autorizados: [DW-09, DW-13, DW-14]
requiere_aprobacion: no
---

# MCP-FIRMA · Firma electrónica

## Propósito
Contratos, cesiones de derechos, consentimientos de imagen y voz, aceptaciones de entregas.

## Origen e implementación
- **Origen**: Adaptar (solución de firma autoalojada)
- **Implementación sugerida**: Con evidencias y sellado de tiempo.

## Tools

| Tool | Descripción | Token de aprobación humana |
|---|---|---|
| `sobres.crear` | Enviar a firma | No |
| `sobres.estado` | Estado y evidencias | No |

## Agentes autorizados
Los *scopes* concretos de cada agente están en su ficha (sección *MCP y permisos*).

- DW-09 · Cumplimiento, Procedencia y Derechos
- DW-13 · Ejecutivo de Cuentas
- DW-14 · Comercial y Partnerships

## Skills que lo utilizan
[[SK-CONSENTIMIENTO-IMAGEN-VOZ]], [[SK-ONBOARDING-CLIENTE]]

## Seguridad
- La empresa firma solo por HUM-01.
- Toda llamada se registra en la auditoría de CWP con `agente_id`, `tarea_id`, `pieza_id`, parámetros (con datos sensibles enmascarados) y resultado.

## Notas relacionadas
- [[paquetes/farma-genericos/paquete/03-mcp/MCP-FIRMA|MCP-FIRMA]]
- [[DW-09-cumplimiento-procedencia-derechos]]
- [[DW-13-ejecutivo-cuentas]]
- [[DW-14-comercial-partnerships]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-ANALITICA|MCP-ANALITICA]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-EMAIL|MCP-EMAIL]]
- [[MCP-WEB]]
