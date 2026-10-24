"""mcp-ic-grafo · gemelo digital del mercado: entidades, eventos con procedencia,
hipótesis (ACH), predicciones calibradas, perfiles de competidor y wargames.
Todo cálculo (relevancia, ACH, Brier, calibración) es determinista.
"""
from __future__ import annotations

from datetime import UTC, datetime, timedelta

from icshared import config
from icshared.ctx import tenant_tool
from icshared.run import arrancar, servidor
from icshared.store import Grafo

mcp = servidor("ic-grafo", 8138, "Grafo temporal del mercado de la empresa cliente. Toda "
               "afirmación debe apoyarse en eventos registrados aquí (procedencia).")


def _desde(dias: int) -> str:
    return (datetime.now(UTC) - timedelta(days=dias)).replace(microsecond=0).isoformat()


@mcp.tool()
@tenant_tool
def vigilancia_obtener(cwp_ctx: dict | None = None) -> dict:
    """Universo vigilado (competidores, dominios, registros, ATS, apps, CPV,
    palabras clave, sectores). Lo mantienen personas. [lectura]"""
    return config.vigilancia(cwp_ctx)


@mcp.tool()
@tenant_tool
def entidad_buscar(texto: str, limite: int = 10, cwp_ctx: dict | None = None) -> dict:
    """Busca entidades por nombre, alias o identificador (CIF, dominio, LEI, CIK). [lectura]"""
    return {"entidades": Grafo(cwp_ctx).entidad_buscar(texto, limite)}


@mcp.tool()
@tenant_tool
def entidad_alta(tipo: str, nombre: str, nivel: str = "competidor_directo", alias: list[str] | None = None,
                 ids: dict | None = None, sector: str | None = None, cwp_ctx: dict | None = None) -> dict:
    """Da de alta una organización, producto, marca u organismo (nunca personas físicas).
    tipo: empresa|producto|marca|organismo|mercado. nivel: competidor_directo|
    competidor_indirecto|entrante|cliente|proveedor|regulador|mercado|propia. Si ya
    existe, la devuelve. [interna]"""
    if tipo not in {"empresa", "producto", "marca", "organismo", "mercado"}:
        return {"ok": False, "error": "tipo no permitido (no se registran personas físicas)"}
    return {"ok": True, "entidad": Grafo(cwp_ctx).entidad_alta(tipo, nombre, nivel, alias, ids, sector)}


@mcp.tool()
@tenant_tool
def relacion_alta(origen: str, destino: str, tipo: str, desde: str | None = None,
                  evento_id: str | None = None, cwp_ctx: dict | None = None) -> dict:
    """Relaciona dos entidades (filial_de, compite_con, proveedor_de, cliente_de, socio_de,
    adquirida_por, invierte_en, regula_a), con el evento que la prueba. [interna]"""
    try:
        return {"ok": True, "relacion": Grafo(cwp_ctx).relacion_alta(origen, destino, tipo, desde, evento_id)}
    except ValueError as e:
        return {"ok": False, "error": str(e)}


@mcp.tool()
@tenant_tool
def entidad_ficha(entidad_id: str, dias: int = 90, cwp_ctx: dict | None = None) -> dict:
    """Ficha completa: datos, relaciones, perfil/doctrina y eventos recientes. [lectura]"""
    g = Grafo(cwp_ctx)
    e = g.entidad(entidad_id)
    if not e:
        return {"ok": False, "error": "entidad inexistente"}
    return {"entidad": e, "relaciones": g.relaciones(entidad_id), "perfil": g.perfil(entidad_id),
            "eventos": g.eventos(desde=_desde(dias), entidad_id=entidad_id, limite=100)}


@mcp.tool()
@tenant_tool
def evento_registrar(capa: str, tipo: str, titulo: str, fuente: str, url: str | None = None,
                     entidad_id: str | None = None, resumen: str | None = None, ts: str | None = None,
                     datos: dict | None = None, cwp_ctx: dict | None = None) -> dict:
    """Registra un hecho observado con su procedencia (deduplicado). La relevancia la
    calcula el servidor. Úsalo para hechos que no registran los barridos automáticos
    (p. ej. lectura de un boletín de un competidor). [interna]"""
    try:
        pesos = config.vigilancia(cwp_ctx).get("relevancia")
        return {"ok": True, "evento": Grafo(cwp_ctx).evento_registrar(
            capa, tipo, titulo, fuente, ts, entidad_id, resumen, url, None, datos, None, pesos)}
    except ValueError as e:
        return {"ok": False, "error": str(e)}


@mcp.tool()
@tenant_tool
def eventos_consultar(dias: int = 7, entidad_id: str | None = None, capa: str | None = None,
                      min_relevancia: float = 0.0, solo_no_revisados: bool = False,
                      limite: int = 100, cwp_ctx: dict | None = None) -> dict:
    """Eventos del periodo ordenados por relevancia. [lectura]"""
    evs = Grafo(cwp_ctx).eventos(_desde(dias), None, entidad_id, capa, min_relevancia, limite)
    if solo_no_revisados:
        evs = [e for e in evs if not e["revisado"]]
    return {"n": len(evs), "eventos": evs}


@mcp.tool()
@tenant_tool
def eventos_marcar_revisados(evento_ids: list[str], cwp_ctx: dict | None = None) -> dict:
    """Marca eventos como revisados por el análisis. [interna]"""
    g = Grafo(cwp_ctx)
    g.db.executemany("UPDATE eventos SET revisado=1 WHERE id=?", [(e,) for e in evento_ids])
    g.db.commit()
    return {"ok": True, "n": len(evento_ids)}


