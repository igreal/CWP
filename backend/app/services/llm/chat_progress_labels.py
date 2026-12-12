"""Etiquetas legibles para eventos de progreso del chat."""
from __future__ import annotations

TOOL_PROGRESS_LABELS: dict[str, str] = {
    "resolve_asset_id": "Resolviendo identificador del activo",
    "search_activos": "Buscando activos por ID o tipo (AP/VI)",
    "get_asset_general": "Consultando datos generales del inmueble",
    "get_ficha_activo": "Consultando ficha del inmueble",
    "get_asset_full_dossier": "Componiendo ficha completa del activo",
    "get_cartera_activo": "Consultando cartera Prinex",
    "get_tenant_contract": "Consultando contrato de alquiler",
    "list_estados_activo": "Consultando estados en cartera",
    "list_expedientes_sae": "Consultando expedientes judiciales (SAE)",
    "get_expediente_sae": "Detalle de expediente judicial",
    "get_possession_status": "Consultando estado posesorio completo (GDP)",
    "get_occupancy_reports": "Consultando informes ocupacionales",
    "get_asset_registro_catastro": "Consultando datos registrales/catastrales",
    "get_posesion": "Consultando ocupación y posesión (GDP)",
    "list_informes_ocupacionales": "Consultando informes ocupacionales",
    "list_ocupantes": "Consultando ocupantes registrados",
    "guardar_fichero_ciclo": "Guardando fichero del ciclo",
    "leer_fichero_ciclo": "Leyendo fichero del ciclo",
    "marcar_hito": "Marcando hito del ciclo",
    "excel_escribir": "Generando Excel",
    "excel_leer": "Leyendo Excel",
    "fs_depositar": "Depositando fichero",
    "fs_leer": "Leyendo fichero depositado",
    "enviar_mensaje": "Dejando un mensaje a otro agente",
    "leer_mensajes": "Leyendo el tablón de mensajes",
    "notificar_usuario": "Avisando a una persona",
    "ticket_buscar": "Buscando tickets",
    "ticket_ver": "Leyendo el ticket",
    "ticket_mis_pendientes": "Consultando tu cola de tickets",
    "ticket_crear": "Abriendo un ticket",
    "ticket_comentar": "Comentando en el ticket",
    "ticket_transicionar": "Moviendo el ticket de estado",
    "ticket_asignar": "Asignando el ticket",
}


def tool_progress_label(tool_name: str) -> str:
    return TOOL_PROGRESS_LABELS.get(tool_name, f"Consultando {tool_name.replace('_', ' ')}")
