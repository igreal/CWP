from types import SimpleNamespace

from app.services.agent_chat_helpers import build_suggestions, build_welcome_html


def test_suggestions_from_trigger_config():
    agent = SimpleNamespace(
        slug="otro",
        name="Paco - Test",
        mission="Misión",
        trigger_config={"suggestions": ["Hola", "Adiós"]},
    )
    assert build_suggestions(agent) == ["Hola", "Adiós"]


def test_welcome_from_trigger_config():
    agent = SimpleNamespace(
        slug="otro",
        name="Paco - Test",
        mission="Ignorar",
        trigger_config={"welcome": "Especialista en ubicación."},
    )
    html = build_welcome_html(agent)
    assert "Paco" in html
    assert "Especialista en ubicación" in html
    assert "Ignorar" not in html
