#!/usr/bin/env python3
"""Prepara Subacuático: hoja BacklogSubacuatico en Google Sheets y carpetas de datos.

    python servers/subacuatico_preparar.py [--demo] [--hoja ID_O_URL]

- Busca en Drive la hoja «BacklogSubacuatico»; si no existe la crea. Con --hoja usa esa.
- Garantiza las pestañas y columnas de KB-BACKLOG (añade las que falten; no borra nada) y la
  validación del Estado. Guarda el alias «backlog» en recursos.json.
- Crea datos/subacuatico/{piezas,credenciales,afiliados/informes,marca,musica,trabajos,colas}
  y afiliados/programas.yaml con los programas de referencia.
Idempotente.
"""
from __future__ import annotations

import argparse
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from shared import google_client as G  # noqa: E402
from shared import subacuatico as S  # noqa: E402
from servers.sheets_server import col_letter, quote_tab  # noqa: E402

NOMBRE = "BacklogSubacuatico"

# Debe coincidir con KB-BACKLOG del paquete paquetes/subacuatico-afiliados.
PESTANAS: dict[str, list[str]] = {
    "Backlog": ["ID", "Fecha alta", "Estado", "Prioridad", "Tema", "Título propuesto", "Tipo de pieza", "Categoría",
                "Palabra clave principal", "Intención de búsqueda", "Afiliación", "Programas y productos", "Compromiso de marca",
                "Fuente / insight", "Notas del Director Creativo", "Fecha publicación", "Hora", "Canales", "Responsable actual",
                "Carpeta", "ID WordPress", "URL borrador", "ID YouTube", "ID Short", "ID Instagram", "ID TikTok",
                "Observaciones de revisión", "Nº devoluciones", "URL publicada", "Última actualización"],
    "Calendario": ["ID emisión", "ID pieza", "Canal", "Formato", "Fecha", "Hora", "Estado", "ID externo / cola", "URL", "Notas"],
    "Compromisos": ["ID", "Fecha entrada", "Marca", "Tipo", "Descripción", "Entregables", "Canales", "Fecha límite", "Importe (€)",
                    "Divulgación exigida", "Estado", "Aprobado por", "Hilo Gmail", "Piezas"],
    "Métricas": ["Fecha", "ID pieza", "Canal", "ID externo", "URL", "Vistas", "Usuarios", "Tiempo medio (s)", "CTR %", "Me gusta",
                 "Comentarios", "Compartidos", "Guardados", "Seguidores", "Clics afiliado", "Comisión (€)", "Fuente"],
    "Conclusiones": ["Fecha", "Hallazgo", "Evidencia", "Recomendación", "Para", "Estado"],
    "Radar": ["Fecha", "Tema", "Señal", "Fuente", "URL", "Potencial afiliado", "Decisión"],
}
ESTADOS = ["Borrador", "Pendiente", "Planificado", "Pendiente de Revisión", "Devuelto", "Revisado", "Publicado", "Descartado"]


def _sheets():
    return G.service("sheets", "v4").spreadsheets()


def _buscar() -> str | None:
    r = G.service("drive", "v3").files().list(
        q=f"name='{NOMBRE}' and mimeType='application/vnd.google-apps.spreadsheet' and trashed=false",
        fields="files(id,name)", pageSize=5).execute()
    files = r.get("files", [])
    return files[0]["id"] if files else None


