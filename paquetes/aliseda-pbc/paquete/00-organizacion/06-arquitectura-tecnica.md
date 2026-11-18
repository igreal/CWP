---
id: KB-ORG-06
tipo: conocimiento-global
nombre: Arquitectura técnica y fuentes de datos
version: 1.0.0
estado: vigente
ambito: todos los agentes
---

# Arquitectura técnica

## Conectores MCP del departamento

| MCP | Uso en el área |
|---|---|
| **[[MCP-PBC]]** | Dominio PBC: `pbc_scoring_riesgo` (matriz EBR), `pbc_cribar_listas` (listas en /data/pbc/listas), `pbc_registro` (registro de operaciones), `pbc_checklist_documentacion` (Anexo II), `pbc_tipologias`, `pbc_medio_pago` |
| **[[MCP-UTILS]]** | Excels de operaciones y carteras (`excel_*`), ficheros del área (`fs_*`) |
| **MCP-SHEETS** | Registro maestro del área: intervinientes, expedientes, homologaciones, comunicaciones |
| **MCP-DOCS** | Dictámenes, informes de examen, memoria, autoevaluación y plan de formación desde plantillas |
| **MCP-GMAIL** | Buzón del área: consultas de negocio, comunicaciones internas de sospecha, borradores |
| **[[MCP-M365]]** | Correo y SharePoint corporativos de Aliseda (buzones y sitios autorizados) |

## Fuentes de verdad

- **Operaciones analizadas**: `pbc_registro` (jsonl) — alta cada dictamen con línea, interviniente, importe, riesgo y resultado.
- **Registro maestro (Sheets)**: pestañas `Intervinientes`, `Expedientes`, `Homologaciones`, `Consultas`, `Requerimientos`, `Controles`.
- **Listas de cribado**: ficheros CSV/XLSX en `/data/pbc/listas` (sanciones UE/ONU, terrorismo, PRP, jurisdicciones GAFI). Se depositan y versionan ahí; `pbc_cribar_listas` las recorre.
- **Documentación de ciclo**: artefactos del ciclo por `file_id`/`kind`; lo que permanece, en Sheets o Docs.
- **Conocimiento**: áreas KB-* del departamento; el manual y los informes fuente viven como referencia en `kb/manual-pbc` y `kb/informes`.

## Trazabilidad y conservación

- Todo dictamen, alerta, examen y requerimiento queda registrado (registro + Sheets + documento).
- Documentos de clientes y operaciones: conservación 10 años (Ley 10/2010); documentos de órganos de control interno: acceso restringido.
- El área opera solo con datos del área: sin acceso a otras empresas ni a sus registros.

## Notas relacionadas
- [[paquetes/aliseda-pbc/paquete/00-organizacion/01-empresa|01-empresa]]
- [[SK-SCREENING-LISTAS]]
- [[06-listas-screening]]
- [[paquetes/aliseda-pbc/paquete/07-implantacion/01-puesta-en-marcha|01-puesta-en-marcha]]
