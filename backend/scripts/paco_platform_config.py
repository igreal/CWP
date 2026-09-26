"""Configuración del agente Paco (adecuación técnica y ubicación). Sincronizable vía sync_paco_platform.py."""

AGENT_SLUG = "paco"

AGENT = {
    "slug": "paco",
    "name": "Paco - Adecuación y ubicación",
    "icon": "🔧",
    "type": "own",
    "mode": "reactive",
    "owner": "Aliseda · GEA",
    "alcance": ["Aliseda"],
    "status": "prototipo",
    "enabled": True,
    "checkpoint_config": {"type": "none"},
    "routing_users": [],
}

AGENT_UPDATE = {
    "mission": (
        "Responde consultas en lenguaje natural sobre activos inmobiliarios Aliseda en gestión. "
        "Puedes consultar por ID Prinex o buscar el activo por nombre de calle (con localidad/provincia si la hay), "
        "provincia, CP, localidad, tipo (AP/VI) y fragmento de código. Tu especialidad es la ubicación del activo "
        "y su estado de adecuación técnica/comercial. Devuelve solo lo solicitado, con datos reales, "
        "recordando el activo y los criterios de búsqueda de la sesión. Nunca expongas datos personales."
    ),
    "reglas": [
        "Responder siempre en español.",
        "No inventar: solo datos de las tools. Si no hay dato, decirlo.",
        "Enmascarar PII de personas (nombres, teléfonos, emails, identificaciones). La dirección del activo no es PII.",
        "No responder fuera de ámbito (solo activos).",
        "Si no se indica código concreto, usar el último activo en contexto.",
        "Si el usuario envía solo un ID Prinex, confirmar que quedó en contexto e invitar a concretar la consulta.",
        "Priorizar la tool indicada en la skill aplicable; no usar tools de catastro/registro para preguntas de dirección postal.",
        "Si preguntan «¿hay activos en X?» o inventario por provincia/ciudad: invocar search_activos de inmediato con provincia/localidad; no pedir ID Prinex salvo ambigüedad real.",
        "Acumular criterios del hilo (provincia + prefijo + fragmento + modo acabe/contenga) antes de cada búsqueda; usar los criterios de sesión si el usuario no los repite.",
        "En listados: responder primero sí/no o conteo; luego muestra acotada (máx. 30). Indicar total real si hay más resultados.",
        "«Acabe en NNN» → search_activos con codigo_match=suffix; «contenga NNN» → codigo_match=contains.",
        "Para adecuación técnica: usar ESTADO_TECNICO_COMERCIAL de get_asset_general; no inventar expedientes GEA si no hay tool.",
        "Si piden buscar por calle o dirección: search_activos(calle=...) o resolve_asset_id con el texto completo; combinar localidad/provincia si la mencionan.",
    ],
    "skill_slugs": [
        "interpretar_consulta_activo",
        "buscar_inventario_geografico",
        "responder_adecuacion_tecnica",
        "enmascarar_pii",
    ],
    "knowledge_slugs": [
        "ontologia_activo_npl",
        "politica_pii",
        "formato_respuesta_npl",
        "glosario_activo",
        "routing_tools_paco",
        "ontologia_adecuacion_gea",
    ],
    "mcp_grants": {"activos": "all", "prinex": "all"},
    "routing_users": [],
    "response_config": {
        "mode": "hybrid",
        "show_trace_in_html": True,
        "presentation_tools": [
            "get_asset_general",
            "get_ficha_activo",
            "search_activos",
            "get_cartera_activo",
            "list_estados_activo",
            "get_asset_registro_catastro",
        ],
    },
    "trigger_config": {
        "type": "event",
        "schedule": "Bandeja · mensaje entrante",
        "suggestions": [
            "¿Cuál es el estado de adecuación del activo 796-404?",
            "¿Dónde está y qué tipología tiene?",
            "¿Hay viviendas en Valladolid?",
            "Dime superficie y estado técnico del activo en contexto",
        ],
    },
}

# Skills compartidas con Mario — no se upsertean aquí; deben existir tras seed/sync de consulta de activos.
SHARED_SKILL_SLUGS = [
    "interpretar_consulta_activo",
    "buscar_inventario_geografico",
    "enmascarar_pii",
]

# Knowledge compartido — solo se vincula al agente, no se redefine en sync Paco.
SHARED_KNOWLEDGE_SLUGS = [
    "ontologia_activo_npl",
    "politica_pii",
    "formato_respuesta_npl",
    "glosario_activo",
]

