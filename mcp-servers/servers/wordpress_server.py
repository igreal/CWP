#!/usr/bin/env python3
"""MCP WordPress · blog www.subacuatico.com (API REST con contraseña de aplicación).

Los artículos se crean SIEMPRE en borrador; publicar o programar es una tool aparte
(``wp_programar``) que en modo privado deja la entrada en borrador. Al crear o actualizar un
borrador, el HTML se guarda también en la carpeta de la pieza (articulo.html).

Gobierno recomendado en CWP:
  read      wp_estado, wp_buscar_entradas, wp_leer_entrada, wp_mesa_editorial, wp_taxonomias, wp_comentarios, wp_copia_local
  write     wp_sincronizar_blog
  external  wp_crear_borrador, wp_actualizar_entrada, wp_subir_medio, wp_insertar_imagen, wp_programar,
            wp_crear_redireccion, wp_responder_comentario
"""
from __future__ import annotations

import html
import json
import os
import re
import sys
import threading
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mcp.server.fastmcp import FastMCP
from shared import subacuatico as S
from shared import wp_client as W
from shared.tenant_ctx import tenant_tool

mcp = FastMCP("WordPress", host=os.getenv("MCP_HOST", "0.0.0.0"), port=int(os.getenv("MCP_WORDPRESS_PORT", "8120")))

_TAG_RE = re.compile(r"<[^>]+>")

# MCP Apps (CWP10 · Agent Workspace): pantallas que sustituyen a wp-admin dentro del chat.
MCP_APP_MIME = "text/html;profile=mcp-app"
UI_MESA = "ui://wordpress/mesa-editorial"
UI_ENTRADA = "ui://wordpress/entrada"
UI_HTML = Path(__file__).resolve().parent / "ui" / "wordpress_app.html"
ESTADOS_MESA = ("draft", "pending", "future", "publish", "private")


def _json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)


def _err(exc: Exception) -> str:
    if isinstance(exc, W.WordPressNoConfigurado):
        return _json({"ok": False, "error": str(exc), "requiere": "configurar_wordpress"})
    return _json(S.error_payload(exc))


def texto_plano(h: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(_TAG_RE.sub(" ", h or ""))).strip()


def _resumen_entrada(p: dict[str, Any]) -> dict[str, Any]:
    return {"id": p.get("id"), "estado": p.get("status"), "fecha": p.get("date"), "titulo": texto_plano((p.get("title") or {}).get("rendered", "")),
            "slug": p.get("slug"), "url": p.get("link"), "categorias": p.get("categories"), "etiquetas": p.get("tags"),
            "imagen_destacada": p.get("featured_media")}


def _ids_taxonomia(nombres: str, tax: str) -> list[int]:
    """«Equipo, Destinos» → ids (crea las etiquetas que falten; las categorías deben existir)."""
    ids: list[int] = []
    for n in [x.strip() for x in (nombres or "").split(",") if x.strip()]:
        if n.isdigit():
            ids.append(int(n))
            continue
        found = W.call("GET", f"/{tax}", params={"search": n, "per_page": 20})
        exact = next((t for t in found if html.unescape(t["name"]).lower() == n.lower()), None)
        if exact:
            ids.append(exact["id"])
        elif tax == "tags":
            ids.append(W.call("POST", "/tags", json={"name": n})["id"])
        else:
            raise ValueError(f"La categoría «{n}» no existe en WordPress (consulta wp_taxonomias).")
    return ids


_GUTENBERG_TAGS = {
    "p": ("paragraph", None), "ul": ("list", None), "ol": ("list", {"ordered": True}),
    "blockquote": ("quote", None), "figure": (None, None), "table": ("table", None), "img": ("image", None),
    "hr": ("separator", None), "pre": ("code", None),
}
_VOID = {"img", "hr", "br"}


class _TopLevel(HTMLParser):
    """Parte el HTML del cuerpo en elementos de primer nivel (posición en el texto original)."""

    def __init__(self, text: str):
        super().__init__(convert_charrefs=False)
        self.text, self.depth, self.start, self.tag, self.parts = text, 0, None, None, []
        self._lines = [0]
        for line in text.splitlines(keepends=True):
            self._lines.append(self._lines[-1] + len(line))

    def _pos(self) -> int:
        line, col = self.getpos()
        return self._lines[line - 1] + col

    def handle_starttag(self, tag, attrs):
        if self.depth == 0:
            self.start, self.tag = self._pos(), tag
        if tag in _VOID:
            if self.depth == 0:
                self.parts.append((tag, self.start, self._pos() + len(self.get_starttag_text() or "")))
            return
        self.depth += 1

    def handle_startendtag(self, tag, attrs):
        if self.depth == 0:
            self.parts.append((tag, self._pos(), self._pos() + len(self.get_starttag_text() or "")))

    def handle_endtag(self, tag):
        if tag in _VOID or self.depth == 0:
            return
        self.depth -= 1
        if self.depth == 0 and self.start is not None:
            end = self.text.find(">", self._pos()) + 1
            self.parts.append((self.tag, self.start, end))
            self.start = None


