# CWP 5.0 · [[multiempresa]] y multidepartamento

CWP 5.0 convierte la plataforma en un servicio para muchas empresas y muchos departamentos, con agentes trabajando 24/7 y empresas virtuales que se cargan con un solo archivo.

## Reglas de visibilidad

| Entre… | Se comparte | No se comparte |
|---|---|---|
| Empresas | Solo el **catálogo de conectores MCP**. Cada empresa conecta sus propias credenciales. | Todo lo demás. |
| Departamentos de una empresa | El **conocimiento general** de la empresa (áreas sin departamento), en solo lectura salvo para su administrador. Además, los **mensajes y entregables explícitos** entre agentes, siempre con aprobación humana. | Agentes, skills, conocimiento propio, chats, ciclos, expedientes, procesos, organigrama, tareas, avisos y consumo de IA. |

Solo el **superadmin** cambia de empresa y de departamento: lo hace con el selector de la cabecera, que guarda las cookies `cwp_tenant` y `cwp_dept`. El resto de personas pertenece a un único departamento y queda siempre en él, aunque pida otro.

### Niveles

| Nivel | Puede |
|---|---|
| Superadmin (`users.is_superadmin`) | Todo. Cambia de empresa y de departamento, carga paquetes, gestiona cuotas. |
| `company_admin` | Gestiona departamentos, marca, personas y conocimiento general de su empresa. No cambia de departamento. |
| `dept_admin` | Gestiona los agentes de su departamento y cambia el color y el rótulo de su departamento. |
| `user` | Trabaja en su departamento según su rol (permisos de página como en 4.0). |

### Cómo se aísla

- **Base de datos.** Una sola base de datos con `tenant_id` y `department_id`, y tres capas de aislamiento:
  1. **ORM.** `with_loader_criteria` por mixin: `DepartmentScoped` (estricto), `DepartmentShared` (el departamento propio o `NULL`, que es lo general; lo usa el conocimiento) y `DepartmentRouted` (origen o destino; lo usan los mensajes del bus).
  2. **Asignación automática.** Al crear un registro sin departamento, se le asigna el del contexto o, si no hay, el departamento por defecto de la empresa. Si se intenta crear un dato de otro departamento, salta `TenantContextError`.
  3. **PostgreSQL RLS.** Además de la política de empresa, hay una política `RESTRICTIVE` de departamento (`app.department_id`).
- **Contexto.** `tenant_scope(tid, did)`, `department_scope(did)` y `company_scope()`. Con `department_id = None` se ve la empresa entera; esta vista la usan los procesos internos. Un `tenant_scope(tid)` sin departamento, dentro de la misma empresa, conserva el departamento heredado (hilos).
- **Unicidad por departamento.** Dos departamentos pueden tener, cada uno, un agente `dw-01`. En PostgreSQL las restricciones son `UNIQUE NULLS NOT DISTINCT`.
- **Conocimiento de departamento.** Vive bajo `d/<depto>/<área>/`. El general vive en la raíz.

## Identidad visual

- **Empresa:** logo (PNG, SVG, JPEG o WebP de hasta 512 KB; se rechazan los SVG con código activo) y color de marca. Se gestionan en *Sistema → Departamentos y marca*.
- **Departamento:** color y rótulo. Aparecen en la tarjeta de la barra lateral y en una franja bajo la cabecera («EMPRESA · RÓTULO»), para saber siempre dónde se está.

## Runtime 24/7

El servicio `worker` del docker-compose (`python -m app.worker`) usa la misma imagen que el backend, pero sin puerto. El backend web arranca con `RUNS_TICKER_ENABLED=false`. Cada `RUNS_TICKER_INTERVAL_S` segundos (30 por defecto), el worker recorre **cada departamento de cada empresa** en orden rotatorio, para que la cola sea justa. En cada uno:

- reanuda los ciclos con espera vencida;
- ejecuta las **tareas programadas** (cron);
- atiende las **colas continuas** (`cada_min`): el agente revisa su backlog cada N minutos, sin solaparse consigo mismo;
- vigila los **eventos MCP** (`evento: {mcp, tool, args}` + `cada_min`): consulta una tool de lectura y, si el resultado cambia, lanza la tarea con las novedades;
- despacha **expedientes**, **mensajería** (también por la señal de Redis) y **Spider**.

**Cuotas por empresa.** Se configuran en *Plataforma → Runtime 24/7*:

- máximo de ejecuciones simultáneas (`CWP_DEFAULT_MAX_CONCURRENT_AGENTS`, 3 por defecto);
- gasto de IA diario en céntimos (`CWP_DEFAULT_DAILY_LLM_BUDGET_CENTS`; 0 = sin límite). Al superarlo, los agentes de esa empresa se pausan hasta las 00:00 UTC, se avisa a los administradores y se reanudan solos;
- pausa manual del superadmin.

El worker escribe un latido en `/tmp/cwp-worker.heartbeat`, que usa el healthcheck de Docker (`python -m app.worker health`).

## Mensajes entre departamentos

