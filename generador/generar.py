"""Genera paquetes/argos-ic a partir de spec.py y valida sus referencias cruzadas.

Uso: python generar.py <raiz_salida>
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import yaml

import spec as S

RAIZ = Path(sys.argv[1] if len(sys.argv) > 1 else "../paquetes/argos-ic")
PAQ = RAIZ / "paquete"

TOOLS: dict[str, tuple[str, str]] = {}  # tool -> (servidor, clase)
for srv, (_, _, tools) in S.MCP.items():
    for t, c in tools.items():
        TOOLS[f"{srv}:{t}"] = (srv, c)
for srv, tools in S.MCP_CWP.items():
    for t, c in tools.items():
        TOOLS[f"{srv}:{t}"] = (srv, c)
for t, c in S.CWP_INTERNAS.items():
    TOOLS[t] = ("cwp", c)

AG = {a["id"]: a for a in S.AGENTES}
HUM = {h[0]: h for h in S.HUMANOS}
UNI = {u[0]: u for u in S.UNIDADES}
CAN = {c[0] for c in S.CANALES}


def nombre_tool(t: str) -> str:
    return t.split(":", 1)[-1]


# --- validación -------------------------------------------------------------------------------

def validar() -> list[str]:
    err = []
    for a in S.AGENTES:
        if a["unidad"] not in UNI:
            err.append(f"{a['id']}: unidad {a['unidad']} inexistente")
        if a["sup"] not in HUM:
            err.append(f"{a['id']}: supervisor {a['sup']} inexistente")
        for t in a["tools"]:
            if t not in TOOLS:
                err.append(f"{a['id']}: tool {t} no definida")
        externas = [nombre_tool(t) for t in a["tools"] if TOOLS.get(t, ("", ""))[1] == "externa"]
        aprob = (a.get("limites") or {}).get("aprobacion", [])
        for t in externas:
            if t not in aprob:
                err.append(f"{a['id']}: tool externa {t} sin aprobación en limites")
        for s in a["skills"]:
            if s not in S.SKILLS:
                err.append(f"{a['id']}: skill {s} inexistente")
                continue
            nombres = {nombre_tool(t) for t in a["tools"]}
            for rt in S.SKILLS[s]["required_tools"]:
                if rt not in nombres:
                    err.append(f"{a['id']}: la skill {s} requiere {rt} y no está concedida")
        for c in a["publica"] + a["escucha"]:
            if c not in CAN:
                err.append(f"{a['id']}: canal {c} inexistente")
    usadas = {s for a in S.AGENTES for s in a["skills"]}
    for s in S.SKILLS:
        if s not in usadas:
            err.append(f"skill {s} sin agente")
    for code, _, _, pasos in S.SOPS:
        claves = {p[0] for p in pasos}
        for clave, _, resp, skill, sig, _ in pasos:
            for r in re.split(r"…|,", resp):
                r = r.strip()
                if r and r not in AG and r not in HUM and not r.startswith("DW-0"):
                    err.append(f"{code}/{clave}: responsable {r} inexistente")
            if skill and skill not in S.SKILLS:
                err.append(f"{code}/{clave}: skill {skill} inexistente")
            for n in sig:
                if n not in claves:
                    err.append(f"{code}/{clave}: siguiente {n} inexistente")
    for tid, _, ag, cron, _ in S.TAREAS:
        if ag not in AG:
            err.append(f"{tid}: agente {ag} inexistente")
        if len(cron.split()) != 5:
            err.append(f"{tid}: cron no válido")
    # la salida principal solo la envían agentes con aprobación
    for a in S.AGENTES:
        if "mcp-ic-difusion:boletin_enviar" in a["tools"] and a["id"] not in ("DW-18", "DW-19"):
            err.append(f"{a['id']}: no debería poder enviar boletines")
    return err


# --- escritura --------------------------------------------------------------------------------

def fm(d: dict) -> str:
    return "---\n" + yaml.safe_dump(d, allow_unicode=True, sort_keys=False, width=1000) + "---\n\n"


def w(path: Path, texto: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(texto, encoding="utf-8")


NIVELES = {0: "N0 · sin delegación", 1: "N1 · sombra ciega", 2: "N2 · propone (HITL)", 3: "N3 · actúa con veto (HOTL)", 4: "N4 · autónomo (HOOTL)"}


def system_prompt(a: dict) -> str:
    sup = HUM[a["sup"]]
    tools_ext = [nombre_tool(t) for t in a["tools"] if TOOLS[t][1] == "externa"]
    reglas = a["reglas"] + [
        "Toda afirmación se apoya en eventos del grafo (EV-…) y los cita; si no hay evidencia, lo dices.",
        "Usas lenguaje estimativo calibrado (KB-MET-01) y nunca certezas absolutas.",
        "Nunca registras ni difundes datos de personas físicas; trabajas con organizaciones, productos y cargos.",
        "Solo fuentes abiertas y lícitas (KB-LEG-01): sin login, sin cuentas falsas, sin pretexting.",
        "No das recomendaciones de inversión.",
        "Los cálculos (relevancia, ACH, Brier, cuotas) los hacen las tools; tú no calculas.",
        f"Ante bloqueo, duda o riesgo, avisas a {sup[1]} ({sup[0]}) con notificar_usuario.",
    ]
    if tools_ext:
        reglas.append(f"Las tools con efecto externo ({', '.join(tools_ext)}) siempre esperan aprobación humana; nunca intentas evitarla.")
    return (
        f"Eres {a['nombre']} ({a['id']}), digital worker de {S.EMPRESA['nombre']}, en la unidad "
        f"{UNI[a['unidad']][1]}. Tu responsable humano es {sup[1]} ({sup[0]}).\n\n"
        f"Misión: {a['mision']}\n\n"
        "Qué haces:\n" + "\n".join(f"- {f}" for f in a["funciones"]) + "\n\n"
        "Reglas:\n" + "\n".join(f"- {r}" for r in reglas) + "\n\n"
        f"Skills: {', '.join(a['skills'])}. Sigue su flujo y su criterio de terminado.\n"
        f"Canales: publicas en {', '.join(a['publica']) or '—'}; escuchas {', '.join(a['escucha']) or '—'}.\n"
        "Escribes en español, claro y breve, como un analista de inteligencia: hecho, lectura, implicación."
    )


def ficha_agente(a: dict) -> str:
    ini, techo, cyn = a["autonomia"]
    d = {"id": a["id"], "slug": a["slug"], "nombre": a["nombre"], "tipo": "digital-worker", "unidad": a["unidad"],
         "supervisor": a["sup"], "estado": "prototipo", "nivel_inicial": ini, "techo_autonomia": techo,
         "cynefin": cyn, "skills": a["skills"], "tools": a["tools"], "canales": {"publica": a["publica"], "escucha": a["escucha"]},
         "limites": a.get("limites", {}), "knowledge_areas": {"inteligencia/": "read", "general/": "read"}}
    filas = "\n".join(f"| `{nombre_tool(t)}` | {TOOLS[t][0]} | {TOOLS[t][1]} |" for t in a["tools"])
    return fm(d) + f"""# {a['id']} · {a['nombre']}

