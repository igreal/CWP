"""MCP-PBC · herramientas de dominio para la gestión subcontratada de PBC/FT.

Dominio: prevención de blanqueo de capitales y financiación del terrorismo (Ley 10/2010,
RD 304/2014, guías SEPBLAC). Herramientas:

- pbc_scoring_riesgo: valora un interviniente/operación con la matriz EBR del área.
- pbc_cribar_listas: cruza un nombre contra las listas (CSV/XLSX) de /data/pbc/listas.
- pbc_registro: registro y estadísticas de operaciones analizadas (/data/pbc/registro.jsonl).
- pbc_checklist_documentacion: documentación exigible por tipo de cliente y nivel de riesgo.
- pbc_tipologias: señales/indicios de BC/FT por línea de negocio.
- pbc_medio_pago: comprueba si un medio de pago es admitido por la política interna.

Las matrices viven en /data/pbc (se pueden sobrescribir: matriz_riesgo.json, documentacion.json,
tipologias.json, medios_pago.json); si no hay fichero se usan las incorporadas.
"""
from __future__ import annotations

import csv
import difflib
import io
import json
import os
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

DATA_DIR = Path(os.getenv("PBC_DATA_DIR", "/data/pbc"))
LISTAS_DIR = DATA_DIR / "listas"
REGISTRO = DATA_DIR / "registro.jsonl"

mcp = FastMCP(
    "PBC",
    host=os.getenv("MCP_HOST", "0.0.0.0"),
    port=int(os.getenv("MCP_PBC_PORT", "8116")),
)


def _json(data: dict) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)


def _norm(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s or "") if unicodedata.category(c) != "Mn").lower().strip()


def _load_override(nombre: str, defecto: Any) -> Any:
    f = DATA_DIR / nombre
    if f.exists():
        try:
            return json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            pass
    return defecto


# ─────────────────────────── matrices de dominio ───────────────────────────
# Matriz EBR: factores con peso; umbrales deciden nivel y medidas de diligencia debida.
MATRIZ_RIESGO_DEFECTO = {
    "factores": {
        "prp": 40,
        "jurisdiccion_alto_riesgo": 30,
        "jurisdiccion_no_equivalente": 30,
        "titular_real_no_identificado": 30,
        "estructura_societaria_compleja": 20,
        "canal_no_presencial": 15,
        "importe_alto": 15,          # >= 300.000 € en REOs o tramo alto de la línea
        "medio_pago_no_ordinario": 20,
        "cliente_no_residente": 10,
        "alerta_listas_previa": 25,
        "sector_riesgo": 10,         # actividades económicas de riesgo (juegos, cripto, comercio metales…)
        "documentacion_incompleta": 15,
    },
    "umbrales": {"alto": 40, "medio": 15},
    "medidas": {
        "alto": "reforzadas + autorización Director y/o Responsable PBC; informar al OCI",
        "medio": "normales + seguimiento reforzado",
        "bajo": "normales (simplificadas si el manual lo permite)",
    },
}

# Documentación exigible (Anexo II del manual): por tipo de cliente y nivel de medidas.
DOCUMENTACION_DEFECTO = {
    "pf": {
        "comun": [
            "Documento oficial de identidad en vigor (DNI/NIE/pasaporte) — copia legible",
            "Datos de identificación: nombre y apellidos, nacionalidad, fecha y lugar de nacimiento",
            "Domicilio y datos de contacto",
            "Actividad profesional o empresarial y origen de los fondos",
            "Declaración de situación de PRP",
        ],
        "si_actua_por_tercero": ["Poder o documento que acredite la representación + identificación del representado"],
        "reforzadas": [
            "Justificación documental del origen de los fondos (nóminas, escrituras, resolución patrimonial…)",
            "Autorización del Director y/o Responsable de PBC",
        ],
    },
    "pj": {
        "comun": [
            "Denominación, forma jurídica, domicilio social, NIF",
            "Escritura de constitución, estatutos y poderes inscritos en el Registro correspondiente",
            "Identificación de administradores/apoderados (mismas medidas que persona física)",
            "Actividad principal (CNAE) y origen de los fondos",
            "Identificación del titular real (>25 % capital o derechos de voto, o control por otros medios — art. 42 C. Comercio)",
            "Declaración de estructura accionarial (formulario propio) o consulta BDTR (Convenio CGN 2018)",
        ],
        "excepciones_titular_real": ["Sociedades cotizadas en mercado regulado con requisitos de información equivalentes"],
        "reforzadas": [
            "Estructura societaria completa documentada hasta la persona física última",
            "Justificación documental del origen de los fondos",
            "Autorización del Director y/o Responsable de PBC",
        ],
    },
    "fideicomiso": {
        "comun": [
            "Identificación del fiduciante, fiduciario(s), beneficiarios y cualquier otra persona física que ejerza control",
            "Documento constitutivo del fideicomiso o instrumento similar (Guía SEPBLAC 3-abr-2019)",
        ],
    },
}

