"""Conectores de Subacuático: helpers puros y llamadas con transportes HTTP simulados."""
from __future__ import annotations

import base64
import json
import shutil
import sys
from datetime import timedelta
from pathlib import Path

import httpx
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from servers import afiliados_server as AF
from servers import analitica_server as AN
from servers import investigacion_server as INV
from servers import media_server as MS
from servers import meta_server as META
from servers import tiktok_server as TT
from servers import wordpress_server as WP
from servers import youtube_server as YT
from shared import gemini as GM
from shared import montaje as MT
from shared import subacuatico as S
from shared import wp_client as W

PIEZA = "SUB-2026-0007"


@pytest.fixture(autouse=True)
def datos(tmp_path, monkeypatch):
    monkeypatch.setenv("SUBACUATICO_DIR", str(tmp_path))
    monkeypatch.setenv("SUBACUATICO_SIN_COLA", "1")
    monkeypatch.delenv("SUBACUATICO_MODO_PUBLICACION", raising=False)
    return tmp_path


# ─────────────────────────── núcleo ───────────────────────────


def test_pieza_y_rutas(datos):
    assert S.carpeta_pieza("sub-2026-0007").name == PIEZA
    with pytest.raises(ValueError):
        S.validar_pieza("SUB-26-7")
    with pytest.raises(ValueError):
        S.ruta_en_pieza(PIEZA, "../x.txt")
    with pytest.raises(ValueError):
        S.resolver_fichero(PIEZA, "/etc/passwd")
    (datos / "marca").mkdir()
    (datos / "marca" / "logo.png").write_bytes(b"x")
    assert S.resolver_fichero(PIEZA, "marca/logo.png").name == "logo.png"


def test_metadatos_mezcla(datos):
    S.actualizar_metadatos(PIEZA, {"wordpress": {"id": 1}, "ia": True})
    m = S.actualizar_metadatos(PIEZA, {"wordpress": {"estado": "draft"}})
    assert m["wordpress"] == {"id": 1, "estado": "draft"} and m["ia"] is True


def test_divulgacion():
    assert S.comprobar_divulgacion("Mi mejor ordenador", afiliacion=True, patrocinio=False, ia=False)
    assert not S.comprobar_divulgacion("Contiene enlaces de afiliado. Mi mejor ordenador", afiliacion=True, patrocinio=False, ia=False)
    faltas = S.comprobar_divulgacion("#publicidad hola", afiliacion=False, patrocinio=True, ia=True)
    assert len(faltas) == 1 and "IA" in faltas[0]
    assert not S.comprobar_divulgacion("Imágenes generadas con IA", afiliacion=False, patrocinio=False, ia=True)


def test_fechas():
    d = S.parse_fecha("2026-10-20T19:30")
    assert d.utcoffset() == timedelta(0) and d.hour == 17  # Madrid en octubre = UTC+2
    assert S.parse_fecha("2026-10-20T19:30:00Z").hour == 19


def test_cola_privado_retiene_y_publico_publica(datos, monkeypatch):
    hechos = []
    cola = S.Cola("prueba", lambda f: hechos.append(f["id"]) or {"url": "https://x"})
    r = cola.programar(PIEZA, S.ahora_utc() - timedelta(minutes=1), {"a": 1})
    assert r["estado"] == "retenida_modo_privado"
    assert cola.procesar() == [] and hechos == []
    monkeypatch.setenv("SUBACUATICO_MODO_PUBLICACION", "publico")
    assert cola.procesar() == []  # las retenidas no se liberan solas
    cola.reprogramar(r["id"], S.ahora_utc() - timedelta(seconds=5))
    res = cola.procesar()
    assert res[0]["ok"] and hechos == [r["id"]]
    assert cola.obtener(r["id"])["estado"] == "publicada"
    assert "prueba" in S.metadatos(PIEZA)["publicaciones"]


def test_trabajo_sincrono_y_error(datos):
    t = S.lanzar_trabajo("montaje", "x", lambda p: {"ok": 1}, sincrono=True)
    assert S.esperar_trabajo(t["id"])["estado"] == "terminado"
    t = S.lanzar_trabajo("montaje", "x", lambda p: 1 / 0, sincrono=True)
    assert S.esperar_trabajo(t["id"])["estado"] == "error"


# ─────────────────────────── WordPress ───────────────────────────


