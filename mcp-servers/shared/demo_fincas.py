"""Cartera de demostración coherente para el despacho (registro en Sheets + contabilidad ContaPlus).

Tres comunidades ficticias de Valladolid. Nombres, correos (@example.com) e importes inventados.
La usan ``servers/contaplus_demo.py`` (DBF de ContaPlus) y ``servers/google_preparar.py --demo``
(filas del registro maestro), de modo que el agente ve lo mismo en las dos fuentes.
"""
from __future__ import annotations

import datetime as dt
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

EJERCICIO = 2026
CENT = Decimal("0.01")

_NOMBRES = ["Lucía", "Hugo", "Martina", "Mateo", "Sofía", "Leo", "Julia", "Daniel", "Paula", "Pablo", "Valeria",
            "Álvaro", "Carmen", "Adrián", "Elena", "Diego", "Irene", "Javier", "Sara", "Marcos", "Noa", "Rubén",
            "Alba", "Iván", "Claudia", "Sergio", "Marta", "Óscar", "Nerea", "Raúl"]
_APELLIDOS = ["García", "Martín", "Pérez", "Sanz", "Herrero", "Gómez", "Rodríguez", "Calvo", "Alonso", "Nieto",
              "Velasco", "Cuesta", "Pastor", "Arranz", "Lorenzo", "Rubio", "Marcos", "Manso", "de la Fuente", "Tejedor"]

COMUNIDADES: list[dict[str, Any]] = [
    {"id": "CP-001", "nombre": "C.P. Paseo de Zorrilla 112", "direccion": "Paseo de Zorrilla 112", "municipio": "Valladolid",
     "cif": "H00000001", "empresa": "001", "plantas": 6, "puertas": "ABCD", "locales": 2, "cuota_anual": Decimal("54000"),
     "ascensor": "Sí", "ult_ascensor": "2024-05-14", "ite": "2019-03-01", "seguro": "Aseguradora Demo · póliza 88-1203",
     "vto_seguro": "2027-01-31", "fondo_pct": 10, "morosos": {"3B": 5, "5D": 9, "L2": 3}},
    {"id": "CP-002", "nombre": "C.P. Calle Gamazo 8", "direccion": "Calle Gamazo 8", "municipio": "Valladolid",
     "cif": "H00000002", "empresa": "002", "plantas": 4, "puertas": "AB", "locales": 1, "cuota_anual": Decimal("21600"),
     "ascensor": "Sí", "ult_ascensor": "2022-10-03", "ite": "2016-06-20", "seguro": "Aseguradora Demo · póliza 88-2210",
     "vto_seguro": "2026-11-15", "fondo_pct": 10, "morosos": {"2A": 4}},
    {"id": "CP-003", "nombre": "C.P. Residencial Parquesol Norte", "direccion": "Calle Ciudad de la Habana 21",
     "municipio": "Valladolid", "cif": "H00000003", "empresa": "003", "plantas": 5, "puertas": "ABCDEF", "locales": 0,
     "cuota_anual": Decimal("72000"), "ascensor": "Sí", "ult_ascensor": "2025-02-11", "ite": "",
     "seguro": "Aseguradora Demo · póliza 88-3302", "vto_seguro": "2027-03-01", "fondo_pct": 12,
     "morosos": {"1C": 2, "4F": 7}},
]

PLAN_COMUNIDAD = [
    ("10100000", "Fondo de reserva (art. 9.1.f LPH)"),
    ("12900000", "Resultado del ejercicio"),
    ("47510000", "H.P. acreedora por retenciones IRPF"),
    ("55500000", "Partidas pendientes de aplicación"),
    ("57200001", "Banco · cuenta corriente"),
    ("57200002", "Banco · cuenta fondo de reserva"),
    ("62200000", "Reparaciones y conservación"),
    ("62210000", "Mantenimiento de ascensor"),
    ("62220000", "Mantenimiento contra incendios"),
    ("62300000", "Honorarios de administración"),
    ("62500000", "Primas de seguros"),
    ("62600000", "Servicios bancarios"),
    ("62800000", "Suministro eléctrico zonas comunes"),
    ("62810000", "Suministro de agua"),
    ("62900000", "Limpieza"),
    ("70500000", "Cuotas ordinarias"),
    ("70510000", "Derramas extraordinarias"),
    ("76900000", "Ingresos financieros"),
]

