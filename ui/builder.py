"""Construction et validation d'un scénario à partir des choix faits dans l'interface.

Simulation pédagogique : aucun diagnostic ni usage médical réel.
Toutes les saisies sont validées ici (bornes, identifiants uniques, symptômes connus,
références d'événements) avant d'être données à l'agent.
"""
from __future__ import annotations

import copy
import re
from typing import Any, Iterable, Mapping

from ml.config import SYMPTOMS

SPECIALTIES = ("General", "Cardiology", "Pulmonology", "Neurology")
BOUNDS: dict[str, tuple[float, float]] = {
    "age": (0, 120), "heart_rate": (20, 250), "systolic_bp": (40, 260),
    "spo2": (50, 100), "temperature": (30.0, 43.0), "resp_rate": (4, 60),
}
HISTORY_BOUNDS = {"hr": BOUNDS["heart_rate"], "bp": BOUNDS["systolic_bp"], "spo2": BOUNDS["spo2"]}
ID_PATTERN = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,15}$")
EVENT_TYPES = ("resource_unavailable", "resource_available", "new_measurement", "new_patient")
COUNT_KEYS = (*SPECIALTIES, "er", "icu", "rooms", "monitors", "nurses")


# ---------------------------------------------------------------- patients
def validate_patient(patient: Mapping[str, Any], taken_ids: Iterable[str] = ()) -> list[str]:
    """Liste des erreurs (vide = patient valide)."""
    errors: list[str] = []
    pid = str(patient.get("id", "")).strip()
    if not ID_PATTERN.match(pid):
        errors.append("identifiant invalide : une lettre puis lettres/chiffres (16 max), ex. P10")
    elif pid in set(taken_ids):
        errors.append(f"identifiant déjà utilisé : {pid}")
    for key, (low, high) in BOUNDS.items():
        value = patient.get(key)
        if not isinstance(value, (int, float)) or isinstance(value, bool) or not low <= value <= high:
            errors.append(f"{key} doit être un nombre entre {low} et {high}")
    unknown = sorted(set(patient.get("symptoms", [])) - set(SYMPTOMS))
    if unknown:
        errors.append("symptômes inconnus : " + ", ".join(unknown))
    for i, point in enumerate(patient.get("history", []), start=1):
        for key, (low, high) in HISTORY_BOUNDS.items():
            value = point.get(key)
            if not isinstance(value, (int, float)) or not low <= value <= high:
                errors.append(f"mesure {i} : {key} doit être entre {low} et {high}")
    return errors


def make_patient(pid: str, age: int, hr: int, bp: int, spo2: int, temperature: float,
                 resp_rate: int, symptoms: Iterable[str],
                 history: Iterable[Mapping[str, Any]] = ()) -> dict[str, Any]:
    """Patient au format des scénarios ; la mesure actuelle termine l'historique."""
    points = [{"hr": int(h["hr"]), "bp": int(h["bp"]), "spo2": int(h["spo2"])} for h in history]
    current = {"hr": int(hr), "bp": int(bp), "spo2": int(spo2)}
    if not points or points[-1] != current:
        points.append(current)
    return {"id": pid.strip(), "age": int(age), "heart_rate": int(hr), "systolic_bp": int(bp),
            "spo2": int(spo2), "temperature": float(temperature), "resp_rate": int(resp_rate),
            "symptoms": list(symptoms), "history": points}


# ---------------------------------------------------------------- ressources
def counts_from_resources(resources: Mapping[str, list]) -> dict[str, int]:
    counts = {key: 0 for key in COUNT_KEYS}
    for doctor in resources.get("doctors", []):
        counts[doctor["specialty"]] = counts.get(doctor["specialty"], 0) + 1
    beds = resources.get("beds", [])
    counts["er"] = sum(b["type"] == "Emergency" for b in beds)
    counts["icu"] = sum(b["type"] == "ICU" for b in beds)
    counts["rooms"] = len(resources.get("rooms", []))
    counts["monitors"] = sum(e["kind"] == "Monitor" for e in resources.get("equipment", []))
    counts["nurses"] = len(resources.get("nurses", []))
    return counts