TIPOLOGIAS_DEFECTO = {
    "reos": [
        "Comprador que no visita ni valora el inmueble antes de comprar",
        "Pago por tercero sin relación aparente con el comprador",
        "Precio manifiestamente alejado de mercado sin justificación",
        "Revendición rápida con beneficios anómalos (flipping sin lógica)",
        "Cliente que aporta documentación incoherente o remite desde jurisdicciones de riesgo",
        "Uso de sociedades pantalla o cadenas societarias sin actividad real",
        "Interés excesivo en formalizar con urgencia y sin negociación",
    ],
    "npl": [
        "Deudor que amortiza anticipadamente sin origen de fondos acreditado",
        "Tercero que paga la deuda por el deudor sin relación justificada",
        "Pagos fraccionados desde cuentas de jurisdicciones distintas sin explicación",
    ],
    "alquileres": [
        "Renta anual >= 120.000 € o mensual >= 10.000 € sin demanda de identificación (umbral sujeto obligado)",
        "Inquilino que paga varias mensualidades por adelantado en instrumentos al portador",
        "Arrendatario persona jurídica sin actividad que justifique el inmueble",
    ],
    "excent": [
        "Particular que canaliza fondos de terceros familiares sin acreditar",
        "Reserva/arras pagadas por persona distinta del comprador",
    ],
    "incentivos": [
        "Beneficiario del incentivo distinto de quien realizó la gestión",
        "Solicitud de pago a cuenta o jurisdicción distinta de la habitual del interviniente",
    ],
    "general": [
        "Negativa a identificarse o a aportar la documentación de diligencia debida",
        "Indicios de que el cliente actúa por cuenta de un tercero no identificado",
        "Operaciones repetidas justo por debajo de umbrales (fraccionamiento)",
        "Coincidencia positiva en listas de sanciones, terrorismo o PRP",
        "Cambios inexplicados de domicilio, cuenta o intervinientes a última hora",
    ],
}

MEDIOS_PAGO_DEFECTO = {
    "prohibidos": [
        "efectivo (papel moneda o moneda metálica, nacional o extranjera)",
        "cheques bancarios al portador en cualquier moneda",
        "cualquier medio físico o electrónico concebido como pago al portador",
    ],
    "rechazados": [
        "fondos, entidades o personas residentes en Irán o Corea del Norte, o controladas por ellas",
        "transferencias, cheques o instrumentos desde jurisdicciones no equivalentes, paraísos fiscales o prohibidas",
    ],
    "admitidos": ["cobros/pagos a través de entidades bancarias (transferencia, domiciliación)"],
    "umbrales": {"alquiler_sujeto_pbc": "renta anual >= 120.000 € o mensual >= 10.000 €"},
}


# ─────────────────────────── tools ───────────────────────────
@mcp.tool(name="pbc_scoring_riesgo")
def pbc_scoring_riesgo(factores: str, linea: str = "reos") -> str:
    """Puntúa el riesgo BC/FT de un interviniente u operación con la matriz EBR del área.

    factores: JSON con los factores presentes, p.ej. {"prp": true, "importe_alto": true,
    "canal_no_presencial": true}. Devuelve puntos, nivel (bajo/medio/alto), medidas de
    diligencia debida aplicables y factores reconocidos/no reconocidos.
    """
    try:
        f = json.loads(factores) if isinstance(factores, str) else dict(factores or {})
        matriz = _load_override("matriz_riesgo.json", MATRIZ_RIESGO_DEFECTO)
        pesos, aplicados, desconocidos = matriz["factores"], {}, []
        for k, v in f.items():
            if k in pesos and v:
                aplicados[k] = pesos[k]
            elif v:
                desconocidos.append(k)
        pts = sum(aplicados.values())
        umb = matriz.get("umbrales", {})
        nivel = "alto" if pts >= umb.get("alto", 40) else "medio" if pts >= umb.get("medio", 15) else "bajo"
        return _json({
            "ok": True, "linea": linea, "puntos": pts, "nivel_riesgo": nivel,
            "medidas_dd": matriz.get("medidas", {}).get(nivel),
            "factores_aplicados": aplicados, "factores_no_reconocidos": desconocidos,
            "factores_validos": list(pesos.keys()),
            "aviso": "La matriz orienta; la clasificación final la decide un analista humano.",
        })
    except Exception as exc:
        return _json({"ok": False, "error": str(exc)})


