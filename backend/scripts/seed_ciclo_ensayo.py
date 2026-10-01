#!/usr/bin/env python3
"""Seed del agente de ensayo del motor de ciclos (K1/K4/K6).

Agente `ciclo_ensayo` con modo ejecutable (`checkpoint_config.type='autonomous'`) y una
skill que describe en lenguaje natural un proceso de tres etapas con una aprobación
intermedia cuyo payload condiciona la etapa final. El agente decide dónde parar usando
las tools de control del motor (no hay fases declaradas).
"""
from __future__ import annotations

import sys
from pathlib import Path

_BACKEND = Path(__file__).resolve().parents[1]
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))

from app.core.database import SessionLocal
from app.models.agent import Agent
from app.models.skill import Skill

AGENT_SLUG = "ciclo_ensayo"
SKILL_SLUG = "proceso_ensayo_tres_etapas"


def main() -> None:
    db = SessionLocal()
    try:
        if db.query(Agent).filter(Agent.slug == AGENT_SLUG).first():
            print("Seed ciclo: ya existe ciclo_ensayo, omitiendo.")
            return

        skill = db.query(Skill).filter(Skill.slug == SKILL_SLUG).first()
        if not skill:
            skill = Skill(
                slug=SKILL_SLUG,
                name="Proceso de ensayo en tres etapas",
                version="v1",
                status="prototipo",
                owner="Plataforma CWP",
                summary="Proceso de ensayo del motor de ciclos: preparación, aprobación intermedia y cierre.",
                description=(
                    "Proceso a ejecutar cuando se lance un ciclo:\n"
                    "ETAPA 1 · Preparación: necesitas la fecha del ciclo (clave fecha_ciclo). "
                    "Si no está en el contexto, pídela con solicitar_datos proponiendo el día 1 del mes próximo. "
                    "No sigas sin ella.\n"
                    "ETAPA 2 · Revisión: con la fecha confirmada, pide aprobación (clave exclusiones) a quien "
                    "corresponda: debe revisar el perímetro y devolver la lista de elementos a excluir. "
                    "Si se rechaza, el ciclo queda escalado.\n"
                    "ETAPA 3 · Cierre: cuando tengas la aprobación, finaliza el ciclo con un resumen que "
                    "mencione la fecha del ciclo y cuántos elementos se excluyeron según el payload aprobado. "
                    "Antes de finalizar, prográmate una espera solo si te lo indican en el lanzamiento."
                ),
                flujo=[
                    "Comprobar si fecha_ciclo está en el contexto; si no, solicitar_datos.",
                    "Pedir aprobación «exclusiones» con contexto suficiente para decidir.",
                    "Finalizar con resumen que use la fecha y la lista aprobada.",
                ],
                reglas=[
                    {"label": "Sin invención", "detail": "No inventes datos: lo que falte se pide a una persona."},
                ],
                guardrails=["Terminar cada turno con una tool de control."],
            )
            db.add(skill)
            db.flush()

        agent = Agent(
            slug=AGENT_SLUG,
            name="Ciclo de ensayo",
            icon="🔁",
            type="own",
            mode="reactive",
            owner="Plataforma CWP",
            alcance=["CWP"],
            status="prototipo",
            enabled=True,
            mission=(
                "Ejecutar el proceso de ensayo de tres etapas descrito en tu skill, "
                "pidiendo a personas los datos y aprobaciones que el proceso requiere."
            ),
            reglas=[
                "Responder siempre en español.",
                "No inventar datos: pedirlos con las tools de control.",
            ],
            trigger_config={"type": "manual"},
            checkpoint_config={"type": "autonomous", "approvers": ["admin"], "max_turns": 20},
            routing_users=[],
        )
        agent.skills.append(skill)
        db.add(agent)
        db.commit()
        print("Seed ciclo: agente ciclo_ensayo creado (modo ejecutable, aprobadores: admin).")
    finally:
        db.close()


if __name__ == "__main__":
    from app.services.tenant_service import default_tenant_scope

    with default_tenant_scope():
        main()
