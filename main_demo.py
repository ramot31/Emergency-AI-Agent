"""Démo Bloc 1 (environnement seul) : python main_demo.py [scenario.json] [event.json]
Pour exécuter l'agent complet (ML/DL, logique, recherche, plan) : python lancer_agent.py"""
import sys, json
from interface import load_scenario, apply_event, load_events
from facts import state_to_facts, fact_str

scn = sys.argv[1] if len(sys.argv) > 1 else "scenarios/scenario_complet.json"
s = load_scenario(scn)
print(s.summary()); print("\n--- Faits symboliques ---")
for f in state_to_facts(s): print(" ", fact_str(f))

if len(sys.argv) > 2:
    before = set(state_to_facts(s))
    for ev in load_events(sys.argv[2]):          # un événement ou une liste d'événements
        apply_event(s, ev)
    after = set(state_to_facts(s))
    print("\n--- Evénement appliqué ---"); print(s.summary())
    print("Faits ajoutés :", sorted(fact_str(f) for f in after - before))
    print("Faits retirés :", sorted(fact_str(f) for f in before - after))
