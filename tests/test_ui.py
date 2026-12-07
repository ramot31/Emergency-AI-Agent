"""Interface : données synthétiques, validation des saisies, lecture du journal, exécution réelle."""
from __future__ import annotations

from pathlib import Path

import pytest

from ui import builder as B
from ui import journal as J
from ui.runner import run_custom, run_demo
from ui.synthetic import PROFILES, generate_hospitals, generate_patients

ROOT = Path(__file__).resolve().parent.parent
POOL = generate_patients()
HOSPITALS = generate_hospitals(POOL)


def patient(**over):
    base = {"id": "P9", "age": 50, "heart_rate": 90, "systolic_bp": 120, "spo2": 97,
            "temperature": 37.0, "resp_rate": 16, "symptoms": [], "history": []}
    return {**base, **over}


# ---------------------------------------------------------------- données synthétiques
def test_synthetic_pool_is_reproducible_and_valid():
    assert generate_patients() == POOL
    assert len(POOL) == 3 * len(PROFILES)
    ids = [item["patient"]["id"] for item in POOL]
    assert len(ids) == len(set(ids))
    for item in POOL:
        assert B.validate_patient(item["patient"]) == []
        last = item["patient"]["history"][-1]
        assert (last["hr"], last["bp"], last["spo2"]) == (
            item["patient"]["heart_rate"], item["patient"]["systolic_bp"], item["patient"]["spo2"])


def test_every_hospital_builds_a_valid_scenario():
    for hospital in HOSPITALS:
        state, events, _ = B.hospital_scenario(hospital, POOL)
        assert B.validate_events(events, state, [p["id"] for p in state["patients"]]) == []


# ---------------------------------------------------------------- validation
def test_validate_patient_rejects_bad_input():
    assert B.validate_patient(patient()) == []
    assert B.validate_patient(patient(), taken_ids=["P9"])
    assert B.validate_patient(patient(id="9 x"))
    assert B.validate_patient(patient(spo2=140))
    assert B.validate_patient(patient(symptoms=["Hiccups"]))
    assert B.validate_patient(patient(history=[{"hr": 90, "bp": 120}]))


def test_make_patient_appends_current_measurement_once():
    p = B.make_patient("P1", 60, 110, 90, 92, 37.5, 22, ["ChestPain"], [{"hr": 100, "bp": 100, "spo2": 95}])
    assert p["history"] == [{"hr": 100, "bp": 100, "spo2": 95}, {"hr": 110, "bp": 90, "spo2": 92}]
    again = B.make_patient("P1", 60, 110, 90, 92, 37.5, 22, [], p["history"])
    assert len(again["history"]) == 2


def test_resources_round_trip_and_need_a_doctor():
    resources = HOSPITALS[0]["ressources"]
    rebuilt = B.resources_from_counts(B.counts_from_resources(resources))
    assert B.counts_from_resources(rebuilt) == B.counts_from_resources(resources)
    with pytest.raises(ValueError):
        B.resources_from_counts({"er": 2})


def test_build_state_rejects_duplicates_and_empty():
    with pytest.raises(ValueError):
        B.build_state(HOSPITALS[0]["ressources"], [])
    with pytest.raises(ValueError):
        B.build_state(HOSPITALS[0]["ressources"], [patient(), patient()])


def test_validate_events_checks_references():
    resources = HOSPITALS[0]["ressources"]
    assert B.validate_events([{"type": "resource_unavailable", "id": "ICU1"}], resources, ["P9"]) == []
    assert B.validate_events([{"type": "resource_unavailable", "id": "ZZ"}], resources, ["P9"])
    assert B.validate_events([{"type": "new_measurement", "patient": "P1", "hr": 90, "bp": 100,
                               "spo2": 95}], resources, ["P9"])
    assert B.validate_events([{"type": "new_patient", "patient": patient()}], resources, ["P9"])
    assert B.validate_events([{"type": "explode"}], resources, [])


