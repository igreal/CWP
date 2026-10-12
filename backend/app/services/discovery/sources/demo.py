"""Fuente de demostración: una empresa ficticia con su gestión de facturas de proveedor.

Genera, de forma determinista, lo que la araña leería de Office 365, SharePoint y Jira:

- Facturas que siguen el proceso oficial en Jira (minoría).
- Facturas en la sombra: consulta de albarán por correo, Excel de control, OK por correo y
  alta en Jira a posteriori, a veces sin pasar por «Contabilizada».
- Retrabajo: factura errónea devuelta al proveedor y rectificada.
- Un proceso no documentado (alta de proveedores) que no existe en el mapa oficial.
- Ruido (boletines, notificaciones automáticas de Jira) y correos privados que deben excluirse.
- Opcional (``mejora_desde_dias``): los últimos días ya tienen un agente de triage que da de alta
  en Jira al momento, para enseñar la medición de impacto.

Cada elemento lleva ``meta.gt`` (la clase verdadera) para simular el etiquetado humano.
Los nombres, dominios, importes y números son inventados.
"""
from __future__ import annotations

import hashlib
import random
from datetime import datetime, timedelta
from typing import Any, Optional

from app.services.discovery.sources.base import BaseSource, FetchResult, RawEvent, RawItem

DOMAIN = "empresa.demo"
FACTURAS = f"facturas@{DOMAIN}"
SP_SITE = "https://empresa-demo.sharepoint.com/sites/administracion"

# (nombre visible, usuario, puesto)
PEOPLE = [
    ("Ana Martín", "ana.martin", "ADM-01"),
    ("Marta Gil", "marta.gil", "ADM-03"),
    ("Pablo Ruiz", "pablo.ruiz", "ADM-03"),
    ("Irene Sanz", "irene.sanz", "ADM-03"),
    ("Carmen Vega", "carmen.vega", "ADM-03"),
    ("Luis Ortega", "luis.ortega", "DIR-01"),
    ("Sergio León", "sergio.leon", "COM-01"),
    ("Nuria Paz", "nuria.paz", "COM-01"),
    ("Raúl Mena", "raul.mena", "COM-01"),
    ("Elena Prieto", "elena.prieto", "CON-01"),
    ("Jorge Blanco", "jorge.blanco", "CON-01"),
]

SUPPLIERS = [
    "Suministros Duero", "Logística Pisuerga", "Papelería Castilla", "Limpiezas Arlanza", "Transportes Eresma",
    "Material Eléctrico Tormes", "Seguridad Esgueva", "Mantenimientos Carrión", "Informática Adaja",
    "Embalajes Cega", "Gráficas Duratón", "Hostelería Sequillo", "Ferretería Valderaduey", "Combustibles Órbigo",
    "Mensajería Riaza", "Uniformes Torío", "Climatización Bernesga", "Consultoría Huebra", "Vending Tera",
    "Jardinería Moros", "Mobiliario Zapardiel", "Formación Voltoya", "Imprenta Arandilla", "Servicios Trabancos",
]

STATUSES = ["Registrada", "Validada", "Aprobada", "Contabilizada", "Pagada"]


def _email(user: str) -> str:
    return f"{user}@{DOMAIN}"


def _slug(name: str) -> str:
    import unicodedata

    t = unicodedata.normalize("NFKD", name)
    t = "".join(c for c in t if not unicodedata.combining(c)).lower()
    return "-".join(t.split())


def _supplier_email(name: str) -> str:
    return f"facturacion@{_slug(name)}.es"


def _hash(*parts: Any) -> str:
    return hashlib.sha256("|".join(str(p) for p in parts).encode()).hexdigest()


class _Clock:
    """Suma horas de trabajo: fuera de 8:00-19:00 y en fin de semana se pasa al siguiente hueco."""

    @staticmethod
    def fix(dt: datetime) -> datetime:
        while True:
            if dt.weekday() >= 5:
                dt = (dt + timedelta(days=7 - dt.weekday())).replace(hour=8, minute=dt.minute % 50)
                continue
            if dt.hour >= 19:
                dt = (dt + timedelta(days=1)).replace(hour=8, minute=dt.minute % 50)
                continue
            if dt.hour < 8:
                dt = dt.replace(hour=8)
                continue
            return dt

    @classmethod
    def add(cls, dt: datetime, hours: float) -> datetime:
        return cls.fix(dt + timedelta(hours=hours))


