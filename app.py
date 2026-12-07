"""Interface web de l'agent d'urgences : `streamlit run app.py`.

Simulation pédagogique : aucun diagnostic ni usage médical réel.
Trois façons de lancer le vrai agent (ML, DL, KB, A*, STRIPS, replanification) :
1. une démo prête (les scénarios a, b, c et le scénario complet) ;
2. les données synthétiques (un hôpital complet, ou un environnement + des patients choisis) ;
3. ses propres patients, saisis dans un formulaire.
"""
from __future__ import annotations

import pandas as pd
import streamlit as st

from ml.config import SYMPTOMS
from ui import builder as B
from ui import render
from ui.runner import DEMOS, run_custom, run_demo
from ui.synthetic import load_hospitals, load_patients

st.set_page_config(page_title="Agent d'urgences — simulation", page_icon="🏥", layout="wide")

MODES = ("Démo prête", "Données synthétiques", "Mes patients")
EVENT_LABELS = {"resource_unavailable": "Ressource indisponible (panne, médecin absent)",
                "resource_available": "Ressource de nouveau disponible",
                "new_measurement": "Nouvelle mesure d'un patient",
                "new_patient": "Arrivée d'un nouveau patient"}
COUNT_LABELS = {"General": "Généralistes", "Cardiology": "Cardiologues",
                "Pulmonology": "Pneumologues", "Neurology": "Neurologues",
                "er": "Lits d'urgence", "icu": "Lits USI", "rooms": "Salles d'examen",
                "monitors": "Moniteurs", "nurses": "Infirmiers"}


@st.cache_data
def pool() -> list[dict]:
    return load_patients()


@st.cache_data
def hospitals() -> list[dict]:
    return load_hospitals()


def session_list(key: str) -> list:
    return st.session_state.setdefault(key, [])


def patient_label(p: dict) -> str:
    return (f"{p['id']} — {p['age']} ans, FC {p['heart_rate']}, PAS {p['systolic_bp']}, "
            f"SpO2 {p['spo2']}, {p['temperature']} °C, {len(p.get('history', []))} mesure(s)"
            + (f", {', '.join(p['symptoms'])}" if p.get("symptoms") else ""))


def pool_label(item: dict) -> str:
    return f"[{item['profil']}] {patient_label(item['patient'])}"


def patients_table(patients: list[dict]) -> None:
    rows = [{"Id": p["id"], "Âge": p["age"], "FC": p["heart_rate"], "PAS": p["systolic_bp"],
             "SpO2": p["spo2"], "T °C": p["temperature"], "FR": p["resp_rate"],
             "Symptômes": ", ".join(p.get("symptoms", [])) or "—",
             "Historique (FC/PAS/SpO2)": " → ".join(f"{h['hr']}/{h['bp']}/{h['spo2']}"
                                                    for h in p.get("history", []))}
            for p in patients]
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")


def show_result() -> None:
    res = st.session_state.get("result")
    if res is not None:
        st.divider()
        render.result(res)


def launch(runner, *args) -> None:
    with st.spinner("L'agent raisonne (chargement des modèles ML/DL au premier lancement)…"):
        st.session_state["result"] = runner(*args)


# ---------------------------------------------------------------- environnement
def environment_picker(prefix: str) -> dict:
    """Ressources : un modèle d'hôpital synthétique, ajustable quantité par quantité."""
    templates = {h["id"]: h for h in hospitals()}
    tid = st.selectbox("Partir de l'environnement", list(templates),
                       format_func=lambda k: templates[k]["nom"], key=f"{prefix}_tpl")
    base = B.counts_from_resources(templates[tid]["ressources"])
    counts: dict[str, int] = {}
    for group in (B.SPECIALTIES, ("er", "icu", "rooms", "monitors", "nurses")):
        for col, key in zip(st.columns(5), group):
            counts[key] = col.number_input(COUNT_LABELS[key], 0, 10, base[key],
                                           key=f"{prefix}_{tid}_{key}")
    try:
        resources = B.resources_from_counts(counts)
    except ValueError as exc:
        st.error(str(exc))
        st.stop()
    st.caption("Identifiants : " + ", ".join(B.resource_ids(resources)))
    return resources


