# Aliseda · Departamento PBC — kit de carga

Departamento híbrido (personas + Digital Workers) que presta la **gestión subcontratada de
PBC/FT** para Aliseda, según la Ley 10/2010, el RD 304/2014 y las buenas prácticas del SEPBLAC.
Base operativa: manual PBC/FT V15 (Anticipa RE y Excent), manual de agentes V08, informe de
autoevaluación del riesgo BCFT 2025, memoria anual 2025 y organigrama UPBC real.

## Contenido

- **9 roles humanos** replicando el organigrama real: Director PBC/FT (Representante SEPBLAC),
  Responsable PBC/FT Aliseda, analistas senior (propuestas · exámenes · controles), analistas
  y ADVANT (propuestas), BPO y OCI.
- **9 Digital Workers**: coordinador, recepción, admisión/MDD, screening, análisis de
  propuestas, exámenes especiales, homologación, obligaciones/informes y consultas a negocio.
- **15 skills** y **5 SOPs** cubriendo el ciclo completo: admisión → screening → dictamen →
  examen especial → informes.
- **6 MCP**: [[MCP-PBC]] (dominio: scoring EBR, cribado de listas, registro, checklists,
  tipologías, medios de pago) + utils, Sheets, Docs, Gmail y M365.
- **10 áreas de conocimiento** destiladas de los documentos del área.

## Uso (empresa `aliseda`, departamento `PBC`)

```bash
# 1. Crear la empresa en Plataforma (o por API) y nombrar «PBC» su departamento por defecto
# 2. Depositar las listas de cribado en datos/pbc/listas/ (CSV/XLSX con columna «nombre»)
# 3. Validar y cargar:
./cargar_organizacion.sh plan   paquetes/aliseda-pbc
./cargar_organizacion.sh ensayo paquetes/aliseda-pbc
./cargar_organizacion.sh apply  paquetes/aliseda-pbc   # con --empresa aliseda (ver abajo)
```

En [[multiempresa]] la carga va a la empresa indicada: el cargador admite `--empresa aliseda`.
Revisar `cargar_organizacion.sh` para pasar el slug o ejecutar dentro del backend:

```bash
docker compose exec backend python scripts/load_org_package.py apply --kit /tmp/kit --empresa aliseda
```

## Notas

- Todo el área opera en **HITL (N1)**: los agentes proponen; las personas deciden.
- `apply` sustituye la organización **de la empresa destino** solamente.
- Los puestos humanos quedan con nombre pero sin usuario: las aprobaciones van a
  `responsable_por_defecto` hasta que se den de alta en CWP.

## Notas relacionadas
- [[paquetes/aliseda-pbc/paquete/00-organizacion/01-empresa|01-empresa]]
- [[paquetes/aliseda-pbc/paquete/00-organizacion/02-organigrama|02-organigrama]]
- [[paquetes/aliseda-pbc/paquete/00-organizacion/03-roles-humanos|03-roles-humanos]]
- [[paquetes/aliseda-pbc/paquete/07-implantacion/01-puesta-en-marcha|01-puesta-en-marcha]]
