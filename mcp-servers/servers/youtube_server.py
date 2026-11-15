#!/usr/bin/env python3
"""MCP YouTube · canal de Subacuático (vídeos largos y Shorts), comentarios y YouTube Analytics.

OAuth con el perfil «medios» (GOOGLE_PERFIL=medios → datos/google/token-medios.json):
``./cwp-mac.sh google-autorizar-medios``.

Las subidas son trabajos en segundo plano (un vídeo de 3 minutos tarda más que una llamada MCP):
``yt_subir_video`` devuelve un id de trabajo y ``yt_trabajo`` informa del estado.
Los vídeos se suben SIEMPRE privados; en modo público llevan ``publishAt`` (YouTube los publica
a esa hora). Se declaran el contenido sintético y la promoción pagada cuando corresponde.

Gobierno recomendado en CWP:
  read      yt_canal, yt_videos, yt_buscar, yt_analitica, yt_comentarios, yt_trabajo
  external  yt_subir_video, yt_actualizar_video, yt_subir_miniatura, yt_responder_comentario, yt_comentar
"""
from __future__ import annotations

import json
import os
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mcp.server.fastmcp import FastMCP
from shared import google_client as G
from shared import subacuatico as S
from shared.tenant_ctx import tenant_tool

mcp = FastMCP("YouTube", host=os.getenv("MCP_HOST", "0.0.0.0"), port=int(os.getenv("MCP_YOUTUBE_PORT", "8121")))

CATEGORIAS = {"viajes": "19", "deportes": "17", "educacion": "27", "ciencia": "28", "gente": "22", "ocio": "24"}


def _json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)


def _err(exc: Exception) -> str:
    if isinstance(exc, G.GoogleNoAutorizado) or "HttpError" in type(exc).__name__:
        return _json(G.error_payload(exc))
    return _json(S.error_payload(exc))


def _yt():
    return G.service("youtube", "v3")


def _canal_id() -> str:
    cid = os.getenv("YOUTUBE_CHANNEL_ID", "").strip()
    if cid:
        return cid
    items = _yt().channels().list(part="id", mine=True).execute().get("items", [])
    if not items:
        raise RuntimeError("La cuenta autorizada no tiene canal de YouTube.")
    return items[0]["id"]


def construir_cuerpo(titulo: str, descripcion: str, etiquetas: str, categoria: str, publicar_en: str,
                     contenido_sintetico: bool, promocion_pagada: bool, idioma: str = "es") -> tuple[dict[str, Any], list[str]]:
    """Cuerpo de videos.insert y avisos. Siempre privado; publishAt solo en modo público."""
    avisos: list[str] = []
    if len(titulo) > 100:
        raise ValueError(f"Título de {len(titulo)} caracteres: YouTube admite 100.")
    if len(descripcion.encode("utf-8")) > 5000:
        raise ValueError("Descripción de más de 5.000 bytes.")
    if "<" in titulo + descripcion or ">" in titulo + descripcion:
        raise ValueError("YouTube no admite «<» ni «>» en título o descripción.")
    tags = [t.strip() for t in (etiquetas or "").split(",") if t.strip()]
    if sum(len(t) + 2 for t in tags) > 500:
        raise ValueError("Las etiquetas superan 500 caracteres.")
    status: dict[str, Any] = {"privacyStatus": "private", "selfDeclaredMadeForKids": False,
                              "containsSyntheticMedia": bool(contenido_sintetico), "embeddable": True,
                              "license": "youtube"}
    if publicar_en:
        cuando = S.parse_fecha(publicar_en)
        if S.es_publico():
            status["publishAt"] = cuando.strftime("%Y-%m-%dT%H:%M:%S.000Z")
        else:
            avisos.append("Modo privado: el vídeo queda privado y sin fecha de publicación.")
    body: dict[str, Any] = {
        "snippet": {"title": titulo, "description": descripcion, "tags": tags,
                    "categoryId": CATEGORIAS.get((categoria or "").lower(), categoria or "19"),
                    "defaultLanguage": idioma, "defaultAudioLanguage": idioma},
        "status": status,
    }
    if promocion_pagada:
        body["paidProductPlacementDetails"] = {"hasPaidProductPlacement": True}
    return body, avisos


