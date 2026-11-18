---
id: KB-OPS-01
nombre: Configuración de un cliente (vigilancia, listas, difusión)
area: inteligencia/
---

# Configuración de un cliente

Tres ficheros por empresa en `datos/ic/tenants/<empresa>/` (plantillas en `07-implantacion/config/`). Los editan personas; los agentes solo los leen.

## vigilancia.yaml (HUM-04)

`empresa_propia`, `sector` (palabras clave, CPV, provincias BORME, objeto social de entrantes, palabras BOE/BDNS, RSS, consulta GDELT, keywords SEO), `competidores[]` (nombre, nivel, alias, ids: cif/dominios/razón social/edgar; y por capa: `web`, `ats`, `innovacion`, `voz`, `medios`, `mercado`), `crm`, `umbrales`, `relevancia`.

## listas.yaml (HUM-05)

Cada lista: `nombre`, `descripcion`, `tipos` admitidos (`semanal`, `flash`, `deep_dive`, `dd`, `diario`), `destinatarios` **o** `fuente: {tipo: sheets, spreadsheet_id, hoja, rango}` (columnas `email, nombre, rol, activo`) y `revisores` (reciben las pruebas). Los agentes nunca ven las direcciones: solo el número de destinatarios.

## difusion.yaml (HUM-04)

`transporte`: `archivo` (ensayo, deja `.eml` en `salida/`), `smtp`, `gmail` (Google de la empresa) o `m365` (aplicación con `Mail.Send`). `remitente`, `marca` (nombre y color), `baja_mailto` o `baja_url`, `max_destinatarios`.

Empieza siempre en `archivo`, revisa los `.eml` y cambia a `smtp`/`gmail`/`m365` cuando el primer boletín esté validado.

## Notas relacionadas
- [[00-analisis-empresa]]
- [[KB-FUE-01-catalogo-fuentes]]
- [[KB-MET-02-senales-y-relevancia]]
- [[paquetes/argos-ic/paquete/07-implantacion/01-hoja-de-ruta|01-hoja-de-ruta]]
