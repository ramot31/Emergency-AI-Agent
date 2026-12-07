"""Affichage Streamlit d'une exécution de l'agent : bilan, puis chaque cycle étape par étape."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from ui import journal as J
from ui.runner import RunResult

CSS = """
<style>
.pipeline {display:flex; flex-wrap:wrap; gap:.35rem; margin:.2rem 0 1rem}
.pipeline span {padding:.25rem .6rem; border-radius:999px; font-size:.78rem; font-weight:600;
  background:#E6EFEC; color:#0B4F47; border:1px solid #C4D9D3}
.pipeline span.arrow {background:none; border:none; color:#7A8794; padding:.25rem 0}
.phase {border-left:4px solid #C2410C; background:#FBF1EA; padding:.6rem .9rem; border-radius:6px;
  margin:1.4rem 0 .6rem; color:#1C2430}
.phase b {color:#9A3412}
.cyclehead {font-family:Georgia,serif; font-size:1.25rem; margin:1rem 0 .2rem}
.cyclehead small {font-family:inherit; color:#6B7785; font-size:.85rem}
</style>
"""
STAGE_CHIPS = ["Perception", "ML / DL", "Logique", "Exigences", "Recherche A*", "Plan STRIPS",
               "Exécution"]
RISK_COLORS = {"Critical": "#B42318", "High": "#D9480F", "Medium": "#B7791F", "Low": "#2F855A",
               "critique": "#B42318", "élevée": "#D9480F", "modérée": "#B7791F", "standard": "#2F855A"}


def pipeline() -> None:
    chips = '<span class="arrow">→</span>'.join(f"<span>{c}</span>" for c in STAGE_CHIPS)
    st.markdown(f'<div class="pipeline">{chips}</div>', unsafe_allow_html=True)


def _risk_color(value: object) -> str:
    if isinstance(value, str):
        for word, hex_ in RISK_COLORS.items():
            if value.startswith(word):
                return f"color:{hex_}; font-weight:600"
    return ""


def _table(rows: list[dict], colored: bool = False) -> None:
    if not rows:
        st.caption("—")
        return
    df = pd.DataFrame(rows).fillna("—")
    st.dataframe(df.style.map(_risk_color) if colored else df, hide_index=True, width="stretch")


# ---------------------------------------------------------------- étapes d'un cycle
def _stage_state(block: J.Block) -> None:
    for tag, msg in block.stage("etat"):
        st.markdown(f"**{tag}** — {msg}")


def _stage_learning(block: J.Block) -> None:
    st.caption("ML : un instantané des constantes. DL (LSTM) : l'évolution sur ≥ 3 mesures.")
    _table(J.predictions(block.stage("apprentissage")), colored=True)


def _stage_logic(block: J.Block) -> None:
    rules, notes = [], []
    for tag, msg in block.stage("logique"):
        parsed = J.rule_line(msg) if tag == "LOGIQUE" else None
        if parsed:
            rules.append(parsed)
        else:
            notes.append((tag, msg))
    for tag, msg in notes:
        (st.info if "CONFLICT" in msg or "JUGEMENT" in msg else st.markdown)(f"`{tag}` {msg}")
    if rules:
        st.caption(f"{len(rules)} conclusion(s) dérivée(s) par chaînage avant (pont ML/DL + règles).")
        _table(rules)


def _stage_requirements(block: J.Block) -> None:
    st.caption("Ce que la logique exige pour chaque patient : c'est l'entrée de la recherche.")
    _table(J.requirements(block.stage("exigences")), colored=True)


def _stage_search(block: J.Block) -> None:
    for tag, msg in block.stage("recherche"):
        if msg.startswith("allocation A*"):
            st.markdown("**Allocation choisie par A\\***")
            if "rien à changer" in msg:
                st.caption("rien à changer")
            else:
                _table(J.allocation(msg))
        elif tag in ("PREEMPTION", "INVALIDATION"):
            st.warning(f"`{tag}` {msg}")
        elif tag in ("STABLE", "REOUVERTURE"):
            st.info(f"`{tag}` {msg}")
        elif msg.startswith("- "):
            st.markdown(f"&nbsp;&nbsp;⏳ {msg[2:]}")
        else:
            st.markdown(msg)


def _stage_plan(block: J.Block) -> None:
    for tag, msg in block.stage("plan"):
        if tag == "PLAN" and " non planifié" not in msg:
            actions = J.plan_actions(msg)
            st.markdown(f"**{len(actions)} action(s)**" if actions else "_plan vide_")
            if actions:
                st.markdown("\n".join(f"{i}. `{a}`" for i, a in enumerate(actions, 1)))
        elif tag == "PARALLELE":
            st.markdown(f"⇉ {msg}")
        elif tag == "VALIDATION":
            (st.success if "VALIDE" in msg and "INVALIDE" not in msg else st.error)(msg)
        else:
            st.warning(msg)


def _stage_exec(block: J.Block) -> None:
    for tag, msg in block.stage("execution"):
        if tag == "EXEC":
            st.markdown(f"✅ `{msg}`")
        elif tag == "REEVALUATION":
            st.info(f"Réévaluation — {msg}")
        else:
            st.warning(f"`{tag}` {msg}")


STAGE_VIEWS = {"etat": _stage_state, "apprentissage": _stage_learning, "logique": _stage_logic,
               "exigences": _stage_requirements, "recherche": _stage_search, "plan": _stage_plan,
               "execution": _stage_exec}


def _cycle(block: J.Block) -> None:
    title, _, version = block.title.partition(" sur l'")
    suffix = f" <small>({version})</small>" if version else ""
    st.markdown(f'<div class="cyclehead">🔁 {title}{suffix}</div>', unsafe_allow_html=True)
    tabs = st.tabs([label for _, label, _ in J.STAGES])
    for tab, (key, _, _) in zip(tabs, J.STAGES):
        with tab:
            if block.stage(key):
                STAGE_VIEWS[key](block)
            else:
                st.caption("Rien à signaler à cette étape pour ce cycle.")


def _phase(block: J.Block) -> None:
    st.markdown(f'<div class="phase">📍 <b>{block.title}</b></div>', unsafe_allow_html=True)
    for tag, msg in block.entries:
        if tag == "EVENEMENT":
            st.markdown(f"🔔 **Événement** — {J.event_summary(msg)}")
        elif tag in ("CHANGEMENT", "INVALIDATION"):
            st.warning(f"`{tag}` {msg}")
        elif tag == "EXEC":
            st.markdown(f"✅ `{msg}`")
        else:
            st.markdown(f"`{tag}` {msg}")


# ---------------------------------------------------------------- résultat complet
def result(res: RunResult) -> None:
    st.markdown(CSS, unsafe_allow_html=True)
    if res.error:
        st.error(f"L'exécution a échoué : {res.error}")
        return
    parsed = J.parse(list(res.journal))
    _, rows = J.final_status(parsed.summary)
    served = sum(r["Statut"].startswith("pris") for r in rows)
    st.subheader(f"Résultat — {res.title}")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Cycles de décision", res.cycles)
    c2.metric("Replanifications", res.replans)
    c3.metric("Patients pris en charge", served)
    c4.metric("Patients en attente", len(rows) - served)
    _table(rows)
    for tag, msg in parsed.header:
        if tag == "INIT":
            st.caption(f"Modules chargés — {msg}")
        elif tag == "AVERTISSEMENT":
            st.caption(msg)

    st.subheader("Déroulé pas à pas")
    pipeline()
    for block in parsed.blocks:
        (_cycle if block.kind == "cycle" else _phase)(block)

    with st.expander("Journal brut complet"):
        st.code("\n".join(res.journal), language=None)
    st.download_button("Télécharger le journal", "\n".join(res.journal) + "\n",
                       file_name="journal_agent.txt", mime="text/plain")
