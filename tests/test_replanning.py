"""Tests du Bloc 6 (Membre 6) : détection du changement, replanification, scénarios."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

import demo_final
from interface import load_scenario
from planning.plan_validator import invariant_errors
from planning.replanning import DynamicAgent
from planning.scenarios import NAMES, run_scenario

SCENARIO = "scenarios/scenario_complet.json"
ROOT = Path(__file__).resolve().parent.parent


def new_agent(**kw):
    return DynamicAgent(load_scenario(SCENARIO), echo=False, **kw)


def log(agent):
    return "\n".join(agent.journal)


def executed(agent):
    return [line.removeprefix("[EXEC] ") for line in agent.journal if line.startswith("[EXEC]")]


@pytest.fixture(scope="module")
def runs():
    """Les quatre scénarios, joués une fois avec les vrais modèles ML et DL."""
    return {name: run_scenario(name, echo=False) for name in NAMES}


# ------------------------------------------------------------------ critère « terminé »
def test_icu_unavailable_is_detected_kb_updated_and_new_valid_plan_logged():
    agent = new_agent()
    agent.cycle()
    old_plan = list(agent.plan)
    agent.execute(2)
    agent.handle_event({"type": "icu_unavailable", "id": "ICU1"})   # nom du contrat n°9
    assert agent.plan_is_obsolete()
    assert not agent.kb.contains(("Available", "ICU1"))
    agent.execute_next()
    text = log(agent)
    assert "[INVALIDATION] TransferPatient(P1,ICU1)" in text and "InService(ICU1)" in text
    assert "[INVALIDATION] affectation P1 -> ICU1 caduque" in text
    assert agent.plan != old_plan and agent.validation.valid
    assert text.count("[VALIDATION] plan VALIDE") == 2
    assert agent.plan[0] == ("ReleaseResource", "P1", "ICU1")
    assert not any("ICU1" in step for step in agent.plan[1:])
    agent.run_plan()
    assert agent.state.assignments["P1"]["bed"] in ("E1", "E2")
    assert not agent.state.beds["ICU1"].available


def test_obsolete_plan_is_never_continued():
    agent = new_agent()
    agent.cycle()
    agent.execute(2)
    agent.handle_event({"type": "resource_unavailable", "id": "ICU1"})
    mark = len(agent.journal)
    agent.execute_next()
    after = agent.journal[mark:]
    assert after[0].startswith("[CHANGEMENT]")
    assert not any(line.startswith("[EXEC]") for line in after)   # d'abord replanifier


def test_direct_state_change_is_detected_by_version():
    agent = new_agent()
    agent.cycle()
    agent.state.set_available("D1", False)          # sans passer par handle_event
    agent.run_plan()
    assert agent.replans == 1
    assert agent.state.assignments["P1"]["doctor"] == "D2"


def test_change_after_plan_completion_still_triggers_replanning():
    agent = new_agent()
    agent.cycle()
    agent.run_plan()
    agent.handle_event({"type": "resource_unavailable", "id": "ICU1"})
    agent.run_plan()
    assert agent.replans == 1 and agent.state.assignments["P1"]["bed"] != "ICU1"


def test_no_event_means_no_replanning():
    agent = new_agent()
    agent.cycle()
    agent.run_plan()
    assert agent.cycles == 1 and agent.replans == 0 and agent.execute_next() is False


def test_execute_before_any_cycle_does_nothing():
    assert new_agent().execute_next() is False


def test_irrelevant_event_keeps_stable_care_untouched():
    agent = new_agent()
    agent.cycle()
    agent.run_plan()
    before = {p: dict(a) for p, a in agent.state.assignments.items()}
    agent.handle_event({"type": "resource_unavailable", "id": "E2"})     # lit inutilisé
    agent.run_plan()
    assert agent.state.assignments == before and agent.plan == []


# ------------------------------------------------------------------ scénarios dynamiques
def test_scenario_a_new_critical_patient_and_icu_lost(runs):
    agent = runs["a"]
    text = log(agent)
    assert "CriticalRisk(P4)" in text and "InService(ICU1)" in text
    held = agent.state.assignments
    assert {"P1", "P4"} <= set(held) and "P2" not in held       # les critiques d'abord
    assert held["P1"]["bed"] != held["P4"]["bed"]
    assert "aucun lit USI libre" in text
    assert ("MonitoringActive", "P4") in agent.progress


def test_scenario_b_deterioration_changes_requirements_and_plan(runs):
    agent = runs["b"]
    text = log(agent)
    assert "DL_Risk(P1,Medium," in text
    assert "re-inférence P1 : Medium" in text and "-> Critical" in text
    assert "nouvelles conclusions : CriticalRisk(P1), RequiresICU(P1)" in text
    actions = executed(agent)
    assert actions.index("ReserveBed(P1,E1)") < actions.index("ReleaseResource(P1,E1)") \
        < actions.index("ReserveICUBed(P1,ICU1)") < actions.index("TransferPatient(P1,ICU1)")
    assert agent.state.assignments["P1"]["bed"] == "ICU1" and agent.replans == 2


def test_kb_log_does_not_report_rederived_facts_as_lost(runs):
    lost = [line for line in runs["b"].journal if "retirés / invalidés" in line]
    assert "CriticalRisk(P1)" not in lost[-1]          # toujours vrai après la mesure t5


def test_scenario_c_doctor_lost_then_back(runs):
    agent = runs["c"]
    text = log(agent)
    assert "[INVALIDATION] UrgentEvaluation(P1)" in text and "HasDoctor(P1)" in text
    actions = executed(agent)
    first = actions.index("ReleaseResource(P1,D1)")
    assert actions[first + 1] == "AssignDoctor(P1,D2)"
    assert "ReleaseResource(P1,D2)" in actions[first + 1:]
    assert agent.state.assignments["P1"] == {"doctor": "D1", "bed": "ICU1", "room": "R1",
                                             "equipment": "M1"}
    assert agent.state.assignments["P2"]["doctor"] == "D2"


def test_end_to_end_shows_the_whole_chain(runs):
    text = log(runs["complet"])
    for marker in ("[SAISIE] P1", "[ML] ML_Risk(P1", "[DL] DL_Risk(P1,Critical",
                   "CriticalRisk(P1) -> RequiresICU(P1)", "[RESOLUTION] Résultat : PROUVÉ",
                   "comparaison UCS", "comparaison A*", "[RECHERCHE] allocation A*",
                   "[PLAN] AssignDoctor(P1,D1) -> ReserveICUBed(P1,ICU1)",
                   "[VALIDATION] plan VALIDE", "[EVENEMENT]", "[CHANGEMENT]", "[BILAN]",
                   "aucun diagnostic ni usage médical réel"):
        assert marker in text, marker


@pytest.mark.parametrize("name", NAMES)
def test_scenarios_end_coherent(runs, name):
    agent = runs[name]
    assert not invariant_errors(agent.state) and agent.validation.valid
    assert not agent.plan_is_obsolete() and agent.step == len(agent.plan)
    for held in agent.state.assignments.values():
        assert not set(held.values()) & agent.state.out_of_service


# ------------------------------------------------------------------ préemption et pénuries
def test_higher_priority_patient_preempts_a_stable_lower_priority_one():
    agent = new_agent()
    agent.cycle()
    agent.run_plan()                                         # P1 (D1) et P2 (D2) installés
    agent.handle_event({"type": "resource_unavailable", "id": "D1"})
    agent.run_plan()
    assert "[PREEMPTION] P2" in log(agent)
    assert agent.state.assignments["P1"]["doctor"] == "D2"
    assert ("MonitoringActive", "P2") not in agent.progress
    actions = executed(agent)
    assert actions.index("ReleaseResource(P2,D2)") < actions.index("AssignDoctor(P1,D2)")


def test_equal_priority_does_not_preempt():
    agent = new_agent()
    agent.cycle()
    agent.run_plan()
    p4 = {"id": "P4", "age": 65, "heart_rate": 140, "systolic_bp": 80, "spo2": 85,
          "temperature": 38.5, "resp_rate": 30, "symptoms": ["ChestPain"]}
    agent.handle_event({"type": "new_patient", "patient": p4})
    agent.run_plan()
    assert agent.state.assignments["P1"] == {"doctor": "D1", "bed": "ICU1", "room": "R1",
                                             "equipment": "M1"}


def test_total_doctor_shortage_does_not_crash_and_recovers():
    agent = new_agent()
    agent.cycle()
    agent.run_plan()
    for rid in ("D1", "D2"):
        agent.handle_event({"type": "resource_unavailable", "id": rid})
    agent.run_plan()
    assert agent.validation.valid and "aucun médecin libre" in log(agent)
    assert not any("doctor" in held for held in agent.state.assignments.values())
    assert ("MonitoringActive", "P1") not in agent.progress
    agent.handle_event({"type": "resource_available", "id": "D2"})
    agent.run_plan()
    assert agent.state.assignments["P1"]["doctor"] == "D2"
    assert ("MonitoringActive", "P1") in agent.progress


def test_resource_available_does_not_free_an_assigned_resource():
    agent = new_agent()
    agent.cycle()
    agent.run_plan()
    agent.handle_event({"type": "resource_available", "id": "ICU1"})
    assert not agent.state.beds["ICU1"].available
    assert not invariant_errors(agent.state)


def test_icu_repaired_is_given_back_to_the_critical_patient():
    agent = new_agent()
    agent.cycle()
    agent.handle_event({"type": "resource_unavailable", "id": "ICU1"})
    agent.run_plan()
    agent.handle_event({"type": "resource_available", "id": "ICU1"})
    agent.run_plan()
    assert agent.state.assignments["P1"]["bed"] == "ICU1"


@pytest.mark.parametrize("cut", range(0, 13))
def test_icu_failure_at_any_step_of_the_plan(cut):
    """Quel que soit le moment de la panne, l'agent reste cohérent."""
    agent = new_agent()
    agent.cycle()
    agent.execute(cut)
    agent.handle_event({"type": "resource_unavailable", "id": "ICU1"})
    while agent.execute_next():
        assert not invariant_errors(agent.state) or agent.plan_is_obsolete()
    assert not invariant_errors(agent.state)
    assert agent.state.assignments["P1"]["bed"] in ("E1", "E2")
    assert ("MonitoringActive", "P1") in agent.progress


