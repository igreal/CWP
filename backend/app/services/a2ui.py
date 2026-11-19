"""A2UI v1.0 (catálogo básico): pantallas declarativas que el agente compone sin escribir código.

El agente envía componentes (lista de adyacencia) y datos; aquí se valida contra un catálogo
cerrado y se descarta todo lo demás. El navegador solo pinta componentes conocidos: no hay
HTML ni JS del modelo. Las acciones de los botones vuelven al agente como mensaje.
"""
from __future__ import annotations

import json
import re
import uuid
from typing import Any

A2UI_VERSION = "1.0"
BASIC_CATALOG_ID = "https://a2ui.org/specification/v1_0/catalogs/basic/catalog.json"
MAX_COMPONENTS = 300
MAX_DATA_CHARS = 200_000
MAX_STRING = 5000
_ID_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,63}$")
_COMMON = {"weight"}
CATALOG: dict[str, set[str]] = {
    "Text": {"text", "variant"},
    "Image": {"url", "description", "fit", "variant"},
    "Icon": {"name"},
    "Video": {"url", "posterUrl"},
    "AudioPlayer": {"url", "description"},
    "Row": {"children", "align", "justify"},
    "Column": {"children", "align", "justify"},
    "List": {"children", "direction", "align"},
    "Card": {"child"},
    "Tabs": {"tabs"},
    "Modal": {"trigger", "content"},
    "Divider": {"axis"},
    "Button": {"child", "action", "variant"},
    "TextField": {"label", "placeholder", "value", "variant"},
    "CheckBox": {"label", "value"},
    "ChoicePicker": {"label", "options", "value", "variant", "displayStyle", "filterable"},
    "Slider": {"label", "min", "max", "steps", "value"},
    "DateTimeInput": {"label", "value", "enableDate", "enableTime", "min", "max"},
}
_URL_PROPS = {"url", "posterUrl"}


class A2uiError(ValueError):
    pass


def _clean(value: Any, depth: int = 0) -> Any:
    """Solo JSON simple; los enlaces dinámicos solo pueden ser ``{"@path": "/..."}``."""
    if depth > 8:
        raise A2uiError("Estructura demasiado profunda")
    if isinstance(value, str):
        return value[:MAX_STRING]
    if isinstance(value, bool) or value is None or isinstance(value, (int, float)):
        return value
    if isinstance(value, list):
        return [_clean(v, depth + 1) for v in value[:200]]
    if isinstance(value, dict):
        if "@call" in value:
            raise A2uiError("Las funciones del renderer (@call) no están permitidas")
        if "@path" in value:
            path = value["@path"]
            if not isinstance(path, str) or not (path == "" or path.startswith("/")):
                raise A2uiError("@path debe ser un JSON Pointer")
            return {"@path": path[:300]}
        return {str(k)[:64]: _clean(v, depth + 1) for k, v in list(value.items())[:100]}
    raise A2uiError(f"Valor no admitido: {type(value).__name__}")


def _clean_action(action: Any) -> dict[str, Any]:
    event = action.get("event") if isinstance(action, dict) else None
    if not isinstance(event, dict) or not isinstance(event.get("name"), str) or not event["name"].strip():
        raise A2uiError("Button.action solo admite {event: {name, context}}")
    out: dict[str, Any] = {"event": {"name": event["name"].strip()[:80]}}
    if isinstance(event.get("context"), dict):
        out["event"]["context"] = _clean(event["context"])
    if event.get("userMessage") is not None:
        out["event"]["userMessage"] = _clean(event["userMessage"])
    return out


def _refs(comp: dict[str, Any]) -> list[str]:
    refs: list[str] = []
    for key in ("child", "trigger", "content"):
        if isinstance(comp.get(key), str):
            refs.append(comp[key])
    children = comp.get("children")
    if isinstance(children, list):
        refs.extend(c for c in children if isinstance(c, str))
    elif isinstance(children, dict) and isinstance(children.get("componentId"), str):
        refs.append(children["componentId"])  # plantilla: un hijo por elemento de una lista de datos
    for tab in comp.get("tabs") or []:
        if isinstance(tab, dict) and isinstance(tab.get("child"), str):
            refs.append(tab["child"])
    return refs


def validate_surface(components: Any, data: Any = None, *, title: str = "", surface_id: str | None = None) -> dict[str, Any]:
    if not isinstance(components, list) or not components:
        raise A2uiError("componentes debe ser una lista no vacía")
    if len(components) > MAX_COMPONENTS:
        raise A2uiError(f"Máximo {MAX_COMPONENTS} componentes")
    out: list[dict[str, Any]] = []
    ids: set[str] = set()
    for raw in components:
        if not isinstance(raw, dict):
            raise A2uiError("Cada componente es un objeto {id, component, …}")
        cid, kind = raw.get("id"), raw.get("component")
        if not isinstance(cid, str) or not _ID_RE.match(cid):
            raise A2uiError(f"id no válido: {cid!r} (letras, números y _; sin guiones)")
        if cid in ids:
            raise A2uiError(f"id repetido: {cid}")
        if kind not in CATALOG:
            raise A2uiError(f"Componente fuera del catálogo: {kind!r}. Usa {', '.join(sorted(CATALOG))}")
        comp: dict[str, Any] = {"id": cid, "component": kind}
        for key in CATALOG[kind] | _COMMON:
            if key not in raw:
                continue
            if key == "action":
                comp[key] = _clean_action(raw[key])
            elif key in _URL_PROPS and isinstance(raw[key], str) and not raw[key].startswith("https://"):
                raise A2uiError(f"{cid}.{key}: solo URLs https")
            else:
                comp[key] = _clean(raw[key])
        if isinstance(raw.get("@accessibility"), dict):
            comp["@accessibility"] = _clean(raw["@accessibility"])
        ids.add(cid)
        out.append(comp)
    if "root" not in ids:
        raise A2uiError("Falta el componente raíz con id «root»")
    for comp in out:
        missing = [r for r in _refs(comp) if r not in ids]
        if missing:
            raise A2uiError(f"{comp['id']} referencia componentes inexistentes: {', '.join(missing)}")
    model = _clean(data) if data is not None else {}
    if not isinstance(model, dict):
        raise A2uiError("datos debe ser un objeto")
    if len(json.dumps(model, ensure_ascii=False)) > MAX_DATA_CHARS:
        raise A2uiError("datos demasiado grandes")
    return {
        "version": A2UI_VERSION,
        "surfaceId": surface_id or f"s_{uuid.uuid4().hex[:12]}",
        "catalogId": BASIC_CATALOG_ID,
        "title": (title or "Pantalla").strip()[:120],
        "components": out,
        "data": model,
    }


def a2ui_block(surface: dict[str, Any]) -> dict[str, Any]:
    return {"type": "a2ui", "title": surface["title"], "surface": surface}
