"""Données synthétiques pour l'interface : banque de patients et hôpitaux complets.

Simulation pédagogique : aucun diagnostic ni usage médical réel.

Chaque patient suit un *profil* clinique (stable, fièvre, choc, détérioration...) dont les
constantes et l'historique sont tirés au hasard dans des plages réalistes, avec une graine
fixe : `python -m ui.synthetic` régénère exactement les mêmes fichiers.
- `scenarios/synthetique/patients.json` : [{"profil", "description", "patient": {...}}]
- `scenarios/synthetique/hopitaux.json` : [{"id", "nom", "description", "ressources",
  "patients": [ids], "evenements": {"apres": n, "liste": [...]} | null}]
"""
from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "scenarios" / "synthetique"
PATIENTS_FILE = DATA_DIR / "patients.json"
HOSPITALS_FILE = DATA_DIR / "hopitaux.json"
SEED = 2026
PER_PROFILE = 3

Vitals = tuple[int, int, int]                      # (fc, pas, spo2)


def _series(rng: random.Random, start: Vitals, end: Vitals, n: int) -> list[dict[str, int]]:
    """Historique de n mesures allant de `start` à `end` (bruit léger, dernière = `end`)."""
    out = []
    for i in range(n):
        t = i / (n - 1) if n > 1 else 1.0
        hr, bp, spo2 = (round(a + (b - a) * t) for a, b in zip(start, end))
        if 0 < i < n - 1:
            hr, bp = hr + rng.randint(-2, 2), bp + rng.randint(-2, 2)
        out.append({"hr": hr, "bp": bp, "spo2": min(100, spo2)})
    return out


def _patient(rng: random.Random, age: tuple[int, int], end: Vitals, temp: tuple[float, float],
             rr: tuple[int, int], symptoms: list[str], history: list[dict[str, int]]) -> dict:
    return {"age": rng.randint(*age), "heart_rate": end[0], "systolic_bp": end[1], "spo2": end[2],
            "temperature": round(rng.uniform(*temp), 1), "resp_rate": rng.randint(*rr),
            "symptoms": symptoms, "history": history}


def _stable(rng):
    end = (rng.randint(65, 90), rng.randint(112, 135), rng.randint(96, 99))
    return _patient(rng, (18, 70), end, (36.5, 37.3), (12, 18),
                    rng.sample(["Headache", "Nausea"], rng.randint(0, 1)),
                    _series(rng, end, end, rng.randint(1, 2)))


def _fever(rng):
    end = (rng.randint(86, 99), rng.randint(110, 130), rng.randint(95, 98))
    return _patient(rng, (18, 64), end, (38.3, 39.5), (14, 20),
                    ["Fever"] + rng.sample(["Headache", "Weakness"], rng.randint(0, 1)),
                    _series(rng, end, end, 1))


def _abdominal(rng):
    end = (rng.randint(70, 95), rng.randint(115, 135), rng.randint(96, 99))
    return _patient(rng, (18, 60), end, (36.6, 37.5), (12, 18),
                    ["AbdominalPain"] + rng.sample(["Nausea"], rng.randint(0, 1)),
                    _series(rng, end, end, 1))


def _chest_low_bp(rng):
    end = (rng.randint(102, 120), rng.randint(82, 89), rng.randint(93, 96))
    start = (end[0] - rng.randint(8, 15), end[1] + rng.randint(8, 15), min(99, end[2] + 2))
    return _patient(rng, (45, 80), end, (36.6, 37.6), (16, 22), ["ChestPain"],
                    _series(rng, start, end, rng.randint(2, 3)))


def _dyspnea(rng):
    end = (rng.randint(100, 116), rng.randint(105, 125), rng.randint(88, 91))
    return _patient(rng, (35, 80), end, (36.8, 37.8), (24, 30), ["ShortnessOfBreath"],
                    _series(rng, end, end, 1))


def _shock(rng):
    end = (rng.randint(118, 140), rng.randint(74, 86), rng.randint(82, 88))
    start = (end[0] - 25, end[1] + 30, end[2] + 8)
    return _patient(rng, (60, 88), end, (36.0, 38.0), (24, 32), ["Weakness"],
                    _series(rng, start, end, rng.randint(4, 6)))


