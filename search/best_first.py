"""Moteur générique de recherche meilleur-d'abord (graph search) partagé par UCS, A*, glouton.

Chaque algorithme ne diffère que par sa fonction d'évaluation f(n) :
  UCS : f = g      A* : f = g + h      Glouton : f = h
"""
from __future__ import annotations

import heapq
import itertools
import math
import time
from dataclasses import dataclass, field
from typing import Callable

from search.search_problem import Action, AllocationProblem, AllocState

EvalFn = Callable[[float, float], float]      # (g, h) -> f
DEFAULT_MAX_EXPANSIONS = 500_000
_EPS = 1e-9


@dataclass
class SearchResult:
    algorithm: str
    solved: bool
    cost: float = math.inf
    actions: tuple[Action, ...] = ()
    expanded: int = 0              # états explorés (retirés de la frontière et développés)
    generated: int = 0             # états ajoutés à la frontière
    max_frontier: int = 0
    elapsed_s: float = 0.0
    message: str = ""
    extra: dict = field(default_factory=dict)


def best_first_search(problem: AllocationProblem, evaluate: EvalFn, name: str,
                      use_heuristic: bool,
                      max_expansions: int = DEFAULT_MAX_EXPANSIONS) -> SearchResult:
    t0 = time.perf_counter()
    start = problem.initial_state()
    h0 = problem.heuristic(start) if use_heuristic else 0.0
    tie = itertools.count()
    # (f, -profondeur, ordre d'insertion, g, état) : à f égal on préfère le plus profond
    frontier: list[tuple[float, int, int, float, AllocState]] = [
        (evaluate(0.0, h0), 0, next(tie), 0.0, start)]
    best_g: dict[tuple, float] = {start.key: 0.0}
    expanded, generated, max_frontier = 0, 1, 1

    while frontier:
        _, _, _, g, state = heapq.heappop(frontier)
        if g > best_g.get(state.key, math.inf) + _EPS:
            continue                                   # entrée périmée (meilleur chemin connu)
        if problem.is_goal(state):
            return SearchResult(name, True, g, state.actions, expanded, generated,
                                max_frontier, time.perf_counter() - t0)
        expanded += 1
        if expanded > max_expansions:
            return SearchResult(name, False, math.inf, (), expanded, generated, max_frontier,
                                time.perf_counter() - t0,
                                f"limite de {max_expansions} expansions atteinte")
        for action in problem.actions(state):
            child = problem.result(state, action)
            g2 = g + action.cost
            if g2 + _EPS < best_g.get(child.key, math.inf):
                best_g[child.key] = g2
                h = problem.heuristic(child) if use_heuristic else 0.0
                heapq.heappush(frontier, (evaluate(g2, h), -child.next_slot, next(tie), g2, child))
                generated += 1
        max_frontier = max(max_frontier, len(frontier))

    return SearchResult(name, False, math.inf, (), expanded, generated, max_frontier,
                        time.perf_counter() - t0, "frontière vide : aucun but atteignable")
