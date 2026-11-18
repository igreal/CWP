---
id: KB-REGISTRO-MAESTRO
tipo: conocimiento-global
nombre: Registro maestro (Google Sheets) y reglas de uso
version: 1.0.0
estado: vigente
ambito: todos los agentes (obligatorio)
---

# Registro maestro

Hoja de Google Sheets con alias **`registro`**. Cada pestaña es una tabla: fila 1 = cabecera, una fila por registro. Se consulta con `sheets_consultar(hoja="registro", pestana=..., filtros_json=...)`, se añade con `sheets_anexar_fila` y se modifica con `sheets_actualizar_fila` usando la columna `ID`.

**Reglas**: no borrar filas; no cambiar cabeceras; no escribir en columnas que no existan; fechas en formato `AAAA-MM-DD`; importes con coma decimal y sin símbolo; cada cambio de estado actualiza «Última actualización» (o la columna de fecha equivalente) con `{{ahora}}`.

## Pestañas y columnas

### Comunidades
`ID` (CP-nnn) · `Nombre` · `Dirección` · `Municipio` · `CIF` · `Nº propiedades` · `Presidente` · `Email presidente` · `Teléfono presidente` · `Empresa ContaPlus` · `Cuota anual (€)` · `Seguro` · `Vto. seguro` · `Ascensor` · `Últ. inspección ascensor` · `ITE/IEE` · `Fondo reserva %` · `Estado` (Activa / Baja)

### Propietarios
`ID` (CP-nnn-propiedad) · `Comunidad` · `Propiedad` (1A, 3B, L1, G12…) · `Coeficiente %` · `Titular` · `Email` · `Teléfono` · `Canal preferido` (email / carta / teléfono) · `Consentimiento comunicaciones electrónicas` (Sí/No) · `Subcuenta ContaPlus` · `Notas`

### Incidencias
`ID` (INC-AAAA-nnnn) · `Fecha alta` · `Comunidad` · `Propiedad` (o «Portal», «Garaje», «Zonas comunes») · `Origen` (Email / Teléfono / Presencial / Revisión) · `Descripción` · `Categoría` (ver `KB-MANTENIMIENTO` §3) · `Prioridad` (Urgente / Alta / Media / Baja) · `Estado` · `Proveedor` (PRV-nnn) · `Siniestro` (Sí / No / Posible) · `Nº siniestro aseguradora` · `Fecha cierre` · `Responsable` (DW-nn o HUM-nn) · `Mensaje Gmail` (id del mensaje de origen) · `Última actualización`

Estados: **Abierta** → **En curso** → (**Pendiente proveedor** | **Pendiente aseguradora** | **Pendiente junta**) → **Resuelta** → **Cerrada** (tras confirmar con quien avisó).

### Proveedores
`ID` (PRV-nnn) · `Nombre` · `CIF` · `Servicio` · `Teléfono` · `Email` · `Comunidades` · `Contrato hasta` · `Certificado AEAT al corriente` · `Subcuenta ContaPlus` · `Valoración` (1-5) · `Notas`

### Presupuestos
`ID` (PRE-AAAA-nnnn) · `Referencia` (INC-… u obra) · `Comunidad` · `Proveedor` · `Concepto` · `Importe (€)` · `Fecha` · `Validez` · `Estado` (Solicitado / Recibido / Comparado / Aceptado por junta / Rechazado) · `Documento`

### Juntas
`ID` (JUN-AAAA-nnn) · `Comunidad` · `Tipo` (Ordinaria / Extraordinaria) · `Fecha 1ª conv` · `Fecha 2ª conv` · `Lugar` · `Orden del día` · `Convocatoria (doc)` · `Acta (doc)` · `Estado` (Por convocar / Convocada / Celebrada / Acta en firma / Acta firmada / Acuerdos notificados) · `Notificación acuerdos` (fecha) · `Plazo impugnación` (fecha)

### Morosidad
`ID` (MOR-<com>-<propiedad>) · `Comunidad` · `Propiedad` · `Titular` · `Deuda (€)` · `Recibos pendientes` · `Antigüedad (días)` · `Fase` (ver `KB-MOROSIDAD` §2) · `Último contacto` · `Próxima acción` · `Fecha próxima acción` · `Notas`

### Calendario
`ID` (CAL-<com>-nn) · `Comunidad` · `Obligación` · `Base normativa` · `Periodicidad` · `Última` · `Próxima` · `Responsable` · `Estado` (Programada / Revisar / Encargada / Hecha / Vencida)

### Comunicaciones
`ID` (COM-AAAA-nnnn) · `Fecha` · `Comunidad` · `Destinatarios` (descripción, no lista de correos) · `Asunto` · `Canal` · `Estado` (Borrador / Enviada / Publicada en tablón) · `Documento o borrador`

## Numeración de IDs

Para crear un ID nuevo: consultar la pestaña, tomar el mayor número del año y sumar 1 (`INC-2026-0043`). Si dos agentes pueden crear a la vez, lo hace uno solo (DW-01 para incidencias por correo, DW-03 para el resto).

## ContaPlus y registro

La columna «Empresa ContaPlus» de Comunidades da el código de empresa para `contaplus_*`. La «Subcuenta ContaPlus» de Propietarios y Proveedores enlaza con la contabilidad. **Deudas e importes: siempre ContaPlus**; la pestaña Morosidad es el seguimiento de gestión y se actualiza desde ContaPlus.

## Notas relacionadas
- [[paquetes/fincas/paquete/00-organizacion/04-gobierno-y-guardarrailes|04-gobierno-y-guardarrailes]]
- [[paquetes/fincas/paquete/00-organizacion/05-orquestacion|05-orquestacion]]
- [[paquetes/fincas/paquete/04-conocimiento/01-glosario|01-glosario]]
- [[04-plan-contable-comunidades]]
