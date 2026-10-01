"""Lógica del conector ContaPlus (Sage ContaPlus clásico / Élite).

Lectura: los ficheros de datos de cada empresa (SUBCTA.DBF = subcuentas, DIARIO.DBF = apuntes),
en una carpeta compartida montada en solo lectura. En un despacho de administración de fincas
cada comunidad de propietarios suele ser una empresa de ContaPlus.

Escritura: CWP nunca toca los .DBF. Genera lotes de asientos en el formato de enlace de
ContaPlus (fichero ASCII de ancho fijo SUENLACE.DAT) en ``enlace/<empresa>/pendientes/<lote>/``;
una persona los revisa y los importa desde ContaPlus. Tras importarlos, mueve la carpeta del
lote a ``enlace/<empresa>/importados/``.

Configuración (variables de entorno):
  CONTAPLUS_DIR          raíz (por defecto /data/contaplus)
  CONTAPLUS_EMPRESAS_DIR carpeta con una subcarpeta por empresa (por defecto $CONTAPLUS_DIR/empresas)
  CONTAPLUS_ENLACE_DIR   salida de lotes (por defecto $CONTAPLUS_DIR/enlace)
  CONTAPLUS_EMPRESAS_JSON  opcional: {"001": {"nombre": "...", "ruta": "...", "comunidad": "CP-001"}}
  CONTAPLUS_DIGITOS      longitud de subcuenta (por defecto 8)
  CONTAPLUS_ENLACE_PTA   1 = copiar también el importe en los campos de pesetas (versiones antiguas)
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import unicodedata
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any

from shared.dbf import iter_records

CENT = Decimal("0.01")

# Diseño de registro del fichero de enlace (XDiario / SUENLACE.DAT). Posiciones 1-based.
# (campo, inicio, longitud, tipo)  tipo: N numérico (alineado a la derecha), C carácter, D fecha AAAAMMDD
SUENLACE_LAYOUT: list[tuple[str, int, int, str]] = [
    ("ASIEN", 1, 6, "N"),
    ("FECHA", 7, 8, "D"),
    ("SUBCTA", 15, 12, "C"),
    ("CONTRA", 27, 12, "C"),
    ("PTADEBE", 39, 16, "M"),
    ("CONCEPTO", 55, 25, "C"),
    ("PTAHABER", 80, 16, "M"),
    ("FACTURA", 96, 8, "N"),
    ("BASEIMPO", 104, 16, "M"),
    ("IVA", 120, 5, "P"),
    ("RECEQUIV", 125, 5, "P"),
    ("DOCUMENTO", 130, 10, "C"),
    ("DEPARTA", 140, 3, "C"),
    ("CLAVE", 143, 6, "C"),
    ("ESTADO", 149, 1, "C"),
    ("NCASADO", 150, 6, "N"),
    ("TCASADO", 156, 1, "N"),
    ("TRANS", 157, 6, "N"),
    ("CAMBIO", 163, 16, "M"),
    ("DEBEME", 179, 16, "M"),
    ("HABERME", 195, 16, "M"),
    ("AUXILIAR", 211, 1, "C"),
    ("SERIE", 212, 1, "C"),
    ("SUCURSAL", 213, 4, "C"),
    ("CODDIVISA", 217, 5, "C"),
    ("IMPAUXME", 222, 16, "M"),
    ("MONEDAUSO", 238, 1, "C"),
    ("EURODEBE", 239, 16, "M"),
    ("EUROHABER", 255, 16, "M"),
    ("BASEEURO", 271, 16, "M"),
    ("NOCONV", 287, 1, "C"),
    ("NUMEROINV", 288, 10, "C"),
]
SUENLACE_LONGITUD = 297


class ContaPlusError(ValueError):
    pass


# ─────────────────────────── configuración y empresas ───────────────────────────


def base_dir() -> Path:
    """Raíz de datos: por empresa en la plataforma (tenants/<slug>) o la del volumen."""
    from shared import tenant_ctx

    root = Path(os.getenv("CONTAPLUS_DIR", "/data/contaplus"))
    slug = tenant_ctx.tenant_slug()
    return root / "tenants" / slug if slug else root


def empresas_dir() -> Path:
    from shared import tenant_ctx

    if tenant_ctx.tenant_slug():
        return base_dir() / "empresas"
    return Path(os.getenv("CONTAPLUS_EMPRESAS_DIR", str(base_dir() / "empresas")))


def enlace_dir() -> Path:
    from shared import tenant_ctx

    if tenant_ctx.tenant_slug():
        return base_dir() / "enlace"
    return Path(os.getenv("CONTAPLUS_ENLACE_DIR", str(base_dir() / "enlace")))


def digitos() -> int:
    return int(os.getenv("CONTAPLUS_DIGITOS", "8"))


def _find_file(folder: Path, name: str) -> Path | None:
    for p in folder.iterdir() if folder.exists() else []:
        if p.is_file() and p.name.lower() == name.lower():
            return p
    return None


def _empresas_json() -> dict[str, dict[str, Any]]:
    from shared import tenant_ctx

    raw = "" if tenant_ctx.tenant_slug() else os.getenv("CONTAPLUS_EMPRESAS_JSON", "").strip()
    candidates = [Path(raw)] if raw and not raw.startswith("{") else [base_dir() / "empresas.json"]
    if raw.startswith("{"):
        return json.loads(raw)
    for c in candidates:
        if c.exists():
            return json.loads(c.read_text(encoding="utf-8"))
    return {}


@dataclass
class Empresa:
    codigo: str
    nombre: str
    ruta: Path
    comunidad: str | None = None

    def subcta(self) -> Path:
        p = _find_file(self.ruta, "SUBCTA.DBF")
        if not p:
            raise ContaPlusError(f"La empresa {self.codigo} no tiene SUBCTA.DBF en {self.ruta}")
        return p

    def diario(self) -> Path | None:
        return _find_file(self.ruta, "DIARIO.DBF")


def listar_empresas() -> list[Empresa]:
    meta = _empresas_json()
    found: dict[str, Empresa] = {}
    root = empresas_dir()
    if root.exists():
        for sub in sorted(root.rglob("*")):
            if sub.is_dir() and len(sub.relative_to(root).parts) <= 3 and _find_file(sub, "SUBCTA.DBF"):
                code = sub.name
                m = meta.get(code, {})
                found[code] = Empresa(code, m.get("nombre") or code, sub, m.get("comunidad"))
    from shared import tenant_ctx

    aislada = bool(tenant_ctx.tenant_slug())
    for code, m in meta.items():
        if aislada and m.get("ruta"):
            continue  # en la plataforma cada empresa solo ve su carpeta
        if code not in found and m.get("ruta") and Path(m["ruta"]).exists():
            found[code] = Empresa(code, m.get("nombre") or code, Path(m["ruta"]), m.get("comunidad"))
    return list(found.values())


def empresa(ref: str) -> Empresa:
    ref = (ref or "").strip()
    emps = listar_empresas()
    if not emps:
        raise ContaPlusError(f"No hay empresas de ContaPlus en {empresas_dir()} (¿carpeta montada?).")
    for e in emps:
        if ref.lower() in (e.codigo.lower(), (e.comunidad or "").lower(), e.nombre.lower()):
            return e
    disponibles = ", ".join(f"{e.codigo} ({e.comunidad or e.nombre})" for e in emps)
    raise ContaPlusError(f"Empresa «{ref}» no encontrada. Disponibles: {disponibles}")


# ─────────────────────────── lectura ───────────────────────────


def _money(v: Any) -> Decimal:
    return Decimal(str(v or 0)).quantize(CENT, rounding=ROUND_HALF_UP)


def subcuentas(emp: Empresa) -> dict[str, dict[str, Any]]:
    res = {}
    for r in iter_records(emp.subcta()):
        cod = str(r.get("COD", "")).strip()
        if cod:
            res[cod] = {"subcuenta": cod, "titulo": r.get("TITULO", ""), "nif": r.get("NIF", "") or None}
    return res


def apuntes(emp: Empresa) -> list[dict[str, Any]]:
    p = emp.diario()
    if not p:
        return []
    out = []
    for r in iter_records(p):
        euro = "EURODEBE" in r or "EUROHABER" in r
        debe = _money(r.get("EURODEBE")) if euro else _money(r.get("PTADEBE"))
        haber = _money(r.get("EUROHABER")) if euro else _money(r.get("PTAHABER"))
        if euro and debe == 0 and haber == 0:
            debe, haber = _money(r.get("PTADEBE")), _money(r.get("PTAHABER"))
        out.append({
            "asiento": int(r.get("ASIEN") or 0), "fecha": r.get("FECHA"), "subcuenta": str(r.get("SUBCTA", "")).strip(),
            "contrapartida": str(r.get("CONTRA", "")).strip() or None, "concepto": r.get("CONCEPTO", ""),
            "documento": str(r.get("DOCUMENTO", "")).strip() or None, "debe": debe, "haber": haber,
        })
    out.sort(key=lambda a: (a["fecha"] or dt.date.min, a["asiento"]))
    return out


def parse_fecha(s: str | None, campo: str = "fecha") -> dt.date | None:
    if not s:
        return None
    s = str(s).strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%Y%m%d", "%d-%m-%Y"):
        try:
            return dt.datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    raise ContaPlusError(f"{campo} «{s}» no es una fecha (usa AAAA-MM-DD).")


def _in_range(a: dict[str, Any], desde: dt.date | None, hasta: dt.date | None) -> bool:
    f = a["fecha"]
    return (not desde or (f and f >= desde)) and (not hasta or (f and f <= hasta))


def saldos(emp: Empresa, prefijo: str = "", hasta: dt.date | None = None) -> list[dict[str, Any]]:
    subs = subcuentas(emp)
    tot: dict[str, list[Decimal]] = {}
    for a in apuntes(emp):
        if prefijo and not a["subcuenta"].startswith(prefijo):
            continue
        if hasta and a["fecha"] and a["fecha"] > hasta:
            continue
        t = tot.setdefault(a["subcuenta"], [Decimal(0), Decimal(0)])
        t[0] += a["debe"]
        t[1] += a["haber"]
    res = []
    for cod in sorted(set(tot) | {c for c in subs if c.startswith(prefijo or "")}):
        d, h = tot.get(cod, [Decimal(0), Decimal(0)])
        res.append({"subcuenta": cod, "titulo": subs.get(cod, {}).get("titulo", "(no existe en SUBCTA)"),
                    "debe": d, "haber": h, "saldo": d - h})
    return res


def mayor(emp: Empresa, subcuenta: str, desde: dt.date | None = None, hasta: dt.date | None = None) -> dict[str, Any]:
    subs = subcuentas(emp)
    if subcuenta not in subs:
        raise ContaPlusError(f"La subcuenta {subcuenta} no existe en la empresa {emp.codigo}.")
    saldo = Decimal(0)
    inicial = Decimal(0)
    movs = []
    for a in apuntes(emp):
        if a["subcuenta"] != subcuenta:
            continue
        if desde and a["fecha"] and a["fecha"] < desde:
            inicial += a["debe"] - a["haber"]
            continue
        if hasta and a["fecha"] and a["fecha"] > hasta:
            continue
        saldo_prev = inicial if not movs else movs[-1]["saldo"]
        movs.append({**a, "saldo": saldo_prev + a["debe"] - a["haber"]})
    saldo = movs[-1]["saldo"] if movs else inicial
    return {"subcuenta": subcuenta, "titulo": subs[subcuenta]["titulo"], "saldo_inicial": inicial,
            "movimientos": movs, "saldo_final": saldo}


def buscar_apuntes(emp: Empresa, texto: str = "", importe: Decimal | None = None,
                   desde: dt.date | None = None, hasta: dt.date | None = None) -> list[dict[str, Any]]:
    t = _fold(texto)
    res = []
    for a in apuntes(emp):
        if not _in_range(a, desde, hasta):
            continue
        if t and t not in _fold(f"{a['concepto']} {a['documento'] or ''} {a['subcuenta']}"):
            continue
        if importe is not None and _money(importe) not in (a["debe"], a["haber"]):
            continue
        res.append(a)
    return res


def deudores(emp: Empresa, prefijo: str = "430", minimo: Decimal = Decimal("0.01"),
             hoy: dt.date | None = None) -> list[dict[str, Any]]:
    """Saldo deudor por propietario y antigüedad de la deuda (cargos pendientes, cobros aplicados FIFO)."""
    hoy = hoy or dt.date.today()
    subs = subcuentas(emp)
    por: dict[str, list[dict[str, Any]]] = {}
    for a in apuntes(emp):
        if a["subcuenta"].startswith(prefijo):
            por.setdefault(a["subcuenta"], []).append(a)
    res = []
    for cod, movs in por.items():
        cargos = [[m["fecha"], m["debe"], m["concepto"]] for m in movs if m["debe"] > 0]
        abonos = sum((m["haber"] for m in movs), Decimal(0))
        for c in cargos:
            aplica = min(c[1], abonos)
            c[1] -= aplica
            abonos -= aplica
        pendientes = [c for c in cargos if c[1] > 0]
        saldo = sum((m["debe"] - m["haber"] for m in movs), Decimal(0))
        if saldo < minimo:
            continue
        mas_antiguo = min((c[0] for c in pendientes if c[0]), default=None)
        res.append({"subcuenta": cod, "titular": subs.get(cod, {}).get("titulo", ""), "deuda": saldo,
                    "recibos_pendientes": len(pendientes),
                    "cargo_mas_antiguo": mas_antiguo,
                    "antiguedad_dias": (hoy - mas_antiguo).days if mas_antiguo else None,
                    "detalle": [{"fecha": c[0], "pendiente": c[1], "concepto": c[2]} for c in pendientes][:24]})
    res.sort(key=lambda r: r["deuda"], reverse=True)
    return res


# ─────────────────────────── asientos y fichero de enlace ───────────────────────────


def _fold(s: Any) -> str:
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode()
    return " ".join(s.lower().split())


def _ascii(s: Any) -> str:
    s = str(s or "").replace("º", "o").replace("ª", "a").replace("€", "EUR")
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()


def normalizar_asientos(emp: Empresa, asientos: Any) -> tuple[list[dict[str, Any]], list[str], list[str]]:
    """Valida y normaliza. Devuelve (asientos, errores, avisos). No escribe nada."""
    if isinstance(asientos, str):
        try:
            asientos = json.loads(asientos)
        except json.JSONDecodeError as exc:
            return [], [f"asientos_json no es JSON válido: {exc}"], []
    if isinstance(asientos, dict):
        asientos = [asientos]
    if not isinstance(asientos, list) or not asientos:
        return [], ["Se necesita una lista de asientos."], []
    subs = subcuentas(emp)
    fechas_diario = [a["fecha"] for a in apuntes(emp) if a["fecha"]]
    ejercicios = {f.year for f in fechas_diario}
    errores: list[str] = []
    avisos: list[str] = []
    out = []
    for i, a in enumerate(asientos, start=1):
        tag = f"Asiento {i}"
        if not isinstance(a, dict):
            errores.append(f"{tag}: debe ser un objeto")
            continue
        try:
            fecha = parse_fecha(a.get("fecha"), f"{tag}.fecha")
        except ContaPlusError as exc:
            errores.append(str(exc))
            continue
        if not fecha:
            errores.append(f"{tag}: falta la fecha")
            continue
        if ejercicios and fecha.year not in ejercicios:
            avisos.append(f"{tag}: fecha {fecha} fuera de los ejercicios con datos en la empresa ({sorted(ejercicios)}).")
        concepto_gen = str(a.get("concepto") or "").strip()
        documento = _ascii(a.get("documento") or "").strip()
        if len(documento) > 10:
            avisos.append(f"{tag}: documento «{documento}» recortado a 10 caracteres.")
            documento = documento[:10]
        lineas = a.get("apuntes") or []
        if len(lineas) < 2:
            errores.append(f"{tag}: necesita al menos 2 apuntes")
            continue
        norm = []
        td = th = Decimal(0)
        for j, l in enumerate(lineas, start=1):
            ltag = f"{tag}, apunte {j}"
            sc = re.sub(r"\D", "", str(l.get("subcuenta", "")))
            if len(sc) != digitos():
                errores.append(f"{ltag}: subcuenta «{l.get('subcuenta')}» debe tener {digitos()} dígitos")
                continue
            if sc not in subs:
                errores.append(f"{ltag}: la subcuenta {sc} no existe en la empresa {emp.codigo} (dala de alta en ContaPlus)")
            try:
                d = _money(l.get("debe") or 0)
                h = _money(l.get("haber") or 0)
            except Exception:  # noqa: BLE001
                errores.append(f"{ltag}: importe no numérico")
                continue
            if d < 0 or h < 0:
                errores.append(f"{ltag}: importes negativos no permitidos (usa el lado contrario)")
            if (d > 0) == (h > 0):
                errores.append(f"{ltag}: indica importe en debe O en haber (uno y solo uno)")
            concepto = _ascii(l.get("concepto") or concepto_gen).strip()
            if not concepto:
                errores.append(f"{ltag}: falta el concepto")
            if len(concepto) > 25:
                avisos.append(f"{ltag}: concepto recortado a 25 caracteres: «{concepto[:25]}»")
                concepto = concepto[:25]
            td += d
            th += h
            norm.append({"subcuenta": sc, "debe": d, "haber": h, "concepto": concepto,
                         "contrapartida": re.sub(r"\D", "", str(l.get("contrapartida") or "")) or None,
                         "titulo": subs.get(sc, {}).get("titulo")})
        if td != th:
            errores.append(f"{tag}: descuadrado (debe {td} ≠ haber {th})")
        if len(norm) == 2:
            for k in (0, 1):
                norm[k]["contrapartida"] = norm[k]["contrapartida"] or norm[1 - k]["subcuenta"]
        out.append({"fecha": fecha, "documento": documento or None, "concepto": _ascii(concepto_gen)[:25],
                    "apuntes": norm, "total": td})
    return out, errores, avisos


def _fmt(tipo: str, longitud: int, valor: Any) -> str:
    if tipo == "C":
        return _ascii(valor or "")[:longitud].ljust(longitud)
    if tipo == "N":
        return ("" if valor in (None, "") else str(int(valor))).rjust(longitud)[-longitud:]
    if tipo == "M":
        return f"{_money(valor):.2f}".rjust(longitud)
    if tipo == "P":
        return f"{Decimal(str(valor or 0)):.2f}".rjust(longitud)
    if tipo == "D":
        return valor.strftime("%Y%m%d") if valor else " " * longitud
    raise ValueError(tipo)


def suenlace_line(campos: dict[str, Any]) -> str:
    buf = [" "] * SUENLACE_LONGITUD
    for name, start, length, tipo in SUENLACE_LAYOUT:
        val = campos.get(name)
        if val is None and tipo in ("M", "P"):
            val = 0
        s = _fmt(tipo, length, val)
        assert len(s) == length, (name, s)
        buf[start - 1: start - 1 + length] = list(s)
    return "".join(buf)


def suenlace_lines(asientos: list[dict[str, Any]], primer_asiento: int) -> list[str]:
    duplicar_pta = os.getenv("CONTAPLUS_ENLACE_PTA", "0") == "1"
    lines = []
    for k, a in enumerate(asientos):
        num = primer_asiento + k
        for ap in a["apuntes"]:
            campos = {
                "ASIEN": num, "FECHA": a["fecha"], "SUBCTA": ap["subcuenta"], "CONTRA": ap["contrapartida"] or "",
                "CONCEPTO": ap["concepto"], "DOCUMENTO": a["documento"] or "", "MONEDAUSO": "2",
                "EURODEBE": ap["debe"], "EUROHABER": ap["haber"],
                "PTADEBE": ap["debe"] if duplicar_pta else 0, "PTAHABER": ap["haber"] if duplicar_pta else 0,
            }
            lines.append(suenlace_line(campos))
    return lines


def _lotes_dir(emp: Empresa) -> Path:
    return enlace_dir() / emp.codigo


def siguiente_asiento(emp: Empresa) -> int:
    n = max((a["asiento"] for a in apuntes(emp)), default=0)
    pend = _lotes_dir(emp) / "pendientes"
    if pend.exists():
        for meta in pend.glob("*/lote.json"):
            try:
                n = max(n, int(json.loads(meta.read_text(encoding="utf-8")).get("ultimo_asiento") or 0))
            except (ValueError, json.JSONDecodeError):
                pass
    return n + 1


def preparar_lote(emp: Empresa, asientos: Any, lote: str = "", origen: str = "") -> dict[str, Any]:
    norm, errores, avisos = normalizar_asientos(emp, asientos)
    if errores:
        return {"ok": False, "errores": errores, "avisos": avisos}
    primero = siguiente_asiento(emp)
    lines = suenlace_lines(norm, primero)
    marca = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    nombre = re.sub(r"[^A-Za-z0-9_-]+", "-", _ascii(lote or "lote")).strip("-")[:40] or "lote"
    carpeta = _lotes_dir(emp) / "pendientes" / f"{marca}-{nombre}"
    carpeta.mkdir(parents=True, exist_ok=False)
    data = ("\r\n".join(lines) + "\r\n").encode("ascii")
    (carpeta / "SUENLACE.DAT").write_bytes(data)
    meta = {
        "empresa": emp.codigo, "comunidad": emp.comunidad, "lote": nombre, "creado": marca, "origen": origen or None,
        "primer_asiento": primero, "ultimo_asiento": primero + len(norm) - 1, "asientos": len(norm),
        "apuntes": len(lines), "total": str(sum((a["total"] for a in norm), Decimal(0))),
        "sha256": hashlib.sha256(data).hexdigest(), "estado": "pendiente de importar",
        "detalle": [{"asiento": primero + i, "fecha": a["fecha"].isoformat(), "documento": a["documento"],
                     "apuntes": [{k: str(v) if isinstance(v, Decimal) else v for k, v in ap.items()} for ap in a["apuntes"]]}
                    for i, a in enumerate(norm)],
    }
    (carpeta / "lote.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    resumen = "\n".join(
        f"{d['asiento']:>6} {d['fecha']} {ap['subcuenta']} {ap['concepto']:<25} D {ap['debe']:>10} H {ap['haber']:>10}"
        for d in meta["detalle"] for ap in d["apuntes"])
    (carpeta / "LEEME.txt").write_text(
        f"Lote {nombre} · empresa {emp.codigo} ({emp.nombre})\n"
        f"Asientos {meta['primer_asiento']}–{meta['ultimo_asiento']} · {meta['apuntes']} apuntes · total {meta['total']} EUR\n\n"
        "1. Revisa los apuntes de abajo.\n"
        "2. En ContaPlus, abre la empresa y usa la importación de asientos desde fichero de enlace (SUENLACE.DAT).\n"
        "3. Comprueba el diario y mueve esta carpeta a ../../importados/.\n\n" + resumen + "\n",
        encoding="utf-8")
    return {"ok": True, "avisos": avisos, "carpeta": str(carpeta.relative_to(enlace_dir())), **{
        k: meta[k] for k in ("empresa", "comunidad", "lote", "primer_asiento", "ultimo_asiento", "asientos",
                              "apuntes", "total", "sha256", "estado")}}


def listar_lotes(emp: Empresa | None = None) -> list[dict[str, Any]]:
    res = []
    root = enlace_dir()
    codes = [emp.codigo] if emp else ([p.name for p in root.iterdir() if p.is_dir()] if root.exists() else [])
    for code in sorted(codes):
        for estado in ("pendientes", "importados"):
            for meta in sorted((root / code / estado).glob("*/lote.json")):
                m = json.loads(meta.read_text(encoding="utf-8"))
                res.append({"empresa": code, "estado": estado, "carpeta": str(meta.parent.relative_to(root)),
                            **{k: m.get(k) for k in ("lote", "creado", "primer_asiento", "ultimo_asiento", "asientos", "total")}})
    return res
