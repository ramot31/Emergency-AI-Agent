"""Tests du Bloc 5 (Membre 6) : actions STRIPS, planificateur, validateur, parallélisme."""
import pytest

from agent import Agent
from interface import load_scenario
from kb import reason
from planning import actions as A
from planning.plan_validator import invariant_errors, validate_plan, validate_schedule
from planning.planner import build_plan, depends, make_plan, schedule
from search.allocation import search_allocation

SCENARIO = "scenarios/scenario_complet.json"
ALLOC_P1 = {"P1": {"doctor": "D1", "bed": "ICU1", "room": None, "icu": True, "urgent": True}}
KNOW_P1 = {("CriticalRisk", "P1"), ("RequiresICU", "P1"), ("RequiresUrgentEvaluation", "P1")}
ALLOC_MULTI = {
    "P2": {"doctor": "D2", "bed": "E1", "room": None, "icu": False, "urgent": False},
    "P1": {"doctor": "D1", "bed": "ICU1", "room": "R1", "icu": True, "urgent": True},
}


@pytest.fixture
def state():
    return load_scenario(SCENARIO)


def names(plan):
    return [step[0] for step in plan]


# ------------------------------------------------------------------ actions (exemples du sujet)
def test_assign_doctor_preconditions_and_effects():
    action = A.assign_doctor("P1", "D1")
    assert {("PatientWaiting", "P1"), ("Available", "D1")} <= action.preconditions
    assert {("DoctorAssigned", "P1", "D1"), ("NotAvailable", "D1")} <= action.add
    assert ("Available", "D1") in action.delete


def test_reserve_icu_bed_requires_critical_risk():
    action = A.reserve_icu_bed("P1", "ICU1")
    assert {("CriticalRisk", "P1"), ("Available", "ICU1")} <= action.preconditions
    assert {("PatientAssignedToICU", "P1"), ("NotAvailable", "ICU1")} <= action.add


def test_inapplicable_action_raises_and_names_missing_fluent():
    with pytest.raises(A.PreconditionError, match=r"Available\(D1\)"):
        A.assign_doctor("P1", "D1").apply(frozenset(
            {("Patient", "P1"), ("PatientWaiting", "P1"), ("Doctor", "D1")}))


# ------------------------------------------------------------------ critère « terminé »
def test_p1_plan_is_valid_and_ordered(state):
    result = build_plan(state, ALLOC_P1, KNOW_P1)
    assert result.plan == [
        ("AssignDoctor", "P1", "D1"), ("ReserveICUBed", "P1", "ICU1"),
        ("UrgentEvaluation", "P1"), ("TransferPatient", "P1", "ICU1"),
        ("StartMonitoring", "P1"), ("ReEvaluate", "P1")]
    report = validate_plan(result.plan, state, KNOW_P1, goal=result.goal)
    assert report.valid, report.summary()


def test_planner_and_validator_do_not_modify_the_state(state):
    version = state.version
    result = build_plan(state, ALLOC_P1, KNOW_P1)
    validate_plan(result.plan, state, KNOW_P1)
    assert state.version == version and not state.assignments


def test_strips_transition_matches_environment_after_each_action(state):
    """Cohérence plan / environnement : S' calculé par STRIPS == S' relu dans l'environnement."""
    result = build_plan(state, ALLOC_MULTI, KNOW_P1)
    known, progress = set(KNOW_P1), set()
    for action in result.actions:
        before = A.planning_fluents(state, known, progress)
        expected = action.apply(before)
        A.apply_to_environment(action, state)
        progress = A.progress_of(expected)
        assert A.planning_fluents(state, known, progress) == expected, action.label()
        assert not invariant_errors(state)


# ------------------------------------------------------------------ le validateur refuse
@pytest.mark.parametrize("plan, missing", [
    ([("AssignDoctor", "P1", "D1"), ("UrgentEvaluation", "P1"),
      ("TransferPatient", "P1", "ICU1")], "BedAssigned(P1,ICU1)"),
    ([("AssignDoctor", "P1", "D1"), ("ReserveICUBed", "P1", "ICU1"),
      ("TransferPatient", "P1", "ICU1")], "ReadyForTransfer(P1)"),
    ([("AssignDoctor", "P1", "D1"), ("AssignDoctor", "P2", "D1")], "Available(D1)"),
    ([("ReserveICUBed", "P2", "ICU1")], "CriticalRisk(P2)"),
    ([("StartMonitoring", "P1")], "HasDoctor(P1)"),
])
def test_validator_rejects_broken_plans(state, plan, missing):
    report = validate_plan(plan, state, KNOW_P1)
    assert not report.valid and report.failed_index == len(plan) - 1
    assert missing in report.summary()


