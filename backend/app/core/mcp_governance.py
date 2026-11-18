"""Gobierno de tools MCP: dos ejes, no uno.

Valores canónicos de ``mcp_tools.governance``:

- ``read`` — consulta. No modifica. La cubre el nivel «todas las de lectura».
- ``write`` — escritura interna: modifica algo **dentro de CWP** (p. ej.
  producir un Excel del ciclo). Exige concesión tool a tool. Se ejecuta
  también en modo prueba: el ensayo tiene que producir el tubo y el stock.
- ``external`` — efecto externo: puede tener efecto **fuera de CWP**
  (JIRA, un depósito que recoge otro sistema, SFTP). Exige concesión tool a tool.
  En modo prueba va en seco.
- ``legacy`` — oculta al modelo (retrocompat).
- ``""`` — sin clasificar. Fail-closed: no se ofrece ni se ejecuta.

La concesión mira «¿modifica algo?» (read vs write/external).
El modo prueba mira «¿puede esto tener efecto fuera de CWP?» (solo external).

Cualquier valor desconocido se trata como sin clasificar, no como lectura.
"""
from __future__ import annotations

GOVERNANCE_READ = "read"
GOVERNANCE_WRITE = "write"
GOVERNANCE_EXTERNAL = "external"
GOVERNANCE_LEGACY = "legacy"
GOVERNANCE_UNCLASSIFIED = ""

GOVERNANCE_VALUES: tuple[str, ...] = (
    GOVERNANCE_UNCLASSIFIED,
    GOVERNANCE_READ,
    GOVERNANCE_WRITE,
    GOVERNANCE_EXTERNAL,
    GOVERNANCE_LEGACY,
)

GOVERNANCE_OFFERED: tuple[str, ...] = (
    GOVERNANCE_READ,
    GOVERNANCE_WRITE,
    GOVERNANCE_EXTERNAL,
)

GOVERNANCE_LABELS: dict[str, str] = {
    GOVERNANCE_UNCLASSIFIED: "sin clasificar",
    GOVERNANCE_READ: "lectura",
    GOVERNANCE_WRITE: "escritura interna",
    GOVERNANCE_EXTERNAL: "efecto externo",
    GOVERNANCE_LEGACY: "legado",
}


def normalize_governance(value: str | None) -> str:
    """Devuelve un valor canónico. Lo desconocido es sin clasificar, no lectura."""
    raw = (value or "").strip().lower()
    if raw in (
        GOVERNANCE_READ,
        GOVERNANCE_WRITE,
        GOVERNANCE_EXTERNAL,
        GOVERNANCE_LEGACY,
    ):
        return raw
    return GOVERNANCE_UNCLASSIFIED


def is_classified(value: str | None) -> bool:
    return normalize_governance(value) in (
        GOVERNANCE_READ,
        GOVERNANCE_WRITE,
        GOVERNANCE_EXTERNAL,
        GOVERNANCE_LEGACY,
    )


def is_offered_to_model(value: str | None) -> bool:
    """Lectura, escritura interna y efecto externo clasificados llegan al modelo."""
    return normalize_governance(value) in GOVERNANCE_OFFERED


def requires_explicit_grant(value: str | None) -> bool:
    """Si modifica algo, no viaja en «all»: hay que marcarla tool a tool."""
    return normalize_governance(value) in (GOVERNANCE_WRITE, GOVERNANCE_EXTERNAL)


def has_external_effect(value: str | None) -> bool:
    """Solo el valor «external». Lo no clasificado no se simula: se bloquea."""
    return normalize_governance(value) == GOVERNANCE_EXTERNAL
