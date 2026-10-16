#!/usr/bin/env python3
"""
cwp_load.py — Parser y validador del paquete de organización (Subacuático · medio de buceo con afiliación).

En CWP la carga la hace backend/scripts/load_org_package.py reutilizando este parser.

Comandos:
  parse        Lee el paquete .md y genera build/bundle.json (no toca la base de datos)
  introspect   Muestra las tablas de CWP y sugiere un mapping.yaml
  plan         Simulación: qué se borraría y qué se cargaría (no modifica nada)
  backup       Copia de seguridad de las tablas afectadas
  apply        backup + limpieza + carga + verificación, en UNA transacción
  verify       Comprueba que lo cargado coincide con el paquete
  check        Preparación para arrancar: BD, Ollama, ComfyUI, MCP y estado por agente
  restore      Vuelve al estado de una copia JSON (atómico)

Uso típico:
  cp config.example.yaml config.yaml   # y editarlo
  python cwp_load.py plan
  python cwp_load.py apply             # pide confirmación escribiendo el id de la organización
  python cwp_load.py check --actualizar-estado
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

import yaml

BASE = Path(__file__).resolve().parent
NIVELES = ["N0", "N1", "N2", "N3"]
GUARDRAIL_IDS = {"KB-ORG-04", "KB-ORG-05", "KB-SEGURIDAD-ETICA"}


# ----------------------------------------------------------------------------- utilidades
def info(msg): print(f"  {msg}")
def ok(msg): print(f"  ✔ {msg}")
def warn(msg): print(f"  ⚠ {msg}")
def err(msg): print(f"  ✖ {msg}", file=sys.stderr)
def titulo(msg): print(f"\n== {msg} ==")


def cargar_yaml(p: Path):
    with open(p, encoding="utf-8") as f:
        return yaml.safe_load(f)


def cargar_config(ruta: str | None) -> dict:
    p = Path(ruta) if ruta else BASE / "config.yaml"
    if not p.exists():
        p = BASE / "config.example.yaml"
        warn(f"No existe config.yaml; uso {p.name}")
    cfg = cargar_yaml(p) or {}
    cfg.setdefault("base_datos", {})
    if os.environ.get("CWP_DSN"):
        cfg["base_datos"]["dsn"] = os.environ["CWP_DSN"]
    cfg["_ruta"] = str(p)
    return cfg


def frontmatter(texto: str) -> tuple[dict, str]:
    if not texto.startswith("---"):
        return {}, texto
    fin = texto.find("\n---", 3)
    fm = yaml.safe_load(texto[3:fin]) or {}
    cuerpo = texto[fin + 4:].lstrip("\n")
    return fm, cuerpo


def seccion(cuerpo: str, encabezado_regex: str) -> str | None:
    """Devuelve el contenido de una sección '## ...' hasta la siguiente '## '."""
    m = re.search(rf"^##\s+{encabezado_regex}.*?$", cuerpo, re.M)
    if not m:
        return None
    resto = cuerpo[m.end():]
    n = re.search(r"^##\s+", resto, re.M)
    return resto[: n.start()] if n else resto


def filas_tabla(texto: str) -> list[list[str]]:
    filas = []
    for linea in texto.splitlines():
        linea = linea.strip()
        if not linea.startswith("|") or re.match(r"^\|[\s\-:|]+\|$", linea):
            continue
        filas.append([c.strip() for c in linea.strip("|").split("|")])
    return filas


def lista(v) -> list:
    if v is None:
        return []
    return v if isinstance(v, list) else [v]


# ----------------------------------------------------------------------------- parser del paquete
class Paquete:
    def __init__(self, raiz: Path, cfg: dict):
        self.raiz = raiz
        self.cfg = cfg
        self.docs: dict[str, tuple[dict, str, Path]] = {}
        for p in sorted(raiz.rglob("*.md")):
            fm, cuerpo = frontmatter(p.read_text(encoding="utf-8"))
            if fm.get("id"):
                self.docs[fm["id"]] = (fm, cuerpo, p)

    def rel(self, p: Path) -> str:
        return str(p.relative_to(self.raiz))

    # --- organización
    def organizacion(self) -> dict:
        fm, cuerpo, p = next((d for d in self.docs.values() if d[0].get("tipo") == "paquete-organizacion"))
        return {"id": fm["id"], "name": fm["nombre"], "description": cuerpo.split("\n\n")[1] if "\n\n" in cuerpo else "",
                "version": str(fm.get("version")), "active": True,
                "metadata": {"plataforma": fm.get("plataforma_destino"), "fecha": str(fm.get("fecha")), "idioma": fm.get("idioma")}}

    # --- roles humanos
    def humanos(self, org_id: str) -> list[dict]:
        _, cuerpo, _ = self.docs["KB-ORG-03"]
        asignados = self.cfg.get("humanos") or {}
        res = []
        for m in re.finditer(r"^##\s+(HUM-\d\d)\s+·\s+(.+)$", cuerpo, re.M):
            hid, nombre = m.group(1), m.group(2).strip()
            resto = cuerpo[m.end():]
            fin = re.search(r"^(---|##\s)", resto, re.M)
            desc = (resto[: fin.start()] if fin else resto).strip()
            res.append({"id": hid, "org_id": org_id, "name": nombre, "description": desc,
                        "assigned_user": asignados.get(hid), "external": "extern" in nombre.lower(),
                        "metadata": {}})
        return res

    # --- MCP
    def mcps(self, org_id: str) -> list[dict]:
        endpoints = self.cfg.get("mcp_endpoints") or {}
        res = []
        for mid, (fm, cuerpo, p) in self.docs.items():
            if fm.get("tipo") != "mcp":
                continue
            tools = []
            for f in filas_tabla(seccion(cuerpo, "Tools") or ""):
                if f[0].lower() == "tool":
                    continue
                gob = f[3].strip("` ").lower() if len(f) > 3 else ""
                tools.append({"tool": f[0].strip("`"), "descripcion": f[1],
                              "requiere_token": "sí" in f[2].lower() or "si" == f[2].lower().strip("* "),
                              "governance": gob if gob in ("read", "write", "external", "legacy") else ""})
            ep = endpoints.get(mid) or fm.get("endpoint")
            res.append({"id": mid, "org_id": org_id, "name": fm["nombre"], "origin": fm.get("origen"),
                        "endpoint": ep, "status": "configurado" if ep else "pendiente",
                        "requires_approval": str(fm.get("requiere_aprobacion")).lower() in ("si", "sí", "true"),
                        "tools": tools, "content_md": cuerpo, "version": str(fm.get("version"))})
        return res

    # --- skills
    def skills(self, org_id: str) -> list[dict]:
        res = []
        for sid, (fm, cuerpo, p) in self.docs.items():
            if fm.get("tipo") != "skill":
                continue
            res.append({"id": sid, "org_id": org_id, "name": fm["nombre"], "category": fm.get("categoria"),
                        "risk": fm.get("riesgo"), "required_mcps": lista(fm.get("mcp_requeridos")),
                        "optional_mcps": lista(fm.get("mcp_opcionales")), "content_md": cuerpo,
                        "version": str(fm.get("version"))})
        return res

    # --- guardarraíles compilados
    def _lineas_rojas(self) -> str:
        _, cuerpo, _ = self.docs["KB-ORG-04"]
        lr = seccion(cuerpo, r"2\.") or ""
        esc = seccion(cuerpo, r"4\.") or ""
        _, seg, _ = self.docs["KB-SEGURIDAD-ETICA"]
        nunca = seccion(seg, r"1\.") or ""
        return ("\n\n### Líneas rojas (KB-ORG-04): NUNCA, en ningún nivel de autonomía\n" + lr.strip() +
                "\n\n### Escalado\n" + esc.strip() +
                "\n\n### Seguridad del buceo, ética y transparencia (KB-SEGURIDAD-ETICA §1): NUNCA\n" + nunca.strip().replace("### ", "#### "))

    # --- agentes
    def agentes(self, org_id: str) -> tuple[list[dict], list[dict], list[dict]]:
        forzar = (self.cfg.get("autonomia") or {}).get("forzar_nivel")
        perfiles = ((self.cfg.get("modelos") or {}).get("perfiles")) or {}
        perfil_de = {a: {"perfil": k, "temperatura": v.get("temperatura")} for k, v in perfiles.items() for a in v.get("agentes", [])}
        compilar = self.cfg.get("compilar_prompts", True)
        anexo = self._lineas_rojas() if compilar else ""
        estado = self.cfg.get("estado_agentes", "detenido")
        agentes, a_sk, a_mcp = [], [], []
        for aid, (fm, cuerpo, p) in sorted(self.docs.items()):
            if fm.get("tipo") != "agente":
                continue
            m = re.search(r"##\s+System prompt.*?```(?:text)?\n(.*?)```", cuerpo, re.S)
            prompt = m.group(1).strip() if m else ""
            especificos = (seccion(cuerpo, "Guardarraíles específicos") or "").strip()
            if compilar:
                prompt = prompt + (f"\n\n### Guardarraíles específicos de {aid}\n{especificos}" if especificos else "") + anexo
            maxn = fm.get("autonomia_maxima", "N0")
            nivel = fm.get("autonomia_inicial", "N0")
            if forzar:
                nivel = NIVELES[min(NIVELES.index(forzar), NIVELES.index(maxn))]
            sup = re.match(r"(HUM-\d\d)", str(fm.get("supervisor_humano", "")))
            agentes.append({"id": aid, "org_id": org_id, "name": fm["nombre"], "alias": fm.get("alias"),
                            "area": fm.get("area") or fm.get("departamento"),
                            "supervisor_role_id": sup.group(1) if sup else None,
                            "autonomy_max": maxn, "autonomy_level": nivel,
                            "veto": bool(fm.get("derecho_de_veto", False)),
                            "system_prompt": prompt, "instructions_md": cuerpo,
                            "knowledge": lista(fm.get("conocimiento")),
                            "model_profile": perfil_de.get(aid, {}), "status": estado,
                            "limits": fm.get("limites") if isinstance(fm.get("limites"), dict) else {},
                            "version": str(fm.get("version"))})
            for s in lista(fm.get("skills")):
                a_sk.append({"agent_id": aid, "skill_id": s})
            # permisos (scopes) desde la tabla "MCP y permisos"
            scopes: dict[str, list[str]] = {}
            sec = seccion(cuerpo, "MCP y permisos") or ""
            for f in filas_tabla(sec):
                if f[0].upper() == "MCP" or len(f) < 2:
                    continue
                for mid in re.findall(r"MCP-[A-Z-]+[A-Z]", f[0]):
                    scopes.setdefault(mid, []).extend(re.findall(r"`([^`]+)`", f[1]) or [f[1]])
            for mid, sc in re.findall(r"`(MCP-[A-Z-]+[A-Z]):([^`]+)`", sec):   # formato en prosa
                scopes.setdefault(mid, []).append(sc)
            for mid in lista(fm.get("mcp")):
                a_mcp.append({"agent_id": aid, "mcp_id": mid, "scopes": scopes.get(mid) or ["lectura"]})
        return agentes, a_sk, a_mcp

    # --- conocimiento
    def conocimiento(self, org_id: str) -> tuple[list[dict], list[dict]]:
        docs, chunks = [], []
        col_por_carpeta = {"00-organizacion": "organizacion", "04-conocimiento": "conocimiento",
                           "05-procedimientos": "procedimientos", "06-plantillas": "plantillas",
                           "02-skills": "catalogos", "03-mcp": "catalogos", ".": "organizacion"}
        for did, (fm, cuerpo, p) in sorted(self.docs.items()):
            tipo = fm.get("tipo")
            if tipo in ("agente", "skill", "mcp", "documentacion-proyecto"):
                continue
            carpeta = p.parent.name if p.parent != self.raiz else "."
            docs.append({"id": did, "org_id": org_id, "doc_type": tipo, "title": fm.get("nombre"),
                         "collection": col_por_carpeta.get(carpeta, "conocimiento"),
                         "is_guardrail": tipo == "politica-plataforma" or did in GUARDRAIL_IDS,
                         "source_path": self.rel(p), "content_md": cuerpo, "version": str(fm.get("version"))})
            for i, (h, c) in enumerate(trocear(cuerpo)):
                chunks.append({"doc_id": did, "chunk_index": i, "heading": h, "content": c, "embedding": None})
        return docs, chunks

    # --- eventos
    def eventos(self, org_id: str) -> list[dict]:
        _, cuerpo, _ = self.docs["KB-ORG-05"]
        sec = seccion(cuerpo, r"4\.") or ""
        res = []
        for f in filas_tabla(sec):
            if f[0].lower().startswith("evento"):
                continue
            for ev in re.findall(r"`([^`]+)`", f[0]):
                res.append({"org_id": org_id, "event": ev,
                            "publishers": re.findall(r"DW-\d\d|MCP-[A-Z-]+[A-Z]|CWP|Kiril", f[1]),
                            "subscribers": re.findall(r"DW-\d\d|HUM-\d\d|CWP|Kiril", f[2]),
                            "action": f[3] if len(f) > 3 else None})
        return res

    # --- canales del bus de mensajería (CWP 3.2): tabla «Canales» de KB-ORG-05
    def canales(self, org_id: str) -> list[dict]:
        if "KB-ORG-05" not in self.docs:
            return []
        _, cuerpo, _ = self.docs["KB-ORG-05"]
        sec = seccion(cuerpo, r"\d+\.\s+Canales") or ""
        res = []
        for f in filas_tabla(sec):
            if f[0].lower().startswith("canal") or len(f) < 4:
                continue
            slug = re.findall(r"`#?([a-z0-9-]+)`", f[0])
            if not slug:
                continue
            res.append({"org_id": org_id, "slug": slug[0], "name": f[1].strip("* "),
                        "subscribers": re.findall(r"DW-\d\d", f[2]),
                        "requires_approval": f[3].strip("* ").lower().startswith(("sí", "si")),
                        "description": f[4] if len(f) > 4 else None})
        return res

    # --- tipos de pieza
    def tipos_pieza(self, org_id: str) -> list[dict]:
        if "KB-TIPOS-PIEZA" not in self.docs:
            return []
        _, cuerpo, _ = self.docs["KB-TIPOS-PIEZA"]
        res = []
        for f in filas_tabla(cuerpo):
            m = re.match(r"`([a-z_]+)`", f[0])
            if not m or len(f) < 6:
                continue
            res.append({"id": m.group(1), "org_id": org_id, "line": f[1],
                        "chain": [x.strip() for x in re.split(r"·|\+", f[2]) if x.strip()],
                        "approval": f[3], "max_autonomy": f[4], "label_rule": f[5]})
        return res

    # --- triggers
    def triggers(self, org_id: str) -> list[dict]:
        p = BASE / "triggers.yaml"
        if not p.exists():
            return []
        activar = bool(self.cfg.get("activar_triggers", False))
        return [{"id": t["id"], "org_id": org_id, "agent_id": t["agent"], "cron": t["cron"],
                 "timezone": t.get("timezone", "Europe/Madrid"), "task": t["task"], "enabled": activar}
                for t in cargar_yaml(p) or []]

    # --- bundle completo
    def bundle(self) -> dict:
        org = self.organizacion()
        oid = org["id"]
        agentes, a_sk, a_mcp = self.agentes(oid)
        docs, chunks = self.conocimiento(oid)
        return {"organization": [org], "human_role": self.humanos(oid), "mcp_server": self.mcps(oid),
                "skill": self.skills(oid), "agent": agentes, "agent_skill": a_sk, "agent_mcp": a_mcp,
                "knowledge_doc": docs, "knowledge_chunk": chunks, "event_subscription": self.eventos(oid),
                "piece_type": self.tipos_pieza(oid), "trigger": self.triggers(oid),
                "bus_channel": self.canales(oid)}


def trocear(md: str, maximo: int = 1800) -> list[tuple[str, str]]:
    partes, actual, cab = [], [], ""
    for linea in md.splitlines():
        if re.match(r"^#{1,3}\s", linea) and actual:
            partes.append((cab, "\n".join(actual).strip()))
            actual = []
        if re.match(r"^#{1,3}\s", linea):
            cab = linea.lstrip("# ").strip()
        actual.append(linea)
    if actual:
        partes.append((cab, "\n".join(actual).strip()))
    res = []
    for cab, txt in partes:
        if not txt:
            continue
        while len(txt) > maximo:
            corte = txt.rfind("\n\n", 0, maximo)
            corte = corte if corte > maximo // 3 else maximo
            res.append((cab, txt[:corte].strip()))
            txt = txt[corte:].strip()
        res.append((cab, txt))
    return res


def validar_bundle(b: dict) -> list[str]:
    errores = []
    ids = {e: {r.get("id") for r in b[e]} for e in ("human_role", "mcp_server", "skill", "agent", "knowledge_doc")}
    for a in b["agent"]:
        if not a["system_prompt"]:
            errores.append(f"{a['id']}: sin system prompt")
        if a["supervisor_role_id"] not in ids["human_role"]:
            errores.append(f"{a['id']}: supervisor {a['supervisor_role_id']} inexistente")
        if NIVELES.index(a["autonomy_level"]) > NIVELES.index(a["autonomy_max"]):
            errores.append(f"{a['id']}: autonomía por encima del máximo")
    for r in b["agent_skill"]:
        if r["skill_id"] not in ids["skill"]:
            errores.append(f"{r['agent_id']}: skill {r['skill_id']} inexistente")
    for r in b["agent_mcp"]:
        if r["mcp_id"] not in ids["mcp_server"]:
            errores.append(f"{r['agent_id']}: MCP {r['mcp_id']} inexistente")
    mcps_de = {}
    for r in b["agent_mcp"]:
        mcps_de.setdefault(r["agent_id"], set()).add(r["mcp_id"])
    skill_req = {s["id"]: set(s["required_mcps"]) for s in b["skill"]}
    for r in b["agent_skill"]:
        falta = skill_req.get(r["skill_id"], set()) - mcps_de.get(r["agent_id"], set())
        if falta:
            errores.append(f"{r['agent_id']} usa {r['skill_id']} sin {sorted(falta)}")
    for t in b["trigger"]:
        if t["agent_id"] not in ids["agent"]:
            errores.append(f"trigger {t['id']}: agente {t['agent_id']} inexistente")
    for e in b["event_subscription"]:
        for s in e["subscribers"]:
            if s.startswith("DW-") and s not in ids["agent"]:
                errores.append(f"evento {e['event']}: suscriptor {s} inexistente")
    for c in b.get("bus_channel") or []:
        for s in c["subscribers"]:
            if s not in ids["agent"]:
                errores.append(f"canal {c['slug']}: suscriptor {s} inexistente")
        if not c["subscribers"]:
            errores.append(f"canal {c['slug']}: sin suscriptores")
    faltan_g = GUARDRAIL_IDS - ids["knowledge_doc"]
    if faltan_g:
        errores.append(f"faltan guardarraíles {faltan_g}")
    return errores


# ----------------------------------------------------------------------------- base de datos
def conectar(cfg):
    import psycopg
    dsn = cfg["base_datos"].get("dsn")
    if not dsn:
        sys.exit("Falta el DSN (config.yaml base_datos.dsn o variable CWP_DSN)")
    return psycopg.connect(dsn, autocommit=False)


def tabla_partes(t: str) -> tuple[str, str]:
    return tuple(t.split(".", 1)) if "." in t else ("public", t)


def columnas_de(conn, tabla: str) -> dict[str, str] | None:
    esq, nom = tabla_partes(tabla)
    with conn.cursor() as cur:
        cur.execute("""SELECT column_name, data_type, udt_name FROM information_schema.columns
                       WHERE table_schema=%s AND table_name=%s""", (esq, nom))
        filas = cur.fetchall()
    return {c: (u if d == "USER-DEFINED" else d) for c, d, u in filas} or None


def qident(t: str) -> str:
    return ".".join('"' + p.replace('"', '""') + '"' for p in t.split("."))


def adaptar(valor, tipo: str):
    from psycopg.types.json import Jsonb, Json
    if valor is None:
        return None
    if tipo == "jsonb":
        return Jsonb(valor)
    if tipo == "json":
        return Json(valor)
    if tipo == "vector":
        return "[" + ",".join(str(float(x)) for x in valor) + "]" if isinstance(valor, list) else valor
    if tipo == "ARRAY":
        return valor if isinstance(valor, list) else [valor]
    if tipo == "boolean":
        return bool(valor)
    if isinstance(valor, (dict, list)):
        return json.dumps(valor, ensure_ascii=False)
    return valor


def asegurar_esquema(conn, cfg, mapping):
    faltan = [e["table"] for e in mapping["entities"].values() if e.get("table") and columnas_de(conn, e["table"]) is None]
    if not faltan:
        return
    if not cfg["base_datos"].get("crear_esquema_referencia", True):
        sys.exit(f"Faltan tablas {faltan} y crear_esquema_referencia=false. Ajusta mapping.yaml.")
    info(f"Creando esquema de referencia (faltaban {len(faltan)} tablas)")
    with conn.cursor() as cur:
        cur.execute((BASE / "schema.sql").read_text(encoding="utf-8"))


def contar(conn, tabla: str, filtro: tuple[str, str] | None = None) -> int | None:
    if columnas_de(conn, tabla) is None:
        return None
    with conn.cursor() as cur:
        if filtro:
            cur.execute(f"SELECT count(*) FROM {qident(tabla)} WHERE {qident(filtro[0])} = %s", (filtro[1],))
        else:
            cur.execute(f"SELECT count(*) FROM {qident(tabla)}")
        return cur.fetchone()[0]


def plan_limpieza(conn, cfg, mapping, org_id) -> list[tuple[str, int | None, tuple | None]]:
    w = mapping.get("wipe", {})
    alcance = w.get("scope", "all")
    res = []
    for t in w.get("extra_tables", []) or []:
        res.append((t, contar(conn, t), None))
    for ent in w.get("order", []):
        e = mapping["entities"].get(ent) or {}
        t = e.get("table")
        if not t:
            continue
        filtro = None
        if alcance == "org":
            col = e["columns"].get("org_id") or (e["columns"].get("id") if ent == "organization" else None)
            if col:
                filtro = (col, org_id)
            elif e.get("parent"):
                filtro = ("__parent__", ent)
        res.append((t, contar(conn, t, filtro if filtro and filtro[0] != "__parent__" else None), filtro))
    return res


def referencias_externas(conn, mapping) -> list[tuple[str, str]]:
    """Tablas NO incluidas en la limpieza que tienen claves foráneas hacia tablas que se van a vaciar."""
    limpiar = {e["table"] for e in mapping["entities"].values() if e.get("table")}
    limpiar |= set((mapping.get("wipe") or {}).get("extra_tables") or [])
    norm = lambda t: t if "." in t else f"public.{t}"
    limpiar = {norm(t) for t in limpiar}
    with conn.cursor() as cur:
        cur.execute("""SELECT cn.nspname||'.'||c.relname, rn.nspname||'.'||r.relname
                       FROM pg_constraint k
                       JOIN pg_class c ON c.oid=k.conrelid JOIN pg_namespace cn ON cn.oid=c.relnamespace
                       JOIN pg_class r ON r.oid=k.confrelid JOIN pg_namespace rn ON rn.oid=r.relnamespace
                       WHERE k.contype='f' AND k.confdeltype NOT IN ('c','n','d')""")
        return sorted({(o, d) for o, d in cur.fetchall() if d in limpiar and o not in limpiar})


def ejecutar_limpieza(conn, mapping, pasos, org_id, docs_ids):
    with conn.cursor() as cur:
        for tabla, n, filtro in pasos:
            if n is None:
                warn(f"{tabla}: no existe, se omite")
                continue
            if filtro is None:
                cur.execute(f"DELETE FROM {qident(tabla)}")
            elif filtro[0] == "__parent__":
                e = mapping["entities"][filtro[1]]
                pf = e["parent"]["field"]
                cur.execute(f"DELETE FROM {qident(tabla)} WHERE {qident(e['columns'][pf])} = ANY(%s)", (docs_ids,))
            else:
                cur.execute(f"DELETE FROM {qident(tabla)} WHERE {qident(filtro[0])} = %s", (filtro[1],))
            info(f"limpiada {tabla}: {cur.rowcount} filas")


def insertar(conn, mapping, bundle) -> dict[str, int]:
    orden = ["organization", "human_role", "mcp_server", "skill", "agent", "agent_skill", "agent_mcp",
             "knowledge_doc", "knowledge_chunk", "event_subscription", "piece_type", "trigger"]
    totales = {}
    for ent in orden:
        e = mapping["entities"].get(ent) or {}
        t = e.get("table")
        if not t:
            warn(f"{ent}: sin tabla en mapping, no se carga")
            continue
        cols_bd = columnas_de(conn, t)
        if cols_bd is None:
            raise RuntimeError(f"La tabla {t} no existe")
        campos = [(c, col) for c, col in e["columns"].items() if col]
        desconocidas = [col for _, col in campos if col not in cols_bd]
        if desconocidas:
            raise RuntimeError(f"{t}: columnas inexistentes {desconocidas} (revisa mapping.yaml)")
        sql = (f"INSERT INTO {qident(t)} ({', '.join(qident(col) for _, col in campos)}) "
               f"VALUES ({', '.join(['%s'] * len(campos))})")
        filas = bundle[ent]
        with conn.cursor() as cur:
            # borrado idempotente por clave (por si se ejecuta sin limpieza previa)
            clave = e.get("key")
            if isinstance(clave, str) and filas:
                cur.execute(f"DELETE FROM {qident(t)} WHERE {qident(e['columns'][clave])} = ANY(%s)",
                            ([r[clave] for r in filas],))
            elif isinstance(clave, list) and filas:
                for r in filas:
                    cur.execute(f"DELETE FROM {qident(t)} WHERE " + " AND ".join(f"{qident(e['columns'][k])} = %s" for k in clave),
                                [r[k] for k in clave])
            elif e.get("parent") and filas:
                pf = e["parent"]["field"]
                cur.execute(f"DELETE FROM {qident(t)} WHERE {qident(e['columns'][pf])} = ANY(%s)",
                            (sorted({r[pf] for r in filas}),))
            datos = [[adaptar(r.get(c), cols_bd[col]) for c, col in campos] for r in filas]
            if datos:
                cur.executemany(sql, datos)
        totales[ent] = len(filas)
        ok(f"{ent:<20} → {t:<28} {len(filas):>5} filas")
    return totales


def generar_embeddings(cfg, bundle):
    emb = (cfg.get("modelos") or {}).get("embeddings") or {}
    if not emb.get("activar"):
        return
    url, modelo = emb.get("url"), emb.get("modelo")
    if not (url and modelo):
        warn("Embeddings activados pero falta url o modelo; se omiten")
        return
    titulo(f"Embeddings con {modelo}")
    chunks = bundle["knowledge_chunk"]
    for i in range(0, len(chunks), 32):
        lote = chunks[i:i + 32]
        body = json.dumps({"model": modelo, "input": [f"{c['heading']}\n{c['content']}" for c in lote]}).encode()
        req = urllib.request.Request(url.rstrip("/") + "/api/embed", data=body, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=300) as r:
            vecs = json.loads(r.read())["embeddings"]
        for c, v in zip(lote, vecs):
            c["embedding"] = v
    ok(f"{len(chunks)} fragmentos con embedding")


def copia_seguridad(conn, cfg, mapping) -> Path:
    carpeta = BASE / (cfg.get("copia_seguridad") or {}).get("carpeta", "backups")
    carpeta.mkdir(parents=True, exist_ok=True)
    marca = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    tablas = [e["table"] for e in mapping["entities"].values() if e.get("table")]
    tablas += list((mapping.get("wipe") or {}).get("extra_tables") or [])
    existentes = [t for t in tablas if columnas_de(conn, t) is not None]
    usar_pgdump = (cfg.get("copia_seguridad") or {}).get("usar_pg_dump", True) and shutil.which("pg_dump")
    if usar_pgdump and existentes:
        dest_sql = carpeta / f"cwp-{marca}.sql"
        cmd = ["pg_dump", "--data-only", "--no-owner", "-f", str(dest_sql)]
        for t in existentes:
            cmd += ["-t", t]
        cmd.append(cfg["base_datos"]["dsn"])
        r = subprocess.run(cmd, capture_output=True, text=True)
        (ok if r.returncode == 0 else warn)(f"Copia pg_dump: {dest_sql}" if r.returncode == 0 else f"pg_dump falló: {r.stderr.strip()[:200]}")
    # La copia JSON se hace siempre: es la que usa `restore` (atómico)
    dest = carpeta / f"cwp-{marca}.json"
    volcado = {"_orden": existentes}
    with conn.cursor() as cur:
        for t in existentes:
            cur.execute(f"SELECT row_to_json(x) FROM {qident(t)} x")
            volcado[t] = [r[0] for r in cur.fetchall()]
    dest.write_text(json.dumps(volcado, ensure_ascii=False, default=str, indent=1), encoding="utf-8")
    ok(f"Copia JSON: {dest} ({sum(len(v) for k, v in volcado.items() if k != '_orden')} filas)")
    return dest


def restaurar(conn, mapping, fichero: Path):
    datos = json.loads(fichero.read_text(encoding="utf-8"))
    w = mapping.get("wipe") or {}
    orden_borrado = list(w.get("extra_tables") or []) + [mapping["entities"][e]["table"] for e in w.get("order", [])
                                                         if (mapping["entities"].get(e) or {}).get("table")]
    with conn.cursor() as cur:
        for t in orden_borrado:
            if columnas_de(conn, t) is not None:
                cur.execute(f"DELETE FROM {qident(t)}")
        for t in reversed(orden_borrado):
            filas = datos.get(t) or []
            if filas:
                cur.execute(f"INSERT INTO {qident(t)} SELECT * FROM json_populate_recordset(NULL::{qident(t)}, %s)",
                            (json.dumps(filas, ensure_ascii=False),))
                info(f"restaurada {t}: {len(filas)} filas")
        # reajustar secuencias
        for t in orden_borrado:
            cols = columnas_de(conn, t) or {}
            for c in cols:
                cur.execute("SELECT pg_get_serial_sequence(%s, %s)", (t, c))
                seq = cur.fetchone()[0]
                if seq:
                    cur.execute(f"SELECT setval(%s, coalesce((SELECT max({qident(c)}) FROM {qident(t)}), 0) + 1, false)", (seq,))


def verificar(conn, mapping, bundle) -> list[str]:
    fallos = []
    org_id = bundle["organization"][0]["id"]
    for ent, filas in bundle.items():
        e = mapping["entities"].get(ent) or {}
        t = e.get("table")
        if not t:
            continue
        col_org = e["columns"].get("org_id")
        if col_org:
            n = contar(conn, t, (col_org, org_id))
        elif isinstance(e.get("key"), list):
            col_a = e["columns"]["agent_id"]
            with conn.cursor() as cur:
                cur.execute(f"SELECT count(*) FROM {qident(t)} WHERE {qident(col_a)} = ANY(%s)",
                            ([a["id"] for a in bundle["agent"]],))
                n = cur.fetchone()[0]
        elif e.get("parent"):
            pf = e["columns"][e["parent"]["field"]]
            with conn.cursor() as cur:
                cur.execute(f"SELECT count(*) FROM {qident(t)} WHERE {qident(pf)} = ANY(%s)",
                            (sorted({r[e['parent']['field']] for r in filas}),))
                n = cur.fetchone()[0]
        else:
            n = contar(conn, t, (e["columns"]["id"], org_id))
        if n != len(filas):
            fallos.append(f"{ent}: esperado {len(filas)}, encontrado {n}")
    e = mapping["entities"]["agent"]
    with conn.cursor() as cur:
        cur.execute(f"SELECT {qident(e['columns']['id'])} FROM {qident(e['table'])} "
                    f"WHERE coalesce({qident(e['columns']['system_prompt'])}, '') = ''")
        vacios = [r[0] for r in cur.fetchall()]
    if vacios:
        fallos.append(f"agentes sin prompt: {vacios}")
    return fallos


# ----------------------------------------------------------------------------- comandos
def cmd_parse(args, cfg):
    titulo("Leyendo paquete")
    paq = Paquete((BASE / cfg.get("paquete", "paquete")).resolve(), cfg)
    b = paq.bundle()
    for k, v in b.items():
        info(f"{k:<20} {len(v):>5}")
    errores = validar_bundle(b)
    if errores:
        for e in errores:
            err(e)
        sys.exit("El paquete tiene errores de coherencia; no se continúa.")
    ok("Paquete coherente")
    salida = BASE / "build" / "bundle.json"
    salida.parent.mkdir(exist_ok=True)
    salida.write_text(json.dumps(b, ensure_ascii=False, indent=1), encoding="utf-8")
    ok(f"Bundle: {salida}")
    return b


def cmd_introspect(args, cfg):
    titulo("Tablas existentes en CWP")
    conn = conectar(cfg)
    with conn.cursor() as cur:
        cur.execute("""SELECT table_schema, table_name, string_agg(column_name || ':' || data_type, ', ' ORDER BY ordinal_position)
                       FROM information_schema.columns
                       WHERE table_schema NOT IN ('pg_catalog','information_schema')
                       GROUP BY 1,2 ORDER BY 1,2""")
        filas = cur.fetchall()
    claves = {"agent": r"agent|worker|dw", "skill": r"skill", "mcp_server": r"mcp|tool|connector",
              "knowledge_doc": r"knowledge|doc|kb", "human_role": r"role|rol|human|user",
              "organization": r"org|compan|empresa|tenant", "trigger": r"trigger|schedule|cron",
              "event_subscription": r"event|subscri", "piece_type": r"piece|content_type|pieza"}
    sugerencias = {}
    for esq, tab, cols in filas:
        print(f"  {esq}.{tab}\n      {cols}")
        for ent, rx in claves.items():
            if re.search(rx, tab, re.I):
                sugerencias.setdefault(ent, []).append(f"{esq}.{tab}")
    destino = BASE / "build" / "cwp_schema.txt"
    destino.parent.mkdir(exist_ok=True)
    destino.write_text("\n".join(f"{e}.{t}: {c}" for e, t, c in filas), encoding="utf-8")
    titulo("Sugerencias para mapping.yaml")
    for ent, tabs in sugerencias.items():
        info(f"{ent:<20} ← {', '.join(tabs)}")
    ok(f"Esquema completo guardado en {destino}")


def _preparar(args, cfg):
    mapping = cargar_yaml(Path(args.mapping) if args.mapping else BASE / "mapping.yaml")
    b = cmd_parse(args, cfg)
    return mapping, b


def cmd_plan(args, cfg):
    mapping, b = _preparar(args, cfg)
    conn = conectar(cfg)
    titulo(f"Limpieza prevista (scope={mapping.get('wipe', {}).get('scope', 'all')})")
    for t, n, _ in plan_limpieza(conn, cfg, mapping, b["organization"][0]["id"]):
        info(f"{t:<32} {'(no existe)' if n is None else f'{n} filas se borrarían'}")
    for origen, destino in referencias_externas(conn, mapping):
        warn(f"{origen} referencia a {destino} y no está en wipe.extra_tables: la limpieza fallará si tiene filas. "
             f"Añádela a mapping.yaml → wipe.extra_tables")
    titulo("Carga prevista")
    for ent, filas in b.items():
        t = (mapping["entities"].get(ent) or {}).get("table")
        info(f"{ent:<20} → {t or '(no se carga)':<28} {len(filas):>5}")
    conn.rollback()
    print("\nNada se ha modificado. Para ejecutar: python cwp_load.py apply")


def cmd_backup(args, cfg):
    mapping = cargar_yaml(Path(args.mapping) if args.mapping else BASE / "mapping.yaml")
    conn = conectar(cfg)
    titulo("Copia de seguridad")
    copia_seguridad(conn, cfg, mapping)


def cmd_apply(args, cfg):
    mapping, b = _preparar(args, cfg)
    org_id = b["organization"][0]["id"]
    generar_embeddings(cfg, b)
    conn = conectar(cfg)
    asegurar_esquema(conn, cfg, mapping)
    conn.commit()
    pasos = plan_limpieza(conn, cfg, mapping, org_id)
    bloqueos = [(o, d) for o, d in referencias_externas(conn, mapping) if (contar(conn, o) or 0) > 0]
    if bloqueos:
        for o, d in bloqueos:
            err(f"{o} tiene filas que referencian {d}. Añádela a mapping.yaml → wipe.extra_tables (se vaciará antes).")
        sys.exit("No se inicia la limpieza para no dejar CWP a medias.")
    titulo("Se va a BORRAR")
    for t, n, _ in pasos:
        info(f"{t:<32} {'(no existe)' if n is None else f'{n} filas'}")
    if not args.yes:
        resp = input(f"\nEscribe el id de la nueva organización ({org_id}) para confirmar: ").strip()
        if resp != org_id:
            sys.exit("Cancelado.")
    if not args.sin_copia:
        titulo("Copia de seguridad")
        copia_seguridad(conn, cfg, mapping)
    titulo("Limpieza + carga (transacción única)")
    try:
        ejecutar_limpieza(conn, mapping, pasos, org_id, [d["id"] for d in b["knowledge_doc"]])
        insertar(conn, mapping, b)
        fallos = verificar(conn, mapping, b)
        if fallos:
            raise RuntimeError("Verificación fallida: " + "; ".join(fallos))
        if args.ensayo:
            conn.rollback()
            ok("Ensayo completo sin errores: transacción revertida (nada ha cambiado)")
            return
        conn.commit()
    except Exception as e:
        conn.rollback()
        err(f"{e}")
        sys.exit("Se ha revertido todo. La base de datos queda como estaba.")
    ok("Carga confirmada y verificada")
    resumen_arranque(b, cfg)


def cmd_restore(args, cfg):
    mapping = cargar_yaml(Path(args.mapping) if args.mapping else BASE / "mapping.yaml")
    if not args.fichero:
        sys.exit("Indica la copia: python cwp_load.py restore --fichero backups/cwp-AAAAMMDD-HHMMSS.json")
    conn = conectar(cfg)
    titulo(f"Restaurando {args.fichero}")
    if not args.yes and input("Esto sustituye el contenido actual por la copia. Escribe RESTAURAR: ").strip() != "RESTAURAR":
        sys.exit("Cancelado.")
    try:
        restaurar(conn, mapping, Path(args.fichero))
        conn.commit()
    except Exception as e:
        conn.rollback()
        err(str(e))
        sys.exit("Restauración revertida.")
    ok("Restauración completada")


def cmd_verify(args, cfg):
    mapping, b = _preparar(args, cfg)
    conn = conectar(cfg)
    fallos = verificar(conn, mapping, b)
    titulo("Verificación")
    if fallos:
        for f in fallos:
            err(f)
        sys.exit(1)
    ok("CWP contiene exactamente la organización del paquete")


def http_ok(url: str, timeout=5) -> tuple[bool, str]:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return 200 <= r.status < 500, str(r.status)
    except urllib.error.HTTPError as e:
        return e.code < 500, str(e.code)
    except Exception as e:
        return False, type(e).__name__


def cmd_check(args, cfg):
    mapping, b = _preparar(args, cfg)
    mod = cfg.get("modelos") or {}
    titulo("Infraestructura")
    try:
        conn = conectar(cfg)
        ok("PostgreSQL accesible")
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_extension WHERE extname='vector'")
            (ok if cur.fetchone() else warn)("pgvector " + ("instalado" if cur.rowcount else "no instalado (RAG sin vectores)"))
    except Exception as e:
        conn = None
        err(f"PostgreSQL: {e}")
    if mod.get("ollama_url"):
        bien, _ = http_ok(mod["ollama_url"].rstrip("/") + "/api/tags")
        if bien and mod.get("llm"):
            with urllib.request.urlopen(mod["ollama_url"].rstrip("/") + "/api/tags", timeout=5) as r:
                modelos = [m["name"] for m in json.loads(r.read()).get("models", [])]
            (ok if any(m.startswith(mod["llm"]) for m in modelos) else err)(f"Ollama: modelo {mod['llm']} " +
                ("disponible" if any(m.startswith(mod["llm"]) for m in modelos) else f"no encontrado ({', '.join(modelos[:5])})"))
        elif bien:
            warn("Ollama accesible, pero no has indicado modelos.llm en config.yaml")
        else:
            err("Ollama no responde")
    if mod.get("comfyui_url"):
        bien, _ = http_ok(mod["comfyui_url"].rstrip("/") + "/system_stats")
        (ok if bien else err)("ComfyUI " + ("accesible" if bien else "no responde"))
    titulo("Servidores MCP")
    estado = {}
    for m in b["mcp_server"]:
        if m["endpoint"]:
            bien, cod = http_ok(m["endpoint"])
            estado[m["id"]] = "activo" if bien else "error"
            (ok if bien else err)(f"{m['id']:<18} {m['endpoint']} ({cod})")
        else:
            estado[m["id"]] = "pendiente"
            info(f"{m['id']:<18} pendiente (sin endpoint)")
    if args.actualizar_estado and conn:
        e = mapping["entities"]["mcp_server"]
        with conn.cursor() as cur:
            for mid, st in estado.items():
                cur.execute(f"UPDATE {qident(e['table'])} SET {qident(e['columns']['status'])}=%s WHERE {qident(e['columns']['id'])}=%s", (st, mid))
        conn.commit()
        ok("Estado de MCP actualizado en CWP")
    titulo("Humanos")
    for h in b["human_role"]:
        (ok if h["assigned_user"] else warn)(f"{h['id']} {h['name']}: {h['assigned_user'] or 'SIN ASIGNAR (sus aprobaciones quedarán bloqueadas)'}")
    titulo("Preparación por agente")
    mcps_de = {}
    for r in b["agent_mcp"]:
        mcps_de.setdefault(r["agent_id"], []).append(r["mcp_id"])
    listos = 0
    for a in b["agent"]:
        req = mcps_de.get(a["id"], [])
        faltan = [m for m in req if estado.get(m) != "activo"]
        sup = next(h for h in b["human_role"] if h["id"] == a["supervisor_role_id"])
        if not faltan and sup["assigned_user"]:
            listos += 1
            ok(f"{a['id']} {a['alias']:<16} LISTO ({a['autonomy_level']})")
        else:
            motivo = (f"faltan MCP {faltan}" if faltan else "") + ("" if sup["assigned_user"] else f" · supervisor {sup['id']} sin asignar")
            warn(f"{a['id']} {a['alias']:<16} BLOQUEADO: {motivo.strip(' ·')}")
    print(f"\n  {listos}/{len(b['agent'])} agentes pueden arrancar.")


def resumen_arranque(b, cfg):
    titulo("Siguiente paso")
    niveles = {}
    for a in b["agent"]:
        niveles.setdefault(a["autonomy_level"], []).append(a["id"])
    for n, ids in sorted(niveles.items()):
        info(f"{n}: {', '.join(ids)}")
    info(f"Estado de agentes: {cfg.get('estado_agentes', 'detenido')} · triggers {'activos' if cfg.get('activar_triggers') else 'desactivados'}")
    info("Ejecuta `python cwp_load.py check --actualizar-estado` para ver qué agentes pueden arrancar.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("comando", choices=["parse", "introspect", "plan", "backup", "apply", "verify", "check", "restore"])
    ap.add_argument("--config")
    ap.add_argument("--mapping")
    ap.add_argument("--yes", action="store_true", help="no pedir confirmación (apply)")
    ap.add_argument("--sin-copia", action="store_true", help="no hacer copia de seguridad (apply)")
    ap.add_argument("--ensayo", action="store_true", help="apply completo y revertir al final (prueba real sin cambios)")
    ap.add_argument("--fichero", help="restore: copia JSON a restaurar")
    ap.add_argument("--actualizar-estado", action="store_true", help="check: guardar estado de MCP en CWP")
    args = ap.parse_args()
    cfg = cargar_config(args.config)
    {"parse": cmd_parse, "introspect": cmd_introspect, "plan": cmd_plan, "backup": cmd_backup,
     "apply": cmd_apply, "verify": cmd_verify, "check": cmd_check, "restore": cmd_restore}[args.comando](args, cfg)


if __name__ == "__main__":
    main()