@pytest.mark.parametrize("cut", range(0, 13))
def test_monitor_failure_at_any_step_of_the_plan(cut):
    """Panne du moniteur à n'importe quel moment : P1 est surveillé sans lui, état cohérent."""
    agent = new_agent()
    agent.cycle()
    agent.execute(cut)
    agent.handle_event({"type": "resource_unavailable", "id": "M1"})
    while agent.execute_next():
        assert not invariant_errors(agent.state) or agent.plan_is_obsolete()
    assert not invariant_errors(agent.state)
    assert "equipment" not in agent.state.assignments["P1"]
    assert ("MonitoringActive", "P1") in agent.progress


# ------------------------------------------------------------------ démo reproductible
def _journal_in_subprocess(seed: str) -> str:
    code = ("from planning.scenarios import run_scenario\n"
            "for n in ('a', 'b', 'c'):\n"
            "    print('\\n'.join(run_scenario(n, echo=False).journal))")
    env = dict(os.environ, PYTHONHASHSEED=seed, PYTHONIOENCODING="utf-8")
    return subprocess.run([sys.executable, "-W", "ignore", "-c", code], cwd=ROOT, env=env,
                          capture_output=True, text=True, encoding="utf-8", check=True).stdout


def test_scenarios_are_reproducible_across_processes():
    assert _journal_in_subprocess("1") == _journal_in_subprocess("2")


def test_demo_script_writes_a_journal(tmp_path, capsys):
    assert demo_final.main(["-s", "c", "--silencieux", "--journaux", str(tmp_path)]) == 0
    assert "[BILAN]" in (tmp_path / "journal_c_medecin_indisponible.txt").read_text("utf-8")
    assert "Scénario c terminé" in capsys.readouterr().out
