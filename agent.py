"""Orchestrateur de l'agent (Bloc 1 + Bloc 6) : relie ML/DL, logique, recherche et planification."""
from facts import state_to_facts, fact_str
from interface import apply_event
from requirements_export import search_requirements_from_facts
import stubs as S


def _import_ml():
    from ml.predict_ml import ml_predict          # Membre 3 (module réel, non modifié)
    return ml_predict


def _import_dl():
    from dl.predict_dl import dl_predict          # Membre 4 (module réel, non modifié)
    return dl_predict


def _import_reasoner():
    from kb import reason                         # Membre 2 (KB + chaînage avant)
    return reason


def _import_searcher():
    from search.allocation import search_allocation   # Membre 5 (A*)
    return search_allocation


def _import_planner():
    from planning.planner import make_plan        # Membre 6 (planificateur STRIPS)
    return make_plan


def _load_real(name, importer, fallback):
    """Charge la fonction réelle d'un module. Si le module est inutilisable (torch ou
    scikit-learn absent...), on retombe sur le stub en le signalant clairement."""
    try:
        return importer(), "réel"
    except Exception as e:
        print(f"[AVERTISSEMENT] {name} réel indisponible ({type(e).__name__}: {e}) -> stub utilisé")
        return fallback, "stub"


class Agent:
    def __init__(self, state, ml=None, dl=None, reasoner=None, searcher=None, planner=None):
        """Chaque composant est injectable. None = module réel du membre concerné
        (ml/, dl/, kb.py, search/, planning/), avec repli sur le stub s'il est inutilisable."""
        self.state = state
        src = {}
        modules = {"ML": (ml, _import_ml, S.ml_predict),
                   "DL": (dl, _import_dl, S.dl_predict),
                   "Logique": (reasoner, _import_reasoner, S.reason),
                   "Recherche": (searcher, _import_searcher, S.search_allocation),
                   "Planification": (planner, _import_planner, S.make_plan)}
        loaded = {}
        for name, (fn, importer, fallback) in modules.items():
            if fn is None:
                loaded[name], src[name] = _load_real(name, importer, fallback)
            else:
                loaded[name], src[name] = fn, "injecté"
        self.ml, self.dl = loaded["ML"], loaded["DL"]
        self.reasoner, self.searcher, self.planner = loaded["Logique"], loaded["Recherche"], loaded["Planification"]
        self.plan, self.plan_version, self.step = [], None, 0
        self.completed = set()          # patients dont le plan est entièrement exécuté
        self.journal = []
        self.log("INIT", " | ".join(f"{k} = {v}" for k, v in src.items()))

    def log(self, etape, msg):
        line = f"[{etape}] {msg}"
        self.journal.append(line); print(line)

    # ------------------------------------------------------------------ un cycle complet
    def cycle(self):
        self.log("CYCLE", f"Nouveau cycle de décision sur l'état v{self.state.version}")
        self.log("ETAT", self.state.summary())
        waiting = self.state.waiting_patients()
        facts = state_to_facts(self.state)

        # 1) Evidence apprise (ML / DL) -> nouveaux faits
        for p in waiting:
            lvl, prob = self.ml(p)
            facts.append(("ML_Risk", p.id, lvl, prob)); self.log("ML", f"ML_Risk({p.id},{lvl},{prob})")
            dl = self.dl(p.history)
            if dl:
                facts.append(("DL_Risk", p.id, dl[0], dl[1])); self.log("DL", f"DL_Risk({p.id},{dl[0]},{dl[1]})")

        # 2) Raisonnement logique
        derived, trace = self.reasoner(facts)
        for t in trace: self.log("LOGIQUE", t)

        # 3) Exigences pour la recherche
        #    (export du Membre 2 : priorité, USI, spécialité, type de lit, salle d'examen)
        req = search_requirements_from_facts(set(facts) | set(derived), [p.id for p in waiting])
        self.log("EXIGENCES", str(req))

        # 4) Recherche d'une allocation, 5) Planification
        alloc, unsat = self.searcher(self.state, req)
        self.log("RECHERCHE", f"allocation = {alloc}" + (f" | non satisfaits = {unsat}" if unsat else ""))
        self.plan = self.planner(self.state, alloc)
        self.plan_version, self.step = self.state.version, 0
        self.log("PLAN", " -> ".join(f"{a[0]}({','.join(a[1:])})" for a in self.plan))

    # ------------------------------------------------------------------ exécution pas à pas
    def plan_is_obsolete(self):
        return self.state.version != self.plan_version

    def execute_next(self):
        """Exécute UNE action du plan. Retourne False quand le plan est terminé."""
        if self.step >= len(self.plan): return False
        if self.plan_is_obsolete():
            self.log("CHANGEMENT", f"Plan obsolète (construit sur v{self.plan_version}, état actuel v{self.state.version}) -> replanification")
            self.replan(); return True
        act = self.plan[self.step]; self.step += 1
        name, pid = act[0], act[1]
        if name == "AssignDoctor": self.state.assign(pid, doctor=act[2])
        elif name in ("ReserveICUBed", "ReserveBed"): self.state.assign(pid, bed=act[2])
        elif name == "AssignRoom": self.state.assign(pid, room=act[2])
        elif name == "AssignEquipment": self.state.assign(pid, equipment=act[2])
        elif name == "StartMonitoring": self.completed.add(pid)
        self.plan_version = self.state.version      # nos propres modifications ne rendent pas le plan obsolète
        self.log("EXEC", f"{name}({','.join(act[1:])})")
        return True

    def replan(self):
        for pid in list(self.state.assignments):
            if pid not in self.completed:
                self.state.release(pid)             # on annule les affectations non terminées
        self.cycle()

    def run_plan(self):
        while self.execute_next(): pass

    # ------------------------------------------------------------------ événements
    def handle_event(self, ev):
        self.log("EVENEMENT", str(ev))
        apply_event(self.state, ev)
