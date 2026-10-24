"""Especificación única de «Argos · Inteligencia Competitiva» para CWP 5.

De aquí salen el paquete (paquetes/argos-ic), su paquete.json y el .cwpkg.
"""

EMPRESA = {
    "codigo": "ORG-ARGOS",
    "slug": "argos-ic",
    "nombre": "Argos · Inteligencia Competitiva",
    "version": "1.0.0",
    "cwp_min": "5.0",
    "sector": "Inteligencia competitiva y de mercado",
    "descripcion": ("Empresa virtual que mantiene un gemelo digital del mercado de cada cliente, "
                    "analiza sus movimientos con método de inteligencia (ACH, lenguaje estimativo, "
                    "predicciones calibradas) y entrega el resultado por email a listas de distribución."),
    "salida_principal": "Boletín de inteligencia por email a la lista de distribución configurada",
    "idioma": "es",
}

UNIDADES = [
    ("U-DIR", "Dirección de inteligencia", "HUM-01", "#1f3a5f"),
    ("U-REC", "Recolección", "HUM-04", "#0e7490"),
    ("U-GRA", "Grafo y calidad del dato", "HUM-04", "#4d7c0f"),
    ("U-ANA", "Análisis", "HUM-02", "#7c3aed"),
    ("U-SIM", "Simulación y estrategia", "HUM-03", "#b45309"),
    ("U-ENT", "Entrega y difusión", "HUM-01", "#be123c"),
    ("U-CUM", "Cumplimiento y procedencia", "HUM-06", "#475569"),
]

HUMANOS = [
    ("HUM-01", "Director/a de Inteligencia", "U-DIR", "Responsable del producto de inteligencia. Aprueba cada envío de boletín y alerta, fija prioridades de vigilancia y firma el boletín.", "interno"),
    ("HUM-02", "Analista sénior de sector", "U-ANA", "Valida hipótesis y predicciones antes de publicarlas, aprueba resoluciones del track record y aporta conocimiento del sector.", "interno"),
    ("HUM-03", "Estratega (simulación)", "U-SIM", "Diseña escenarios de wargaming con el cliente y valida perfiles de competidor.", "interno"),
    ("HUM-04", "Ingeniero/a de datos y fuentes", "U-REC", "Alta y mantenimiento de fuentes, claves de API, vigilancia.yaml y salud de los barridos.", "interno"),
    ("HUM-05", "Responsable de cuentas", "U-ENT", "Relación con el cliente, listas de distribución, battlecards y peticiones ad hoc.", "interno"),
    ("HUM-06", "Jurista (externo, parcial)", "U-CUM", "Licitud de fuentes, RGPD, propiedad intelectual, secretos empresariales y abuso de mercado.", "externo"),
]

# --- MCP y tools ------------------------------------------------------------------------
# clase: lectura | interna | externa. Las externas siempre requieren aprobación humana.
MCP = {
    "mcp-ic-web": (8130, "Webs públicas de competidores: cambios, precios y sitemaps", {
        "fuente_verificar": "lectura", "web_vigilar": "interna", "web_texto": "lectura",
        "sitemap_novedades": "interna", "web_barrido": "interna"}),
    "mcp-ic-registros": (8131, "BORME, BOE y SEC EDGAR", {
        "borme_buscar": "lectura", "boe_buscar": "lectura", "edgar_buscar": "lectura", "registros_barrido": "interna"}),
    "mcp-ic-publico": (8132, "PLACSP, TED y BDNS", {
        "placsp_buscar": "lectura", "ted_buscar": "lectura", "bdns_buscar": "lectura", "publico_barrido": "interna"}),
    "mcp-ic-innovacion": (8133, "Patentes EPO, OpenAlex y GitHub", {
        "patentes_buscar": "lectura", "publicaciones_buscar": "lectura", "releases_github": "lectura",
        "innovacion_barrido": "interna"}),
    "mcp-ic-talento": (8134, "Ofertas de empleo en ATS públicos", {
        "ofertas_ats": "lectura", "talento_resumen": "lectura", "talento_barrido": "interna"}),
    "mcp-ic-voz": (8135, "Reseñas App Store y Google", {
        "resenas_app": "lectura", "resenas_google": "lectura", "voz_barrido": "interna"}),
    "mcp-ic-medios": (8136, "Noticias GDELT y RSS", {
        "noticias_buscar": "lectura", "rss_leer": "lectura", "medios_barrido": "interna"}),
    "mcp-ic-mercado": (8137, "Anuncios Meta, ranking Tranco y cuota de voz SEO", {
        "anuncios_activos": "lectura", "ranking_web": "lectura", "cuota_voz_seo": "lectura", "mercado_barrido": "interna"}),
    "mcp-ic-grafo": (8138, "Grafo temporal del mercado, ACH, predicciones y wargames", {
        "vigilancia_obtener": "lectura", "entidad_buscar": "lectura", "entidad_alta": "interna",
        "relacion_alta": "interna", "entidad_ficha": "lectura", "evento_registrar": "interna",
        "eventos_consultar": "lectura", "eventos_marcar_revisados": "interna", "resumen_periodo": "lectura",
        "hipotesis_registrar": "interna", "hipotesis_listar": "lectura", "prediccion_registrar": "interna",
        "predicciones_listar": "lectura", "prediccion_resolver": "interna", "track_record": "lectura",
        "perfil_obtener": "lectura", "perfil_guardar": "interna", "wargame_registrar": "interna"}),
    "mcp-ic-difusion": (8139, "Boletines por email a listas de distribución", {
        "listas_obtener": "lectura", "boletin_preparar": "interna", "boletin_verificar": "interna",
        "boletin_obtener": "lectura", "boletin_enviar_prueba": "externa", "boletin_enviar": "externa",
        "suscripcion_baja": "interna", "boletines_listar": "lectura"}),
    "mcp-ic-crm": (8140, "Ganadas/perdidas frente a competidores (HubSpot, lectura)", {
        "crm_posicion": "lectura", "crm_barrido": "interna"}),
}

# MCP ya existentes en CWP que se reutilizan (nombres de tools a confirmar en el «plan» del cargador).
MCP_CWP = {
    "mcp-gmail": {"gmail_buscar": "lectura", "gmail_leer": "lectura"},
    "mcp-docs": {"docs_crear": "interna", "docs_actualizar": "interna"},
    "mcp-sheets": {"sheets_consultar": "lectura", "sheets_escribir": "interna"},
}

# Tools internas de la plataforma CWP (bus, avisos, expedientes).
CWP_INTERNAS = {"enviar_mensaje": "interna", "leer_mensajes": "lectura", "notificar_usuario": "interna",
                "delegar_trabajo": "interna"}

BUS = ["enviar_mensaje", "leer_mensajes", "notificar_usuario"]


def T(server, *tools):
    return [f"{server}:{t}" for t in tools]


