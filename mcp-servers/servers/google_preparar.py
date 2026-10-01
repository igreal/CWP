#!/usr/bin/env python3
"""Prepara Google Drive para el despacho: carpetas, registro maestro (Sheets) y plantillas (Docs).

    python servers/google_preparar.py [--demo] [--nombre "Administración de Fincas Pisuerga"]

Idempotente: lo que ya existe (según recursos.json) no se vuelve a crear. Guarda los alias
en recursos.json para que los agentes usen «registro», «plantilla:acta», etc.
Con --demo rellena el registro con la cartera de demostración (la misma que ContaPlus demo).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from shared import demo_fincas as D  # noqa: E402
from shared import google_client as G  # noqa: E402
from servers.docs_server import markdown_requests  # noqa: E402
from servers.sheets_server import quote_tab  # noqa: E402

# Estructura del registro maestro. Debe coincidir con KB-REGISTRO-MAESTRO del paquete de organización.
REGISTRO: dict[str, list[str]] = {
    "Comunidades": ["ID", "Nombre", "Dirección", "Municipio", "CIF", "Nº propiedades", "Presidente", "Email presidente",
                    "Teléfono presidente", "Empresa ContaPlus", "Cuota anual (€)", "Seguro", "Vto. seguro", "Ascensor",
                    "Últ. inspección ascensor", "ITE/IEE", "Fondo reserva %", "Estado"],
    "Propietarios": ["ID", "Comunidad", "Propiedad", "Coeficiente %", "Titular", "Email", "Teléfono", "Canal preferido",
                     "Consentimiento comunicaciones electrónicas", "Subcuenta ContaPlus", "Notas"],
    "Incidencias": ["ID", "Fecha alta", "Comunidad", "Propiedad", "Origen", "Descripción", "Categoría", "Prioridad",
                    "Estado", "Proveedor", "Siniestro", "Nº siniestro aseguradora", "Fecha cierre", "Responsable",
                    "Mensaje Gmail", "Última actualización"],
    "Proveedores": ["ID", "Nombre", "CIF", "Servicio", "Teléfono", "Email", "Comunidades", "Contrato hasta",
                    "Certificado AEAT al corriente", "Subcuenta ContaPlus", "Valoración", "Notas"],
    "Presupuestos": ["ID", "Referencia", "Comunidad", "Proveedor", "Concepto", "Importe (€)", "Fecha", "Validez",
                     "Estado", "Documento"],
    "Juntas": ["ID", "Comunidad", "Tipo", "Fecha 1ª conv", "Fecha 2ª conv", "Lugar", "Orden del día",
               "Convocatoria (doc)", "Acta (doc)", "Estado", "Notificación acuerdos", "Plazo impugnación"],
    "Morosidad": ["ID", "Comunidad", "Propiedad", "Titular", "Deuda (€)", "Recibos pendientes", "Antigüedad (días)",
                  "Fase", "Último contacto", "Próxima acción", "Fecha próxima acción", "Notas"],
    "Calendario": ["ID", "Comunidad", "Obligación", "Base normativa", "Periodicidad", "Última", "Próxima",
                   "Responsable", "Estado"],
    "Comunicaciones": ["ID", "Fecha", "Comunidad", "Destinatarios", "Asunto", "Canal", "Estado", "Documento o borrador"],
}

CARPETAS = ["Convocatorias", "Actas", "Certificados", "Requerimientos", "Informes", "Comunicados", "Plantillas"]

PLANTILLAS: dict[str, tuple[str, str]] = {
    "convocatoria": ("PLANTILLA · Convocatoria de junta", """# {{COMUNIDAD}}
{{DIRECCION}} · {{MUNICIPIO}}

## CONVOCATORIA DE JUNTA GENERAL {{TIPO_JUNTA}}

Por orden del Presidente/a de la Comunidad, D./D.ª {{PRESIDENTE}}, y de conformidad con el artículo 16 de la Ley de Propiedad Horizontal, se convoca a los propietarios a la Junta General {{TIPO_JUNTA}} que se celebrará en {{LUGAR}}:

- En primera convocatoria: {{FECHA_1}} a las {{HORA_1}}.
- En segunda convocatoria: {{FECHA_2}} a las {{HORA_2}}.

## ORDEN DEL DÍA

{{ORDEN_DEL_DIA}}

## ADVERTENCIAS

- Los propietarios que a la fecha de la junta no se encuentren al corriente en el pago de las deudas vencidas con la comunidad y no hayan impugnado judicialmente las mismas o procedido a la consignación judicial o notarial de la suma adeudada podrán participar en sus deliberaciones, si bien no tendrán derecho de voto (art. 15.2 LPH). Relación de propietarios no al corriente de pago: {{RELACION_MOROSOS}}
- Los propietarios pueden asistir personalmente o representados por cualquier persona mediante escrito firmado.
- Los propietarios pueden solicitar la inclusión de asuntos en el orden del día en los términos del art. 16.2 LPH.

En {{MUNICIPIO}}, a {{FECHA_EMISION}}.

