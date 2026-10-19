"""Parser de los kits de departamento de un .cwpkg (formato «paquete de organización»).

Copia de confianza del parser ``cwp_load.py`` de los kits de Cognition Workers: el código que
venga dentro de un .cwpkg NUNCA se ejecuta (un paquete es solo datos). Diferencias con el
original: sin acceso a base de datos ni a la consola, ``triggers.yaml`` relativo al kit y
guardarraíles compilados con el título del propio documento.
"""
from __future__ import annotations

import re
from pathlib import Path

import yaml

NIVELES = ["N0", "N1", "N2", "N3"]
GUARDRAIL_IDS = {"KB-ORG-04", "KB-ORG-05", "KB-SEGURIDAD-ETICA"}


def cargar_yaml(p: Path):
    with open(p, encoding="utf-8") as f:
        return yaml.safe_load(f)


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
    def __init__(self, raiz: Path, cfg: dict, kit_dir: Path | None = None):
        self.raiz = raiz
        self.cfg = cfg
        self.kit_dir = kit_dir or raiz.parent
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
        if "KB-ORG-03" not in self.docs:
            return []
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
        """Anexo de guardarraíles compilado en cada prompt (genérico: el título sale del documento)."""
        out = ""
        if "KB-ORG-04" in self.docs:
            _, cuerpo, _ = self.docs["KB-ORG-04"]
            lr = seccion(cuerpo, r"2\.") or ""
            esc = seccion(cuerpo, r"4\.") or ""
            out += "\n\n### Líneas rojas (KB-ORG-04): NUNCA, en ningún nivel de autonomía\n" + lr.strip()
            out += "\n\n### Escalado\n" + esc.strip()
        if "KB-SEGURIDAD-ETICA" in self.docs:
            fm, seg, _ = self.docs["KB-SEGURIDAD-ETICA"]
            nunca = seccion(seg, r"1\.") or ""
            titulo = str(fm.get("nombre") or "Seguridad y ética").strip()
            out += (f"\n\n### {titulo} (KB-SEGURIDAD-ETICA §1): NUNCA\n"
                    + nunca.strip().replace("### ", "#### "))
        return out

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
        if "KB-ORG-05" not in self.docs:
            return []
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
        p = self.kit_dir / "triggers.yaml"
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
