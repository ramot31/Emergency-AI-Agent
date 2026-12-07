"""Formulaire en ligne de commande : saisit des événements et lance l'agent complet.

Prototype pédagogique de simulation, sans aucun usage médical réel.

    python cli_saisie.py                       # état initial : scenarios/scenario_complet.json
    python cli_saisie.py --etat ETAT.json -o scenarios/event_saisie.json

Événements proposés : nouveau patient (formulaire P1, avec mesures antérieures facultatives),
nouvelle mesure, ressource indisponible (ex. lit USI), ressource de nouveau disponible.
Les événements sont enregistrés (liste JSON), puis l'agent peut être lancé :
faits -> ML/DL -> KB -> logique -> recherche -> plan -> changement -> replanification.
"""
import argparse
import json
import sys
from pathlib import Path

from interface import load_scenario

DEFAULT_STATE = "scenarios/scenario_complet.json"
DEFAULT_OUTPUT = "scenarios/event_saisie.json"


def ask(label, cast=str, default=None, choices=None):
    """Pose une question jusqu'à obtenir une réponse valide (Entrée = valeur par défaut)."""
    while True:
        try:
            raw = input(f"{label}" + (f" [{default}]" if default is not None else "") + " : ").strip()
        except EOFError:
            raise SystemExit("\nSaisie interrompue.")
        if not raw:
            if default is not None:
                return default
            print("  -> valeur obligatoire")
            continue
        try:
            value = cast(raw)
        except ValueError:
            print(f"  -> valeur invalide : {raw!r}")
            continue
        if choices and value not in choices:
            print(f"  -> choix possibles : {', '.join(map(str, choices))}")
            continue
        return value


def parse_history(text):
    """'105/110/95;112/105/93' -> [{'hr': 105, 'bp': 110, 'spo2': 95}, ...] (FC/PAS/SpO2)."""
    history = []
    for chunk in filter(None, (c.strip() for c in text.split(";"))):
        hr, bp, spo2 = (int(v) for v in chunk.split("/"))
        history.append({"hr": hr, "bp": bp, "spo2": spo2})
    return history


def ask_patient(known_ids):
    pid = ask("Identifiant (ex. P5)")
    while pid in known_ids:
        print(f"  -> {pid} existe déjà")
        pid = ask("Identifiant (ex. P5)")
    p = {"id": pid, "age": ask("Âge", int), "heart_rate": ask("Fréquence cardiaque", int),
         "systolic_bp": ask("Tension systolique (PAS)", int), "spo2": ask("SpO2 (%)", int),
         "temperature": ask("Température", float, 37.0), "resp_rate": ask("Fréquence respiratoire", int, 16),
         "symptoms": [s.strip() for s in ask("Symptômes (ex. ChestPain,ShortnessOfBreath)", str, "").split(",")
                      if s.strip()]}
    history = ask("Mesures antérieures FC/PAS/SpO2 séparées par ';' (ex. 105/110/95;112/105/93)",
                  parse_history, "")
    if history:
        p["history"] = history       # au moins 3 mesures pour que le DL produise DL_Risk
    return {"type": "new_patient", "patient": p}


def collect_events(state):
    patients = set(state.patients)
    resources = sorted(r for coll in (state.doctors, state.beds, state.rooms, state.nurses, state.equipment)
                       for r in coll)
    events = []
    menu = ("\n1. Nouveau patient\n2. Nouvelle mesure d'un patient\n3. Ressource indisponible (ex. ICU1)"
            "\n4. Ressource de nouveau disponible\n5. Terminer la saisie")
    while True:
        print(menu)
        choice = ask("Choix", int, 5, choices=[1, 2, 3, 4, 5])
        if choice == 1:
            ev = ask_patient(patients)
            patients.add(ev["patient"]["id"])
        elif choice == 2:
            ev = {"type": "new_measurement", "patient": ask("Patient", str, choices=sorted(patients)),
                  "hr": ask("Fréquence cardiaque", int), "bp": ask("Tension systolique (PAS)", int),
                  "spo2": ask("SpO2 (%)", int)}
        elif choice in (3, 4):
            ev = {"type": "resource_unavailable" if choice == 3 else "resource_available",
                  "id": ask(f"Ressource ({', '.join(resources)})", str, choices=resources)}
        else:
            return events
        events.append(ev)
        print("  événement ajouté :", json.dumps(ev, ensure_ascii=False))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--etat", default=DEFAULT_STATE, help="état initial JSON")
    parser.add_argument("-o", "--sortie", default=DEFAULT_OUTPUT, help="fichier d'événements produit")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    state = load_scenario(args.etat)
    print("SIMULATION PÉDAGOGIQUE - aucun usage médical réel")
    print("État initial :", state.summary())
    events = collect_events(state)
    if not events:
        print("Aucun événement saisi.")
        return 0
    out = Path(args.sortie)
    out.write_text(json.dumps(events, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\n{len(events)} événement(s) écrit(s) dans {out.as_posix()}")

    if ask("Lancer l'agent maintenant ? (o/n)", str.lower, "o", choices=["o", "n"]) == "o":
        apres = ask("Nombre d'actions du plan exécutées avant les événements", int, 2)
        from lancer_agent import run
        agent = run(args.etat, [str(out)], apres)
        print(f"\n>>> Terminé : {agent.cycles} cycle(s), {agent.replans} replanification(s)")
    else:
        print(f"Pour lancer l'agent plus tard : python lancer_agent.py {args.etat} -e {out.as_posix()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