class DemoSource(BaseSource):
    kind = "demo"

    def fetch(self, cursor: dict[str, Any], limit: int) -> FetchResult:
        if cursor.get("generado"):
            return FetchResult(items=[], cursor=cursor, more=False)
        items = generate(self.config)
        return FetchResult(items=items, cursor={"generado": True, "n": len(items)}, more=False)

    def check(self) -> dict[str, Any]:
        return {"ok": True, "detalle": "Fuente de demostración (datos ficticios)"}


def generate(config: dict[str, Any] | None = None, now: Optional[datetime] = None) -> list[RawItem]:
    cfg = dict(config or {})
    rng = random.Random(int(cfg.get("seed", 7)))
    n_cases = int(cfg.get("casos", 160))
    days = int(cfg.get("dias", 120))
    better_days = int(cfg.get("mejora_desde_dias", 0) or 0)
    n_altas = int(cfg.get("altas_proveedor", 30))
    now = (now or datetime.utcnow()).replace(second=0, microsecond=0)
    origin = (now - timedelta(days=days)).replace(hour=8, minute=0)
    g = _Gen(rng, now)

    adm3 = [p for p in PEOPLE if p[2] == "ADM-03"]
    com = [p for p in PEOPLE if p[2] == "COM-01"]
    con = [p for p in PEOPLE if p[2] == "CON-01"]
    director = next(p for p in PEOPLE if p[2] == "DIR-01")
    jefa = next(p for p in PEOPLE if p[2] == "ADM-01")

    issue_no = 1100
    for i in range(n_cases):
        start = _Clock.fix(origin + timedelta(days=rng.uniform(0, days - 12), hours=rng.uniform(0, 9)))
        if start >= now - timedelta(days=2):
            continue
        inv = f"F-{start.year}-{1000 + i:04d}"
        supplier = rng.choice(SUPPLIERS)
        sup_mail = _supplier_email(supplier)
        amount = rng.choice([180, 420, 760, 1290, 2380, 4380, 6900, 12450])
        clerk, buyer, accountant = rng.choice(adm3), rng.choice(com), rng.choice(con)
        issue_no += 1
        issue_key = f"FIN-{issue_no}"
        improved = better_days and start >= now - timedelta(days=better_days)

        r = rng.random()
        variant = "mejorado" if improved else ("oficial" if r < 0.22 else "sombra" if r < 0.80
                                                 else "retrabajo" if r < 0.90 else "mixto")
        pdf_hash = _hash("pdf", inv)
        msg = g.mail(start, sup_mail, [FACTURAS], f"Factura {inv} {supplier}", gt="coordinacion",
                     mailbox=FACTURAS, attachment=(f"{inv}.pdf", pdf_hash, "application/pdf"))
        t = start
        transitions: list[tuple[datetime, str, str, str]] = []  # (ts, actor, de, a)

        if variant in ("oficial", "mejorado"):
            creator = ("dw-triage@" + DOMAIN, "DW Triage") if variant == "mejorado" else (_email(clerk[1]), clerk[0])
            t_created = _Clock.add(t, rng.uniform(0.05, 0.25) if variant == "mejorado" else rng.uniform(0.3, 3))
            t = _Clock.add(t_created, rng.uniform(3, 20))
            transitions.append((t, _email(clerk[1]), "Registrada", "Validada"))
            t = _Clock.add(t, rng.uniform(6, 26))
            transitions.append((t, _email(director[1]), "Validada", "Aprobada"))
            t = _Clock.add(t, rng.uniform(4, 22))
            transitions.append((t, _email(accountant[1]), "Aprobada", "Contabilizada"))
            t_pay = _next_tuesday(t)
            transitions.append((t_pay, _email(accountant[1]), "Contabilizada", "Pagada"))
            g.issue(issue_key, f"Factura {inv} {supplier}", t_created, creator, transitions, pdf_hash, inv)
            continue

        # Sombra / retrabajo / mixto: la validación va por correo
        t = _Clock.add(t, rng.uniform(1, 8))
        fwd_title = f"RV: Factura {inv} {supplier} - ¿tenemos albarán?"
        fwd = g.mail(t, _email(clerk[1]), [_email(buyer[1])], fwd_title, gt="coordinacion", action="reenvia",
                     thread=msg)
        t = _Clock.add(t, rng.uniform(4, 30))
        g.mail(t, _email(buyer[1]), [_email(clerk[1])], "RE: " + fwd_title, gt="coordinacion", action="responde",
               thread=fwd, attachment=(f"albaran-{inv}.pdf", _hash("alb", inv), "application/pdf"))
        if variant == "retrabajo":
            t = _Clock.add(t, rng.uniform(0.5, 4))
            g.mail(t, _email(clerk[1]), [sup_mail], f"Factura {inv} - datos incorrectos, rogamos rectificación",
                   gt="coordinacion", action="envia")
            t = _Clock.add(t, rng.uniform(20, 70))
            g.mail(t, sup_mail, [FACTURAS], f"RE: Factura {inv} - rectificada", gt="coordinacion",
                   action="responde", mailbox=FACTURAS,
                   attachment=(f"{inv}-R.pdf", _hash("pdfR", inv), "application/pdf"))
        t = _Clock.add(t, rng.uniform(0.2, 2))
        g.excel_edit(t, _email(clerk[1]))
        if variant == "mixto":
            t_created = _Clock.add(t, rng.uniform(0.5, 3))
            t = _Clock.add(t_created, rng.uniform(0.2, 2))
            transitions.append((t, _email(clerk[1]), "Registrada", "Validada"))
            t = _Clock.add(t, rng.uniform(10, 50))
            transitions.append((t, _email(director[1]), "Validada", "Aprobada"))
        else:
            t = _Clock.add(t, rng.uniform(1, 60))
            ok_req = g.mail(t, _email(clerk[1]), [_email(director[1])],
                            f"Pendiente tu OK: factura {inv} ({amount} €)", gt="coordinacion")
            t = _Clock.add(t, rng.uniform(2, 40))
            g.mail(t, _email(director[1]), [_email(clerk[1])], f"RE: Pendiente tu OK: factura {inv} ({amount} €)",
                   gt="coordinacion", action="responde", thread=ok_req)
            t_created = _Clock.add(t, rng.uniform(0.2, 1))
            t = t_created + timedelta(minutes=rng.randint(1, 3))
            transitions.append((t, _email(clerk[1]), "Registrada", "Validada"))
            t = t + timedelta(minutes=rng.randint(1, 2))
            transitions.append((t, _email(clerk[1]), "Validada", "Aprobada"))
        if rng.random() < 0.7:
            t = _Clock.add(t, rng.uniform(1, 6))
            transitions.append((t, _email(accountant[1]), "Aprobada", "Contabilizada"))
            transitions.append((_next_tuesday(t), _email(accountant[1]), "Contabilizada", "Pagada"))
        else:
            transitions.append((_next_tuesday(t), _email(accountant[1]), "Aprobada", "Pagada"))
        g.issue(issue_key, f"Factura {inv} {supplier}", t_created, (_email(clerk[1]), clerk[0]), transitions,
                pdf_hash, inv, comment=(rng.random() < 0.3))

    # Lotes contables (producción): uno por semana, sin clave de factura
    d = origin
    while d < now - timedelta(days=1):
        if d.weekday() == 0:
            acc = rng.choice(con)
            g.file(f"/contabilidad/import/asientos_{d:%m%d}.csv", _Clock.fix(d.replace(hour=12)), _email(acc[1]),
                   mime="text/csv", gt="produccion", location="proyecto")
        d += timedelta(days=1)

    # Proceso no documentado: alta de proveedores
    for j in range(n_altas):
        t = _Clock.fix(origin + timedelta(days=rng.uniform(0, days - 8), hours=rng.uniform(0, 9)))
        key = f"SOL-PROV-{100 + j:04d}"
        name = f"Proveedor nuevo {j + 1}"
        new_mail = f"admin@{_slug(name)}.es"
        buyer = rng.choice(com)
        m1 = g.mail(t, _email(buyer[1]), [new_mail], f"Alta de proveedor {key} - documentación necesaria",
                    gt="coordinacion")
        t = _Clock.add(t, rng.uniform(10, 80))
        g.mail(t, new_mail, [_email(buyer[1])], f"RE: Alta de proveedor {key} - documentación necesaria",
               gt="coordinacion", action="responde", thread=m1,
               attachment=(f"certificado-titularidad-{key}.pdf", _hash("cert", key), "application/pdf"))
        t = _Clock.add(t, rng.uniform(1, 30))
        m3 = g.mail(t, _email(buyer[1]), [_email(jefa[1])], f"RV: Alta de proveedor {key}", gt="coordinacion",
                    action="reenvia")
        t = _Clock.add(t, rng.uniform(4, 50))
        g.maestro_edit(t, _email(jefa[1]))
        t = _Clock.add(t, rng.uniform(0.1, 1))
        g.mail(t, _email(jefa[1]), [_email(buyer[1])], f"RE: RV: Alta de proveedor {key} - dado de alta",
               gt="coordinacion", action="responde", thread=m3)

    # Ruido: boletines y notificaciones automáticas
    for k in range(int(cfg.get("ruido", 120))):
        t = _Clock.fix(origin + timedelta(days=rng.uniform(0, days - 1), hours=rng.uniform(0, 10)))
        if k % 3 == 0:
            g.mail(t, "jira@" + DOMAIN, [_email(rng.choice(adm3)[1])], f"[JIRA] (FIN-{1100 + rng.randint(1, n_cases)}) "
                   "Actualización de la incidencia", gt="ruido", headers={"auto_submitted": "auto-generated"})
        else:
            g.mail(t, "noreply@boletin-sector.com", [_email(rng.choice(PEOPLE)[1])], "Boletín semanal del sector",
                   gt="ruido", headers={"list_unsubscribe": True})

    # Correos privados: la campaña los excluye siempre
    for k in range(5):
        t = _Clock.fix(origin + timedelta(days=rng.uniform(0, days - 1)))
        g.mail(t, _email(rng.choice(PEOPLE)[1]), [_email(jefa[1])], "Baja laboral - documentación personal",
               gt="excluido")

    return g.flush()