def _wp(monkeypatch, handler):
    monkeypatch.setenv("WP_URL", "https://www.subacuatico.com")
    monkeypatch.setenv("WP_USER", "cwp")
    monkeypatch.setenv("WP_APP_PASSWORD", "abcd efgh")
    W.set_transport(httpx.MockTransport(handler))


def test_wp_crear_borrador_guarda_html(datos, monkeypatch):
    enviados = []

    def h(req: httpx.Request):
        if req.method == "POST" and req.url.path.endswith("/posts"):
            body = json.loads(req.content)
            enviados.append(body)
            return httpx.Response(201, json={"id": 55, "status": body["status"], "link": "https://www.subacuatico.com/?p=55", "slug": "x"})
        return httpx.Response(404, json={})

    _wp(monkeypatch, h)
    cuerpo = "<h2>Qué mirar</h2><p>" + "palabra " * 900 + '</p><p><a href="https://www.subacuatico.com/ir/x-web">X</a></p>'
    out = json.loads(WP.wp_crear_borrador(PIEZA, "Mejores ordenadores", cuerpo, "Meta"))
    assert out["ok"] and out["estado"] == "draft" and enviados[0]["status"] == "draft"
    assert any("sponsored" in a for a in out["avisos"])
    assert "<h1>Mejores ordenadores</h1>" in (S.carpeta_pieza(PIEZA) / "articulo.html").read_text()
    assert S.metadatos(PIEZA)["wordpress"]["id"] == 55
    out = json.loads(WP.wp_crear_borrador(PIEZA, "Otra", cuerpo))
    assert not out["ok"] and "wp_actualizar_entrada" in out["error"]
    W.set_transport(None)


def test_wp_programar_respeta_modo_privado(datos, monkeypatch):
    llamadas = []

    def h(req):
        llamadas.append((req.method, req.url.path))
        return httpx.Response(200, json={"id": 55, "status": "draft"} if req.method == "GET" else {"id": 55, "status": "future", "date_gmt": "x"})

    _wp(monkeypatch, h)
    out = json.loads(WP.wp_programar(55, PIEZA, "2026-10-20T19:30"))
    assert out["modo"] == "privado" and all(m == "GET" for m, _ in llamadas)
    monkeypatch.setenv("SUBACUATICO_MODO_PUBLICACION", "publico")
    out = json.loads(WP.wp_programar(55, PIEZA, "2026-10-20T19:30"))
    assert out["estado"] == "future"
    W.set_transport(None)


def _post(pid: int, estado: str = "publish", titulo: str = "Entrada") -> dict:
    return {"id": pid, "status": estado, "date": "2026-01-01T10:00:00", "modified": "2026-01-02T10:00:00",
            "title": {"rendered": f"{titulo} {pid}", "raw": f"{titulo} {pid}"}, "slug": f"entrada-{pid}",
            "link": f"https://www.subacuatico.com/entrada-{pid}", "categories": [1], "tags": [2],
            "featured_media": 9, "excerpt": {"raw": "resumen"}, "content": {"raw": f"<p>cuerpo {pid}</p>"}}


def test_wp_sincronizar_blog_y_copia_local(datos, monkeypatch):
    def h(req: httpx.Request):
        assert req.url.path.endswith("/posts")
        return httpx.Response(200, json=[_post(1), _post(2, "draft", "Borrador"), _post(3, "trash")])

    _wp(monkeypatch, h)
    out = json.loads(WP.wp_sincronizar_blog())
    assert out["ok"] and out["total"] == 3 and out["por_estado"] == {"publish": 1, "draft": 1, "trash": 1}
    blog = datos / "blog"
    assert (blog / "indice.json").exists() and (blog / "entradas" / "1.json").exists()

    W.set_transport(httpx.MockTransport(lambda r: httpx.Response(500)))  # la copia no llama a WP
    loc = json.loads(WP.wp_copia_local(id_entrada=2))
    assert loc["ok"] and loc["entrada"]["estado"] == "draft" and loc["entrada"]["html"] == "<p>cuerpo 2</p>"
    lista = json.loads(WP.wp_copia_local(estado="draft"))
    assert [e["id"] for e in lista["entradas"]] == [2] and lista["por_estado"]["trash"] == 1
    assert json.loads(WP.wp_copia_local(busqueda="borrador"))["coincidencias"] == 1
    assert not json.loads(WP.wp_copia_local(id_entrada=99))["ok"]

    # segunda sincronización con una entrada menos → la copia la elimina
    W.set_transport(httpx.MockTransport(lambda r: httpx.Response(200, json=[_post(1), _post(2, "draft", "Borrador")])))
    out = json.loads(WP.wp_sincronizar_blog())
    assert out["eliminadas"] == 1 and not (blog / "entradas" / "3.json").exists()
    W.set_transport(None)


