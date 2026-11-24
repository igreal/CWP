"""Fuentes locales del Mac → conocimiento de la empresa (CWP10).

La carpeta ``./datos/fuentes/<slug-empresa>/`` del host se monta ya en
``/data/empresa/fuentes/<slug-empresa>/`` (backend y worker). Cada fichero
legible se vuelca a texto y se publica en el área de conocimiento ``fuentes``
(de solo lectura para los agentes; la mantiene esta sincronización, no se
escribe a mano).

Retroalimentación:

- El barrido del worker re-sincroniza la carpeta cada ``FUENTES_SYNC_EVERY_S``
  (nuevos, cambiados y borrados), de modo que lo que se actualice en el Mac lo
  aprenden los agentes solos.
- El área ``aprendizajes`` es de **escritura** para los agentes: ahí destilan
  lo aprendido de las fuentes. Esta misma pasada lo exporta a
  ``<carpeta>/_aprendizajes/`` del host, para que el humano lo vea en Finder.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import unicodedata
from datetime import datetime
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import settings

_INDEX = "fuentes/.indice.json"
_FUENTES = "fuentes"
_APRENDIZAJES = "aprendizajes"
_EXPORT_DIR = "_aprendizajes"

# Tool interna del ciclo: el agente sincroniza las fuentes a demanda
# («sincroniza las fuentes», «reindexa la carpeta»…). Interna y auditada;
# no toca nada fuera del área «fuentes» del propio tenant.
FUENTES_SINCRONIZAR = "sincronizar_fuentes"
FUENTES_TOOL_NAMES = frozenset({FUENTES_SINCRONIZAR})
FUENTES_TOOL_SCHEMAS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": FUENTES_SINCRONIZAR,
            "description": (
                "Sincroniza ahora la carpeta local de fuentes de la empresa con el área "
                "de conocimiento «fuentes»: indexa los ficheros nuevos o modificados, "
                "borra del área los que ya no estén en la carpeta y exporta el área "
                "«aprendizajes» de vuelta a la carpeta _aprendizajes del Mac. "
                "Úsala cuando te pidan sincronizar, indexar o recargar las fuentes locales."
            ),
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
        },
    },
]
_TEXT_EXT = {".md", ".txt", ".csv", ".tsv", ".json", ".yaml", ".yml", ".log", ".xml"}
_SKIP_PREFIXES = (".", "_")  # ficheros ocultos y la propia exportación
_EXTRACTOR_V = 2  # sube al cambiar _texto_de: fuerza reindexación aunque el sha no cambie


def fuentes_root() -> Path:
    return Path(settings.FUENTES_FS_ROOT or "/data/empresa/fuentes")


def _slug_segment(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    s = re.sub(r"[^\w.\-]+", "-", s).strip("-.")
    return s[:80] or "doc"


def _kb_path(rel: Path) -> str:
    parts = [_slug_segment(p) for p in rel.parts]
    if not parts[-1].lower().endswith(".md"):
        parts[-1] += ".md"
    return f"{_FUENTES}/" + "/".join(parts)


def _es_numero(v: str) -> bool:
    try:
        float(v.replace(",", ".").replace("%", "").replace("€", "").strip())
        return True
    except ValueError:
        return False


def _sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _texto_de(path: Path) -> str:
    """Vuelca el fichero a texto plano (mejor esfuerzo por formato)."""
    ext = path.suffix.lower()
    if ext in _TEXT_EXT or ext == ".html":
        raw = path.read_text(encoding="utf-8", errors="replace")
        if ext == ".html":
            raw = re.sub(r"(?is)<(script|style).*?</\1>", " ", raw)
            raw = re.sub(r"<[^>]+>", " ", raw)
            raw = re.sub(r"[ \t]+", " ", raw)
        return raw
    if ext == ".docx":
        from docx import Document

        doc = Document(str(path))
        out = [p.text for p in doc.paragraphs if p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                out.append(" | ".join(c.text.strip() for c in row.cells))
        return "\n".join(out)
    if ext == ".xlsx":
        from openpyxl import load_workbook

        wb = load_workbook(str(path), read_only=True, data_only=True)
        out = []
        for ws in wb.worksheets:
            out.append(f"## {ws.title}")
            filas = []
            for row in ws.iter_rows(values_only=True):
                cells = ["" if c is None else str(c).strip() for c in row]
                if any(cells):
                    filas.append(cells)
            if not filas:
                continue
            # Cabecera = fila con más celdas no vacías, si la mayoría parecen rótulos
            # (texto, no números). Cada fila se emite como «rotulo: valor» para que
            # el modelo no desalinee columnas con celdas vacías.
            counts = [sum(1 for c in r if c) for r in filas]
            idx_h = counts.index(max(counts))
            header = filas[idx_h]
            n_txt = sum(1 for c in header if c and not _es_numero(c))
            if counts[idx_h] < 2 or n_txt * 2 < counts[idx_h]:
                out += [" | ".join(r) for r in filas]
                continue
            ancho = max(len(r) for r in filas)
            etiquetas = [header[i] if i < len(header) and header[i] else f"col{i + 1}"
                         for i in range(ancho)]
            out.append("Encabezados: " + " | ".join(header))
            for i, r in enumerate(filas):
                if i == idx_h:
                    continue
                pares = [f"{etiquetas[j]}: {r[j]}" for j in range(len(r)) if r[j]]
                out.append(" | ".join(pares))
        wb.close()
        return "\n".join(out)
    if ext == ".pptx":
        from pptx import Presentation

        prs = Presentation(str(path))
        out = []
        for i, slide in enumerate(prs.slides, 1):
            out.append(f"## Diapositiva {i}")
            for shape in slide.shapes:
                if shape.has_text_frame:
                    out.extend(p.text for p in shape.text_frame.paragraphs if p.text.strip())
        return "\n".join(out)
    if ext == ".pdf":
        import pypdf

        reader = pypdf.PdfReader(str(path))
        return "\n".join((page.extract_text() or "") for page in reader.pages)
    raise ValueError(f"formato no legible ({ext or 'sin extensión'})")


def _ensure_area(db: Session, slug: str, name: str, prefix: str, descripcion: str):
    from app.models.knowledge_area import KnowledgeArea

    area = db.query(KnowledgeArea).filter(KnowledgeArea.slug == slug).first()
    if area is None:
        area = KnowledgeArea(slug=slug, name=name, path_prefix=prefix, description=descripcion)
        db.add(area)
        db.flush()
    return area


def _ensure_grant(db: Session, agent_id: str, area, level: str) -> None:
    from app.models.knowledge_area import AgentKnowledgeGrant

    g = db.query(AgentKnowledgeGrant).filter(
        AgentKnowledgeGrant.agent_id == agent_id, AgentKnowledgeGrant.area_id == area.id
    ).first()
    if g is None:
        db.add(AgentKnowledgeGrant(agent_id=agent_id, area_id=area.id, access_level=level))
    elif g.access_level != level:
        g.access_level = level


def _walk(storage, prefix: str, depth: int = 3) -> list:
    """Lista recursiva del grafo de conocimiento (list() solo baja un nivel)."""
    out = []
    if depth < 0:
        return out
    try:
        entries = storage.list(prefix)
    except Exception:  # noqa: BLE001
        return out
    for e in entries:
        if e.is_folder:
            out += _walk(storage, e.path, depth - 1)
        else:
            out.append(e)
    return out


def sync_tenant(db: Session, tenant_id: str, slug: str) -> dict[str, Any]:
    """Sincroniza ``fuentes/<slug>`` del host con el área ``fuentes`` del tenant.

    Debe llamarse dentro de ``tenant_scope(tenant_id)``. Devuelve contadores.
    """
    from app.models.agent import Agent
    from app.services.knowledge_storage import get_knowledge_storage

    res = {"leidos": 0, "nuevos": 0, "actualizados": 0, "borrados": 0,
           "sin_cambio": 0, "no_legibles": 0, "exportados": 0}
    carpeta = fuentes_root() / slug
    if not carpeta.is_dir():
        return res

    storage = get_knowledge_storage()
    try:
        manifest = json.loads(storage.load(_INDEX).decode("utf-8"))
    except Exception:  # noqa: BLE001
        manifest = {"files": {}}
    prev: dict[str, dict] = manifest.get("files") or {}
    nuevo: dict[str, dict] = {}
    max_bytes = int(settings.FUENTES_MAX_FILE_MB) * 1024 * 1024
    max_chars = int(settings.FUENTES_MAX_TEXT_KB) * 1024
    indice: list[str] = []

    for path in sorted(carpeta.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(carpeta)
        if any(p.startswith(_SKIP_PREFIXES) for p in rel.parts):
            continue
        res["leidos"] += 1
        rel_s = str(rel)
        kb = _kb_path(rel)
        try:
            if path.stat().st_size > max_bytes:
                raise ValueError(f"supera {settings.FUENTES_MAX_FILE_MB} MB")
            digest = _sha(path)
            meta_prev = prev.get(rel_s) or {}
            if (meta_prev.get("sha") == digest and meta_prev.get("v") == _EXTRACTOR_V
                    and storage.exists(kb)):
                nuevo[rel_s] = {"sha": digest, "kb": kb, "v": _EXTRACTOR_V}
                indice.append(f"- `{kb}` — {rel_s}")
                res["sin_cambio"] += 1
                continue
            texto = _texto_de(path)
            if len(texto) > max_chars:
                texto = texto[:max_chars] + "\n\n…(documento recortado por tamaño)…"
            cab = (f"# {path.stem}\n\n> Fuente local: `fuentes/{slug}/{rel_s}` · "
                   f"sincronizado {datetime.utcnow():%Y-%m-%d %H:%M} UTC. "
                   "Gestionado por el indexador: edita el fichero original, no este.\n\n")
            storage.save(kb, (cab + texto).encode("utf-8"))
            nuevo[rel_s] = {"sha": digest, "kb": kb, "v": _EXTRACTOR_V}
            indice.append(f"- `{kb}` — {rel_s}")
            res["actualizados" if rel_s in prev else "nuevos"] += 1
        except Exception as exc:  # noqa: BLE001
            indice.append(f"- ⚠ `{rel_s}` — no legible: {exc}")
            res["no_legibles"] += 1

    for rel_s, meta in prev.items():
        kb_viejo = meta.get("kb")
        if kb_viejo and nuevo.get(rel_s, {}).get("kb") != kb_viejo:
            try:
                storage.delete(kb_viejo)
                res["borrados"] += 1
            except Exception:  # noqa: BLE001
                pass

    ahora = datetime.utcnow()
    readme = ["# Fuentes locales sincronizadas\n",
              f"> Origen: carpeta local `datos/fuentes/{slug}/` del Mac · ",
              f"actualizado {ahora:%Y-%m-%d %H:%M} UTC.\n\n",
              "Documentos volcados a texto; los originales están en la carpeta local.\n\n",
              *indice, "\n"]
    storage.save(f"{_FUENTES}/README.md", "".join(readme).encode("utf-8"))
    manifest["files"] = nuevo
    manifest["synced_at"] = ahora.isoformat(timespec="seconds")
    storage.save(_INDEX, json.dumps(manifest, ensure_ascii=False, indent=1).encode("utf-8"))

    # Áreas y accesos: fuentes (lectura, gestionada) + aprendizajes (escritura, destilado).
    a_fuentes = _ensure_area(db, _FUENTES, "Fuentes locales", f"{_FUENTES}/",
                             "Documentos volcados desde la carpeta local del equipo "
                             "(datos/fuentes). Solo lectura: los gestiona el indexador.")
    a_apr = _ensure_area(db, _APRENDIZAJES, "Aprendizajes", f"{_APRENDIZAJES}/",
                         "Conocimiento destilado por los agentes a partir de las fuentes y "
                         "del trabajo diario. Se exporta a la carpeta _aprendizajes del Mac.")
    for agent in db.query(Agent).all():
        _ensure_grant(db, str(agent.id), a_fuentes, "read")
        _ensure_grant(db, str(agent.id), a_apr, "write")
    if not storage.exists(f"{_APRENDIZAJES}/README.md"):
        storage.save(f"{_APRENDIZAJES}/README.md", (
            "# Aprendizajes\n\nAquí destilan los agentes lo aprendido de las fuentes "
            "y del trabajo diario. Se exporta a `datos/fuentes/" + slug + "/_aprendizajes/` "
            "del Mac en cada sincronización.\n").encode("utf-8"))
    db.commit()

    # Retroalimentación hacia el humano: exportar «aprendizajes» a la carpeta local.
    export_dir = carpeta / _EXPORT_DIR
    export_dir.mkdir(parents=True, exist_ok=True)
    vistos = set()
    for e in _walk(storage, f"{_APRENDIZAJES}/"):
        if not e.path.lower().endswith((".md", ".txt")):
            continue
        try:
            contenido = storage.load(e.path)
        except Exception:  # noqa: BLE001
            continue
        dest = export_dir / Path(e.path).name
        dest.write_bytes(contenido)
        vistos.add(dest.name)
        res["exportados"] += 1
    for viejo in export_dir.glob("*.md"):
        if viejo.name not in vistos:
            viejo.unlink()
    return res


def execute_fuentes_tool(db: Session, name: str, args: dict, *, agent) -> str:
    """Ejecutor de la tool interna ``sincronizar_fuentes`` dentro de un ciclo.

    Sincroniza la carpeta local de la empresa del agente y devuelve los
    contadores al modelo. Audita la pasada como cualquier otra tool del ciclo.
    """
    from app.core.tenancy import tenant_scope
    from app.models.tenant import Tenant

    if name != FUENTES_SINCRONIZAR:
        return json.dumps({"ok": False, "error": f"tool desconocida: {name}"})
    with tenant_scope(str(agent.tenant_id)):
        tenant = db.get(Tenant, agent.tenant_id)
        if tenant is None:
            return json.dumps({"ok": False, "error": "empresa no encontrada"})
        carpeta = fuentes_root() / tenant.slug
        if not carpeta.is_dir():
            return json.dumps({
                "ok": True,
                "aviso": f"no existe la carpeta local datos/fuentes/{tenant.slug}/ — "
                         "nada que sincronizar (créala en el Mac y deja los ficheros dentro)",
            })
        res = sync_tenant(db, str(tenant.id), tenant.slug)
    return json.dumps({"ok": True, "empresa": tenant.slug, **res}, ensure_ascii=False)