def _next_tuesday(dt: datetime) -> datetime:
    """Remesa de pagos: martes a las 10:00 siguientes."""
    days = (1 - dt.weekday()) % 7 or 7
    return (dt + timedelta(days=days)).replace(hour=10, minute=0)


class _Gen:
    def __init__(self, rng: random.Random, now: datetime):
        self.rng = rng
        self.now = now
        self.items: list[RawItem] = []
        self.excel = RawItem(
            external_id="sp-control-facturas",
            kind="fichero",
            title="Control_facturas_2026.xlsx",
            path="/sites/administracion/Documentos compartidos/Control_facturas_2026.xlsx",
            url=f"{SP_SITE}/Documentos%20compartidos/Control_facturas_2026.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            size=184_000,
            content_hash=_hash("excel-control"),
            location_kind="biblioteca",
            meta={"gt": "produccion"},
        )
        self.maestro = RawItem(
            external_id="sp-maestro-proveedores",
            kind="fichero",
            title="Maestro_proveedores.xlsx",
            path="/sites/administracion/Documentos compartidos/Maestro_proveedores.xlsx",
            url=f"{SP_SITE}/Documentos%20compartidos/Maestro_proveedores.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            size=96_000,
            content_hash=_hash("maestro"),
            location_kind="biblioteca",
            meta={"gt": "produccion"},
        )

    def _id(self, prefix: str) -> str:
        return f"{prefix}-{self.rng.getrandbits(48):012x}"

    def mail(self, ts: datetime, sender: str, to: list[str], title: str, *, gt: str, action: str = "envia",
             mailbox: Optional[str] = None, thread: Optional[RawItem] = None,
             attachment: Optional[tuple[str, str, str]] = None, headers: Optional[dict] = None) -> RawItem:
        ext = self._id("msg")
        name = next((p[0] for p in PEOPLE if _email(p[1]) == sender), None)
        item = RawItem(
            external_id=ext,
            kind="email",
            title=title,
            mailbox=mailbox or (to[0] if not sender.endswith(DOMAIN) else sender),
            folder="Bandeja de entrada",
            location_kind="bandeja",
            thread_key=(thread.thread_key if thread is not None else self._id("conv")),
            reply_to_external_id=(thread.external_id if thread is not None else None),
            created=ts,
            modified=ts,
            meta={"gt": gt, "has_attachments": bool(attachment), **({"headers": headers} if headers else {})},
            events=[RawEvent(ts=ts, action=action, actor_email=sender, actor_name=name, recipients=list(to))],
        )
        self.items.append(item)
        if attachment:
            fname, h, mime = attachment
            self.items.append(RawItem(
                external_id=f"{ext}-att",
                kind="adjunto",
                title=fname,
                mime=mime,
                size=self.rng.randint(40_000, 400_000),
                content_hash=h,
                parent_external_id=ext,
                location_kind="bandeja",
                thread_key=item.thread_key,
                created=ts,
                modified=ts,
                meta={"gt": "entregable"},
                events=[RawEvent(ts=ts, action="envia", actor_email=sender, actor_name=name, recipients=list(to))],
            ))
        return item

    def excel_edit(self, ts: datetime, who: str) -> None:
        self.excel.events.append(RawEvent(ts=ts, action="edita", actor_email=who))
        self.excel.version_count += 1
        if who not in self.excel.editors:
            self.excel.editors.append(who)

    def maestro_edit(self, ts: datetime, who: str) -> None:
        self.maestro.events.append(RawEvent(ts=ts, action="edita", actor_email=who))
        self.maestro.version_count += 1
        if who not in self.maestro.editors:
            self.maestro.editors.append(who)

    def file(self, path: str, ts: datetime, who: str, *, mime: str, gt: str, location: str) -> None:
        self.items.append(RawItem(
            external_id="fs:" + path,
            kind="fichero",
            title=path.rsplit("/", 1)[-1],
            path=path,
            mime=mime,
            size=self.rng.randint(4_000, 60_000),
            content_hash=_hash("file", path),
            location_kind=location,
            editors=[who],
            created=ts,
            modified=ts,
            meta={"gt": gt},
            events=[RawEvent(ts=ts, action="crea", actor_email=who)],
        ))

    def issue(self, key: str, summary: str, created: datetime, creator: tuple[str, str],
              transitions: list[tuple[datetime, str, str, str]], pdf_hash: str, inv: str, comment: bool = False) -> None:
        if created > self.now:
            return
        events = [RawEvent(ts=created, action="crea", actor_email=creator[0], actor_name=creator[1],
                           meta={"a": "Registrada"})]
        status = "Registrada"
        for ts, who, de, a in sorted(transitions):
            if ts > self.now:
                break
            events.append(RawEvent(ts=ts, action="transiciona", actor_email=who, meta={"de": de, "a": a}))
            status = a
        self.items.append(RawItem(
            external_id=f"jira:{key}",
            kind="issue",
            title=f"{key} {summary}",
            url=f"https://jira.empresa.demo/browse/{key}",
            location_kind="sistema",
            created=created,
            modified=events[-1].ts,
            meta={"gt": "estado", "estado": status, "proyecto": "FIN", "tipo": "Factura"},
            events=events,
        ))
        self.items.append(RawItem(
            external_id=f"jira:{key}:att",
            kind="adjunto",
            title=f"{inv}.pdf",
            mime="application/pdf",
            content_hash=pdf_hash,
            parent_external_id=f"jira:{key}",
            location_kind="sistema",
            created=created,
            modified=created,
            meta={"gt": "entregable"},
            events=[RawEvent(ts=created, action="crea", actor_email=creator[0])],
        ))
        if comment:
            ts = created + timedelta(hours=self.rng.uniform(1, 20))
            if ts <= self.now:
                self.items.append(RawItem(
                    external_id=f"jira:{key}:c1",
                    kind="comentario",
                    title=f"Comentario en {key}",
                    parent_external_id=f"jira:{key}",
                    location_kind="sistema",
                    created=ts,
                    modified=ts,
                    meta={"gt": "coordinacion"},
                    events=[RawEvent(ts=ts, action="comenta", actor_email=creator[0])],
                ))

    def flush(self) -> list[RawItem]:
        for f in (self.excel, self.maestro):
            if f.events:
                f.events.sort(key=lambda e: e.ts)
                f.created = f.events[0].ts
                f.modified = f.events[-1].ts
                self.items.append(f)
        return self.items


