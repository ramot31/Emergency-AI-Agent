"""Lance l'agent complet sur un état et des événements saisis (Bloc 1 -> Bloc 6).

Prototype pédagogique de simulation, sans aucun usage médical réel.

L'agent enchaîne : faits symboliques -> ML/DL -> KB -> logique -> recherche A* -> plan,
exécute le plan et, si des événements sont fournis, détecte le changement et replanifie.

    python lancer_agent.py                                     # scénario P1/P2/P3 du sujet
    python lancer_agent.py scenarios/scenario_complet.json -e scenarios/event_saisie.json
    python lancer_agent.py ETAT.json -e ev1.json -e ev2.json --apres 2 --journal journal.txt
    python lancer_agent.py scenarios/dyn_b_deterioration_p1.json   # scénario dynamique scripté

Un fichier d'événements contient un événement ou une liste d'événements
(produits par `python cli_saisie.py`). `--apres N` : nombre d'actions du plan
exécutées avant que les événements ne surviennent (par défaut 2).
"""
import argparse
import json
import sys
import warnings
from pathlib import Path

from interface import load_events

DEFAULT_STATE = "scenarios/scenario_complet.json"


def build_script(state_path: str, event_files: list, apres: int | None) -> dict:
    """Construit un scénario (format de `scenarios/dyn_*.json`) à partir d'un état initial
    et de fichiers d'événements, ou relit directement un scénario dynamique scripté."""
    data = json.loads(Path(state_path).read_text(encoding="utf-8"))
    if "phases" in data:                                  # déjà un scénario dynamique
        if event_files:
            raise SystemExit("-e n'est pas utilisable avec un scénario dynamique (il a déjà ses phases)")
        return data
    events = [ev for path in event_files for ev in load_events(path)]
    phases = [{"titre": "Événements saisis (" + ", ".join(str(Path(p).name) for p in event_files) + ")",
               "executer": apres, "evenements": events}] if events else []
    return {"titre": f"Agent complet sur {Path(state_path).name}",
            "initial": str(Path(state_path).resolve()), "phases": phases}


def run(state_path: str = DEFAULT_STATE, event_files=(), apres: int | None = 2,
        echo: bool = True, journal: Path | None = None):
    from planning.scenarios import run_script        # chargement des modèles ML/DL ici
    agent = run_script(build_script(state_path, list(event_files), apres), echo=echo)
    if journal:
        journal.parent.mkdir(parents=True, exist_ok=True)
        journal.write_text("\n".join(agent.journal) + "\n", encoding="utf-8")
        print(f"Journal enregistré : {journal.as_posix()}")
    return agent


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("etat", nargs="?", default=DEFAULT_STATE,
                        help="état initial JSON, ou scénario dynamique (scenarios/dyn_*.json)")
    parser.add_argument("-e", "--evenements", action="append", default=[], metavar="FICHIER",
                        help="fichier d'événements JSON (option répétable)")
    parser.add_argument("--apres", type=int, default=2,
                        help="actions du plan exécutées avant les événements (défaut 2 ; -1 = plan entier)")
    parser.add_argument("--journal", type=Path, help="fichier où enregistrer le journal")
    parser.add_argument("--silencieux", action="store_true", help="pas d'affichage du journal")
    args = parser.parse_args(argv)

    for stream in (sys.stdout, sys.stderr):          # console Windows : accents et symboles
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    warnings.filterwarnings("ignore", category=DeprecationWarning)

    agent = run(args.etat, args.evenements, None if args.apres < 0 else args.apres,
                echo=not args.silencieux, journal=args.journal)
    print(f"\n>>> Terminé : {agent.cycles} cycle(s), {agent.replans} replanification(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
