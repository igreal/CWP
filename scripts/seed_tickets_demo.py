"""Seed de datos demo para el módulo de tickets (tenant 2bajocero, depto. Subacuático).

Genera 12 proyectos con catálogos propios, políticas SLA por prioridad y
~300 tickets por proyecto con historial completo (eventos, comentarios,
pausas, reaperturas, CSAT e imputaciones) repartido en los últimos ~120 días.

Uso: docker cp scripts/seed_tickets_demo.py cwp10-backend-1:/tmp/ && \\
     docker compose exec backend python /tmp/seed_tickets_demo.py
"""
import random, uuid
from datetime import datetime, timedelta

from app.core.database import SessionLocal
from app.core.tenancy import tenant_scope
from app.models.agent import Agent
from app.models.ticket import (
    DEFAULT_WORKFLOW, Ticket, TicketCalendar, TicketComment, TicketEvent,
    TicketLink, TicketProject, TicketSlaPolicy, TicketTimeEntry,
)
from app.models.user import User
from app.services import ticket_sla as SLA

TENANT_ID = "7be53903-ee19-4abd-830e-21327cd2fcad"   # 2bajocero
DEPT_ID = "156421f7-827d-4b47-a9e5-8577b492c84a"      # Subacuático
N_TICKETS = 300
random.seed(20261212)
NOW = datetime.utcnow()

BASE_CATALOGS = {
    "canales": ["consola", "correo", "telefono", "monitorizacion", "agente", "api"],
    "impactos": ["alto", "medio", "bajo"],
    "urgencias": ["alta", "media", "baja"],
    "codigos_resolucion": ["solucionado", "workaround", "duplicado",
                           "no_reproducible", "cancelado_por_solicitante", "derivado"],
    "motivos_reapertura": ["no_resuelto", "regresion", "incompleto", "nueva_informacion"],
}

PROJECTS = [
    dict(key="OPS", name="Operaciones de Inmersión",
         categorias={"Salida al mar": ["Inmersión", "Traje de superficie", "Snorkel"],
                     "Condiciones": ["Meteorología", "Corrientes", "Visibilidad"],
                     "Seguridad": ["Incidente", "Casi-incidente"]},
         servicios=["Inmersiones guiadas", "Bautismos de buceo", "Salidas nocturnas"],
         causas=["condiciones_meteo", "fallo_equipo", "error_humano", "planificacion"]),
    dict(key="EQP", name="Equipos de Buceo",
         categorias={"Material": ["Regulador", "Jacket", "Traje", "Ordenador de buceo"],
                     "Mantenimiento": ["Revisión anual", "Reparación", "Limpieza"]},
         servicios=["Alquiler de equipo", "Mantenimiento preventivo", "Reparaciones"],
         causas=["desgaste", "mal_uso", "defecto_fabrica", "falta_mantenimiento"]),
    dict(key="SEG", name="Seguridad y Emergencias",
         categorias={"Protocolos": ["Evacuación", "Primeros auxilios", "Oxígeno"],
                     "Formación": ["Simulacros", "Actualización protocolos"]},
         servicios=["Plan de emergencias", "Cámara hiperbárica", "Botiquines"],
         causas=["protocolo_desactualizado", "falta_formacion", "equipo_emergencia"]),
    dict(key="FOR", name="Formación y Cursos",
         categorias={"Cursos": ["Open Water", "Advanced", "Rescue", "Divemaster"],
                     "Material didáctico": ["Teoría", "Exámenes", "Certificación"]},
         servicios=["Cursos PADI", "Especialidades", "Reciclajes"],
         causas=["disponibilidad_instructor", "material_obsoleto", "planning"]),
    dict(key="LOG", name="Logística y Embarcaciones",
         categorias={"Embarcación": ["Motor", "Casco", "Electrónica", "Amarre"],
                     "Transporte": ["Furgoneta", "Combustible", "Remolque"]},
         servicios=["Barco Neptuno", "Barco Aurora", "Transporte de material"],
         causas=["averia_mecanica", "mantenimiento", "meteorologia"]),
    dict(key="CLI", name="Atención al Cliente",
         categorias={"Reservas": ["Modificación", "Cancelación", "Grupo"],
                     "Incidencias": ["Queja", "Devolución", "Información"]},
         servicios=["Reservas web", "Atención telefónica", "Post-venta"],
         causas=["error_reserva", "comunicacion", "expectativas"]),
    dict(key="INF", name="Infraestructura IT",
         categorias={"Sistemas": ["Web reservas", "Wifi centro", "Correo"],
                     "Equipamiento": ["TPV", "Ordenadores", "Red"]},
         servicios=["Web y reservas", "Correo corporativo", "Red interna"],
         causas=["hardware", "software", "proveedor_externo", "configuracion"]),
    dict(key="MKT", name="Marketing y Reservas",
         categorias={"Campañas": ["Redes sociales", "Email", "Temporada"],
                     "Contenido": ["Fotos", "Vídeos", "Blog"]},
         servicios=["Instagram", "Newsletter", "Web"],
         causas=["calendario_editorial", "contenido_pendiente", "colaboraciones"]),
    dict(key="COM", name="Compras y Proveedores",
         categorias={"Pedidos": ["Material buceo", "Consumibles", "Repuestos"],
                     "Proveedores": ["Alta", "Incidencia entrega", "Facturación"]},
         servicios=["Aqualung", "Cressi", "Gases y botellas"],
         causas=["retraso_proveedor", "stock", "precio", "calidad"]),
    dict(key="DOC", name="Documentación y Certificados",
         categorias={"Certificaciones": ["PADI", "Seguros", "Licencias"],
                     "Archivo": ["Partes de inmersión", "Consentimientos"]},
         servicios=["Registro PADI", "Seguros de buceo", "Archivo digital"],
         causas=["tramite_pendiente", "documentacion_incompleta", "renovacion"]),
    dict(key="FIN", name="Administración",
         categorias={"Facturación": ["Clientes", "Proveedores", "Abonos"],
                     "Tesorería": ["Cobros", "Pagos", "Remesas"]},
         servicios=["ERP", "Banca", "Gestoría"],
         causas=["error_factura", "retraso_pago", "conciliacion"]),
    dict(key="EXP", name="Expediciones y Viajes",
         categorias={"Viajes": ["Maldivas", "Mar Rojo", "Cenotes"],
                     "Logística": ["Vuelos", "Hotel", "Liveaboard"]},
         servicios=["Viajes organizados", "Expediciones técnicas"],
         causas=["operador_externo", "documentacion", "meteorologia"]),
]

