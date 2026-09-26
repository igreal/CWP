"""Guardarraíl de citas: un identificador afirmado tiene que constar en la evidencia.

No conoce columnas ni tools de un agente. Extrae enteros de 4 a 9 dígitos y
códigos compuestos del texto o de un argumento, y los contrasta con resultados
de tool, ficheros y valores aportados, y documentos de knowledge del agente.
"""
from __future__ import annotations

import re
import zipfile
from io import BytesIO
from typing import Any, Iterable

from sqlalchemy.orm import Session

from app.models.agent import Agent
from app.models.agent_run import AgentRun, AgentRunStep
from app.services.knowledge_access import load_agent_knowledge_access
from app.services.knowledge_storage import KnowledgeStorageError, get_knowledge_storage
from app.services.mcp_artifacts import (
    HIDDEN_ARG_KEYS,
    HIDDEN_RESULT_KEYS,
    load_tool_result,
    parse_arg_ref,
)
from app.services.run_file_service import list_run_files, load_run_file_content
from app.services.run_file_storage import RunFileStorageError

TOKEN_RE = re.compile(r"(?<!\d)(\d{4,9})(?!\d)")
# Código compuesto genérico: prefijo + 2 o más tramos. No describe un formato de negocio.
COMPOUND_RE = re.compile(
    r"(?<![A-Za-z0-9])([A-Za-z]{1,8}(?:-[A-Za-z0-9]{2,}){2,})(?![A-Za-z0-9])"
)
ISO_DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
DMY_DATE_RE = re.compile(r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b")
# Año-mes (2026-09, 09/2026): referencia temporal, no identificador de negocio.
YEAR_MONTH_RE = re.compile(r"(?<![\d/-])(\d{4}[-/]\d{1,2}|\d{1,2}[-/]\d{4})(?![\d/-])")
# Placeholders de fecha en prompts (YYYY-MM-DD, dd/mm/aaaa, DD/MM/YYYY).
DATE_PLACEHOLDER_RE = re.compile(
    r"(?i)(?<![A-Za-z0-9])("
    r"y{2,4}[-/]m{1,2}[-/]d{1,2}|"
    r"d{1,2}[-/]m{1,2}[-/]y{2,4}|"
    r"d{1,2}[-/]m{1,2}[-/]a{2,4}"
    r")(?![A-Za-z0-9])"
)
PERCENT_RE = re.compile(r"\d{4,9}\s*%")
COUNT_RE = re.compile(
    r"\b\d{4,9}\s+(?:activos?|filas?|registros?|expedientes?|inmuebles?|"
    r"documentos?|ficheros?|pasos?|items?|elementos?|casos?|ocupantes?)\b",
    re.IGNORECASE,
)
RATIO_RE = re.compile(r"\b\d{4,9}\s+de\s+\d{1,9}\b", re.IGNORECASE)
AMOUNT_RE = re.compile(
    r"\d{1,3}(?:[.\s]\d{3})+(?:[.,]\d+)?|\d{4,9}\s*(?:€|eur(?:os)?)\b",
    re.IGNORECASE,
)
DENIAL_NEAR_RE = re.compile(
    r"(no\s+consta|no\s+aparece|no\s+existe|no\s+figura|sin\s+constancia|"
    r"no\s+he\s+consultado|no\s+est[aá]\s+en|no\s+est[aá]n\s+en)",
    re.IGNORECASE,
)

_TEXT_EXTS = (".md", ".txt", ".csv", ".json", ".yaml", ".yml")
_KNOWLEDGE_FILE_CAP = 80
_KNOWLEDGE_BYTES_CAP = 200_000

CITATION_ERROR = (
    "`{token}` no consta en ningún resultado de este ciclo. Si necesitas "
    "referirte a un dato que no has consultado, dilo como lo que es —\"no consta\"— "
    "y consúltalo; no lo afirmes."
)
LITERAL_ARG_ERROR = (
    "`{token}` no consta en ningún resultado de este ciclo. "
    'No copies el valor a mano: usa {{"desde":"paso:N","columna":"X"}}.'
)
_LITERAL_GUARD_SKIP_KEYS = frozenset({
    *HIDDEN_ARG_KEYS,
    "hojas_ref",
    "file_id",
})


def _spans(text: str, *patterns: re.Pattern[str]) -> list[tuple[int, int]]:
    out: list[tuple[int, int]] = []
    for pattern in patterns:
        out.extend(m.span() for m in pattern.finditer(text))
    return out


def _inside(index: int, spans: Iterable[tuple[int, int]]) -> bool:
    return any(start <= index < end for start, end in spans)


def _denied(text: str, start: int, end: int) -> bool:
    window = text[max(0, start - 70) : min(len(text), end + 70)]
    return bool(DENIAL_NEAR_RE.search(window))


def _date_like_token(token: str) -> bool:
    return bool(
        ISO_DATE_RE.fullmatch(token)
        or DMY_DATE_RE.fullmatch(token)
        or DATE_PLACEHOLDER_RE.fullmatch(token)
    )


def tokens_in_text(text: str) -> list[str]:
    """Identificadores en orden de aparición: enteros 4–9 y códigos compuestos."""
    if not text:
        return []
    excluded = _spans(text, ISO_DATE_RE, DMY_DATE_RE, YEAR_MONTH_RE, DATE_PLACEHOLDER_RE)
    hits: list[tuple[int, str]] = []
    for match in TOKEN_RE.finditer(text):
        if _inside(match.start(), excluded):
            continue
        hits.append((match.start(), match.group(1)))
    for match in COMPOUND_RE.finditer(text):
        if _inside(match.start(), excluded):
            continue
        token = match.group(1)
        if _date_like_token(token):
            continue
        hits.append((match.start(), token))
    hits.sort(key=lambda item: item[0])
    seen: list[str] = []
    for _, token in hits:
        if token not in seen:
            seen.append(token)
    return seen


def claimed_tokens(text: str) -> list[str]:
    """Identificadores que el texto afirma, no fechas/recuentos/importes/negaciones."""
    if not text:
        return []
    excluded = _spans(
        text,
        ISO_DATE_RE,
        DMY_DATE_RE,
        YEAR_MONTH_RE,
        DATE_PLACEHOLDER_RE,
        PERCENT_RE,
        COUNT_RE,
        RATIO_RE,
        AMOUNT_RE,
    )
    seen: list[str] = []
    for match in TOKEN_RE.finditer(text):
        if _inside(match.start(), excluded):
            continue
        if _denied(text, match.start(), match.end()):
            continue
        token = match.group(1)
        if token not in seen:
            seen.append(token)
    for match in COMPOUND_RE.finditer(text):
        if _inside(match.start(), excluded):
            continue
        if _denied(text, match.start(), match.end()):
            continue
        token = match.group(1)
        if _date_like_token(token):
            continue
        if token not in seen:
            seen.append(token)
    return seen


def extract_tokens(*parts: Any) -> set[str]:
    """Identificadores que aparecen en la evidencia (sin filtrar afirmaciones)."""
    found: set[str] = set()

    def walk(value: Any, skip_keys: frozenset[str] | None = None) -> None:
        if value is None:
            return
        if isinstance(value, dict):
            hidden = skip_keys or frozenset()
            for key, item in value.items():
                if key in hidden:
                    continue
                walk(item, skip_keys)
            return
        if isinstance(value, (list, tuple, set)):
            for item in value:
                walk(item, skip_keys)
            return
        if isinstance(value, bool):
            return
        if isinstance(value, int) and not isinstance(value, bool):
            token = str(value)
            if 4 <= len(token) <= 9:
                found.add(token)
            return
        text = value if isinstance(value, str) else str(value)
        found.update(tokens_in_text(text))

    for part in parts:
        walk(part, frozenset(HIDDEN_RESULT_KEYS) if isinstance(part, dict) else None)
    return found


def _xlsx_text(content: bytes) -> str:
    try:
        with zipfile.ZipFile(BytesIO(content)) as archive:
            chunks: list[str] = []
            for name in archive.namelist():
                if name.endswith(".xml"):
                    chunks.append(archive.read(name).decode("utf-8", errors="ignore"))
            return "\n".join(chunks)
    except (zipfile.BadZipFile, OSError):
        return ""


def _bytes_as_text(filename: str, content: bytes) -> str:
    lower = (filename or "").lower()
    if lower.endswith((".xlsx", ".xlsm", ".docx")):
        return _xlsx_text(content)
    try:
        return content.decode("utf-8")
    except UnicodeDecodeError:
        return content.decode("latin-1", errors="ignore")


def _tool_result_evidence(run: AgentRun, db: Session) -> set[str]:
    tokens: set[str] = set()
    steps = (
        db.query(AgentRunStep)
        .filter(AgentRunStep.run_id == run.id, AgentRunStep.kind == "tool_call")
        .all()
    )
    for step in steps:
        detail = step.detail if isinstance(step.detail, dict) else {}
        tokens |= extract_tokens(detail)
        stored = load_tool_result(run, step.seq)
        if stored is not None:
            tokens |= extract_tokens(stored)
    return tokens


def _people_and_files_evidence(run: AgentRun, db: Session) -> set[str]:
    tokens = extract_tokens(run.context or {})
    for rf in list_run_files(db, run):
        tokens |= extract_tokens(rf.filename, rf.context_key)
        try:
            content = load_run_file_content(rf)
        except (RunFileStorageError, Exception):
            continue
        tokens |= extract_tokens(_bytes_as_text(rf.filename, content))
    return tokens


def _walk_knowledge_paths(storage: Any, prefix: str, access: Any, budget: list[int]) -> list[str]:
    paths: list[str] = []
    if budget[0] <= 0:
        return paths
    try:
        entries = storage.list(prefix)
    except KnowledgeStorageError:
        return paths
    for entry in entries:
        if budget[0] <= 0:
            break
        if entry.is_folder:
            folder = entry.path if entry.path.endswith("/") else entry.path + "/"
            if access.can_read(folder):
                paths.extend(_walk_knowledge_paths(storage, folder, access, budget))
            continue
        if not any(entry.path.lower().endswith(ext) for ext in _TEXT_EXTS):
            continue
        if not access.can_read(entry.path):
            continue
        budget[0] -= 1
        paths.append(entry.path)
    return paths


def _knowledge_evidence(agent: Agent, db: Session) -> set[str]:
    access = load_agent_knowledge_access(db, str(agent.id))
    if not access:
        return set()
    storage = get_knowledge_storage()
    tokens: set[str] = set()
    budget = [_KNOWLEDGE_FILE_CAP]
    for grant in access.areas.values():
        prefix = grant.path_prefix if grant.path_prefix.endswith("/") else grant.path_prefix + "/"
        for path in _walk_knowledge_paths(storage, prefix, access, budget):
            try:
                raw = storage.load(path)
            except KnowledgeStorageError:
                continue
            if len(raw) > _KNOWLEDGE_BYTES_CAP:
                raw = raw[:_KNOWLEDGE_BYTES_CAP]
            try:
                text = raw.decode("utf-8")
            except UnicodeDecodeError:
                continue
            tokens |= extract_tokens(text)
    return tokens


def cycle_evidence_tokens(db: Session, run: AgentRun, agent: Agent) -> set[str]:
    return (
        _tool_result_evidence(run, db)
        | _people_and_files_evidence(run, db)
        | _knowledge_evidence(agent, db)
    )


def control_human_text(tool_name: str, args: dict[str, Any]) -> str:
    """Texto que lee una persona en una tool de control. Vacío = no hay nada que auditar."""
    if tool_name == "solicitar_datos":
        parts: list[str] = []
        for pet in args.get("peticiones") or []:
            if isinstance(pet, dict):
                parts.append(str(pet.get("prompt") or ""))
        return "\n".join(parts)
    if tool_name == "solicitar_aprobacion":
        return f"{args.get('titulo') or ''}\n{args.get('contexto') or ''}"
    if tool_name == "finalizar_ciclo":
        return str(args.get("resumen") or "")
    if tool_name == "escalar":
        return str(args.get("motivo") or args.get("resumen") or args.get("contexto") or "")
    return ""


def literal_args_guard_error(
    db: Session,
    run: AgentRun,
    agent: Agent,
    args: dict[str, Any] | None,
) -> str | None:
    """Rechaza un literal cuyo identificador no consta en la evidencia del ciclo."""
    if not isinstance(args, dict):
        return None
    evidence: set[str] | None = None
    for key, raw in args.items():
        if key in _LITERAL_GUARD_SKIP_KEYS:
            continue
        if parse_arg_ref(raw) is not None:
            continue
        found = extract_tokens(raw)
        if not found:
            continue
        if evidence is None:
            evidence = cycle_evidence_tokens(db, run, agent)
        text = raw if isinstance(raw, str) else str(raw)
        ordered = [token for token in tokens_in_text(text) if token in found]
        unknown = [token for token in ordered if token not in evidence]
        if unknown:
            return LITERAL_ARG_ERROR.format(token=unknown[0])
    return None


def citation_guard_error(
    db: Session,
    run: AgentRun,
    agent: Agent,
    tool_name: str,
    args: dict[str, Any],
) -> str | None:
    text = control_human_text(tool_name, args)
    claimed = claimed_tokens(text)
    if not claimed:
        return None
    evidence = cycle_evidence_tokens(db, run, agent)
    unknown = [token for token in claimed if token not in evidence]
    if not unknown:
        return None
    return CITATION_ERROR.format(token=unknown[0])
