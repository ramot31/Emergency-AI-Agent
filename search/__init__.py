"""Bloc 4 - Recherche et allocation des ressources (Membre 5).

Usage dans l'agent :
    from search import search_allocation
    Agent(state, searcher=search_allocation)
"""
from search.allocation import explain, search_allocation, search_allocation_ucs, solve

__all__ = ["search_allocation", "search_allocation_ucs", "solve", "explain"]
