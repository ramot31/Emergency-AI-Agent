"""Découpe le journal de l'agent en étapes lisibles (une section par cycle de décision).

Le journal (`agent.journal`) est la source de vérité : chaque ligne est `[ETIQUETTE] message`.
Ce module ne dépend pas de Streamlit (testable seul).
"""
from __future__ import annotations

import ast
import re
from dataclasses import dataclass, field
from typing import Any

LINE = re.compile(r"^\[([^\]]+)\]\s?(.*)$")
RISK = re.compile(r"(ML|DL)_Risk\(([^,]+),([^,]+),([\d.]+)\)")
TOO_SHORT = re.compile(r"^(\S+) : séquence trop courte")
RULE = re.compile(r"^\[([A-Z0-9_]+)\]\s*(.*?)\s*->\s*(\S+\))(.*)$")

STAGES: tuple[tuple[str, str, frozenset[str]], ...] = (
    ("etat", "1 · État", frozenset({"ETAT", "SAISIE", "FAITS"})),
    ("apprentissage", "2 · ML / DL", frozenset({"ML", "DL"})),
    ("logique", "3 · Logique", frozenset({"LOGIQUE", "KB", "PREUVE", "RESOLUTION"})),
    ("exigences", "4 · Exigences", frozenset({"EXIGENCES"})),
    ("recherche", "5 · Recherche A*",
     frozenset({"RECHERCHE", "STABLE", "PREEMPTION", "REOUVERTURE", "INVALIDATION"})),
    ("plan", "6 · Plan STRIPS", frozenset({"PLAN", "PARALLELE", "VALIDATION"})),
    ("execution", "7 · Exécution", frozenset({"EXEC", "REEVALUATION", "CHANGEMENT"})),
)


@dataclass
class Block:
    kind: str                                   # "cycle" | "phase"
    title: str
    entries: list[tuple[str, str]] = field(default_factory=list)

    def stage(self, key: str) -> list[tuple[str, str]]:
        tags = next(t for k, _, t in STAGES if k == key)
        return [(tag, msg) for tag, msg in self.entries if tag in tags]


@dataclass
class ParsedJournal:
    header: list[tuple[str, str]]
    blocks: list[Block]
    summary: list[str]


def split_line(line: str) -> tuple[str, str]:
    match = LINE.match(line)
    return (match.group(1), match.group(2)) if match else ("", line)


def parse(journal: list[str]) -> ParsedJournal:
    """En-tête (avant le premier titre), blocs « phase » ([=====]) et « cycle » ([CYCLE]), bilan."""
    header: list[tuple[str, str]] = []
    blocks: list[Block] = []
    summary: list[str] = []
    for line in journal:
        tag, msg = split_line(line)
        if tag == "BILAN":
            summary.append(msg)
        elif tag == "CYCLE":
            blocks.append(Block("cycle", msg))
        elif tag == "=====":
            blocks.append(Block("phase", msg))
        elif not blocks:
            header.append((tag, msg))
        else:
            blocks[-1].entries.append((tag, msg))
    return ParsedJournal(header, blocks, summary)


# ---------------------------------------------------------------- tableaux
def predictions(entries: list[tuple[str, str]]) -> list[dict[str, Any]]:
    rows: dict[str, dict[str, Any]] = {}
    for tag, msg in entries:
        match = RISK.search(msg)
        if match:
            src, pid, level, prob = match.groups()
            rows.setdefault(pid, {"Patient": pid, "ML": "—", "DL": "—"})[src] = f"{level} ({float(prob):.2f})"
        elif tag == "DL" and TOO_SHORT.match(msg):
            pid = TOO_SHORT.match(msg).group(1)
            rows.setdefault(pid, {"Patient": pid, "ML": "—", "DL": "—"})["DL"] = "historique < 3 mesures"
    return list(rows.values())


def requirements(entries: list[tuple[str, str]]) -> list[dict[str, str]]:
    rows = []
    for _, msg in entries:
        pid, _, rest = msg.partition(" : ")
        row = {"Patient": pid}
        for part in rest.split(", "):
            key, sep, value = part.partition("=")
            if sep:
                row[key if key.isupper() else key.capitalize()] = "—" if value == "None" else value
            elif part.startswith("priorité"):
                row["Priorité"] = part.removeprefix("priorité ").strip()
        rows.append(row)
    return rows


def allocation(msg: str) -> list[dict[str, str]]:
    """'allocation A* = P1: doctor=D1, bed=ICU1 ; P2: doctor=D2' -> lignes de tableau."""
    body = msg.split("=", 1)[1].strip() if "=" in msg else ""
    rows = []
    for chunk in filter(None, (c.strip() for c in body.split(" ; "))):
        pid, sep, rest = chunk.partition(": ")
        if not sep:
            continue
        row = {"Patient": pid}
        for part in rest.split(", "):
            key, _, value = part.partition("=")
            row[{"doctor": "Médecin", "bed": "Lit", "room": "Salle",
                 "equipment": "Équipement"}.get(key, key)] = value
        rows.append(row)
    return rows


def plan_actions(msg: str) -> list[str]:
    return [] if msg.strip() in ("", "(plan vide)") else [a.strip() for a in msg.split(" -> ")]


def rule_line(msg: str) -> dict[str, str] | None:
    """'[R04] A ^ B -> HighRisk(P1) {x/P1}' -> {Règle, Si, Alors, Détail}."""
    match = RULE.match(msg)
    if not match:
        return None
    rule, body, head, rest = match.groups()
    return {"Règle": rule, "Si": body, "Alors": head, "Détail": rest.strip()}


def final_status(summary: list[str]) -> tuple[str, list[dict[str, str]]]:
    headline, rows = "", []
    for msg in summary:
        pid, sep, rest = msg.partition(" : ")
        if not sep:
            headline = msg
            continue
        status, _, detail = rest.partition(" (")
        rows.append({"Patient": pid, "Statut": status, "Ressources": detail.rstrip(")")})
    return headline, rows


def event_summary(msg: str) -> str:
    """'{'type': 'new_patient', 'patient': {...}}' -> phrase courte ; message brut si illisible."""
    try:
        event = ast.literal_eval(msg)
    except (ValueError, SyntaxError):
        return msg
    if not isinstance(event, dict):
        return msg
    kind, target = event.get("type", "?"), event.get("patient", event.get("id"))
    if isinstance(target, dict):
        symptoms = ", ".join(target.get("symptoms", []))
        return (f"arrivée de {target.get('id')} (FC {target.get('heart_rate')}, PAS "
                f"{target.get('systolic_bp')}, SpO2 {target.get('spo2')}"
                + (f", {symptoms}" if symptoms else "") + ")")
    if "hr" in event:
        return f"nouvelle mesure de {target} : FC {event['hr']}, PAS {event['bp']}, SpO2 {event['spo2']}"
    return {"resource_unavailable": f"{target} devient indisponible",
            "resource_available": f"{target} est de nouveau disponible"}.get(kind, f"{kind} {target}")
