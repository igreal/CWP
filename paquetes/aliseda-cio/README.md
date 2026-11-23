# Aliseda · Oficina del CIO — kit de carga

Oficina digital del CIO (dirección IT corporativa): **un único humano (HUM-01, el CIO)**
con 5 Digital Workers que preparan su trabajo de gobierno. Ámbito: solo dirección IT.
Sistemas: **Jira** (proyectos/incidencias), **Infor ION** (sin API — se lee vía
Sheets/Excel exportado), **Azure** (costes, alertas; conector propuesto).

## Contenido

- **1 rol humano**: CIO · Director de Sistemas de Información (todo lo aprueba él).
- **5 Digital Workers**: DW-00 Chief of Staff (parte diario, agenda, actas y compromisos),
  DW-01 PMO (estado de proyectos desde Jira), DW-02 FinOps (presupuesto, Azure,
  licencias, ION), DW-03 Ops (control de sistemas), DW-04 Comunicación ejecutiva
  (informe de comité, presentaciones, memoria TI).
- **7 skills** y **3 SOPs** cubriendo: parte diario, ciclo de reunión
  (agenda → acta → compromisos), control presupuestario y revisión de sistemas.
- **7 MCP**: utils, Sheets (cuaderno de control), Docs, Gmail, M365,
  [[MCP-JIRA]] (ya existe, puerto 8115 — solo lectura) y [[MCP-AZURE]] (propuesto,
  pendiente de construir).
- **Todo N1 (HITL)**: solo borradores; `gmail_enviar` y las tools de escritura de
  Jira no se conceden a ningún agente.

## Uso — ¡empresa propia!

`apply` **sustituye la organización entera de la empresa destino** (agentes, roles,
conocimiento, MCP…). Cárgalo en una **empresa propia** (p. ej. `aliseda-cio`):
si lo cargas en la empresa `aliseda` del kit PBC, lo borraría.

```bash
# 1. Crear la empresa «aliseda-cio» en Plataforma (y nombrar «CIO» su departamento por defecto)
# 2. Validar y cargar:
./cwp-mac.sh cargar paquetes/aliseda-cio plan
./cwp-mac.sh cargar paquetes/aliseda-cio        # apply (va a la empresa indicada)
```

## Notas

- Cuaderno de control en Google Sheets con pestañas: `Presupuesto`, `Ejecucion_ION`,
  `Costes_Azure`, `Licencias`, `Proyectos`, `Compromisos`, `Reuniones`, `Incidentes`,
  `Alertas_Azure`, `Disponibilidad` (crear y dar acceso antes de operar).
- MCP-JIRA: descomentar su endpoint en `config.yaml` cuando estén las credenciales
  `JIRA_*`. MCP-AZURE queda «pendiente» hasta que el servidor exista; mientras, los
  datos Azure entran por exportación al cuaderno.
- Conocimiento funcional (plan, presupuesto, contratos, políticas) arranca como
  placeholder pendiente de destilar de los documentos del CIO.
- Triggers cargados desactivados; ver `paquete/07-implantacion/02-activacion-triggers.md`.
