"""Expériences Bloc 4 : UCS vs A* vs Glouton sur 3, 5, 8, 10 patients.

Lancer :  python -m search.experiments
Sorties : search/artifacts/experiments.csv, experiments.json, explored_states.svg, time.svg
Scénarios synthétiques générés avec une graine fixe (reproductibles). Les exigences sont
générées directement (le Bloc 4 est isolé des blocs ML/KB pour mesurer la recherche seule).
"""
from __future__ import annotations

import csv
import json
import math
import random
import statistics
from pathlib import Path

from search.astar import astar_search, greedy_search
from search.search_problem import (EMERGENCY, GENERAL, ICU, AllocationProblem, Requirement,
                                   Resource)
from search.ucs import uniform_cost_search

SIZES = (3, 5, 8, 10)
SEEDS = (0, 1, 2, 3, 4)
MAX_EXPANSIONS = 300_000
ARTIFACTS = Path(__file__).resolve().parent / "artifacts"
SPECIALTIES = ("Cardiology", "Neurology", "Pulmonology")
FIELDS = ["patients", "seed", "slots", "algorithm", "solved", "cost", "expanded", "generated",
          "time_ms", "critical_fully_served", "unmet_slots", "degraded_slots"]


def generate_problem(n: int, seed: int) -> AllocationProblem:
    """Ressources volontairement rares (~60 % de médecins, ~50 % de lits) pour créer des conflits."""
    rng = random.Random(seed * 1000 + n)
    reqs: list[Requirement] = []
    for i in range(n):
        roll = rng.random()
        prio = 3 if roll < 0.25 else 2 if roll < 0.6 else 1
        spec = rng.choice(SPECIALTIES) if prio >= 2 and rng.random() < 0.7 else None
        icu = prio == 3
        bed = ICU if icu else (EMERGENCY if rng.random() < 0.8 else None)
        specs = (spec, GENERAL) if spec else ()
        reqs.append(Requirement(f"P{i + 1}", prio, icu, spec, specs, bed, rng.random() < 0.4))
    n_doc = max(2, math.ceil(0.6 * n))
    doctors = [Resource(f"D{i + 1}", "doctor", SPECIALTIES[i // 2] if i % 2 == 0 and i // 2 < 3
                        else GENERAL) for i in range(n_doc)]
    icu_beds = [Resource(f"ICU{i + 1}", "bed", ICU) for i in range(max(1, n // 4))]
    er_beds = [Resource(f"E{i + 1}", "bed", EMERGENCY) for i in range(max(2, n // 2))]
    rooms = [Resource(f"R{i + 1}", "room") for i in range(max(1, n // 4))]
    return AllocationProblem(reqs, doctors + icu_beds + er_beds + rooms)


def allocation_quality(problem: AllocationProblem, actions: tuple) -> dict[str, float]:
    """Qualité : part des patients critiques sans attente ni dégradation, créneaux non satisfaits."""
    critical = {r.pid for r in problem.requirements if r.priority == 3}
    bad = {a.pid for a in actions if a.pid in critical and (a.name == "Wait" or a.note == "degraded")}
    served = 1.0 if not critical else (len(critical) - len(bad)) / len(critical)
    return {"critical_fully_served": round(served, 3),
            "unmet_slots": sum(1 for a in actions if a.name == "Wait"),
            "degraded_slots": sum(1 for a in actions if a.note in ("degraded", "alt_specialty"))}


def run() -> list[dict]:
    rows: list[dict] = []
    for n in SIZES:
        for seed in SEEDS:
            problem = generate_problem(n, seed)
            for algo in (uniform_cost_search, astar_search, greedy_search):
                res = algo(problem, max_expansions=MAX_EXPANSIONS)
                row = {"patients": n, "seed": seed, "slots": len(problem.slots),
                       "algorithm": res.algorithm, "solved": res.solved,
                       "cost": round(res.cost, 3) if res.solved else None,
                       "expanded": res.expanded, "generated": res.generated,
                       "time_ms": round(res.elapsed_s * 1000, 3)}
                if res.solved:
                    row.update(allocation_quality(problem, res.actions))
                rows.append(row)
    return rows


def summarize(rows: list[dict]) -> list[dict]:
    out = []
    for n in SIZES:
        for algo in ("UCS", "A*", "Glouton"):
            sel = [r for r in rows if r["patients"] == n and r["algorithm"] == algo and r["solved"]]
            if not sel:
                continue
            out.append({"patients": n, "algorithm": algo, "runs": len(sel),
                        "mean_expanded": round(statistics.mean(r["expanded"] for r in sel), 1),
                        "mean_time_ms": round(statistics.mean(r["time_ms"] for r in sel), 2),
                        "mean_cost": round(statistics.mean(r["cost"] for r in sel), 2),
                        "critical_fully_served": round(statistics.mean(
                            r["critical_fully_served"] for r in sel), 3)})
    return out


def plot(summary: list[dict]) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    for metric, fname, label in (("mean_expanded", "explored_states.svg", "États explorés (moyenne)"),
                                 ("mean_time_ms", "time.svg", "Temps d'exécution (ms, moyenne)")):
        fig, ax = plt.subplots(figsize=(6, 4))
        for algo in ("UCS", "A*", "Glouton"):
            pts = [(s["patients"], s[metric]) for s in summary if s["algorithm"] == algo]
            ax.plot([p[0] for p in pts], [p[1] for p in pts], marker="o", label=algo)
        ax.set_yscale("log")
        ax.set_xlabel("Nombre de patients")
        ax.set_ylabel(label)
        ax.legend()
        ax.grid(alpha=0.3)
        fig.tight_layout()
        fig.savefig(ARTIFACTS / fname)
        plt.close(fig)


def _cost(rows: list[dict], n: int, seed: int, algo: str) -> float | None:
    return next(r["cost"] for r in rows if (r["patients"], r["seed"], r["algorithm"]) == (n, seed, algo))


def main() -> None:
    ARTIFACTS.mkdir(exist_ok=True)
    rows = run()
    summary = summarize(rows)
    with open(ARTIFACTS / "experiments.csv", "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    payload = {"summary": summary, "runs": rows}
    (ARTIFACTS / "experiments.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False),
                                               encoding="utf-8")
    plot(summary)
    same = all(_cost(rows, n, s, "UCS") == _cost(rows, n, s, "A*") for n in SIZES for s in SEEDS)
    print(f"{'n':>3} {'algo':8} {'explorés':>10} {'temps ms':>10} {'coût':>9} {'crit. servis':>12}")
    for s in summary:
        print(f"{s['patients']:>3} {s['algorithm']:8} {s['mean_expanded']:>10} {s['mean_time_ms']:>10}"
              f" {s['mean_cost']:>9} {s['critical_fully_served']:>12}")
    print(f"\nUCS et A* trouvent le même coût optimal sur tous les scénarios : {same}")


if __name__ == "__main__":
    main()