PROVEEDORES = [
    ("40000001", "Ascensores Demo Norte, S.L.", "PRV-001", "Mantenimiento de ascensor", "62210000", Decimal("165.00")),
    ("40000002", "Limpiezas Demo Pisuerga, S.L.", "PRV-002", "Limpieza de zonas comunes", "62900000", None),
    ("40000003", "Fontanería Demo Rápida", "PRV-003", "Fontanería y reparaciones", "62200000", None),
    ("40000004", "Eléctrica Demo Comercializadora", "PRV-004", "Suministro eléctrico", "62800000", None),
    ("40000005", "Extintores Demo Castilla", "PRV-005", "Protección contra incendios (RIPCI)", "62220000", Decimal("48.40")),
    ("40000006", "Administración de fincas (honorarios)", "PRV-006", "Honorarios de administración", "62300000", None),
]


def _q(x: Decimal) -> Decimal:
    return x.quantize(CENT, rounding=ROUND_HALF_UP)


def propietarios(c: dict[str, Any]) -> list[dict[str, Any]]:
    """Propiedades con coeficiente (suman 100,00) y titular ficticio."""
    unidades = [f"{p}{l}" for p in range(1, c["plantas"] + 1) for l in c["puertas"]]
    unidades += [f"L{i}" for i in range(1, c["locales"] + 1)]
    pesos = [Decimal("1.6") if u.startswith("L") else Decimal("1") for u in unidades]
    total = sum(pesos)
    coefs = [_q(Decimal(100) * p / total) for p in pesos]
    coefs[-1] += Decimal(100) - sum(coefs)
    seed = sum(ord(ch) for ch in c["id"])
    res = []
    for i, (u, coef) in enumerate(zip(unidades, coefs)):
        n = _NOMBRES[(seed + i * 7) % len(_NOMBRES)]
        a1 = _APELLIDOS[(seed + i * 3) % len(_APELLIDOS)]
        a2 = _APELLIDOS[(seed + i * 11 + 5) % len(_APELLIDOS)]
        slug = f"{n}.{a1}".lower().translate(str.maketrans("áéíóúñ ", "aeioun-"))
        res.append({
            "id": f"{c['id']}-{u}", "comunidad": c["id"], "propiedad": u, "coeficiente": coef,
            "titular": f"{n} {a1} {a2}" if not u.startswith("L") else f"Comercio Demo {u} S.L.",
            "email": f"{slug}.{c['id'][-3:]}{u.lower()}@example.com",
            "telefono": f"600{(seed * 37 + i * 1291) % 1000000:06d}",
            "canal": "email" if i % 5 else "carta",
            "consentimiento": "Sí" if i % 5 else "No",
            "subcuenta": f"430{int(c['id'][-3:]):02d}{i + 1:03d}"[:8].ljust(8, "0"),
        })
    return res


def cuota_mensual(c: dict[str, Any], p: dict[str, Any]) -> Decimal:
    return _q(c["cuota_anual"] * p["coeficiente"] / Decimal(100) / 12)


def asientos(c: dict[str, Any], hasta_mes: int = 9) -> list[dict[str, Any]]:
    """Diario del ejercicio: apertura, cuotas mensuales, cobros (salvo morosos), gastos y pagos."""
    props = propietarios(c)
    res: list[dict[str, Any]] = []

    def add(fecha: dt.date, concepto: str, lineas: list[tuple[str, Decimal, Decimal]], doc: str = "") -> None:
        res.append({"fecha": fecha, "concepto": concepto[:25], "documento": doc, "apuntes": lineas})

    fondo_ini = _q(c["cuota_anual"] * Decimal(c["fondo_pct"]) / 100)
    add(dt.date(EJERCICIO, 1, 1), "Asiento de apertura",
        [("57200001", Decimal("6200.00"), Decimal(0)), ("57200002", fondo_ini, Decimal(0)),
         ("10100000", Decimal(0), fondo_ini), ("12900000", Decimal(0), Decimal("6200.00"))])
    for mes in range(1, hasta_mes + 1):
        f = dt.date(EJERCICIO, mes, 1)
        total = Decimal(0)
        lineas = []
        for p in props:
            q = cuota_mensual(c, p)
            total += q
            lineas.append((p["subcuenta"], q, Decimal(0)))
        lineas.append(("70500000", Decimal(0), total))
        add(f, f"Cuotas {f:%m/%Y}", lineas, f"REC{mes:02d}")
        cobro = dt.date(EJERCICIO, mes, 6)
        for p in props:
            meses_impagados = c["morosos"].get(p["propiedad"], 0)
            if mes > hasta_mes - meses_impagados:
                continue
            q = cuota_mensual(c, p)
            add(cobro, f"Cobro recibo {p['propiedad']} {f:%m/%y}", [("57200001", q, Decimal(0)), (p["subcuenta"], Decimal(0), q)],
                f"REC{mes:02d}")
        gastos = [
            ("40000001", "62210000", Decimal("165.00") if c["ascensor"] == "Sí" else Decimal(0), "Mant. ascensor"),
            ("40000002", "62900000", _q(c["cuota_anual"] * Decimal("0.18") / 12), "Limpieza"),
            ("40000004", "62800000", _q(c["cuota_anual"] * Decimal("0.06") / 12 * (Decimal("1.2") if mes in (1, 2, 12) else 1)), "Luz zonas comunes"),
            ("40000006", "62300000", _q(Decimal(len(props)) * Decimal("9.50")), "Honorarios admin."),
        ]
        if mes % 3 == 0:
            gastos.append(("40000005", "62220000", Decimal("48.40"), "Revision extintores"))
        if mes in (3, 7):
            gastos.append(("40000003", "62200000", Decimal("312.25") if mes == 3 else Decimal("148.10"), "Fontaneria portal"))
        for prov, cta, imp, txt in gastos:
            if imp <= 0:
                continue
            doc = f"F{mes:02d}{prov[-2:]}"
            add(dt.date(EJERCICIO, mes, 10), f"{txt} {f:%m/%y}", [(cta, imp, Decimal(0)), (prov, Decimal(0), imp)], doc)
            add(dt.date(EJERCICIO, mes, 25), f"Pago {txt} {f:%m/%y}", [(prov, imp, Decimal(0)), ("57200001", Decimal(0), imp)], doc)
        add(dt.date(EJERCICIO, mes, 28), f"Comisiones banco {f:%m/%y}",
            [("62600000", Decimal("6.50"), Decimal(0)), ("57200001", Decimal(0), Decimal("6.50"))])
    return res