def test_validator_detects_unmet_goal(state):
    result = build_plan(state, ALLOC_P1, KNOW_P1)
    report = validate_plan(result.plan[:-2], state, KNOW_P1, goal=result.goal)
    assert not report.valid and "MonitoringActive(P1)" in report.unmet_goals


def test_validator_rejects_unknown_action_and_resource(state):
    assert not validate_plan([("Teleport", "P1")], state).valid
    assert not validate_plan([("ReleaseResource", "P1", "ZZZ")], state).valid


def test_plan_becomes_invalid_when_icu_goes_out_of_service(state):
    plan = build_plan(state, ALLOC_P1, KNOW_P1).plan
    state.set_available("ICU1", False)
    report = validate_plan(plan, state, KNOW_P1)
    assert not report.valid and "Available(ICU1)" in report.summary()


# ------------------------------------------------------------------ plusieurs patients
def test_multi_patient_plan_follows_priority_without_conflict(state):
    result = build_plan(state, ALLOC_MULTI, KNOW_P1)
    assert result.actions[0].patient == "P1"          # critique d'abord, même listé en second
    taken = [a.args[1] for a in result.actions
             if a.name in ("AssignDoctor", "ReserveBed", "ReserveICUBed", "AssignRoom")]
    assert len(taken) == len(set(taken))
    assert validate_plan(result.plan, state, KNOW_P1, goal=result.goal).valid


def test_parallel_schedule_is_sound(state):
    result = build_plan(state, ALLOC_MULTI, KNOW_P1)
    stages = schedule(result.actions)
    assert sum(len(s) for s in stages) == len(result.actions)
    assert len(stages) < len(result.actions)                    # du parallélisme existe
    assert {"P1", "P2"} <= {a.patient for a in stages[0]}
    assert validate_schedule(stages, A.planning_fluents(state, KNOW_P1))
    for stage in stages:
        assert not any(depends(x, y) for i, x in enumerate(stage) for y in stage[:i])


def test_schedule_validator_rejects_dependent_actions_in_same_stage(state):
    bad = [[A.assign_doctor("P1", "D1"), A.urgent_evaluation("P1")]]
    assert not validate_schedule(bad, A.planning_fluents(state, KNOW_P1))


def test_unreachable_patient_is_explained_and_nothing_reserved(state):
    alloc = {"P2": {"doctor": "D2", "bed": "ICU1", "room": None, "icu": True, "urgent": False}}
    result = build_plan(state, alloc, knowledge=set())        # P2 n'est pas critique
    assert result.plan == [] and "CriticalRisk(P2)" in result.unplanned["P2"]


def test_patient_without_bed_requirement(state):
    alloc = {"P3": {"doctor": "D2", "bed": None, "room": "R1", "icu": False, "urgent": False}}
    result = build_plan(state, alloc, knowledge=set())
    assert names(result.plan) == ["AssignDoctor", "AssignRoom", "StartMonitoring"]


# ------------------------------------------------------------------ libération
def test_release_comes_before_reassigning_the_same_resource(state):
    state.assign("P2", doctor="D1", bed="E1")
    result = build_plan(state, ALLOC_P1, KNOW_P1)
    assert result.plan.index(("ReleaseResource", "P2", "D1")) < \
        result.plan.index(("AssignDoctor", "P1", "D1"))
    assert ("ReleaseResource", "P2", "E1") not in result.plan   # E1 n'est demandé par personne


def test_releasing_a_broken_resource_does_not_make_it_available(state):
    state.assign("P1", doctor="D1")
    state.set_available("D1", False)
    action = A.ground(("ReleaseResource", "P1", "D1"), state)
    assert ("Available", "D1") not in action.add
    A.apply_to_environment(action, state)
    assert not state.doctors["D1"].available and "P1" not in state.assignments


# ------------------------------------------------------------------ intégration orchestrateur M1
def test_make_plan_plugs_into_member1_agent():
    agent = Agent(load_scenario(SCENARIO), reasoner=reason, searcher=search_allocation,
                  planner=make_plan)
    agent.cycle()
    assert ("ReserveICUBed", "P1", "ICU1") in agent.plan
    assert names(agent.plan).index("ReserveICUBed") < names(agent.plan).index("TransferPatient")
    agent.execute_next()
    agent.execute_next()
    agent.handle_event({"type": "resource_unavailable", "id": "ICU1"})
    agent.run_plan()
    assert agent.state.assignments["P1"]["bed"] != "ICU1"
