---
id: KB-ORG-06
tipo: conocimiento-global
nombre: Arquitectura técnica y sistemas
version: 1.0.0
estado: vigente
ambito: todos los agentes; HUM-06
---

# Arquitectura técnica

```
Consola CWP ──▶ API CWP ──▶ Ollama (gpt-oss, local)
                    │
                    ├─ MCP-GMAIL      (mcp-gmail:8110)      buzón del despacho
                    ├─ MCP-SHEETS     (mcp-sheets:8111)     registro maestro «registro»
                    ├─ MCP-DOCS       (mcp-docs:8112)       plantillas y documentos
                    ├─ MCP-CONTAPLUS  (mcp-contaplus:8113)  datos de ContaPlus (lectura) + lotes SUENLACE.DAT
                    └─ utils          (mcp-utils:8105)      Excel y ficheros
```

| Sistema | Qué contiene | Cómo lo usan los agentes |
|---|---|---|
| **Gmail** | Buzón del despacho: correos de propietarios, presidentes, proveedores, aseguradoras | Buscar, leer, etiquetar bajo `CWP/…`, descargar adjuntos, crear borradores. Nunca enviar |
| **Google Sheets** | Registro maestro (alias `registro`): 9 pestañas, ver `KB-REGISTRO-MAESTRO` | Consultar por filtros, añadir y actualizar registros por ID |
| **Google Docs** | Plantillas (alias `plantilla:convocatoria`, `plantilla:acta`, `plantilla:certificado_deuda`, `plantilla:requerimiento_pago`, `plantilla:comunicado`, `plantilla:informe_presidente`) y documentos generados | Crear desde plantilla con variables `{{VARIABLE}}`, leer, exportar a PDF |
| **ContaPlus** | Una empresa por comunidad (código en «Empresa ContaPlus»): subcuentas y diario | Saldos, mayores, deudores, búsqueda de apuntes; preparar lotes de asientos para importar |

## Alias de Google

`google-preparar` crea la carpeta «CWP · Administración de Fincas Pisuerga» en Drive con subcarpetas (Convocatorias, Actas, Certificados, Requerimientos, Informes, Comunicados, Plantillas), el registro maestro y las plantillas, y guarda sus ids como alias. Los agentes escriben `registro` o `acta`; nunca inventan ids.

## Etiquetas de Gmail

Las etiquetas del despacho cuelgan de `CWP/`: `CWP/consulta`, `CWP/incidencia`, `CWP/siniestro`, `CWP/factura`, `CWP/recibos`, `CWP/junta`, `CWP/presupuesto`, `CWP/proveedor`, `CWP/aseguradora`, `CWP/rgpd`, `CWP/urgente`, `CWP/tratado`, `CWP/spam-comercial`.

## ContaPlus

- Datos de lectura: carpeta de datos de ContaPlus montada en solo lectura (en demostración, tres empresas generadas por `contaplus-demo`).
- Asientos: `contaplus_preparar_enlace` deja `enlace/<empresa>/pendientes/<lote>/SUENLACE.DAT` con `LEEME.txt` y `lote.json`. HUM-03 lo revisa, lo importa en ContaPlus y mueve la carpeta a `importados/`.
- Subcuentas de 8 dígitos (plan de `KB-PLAN-CONTABLE`).

## Modelo de IA

gpt-oss en Ollama local (20b en portátil, 120b en el servidor ZGX), contexto de 32k tokens. Ningún dato sale a proveedores de IA externos.

## Notas relacionadas
- [[paquetes/fincas/paquete/00-organizacion/04-gobierno-y-guardarrailes|04-gobierno-y-guardarrailes]]
- [[MCP-CONTAPLUS]]
- [[paquetes/fincas/paquete/03-mcp/MCP-DOCS|MCP-DOCS]]
- [[paquetes/fincas/paquete/07-implantacion/01-puesta-en-marcha|01-puesta-en-marcha]]
