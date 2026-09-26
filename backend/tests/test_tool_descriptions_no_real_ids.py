"""Ninguna descripción expuesta al modelo puede llevar un identificador con forma de dato real."""
from __future__ import annotations

import ast
import importlib.util
import re
from collections.abc import Iterable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from app.services.agent_run_engine import CONTROL_TOOL_SCHEMAS, HITO_TOOL_SCHEMAS, RUN_FILE_TOOL_SCHEMAS
from app.services.knowledge_access import KnowledgeAccess, KnowledgeAreaGrant
from app.services.knowledge_tools import build_knowledge_tool_schemas
from app.services.llm.tool_schema_builder import _CODIGO_PARAM, _EXTRA_PARAMS, tool_to_openai_schema
from app.services.published_examples import (
    EXAMPLE_CODE_FORMAT,
    EXAMPLE_CODE_PREFIX,
    PUBLISHED_EXAMPLE_MARKERS,
)

_BACKEND = Path(__file__).resolve().parents[1]
_REPO = _BACKEND.parent.parent
_MCP_SERVERS = _REPO / "mcp-servers" / "servers"

# Código de activo/expediente: XX-000-000-000 o XX-000-000-000-000 (último segmento alfanumérico).
_ASSET_CODE_RE = re.compile(r"\b[A-Z]{2}(?:-[A-Z0-9]{3}){3,4}\b", re.IGNORECASE)
_SHORT_CODE_RE = re.compile(r"\b\d{3}-\d{3}\b")
_EJEMPLO_RE = re.compile(r"(?i)\b(?:ejemplo|ej)\b\.?\s*:?\s*")
_DATEISH_RE = re.compile(r"\d{4}-\d{2}")
_FORMAT_SEGMENT_RE = re.compile(r"0{3}|0{2}[A-Z]", re.IGNORECASE)


def _is_format_template(code: str) -> bool:
    """Plantilla de forma (prefijo publicado + ceros). No es un valor pegable."""
    parts = code.upper().split("-")
    if len(parts) < 4:
        return all(part == "000" for part in parts)
    prefix, *rest = parts
    if prefix != EXAMPLE_CODE_PREFIX.upper():
        return False
    return all(_FORMAT_SEGMENT_RE.fullmatch(part) for part in rest)


def find_format_examples(text: str) -> list[str]:
    """Moldes de formato que aparecen en el texto (los que el modelo puede pegar)."""
    if not text:
        return []
    return [match.group() for match in _ASSET_CODE_RE.finditer(text) if _is_format_template(match.group())]


def find_real_identifiers(text: str) -> list[str]:
    """Cadenas con forma de identificador real (activo, expediente o IDs tras «Ejemplo:»)."""
    if not text:
        return []
    found: list[tuple[int, str]] = []
    long_spans: list[tuple[int, int]] = []
    for match in _ASSET_CODE_RE.finditer(text):
        long_spans.append(match.span())
        if not _is_format_template(match.group()):
            found.append((match.start(), match.group()))
    for match in _SHORT_CODE_RE.finditer(text):
        if any(start <= match.start() and match.end() <= end for start, end in long_spans):
            continue
        if match.group() != "000-000":
            found.append((match.start(), match.group()))
    for match in _EJEMPLO_RE.finditer(text):
        window = re.split(r"[.]\s", text[match.end():], maxsplit=1)[0][:240]
        for digits in re.finditer(r"\d{4,}", window):
            around = window[digits.start() : digits.start() + 7]
            if _DATEISH_RE.match(around):
                continue
            found.append((match.end() + digits.start(), digits.group()))
    found.sort(key=lambda item: item[0])
    return [value for _, value in found]


def _load_script(name: str):
    path = _BACKEND / "scripts" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _openai_schema_texts(schema: dict[str, Any]) -> Iterable[tuple[str, str, str]]:
    fn = schema.get("function") or schema
    tool = str(fn.get("name") or "?")
    if fn.get("description"):
        yield tool, "(description)", str(fn["description"])
    props = (fn.get("parameters") or {}).get("properties") or {}
    for param, spec in props.items():
        yield from _schema_spec_texts(tool, param, spec)


