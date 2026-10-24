"""Utilidades comunes de los barridos deterministas de los vigías."""
from __future__ import annotations

import json
from collections.abc import Callable, Iterable
from typing import Any

from . import config
from .store import Grafo


def competidores(cwp_ctx) -> list[dict]:
    return config.vigilancia(cwp_ctx).get("competidores") or []


def sector(cwp_ctx) -> dict:
    return config.vigilancia(cwp_ctx).get("sector") or {}


def umbral(cwp_ctx, clave: str, defecto: float) -> float:
    return float((config.vigilancia(cwp_ctx).get("umbrales") or {}).get(clave, defecto))


def asegurar_entidad(g: Grafo, comp: dict) -> str:
    e = g.entidad_alta("empresa", comp["nombre"], comp.get("nivel", "competidor_directo"),
                       comp.get("alias"), comp.get("ids"), comp.get("sector"))
    return e["id"]


def registrar(g: Grafo, cwp_ctx, **kw) -> dict:
    kw.setdefault("pesos", config.vigilancia(cwp_ctx).get("relevancia"))
    return g.evento_registrar(**kw)


class Barrido:
    """Acumula resultados de un barrido: eventos nuevos, duplicados y errores."""

    def __init__(self, nombre: str) -> None:
        self.nombre, self.nuevos, self.duplicados, self.errores = nombre, [], 0, []

    def evento(self, ev: dict) -> None:
        if ev.get("duplicado"):
            self.duplicados += 1
        else:
            self.nuevos.append({k: ev[k] for k in ("id", "tipo", "titulo", "entidad_id", "relevancia")})

    def error(self, donde: str, e: Exception) -> None:
        self.errores.append(f"{donde}: {type(e).__name__}: {str(e)[:160]}")

    def resultado(self) -> dict[str, Any]:
        return {"barrido": self.nombre, "eventos_nuevos": len(self.nuevos), "duplicados": self.duplicados,
                "errores": self.errores[:20], "nuevos": sorted(self.nuevos, key=lambda x: -x["relevancia"])[:40]}


def snapshot_json(g: Grafo, clave: str) -> Any:
    s = g.snapshot_ultimo(clave)
    return json.loads(s["texto"]) if s else None


def guardar_json(g: Grafo, clave: str, valor: Any) -> None:
    from .http import sha256

    t = json.dumps(valor, ensure_ascii=False, sort_keys=True)
    g.snapshot_guardar(clave, sha256(t), t)


def contiene(texto: str, palabras: Iterable[str]) -> list[str]:
    t = (texto or "").lower()
    return [p for p in palabras if p.lower() in t]


def por_competidor(cwp_ctx, g: Grafo, b: Barrido, clave: str, fn: Callable[[dict, str, Any], None]) -> None:
    """Ejecuta ``fn(comp, entidad_id, conf)`` para cada competidor con config ``clave``."""
    for comp in competidores(cwp_ctx):
        conf = comp.get(clave)
        if not conf:
            continue
        try:
            fn(comp, asegurar_entidad(g, comp), conf)
        except Exception as e:  # un competidor no tumba el barrido
            b.error(f"{comp.get('nombre')}/{clave}", e)