# ─────────────────────────── organización de demostración ───────────────────────────

DEMO_PROCESS_CODE = "FAC-PROV"


def ensure_demo_org(db) -> Any:
    """Unidades, puestos, personas y el proceso oficial de facturas (si no existen)."""
    from app.models.org import OrgPerson, OrgPosition, OrgProcess, OrgProcessStep, OrgUnit

    def unit(slug: str, name: str, kind: str = "area", parent=None) -> OrgUnit:
        u = db.query(OrgUnit).filter(OrgUnit.slug == slug).first()
        if u is None:
            u = OrgUnit(slug=slug, name=name, kind=kind, parent_id=parent.id if parent else None)
            db.add(u)
            db.flush()
        return u

    dire = unit("demo-direccion", "Dirección financiera", "direccion")
    units = {
        "ADM": unit("demo-administracion", "Administración", parent=dire),
        "COM": unit("demo-compras", "Compras", parent=dire),
        "CON": unit("demo-contabilidad", "Contabilidad", parent=dire),
        "DIR": dire,
    }
    titles = {
        "ADM-01": "Jefatura de Administración",
        "ADM-03": "Administrativo/a de facturas",
        "DIR-01": "Dirección financiera",
        "COM-01": "Comprador/a",
        "CON-01": "Contable",
    }
    positions: dict[str, OrgPosition] = {}
    for code, title in titles.items():
        p = db.query(OrgPosition).filter(OrgPosition.code == code).first()
        if p is None:
            p = OrgPosition(code=code, title=title, unit_id=units[code[:3]].id,
                            mission=f"Puesto de demostración: {title.lower()}.",
                            systems=["Office 365", "Jira"])
            db.add(p)
            db.flush()
        positions[code] = p
    for name, user, code in PEOPLE:
        if db.query(OrgPerson).filter(OrgPerson.email == _email(user)).first() is None:
            db.add(OrgPerson(full_name=name, email=_email(user), position_id=positions[code].id))
    db.flush()

    proc = db.query(OrgProcess).filter(OrgProcess.code == DEMO_PROCESS_CODE).first()
    if proc is None:
        proc = OrgProcess(
            code=DEMO_PROCESS_CODE,
            name="Gestión de facturas de proveedor",
            unit_id=units["ADM"].id,
            owner_position_id=positions["ADM-01"].id,
            trigger="Llega una factura de proveedor al buzón facturas@",
            description="Registro, validación contra albarán, aprobación del gasto, contabilización y pago de facturas.",
            frequency="Diaria",
            volume_month=40,
            status="activo",
            lanes=[
                {"key": "proveedor", "name": "Proveedor", "kind": "externo"},
                {"key": "adm", "name": "Administrativo/a de facturas", "kind": "humano",
                 "position_id": positions["ADM-03"].id},
                {"key": "dir", "name": "Dirección financiera", "kind": "humano", "position_id": positions["DIR-01"].id},
                {"key": "con", "name": "Contabilidad", "kind": "humano", "position_id": positions["CON-01"].id},
                {"key": "jira", "name": "Jira", "kind": "sistema"},
            ],
        )
        db.add(proc)
        db.flush()
        steps = [
            ("inicio", "Llega la factura", "inicio", "proveedor", None, []),
            ("registro", "Registro en Jira", "tarea", "adm", "Alta del ticket FIN con la factura adjunta el mismo día.", ["jira"]),
            ("validacion", "Validación contra albarán", "tarea", "adm",
             "Comprobar la factura contra el albarán de entrega y el pedido.", ["jira"]),
            ("aprobacion", "Aprobación del gasto", "aprobacion", "dir", "Aprobación de la dirección en Jira.", ["jira"]),
            ("contabilizacion", "Contabilización", "tarea", "con", "Asiento contable de la factura.", ["jira"]),
            ("pago", "Pago", "accion", "con", "Pago en la remesa semanal.", ["jira"]),
            ("fin", "Factura pagada", "fin", "proveedor", None, []),
        ]
        for i, (key, name, kind, lane, desc, tools) in enumerate(steps):
            db.add(OrgProcessStep(process_id=proc.id, position=i, key=key, name=name, kind=kind, lane_key=lane,
                                  description=desc, tools=tools, current_level=0, target_level=0))
        db.flush()
    return proc
