"""Bloc 6 (Membre 6) - Boucle de replanification de l'agent dynamique.

Avertissement : prototype pédagogique de simulation, sans aucun usage médical réel.

`DynamicAgent` étend l'orchestrateur du Membre 1 (`agent.Agent`, non modifié) et branche
les vrais modules : KB (Membre 2), recherche A* (Membre 5), planificateur et validateur
(Membre 6). Ce qu'il ajoute :
- tous les patients sont réévalués à chaque cycle, y compris ceux déjà pris en charge ;
- un plan n'est jamais poursuivi si l'état a changé (version) ; avant de le jeter, le
  validateur indique quelle précondition est devenue fausse ;
- chaque action est revérifiée avant exécution ;
- réparation stable : une prise en charge intacte n'est pas défaite, sauf préemption
  au profit d'un patient strictement plus prioritaire ;
- la libération des ressources fait partie du plan (ReleaseResource).
"""
from __future__ import annotations

from typing import Any, Mapping

from agent import Agent
from facts import fact_str, state_to_facts
from interface import EVENT_ALIASES, apply_event
from kb import KnowledgeBase
from planning import actions as A
from planning.plan_validator import validate_plan
from planning.planner import PlanningResult, build_plan, format_plan, schedule
from requirements_export import export_search_requirements
from search.allocation import explain, search_allocation

# Conclusions dont les ajouts / retraits sont journalisés d'un cycle à l'autre
WATCHED = ("ModerateRisk", "HighRisk", "CriticalRisk", "RequiresUrgentEvaluation",
           "RequiresICU", "RequiresSpecialist", "RequiresEmergencyBed",
           "ResourceConflictMLDL")

# Noms d'événements du contrat n°9 -> événements de l'interface du Membre 1

LABELS = {3: "critique", 2: "élevée", 1: "modérée", 0: "standard"}


def _sorted_facts(facts) -> list[str]:
    return sorted(fact_str(f) for f in facts)


def _signature(req: Mapping[str, Any]) -> tuple:
    """Ce qui, dans les exigences, justifie de revoir une prise en charge."""
    return (req["priority"], req["icu"], req["specialty"])


