# Orquestación entre agentes y personas

Los agentes no conversan libremente entre sí: se pasan trabajo mediante **expedientes**. Cada
traspaso es un **encargo** a un puesto (un agente o un puesto humano del organigrama), queda en la
línea de tiempo y respeta los permisos de quien lo recibe.

## Cómo se usa

- **Consola → Mi trabajo → Expedientes**
  - *Pendiente de mí*: resultados de agentes que te toca revisar y encargos a tu puesto.
  - *Abiertos / Cerrados*: todos los expedientes que puedes ver.
  - *Supervisión en sombra*: aceptación del trabajo de cada agente y el interruptor «Sin revisión».
- **Nuevo expediente**: título, contexto, a quién se encarga, qué hay que hacer y qué debe entregar.
  Quien lo crea es el responsable.
- En el detalle: árbol de encargos (quién pidió qué a quién), resultados, botón «Ver trabajo del
  agente» (su conversación completa), revisión, comentarios y cierre.

## Qué hacen los agentes

Todos los agentes tienen tres herramientas internas:

| Herramienta | Para qué |
|---|---|
| `delegar_trabajo(destino, tarea, entregable)` | Encarga una parte a otro puesto (DW-03, HUM-05…). Fuera de un expediente abre uno nuevo cuyo responsable es la persona de la consulta. |
| `entregar_resultado(resultado, completado)` | Cierra su encargo (o lo deja en revisión). No se puede entregar con delegados sin terminar. |
| `consultar_expediente()` | Estado, encargos y resultados del expediente en curso. |

Cuando un agente delega, su encargo queda *esperando*; al terminar todos sus delegados, **retoma**
el trabajo en la misma conversación con los resultados.

## Humano en sombra

El resultado de un agente queda **en revisión** hasta que la persona que lo supervisa (responsable
del agente, o del expediente) lo **aprueba**, lo **corrige**, lo **devuelve con indicaciones** o lo
**rechaza**. La pestaña *Supervisión en sombra* mide la aceptación de cada agente; con una aceptación
alta y sostenida se le puede quitar la revisión («Sin revisión»). Las herramientas con efecto
externo siguen necesitando aprobación.

## Guardarraíles

| Regla | Valor |
|---|---|
| Profundidad máxima de delegación | 3 niveles |
| Encargos por expediente | 25 |
| Bucles | un agente no puede delegar en sí mismo ni en quien ya está en la cadena |
| Presupuesto de IA por expediente | 400.000 tokens (al agotarse, se detiene y se escala) |
| Fallos | 2 intentos; después se escala al responsable |
| Encargo colgado | 30 minutos sin terminar → reintento / escalado |

## Piezas técnicas

- Modelos `cases`, `case_steps`, `case_events` (migración `023_expedientes`, RLS por empresa).
- `services/case_service.py`: creación, delegación, revisión, cierre, visibilidad, métricas y
  despacho (el ticker lanza cada minuto los encargos de agentes pendientes; al crear o devolver uno
  se lanza al momento).
- `services/case_tools.py`: herramientas de los agentes y sección del prompt con el directorio de puestos.
- API `/api/expedientes` · pantalla `pages/ExpedientesPage.tsx`.
- Tests: `backend/tests/test_cases.py`.

## Próximo paso

Procesos del mapa ejecutables: lanzar un SOP como expediente con un encargo por paso y su puesto
responsable, y que el coordinador (DW-00) abra expedientes a partir del correo entrante.

## Notas relacionadas
- [[descubrimiento-transformacion]]
- [[mensajeria]]
- [[spider]]
- [[paquetes/farma-genericos/paquete/00-organizacion/04-gobierno-y-guardarrailes|04-gobierno-y-guardarrailes]]