def a_gutenberg(contenido: str) -> str:
    """HTML «plano» (p. ej. exportado del editor por bloques de CWP) → bloques Gutenberg.

    Si el HTML ya trae comentarios ``<!-- wp:… -->`` se respeta tal cual. Lo que no tiene
    equivalente claro va como bloque HTML personalizado, para que el editor no lo rompa.
    """
    if not contenido or "<!-- wp:" in contenido:
        return contenido
    parser = _TopLevel(contenido)
    parser.feed(contenido)
    parser.close()
    bloques: list[str] = []
    for tag, ini, fin in parser.parts:
        trozo = contenido[ini:fin].strip()
        if not trozo:
            continue
        if re.fullmatch(r"h[1-6]", tag):
            nivel = int(tag[1])
            nombre, attrs = "heading", ({"level": nivel} if nivel != 2 else None)
        elif tag == "figure":
            nombre = "table" if "<table" in trozo.lower() else "image" if "<img" in trozo.lower() else "html"
            attrs = None
        else:
            nombre, attrs = _GUTENBERG_TAGS.get(tag, ("html", None))
        if tag == "img":
            trozo = f'<figure class="wp-block-image">{trozo}</figure>'
        elif tag == "table":
            trozo = f'<figure class="wp-block-table">{trozo}</figure>'
        abre = f"<!-- wp:{nombre}{' ' + json.dumps(attrs) if attrs else ''} -->"
        bloques.append(f"{abre}\n{trozo}\n<!-- /wp:{nombre} -->")
    return "\n\n".join(bloques) if bloques else contenido


def validar_html(contenido: str) -> list[str]:
    """Avisos de calidad del HTML del artículo (no bloquean)."""
    avisos = []
    if re.search(r"<h1[\s>]", contenido, re.IGNORECASE):
        avisos.append("el cuerpo no debe llevar <h1> (el título de la entrada ya lo es)")
    if not re.search(r"<h2[\s>]", contenido, re.IGNORECASE):
        avisos.append("sin subtítulos <h2>: estructura el artículo")
    for m in re.finditer(r"<a\s[^>]*href=\"([^\"]+)\"[^>]*>", contenido, re.IGNORECASE):
        tag = m.group(0)
        if re.search(r"/ir/|amzn\.to|amazon\.|awin1|tradeinn|booking\.com|getyourguide|civitatis|liveaboard", m.group(1), re.IGNORECASE) \
                and not re.search(r"rel=\"[^\"]*sponsored", tag, re.IGNORECASE):
            avisos.append(f"enlace de afiliado sin rel=\"sponsored\": {m.group(1)[:80]}")
    for m in re.finditer(r"<img\s[^>]*>", contenido, re.IGNORECASE):
        if not re.search(r"alt=\"[^\"]+\"", m.group(0), re.IGNORECASE):
            avisos.append("imagen sin texto alternativo (alt)")
            break
    palabras = len(texto_plano(contenido).split())
    if palabras < 800:
        avisos.append(f"artículo corto ({palabras} palabras); el estándar de pieza larga es ≥ 1.500")
    return avisos


def _guardar_html(pieza: str, titulo: str, contenido: str, post: dict[str, Any]) -> str:
    if not pieza:
        return ""
    doc = (f"<!doctype html>\n<html lang=\"es\">\n<head>\n<meta charset=\"utf-8\">\n<title>{html.escape(titulo)}</title>\n"
           f"<!-- WordPress id={post.get('id')} estado={post.get('status')} -->\n</head>\n<body>\n<h1>{html.escape(titulo)}</h1>\n"
           f"{contenido}\n</body>\n</html>\n")
    p = S.ruta_en_pieza(pieza, "articulo.html")
    p.write_text(doc, encoding="utf-8")
    S.actualizar_metadatos(pieza, {"wordpress": {"id": post.get("id"), "estado": post.get("status"), "url": post.get("link"),
                                                 "titulo": titulo, "slug": post.get("slug")}})
    return p.name


# ─────────────────────────── lectura ───────────────────────────


