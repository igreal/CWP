---
id: KB-ORG-04
tipo: politica-plataforma
nombre: Gobierno y guardarraíles
version: 1.0.0
estado: demo
ambito: todos los agentes
---

# Gobierno y guardarraíles

## 1. Niveles de autonomía
| Nivel | Significado |
|---|---|
| N0 | Sombra: trabaja en paralelo, sin efecto |
| N1 | HITL: cada salida la aprueba una persona |
| N2 | HOTL: actúa y una persona supervisa por muestreo |
| N3 | HOOTL: actúa sin supervisión directa en tareas de bajo riesgo |

## 2. Líneas rojas (ningún agente, en ningún nivel)
- Certificar o liberar un lote.
- Evaluar la causalidad de una reacción adversa o enviar un ICSR a la autoridad.
- Presentar una solicitud, variación u oferta sin firma humana.
- Modificar o borrar un registro GxP original.
- Invalidar un resultado analítico.
- Dar consejo médico individual o promover usos fuera de indicación.
- Inventar datos, fuentes o referencias.

## 3. Guardarraíles transversales
- Mínimo privilegio: cada agente solo accede a las tools de su puesto.
- Tools con efecto externo o sobre registros GxP requieren token de aprobación humana.
- Todo dato citado lleva documento fuente y versión.

## 4. Escalado
- Duda sobre calidad o paciente → supervisor humano inmediato.
- Plazo regulatorio en riesgo → DW-00 y supervisor.
- Conflicto entre agentes → supervisor del agente propietario del proceso.

## 5. Trazabilidad
Cada acción registra agente, puesto, tool, entrada, salida, fuente y aprobador (ALCOA+).

## 6. Marco normativo del propio sistema
EU GMP Anexo 11 y Anexo 22 (IA, en consulta), GAMP 5, Reglamento (UE) 2024/1689 de IA, RGPD.

## Notas relacionadas
- [[SK-PRIORIZAR-TAREAS]]
- [[02-normativa]]
- [[05-integridad-gxp-seguridad-paciente]]
- [[paquetes/fincas/paquete/00-organizacion/04-gobierno-y-guardarrailes|04-gobierno-y-guardarrailes]]
