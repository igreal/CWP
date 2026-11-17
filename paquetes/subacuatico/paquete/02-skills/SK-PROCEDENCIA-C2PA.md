---
id: SK-PROCEDENCIA-C2PA
tipo: skill
nombre: Procedencia C2PA y marca de agua
categoria: Cumplimiento
version: 1.0.0
estado: borrador
riesgo: alto
usada_por: [DW-09]
mcp_requeridos: [MCP-PROCEDENCIA, MCP-DAM]
mcp_opcionales: []
---

# SK-PROCEDENCIA-C2PA · Procedencia C2PA y marca de agua

## Descripción
Firma metadatos de procedencia y aplica marca de agua a todo activo sintético, y verifica su integridad.

## Cuándo usarla
Cuando un agente autorizado (DW-09) necesite: firma metadatos de procedencia y aplica marca de agua a todo activo sintético, y verifica su integridad.

## Entradas
- Activo aprobado
- Ficha técnica

## Procedimiento
1. Construir manifest (autor: la empresa; acciones: generado/editado con IA; modelo; fecha).
2. Firmar con el certificado de la empresa.
3. Aplicar marca de agua robusta.
4. Verificar lectura del manifest y detección de la marca.
5. Guardar manifest en el DAM.

## Salidas
- Activo marcado + manifest

## Validaciones y guardarraíles
- Nunca eliminar marcado existente.
- Nada se inventa: todo dato procede de una fuente o de la base de conocimiento y queda registrado en la traza de la pieza.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-PROCEDENCIA`
- `MCP-DAM`

## Nivel de riesgo
Alto: posible efecto frente a terceros (audiencia, clientes, titulares de derechos, seguridad de buceadores); exige verificación (DW-04), cumplimiento (DW-09) y aprobación humana antes de publicar o entregar.

## Notas relacionadas
- [[DW-09-cumplimiento-procedencia-derechos]]
- [[SK-CONSENTIMIENTO-IMAGEN-VOZ]]
- [[SK-RETIRADA-CONTENIDO]]
- [[SK-REVISION-DERECHOS]]
- [[paquetes/subacuatico/paquete/02-skills/SK-VERIFICAR-HECHOS|SK-VERIFICAR-HECHOS]]
- [[MCP-DAM]]
- [[MCP-PROCEDENCIA]]