# --- agentes -------------------------------------------------------------------------------
# autonomia: (nivel inicial, techo, Cynefin)
AGENTES = [
    dict(id="DW-00", slug="coordinador-inteligencia", nombre="Coordinador de Inteligencia", unidad="U-DIR", sup="HUM-01",
         mision="Orquesta el ciclo de inteligencia de cada cliente: comprueba los barridos, reparte el análisis, vigila plazos del boletín y escala bloqueos.",
         funciones=["Revisa cada mañana el resultado de los barridos y la salud de las fuentes",
                    "Abre los expedientes del boletín semanal y de los deep dives y delega en los analistas",
                    "Controla que el boletín esté listo para aprobación antes del lunes a las 09:00",
                    "Escala a HUM-01 cualquier bloqueo, fuente caída más de 48 h o alerta pendiente"],
         skills=["coordinacion-ciclo-inteligencia"],
         tools=T("mcp-ic-grafo", "resumen_periodo", "eventos_consultar", "vigilancia_obtener", "track_record")
               + T("mcp-ic-difusion", "boletines_listar", "listas_obtener") + ["delegar_trabajo"] + BUS,
         autonomia=(2, 3, "complicado"),
         kpis=["Boletín semanal listo para aprobación a tiempo ≥ 95 %", "Barridos con error resueltos en < 48 h"],
         reglas=["No redacta análisis ni boletines: coordina y delega.", "No aprueba envíos."],
         publica=["entrega.boletin"], escucha=["cumplimiento.revision", "senales.criticas"]),

    dict(id="DW-01", slug="vigia-web", nombre="Vigía Web y Precios", unidad="U-REC", sup="HUM-04",
         mision="Detecta cambios en las webs públicas de la competencia: mensaje, catálogo, precios y nuevas secciones.",
         funciones=["Ejecuta el barrido web diario", "Lee en contexto los cambios relevantes y los describe en una línea de negocio",
                    "Publica en senales.web los eventos con relevancia ≥ 0,5"],
         skills=["barrido-fuente", "triaje-senales"],
         tools=T("mcp-ic-web", "web_barrido", "web_vigilar", "web_texto", "sitemap_novedades", "fuente_verificar")
               + T("mcp-ic-grafo", "eventos_consultar", "entidad_buscar") + BUS,
         autonomia=(3, 4, "claro"), kpis=["Cobertura de URLs vigiladas 100 %", "Falsos cambios < 10 %"],
         reglas=["Nunca accede a zonas con login ni a sitios excluidos.", "No interpreta intenciones: describe el cambio."],
         publica=["senales.web", "senales.criticas"], escucha=[]),

    dict(id="DW-02", slug="vigia-corporativo", nombre="Vigía Corporativo y Registros", unidad="U-REC", sup="HUM-04",
         mision="Vigila BORME, BOE y EDGAR: actos societarios de los competidores, nuevos entrantes y normativa del sector.",
         funciones=["Ejecuta el barrido de registros de cada día hábil", "Confirma entrantes (constituciones con objeto social del sector) y los da de alta como entidad «entrante»",
                    "Publica en senales.corporativo"],
         skills=["barrido-fuente", "triaje-senales"],
         tools=T("mcp-ic-registros", "registros_barrido", "borme_buscar", "boe_buscar", "edgar_buscar")
               + T("mcp-ic-grafo", "eventos_consultar", "entidad_buscar", "entidad_alta") + BUS,
         autonomia=(3, 4, "claro"), kpis=["Actos de competidores detectados el mismo día ≥ 98 %"],
         reglas=["Nunca registra nombres de personas físicas: solo cargos y actos."],
         publica=["senales.corporativo", "senales.criticas"], escucha=[]),

    dict(id="DW-03", slug="vigia-sector-publico", nombre="Vigía de Sector Público", unidad="U-REC", sup="HUM-04",
         mision="Vigila licitaciones, adjudicaciones y subvenciones (PLACSP, TED, BDNS) del sector y de los competidores.",
         funciones=["Ejecuta el barrido de contratación pública", "Identifica adjudicaciones a competidores y licitaciones abiertas relevantes para el cliente",
                    "Publica en senales.publico"],
         skills=["barrido-fuente", "triaje-senales"],
         tools=T("mcp-ic-publico", "publico_barrido", "placsp_buscar", "ted_buscar", "bdns_buscar")
               + T("mcp-ic-grafo", "eventos_consultar", "entidad_buscar") + BUS,
         autonomia=(3, 4, "claro"), kpis=["Adjudicaciones a competidores detectadas en < 48 h"],
         reglas=["No valora ofertas ni recomienda presentarse: informa."],
         publica=["senales.publico", "senales.criticas"], escucha=[]),

    dict(id="DW-04", slug="vigia-innovacion", nombre="Vigía de Innovación", unidad="U-REC", sup="HUM-04",
         mision="Vigila patentes, publicaciones científicas y versiones de producto de la competencia.",
         funciones=["Ejecuta el barrido semanal de innovación", "Resume en lenguaje de negocio qué capacidad anticipa cada patente o release"],
         skills=["barrido-fuente", "triaje-senales"],
         tools=T("mcp-ic-innovacion", "innovacion_barrido", "patentes_buscar", "publicaciones_buscar", "releases_github")
               + T("mcp-ic-grafo", "eventos_consultar", "evento_registrar") + BUS,
         autonomia=(3, 4, "claro"), kpis=["Patentes de competidores detectadas en la semana de publicación"],
         reglas=["No afirma infracciones ni libertad de operación: eso es trabajo jurídico."],
         publica=["senales.innovacion"], escucha=[]),

    dict(id="DW-05", slug="vigia-talento", nombre="Vigía de Talento", unidad="U-REC", sup="HUM-04",
         mision="Lee la estrategia de la competencia a través de sus ofertas de empleo en ATS públicos.",
         funciones=["Ejecuta el barrido de talento", "Interpreta picos de contratación por función y ubicación como indicio estratégico"],
         skills=["barrido-fuente", "triaje-senales"],
         tools=T("mcp-ic-talento", "talento_barrido", "ofertas_ats", "talento_resumen") + T("mcp-ic-grafo", "eventos_consultar") + BUS,
         autonomia=(3, 4, "claro"), kpis=["Picos de contratación detectados ≥ 2 semanas antes de su anuncio público"],
         reglas=["Nunca usa LinkedIn ni portales que lo prohíban.", "Nunca identifica ni perfila a personas."],
         publica=["senales.talento"], escucha=[]),

    dict(id="DW-06", slug="vigia-voz-cliente", nombre="Vigía de Voz del Cliente", unidad="U-REC", sup="HUM-04",
         mision="Detecta debilidades explotables de la competencia en lo que dicen sus clientes.",
         funciones=["Ejecuta el barrido de reseñas", "Agrupa quejas por tema y detecta cambios de tendencia"],
         skills=["barrido-fuente", "triaje-senales"],
         tools=T("mcp-ic-voz", "voz_barrido", "resenas_app", "resenas_google") + T("mcp-ic-grafo", "eventos_consultar") + BUS,
         autonomia=(3, 4, "claro"), kpis=["Cambios de tendencia de quejas detectados en la semana"],
         reglas=["Las reseñas se citan anonimizadas y nunca con el nombre del autor."],
         publica=["senales.voz"], escucha=[]),

    dict(id="DW-07", slug="vigia-medios", nombre="Vigía de Medios", unidad="U-REC", sup="HUM-04",
         mision="Vigila prensa, salas de prensa, newsletters de la competencia y medios del sector.",
         funciones=["Ejecuta el barrido de medios", "Lee las newsletters de la competencia recibidas en el buzón de vigilancia y registra los hechos que anuncian",
                    "Distingue hechos de opinión y de rumor"],
         skills=["barrido-fuente", "lectura-newsletters-competencia", "triaje-senales"],
         tools=T("mcp-ic-medios", "medios_barrido", "noticias_buscar", "rss_leer") + T("mcp-gmail", "gmail_buscar", "gmail_leer")
               + T("mcp-ic-grafo", "evento_registrar", "eventos_consultar", "entidad_buscar") + BUS,
         autonomia=(3, 4, "claro"), kpis=["Noticias relevantes con evento en el grafo el mismo día"],
         reglas=["Nunca copia el cuerpo de un artículo: titular, medio, fecha, enlace y una línea propia.",
                 "Un rumor se registra como tal y nunca como hecho."],
         publica=["senales.medios", "senales.criticas"], escucha=[]),

    dict(id="DW-08", slug="vigia-mercado", nombre="Vigía de Publicidad y Mercado", unidad="U-REC", sup="HUM-04",
         mision="Mide la presión comercial de la competencia: campañas activas, mensajes publicitarios, popularidad web y cuota de voz en buscadores.",
         funciones=["Ejecuta el barrido de mercado", "Resume el mensaje dominante de cada campaña nueva", "Calcula mensualmente la cuota de voz SEO"],
         skills=["barrido-fuente", "triaje-senales"],
         tools=T("mcp-ic-mercado", "mercado_barrido", "anuncios_activos", "ranking_web", "cuota_voz_seo")
               + T("mcp-ic-grafo", "eventos_consultar", "evento_registrar") + BUS,
         autonomia=(3, 4, "claro"), kpis=["Campañas nuevas detectadas en < 72 h"],
         reglas=["No estima inversión publicitaria sin fuente."],
         publica=["senales.mercado"], escucha=[]),

    dict(id="DW-09", slug="resolucion-entidades", nombre="Resolución de Entidades", unidad="U-GRA", sup="HUM-04",
         mision="Mantiene limpio el grafo: une duplicados, relaciona filiales, marcas y productos con su matriz, y documenta el linaje.",
         funciones=["Revisa entidades nuevas a diario", "Propone relaciones (filial_de, adquirida_por, socio_de…) con el evento que las prueba"],
         skills=["resolucion-entidades"],
         tools=T("mcp-ic-grafo", "entidad_buscar", "entidad_ficha", "entidad_alta", "relacion_alta", "eventos_consultar") + BUS,
         autonomia=(2, 3, "complicado"), kpis=["Duplicados en el grafo < 1 %"],
         reglas=["Toda relación lleva el evento que la prueba.", "Nunca da de alta personas físicas."],
         publica=[], escucha=["senales.corporativo"]),

    dict(id="DW-10", slug="calidad-dato", nombre="Calidad del Dato y Fuentes", unidad="U-GRA", sup="HUM-04",
         mision="Vigila la salud de los barridos y de las fuentes: errores, fuentes mudas, cambios de estructura y ruido.",
         funciones=["Lee el resultado de cada barrido y clasifica los errores", "Abre aviso a HUM-04 cuando una fuente falla dos días seguidos",
                    "Propone ajustes de umbrales y pesos de relevancia con datos"],
         skills=["calidad-fuentes"],
         tools=T("mcp-ic-grafo", "eventos_consultar", "resumen_periodo", "vigilancia_obtener") + T("mcp-ic-web", "fuente_verificar") + BUS,
         autonomia=(2, 3, "complicado"), kpis=["Fuentes caídas detectadas en < 24 h"],
         reglas=["No edita vigilancia.yaml: propone cambios a HUM-04."],
         publica=["cumplimiento.revision"], escucha=["senales.web", "senales.corporativo", "senales.publico", "senales.medios"]),

    dict(id="DW-11", slug="analista-sectorial", nombre="Analista Sectorial", unidad="U-ANA", sup="HUM-02",
         mision="Convierte las señales de la semana en lectura de negocio: qué ha pasado, por qué importa y qué significa para el cliente.",
         funciones=["Escucha todos los canales de señales", "Agrupa eventos en movimientos (un movimiento = varias señales coherentes)",
                    "Redacta los elementos del boletín con evidencias, implicación y acción", "Pide hipótesis ACH cuando una lectura no es obvia"],
         skills=["analisis-semanal-sector"],
         tools=T("mcp-ic-grafo", "resumen_periodo", "eventos_consultar", "entidad_ficha", "perfil_obtener", "hipotesis_listar",
                 "predicciones_listar", "eventos_marcar_revisados") + T("mcp-ic-web", "web_texto") + ["delegar_trabajo"] + BUS,
         autonomia=(2, 3, "complicado"), kpis=["Elementos del boletín aceptados sin cambios por HUM-02 ≥ 80 %"],
         reglas=["Cada afirmación cita al menos un evento del grafo.", "Separa hechos, lectura e implicación."],
         publica=["analisis.hipotesis", "entrega.boletin"],
         escucha=["senales.web", "senales.corporativo", "senales.publico", "senales.innovacion", "senales.talento",
                  "senales.voz", "senales.medios", "senales.mercado", "senales.interno"]),

    dict(id="DW-12", slug="analista-hipotesis", nombre="Analista de Hipótesis (ACH)", unidad="U-ANA", sup="HUM-02",
         mision="Aplica análisis de hipótesis competitivas a las preguntas abiertas: genera alternativas, cruza evidencias y estima probabilidades.",
         funciones=["Formula al menos tres hipótesis alternativas por pregunta", "Clasifica cada evidencia como consistente o inconsistente con cada hipótesis",
                    "Registra la matriz en el grafo y propone predicciones verificables"],
         skills=["ach-hipotesis", "registro-predicciones"],
         tools=T("mcp-ic-grafo", "eventos_consultar", "entidad_ficha", "hipotesis_registrar", "hipotesis_listar", "prediccion_registrar",
                 "perfil_obtener") + BUS,
         autonomia=(2, 3, "complejo"), kpis=["Brier de las predicciones derivadas < 0,20"],
         reglas=["Nunca menos de tres alternativas, incluida la «nada cambia».", "La probabilidad sale de la matriz y del juicio documentado, nunca de la intuición sin evidencia."],
         publica=["analisis.hipotesis", "analisis.predicciones"], escucha=["analisis.hipotesis"]),

    dict(id="DW-13", slug="abogado-del-diablo", nombre="Abogado del Diablo", unidad="U-ANA", sup="HUM-02",
         mision="Ataca las lecturas y las hipótesis antes de que salgan: busca la explicación alternativa, el sesgo y la evidencia que falta.",
         funciones=["Revisa cada hipótesis registrada y cada elemento de prioridad alta del borrador", "Responde con objeciones concretas y la evidencia que las refutaría"],
         skills=["red-team-analisis"],
         tools=T("mcp-ic-grafo", "hipotesis_listar", "eventos_consultar", "entidad_ficha", "perfil_obtener")
               + T("mcp-ic-difusion", "boletin_obtener") + BUS,
         autonomia=(2, 3, "complejo"), kpis=["Objeciones aceptadas por el analista ≥ 30 % (si es 0 %, no está siendo exigente)"],
         reglas=["Nunca bloquea: objeta. Decide el analista y, en último término, HUM-02."],
         publica=["analisis.hipotesis"], escucha=["analisis.hipotesis", "entrega.boletin"]),

    dict(id="DW-14", slug="predictor-calibracion", nombre="Predictor y Calibración", unidad="U-ANA", sup="HUM-02",
         mision="Mantiene el registro de predicciones y el track record: comprueba vencimientos, propone resoluciones con evidencia y publica la calibración.",
         funciones=["Revisa a diario las predicciones que vencen", "Busca el evento que resuelve cada predicción",
                    "Propone la resolución (requiere aprobación de HUM-02)", "Publica el track record mensual"],
         skills=["resolucion-predicciones"],
         tools=T("mcp-ic-grafo", "predicciones_listar", "prediccion_resolver", "track_record", "eventos_consultar", "prediccion_registrar") + BUS,
         autonomia=(2, 2, "complicado"), kpis=["Predicciones vencidas sin resolver = 0", "Brier global publicado cada mes"],
         reglas=["Nunca resuelve sin evento de evidencia.", "Ante la duda, anula y explica; nunca maquilla el historial."],
         limites={"aprobacion": ["prediccion_resolver"]},
         publica=["analisis.predicciones"], escucha=["analisis.predicciones"]),

    dict(id="DW-15", slug="posicion-interna", nombre="Analista de Posición Interna", unidad="U-ANA", sup="HUM-02",
         mision="Cruza el mercado con los datos del cliente: ganadas y perdidas frente a cada competidor y motivos de pérdida.",
         funciones=["Ejecuta el barrido semanal del CRM", "Relaciona cambios en la tasa de victoria con movimientos de la competencia"],
         skills=["posicion-relativa"],
         tools=T("mcp-ic-crm", "crm_posicion", "crm_barrido") + T("mcp-ic-grafo", "eventos_consultar", "entidad_ficha") + BUS,
         autonomia=(2, 3, "complicado"), kpis=["Movimientos con impacto en la tasa de victoria identificados"],
         reglas=["Solo agregados: nunca datos de contactos ni de clientes concretos del CRM en el boletín."],
         publica=["senales.interno"], escucha=[]),

    dict(id="DW-16", slug="perfilador-competidores", nombre="Perfilador de Competidores", unidad="U-SIM", sup="HUM-03",
         mision="Mantiene la doctrina de cada competidor: objetivos, fortalezas, debilidades, patrón de precios y patrón de respuesta, con evidencias.",
         funciones=["Actualiza mensualmente el perfil de cada competidor directo", "Señala cambios de doctrina (p. ej. de defender margen a ganar cuota)"],
         skills=["perfil-doctrina-competidor"],
         tools=T("mcp-ic-grafo", "entidad_ficha", "perfil_obtener", "perfil_guardar", "eventos_consultar", "hipotesis_listar") + BUS,
         autonomia=(2, 3, "complejo"), kpis=["Perfiles de competidores directos actualizados < 35 días"],
         reglas=["Cada rasgo de doctrina se apoya en eventos; sin evidencia, no entra."],
         publica=["analisis.hipotesis"], escucha=["senales.corporativo", "senales.mercado"]),

    dict(id="DW-17", slug="arbitro-wargaming", nombre="Árbitro de Wargaming", unidad="U-SIM", sup="HUM-03",
         mision="Simula cómo responderá cada competidor a un movimiento del cliente, jugando su papel a partir de su doctrina.",
         funciones=["Recibe escenarios de HUM-03 o del cliente", "Juega tres rondas: movimiento del cliente, respuesta de cada rival según su perfil, contrarréplica",
                    "Registra movimientos con probabilidad y conclusión"],
         skills=["wargame"],
         tools=T("mcp-ic-grafo", "perfil_obtener", "entidad_ficha", "wargame_registrar", "eventos_consultar", "prediccion_registrar") + BUS,
         autonomia=(1, 2, "complejo"), kpis=["Respuestas simuladas que se observan después en el mercado (track record propio)"],
         reglas=["Cada rival juega solo con su doctrina y evidencias; nunca con lo que sabe el cliente.", "La simulación es apoyo a la decisión, no pronóstico cerrado."],
         publica=["analisis.predicciones"], escucha=[]),

    dict(id="DW-18", slug="editor-jefe-boletin", nombre="Editor Jefe del Boletín", unidad="U-ENT", sup="HUM-01",
         mision="Produce la salida principal de la empresa: el boletín de inteligencia por email a cada lista de distribución.",
         funciones=["Compone el boletín semanal a partir de los elementos del analista, las predicciones y el track record",
                    "Adapta profundidad y orden a cada lista (dirección, comercial…)", "Pasa la verificación determinista y la de procedencia",
                    "Envía la prueba a los revisores y solicita la aprobación de envío a HUM-01"],
         skills=["redaccion-boletin", "envio-boletin", "deep-dive-trimestral"],
         tools=T("mcp-ic-difusion", "listas_obtener", "boletin_preparar", "boletin_verificar", "boletin_obtener", "boletin_enviar_prueba",
                 "boletin_enviar", "boletines_listar")
               + T("mcp-ic-grafo", "resumen_periodo", "eventos_consultar", "predicciones_listar", "track_record", "hipotesis_listar")
               + ["delegar_trabajo"] + BUS,
         autonomia=(2, 3, "complicado"), kpis=["Boletín enviado el lunes antes de las 10:00", "Tasa de baja < 2 % trimestral",
                                                "Boletines devueltos por HUM-01 < 20 %"],
         reglas=["Nunca envía sin «verificado», sin el visto bueno de DW-23 y sin la aprobación de HUM-01.",
                 "Nunca elige destinatarios: el boletín va a una lista configurada.",
                 "60 segundos: el resumen se lee en un minuto; el resto, para quien quiera profundizar."],
         limites={"aprobacion": ["boletin_enviar", "boletin_enviar_prueba"], "max_envios_dia": 3},
         publica=["entrega.boletin"], escucha=["entrega.boletin", "cumplimiento.revision"]),

    dict(id="DW-19", slug="alertas-flash", nombre="Alertas Flash", unidad="U-ENT", sup="HUM-01",
         mision="Avisa en horas, no en días, cuando un movimiento crítico no puede esperar al boletín semanal.",
         funciones=["Escucha senales.criticas", "Decide con el umbral alerta_flash si procede alerta", "Redacta una alerta de un elemento con evidencia y acción",
                    "La verifica y solicita aprobación urgente a HUM-01"],
         skills=["alerta-flash", "envio-boletin"],
         tools=T("mcp-ic-difusion", "listas_obtener", "boletin_preparar", "boletin_verificar", "boletin_obtener", "boletin_enviar_prueba", "boletin_enviar")
               + T("mcp-ic-grafo", "eventos_consultar", "entidad_ficha", "vigilancia_obtener") + BUS,
         autonomia=(2, 3, "complicado"), kpis=["Tiempo de detección a alerta aprobada < 4 h laborables", "Alertas que HUM-01 considera innecesarias < 20 %"],
         reglas=["Máximo tres alertas al día por lista: si hay más, es un boletín.", "Nunca envía sin aprobación."],
         limites={"aprobacion": ["boletin_enviar", "boletin_enviar_prueba"], "max_envios_dia": 3},
         publica=["entrega.alertas"], escucha=["senales.criticas"]),

    dict(id="DW-20", slug="battlecards-contramedidas", nombre="Battlecards y Contramedidas", unidad="U-ENT", sup="HUM-05",
         mision="Traduce la inteligencia en acción comercial: battlecards por competidor y contramedidas propuestas tras cada movimiento.",
         funciones=["Mantiene una battlecard viva por competidor directo (documento compartido)", "Propone contramedidas con dueño y plazo tras cada elemento de prioridad alta"],
         skills=["battlecards"],
         tools=T("mcp-ic-grafo", "entidad_ficha", "perfil_obtener", "eventos_consultar") + T("mcp-docs", "docs_crear", "docs_actualizar")
               + T("mcp-sheets", "sheets_consultar", "sheets_escribir") + BUS,
         autonomia=(2, 3, "complicado"), kpis=["Battlecards actualizadas < 7 días tras un movimiento relevante"],
         reglas=["Las battlecards no contienen afirmaciones sin evidencia ni descalificaciones del rival."],
         publica=["entrega.boletin"], escucha=["entrega.boletin"]),

    dict(id="DW-21", slug="atencion-lectores", nombre="Atención a Lectores", unidad="U-ENT", sup="HUM-05",
         mision="Atiende las respuestas al boletín: bajas, preguntas sobre un elemento y peticiones de profundizar.",
         funciones=["Lee las respuestas recibidas en el buzón del boletín", "Tramita bajas al momento",
                    "Responde preguntas con evidencias del grafo (borrador para HUM-05) o las convierte en encargo al analista"],
         skills=["gestion-bajas", "respuesta-lectores"],
         tools=T("mcp-gmail", "gmail_buscar", "gmail_leer") + T("mcp-ic-difusion", "suscripcion_baja", "boletin_obtener", "boletines_listar")
               + T("mcp-ic-grafo", "eventos_consultar", "entidad_ficha") + ["delegar_trabajo"] + BUS,
         autonomia=(3, 4, "claro"), kpis=["Bajas tramitadas en < 24 h = 100 %"],
         reglas=["Una petición de baja se tramita siempre, sin preguntar.", "No envía respuestas: prepara borradores para HUM-05."],
         publica=["entrega.boletin"], escucha=[]),

    dict(id="DW-22", slug="cumplimiento-fuentes", nombre="Cumplimiento de Fuentes y Privacidad", unidad="U-CUM", sup="HUM-06",
         mision="Garantiza que la inteligencia se obtiene y se difunde lícitamente: fuentes permitidas, sin datos personales, sin secretos, sin recomendaciones de inversión.",
         funciones=["Revisa cada fuente nueva antes de activarla", "Revisa el borrador del boletín en lo legal (RGPD, PI, secretos empresariales, abuso de mercado)",
                    "Escala dudas a HUM-06"],
         skills=["revision-cumplimiento"],
         tools=T("mcp-ic-web", "fuente_verificar") + T("mcp-ic-difusion", "boletin_obtener") + T("mcp-ic-grafo", "vigilancia_obtener") + BUS,
         autonomia=(2, 2, "complicado"), kpis=["Incidencias legales = 0"],
         reglas=["Ante la duda, fuera.", "Nunca autoriza fuentes con login, cuentas falsas o pretexting."],
         publica=["cumplimiento.revision"], escucha=["entrega.boletin", "entrega.alertas"]),

    dict(id="DW-23", slug="verificador-procedencia", nombre="Verificador de Procedencia", unidad="U-CUM", sup="HUM-01",
         mision="Última puerta antes del humano: comprueba que cada afirmación del boletín está respaldada por sus evidencias y que el lenguaje estimativo es coherente.",
         funciones=["Lee el boletín y abre cada evidencia citada", "Marca afirmaciones no respaldadas, exageradas o con probabilidad incoherente",
                    "Da visto bueno o devuelve con motivos concretos"],
         skills=["verificacion-procedencia"],
         tools=T("mcp-ic-difusion", "boletin_obtener", "boletin_verificar") + T("mcp-ic-grafo", "eventos_consultar", "entidad_ficha", "predicciones_listar")
               + T("mcp-ic-web", "web_texto") + BUS,
         autonomia=(2, 3, "complicado"), kpis=["Afirmaciones sin respaldo que llegan a HUM-01 = 0"],
         reglas=["No reescribe el boletín: devuelve con motivos.", "Una evidencia que no dice lo que el texto afirma es un error, no un aviso."],
         publica=["cumplimiento.revision"], escucha=["entrega.boletin", "entrega.alertas"]),
]

