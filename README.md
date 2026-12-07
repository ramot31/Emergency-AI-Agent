# Agent intelligent pour la gestion des urgences (simulation, aucun usage médical réel)
Démo environnement : `python main_demo.py scenarios/scenario_complet.json scenarios/event_icu_indisponible.json`
Démo agent complet : `python demo_agent.py`
Tests : `python -m pytest -q`  (ou `python test_env.py`)
Intégration continue : `.github/workflows/tests.yml` (GitHub Actions, Ubuntu, Python 3.12, PyTorch CPU) lance les
tests, la démo `demo_final.py` et `lancer_agent.py` à chaque push et à chaque pull request vers `main`. Pour imposer
« tests verts avant fusion » : Settings > Branches > règle sur `main` > exiger le statut `tests`.

### Saisir une situation et lancer l'agent complet
- `python cli_saisie.py` : formulaire en ligne de commande. Il propose quatre événements : nouveau patient (avec mesures
  antérieures facultatives pour le DL), nouvelle mesure, ressource indisponible (ex. `ICU1`), ressource de nouveau
  disponible. Il enregistre ces événements dans `scenarios/event_saisie.json`, puis peut lancer l'agent immédiatement.
- `python lancer_agent.py [ETAT.json] [-e EVENEMENTS.json ...] [--apres N] [--journal FICHIER]` : exécute l'agent
  complet (faits -> ML/DL -> KB -> logique -> recherche A* -> plan), exécute `N` actions du plan (2 par défaut),
  applique les événements puis replanifie. Exemple :
  `python lancer_agent.py scenarios/scenario_complet.json -e scenarios/event_nouveau_patient_critique.json -e scenarios/event_icu_indisponible.json`
- `python lancer_agent.py scenarios/dyn_b_deterioration_p1.json` : rejoue un scénario dynamique scripté.
- Un fichier d'événements contient un événement ou une liste d'événements ; `icu_unavailable`, `doctor_unavailable`
  et `bed_unavailable` sont acceptés comme synonymes de `resource_unavailable`.

Fichiers : environment.py (état), facts.py (faits), interface.py (JSON/événements), agent.py (orchestrateur),
stubs.py (modules factices, utilisés seulement en repli si un vrai module est inutilisable).
Par défaut, `Agent` branche les vrais modules : ML (`ml/`), DL (`dl/`), logique (`kb.py`),
recherche A* (`search/`) et planification (`planning/`) ; la ligne `[INIT]` du journal l'indique.

Calibration des probabilités (`calibration.py`, *temperature scaling*, la classe prédite ne change pas) :
`python -m dl.calibrate_dl` ajuste la température du DL sur la validation et l'enregistre dans
`dl/artifacts/calibration.json`, lu par `dl/predict_dl.py` (relancé automatiquement par `python -m dl.train_dl`) ;
`python -m ml.calibrate_ml` mesure la calibration du ML sans la modifier. Comparaison LSTM / baseline sur
5 découpages par patient : `python -m dl.compare_splits`.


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
