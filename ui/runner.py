"""Exécute le vrai agent (ML, DL, KB, A*, STRIPS, replanification) pour l'interface.

Simulation pédagogique : aucun diagnostic ni usage médical réel.
Mêmes chemins d'exécution que `demo_final.py` (démos) et `lancer_agent.py` (scénarios libres).
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import tempfile
import warnings
from dataclasses import dataclass
from typing import Any, Mapping

from ui.builder import validate_events

DEMOS: dict[str, tuple[str, str]] = {
    "complet": ("Scénario complet de bout en bout",
                "P1, P2, P3 : prédictions ML/DL, chaînage avant, preuves par résolution, "
                "comparaison UCS / A* / glouton, plan, puis panne de l'USI et replanification."),
    "a": ("(a) Un patient critique arrive, puis l'USI tombe en panne",
          "Préemption de l'USI, puis repli en lit d'urgence quand ICU1 devient indisponible."),
    "b": ("(b) Les mesures de P1 se détériorent",
          "Le DL recalcule le risque à chaque nouvelle mesure : les besoins et le plan changent."),
    "c": ("(c) Le cardiologue devient indisponible, puis revient",
          "Plan abandonné, réaffectation, puis retour du spécialiste et nouvelle optimisation."),
}


@dataclass(frozen=True)
class RunResult:
    title: str
    journal: tuple[str, ...] = ()
    cycles: int = 0
    replans: int = 0
    error: str | None = None


def _quiet():
    warnings.filterwarnings("ignore", category=DeprecationWarning)
    return contextlib.redirect_stdout(io.StringIO())


def _result(title: str, agent: Any) -> RunResult:
    return RunResult(title, tuple(agent.journal), agent.cycles, agent.replans)


def run_demo(name: str) -> RunResult:
    if name not in DEMOS:
        return RunResult(name, error=f"démo inconnue : {name}")
    from planning.scenarios import run_scenario          # charge les modèles ML/DL
    title = DEMOS[name][0]
    try:
        with _quiet():
            agent = run_scenario(name, echo=False)
    except Exception as exc:  # noqa: BLE001 - affiché tel quel dans l'interface
        return RunResult(title, error=f"{type(exc).__name__} : {exc}")
    return _result(title, agent)


def run_custom(title: str, state: Mapping[str, Any], events: list[dict] | None = None,
               apres: int | None = 2) -> RunResult:
    """`state` : format de scenario_complet.json ; `events` appliqués après `apres` actions
    (None = après le plan entier)."""
    events = list(events or [])
    errors = validate_events(events, state, [p["id"] for p in state.get("patients", [])])
    if errors:
        return RunResult(title, error="événements invalides : " + " ; ".join(errors))
    from planning.scenarios import run_script
    fd, path = tempfile.mkstemp(prefix="agent_urgences_", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(state, handle, ensure_ascii=False)
        phases = ([{"titre": "Événements choisis dans l'interface", "executer": apres,
                    "evenements": events}] if events else [])
        with _quiet():
            agent = run_script({"titre": title, "initial": path, "phases": phases}, echo=False)
        return _result(title, agent)
    except Exception as exc:  # noqa: BLE001 - affiché tel quel dans l'interface
        return RunResult(title, error=f"{type(exc).__name__} : {exc}")
    finally:
        os.remove(path)