def _schema_spec_texts(tool: str, param: str, spec: Any) -> Iterable[tuple[str, str, str]]:
    if not isinstance(spec, dict):
        return
    if spec.get("description"):
        yield tool, param, str(spec["description"])
    for nested in (spec.get("properties") or {}).values() if isinstance(spec.get("properties"), dict) else []:
        if isinstance(nested, dict) and nested.get("description"):
            yield tool, param, str(nested["description"])
    items = spec.get("items")
    if isinstance(items, dict):
        yield from _schema_spec_texts(tool, param, items)
        item_props = (items.get("properties") or {}) if isinstance(items.get("properties"), dict) else {}
        for nested_name, nested in item_props.items():
            if isinstance(nested, dict) and nested.get("description"):
                yield tool, f"{param}.{nested_name}", str(nested["description"])
    for branch in spec.get("anyOf") or spec.get("oneOf") or []:
        yield from _schema_spec_texts(tool, param, branch)


def _mcp_tool_docstrings() -> list[tuple[str, str, str]]:
    assert _MCP_SERVERS.is_dir(), f"No está el catálogo MCP en {_MCP_SERVERS}"
    out: list[tuple[str, str, str]] = []
    for path in sorted(_MCP_SERVERS.glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in tree.body:
            if not isinstance(node, ast.FunctionDef):
                continue
            if not any(
                (isinstance(dec, ast.Attribute) and dec.attr == "tool")
                or (isinstance(dec, ast.Call) and isinstance(dec.func, ast.Attribute) and dec.func.attr == "tool")
                for dec in node.decorator_list
            ):
                continue
            tool = node.name
            for dec in node.decorator_list:
                if isinstance(dec, ast.Call):
                    for kw in dec.keywords:
                        if kw.arg == "name" and isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str):
                            tool = kw.value.value
            doc = ast.get_docstring(node) or ""
            out.append((tool, "(docstring)", doc))
    return out


def _skill_config_texts() -> list[tuple[str, str, str]]:
    out: list[tuple[str, str, str]] = []
    for script in ("consulta_activos_config", "paco_platform_config"):
        module = _load_script(script)
        for skill in getattr(module, "SKILLS", []):
            slug = str(skill.get("slug") or "?")
            for field in ("summary", "description"):
                if skill.get(field):
                    out.append((f"skill:{slug}", field, str(skill[field])))
            for line in skill.get("flujo") or []:
                out.append((f"skill:{slug}", "flujo", str(line)))
            for rule in skill.get("reglas") or []:
                if isinstance(rule, dict):
                    out.append((f"skill:{slug}", "regla", str(rule.get("detail") or "")))
                else:
                    out.append((f"skill:{slug}", "regla", str(rule)))
            for item in skill.get("required_tools") or []:
                if not isinstance(item, dict):
                    continue
                tool = str(item.get("tool") or item.get("name") or slug)
                for field in ("use_when", "avoid_when", "when", "not_for"):
                    if item.get(field):
                        out.append((tool, field, str(item[field])))
        for doc in getattr(module, "KNOWLEDGE", []):
            slug = str(doc.get("slug") or "?")
            for field in ("summary", "excerpt"):
                if doc.get(field):
                    out.append((f"knowledge:{slug}", field, str(doc[field])))
            for field in ("when_use", "not_for"):
                for line in doc.get(field) or []:
                    out.append((f"knowledge:{slug}", field, str(line)))
    return out


