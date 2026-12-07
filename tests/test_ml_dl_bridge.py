"""Tests unitaires pour le pont ML/DL -> KB et la résolution de conflits (Bloc 2 - Membre 2)."""
from inference import forward_chain
from kb import KnowledgeBase
from ml_dl_bridge import BridgeThresholds, apply_ml_dl_bridge


def test_bridge_dl_overrides_ml_above_threshold():
    kb = KnowledgeBase()
    kb.assert_fact(("Patient", "P1"))
    kb.assert_fact(("HasSymptom", "P1", "ChestPain"))
    kb.assert_fact(("ML_Risk", "P1", "High", 0.87), source="ml")
    kb.assert_fact(("DL_Risk", "P1", "Critical", 0.91), source="dl")

    derived, trace = apply_ml_dl_bridge(kb)
    assert ("ResourceConflictMLDL", "P1") in derived
    assert ("CriticalRisk", "P1") in derived
    assert ("RequiresUrgentEvaluation", "P1") in derived
    assert any("DL prime" in line for line in trace)

    # Puis chaînage avant -> RequiresICU(P1) et RequiresSpecialist(P1, Cardiology)
    all_derived, _ = forward_chain(kb)
    assert ("RequiresICU", "P1") in all_derived
    assert ("RequiresSpecialist", "P1", "Cardiology") in all_derived


def test_bridge_precaution_when_dl_below_threshold():
    kb = KnowledgeBase()
    kb.assert_fact(("Patient", "P1"))
    kb.assert_fact(("ML_Risk", "P1", "High", 0.82), source="ml")
    # DL incertain (< 0.80) prédit Medium
    kb.assert_fact(("DL_Risk", "P1", "Medium", 0.55), source="dl")

    derived, trace = apply_ml_dl_bridge(kb)
    # Principe de précaution : on retient le niveau le plus élevé (High)
    assert ("HighRisk", "P1") in derived
    assert ("CriticalRisk", "P1") not in derived
    assert any("précaution" in line for line in trace)


def test_bridge_ml_high_with_chest_pain_triggers_urgent_even_without_low_bp():
    kb = KnowledgeBase()
    kb.assert_fact(("Patient", "P4"))
    kb.assert_fact(("HasSymptom", "P4", "ChestPain"))
    kb.assert_fact(("ML_Risk", "P4", "High", 0.72), source="ml")

    derived, _ = apply_ml_dl_bridge(kb, BridgeThresholds(ml_high_threshold=0.75, ml_chest_pain_threshold=0.70))
    assert ("RequiresUrgentEvaluation", "P4") in derived


def test_bridge_ignores_low_confidence_predictions():
    kb = KnowledgeBase()
    kb.assert_fact(("Patient", "P5"))
    kb.assert_fact(("DL_Risk", "P5", "Critical", 0.45), source="dl")
    derived, _ = apply_ml_dl_bridge(kb)
    assert ("CriticalRisk", "P5") not in derived


# ---------------------------------------------------------------- niveau sous son seuil
# Un niveau qui n'atteint pas son propre seuil descend au niveau le plus élevé dont le seuil
# est atteint, au lieu de ne rien produire (sinon « Critical 0.78 » donnait moins que « High 0.78 »).
RANK = {"CriticalRisk": 3, "HighRisk": 2, "ModerateRisk": 1}


def _bridge(*facts):
    kb = KnowledgeBase()
    kb.assert_fact(("Patient", "P1"))
    for fact in facts:
        kb.assert_fact(fact, source=fact[0][:2].lower())
    return apply_ml_dl_bridge(kb)


def _risk(derived):
    return max((RANK[f[0]] for f in derived if f[0] in RANK and f[1] == "P1"), default=0)


def test_conflict_precaution_level_under_its_threshold_steps_down():
    derived, trace = _bridge(("ML_Risk", "P1", "Low", 0.53), ("DL_Risk", "P1", "Critical", 0.78))
    assert ("HighRisk", "P1") in derived
    assert ("CriticalRisk", "P1") not in derived
    assert any("BRIDGE_STEP_DOWN" in line for line in trace)


def test_agreement_under_critical_threshold_still_gives_high():
    derived, _ = _bridge(("ML_Risk", "P1", "Critical", 0.78), ("DL_Risk", "P1", "Critical", 0.79))
    assert ("HighRisk", "P1") in derived and ("CriticalRisk", "P1") not in derived


def test_single_dl_under_its_threshold_steps_down():
    assert ("HighRisk", "P1") in _bridge(("DL_Risk", "P1", "Critical", 0.78))[0]
    assert ("ModerateRisk", "P1") in _bridge(("DL_Risk", "P1", "High", 0.65))[0]
    assert _risk(_bridge(("DL_Risk", "P1", "Critical", 0.55))[0]) == 0


def test_a_more_alarming_prediction_never_gives_a_lower_risk():
    levels = ("Medium", "High", "Critical")
    for prob in (0.55, 0.62, 0.70, 0.76, 0.78, 0.82, 0.95):
        for source in ("ML_Risk", "DL_Risk"):
            risks = [_risk(_bridge((source, "P1", lvl, prob))[0]) for lvl in levels]
            assert risks == sorted(risks), (source, prob, risks)