def resources_from_counts(counts: Mapping[str, int]) -> dict[str, list[dict]]:
    if any(int(counts.get(k, 0)) < 0 for k in COUNT_KEYS):
        raise ValueError("les quantités de ressources doivent être positives")
    specialties = [s for s in SPECIALTIES for _ in range(int(counts.get(s, 0)))]
    if not specialties:
        raise ValueError("il faut au moins un médecin")
    n = lambda key: int(counts.get(key, 0))
    return {"doctors": [{"id": f"D{i}", "specialty": s} for i, s in enumerate(specialties, 1)],
            "nurses": [{"id": f"N{i}"} for i in range(1, n("nurses") + 1)],
            "beds": ([{"id": f"E{i}", "type": "Emergency"} for i in range(1, n("er") + 1)]
                     + [{"id": f"ICU{i}", "type": "ICU"} for i in range(1, n("icu") + 1)]),
            "rooms": [{"id": f"R{i}"} for i in range(1, n("rooms") + 1)],
            "equipment": [{"id": f"M{i}", "kind": "Monitor"} for i in range(1, n("monitors") + 1)]}


def resource_ids(resources: Mapping[str, list]) -> list[str]:
    return [r["id"] for kind in ("doctors", "beds", "rooms", "equipment") for r in resources.get(kind, [])]


# ---------------------------------------------------------------- événements
def validate_events(events: Iterable[Mapping[str, Any]], resources: Mapping[str, list],
                    patient_ids: Iterable[str]) -> list[str]:
    errors: list[str] = []
    known_resources, known_patients = set(resource_ids(resources)), set(patient_ids)
    for i, event in enumerate(events, start=1):
        kind = event.get("type")
        if kind not in EVENT_TYPES:
            errors.append(f"événement {i} : type inconnu {kind!r}")
        elif kind.startswith("resource_") and event.get("id") not in known_resources:
            errors.append(f"événement {i} : ressource inconnue {event.get('id')!r}")
        elif kind == "new_measurement":
            if event.get("patient") not in known_patients:
                errors.append(f"événement {i} : patient inconnu {event.get('patient')!r}")
            for key, (low, high) in HISTORY_BOUNDS.items():
                if not low <= event.get(key, -1) <= high:
                    errors.append(f"événement {i} : {key} doit être entre {low} et {high}")
        elif kind == "new_patient":
            new = event.get("patient", {})
            errors += [f"événement {i} : {e}" for e in validate_patient(new, known_patients)]
            known_patients.add(new.get("id"))
    return errors


# ---------------------------------------------------------------- scénario
def build_state(resources: Mapping[str, list], patients: Iterable[Mapping[str, Any]]) -> dict:
    """État initial au format de `scenarios/scenario_complet.json` (copies, rien n'est modifié)."""
    patients = [copy.deepcopy(dict(p)) for p in patients]
    ids = [p["id"] for p in patients]
    if not patients:
        raise ValueError("choisissez au moins un patient")
    if len(ids) != len(set(ids)):
        raise ValueError("identifiants de patients en double")
    for p in patients:
        errors = validate_patient(p, [])
        if errors:
            raise ValueError(f"{p['id']} : " + " ; ".join(errors))
    return {**copy.deepcopy(dict(resources)), "patients": patients}


def hospital_scenario(hospital: Mapping[str, Any], pool: Iterable[Mapping[str, Any]]
                      ) -> tuple[dict, list[dict], int | None]:
    """(état initial, événements, actions exécutées avant les événements) d'un hôpital synthétique."""
    patients = {item["patient"]["id"]: item["patient"] for item in pool}
    state = build_state(hospital["ressources"], [patients[pid] for pid in hospital["patients"]])
    script = hospital.get("evenements") or {"apres": 2, "liste": []}
    return state, copy.deepcopy(script["liste"]), script["apres"]
