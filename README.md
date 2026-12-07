# Agent intelligent pour la gestion des urgences (simulation, aucun usage médical réel)
Démo environnement : `python main_demo.py scenarios/scenario_complet.json scenarios/event_icu_indisponible.json`
Démo agent complet : `python demo_agent.py`
Tests : `python -m pytest -q`  (ou `python test_env.py`)
Saisie d'un patient : `python cli_saisie.py`
Fichiers : environment.py (état), facts.py (faits), interface.py (JSON/événements), agent.py (orchestrateur),
stubs.py (modules factices, utilisés seulement en repli si un vrai module est inutilisable).
Par défaut, `Agent` branche les vrais modules : ML (`ml/`), DL (`dl/`), logique (`kb.py`),
recherche A* (`search/`) et planification (`planning/`) ; la ligne `[INIT]` du journal l'indique.


## Planification et dynamique (Blocs 5 et 6, Membre 6)
**Simulation pédagogique : aucun diagnostic ni usage médical réel.**

Installation (PowerShell) :
`python -m venv .venv` puis `.\.venv\Scripts\Activate.ps1` puis `pip install -r requirements.txt`

Démo finale : `python demo_final.py` (quatre scénarios), `python demo_final.py -s complet --pause`
(soutenance, avec chronomètre), `-s a`, `-s b` ou `-s c` pour un scénario dynamique.
Journaux : `--journaux docs/demo/journaux`.

Fichiers : `planning/actions.py` (préconditions et effets), `planning/planner.py`,
`planning/plan_validator.py`, `planning/replanning.py` (agent dynamique),
`planning/scenarios.py`, `scenarios/dyn_*.json`.
Utilisation dans l'orchestrateur : `Agent(state, planner=planning.make_plan)`.
Documents : `docs/rapport_bloc5.md`, `docs/rapport_bloc6.md`, `docs/demo/` (script, diaporama,
captures, journaux).