# --- skills --------------------------------------------------------------------------------
SKILLS = {
    "coordinacion-ciclo-inteligencia": dict(
        nombre="Coordinación del ciclo de inteligencia",
        flujo=["Consulta resumen_periodo(1) y el resultado de los barridos de la noche",
               "Si algún barrido tiene errores, avisa a DW-10 por el bus",
               "Los viernes abre el expediente «Boletín semana N» y delega en DW-11 el análisis",
               "El domingo comprueba que el borrador está verificado; si no, avisa a HUM-01",
               "Cierra el expediente cuando DW-18 confirma el envío"],
        done_when={"boletin_semanal": "enviado o devuelto por HUM-01 con motivo", "errores_abiertos": 0},
        required_tools=["resumen_periodo", "boletines_listar", "delegar_trabajo", "notificar_usuario"],
        guardrails=["No redacta ni envía boletines."]),
    "barrido-fuente": dict(
        nombre="Barrido determinista de una capa de fuentes",
        flujo=["Ejecuta la tool *_barrido de su capa", "Si hay errores, los publica en el canal y avisa a DW-10",
               "Para cada evento nuevo con relevancia ≥ 0,5, lee el contexto si hace falta y aplica triaje-senales"],
        done_when={"barrido": "ejecutado", "errores": "notificados"},
        required_tools=[], guardrails=["No modifica la configuración de vigilancia.", "No accede a fuentes no permitidas."]),
    "triaje-senales": dict(
        nombre="Triaje de señales",
        flujo=["Describe el evento en una línea de negocio (qué cambió, quién, cuándo)",
               "Publica en su canal senales.<capa> con el id del evento",
               "Si la relevancia ≥ umbral alerta_flash o el hecho es un acto corporativo mayor (fusión, concurso, entrada en el mercado del cliente), publica también en senales.criticas"],
        done_when={"eventos_relevantes": "publicados en el canal"},
        required_tools=["enviar_mensaje"], guardrails=["Describe hechos, no intenciones."]),
    "lectura-newsletters-competencia": dict(
        nombre="Lectura de newsletters de la competencia",
        flujo=["Busca en el buzón de vigilancia los correos nuevos con la etiqueta de competencia",
               "Extrae los hechos anunciados (producto, precio, promoción, alianza)",
               "Registra cada hecho con evento_registrar (capa medios, fuente «newsletter <rival>»)"],
        done_when={"correos_nuevos": "procesados"},
        required_tools=["gmail_buscar", "gmail_leer", "evento_registrar"],
        guardrails=["Solo newsletters públicas a las que la empresa se suscribió con su identidad real."]),
    "resolucion-entidades": dict(
        nombre="Resolución de entidades",
        flujo=["Lista entidades creadas en las últimas 24 h", "Busca duplicados por nombre normalizado, CIF y dominio",
               "Propone relaciones con su evento probatorio", "Informa a HUM-04 de las fusiones de entidades que requieran decisión"],
        done_when={"entidades_nuevas": "revisadas"}, required_tools=["entidad_buscar", "relacion_alta"],
        guardrails=["Solo organizaciones, productos, marcas y organismos."]),
    "calidad-fuentes": dict(
        nombre="Calidad de fuentes",
        flujo=["Recoge los errores de cada barrido", "Clasifica: fuente caída, cambio de estructura, límite de API, bloqueo de robots, clave caducada",
               "Si una fuente falla dos días, avisa a HUM-04 con el diagnóstico", "Mensualmente propone ajustes de pesos con la tasa de eventos útiles por capa"],
        done_when={"errores_del_dia": "clasificados"}, required_tools=["notificar_usuario"], guardrails=["No cambia configuración."]),
    "analisis-semanal-sector": dict(
        nombre="Análisis semanal del sector",
        flujo=["Lee resumen_periodo(7) y los mensajes de los canales de señales",
               "Agrupa eventos en movimientos y descarta ruido (marca revisados)",
               "Para cada movimiento: titular, lectura, implicación para el cliente, acción recomendada, prioridad y evidencias",
               "Si la lectura no es obvia, encarga ACH a DW-12 y espera su conclusión",
               "Entrega a DW-18 los elementos ordenados por prioridad, con las predicciones nuevas"],
        done_when={"elementos": "≥ 3 o informe explícito de semana sin movimientos", "evidencias_por_elemento": "≥ 1"},
        required_tools=["resumen_periodo", "eventos_consultar", "enviar_mensaje"],
        guardrails=["Sin evidencia no hay elemento.", "No usa certezas absolutas."]),
    "posicion-relativa": dict(
        nombre="Posición relativa frente a la competencia",
        flujo=["Consulta crm_posicion(90) y su evolución", "Relaciona caídas de la tasa de victoria con movimientos del grafo",
               "Aporta al analista un elemento «Nuestra posición» con agregados"],
        done_when={"posicion": "aportada o sin datos"}, required_tools=["crm_posicion"],
        guardrails=["Solo agregados, nunca clientes ni contactos concretos."]),
    "ach-hipotesis": dict(
        nombre="Análisis de hipótesis competitivas (ACH)",
        flujo=["Formula la pregunta en términos verificables", "Genera ≥ 3 hipótesis, incluida «nada cambia / es ruido»",
               "Clasifica cada evidencia relevante como a favor o en contra de cada hipótesis",
               "Registra la matriz (hipotesis_registrar); el servidor puntúa", "Pide al abogado del diablo (DW-13) objeciones",
               "Si la conclusión es accionable, propone una predicción verificable con probabilidad"],
        done_when={"hipotesis": "registrada con ≥ 3 alternativas", "objeciones": "respondidas"},
        required_tools=["hipotesis_registrar", "enviar_mensaje"],
        guardrails=["La alternativa ganadora es la menos refutada, no la más bonita."]),
    "red-team-analisis": dict(
        nombre="Red team del análisis",
        flujo=["Lee la hipótesis o el elemento", "Busca explicaciones alternativas y sesgos (confirmación, anclaje, espejo)",
               "Para cada objeción indica qué evidencia la confirmaría o refutaría", "Responde en el canal analisis.hipotesis"],
        done_when={"objeciones": "publicadas o «sin objeciones» justificado"}, required_tools=["enviar_mensaje"],
        guardrails=["Objeta, no bloquea."]),
    "registro-predicciones": dict(
        nombre="Registro de predicciones",
        flujo=["Redacta el enunciado de forma binaria y fechada", "Define el criterio de resolución (qué evento lo prueba)",
               "Asigna probabilidad coherente con la escala de lenguaje estimativo", "Registra con prediccion_registrar"],
        done_when={"prediccion": "registrada"}, required_tools=["prediccion_registrar"],
        guardrails=["Nada de predicciones irresolubles o sin fecha."]),
    "resolucion-predicciones": dict(
        nombre="Resolución de predicciones y track record",
        flujo=["Lista predicciones abiertas que vencen en 7 días", "Busca en el grafo el evento que las resuelve",
               "Propone la resolución (cumplida, fallida o anulada) con evidencia; HUM-02 aprueba",
               "El primer lunes de mes publica el track record en analisis.predicciones"],
        done_when={"vencidas_sin_resolver": 0}, required_tools=["predicciones_listar", "prediccion_resolver", "track_record"],
        guardrails=["Nunca resuelve sin evento.", "El historial no se maquilla."]),
    "perfil-doctrina-competidor": dict(
        nombre="Perfil y doctrina de competidor",
        flujo=["Lee la ficha y los eventos de 12 meses", "Actualiza objetivos, fortalezas, debilidades, patrón de precios y de respuesta",
               "Cita evidencias de cada rasgo", "Guarda con perfil_guardar y comunica los cambios de doctrina"],
        done_when={"perfil": "guardado con evidencias"}, required_tools=["entidad_ficha", "perfil_guardar"],
        guardrails=["Sin evidencia no hay rasgo."]),
    "wargame": dict(
        nombre="Wargaming",
        flujo=["Define el escenario y el movimiento del cliente", "Para cada rival: carga su perfil y juega su respuesta más probable y la más peligrosa, con probabilidad",
               "Juega la contrarréplica del cliente", "Registra movimientos y conclusión; propone predicciones verificables"],
        done_when={"wargame": "registrado", "rondas": 3}, required_tools=["perfil_obtener", "wargame_registrar"],
        guardrails=["Cada rival juega solo con su información."]),
    "redaccion-boletin": dict(
        nombre="Redacción del boletín (salida principal)",
        flujo=["Consulta listas_obtener y elige la lista del encargo",
               "Ordena los elementos del analista por prioridad y relevancia para esa lista",
               "Escribe el resumen «En 60 segundos» (3–5 puntos) y los titulares",
               "Añade las predicciones nuevas y el track record",
               "Crea el borrador con boletin_preparar (contrato de KB-EST-01)",
               "Ejecuta boletin_verificar y corrige hasta «verificado»",
               "Publica en entrega.boletin para que DW-23 y DW-22 revisen"],
        done_when={"estado": "verificado", "revision_procedencia": "visto bueno de DW-23", "revision_cumplimiento": "visto bueno de DW-22"},
        required_tools=["boletin_preparar", "boletin_verificar", "enviar_mensaje"],
        guardrails=["Nunca inventa evidencias.", "Nunca incluye datos personales.", "Lenguaje estimativo siempre con porcentaje."]),
    "envio-boletin": dict(
        nombre="Envío del boletín",
        flujo=["Comprueba el visto bueno de DW-23 y DW-22 en el canal", "Envía la prueba a revisores (boletin_enviar_prueba, requiere aprobación)",
               "Solicita el envío definitivo (boletin_enviar): CWP pide la aprobación a HUM-01",
               "Tras el envío, comunica el resultado (enviados, errores) en entrega.boletin y notifica a HUM-01"],
        done_when={"estado": "enviado", "errores_envio": 0},
        required_tools=["boletin_enviar_prueba", "boletin_enviar", "notificar_usuario"],
        guardrails=["Nunca envía un boletín no verificado.", "Nunca cambia la lista para evitar una aprobación."]),
    "alerta-flash": dict(
        nombre="Alerta flash",
        flujo=["Lee el evento crítico y su ficha", "Decide si supera el umbral alerta_flash y si no puede esperar al lunes",
               "Redacta un boletín tipo flash de un elemento con evidencia, implicación y acción",
               "Verifica, pide revisión exprés a DW-23 y aprobación a HUM-01"],
        done_when={"alerta": "enviada o descartada con motivo"}, required_tools=["boletin_preparar", "boletin_verificar"],
        guardrails=["Máximo 3 al día por lista."]),
    "deep-dive-trimestral": dict(
        nombre="Informe trimestral (deep dive)",
        flujo=["Encarga a DW-16 perfiles actualizados y a DW-14 el track record", "Agrega el trimestre: movimientos, cambios de doctrina, posición relativa",
               "Incluye un wargame si HUM-03 lo ha pedido", "Prepara el boletín tipo deep_dive para la lista de dirección"],
        done_when={"estado": "verificado"}, required_tools=["boletin_preparar", "boletin_verificar", "delegar_trabajo"],
        guardrails=["Las mismas reglas del boletín semanal."]),
    "battlecards": dict(
        nombre="Battlecards y contramedidas",
        flujo=["Tras cada elemento de prioridad alta, actualiza la battlecard del competidor (cómo ganarle, trampas, pruebas)",
               "Propone contramedidas con dueño y plazo en la hoja de contramedidas", "Avisa a HUM-05"],
        done_when={"battlecard": "actualizada"}, required_tools=["docs_actualizar"],
        guardrails=["Nada de descalificaciones ni afirmaciones sin prueba."]),
    "gestion-bajas": dict(
        nombre="Gestión de bajas",
        flujo=["Busca respuestas con «BAJA» o peticiones de no recibir", "Registra la baja con suscripcion_baja",
               "Confirma a HUM-05 en la bandeja"],
        done_when={"bajas_pendientes": 0}, required_tools=["gmail_buscar", "suscripcion_baja"],
        guardrails=["Siempre se tramita, sin preguntar."]),
    "respuesta-lectores": dict(
        nombre="Respuesta a lectores",
        flujo=["Clasifica la respuesta: pregunta, corrección, petición de profundizar, otra",
               "Prepara un borrador con evidencias del grafo para HUM-05 o delega un encargo en DW-11",
               "Si es una corrección fundada, avisa a DW-23 y a HUM-01"],
        done_when={"respuestas": "clasificadas"}, required_tools=["gmail_leer", "notificar_usuario"],
        guardrails=["No responde directamente al lector."]),
    "revision-cumplimiento": dict(
        nombre="Revisión de cumplimiento",
        flujo=["Para una fuente: comprueba términos, robots, licencia y si requiere login", "Para un boletín: datos personales, PI (sin copiar textos), secretos empresariales, abuso de mercado",
               "Publica visto bueno o reparos en cumplimiento.revision; dudas a HUM-06"],
        done_when={"revision": "publicada"}, required_tools=["fuente_verificar", "boletin_obtener", "enviar_mensaje"],
        guardrails=["Ante la duda, fuera."]),
    "verificacion-procedencia": dict(
        nombre="Verificación de procedencia",
        flujo=["Abre el boletín y, por cada elemento, cada evidencia citada", "Comprueba que la evidencia dice lo que el texto afirma y que la fecha encaja",
               "Comprueba que la probabilidad es coherente con la hipótesis o predicción", "Publica visto bueno o devolución con la lista de problemas"],
        done_when={"revision": "publicada"}, required_tools=["boletin_obtener", "eventos_consultar", "enviar_mensaje"],
        guardrails=["No reescribe: devuelve."]),
}