@mcp.tool(name="pbc_cribar_listas")
def pbc_cribar_listas(nombre: str, fecha_nacimiento: str = "", umbral: float = 0.85) -> str:
    """Cruza un nombre contra las listas depositadas en /data/pbc/listas (CSV/XLSX).

    Coincidencia fonética aproximada (difflib) sobre cada entrada; se devuelven las
    coincidencias ordenadas por similitud para su análisis humano (descarte de falsos
    positivos comparando fecha de nacimiento, nacionalidad, tipología de lista…).
    """
    try:
        objetivo = _norm(nombre)
        if not objetivo:
            return _json({"ok": False, "error": "Falta el nombre a cribar."})
        ficheros = sorted(list(LISTAS_DIR.glob("*.csv")) + list(LISTAS_DIR.glob("*.xlsx")))
        if not ficheros:
            return _json({"ok": True, "nombre": nombre, "coincidencias": [],
                          "aviso": "No hay listas en /data/pbc/listas (CSV/XLSX). Deposita las listas de sanciones, terrorismo o PRP."})
        hits = []
        for fich in ficheros:
            filas = _leer_lista(fich)
            for fila in filas:
                sim = difflib.SequenceMatcher(None, objetivo, _norm(fila.get("nombre", ""))).ratio()
                if sim >= umbral:
                    hits.append({"lista": fich.name, "similitud": round(sim, 3), **fila})
        hits.sort(key=lambda h: -h["similitud"])
        return _json({"ok": True, "nombre": nombre, "coincidencias": hits[:50],
                      "listas_consultadas": [f.name for f in ficheros],
                      "aviso": "Toda coincidencia requiere análisis humano antes de descartarla o confirmarla."})
    except Exception as exc:
        return _json({"ok": False, "error": str(exc)})


def _leer_lista(fich: Path) -> list:
    """Lee una lista CSV (col nombre obligatoria) o XLSX (primera hoja)."""
    if fich.suffix == ".xlsx":
        from openpyxl import load_workbook
        wb = load_workbook(fich, read_only=True, data_only=True)
        ws = wb.active
        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            return []
        cab = [_norm(str(c or "")) for c in rows[0]]
        col_n = next((i for i, c in enumerate(cab) if "nombre" in c), 0)
        out = []
        for r in rows[1:]:
            nombre = str(r[col_n] or "").strip()
            if nombre:
                out.append({"nombre": nombre, **{cab[i]: str(r[i] or "") for i in range(len(cab)) if i != col_n and i < len(r)}})
        return out
    out = []
    with open(fich, newline="", encoding="utf-8-sig", errors="replace") as fh:
        for row in csv.DictReader(fh):
            nombre = row.get("nombre") or row.get("Nombre") or next(iter(row.values()), "")
            if nombre and str(nombre).strip():
                out.append({"nombre": str(nombre).strip(), **{k: v for k, v in row.items() if k and v}})
    return out


@mcp.tool(name="pbc_registro")
def pbc_registro(accion: str, operacion: str = "{}", filtros: str = "{}") -> str:
    """Registro de operaciones analizadas por el área (/data/pbc/registro.jsonl).

    accion=anadir: operacion = JSON {linea, producto, interviniente, importe, nivel_riesgo,
    resultado (aceptada|pendiente_documentacion|rechazada), analista, notas}.
    accion=consultar: filtros = JSON opcional {linea, nivel_riesgo, resultado, desde, hasta}.
    accion=estadisticas: agregados para la memoria anual (por línea y nivel de riesgo).
    """
    try:
        if accion == "anadir":
            op = json.loads(operacion) if isinstance(operacion, str) else dict(operacion or {})
            op.setdefault("fecha", datetime.now(timezone.utc).date().isoformat())
            for campo in ("linea", "interviniente", "resultado"):
                if not op.get(campo):
                    return _json({"ok": False, "error": f"Falta el campo obligatorio: {campo}"})
            REGISTRO.parent.mkdir(parents=True, exist_ok=True)
            with open(REGISTRO, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(op, ensure_ascii=False) + "\n")
            return _json({"ok": True, "registrada": op})
        ops = _leer_registro()
        if accion == "consultar":
            f = json.loads(filtros) if isinstance(filtros, str) else dict(filtros or {})
            sel = [o for o in ops if all(_norm(str(o.get(k, ""))) == _norm(str(v)) for k, v in f.items() if v)]
            return _json({"ok": True, "total": len(sel), "operaciones": sel[:200]})
        if accion == "estadisticas":
            agg: dict = {}
            for o in ops:
                lin = o.get("linea", "?")
                a = agg.setdefault(lin, {"operaciones": 0, "importe": 0.0,
                                         "riesgo_alto": 0, "riesgo_medio": 0, "riesgo_bajo": 0,
                                         "aceptada": 0, "pendiente_documentacion": 0, "rechazada": 0})
                a["operaciones"] += 1
                try:
                    a["importe"] += float(str(o.get("importe", 0)).replace(",", ".") or 0)
                except ValueError:
                    pass
                a[f"riesgo_{_norm(str(o.get('nivel_riesgo','bajo')))}"] = a.get(f"riesgo_{_norm(str(o.get('nivel_riesgo','bajo')))}", 0) + 1
                res = _norm(str(o.get("resultado", "")))
                if res in a:
                    a[res] += 1
            return _json({"ok": True, "total": len(ops), "por_linea": agg})
        return _json({"ok": False, "error": f"accion no válida: {accion} (anadir|consultar|estadisticas)"})
    except Exception as exc:
        return _json({"ok": False, "error": str(exc)})