def test_wp_sincronizar_blog_pagina(datos, monkeypatch):
    def h(req: httpx.Request):
        pagina = int(dict(req.url.params).get("page", "1"))
        if pagina == 1:
            return httpx.Response(200, json=[_post(i) for i in range(1, 101)])
        return httpx.Response(400, json={"code": "rest_post_invalid_page_number"})

    _wp(monkeypatch, h)
    out = json.loads(WP.wp_sincronizar_blog())
    assert out["ok"] and out["total"] == 100 and out["por_estado"] == {"publish": 100}
    W.set_transport(None)


def test_wp_copia_local_sin_sincronizar(datos):
    out = json.loads(WP.wp_copia_local())
    assert not out["ok"] and "wp_sincronizar_blog" in out["error"]


def test_wp_sin_configurar():
    W.set_transport(None)
    out = json.loads(WP.wp_estado())
    assert out["ok"] is False and out["requiere"] == "configurar_wordpress"


def test_validar_html():
    av = WP.validar_html("<h1>x</h1><img src='a'>")
    assert any("h1" in a for a in av) and any("h2" in a for a in av)


# ─────────────────────────── YouTube, Instagram, TikTok ───────────────────────────


def test_youtube_cuerpo(monkeypatch):
    body, avisos = YT.construir_cuerpo("Título", "Desc", "buceo, mar rojo", "viajes", "2026-10-20T19:30", True, True)
    assert body["status"]["privacyStatus"] == "private" and "publishAt" not in body["status"] and avisos
    assert body["status"]["containsSyntheticMedia"] is True and body["paidProductPlacementDetails"]["hasPaidProductPlacement"]
    monkeypatch.setenv("SUBACUATICO_MODO_PUBLICACION", "publico")
    body, _ = YT.construir_cuerpo("T", "D", "", "viajes", "2026-10-20T19:30", False, False)
    assert body["status"]["publishAt"] == "2026-10-20T17:30:00.000Z" and body["snippet"]["categoryId"] == "19"
    with pytest.raises(ValueError):
        YT.construir_cuerpo("x" * 101, "", "", "", "", False, False)
    with pytest.raises(ValueError):
        YT.construir_cuerpo("a <b>", "", "", "", "", False, False)


def test_youtube_rechaza_descripcion_sin_divulgacion(datos):
    (S.carpeta_pieza(PIEZA) / "video-youtube.mp4").write_bytes(b"0")
    S.actualizar_metadatos(PIEZA, {"afiliacion": True})
    out = json.loads(YT.yt_subir_video(PIEZA, "video-youtube.mp4", "Título", "Compra aquí https://www.subacuatico.com/ir/x"))
    assert not out["ok"] and "divulgación" in out["error"]


def test_instagram_programa_en_cola(datos, monkeypatch):
    S.guardar_cred("instagram", {"access_token": "t", "ig_user_id": "1", "expira": (S.ahora_utc() + timedelta(days=50)).isoformat()})
    S.actualizar_metadatos(PIEZA, {"afiliacion": True, "ia": True, "medios_wordpress": {"short.mp4": {"url": "https://cdn/short.mp4"}}})
    (S.carpeta_pieza(PIEZA) / "short.mp4").write_bytes(b"0")
    out = json.loads(META.ig_programar(PIEZA, "REELS", "short.mp4", "Hola", "2030-01-01T10:00"))
    assert not out["ok"] and "afiliación" in out["error"]
    texto = "Contiene enlaces de afiliado (link en la bio). Imágenes generadas con IA. #buceo"
    out = json.loads(META.ig_programar(PIEZA, "REELS", "short.mp4", texto, "2030-01-01T10:00"))
    assert out["ok"] and out["estado"] == "retenida_modo_privado"
    cola = json.loads(META.ig_cola())["cola"]
    assert cola[0]["datos"]["urls"] == ["https://cdn/short.mp4"]