Un agente escribe a `slug@departamento`. El mensaje queda **siempre** pendiente de aprobación humana y lo ven los dos departamentos: el de origen y el de destino. Se entrega en el contexto del departamento de destino, y la respuesta vuelve sola a `remitente@origen`. Los canales son internos de cada departamento. Los agentes conocen los otros departamentos por su sección de mensajería del prompt; no conocen su conocimiento.

## Paquetes .cwpkg

Un `.cwpkg` es un zip con la empresa virtual completa:

```
manifest.yaml                    formato cwpkg/1, paquete, empresa, departamentos
SIGNATURE                        firma HMAC-SHA256 de Cognition Workers (opcional)
marca/logo.svg                   logo de la empresa
conocimiento_general/<área>/*.md conocimiento GENERAL (todos los departamentos)
departamentos/<slug>/            un kit por departamento («paquete de organización»)
conocimiento_departamentos/<depto>/<área>/ conocimiento propio opcional del departamento
    config.yaml  triggers.yaml  paquete/00-organizacion … 07-implantacion
```

```yaml
formato: cwpkg/1
paquete: {id: cw.subacuatico, nombre: Subacuático, version: 1.0.0, tipo: empresa, proveedor: Cognition Workers}
empresa: {slug: subacuatico, nombre: Subacuático, logo: marca/logo.svg, color: "#04395E"}
departamentos:
  - {slug: contenidos, nombre: Contenidos, color: "#0277BD", rotulo: CONTENIDOS, kit: departamentos/contenidos, conocimiento: conocimiento_departamentos/contenidos}
  - {slug: afiliacion, nombre: Afiliación, color: "#2E7D32", rotulo: AFILIACIÓN, kit: departamentos/afiliacion}
conocimiento_general: conocimiento_general
```

Varios departamentos pueden compartir la misma carpeta `kit`. `conocimiento` (también `knowledge`) es opcional: contiene subcarpetas por clave de área del kit y sus ficheros de texto se añaden bajo el área propia del departamento, sustituyendo los ficheros del kit con la misma ruta. Si su carpeta está dentro de `conocimiento_general`, esos ficheros se excluyen del conocimiento general.

### Seguridad

- Un paquete **es solo datos**: los `.py` (por ejemplo, `cwp_load.py`) se ignoran y el parser es una copia de confianza dentro del backend (`app/services/cwpkg/kit_parser.py`).
- Se rechazan las rutas con `..` o absolutas, los enlaces simbólicos y los tipos de fichero no permitidos. Hay límites de tamaño y de número de ficheros.
- **Firma.** `SIGNATURE` contiene un HMAC-SHA256 de la huella canónica del contenido. Con `CWP_PACKAGE_SIGNING_KEY` se verifica; con `CWP_PACKAGE_REQUIRE_SIGNATURE=true` solo se aceptan paquetes firmados. Una firma que no cuadra siempre se rechaza.

### Flujo en el frontal (superadmin)

En *Plataforma → Paquetes .cwpkg*:

1. **Subir .cwpkg.** Se valida todo el paquete (manifiesto, firma y cada kit) y se guarda en el catálogo (`CWP_PACKAGES_STORE`). Las versiones son inmutables: subir el mismo contenido otra vez no hace nada, y subir otro contenido con la misma versión se rechaza.
2. **Instalar…** Se elige la empresa de destino; si no existe, se crea con su responsable. Antes de instalar se muestra una **vista previa** elemento a elemento.
3. **Instalar.** Todo va en una transacción, y los documentos se escriben al confirmar. Se registra la licencia del paquete para la empresa.
4. **Instalaciones → Revertir.** Deshace una instalación, empezando por la más reciente.

### Merge versionado

Cada elemento (empresa, departamento, MCP, área y documento, área de skills, skill, agente, canal, unidad, puesto, proceso) guarda dos huellas al instalarse: la del paquete y la del estado en la base de datos.

| Situación | Acción |
|---|---|
| No existe | **nuevo**: se crea |
| Existe y no lo instaló el paquete | **existente**: se conserva |
| Sin tocar por el cliente; el paquete lo cambia | **actualizar** |
| Personalizado por el cliente; el paquete no lo cambia | **personalizado**: se conserva |
| Personalizado y además cambiado en el paquete | **conflicto**: se conserva lo del cliente |
| Ya no viene en el paquete | **retirado**: se conserva |

Con «Sobrescribir» se actualizan también los elementos existentes y los conflictos. Nada se borra.

Antes de aplicar se guarda un **diario**: el estado anterior de cada fila tocada (agentes con sus skills, MCP y conocimiento; procesos con sus pasos; tools de cada MCP) y de cada documento sobrescrito. Con él, la reversión es exacta.

La empresa, el estado de los agentes (activos o pausados) y las personas existentes nunca se tocan. Las personas se crean solo en los puestos vacíos.

### Fabricar paquetes

