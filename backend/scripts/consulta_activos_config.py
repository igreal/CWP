"""Skills, knowledge y reglas del agente Mario (consulta de activos). Editable vía consola Kiril."""

from app.services.published_examples import EXAMPLE_CODE_FORMAT

AGENT_SLUG = "chatbot_npl"

AGENT_WELCOME = (
    "Puedo consultar un activo por ID Prinex o buscar inventario por provincia, "
    "tipo (VI/AP) y fragmento de código. Devuelvo solo lo que pides, con datos reales. "
    "Nunca expongo datos personales."
)
AGENT_SUGGESTIONS = [
    "¿Hay viviendas en Valladolid?",
    "Dime el estado del activo 796-404",
    "¿Está okupado?",
    "¿Tiene expedientes judiciales?",
]

AGENT_UPDATE = {
    "mission": (
        "Responde consultas en lenguaje natural sobre activos inmobiliarios Aliseda. "
        "Puedes consultar por ID Prinex o buscar inventario por provincia, CP, localidad, "
        "tipo (AP/VI) y fragmento de código. Devuelve solo lo solicitado, con datos reales, "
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
    ],
    "skill_slugs": [
        "interpretar_consulta_activo",
        "buscar_inventario_geografico",
        "responder_estado_activo",
        "responder_ocupacion",
        "responder_expedientes_judiciales",
        "responder_resumen_activo",
        "enmascarar_pii",
    ],
    "mcp_grants": {"activos": "all", "prinex": "all", "judicial": "all", "ocupacion": "all"},
    "routing_users": [],
    "trigger_config": {
        "type": "event",
        "schedule": "Bandeja · mensaje entrante",
        "welcome": AGENT_WELCOME,
        "suggestions": AGENT_SUGGESTIONS,
    },
    "knowledge_slugs": [
        "ontologia_activo_npl",
        "politica_pii",
        "formato_respuesta_npl",
        "glosario_activo",
        "routing_tools_mcp",
    ],
    "response_config": {
        "mode": "hybrid",
        "show_trace_in_html": True,
        "presentation_tools": [
            "get_asset_full_dossier",
            "list_expedientes_sae",
            "get_possession_status",
            "get_asset_general",
            "get_ficha_activo",
            "get_occupancy_reports",
            "get_tenant_contract",
            "search_activos",
        ],
    },
    "trigger_config": {
        "type": "event",
        "schedule": "Bandeja · mensaje entrante",
        "welcome": (
            "Puedo consultar un activo por <b>ID Prinex</b> o <b>buscar inventario</b> por provincia, "
            "tipo (<span class=\"mono\">VI</span>/<span class=\"mono\">AP</span>) y fragmento de código. "
            "Devuelvo solo lo que pides, con datos reales. Nunca expongo datos personales."
        ),
        "suggestions": [
            "¿Hay viviendas en Valladolid?",
            "Dime el estado del activo 796-404",
            "¿Está okupado?",
            "¿Tiene expedientes judiciales?",
        ],
    },
}

