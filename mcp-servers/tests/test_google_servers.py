"""MCP de Google: helpers puros y llamadas con un cliente de Google simulado."""
from __future__ import annotations

import base64
import json
import sys
from pathlib import Path
from unittest.mock import MagicMock

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from shared import google_client as G  # noqa: E402
from servers import docs_server as DS  # noqa: E402
from servers import gmail_server as GM  # noqa: E402
from servers import sheets_server as SS  # noqa: E402


@pytest.fixture(autouse=True)
def auth_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("GOOGLE_AUTH_DIR", str(tmp_path))
    return tmp_path


def test_sin_token_da_error_legible():
    out = json.loads(SS.sheets_consultar("X" * 30, "Comunidades"))
    assert out["ok"] is False and out["requiere"] == "autorizacion_google" and "google-autorizar" in out["error"]


def test_resolve_id_alias_url_id(auth_dir):
    G.save_recursos({"registro": "A" * 30, "plantilla:acta": "B" * 30})
    assert G.resolve_id("registro") == "A" * 30
    assert G.resolve_id("acta", tipo="plantilla") == "B" * 30
    assert G.resolve_id("https://docs.google.com/document/d/" + "C" * 30 + "/edit") == "C" * 30
    assert G.resolve_id("D" * 25) == "D" * 25
    with pytest.raises(ValueError, match="registro"):
        G.resolve_id("no-existe")


def test_gmail_extract_body_prefiere_texto_y_lista_adjuntos():
    enc = lambda s: base64.urlsafe_b64encode(s.encode()).decode()  # noqa: E731
    payload = {"mimeType": "multipart/mixed", "parts": [
        {"mimeType": "multipart/alternative", "parts": [
            {"mimeType": "text/plain", "body": {"data": enc("Hola, hay una fuga")}},
            {"mimeType": "text/html", "body": {"data": enc("<p>Hola</p>")}}]},
        {"mimeType": "application/pdf", "filename": "parte.pdf", "body": {"attachmentId": "att1", "size": 10}}]}
    texto, adj = GM.extract_body(payload)
    assert texto == "Hola, hay una fuga"
    assert adj == [{"adjunto_id": "att1", "nombre": "parte.pdf", "tipo": "application/pdf", "bytes": 10}]


def test_gmail_build_message_y_borrador(monkeypatch):
    msg = GM.build_message("Ana <ana@example.com>; luis@example.com", "Asunto", "Cuerpo", cc="p@example.com")
    assert msg["To"] == "ana@example.com, luis@example.com" and msg["Cc"] == "p@example.com"
    with pytest.raises(ValueError):
        GM.build_message("sin-arroba", "a", "b")
    svc = MagicMock()
    svc.users().drafts().create().execute.return_value = {"id": "d1", "message": {"threadId": "t1"}}
    monkeypatch.setattr(G, "service", lambda *a, **k: svc)
    out = json.loads(GM.gmail_crear_borrador("ana@example.com", "Hola", "Texto"))
    assert out["ok"] and out["borrador_id"] == "d1" and "No se ha enviado" in out["aviso"]


def test_gmail_etiquetar_no_permite_papelera(monkeypatch):
    svc = MagicMock()
    svc.users().labels().list().execute.return_value = {"labels": [{"id": "TRASH", "name": "TRASH"}]}
    monkeypatch.setattr(G, "service", lambda *a, **k: svc)
    out = json.loads(GM.gmail_etiquetar("m1", anadir="TRASH"))
    assert out["ok"] is False