def _confusion(rng):
    end = (rng.randint(95, 120), rng.randint(76, 88), rng.randint(91, 95))
    return _patient(rng, (65, 92), end, (36.5, 38.0), (18, 26), ["Confusion"],
                    _series(rng, end, end, 1))


def _elderly_fever(rng):
    end = (rng.randint(90, 105), rng.randint(105, 125), rng.randint(88, 91))
    return _patient(rng, (72, 92), end, (38.5, 39.6), (20, 26), ["Fever", "Weakness"],
                    _series(rng, end, end, 1))


def _slow_decline(rng):
    end = (rng.randint(96, 100), rng.randint(91, 96), rng.randint(92, 94))
    start = (rng.randint(70, 78), rng.randint(128, 135), rng.randint(98, 99))
    return _patient(rng, (40, 75), end, (36.6, 37.6), (16, 22), ["Weakness"],
                    _series(rng, start, end, rng.randint(5, 6)))


def _fast_decline(rng):
    end = (rng.randint(125, 140), rng.randint(80, 88), rng.randint(85, 89))
    start = (rng.randint(80, 90), rng.randint(120, 130), rng.randint(96, 98))
    return _patient(rng, (45, 85), end, (37.0, 38.5), (22, 30),
                    rng.sample(["ChestPain", "ShortnessOfBreath"], 1),
                    _series(rng, start, end, rng.randint(4, 5)))


def _improving(rng):
    end = (rng.randint(82, 92), rng.randint(115, 125), rng.randint(95, 97))
    start = (end[0] + 30, end[1] - 28, end[2] - 6)
    return _patient(rng, (30, 75), end, (36.6, 37.4), (14, 20), ["Weakness"],
                    _series(rng, start, end, rng.randint(4, 5)))


PROFILES: dict[str, tuple[str, Callable[[random.Random], dict]]] = {
    "stable": ("Constantes normales, consultation simple", _stable),
    "fievre": ("Fièvre isolée : au moins risque modéré", _fever),
    "abdominal": ("Douleur abdominale, constantes normales : généraliste", _abdominal),
    "thoracique": ("Douleur thoracique + hypotension : risque élevé, cardiologue", _chest_low_bp),
    "dyspnee": ("Dyspnée + hypoxie + tachypnée : pneumologue", _dyspnea),
    "choc": ("Hypotension + hypoxie sévère qui s'aggravent : critique, USI", _shock),
    "confusion": ("Confusion + hypotension : critique, neurologue", _confusion),
    "age_fievre": ("Patient âgé, fébrile et hypoxique : risque élevé", _elderly_fever),
    "declin_lent": ("Constantes à la limite mais en baisse continue : seul le DL le voit", _slow_decline),
    "declin_rapide": ("Détérioration rapide sur plusieurs mesures : critique", _fast_decline),
    "amelioration": ("Constantes qui s'améliorent après un épisode aigu", _improving),
}


def generate_patients(seed: int = SEED, per_profile: int = PER_PROFILE) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    pool = []
    for profile, (description, make) in PROFILES.items():
        for _ in range(per_profile):
            patient = {"id": f"S{len(pool) + 1:02d}", **make(rng)}
            pool.append({"profil": profile, "description": description, "patient": patient})
    return pool


def _resources(doctors: list[str], er: int, icu: int, rooms: int, monitors: int,
               nurses: int = 2) -> dict[str, list[dict]]:
    return {"doctors": [{"id": f"D{i}", "specialty": s} for i, s in enumerate(doctors, 1)],
            "nurses": [{"id": f"N{i}"} for i in range(1, nurses + 1)],
            "beds": ([{"id": f"E{i}", "type": "Emergency"} for i in range(1, er + 1)]
                     + [{"id": f"ICU{i}", "type": "ICU"} for i in range(1, icu + 1)]),
            "rooms": [{"id": f"R{i}"} for i in range(1, rooms + 1)],
            "equipment": [{"id": f"M{i}", "kind": "Monitor"} for i in range(1, monitors + 1)]}


