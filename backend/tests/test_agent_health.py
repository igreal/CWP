"""Clasificación de errores en la salud de los agentes (sin saldo / bloqueo técnico)."""
import pytest

from app.services.agent_health import QUOTA_RE, TECH_RE


def _clase(t: str) -> str:
    return "sin_saldo" if QUOTA_RE.search(t) else "bloqueado" if TECH_RE.search(t) else "-"


@pytest.mark.parametrize("texto,esperado", [
    ("LlmQuotaExceeded: La empresa ha consumido los 1.000.000 tokens de IA de su plan este mes", "sin_saldo"),
    ("presupuesto de turnos agotado (30)", "sin_saldo"),
    ("Error code: 429 - rate limit exceeded", "sin_saldo"),
    ("El programa «amazon_es» no está activo: HUM-05 debe darse de alta", "bloqueado"),
    ("La empresa no ha conectado Google. Un administrador debe hacerlo", "bloqueado"),
    ("ConnectError: All connection attempts failed", "bloqueado"),
    ("El programa «Booking» no tiene configurados ['aid'] (programas.yaml).", "bloqueado"),
    ("No hay filas con ese ID en el backlog", "-"),
    ("Saldo del participante insuficiente para canjear", "-"),
])
def test_clasificacion(texto, esperado):
    assert _clase(texto) == esperado
