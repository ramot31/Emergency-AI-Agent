# Bloc 5 – Planification et prise de décision (Membre 6)

> Prototype pédagogique de simulation : aucun diagnostic ni usage médical réel.

## 1. Rôle dans l'agent
Le Bloc 4 choisit **quelle** configuration atteindre (l'allocation). Le Bloc 5 détermine
**comment** l'atteindre : une suite ordonnée d'actions dont chaque précondition est vraie au
moment où elle est exécutée.

| Contrat | Échange | Format |
|---|---|---|
| n°7 (M5 → M6) | allocation | `{"P1": {"doctor": "D1", "bed": "ICU1", "room": "R1", "icu": true, "urgent": true}}` |
| n°8 (M6 → M1) | plan ordonné | `[("AssignDoctor","P1","D1"), ("ReserveICUBed","P1","ICU1"), …]` |

Fichiers : `planning/actions.py`, `planning/planner.py`, `planning/plan_validator.py`.
Point d'entrée compatible avec l'orchestrateur : `Agent(state, planner=planning.make_plan)`.

## 2. Représentation (style STRIPS)
Un **fluent** est un fait au format de `facts.py`. L'état de planification réunit les faits
de l'environnement (Bloc 1), les conclusions de la KB utiles aux préconditions
(`CriticalRisk`, `RequiresUrgentEvaluation`…) et l'**avancement des soins**, que
l'environnement ne mémorise pas (`UrgentEvaluationDone`, `InBed`, `Transferred`,
`MonitoringActive`, `ReEvaluated`). Hypothèse du monde clos. Chaque action a trois listes :
préconditions, ajouts, retraits. Transition : `S' = (S − retraits) ∪ ajouts`.

Il n'y a aucune précondition négative : on emploie des fluents positifs. `InService(r)` est
faux dès qu'une ressource tombe en panne ; `ReadyForTransfer(p)` est vrai d'emblée sans
évaluation urgente requise, sinon seulement après `UrgentEvaluation`.

Convention : `PatientWaiting(p)` reste vrai tant que la prise en charge n'est pas terminée
(`StartMonitoring` le retire), même si des ressources sont déjà affectées. Sans elle,
l'exemple du sujet serait impossible : `ReserveICUBed` doit rester applicable après
`AssignDoctor`.

| Action | Préconditions | Ajouts | Retraits |
|---|---|---|---|
| `AssignDoctor(p,d)` | `Patient(p)`, `PatientWaiting(p)`, `Doctor(d)`, `Available(d)` | `DoctorAssigned(p,d)`, `NotAvailable(d)`, `HasDoctor(p)` | `Available(d)` |
| `ReserveICUBed(p,b)` | `CriticalRisk(p)`, `PatientWaiting(p)`, `Type(b,ICU)`, `Available(b)` | `PatientAssignedToICU(p)`, `BedAssigned(p,b)`, `NotAvailable(b)` | `Available(b)` |
| `UrgentEvaluation(p)` | `RequiresUrgentEvaluation(p)`, `HasDoctor(p)` | `UrgentEvaluationDone(p)`, `ReadyForTransfer(p)` | – |
| `TransferPatient(p,b)` | `PatientWaiting(p)`, `BedAssigned(p,b)`, `InService(b)`, `HasDoctor(p)`, `ReadyForTransfer(p)` | `InBed(p,b)`, `Transferred(p)`, `UnderTreatment(p)` | – |
| `AssignEquipment(p,m)` | `PatientWaiting(p)`, `Equipment(m)`, `Available(m)`, `InService(m)` | `EquipmentAssigned(p,m)`, `NotAvailable(m)` | `Available(m)` |
| `StartMonitoring(p)` | `Transferred(p)`, `HasDoctor(p)`, `ReadyForTransfer(p)` | `MonitoringActive(p)`, `UnderTreatment(p)` | `PatientWaiting(p)` |
| `ReEvaluate(p)` | `MonitoringActive(p)` | `ReEvaluated(p)` | – |
| `ReleaseResource(p,r)` | `…Assigned(p,r)`, `InService(r)` si la ressource n'est pas en panne | `Available(r)` (si en service), `PatientWaiting(p)` (médecin ou lit) | `…Assigned(p,r)` et les fluents d'avancement qui en dépendaient |

