"""Kiril 4.0 · Tope de devoluciones por pieza en el bus (detección de devolución y de pieza)."""
from types import SimpleNamespace

from app.services import agent_bus as BUS


def test_detecta_devolucion_por_asunto_o_datos():
    assert BUS._is_devolution("SUB-2026-0001 · Devuelto · Guía de ordenadores", None)
    assert BUS._is_devolution("SUB-2026-0001 · Cuarta devolución por enlaces rotos", None)
    assert BUS._is_devolution("Cambios", {"pieza": "SUB-2026-0001", "devolucion": 2})
    assert not BUS._is_devolution("SUB-2026-0001 · Revisado · Guía", {"pieza": "SUB-2026-0001"})


def test_pieza_desde_datos_o_texto():
    m = SimpleNamespace(data={"pieza": "sub-2026-0007"}, subject="", body="")
    assert BUS._piece_ref(m) == "SUB-2026-0007"
    m = SimpleNamespace(data=None, subject="SUB-2026-0001 · Devuelto · X", body="")
    assert BUS._piece_ref(m) == "SUB-2026-0001"
    assert BUS._piece_ref(SimpleNamespace(data=None, subject="Hola", body="sin pieza")) is None
