"""Démonstration finale (Membre 6) : scénario de bout en bout et scénarios dynamiques.

Prototype pédagogique de simulation, sans aucun usage médical réel.

    python demo_final.py                      # les 4 scénarios à la suite
    python demo_final.py -s complet --pause   # soutenance : Entrée avant chaque section
    python demo_final.py -s b                 # un seul scénario (complet, a, b, c)
    python demo_final.py --journaux docs/demo/journaux --silencieux
"""
import argparse
import sys
import time
import warnings
from pathlib import Path

from planning.scenarios import NAMES, run_scenario

FILES = {"complet": "journal_complet.txt", "a": "journal_a_patient_critique_usi.txt",
         "b": "journal_b_deterioration_p1.txt", "c": "journal_c_medecin_indisponible.txt"}


def make_presenter_pause():
    """Pause avant chaque section, avec un chronomètre pour la répétition."""
    start = time.perf_counter()

    def pause(title: str) -> None:
        minutes, seconds = divmod(int(time.perf_counter() - start), 60)
        try:
            input(f"\n--- [chrono {minutes:02d}:{seconds:02d}] Entrée pour continuer : {title} ---")
        except EOFError:
            pass

    return pause


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("-s", "--scenario", choices=[*NAMES, "tous"], default="tous")
    parser.add_argument("--pause", action="store_true", help="pause avant chaque section")
    parser.add_argument("--journaux", type=Path, help="dossier où enregistrer les journaux")
    parser.add_argument("--silencieux", action="store_true", help="pas d'affichage du journal")
    args = parser.parse_args(argv)

    for stream in (sys.stdout, sys.stderr):          # console Windows : accents et symboles
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    warnings.filterwarnings("ignore", category=DeprecationWarning)   # joblib / NumPy

    pause = make_presenter_pause() if args.pause else None    # un seul chrono pour la démo
    for name in NAMES if args.scenario == "tous" else [args.scenario]:
        start = time.perf_counter()
        agent = run_scenario(name, echo=not args.silencieux, pause=pause)
        elapsed = time.perf_counter() - start
        print(f"\n>>> Scénario {name} terminé : {agent.cycles} cycle(s), "
              f"{agent.replans} replanification(s), {elapsed:.1f} s (calcul"
              + (" et pauses" if args.pause else "") + ")\n")
        if args.journaux:
            args.journaux.mkdir(parents=True, exist_ok=True)
            path = args.journaux / FILES[name]
            path.write_text("\n".join(agent.journal) + "\n", encoding="utf-8")
            print(f"Journal enregistré : {path.as_posix()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