@mcp.tool(name="yt_canal")
@tenant_tool
def yt_canal() -> str:
    """Canal autorizado: nombre, suscriptores, vídeos y visualizaciones totales."""
    try:
        r = _yt().channels().list(part="snippet,statistics,contentDetails", mine=True).execute()
        c = (r.get("items") or [{}])[0]
        return _json({"ok": True, "id": c.get("id"), "nombre": (c.get("snippet") or {}).get("title"),
                      "estadisticas": c.get("statistics"), "modo_publicacion": S.modo_publicacion(),
                      "lista_subidas": ((c.get("contentDetails") or {}).get("relatedPlaylists") or {}).get("uploads")})
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


@mcp.tool(name="yt_videos")
@tenant_tool
def yt_videos(max_resultados: int = 25) -> str:
    """Últimos vídeos del canal (incluidos privados y programados) con estado y estadísticas."""
    try:
        c = _yt().channels().list(part="contentDetails", mine=True).execute()["items"][0]
        pl = c["contentDetails"]["relatedPlaylists"]["uploads"]
        items = _yt().playlistItems().list(part="contentDetails", playlistId=pl, maxResults=max(1, min(int(max_resultados or 25), 50))).execute()
        ids = [i["contentDetails"]["videoId"] for i in items.get("items", [])]
        if not ids:
            return _json({"ok": True, "videos": []})
        v = _yt().videos().list(part="snippet,statistics,status,contentDetails", id=",".join(ids)).execute()
        out = [{"id": x["id"], "titulo": x["snippet"]["title"], "publicado": x["snippet"].get("publishedAt"),
                "estado": x["status"].get("privacyStatus"), "publicar_en": x["status"].get("publishAt"),
                "duracion": x["contentDetails"].get("duration"), "estadisticas": x.get("statistics"),
                "url": f"https://youtu.be/{x['id']}"} for x in v.get("items", [])]
        return _json({"ok": True, "videos": out})
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


@mcp.tool(name="yt_buscar")
@tenant_tool
def yt_buscar(consulta: str, max_resultados: int = 15, orden: str = "viewCount", dias: int = 90, idioma: str = "es") -> str:
    """Investigación: vídeos de YouTube sobre un tema (otros canales), ordenados por visualizaciones en los
    últimos `dias`. orden: viewCount, relevance, date. Cuesta cuota (100 unidades): úsalo con mesura."""
    try:
        desde = (date.today() - timedelta(days=max(1, int(dias or 90)))).isoformat() + "T00:00:00Z"
        r = _yt().search().list(part="snippet", q=consulta, type="video", order=orden, publishedAfter=desde,
                                relevanceLanguage=idioma, maxResults=max(1, min(int(max_resultados or 15), 50))).execute()
        ids = [i["id"]["videoId"] for i in r.get("items", [])]
        stats = {}
        if ids:
            v = _yt().videos().list(part="statistics,contentDetails", id=",".join(ids)).execute()
            stats = {x["id"]: {**x.get("statistics", {}), "duracion": x["contentDetails"].get("duration")} for x in v.get("items", [])}
        out = [{"id": i["id"]["videoId"], "titulo": i["snippet"]["title"], "canal": i["snippet"]["channelTitle"],
                "publicado": i["snippet"]["publishedAt"], **stats.get(i["id"]["videoId"], {})} for i in r.get("items", [])]
        return _json({"ok": True, "consulta": consulta, "videos": out})
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


