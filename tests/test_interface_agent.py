"""Interface -> agent complet : fichiers d'événements, lancer_agent.py et cli_saisie.py."""
import json

import cli_saisie
import lancer_agent
from interface import apply_event, load_events, load_scenario

SCENARIO = "scenarios/scenario_complet.json"


def test_load_events_accepte_un_objet_ou_une_liste(tmp_path):
    one, many = tmp_path / "un.json", tmp_path / "liste.json"
    one.write_text(json.dumps({"type": "resource_unavailable", "id": "ICU1"}), encoding="utf-8")
    many.write_text(json.dumps([{"type": "resource_unavailable", "id": "ICU1"},
                                {"type": "resource_available", "id": "ICU1"}]), encoding="utf-8")
    assert len(load_events(one)) == 1 and len(load_events(many)) == 2


def test_apply_event_accepte_les_synonymes_du_contrat():
    s = load_scenario(SCENARIO)
    apply_event(s, {"type": "icu_unavailable", "id": "ICU1"})
    assert not s.beds["ICU1"].available


def test_build_script_depuis_etat_et_evenements():
    script = lancer_agent.build_script(SCENARIO, ["scenarios/event_icu_indisponible.json"], 2)
    assert script["phases"][0]["executer"] == 2
    assert script["phases"][0]["evenements"] == [{"type": "resource_unavailable", "id": "ICU1"}]
    assert lancer_agent.build_script("scenarios/dyn_b_deterioration_p1.json", [], 2)["id"] == "b"


def test_lancer_agent_execute_et_replanifie():
    agent = lancer_agent.run(SCENARIO, ["scenarios/event_nouveau_patient_critique.json",
                                        "scenarios/event_icu_indisponible.json"], 2, echo=False)
    assert agent.cycles == 2 and agent.replans == 1
    assert "P4" in agent.state.patients
    assert agent.state.assignments["P1"]["bed"] != "ICU1"


def test_cli_saisie_produit_les_evenements_et_lance_l_agent(tmp_path, monkeypatch):
    answers = iter(["1", "P1", "P9", "abc", "60", "120", "85", "90", "", "", "ChestPain", "",
                    "3", "ICU1", "5", "o", "1"])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(answers))
    launched = {}
    monkeypatch.setattr(lancer_agent, "run", lambda etat, files, apres: launched.update(
        etat=etat, files=files, apres=apres) or type("A", (), {"cycles": 2, "replans": 1})())
    out = tmp_path / "events.json"
    assert cli_saisie.main(["-o", str(out)]) == 0
    events = json.loads(out.read_text(encoding="utf-8"))
    assert events[0]["patient"]["id"] == "P9" and events[0]["patient"]["age"] == 60
    assert "history" not in events[0]["patient"]
    assert events[1] == {"type": "resource_unavailable", "id": "ICU1"}
    assert launched == {"etat": SCENARIO, "files": [str(out)], "apres": 1}


def test_parse_history():
    assert cli_saisie.parse_history("105/110/95; 112/105/93") == [
        {"hr": 105, "bp": 110, "spo2": 95}, {"hr": 112, "bp": 105, "spo2": 93}]
