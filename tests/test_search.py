"""Tests du Bloc 4 (Membre 5) : formulation, UCS, A*, heuristique, pénuries, intégration agent."""
import pytest

import stubs as S
from agent import Agent
from interface import load_scenario
from search.allocation import build_problem, explain, search_allocation, solve, to_contract
from search.astar import astar_search
from search.experiments import generate_problem
from search.search_problem import (AllocationProblem, Requirement, Resource,
                                   normalize_requirement)
from search.ucs import uniform_cost_search

SCENARIO = "scenarios/scenario_complet.json"
REQ_P123 = {
    "P1": {"priority": 3, "icu": True, "specialty": "Cardiology"},
    "P2": {"priority": 1, "icu": False, "specialty": None},
    "P3": {"priority": 1, "icu": False, "specialty": None},
}


@pytest.fixture
def state():
    return load_scenario(SCENARIO)


def _req(pid, prio, icu=False, spec=None, bed="Emergency", room=False):
    return Requirement(pid, prio, icu, spec, (spec,) if spec else (), "ICU" if icu else bed, room)


# ------------------------------------------------------------------ normalisation
def test_normalize_accepts_agent_m2_and_french_contract():
    short = normalize_requirement("P1", {"priority": 3, "icu": True, "specialty": "Cardiology"})
    french = normalize_requirement("P1", {"priorité": 1, "usi": "oui", "spécialité": "Cardiology",
                                          "type_lit": "ICU", "salle_examen": "oui"})
    m2 = normalize_requirement("P3", {"priority": 1, "icu": False, "specialty": "General",
                                      "bed_type": None, "exam_room": True})
    assert (short.priority, short.bed_type, short.exam_room) == (3, "ICU", False)
    assert (french.priority, french.icu, french.exam_room) == (3, True, True)
    assert m2.bed_type is None and m2.exam_room


def test_normalize_rejects_missing_or_invalid_priority():
    with pytest.raises(ValueError):
        normalize_requirement("P1", {"icu": True})
    with pytest.raises(ValueError):
        normalize_requirement("P1", {"priority": 7})


# ------------------------------------------------------------------ critère "terminé"
def test_ucs_and_astar_same_optimal_allocation_astar_explores_less(state):
    problem = build_problem(state, REQ_P123)
    ucs, astar = uniform_cost_search(problem), astar_search(problem)
    assert ucs.solved and astar.solved
    assert ucs.cost == pytest.approx(astar.cost)
    assert [a.label() for a in ucs.actions] == [a.label() for a in astar.actions]
    assert astar.expanded < ucs.expanded


def test_p1_gets_icu_and_cardiologist_and_constraints_hold(state):
    alloc, unsat = search_allocation(state, REQ_P123)
    assert alloc["P1"]["bed"] == "ICU1" and alloc["P1"]["doctor"] == "D1" and alloc["P1"]["icu"]
    used = [rid for a in alloc.values() for rid in (a["doctor"], a["bed"], a["room"]) if rid]
    assert len(used) == len(set(used))                       # une ressource = un patient
    assert all(not a["icu"] for pid, a in alloc.items() if pid != "P1")
    assert ("P3", "doctor") in unsat                           # 2 médecins pour 3 patients


def test_result_feeds_stub_planner(state):
    alloc, _ = search_allocation(state, REQ_P123)
    plan = S.make_plan(state, alloc)
    assert ("AssignDoctor", "P1", "D1") in plan and ("ReserveICUBed", "P1", "ICU1") in plan


# ------------------------------------------------------------------ pénuries
def test_two_critical_one_icu_first_arrival_gets_icu_other_degraded():
    problem = AllocationProblem(
        [_req("P1", 3, icu=True), _req("P4", 3, icu=True)],
        [Resource("ICU1", "bed", "ICU"), Resource("E1", "bed", "Emergency"),
         Resource("D1", "doctor", "General"), Resource("D2", "doctor", "General")])
    alloc, unsat = to_contract(problem, solve(problem, "astar"))
    assert alloc["P1"]["bed"] == "ICU1" and alloc["P4"]["bed"] == "E1"
    assert unsat == [("P4", "ICU")]
    assert any("USI" in line for line in explain(unsat))


def test_critical_served_before_low_priority_when_one_doctor():
    problem = AllocationProblem([_req("P2", 1), _req("P1", 3, icu=True)],
                                [Resource("ICU1", "bed", "ICU"), Resource("E1", "bed", "Emergency"),
                                 Resource("D1", "doctor", "General")])
    alloc, unsat = to_contract(problem, solve(problem, "ucs"))
    assert alloc["P1"]["doctor"] == "D1" and "P2" not in alloc
    assert ("P2", "doctor") in unsat


def test_no_resources_gives_explicit_message():
    problem = AllocationProblem([_req("P1", 3, icu=True)], [])
    alloc, unsat = to_contract(problem, solve(problem))
    assert alloc == {} and set(unsat) == {("P1", "ICU"), ("P1", "doctor")}
    assert explain(unsat)[0].startswith("Aucune allocation complète")


def test_icu_not_wasted_on_low_priority_patient():
    problem = AllocationProblem([_req("P3", 1)], [Resource("ICU1", "bed", "ICU"),
                                                  Resource("D1", "doctor", "General")])
    alloc, _ = to_contract(problem, solve(problem))
    assert "P3" not in alloc or alloc["P3"]["bed"] != "ICU1"


def test_unknown_algorithm_rejected(state):
    with pytest.raises(ValueError):
        solve(build_problem(state, REQ_P123), "dfs")


# ------------------------------------------------------------------ heuristique
@pytest.mark.parametrize("n,seed", [(3, 0), (5, 1), (5, 3), (8, 2)])
def test_heuristic_admissible_and_consistent_on_optimal_path(n, seed):
    problem = generate_problem(n, seed)
    best = uniform_cost_search(problem)
    assert problem.heuristic(problem.initial_state()) <= best.cost + 1e-9
    st = problem.initial_state()
    for action in best.actions:
        child = problem.result(st, action)
        assert problem.heuristic(st) <= action.cost + problem.heuristic(child) + 1e-9
        st = child


@pytest.mark.parametrize("n,seed", [(3, s) for s in range(4)] + [(5, s) for s in range(4)])
def test_ucs_and_astar_agree_on_random_scenarios(n, seed):
    problem = generate_problem(n, seed)
    assert uniform_cost_search(problem).cost == pytest.approx(astar_search(problem).cost)


# ------------------------------------------------------------------ intégration agent
def test_agent_cycle_and_replanning_with_real_search(state):
    agent = Agent(state, ml=S.ml_predict, dl=S.dl_predict, searcher=search_allocation)
    agent.cycle()
    assert ("AssignDoctor", "P1", "D1") in agent.plan
    agent.execute_next()
    agent.handle_event({"type": "resource_unavailable", "id": "ICU1"})
    agent.run_plan()
    assert agent.state.beds["ICU1"].available is False