# ---------------------------------------------------------------- événements
def events_editor(resources: dict, patients: list[dict]) -> tuple[list[dict], int | None]:
    """Événements optionnels injectés pendant l'exécution du plan (déclenchent la replanification)."""
    events = session_list("events")
    with st.expander(f"Événements pendant l'exécution (optionnel) — {len(events)} prévu(s)",
                     expanded=bool(events)):
        kind = st.selectbox("Type d'événement", list(EVENT_LABELS), format_func=EVENT_LABELS.get)
        ids = [p["id"] for p in patients]
        new_event = None
        if kind.startswith("resource_"):
            rid = st.selectbox("Ressource", B.resource_ids(resources))
            new_event = {"type": kind, "id": rid}
        elif kind == "new_measurement":
            pid = st.selectbox("Patient", ids)
            c1, c2, c3 = st.columns(3)
            new_event = {"type": kind, "patient": pid, "hr": c1.number_input("FC", 20, 250, 110),
                         "bp": c2.number_input("PAS", 40, 260, 90),
                         "spo2": c3.number_input("SpO2", 50, 100, 90)}
        else:
            taken = set(ids) | {e["patient"]["id"] for e in events if e["type"] == "new_patient"}
            choices = [it["patient"] for it in pool() if it["patient"]["id"] not in taken]
            choices += [p for p in session_list("my_patients") if p["id"] not in taken]
            if choices:
                chosen = st.selectbox("Patient qui arrive", choices, format_func=patient_label)
                new_event = {"type": kind, "patient": chosen}
            else:
                st.caption("Aucun patient disponible : tous sont déjà dans le scénario.")
        if new_event and st.button("Ajouter l'événement"):
            events.append(new_event)
            st.rerun()
        for i, event in enumerate(events):
            c1, c2 = st.columns([10, 1])
            detail = {k: (v["id"] if k == "patient" and isinstance(v, dict) else v)
                      for k, v in event.items() if k != "type"}
            c1.markdown(f"{i + 1}. **{EVENT_LABELS[event['type']]}** — `{detail}`")
            if c2.button("✕", key=f"del_event_{i}"):
                events.pop(i)
                st.rerun()
        after_plan = st.checkbox("Appliquer les événements une fois le plan entièrement exécuté")
        apres = None if after_plan else st.number_input(
            "…sinon après ce nombre d'actions exécutées", 0, 50, 2)
    return list(events), apres


def event_text(event: dict) -> str:
    target = event.get("patient", event.get("id"))
    if isinstance(target, dict):
        target = target["id"]
    vitals = f" ({event['hr']}/{event['bp']}/{event['spo2']})" if "hr" in event else ""
    return f"{EVENT_LABELS[event['type']]} : **{target}**{vitals}"


def run_section(title: str, resources: dict, patients: list[dict]) -> None:
    if not patients:
        st.info("Choisissez au moins un patient pour lancer l'agent.")
        return
    patients_table(patients)
    events, apres = events_editor(resources, patients)
    if st.button("▶ Lancer l'agent", type="primary"):
        try:
            state = B.build_state(resources, patients)
        except ValueError as exc:
            st.error(str(exc))
            return
        launch(run_custom, title, state, events, apres)


# ---------------------------------------------------------------- modes
def demo_mode() -> None:
    st.markdown("Les scénarios du projet, exécutés tels quels par l'agent.")
    name = st.radio("Démo", list(DEMOS), format_func=lambda k: DEMOS[k][0])
    st.info(DEMOS[name][1])
    if st.button("▶ Lancer la démo", type="primary"):
        launch(run_demo, name)


def synthetic_mode() -> None:
    sub = st.radio("Choix", ("Un hôpital complet", "Composer : environnement + patients"),
                   horizontal=True)
    items = pool()
    if sub == "Un hôpital complet":
        catalog = {h["id"]: h for h in hospitals()}
        hid = st.selectbox("Hôpital synthétique", list(catalog), format_func=lambda k: catalog[k]["nom"])
        hospital = catalog[hid]
        st.info(hospital["description"])
        counts = B.counts_from_resources(hospital["ressources"])
        st.caption(" · ".join(f"{COUNT_LABELS[k]} : {v}" for k, v in counts.items() if v))
        state, events, apres = B.hospital_scenario(hospital, items)
        patients_table(state["patients"])
        if events:
            when = "après le plan complet" if apres is None else f"après {apres} action(s)"
            st.markdown(f"**Événements prévus ({when}) :** " + " ; ".join(map(event_text, events)))
        if st.button("▶ Lancer l'agent", type="primary"):
            launch(run_custom, hospital["nom"], state, events, apres)
        return

    resources = environment_picker("syn")
    with st.expander("Banque de patients synthétiques (profils)"):
        st.dataframe(pd.DataFrame([{"Id": it["patient"]["id"], "Profil": it["profil"],
                                    "Description": it["description"]} for it in items]),
                     hide_index=True, width="stretch")
    by_id = {it["patient"]["id"]: it for it in items}
    chosen = st.multiselect("Patients", list(by_id), format_func=lambda k: pool_label(by_id[k]))
    run_section("Composition synthétique", resources, [by_id[k]["patient"] for k in chosen])