@mcp.tool(name="yt_analitica")
@tenant_tool
def yt_analitica(desde: str, hasta: str, video_ids: str = "", dimensiones: str = "video",
                 metricas: str = "views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,likes,comments,shares,subscribersGained",
                 max_filas: int = 50) -> str:
    """YouTube Analytics del canal. Fechas AAAA-MM-DD. dimensiones: video, day, insightTrafficSourceType,
    country… video_ids: ids separados por comas para filtrar."""
    try:
        q: dict[str, Any] = {"ids": "channel==MINE", "startDate": desde, "endDate": hasta, "metrics": metricas,
                             "dimensions": dimensiones, "maxResults": max(1, min(int(max_filas or 50), 200))}
        if dimensiones == "video":
            q["sort"] = "-views"
        if video_ids:
            q["filters"] = "video==" + ",".join(x.strip() for x in video_ids.split(",") if x.strip())
        r = G.service("youtubeAnalytics", "v2").reports().query(**q).execute()
        cols = [h["name"] for h in r.get("columnHeaders", [])]
        return _json({"ok": True, "columnas": cols, "filas": [dict(zip(cols, f)) for f in r.get("rows", [])]})
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


@mcp.tool(name="yt_comentarios")
@tenant_tool
def yt_comentarios(video_id: str = "", max_resultados: int = 30, solo_sin_responder: bool = True) -> str:
    """Comentarios recientes de un vídeo o de todo el canal."""
    try:
        params: dict[str, Any] = {"part": "snippet,replies", "maxResults": max(1, min(int(max_resultados or 30), 100)),
                                  "order": "time", "textFormat": "plainText"}
        if video_id:
            params["videoId"] = video_id
        else:
            params["allThreadsRelatedToChannelId"] = _canal_id()
        r = _yt().commentThreads().list(**params).execute()
        out = []
        for t in r.get("items", []):
            top = t["snippet"]["topLevelComment"]
            n_resp = t["snippet"].get("totalReplyCount", 0)
            if solo_sin_responder and n_resp:
                continue
            out.append({"id": top["id"], "video": t["snippet"].get("videoId"), "autor": top["snippet"].get("authorDisplayName"),
                        "fecha": top["snippet"].get("publishedAt"), "texto": top["snippet"].get("textDisplay"),
                        "me_gusta": top["snippet"].get("likeCount"), "respuestas": n_resp})
        return _json({"ok": True, "comentarios": out})
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


@mcp.tool(name="yt_trabajo")
@tenant_tool
def yt_trabajo(id_trabajo: str, esperar_segundos: int = 60) -> str:
    """Estado de una subida (espera hasta 100 s si sigue en curso)."""
    try:
        return _json({"ok": True, **S.esperar_trabajo(id_trabajo, esperar_segundos)})
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