El Presidente/a: {{PRESIDENTE}}          El Secretario-Administrador: {{ADMINISTRADOR}}
"""),
    "acta": ("PLANTILLA · Acta de junta", """# ACTA DE LA JUNTA GENERAL {{TIPO_JUNTA}}
## {{COMUNIDAD}} · {{DIRECCION}}

En {{MUNICIPIO}}, siendo las {{HORA_INICIO}} del día {{FECHA}}, en {{CONVOCATORIA_NUMERO}} convocatoria, se reúnen en {{LUGAR}} los propietarios que se relacionan, previa convocatoria realizada por {{AUTOR_CONVOCATORIA}}.

## ASISTENTES Y REPRESENTADOS

{{ASISTENTES}}

Total: {{NUM_ASISTENTES}} propietarios, que representan un {{CUOTA_ASISTENTE}} % de las cuotas de participación.

Preside la reunión {{PRESIDENTE}} y actúa como Secretario/a {{SECRETARIO}}.

## ORDEN DEL DÍA

{{ORDEN_DEL_DIA}}

## DELIBERACIONES Y ACUERDOS

{{ACUERDOS}}

## CIERRE

Sin más asuntos que tratar, se levanta la sesión a las {{HORA_FIN}}. El acta se cierra con las firmas del Presidente/a y del Secretario/a (art. 19 LPH).

El Presidente/a: {{PRESIDENTE}}          El Secretario/a: {{SECRETARIO}}
"""),
    "certificado_deuda": ("PLANTILLA · Certificado de deuda (art. 9.1.e LPH)", """# CERTIFICADO DE ESTADO DE DEUDAS CON LA COMUNIDAD

D./D.ª {{ADMINISTRADOR}}, en calidad de Secretario-Administrador de la {{COMUNIDAD}}, con CIF {{CIF}}, con el visto bueno del Presidente/a D./D.ª {{PRESIDENTE}},

## CERTIFICA

Que, según los datos que constan en la contabilidad de la comunidad a fecha {{FECHA_CORTE}}, la propiedad {{PROPIEDAD}} ({{TITULAR}}), con coeficiente de participación del {{COEFICIENTE}} %, {{ESTADO_DEUDA}}.

Detalle de cantidades pendientes: {{DETALLE_DEUDA}}

Importe total pendiente: {{IMPORTE_TOTAL}} €.

Y para que conste a los efectos del artículo 9.1.e) de la Ley de Propiedad Horizontal, se expide el presente certificado en {{MUNICIPIO}}, a {{FECHA_EMISION}}.

Vº Bº El Presidente/a: {{PRESIDENTE}}          El Secretario-Administrador: {{ADMINISTRADOR}}
"""),
    "requerimiento_pago": ("PLANTILLA · Requerimiento de pago y propuesta de acuerdo", """# REQUERIMIENTO DE PAGO Y PROPUESTA DE ACUERDO EXTRAJUDICIAL

{{COMUNIDAD}} · {{DIRECCION}}

Destinatario: {{TITULAR}} · Propiedad {{PROPIEDAD}}

Muy Sr./Sra. nuestro/a:

Según la contabilidad de la comunidad, a fecha {{FECHA_CORTE}} la propiedad de la que es titular mantiene una deuda de {{IMPORTE_TOTAL}} €, correspondiente a: {{DETALLE_DEUDA}}.

## PROPUESTA DE ACUERDO

Con el fin de resolver la situación sin acudir a los tribunales, la comunidad le propone: {{PROPUESTA}}.

Puede aceptar esta propuesta o formular una contrapropuesta respondiendo a esta comunicación en el plazo de {{PLAZO_DIAS}} días naturales desde su recepción.

Le informamos de que, de no alcanzarse un acuerdo, la junta de propietarios podrá aprobar la liquidación de la deuda y la comunidad podrá reclamarla judicialmente por el procedimiento del art. 21 LPH, con los gastos que ello conlleva.

En {{MUNICIPIO}}, a {{FECHA_EMISION}}.

El Secretario-Administrador: {{ADMINISTRADOR}}
"""),
    "comunicado": ("PLANTILLA · Comunicado a los propietarios", """# {{COMUNIDAD}}
## COMUNICADO: {{ASUNTO}}

Estimados propietarios:

{{CUERPO}}

Para cualquier consulta pueden dirigirse a la administración: {{CONTACTO_DESPACHO}}.

En {{MUNICIPIO}}, a {{FECHA_EMISION}}.

La Administración
"""),
    "informe_presidente": ("PLANTILLA · Informe mensual al presidente", """# Informe de gestión · {{COMUNIDAD}}
## Periodo: {{PERIODO}}

## Situación económica

{{SITUACION_ECONOMICA}}

## Morosidad

{{MOROSIDAD}}

## Incidencias y mantenimiento

{{INCIDENCIAS}}

## Próximos vencimientos y obligaciones

{{CALENDARIO}}

## Asuntos que requieren decisión

{{DECISIONES}}