def test_instagram_publicar_flujo(datos, monkeypatch):
    S.guardar_cred("instagram", {"access_token": "t", "ig_user_id": "17", "expira": (S.ahora_utc() + timedelta(days=50)).isoformat()})
    pasos = []

    def h(req):
        pasos.append((req.method, req.url.path))
        p = req.url.path
        if p.endswith("/17/media"):
            return httpx.Response(200, json={"id": "c1"})
        if p.endswith("/c1"):
            return httpx.Response(200, json={"status_code": "FINISHED"})
        if p.endswith("/media_publish"):
            return httpx.Response(200, json={"id": "m1"})
        return httpx.Response(200, json={"permalink": "https://instagram.com/p/x", "timestamp": "t"})

    monkeypatch.setattr(META, "_TRANSPORT", httpx.MockTransport(h))
    res = META.publicar({"tipo": "IMAGE", "urls": ["https://cdn/a.jpg"], "texto": "x"})
    assert res["media_id"] == "m1" and res["url"].startswith("https://instagram.com")
    assert [m for m, _ in pasos] == ["POST", "GET", "POST", "GET"]


def test_tiktok_trozos():
    assert TT.plan_trozos(20 * 1024 * 1024) == [(0, 20 * 1024 * 1024 - 1)]
    t = 100 * 1024 * 1024 + 5
    r = TT.plan_trozos(t)
    assert r[0] == (0, TT.CHUNK - 1) and r[-1][1] == t - 1 and len(r) == 10


def test_tiktok_programar(datos):
    (S.carpeta_pieza(PIEZA) / "short.mp4").write_bytes(b"0")
    out = json.loads(TT.tt_programar(PIEZA, "Tiburón ballena #buceo", "2030-01-01T10:00"))
    assert out["ok"] and out["estado"] == "retenida_modo_privado"


# ─────────────────────────── afiliados ───────────────────────────


def _activar(datos, **cambios):
    progs = AF.programas()
    for pid, c in cambios.items():
        progs[pid].update(c)
    import yaml

    (datos / "afiliados" / "programas.yaml").write_text(yaml.safe_dump(progs, allow_unicode=True))


def test_afiliados_enlaces(datos):
    assert AF.subid(PIEZA, "youtube") == "sub-2026-0007-yt"
    with pytest.raises(ValueError):
        AF.subid(PIEZA, "fax")
    out = json.loads(AF.af_generar_enlace("amazon_es", PIEZA, "blog", "https://www.amazon.es/dp/B0TEST"))
    assert not out["ok"] and "activo" in out["error"]
    _activar(datos, amazon_es={"activo": True, "parametros": {"tag": "subacuatico-21"},
                               "etiquetas_por_canal": {"yt": "subacuaticoyt-21"}},
             awin_tradeinn={"activo": True, "parametros": {"awinmid": "123", "awinaffid": "456"}})
    out = json.loads(AF.af_generar_enlace("amazon_es", PIEZA, "youtube", "https://www.amazon.es/dp/B0TEST?th=1", nombre_corto="Ordenador X"))
    assert out["ok"] and "tag=subacuaticoyt-21" in out["url_afiliado"] and out["ruta_redireccion"] is None
    out = json.loads(AF.af_generar_enlace("awin_tradeinn", PIEZA, "blog", "https://www.tradeinn.com/diveinn/es/mares-puck/1"))
    assert out["ruta_redireccion"].startswith("/ir/") and "clickref=sub-2026-0007-web" in out["url_afiliado"]
    assert "ued=https%3A%2F%2Fwww.tradeinn.com" in out["url_afiliado"]
    out = json.loads(AF.af_generar_enlace("awin_tradeinn", PIEZA, "blog", "https://www.otro.com/x"))
    assert not out["ok"]
    assert S.metadatos(PIEZA)["afiliacion"] is True
    assert len(json.loads(AF.af_enlaces(pieza=PIEZA))["enlaces"]) == 2


