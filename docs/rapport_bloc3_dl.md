# Bloc 3 - Deep Learning (Membre 4)

> **Avertissement** : système de simulation pédagogique d'aide à la décision aux urgences, sans aucun usage médical réel.

## 1. Objectif

Le module Deep Learning analyse l'évolution temporelle des constantes vitales d'un patient (`hr`, `bp`, `spo2`) sur plusieurs pas de temps afin de détecter une détérioration qu'un modèle statique (ne voyant que l'instant courant) ne peut pas percevoir. Il produit une évidence probabiliste `DL_Risk(PatientId, Niveau, Probabilité)` consommée par l'orchestrateur (`agent.py`) et le pont logique (`ml_dl_bridge.py`).

## 2. Données séquentielles et prétraitement

* **Jeu de données synthétique** (`dl/data/synthetic_sequences.csv`, généré de manière déterministe avec `RANDOM_STATE = 42`) : **1 600 patients** et **8 737 mesures**, avec des séquences de longueur variable entre 3 et 8 pas de temps.
* **Quatre profils de trajectoires** : `stable` (446), `deterioration_lente` (388), `deterioration_rapide` (385) et `amelioration` (381).
* **Quatre classes communes avec le ML** : `Low` (797), `Critical` (424), `High` (214), `Medium` (165).
* **Variables et features temporelles** (`dl/preprocessing.py`) :
  * Variables brutes issues strictement de `Patient.snapshot()` (`hr`, `bp`, `spo2`).
  * Variations cumulées depuis l'arrivée (`delta_*_t0`) et variations pas à pas (`delta_*_step`), soit 9 features par pas de temps.
* **Prévention des fuites de données** :
  * Découpage stratifié **par `patient_id`** (`train = 1 119`, `val = 241`, `test = 240`), sans aucun patient partagé entre les ensembles.
  * Normalisation z-score ajustée uniquement sur le `train` (`dl/artifacts/scaler_stats.json`) et padding à droite jusqu'à `MAX_SEQ_LEN = 8`.

## 3. Architecture, entraînement et modèle de référence

* **Modèles récurrents comparés** (`dl/model.py`, PyTorch) : **LSTM** et **GRU** à 2 couches (`hidden_size = 48`, `dropout = 0.25`) avec `pack_padded_sequence` pour ignorer le padding.
* **Entraînement** (`dl/train_dl.py`) :
  * Pondération des classes dans `CrossEntropyLoss` (avec priorité accrue sur `Critical` pour limiter les faux négatifs).
  * Optimiseur `AdamW` (`lr = 1.5e-3`, `weight_decay = 1e-4`), *early stopping* sur la perte de validation (`val_loss`, patience = 12), graine fixée à `42`.
  * Courbes sauvegardées dans `dl/artifacts/learning_curves.svg`.
* **Modèle de référence (baseline)** : `RandomForestClassifier(n_estimators=200, class_weight="balanced", random_state=42)` entraîné uniquement sur le **dernier pas de temps** `(hr, bp, spo2)`.

## 4. Résultats et comparaison (jeu de test, 240 patients)

| Modèle | Accuracy | F1 macro | Recall `Critical` | Précision `Critical` | Accuracy (détérioration) |
|---|---|---|---|---|---|
| **LSTM (retenu)** | **88,33 %** | **83,12 %** | **87,50 %** | **96,55 %** | **83,33 %** |
| GRU | 86,25 % | 81,72 % | 85,94 % | 98,21 % | 84,21 % |
| Baseline Random Forest (dernier pas) | 84,17 % | 74,87 % | 89,06 % | 91,94 % | 81,58 % |

* Le **LSTM** est retenu devant le **GRU** (meilleurs accuracy, F1 macro et recall `Critical` sur la validation et le test).
* Face à la **baseline statique**, le LSTM gagne **+4,16 points d'accuracy** et **+8,25 points de F1 macro**, en distinguant beaucoup mieux les trajectoires en cours de dégradation (`Medium` / `High`) avant qu'elles n'atteignent des seuils extrêmes.

### 4.1 Trajectoires de détérioration : comparaison sur 5 découpages

Sur ce seul découpage, les patients en détérioration ne sont que 114 : le LSTM y a une meilleure accuracy (83,3 % contre 81,6 %) mais un F1 macro plus faible (70,7 % contre 73,4 %) et un rappel `Critical` légèrement inférieur (87,5 % contre 89,1 %). Un écart de cette taille dépend du tirage. `python -m dl.compare_splits` ré-entraîne donc le LSTM et la baseline (mêmes hyperparamètres) sur 5 découpages par patient (graines 42, 1, 2, 3, 4), soit 584 patients en détérioration au total (`dl/artifacts/comparaison_multi_decoupages.json`). Moyenne ± écart-type sur les 5 découpages :

| Détérioration (test) | Accuracy | F1 macro | Rappel `Critical` | F1 `Low` | F1 `Medium` | F1 `High` | F1 `Critical` | Sous-triages | Sur-triages |
|---|---|---|---|---|---|---|---|---|---|
| **LSTM** | **84,6 ± 2,6 %** | 64,7 ± 3,7 % | 91,3 ± 3,7 % | 13,3 % | **70,6 %** | **81,0 %** | **94,0 %** | **43** | 47 |
| Baseline RF (dernier pas) | 78,4 ± 1,8 % | **67,4 ± 3,3 %** | 90,9 ± 1,8 % | **55,1 %** | 54,3 % | 68,4 % | 92,0 % | 82 | 44 |