def _catalog_texts() -> list[tuple[str, str, str]]:
    texts: list[tuple[str, str, str]] = [
        ("*fallback*", "codigo_prinex", str(_CODIGO_PARAM["description"])),
    ]
    for tool, params in _EXTRA_PARAMS.items():
        for param, spec in params.items():
            if isinstance(spec, dict) and spec.get("description"):
                texts.append((tool, param, str(spec["description"])))
        schema = tool_to_openai_schema(SimpleNamespace(name=tool, description=tool, input_schema=None))
        texts.extend(_openai_schema_texts(schema))

    texts.extend(_mcp_tool_docstrings())

    local_mcp = _load_script("sync_mcp_local")
    for server in local_mcp.LOCAL_MCP:
        for tool in server.get("tools") or []:
            texts.append((str(tool["name"]), "(catalog-desc)", str(tool.get("desc") or "")))

    texts.extend(_skill_config_texts())
    for schema in CONTROL_TOOL_SCHEMAS + RUN_FILE_TOOL_SCHEMAS + HITO_TOOL_SCHEMAS:
        texts.extend(_openai_schema_texts(schema))

    access = KnowledgeAccess(
        areas={
            "demo": KnowledgeAreaGrant(
                slug="demo", name="Demo", path_prefix="demo/", description="", level="write",
            )
        }
    )
    for schema in build_knowledge_tool_schemas(access, include_fetch_file=True):
        texts.extend(_openai_schema_texts(schema))
    return texts


def test_detector_flags_the_incident_examples():
    assert find_real_identifiers(
        "Códigos. Ejemplo: CH-000-042-043-722,CH-000-042-043-724. Pestaña PS."
    ) == ["CH-000-042-043-722", "CH-000-042-043-724"]
    assert find_real_identifiers(
        "IDs SAREB. Ejemplo: 261939,16226,56741. La query es fija."
    ) == ["261939", "16226", "56741"]
    assert find_real_identifiers("ID Prinex (ej. 796-404 o VI-000-060-796-404).") == [
        "796-404",
        "VI-000-060-796-404",
    ]


def test_detector_allows_format_placeholders():
    assert find_real_identifiers(
        f"Formato: {EXAMPLE_CODE_FORMAT}. Los aporta el bucket; no hay códigos fijos."
    ) == []
    assert find_real_identifiers("Formato: entero de 4 a 8 dígitos. No hay IDs fijos.") == []
    assert find_real_identifiers("Máximo de coincidencias (1-50).") == []


def test_unpublished_format_template_is_not_in_the_constant():
    """Si alguien publica un molde nuevo, el test de catálogo tiene que fallar."""
    unpublished = f"{EXAMPLE_CODE_PREFIX}-000-000-000-00C"
    assert _is_format_template(unpublished)
    assert unpublished not in PUBLISHED_EXAMPLE_MARKERS
    assert find_format_examples(f"Formato: {unpublished}.") == [unpublished]


def test_kiril_and_mcp_publish_the_same_markers():
    path = _REPO / "mcp-servers" / "shared" / "published_examples.py"
    spec = importlib.util.spec_from_file_location("mcp_published_examples", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.PUBLISHED_EXAMPLE_MARKERS == PUBLISHED_EXAMPLE_MARKERS


def test_format_examples_come_from_published_markers():
    allowed = {marker.casefold() for marker in PUBLISHED_EXAMPLE_MARKERS}
    failures: list[str] = []
    seen: set[tuple[str, str, str]] = set()
    for tool, param, text in _catalog_texts():
        key = (tool, param, text)
        if key in seen:
            continue
        seen.add(key)
        for example in find_format_examples(text):
            if example.casefold() not in allowed:
                failures.append(f"{tool}.{param}: {example}")
    assert not failures, (
        "Descripciones con un ejemplo de formato que no está en "
        "PUBLISHED_EXAMPLE_MARKERS (el modelo lo pegará como dato):\n  - "
        + "\n  - ".join(failures)
    )


def test_model_facing_descriptions_have_no_real_identifiers():
    texts = _catalog_texts()
    mcp_tools = {tool for tool, param, _ in texts if param == "(docstring)"}
    assert len(mcp_tools) >= 28, f"El catálogo MCP recorrió {len(mcp_tools)} tools; se esperaban ≥ 28"

    failures: list[str] = []
    seen: set[tuple[str, str, str]] = set()
    for tool, param, text in texts:
        key = (tool, param, text)
        if key in seen:
            continue
        seen.add(key)
        hits = find_real_identifiers(text)
        if hits:
            failures.append(f"{tool}.{param}: {', '.join(hits)}")
    assert not failures, (
        "Descripciones expuestas al modelo con identificadores reales "
        "(el modelo los copia como dato):\n  - " + "\n  - ".join(failures)
    )