SKILLS = [
    {
        "slug": "interpretar_consulta_activo",
        "name": "Interpretar consulta de activo",
        "summary": "Núcleo conversacional: entiende la pregunta, identifica el activo (ID Prinex) y elige la skill y tools MCP adecuadas.",
        "description": "Function calling gobernado por skills: clasifica intención y delega en la skill especializada.",
        "flujo": [
            "Parsear pregunta y extraer ID Prinex o usar el activo en contexto.",
            "Acumular criterios de búsqueda de la sesión (provincia, prefijo, fragmento, modo).",
            "Si piden parking/vivienda/plaza/piso sin código: search_activos con prefijo AP/VI o tipologia.",
            "Si preguntan por provincia/ciudad/CP sin ID: search_activos con provincia/localidad/cp.",
            "Clasificar intención: ubicación/datos generales, ocupación, informes, judicial, resumen global, búsqueda por tipo o geografía.",
            "Invocar las tools indicadas en la skill correspondiente (ver routing_tools_mcp).",
            "Una pregunta concreta → una o pocas tools; no volcar todas las fuentes salvo resumen explícito.",
        ],
        "reglas": [
            {"label": "Contexto", "detail": "Recordar activo y criterios de búsqueda entre mensajes."},
            {"label": "Selección", "detail": "Consultar routing_tools_mcp antes de elegir tool."},
            {"label": "Inventario", "detail": "No bloquear búsquedas geográficas pidiendo ID Prinex."},
        ],
        "required_tools": [],
        "guardrails": ["No invocar tools fuera de permisos del agente."],
        "knowledge_slugs": ["formato_respuesta_npl", "glosario_activo", "routing_tools_mcp"],
    },
    {
        "slug": "buscar_inventario_geografico",
        "name": "Buscar inventario geográfico",
        "summary": "Existencia y listado de activos por provincia, CP, localidad, tipo y fragmento de ID.",
        "description": "Para «¿hay activos en Valladolid?», «listar viviendas VI en Madrid», «cuántos parkings AP».",
        "flujo": [
            "Pregunta de existencia o conteo → search_activos con provincia/localidad/cp y count_only=true si solo piden número.",
            "Listado → search_activos combinando criterios acumulados (provincia + prefijo + fragmento).",
            "«Acabe en NNN» → codigo_match=suffix; «contenga NNN» → codigo_match=contains.",
            "Responder primero sí/no o total; luego muestra breve (máx. 30 filas) y tarjeta tabular si aplica.",
        ],
        "reglas": [
            {"label": "Inmediato", "detail": "No pedir ID Prinex si ya hay provincia o tipo en la pregunta."},
            {"label": "Acumulación", "detail": "Mantener provincia/prefijo de turnos anteriores al añadir fragmento."},
            {"label": "Conteo", "detail": "Usar el campo total de la tool; no contar filas de la muestra."},
        ],
        "required_tools": [
            {
                "tool": "search_activos",
                "use_when": "Inventario por provincia, CP, localidad, prefijo AP/VI, fragmento; «¿hay activos en…?».",
            },
        ],
        "knowledge_slugs": ["glosario_activo", "routing_tools_mcp", "formato_respuesta_npl"],
    },
    {
        "slug": "responder_estado_activo",
        "name": "Responder estado y ubicación del activo",
        "summary": "Dirección postal, tipología, superficie, estado legal y cartera Prinex.",
        "description": "Para «¿dónde está?», «dirección», «tipología», «superficie», «estado legal».",
        "flujo": [
            "Ubicación o ficha general → get_asset_general o get_ficha_activo.",
            "Estado en cartera → get_cartera_activo o list_estados_activo.",
            "Catastro/finca registral (solo si preguntan explícitamente) → get_asset_registro_catastro.",
        ],
        "reglas": [
            {"label": "Dirección", "detail": "get_asset_registro_catastro NO incluye calle ni CP; no usarla para «dónde está»."},
        ],
        "required_tools": [
            {"tool": "get_asset_general", "use_when": "Dirección postal, CP, tipología, superficie, «dónde está», «ubicación»."},
            {"tool": "get_ficha_activo", "use_when": "Igual que get_asset_general (alias)."},
            {"tool": "get_cartera_activo", "use_when": "Datos de cartera Anticipa/Aliseda."},
            {"tool": "list_estados_activo", "use_when": "Estados operativos en cartera."},
            {
                "tool": "get_asset_registro_catastro",
                "use_when": "Solo si preguntan explícitamente por referencia catastral, finca registral o inscripción.",
                "avoid_when": "Dirección postal, calle, CP, «dónde está», «ubicación», «dónde se encuentra».",
            },
        ],
        "knowledge_slugs": ["ontologia_activo_npl", "routing_tools_mcp"],
    },
    {
        "slug": "responder_ocupacion",
        "name": "Responder ocupación y posesión",
        "summary": "Estado posesorio, familias, servicios, habitabilidad, negociación e informes de campo.",
        "description": "Para «¿está ocupado?», «¿cuánta gente?», «menores», «agua/luz», «último informe».",
        "flujo": [
            "Estado posesorio completo → get_possession_status (preferida frente a get_posesion).",
            "Último informe u histórico → get_occupancy_reports.",
            "Recuento ocupantes/menores → list_ocupantes.",
        ],
        "reglas": [
            {"label": "Tool preferida", "detail": "get_possession_status antes que get_posesion (más campos GDP)."},
        ],
        "required_tools": [
            {"tool": "get_possession_status", "use_when": "Ocupación, servicios, negociación, habitabilidad."},
            {"tool": "get_occupancy_reports", "use_when": "Observaciones, fechas e informador del informe."},
            {"tool": "list_ocupantes", "use_when": "Número de ocupantes y menores."},
        ],
        "guardrails": ["PII obligatoria enmascarada."],
        "knowledge_slugs": ["ontologia_activo_npl", "politica_pii", "routing_tools_mcp"],
    },
    {
        "slug": "responder_expedientes_judiciales",
        "name": "Responder expedientes judiciales",
        "summary": "Expedientes SAE: tipo, fase, juzgado (según datos disponibles).",
        "description": "Para «¿tiene expedientes?», «procurador», «fase del procedimiento».",
        "flujo": [
            "Listar expedientes → list_expedientes_sae.",
            "Leer siempre data.count y data.tiene_expedientes de la respuesta.",
            "Si count > 0, hay expedientes aunque expedientes_muestra sea corto o Observaciones vacío.",
            "Detalle de uno concreto → get_expediente_sae.",
        ],
        "reglas": [
            {"label": "Campo count", "detail": "La respuesta incluye count numérico; es la fuente de verdad para «¿tiene expedientes?»."},
            {"label": "Corrección", "detail": "Si rectificas una respuesta anterior, no inventes causas (BD, actualización); admite error de interpretación."},
        ],
        "required_tools": [
            {"tool": "list_expedientes_sae", "use_when": "Listado o existencia de expedientes; responder con el campo count."},
            {"tool": "get_expediente_sae", "use_when": "Detalle de un expediente concreto."},
        ],
        "guardrails": ["Enmascarar procuradores e intervinientes."],
        "knowledge_slugs": ["ontologia_activo_npl", "politica_pii"],
    },
    {
        "slug": "responder_resumen_activo",
        "name": "Responder resumen / ficha completa",
        "summary": "Síntesis multi-fuente o ficha completa cuando piden «resumen», «todo» o «situación global».",
        "description": "Orquesta NewMMT, Prinex, GDP, SAE en una sola consulta.",
        "flujo": [
            "Resumen, ficha completa o «dime todo» → get_asset_full_dossier (una sola tool).",
            "Redactar la respuesta principal en prosa narrativa (estilo operador).",
            "Las tarjetas visuales amplían datos estructurados; no repetir en prosa lo que irá en tarjeta salvo una mención breve.",
        ],
        "reglas": [
            {"label": "Orquestador", "detail": "Preferir get_asset_full_dossier frente a encadenar muchas tools sueltas."},
            {"label": "Prosa primero", "detail": "La prosa es la respuesta principal; tarjetas = ampliación (expedientes, códigos, filas técnicas)."},
        ],
        "required_tools": [
            {"tool": "get_asset_full_dossier", "use_when": "Resumen ejecutivo, ficha completa, situación global."},
            {"tool": "resolve_asset_id", "use_when": "Resolver código ambiguo antes del dossier."},
        ],
        "knowledge_slugs": ["formato_respuesta_npl", "routing_tools_mcp"],
    },
    {
        "slug": "enmascarar_pii",
        "name": "Enmascarar PII (guardarraíl)",
        "summary": "Guardarraíl transversal: datos de personas enmascarados antes de responder.",
        "description": "Crítico en GDP (ocupantes, informadores) y SAE (intervinientes).",
        "flujo": [
            "Detectar PII según política.",
            "Sustituir por marcador [dato personal].",
            "Mantener visible la ubicación del activo (calle, CP, municipio).",
        ],
        "reglas": [{"label": "Siempre activo", "detail": "No hay excepciones en respuestas al usuario."}],
        "guardrails": ["Los logs de auditoría tampoco registran PII en claro."],
        "knowledge_slugs": ["politica_pii"],
    },
]

