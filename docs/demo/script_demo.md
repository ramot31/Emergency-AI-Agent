# Script de démonstration (Membre 6)

> Rappeler en ouverture : **simulation pédagogique, aucun diagnostic ni usage médical réel.**

Durée visée : **10 minutes**. C'est une proposition : le sujet ne fixe pas de durée,
à ajuster selon la consigne de soutenance.

## Avant de commencer (5 min avant)
```powershell
.\.venv\Scripts\Activate.ps1
python -m pytest -q                          # tout doit passer
python demo_final.py --silencieux            # à blanc : vérifie et préchauffe le disque
```
- Terminal plein écran, police ≥ 16 pt, historique de défilement assez long.
- Ouvrir `docs/demo/diaporama.pptx` et le dossier `docs/demo/journaux/`.
- Le premier scénario met jusqu'à 20 s à démarrer (chargement des modèles) : lancer la
  commande **avant** de commenter la diapo qui précède la démo.

## Déroulé

| Temps | Support | À montrer / à dire |
|---|---|---|
| 0:00 – 0:40 | Diapo 1-2 | Avertissement ; place des Blocs 5 et 6 dans la chaîne |
| 0:40 – 2:10 | Diapo 3-5 | Actions STRIPS, planificateur, validateur |
| 2:10 – 2:50 | Diapo 6 | Recherche (qui reçoit quoi) ≠ Planification (dans quel ordre) |
| 2:50 – 3:30 | Diapo 7 | Replanification : détecter, expliquer, réparer |
| 3:30 – 7:00 | Terminal | `python demo_final.py -s complet --pause` (voir ci-dessous) |
| 7:00 – 7:50 | Terminal | `python demo_final.py -s b` : DL Medium → High → Critical |
| 7:50 – 8:40 | Terminal | `python demo_final.py -s c` : le cardiologue part puis revient |
| 8:40 – 10:00 | Diapo 12-13 | Résultats, limites, conclusion |

## Scénario complet : une touche Entrée par section
Le mode `--pause` affiche un chronomètre avant chaque section.

| Section | Lignes à pointer | Phrase clé |
|---|---|---|
| 1. Saisie | `[SAISIE]`, `[FAITS]` | « Le JSON devient des faits symboliques. » |
| 2. Chaîne | `[ML]`, `[DL]`, `BRIDGE_CONFLICT`, `R15`, `[RECHERCHE]`, `[PLAN]`, `[VALIDATION]` | « ML dit High, DL dit Critical : le DL prime ; la règle R15 en déduit l'USI. » |
| 3. Preuve | `[PREUVE]`, `[RESOLUTION]` | « La clause vide prouve RequiresICU(P1). » |
| 4. UCS / A* | `comparaison` | « Même coût optimal, A* explore moins d'états. » |
| 5. Exécution | deux lignes `[EXEC]` | « Médecin puis réservation de l'USI. » |
| Changement | `[EVENEMENT]`, `[CHANGEMENT]`, `[INVALIDATION]` | « Le transfert a perdu sa précondition InService(ICU1) : plan abandonné. » |
| (suite) | `[KB]`, `[RECHERCHE]`, `ReleaseResource`, `[VALIDATION]` | « Nouvelles connaissances, nouvelle allocation, nouveau plan validé. » |
| 6. Bilan | `[BILAN]` | « P1 et P4 pris en charge ; P2 et P3 attendent, et le journal dit pourquoi. » |

## Questions probables
- **Pourquoi ne pas réutiliser directement la recherche pour ordonner ?** Elle décide d'une
  configuration sans préconditions ni effets ; l'ordre de ses créneaux est arbitraire.
- **Comment prouver que le plan est valide ?** Le validateur le rejoue sur une copie de
  l'environnement et vérifie chaque précondition, indépendamment du planificateur.
- **Que se passe-t-il si rien n'est faisable ?** Le patient reste en attente, aucune action
  invalide n'est produite, le journal l'explique.
- **Le plan est-il optimal ?** Le plus court pour chaque patient parmi les actions
  candidates ; pas de garantie globale (décomposition par priorité).
- **Pourquoi P4 n'a-t-il pas pris la place de P1 ?** Même priorité : premier arrivé, premier
  servi. La préemption n'a lieu que pour une priorité strictement supérieure.
- **Les 0,99 sont-ils fiables ?** Sur les données simulées, le DL est calibré (temperature
  scaling, ECE de test 0,034 → 0,018) : quand il annonce plus de 0,9, il a raison dans 96 %
  des cas. Le ML n'est pas recalibré (ECE 0,044, voir `ml/artifacts/calibration.json`).
  Aucune valeur clinique : données synthétiques.

## Plan de secours
| Problème | Solution |
|---|---|
| Console illisible ou trop rapide | `python demo_final.py -s complet --pause`, ou ouvrir `docs/demo/journaux/journal_complet.txt` |
| torch ou scikit-learn indisponible | L'agent le signale (`[AVERTISSEMENT] … stub utilisé`). Les stubs donnent d'autres scores : le dire, ou présenter les journaux enregistrés |
| Aucune exécution possible | Diapos 8 à 11 (captures) et journaux |

## Répétition chronométrée (à faire par le ou la présentateur·rice)
La durée du calcul a été mesurée ; la répétition **orale** reste à faire.

| Répétition | Date | Durée totale | Sections trop longues |
|---|---|---|---|
| 1 | | | |
| 2 | | | |
