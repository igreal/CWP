---
id: SK-COMPROMISOS-MARCA
tipo: skill
nombre: Registrar y canalizar compromisos de marca
categoria: Alianzas
version: 2.0.0
estado: publicado
riesgo: alto
usada_por: [DW-09]
mcp_requeridos: [MCP-GMAIL, MCP-CONTENIDOS]
mcp_opcionales: []
---

# SK-COMPROMISOS-MARCA · Registrar y canalizar compromisos de marca

## Descripción
Registra propuestas de marcas, prepara la decisión de HUM-05 y canaliza las aprobadas.

## Cuándo usarla
A diario con el correo.

## Entradas
- Correo de marcas

## Procedimiento
1. Leer y clasificar el hilo.
2. Compromiso registrado (registro_guardar(tipo="compromiso", estado="Pendiente aprobación")).
3. Análisis de encaje y riesgos.
4. Borrador de respuesta sin compromiso.
5. Aviso a HUM-05; tras su aprobación, mensaje al canal compromisos-marca.

## Salidas
- Compromiso registrado y borrador

## Validaciones y guardarraíles
- Nunca aceptar, negociar ni poner Aprobado.
- Nada se inventa: todo dato procede del backlog, de la carpeta de la pieza, de una herramienta o de una fuente citada.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-GMAIL`
- `MCP-CONTENIDOS`

## MCP opcionales (si el agente los tiene)
- (ninguno)

## Nivel de riesgo
Alto: efecto público, legal o económico inmediato; requiere aprobación humana.

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/01-agentes/DW-09-alianzas-patrocinios|DW-09-alianzas-patrocinios]]
- [[paquetes/2bajocero/kit-base/paquete/02-skills/SK-INTEGRAR-COMPROMISOS|SK-INTEGRAR-COMPROMISOS]]
- [[MCP-CONTENIDOS]]
- [[paquetes/2bajocero/kit-base/paquete/03-mcp/MCP-GMAIL|MCP-GMAIL]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-COMPROMISOS-MARCA|SK-COMPROMISOS-MARCA]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-PROGRAMAR-BLOG|SK-PROGRAMAR-BLOG]]
- [[paquetes/subacuatico-afiliados/paquete/05-procedimientos/SOP-11-compromisos-marca|SOP-11-compromisos-marca]]