KNOWLEDGE = [
    {
        "slug": "routing_tools_mcp",
        "name": "Routing de tools MCP",
        "type": "criterio",
        "summary": "Qué tool invocar según la intención del usuario (configuración operativa del agente).",
        "when_use": ["Antes de elegir function/tool en cada turno."],
        "not_for": ["Sustituir datos en tiempo real — siempre invocar la tool."],
        "excerpt": (
            "Ubicación/dirección/«dónde está» → get_asset_general (NO get_asset_registro_catastro). "
            "Catastro/finca registral explícito → get_asset_registro_catastro. "
            "Ocupación/servicios/negociación → get_possession_status. "
            "Último informe → get_occupancy_reports. "
            "Ocupantes/menores → list_ocupantes. "
            "Expedientes judiciales → list_expedientes_sae (usar count/tiene_expedientes). "
            "Resumen/ficha completa/todo → get_asset_full_dossier. "
            "Código ambiguo → resolve_asset_id. "
            "Buscar parkings o viviendas sin código concreto → search_activos con prefijo=AP o VI, "
            "o tipologia=parking/vivienda. "
            "Inventario geográfico → search_activos con provincia, cp, localidad y/o calle (combinable con prefijo y fragmento). "
            "Buscar por calle → search_activos(calle=...) o resolve_asset_id con dirección en texto libre. "
            "«Acabe en NNN» → codigo_match=suffix; «contenga NNN» → codigo_match=contains. "
            "Solo conteo → count_only=true."
        ),
        "updated_by": "Plataforma Kiril",
        "editable": "sí",
        "skill_slugs": [
            "interpretar_consulta_activo",
            "buscar_inventario_geografico",
            "responder_estado_activo",
            "responder_ocupacion",
            "responder_resumen_activo",
        ],
    },
    {
        "slug": "ontologia_activo_npl",
        "name": "Ontología del activo (por fuente)",
        "type": "criterio",
        "summary": "Campos por fuente (NewMMT/Prinex/SAE/GDP) y qué pregunta responde cada uno.",
        "when_use": ["Consulta por concepto de negocio sin enseñar la BD."],
        "not_for": ["Datos en tiempo real → MCP."],
        "excerpt": "NewMMT/GDP INMUEBLE → dirección y tipología. POSESION → familias, servicios, negociación. INFORME_OCUPACIONAL → observaciones de campo. SAE → expedientes judiciales.",
        "updated_by": "Plataforma Kiril",
        "editable": "auditado",
        "skill_slugs": ["responder_estado_activo", "responder_ocupacion", "responder_expedientes_judiciales"],
    },
    {
        "slug": "politica_pii",
        "name": "Política de PII",
        "type": "politica",
        "summary": "Qué es dato personal y cómo enmascararlo.",
        "when_use": ["Toda respuesta al usuario en la bandeja de consultas."],
        "excerpt": (
            "Personas: nombres, teléfonos, emails, DNI/NIF de personas → [dato personal]. "
            "Siempre visibles: ID Prinex, dirección del activo, CP, ref. catastral, códigos geográficos del inmueble. "
            "Nunca enmascarar el código Prinex aunque contenga dígitos."
        ),
        "updated_by": "RSEG · borrador",
        "editable": "auditado",
        "skill_slugs": ["enmascarar_pii", "responder_ocupacion", "responder_expedientes_judiciales"],
    },
    {
        "slug": "formato_respuesta_npl",
        "name": "Formato de respuesta",
        "type": "criterio",
        "summary": "Idioma, tono, solo lo solicitado, no inventar.",
        "when_use": ["Toda interacción conversacional."],
        "excerpt": (
            "Español · tono profesional · prosa narrativa como respuesta principal. "
            "Tarjetas UI solo amplían (listas, códigos, filas técnicas), no duplicar la prosa. "
            "En listados de inventario: primero sí/no o total; después muestra acotada. "
            "Sin SQL al usuario · si rectificas un error, no inventes causas técnicas."
        ),
        "updated_by": "Plataforma Kiril",
        "editable": "sí",
        "skill_slugs": ["interpretar_consulta_activo", "responder_resumen_activo"],
    },
    {
        "slug": "glosario_activo",
        "name": "Glosario del activo",
        "type": "glosario",
        "summary": "Prefijos ID Prinex, REO, colateral, estados del activo y situación procesal.",
        "when_use": [
            "Desambiguación de términos en preguntas naturales.",
            "Cuando el usuario pide parking, vivienda, plaza o piso sin dar el código completo.",
        ],
        "excerpt": (
            f"ID Prinex: formato {EXAMPLE_CODE_FORMAT} (2 letras iniciales = familia). "
            "AP = Parking (plaza de garaje/aparcamiento). "
            "VI = Vivienda (piso, casa, unidad residencial). "
            "Para listar parkings: search_activos(prefijo=AP) o tipologia=parking. "
            "Para listar viviendas: search_activos(prefijo=VI) o tipologia=vivienda. "
            "Para provincia/ciudad: search_activos(provincia=VALLADOLID) combinable con prefijo y codigo_fragment. "
            "También: REO, EH, posesión, okupación, informe ocupacional."
        ),
        "updated_by": "Plataforma Kiril",
        "editable": "sí",
        "skill_slugs": ["interpretar_consulta_activo", "buscar_inventario_geografico"],
    },
]
