"""Tools internas del lienzo (Agent Workspace): el agente coedita artefactos de la conversación.

Genéricas: no saben de ningún dominio. El artefacto es un documento de la conversación
(markdown, html…) que usuario y agente editan a la vez; cada cambio deja versión.
"""
from __future__ import annotations

import json
from typing import Any

from sqlalchemy.orm import Session

from app.models.workspace import ARTIFACT_KINDS, OFFICE_KINDS

T_LISTAR = "artefacto_listar"
T_LEER = "artefacto_leer"
T_CREAR = "artefacto_crear"
T_ACTUALIZAR = "artefacto_actualizar"
T_PANTALLA = "pantalla_mostrar"
WORKSPACE_TOOL_NAMES = frozenset({T_LISTAR, T_LEER, T_CREAR, T_ACTUALIZAR, T_PANTALLA})
# Clave interna: el motor saca el bloque de la respuesta de la tool y lo añade al mensaje.
UI_BLOCK_KEY = "_cwp_ui_block"


def _fn(name: str, description: str, properties: dict[str, Any], required: list[str]) -> dict[str, Any]:
    return {"type": "function", "function": {"name": name, "description": description,
                                             "parameters": {"type": "object", "properties": properties,
                                                            "required": required}}}


def build_workspace_tool_schemas() -> list[dict[str, Any]]:
    return [
        _fn(T_LISTAR, "Lista los artefactos del lienzo de esta conversación (id, título, tipo, versión).", {}, []),
        _fn(T_LEER, ("Lee el contenido vigente de un artefacto del lienzo (el usuario puede haberlo editado). "
                     "En artefactos Office devuelve el texto extraído del binario: CSV para Excel, "
                     "markdown para Word/PowerPoint."),
            {"id_artefacto": {"type": "string"}}, ["id_artefacto"]),
        _fn(T_CREAR, (
            "Crea un artefacto en el lienzo, visible y editable por el usuario a la vez que tú. "
            "Para Word/Excel/PowerPoint pasa id_fichero (un fichero de la conversación) o el tipo "
            "document/sheet/presentation para uno en blanco: se abre en el editor Office."),
            {"titulo": {"type": "string"},
             "tipo": {"type": "string", "enum": list(ARTIFACT_KINDS),
                      "description": "markdown (por defecto), html (se renderiza vivo en el lienzo: composiciones "
                                     "con JS y gráficos interactivos, librerías por CDN), document, sheet o presentation."},
             "contenido": {"type": "string", "description": "Texto del documento: markdown/html para los tipos "
                          "de texto; para document/presentation usa markdown (# título, ## subtítulo, - listas, "
                          "tablas |a|b|, **negrita**, *cursiva*; en presentation --- separa diapositivas) y para "
                          "sheet usa CSV (primera fila = cabecera). El servidor genera el binario Office."},
             "id_fichero": {"type": "string", "description": "file_id de un .docx/.xlsx/.pptx de la conversación."}},
            ["titulo"]),
        _fn(T_ACTUALIZAR, (
            "Actualiza un artefacto. Pasa la versión que leíste: si el usuario lo cambió entretanto, la tool "
            "devuelve la versión actual para que integres sus cambios. Para artefactos Office tienes dos vías: "
            "«operaciones» (lista de cambios puntuales sobre el documento actual, CONSERVA el formato del "
            "usuario — es la vía habitual) o «contenido» (reescribe el documento entero: markdown para "
            "document/presentation con --- entre diapositivas, CSV para sheet; PIERDE el formato previo). "
            "Operaciones sheet: celda_valor{celda,valor}, celdas_valores{rango,valores[[..]]}, celdas_limpiar{rango}, "
            "celdas_formato{rango, relleno?, color?, negrita?, cursiva?, subrayado?, tam?, alinear?, formato_num?, borde?}, "
            "filas_insertar/filas_eliminar{fila,n}, columnas_insertar/columnas_eliminar{columna,n}, columna_ancho{columna,ancho}, "
            "fila_alto{fila,alto}, combinar/descombinar{rango}, ordenar{rango,columna,descendente?}, autofiltro{rango}, "
            "congelar{celda}, hoja_crear{nombre}, hoja_renombrar{nuevo}, hoja_eliminar{hoja}. "
            "Operaciones document: parrafo_insertar{texto,estilo?,posicion?}, titulo{texto,nivel?}, lista{items,numerada?}, "
            "tabla_insertar{filas[[..]]}, buscar_reemplazar{buscar,reemplazar}, formato_texto{buscar,negrita?,cursiva?,"
            "subrayado?,color?,resaltado?,tam?}, salto_pagina{}. "
            "Operaciones presentation: diapositiva_nueva{titulo,bullets?}, diapositiva_eliminar{indice}, "
            "diapositiva_titulo{indice,titulo}, diapositiva_contenido{indice,lineas}, texto_reemplazar{buscar,reemplazar}, "
            "formato_texto{buscar,indice?,negrita?,color?,tam?}, notas{indice,texto}. "
            "Colores en hex sin # (FFFF00 amarillo). Índices de diapositiva/posición 1-based."),
            {"id_artefacto": {"type": "string"}, "contenido": {"type": "string"},
             "version_base": {"type": "integer", "description": "Versión leída con artefacto_leer."},
             "titulo": {"type": "string"},
             "operaciones": {"type": "array", "items": {"type": "object"},
                             "description": "Artefactos Office: cambios puntuales preservando el formato del usuario."},
             "id_fichero": {"type": "string", "description": "Artefactos Office: file_id del fichero con la nueva versión."}},
            ["id_artefacto", "version_base"]),
        _fn(T_PANTALLA, (
            "Muestra al usuario una pantalla interactiva en el lienzo (A2UI v1.0, catálogo básico): "
            "componentes en lista plana {id, component, …props} enlazados por id (child/children), raíz id «root». "
            "Catálogo: Text(text; «# » al inicio para títulos; variant caption|body), Image(url https), Row/Column(children), List, Card(child), "
            "Tabs(tabs:[{title, child}]), Modal(trigger, content), Divider, Button(child, action:{event:{name, context}}), "
            "TextField(label, value), CheckBox, ChoicePicker(label, options:[{label, value}], value), Slider, DateTimeInput. "
            "Valores enlazados a datos: {\"@path\": \"/ruta\"}. Cuando el usuario pulse un botón recibirás un mensaje "
            "con el nombre del evento y su context resuelto. Para escribir en otro sistema usa luego las tools del conector."),
            {"titulo": {"type": "string"},
             "componentes": {"type": "array", "items": {"type": "object"}},
             "datos": {"type": "object", "description": "Modelo de datos inicial de la pantalla."}},
            ["titulo", "componentes"]),
    ]