@mcp.tool(name="wp_estado")
@tenant_tool
def wp_estado() -> str:
    """Sitio, usuario conectado, modo de publicación (privado/público) y si el plugin Redirection está disponible."""
    try:
        info = W.call("GET", "/wp-json/")
        yo = W.call("GET", "/users/me", params={"context": "edit"})
        redir = "/redirection/v1" in (info.get("namespaces") or [])
        return _json({"ok": True, "sitio": info.get("name"), "url": info.get("url"), "usuario": yo.get("name"),
                      "roles": yo.get("roles"), "redirection_plugin": redir, "modo_publicacion": S.modo_publicacion()})
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


@mcp.tool(name="wp_buscar_entradas")
@tenant_tool
def wp_buscar_entradas(busqueda: str = "", estado: str = "any", categoria: str = "", max_resultados: int = 20) -> str:
    """Entradas del blog. estado: publish, future, draft, pending, private o any. Útil para evitar temas
    duplicados y para el enlazado interno."""
    try:
        params: dict[str, Any] = {"per_page": max(1, min(int(max_resultados or 20), 100)), "status": estado or "any",
                                  "context": "edit", "_fields": "id,status,date,title,slug,link,categories,tags,featured_media"}
        if busqueda:
            params["search"] = busqueda
        if categoria:
            params["categories"] = ",".join(str(i) for i in _ids_taxonomia(categoria, "categories"))
        posts = W.call("GET", "/posts", params=params)
        return _json({"ok": True, "total": len(posts), "entradas": [_resumen_entrada(p) for p in posts]})
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


@mcp.tool(name="wp_leer_entrada", meta={"ui": {"resourceUri": UI_ENTRADA}})
@tenant_tool
def wp_leer_entrada(id_entrada: int, incluir_html: bool = True) -> str:
    """Una entrada con su HTML (raw) y metadatos."""
    try:
        p = W.call("GET", f"/posts/{int(id_entrada)}", params={"context": "edit"})
        out = _resumen_entrada(p)
        out["extracto"] = (p.get("excerpt") or {}).get("raw")
        cuerpo = (p.get("content") or {}).get("raw") or ""
        out["palabras"] = len(texto_plano(cuerpo).split())
        if incluir_html:
            out["html"] = cuerpo
        return _json({"ok": True, "entrada": out})
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


@mcp.tool(name="wp_mesa_editorial", meta={"ui": {"resourceUri": UI_MESA}})
@tenant_tool
def wp_mesa_editorial(busqueda: str = "", max_resultados: int = 60) -> str:
    """Mesa editorial del blog: entradas agrupadas por estado (borrador, pendiente, programada,
    publicada, privada) con la pantalla para revisarlas y editarlas."""
    try:
        params: dict[str, Any] = {"per_page": max(1, min(int(max_resultados or 60), 100)), "status": ",".join(ESTADOS_MESA),
                                  "context": "edit", "orderby": "modified",
                                  "_fields": "id,status,date,modified,title,slug,link,categories,tags,featured_media"}
        if busqueda:
            params["search"] = busqueda
        posts = W.call("GET", "/posts", params=params)
        return _json(mesa_editorial(posts))
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


def mesa_editorial(posts: list[dict[str, Any]]) -> dict[str, Any]:
    columnas: dict[str, list[dict[str, Any]]] = {e: [] for e in ESTADOS_MESA}
    for p in posts:
        r = _resumen_entrada(p)
        r["modificada"] = p.get("modified")
        columnas.setdefault(r["estado"] or "draft", []).append(r)
    return {"ok": True, "total": len(posts), "modo_publicacion": S.modo_publicacion(), "columnas": columnas}


@mcp.resource(UI_MESA, name="wp_ui_mesa_editorial", description="Pantalla Mesa editorial", mime_type=MCP_APP_MIME)
def ui_mesa_editorial() -> str:
    return UI_HTML.read_text(encoding="utf-8")


@mcp.resource(UI_ENTRADA, name="wp_ui_entrada", description="Pantalla Entrada", mime_type=MCP_APP_MIME)
def ui_entrada() -> str:
    return UI_HTML.read_text(encoding="utf-8")


@mcp.tool(name="wp_taxonomias")
@tenant_tool
def wp_taxonomias() -> str:
    """Categorías y etiquetas más usadas del blog."""
    try:
        cats = W.call("GET", "/categories", params={"per_page": 100, "_fields": "id,name,slug,count,parent"})
        tags = W.call("GET", "/tags", params={"per_page": 100, "orderby": "count", "order": "desc", "_fields": "id,name,count"})
        return _json({"ok": True, "categorias": cats, "etiquetas": tags})
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


