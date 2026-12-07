# Bloc 6 – Environnement dynamique, scénarios et démonstration (Membre 6)

> Prototype pédagogique de simulation : aucun diagnostic ni usage médical réel.

## 1. Chaîne complète
Saisie JSON → état (M1) → faits → ML et DL (M3, M4) → KB, pont et chaînage avant (M2) →
exigences → recherche A* (M5) → planification et validation (M6) → exécution → événement →
nouveau cycle. Aucun composant ne décide seul.

## 2. Boucle de replanification (`planning/replanning.py`)
`DynamicAgent` **étend** l'orchestrateur du Membre 1 sans modifier `agent.py`.

| Besoin | `agent.Agent` | `DynamicAgent` |
|---|---|---|
| Patients réévalués | en attente seulement | tous, y compris ceux déjà pris en charge |
| Moteur par défaut | KB réelle, A*, planificateur STRIPS (stubs seulement en repli) | KB réelle, A*, planificateur STRIPS |
| Spécialité retenue | première trouvée dans un ensemble (ordre non garanti) | préséance fixe de `export_search_requirements` |
| Préconditions | non vérifiées à l'exécution | vérifiées avant chaque action, plan validé avant exécution |
| Après un changement | libère les prises en charge non terminées | répare ; la libération fait partie du plan |
| Changement après la fin du plan | non traité par `run_plan` | déclenche aussi un cycle |

**Détection.** (1) Chaque modification incrémente `State.version` ; un plan construit sur une
autre version n'est jamais poursuivi, même si le changement n'est pas passé par
`handle_event`. (2) Avant de l'abandonner, le validateur rejoue la fin de l'ancien plan et
nomme la **précondition devenue fausse** (ex. `InService(ICU1)`, `HasDoctor(P1)`). Si les
préconditions restent vraies (nouveau patient, nouvelle mesure), le journal le dit : les
besoins peuvent avoir changé sans qu'aucune précondition ne tombe. (3) Chaque action est
revérifiée juste avant son exécution.

**Mise à jour des connaissances.** `KnowledgeBase.update(event)` (M2) retire les faits
invalidés ; le journal n'affiche que ceux qui ne sont pas redérivés aussitôt. Au cycle
suivant, ML et DL sont recalculés et le journal liste les conclusions apparues et disparues.
Pour une nouvelle mesure, la re-inférence DL (avant → après) est journalisée.

**Réparation stable.** Une prise en charge terminée est conservée sauf si : une de ses
ressources est en panne ; ses exigences ont changé (priorité, USI, spécialité) ; une
ressource mieux adaptée est redevenue disponible (USI, spécialiste). Entre ressources
interchangeables, le patient garde la sienne.

**Préemption.** Si un patient à traiter ne peut pas être servi et qu'un patient stable de
priorité **strictement** inférieure détient une ressource utile, le moins prioritaire (puis
le dernier arrivé) est remis en jeu et la recherche relancée. À priorité égale, le premier
arrivé garde ses ressources. Cette politique est une simplification de simulation.

**Garde-fous.** Un plan refusé par le validateur n'est jamais exécuté. Un événement
« disponible » sur une ressource occupée ne la libère pas. Les noms `icu_unavailable` et
`doctor_unavailable` (contrat n°9) sont acceptés.

## 3. Scénario de bout en bout (`python demo_final.py -s complet`)
Données : `scenarios/scenario_complet.json` (P1, P2, P3 ; D1 cardiologue, D2 généraliste ;
E1, E2, ICU1 ; R1).

| Étape | Résultat observé dans le journal |
|---|---|
| ML (P1) | `ML_Risk(P1,High,0.99)` |
| DL (P1) | `DL_Risk(P1,Critical,0.99)` (valeur calibrée 0,9921) ; P2 et P3 : séquence trop courte |
| Pont ML/DL | conflit High / Critical ; le DL prime → `CriticalRisk(P1)` |
| Logique | `RequiresICU(P1)`, `RequiresSpecialist(P1,Cardiology)`, `RequiresUrgentEvaluation(P1)` |
| Résolution | `RequiresICU(P1)` prouvé en 2 étapes (clause vide), à partir des faits de base et des conclusions du pont |
| Recherche | UCS et A* : coût 10,04 ; 12 états explorés contre 9 (P1 reçoit aussi le moniteur M1) |
| Planification | 12 actions, 5 étapes parallèles, plan validé |
| Changement | après 2 actions : arrivée de P4 et panne d'ICU1 |
| Adaptation | 10 actions abandonnées, nouveau plan de 14 actions validé et exécuté |

Les scores diffèrent des valeurs illustratives du sujet (0,87 et 0,91) : ce sont les sorties
réelles des modèles des Membres 3 et 4. Ils ne sont pas des probabilités cliniques.

La valeur 10,04 diffère du coût 10,01 du chapitre Bloc 4 : ici les exigences viennent de la
KB réelle, qui demande en plus une salle d'examen et un moniteur (R29).

## 4. Les trois scénarios dynamiques
Scripts : `scenarios/dyn_*.json` (état initial, nombre d'actions exécutées avant chaque
changement, événements).

