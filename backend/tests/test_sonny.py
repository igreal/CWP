"""Kiril · Sonny: semilla del avatar (slug + variante elegida en la ficha)."""
from types import SimpleNamespace

from app.services.sonny import sonny_seed


def test_sonny_seed():
    assert sonny_seed(None) is None
    assert sonny_seed(SimpleNamespace(slug="dw-03-redactor", response_config={})) == "dw-03-redactor"
    assert sonny_seed(SimpleNamespace(slug="dw-03-redactor", response_config={"sonny_variante": 3})) == "dw-03-redactor#3"
    assert sonny_seed(SimpleNamespace(slug="x", response_config={"sonny_variante": "raro"})) == "x"