class DynamicAgent(Agent):
    def __init__(self, state, ml=None, dl=None, searcher=None, echo: bool = True):
        self.echo = echo
        self.journal = []
        super().__init__(state, ml=ml, dl=dl, searcher=searcher)
        self.kb = KnowledgeBase()
        self.progress: set[tuple] = set()          # avancement des soins (fluents)
        self.known: set[tuple] = set()             # connaissances utilisées par le plan
        self.actions: list[A.Action] = []
        self.requirements: dict[str, dict] = {}
        self.allocation: dict[str, dict] = {}
        self.unsatisfied: list[tuple[str, str]] = []
        self.planned_signature: dict[str, tuple] = {}
        self.reopened: set[str] = set()            # prises en charge remises en jeu ce cycle
        self.planning: PlanningResult | None = None
        self.validation = None
        self.conclusions: set[tuple] = set()
        self.predictions: dict[str, dict] = {}
        self.cycles = 0
        self.replans = 0

    # ------------------------------------------------------------------ journal
    def log(self, etape, msg):
        line = f"[{etape}] {msg}"
        self.journal.append(line)
        if self.echo:
            print(line)

    # ------------------------------------------------------------------ perception + KB
    def _current_facts(self) -> list[tuple]:
        """Faits de l'environnement. Un patient dont la prise en charge n'est pas
        terminée reste PatientWaiting, même si des ressources lui sont déjà affectées."""
        facts = []
        for f in state_to_facts(self.state):
            if f[0] == "UnderTreatment" and ("MonitoringActive", f[1]) not in self.progress:
                f = ("PatientWaiting", f[1])
            facts.append(f)
        return facts

    def _predict(self, facts: list[tuple]) -> None:
        self.predictions = {}
        for p in self.state.patients.values():
            level, prob = self.ml(p)
            facts.append(("ML_Risk", p.id, level, prob))
            self.log("ML", f"ML_Risk({p.id},{level},{prob:.2f})")
            self.predictions[p.id] = {"ml": (level, prob), "dl": None}
            dl = self.dl(p.history)
            if dl:
                facts.append(("DL_Risk", p.id, dl[0], dl[1]))
                self.log("DL", f"DL_Risk({p.id},{dl[0]},{dl[1]:.2f})")
                self.predictions[p.id]["dl"] = dl
            else:
                self.log("DL", f"{p.id} : séquence trop courte, pas de DL_Risk")

    def reason_now(self) -> None:
        facts = self._current_facts()
        self._predict(facts)
        self.kb.load_state_facts(facts)
        _, trace = self.kb.recompute()
        conclusions = {f for f in self.kb.derived_facts if f[0] in WATCHED}
        if self.cycles == 1:
            for line in trace:
                self.log("LOGIQUE", line)
        else:
            added = _sorted_facts(conclusions - self.conclusions)
            removed = _sorted_facts(self.conclusions - conclusions)
            self.log("KB", "nouvelles conclusions : " + (", ".join(added) or "aucune"))
            self.log("KB", "conclusions devenues fausses : " + (", ".join(removed) or "aucune"))
        self.conclusions = conclusions

        self.requirements = export_search_requirements(self.kb, only_waiting=False)
        self.requirements = {p: self.requirements[p] for p in self.state.patients}
        for pid, req in self.requirements.items():
            if ("MonitoringActive", pid) in self.progress:     # garde la salle qu'il a
                held = self.state.assignments.get(pid, {})
                req["exam_room"] = "room" in held
                kind = req.get("equipment")                     # idem pour l'équipement,
                if kind and "equipment" not in held and not self._free_equipment(kind):
                    # sauf s'il s'en libère un
                    req["equipment"] = None
            self.log("EXIGENCES", f"{pid} : priorité {LABELS[req['priority']]}, "
                     f"USI={'oui' if req['icu'] else 'non'}, spécialité={req['specialty']}, "
                     f"lit={req['bed_type']}, salle={'oui' if req['exam_room'] else 'non'}"
                     + (f", équipement={req['equipment']}" if req.get("equipment") else ""))

    # ------------------------------------------------------------------ diagnostic
    def reasons_to_revise(self, pid: str) -> list[str]:
        """Pourquoi la situation de `pid` doit être traitée (liste vide = stable)."""
        if ("MonitoringActive", pid) not in self.progress:
            return ["prise en charge non terminée"]
        req, held = self.requirements[pid], self.state.assignments.get(pid, {})
        down = self.state.out_of_service
        reasons = []
        if "doctor" not in held or held["doctor"] in down:
            reasons.append(f"médecin {held.get('doctor', '')} indisponible")
        if req["bed_type"] and ("bed" not in held or held["bed"] in down):
            reasons.append(f"lit {held.get('bed', '')} indisponible")
        if held.get("equipment") in down:
            reasons.append(f"équipement {held['equipment']} indisponible")
        kind = req.get("equipment")
        if kind and "equipment" not in held and self._free_equipment(kind):
            reasons.append(f"un équipement {kind} est disponible")
        before = self.planned_signature.get(pid)
        if before and before != _signature(req):
            reasons.append(f"exigences modifiées {before} -> {_signature(req)}")
        bed = self.state.beds.get(held.get("bed"))
        if req["icu"] and bed and bed.type != "ICU" and self.state.available("bed", type="ICU"):
            reasons.append("un lit USI est disponible")
        doctor = self.state.doctors.get(held.get("doctor"))
        if (req["specialty"] and doctor and doctor.specialty != req["specialty"]
                and self.state.available("doctor", specialty=req["specialty"])):
            reasons.append(f"un spécialiste {req['specialty']} est disponible")
        return reasons

    def _free_equipment(self, kind: str) -> list:
        """Équipements libres du type demandé (`State.available` réserve déjà le mot `kind`)."""
        return [e for e in self.state.available("equipment") if e.kind == kind]

    def _reopen(self, pid: str, reasons: list[str]) -> None:
        """Annule l'avancement devenu caduc (les ressources sont traitées par le plan)."""
        monitored = ("MonitoringActive", pid) in self.progress
        changed = (pid in self.planned_signature
                   and self.planned_signature[pid] != _signature(self.requirements[pid]))
        self.progress -= {("MonitoringActive", pid), ("ReEvaluated", pid)}
        if changed:
            self.progress.discard(("UrgentEvaluationDone", pid))
        held = self.state.assignments.get(pid, {})
        if held.get("doctor") in self.state.out_of_service:
            self.progress.discard(("UrgentEvaluationDone", pid))
        if held.get("bed") in self.state.out_of_service:
            self.progress -= {("InBed", pid, held["bed"]), ("Transferred", pid)}
        self.completed.discard(pid)
        if monitored:
            self.log("REOUVERTURE", f"{pid} : " + " ; ".join(reasons))

    # ------------------------------------------------------------------ recherche
    def _search_for(self, reopened: set[str]):
        virtual = self.state.copy()
        for pid in list(virtual.assignments):
            if pid in reopened:
                virtual.release(pid)            # une ressource en panne reste indisponible
        wanted = {p: r for p, r in self.requirements.items() if p in reopened}
        return self.searcher(virtual, wanted)

    def _victim(self, starved: list[str], keepers: list[str], alloc: Mapping) -> str | None:
        """Patient stable strictement moins prioritaire dont les ressources débloqueraient
        un patient mal servi : le moins prioritaire, puis le dernier arrivé."""
        prio = lambda p: self.requirements[p]["priority"]
        top = max(prio(p) for p in starved)
        only_icu = all(p in alloc for p in starved)
        candidates = [
            k for k in keepers if prio(k) < top and self.state.assignments.get(k)
            and (not only_icu or any(b.id == self.state.assignments[k].get("bed")
                                     and b.type == "ICU" and b.id not in self.state.out_of_service
                                     for b in self.state.beds.values()))]
        order = list(self.state.patients)
        return min(candidates, key=lambda k: (prio(k), -order.index(k)), default=None)

    def allocate(self) -> tuple[dict, list]:
        needy, keepers = set(), []
        for pid, held in self.state.assignments.items():
            for rid in held.values():
                if rid in self.state.out_of_service:
                    self.log("INVALIDATION", f"affectation {pid} -> {rid} caduque (hors service)")
        for pid in self.state.patients:
            reasons = self.reasons_to_revise(pid)
            if reasons:
                needy.add(pid)
                self._reopen(pid, reasons)
            else:
                keepers.append(pid)
        if keepers:
            self.log("STABLE", "prises en charge conservées : " + ", ".join(keepers))
        self.reopened = needy                    # mis à jour par la préemption ci-dessous
        if not needy:
            return {}, []
        while True:
            alloc, unsat = self._search_for(needy)
            starved = [p for p in needy if p not in alloc
                       or (self.requirements[p]["icu"] and not alloc[p]["icu"])]
            victim = self._victim(starved, keepers, alloc) if starved else None
            if victim is None:
                break
            self.log("PREEMPTION", f"{victim} (moins prioritaire) est remis en jeu au profit de "
                     + ", ".join(sorted(starved)))
            keepers.remove(victim)
            needy.add(victim)
            self._reopen(victim, ["préemption par un patient plus prioritaire"])
        self._keep_current_resources(alloc)
        return alloc, unsat

    def _keep_current_resources(self, alloc: dict) -> None:
        """Entre ressources interchangeables (même coût), garder celle déjà détenue."""
        classes = {"doctor": lambda r: self.state.doctors[r].specialty,
                   "bed": lambda r: self.state.beds[r].type,
                   "room": lambda r: None,
                   "equipment": lambda r: self.state.equipment[r].kind}
        for pid, held in self.state.assignments.items():
            for kind, old in held.items():
                new = alloc.get(pid, {}).get(kind)
                if (not new or new == old or old in self.state.out_of_service
                        or classes[kind](old) != classes[kind](new)):
                    continue
                for other, entry in alloc.items():
                    if other != pid and entry.get(kind) == old:
                        entry[kind] = new
                alloc[pid][kind] = old

    # ------------------------------------------------------------------ cycle
    def cycle(self):
        self.cycles += 1
        self.log("CYCLE", f"Cycle de décision n°{self.cycles} sur l'état v{self.state.version}")
        self.log("ETAT", self.state.summary())
        self.reason_now()

        self.allocation, self.unsatisfied = self.allocate()
        self.log("RECHERCHE", "allocation A* = " + (self._format_allocation() or "rien à changer"))
        if self.allocation or self.unsatisfied:
            for line in explain(self.unsatisfied):
                self.log("RECHERCHE", line.strip())

        self.known = set(self.kb.facts)
        self.known |= {("NoBedRequired", p) for p, a in self.allocation.items() if not a["bed"]}
        self.planning = build_plan(
            self.state, self.allocation, knowledge=self.known, progress=self.progress,
            priorities={p: r["priority"] for p, r in self.requirements.items()},
            reopened=self.reopened)
        self.actions, self.plan = self.planning.actions, self.planning.plan
        self.plan_version, self.step = self.state.version, 0
        for pid in self.allocation:
            self.planned_signature[pid] = _signature(self.requirements[pid])

        self.log("PLAN", format_plan(self.plan))
        for n, stage in enumerate(schedule(self.actions), start=1):
            self.log("PARALLELE", f"étape {n} : " + " || ".join(a.label() for a in stage))
        for pid, why in self.planning.unplanned.items():
            self.log("PLAN", f"{pid} non planifié : {why}")

        self.validation = validate_plan(self.plan, self.state, self.known, self.progress,
                                        goal=self.planning.goal)
        self.log("VALIDATION", self.validation.summary())
        if not self.validation.valid:
            self.plan, self.actions = [], []
            raise RuntimeError("plan invalide, exécution refusée : " + self.validation.summary())

    def _format_allocation(self) -> str:
        return " ; ".join(
            f"{pid}: " + ", ".join(f"{k}={a[k]}" for k in ("doctor", "bed", "room", "equipment") if a.get(k))
            for pid, a in self.allocation.items())

    # ------------------------------------------------------------------ exécution
    def execute_next(self) -> bool:
        """Exécute UNE action. Un changement d'état provoque d'abord la replanification,
        même si l'ancien plan était terminé. Retourne False quand il n'y a plus rien."""
        if self.plan_version is None:
            return False
        if self.plan_is_obsolete():
            self.replan()
            return True
        if self.step >= len(self.actions):
            return False
        action = self.actions[self.step]
        fluents = A.planning_fluents(self.state, self.known, self.progress)
        if action.missing(fluents):              # défense en profondeur
            self.log("CHANGEMENT", str(A.PreconditionError(action, action.missing(fluents))))
            self.replan()
            return True
        A.apply_to_environment(action, self.state)
        self.progress = A.progress_of(action.apply(fluents))
        self.step += 1
        self.plan_version = self.state.version   # nos actions ne rendent pas le plan obsolète
        self.log("EXEC", action.label())
        if action.name == "StartMonitoring":
            self.completed.add(action.patient)
        elif action.name == "ReEvaluate":
            patient = self.state.patients[action.patient]
            level, prob = self.ml(patient)
            dl = self.dl(patient.history)
            self.log("REEVALUATION", f"{patient.id} : ML={level}({prob:.2f})"
                     + (f", DL={dl[0]}({dl[1]:.2f})" if dl else ", DL=non disponible"))
        return True

    def execute(self, n: int) -> int:
        """Exécute au plus n actions ; retourne le nombre d'actions exécutées."""
        done = 0
        while done < n and self.execute_next():
            done += 1
        return done

    # ------------------------------------------------------------------ replanification
    def broken_preconditions(self) -> str | None:
        """Rejoue la fin de l'ancien plan sur le nouvel état."""
        remaining = self.plan[self.step:]
        if not remaining:
            return None
        report = validate_plan(remaining, self.state, self.known, self.progress)
        if report.valid:
            return None
        return " ; ".join(report.steps[-1].errors)   # le message nomme déjà l'action

    def replan(self):
        self.replans += 1
        remaining = len(self.plan) - self.step
        self.log("CHANGEMENT", f"Plan obsolète (construit sur v{self.plan_version}, état actuel "
                 f"v{self.state.version}) -> {remaining} action(s) restante(s) abandonnée(s)")
        broken = self.broken_preconditions()
        if broken:
            self.log("INVALIDATION", broken)
        elif remaining:
            self.log("INVALIDATION", "préconditions restantes encore vraies, mais les besoins "
                     "ou les patients ont pu changer : on ne poursuit pas l'ancien plan")
        self.cycle()

    # ------------------------------------------------------------------ événements
    def handle_event(self, ev: Mapping[str, Any]) -> None:
        ev = dict(ev, type=EVENT_ALIASES.get(ev["type"], ev["type"]))
        self.log("EVENEMENT", str(ev))
        previous_dl = None
        if ev["type"] == "new_measurement":
            previous_dl = self.dl(self.state.patients[ev["patient"]].history)
        apply_event(self.state, ev)
        if ev["type"] == "resource_available" and any(
                ev["id"] in held.values() for held in self.state.assignments.values()):
            self.state._resource(ev["id"]).available = False      # toujours occupée
        if ev["type"] == "new_measurement":
            self._log_reinference(ev["patient"], previous_dl)
        if self.cycles:                          # maintien de cohérence du Membre 2
            changes = self.kb.update(dict(ev))
            lost = [f for f in changes["retracted_or_invalidated"]      # hors faits re-dérivés
                    if f[0] != "Priority" and f not in self.kb.facts]
            if lost:
                self.log("KB", "retirés / invalidés par l'événement : "
                         + ", ".join(_sorted_facts(lost)))

    def _log_reinference(self, pid: str, before) -> None:
        after = self.dl(self.state.patients[pid].history)
        show = lambda r: f"{r[0]}({r[1]:.2f})" if r else "indisponible"
        self.log("DL", f"re-inférence {pid} : {show(before)} -> {show(after)}")