def generate_hospitals(pool: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Six environnements complets ; les patients sont choisis par profil dans la banque."""
    by_profile: dict[str, list[str]] = {}
    for item in pool:
        by_profile.setdefault(item["profil"], []).append(item["patient"]["id"])
    pick = lambda profile, k=0: by_profile[profile][k]
    patient = {item["patient"]["id"]: item["patient"] for item in pool}
    standard = _resources(["Cardiology", "General", "Pulmonology"], er=3, icu=1, rooms=2, monitors=1)
    return [
        {"id": "standard", "nom": "Service d'urgences standard",
         "description": "Trois médecins, trois lits d'urgence, un lit USI : charge normale.",
         "ressources": standard,
         "patients": [pick("thoracique"), pick("fievre"), pick("abdominal"), pick("stable")],
         "evenements": None},
        {"id": "penurie", "nom": "Petit centre en pénurie",
         "description": "Un seul généraliste, un lit d'urgence, pas d'USI : le patient en choc "
                        "est placé en mode dégradé ou à rediriger.",
         "ressources": _resources(["General"], er=1, icu=0, rooms=1, monitors=0, nurses=1),
         "patients": [pick("choc"), pick("fievre", 1), pick("abdominal", 1), pick("stable", 1)],
         "evenements": None},
        {"id": "grand", "nom": "Grand hôpital universitaire",
         "description": "Six médecins de quatre spécialités, trois lits USI : presque tout le monde "
                        "est servi avec le bon spécialiste.",
         "ressources": _resources(["Cardiology", "General", "General", "Pulmonology", "Neurology",
                                   "Cardiology"], er=5, icu=3, rooms=3, monitors=3, nurses=4),
         "patients": [pick("choc"), pick("confusion"), pick("thoracique", 1), pick("dyspnee"),
                      pick("age_fievre"), pick("fievre", 2), pick("abdominal", 2),
                      pick("amelioration")],
         "evenements": None},
        {"id": "afflux", "nom": "Afflux massif (crise)",
         "description": "Deux médecins pour sept patients dont plusieurs critiques : la priorité "
                        "décide qui est servi, les autres attendent avec une explication.",
         "ressources": _resources(["General", "Cardiology"], er=2, icu=1, rooms=1, monitors=1),
         "patients": [pick("declin_rapide"), pick("choc", 1), pick("thoracique", 2), pick("dyspnee", 1),
                      pick("fievre"), pick("stable", 2), pick("abdominal")],
         "evenements": None},
        {"id": "panne_usi", "nom": "Panne de l'USI en plein plan",
         "description": "Après deux actions, ICU1 tombe en panne et un patient critique arrive : "
                        "l'agent abandonne le plan et replanifie.",
         "ressources": standard,
         "patients": [pick("choc", 2), pick("fievre", 1), pick("stable")],
         "evenements": {"apres": 2, "liste": [
             {"type": "resource_unavailable", "id": "ICU1"},
             {"type": "new_patient", "patient": patient[pick("declin_rapide", 1)]}]}},
        {"id": "surveillance", "nom": "Détérioration sous surveillance",
         "description": "Un patient aux constantes limites se dégrade mesure après mesure : le DL "
                        "relève le risque, les besoins changent, nouveau plan.",
         "ressources": standard,
         "patients": [pick("declin_lent"), pick("fievre", 2), pick("abdominal", 1)],
         "evenements": {"apres": None, "liste": [
             {"type": "new_measurement", "patient": pick("declin_lent"), "hr": 112, "bp": 86, "spo2": 89},
             {"type": "new_measurement", "patient": pick("declin_lent"), "hr": 124, "bp": 80, "spo2": 86}]}},
    ]


def write(seed: int = SEED) -> tuple[Path, Path]:
    pool = generate_patients(seed)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    PATIENTS_FILE.write_text(json.dumps(pool, ensure_ascii=False, indent=1), encoding="utf-8")
    HOSPITALS_FILE.write_text(json.dumps(generate_hospitals(pool), ensure_ascii=False, indent=1),
                              encoding="utf-8")
    return PATIENTS_FILE, HOSPITALS_FILE


def load_patients() -> list[dict[str, Any]]:
    if not PATIENTS_FILE.exists():
        write()
    return json.loads(PATIENTS_FILE.read_text(encoding="utf-8"))


def load_hospitals() -> list[dict[str, Any]]:
    if not HOSPITALS_FILE.exists():
        write()
    return json.loads(HOSPITALS_FILE.read_text(encoding="utf-8"))


if __name__ == "__main__":
    for path in write():
        print(f"écrit : {path.relative_to(ROOT).as_posix()}")
