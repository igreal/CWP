# Kit de carga · Administración de Fincas Pisuerga

Sustituye la organización actual de CWP por un despacho de **administración de fincas** (comunidades de propietarios, LPH) completo y funcional:

| Qué | Cuánto |
|---|---|
| Organigrama | 7 unidades, 7 puestos humanos con job description (HUM-07 asesoría jurídica externa) |
| Digital workers | 10 agentes activos (DW-00 … DW-09), autonomía inicial N1 (proponen; una persona envía, firma o importa) |
| Skills | 30, publicadas, en 10 áreas |
| Conectores MCP | Gmail, Google Sheets, Google Docs y ContaPlus: **activos**, con sus 32 tools clasificadas (lectura / efecto externo) y concedidas tool a tool a cada agente |
| Conocimiento | 85 documentos en 8 áreas: LPH, mayorías, morosidad y MASC, fiscalidad, plan contable, mantenimiento e inspecciones, seguros, registro maestro, estilo, protección de datos… |
| Procesos | 10 SOP con carriles y pasos |
| Tareas programadas | 10, guardadas en las fichas (desactivadas hasta validar los agentes) |

## Uso (Mac)

```bash
./cwp-mac.sh up                        # CWP + Ollama + los 4 MCP del despacho
./cwp-mac.sh contaplus-demo            # contabilidad de demostración (3 comunidades)
./cwp-mac.sh cargar paquetes/fincas plan     # qué se borra y qué se carga (no cambia nada)
./cwp-mac.sh cargar paquetes/fincas          # copia de seguridad + sustitución (escribe ORG-FINCAS-PISUERGA)
./cwp-mac.sh google-autorizar          # una vez, con datos/google/credentials.json
./cwp-mac.sh google-preparar --demo    # carpetas, registro maestro y plantillas en Drive
```

En el ZGX: `./cargar_organizacion.sh apply paquetes/fincas` y los mismos subcomandos en `./cwp.sh`.

La carga **borra toda la organización anterior**: organigrama, procesos, agentes (con su historial), skills, conectores MCP (salvo `utils`) y **todas** las áreas de conocimiento salvo «general». Conserva usuarios, roles, auditoría y consumo LLM. Antes guarda `backups/cwp-AAAAMMDD-HHMMSS.sql` y `-ficheros.tgz`; para volver: `./cargar_organizacion.sh restore backups/cwp-…` (en el Mac, con `CWP_COMPOSE`/`CWP_ENV_FILE` como hace `cwp-mac.sh`).

## Ficheros

| Fichero | Para qué |
|---|---|
| `paquete/` | Los .md de la organización (fuente de verdad) |
| `config.yaml` | Personas por puesto, estado de los agentes, endpoints de los MCP, opciones de carga |
| `triggers.yaml` | Tareas programadas |
| `cwp_load.py` | Parser y validador del paquete (lo usa `backend/scripts/load_org_package.py`) |

## Personas

Todos los puestos internos están asignados a `Israel <igreal@gmail.com>` y, si ese email no es usuario de CWP, los agentes quedan a nombre de `admin@cognitionworkers.com` (`responsable_por_defecto`). Cuando el despacho tenga más usuarios, edita `humanos:` y vuelve a cargar, o reasigna desde **Organización → Organigrama**.

## Qué queda por hacer fuera de CWP

1. **Google**: crear el cliente OAuth y autorizar (ver `paquete/07-implantacion/01-puesta-en-marcha.md`).
2. **ContaPlus real**: sustituir `datos/contaplus/empresas/` por la carpeta de datos de ContaPlus, rellenar `empresas.json` (código → comunidad) y validar una importación de prueba de SUENLACE.DAT en tu versión de ContaPlus.
3. **Honorarios** (`KB-SERVICIOS`) y datos reales del despacho (teléfono, correo, horario).

## Notas relacionadas
- [[cwp-5.0]]
- [[paquetes/fincas/paquete/00-organizacion/01-empresa|01-empresa]]
- [[paquetes/fincas/paquete/00-organizacion/03-roles-humanos|03-roles-humanos]]
- [[paquetes/fincas/paquete/07-implantacion/01-puesta-en-marcha|01-puesta-en-marcha]]
