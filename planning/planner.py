"""Bloc 5 (Membre 6) - Planificateur par progression dans l'espace d'états.

Avertissement : prototype pédagogique de simulation, sans aucun usage médical réel.

La Recherche (Bloc 4) choisit une configuration : QUI reçoit QUELLE ressource.
La Planification choisit la SÉQUENCE d'actions qui mène de l'état courant à cette
configuration, en respectant les préconditions.

Algorithme
----------
1. But : pour chaque patient de l'allocation, ressources affectées, évaluation urgente
   faite si requise, patient transféré dans son lit, surveillance active, réévaluation.
2. Phase de libération : les affectations actuelles incompatibles avec l'allocation
   (ressource en panne ou donnée à un autre) sont libérées en premier.
3. Pour chaque patient, par priorité décroissante : recherche A* en progression depuis
   l'état courant, h(S) = nombre de fluents du but non satisfaits (admissible : chaque
   action en satisfait au plus un). L'ordre des actions découle des préconditions.
4. Un patient dont le but est inatteignable est écarté (aucune réservation partielle)
   et la précondition bloquante est expliquée.

La décomposition par patient évite l'explosion des entrelacements ; le parallélisme est
retrouvé ensuite par `schedule`.
"""
from __future__ import annotations

import heapq
import itertools
from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping

from facts import fact_str
from planning import actions as A

MAX_EXPANSIONS = 20_000


@dataclass
class PlanningResult:
    actions: list[A.Action] = field(default_factory=list)
    unplanned: dict[str, str] = field(default_factory=dict)   # pid -> raison du blocage
    goals: dict[str, frozenset] = field(default_factory=dict)
    expanded: int = 0

    @property
    def plan(self) -> list[tuple[str, ...]]:
        """Contrat n°8 : liste ordonnée de tuples."""
        return [a.to_tuple() for a in self.actions]

    @property
    def goal(self) -> frozenset:
        """But global (patients planifiables uniquement)."""
        return frozenset().union(*(g for p, g in self.goals.items() if p not in self.unplanned))


def knowledge_from_allocation(allocation: Mapping[str, Mapping[str, Any]]) -> set[tuple]:
    """Repli quand les conclusions de la KB ne sont pas fournies (signature du stub
    `make_plan(state, allocation)`) : on se fie aux indicateurs du contrat n°7."""
    knowledge: set[tuple] = set()
    for pid, a in allocation.items():
        if a.get("icu"):
            knowledge |= {("CriticalRisk", pid), ("RequiresICU", pid)}
        if a.get("urgent"):
            knowledge.add(("RequiresUrgentEvaluation", pid))
    return knowledge


def patient_goal(pid: str, entry: Mapping[str, Any], knowledge: Iterable[tuple]) -> frozenset:
    """Traduit l'allocation d'un patient (contrat n°7) en fluents à atteindre."""
    goal: set[tuple] = {("DoctorAssigned", pid, entry["doctor"]), ("MonitoringActive", pid)}
    if entry.get("bed"):
        goal |= {("BedAssigned", pid, entry["bed"]), ("InBed", pid, entry["bed"])}
    if entry.get("room"):
        goal.add(("RoomAssigned", pid, entry["room"]))
    if entry.get("equipment"):
        goal.add(("EquipmentAssigned", pid, entry["equipment"]))
    if ("RequiresUrgentEvaluation", pid) in set(knowledge):
        goal |= {("UrgentEvaluationDone", pid), ("ReEvaluated", pid)}
    return frozenset(goal)


def candidate_actions(pid: str, entry: Mapping[str, Any], state: Any) -> list[A.Action]:
    """Actions pertinentes pour le patient, dans l'ordre préféré en cas d'égalité."""
    out = [A.assign_doctor(pid, entry["doctor"])]
    bed = entry.get("bed")
    if bed:
        is_icu = state.beds[bed].type == "ICU"
        out.append(A.reserve_icu_bed(pid, bed) if is_icu else A.reserve_bed(pid, bed))
    if entry.get("room"):
        out.append(A.assign_room(pid, entry["room"]))
    if entry.get("equipment"):
        out.append(A.assign_equipment(pid, entry["equipment"]))
    out.append(A.urgent_evaluation(pid))
    if bed:
        out += [A.transfer_patient(pid, bed), A.start_monitoring(pid)]
    else:
        out.append(A.start_monitoring_without_bed(pid))
    out.append(A.re_evaluate(pid))
    return out


def progression_search(start: frozenset, goal: frozenset,
                       candidates: list[A.Action]) -> tuple[list[A.Action] | None, int]:
    """A* en chaînage avant. Retourne (plan ou None, nombre d'états développés)."""
    h = lambda s: len(goal - s)
    tie = itertools.count()
    frontier = [(h(start), 0, next(tie), start, [])]
    best = {start: 0}
    expanded = 0
    while frontier and expanded < MAX_EXPANSIONS:
        _, neg_g, _, state, path = heapq.heappop(frontier)
        if goal <= state:
            return path, expanded
        expanded += 1
        for action in candidates:
            if not action.applicable(state) or action.add <= state:
                continue
            child, g = action.apply(state), -neg_g + 1
            if g < best.get(child, 10**9):
                best[child] = g
                heapq.heappush(frontier, (g + h(child), -g, next(tie), child, path + [action]))
    return None, expanded