@mcp.tool(name="wp_comentarios")
@tenant_tool
def wp_comentarios(id_entrada: int = 0, estado: str = "approve", max_resultados: int = 30) -> str:
    """Comentarios del blog (estado: approve, hold, spam). Sin id, los más recientes."""
    try:
        params: dict[str, Any] = {"per_page": max(1, min(int(max_resultados or 30), 100)), "status": estado, "context": "edit"}
        if id_entrada:
            params["post"] = int(id_entrada)
        cs = W.call("GET", "/comments", params=params)
        return _json({"ok": True, "comentarios": [{"id": c["id"], "entrada": c["post"], "autor": c.get("author_name"),
                                                    "fecha": c.get("date"), "estado": c.get("status"), "padre": c.get("parent"),
                                                    "texto": texto_plano((c.get("content") or {}).get("rendered", ""))} for c in cs]})
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


# ─────────────────────────── copia local del blog ───────────────────────────

WP_ESTADOS = ("publish", "future", "draft", "pending", "private", "trash")
_sync_lock = threading.Lock()


def _blog_dir(crear: bool = True) -> Path:
    d = S.base_dir() / "blog"
    if crear:
        (d / "entradas").mkdir(parents=True, exist_ok=True)
    return d


def _entrada_local(p: dict[str, Any]) -> dict[str, Any]:
    out = _resumen_entrada(p)
    out["modificado"] = p.get("modified")
    out["palabras"] = len(texto_plano((p.get("content") or {}).get("raw") or (p.get("content") or {}).get("rendered", "")).split())
    return out


@mcp.tool(name="wp_sincronizar_blog")
@tenant_tool
def wp_sincronizar_blog() -> str:
    """Descarga TODAS las entradas del blog con su estado (publicadas, programadas, borradores,
    pendientes, privadas y papelera) a la copia local en blog/: un JSON por entrada en
    blog/entradas/<id>.json y el resumen en blog/indice.json. Quita de la copia lo que ya no
    exista en WordPress. Después se consulta sin llamar a la API con wp_copia_local."""
    try:
        with _sync_lock:
            d = _blog_dir()
            entradas_dir = d / "entradas"
            posts: list[dict[str, Any]] = []
            pagina = 1
            while True:
                try:
                    lote = W.call("GET", "/posts", params={
                        "per_page": 100, "page": pagina, "status": ",".join(WP_ESTADOS),
                        "context": "edit", "orderby": "id", "order": "asc"})
                except httpx.HTTPStatusError as exc:
                    if exc.response.status_code == 400 and pagina > 1:
                        break  # rest_post_invalid_page_number: no hay más páginas
                    raise
                if not lote:
                    break
                posts.extend(lote)
                if len(lote) < 100:
                    break
                pagina += 1
            vistos: set[int] = set()
            for p in posts:
                pid = int(p["id"])
                vistos.add(pid)
                (entradas_dir / f"{pid}.json").write_text(json.dumps(p, ensure_ascii=False, indent=2), encoding="utf-8")
            eliminadas = 0
            for f in entradas_dir.glob("*.json"):
                if f.stem.isdigit() and int(f.stem) not in vistos:
                    f.unlink()
                    eliminadas += 1
            por_estado: dict[str, int] = {}
            for p in posts:
                est = str(p.get("status") or "desconocido")
                por_estado[est] = por_estado.get(est, 0) + 1
            indice = {"sincronizado_en": S.ahora_utc().isoformat(), "total": len(posts),
                      "por_estado": por_estado, "entradas": [_entrada_local(p) for p in posts]}
            (d / "indice.json").write_text(json.dumps(indice, ensure_ascii=False, indent=2), encoding="utf-8")
            return _json({"ok": True, "total": len(posts), "por_estado": por_estado,
                          "eliminadas": eliminadas, "carpeta": "blog/"})
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


