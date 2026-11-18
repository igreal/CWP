# CWP 3.2 · Mensajería entre agentes y nuevo Mi inbox

Dos piezas nuevas:

1. **Bus de mensajes entre agentes, supervisado por personas.** Los agentes se dejan instrucciones,
   preguntas, respuestas, avisos o eventos, directos o en **canales** a los que otros agentes
   escuchan. Las personas ven todo el tráfico y pueden intervenir.
2. **Mi inbox rediseñado**: a la izquierda, el **panel de agentes** (qué está corriendo, qué te
   espera, quién está libre); a la derecha, la **bandeja** de mensajes que los agentes le dejan a la
   persona (avisos, problemas, dudas, fallos, trabajo terminado, acciones pendientes).

## Arquitectura

```
Agente A ──enviar_mensaje──▶ PostgreSQL (agent_bus_messages, JSONB, RLS)
                                  │ commit
                                  ├──XADD cwp:bus──▶ Redis Streams ──▶ despachador (grupo cwp-bus)
                                  │                                        │
                                  └── ticker (barrido cada minuto, por si no hay Redis) ──┤
                                                                           ▼
                                        turno de conversación del agente B (mismo hilo = misma conversación)
                                                                           │
                                     enviar_mensaje (en_respuesta_a) · notificar_usuario · herramientas MCP
```

- **PostgreSQL es la fuente de verdad**: cada mensaje es un documento JSONB (cuerpo, datos, entregas
  por destinatario, historial de supervisión) con índices GIN, aislamiento por empresa (RLS) y
  auditoría. Nada se pierde si Redis cae.
- **Redis Streams** solo despierta al despachador para que la entrega sea inmediata (grupo de
  consumidores: con varios workers, cada señal la atiende uno). Sin Redis, el ticker barre la cola.
- **Despachador**: reclama el mensaje de forma atómica (`en_cola → entregando`) y, por cada
  destinatario, abre un turno de conversación del agente con el mensaje como entrada. Cada agente
  tiene **una conversación por hilo**, así que recuerda lo hablado.
- Las herramientas que use el agente en ese turno pasan por el mismo gobierno MCP de siempre
  (lectura / escritura interna / efecto externo con aprobación).

## Herramientas de los agentes

| Herramienta | Uso |
|---|---|
| `enviar_mensaje(destino \| canal, mensaje, tipo, asunto, datos, en_respuesta_a, prioridad)` | Deja un mensaje para otro agente o un canal. Asíncrono: la respuesta, si la hay, llega como mensaje nuevo. |
| `leer_mensajes(canal, hilo, limite)` | Lee el tablón: mensajes recientes dirigidos a él o a sus canales. |
| `notificar_usuario(tipo, titulo, mensaje, requiere_respuesta)` | Aviso a la bandeja de una persona: aviso, problema, duda, fallo o terminado. Las dudas se responden desde Mi inbox y la respuesta vuelve al agente por el bus. |

Tipos de mensaje: `instruccion`, `pregunta`, `respuesta`, `aviso`, `evento`. Si un agente recibe una
**pregunta** de otro agente y no contesta con la herramienta, su texto final se envía como respuesta.
Si el mensaje lo escribió una **persona**, la contestación del agente le llega a su bandeja.

Se desactiva por agente en su ficha (*Ejecución → Mensajería entre agentes*); `notificar_usuario`
sigue disponible.

## Supervisión (Supervisión → Mensajería)

| Acción | Efecto |
|---|---|
| Ver el tráfico en vivo | Filtros por canal, directos, estado, agente y texto; refresco cada 3 s |
| **Aprobar** | Mensajes de canales con aprobación |
| **Retener / Liberar** | Para un mensaje antes de que se entregue |
| **Editar** | Cambia el texto mientras no se ha entregado (queda el antes en el historial) |
| **Cancelar** | No se entrega |
| **Reintentar** | Mensajes con error o caducados |
| **Enviar mensaje** | Una persona escribe a un agente o a un canal |
| **Canales** | Crear, suscribir agentes, exigir aprobación, pausar (los mensajes esperan en cola) |
| **Ver hilo** | Conversación completa entre agentes, con tokens consumidos |
| **Ver trabajo del agente** | Abre la conversación en la que el agente atendió el mensaje |

