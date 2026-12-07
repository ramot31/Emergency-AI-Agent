"""Calibration des probabilités du modèle temporel (Membre 4) : `python -m dl.calibrate_dl`.

La température est ajustée sur l'ensemble de VALIDATION (patients jamais vus à
l'entraînement), puis mesurée sur le TEST. Le découpage par patient est celui de
`train_dl.py` (même graine), le modèle et le scaler sont ceux sauvegardés.
Résultat : `dl/artifacts/calibration.json`, lu par `predict_dl.py`.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

from calibration import calibration_report, save_report

from .config import DEFAULT_ARTIFACT_DIR, DEFAULT_DATASET_PATH
from .data_generation import load_sequences_from_csv
from .predict_dl import load_dl_model
from .preprocessing import prepare_tensors, split_sequences_by_patient
from .train_dl import _predict_rnn

DEFAULT_CALIBRATION_PATH = DEFAULT_ARTIFACT_DIR / "calibration.json"


def calibrate(dataset_path: str | Path = DEFAULT_DATASET_PATH,
              output: str | Path = DEFAULT_CALIBRATION_PATH) -> dict:
    model, scaler = load_dl_model()
    _, val_s, test_s = split_sequences_by_patient(load_sequences_from_csv(dataset_path))
    X_va, l_va, y_va, _ = prepare_tensors(val_s, scaler)
    X_te, l_te, y_te, _ = prepare_tensors(test_s, scaler)
    _, p_va = _predict_rnn(model, X_va, l_va)
    _, p_te = _predict_rnn(model, X_te, l_te)
    report = calibration_report(
        p_va, y_va, p_te, y_te, f"validation ({len(y_va)} patients, découpage par patient)",
        apply=True,
        reason="appliquée : T est ajusté avec le modèle final lui-même sur des patients de "
               "validation jamais vus à l'entraînement (protocole standard du temperature scaling)")
    report["evaluation_sur"] = f"test ({len(y_te)} patients)"
    save_report(report, output)
    return report


if __name__ == "__main__":
    r = calibrate()
    print(f"Température DL : {r['temperature']} (appliquée : {r['temperature_appliquee']})")
    for k in ("test_avant", "test_apres"):
        print(k, r[k])