def _leer_registro() -> list:
    if not REGISTRO.exists():
        return []
    return [json.loads(l) for l in REGISTRO.read_text(encoding="utf-8").splitlines() if l.strip()]


@mcp.tool(name="pbc_checklist_documentacion")
def pbc_checklist_documentacion(tipo_cliente: str, nivel_riesgo: str = "bajo", actua_por_tercero: bool = False) -> str:
    """Documentación exigible en diligencia debida por tipo de cliente y nivel de riesgo.

    tipo_cliente: pf | pj | fideicomiso. nivel_riesgo: bajo|medio|alto.
    """
    docs = _load_override("documentacion.json", DOCUMENTACION_DEFECTO)
    tipo = _norm(tipo_cliente)[:12]
    base = docs.get(tipo)
    if not base:
        return _json({"ok": False, "error": f"tipo_cliente no reconocido: {tipo_cliente} (pf|pj|fideicomiso)"})
    req = list(base.get("comun", []))
    if actua_por_tercero:
        req += base.get("si_actua_por_tercero", [])
    if _norm(nivel_riesgo) == "alto":
        req += base.get("reforzadas", [])
    return _json({"ok": True, "tipo_cliente": tipo, "nivel_riesgo": nivel_riesgo,
                  "documentacion": req, "excepciones": base.get("excepciones_titular_real", []),
                  "aviso": "Anexo II del manual: plazos y formas concretas se documentan en el expediente."})


@mcp.tool(name="pbc_tipologias")
def pbc_tipologias(linea: str = "general") -> str:
    """Señales de alerta de BC/FT por línea de negocio (reos|npl|alquileres|excent|incentivos|general)."""
    tip = _load_override("tipologias.json", TIPOLOGIAS_DEFECTO)
    linea_n = _norm(linea)
    sel = tip.get(linea_n)
    if sel is None:
        return _json({"ok": False, "error": f"línea no reconocida: {linea}", "lineas": list(tip.keys())})
    return _json({"ok": True, "linea": linea_n, "tipologias": sel + ([] if linea_n == "general" else tip["general"][:3])})


@mcp.tool(name="pbc_medio_pago")
def pbc_medio_pago(medio: str, origen_fondos: str = "") -> str:
    """Comprueba si un medio de pago es admitido por la política interna (manual §6.3)."""
    reglas = _load_override("medios_pago.json", MEDIOS_PAGO_DEFECTO)
    m, o = _norm(medio), _norm(origen_fondos)
    bloqueado = None
    for p in reglas["prohibidos"]:
        if any(w in m for w in p.split("(")[0].split()):
            bloqueado = ("prohibido", p)
            break
    if not bloqueado:
        for r in reglas["rechazados"]:
            if any(w in o for w in ("iran", "corea del norte", "paraiso fiscal", "no equivalente")):
                bloqueado = ("rechazado", r)
                break
    if bloqueado:
        return _json({"ok": True, "admitido": False, "motivo": bloqueado[1],
                      "aviso": "Abstenerse de ejecutar la operación y comunicar a la UPBC."})
    return _json({"ok": True, "admitido": True, "medios_admitidos": reglas["admitidos"],
                  "aviso": "Verifica además origen de fondos y umbrales: " + reglas["umbrales"].get("alquiler_sujeto_pbc", "")})


if __name__ == "__main__":
    LISTAS_DIR.mkdir(parents=True, exist_ok=True)
    mcp.run(transport="sse")