Preparado por la administración el {{FECHA_EMISION}}.
"""),
}


def _drive():
    return G.service("drive", "v3").files()


def _exists(file_id: str | None) -> bool:
    if not file_id:
        return False
    try:
        f = _drive().get(fileId=file_id, fields="id,trashed").execute()
        return not f.get("trashed")
    except Exception:  # noqa: BLE001
        return False


def _folder(nombre: str, parent: str | None) -> str:
    body = {"name": nombre, "mimeType": "application/vnd.google-apps.folder"}
    if parent:
        body["parents"] = [parent]
    return _drive().create(body=body, fields="id").execute()["id"]


def preparar(nombre_org: str, demo: bool) -> dict[str, str]:
    rec = G.load_recursos()
    nuevos: dict[str, str] = {}

    raiz = rec.get("carpeta:raiz")
    if not _exists(raiz):
        raiz = _folder(f"CWP · {nombre_org}", None)
        nuevos["carpeta:raiz"] = raiz
        print(f"✔ Carpeta raíz creada: CWP · {nombre_org}")
    for c in CARPETAS:
        key = f"carpeta:{c.lower()}"
        if not _exists(rec.get(key)):
            nuevos[key] = _folder(c, raiz)
            print(f"✔ Carpeta {c}")
    nuevos.setdefault("carpeta:documentos", rec.get("carpeta:documentos") or rec.get("carpeta:informes")
                      or nuevos.get("carpeta:informes"))

    sheets = G.service("sheets", "v4").spreadsheets()
    hoja = rec.get("registro")
    if not _exists(hoja):
        body = {"properties": {"title": f"Registro maestro · {nombre_org}", "locale": "es_ES", "timeZone": "Europe/Madrid"},
                "sheets": [{"properties": {"title": t, "gridProperties": {"frozenRowCount": 1}}} for t in REGISTRO]}
        hoja = sheets.create(body=body, fields="spreadsheetId").execute()["spreadsheetId"]
        sheets.values().batchUpdate(spreadsheetId=hoja, body={"valueInputOption": "RAW", "data": [
            {"range": f"{quote_tab(t)}!A1", "values": [cols]} for t, cols in REGISTRO.items()]}).execute()
        meta = sheets.get(spreadsheetId=hoja, fields="sheets.properties").execute()
        fmt = [{"repeatCell": {"range": {"sheetId": s["properties"]["sheetId"], "startRowIndex": 0, "endRowIndex": 1},
                               "cell": {"userEnteredFormat": {"textFormat": {"bold": True},
                                                              "backgroundColor": {"red": 0.91, "green": 0.93, "blue": 0.96}}},
                               "fields": "userEnteredFormat(textFormat,backgroundColor)"}} for s in meta["sheets"]]
        sheets.batchUpdate(spreadsheetId=hoja, body={"requests": fmt}).execute()
        f = _drive().get(fileId=hoja, fields="parents").execute()
        _drive().update(fileId=hoja, addParents=raiz, removeParents=",".join(f.get("parents", []))).execute()
        nuevos["registro"] = hoja
        print("✔ Registro maestro creado")
        if demo:
            filas = D.filas_registro()
            data = []
            for tab, registros in filas.items():
                cols = REGISTRO[tab]
                data.append({"range": f"{quote_tab(tab)}!A2",
                             "values": [[r.get(c, "") for c in cols] for r in registros]})
            sheets.values().batchUpdate(spreadsheetId=hoja, body={"valueInputOption": "USER_ENTERED", "data": data}).execute()
            print(f"✔ Datos de demostración: {sum(len(v) for v in filas.values())} filas")

    docs = G.service("docs", "v1").documents()
    carpeta_pl = nuevos.get("carpeta:plantillas") or rec.get("carpeta:plantillas")
    for alias, (titulo, texto) in PLANTILLAS.items():
        key = f"plantilla:{alias}"
        if _exists(rec.get(key)):
            continue
        did = docs.create(body={"title": titulo}).execute()["documentId"]
        docs.batchUpdate(documentId=did, body={"requests": markdown_requests(texto)}).execute()
        f = _drive().get(fileId=did, fields="parents").execute()
        _drive().update(fileId=did, addParents=carpeta_pl, removeParents=",".join(f.get("parents", []))).execute()
        nuevos[key] = did
        print(f"✔ Plantilla {alias}")

    nuevos = {k: v for k, v in nuevos.items() if v}
    if nuevos:
        G.save_recursos(nuevos)
    return G.load_recursos()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--nombre", default="Administración de Fincas")
    ap.add_argument("--demo", action="store_true", help="rellena el registro con la cartera de demostración")
    args = ap.parse_args()
    try:
        rec = preparar(args.nombre, args.demo)
    except G.GoogleNoAutorizado as exc:
        sys.exit(str(exc))
    print("\nAlias disponibles para los agentes:")
    for k, v in sorted(rec.items()):
        print(f"  {k:<30} {v}")
    print(f"\nRegistro: https://docs.google.com/spreadsheets/d/{rec.get('registro')}")


if __name__ == "__main__":
    main()
