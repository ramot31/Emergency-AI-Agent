# Bloc 4 – Recherche et allocation intelligente des ressources (Membre 5)

> Prototype pédagogique de simulation : aucun usage médical réel.

## 1. Rôle dans l'agent
Le raisonnement logique (Membre 2) dérive pour chaque patient des **exigences**
(priorité, besoin USI, spécialité, type de lit, salle d'examen). Le Bloc 4 choisit, parmi
toutes les affectations possibles des ressources **libres** (Membre 1, `State.available`),
une allocation valide de coût minimal, puis la transmet au planificateur (Membre 6).
Aucune exigence n'est codée en dur : si la KB conclut `RequiresICU(P1)` et
`RequiresSpecialist(P1,Cardiology)`, ce sont des contraintes du problème.

Point d'entrée : `search.search_allocation(state, requirements) -> (alloc, unsat)`, même
signature que le stub, injecté dans l'agent par `Agent(state, searcher=search_allocation)`.
Formats d'exigences acceptés : celui de `agent.py`, celui de
`requirements_export.export_search_requirements` et le contrat n°5 en français.

## 2. Formulation (search/search_problem.py)
| Élément | Définition |
|---|---|
| Créneau | une exigence à décider : lit (si `bed_type`), médecin, salle (si `exam_room`), équipement (si `equipment`, ex. moniteur). Ordre fixe : patients par priorité décroissante puis arrivée ; lit, médecin, salle, équipement |
| État | (indice du prochain créneau, ressources utilisées, actions déjà choisies) ; ressources restantes = libres − utilisées |
| État initial | aucun créneau décidé, aucune ressource utilisée |
| Actions | `ReserveICU(P,ICU1)`, `AssignBed(P,E1)`, `AssignDoctor(P,D1)`, `AssignRoom(P,R1)`, `AssignEquipment(P,M1)` (seul un équipement du type requis convient), `Wait(P,kind)` (attente / redirection) |
| Transition | la ressource est marquée utilisée, on passe au créneau suivant |
| Test de but | tous les créneaux ont reçu une décision |
| Clé d'état | (créneau, ressources utilisées) : le coût futur n'en dépend que, d'où la détection des doublons |

**Contraintes dures** (garanties par construction) : une ressource n'est affectée qu'à un
seul patient ; seules les ressources disponibles sont proposées ; un lit n'est donné qu'à un
créneau « lit », etc. **Contraintes souples** (pénalisées) : spécialité, USI, priorité.

**Réduction de l'espace** : (1) l'ordre fixe des créneaux évite d'explorer la même
allocation dans n! ordres ; (2) brisure de symétrie : parmi les ressources interchangeables
(même type de lit, même spécialité), seule la première libre est proposée.

## 3. Fonction de coût
Poids de priorité `w` : critique = 100, élevée = 20, modérée = 5, standard = 1 (le risque modéré
dérivé par la KB, par exemple `ModerateRisk(P2)` pour une fièvre, reste ainsi distinct d'un patient stable).

| Décision | Coût |
|---|---|
| Affectation idéale | 1 (usage d'une ressource → efficacité) |
| `Wait` (exigence non satisfaite) | w × poids du créneau (lit 1, médecin 1, salle 0,5, équipement 0,5) |
| Patient USI placé en lit d'urgence | 1 + 0,5 × w |
| Médecin d'une spécialité acceptable / hors spécialité | 1 + 0,25 × w / 1 + 0,5 × w |
| Lit USI donné à un patient sans besoin USI | interdit (non proposé : `ReserveICUBed` exige `CriticalRisk`) |
| Spécialiste donné à un patient sans besoin | 1 + 2 |
| Départage FIFO | + 0,01 × ancienneté sur chaque pénalité |

Justification par rapport aux objectifs (`objectifs.md`) : le coût d'attente pondéré
modélise « réduire l'attente pondérée par la gravité » ; l'écart des poids (100 ≫ 20 ≫ 5 > 1)
garantit qu'un patient moins grave ne passe jamais avant un plus grave (servir le
critique fait toujours baisser le coût) ; les pénalités USI/spécialiste modélisent
« ne pas gaspiller une ressource rare » ; tous les coûts sont > 0, donc UCS est optimal.

## 4. Algorithmes (search/best_first.py, ucs.py, astar.py)
Un moteur meilleur-d'abord commun (file de priorité, table du meilleur g par clé d'état) ;
seule la fonction d'évaluation change : UCS f = g ; A* f = g + h ; glouton f = h
(3ᵉ algorithme de comparaison). Limite de 500 000 expansions par sécurité ; l'agent
retombe sur la solution gloutonne si elle est atteinte.

## 5. Heuristique de A*
h(n) = Σ sur les créneaux restants du **coût minimal possible** de chaque créneau
(affectation idéale, dégradée ou attente) avec les ressources encore libres, **en ignorant
qu'une ressource ne sert qu'un patient**. Elle compte donc les exigences non satisfaites,
pondérées par la priorité et le coût minimal de chacune.
- **Admissible** : c'est le coût optimal d'un problème relâché (moins de contraintes),
  donc h(n) ≤ h*(n).
- **Cohérente** : pour une action a de n vers n', le créneau décidé coûte au moins son
  minimum et les ressources libres de n' ⊆ celles de n (les minimums ne peuvent que
  croître) : h(n) ≤ c(n,a) + h(n'). A* ne réouvre donc jamais un état.

Vérifié par le test `test_heuristic_admissible_and_consistent_on_optimal_path`.

## 6. Pénuries
Le problème a toujours une solution (`Wait` est toujours applicable) ; quand aucune
allocation **complète** n'existe, la solution optimale le dit explicitement
(`explain(unsat)`). Exemple : 2 patients critiques, 1 USI → le premier arrivé obtient
ICU1, le second un lit d'urgence (dégradé, à surveiller ou à rediriger) ; message :
« P4 : aucun lit USI libre -> placé en lit d'urgence (dégradé) ou à rediriger ».
Un patient sans médecin (ou sans lit requis) n'est pas transmis au planificateur : il reste
en attente et ses ressources partielles ne sont pas réservées.

## 7. Résultat sur l'exemple du sujet (P1/P2/P3, 2 médecins, 2 lits, 1 USI)
`ReserveICU(P1,ICU1) → AssignDoctor(P1,D1) → AssignBed(P2,E1) → AssignDoctor(P2,D2) →
AssignBed(P3,E2) → Wait(P3,doctor)` ; coût 10,01. UCS et A* trouvent **la même
allocation** ; UCS explore 11 états, A* 6. P3 (faible priorité) attend le prochain médecin.

## 8. Expériences (`python -m search.experiments`, 5 graines par taille)
| Patients | Algo | États explorés | Temps (ms) | Coût moyen | Critiques servis |
|---|---|---|---|---|---|
| 3 | UCS / A* / Glouton | 12,8 / 7 / 6,4 | 0,21 / 0,41 / 0,42 | 37,5 / 37,5 / 64,5 | 1,0 / 1,0 / 0,4 |
| 5 | UCS / A* / Glouton | 63,4 / 34 / 11 | 0,82 / 2,76 / 1,0 | 96,3 / 96,3 / 191,6 | 0,7 / 0,7 / 0,0 |
| 8 | UCS / A* / Glouton | 675 / 308 / 18 | 14,0 / 38,2 / 3,1 | 49,6 / 49,6 / 87,7 | 1,0 / 1,0 / 0,7 |
| 10 | UCS / A* / Glouton | 611 / 251 / 23 | 10,8 / 44,2 / 4,9 | 141,5 / 141,5 / 235,0 | 0,7 / 0,7 / 0,58 |

Fichiers : `search/artifacts/experiments.csv|json`, `explored_states.svg`, `time.svg`
(les temps varient légèrement d'une machine à l'autre).

**Analyse.** UCS et A* trouvent le même coût optimal sur les 20 scénarios ; A* explore
2 à 2,7 fois moins d'états. En revanche, sur ces petites tailles, A* est plus lent en temps
réel : calculer h coûte O(créneaux × ressources) par nœud, plus que l'économie
d'expansions. L'écart d'états explorés croît avec la taille, donc l'avantage de A* augmente
sur des problèmes plus grands. Le glouton est le plus rapide mais nettement sous-optimal
(coût 1,7 à 2× plus élevé, patients critiques moins bien servis) : il illustre pourquoi g(n)
est indispensable. Valeur « critiques servis » < 1 : pénurie réelle d'USI dans le scénario,
pas une erreur de recherche.

## 9. Limites
Allocation statique (un instant donné, pas d'ordonnancement dans le temps : c'est le rôle du
Bloc 5) ; poids de coût choisis à la main ; complexité exponentielle dans le pire cas
(atténuée par l'ordre des créneaux et la brisure de symétrie) ; scénarios d'expérience
synthétiques.
