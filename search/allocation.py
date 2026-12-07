"""Point d'entrée du Bloc 4 pour l'agent (remplace `stubs.search_allocation`).

Contrat (agent.py ligne 75) :
    alloc, unsat = search_allocation(state, requirements)
    requirements : {pid: {"priority", "icu", "specialty", [bed_type, exam_room, specialties, equipment]}}
    alloc        : {pid: {"doctor", "bed", "room", "equipment", "icu", "urgent", "notes"}}   (contrat n°7)
    unsat        : [(pid, besoin non satisfait ou dégradé), ...]

Avertissement : simulation pédagogique, sans aucun usage médical réel.
"""
from __future__ import annotations

from typing import Any, Callable, Mapping

from search.astar import astar_search, greedy_search
from search.best_first import SearchResult
from search.search_problem import (ICU, AllocationProblem, normalize_requirements,
                                   resources_from_state)
from search.ucs import uniform_cost_search

ALGORITHMS: dict[str, Callable[..., SearchResult]] = {
    "ucs": uniform_cost_search,
    "astar": astar_search,
    "greedy": greedy_search,
}


def build_problem(state: Any, requirements: Mapping[str, Mapping[str, Any]]) -> AllocationProblem:
    return AllocationProblem(normalize_requirements(requirements), resources_from_state(state))


def solve(problem: AllocationProblem, algorithm: str = "astar") -> SearchResult:
    if algorithm not in ALGORITHMS:
        raise ValueError(f"algorithme inconnu : {algorithm} (choix : {sorted(ALGORITHMS)})")
    result = ALGORITHMS[algorithm](problem)
    if not result.solved:                    # sécurité : on ne laisse jamais l'agent sans réponse
        fallback = greedy_search(problem)
        fallback.message = f"{algorithm}: {result.message} -> solution gloutonne de secours"
        return fallback
    return result


def assignments_by_patient(problem: AllocationProblem,
                           result: SearchResult) -> dict[str, dict[str, Any]]:
    """{pid: {"bed": rid|None, "doctor": rid|None, "room": rid|None, "equipment": rid|None,
    "notes": [...]}}"""
    out: dict[str, dict[str, Any]] = {
        r.pid: {"bed": None, "doctor": None, "room": None, "equipment": None, "notes": []}
        for r in problem.requirements}
    for slot, action in zip(problem.slots, result.actions):
        entry = out[slot.req.pid]
        if action.name == "Wait":
            entry["notes"].append(f"wait:{slot.kind}")
            continue
        entry[slot.kind] = action.resource
        if action.note:
            entry["notes"].append(f"{action.note}:{slot.kind}")
    return out


def _unsatisfied(req: Any, entry: Mapping[str, Any], bed_types: Mapping[str, str]) -> list[str]:
    missing: list[str] = []
    if req.bed_type is not None and entry["bed"] is None:
        missing.append("ICU" if req.bed_type == ICU else "bed")
    elif req.bed_type == ICU and bed_types.get(entry["bed"]) != ICU:
        missing.append("ICU")                                   # placé en lit d'urgence
    if entry["doctor"] is None:
        missing.append("doctor")
    elif any(n in entry["notes"] for n in ("degraded:doctor", "alt_specialty:doctor")):
        missing.append(f"specialty:{req.specialty}")
    if req.exam_room and entry["room"] is None:
        missing.append("room")
    if req.equipment and entry["equipment"] is None:
        missing.append(f"equipment:{req.equipment}")
    return missing