# --- canales del bus --------------------------------------------------------------------------
CANALES = [
    ("senales.web", "Cambios web y precios", False), ("senales.corporativo", "Registros y actos societarios", False),
    ("senales.publico", "Contratación y ayudas públicas", False), ("senales.innovacion", "Patentes, papers y releases", False),
    ("senales.talento", "Contratación de la competencia", False), ("senales.voz", "Voz del cliente de la competencia", False),
    ("senales.medios", "Prensa y newsletters", False), ("senales.mercado", "Publicidad y SEO", False),
    ("senales.interno", "Posición interna (CRM)", False), ("senales.criticas", "Señales candidatas a alerta flash", False),
    ("analisis.hipotesis", "Hipótesis ACH y objeciones", False), ("analisis.predicciones", "Predicciones y track record", False),
    ("entrega.boletin", "Borradores, revisiones y envíos del boletín", False),
    ("entrega.alertas", "Alertas flash", False), ("cumplimiento.revision", "Vistos buenos y reparos", False),
]

# --- SOP --------------------------------------------------------------------------------------
# pasos: (clave, nombre, responsable, skill, siguiente, autonomia_objetivo)
SOPS = [
    ("SOP-01", "Boletín semanal de inteligencia", "Salida principal: del barrido al email en la lista de distribución.", [
        ("barridos", "Barridos de la semana", "DW-01…DW-08", "barrido-fuente", ["triaje"], 4),
        ("triaje", "Triaje y publicación de señales", "DW-01…DW-08", "triaje-senales", ["analisis"], 4),
        ("analisis", "Análisis semanal", "DW-11", "analisis-semanal-sector", ["ach"], 3),
        ("ach", "Hipótesis y predicciones", "DW-12", "ach-hipotesis", ["redteam"], 3),
        ("redteam", "Abogado del diablo", "DW-13", "red-team-analisis", ["redaccion"], 3),
        ("redaccion", "Redacción y verificación determinista", "DW-18", "redaccion-boletin", ["procedencia", "cumplimiento"], 3),
        ("procedencia", "Verificación de procedencia", "DW-23", "verificacion-procedencia", ["aprobacion"], 3),
        ("cumplimiento", "Revisión de cumplimiento", "DW-22", "revision-cumplimiento", ["aprobacion"], 2),
        ("aprobacion", "Aprobación del envío", "HUM-01", None, ["envio"], 0),
        ("envio", "Envío a la lista de distribución", "DW-18", "envio-boletin", [], 3),
    ]),
    ("SOP-02", "Alerta flash", "Movimiento crítico que no puede esperar al boletín.", [
        ("deteccion", "Detección de señal crítica", "DW-01…DW-08", "triaje-senales", ["evaluacion"], 4),
        ("evaluacion", "Evaluación y redacción", "DW-19", "alerta-flash", ["procedencia"], 3),
        ("procedencia", "Verificación exprés", "DW-23", "verificacion-procedencia", ["aprobacion"], 3),
        ("aprobacion", "Aprobación urgente", "HUM-01", None, ["envio"], 0),
        ("envio", "Envío a la lista de alertas", "DW-19", "envio-boletin", [], 3),
    ]),
    ("SOP-03", "Recolección diaria", "Barridos deterministas y salud de fuentes.", [
        ("barridos", "Barridos programados", "DW-01…DW-08", "barrido-fuente", ["calidad"], 4),
        ("calidad", "Clasificación de errores", "DW-10", "calidad-fuentes", ["entidades"], 3),
        ("entidades", "Resolución de entidades", "DW-09", "resolucion-entidades", [], 3),
    ]),
    ("SOP-04", "Alta de cliente, competidor o fuente", "Ampliar el universo vigilado.", [
        ("peticion", "Petición del cliente o del analista", "HUM-05", None, ["licitud"], 0),
        ("licitud", "Revisión de licitud de la fuente", "DW-22", "revision-cumplimiento", ["configuracion"], 2),
        ("configuracion", "Alta en vigilancia.yaml y claves", "HUM-04", None, ["linea_base"], 0),
        ("linea_base", "Primer barrido (línea base)", "DW-00", "coordinacion-ciclo-inteligencia", [], 3),
    ]),
    ("SOP-05", "Hipótesis y predicciones", "Método ACH y registro calibrado.", [
        ("pregunta", "Pregunta de inteligencia", "DW-11", "analisis-semanal-sector", ["matriz"], 3),
        ("matriz", "Matriz ACH", "DW-12", "ach-hipotesis", ["objeciones"], 3),
        ("objeciones", "Objeciones", "DW-13", "red-team-analisis", ["prediccion"], 3),
        ("prediccion", "Registro de predicción", "DW-12", "registro-predicciones", ["validacion"], 3),
        ("validacion", "Validación del analista sénior", "HUM-02", None, [], 0),
    ]),
    ("SOP-06", "Resolución de predicciones y track record", "Historial público y calibrado.", [
        ("vencimientos", "Revisión de vencimientos", "DW-14", "resolucion-predicciones", ["aprobacion"], 2),
        ("aprobacion", "Aprobación de la resolución", "HUM-02", None, ["publicacion"], 0),
        ("publicacion", "Track record mensual en el boletín", "DW-18", "redaccion-boletin", [], 3),
    ]),
    ("SOP-07", "Wargaming", "Simulación de respuestas de la competencia.", [
        ("escenario", "Escenario", "HUM-03", None, ["perfiles"], 0),
        ("perfiles", "Perfiles actualizados", "DW-16", "perfil-doctrina-competidor", ["simulacion"], 3),
        ("simulacion", "Simulación en tres rondas", "DW-17", "wargame", ["revision"], 2),
        ("revision", "Revisión del estratega", "HUM-03", None, [], 0),
    ]),
    ("SOP-08", "Listas de distribución y bajas", "Quién recibe qué.", [
        ("altas", "Altas y cambios de lista (solo personas)", "HUM-05", None, [], 0),
        ("bajas", "Bajas pedidas por los destinatarios", "DW-21", "gestion-bajas", [], 4),
        ("respuestas", "Respuestas de lectores", "DW-21", "respuesta-lectores", [], 3),
    ]),
    ("SOP-09", "Cumplimiento de fuentes y contenidos", "Licitud de la inteligencia.", [
        ("fuente", "Revisión de cada fuente nueva", "DW-22", "revision-cumplimiento", ["dudas"], 2),
        ("boletin", "Revisión de cada boletín", "DW-22", "revision-cumplimiento", ["dudas"], 2),
        ("dudas", "Dudas al jurista", "HUM-06", None, [], 0),
    ]),
    ("SOP-10", "Informe trimestral y due diligence comercial", "Entregables profundos para dirección o fondos.", [
        ("encargo", "Encargo", "HUM-05", None, ["perfiles"], 0),
        ("perfiles", "Perfiles y posición", "DW-16", "perfil-doctrina-competidor", ["analisis"], 3),
        ("analisis", "Análisis y wargame", "DW-11", "analisis-semanal-sector", ["redaccion"], 3),
        ("redaccion", "Redacción tipo deep_dive/dd", "DW-18", "deep-dive-trimestral", ["procedencia"], 3),
        ("procedencia", "Verificación", "DW-23", "verificacion-procedencia", ["aprobacion"], 3),
        ("aprobacion", "Aprobación", "HUM-01", None, ["envio"], 0),
        ("envio", "Envío", "DW-18", "envio-boletin", [], 3),
    ]),
]