def asegurar_hoja(hoja: str | None) -> str:
    sid = G.resolve_id(hoja) if hoja else (G.load_recursos().get("backlog") or _buscar())
    if not sid:
        body = {"properties": {"title": NOMBRE, "locale": "es_ES", "timeZone": "Europe/Madrid"},
                "sheets": [{"properties": {"title": t, "gridProperties": {"frozenRowCount": 1}}} for t in PESTANAS]}
        sid = _sheets().create(body=body, fields="spreadsheetId").execute()["spreadsheetId"]
        print(f"✔ Hoja {NOMBRE} creada")
    else:
        print(f"✔ Hoja {NOMBRE} encontrada ({sid})")
    meta = _sheets().get(spreadsheetId=sid, fields="sheets.properties").execute()
    existentes = {s["properties"]["title"]: s["properties"]["sheetId"] for s in meta["sheets"]}
    nuevas = [t for t in PESTANAS if t not in existentes]
    if nuevas:
        r = _sheets().batchUpdate(spreadsheetId=sid, body={"requests": [
            {"addSheet": {"properties": {"title": t, "gridProperties": {"frozenRowCount": 1}}}} for t in nuevas]}).execute()
        for rep in r.get("replies", []):
            p = rep["addSheet"]["properties"]
            existentes[p["title"]] = p["sheetId"]
        print(f"✔ Pestañas añadidas: {', '.join(nuevas)}")
    data, fmt = [], []
    for t, cols in PESTANAS.items():
        cab = _sheets().values().get(spreadsheetId=sid, range=f"{quote_tab(t)}!1:1").execute().get("values", [[]])
        cab = cab[0] if cab else []
        faltan = [c for c in cols if c not in cab]
        if faltan:
            data.append({"range": f"{quote_tab(t)}!{col_letter(len(cab))}1", "values": [faltan]})
            print(f"✔ {t}: columnas añadidas {faltan}")
        fmt.append({"repeatCell": {"range": {"sheetId": existentes[t], "startRowIndex": 0, "endRowIndex": 1},
                                   "cell": {"userEnteredFormat": {"textFormat": {"bold": True},
                                                                  "backgroundColor": {"red": 0.85, "green": 0.93, "blue": 0.97}}},
                                   "fields": "userEnteredFormat(textFormat,backgroundColor)"}})
    if data:
        _sheets().values().batchUpdate(spreadsheetId=sid, body={"valueInputOption": "RAW", "data": data}).execute()
    cab = _sheets().values().get(spreadsheetId=sid, range=f"{quote_tab('Backlog')}!1:1").execute()["values"][0]
    col_estado = cab.index("Estado")
    fmt.append({"setDataValidation": {"range": {"sheetId": existentes["Backlog"], "startRowIndex": 1, "startColumnIndex": col_estado,
                                                "endColumnIndex": col_estado + 1},
                                      "rule": {"condition": {"type": "ONE_OF_LIST", "values": [{"userEnteredValue": e} for e in ESTADOS]},
                                               "strict": True, "showCustomUi": True}}})
    _sheets().batchUpdate(spreadsheetId=sid, body={"requests": fmt}).execute()
    G.save_recursos({"backlog": sid})
    return sid


def demo(sid: str) -> None:
    filas = _sheets().values().get(spreadsheetId=sid, range=f"{quote_tab('Backlog')}!A2:A").execute().get("values", [])
    if filas:
        print("· El backlog ya tiene filas: no se añade la demostración")
        return
    hoy = date.today()
    temas = [
        ("Mejores ordenadores de buceo para principiantes", "comparativa", "Equipo", "mejor ordenador de buceo", "Sí", "Alta"),
        ("Bucear en el Mar Rojo en crucero: guía por rutas y temporada", "guia_destino", "Destinos", "crucero buceo mar rojo", "Sí", "Alta"),
        ("Cómo elegir máscara de buceo si usas gafas graduadas", "guia_compra", "Equipo", "mascara de buceo graduada", "Sí", "Media"),
        ("Tiburón ballena: dónde y cuándo verlo con respeto", "especie", "Vida marina", "donde ver tiburon ballena", "Sí", "Media"),
        ("Errores de flotabilidad más comunes y cómo corregirlos", "tecnica", "Formación", "flotabilidad buceo", "No", "Media"),
    ]
    vals = []
    for i, (t, tipo, cat, kw, af, prio) in enumerate(temas, 1):
        vals.append([f"SUB-{hoy.year}-{i:04d}", hoy.isoformat(), "Pendiente" if i < 4 else "Borrador", prio, t, t, tipo, cat, kw,
                     "comercial" if af == "Sí" else "informacional", af, "", "", "Demostración", "", (hoy + timedelta(days=2 + i)).isoformat()])
    _sheets().values().append(spreadsheetId=sid, range=f"{quote_tab('Backlog')}!A1", valueInputOption="USER_ENTERED",
                              insertDataOption="INSERT_ROWS", body={"values": vals}).execute()
    print(f"✔ Demostración: {len(vals)} ideas en el backlog")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--hoja", default="")
    a = ap.parse_args()
    base = S.base_dir()
    for d in ("piezas", "credenciales", "afiliados/informes", "marca", "musica", "trabajos", "colas"):
        (base / d).mkdir(parents=True, exist_ok=True)
    from servers import afiliados_server as AF

    AF.programas()
    print(f"✔ Carpetas de datos en {base} y afiliados/programas.yaml")
    sid = asegurar_hoja(a.hoja or None)
    if a.demo:
        demo(sid)
    print(f"✔ Alias «backlog» → https://docs.google.com/spreadsheets/d/{sid}")


if __name__ == "__main__":
    main()