def to_contract(problem: AllocationProblem,
                result: SearchResult) -> tuple[dict[str, dict[str, Any]], list[tuple[str, str]]]:
    """Convertit la solution au format attendu par l'agent et le planificateur (Membre 6).
    Un patient n'est transmis au planificateur que s'il a un médecin et, si besoin, un lit ;
    sinon il reste en attente et ses ressources partielles ne sont pas réservées."""
    bed_types = {r.rid: r.attr for r in problem.resources if r.kind == "bed"}
    per_patient = assignments_by_patient(problem, result)
    alloc: dict[str, dict[str, Any]] = {}
    unsat: list[tuple[str, str]] = []
    for req in problem.requirements:
        entry = per_patient[req.pid]
        unsat.extend((req.pid, m) for m in _unsatisfied(req, entry, bed_types))
        dispatchable = entry["doctor"] is not None and (req.bed_type is None or entry["bed"])
        if not dispatchable:
            continue
        alloc[req.pid] = {
            "doctor": entry["doctor"],
            "bed": entry["bed"],
            "room": entry["room"],
            "equipment": entry["equipment"],
            "icu": bed_types.get(entry["bed"]) == ICU,
            "urgent": req.priority >= 2,
            "notes": list(entry["notes"]),
        }
    return alloc, unsat


_MESSAGES = {
    "ICU": "aucun lit USI libre -> placé en lit d'urgence (dégradé) ou à rediriger vers une autre USI",
    "bed": "aucun lit libre -> mis en attente / à rediriger",
    "doctor": "aucun médecin libre -> mis en attente du prochain médecin",
    "room": "salle d'examen occupée -> examen différé",
}


def explain(unsat: list[tuple[str, str]]) -> list[str]:
    """Messages explicites pour le journal de l'agent et la démonstration."""
    if not unsat:
        return ["Allocation complète : toutes les exigences dérivées par la KB sont satisfaites."]
    lines = ["Aucune allocation complète n'existe avec les ressources actuelles :"]
    for pid, need in unsat:
        if need.startswith("equipment:"):
            lines.append(f"  - {pid} : aucun équipement {need.split(':', 1)[1]} libre "
                         "-> surveillance sans cet équipement, à compléter dès qu'il se libère")
        elif need.startswith("specialty:"):
            lines.append(f"  - {pid} : spécialiste {need.split(':', 1)[1]} indisponible "
                         "-> médecin d'une autre spécialité affecté")
        else:
            lines.append(f"  - {pid} : {_MESSAGES.get(need, need)}")
    return lines


def search_allocation(state: Any, requirements: Mapping[str, Mapping[str, Any]],
                      algorithm: str = "astar"
                      ) -> tuple[dict[str, dict[str, Any]], list[tuple[str, str]]]:
    """Remplaçant de `stubs.search_allocation` : même signature, recherche optimale (A*).

    Un patient non transmissible au planificateur (sans médecin, ou sans lit alors qu'il en
    faut un) ne doit rien immobiliser : s'il a reçu des ressources, on le retire (le moins
    prioritaire d'abord) et on relance la recherche, pour que ses ressources servent aux
    autres patients. Ses besoins non satisfaits restent signalés."""
    if not requirements:
        return {}, []
    remaining = dict(requirements)
    withdrawn: list[tuple[str, str]] = []
    order: list[str] = []
    while True:
        problem = build_problem(state, remaining)
        result = solve(problem, algorithm)
        order = order or [r.pid for r in problem.requirements]
        alloc, unsat = to_contract(problem, result)
        blocked = idle_holders(problem, result, alloc)
        if not blocked:
            unsat = sorted(withdrawn + unsat, key=lambda pu: order.index(pu[0]))
            return alloc, unsat
        pid = blocked[-1]                    # exigences triées par priorité décroissante
        withdrawn += [(p, need) for p, need in unsat if p == pid]
        del remaining[pid]


def idle_holders(problem: AllocationProblem, result: SearchResult,
                 alloc: Mapping[str, Any]) -> list[str]:
    """Patients non transmis au planificateur qui immobilisent pourtant des ressources."""
    per_patient = assignments_by_patient(problem, result)
    return [req.pid for req in problem.requirements
            if req.pid not in alloc
            and any(per_patient[req.pid][k] for k in ("bed", "doctor", "room", "equipment"))]


def search_allocation_ucs(state: Any, requirements: Mapping[str, Mapping[str, Any]]
                          ) -> tuple[dict[str, dict[str, Any]], list[tuple[str, str]]]:
    return search_allocation(state, requirements, algorithm="ucs")