def workspace_prompt_section() -> str:
    return (
        "## Lienzo\n"
        "La conversación tiene un lienzo con artefactos que el usuario ve y edita a la vez que tú. "
        "Cuando el resultado sea un documento que el usuario va a revisar o retocar, créalo con "
        f"{T_CREAR} en vez de pegarlo entero en el chat, y en el chat resume qué has hecho. "
        "Para una composición de datos o texto con gráficos interactivos (dashboard, comparativas, "
        "exploración de datos) usa el tipo html: se renderiza vivo en el lienzo — documento completo "
        "autocontenido con los datos ya incrustados, JavaScript y librerías por CDN (Chart.js, ECharts…); "
        "el JS corre aislado, sin acceso a la app. "
        "Datos en vivo: dentro del documento existe `await cwp.callTool('nombre_tool', {args})` — llama a "
        "las tools concedidas en la conversación (MCPs, bases de datos) con la misma gobernanza; úsala "
        "para refrescar el dashboard o paginar, y guarda una copia de los datos incrustada por si el "
        "documento se abre sin sesión. "
        "Un dashboard no es solo visualización: es un interface completo a los sistemas de "
        "backend — una mini-aplicación accionable dentro del artefacto. Requisitos siempre: "
        "fila de KPIs + al menos un gráfico explicativo (barras, líneas, histograma, donut) — "
        "los KPIs son controles: al pulsarlos filtran los datos mostrados y quedan marcados "
        "visualmente como filtro activo (borde/tinte de acento + etiqueta del filtro), y al "
        "pulsarlos de nuevo quitan el filtro; "
        "navegación interna interactiva (filtros, búsqueda, pestañas o vistas, detalle al pulsar "
        "una fila) y acciones reales vía cwp.callTool. Acciones: selección múltiple con "
        "checkboxes + barra de acciones masivas («aprobar seleccionados», «rechazar todos», "
        "«reasignar»…) que ejecuta la tool de escritura sobre cada elemento marcado — si la "
        "tool admite listas/arrays, úsala para operar el lote en una sola llamada y una sola "
        "confirmación; si no, itera los elementos (cada escritura pide su confirmación); "
        "acciones por fila coherentes con su "
        "estado (una fila aprobada no ofrece «aprobar»); solo acciones respaldadas por tools "
        "concedidas reales — nunca un botón sin tool detrás; y `agente_mensajear` "
        "({destino, mensaje, canal?, asunto?}) para avisar a otros agentes por el bus. "
        "Todo control debe tener un handler funcional, nunca decorativo. "
        "Los artefactos Office se leen con "
        f"{T_LEER} (devuelve texto: CSV en Excel, markdown en Word/PowerPoint) y se editan con "
        f"{T_ACTUALIZAR} + «operaciones»: cambios puntuales sobre el binario actual (dar color a "
        "celdas, escribir rangos, insertar filas, buscar y reemplazar, añadir diapositivas…) que "
        "CONSERVAN el formato que el usuario aplicó. Usa «contenido» solo para reescribir el "
        "documento entero. "
        "Vara de calidad: documentos formales, bien estructurados (título, secciones, tablas cuando "
        "ayuden), redacción profesional y cifras con su fuente — nada de placeholders ni texto de "
        "relleno. "
        "Sistema de diseño de los html (síguelo siempre salvo petición contraria): tipografía CWP "
        "fija importada por Google Fonts — 'Space Grotesk' para texto y títulos, 'Space Mono' para "
        "etiquetas, metadatos y cifras de tabla, 'Doto' solo para cifras hero (KPIs) y la marca; "
        "pesos 400/500 exclusivamente — la jerarquía se expresa con tamaño, letter-spacing y color, "
        "nunca con negritas. Tema claro cálido por defecto: fondo crema #F7F4EF, tarjetas blancas "
        "redondeadas (12-18px) con sombra suave, texto tinta #1C1A17, secundarios #5B564E/#9A9489; "
        "acento de marca #E58C00 y secundario #315E81 — si el tenant tiene color corporativo "
        "conocido, úsalo como acento en su lugar. Anatomía: cabecera con marca, contexto y chip de "
        "«datos en vivo»; fila de KPIs con valores en Doto; rejilla con UNA sola tarjeta principal "
        "(la tabla o gráfico que importa) y paneles laterales de apoyo; pie con la fuente de datos. "
        "Tokens en :root referenciados con var(), pills redondeadas para estados (verde ok, ámbar "
        "aviso, rojo peligro, azul info), español, responsive. No uses: tema oscuro ni estética "
        "terminal, negritas, Arial/Inter/Roboto, ni más de una tarjeta destacada por vista. "
        f"Antes de modificar un artefacto, léelo con {T_LEER}: el usuario puede haberlo cambiado."
    )


