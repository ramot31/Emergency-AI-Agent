"""Calibration des probabilités ML / DL par *temperature scaling* (Blocs 3 et 6).

Simulation pédagogique, sans aucun usage médical réel.

Problème : un classifieur peut être correct en classement (bonne classe prédite) mais
trop sûr de lui (probabilités proches de 1). Or le pont ML/DL -> KB compare ces
probabilités à des seuils (0,75 ; 0,80 ; 0,85) : elles doivent donc refléter la
fréquence réelle de bonnes réponses.

Méthode (Guo et al., 2017) : p_T(k) = p(k)^(1/T) / somme_j p(j)^(1/T), ce qui équivaut à
softmax(logits / T). Un seul paramètre T > 0 est ajusté en minimisant la log-vraisemblance
négative sur des données NON utilisées pour l'entraînement (validation, ou prédictions
hors échantillon). T > 1 adoucit des probabilités trop confiantes. Comme la fonction est
croissante, l'ordre des classes est conservé : la classe prédite, donc accuracy, rappel,
F1 et matrices de confusion, ne change pas.

Mesures : ECE (Expected Calibration Error, écart moyen entre confiance et taux de bonnes
réponses par tranche de confiance), score de Brier multi-classe et log-loss.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np

EPS = 1e-6
_T_GRID = np.exp(np.linspace(np.log(0.25), np.log(25.0), 1201))


def apply_temperature(probs: Any, temperature: float) -> np.ndarray:
    """Applique T à des probabilités (vecteur ou matrice n x k) ; ordre des classes conservé."""
    p = np.clip(np.asarray(probs, dtype=np.float64), EPS, 1.0)
    logp = np.log(p) / float(temperature)
    logp -= logp.max(axis=-1, keepdims=True)
    out = np.exp(logp)
    return out / out.sum(axis=-1, keepdims=True)


def log_loss(probs: np.ndarray, y: np.ndarray) -> float:
    p = np.clip(probs[np.arange(len(y)), y], EPS, 1.0)
    return float(-np.log(p).mean())


def fit_temperature(probs: Any, y: Any) -> float:
    """T minimisant la log-loss sur (probs, y) ; y = indices de classe."""
    probs, y = np.asarray(probs, dtype=np.float64), np.asarray(y, dtype=int)
    losses = [log_loss(apply_temperature(probs, t), y) for t in _T_GRID]
    return float(_T_GRID[int(np.argmin(losses))])


def expected_calibration_error(probs: np.ndarray, y: np.ndarray, n_bins: int = 10) -> float:
    conf, pred = probs.max(axis=1), probs.argmax(axis=1)
    bins = np.minimum((conf * n_bins).astype(int), n_bins - 1)
    ece = 0.0
    for b in range(n_bins):
        mask = bins == b
        if mask.any():
            ece += mask.mean() * abs(float((pred[mask] == y[mask]).mean()) - float(conf[mask].mean()))
    return float(ece)


def brier_score(probs: np.ndarray, y: np.ndarray) -> float:
    onehot = np.zeros_like(probs)
    onehot[np.arange(len(y)), y] = 1.0
    return float(((probs - onehot) ** 2).sum(axis=1).mean())


def reliability_table(probs: np.ndarray, y: np.ndarray, n_bins: int = 10) -> list[dict[str, float]]:
    """Par tranche de confiance : effectif, confiance moyenne, taux de bonnes réponses."""
    conf, pred = probs.max(axis=1), probs.argmax(axis=1)
    bins = np.minimum((conf * n_bins).astype(int), n_bins - 1)
    rows = []
    for b in range(n_bins):
        mask = bins == b
        if mask.any():
            rows.append({"tranche": f"[{b / n_bins:.1f}, {(b + 1) / n_bins:.1f}[",
                         "effectif": int(mask.sum()),
                         "confiance_moyenne": round(float(conf[mask].mean()), 4),
                         "taux_correct": round(float((pred[mask] == y[mask]).mean()), 4)})
    return rows


def calibration_metrics(probs: Any, y: Any) -> dict[str, float]:
    probs, y = np.asarray(probs, dtype=np.float64), np.asarray(y, dtype=int)
    return {"ece": round(expected_calibration_error(probs, y), 4),
            "brier": round(brier_score(probs, y), 4),
            "log_loss": round(log_loss(probs, y), 4),
            "confiance_moyenne": round(float(probs.max(axis=1).mean()), 4),
            "accuracy": round(float((probs.argmax(axis=1) == y).mean()), 4)}


def calibration_report(fit_probs: Any, fit_y: Any, eval_probs: Any, eval_y: Any,
                       fit_source: str, apply: bool = True, reason: str = "") -> dict[str, Any]:
    """Ajuste T sur (fit_probs, fit_y) puis mesure avant / après sur (eval_probs, eval_y).
    `apply=False` : T est mesuré et documenté mais pas utilisé en inférence (T appliqué = 1)."""
    temperature = fit_temperature(fit_probs, fit_y)
    after = apply_temperature(eval_probs, temperature)
    return {
        "methode": "temperature scaling (un paramètre, ordre des classes conservé)",
        "temperature": round(temperature, 4),
        "temperature_appliquee": round(temperature, 4) if apply else 1.0,
        "decision": reason,
        "ajustement_sur": fit_source,
        "ajustement_avant": calibration_metrics(fit_probs, fit_y),
        "ajustement_apres": calibration_metrics(apply_temperature(fit_probs, temperature), fit_y),
        "test_avant": calibration_metrics(eval_probs, eval_y),
        "test_apres": calibration_metrics(after, eval_y),
        "fiabilite_test_avant": reliability_table(np.asarray(eval_probs, dtype=np.float64), np.asarray(eval_y)),
        "fiabilite_test_apres": reliability_table(after, np.asarray(eval_y)),
    }


def save_report(report: dict[str, Any], path: str | Path) -> None:
    Path(path).write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    load_temperature.cache_clear()


@lru_cache(maxsize=8)
def load_temperature(path: str | Path) -> float:
    """Température appliquée en inférence, ou 1,0 (aucune correction) si le fichier est absent."""
    p = Path(path)
    if not p.exists():
        return 1.0
    return float(json.loads(p.read_text(encoding="utf-8"))["temperature_appliquee"])
