"""LSTM vs baseline sur plusieurs découpages par patient (Membre 4) : `python -m dl.compare_splits`.

Un seul découpage de test ne contient que ~114 trajectoires de détérioration : l'écart
entre deux modèles y dépend fortement du tirage. Ce script ré-entraîne le LSTM (mêmes
hyperparamètres que `train_dl.py`) et la baseline Random Forest (dernier pas) sur 5
découpages par patient (graines 42, 1, 2, 3, 4) et agrège, sur les trajectoires de
détérioration du test, l'accuracy, le F1 par classe, le rappel `Critical` et le nombre de
sous-triages (niveau prédit inférieur au niveau réel) et de sur-triages.

Aucun choix de modèle n'est fait sur ces résultats de test : c'est une évaluation.
Résultat : `dl/artifacts/comparaison_multi_decoupages.json` (~5 min sur CPU).
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import torch
from sklearn.ensemble import RandomForestClassifier
from sklearn.utils.class_weight import compute_class_weight

from .config import DEFAULT_ARTIFACT_DIR, DEFAULT_DATASET_PATH, LABEL_TO_INDEX, RANDOM_STATE, RISK_LEVELS
from .data_generation import load_sequences_from_csv
from .preprocessing import SequenceScaler, extract_last_step_features, prepare_tensors, split_sequences_by_patient
from .train_dl import _compute_metrics, _predict_rnn, _train_rnn

SEEDS = (42, 1, 2, 3, 4)
DETERIORATION = {"deterioration_lente", "deterioration_rapide"}
DEFAULT_OUTPUT = DEFAULT_ARTIFACT_DIR / "comparaison_multi_decoupages.json"


def _summary(y: np.ndarray, pred: np.ndarray) -> dict[str, Any]:
    m = _compute_metrics(y, pred)
    return {"accuracy": m["accuracy"], "f1_macro": m["f1_macro"], "critical_recall": m["critical_recall"],
            "f1_par_classe": {c: m["per_class"][c]["f1"] for c in RISK_LEVELS},
            "sous_triage": int((pred < y).sum()), "sur_triage": int((pred > y).sum()),
            "confusion_matrix": m["confusion_matrix"]}


def _mean_std(values: list[float]) -> dict[str, float]:
    return {"moyenne": round(float(np.mean(values)), 4), "ecart_type": round(float(np.std(values)), 4)}


def _aggregate(runs: list[dict[str, Any]]) -> dict[str, Any]:
    out = {k: _mean_std([r[k] for r in runs]) for k in ("accuracy", "f1_macro", "critical_recall")}
    out["f1_par_classe"] = {c: _mean_std([r["f1_par_classe"][c] for r in runs]) for c in RISK_LEVELS}
    out["sous_triage_total"] = sum(r["sous_triage"] for r in runs)
    out["sur_triage_total"] = sum(r["sur_triage"] for r in runs)
    out["confusion_matrix_cumulee"] = np.sum([r["confusion_matrix"] for r in runs], axis=0).tolist()
    return out


def compare(dataset_path: str | Path = DEFAULT_DATASET_PATH, output: str | Path = DEFAULT_OUTPUT,
            seeds: tuple[int, ...] = SEEDS) -> dict[str, Any]:
    sequences = load_sequences_from_csv(dataset_path)
    per_seed = []
    for seed in seeds:
        train_s, val_s, test_s = split_sequences_by_patient(sequences, random_state=seed)
        scaler = SequenceScaler.fit(train_s)
        X_tr, l_tr, y_tr, _ = prepare_tensors(train_s, scaler)
        X_va, l_va, y_va, _ = prepare_tensors(val_s, scaler)
        X_te, l_te, y_te, traj_te = prepare_tensors(test_s, scaler)
        weights = compute_class_weight("balanced", classes=np.arange(len(RISK_LEVELS)), y=y_tr)
        weights[LABEL_TO_INDEX["Critical"]] *= 1.15
        lstm, _, _ = _train_rnn("lstm", X_tr, l_tr, y_tr, X_va, l_va, y_va,
                                torch.tensor(weights, dtype=torch.float32))
        lstm_pred, _ = _predict_rnn(lstm, X_te, l_te)
        rf = RandomForestClassifier(n_estimators=200, max_depth=10, class_weight="balanced",
                                    random_state=RANDOM_STATE).fit(extract_last_step_features(train_s), y_tr)
        rf_pred = rf.predict(extract_last_step_features(test_s))
        det = np.array([t in DETERIORATION for t in traj_te])
        per_seed.append({"graine": seed, "patients_deterioration": int(det.sum()),
                         "lstm": _summary(y_te[det], lstm_pred[det]),
                         "baseline_rf_dernier_pas": _summary(y_te[det], rf_pred[det]),
                         "test_complet": {"lstm": _compute_metrics(y_te, lstm_pred)["f1_macro"],
                                          "baseline_rf_dernier_pas": _compute_metrics(y_te, rf_pred)["f1_macro"]}})
        print(f"graine {seed} : LSTM acc {per_seed[-1]['lstm']['accuracy']:.3f}, "
              f"RF acc {per_seed[-1]['baseline_rf_dernier_pas']['accuracy']:.3f}", flush=True)
    report = {
        "sous_ensemble": "trajectoires de détérioration du test",
        "graines": list(seeds),
        "patients_deterioration_total": sum(r["patients_deterioration"] for r in per_seed),
        "lstm": _aggregate([r["lstm"] for r in per_seed]),
        "baseline_rf_dernier_pas": _aggregate([r["baseline_rf_dernier_pas"] for r in per_seed]),
        "par_graine": per_seed,
    }
    Path(output).write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    r = compare()
    for name in ("lstm", "baseline_rf_dernier_pas"):
        a = r[name]
        print(name, {k: a[k]["moyenne"] for k in ("accuracy", "f1_macro", "critical_recall")},
              {c: v["moyenne"] for c, v in a["f1_par_classe"].items()},
              "sous-triages", a["sous_triage_total"], "sur-triages", a["sur_triage_total"])