def test_afiliados_informe_csv(datos):
    csv = ("Informe de comisiones\n"
           "Date;Clickref;Sale Amount;Commission;Status\n"
           "2026-10-01;sub-2026-0007-web;120,50;6,03;approved\n"
           "2026-10-02;sub-2026-0007-yt;1.200,00;60,00;pending\n"
           "2026-10-03;;10;0,5;approved\n")
    (datos / "afiliados" / "informes").mkdir(parents=True, exist_ok=True)
    (datos / "afiliados" / "informes" / "awin.csv").write_text(csv)
    AF.programas()
    out = json.loads(AF.af_importar_ingresos("awin.csv", "awin_tradeinn"))
    assert out["filas"] == 3 and out["importadas"] == 3 and out["sin_atribuir"] == 1 and out["comision_total"] == 66.53
    assert json.loads(AF.af_importar_ingresos("awin.csv", "awin_tradeinn"))["importadas"] == 0
    inf = json.loads(AF.af_informe("2026-01-01", "2026-12-31", "canal"))
    assert {f["grupo"]: f["comision"] for f in inf["filas"]}["yt"] == 60.0


def test_afiliados_divulgacion():
    out = json.loads(AF.af_divulgacion("instagram", "amazon_es", "Mares", True))
    assert out["textos"][0].startswith("Publicidad") and "primera línea" in out["ubicacion"]
    assert any("Afiliado de Amazon" in t for t in out["textos"]) and any("IA" in t for t in out["textos"])


def test_afiliados_verificar(datos, monkeypatch):
    _activar(datos, booking={"activo": True, "parametros": {"aid": "999"}})
    json.loads(AF.af_generar_enlace("booking", PIEZA, "blog", "https://www.booking.com/hotel/eg/x.html"))

    def h(req):
        return httpx.Response(404)

    monkeypatch.setattr(AF, "_TRANSPORT", httpx.MockTransport(h))
    out = json.loads(AF.af_verificar_enlaces())
    assert out["problemas"][0]["estado"] == "roto"


# ─────────────────────────── analítica e investigación ───────────────────────────


def test_analitica_helpers():
    d, h = AN.fechas("7d", "ayer")
    assert d < h
    filas = AN.filas_ga4({"dimensionHeaders": [{"name": "pagePath"}], "metricHeaders": [{"name": "screenPageViews"}, {"name": "engagementRate"}],
                          "rows": [{"dimensionValues": [{"value": "/a"}], "metricValues": [{"value": "10"}, {"value": "0.5"}]}]})
    assert filas == [{"pagePath": "/a", "screenPageViews": 10, "engagementRate": 0.5}]
    ops = AN.oportunidades([{"query": "a", "impresiones": 500, "posicion": 8.0, "ctr": 1.0},
                            {"query": "b", "impresiones": 500, "posicion": 2.0, "ctr": 1.0},
                            {"query": "c", "impresiones": 10, "posicion": 8.0, "ctr": 1.0}])
    assert [o["query"] for o in ops] == ["a", "b"]


def test_investigacion_feed_y_texto():
    rss = """<?xml version="1.0"?><rss xmlns:content="http://purl.org/rss/1.0/modules/content/"><channel>
    <item><title>Manta &amp; tiburones</title><link>https://x/1</link><pubDate>Mon, 12 Oct 2026 10:00:00 GMT</pubDate>
    <description><![CDATA[<p>Hola</p>]]></description></item></channel></rss>"""
    it = INV.parse_feed(rss, "x")[0]
    assert it["titulo"] == "Manta & tiburones" and it["fecha"] == "2026-10-12" and it["resumen"] == "Hola"
    atom = """<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>A</title><link href="https://y/2"/><updated>2026-10-01T00:00:00Z</updated></entry></feed>"""
    assert INV.parse_feed(atom, "y")[0]["url"] == "https://y/2"
    t, txt = INV.extraer_texto("<html><title>T</title><script>x</script><p>Uno</p><p>Dos</p></html>")
    assert t == "T" and "Uno" in txt and "x" not in txt


# ─────────────────────────── Gemini y montaje ───────────────────────────


def test_gemini_buscar_medios_y_texto():
    png = base64.b64encode(b"\x89PNG" + b"0" * 100).decode()
    resp = {"steps": [{"type": "model_output", "content": [{"type": "image", "mime_type": "image/png", "data": png}]}]}
    assert next(GM.buscar_medios(resp, "image/"))[0] == "image/png"
    resp2 = {"candidates": [{"content": {"parts": [{"inlineData": {"mimeType": "audio/L16;rate=24000", "data": png}}]}}]}
    assert next(GM.buscar_medios(resp2, "audio/"))[0].startswith("audio/")
    trozos = GM.trocear_texto(("Frase larga de prueba. " * 100 + "\n") * 3, 500)
    assert all(len(t) <= 500 for t in trozos) and len(trozos) > 3
    pcm, rate = GM.wav_pcm(GM.pcm_a_wav(b"\x00\x01" * 100))
    assert rate == 24000 and len(pcm) == 200