def subcuentas(c: dict[str, Any]) -> list[tuple[str, str, str]]:
    subs = [(cod, tit, "") for cod, tit in PLAN_COMUNIDAD]
    subs += [(cod, nom, "") for cod, nom, *_ in PROVEEDORES]
    subs += [(p["subcuenta"], f"{p['propiedad']} {p['titular']}"[:40], "") for p in propietarios(c)]
    return sorted(subs)


def filas_registro() -> dict[str, list[dict[str, Any]]]:
    """Filas del registro maestro (Google Sheets) coherentes con la contabilidad de demostración."""
    hoy = dt.date.today()
    comunidades, props, morosidad, calendario = [], [], [], []
    for c in COMUNIDADES:
        ps = propietarios(c)
        pres = ps[0]
        comunidades.append({
            "ID": c["id"], "Nombre": c["nombre"], "Dirección": c["direccion"], "Municipio": c["municipio"],
            "CIF": c["cif"], "Nº propiedades": len(ps), "Presidente": pres["titular"], "Email presidente": pres["email"],
            "Teléfono presidente": pres["telefono"], "Empresa ContaPlus": c["empresa"], "Cuota anual (€)": str(c["cuota_anual"]),
            "Seguro": c["seguro"], "Vto. seguro": c["vto_seguro"], "Ascensor": c["ascensor"],
            "Últ. inspección ascensor": c["ult_ascensor"], "ITE/IEE": c["ite"] or "pendiente",
            "Fondo reserva %": c["fondo_pct"], "Estado": "Activa"})
        for p in ps:
            props.append({"ID": p["id"], "Comunidad": c["id"], "Propiedad": p["propiedad"],
                          "Coeficiente %": str(p["coeficiente"]).replace(".", ","), "Titular": p["titular"],
                          "Email": p["email"], "Teléfono": p["telefono"], "Canal preferido": p["canal"],
                          "Consentimiento comunicaciones electrónicas": p["consentimiento"],
                          "Subcuenta ContaPlus": p["subcuenta"], "Notas": ""})
            meses = c["morosos"].get(p["propiedad"], 0)
            if meses:
                deuda = cuota_mensual(c, p) * meses
                fase = "Recordatorio amistoso" if meses < 3 else ("Requerimiento previo" if meses < 6 else "Propuesta a junta (art. 21 LPH)")
                morosidad.append({"ID": f"MOR-{c['id'][-3:]}-{p['propiedad']}", "Comunidad": c["id"], "Propiedad": p["propiedad"],
                                  "Titular": p["titular"], "Deuda (€)": str(deuda).replace(".", ","), "Recibos pendientes": meses,
                                  "Antigüedad (días)": meses * 30, "Fase": fase, "Último contacto": "",
                                  "Próxima acción": "Revisar con DW-06", "Fecha próxima acción": hoy.isoformat(), "Notas": ""})
        calendario += [
            {"ID": f"CAL-{c['id'][-3:]}-01", "Comunidad": c["id"], "Obligación": "Junta ordinaria anual (presupuesto y cuentas)",
             "Base normativa": "Art. 16.1 LPH", "Periodicidad": "Anual", "Última": f"{EJERCICIO}-03-15", "Próxima": f"{EJERCICIO + 1}-03-15",
             "Responsable": "DW-04", "Estado": "Programada"},
            {"ID": f"CAL-{c['id'][-3:]}-02", "Comunidad": c["id"], "Obligación": "Inspección periódica de ascensor (OCA)",
             "Base normativa": "RD 355/2024 (ITC AEM 1) · verificar periodicidad", "Periodicidad": "Según ITC",
             "Última": c["ult_ascensor"], "Próxima": "calcular", "Responsable": "DW-08", "Estado": "Revisar"},
            {"ID": f"CAL-{c['id'][-3:]}-03", "Comunidad": c["id"], "Obligación": "Revisión anual de extintores por empresa mantenedora",
             "Base normativa": "RD 513/2017 (RIPCI)", "Periodicidad": "Anual", "Última": f"{EJERCICIO}-02-10",
             "Próxima": f"{EJERCICIO + 1}-02-10", "Responsable": "DW-08", "Estado": "Programada"},
            {"ID": f"CAL-{c['id'][-3:]}-04", "Comunidad": c["id"], "Obligación": "Renovación del seguro del edificio",
             "Base normativa": "Póliza", "Periodicidad": "Anual", "Última": "", "Próxima": c["vto_seguro"],
             "Responsable": "DW-07", "Estado": "Programada"},
            {"ID": f"CAL-{c['id'][-3:]}-05", "Comunidad": c["id"], "Obligación": "Modelo 347 (operaciones con terceros > 3.005,06 €)",
             "Base normativa": "RD 1065/2007 art. 31-35", "Periodicidad": "Anual (febrero)", "Última": f"{EJERCICIO}-02-27",
             "Próxima": f"{EJERCICIO + 1}-02-28", "Responsable": "DW-05", "Estado": "Programada"},
        ]
    proveedores = [{"ID": pid, "Nombre": nom, "CIF": "", "Servicio": serv, "Teléfono": "", "Email": f"{pid.lower()}@example.com",
                    "Comunidades": "CP-001, CP-002, CP-003", "Contrato hasta": "", "Certificado AEAT al corriente": "Pendiente",
                    "Subcuenta ContaPlus": cod, "Valoración": "", "Notas": ""}
                   for cod, nom, pid, serv, *_ in PROVEEDORES]
    incidencias = [
        {"ID": "INC-2026-0001", "Fecha alta": f"{EJERCICIO}-09-22", "Comunidad": "CP-001", "Propiedad": "Portal",
         "Origen": "Email", "Descripción": "Fuga de agua en el techo del portal tras la lluvia", "Categoría": "Fontanería",
         "Prioridad": "Alta", "Estado": "Abierta", "Proveedor": "PRV-003", "Siniestro": "Posible",
         "Nº siniestro aseguradora": "", "Fecha cierre": "", "Responsable": "DW-03", "Mensaje Gmail": "", "Última actualización": f"{EJERCICIO}-09-22"},
        {"ID": "INC-2026-0002", "Fecha alta": f"{EJERCICIO}-09-25", "Comunidad": "CP-003", "Propiedad": "Zonas comunes",
         "Origen": "Teléfono", "Descripción": "Luz de garaje fundida en la planta -1", "Categoría": "Electricidad",
         "Prioridad": "Media", "Estado": "En curso", "Proveedor": "", "Siniestro": "No", "Nº siniestro aseguradora": "",
         "Fecha cierre": "", "Responsable": "DW-03", "Mensaje Gmail": "", "Última actualización": f"{EJERCICIO}-09-25"},
    ]
    juntas = [{"ID": "JUN-2027-001", "Comunidad": "CP-002", "Tipo": "Extraordinaria", "Fecha 1ª conv": "", "Fecha 2ª conv": "",
               "Lugar": "Portal de la comunidad", "Orden del día": "1. Renovación de la instalación eléctrica del portal. 2. Ruegos y preguntas.",
               "Convocatoria (doc)": "", "Acta (doc)": "", "Estado": "Por convocar", "Notificación acuerdos": "", "Plazo impugnación": ""}]
    return {"Comunidades": comunidades, "Propietarios": props, "Proveedores": proveedores, "Incidencias": incidencias,
            "Juntas": juntas, "Morosidad": morosidad, "Calendario": calendario}