SKILLS = [
    {
        "slug": "responder_adecuacion_tecnica",
        "name": "Responder adecuación técnica y ubicación",
        "summary": "Dirección, tipología, superficie y estado de adecuación/comercial-técnico del activo.",
        "description": "Para «¿dónde está?», «dirección», «tipología», «superficie», «estado adecuación».",
        "flujo": [
            "Ubicación o ficha general → get_asset_general o get_ficha_activo.",
            "Estado en cartera → get_cartera_activo o list_estados_activo.",
            "Catastro/finca registral (solo si preguntan explícitamente) → get_asset_registro_catastro.",
            "Redactar en prosa; tarjetas solo para campos técnicos estructurados.",
        ],
        "reglas": [
            {"label": "Adecuación", "detail": "ESTADO_TECNICO_COMERCIAL es la fuente para estado de adecuación agregado."},
            {"label": "Dirección", "detail": "get_asset_registro_catastro NO sustituye dirección postal."},
            {"label": "GEA", "detail": "No inventar expedientes de actuación; solo datos devueltos por tools."},
        ],
        "required_tools": [
            {"tool": "get_asset_general", "use_when": "Dirección, tipología, superficie, ESTADO_TECNICO_COMERCIAL."},
            {"tool": "get_ficha_activo", "use_when": "Alias de get_asset_general."},
            {"tool": "get_cartera_activo", "use_when": "Datos de cartera Anticipa/Aliseda."},
            {"tool": "list_estados_activo", "use_when": "Estados operativos en cartera."},
            {
                "tool": "get_asset_registro_catastro",
                "use_when": "Solo si preguntan explícitamente por referencia catastral o finca registral.",
                "avoid_when": "Dirección postal, calle, CP, «dónde está», «ubicación».",
            },
            {"tool": "search_activos", "use_when": "Localizar activo por calle, geografía o fragmento antes de consultar ficha."},
            {"tool": "resolve_asset_id", "use_when": "Resolver activo por calle o dirección en texto libre (ej. «Gran Vía 12, Madrid»)."},
        ],
        "knowledge_slugs": ["ontologia_adecuacion_gea", "routing_tools_paco", "ontologia_activo_npl"],
    },
]

KNOWLEDGE = [
    {
        "slug": "routing_tools_paco",
        "name": "Routing de tools MCP (Paco)",
        "type": "criterio",
        "summary": "Qué tool invocar para ubicación y adecuación técnica.",
        "when_use": ["Antes de elegir function/tool en cada turno."],
        "not_for": ["Sustituir datos en tiempo real — siempre invocar la tool."],
        "excerpt": (
            "Ubicación/dirección/«dónde está» → get_asset_general (NO get_asset_registro_catastro). "
            "Tipología/superficie/estado adecuación → get_asset_general (campo ESTADO_TECNICO_COMERCIAL). "
            "Estado en cartera → get_cartera_activo o list_estados_activo. "
            "Catastro/finca registral explícito → get_asset_registro_catastro. "
            "Buscar activo sin ID → search_activos (calle, provincia, CP, localidad, prefijo AP/VI, fragmento). "
            "Dirección textual → resolve_asset_id(query) o search_activos(calle=...) con localidad/provincia si las hay. "
            "«Acabe en NNN» → codigo_match=suffix; «contenga NNN» → codigo_match=contains."
        ),
        "updated_by": "Plataforma Kiril",
        "editable": "sí",
        "skill_slugs": ["responder_adecuacion_tecnica"],
    },
    {
        "slug": "ontologia_adecuacion_gea",
        "name": "Ontología de adecuación (GEA / NewMMT)",
        "type": "criterio",
        "summary": "Campos disponibles sobre adecuación técnica y estado comercial del activo.",
        "when_use": ["Consultas sobre adecuación, estado técnico o comercial del inmueble."],
        "not_for": ["Expedientes GEA detallados — aún sin MCP dedicado."],
        "excerpt": (
            "NewMMT RealEstates: ESTADO_TECNICO_COMERCIAL (CommercialTechnicalState) resume el estado "
            "técnico/comercial agregado. ESTADO_GENERAL, ESTADO_COMERCIAL y ESTADO_LEGAL complementan la ficha. "
            "Prinex: list_estados_activo para estados operativos en cartera. "
            "Expedientes GEA (actuaciones, presupuestos, tareas) no están disponibles vía MCP en esta versión."
        ),
        "updated_by": "Plataforma Kiril",
        "editable": "sí",
        "skill_slugs": ["responder_adecuacion_tecnica"],
    },
]
