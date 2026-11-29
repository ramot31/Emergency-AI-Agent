"""A* : f(n) = g(n) + h(n), avec h = AllocationProblem.heuristic.

Heuristique (documentée dans docs/rapport_bloc4.md) : pour chaque créneau restant,
coût minimal possible (affectation idéale, affectation dégradée ou attente) avec les
ressources encore libres, en ignorant qu'une ressource ne peut servir qu'un patient.
- Admissible : c'est le coût optimal d'un problème relâché, donc h(n) <= h*(n).
- Cohérente : h(n) <= c(n,a) + h(n'), car le créneau décidé coûte au moins son minimum
  et les ressources libres de n' sont un sous-ensemble de celles de n.
A* est donc optimal et ne réouvre jamais un état.
"""
from __future__ import annotations

from search.best_first import DEFAULT_MAX_EXPANSIONS, SearchResult, best_first_search
from search.search_problem import AllocationProblem


def astar_search(problem: AllocationProblem,
                 max_expansions: int = DEFAULT_MAX_EXPANSIONS) -> SearchResult:
    return best_first_search(problem, lambda g, h: g + h, "A*",
                             use_heuristic=True, max_expansions=max_expansions)


def greedy_search(problem: AllocationProblem,
                  max_expansions: int = DEFAULT_MAX_EXPANSIONS) -> SearchResult:
    """Recherche gloutonne (f = h), 3e algorithme pour la comparaison : rapide, non optimale."""
    return best_first_search(problem, lambda g, h: h, "Glouton",
                             use_heuristic=True, max_expansions=max_expansions)