Estados: `pendiente_aprobacion`, `retenido`, `en_cola`, `entregando`, `entregado`, `error`,
`cancelado`, `caducado`.

## Guardarraíles

| Regla | Valor | Al saltar |
|---|---|---|
| Respuestas encadenadas en un hilo (posible bucle) | 8 | Retenido + aviso |
| Mensajes por hilo | 40 | Retenido + aviso |
| Mensajes por agente y minuto | 20 | Retenido + aviso |
| Tokens de IA por hilo | 300.000 | Retenido + aviso |
| Escribirse a sí mismo | prohibido | Error al agente |
| Intentos de entrega | 2 | Error + aviso al responsable |
| Entrega colgada | 15 min | Se recupera y reintenta |
| Caducidad | 7 días sin entregar | Caducado |

## Bandeja (Mi inbox)

Orígenes de los avisos:

| Hecho | Tipo |
|---|---|
| El agente llama a `notificar_usuario` | el que indique |
| Un ciclo pide datos | duda |
| Un ciclo pide aprobación | acción |
| Un ciclo propone cerrar / termina | terminado |
| Un ciclo falla / escala | fallo / problema |
| Un encargo de expediente queda en revisión | acción |
| Un expediente escala / se resuelve | problema / terminado |
| Un mensaje necesita aprobación, se retiene o falla | acción / problema / fallo |
| Una tarea programada falla | fallo |
| Un agente contesta a un mensaje de la persona | respuesta |

Filtros: Todo · Sin leer · Acción · Dudas · Problemas · Terminados · Archivo · Historial (actividad
trazada de versiones anteriores). Acciones: abrir el ciclo, consulta, expediente o mensaje; responder
a las dudas; marcar leído / no leído; archivar. La campana de la cabecera muestra los avisos sin leer.

## Panel de agentes (Mi inbox)

Estados: **te espera** (ciclo que pide datos, aprobación o cierre), **trabajando** (ciclo, encargo,
mensaje o consulta en curso), **con trabajo en cola**, **disponible**, **pausado**. Lista «En marcha»
con lo que corre ahora y atajos para consultar o lanzar ciclos. Coste y tokens de IA del día.

## Piezas técnicas

| Pieza | Ubicación |
|---|---|
| Modelos `agent_bus_channels`, `agent_bus_messages`, `agent_notices` | `backend/app/models/agent_bus.py`, migración `025_mensajeria` |
| Bus: publicar, supervisar, despachar, Redis Streams | `backend/app/services/agent_bus.py` |
| Herramientas de los agentes | `backend/app/services/bus_tools.py` (chat y ciclos) |
| Bandeja de avisos | `backend/app/services/notices.py` |
| Panel de agentes | `backend/app/services/agent_panel.py` |
| API | `/api/mensajeria` (`app/api/messaging.py`), `/api/bandeja` (`app/api/bandeja.py`) |
| Consola | `pages/InboxPage.tsx`, `pages/MensajeriaPage.tsx`, `services/busApi.ts`, campana |
| Permisos | `VIEW/EDIT_PAGE_MENSAJERIA` (auditor ve; admin edita) |
| Tests | `tests/test_mensajeria.py`, `tests/test_mensajeria_api.py`, `tests/test_bus_redis.py`, `src/services/busApi.test.ts` |

Variable: `BUS_REDIS_ENABLED` (por defecto `true`).

## Notas relacionadas
- [[cwp-5.0]]
- [[descubrimiento-transformacion]]
- [[orquestacion]]
- [[spider]]
