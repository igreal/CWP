"""Tools internas del lienzo (Agent Workspace): el agente coedita artefactos de la conversación.

Genéricas: no saben de ningún dominio. El artefacto es un documento de la conversación
(markdown, html…) que usuario y agente editan a la vez; cada cambio deja versión.
"""
from __future__ import annotations

import json
from typing import Any

from sqlalchemy.orm import Session

from app.models.workspace import ARTIFACT_KINDS

T_LISTAR = "artefacto_listar"
T_LEER = "artefacto_leer"
T_CREAR = "artefacto_crear"
T_ACTUALIZAR = "artefacto_actualizar"
WORKSPACE_TOOL_NAMES = frozenset({T_LISTAR, T_LEER, T_CREAR, T_ACTUALIZAR})


def _fn(name: str, description: str, properties: dict[str, Any], required: list[str]) -> dict[str, Any]:
    return {"type": "function", "function": {"name": name, "description": description,
                                             "parameters": {"type": "object", "properties": properties,
                                                            "required": required}}}


def build_workspace_tool_schemas() -> list[dict[str, Any]]:
    return [
        _fn(T_LISTAR, "Lista los artefactos del lienzo de esta conversación (id, título, tipo, versión).", {}, []),
        _fn(T_LEER, "Lee el contenido vigente de un artefacto del lienzo (el usuario puede haberlo editado).",
            {"id_artefacto": {"type": "string"}}, ["id_artefacto"]),
        _fn(T_CREAR, "Crea un artefacto en el lienzo, visible y editable por el usuario a la vez que tú.",
            {"titulo": {"type": "string"},
             "tipo": {"type": "string", "enum": list(ARTIFACT_KINDS[:2]), "description": "markdown (por defecto) o html."},
             "contenido": {"type": "string"}},
            ["titulo", "contenido"]),
        _fn(T_ACTUALIZAR, (
            "Reemplaza el contenido de un artefacto. Pasa la versión que leíste: si el usuario lo cambió "
            "entretanto, la tool devuelve la versión actual para que integres sus cambios."),
            {"id_artefacto": {"type": "string"}, "contenido": {"type": "string"},
             "version_base": {"type": "integer", "description": "Versión leída con artefacto_leer."},
             "titulo": {"type": "string"}},
            ["id_artefacto", "contenido", "version_base"]),
    ]


def workspace_prompt_section() -> str:
    return (
        "## Lienzo\n"
        "La conversación tiene un lienzo con artefactos que el usuario ve y edita a la vez que tú. "
        "Cuando el resultado sea un documento que el usuario va a revisar o retocar, créalo con "
        f"{T_CREAR} en vez de pegarlo entero en el chat, y en el chat resume qué has hecho. "
        f"Antes de modificar un artefacto, léelo con {T_LEER}: el usuario puede haberlo cambiado."
    )


def _json(data: dict[str, Any]) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)


def execute_workspace_tool(db: Session, name: str, args: dict[str, Any], *, session: Any) -> str:
    from app.services.workspace_service import (
        ACTOR_AGENT,
        WorkspaceError,
        artifact_out,
        create_artifact,
        get_artifact,
        list_artifacts,
        update_artifact,
    )

    if session is None:
        return _json({"ok": False, "error": "El lienzo solo existe dentro de una conversación."})
    try:
        if name == T_LISTAR:
            items = [artifact_out(a, with_content=False) for a in list_artifacts(db, session)]
            return _json({"ok": True, "artefactos": items})
        if name == T_LEER:
            return _json({"ok": True, "artefacto": artifact_out(get_artifact(db, session, str(args.get("id_artefacto"))))})
        if name == T_CREAR:
            a = create_artifact(db, session, title=str(args.get("titulo") or ""), kind=str(args.get("tipo") or "markdown"),
                                content=str(args.get("contenido") or ""), author=ACTOR_AGENT)
            db.commit()
            return _json({"ok": True, "artefacto": artifact_out(a, with_content=False)})
        if name == T_ACTUALIZAR:
            base = args.get("version_base")
            a = update_artifact(db, session, str(args.get("id_artefacto")), content=str(args.get("contenido") or ""),
                                base_version=int(base) if base is not None else None, author=ACTOR_AGENT,
                                title=args.get("titulo"))
            db.commit()
            return _json({"ok": True, "artefacto": artifact_out(a, with_content=False)})
    except WorkspaceError as exc:
        db.rollback()
        return _json({"ok": False, "error": str(exc), **exc.payload})
    return _json({"ok": False, "error": f"Tool de lienzo desconocida: {name}"})