def test_media_generar_imagen_con_gemini_simulado(datos, monkeypatch):
    from io import BytesIO

    from PIL import Image

    buf = BytesIO()
    Image.new("RGB", (64, 36), (0, 80, 120)).save(buf, "PNG")
    monkeypatch.setattr(GM, "generar_imagen", lambda prompt, aspecto, refs: ("image/png", buf.getvalue()))
    out = json.loads(MS.media_generar_imagen(PIEZA, "portada-base.jpg", "Manta ray in Red Sea"))
    assert out["ok"] and (S.carpeta_pieza(PIEZA) / "portada-base.jpg").exists()
    ia = json.loads((S.carpeta_pieza(PIEZA) / "ia.json").read_text())
    assert "buoyancy" in ia[0]["prompt"] and S.metadatos(PIEZA)["ia"] is True


def test_pieza_textos(datos):
    assert json.loads(MS.pieza_guardar_texto(PIEZA, "guion.md", "# Guion"))["ok"]
    assert not json.loads(MS.pieza_guardar_texto(PIEZA, "metadatos.json", "{}"))["ok"]
    assert not json.loads(MS.pieza_guardar_texto(PIEZA, "x.json", "{no"))["ok"]
    MS.pieza_guardar_texto(PIEZA, "metadatos-extra.json", json.dumps({"patrocinio": True}))
    assert S.metadatos(PIEZA)["patrocinio"] is True
    assert json.loads(MS.pieza_leer_texto(PIEZA, "guion.md"))["contenido"] == "# Guion"
    assert [f["nombre"] for f in json.loads(MS.pieza_listar(PIEZA))["ficheros"]] == ["guion.md", "metadatos-extra.json", "metadatos.json"]


def test_componer_imagen(datos):
    from PIL import Image

    base = S.carpeta_pieza(PIEZA) / "base.jpg"
    Image.new("RGB", (2000, 1500), (10, 90, 130)).save(base)
    out = json.loads(MS.media_componer_imagen(PIEZA, "miniatura-youtube.jpg", "youtube", "base.jpg",
                                              "Los 5 mejores ordenadores", "TOP 5", True))
    assert out["ok"] and out["ancho"] == 1280 and out["alto"] == 720 and out["bytes"] < 2 * 1024 * 1024
    out = json.loads(MS.media_componer_imagen(PIEZA, "portada-short.jpg", "short", "", "Tiburón ballena"))
    assert out["alto"] == 1920


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="sin ffmpeg")
def test_montar_video_real(datos):
    from PIL import Image

    d = S.carpeta_pieza(PIEZA)
    Image.new("RGB", (800, 600), (10, 90, 130)).save(d / "a.jpg")
    voz = GM.pcm_a_wav(b"\x00\x00" * 24000 * 3)
    (d / "voz.wav").write_bytes(voz)
    escenas = [{"visual": "a.jpg", "texto": "Tiburón ballena", "duracion": 1.5, "titulo": True},
               {"visual": "color:#0a4f70", "texto": "Respeta 3 metros de distancia", "duracion": 1.5}]
    res = MT.montar_video(escenas, lambda r: S.resolver_fichero(PIEZA, r), d / "short.mp4", "short",
                          locucion=d / "voz.wav", rotulo_ia=True)
    assert res["ancho"] == 1080 and res["alto"] == 1920 and 3.5 <= res["duracion_s"] <= 5.0
    info = MT.info(d / "short.mp4")
    assert {s["codec_type"] for s in info["streams"]} == {"video", "audio"}


def test_wp_insertar_figura():
    assert WP.insertar_figura("<p>a</p><!-- IMAGEN_CENTRAL --><p>b</p>", "<!-- IMAGEN_CENTRAL -->", "<figure/>") == "<p>a</p><figure/><p>b</p>"
    with pytest.raises(ValueError):
        WP.insertar_figura("<p>a</p>", "<!-- IMAGEN_CENTRAL -->", "x")
