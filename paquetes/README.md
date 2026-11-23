# Paquetes de organización

Cada carpeta es un kit de carga: `cwp_load.py` (parser y validador del paquete), `paquete/` (los .md de la organización: agentes, roles humanos, skills, MCP, conocimiento y procedimientos), `config.yaml` y `triggers.yaml`.

El `cwp_load.py` original escribe en un esquema de referencia `cwp.*` que la consola no lee. En CWP se usa su parser, pero la carga la hace `backend/scripts/load_org_package.py`, que escribe en las tablas reales:

| Paquete | CWP |
|---|---|
| Organigrama (subgrafos y dependencias) | Unidades y jerarquía de puestos |
| Roles humanos HUM-xx | Puestos con su job description; personas desde `config.yaml → humanos` |
| Digital workers DW-xx | Agentes (prompt compilado con guardarraíles, reglas, skills, MCP y conocimiento) + responsabilidad delegada en el puesto supervisor + su persona como responsable |
| Skills SK-* | Skills publicadas, en áreas por categoría |
| MCP-* | Conectores MCP con sus tools; activos si tienen endpoint (`config.yaml → mcp_endpoints` o `endpoint:` en el .md). Si la tabla de tools trae columna **Gobierno** (`read`/`write`/`external`), quedan clasificadas; si no, sin clasificar (fail-closed). Tras la carga se descubren en vivo sus esquemas |
| Permisos MCP de cada DW | Si los *scopes* son nombres de tools clasificadas: concesión tool a tool (nivel «custom»); si no, por servidor |
| Conocimiento, SOP, plantillas, fichas | Áreas de conocimiento en disco; cada agente lee las suyas y la de organización |
| Procedimientos SOP-* | Procesos con carriles y pasos |
| Tareas programadas | Guardadas en la ficha del agente, sin ejecutar |

Los agentes quedan **pausados** y con autonomía objetivo según su máximo (N0 sombra · N1 HITL · N2 HOTL · N3 HOOTL).

## Kits disponibles

| Kit | Organización |
|---|---|
| `fincas` | Administración de Fincas Pisuerga · despacho de administración de comunidades (Gmail, Sheets, Docs, ContaPlus) |
| `subacuatico` | Subacuático.com · medio, estudio sintético y agencia de buceo (diseño v1) |
| `subacuatico-afiliados` | Subacuático · medio de buceo monetizado con afiliación: proceso de publicación con 12 DW, 11 MCP reales y canales del bus 3.2 |
| `farma-genericos` | Laboratorio de genéricos |
| `aliseda-cio` | Aliseda · Oficina del CIO (dirección IT corporativa): 1 CIO + 5 DW — parte diario, ciclo de reuniones, control presupuestario y de sistemas (Jira, ION vía Sheets, Azure propuesto). Cargar en empresa propia (`apply` sustituye la organización destino) |

Opciones de `config.yaml` para una sustitución completa: `borrar_conocimiento_anterior: true` (borra todas las áreas de conocimiento salvo «general»), `conceder_rol_operador: true` (el rol operador recibe las tools y el conocimiento del paquete), `responsable_por_defecto` (usuario al que quedan los agentes si el email de su persona no existe en CWP).

## Uso en el Mac

```bash
./cwp-mac.sh cargar paquetes/fincas plan
./cwp-mac.sh cargar paquetes/fincas            # apply
```

## Uso (en el ZGX)

```bash
./cwp.sh up                                   # backend con el cargador
nano paquetes/subacuatico/config.yaml         # personas por rol (humanos) y endpoints MCP
./cargar_organizacion.sh plan                 # qué se borra y qué se carga
./cargar_organizacion.sh ensayo               # carga completa y revierte
./cargar_organizacion.sh apply                # copia + sustitución (pide escribir el id de la organización)
```

`apply` sustituye organigrama, procesos, agentes (con su historial), skills y conectores MCP (salvo `utils`); conserva usuarios, roles, auditoría y consumo LLM. Antes guarda `backups/cwp-*.sql` y `backups/cwp-*-ficheros.tgz`; para volver: `./cargar_organizacion.sh restore backups/cwp-AAAAMMDD-HHMMSS`.

Se puede repetir: cada `apply` deja CWP exactamente con el contenido del paquete.

## Notas relacionadas
- [[cwp-5.0]]
- [[subacuatico]]
- [[paquetes/aliseda-pbc/paquete/07-implantacion/01-puesta-en-marcha|01-puesta-en-marcha]]
- [[03-checklist-importacion]]
