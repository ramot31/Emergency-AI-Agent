"""Uniform Cost Search : développe toujours l'état de plus petit coût accumulé g(n).
Optimal car tous les coûts d'action sont strictement positifs."""
from __future__ import annotations

from search.best_first import DEFAULT_MAX_EXPANSIONS, SearchResult, best_first_search
from search.search_problem import AllocationProblem


def uniform_cost_search(problem: AllocationProblem,
                        max_expansions: int = DEFAULT_MAX_EXPANSIONS) -> SearchResult:
    return best_first_search(problem, lambda g, h: g, "UCS",
                             use_heuristic=False, max_expansions=max_expansions)