### (a) Nouveau patient critique et USI indisponible
Après `AssignDoctor(P1,D1)` et `ReserveICUBed(P1,ICU1)`, P4 arrive et ICU1 tombe en panne.
- Détection : `TransferPatient(P1,ICU1)` a perdu `InService(ICU1)`.
- KB : `CriticalRisk(P4)`, `RequiresICU(P4)` apparaissent.
- Recherche : aucune USI ; P1 → E1 avec D1, P4 → E2 avec D2 (placements dégradés et
  spécialiste manquant pour P4 annoncés explicitement). P2 et P3 attendent.
- Plan : `ReleaseResource(P1,ICU1) → ReserveBed(P1,E1) → …`, qui conserve D1.

Le scénario complet rejoue ce même changement en détaillant les étapes précédentes.

### (b) Détérioration de P1
État initial `scenarios/dyn_b_initial.json` : P1 à la mesure t1 du sujet, précédée de deux
mesures antérieures ajoutées pour que le DL dispose de trois points. Température 37,6 °C et
fréquence respiratoire 18 (contre 39 °C et 26 dans le scénario complet), choisies pour que
les règles ne classent pas P1 critique dès le départ.

| Mesures | DL | Conclusions | Réaction |
|---|---|---|---|
| t1 | Medium (0,93) | risque modéré | lit d'urgence E1 |
| t2 | High (0,90) | `HighRisk`, cardiologue, évaluation urgente | D1 conservé : évaluation urgente, surveillance, réévaluation |
| t3 → t5 (reçues ensemble) | High (0,63) → Critical (0,97) → Critical (0,99) | `CriticalRisk`, `RequiresICU` | `ReleaseResource(P1,E1) → ReserveICUBed(P1,ICU1) → UrgentEvaluation → TransferPatient → …` |

P2, stable, n'est pas dérangé.

### (c) Médecin indisponible puis de retour
- D1 tombe après 3 actions : `UrgentEvaluation(P1)` a perdu `HasDoctor(P1)`. Nouveau plan :
  `ReleaseResource(P1,D1) → AssignDoctor(P1,D2) → …`. D2 n'est pas cardiologue : le
  placement dégradé est annoncé. P2 perd son médecin prévu et attend.
- D1 revient : P1 récupère le cardiologue (`ReleaseResource(P1,D2) → AssignDoctor(P1,D1)`),
  nouvelle évaluation urgente sans nouveau transfert, puis D2 libéré sert P2.

La préemption d'un patient **déjà installé** n'apparaît pas dans ces trois scripts ; elle
est couverte par `test_higher_priority_patient_preempts_a_stable_lower_priority_one`.

## 5. Résultats d'adaptation

| Scénario | Cycles | Replanifications | Actions exécutées | Actions abandonnées | Plans validés |
|---|---|---|---|---|---|
| (a) | 2 | 1 | 16 | 10 | 2 / 2 |
| (b) | 3 | 2 | 19 | 0 (plans terminés) | 3 / 3 |
| (c) | 3 | 2 | 19 | 9 puis 0 | 3 / 3 |

Sur la machine de test, le parcours des quatre scénarios prend environ 25 s au premier
lancement, dont environ 20 s pour le premier scénario (essentiellement le chargement des
bibliothèques et des modèles). Les scénarios suivants prennent moins d'une seconde chacun.

**Reproductibilité** : les journaux de (a), (b) et (c) sont identiques dans deux processus
lancés avec des graines de hachage différentes (test automatique).

**Robustesse** : la panne d'ICU1 est injectée après 0, 1, … 12 actions du plan initial ;
dans les 13 cas, P1 finit surveillé en lit d'urgence et les invariants sont respectés. Sont
aussi testés : perte des deux médecins puis retour de l'un, réparation de l'USI, événement
sans effet, patient de priorité égale (pas de préemption), et la panne du moniteur M1 à
chacune des 13 positions du plan (P1 reste surveillé sans moniteur, puis le récupère dès
qu'il est réparé).

## 6. Limites du comportement dynamique
- Les événements sont scriptés ; l'agent ne surveille pas de flux en temps réel. Ceux
  d'une même phase sont traités ensemble, par un seul cycle.
- Toute modification de l'état provoque un nouveau cycle, même sans effet (dans ce cas le
  plan produit peut être vide).
- ML et DL sont recalculés pour tous les patients à chaque cycle.
- `ReEvaluate` recalcule et journalise les prédictions ; il ne modifie pas l'état et ne
  déclenche donc pas à lui seul un cycle.
- Un patient qui perd un médecin sans remplaçant conserve son lit et attend ; la
  redirection vers un autre service est seulement signalée.
- La préemption traite un patient à la fois et n'optimise pas globalement les déplacements.

## 7. Reproduire
```
python demo_final.py                     # les quatre scénarios
python demo_final.py -s complet --pause  # mode soutenance avec chronomètre
python -m pytest -q                      # tous les tests
```
Journaux de référence : `docs/demo/journaux/`. Captures : `docs/demo/captures/` (rendus
d'extraits de ces journaux).