* Le LSTM a une meilleure accuracy sur **les 5 découpages** (+6,2 points en moyenne) et un meilleur F1 sur `Medium`, `High` et `Critical`. Le rappel `Critical` est équivalent.
* Il **sous-trie deux fois moins** (43 patients classés à un niveau inférieur au niveau réel, contre 82) : c'est l'erreur la plus dangereuse aux urgences. La baseline classe 30 patients `High` en `Medium` et 20 patients `Medium` en `Low`, car elle ne voit pas la tendance.
* Le F1 macro plus faible vient d'une seule classe : les 30 patients en détérioration encore étiquetés `Low` (5 % du sous-ensemble). Le LSTM en classe 27 en `Medium` : une tendance à la hausse le fait monter d'un niveau. C'est un sur-triage d'un niveau, prudent, mais qui pèse un quart du F1 macro.
* Conclusion : sur les trajectoires de détérioration, le modèle temporel apporte un gain réel par rapport à l'instantané, sauf pour les détériorations débutantes encore `Low`. Le F1 macro sur ce sous-ensemble ne suffit pas à le montrer.
* Variante testée puis écartée : un LSTM recevant aussi directement les valeurs du dernier pas (connexion résiduelle vers la tête de classification). Sur la validation, elle n'est pas meilleure (F1 macro détérioration 68,6 % contre 69,3 %), donc non retenue. Le test n'a pas servi à ce choix.

## 5. Inférence et re-inférence dynamique

* `predict_deterioration(history)` / `dl_predict(history)` (`dl/predict_dl.py`) : retourne `None` si `len(history) < 3`, sinon `(niveau, probabilité)`.
* Pour le scénario `P1` (`scenarios/scenario_complet.json`), le modèle prédit `Critical` avec une probabilité calibrée de `0.9921` (score brut `0.9957`), produisant `DL_Risk(P1,Critical,0.99)`.
* `update_and_repredict(history, new_measurement)` permet au Membre 6 de recalculer la prédiction dès qu'une nouvelle mesure arrive dans le scénario dynamique.

## 6. Calibration des probabilités

Le pont ML/DL (Membre 2) donne la priorité au DL si sa probabilité est `>= 0.80` : ce score doit refléter la fréquence réelle de bonnes réponses. `python -m dl.calibrate_dl` applique le *temperature scaling* (module commun `calibration.py`) : `softmax(logits / T)`, avec un seul paramètre `T` ajusté en minimisant la log-loss sur la **validation** (241 patients jamais vus à l'entraînement), puis mesuré sur le test. La fonction est croissante : la classe prédite, l'accuracy, le F1 et les matrices de confusion ne changent pas. `T` est enregistré dans `dl/artifacts/calibration.json` et appliqué par `predict_dl.py` (T = 1 si le fichier est absent). `python -m dl.train_dl` relance automatiquement la calibration après l'entraînement, pour que `T` corresponde toujours au modèle enregistré.

| Test (240 patients) | ECE | Brier | Log-loss | Confiance moyenne | Accuracy |
|---|---|---|---|---|---|
| Softmax brut | 0,034 | 0,167 | 0,279 | 0,913 | 88,33 % |
| **Calibré (T = 1,12)** | **0,018** | **0,165** | **0,274** | 0,902 | 88,33 % |

* Le modèle n'était que légèrement trop confiant : dans la tranche de confiance 0,9 à 1,0, il annonçait 0,979 pour 95,5 % de bonnes réponses (179 patients). Après calibration, il annonce 0,977 pour 96,4 % (166 patients).
* Les décisions de l'agent sont identiques avant et après calibration (mêmes faits dérivés, allocations et plans dans les quatre journaux de démonstration). Seules les probabilités affichées baissent légèrement, par exemple P1 passe de 0,9957 à 0,9921.
* Le module ML (Membre 3) est mesuré avec le même outil mais n'est pas recalibré (voir `docs/rapport_bloc3_ml.md`).

## 7. Section commune ML vs DL (avec le Membre 3)

| Critère | Machine Learning (Membre 3) | Deep Learning (Membre 4) |
|---|---|---|
| **Données d'entrée** | Instantané courant (6 constantes + 8 symptômes) | Série temporelle (`hr`, `bp`, `spo2` sur 3 à 8 pas) |
| **Modèle retenu** | Decision Tree (parmi 5 modèles tabulaires) | LSTM PyTorch (comparé à GRU et RF dernier pas) |
| **Force principale** | Rapide, interprétable, fonctionne dès l'arrivée ($t_0$) | Détecte la dynamique de détérioration ou d'amélioration |
| **Cas où il n'agit pas** | — | Séquence $< 3$ mesures (`dl_predict` retourne `None`) |
| **Intégration KB** | `ML_Risk(p, niveau, prob)` | `DL_Risk(p, niveau, prob)` (prioritaire si `prob >= 0.80`) |

## 8. Limites

* Les données sont entièrement synthétiques et restreintes à 3 constantes (`hr`, `bp`, `spo2`) afin de respecter le contrat de `Patient.snapshot()`.
* La calibration est mesurée sur des données simulées : elle ne vaut pas calibration clinique.
* Les détériorations débutantes encore `Low` sont presque toujours classées `Medium` (sur-triage d'un niveau).
* La taille modérée du jeu de données (1 600 patients) impose une régularisation stricte (`dropout`, `weight_decay`, `early stopping`) et interdit toute extrapolation médicale réelle.
