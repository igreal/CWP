---
id: SK-TITULAR-REAL
tipo: skill
nombre: Titular real y estructura de control
categoria: Propuestas
version: 1.0.0
estado: publicado
riesgo: alto
usada_por: [DW-02]
mcp_requeridos: [MCP-PBC]
mcp_opcionales: [MCP-UTILS, MCP-SHEETS]
---

# SK-TITULAR-REAL · Titular real y estructura de control

## Descripción
Determina y documenta la persona física que posee o controla una persona jurídica, conforme al manual §8.1.2.

## Cuándo usarla
Toda admisión de persona jurídica y cuando cambie la estructura societaria.

## Entradas
- Escritura/estatutos, declaración de estructura accionarial, documentación societaria

## Procedimiento
1. Determinar quién posee/controla >25 % del capital o derechos de voto, directa o indirectamente.
2. Si no hay quien supere el 25 %: control por otros medios (art. 42 C. Comercio; indicadores de la normativa europea).
3. Si tampoco: administrador/es o personas físicas responsables en última instancia (si el administrador es PJ, la persona física nombrada por ella).
4. Excepción: sociedades cotizadas en mercado regulado con requisitos de información equivalentes.
5. Fideicomisos: fiduciante, fiduciarios, beneficiarios y quien ejerza control (Guía SEPBLAC 3-abr-2019).
6. Documentar acciones realizadas y resultados infructuosos; declaración responsable del apoderado como documento admisible.

## Salidas
- Titular real identificado y documentado, o constancia de gestiones infructuosas

## Validaciones y guardarraíles
- La consulta BDTR (Convenio CGN 2018) solo la ejecuta una persona, en la última fase y solo para este fin.
- Sin titular real identificado no hay admisión: pendiente o escalado.

## MCP requeridos
- `MCP-PBC`

## Nivel de riesgo
Alto.

## Notas relacionadas
- [[DW-02-admision-mdd]]
- [[SK-CLASIFICAR-RIESGO]]
- [[SK-MDD-IDENTIFICACION]]
- [[MCP-PBC]]
- [[paquetes/aliseda-pbc/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
- [[MCP-UTILS]]
- [[02-manual-pbc]]
- [[05-documentacion]]