@mcp.tool(name="wp_copia_local")
@tenant_tool
def wp_copia_local(id_entrada: int = 0, estado: str = "", busqueda: str = "", max_resultados: int = 50,
                   incluir_html: bool = True) -> str:
    """Consulta la copia local del blog (blog/indice.json y blog/entradas/) SIN llamar a WordPress.
    Con id_entrada devuelve la entrada completa con su HTML; si no, el índice con fecha de la
    última sincronización, recuento por estado y entradas filtrables por estado y texto.
    Para refrescar la copia: wp_sincronizar_blog."""
    try:
        d = _blog_dir(crear=False)
        if int(id_entrada or 0):
            f = d / "entradas" / f"{int(id_entrada)}.json"
            if not f.exists():
                raise FileNotFoundError(f"La entrada {int(id_entrada)} no está en la copia local: "
                                        "sincroniza con wp_sincronizar_blog o usa wp_leer_entrada.")
            p = json.loads(f.read_text(encoding="utf-8"))
            out = _entrada_local(p)
            out["extracto"] = (p.get("excerpt") or {}).get("raw")
            if incluir_html:
                out["html"] = (p.get("content") or {}).get("raw") or ""
            return _json({"ok": True, "entrada": out, "copia_local": True})
        idx = d / "indice.json"
        if not idx.exists():
            return _json({"ok": False, "error": "Aún no hay copia local del blog: ejecuta wp_sincronizar_blog."})
        data = json.loads(idx.read_text(encoding="utf-8"))
        entradas = data.get("entradas") or []
        estados = {e.strip().lower() for e in (estado or "").split(",") if e.strip()}
        if estados:
            entradas = [e for e in entradas if str(e.get("estado") or "").lower() in estados]
        q = (busqueda or "").strip().lower()
        if q:
            entradas = [e for e in entradas if q in str(e.get("titulo") or "").lower() or q in str(e.get("slug") or "").lower()]
        return _json({"ok": True, "sincronizado_en": data.get("sincronizado_en"), "total": data.get("total"),
                      "por_estado": data.get("por_estado"), "coincidencias": len(entradas),
                      "entradas": entradas[: max(1, min(int(max_resultados or 50), 500))]})
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


# ─────────────────────────── escritura ───────────────────────────


@mcp.tool(name="wp_crear_borrador")
@tenant_tool
def wp_crear_borrador(pieza: str, titulo: str, html_contenido: str, extracto: str = "", slug: str = "",
                      categorias: str = "", etiquetas: str = "", imagen_destacada_id: int = 0,
                      bloques_gutenberg: bool = True) -> str:
    """Crea el artículo en BORRADOR (nunca publica) y guarda articulo.html en la carpeta de la pieza.
    html_contenido: cuerpo en HTML (h2/h3, p, ul, table, figure); sin <h1>. Los enlaces de afiliado
    llevan rel="sponsored noopener". extracto = meta descripción (≤ 155 caracteres).
    categorias/etiquetas: nombres separados por comas. Si la pieza ya tiene borrador, usa wp_actualizar_entrada.
    bloques_gutenberg (por defecto sí): convierte el HTML plano en bloques del editor de WordPress."""
    try:
        pieza = S.validar_pieza(pieza)
        if bloques_gutenberg:
            html_contenido = a_gutenberg(html_contenido)
        previo = (S.metadatos(pieza).get("wordpress") or {}).get("id")
        if previo:
            raise ValueError(f"La pieza {pieza} ya tiene la entrada {previo}: usa wp_actualizar_entrada.")
        body: dict[str, Any] = {"title": titulo, "content": html_contenido, "status": "draft"}
        if extracto:
            body["excerpt"] = extracto[:300]
        if slug:
            body["slug"] = slug
        if categorias:
            body["categories"] = _ids_taxonomia(categorias, "categories")
        if etiquetas:
            body["tags"] = _ids_taxonomia(etiquetas, "tags")
        if imagen_destacada_id:
            body["featured_media"] = int(imagen_destacada_id)
        post = W.call("POST", "/posts", json=body)
        fichero = _guardar_html(pieza, titulo, html_contenido, post)
        return _json({"ok": True, "id": post["id"], "estado": post["status"], "vista_previa": post.get("link"),
                      "fichero": fichero, "avisos": validar_html(html_contenido)})
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


@mcp.tool(name="wp_actualizar_entrada")
@tenant_tool
def wp_actualizar_entrada(id_entrada: int, pieza: str = "", titulo: str = "", html_contenido: str = "", extracto: str = "",
                          categorias: str = "", etiquetas: str = "", imagen_destacada_id: int = 0,
                          permitir_publicada: bool = False, bloques_gutenberg: bool = True) -> str:
    """Actualiza una entrada. Por defecto solo borradores, pendientes o programadas; para tocar una ya
    publicada (corregir un dato, cambiar un enlace roto) pasa permitir_publicada=true y deja constancia
    del motivo en el backlog. bloques_gutenberg (por defecto sí): el HTML plano se convierte en bloques;
    el que ya trae comentarios <!-- wp: --> se respeta."""
    try:
        if bloques_gutenberg and html_contenido:
            html_contenido = a_gutenberg(html_contenido)
        actual = W.call("GET", f"/posts/{int(id_entrada)}", params={"context": "edit"})
        if actual["status"] == "publish" and not permitir_publicada:
            raise PermissionError("La entrada ya está publicada: repite con permitir_publicada=true si la corrección está aprobada.")
        body: dict[str, Any] = {}
        if titulo:
            body["title"] = titulo
        if html_contenido:
            body["content"] = html_contenido
        if extracto:
            body["excerpt"] = extracto[:300]
        if categorias:
            body["categories"] = _ids_taxonomia(categorias, "categories")
        if etiquetas:
            body["tags"] = _ids_taxonomia(etiquetas, "tags")
        if imagen_destacada_id:
            body["featured_media"] = int(imagen_destacada_id)
        if not body:
            raise ValueError("Nada que actualizar.")
        post = W.call("POST", f"/posts/{int(id_entrada)}", json=body)
        fichero = ""
        if pieza:
            t = titulo or texto_plano((actual.get("title") or {}).get("raw") or (actual.get("title") or {}).get("rendered", ""))
            fichero = _guardar_html(pieza, t, html_contenido or (actual.get("content") or {}).get("raw", ""), post)
        return _json({"ok": True, "id": post["id"], "estado": post["status"], "url": post.get("link"), "fichero": fichero,
                      "avisos": validar_html(html_contenido) if html_contenido else []})
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