def patient_form(mine: list[dict]) -> None:
    with st.form("new_patient", clear_on_submit=True):
        st.markdown("**Ajouter un patient** (constantes actuelles + mesures antérieures facultatives)")
        c = st.columns(7)
        pid = c[0].text_input("Identifiant", f"P{len(mine) + 1}")
        age = c[1].number_input("Âge", 0, 120, 60)
        hr = c[2].number_input("FC", 20, 250, 95)
        bp = c[3].number_input("PAS", 40, 260, 110)
        spo2 = c[4].number_input("SpO2 (%)", 50, 100, 95)
        temp = c[5].number_input("Température", 30.0, 43.0, 37.0, step=0.1)
        rr = c[6].number_input("FR", 4, 60, 16)
        symptoms = st.multiselect("Symptômes", list(SYMPTOMS))
        st.caption("Mesures antérieures, de la plus ancienne à la plus récente. La mesure actuelle "
                   "est ajoutée à la fin ; le DL a besoin d'au moins 3 mesures au total.")
        history = st.data_editor(pd.DataFrame({"hr": pd.Series(dtype="Int64"),
                                               "bp": pd.Series(dtype="Int64"),
                                               "spo2": pd.Series(dtype="Int64")}),
                                 num_rows="dynamic", key=f"hist_{len(mine)}", width="stretch",
                                 column_config={"hr": st.column_config.NumberColumn("FC", min_value=20, max_value=250),
                                                "bp": st.column_config.NumberColumn("PAS", min_value=40, max_value=260),
                                                "spo2": st.column_config.NumberColumn("SpO2", min_value=50, max_value=100)})
        if not st.form_submit_button("Ajouter le patient"):
            return
    keys = ("hr", "bp", "spo2")
    rows = [{k: int(r[k]) for k in keys} for r in history.to_dict("records")
            if all(pd.notna(r[k]) for k in keys)]
    patient = B.make_patient(pid, age, hr, bp, spo2, temp, rr, symptoms, rows)
    errors = B.validate_patient(patient, [p["id"] for p in mine])
    if errors:
        st.error(" ; ".join(errors))
        return
    mine.append(patient)
    st.rerun()


def my_patients_mode() -> None:
    mine = session_list("my_patients")
    resources = environment_picker("mine")
    patient_form(mine)
    if mine:
        drop = st.multiselect("Retirer des patients", [p["id"] for p in mine])
        if drop and st.button("Retirer"):
            st.session_state["my_patients"] = [p for p in mine if p["id"] not in drop]
            st.rerun()
    by_id = {it["patient"]["id"]: it for it in pool()}
    taken = {p["id"] for p in mine}
    extra = st.multiselect("Ajouter aussi des patients synthétiques (facultatif)",
                           [k for k in by_id if k not in taken],
                           format_func=lambda k: pool_label(by_id[k]))
    run_section("Mes patients", resources, list(mine) + [by_id[k]["patient"] for k in extra])


# ---------------------------------------------------------------- page
def main() -> None:
    st.title("🏥 Agent d'allocation des ressources aux urgences")
    st.caption("Simulation pédagogique — aucun diagnostic ni usage médical réel. "
               "ML + DL → logique (chaînage avant) → exigences → A* → plan STRIPS → exécution "
               "et replanification.")
    with st.sidebar:
        st.header("Mode")
        mode = st.radio("Que voulez-vous lancer ?", MODES, label_visibility="collapsed")
        if st.session_state.get("mode") != mode:
            st.session_state.update(mode=mode, result=None, events=[])
        st.divider()
        st.markdown("**Ce que vous verrez**\n\nPour chaque cycle de décision : l'état perçu, "
                    "les prédictions ML/DL, les règles déclenchées, les exigences, l'allocation "
                    "A*, le plan STRIPS validé, puis l'exécution. Les événements déclenchent "
                    "un nouveau cycle.")
    {"Démo prête": demo_mode, "Données synthétiques": synthetic_mode,
     "Mes patients": my_patients_mode}[mode]()
    show_result()


main()
