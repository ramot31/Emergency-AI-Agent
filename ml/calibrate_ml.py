"""Calibration des probabilités du modèle ML (Membre 3) : `python -m ml.calibrate_ml`.

Le découpage apprentissage / test est celui de `train_ml.py` (même graine, même
stratification). La température est ajustée sur des prédictions HORS ÉCHANTILLON de
l'ensemble d'apprentissage (validation croisée à 4 plis, même modèle et mêmes
hyperparamètres que le pipeline sauvegardé), puis mesurée sur le test, jamais utilisé
pour l'ajustement. Résultat : `ml/artifacts/calibration.json`.

La température n'est PAS appliquée en inférence (diagnostic seulement) : le modèle final
n'a pas d'ensemble de validation propre, et les arbres réentraînés par la validation
croisée (sur 3/4 des données) ne sont pas le modèle déployé, ce qui biaise T. Sur le test,
la correction dégrade d'ailleurs l'ECE. `predict_ml.py` renvoie donc les scores bruts.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.model_selection import StratifiedKFold, cross_val_predict, train_test_split

from calibration import calibration_report, save_report

from .config import DEFAULT_ARTIFACT_DIR, DEFAULT_DATASET_PATH, RANDOM_STATE
from .predict_ml import load_model
from .preprocessing import make_feature_frame

DEFAULT_CALIBRATION_PATH = DEFAULT_ARTIFACT_DIR / "calibration.json"


def calibrate(dataset_path: str | Path = DEFAULT_DATASET_PATH,
              output: str | Path = DEFAULT_CALIBRATION_PATH) -> dict:
    model = load_model()
    data = pd.read_csv(dataset_path)
    x, y = make_feature_frame(data), data["risk_level"]
    x_train, x_test, y_train, y_test = train_test_split(
        x, y, test_size=0.25, random_state=RANDOM_STATE, stratify=y)
    classes = list(model.classes_)
    cv = StratifiedKFold(n_splits=4, shuffle=True, random_state=RANDOM_STATE)
    oof = cross_val_predict(clone(model), x_train, y_train, cv=cv, method="predict_proba")
    p_test = model.predict_proba(x_test)
    to_idx = lambda labels: np.array([classes.index(v) for v in labels])
    report = calibration_report(
        oof, to_idx(y_train), p_test, to_idx(y_test),
        f"prédictions hors échantillon de l'apprentissage ({len(y_train)} patients, 4 plis)",
        apply=False,
        reason="non appliquée : pas d'ensemble de validation pour le modèle final ; T estimé sur "
               "des arbres réentraînés (biaisé) ; sur le test, la correction dégrade l'ECE "
               "(constat a posteriori, qui rend l'ECE de test non indépendant de cette décision)")
    report["evaluation_sur"] = f"test ({len(y_test)} patients)"
    report["modele"] = type(model.named_steps["classifier"]).__name__
    save_report(report, output)
    return report


if __name__ == "__main__":
    r = calibrate()
    print(f"Température ML ({r['modele']}) : {r['temperature']} (appliquée : {r['temperature_appliquee']})")
    for k in ("test_avant", "test_apres"):
        print(k, r[k])
