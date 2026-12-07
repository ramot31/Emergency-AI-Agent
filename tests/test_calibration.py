"""Calibration des probabilités (temperature scaling) partagée par le ML et le DL."""
import json

import numpy as np

import calibration as C

RNG = np.random.default_rng(0)


def _overconfident_sample(n=4000, k=4, power=3.0):
    """Probabilités vraies, puis version trop confiante (puissance 3 = température 1/3)."""
    true = RNG.dirichlet(np.ones(k) * 0.7, size=n)
    y = np.array([RNG.choice(k, p=p) for p in true])
    sharp = true ** power
    return sharp / sharp.sum(axis=1, keepdims=True), y


def test_temperature_conserve_la_classe_predite():
    probs, _ = _overconfident_sample(500)
    for t in (0.5, 1.0, 2.0, 7.0):
        assert (C.apply_temperature(probs, t).argmax(axis=1) == probs.argmax(axis=1)).all()
    assert np.allclose(C.apply_temperature(probs, 1.0), np.clip(probs, C.EPS, 1) / np.clip(probs, C.EPS, 1).sum(1, keepdims=True))
    assert (C.apply_temperature(probs, 2.0).max(axis=1) <= probs.max(axis=1) + 1e-9).all()


def test_ajustement_retrouve_la_temperature_et_reduit_l_ece():
    probs, y = _overconfident_sample()
    t = C.fit_temperature(probs, y)
    assert 2.5 < t < 3.5                                   # puissance 3 <=> T = 3
    calibrated = C.apply_temperature(probs, t)
    assert C.expected_calibration_error(calibrated, y) < C.expected_calibration_error(probs, y)
    assert C.brier_score(calibrated, y) < C.brier_score(probs, y)


def test_ece_nulle_pour_un_classifieur_parfaitement_calibre():
    probs = np.tile([0.8, 0.2], (1000, 1))
    y = np.array([0] * 800 + [1] * 200)
    assert C.expected_calibration_error(probs, y) < 1e-9


def test_temperature_absente_ou_non_appliquee(tmp_path):
    assert C.load_temperature(str(tmp_path / "absent.json")) == 1.0
    path = tmp_path / "cal.json"
    path.write_text(json.dumps({"temperature": 1.8, "temperature_appliquee": 1.0}), encoding="utf-8")
    assert C.load_temperature(str(path)) == 1.0


def test_rapports_enregistres_ml_et_dl():
    dl = json.loads(open("dl/artifacts/calibration.json", encoding="utf-8").read())
    ml = json.loads(open("ml/artifacts/calibration.json", encoding="utf-8").read())
    assert dl["temperature_appliquee"] == dl["temperature"] > 1.0
    assert dl["test_apres"]["ece"] < dl["test_avant"]["ece"]
    assert dl["test_apres"]["accuracy"] == dl["test_avant"]["accuracy"]     # classe inchangée
    assert ml["temperature_appliquee"] == 1.0 and "non appliquée" in ml["decision"]


def test_prediction_dl_calibree_pour_p1():
    from dl.predict_dl import predict_deterioration
    p1 = [{"hr": 105, "bp": 110, "spo2": 95}, {"hr": 112, "bp": 105, "spo2": 93},
          {"hr": 118, "bp": 98, "spo2": 91}, {"hr": 125, "bp": 90, "spo2": 89},
          {"hr": 132, "bp": 84, "spo2": 87}]
    level, prob = predict_deterioration(p1)
    assert level == "Critical" and 0.80 <= prob < 0.9957     # 0,9957 = score brut (T = 1)
