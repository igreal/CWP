# Paquetes de organización

Cada carpeta es un kit de carga: `cwp_load.py` (parser y validador del paquete), `paquete/` (los .md de la organización: agentes, roles humanos, skills, MCP, conocimiento y procedimientos), `config.yaml` y `triggers.yaml`.

El `cwp_load.py` original escribe en un esquema de referencia `cwp.*` que la consola no lee. En CWP se usa su parser, pero la carga la hace `backend/scripts/load_org_package.py`, que escribe en las tablas reales:

| Paquete | CWP |
|---|---|
| Organigrama (subgrafos y dependencias) | Unidades y jerarquía de puestos |
| Roles humanos HUM-xx | Puestos con su job description; personas desde `config.yaml → humanos` |
| Digital workers DW-xx | Agentes (prompt compilado con guardarraíles, reglas, skills, MCP y conocimiento) + responsabilidad delegada en el puesto supervisor + su persona como responsable |
| Skills SK-* | Skills publicadas, en áreas por categoría |
| MCP-* | Conectores MCP con sus tools sin clasificar (fail-closed); activos solo si tienen endpoint en `config.yaml` |
| Conocimiento, SOP, plantillas, fichas | Áreas de conocimiento en disco; cada agente lee las suyas y la de organización |
| Procedimientos SOP-* | Procesos con carriles y pasos |
| Tareas programadas | Guardadas en la ficha del agente, sin ejecutar |

Los agentes quedan **pausados** y con autonomía objetivo según su máximo (N0 sombra · N1 HITL · N2 HOTL · N3 HOOTL).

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