@mcp.tool(name="wp_subir_medio")
@tenant_tool
def wp_subir_medio(pieza: str, fichero: str, texto_alternativo: str, titulo: str = "") -> str:
    """Sube a la biblioteca de medios un fichero de la carpeta de la pieza (portada.jpg, central.jpg…).
    Devuelve id (para imagen_destacada_id) y URL pública. texto_alternativo describe la imagen."""
    try:
        p = S.resolver_fichero(pieza, fichero)
        m = W.subir_medio(p, titulo=titulo or p.stem, alt=texto_alternativo, pieza=S.validar_pieza(pieza))
        S.actualizar_metadatos(pieza, {"medios_wordpress": {p.name: m}})
        return _json({"ok": True, **m})
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


def insertar_figura(contenido: str, marcador: str, figura: str) -> str:
    if marcador not in contenido:
        raise ValueError(f"No encuentro el marcador {marcador} en la entrada: el redactor debe dejarlo donde va la imagen.")
    return contenido.replace(marcador, figura, 1)


@mcp.tool(name="wp_insertar_imagen")
@tenant_tool
def wp_insertar_imagen(id_entrada: int, pieza: str, id_medio: int, pie_de_foto: str, marcador: str = "<!-- IMAGEN_CENTRAL -->") -> str:
    """Sustituye en un borrador el marcador (por defecto <!-- IMAGEN_CENTRAL -->) por la imagen ya subida
    con wp_subir_medio (figure + img con alt + figcaption con el crédito o «Imagen generada con IA»).
    No toca el resto del texto. Actualiza también articulo.html."""
    try:
        actual = W.call("GET", f"/posts/{int(id_entrada)}", params={"context": "edit"})
        if actual["status"] == "publish":
            raise PermissionError("La entrada ya está publicada: usa wp_actualizar_entrada con permitir_publicada tras aprobación.")
        medio = W.call("GET", f"/media/{int(id_medio)}", params={"context": "edit"})
        alt = html.escape(medio.get("alt_text") or "")
        if not alt:
            raise ValueError("El medio no tiene texto alternativo: súbelo con wp_subir_medio(texto_alternativo=…).")
        fig = (f'<figure class="wp-block-image size-large"><img src="{medio["source_url"]}" alt="{alt}" '
               f'class="wp-image-{medio["id"]}"/><figcaption>{html.escape(pie_de_foto)}</figcaption></figure>')
        nuevo = insertar_figura((actual.get("content") or {}).get("raw", ""), marcador, fig)
        post = W.call("POST", f"/posts/{int(id_entrada)}", json={"content": nuevo})
        titulo = (actual.get("title") or {}).get("raw") or texto_plano((actual.get("title") or {}).get("rendered", ""))
        fichero = _guardar_html(S.validar_pieza(pieza), titulo, nuevo, post)
        return _json({"ok": True, "id": post["id"], "medio": medio["id"], "fichero": fichero})
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


@mcp.tool(name="wp_programar")
@tenant_tool
def wp_programar(id_entrada: int, pieza: str, fecha_hora: str) -> str:
    """Programa la publicación de una entrada en fecha_hora (ISO 8601, hora de Madrid si no lleva zona).
    Solo tras aprobación humana de la pieza (estado Revisado). En modo privado la entrada sigue en borrador
    y se informa de ello."""
    try:
        cuando = S.parse_fecha(fecha_hora)
        actual = W.call("GET", f"/posts/{int(id_entrada)}", params={"context": "edit"})
        if actual["status"] == "publish":
            raise ValueError("La entrada ya está publicada.")
        if not S.es_publico():
            S.registrar_publicacion(pieza, "wordpress", {"id": int(id_entrada), "estado": "borrador (modo privado)",
                                                          "programada_para": cuando.isoformat()})
            return _json({"ok": True, "id": int(id_entrada), "estado": "draft", "modo": "privado",
                          "aviso": "Modo privado: no se programa. Una persona debe activar SUBACUATICO_MODO_PUBLICACION=publico."})
        post = W.call("POST", f"/posts/{int(id_entrada)}", json={"status": "future", "date_gmt": cuando.strftime("%Y-%m-%dT%H:%M:%S")})
        S.registrar_publicacion(pieza, "wordpress", {"id": post["id"], "estado": post["status"], "url": post.get("link"),
                                                      "programada_para": cuando.isoformat()})
        return _json({"ok": True, "id": post["id"], "estado": post["status"], "fecha_gmt": post.get("date_gmt"), "url": post.get("link")})
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