# ---------------------------------------------------------------- journal
def test_journal_parser_tables():
    log = ["[INIT] modules", "[CYCLE] Cycle 1 sur l'état v1",
           "[ML] ML_Risk(P1,High,0.91)", "[DL] P2 : séquence trop courte (1 mesure)",
           "[EXIGENCES] P1 : priorité critique, ICU=oui, spécialité=None, lit=ICU",
           "[RECHERCHE] allocation A* = P1: doctor=D1, bed=ICU1 ; P2: doctor=D2",
           "[PLAN] AssignDoctor(P1,D1) -> ReserveICU(P1,ICU1)",
           "[LOGIQUE] [R15] CriticalRisk(P1) -> RequiresICU(P1) {x/P1}",
           "[BILAN] 1 cycle(s)", "[BILAN] P1 : pris en charge (D1, ICU1)"]
    parsed = J.parse(log)
    assert parsed.header == [("INIT", "modules")]
    block = parsed.blocks[-1]
    assert block.kind == "cycle"
    assert J.predictions(block.stage("apprentissage")) == [
        {"Patient": "P1", "ML": "High (0.91)", "DL": "—"},
        {"Patient": "P2", "ML": "—", "DL": "historique < 3 mesures"}]
    assert J.requirements(block.stage("exigences"))[0]["ICU"] == "oui"
    assert J.requirements(block.stage("exigences"))[0]["Spécialité"] == "—"
    assert J.allocation(block.stage("recherche")[0][1]) == [
        {"Patient": "P1", "Médecin": "D1", "Lit": "ICU1"}, {"Patient": "P2", "Médecin": "D2"}]
    assert J.plan_actions(block.stage("plan")[0][1]) == ["AssignDoctor(P1,D1)", "ReserveICU(P1,ICU1)"]
    assert J.rule_line(block.stage("logique")[0][1])["Règle"] == "R15"
    assert J.final_status(parsed.summary) == ("1 cycle(s)", [
        {"Patient": "P1", "Statut": "pris en charge", "Ressources": "D1, ICU1"}])


# ---------------------------------------------------------------- exécution réelle
def test_demo_runs_with_real_modules():
    res = run_demo("b")
    assert res.error is None and res.cycles >= 2 and res.replans >= 1
    parsed = J.parse(list(res.journal))
    cycle = next(b for b in parsed.blocks if b.kind == "cycle")
    assert J.predictions(cycle.stage("apprentissage"))
    assert any("VALIDE" in m for _, m in cycle.stage("plan"))


def test_hospital_with_events_replans():
    hospital = next(h for h in HOSPITALS if h["id"] == "panne_usi")
    state, events, apres = B.hospital_scenario(hospital, POOL)
    res = run_custom(hospital["nom"], state, events, apres)
    assert res.error is None and res.replans >= 1
    assert any(line.startswith("[EVENEMENT]") for line in res.journal)


def test_invalid_events_are_reported_not_run():
    state = B.build_state(HOSPITALS[0]["ressources"], [patient()])
    res = run_custom("x", state, [{"type": "resource_unavailable", "id": "NOPE"}])
    assert res.error and "NOPE" in res.error and not res.journal


def test_streamlit_app_runs_a_demo_end_to_end():
    from streamlit.testing.v1 import AppTest
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=120).run()
    assert not app.exception
    next(b for b in app.button if b.label == "▶ Lancer la démo").click().run()
    assert not app.exception
    assert any("Déroulé pas à pas" in s.value for s in app.subheader)
    assert len(app.tabs) >= 7


def test_event_summary_is_readable():
    assert J.event_summary("{'type': 'resource_unavailable', 'id': 'ICU1'}") == "ICU1 devient indisponible"
    assert J.event_summary("{'type': 'new_measurement', 'patient': 'P1', 'hr': 118, 'bp': 98, "
                           "'spo2': 91}").startswith("nouvelle mesure de P1")
    assert J.event_summary("{'type': 'new_patient', 'patient': {'id': 'P4', 'heart_rate': 140, "
                           "'systolic_bp': 80, 'spo2': 85, 'symptoms': ['Confusion']}}") == (
        "arrivée de P4 (FC 140, PAS 80, SpO2 85, Confusion)")
    assert J.event_summary("pas un dict") == "pas un dict"
