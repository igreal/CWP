---
id: SK-SCREENING-LISTAS
tipo: skill
nombre: Cribado contra listas de sanciones y PRP
categoria: BPO
version: 1.0.0
estado: publicado
riesgo: alto
usada_por: [DW-03]
mcp_requeridos: [MCP-PBC]
mcp_opcionales: [MCP-UTILS]
---

# SK-SCREENING-LISTAS · Cribado contra listas de sanciones y PRP

## Descripción
Cruza intervinientes contra las listas depositadas (sanciones UE/ONU, terrorismo, PRP, jurisdicciones GAFI/de riesgo alto) en las fases del manual §9.1.

## Cuándo usarla
Nueva cartera, alta de interviniente, ejecución de operación, cribado periódico, aviso interno, examen especial.

## Entradas
- Intervinientes (nombre y datos de contraste: fecha de nacimiento, nacionalidad, rol)

## Procedimiento
1. Normalizar nombres y datos de contraste.
2. `pbc_cribar_listas` por interviniente (umbral 0,85 salvo instrucción).
3. Por cada coincidencia: comparar identidad con los datos de contraste disponibles.
4. Clasificar: sin coincidencias / falso positivo propuesto / positivo propuesto / dudoso.
5. Registrar en «Alertas»; positivo o dudoso → DW-05 y HUM-08 urgente.

## Salidas
- Resultado de cribado por interviniente con evidencia de contraste

## Validaciones y guardarraíles
- Ningún positivo se comunica al interesado ni a negocio.
- El criterio de tolerancia y el contraste aplicado quedan documentados.
- Las listas se mantienen en /data/pbc/listas con su fecha; listas vacías se avisan, no se dan por superadas.

## MCP requeridos
- `MCP-PBC`

## Nivel de riesgo
Alto.

## Notas relacionadas
- [[paquetes/aliseda-pbc/paquete/00-organizacion/06-arquitectura-tecnica|06-arquitectura-tecnica]]
- [[DW-03-screening-alertas]]
- [[SK-GESTION-ALERTAS]]
- [[MCP-PBC]]
- [[MCP-UTILS]]
- [[06-listas-screening]]
- [[SOP-03-screening-y-alertas]]
