"""Cohérence Recherche (Bloc 4) <-> Planification (Blocs 5-6) en cas de pénurie.

Régressions trouvées par un test de charge aléatoire (1000 hôpitaux, événements aléatoires) :
1. une ressource donnée par A* à un patient non transmissible (sans lit ou sans médecin)
   restait inutilisée au lieu de servir un autre patient ;
2. A* proposait l'USI à un patient non critique, ce que `ReserveICUBed` (CriticalRisk)
   refuse : le médecin associé était perdu ;
3. un patient remis en jeu mais absent de la nouvelle allocation gardait ses ressources.
"""
from environment import Bed, Doctor, Patient, Room, State
from planning.planner import build_plan
from planning.replanning import DynamicAgent
from search.allocation import search_allocation


def hospital(doctors=(), beds=(), rooms=()):
    state = State()
    for did, spec in doctors:
        state.add_resource("doctor", Doctor(did, spec))
    for bid, kind in beds:
        state.add_resource("bed", Bed(bid, kind))
    for rid in rooms:
        state.add_resource("room", Room(rid))
    return state


def req(priority, bed_type, specialty=None):
    return {"priority": priority, "icu": bed_type == "ICU", "specialty": specialty,
            "specialties": [specialty] if specialty else [], "bed_type": bed_type,
            "exam_room": False}


def test_doctor_of_a_patient_without_bed_goes_to_a_patient_who_can_be_treated():
    state = hospital(doctors=[("D1", "General")])                 # aucun lit
    alloc, unsat = search_allocation(state, {"P1": req(1, "Emergency", "General"),
                                             "P3": req(0, None)})
    assert alloc["P3"]["doctor"] == "D1"
    assert "P1" not in alloc and ("P1", "bed") in unsat


def test_icu_bed_of_a_patient_without_doctor_goes_to_the_dispatched_critical_patient():
    state = hospital(doctors=[("D1", "Neurology")], beds=[("ICU1", "ICU"), ("E1", "Emergency")])
    alloc, unsat = search_allocation(state, {"P1": req(3, "ICU", "Pulmonology"),
                                             "P5": req(3, "ICU", "Neurology")})
    assert list(alloc) == ["P5"]
    assert alloc["P5"]["bed"] == "ICU1" and alloc["P5"]["icu"]
    assert ("P1", "doctor") in unsat


def test_icu_is_never_offered_to_a_non_icu_patient():
    state = hospital(doctors=[("D1", "General")], beds=[("ICU1", "ICU")])
    alloc, unsat = search_allocation(state, {"P3": req(2, "Emergency", "General")})
    assert alloc == {} and ("P3", "bed") in unsat
    assert state.available("doctor")                               # D1 n'est pas perdu


def test_every_dispatched_patient_can_be_planned():
    state = hospital(doctors=[("D1", "General"), ("D2", "Cardiology")],
                     beds=[("ICU1", "ICU"), ("E1", "Emergency")])
    reqs = {"P1": req(2, "Emergency", "Cardiology"), "P2": req(2, "Emergency", "General"),
            "P3": req(1, None)}
    for pid in reqs:
        state.add_patient(Patient(pid, age=40, heart_rate=80, systolic_bp=120, spo2=97,
                                  temperature=37.0))
    alloc, _ = search_allocation(state, reqs)
    assert alloc and not any(a["icu"] for a in alloc.values())     # ICU1 non proposé (non USI)
    assert build_plan(state, alloc, knowledge=set()).unplanned == {}


def test_reopened_patient_left_out_of_the_allocation_releases_its_resources():
    state = hospital(doctors=[("D1", "General")], beds=[("ICU1", "ICU")], rooms=["R1"])
    state.add_patient(Patient("P1", age=50, heart_rate=90, systolic_bp=85, spo2=87,
                              temperature=37.0, symptoms=["ChestPain"]))
    agent = DynamicAgent(state, ml=lambda p: ("Low", 0.9), dl=lambda h: None, echo=False)
    agent.cycle()
    agent.run_plan()
    assert state.assignments["P1"]["bed"] == "ICU1"                # critique : USI

    # Amélioration : plus critique mais toujours à haut risque -> lit d'urgence requis,
    # aucun n'existe : P1 ne peut plus être transmis et ne doit rien garder.
    agent.handle_event({"type": "new_measurement", "patient": "P1", "hr": 90, "bp": 85, "spo2": 95})
    agent.run_plan()
    assert not state.assignments.get("P1")
    assert {r.id for r in state.available("bed")} == {"ICU1"}
    assert "ReleaseResource(P1,ICU1)" in " ".join(agent.journal)
