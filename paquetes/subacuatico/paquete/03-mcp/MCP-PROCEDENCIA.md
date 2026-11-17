---
id: MCP-PROCEDENCIA
tipo: mcp
nombre: Procedencia y marca de agua
version: 1.0.0
estado: borrador
origen: "Adaptar (herramientas abiertas C2PA + librería de marca de agua)"
agentes_autorizados: [DW-09, DW-15]
requiere_aprobacion: no
---

# MCP-PROCEDENCIA · Procedencia y marca de agua

## Propósito
Firma C2PA, marca de agua invisible y verificación de activos.

## Origen e implementación
- **Origen**: Adaptar (herramientas abiertas C2PA + librería de marca de agua)
- **Implementación sugerida**: Servicio en el ZGX con certificado de firma de la empresa en bóveda.

## Tools

| Tool | Descripción | Token de aprobación humana |
|---|---|---|
| `firmar` | Firmar manifest C2PA | No |
| `marcar_agua` | Aplicar marca de agua robusta | No |
| `verificar` | Leer manifest y detectar marca | No |
| `manifest.leer` | Consultar manifest | No |

## Agentes autorizados
Los *scopes* concretos de cada agente están en su ficha (sección *MCP y permisos*).

- DW-09 · Cumplimiento, Procedencia y Derechos
- DW-15 · Gestor de Activos

## Skills que lo utilizan
[[SK-PROCEDENCIA-C2PA]]

## Seguridad
- La clave de firma nunca sale de la bóveda.
- Registro de todo activo firmado.
- Toda llamada se registra en la auditoría de CWP con `agente_id`, `tarea_id`, `pieza_id`, parámetros (con datos sensibles enmascarados) y resultado.

## Notas
Alinear con el Código de Prácticas de la UE sobre marcado y etiquetado (metadatos seguros + marca de agua).

## Notas relacionadas
- [[DW-09-cumplimiento-procedencia-derechos]]
- [[DW-15-gestor-activos]]
- [[MCP-BIODIVERSIDAD]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-FIRMA|MCP-FIRMA]]
- [[MCP-NEWSLETTER]]
- [[MCP-REDES]]
