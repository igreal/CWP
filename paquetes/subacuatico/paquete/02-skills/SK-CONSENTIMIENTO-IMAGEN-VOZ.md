---
id: SK-CONSENTIMIENTO-IMAGEN-VOZ
tipo: skill
nombre: Consentimiento de imagen y voz
categoria: Cumplimiento
version: 1.0.0
estado: borrador
riesgo: alto
usada_por: [DW-09]
mcp_requeridos: [MCP-FIRMA, MCP-DAM]
mcp_opcionales: []
---

# SK-CONSENTIMIENTO-IMAGEN-VOZ · Consentimiento de imagen y voz

## Descripción
Gestiona el ciclo de vida de consentimientos de personas cuya imagen o voz se usa o se modela.

## Cuándo usarla
Cuando un agente autorizado (DW-09) necesite: gestiona el ciclo de vida de consentimientos de personas cuya imagen o voz se usa o se modela.

## Entradas
- Persona
- Uso previsto

## Procedimiento
1. Redactar consentimiento específico (usos, medios, territorios, duración, uso sintético sí/no, revocación).
2. Enviar a firma.
3. Registrar en DAM y vincular a activos.
4. Alertas de caducidad y gestión de revocaciones.

## Salidas
- Consentimiento firmado y registrado

## Validaciones y guardarraíles
- Nunca menores. Revocación ⇒ retirada de usos futuros y revisión de los vigentes.
- Nada se inventa: todo dato procede de una fuente o de la base de conocimiento y queda registrado en la traza de la pieza.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-FIRMA`
- `MCP-DAM`

## Nivel de riesgo
Alto: posible efecto frente a terceros (audiencia, clientes, titulares de derechos, seguridad de buceadores); exige verificación (DW-04), cumplimiento (DW-09) y aprobación humana antes de publicar o entregar.

## Notas relacionadas
- [[DW-09-cumplimiento-procedencia-derechos]]
- [[SK-AVATAR-CONSISTENTE]]
- [[SK-PROCEDENCIA-C2PA]]
- [[SK-RETIRADA-CONTENIDO]]
- [[SK-REVISION-DERECHOS]]
- [[MCP-DAM]]
- [[paquetes/subacuatico/paquete/03-mcp/MCP-FIRMA|MCP-FIRMA]]