```bash
# convertir kits de paquetes/ en un paquete de empresa con varios departamentos
python backend/scripts/cwpkg.py desde-kit paquetes/subacuatico /tmp/pk --id cw.subacuatico --version 1.0.0 \
  --empresa subacuatico --nombre-empresa "Subacuático" --depto contenidos \
  --kit-extra paquetes/subacuatico-afiliados --depto afiliacion
python backend/scripts/cwpkg.py construir /tmp/pk subacuatico-1.0.0.cwpkg [--firmar]
python backend/scripts/cwpkg.py verificar subacuatico-1.0.0.cwpkg
./paquetes-cwpkg/construir.sh        # ejemplos → paquetes-cwpkg/dist/
```

El script necesita las dependencias del backend. En el Mac se ejecuta dentro del contenedor:

```bash
docker compose run --rm -v "$PWD":/repo -w /repo --entrypoint bash backend paquetes-cwpkg/construir.sh
```

### Catálogo y licencias

- `package_releases`: versiones en el catálogo.
- `package_licenses`: qué ha comprado cada empresa. En 5.0 las asigna el superadmin; queda preparada la tienda para que la empresa compre en 5.x.
- `mcp_catalog`: el catálogo común de conectores, alimentado por los paquetes.

## API nueva

| Método y ruta | Quién | Qué hace |
|---|---|---|
| `GET /api/contexto` | Todos | Empresa (logo, color), departamento (color, rótulo), nivel; empresas y departamentos si es superadmin |
| `POST /api/contexto/cambiar` | Superadmin | `{tenant, department}`: cambia de empresa o departamento |
| `GET/POST/PATCH/DELETE /api/departamentos[/{ref}]` | Admin de empresa (color y rótulo: admin de depto) | Gestión de departamentos |
| `PUT /api/departamentos/marca` | Admin de empresa | Logo y color de la empresa |
| `GET /api/departamentos/miembros` | Admin de empresa | Personas con su departamento y nivel |
| `PATCH /api/departamentos/miembros/{uid}` | Admin de empresa | `{department, level}` |
| `GET/POST /api/superadmin/paquetes` | Superadmin | Catálogo y subida de .cwpkg |
| `POST /api/superadmin/paquetes/{id}/vista-previa` | Superadmin | Vista previa de la instalación |
| `POST /api/superadmin/paquetes/{id}/instalar` | Superadmin | Instala; requiere `confirmar: true` |
| `GET /api/superadmin/paquetes/instalaciones` | Superadmin | Historial de instalaciones |
| `POST /api/superadmin/paquetes/instalaciones/{id}/revertir` | Superadmin | Revierte una instalación |
| `GET/PUT /api/superadmin/paquetes/licencias` | Superadmin | Licencias por empresa |
| `GET /api/superadmin/mcp-catalogo` | Superadmin | Catálogo común de MCP |
| `GET/PUT /api/superadmin/tenants/{id}/cuotas` | Superadmin | Cuotas del runtime 24/7 |
| `POST /api/programadas` | Según permisos | Además de `cron`, admite `cada_min` (cola continua) y `evento` + `cada_min` (evento MCP) |

## Marca CWP

Desde la 5.0 todo se llama **CWP** (la 4.0 se presentaba como «Kiril»): consola, logotipo, título, API, avisos, textos que leen los agentes y paquetes. `deploy/cwp_rebrand.py` hace el cambio en el código; la migración `028_marca_cwp` cambia los textos ya guardados en la base de datos (misiones, reglas, skills, organigrama, procesos, conectores, canales y roles; el histórico de mensajes y auditoría no se toca) y `backend/scripts/marca_cwp.py` los documentos del conocimiento (una sola vez, al arrancar). Los parsers de kits siguen aceptando paquetes 4.0 que digan «Kiril». El dominio publicado (`kiril.nostromo2122.synology.me`) no cambia: es un nombre del DNS y del proxy inverso de DSM.

## Migración 027

- Crea un departamento «General» (por defecto) por empresa y le asigna todos los datos existentes, incluidas las membresías.
- El conocimiento existente queda como **general** de la empresa.
- Los propietarios de empresa pasan a `company_admin`.
- Para una instalación nueva, la 024 crea temporalmente `departments` para poder construir sus tablas desde los modelos.
- No es reversible: restaura una copia de seguridad (`cwp-nas.sh backup`).

## Despliegue

- **Mac:** `lanzar-cwp-5.0.command`.
- **NAS:** `desplegar-nas.command` (rama `cwp-5.0`). En el NAS hace `git switch` a la rama si hace falta y luego `cwp-nas.sh actualizar`. Arranca `backend`, `worker` y `frontend`.
- **Variables nuevas** (todas opcionales): `CWP_DEFAULT_MAX_CONCURRENT_AGENTS`, `CWP_DEFAULT_DAILY_LLM_BUDGET_CENTS`, `RUNS_TICKER_INTERVAL_S`, `CWP_PACKAGE_SIGNING_KEY`, `CWP_PACKAGE_REQUIRE_SIGNATURE`, `CWP_PACKAGE_MAX_MB`. Si `.env.mac` o `.env.nas` fijan `VITE_APP_VERSION`, hay que ponerla a `5.0`.

## Notas relacionadas
- [[SECURITY_MODEL]]
- [[plan-2bajocero]]
- [[despliegue-synology]]
- [[plataforma-saas]]