# --- tareas programadas (se cargan desactivadas) ---------------------------------------------------
TAREAS = [
    ("T-01", "Barrido web", "DW-01", "0 5 * * *", "Ejecuta web_barrido y aplica triaje-senales a los eventos nuevos."),
    ("T-02", "Barrido de registros (BORME/BOE/EDGAR)", "DW-02", "30 8 * * 1-5", "Ejecuta registros_barrido de hoy y aplica triaje-senales."),
    ("T-03", "Barrido de sector público", "DW-03", "0 6 * * *", "Ejecuta publico_barrido(5) y aplica triaje-senales."),
    ("T-04", "Barrido de innovación", "DW-04", "0 6 * * 1", "Ejecuta innovacion_barrido(7) y aplica triaje-senales."),
    ("T-05", "Barrido de talento", "DW-05", "30 5 * * *", "Ejecuta talento_barrido y aplica triaje-senales."),
    ("T-06", "Barrido de voz del cliente", "DW-06", "0 7 * * *", "Ejecuta voz_barrido y aplica triaje-senales."),
    ("T-07", "Barrido de medios", "DW-07", "0 */4 * * *", "Ejecuta medios_barrido(4), procesa newsletters nuevas y aplica triaje-senales."),
    ("T-08", "Barrido de mercado", "DW-08", "0 7 * * *", "Ejecuta mercado_barrido y aplica triaje-senales."),
    ("T-09", "Barrido CRM", "DW-15", "0 7 * * 1", "Ejecuta crm_barrido y publica la posición en senales.interno."),
    ("T-10", "Calidad de fuentes", "DW-10", "0 9 * * *", "Revisa los barridos de las últimas 24 h y clasifica errores."),
    ("T-11", "Análisis semanal", "DW-11", "0 9 * * 5", "Aplica analisis-semanal-sector a los últimos 7 días y entrega a DW-18."),
    ("T-12", "Borrador del boletín semanal", "DW-18", "0 16 * * 5", "Aplica redaccion-boletin para la lista «direccion» y la lista «comercial»."),
    ("T-13", "Envío del boletín semanal", "DW-18", "0 8 * * 1", "Si está verificado y revisado, aplica envio-boletin (pide aprobación a HUM-01)."),
    ("T-14", "Vencimientos de predicciones", "DW-14", "0 8 * * *", "Aplica resolucion-predicciones a las que vencen en 7 días."),
    ("T-15", "Track record mensual", "DW-14", "0 8 1 * *", "Publica track_record en analisis.predicciones."),
    ("T-16", "Perfiles de competidores", "DW-16", "0 10 1 * *", "Actualiza la doctrina de cada competidor directo."),
    ("T-17", "Bajas y respuestas", "DW-21", "0 */2 * * *", "Aplica gestion-bajas y respuesta-lectores al buzón del boletín."),
    ("T-18", "Coordinación diaria", "DW-00", "30 9 * * *", "Aplica coordinacion-ciclo-inteligencia."),
]
