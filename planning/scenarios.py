"""Bloc 6 (Membre 6) - Scénario de bout en bout et trois scénarios dynamiques.

Avertissement : prototype pédagogique de simulation, sans aucun usage médical réel.

    python -m planning.scenarios            # les 4 scénarios, journal dans la console
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable

from facts import fact_str, state_to_facts
from interface import load_scenario
from planning.replanning import DynamicAgent
from resolution import resolve_query
from search.allocation import build_problem, solve

ROOT = Path(__file__).resolve().parent.parent
DYNAMIC = {
    "a": "scenarios/dyn_a_patient_critique_usi.json",
    "b": "scenarios/dyn_b_deterioration_p1.json",
    "c": "scenarios/dyn_c_medecin_indisponible.json",
}
NAMES = ("complet", *DYNAMIC)
DISCLAIMER = "SIMULATION PÉDAGOGIQUE - aucun diagnostic ni usage médical réel"

Pause = Callable[[str], None]


def load_script(name: str) -> dict[str, Any]:
    return json.loads((ROOT / DYNAMIC[name]).read_text(encoding="utf-8"))


def _title(agent: DynamicAgent, text: str, pause: Pause | None) -> None:
    if pause:
        pause(text)
    agent.log("=====", text)


def _new_agent(path: str, echo: bool, **agent_kw) -> DynamicAgent:
    return DynamicAgent(load_scenario(ROOT / path), echo=echo, **agent_kw)


def _show_inputs(agent: DynamicAgent) -> None:
    for p in agent.state.patients.values():
        agent.log("SAISIE", f"{p.id} : âge={p.age}, FC={p.heart_rate}, PAS={p.systolic_bp}, "
                  f"SpO2={p.spo2}, T={p.temperature}, FR={p.resp_rate}, "
                  f"symptômes={','.join(p.symptoms)}, {len(p.history)} mesure(s)")
    facts = [f for f in state_to_facts(agent.state) if len(f) > 1 and f[1] == "P1"]
    agent.log("FAITS", "faits symboliques de P1 : " + " ; ".join(fact_str(f) for f in facts))


def _show_proofs(agent: DynamicAgent) -> None:
    """Explication (justifications de la KB) puis résolution par réfutation."""
    agent.log("PREUVE", "pourquoi RequiresICU(P1) ?")
    for line in agent.kb.explain(("RequiresICU", "P1")):
        agent.log("PREUVE", line.strip())
    # Les prédicats ML/DL sont traduits par le pont : la résolution part de leurs conclusions
    bridged = [f for f, justs in agent.kb.derived_facts.items()
               if any(j.rule_id.startswith("BRIDGE") for j in justs)]
    result = resolve_query(("RequiresICU", "P1"), list(agent.kb.base_facts) + bridged)
    keep = False                       # on masque la longue liste des clauses initiales
    for line in result.format_trace(only_proof_path=True).splitlines():
        keep = keep or line.startswith("Chemin")
        if line.strip() and (keep or line.startswith(("Requête", "Résultat"))):
            agent.log("RESOLUTION", line)


def _compare_search(agent: DynamicAgent) -> None:
    """Recherche (QUI reçoit QUOI) : UCS contre A* sur les exigences du premier cycle."""
    problem = build_problem(agent.state, agent.requirements)
    for name in ("ucs", "astar"):
        r = solve(problem, name)
        agent.log("RECHERCHE", f"comparaison {r.algorithm} : coût={r.cost:.2f}, "
                  f"états explorés={r.expanded}")


def _run_phases(agent: DynamicAgent, script: dict[str, Any], pause: Pause | None) -> None:
    for phase in script["phases"]:
        count = phase["executer"]
        if count is None:
            agent.run_plan()
        else:
            agent.execute(count)
        _title(agent, "CHANGEMENT : " + phase["titre"], pause)
        for event in phase["evenements"]:
            agent.handle_event(event)
        agent.execute_next()                      # détection -> nouveau cycle
    agent.run_plan()


def _final_report(agent: DynamicAgent) -> None:
    agent.log("BILAN", f"{agent.cycles} cycle(s), {agent.replans} replanification(s)")
    for pid in agent.state.patients:
        held = agent.state.assignments.get(pid, {})
        status = "pris en charge" if ("MonitoringActive", pid) in agent.progress else "en attente"
        detail = ", ".join(f"{k}={v}" for k, v in sorted(held.items())) or "aucune ressource"
        agent.log("BILAN", f"{pid} : {status} ({detail})")


def run_end_to_end(echo: bool = True, pause: Pause | None = None, **agent_kw) -> DynamicAgent:
    """Exemple complet du sujet : saisie -> ML/DL -> KB -> logique -> recherche -> plan,
    puis changement (P4 arrive, ICU1 indisponible) et adaptation."""
    script = load_script("a")
    agent = _new_agent(script["initial"], echo, **agent_kw)
    agent.log("AVERTISSEMENT", DISCLAIMER)
    _title(agent, "1. Données saisies (P1, P2, P3) et faits symboliques", pause)
    _show_inputs(agent)
    _title(agent, "2. ML/DL -> KB -> logique -> recherche -> plan", pause)
    agent.cycle()
    _title(agent, "3. Explication et preuve formelle de RequiresICU(P1)", pause)
    _show_proofs(agent)
    _title(agent, "4. Recherche (qui reçoit quoi) : UCS contre A*", pause)
    _compare_search(agent)
    _title(agent, "5. Début d'exécution du plan", pause)
    _run_phases(agent, script, pause)
    _title(agent, "6. Bilan après adaptation", pause)
    _final_report(agent)
    return agent


def run_dynamic(name: str, echo: bool = True, pause: Pause | None = None,
                **agent_kw) -> DynamicAgent:
    return run_script(load_script(name), echo, pause, **agent_kw)


def run_script(script: dict[str, Any], echo: bool = True, pause: Pause | None = None,
               **agent_kw) -> DynamicAgent:
    """Exécute un scénario au format `scenarios/dyn_*.json` : état initial (`initial`),
    puis des phases (`executer` actions, puis `evenements`). Utilisé par `lancer_agent.py`."""
    agent = _new_agent(script["initial"], echo, **agent_kw)
    agent.log("AVERTISSEMENT", DISCLAIMER)
    _title(agent, "SCÉNARIO " + script["titre"], pause)
    agent.cycle()
    _run_phases(agent, script, pause)
    _final_report(agent)
    return agent


def run_scenario(name: str, echo: bool = True, pause: Pause | None = None,
                 **agent_kw) -> DynamicAgent:
    if name == "complet":
        return run_end_to_end(echo, pause, **agent_kw)
    return run_dynamic(name, echo, pause, **agent_kw)


if __name__ == "__main__":
    for scenario in NAMES:
        run_scenario(scenario)
