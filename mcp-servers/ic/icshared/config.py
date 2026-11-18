"""Configuración por empresa: vigilancia, listas de distribución y difusión.

Cada empresa tiene sus ficheros en ``<IC_DATA_ROOT>/tenants/<slug>/``. Si falta
alguno se usa la plantilla de ``defaults/``. Las listas y la difusión solo las
editan personas: ningún agente tiene una tool que las modifique (salvo bajas).
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml

from .ctx import tenant_dir


def defaults_dir() -> Path:
    return Path(os.getenv("IC_DEFAULTS_DIR", Path(__file__).resolve().parent.parent / "defaults"))


def _load(cwp_ctx, nombre: str) -> dict[str, Any]:
    p = tenant_dir(cwp_ctx) / nombre
    if not p.exists():
        p = defaults_dir() / nombre
        if not p.exists():
            return {}
    return yaml.safe_load(p.read_text(encoding="utf-8")) or {}


def vigilancia(cwp_ctx) -> dict[str, Any]:
    """Universo vigilado: competidores, dominios, registros, ATS, apps, CPV…"""
    return _load(cwp_ctx, "vigilancia.yaml")


def listas(cwp_ctx) -> dict[str, Any]:
    return _load(cwp_ctx, "listas.yaml")


def difusion(cwp_ctx) -> dict[str, Any]:
    """Remitente, transporte (smtp|gmail|m365), marca y límites de envío."""
    return _load(cwp_ctx, "difusion.yaml")


def secreto(nombre: str) -> str | None:
    """Claves de API de la plataforma (entorno del contenedor)."""
    return os.getenv(nombre) or None