@mcp.tool(name="yt_subir_video")
@tenant_tool
def yt_subir_video(pieza: str, fichero: str, titulo: str, descripcion: str, etiquetas: str = "", es_short: bool = False,
                   publicar_en: str = "", categoria: str = "viajes", miniatura: str = "",
                   contenido_sintetico: bool = True, promocion_pagada: bool = False) -> str:
    """Sube un vídeo de la carpeta de la pieza (video-youtube.mp4 o short.mp4) como PRIVADO y, en modo
    público, programado para publicar_en (ISO 8601). Los Shorts (≤ 3 min, vertical) llevan #Shorts en el
    título o la descripción. contenido_sintetico=true si hay imágenes o vídeo generados con IA realistas.
    promocion_pagada=true si hay patrocinio. La descripción debe incluir la divulgación de afiliación si
    lleva enlaces de afiliado. Devuelve un id de trabajo: consulta yt_trabajo."""
    try:
        pieza = S.validar_pieza(pieza)
        p = S.resolver_fichero(pieza, fichero)
        flags = S.flags_pieza(pieza)
        faltas = S.comprobar_divulgacion(descripcion, afiliacion=flags["afiliacion"] or "/ir/" in descripcion,
                                         patrocinio=flags["patrocinio"] or promocion_pagada, ia=False)
        if faltas:
            raise ValueError("Descripción rechazada: " + "; ".join(faltas))
        if es_short and "#shorts" not in (titulo + " " + descripcion).lower():
            descripcion = descripcion.rstrip() + "\n\n#Shorts"
        body, avisos = construir_cuerpo(titulo, descripcion, etiquetas, categoria, publicar_en,
                                        contenido_sintetico or flags["ia"], promocion_pagada or flags["patrocinio"])
        mini = S.resolver_fichero(pieza, miniatura) if miniatura else None

        def subir(progreso):
            from googleapiclient.http import MediaFileUpload

            media = MediaFileUpload(str(p), mimetype="video/mp4", chunksize=8 * 1024 * 1024, resumable=True)
            req = _yt().videos().insert(part="snippet,status" + (",paidProductPlacementDetails" if "paidProductPlacementDetails" in body else ""),
                                        body=body, media_body=media, notifySubscribers=True)
            resp = None
            while resp is None:
                status, resp = req.next_chunk()
                if status:
                    progreso(f"subiendo {int(status.progress() * 100)} %")
            vid = resp["id"]
            res = {"video_id": vid, "url": f"https://youtu.be/{vid}", "estado": resp["status"].get("privacyStatus"),
                   "publicar_en": resp["status"].get("publishAt"), "avisos": avisos}
            if mini:
                progreso("miniatura")
                try:
                    _yt().thumbnails().set(videoId=vid, media_body=MediaFileUpload(str(mini))).execute()
                    res["miniatura"] = "ok"
                except Exception as exc:  # noqa: BLE001
                    res["miniatura"] = f"error: {exc} (el canal debe estar verificado para miniaturas personalizadas)"
            S.registrar_publicacion(pieza, "youtube_short" if es_short else "youtube", res)
            return res

        t = S.lanzar_trabajo("yt", f"Subida de {p.name} ({pieza})", subir, pieza=pieza)
        return _json({"ok": True, "trabajo": t["id"], "estado": t["estado"], "avisos": avisos,
                      "siguiente": "yt_trabajo(id_trabajo) hasta estado=terminado"})
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


@mcp.tool(name="yt_actualizar_video")
@tenant_tool
def yt_actualizar_video(video_id: str, titulo: str = "", descripcion: str = "", etiquetas: str = "", publicar_en: str = "") -> str:
    """Cambia título, descripción, etiquetas o fecha de publicación de un vídeo propio."""
    try:
        v = _yt().videos().list(part="snippet,status", id=video_id).execute()["items"][0]
        sn, st = v["snippet"], v["status"]
        if titulo:
            sn["title"] = titulo
        if descripcion:
            sn["description"] = descripcion
        if etiquetas:
            sn["tags"] = [t.strip() for t in etiquetas.split(",") if t.strip()]
        if publicar_en:
            if not S.es_publico():
                raise PermissionError("Modo privado: no se programan publicaciones.")
            st["privacyStatus"] = "private"
            st["publishAt"] = S.parse_fecha(publicar_en).strftime("%Y-%m-%dT%H:%M:%S.000Z")
        body = {"id": video_id, "snippet": {k: sn[k] for k in ("title", "description", "tags", "categoryId", "defaultLanguage") if k in sn},
                "status": {k: st[k] for k in ("privacyStatus", "publishAt", "selfDeclaredMadeForKids", "containsSyntheticMedia") if k in st}}
        r = _yt().videos().update(part="snippet,status", body=body).execute()
        return _json({"ok": True, "id": r["id"], "estado": r["status"].get("privacyStatus"), "publicar_en": r["status"].get("publishAt")})
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


@mcp.tool(name="yt_subir_miniatura")
@tenant_tool
def yt_subir_miniatura(video_id: str, pieza: str, fichero: str = "miniatura-youtube.jpg") -> str:
    """Miniatura personalizada (1280×720, < 2 MB) desde la carpeta de la pieza."""
    try:
        from googleapiclient.http import MediaFileUpload

        p = S.resolver_fichero(pieza, fichero)
        if p.stat().st_size > 2 * 1024 * 1024:
            raise ValueError("La miniatura supera 2 MB.")
        _yt().thumbnails().set(videoId=video_id, media_body=MediaFileUpload(str(p))).execute()
        return _json({"ok": True, "video_id": video_id, "miniatura": p.name})
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