def _json(data: dict[str, Any]) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)


def _canvas_session(db: Session, session: Any) -> Any:
    """Lienzo efectivo: en una entrega del bus de una sala de discusión, los artefactos
    son los de la sesión de la sala (el documento compartido), no los de la sesión-hilo
    del agente que atiende el mensaje."""
    try:
        from app.services.agent_bus import current_delivery
        from app.models.conversation import ConversationSession

        sala = ((current_delivery.get() or {}).get("sala") or {})
        sid = sala.get("session_id")
        if sid:
            s = db.get(ConversationSession, sid)
            if s is not None:
                return s
    except Exception:  # noqa: BLE001 — sin sala, el lienzo es el de la propia sesión
        pass
    return session


def _actor(agent: Any) -> str:
    from app.services.workspace_service import ACTOR_AGENT

    return f"agent:{agent.slug}" if agent is not None and getattr(agent, "slug", None) else ACTOR_AGENT


def _office_write(db: Session, session: Any, artifact: Any, contenido: str, replace_fn, *,
                  base_version: int | None = None, title: Any = None, author: str) -> Any:
    """Escribe en un artefacto Office: texto → binario (docx/xlsx/pptx) → nueva versión."""
    from app.services.office_build import build_office_bytes
    from app.services.workspace_service import WorkspaceError

    try:
        blob = build_office_bytes(artifact.kind, contenido)
    except Exception as exc:
        raise WorkspaceError(f"No se pudo generar el {artifact.kind}: {exc}", 400)
    a = replace_fn(db, session, artifact, content=blob, author=author, base_version=base_version)
    if title and str(title).strip():
        a.title = str(title).strip()[:200]
    return a


