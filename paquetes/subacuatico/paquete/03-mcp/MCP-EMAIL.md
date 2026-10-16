---
id: MCP-EMAIL
tipo: mcp
nombre: Email
version: 1.0.0
estado: borrador
origen: "Existente (IMAP/SMTP)"
agentes_autorizados: [DW-09, DW-10, DW-12, DW-13, DW-14, DW-17]
requiere_aprobacion: no
---

# MCP-EMAIL · Email

## Propósito
Buzones funcionales (contacto@, cuentas@, comercial@, legal@, directorio@, administracion@).

## Origen e implementación
- **Origen**: Existente (IMAP/SMTP)
- **Implementación sugerida**: Buzones separados por función.

## Tools

| Tool | Descripción | Token de aprobación humana |
|---|---|---|
| `leer` | Leer buzón asignado | No |
| `enviar` | Enviar | No |

## Agentes autorizados
Los *scopes* concretos de cada agente están en su ficha (sección *MCP y permisos*).

- DW-09 · Cumplimiento, Procedencia y Derechos
- DW-10 · Publicación y Comunidad
- DW-12 · Directorio de Centros
- DW-13 · Ejecutivo de Cuentas
- DW-14 · Comercial y Partnerships
- DW-17 · Administración y Facturación

## Skills que lo utilizan
SK-RETIRADA-CONTENIDO, SK-FACTURAR-COBRAR

## Seguridad
- DKIM/SPF/DMARC.
- Toda llamada se registra en la auditoría de Kiril con `agente_id`, `tarea_id`, `pieza_id`, parámetros (con datos sensibles enmascarados) y resultado.
