---
id: SK-CALCULAR-MAYORIAS
tipo: skill
nombre: Calcular quórum y mayorías
categoria: Juntas
version: 1.0.0
estado: publicado
riesgo: alto
usada_por: [DW-04]
mcp_requeridos: [MCP-SHEETS]
mcp_opcionales: []
---

# SK-CALCULAR-MAYORIAS · Calcular quórum y mayorías

## Descripción
Calcula quórum y resultado de cada votación en número de propietarios y en cuotas según el art. 17 LPH.

## Cuándo usarla
Preparación y redacción del acta; simulaciones previas a una junta.

## Entradas
- Propietarios y coeficientes
- Asistentes y representados
- Privados de voto
- Votos por acuerdo

## Procedimiento
1. Agrupar propiedades por titular (un propietario, suma de cuotas).
2. Excluir a los privados de voto (art. 15.2).
3. Calcular quórum de 1ª convocatoria.
4. Por acuerdo: a favor, en contra, abstenciones en propietarios y cuotas.
5. Comparar con el umbral de `KB-MAYORIAS` sobre la base correcta.
6. Marcar los acuerdos pendientes del voto de ausentes (art. 17.8) y la fecha límite.

## Salidas
- Tabla de votaciones y resultado por acuerdo

## Validaciones y guardarraíles
- Los coeficientes salen del registro; si no suman 100 ± 0,01, se avisa.
- Empates y casos dudosos a HUM-02/HUM-07.
- Nada se inventa: todo dato procede de ContaPlus, del registro maestro, del correo o del conocimiento del despacho.
- Respetar siempre KB-ORG-04 (líneas rojas) y KB-SEGURIDAD-ETICA.

## MCP requeridos
- `MCP-SHEETS`

## MCP opcionales (si el agente los tiene)
- (ninguno)

## Nivel de riesgo
Alto: impacto económico o legal (plazos, deudas, acuerdos); revisión humana obligatoria y doble comprobación.

## Notas relacionadas
- [[DW-04-juntas-actas]]
- [[SK-CONVOCATORIA-JUNTA]]
- [[SK-NOTIFICAR-ACUERDOS]]
- [[SK-REDACTAR-ACTA]]
- [[paquetes/fincas/paquete/03-mcp/MCP-SHEETS|MCP-SHEETS]]
- [[03-mayorias-y-juntas]]