def explain_blocking(start: frozenset, candidates: list[A.Action]) -> str:
    """Relaxation sans retraits : liste les préconditions que rien ne peut produire."""
    reached, pending = set(start), list(candidates)
    while True:
        usable = [a for a in pending if a.preconditions <= reached]
        if not usable:
            break
        for a in usable:
            reached |= a.add
            pending.remove(a)
    if not pending:
        return "aucune séquence ne satisfait toutes les préconditions simultanément"
    first = pending[0]
    return (f"{first.label()} impossible : précondition(s) non satisfaisable(s) "
            + ", ".join(fact_str(f) for f in first.missing(reached)))


def obsolete_assignments(state: Any, allocation: Mapping[str, Mapping[str, Any]],
                         reopened: Iterable[str] = ()) -> list[tuple[str, str]]:
    """Affectations actuelles à libérer avant d'atteindre l'allocation. `reopened` : patients
    dont la prise en charge a été remise en jeu ; absents de l'allocation, ils ne gardent rien."""
    wanted = {rid: pid for pid, a in allocation.items()
              for rid in (a.get("doctor"), a.get("bed"), a.get("room"), a.get("equipment")) if rid}
    dropped = set(reopened) - set(allocation)
    out: list[tuple[str, str]] = []
    for pid, held in state.assignments.items():
        for kind, rid in held.items():
            replaced = pid in allocation and allocation[pid].get(kind) != rid
            stolen = wanted.get(rid, pid) != pid
            broken = rid in state.out_of_service
            if replaced or stolen or broken or pid in dropped:
                out.append((pid, rid))
    return out


def _patient_order(allocation: Mapping[str, Any], priorities: Mapping[str, int] | None,
                   knowledge: set[tuple]) -> list[str]:
    """Priorité décroissante (3 = critique) ; à égalité, ordre de l'allocation (FIFO)."""
    def rank(pid: str) -> int:
        if priorities and pid in priorities:
            return priorities[pid]
        if ("CriticalRisk", pid) in knowledge:
            return 3
        urgent = ("RequiresUrgentEvaluation", pid) in knowledge or allocation[pid].get("urgent")
        return 2 if urgent else 1
    return sorted(allocation, key=lambda p: -rank(p))


def build_plan(state: Any, allocation: Mapping[str, Mapping[str, Any]],
               knowledge: Iterable[tuple] | None = None, progress: Iterable[tuple] = (),
               priorities: Mapping[str, int] | None = None,
               reopened: Iterable[str] = ()) -> PlanningResult:
    """Planifie sans modifier `state`. `reopened` : voir `obsolete_assignments`."""
    known = set(knowledge_from_allocation(allocation) if knowledge is None else knowledge)
    known |= {("NoBedRequired", p) for p, a in allocation.items() if not a.get("bed")}
    current = A.planning_fluents(state, known, progress)
    result = PlanningResult()

    releases = obsolete_assignments(state, allocation, reopened)
    order = _patient_order(allocation, priorities, known)
    releases.sort(key=lambda pr: order.index(pr[0]) if pr[0] in order else len(order))
    for pid, rid in releases:
        action = A.ground(("ReleaseResource", pid, rid), state, known)
        current = action.apply(current)
        result.actions.append(action)

    for pid in order:
        entry = allocation[pid]
        goal = patient_goal(pid, entry, known)
        result.goals[pid] = goal
        candidates = candidate_actions(pid, entry, state)
        steps, expanded = progression_search(current, goal, candidates)
        result.expanded += expanded
        if steps is None:
            result.unplanned[pid] = explain_blocking(current, candidates)
            continue
        for action in steps:
            current = action.apply(current)
        result.actions += steps
    return result


def make_plan(state: Any, allocation: Mapping[str, Mapping[str, Any]],
              knowledge: Iterable[tuple] | None = None,
              progress: Iterable[tuple] = ()) -> list[tuple[str, ...]]:
    """Remplaçant de `stubs.make_plan` : `Agent(state, planner=make_plan)`."""
    return build_plan(state, allocation, knowledge, progress).plan


# ---------------------------------------------------------------- parallélisme
def depends(later: A.Action, earlier: A.Action) -> bool:
    """Vrai si `later` doit rester après `earlier` (lien causal ou interférence)."""
    return bool(earlier.add & later.preconditions      # earlier produit une précondition
                or later.delete & earlier.preconditions  # later détruirait une précondition
                or earlier.delete & later.preconditions
                or earlier.add & later.delete
                or earlier.delete & later.add)


def schedule(actions: list[A.Action]) -> list[list[A.Action]]:
    """Regroupe un plan valide en étapes : les actions d'une même étape sont
    indépendantes et peuvent être exécutées en parallèle."""
    levels: list[int] = []
    for j, action in enumerate(actions):
        preds = [levels[i] for i in range(j) if depends(action, actions[i])]
        levels.append(max(preds, default=-1) + 1)
    stages: list[list[A.Action]] = [[] for _ in range(max(levels, default=-1) + 1)]
    for level, action in zip(levels, actions):
        stages[level].append(action)
    return stages


def format_plan(plan: Iterable[tuple[str, ...]]) -> str:
    return " -> ".join(f"{a[0]}({','.join(a[1:])})" for a in plan) or "(plan vide)"