@mcp.tool(name="yt_responder_comentario")
@tenant_tool
def yt_responder_comentario(id_comentario: str, texto: str) -> str:
    """Responde a un comentario como el canal."""
    try:
        r = _yt().comments().insert(part="snippet", body={"snippet": {"parentId": id_comentario, "textOriginal": texto}}).execute()
        return _json({"ok": True, "id": r["id"]})
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


@mcp.tool(name="yt_comentar")
@tenant_tool
def yt_comentar(video_id: str, texto: str) -> str:
    """Comentario del canal en un vídeo propio (p. ej. enlaces y divulgación). Fijarlo se hace a mano en
    YouTube Studio (la API no lo permite)."""
    try:
        flags_texto = S.comprobar_divulgacion(texto, afiliacion="/ir/" in texto or "afil" in texto.lower(), patrocinio=False, ia=False)
        if flags_texto:
            raise ValueError("; ".join(flags_texto))
        r = _yt().commentThreads().insert(part="snippet", body={"snippet": {"videoId": video_id,
                                          "topLevelComment": {"snippet": {"textOriginal": texto}}}}).execute()
        return _json({"ok": True, "id": r["id"], "aviso": "Fíjalo en YouTube Studio si debe quedar arriba."})
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


# ─────────────────────────── histórico en la BD de contenidos ───────────────────────────