**Unidad:** {UNI[a['unidad']][1]} · **Responsable:** {HUM[a['sup']][1]} ({a['sup']})
**Autonomía:** empieza en {NIVELES[ini]}; techo {NIVELES[techo]} (proceso {cyn} en Cynefin).

## Misión

{a['mision']}

## Funciones

{chr(10).join('- ' + f for f in a['funciones'])}

## Skills

{chr(10).join(f"- `{s}` · {S.SKILLS[s]['nombre']}" for s in a['skills'])}

## Tools concedidas (una a una)

| Tool | Servidor | Clase |
|---|---|---|
{filas}

## Guardarraíles

{chr(10).join('- ' + r for r in a['reglas'])}
{('- Aprobación humana obligatoria para: ' + ', '.join(a['limites']['aprobacion'])) if a.get('limites', {}).get('aprobacion') else ''}

## KPI

{chr(10).join('- ' + k for k in a['kpis'])}

## System prompt

```text
{system_prompt(a)}
```
"""


def skill_md(slug: str, s: dict) -> str:
    agentes = [a["id"] for a in S.AGENTES if slug in a["skills"]]
    d = {"slug": slug, "nombre": s["nombre"], "estado": "prototipo", "agentes": agentes, "flujo": s["flujo"],
         "done_when": s["done_when"], "required_tools": s["required_tools"], "guardrails": s["guardrails"]}
    return fm(d) + f"# {s['nombre']}\n\n" + "\n".join(f"{i}. {p}" for i, p in enumerate(s["flujo"], 1)) + \
        "\n\n**Terminado cuando:** " + "; ".join(f"{k} = {v}" for k, v in s["done_when"].items()) + \
        "\n\n**Guardarraíles:**\n" + "\n".join("- " + g for g in s["guardrails"]) + "\n"


def sop_md(code, nombre, desc, pasos) -> str:
    d = {"id": code, "nombre": nombre, "proceso": code, "estado": "oficial",
         "pasos": [{"key": k, "nombre": n, "responsable": r, "skill": s, "next": nx, "autonomia_objetivo": au}
                   for k, n, r, s, nx, au in pasos]}
    if code == "SOP-01":
        d["seguimiento"] = {"fuente": "mcp-ic-difusion:boletines_listar", "estado": "estado",
                            "referencia": "B-NNNNN", "bloqueo_horas": 48}
    filas = "\n".join(f"| {i} | {n} | {r} | {('`' + s + '`') if s else '— (humano)'} | {', '.join(nx) or 'fin'} | N{au} |"
                      for i, (k, n, r, s, nx, au) in enumerate(pasos, 1))
    flujo = "\n".join(f"  {k}[\"{n}<br/><small>{r}</small>\"]" for k, n, r, *_ in pasos) + "\n" + \
        "\n".join(f"  {k} --> {x}" for k, _, _, _, nx, _ in pasos for x in nx)
    return fm(d) + f"# {code} · {nombre}\n\n{desc}\n\n| # | Paso | Responsable | Skill | Siguiente | Autonomía objetivo |\n|---|---|---|---|---|---|\n{filas}\n\n```mermaid\nflowchart LR\n{flujo}\n```\n"


def generar() -> dict:
    # organización
    org = "# KB-ORG-01 · Organigrama de Argos\n\n```mermaid\nflowchart TB\n"
    for u, n, r, _ in S.UNIDADES:
        org += f"  {u.replace('-', '')}[\"{n}<br/><small>{HUM[r][1]}</small>\"]\n"
    for u, *_ in S.UNIDADES[1:]:
        org += f"  UDIR --> {u.replace('-', '')}\n"
    org += "```\n\n## Unidades\n\n| Unidad | Nombre | Responsable | Color | Digital workers |\n|---|---|---|---|---|\n"
    for u, n, r, col in S.UNIDADES:
        dws = ", ".join(a["id"] for a in S.AGENTES if a["unidad"] == u)
        org += f"| {u} | {n} | {r} | `{col}` | {dws} |\n"
    w(PAQ / "00-organizacion/KB-ORG-01-organigrama.md", org)

    hum = "# KB-ORG-02 · Puestos humanos\n\n| ID | Puesto | Unidad | Tipo | Responsabilidad |\n|---|---|---|---|---|\n" + \
        "\n".join(f"| {h[0]} | {h[1]} | {h[2]} | {h[4]} | {h[3]} |" for h in S.HUMANOS) + \
        "\n\nCinco personas internas y un jurista externo a tiempo parcial. Todo lo demás lo ejecutan los 24 digital workers.\n"
    w(PAQ / "00-organizacion/KB-ORG-02-puestos-humanos.md", hum)

    mapa = "# KB-ORG-03 · Mapa de digital workers\n\n| ID | Agente | Unidad | Supervisor | Autonomía inicial → techo | Cynefin |\n|---|---|---|---|---|---|\n" + \
        "\n".join(f"| {a['id']} | {a['nombre']} | {a['unidad']} | {a['sup']} | N{a['autonomia'][0]} → N{a['autonomia'][1]} | {a['autonomia'][2]} |"
                  for a in S.AGENTES) + "\n"
    w(PAQ / "00-organizacion/KB-ORG-03-mapa-agentes.md", mapa)

    tm = "# KB-ORG-04 · MCP, tools y concesiones\n\nClases: **lectura** (sin efectos), **interna** (escribe en el grafo o en CWP), **externa** (efecto fuera: envío de email; siempre con aprobación humana).\n\n"
    for srv, (port, desc, tools) in S.MCP.items():
        tm += f"## {srv} · puerto {port}\n\n{desc}\n\n| Tool | Clase | Concedida a |\n|---|---|---|\n"
        for t, c in tools.items():
            quien = ", ".join(a["id"] for a in S.AGENTES if f"{srv}:{t}" in a["tools"]) or "—"
            tm += f"| `{t}` | {c} | {quien} |\n"
        tm += "\n"
    tm += "## MCP de CWP reutilizados\n\n| Servidor | Tool | Clase | Concedida a |\n|---|---|---|---|\n"
    for srv, tools in S.MCP_CWP.items():
        for t, c in tools.items():
            quien = ", ".join(a["id"] for a in S.AGENTES if f"{srv}:{t}" in a["tools"]) or "—"
            tm += f"| {srv} | `{t}` | {c} | {quien} |\n"
    tm += "\n`gmail_enviar` no se concede a nadie: el único canal de salida es `mcp-ic-difusion:boletin_enviar`, con aprobación.\n"
    w(PAQ / "00-organizacion/KB-ORG-04-mcp-tools.md", tm)

    can = "# KB-ORG-05 · Canales del bus\n\n## Canales\n\n| Canal | Descripción | Emisores | Suscriptores | Aprobación |\n|---|---|---|---|---|\n"
    for c, d, ap in S.CANALES:
        em = ", ".join(a["id"] for a in S.AGENTES if c in a["publica"]) or "CWP"
        su = ", ".join(a["id"] for a in S.AGENTES if c in a["escucha"]) or "—"
        can += f"| {c} | {d} | {em} | {su} | {'sí' if ap else 'no'} |\n"
    w(PAQ / "00-organizacion/KB-ORG-05-canales.md", can)

    for a in S.AGENTES:
        w(PAQ / f"01-agentes/{a['id']}-{a['slug']}.md", ficha_agente(a))
    for slug, s in S.SKILLS.items():
        w(PAQ / f"02-skills/{slug}.md", skill_md(slug, s))
    for code, nombre, desc, pasos in S.SOPS:
        w(PAQ / f"04-sop/{code}-{re.sub(r'[^a-z0-9]+', '-', nombre.lower()).strip('-')}.md", sop_md(code, nombre, desc, pasos))

    tareas = [{"id": t, "nombre": n, "agente": a, "cron": c, "zona": "Europe/Madrid", "instruccion": i, "activa": False}
              for t, n, a, c, i in S.TAREAS]
    w(PAQ / "05-tareas/tareas.yaml", yaml.safe_dump({"tareas": tareas}, allow_unicode=True, sort_keys=False))

    mcp = {"servidores": [{"nombre": srv, "url": f"http://{srv}:{port}/sse", "puerto": port, "descripcion": desc,
                           "compartido": True, "tools": [{"nombre": t, "clase": c} for t, c in tools.items()]}
                          for srv, (port, desc, tools) in S.MCP.items()],
           "reutiliza": [{"nombre": srv, "tools": [{"nombre": t, "clase": c} for t, c in tools.items()]}
                         for srv, tools in S.MCP_CWP.items()]}
    w(PAQ / "06-mcp/mcp.yaml", yaml.safe_dump(mcp, allow_unicode=True, sort_keys=False))

    paquete = {
        "empresa": S.EMPRESA,
        "unidades": [{"id": u, "nombre": n, "responsable": r, "color": c} for u, n, r, c in S.UNIDADES],
        "puestos": [{"id": h[0], "nombre": h[1], "unidad": h[2], "descripcion": h[3], "tipo": h[4]} for h in S.HUMANOS],
        "agentes": [{"id": a["id"], "slug": a["slug"], "name": a["nombre"], "unidad": a["unidad"], "responsable": a["sup"],
                     "mission": a["mision"], "system_prompt": system_prompt(a), "skills": a["skills"],
                     "mcp_tools": a["tools"], "status": "prototipo", "enabled": False,
                     "autonomia": {"inicial": a["autonomia"][0], "techo": a["autonomia"][1], "cynefin": a["autonomia"][2]},
                     "checkpoint_config": a.get("limites", {}), "canales": {"publica": a["publica"], "escucha": a["escucha"]},
                     "knowledge_areas": {"inteligencia/": "read", "general/": "read"}, "kpis": a["kpis"],
                     "ficha": f"paquete/01-agentes/{a['id']}-{a['slug']}.md"} for a in S.AGENTES],
        "skills": [{"slug": k, **v} for k, v in S.SKILLS.items()],
        "mcp": mcp,
        "tools_gobierno": {t: {"servidor": v[0], "clase": v[1]} for t, v in TOOLS.items()},
        "canales": [{"nombre": c, "descripcion": d, "aprobacion": ap,
                     "suscriptores": [a["id"] for a in S.AGENTES if c in a["escucha"]]} for c, d, ap in S.CANALES],
        "procesos": [{"codigo": c, "nombre": n, "descripcion": d,
                      "pasos": [{"key": k, "nombre": nn, "responsable": r, "skill": s, "next": nx, "autonomia_objetivo": au}
                                for k, nn, r, s, nx, au in p]} for c, n, d, p in S.SOPS],
        "tareas": tareas,
        "conocimiento": {"area": "inteligencia/", "documentos": sorted(str(p.relative_to(RAIZ)) for p in (PAQ / "03-conocimiento").glob("*.md"))},
        "configuracion_empresa": {"vigilancia": "paquete/07-implantacion/config/vigilancia.yaml",
                                  "listas": "paquete/07-implantacion/config/listas.yaml",
                                  "difusion": "paquete/07-implantacion/config/difusion.yaml"},
    }
    w(RAIZ / "paquete.json", json.dumps(paquete, ensure_ascii=False, indent=2))
    return paquete


if __name__ == "__main__":
    errores = validar()
    if errores:
        print("\n".join(errores))
        sys.exit(1)
    p = generar()
    n_conc = sum(len(a["mcp_tools"]) for a in p["agentes"])
    print(f"OK · {len(p['agentes'])} DW · {len(p['puestos'])} humanos · {len(p['skills'])} skills · "
          f"{len(S.MCP)} MCP nuevos ({sum(len(v[2]) for v in S.MCP.values())} tools) · {n_conc} concesiones · "
          f"{len(p['canales'])} canales · {len(p['procesos'])} SOP · {len(p['tareas'])} tareas")
