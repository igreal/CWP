---
id: MCP-EMAIL
tipo: mcp
nombre: Correo corporativo
version: 1.0.0
estado: demo
origen: Adaptar (IMAP/SMTP)
agentes_autorizados:
- DW-00
- DW-01
- DW-08
- DW-13
requiere_aprobacion: si
---

# MCP-EMAIL · Correo corporativo

## Propósito
Lectura de buzones funcionales y envío de borradores.

## Tools

| Tool | Descripción | Token de aprobación humana |
|---|---|---|
| `leer` | Leer buzón | No |
| `borrador.crear` | Crear borrador | No |
| `enviar` | Enviar correo externo | Sí |

## Seguridad
- Toda llamada queda en la auditoría de Kiril.