TITLES = {
    "incidencia": [
        "El {s} no responde desde esta mañana", "Fallo intermitente en {s}",
        "{s} fuera de servicio tras la última salida", "Alarma activada en {s}",
        "Error al acceder a {s}", "{s} con funcionamiento degradado",
        "Se ha detectado una anomalía en {s}", "{s} devuelve errores al usarse",
    ],
    "peticion": [
        "Alta de nuevo usuario para {s}", "Solicitud de {s} para el fin de semana",
        "Necesitamos ampliar {s}", "Revisión programada de {s}",
        "Petición de {s} para grupo del sábado", "Cambio de configuración en {s}",
    ],
    "problema": [
        "Reincidencia de fallos en {s}", "Análisis de causa raíz en {s}",
        "{s} falla cada vez más a menudo", "Patrón de errores repetidos en {s}",
    ],
    "tarea": [
        "Actualizar documentación de {s}", "Revisar inventario de {s}",
        "Preparar {s} para temporada alta", "Comprobar estado de {s}",
    ],
}

COMMENTS_PUB = [
    "Estamos revisando el caso, os avisamos en cuanto tengamos diagnóstico.",
    "Confirmado el problema, trabajando en la solución.",
    "Hemos contactado con el proveedor, pendientes de respuesta.",
    "Solución aplicada, queda a la espera de validación.",
    "Todo correcto por nuestra parte, cerramos incidencia.",
]
COMMENTS_INT = [
    "Nota: revisar con el responsable de zona antes de escalar.",
    "Interno: este caso se repite, abrir problema si recurre.",
    "Pendiente de pieza, ETA 48h.",
    "Escalado a L2 — falta contexto del cliente.",
]
CLIENTS = ["Club Náutico Ría", "Escuela Viento Sur", "Grupo Coral", "Freelance",
           "Hotel Miramar", "Asociación Mareas"]
