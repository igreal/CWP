---
id: IMP-02
tipo: documentacion-proyecto
nombre: Hoja de ruta de autonomía y puertas de paso
version: 2.0.0
estado: vigente
ambito: HUM-01, HUM-06
---

# Hoja de ruta

| Fase | Duración | Qué se activa | Puerta para pasar a la siguiente |
|---|---|---|---|
| **0. Conexión** | 1-3 días | Credenciales, backlog, programas de afiliación (al menos Amazon y uno de viajes) | estado de conectores del departamento todo en verde; 1 pieza de prueba completa en modo privado |
| **1. Sombra editorial** | 1 semana | Tareas de DW-00, DW-01, DW-02, DW-07; producción manual pieza a pieza (consultas a DW-03/DW-04) | ≥ 5 piezas completas; HUM-02 acepta ≥ 80 % del backlog propuesto |
| **2. Producción continua (privado)** | 2 semanas | Todas las tareas programadas salvo DW-06, DW-10; mensajería entre agentes | Flujo sin atascos > 24 h; ≤ 20 % devoluciones; coste de IA por pieza dentro de presupuesto |
| **3. Publicación con aprobación (público)** | 4 semanas | Modo público; DW-06 y DW-10 con aprobación de HUM-04 en cada pieza/respuesta | 0 incidencias de cumplimiento; ≥ 90 % publicado a tiempo |
| **4. Supervisión posterior** | continuo | DW-07 a N3; DW-10 publica agradecimientos y preguntas factuales sin aprobación (muestreo) | Revisión trimestral de KPIs y de esta hoja de ruta |

DW-06 (publicar) y DW-09 (marcas) **no** pasan de aprobación previa: es una decisión de diseño.

## Tareas programadas por fase

| Fase | Tareas |
|---|---|
| 1 | TRG-DW00-PARTE, TRG-DW01-BACKLOG, TRG-DW02-PLANIFICAR, TRG-DW07-METRICAS |
| 2 | + TRG-DW00-BLOQUEOS, TRG-DW01-RADAR, TRG-DW03-BARRIDO, TRG-DW04-BARRIDO, TRG-DW05-BARRIDO, TRG-DW07-SEMANAL, TRG-DW08-ENLACES, TRG-DW08-INGRESOS, TRG-DW09-CORREO, TRG-DW12-RADAR |
| 3 | + TRG-DW06-PUBLICAR, TRG-DW06-VIGILAR, TRG-DW10-COMUNIDAD-*, TRG-DW07-MENSUAL |

## Presupuesto orientativo de IA por pieza

| Concepto | Uso | Nota |
|---|---|---|
| LLM (Gemini Flash-Lite / Flash) | ≈ 13 agentes × varios turnos | Ver consumo en la consola (por agente y modelo) |
| Imágenes Gemini | ≤ 6 | Preferir Pexels si el tema es real |
| Veo | ≤ 3 clips de 8 s | El concepto más caro: opcional |
| Voz | 2 locuciones (≈ 4 min) | — |

HUM-06 revisa el coste semanal; si una pieza supera el doble de la media, DW-00 lo marca como incidencia.

## Notas relacionadas
- [[plan-2bajocero]]
- [[paquetes/2bajocero/kit-base/paquete/07-implantacion/01-puesta-en-marcha|01-puesta-en-marcha]]
- [[paquetes/argos-ic/paquete/07-implantacion/01-hoja-de-ruta|01-hoja-de-ruta]]
- [[paquetes/subacuatico-afiliados/paquete/07-implantacion/02-hoja-de-ruta|02-hoja-de-ruta]]