def _yt_recorrer(esc: Any, progreso: Any, desde: Any) -> dict[str, Any]:
    from datetime import UTC, datetime as _dt, timedelta as _td

    from shared import historico as H
    from shared import historico_sync as HS

    corte = min(desde, _dt.now(UTC) - _td(days=30)) if desde else None
    yt = _yt()
    canal = yt.channels().list(part="contentDetails,snippet", mine=True).execute()["items"][0]
    uploads = canal["contentDetails"]["relatedPlaylists"]["uploads"]
    token, n, parar = None, 0, False
    while not parar:
        pl = yt.playlistItems().list(part="contentDetails", playlistId=uploads, maxResults=50, pageToken=token).execute()
        ids = [i["contentDetails"]["videoId"] for i in pl.get("items", [])]
        if ids:
            vs = yt.videos().list(part="snippet,statistics,status,contentDetails", id=",".join(ids), maxResults=50).execute()
            for x in vs.get("items", []):
                sn, st, stats = x["snippet"], x.get("status") or {}, x.get("statistics") or {}
                fecha = HS.to_iso(sn.get("publishedAt"))
                if corte and fecha and _dt.fromisoformat(fecha) < corte and st.get("privacyStatus") == "public":
                    parar = True
                    continue
                privado = st.get("privacyStatus")
                programado = HS.to_iso(st.get("publishAt"))
                estado = "programada" if programado and privado != "public" else privado
                if st.get("uploadStatus") in ("failed", "rejected"):
                    estado = "error"
                dur = (x.get("contentDetails") or {}).get("duration") or ""
                es_short = "#shorts" in (sn.get("title", "") + sn.get("description", "")).lower()
                esc.publicacion({
                    "id_externo": x["id"], "tipo": "short" if es_short else "video", "titulo": sn.get("title") or "",
                    "texto": sn.get("description") or "", "url": f"https://youtu.be/{x['id']}", "estado": estado,
                    "publicado_en": fecha if privado == "public" else None, "programado_en": programado, "duracion": dur,
                    "etiquetas": (sn.get("tags") or []) + H.hashtags(sn.get("description") or ""),
                    "comentarios_total": int(stats["commentCount"]) if stats.get("commentCount") else None,
                    "metricas": {"vistas": _int(stats.get("viewCount")), "me_gusta": _int(stats.get("likeCount")),
                                 "comentarios": _int(stats.get("commentCount")), "favoritos": _int(stats.get("favoriteCount"))},
                    "datos": {"privacidad": privado, "subida": st.get("uploadStatus"), "rechazo": st.get("rejectionReason"),
                              "licencia": st.get("license"), "para_ninos": st.get("madeForKids"),
                              "miniatura": ((sn.get("thumbnails") or {}).get("high") or {}).get("url")},
                })
                n += 1
        token = pl.get("nextPageToken")
        progreso(f"vídeos: {n}")
        if not token:
            break
    # Comentarios del canal: de más reciente a más antiguo; en incremental hasta el corte.
    ctoken, nc = None, 0
    while True:
        r = yt.commentThreads().list(part="snippet,replies", allThreadsRelatedToChannelId=canal["id"], maxResults=100,
                                     order="time", textFormat="plainText", pageToken=ctoken).execute()
        fin = False
        for t in r.get("items", []):
            top = t["snippet"]["topLevelComment"]
            fecha = HS.to_iso(top["snippet"].get("publishedAt"))
            if corte and fecha and _dt.fromisoformat(fecha) < corte:
                fin = True
                break
            vid = t["snippet"].get("videoId") or ""
            esc.comentario({"id_externo": top["id"], "publicacion_id": vid, "autor": top["snippet"].get("authorDisplayName") or "",
                            "texto": top["snippet"].get("textDisplay") or "", "fecha": fecha,
                            "me_gusta": top["snippet"].get("likeCount"), "respuestas": t["snippet"].get("totalReplyCount", 0),
                            "datos": {"autor_canal": (top["snippet"].get("authorChannelId") or {}).get("value")}})
            for rep in (t.get("replies") or {}).get("comments", []):
                esc.comentario({"id_externo": rep["id"], "publicacion_id": vid, "padre": top["id"],
                                "autor": rep["snippet"].get("authorDisplayName") or "", "texto": rep["snippet"].get("textDisplay") or "",
                                "fecha": HS.to_iso(rep["snippet"].get("publishedAt")), "me_gusta": rep["snippet"].get("likeCount"),
                                "datos": {"autor_canal": (rep["snippet"].get("authorChannelId") or {}).get("value")}})
            nc += 1
        ctoken = r.get("nextPageToken")
        if fin or not ctoken:
            break
        progreso(f"comentarios: {nc}")
    return {"videos_recorridos": n, "hilos_comentarios": nc, "canal": canal["snippet"].get("title")}


def _int(v: Any) -> int | None:
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def _yt_autor() -> str:
    try:
        return _yt().channels().list(part="snippet", mine=True).execute()["items"][0]["snippet"]["title"]
    except Exception:  # noqa: BLE001
        return ""


@mcp.tool(name="yt_sincronizar_historico")
@tenant_tool
def yt_sincronizar_historico(completo: bool = False, esperar_segundos: int = 0) -> str:
    """Descarga a la BD de contenidos del departamento el histórico de YouTube: todos los vídeos y shorts (públicos,
    programados, privados, no listados y con error de subida) con título, descripción, etiquetas, fechas y métricas
    (vistas, me gusta, comentarios; foto diaria), y los comentarios del canal con sus respuestas.
    completo=true: lo recorre todo; si no, lo nuevo y lo de los últimos 30 días (la primera vez siempre es completa).
    Corre en segundo plano: consulta el avance con historico_estado (MCP-CONTENIDOS) o yt_trabajo."""
    try:
        from shared import historico_sync as HS

        return HS.dumps(HS.lanzar("youtube", bool(completo), _yt_recorrer, autor_cuenta=_yt_autor,
                                  esperar_segundos=int(esperar_segundos or 0)))
    except Exception as exc:  # noqa: BLE001
        return _err(exc)


if __name__ == "__main__":
    mcp.run(transport="sse")