def test_sheets_helpers():
    header, recs = SS.rows_to_records([["ID", "Estado", "Comunidad"], ["INC-1", "Abierta", "CP-001"], [], ["INC-2", "Cerrada"]])
    assert header == ["ID", "Estado", "Comunidad"]
    assert recs[0] == {"_fila": 2, "ID": "INC-1", "Estado": "Abierta", "Comunidad": "CP-001"}
    assert recs[1]["_fila"] == 4 and recs[1]["Comunidad"] == ""
    assert SS.match_record(recs[0], {"estado": "ABIERTA"}) and SS.match_record(recs[0], {"Comunidad": "~cp-0"})
    assert not SS.match_record(recs[0], {"Nope": "x"})
    fila, unk = SS.row_from_dict(["ID", "Descripción"], {"descripcion": "Fuga", "ID": "INC-3", "Otra": 1})
    assert fila == ["INC-3", "Fuga"] and unk == ["Otra"]
    assert SS.col_letter(0) == "A" and SS.col_letter(26) == "AA" and SS.quote_tab("O'Neil") == "'O''Neil'"


def test_sheets_anexar_y_actualizar(monkeypatch, auth_dir):
    G.save_recursos({"registro": "R" * 30})
    svc = MagicMock()
    values = svc.spreadsheets().values()
    values.get().execute.return_value = {"values": [["ID", "Estado"], ["INC-1", "Abierta"]]}
    values.append().execute.return_value = {"updates": {"updatedRange": "'Incidencias'!A3:B3"}}
    monkeypatch.setattr(G, "service", lambda *a, **k: svc)
    out = json.loads(SS.sheets_anexar_fila("registro", "Incidencias", json.dumps({"ID": "INC-2", "estado": "Abierta"})))
    assert out["ok"] and out["registro"] == {"ID": "INC-2", "Estado": "Abierta"}
    out = json.loads(SS.sheets_anexar_fila("registro", "Incidencias", json.dumps({"Inventada": 1})))
    assert out["ok"] is False and "Inventada" in out["error"]
    out = json.loads(SS.sheets_actualizar_fila("registro", "Incidencias", "ID", "INC-1", json.dumps({"Estado": "Cerrada"})))
    assert out["ok"] and out["fila"] == 2
    body = values.batchUpdate.call_args.kwargs["body"]
    assert body["data"][0]["range"] == "'Incidencias'!B2"


def test_docs_markdown_y_texto():
    reqs = DS.markdown_requests("# Título\nTexto\n- punto")
    assert reqs[0]["insertText"]["text"] == "Título\nTexto\npunto\n"
    assert reqs[1]["updateParagraphStyle"]["range"] == {"startIndex": 1, "endIndex": 8}
    assert reqs[2]["createParagraphBullets"]["range"] == {"startIndex": 14, "endIndex": 20}
    doc = {"body": {"content": [
        {"paragraph": {"paragraphStyle": {"namedStyleType": "HEADING_1"}, "elements": [{"textRun": {"content": "Acta\n"}}]}},
        {"paragraph": {"elements": [{"textRun": {"content": "Hola {{PRESIDENTE}}\n"}}]}},
        {"table": {"tableRows": [{"tableCells": [{"content": [{"paragraph": {"elements": [{"textRun": {"content": "a\n"}}]}}]},
                                                  {"content": [{"paragraph": {"elements": [{"textRun": {"content": "b\n"}}]}}]}]}]}}]}}
    assert DS.doc_to_text(doc) == "# Acta\nHola {{PRESIDENTE}}\n| a | b |"


def test_docs_desde_plantilla_informa_variables_pendientes(monkeypatch, auth_dir):
    G.save_recursos({"plantilla:acta": "P" * 30})
    svc = MagicMock()
    svc.files().copy().execute.return_value = {"id": "N" * 30}
    svc.documents().batchUpdate().execute.return_value = {"replies": [{"replaceAllText": {"occurrencesChanged": 3}}]}
    svc.documents().get().execute.return_value = {"body": {"content": [
        {"paragraph": {"elements": [{"textRun": {"content": "Preside {{SECRETARIO}}\n"}}]}}]}}
    monkeypatch.setattr(G, "service", lambda *a, **k: svc)
    out = json.loads(DS.docs_desde_plantilla("acta", "Acta CP-001", json.dumps({"presidente": "Ana"})))
    assert out["ok"] and out["reemplazos"] == 3
    assert out["variables_sin_rellenar"] == ["SECRETARIO"] and out["listo"] is False