@mcp.tool(name="wp_crear_redireccion")
@tenant_tool
def wp_crear_redireccion(origen: str, destino: str, titulo: str = "") -> str:
    """Enlace corto de afiliado /ir/<slug> → URL de afiliado (plugin Redirection, 307, sin indexar).
    origen: «/ir/mares-puck-pro» · destino: URL completa con el identificador de afiliado."""
    try:
        if not re.match(r"^/ir/[a-z0-9-]{3,80}$", origen):
            raise ValueError("origen debe ser /ir/<slug> (minúsculas, números y guiones).")
        if not destino.startswith("https://"):
            raise ValueError("destino debe ser una URL https.")
        existentes = W.call("GET", "/wp-json/redirection/v1/redirect", params={"filterBy[url]": origen, "per_page": 5})
        for it in existentes.get("items", []):
            if it.get("url") == origen:
                return _json({"ok": True, "ya_existia": True, "id": it.get("id"), "origen": origen, "destino": it.get("action_data", {}).get("url")})
        r = W.call("POST", "/wp-json/redirection/v1/redirect", json={
            "url": origen, "action_data": {"url": destino}, "action_type": "url", "action_code": 307,
            "match_type": "url", "group_id": int(os.getenv("WP_REDIRECTION_GROUP", "1")), "title": titulo or origen})
        return _json({"ok": True, "origen": f"{W.base()}{origen}", "destino": destino, "respuesta": r.get("items", r)[:1] if isinstance(r.get("items"), list) else r})
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


@mcp.tool(name="wp_responder_comentario")
@tenant_tool
def wp_responder_comentario(id_comentario: int, texto: str) -> str:
    """Responde a un comentario del blog como la cuenta de Subacuático (aprobado por una persona)."""
    try:
        padre = W.call("GET", f"/comments/{int(id_comentario)}")
        c = W.call("POST", "/comments", json={"post": padre["post"], "parent": int(id_comentario), "content": texto})
        return _json({"ok": True, "id": c["id"], "estado": c.get("status"), "url": c.get("link")})
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


# ─────────────────────────── histórico en la BD de contenidos ───────────────────────────


def _wp_departamento_ok() -> None:
    """El blog se configura por instalación (WP_URL): solo lo sincroniza el departamento al que pertenece."""
    from shared import tenant_ctx

    dueno = os.getenv("WP_DEPARTAMENTO", "").strip()
    dept = tenant_ctx.department_id() or ""
    if not dueno:
        raise RuntimeError("Falta WP_DEPARTAMENTO (id del departamento dueño del blog de WP_URL) en el .env: "
                           "sin él no se sabe a qué departamento pertenece el blog y no se sincroniza.")
    if dept != dueno:
        raise RuntimeError("El blog configurado (WP_URL) no pertenece a tu departamento; no se sincroniza.")


def _wp_paginas(path: str, params: dict[str, Any], progreso: Any, etiqueta: str) -> Any:
    pagina = 1
    while True:
        try:
            lote = W.call("GET", path, params={**params, "per_page": 100, "page": pagina})
        except Exception as exc:  # noqa: BLE001 — WordPress responde 400 al pasar de la última página
            if pagina > 1 and "400" in str(exc):
                return
            raise
        if not lote:
            return
        yield from lote
        progreso(f"{etiqueta}: página {pagina}")
        if len(lote) < 100:
            return
        pagina += 1