Trois actions complètent la sortie du Bloc 4 : `ReserveBed(p,b)` (lit d'urgence, y compris
en placement dégradé), `AssignRoom(p,r)` et `AssignEquipment(p,m)` (moniteur ; comme elle
exige `PatientWaiting(p)`, elle précède forcément `StartMonitoring(p)`). Une variante de `StartMonitoring` couvre le
patient dont les exigences ne demandent aucun lit. Une ressource **en panne** libérée ne
redevient jamais disponible.

## 3. Planificateur : progression dans l'espace d'états
1. **But** par patient : ressources de l'allocation affectées, `InBed`, `MonitoringActive`,
   et pour un patient urgent `UrgentEvaluationDone` et `ReEvaluated`.
2. **Libérations** : toute affectation incompatible avec l'allocation (ressource en panne,
   remplacée ou donnée à un autre) est libérée en premier.
3. Pour chaque patient, **par priorité décroissante** : recherche A* en chaînage avant
   depuis l'état courant. `h(S)` = nombre de fluents du but non satisfaits. Chaque action en
   satisfait au plus un et coûte 1 : h est admissible. L'ordre des actions n'est pas écrit à
   l'avance, il découle des préconditions ; à égalité, l'ordre des actions candidates donne
   un résultat déterministe, conforme à l'exemple du sujet.
4. Un but inatteignable écarte le patient **sans réservation partielle**, avec la précondition
   bloquante (calculée en ignorant les retraits). Exemple : « `ReserveICUBed(P2,ICU1)`
   impossible : `CriticalRisk(P2)` ».

La décomposition par patient évite d'explorer les entrelacements entre patients, dont le
nombre croît de façon combinatoire.

## 4. Validateur
Le validateur ne fait pas confiance au planificateur. Sur une **copie** de l'environnement,
il reconstruit l'état avant chaque action, vérifie les préconditions, applique l'action avec
les transitions du Bloc 1 (`State.assign` refuse une ressource occupée) et contrôle les
invariants : aucune ressource à deux patients, aucune ressource affectée marquée libre. Il
vérifie enfin le but. Il s'arrête à la première action invalide.

Le test `test_strips_transition_matches_environment_after_each_action` vérifie que l'état
prédit par STRIPS est identique à l'état relu dans l'environnement après chaque action
(sur un plan à deux patients).

Plans volontairement faux refusés par les tests : transfert avant réservation, transfert
avant évaluation urgente, médecin déjà occupé, USI pour un patient non critique,
surveillance sans médecin, but incomplet, action ou ressource inconnue.

## 5. Plusieurs patients et parallélisme
- **Priorité** : le patient critique est planifié en premier.
- **Conflits** : l'allocation du Bloc 4 donne une ressource à un seul patient et les
  préconditions `Available` l'imposent à nouveau.
