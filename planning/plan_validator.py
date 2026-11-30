"""Bloc 5 (Membre 6) - Validateur de plan : rejoue le plan sur l'état courant.

Avertissement : prototype pédagogique de simulation, sans aucun usage médical réel.

Le validateur ne fait pas confiance au planificateur. Sur une COPIE de l'environnement,
pour chaque action il :
1. reconstruit l'état de planification à partir de l'environnement réel simulé,
2. vérifie chaque précondition,
3. applique l'action à l'environnement (`State.assign` refuse une ressource occupée),
4. vérifie les invariants (une ressource = un patient, ressource affectée non disponible).
À la fin, il vérifie que le but est atteint.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable

from facts import fact_str
from planning import actions as A


@dataclass
class StepReport:
    index: int
    action: str
    ok: bool
    errors: list[str] = field(default_factory=list)


@dataclass
class ValidationReport:
    valid: bool = True
    steps: list[StepReport] = field(default_factory=list)
    failed_index: int | None = None
    errors: list[str] = field(default_factory=list)
    unmet_goals: list[str] = field(default_factory=list)
    final_fluents: frozenset = frozenset()
    final_state: Any = None

    def fail(self, index: int | None, messages: list[str]) -> None:
        self.valid = False
        self.errors += messages
        if self.failed_index is None:
            self.failed_index = index

    def summary(self) -> str:
        if self.valid:
            return f"plan VALIDE : {len(self.steps)} actions rejouées, préconditions toutes vraies"
        where = f" à l'action n°{self.failed_index + 1}" if self.failed_index is not None else ""
        return f"plan INVALIDE{where} : " + " ; ".join(self.errors)

    def format_table(self) -> str:
        lines = [f"{s.index + 1:>3}. {'OK   ' if s.ok else 'ECHEC'} {s.action}"
                 + ("" if s.ok else "  <- " + " ; ".join(s.errors)) for s in self.steps]
        return "\n".join(lines + [self.summary()])


def invariant_errors(state: Any) -> list[str]:
    """Cohérence de l'environnement : pas de double affectation, pas d'affectée libre."""
    owners: dict[str, list[str]] = {}
    for pid, held in state.assignments.items():
        for rid in held.values():
            owners.setdefault(rid, []).append(pid)
    errors = [f"{rid} affecté à plusieurs patients {pids}"
              for rid, pids in owners.items() if len(pids) > 1]
    errors += [f"{rid} affecté mais encore marqué disponible"
               for rid in owners if state._resource(rid).available]
    return errors


def validate_plan(plan: Iterable[tuple[str, ...]], state: Any,
                  knowledge: Iterable[tuple] = (), progress: Iterable[tuple] = (),
                  goal: Iterable[tuple] | None = None) -> ValidationReport:
    """Rejoue `plan` (tuples du contrat n°8) sur une copie de `state`."""
    sim, known, done = state.copy(), set(knowledge), set(progress)
    report = ValidationReport()
    for i, step in enumerate(plan):
        label = f"{step[0]}({','.join(step[1:])})"
        fluents = A.planning_fluents(sim, known, done)
        try:
            action = A.ground(step, sim, known)
            missing = action.missing(fluents)
            if missing:
                raise A.PreconditionError(action, missing)
            A.apply_to_environment(action, sim)
        except (ValueError, KeyError, TypeError) as exc:
            report.steps.append(StepReport(i, label, False, [str(exc)]))
            report.fail(i, [str(exc)])
            break                       # on ne continue jamais un plan invalide
        done = A.progress_of(action.apply(fluents))
        broken = invariant_errors(sim)
        report.steps.append(StepReport(i, label, not broken, broken))
        if broken:
            report.fail(i, broken)
            break
    report.final_state = sim
    report.final_fluents = A.planning_fluents(sim, known, done)
    if goal is not None and report.valid:
        report.unmet_goals = sorted(fact_str(f) for f in set(goal) - report.final_fluents)
        if report.unmet_goals:
            report.fail(None, ["but non atteint : " + ", ".join(report.unmet_goals)])
    return report


def validate_schedule(stages: list[list[A.Action]], start: frozenset) -> bool:
    """Vérifie le parallélisme : dans chaque étape, toutes les actions sont applicables
    au début de l'étape et l'ordre d'exécution ne change pas le résultat."""
    current = start
    for stage in stages:
        if not all(a.applicable(current) for a in stage):
            return False
        results = []
        for ordering in (stage, list(reversed(stage))):
            s = current
            for action in ordering:
                if not action.applicable(s):
                    return False
                s = action.apply(s)
            results.append(s)
        if results[0] != results[1]:
            return False
        current = results[0]
    return True