def _wp_recorrer(esc: Any, progreso: Any, desde: Any) -> dict[str, Any]:
    from shared.historico_sync import to_iso

    nombres: dict[str, dict[int, str]] = {}
    for tax in ("categories", "tags"):
        nombres[tax] = {t["id"]: t.get("name", "") for t in _wp_paginas(f"/{tax}", {"_fields": "id,name"}, progreso, tax)}
    params: dict[str, Any] = {"status": "any", "context": "edit", "orderby": "modified", "order": "desc",
                              "_fields": "id,status,date_gmt,modified_gmt,title,slug,link,categories,tags,excerpt,"
                                         "comment_status,featured_media,author"}
    if desde:
        params["modified_after"] = desde.strftime("%Y-%m-%dT%H:%M:%S")
    n = 0
    for p in _wp_paginas("/posts", params, progreso, "entradas"):
        titulo = texto_plano((p.get("title") or {}).get("rendered") or (p.get("title") or {}).get("raw", ""))
        extracto = texto_plano((p.get("excerpt") or {}).get("raw") or (p.get("excerpt") or {}).get("rendered", ""))
        estado = p.get("status")
        fecha = to_iso((p.get("date_gmt") or "") + "Z") if p.get("date_gmt") else None
        esc.publicacion({
            "id_externo": str(p["id"]), "tipo": "entrada", "titulo": titulo, "texto": extracto,
            "url": p.get("link") or "", "slug": p.get("slug") or "", "estado": estado,
            "publicado_en": fecha if estado == "publish" else None, "programado_en": fecha if estado == "future" else None,
            "modificado_en": to_iso((p.get("modified_gmt") or "") + "Z") if p.get("modified_gmt") else None,
            "etiquetas": [nombres["categories"].get(i, str(i)) for i in p.get("categories") or []]
                         + [f"#{nombres['tags'].get(i, str(i))}" for i in p.get("tags") or []],
            "datos": {"categorias_ids": p.get("categories"), "etiquetas_ids": p.get("tags"),
                      "comentarios": p.get("comment_status"), "imagen_destacada": p.get("featured_media")},
        })
        n += 1
    cparams: dict[str, Any] = {"context": "edit", "orderby": "date_gmt", "order": "desc"}
    if desde:
        cparams["after"] = desde.strftime("%Y-%m-%dT%H:%M:%S")
    for estado in ("approve", "hold"):
        for c in _wp_paginas("/comments", {**cparams, "status": estado}, progreso, f"comentarios {estado}"):
            esc.comentario({
                "id_externo": str(c["id"]), "publicacion_id": str(c.get("post") or ""),
                "padre": str(c["parent"]) if c.get("parent") else "", "autor": c.get("author_name") or "",
                "texto": texto_plano((c.get("content") or {}).get("raw") or (c.get("content") or {}).get("rendered", "")),
                "fecha": to_iso((c.get("date_gmt") or "") + "Z") if c.get("date_gmt") else None,
                "estado": c.get("status") or estado, "datos": {"autor_id": c.get("author"), "url": c.get("link")},
            })
    # Nº de comentarios por entrada (a partir de lo guardado).
    esc.ejecutar(lambda db: db.execute(
        "UPDATE hist_publicaciones SET comentarios_total=(SELECT count(*) FROM hist_comentarios c WHERE "
        "c.vertical=hist_publicaciones.vertical AND c.plataforma='wordpress' AND c.publicacion_id=hist_publicaciones.id_externo) "
        "WHERE vertical=? AND plataforma='wordpress'", (esc.vertical,)))
    return {"entradas_recorridas": n}


def _wp_autor() -> str:
    try:
        return W.call("GET", "/users/me", params={"context": "edit"}).get("name") or ""
    except Exception:  # noqa: BLE001
        return ""


@mcp.tool(name="wp_sincronizar_historico")
@tenant_tool
def wp_sincronizar_historico(completo: bool = False, esperar_segundos: int = 0) -> str:
    """Descarga a la BD de contenidos del departamento el histórico del blog: todas las entradas (publicadas,
    programadas, borradores, pendientes, privadas) con estado, fechas, categorías y etiquetas, y los comentarios
    (aprobados y pendientes) con si están respondidos. Casa cada entrada con su pieza del backlog.
    completo=true: lo recorre todo; si no, solo lo cambiado desde la última sincronización (la primera vez siempre
    es completa). Corre en segundo plano: consulta el avance con historico_estado (MCP-CONTENIDOS) o wp_trabajo."""
    try:
        from shared import historico_sync as HS

        _wp_departamento_ok()
        W.base()
        return HS.dumps(HS.lanzar("wordpress", bool(completo), _wp_recorrer, autor_cuenta=_wp_autor,
                                  esperar_segundos=int(esperar_segundos or 0)))
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


@mcp.tool(name="wp_trabajo")
@tenant_tool
def wp_trabajo(id_trabajo: str, esperar_segundos: int = 30) -> str:
    """Estado de un trabajo en segundo plano del blog (p. ej. la sincronización del histórico)."""
    try:
        return _json({"ok": True, **S.esperar_trabajo(id_trabajo, esperar_segundos)})
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


if __name__ == "__main__":
    mcp.run(transport="sse")