- **Parallélisme** (`schedule`) : B dépend de A si A produit une précondition de B, si l'un
  retire une précondition de l'autre, ou si leurs effets se contredisent. Le niveau d'une
  action vaut 1 + le plus grand niveau de ses prédécesseurs. `validate_schedule` vérifie que
  chaque étape donne le même état dans l'ordre direct et dans l'ordre inverse (contrôle sur
  deux ordres ; l'indépendance deux à deux vient de la définition des dépendances).

## 6. Résultat sur l'exemple du sujet (P1, P2, P3)
Allocation reçue : P1 → D1, ICU1, R1, M1 ; P2 → D2, E1 ; P3 en attente (aucun médecin libre).

`AssignDoctor(P1,D1) → ReserveICUBed(P1,ICU1) → AssignRoom(P1,R1) → AssignEquipment(P1,M1) → UrgentEvaluation(P1) →
TransferPatient(P1,ICU1) → StartMonitoring(P1) → ReEvaluate(P1) → AssignDoctor(P2,D2) →
ReserveBed(P2,E1) → TransferPatient(P2,E1) → StartMonitoring(P2)`

| Étape parallèle | Actions |
|---|---|
| 1 | `AssignDoctor(P1,D1)`, `ReserveICUBed(P1,ICU1)`, `AssignRoom(P1,R1)`, `AssignEquipment(P1,M1)`, `AssignDoctor(P2,D2)`, `ReserveBed(P2,E1)` |
| 2 | `UrgentEvaluation(P1)`, `TransferPatient(P2,E1)` |
| 3 | `TransferPatient(P1,ICU1)`, `StartMonitoring(P2)` |
| 4 | `StartMonitoring(P1)` |
| 5 | `ReEvaluate(P1)` |

12 actions, 5 étapes si les actions indépendantes sont menées en parallèle, 12 états
développés, moins de 1 ms de planification sur la machine de test (moyenne de 100 appels).
Le plan est validé.

## 7. Recherche et Planification (section commune avec le Membre 5)

| | Recherche (Bloc 4) | Planification (Bloc 5) |
|---|---|---|
| Question | **Qui** reçoit **quelle** ressource ? | **Dans quel ordre** agir ? |
| État | affectations partielles | ensemble de fluents du monde |
| Actions | décider un créneau (ordre des créneaux fixé arbitrairement) | actions avec préconditions et effets (ordre contraint) |
| But | test : tous les créneaux sont décidés | conditions à atteindre : l'allocation réalisée |
| Critère | coût minimal (attente pondérée, pénalités) | validité ; peu d'actions pour chaque patient |
| Solution utile | la configuration finale ; le chemin est sans importance | le chemin lui-même |
| Retrait d'effets | non : une décision ne défait rien | oui : `ReleaseResource` rend une ressource disponible |
| Algorithme | UCS, A* (h = coût minimal relâché) | A* en progression (h = fluents manquants) |

Les deux utilisent une recherche heuristique, mais sur des problèmes différents. Dans le
Bloc 4, permuter « décider le lit » et « décider le médecin » donne la même allocation. Dans
le Bloc 5, permuter `TransferPatient` et `ReserveICUBed` rend le plan invalide. La
séparation compte aussi en dynamique : en passant d'un lit d'urgence à l'USI, la recherche
dit seulement « P1 → ICU1 » ; la planification en déduit qu'il faut d'abord libérer E1, puis
réserver ICU1, réévaluer, transférer et relancer la surveillance.

## 8. Limites
- Plan **séquentiel par patient** : chaque sous-plan est le plus court pour les actions
  candidates, mais la décomposition ne garantit pas un optimum global, et un but
  atteignable seulement en entrelaçant deux patients ne serait pas trouvé.
- Pas de durées, d'échéances ni de ressources partagées dans le temps. Les étapes
  parallèles sont calculées et affichées ; l'exécution simulée reste séquentielle.
- Les actions sont supposées réussir et être déterministes.
- La salle d'examen reste affectée pendant toute la prise en charge, comme dans
  l'allocation : P2 doit donc différer son examen.
- Le Bloc 4 ne propose plus le lit USI à un patient non critique : `ReserveICUBed` exige
  `CriticalRisk`, et une allocation que le planificateur refuse faisait perdre le médecin
  associé. Un patient non transmissible (sans médecin, ou sans lit requis) est retiré de la
  recherche, relancée pour que ses ressources servent aux autres ; un patient remis en jeu
  et absent de la nouvelle allocation libère ses ressources (`obsolete_assignments`).
  Vérifié par `tests/test_dispatch_coherence.py`.
- Sans connaissances fournies (signature du stub `make_plan(state, allocation)`), le
  planificateur se fie aux indicateurs `icu` et `urgent` de l'allocation. L'agent dynamique
  lui transmet les conclusions réelles de la KB.
