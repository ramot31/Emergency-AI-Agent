"""Équipements (moniteur) de bout en bout : faits, règle R29, recherche, plan, replanification."""
from environment import Equipment
from facts import state_to_facts
from interface import load_scenario
from kb import KnowledgeBase
from planning import actions as A
from planning.plan_validator import validate_plan
from planning.planner import build_plan
from planning.scenarios import run_script
from requirements_export import export_search_requirements
from resolution import resolve_query
from search.allocation import search_allocation

SCENARIO = "scenarios/scenario_complet.json"
P1_CRITICAL = {"priority": 3, "icu": True, "specialty": "Cardiology", "equipment": "Monitor"}


def test_faits_symboliques_des_equipements():
    facts = set(state_to_facts(load_scenario(SCENARIO)))
    assert {("Equipment", "M1"), ("EquipmentType", "M1", "Monitor"), ("Available", "M1")} <= facts


def test_r29_derive_le_besoin_de_moniteur_et_l_exporte():
    kb = KnowledgeBase()
    kb.load_state_facts(state_to_facts(load_scenario(SCENARIO)) + [("DL_Risk", "P1", "Critical", 0.91)])
    kb.recompute()
    assert kb.contains(("RequiresEquipment", "P1", "Monitor"))
    req = export_search_requirements(kb)
    assert req["P1"]["equipment"] == "Monitor" and req["P2"]["equipment"] is None


def test_resolution_prouve_le_besoin_de_moniteur():
    facts = state_to_facts(load_scenario(SCENARIO)) + [("CriticalRisk", "P1")]
    assert resolve_query(("RequiresEquipment", "P1", "Monitor"), facts).proved


def test_recherche_attribue_le_moniteur():
    alloc, unsat = search_allocation(load_scenario(SCENARIO), {"P1": P1_CRITICAL})
    assert alloc["P1"]["equipment"] == "M1" and unsat == []


def test_recherche_signale_l_absence_de_moniteur_et_ignore_un_autre_type():
    state = load_scenario(SCENARIO)
    state.set_available("M1", False)
    state.add_resource("equipment", Equipment("V1", "Ventilator"))
    alloc, unsat = search_allocation(state, {"P1": P1_CRITICAL})
    assert alloc["P1"]["equipment"] is None
    assert ("P1", "equipment:Monitor") in unsat


def test_plan_affecte_le_moniteur_avant_la_surveillance():
    state = load_scenario(SCENARIO)
    alloc = {"P1": {"doctor": "D1", "bed": "ICU1", "room": None, "equipment": "M1",
                    "icu": True, "urgent": True}}
    knowledge = {("CriticalRisk", "P1"), ("RequiresICU", "P1"), ("RequiresUrgentEvaluation", "P1")}
    result = build_plan(state, alloc, knowledge)
    names = [a.name for a in result.actions]
    assert names.index("AssignEquipment") < names.index("StartMonitoring")
    assert validate_plan(result.plan, state, knowledge).valid
    A.apply_to_environment(A.assign_equipment("P1", "M1"), state)
    assert state.assignments["P1"]["equipment"] == "M1" and not state.equipment["M1"].available


def test_panne_puis_reparation_du_moniteur():
    script = {"titre": "moniteur", "initial": SCENARIO, "phases": [
        {"titre": "panne", "executer": None, "evenements": [{"type": "resource_unavailable", "id": "M1"}]},
        {"titre": "réparation", "executer": None, "evenements": [{"type": "resource_available", "id": "M1"}]}]}
    agent = run_script(script, echo=False)
    journal = "\n".join(agent.journal)
    assert "P1 : équipement M1 indisponible" in journal
    assert "P1 : un équipement Monitor est disponible" in journal
    assert agent.state.assignments["P1"]["equipment"] == "M1"
    assert agent.replans == 2