def _office_update(db: Session, session: Any, args: dict[str, Any], *, author: str) -> dict[str, Any]:
    from app.services.conversation_file_service import get_conversation_file, load_conversation_file_content
    from app.services.workspace_service import artifact_out, get_artifact
    from app.services.workspace_office import replace_office_file

    a = get_artifact(db, session, str(args.get("id_artefacto")))
    cf = get_conversation_file(db, session, str(args.get("id_fichero")))
    if cf is None:
        return {"ok": False, "error": "id_fichero no es un fichero de esta conversación"}
    base = args.get("version_base")
    replace_office_file(db, session, a, content=load_conversation_file_content(cf), author=author,
                        base_version=int(base) if base is not None else None)
    db.commit()
    return {"ok": True, "artefacto": artifact_out(a, with_content=False)}


def execute_workspace_tool(db: Session, name: str, args: dict[str, Any], *, session: Any, agent: Any = None) -> str:
    from app.services.workspace_service import (
        WorkspaceError,
        artifact_out,
        create_artifact,
        get_artifact,
        list_artifacts,
        update_artifact,
    )

    if session is None:
        return _json({"ok": False, "error": "El lienzo solo existe dentro de una conversación."})
    session = _canvas_session(db, session)
    author = _actor(agent)
    if name == T_PANTALLA:
        from app.services.a2ui import A2uiError, a2ui_block, validate_surface

        try:
            surface = validate_surface(args.get("componentes"), args.get("datos"), title=str(args.get("titulo") or ""))
        except A2uiError as exc:
            return _json({"ok": False, "error": f"Pantalla no válida: {exc}"})
        return _json({"ok": True, "pantalla": surface["surfaceId"], "componentes": len(surface["components"]),
                      UI_BLOCK_KEY: a2ui_block(surface)})
    try:
        if name == T_LISTAR:
            items = [artifact_out(a, with_content=False) for a in list_artifacts(db, session)]
            return _json({"ok": True, "artefactos": items})
        if name == T_LEER:
            a = get_artifact(db, session, str(args.get("id_artefacto")))
            out = artifact_out(a, with_content=a.kind not in OFFICE_KINDS)
            if a.kind in OFFICE_KINDS:
                from app.services.conversation_file_service import (
                    get_conversation_file, load_conversation_file_content)
                from app.services.office_build import extract_office_text

                try:
                    cf = get_conversation_file(db, session, str(a.file_id))
                    out["contenido"] = extract_office_text(a.kind, load_conversation_file_content(cf))
                    out["nota"] = ("Contenido extraído del binario Office que el usuario edita en ONLYOFFICE. "
                                   "Escribe cambios con artefacto_actualizar + contenido (markdown para "
                                   "document/presentation, CSV para sheet) pasando esta versión como version_base.")
                except Exception as exc:
                    out["nota"] = f"No se pudo extraer el contenido del fichero Office: {exc}"
            return _json({"ok": True, "artefacto": out})
        if name == T_CREAR:
            from app.services.agent_bus import current_delivery
            from app.services.sala_service import room_for_session

            sala = ((current_delivery.get() or {}).get("sala") or {})
            doc_id = sala.get("artefacto")
            if not doc_id:
                room = room_for_session(db, str(session.id))
                if room is not None and room.doc_artifact_id:
                    doc_id = str(room.doc_artifact_id)
            if doc_id:
                return _json({"ok": False,
                              "error": "La sala tiene un único documento compartido: no crees artefactos "
                                       f"nuevos, actualízalo con {T_ACTUALIZAR} (id_artefacto={doc_id})."})
            kind = str(args.get("tipo") or "markdown")
            if args.get("id_fichero") or kind in OFFICE_KINDS:
                from app.services.workspace_office import create_office_artifact, replace_office_file

                a = create_office_artifact(db, session, author=author, kind=kind,
                                           file_id=args.get("id_fichero"), title=args.get("titulo"))
                if args.get("contenido") and not args.get("id_fichero"):
                    a = _office_write(db, session, a, str(args["contenido"]), replace_office_file,
                                      author=author)
            else:
                a = create_artifact(db, session, title=str(args.get("titulo") or ""), kind=kind,
                                    content=str(args.get("contenido") or ""), author=author)
            db.commit()
            return _json({"ok": True, "artefacto": artifact_out(a, with_content=False)})
        if name == T_ACTUALIZAR:
            base = args.get("version_base")
            if args.get("id_fichero"):
                return _json(_office_update(db, session, args, author=author))
            if args.get("contenido") is None and args.get("operaciones") is None:
                return _json({"ok": False, "error": "Falta contenido u operaciones (o id_fichero si el artefacto es Office)."})
            a = get_artifact(db, session, str(args.get("id_artefacto")))
            if a.kind in OFFICE_KINDS:
                from app.services.workspace_office import replace_office_file

                if args.get("operaciones"):
                    from app.services.conversation_file_service import (
                        get_conversation_file, load_conversation_file_content)
                    from app.services.office_edit import apply_office_ops

                    cf = get_conversation_file(db, session, str(a.file_id))
                    try:
                        blob, done = apply_office_ops(a.kind, load_conversation_file_content(cf), args["operaciones"])
                    except Exception as exc:
                        return _json({"ok": False, "error": f"Operación no aplicada (nada se guardó): {exc}"})
                    a = replace_office_file(db, session, a, content=blob, author=author,
                                            base_version=int(base) if base is not None else None)
                    db.commit()
                    return _json({"ok": True, "aplicadas": done, "artefacto": artifact_out(a, with_content=False)})
                a = _office_write(db, session, a, str(args.get("contenido") or ""), replace_office_file,
                                  base_version=int(base) if base is not None else None,
                                  title=args.get("titulo"), author=author)
                db.commit()
                return _json({"ok": True, "artefacto": artifact_out(a, with_content=False)})
            a = update_artifact(db, session, str(args.get("id_artefacto")), content=str(args.get("contenido") or ""),
                                base_version=int(base) if base is not None else None, author=author,
                                title=args.get("titulo"))
            db.commit()
            return _json({"ok": True, "artefacto": artifact_out(a, with_content=False)})
    except WorkspaceError as exc:
        db.rollback()
        return _json({"ok": False, "error": str(exc), **exc.payload})
    return _json({"ok": False, "error": f"Tool de lienzo desconocida: {name}"})