@mcp.tool()
@tenant_tool
def resumen_periodo(dias: int = 7, cwp_ctx: dict | None = None) -> dict:
    """Agregados deterministas del periodo para el boletín: eventos por capa y por
    entidad, top 25 por relevancia, predicciones que vencen y track record. [lectura]"""
    g = Grafo(cwp_ctx)
    evs = g.eventos(_desde(dias), limite=1000)
    por_capa, por_ent = {}, {}
    for e in evs:
        por_capa[e["capa"]] = por_capa.get(e["capa"], 0) + 1
        if e["entidad_id"]:
            por_ent[e["entidad_id"]] = por_ent.get(e["entidad_id"], 0) + 1
    hasta = (datetime.now(UTC) + timedelta(days=dias)).date().isoformat()
    vencen = [p for p in g.predicciones("abierta") if p["fecha_limite"] <= hasta]
    return {"desde": _desde(dias), "eventos": len(evs), "por_capa": por_capa,
            "por_entidad": dict(sorted(por_ent.items(), key=lambda x: -x[1])[:15]),
            "top": evs[:25], "predicciones_que_vencen": vencen, "track_record": g.track_record()}


@mcp.tool()
@tenant_tool
def hipotesis_registrar(pregunta: str, alternativas: list[dict], hipotesis_id: str | None = None,
                        cwp_ctx: dict | None = None) -> dict:
    """Análisis de hipótesis competitivas (ACH). alternativas: [{id, texto, a_favor[EV…],
    en_contra[EV…]}] (mínimo 2). El servidor puntúa (menos inconsistencias gana) y
    guarda la conclusión. Pasa hipotesis_id para actualizar una existente. [interna]"""
    try:
        return {"ok": True, "hipotesis": Grafo(cwp_ctx).hipotesis_registrar(pregunta, alternativas, hipotesis_id)}
    except ValueError as e:
        return {"ok": False, "error": str(e)}


@mcp.tool()
@tenant_tool
def hipotesis_listar(estado: str | None = "abierta", cwp_ctx: dict | None = None) -> dict:
    """Hipótesis abiertas o todas. [lectura]"""
    return {"hipotesis": Grafo(cwp_ctx).hipotesis(estado)}


@mcp.tool()
@tenant_tool
def prediccion_registrar(enunciado: str, criterio: str, probabilidad: float, fecha_limite: str,
                         entidad_id: str | None = None, hipotesis_id: str | None = None,
                         cwp_ctx: dict | None = None) -> dict:
    """Registra una predicción verificable: criterio de resolución explícito, probabilidad
    en [0,1] y fecha límite (AAAA-MM-DD). Queda en el track record público. [interna]"""
    try:
        return {"ok": True, "prediccion": Grafo(cwp_ctx).prediccion_registrar(
            enunciado, criterio, probabilidad, fecha_limite, entidad_id, hipotesis_id)}
    except ValueError as e:
        return {"ok": False, "error": str(e)}


@mcp.tool()
@tenant_tool
def predicciones_listar(estado: str | None = "abierta", cwp_ctx: dict | None = None) -> dict:
    """Predicciones por estado (abierta|cumplida|fallida|anulada). [lectura]"""
    return {"predicciones": Grafo(cwp_ctx).predicciones(estado)}


@mcp.tool()
@tenant_tool
def prediccion_resolver(prediccion_id: str, cumplida: bool | None, evento_id: str | None,
                        propuesto_por: str, cwp_ctx: dict | None = None) -> dict:
    """Resuelve una predicción con el evento que lo prueba (cumplida=None la anula).
    Afecta al track record: concédela solo con aprobación humana. [interna]"""
    try:
        return {"ok": True, "prediccion": Grafo(cwp_ctx).prediccion_resolver(
            prediccion_id, cumplida, evento_id, propuesto_por)}
    except ValueError as e:
        return {"ok": False, "error": str(e)}


@mcp.tool()
@tenant_tool
def track_record(cwp_ctx: dict | None = None) -> dict:
    """Brier y tabla de calibración de todas las predicciones resueltas. [lectura]"""
    return Grafo(cwp_ctx).track_record()


@mcp.tool()
@tenant_tool
def perfil_obtener(entidad_id: str, cwp_ctx: dict | None = None) -> dict:
    """Doctrina de un competidor (objetivos, estilo, restricciones, patrones de respuesta). [lectura]"""
    return {"perfil": Grafo(cwp_ctx).perfil(entidad_id)}


@mcp.tool()
@tenant_tool
def perfil_guardar(entidad_id: str, doctrina: dict, cwp_ctx: dict | None = None) -> dict:
    """Guarda la doctrina de un competidor: {objetivos[], fortalezas[], debilidades[],
    patron_precios, patron_respuesta, restricciones[], evidencias[EV…]}. [interna]"""
    try:
        return {"ok": True, "perfil": Grafo(cwp_ctx).perfil_guardar(entidad_id, doctrina)}
    except ValueError as e:
        return {"ok": False, "error": str(e)}


@mcp.tool()
@tenant_tool
def wargame_registrar(escenario: str, movimientos: list[dict], conclusion: str,
                      cwp_ctx: dict | None = None) -> dict:
    """Guarda una simulación: escenario, movimientos [{ronda, actor, movimiento,
    razonamiento, probabilidad}] y conclusión. [interna]"""
    return {"ok": True, "wargame": Grafo(cwp_ctx).wargame_registrar(escenario, movimientos, conclusion)}


if __name__ == "__main__":
    arrancar(mcp)
