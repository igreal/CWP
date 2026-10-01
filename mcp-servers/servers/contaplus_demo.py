#!/usr/bin/env python3
"""Genera la contabilidad de demostración en formato ContaPlus (SUBCTA.DBF + DIARIO.DBF por empresa).

    python servers/contaplus_demo.py [--forzar]

Escribe en $CONTAPLUS_DIR/empresas/<código>/ y crea empresas.json. No sobrescribe empresas
existentes salvo con --forzar. Cuando conectes tu ContaPlus real, sustituye la carpeta
«empresas» por (o monta en su lugar) la carpeta de datos de ContaPlus.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from shared import contaplus as C  # noqa: E402
from shared import demo_fincas as D  # noqa: E402
from shared.dbf import write_dbf  # noqa: E402

SUBCTA_FIELDS = [("COD", "C", 12, 0), ("TITULO", "C", 40, 0), ("NIF", "C", 15, 0), ("DOMICILIO", "C", 35, 0),
                 ("POBLACION", "C", 25, 0), ("PROVINCIA", "C", 20, 0), ("CODPOSTAL", "C", 5, 0)]
DIARIO_FIELDS = [("ASIEN", "N", 6, 0), ("FECHA", "D", 8, 0), ("SUBCTA", "C", 12, 0), ("CONTRA", "C", 12, 0),
                 ("PTADEBE", "N", 16, 2), ("CONCEPTO", "C", 25, 0), ("PTAHABER", "N", 16, 2), ("FACTURA", "N", 8, 0),
                 ("BASEIMPO", "N", 16, 2), ("IVA", "N", 5, 2), ("DOCUMENTO", "C", 10, 0), ("MONEDAUSO", "C", 1, 0),
                 ("EURODEBE", "N", 16, 2), ("EUROHABER", "N", 16, 2)]


def generar(forzar: bool = False) -> list[str]:
    hechos = []
    meta = {}
    for c in D.COMUNIDADES:
        carpeta = C.empresas_dir() / c["empresa"]
        meta[c["empresa"]] = {"nombre": c["nombre"], "comunidad": c["id"]}
        if (carpeta / "SUBCTA.DBF").exists() and not forzar:
            continue
        write_dbf(carpeta / "SUBCTA.DBF", SUBCTA_FIELDS,
                  [{"COD": cod, "TITULO": tit, "NIF": nif, "POBLACION": c["municipio"], "PROVINCIA": "Valladolid"}
                   for cod, tit, nif in D.subcuentas(c)])
        filas = []
        for n, a in enumerate(D.asientos(c), start=1):
            lineas = a["apuntes"]
            for sc, debe, haber in lineas:
                contra = next((x[0] for x in lineas if x[0] != sc), "") if len(lineas) == 2 else ""
                filas.append({"ASIEN": n, "FECHA": a["fecha"], "SUBCTA": sc, "CONTRA": contra, "PTADEBE": 0,
                              "CONCEPTO": C._ascii(a["concepto"])[:25], "PTAHABER": 0, "FACTURA": 0, "BASEIMPO": 0,
                              "IVA": 0, "DOCUMENTO": a["documento"], "MONEDAUSO": "2", "EURODEBE": debe, "EUROHABER": haber})
        write_dbf(carpeta / "DIARIO.DBF", DIARIO_FIELDS, filas)
        hechos.append(f"{c['empresa']} {c['nombre']}: {len(filas)} apuntes")
    ej = C.base_dir() / "empresas.json"
    actual = json.loads(ej.read_text(encoding="utf-8")) if ej.exists() else {}
    actual.update({k: v for k, v in meta.items() if k not in actual or forzar})
    ej.parent.mkdir(parents=True, exist_ok=True)
    ej.write_text(json.dumps(actual, ensure_ascii=False, indent=2), encoding="utf-8")
    (C.enlace_dir()).mkdir(parents=True, exist_ok=True)
    return hechos


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--forzar", action="store_true", help="regenera aunque existan")
    args = ap.parse_args()
    hechos = generar(args.forzar)
    for h in hechos:
        print(f"✔ {h}")
    if not hechos:
        print("· Las empresas de demostración ya existían (usa --forzar para regenerarlas).")
    print(f"· Carpeta: {C.empresas_dir()}")


if __name__ == "__main__":
    main()