PROVIDERS = ["Aqualung Ibérica", "Cressi Sub", "Gases Técnicos SL", "Marina Parts"]
LOCATIONS = ["Centro principal", "Base de puerto", "Delegación norte", "Aula de formación"]
CCS = ["CC-100 Operaciones", "CC-200 Formación", "CC-300 Comercial", "CC-400 Admin"]

SLA_BY_PRIO = {"critica": (15, 240), "alta": (30, 480), "normal": (120, 1440), "baja": (480, 4320)}
TTR_H = {"critica": (1, 12), "alta": (4, 48), "normal": (12, 120), "baja": (24, 240)}


def wchoice(pairs):
    vals, w = zip(*pairs)
    return random.choices(vals, weights=w)[0]


def dt_shift(t, hours=None, minutes=None, days=None, seconds=None):
    return t + timedelta(hours=hours or 0, minutes=minutes or 0,
                         days=days or 0, seconds=seconds or 0)


def main():
    db = SessionLocal()
    try:
        with tenant_scope(TENANT_ID):
            users = db.query(User).filter(User.is_active.is_(True)).all()
            agents = db.query(Agent).filter(Agent.enabled.is_(True)).all()
            print(f"actores: {len(users)} usuarios, {len(agents)} agentes")

            cal = db.query(TicketCalendar).filter(TicketCalendar.name == "Oficina Madrid").first()
            if cal is None:
                cal = TicketCalendar(
                    name="Oficina Madrid", timezone="Europe/Madrid",
                    schedule={"dias": {str(d): [{"desde": "08:00", "hasta": "18:00"}]
                                       for d in range(5)}, "festivos": []})
                db.add(cal); db.flush()
            print("calendario:", cal.name)

            made_projects = 0
            all_tickets: list = []
            for spec in PROJECTS:
                if db.query(TicketProject).filter(TicketProject.key == spec["key"]).first():
                    print(f"proyecto {spec['key']} ya existe — omitido")
                    continue
                catalogs = dict(BASE_CATALOGS)
                catalogs["categorias"] = spec["categorias"]
                catalogs["servicios"] = spec["servicios"]
                catalogs["causas_raiz"] = spec["causas"]
                p = TicketProject(
                    key=spec["key"], name=spec["name"],
                    description=f"Proyecto demo {spec['name']} (depto. Subacuático)",
                    workflow=dict(DEFAULT_WORKFLOW), catalogs=catalogs,
                    reopen_window_days=30, department_id=DEPT_ID,
                    default_calendar_id=cal.id)
                db.add(p); db.flush()
                for prio, (resp, res) in SLA_BY_PRIO.items():
                    db.add(TicketSlaPolicy(
                        project_id=p.id, priority=prio, calendar_id=cal.id,
                        response_min=resp, resolution_min=res, warn_pct=75, escalate_pct=90))
                db.flush()

                tickets = [gen_ticket(db, p, i + 1, users, agents) for i in range(N_TICKETS)]
                db.add_all(tickets)
                db.flush()
                all_tickets.extend(tickets)
                # Vínculos: 3% duplicados + 2% recurrencias dentro del proyecto.
                for _ in range(max(1, N_TICKETS // 40)):
                    a, b = random.sample(tickets, 2)
                    db.add(TicketLink(from_id=a.id, to_id=b.id, kind="duplica"))
                for _ in range(max(1, N_TICKETS // 60)):
                    a, b = random.sample(tickets, 2)
                    db.add(TicketLink(from_id=a.id, to_id=b.id, kind="recurrencia"))
                db.commit()
                made_projects += 1
                print(f"{p.key}: {N_TICKETS} tickets ({spec['name']})")

            # Flujos entre proyectos: ~1% de los tickets enlazan a otro proyecto
            # (duplica · relacionada · recurrencia) — alimenta el mapa de flujo.
            if len(all_tickets) >= 2:
                by_proj: dict[str, list] = {}
                for t in all_tickets:
                    by_proj.setdefault(str(t.project_id), []).append(t)
                keys = list(by_proj)
                for _ in range(max(4, len(all_tickets) // 100)):
                    ka, kb = random.sample(keys, 2)
                    a, b = random.choice(by_proj[ka]), random.choice(by_proj[kb])
                    db.add(TicketLink(from_id=a.id, to_id=b.id,
                                      kind=wchoice([("relacionada", 50), ("duplica", 30),
                                                    ("recurrencia", 20)])))
                db.commit()

            print(f"TOTAL: {made_projects} proyectos nuevos x {N_TICKETS} tickets")
    finally:
        db.close()


def gen_ticket(db, project, seq, users, agents):
    key = project.key
    type_ = wchoice([("incidencia", 45), ("peticion", 30), ("problema", 10), ("tarea", 15)])
    prio = wchoice([("critica", 8), ("alta", 27), ("normal", 50), ("baja", 15)])
    channel = wchoice([("correo", 35), ("consola", 25), ("telefono", 15),
                       ("monitorizacion", 15), ("agente", 10)])
    cats = project.catalogs["categorias"]
    has_cat = random.random() > 0.06
    cat = random.choice(list(cats)) if has_cat else None
    sub = random.choice(cats[cat]) if cat and cats[cat] else None
    service = random.choice(project.catalogs["servicios"]) if random.random() > 0.08 else None
    impact = wchoice([("alto", 20), ("medio", 55), ("bajo", 25)]) if type_ == "incidencia" else None
    urgency = wchoice([("alta", 25), ("media", 55), ("bajo", 20)])

    # Repartidor: 60% persona, 25% agente, 15% sistema (monitorización).
    r = random.random()
    ru = random.choice(users) if users and r < 0.60 else None
    ra = random.choice(agents) if agents and r >= 0.60 and r < 0.85 else None
    reporter_label = ru.display_name if ru else ra.name if ra else "Monitorización"
    # Asignado: 30% persona, 60% agente, 10% sin asignar.
    ar = random.random()
    au = random.choice(users) if users and ar < 0.30 else None
    aa = random.choice(agents) if agents and 0.30 <= ar < 0.90 else None
    assignee_label = au.display_name if au else aa.name if aa else ""

    # Fecha de creación: 0-120 días atrás, sesgo a horario laboral.
    age_d = int(wchoice([(random.randint(0, 30), 40),
                         (random.randint(31, 75), 35),
                         (random.randint(76, 120), 25)]))
    hour = random.randint(7, 18) if random.random() < 0.75 else random.randint(0, 23)
    t0 = NOW - timedelta(days=age_d, hours=random.randint(0, 5))
    t0 = t0.replace(hour=hour, minute=random.randint(0, 59), second=random.randint(0, 59))

    title = random.choice(TITLES[type_]).format(s=service or sub or cat or "el servicio")

    t = Ticket(
        id=uuid.uuid4(),
        code=f"{key}-{seq}", project_id=project.id, type=type_, title=title,
        department_id=project.department_id,
        description=f"Ticket demo {key}-{seq}: {title}. Prioridad {prio}, canal {channel}.",
        status="pendiente", priority=prio,
        points=random.choice([None, None, 1, 2, 3, 5, 8]),
        labels=random.sample(["demo", "subacuatico", "seed", "temporada"], k=random.randint(0, 2)),
        reporter_user_id=ru.id if ru else None,
        reporter_agent_id=ra.id if ra else None,
        reporter_label=reporter_label,
        source="cwp", channel=channel, category=cat, subcategory=sub,
        service=service, impact=impact, urgency=urgency,
        client=random.choice(CLIENTS) if random.random() < 0.7 else None,
        provider=random.choice(PROVIDERS) if type_ in ("incidencia", "problema") and random.random() < 0.4 else None,
        location=random.choice(LOCATIONS) if random.random() < 0.6 else None,
        cost_center=random.choice(CCS) if random.random() < 0.7 else None,
        requester_tz="Europe/Madrid",
        rank=random.random() * 1e6,
        created_at=t0, updated_at=t0,
    )
    if au: t.assignee_user_id, t.assignee_label = au.id, au.display_name
    if aa: t.assignee_agent_id, t.assignee_label = aa.id, aa.name

    events, comments, entries = [], [], []
    def ev(ts, kind, actor_kind="sistema", label="CWP", field=None, old=None, new=None, text=None):
        events.append(TicketEvent(
            ticket=t, kind=kind, actor_kind=actor_kind, actor_label=label,
            field=field, old_value=old, new_value=new, text=text, created_at=ts))
    def cm(ts, author, body, internal=False):
        comments.append(TicketComment(
            ticket=t, author_label=author.display_name if isinstance(author, User) else author.name,
            author_user_id=author.id if isinstance(author, User) else None,
            author_agent_id=author.id if isinstance(author, Agent) else None,
            body=body, internal=internal, created_at=ts))

    ev(t0, "creacion", "agente" if ra else "persona" if ru else "sistema",
       reporter_label, text=f"Ticket creado ({type_}, prioridad {prio})")

    # Desenlace según antigüedad: tickets viejos casi siempre resueltos.
    p_resolved = 0.15 if age_d < 2 else 0.55 if age_d < 10 else 0.8 if age_d < 45 else 0.92
    resolved = random.random() < p_resolved
    # Duración del ciclo en horas NATURALES a partir del objetivo laboral
    # (el calendario 8-18 L-V cubre ~30 % del tiempo natural → factor ~3.4).
    factor_nat = 3.4
    res_min = SLA_BY_PRIO[prio][1]
    span_h = res_min / 60 * factor_nat * random.uniform(0.10, 1.30) if resolved \
        else random.uniform(2, 120)
    t_end = t0 + timedelta(hours=span_h)          # resolución (o "hasta ahora")
    if not resolved and t_end > NOW:
        t_end = NOW - timedelta(hours=random.uniform(0, 6))
    fr = lambda a, b: t0 + timedelta(hours=span_h * random.uniform(a, b))

    cur = t0
    if assignee_label:
        cur = min(fr(0.01, 0.10), t_end)
        t.first_assigned_at = cur
        ev(cur, "asignacion", "sistema", "CWP", "assignee", "sin asignar", assignee_label)

    # Primera respuesta pública de persona (FRT) en el 80%.
    if users and random.random() < 0.80:
        responder = random.choice(users)
        frt_h = max(res_min and SLA_BY_PRIO[prio][0] / 60 * factor_nat * random.uniform(0.10, 1.20)
                    or 1, span_h * random.uniform(0.05, 0.25))
        cur = min(t0 + timedelta(hours=frt_h), t_end)
        t.first_response_at = cur
        cm(cur, responder, random.choice(COMMENTS_PUB))
        ev(cur, "primera_respuesta", "persona", responder.display_name,
           "first_response_at", None, cur.isoformat())

    # En curso.
    status = "pendiente"
    if random.random() < 0.9:
        cur = min(fr(0.10, 0.30), t_end)
        ev(cur, "transicion", "persona", assignee_label or reporter_label,
           "status", status, "en_curso")
        status = "en_curso"

    # Pausa por tercero en el 15% (tramo dentro del ciclo).
    paused_now = False
    pause_total = 0
    if status == "en_curso" and random.random() < 0.15:
        p_start = fr(0.30, 0.60)
        p_len = timedelta(hours=span_h * random.uniform(0.10, 0.30))
        if p_start < t_end:
            ev(p_start, "transicion", "persona", assignee_label or reporter_label,
               "status", status, "en_espera")
            ev(p_start, "sla_pausa", "sistema", "SLA", "sla", "corriendo", "pausado")
            p_end = min(p_start + p_len, t_end)
            pause_total += int((p_end - p_start).total_seconds())
            if resolved or random.random() < 0.6:
                ev(p_end, "transicion", "persona", assignee_label or reporter_label,
                   "status", "en_espera", "en_curso")
                ev(p_end, "sla_reanuda", "sistema", "SLA", "sla", "pausado", "corriendo")
            else:
                status = "en_espera"; paused_now = True
                t.sla_paused_at = p_end

    # Comentarios extra repartidos por el ciclo + posible reasignación.
    pool = agents + users
    for _ in range(random.randint(0, 4) if pool else 0):
        ts = fr(0.25, 0.90)
        if ts > t_end:
            continue
        author = random.choice(pool)
        internal = random.random() < 0.25
        cm(ts, author, random.choice(COMMENTS_INT if internal else COMMENTS_PUB), internal)
        ev(ts, "comentario", "agente" if isinstance(author, Agent) else "persona",
           author.name if isinstance(author, Agent) else author.display_name,
           text=(comments[-1].body)[:200])
    if assignee_label and random.random() < 0.15:
        new_asg = random.choice(agents) if agents else None
        if new_asg:
            ts = fr(0.30, 0.80)
            old = t.assignee_label
            t.assignee_agent_id, t.assignee_user_id, t.assignee_label = new_asg.id, None, new_asg.name
            ev(ts, "asignacion", "persona", old, "assignee", old, new_asg.name)

    cur = t_end
    if resolved:
        res_code = random.choice(BASE_CATALOGS["codigos_resolucion"])
        causa = random.choice(project.catalogs["causas_raiz"]) if res_code == "solucionado" else None
        ev(cur, "transicion", "persona", assignee_label or reporter_label,
           "status", status, "resuelto")
        t.resolved_at, t.resolution_code, t.root_cause = cur, res_code, causa
        status = "resuelto"

        if random.random() < 0.12:  # reapertura dentro de ventana
            motivo = random.choice(BASE_CATALOGS["motivos_reapertura"])
            mode = wchoice([("continuar", 70), ("reiniciar", 30)])
            cur = dt_shift(cur, hours=random.randint(1, 96))
            t.reopened_count, t.reopen_reason, t.reopen_mode = 1, motivo, mode
            ev(cur, "reapertura", "persona", reporter_label, "reapertura",
               "resuelto", "en_curso",
               f"motivo={motivo} · modo={mode} · ciclo 1")
            ev(cur, "transicion", "persona", reporter_label, "status", "resuelto", "en_curso")
            status = "en_curso"
            cur = dt_shift(cur, hours=random.uniform(2, 48))
            ev(cur, "transicion", "persona", assignee_label or reporter_label,
               "status", "en_curso", "resuelto")
            t.resolved_at = cur
            status = "resuelto"

        if random.random() < 0.6:
            cur = dt_shift(cur, hours=random.randint(2, 120))
            ev(cur, "transicion", "sistema", "Auto-cierre", "status", "resuelto", "cerrado")
            t.closed_at, status = cur, "cerrado"
            if random.random() < 0.55:  # CSAT al cierre
                t.csat_score = wchoice([(5, 45), (4, 30), (3, 15), (2, 7), (1, 3)])
                t.csat_comment = "Muy ágiles, gracias" if t.csat_score >= 4 else "Tardó más de lo esperado"
                t.csat_at = dt_shift(cur, hours=random.randint(1, 24))
                ev(t.csat_at, "csat", "persona", reporter_label, "csat", None, str(t.csat_score))
                cur = t.csat_at
    t.status = status
    t.pause_seconds = pause_total
    if paused_now:
        t.pause_work_seconds = 0
    else:
        t.pause_work_seconds = int(pause_total * 0.45)  # aprox. laboral
    t.updated_at = cur

    # SLA: plazos reales sobre el calendario del proyecto, desde la fecha creada.
    SLA.apply_sla(db, t)
    aw = SLA._aware
    if t.sla_response_due and t.first_response_at and aw(t.first_response_at) > aw(t.sla_response_due):
        t.sla_response_breached = True
        ev(t.sla_response_due.replace(tzinfo=None), "sla_incumplido", "sistema", "SLA",
           "sla_respuesta", None, "incumplido")
    if t.sla_resolution_due and aw(t.resolved_at or NOW) > aw(t.sla_resolution_due):
        t.sla_resolution_breached = True
        t.sla_breach_reason = "objetivo_excedido: tiempo de resolución sobre el compromiso"
        ev(t.sla_resolution_due.replace(tzinfo=None), "sla_incumplido", "sistema", "SLA",
           "sla_resolucion", None, "incumplido")

    # Imputaciones de esfuerzo en el ~35% (sobre tickets trabajados).
    if status != "pendiente" and random.random() < 0.35:
        for _ in range(random.randint(1, 3)):
            actor = aa or au
            entries.append(TicketTimeEntry(
                ticket_id=t.id,
                actor_agent_id=actor.id if isinstance(actor, Agent) else None,
                actor_user_id=actor.id if isinstance(actor, User) else None,
                actor_label=t.assignee_label or reporter_label,
                minutes=random.randint(15, 240),
                note=random.choice(["Diagnóstico", "Trabajo en campo", "Gestión con proveedor",
                                    "Documentación", "Revisión final"]),
                cost_center=t.cost_center,
                spent_at=t0 + timedelta(hours=random.randint(1, 96)),
            ))
    db.add_all(events + comments + entries)
    return t


if __name__ == "__main__":
    main()
