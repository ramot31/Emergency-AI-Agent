"""Bloc 5 (Membre 6) - Actions de planification au style STRIPS.

Avertissement : prototype pédagogique de simulation, sans aucun usage médical réel.

Un *fluent* est un fait (tuple), au même format que `facts.state_to_facts`.
Une action est décrite par : préconditions (fluents qui doivent être vrais),
liste d'ajouts et liste de retraits. Hypothèse du monde clos : un fluent absent
est faux. Il n'y a pas de précondition négative : on utilise des fluents positifs
(`Available`, `InService`, `ReadyForTransfer`).

Les actions du sujet : AssignDoctor, ReserveICUBed, UrgentEvaluation, TransferPatient,
StartMonitoring, ReEvaluate, ReleaseResource. Trois actions complètent la sortie du
Bloc 4 : ReserveBed (lit d'urgence), AssignRoom (salle d'examen) et AssignEquipment
(équipement, ex. moniteur ; avant StartMonitoring, car elle exige PatientWaiting).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable

from facts import fact_str, state_to_facts

Fluent = tuple
Fluents = frozenset

ASSIGNED_PREDICATE = {"doctor": "DoctorAssigned", "bed": "BedAssigned", "room": "RoomAssigned",
                      "equipment": "EquipmentAssigned"}

# Conclusions de la KB (Bloc 2) utilisées comme préconditions
KNOWLEDGE_PREDICATES = ("CriticalRisk", "HighRisk", "RequiresICU", "RequiresUrgentEvaluation",
                        "NoBedRequired")

# Fluents d'avancement des soins : ils n'existent pas dans l'environnement du Membre 1
PROGRESS_PREDICATES = ("UrgentEvaluationDone", "InBed", "Transferred", "MonitoringActive",
                       "ReEvaluated")


@dataclass(frozen=True)
class Action:
    """Action instanciée (sans variable)."""
    name: str
    args: tuple[str, ...]
    preconditions: Fluents
    add: Fluents
    delete: Fluents

    def to_tuple(self) -> tuple[str, ...]:
        """Format du contrat n°8 (M6 -> M1) : ("AssignDoctor", "P1", "D1")."""
        return (self.name, *self.args)

    def label(self) -> str:
        return f"{self.name}({','.join(self.args)})"

    @property
    def patient(self) -> str:
        return self.args[0]

    def missing(self, fluents: Iterable[Fluent]) -> list[Fluent]:
        """Préconditions non satisfaites dans `fluents` (liste vide = applicable)."""
        return sorted(self.preconditions - frozenset(fluents), key=_key)

    def applicable(self, fluents: Fluents) -> bool:
        return self.preconditions <= fluents

    def apply(self, fluents: Fluents) -> Fluents:
        """Modèle de transition STRIPS : (S - retraits) | ajouts."""
        lacking = self.missing(fluents)
        if lacking:
            raise PreconditionError(self, lacking)
        return (fluents - self.delete) | self.add

    def describe(self) -> str:
        show = lambda s: ", ".join(fact_str(f) for f in sorted(s, key=_key)) or "-"
        return (f"{self.label()}\n  PRE : {show(self.preconditions)}\n"
                f"  ADD : {show(self.add)}\n  DEL : {show(self.delete)}")


class PreconditionError(ValueError):
    def __init__(self, action: Action, missing: list[Fluent]):
        self.action, self.missing_fluents = action, missing
        super().__init__(f"{action.label()} : préconditions fausses : "
                         + ", ".join(fact_str(f) for f in missing))


def _key(fluent: Fluent) -> tuple[str, ...]:
    return tuple(str(x) for x in fluent)


def _fs(*fluents: Fluent) -> Fluents:
    return frozenset(fluents)


# ---------------------------------------------------------------- schémas d'actions
def assign_doctor(p: str, d: str) -> Action:
    return Action(
        "AssignDoctor", (p, d),
        preconditions=_fs(("Patient", p), ("PatientWaiting", p), ("Doctor", d), ("Available", d)),
        add=_fs(("DoctorAssigned", p, d), ("NotAvailable", d), ("HasDoctor", p)),
        delete=_fs(("Available", d)))


def reserve_icu_bed(p: str, b: str) -> Action:
    return Action(
        "ReserveICUBed", (p, b),
        preconditions=_fs(("CriticalRisk", p), ("PatientWaiting", p), ("Type", b, "ICU"),
                          ("Available", b)),
        add=_fs(("PatientAssignedToICU", p), ("BedAssigned", p, b), ("NotAvailable", b)),
        delete=_fs(("Available", b)))


def reserve_bed(p: str, b: str) -> Action:
    return Action(
        "ReserveBed", (p, b),
        preconditions=_fs(("Patient", p), ("PatientWaiting", p), ("Type", b, "Emergency"),
                          ("Available", b)),
        add=_fs(("BedAssigned", p, b), ("NotAvailable", b)),
        delete=_fs(("Available", b)))


def assign_room(p: str, r: str) -> Action:
    return Action(
        "AssignRoom", (p, r),
        preconditions=_fs(("PatientWaiting", p), ("Room", r), ("Available", r)),
        add=_fs(("RoomAssigned", p, r), ("NotAvailable", r)),
        delete=_fs(("Available", r)))


def assign_equipment(p: str, m: str) -> Action:
    """Équipement (ex. moniteur) : il doit être en service et libre."""
    return Action(
        "AssignEquipment", (p, m),
        preconditions=_fs(("PatientWaiting", p), ("Equipment", m), ("Available", m), ("InService", m)),
        add=_fs(("EquipmentAssigned", p, m), ("NotAvailable", m)),
        delete=_fs(("Available", m)))


def urgent_evaluation(p: str) -> Action:
    return Action(
        "UrgentEvaluation", (p,),
        preconditions=_fs(("RequiresUrgentEvaluation", p), ("HasDoctor", p)),
        add=_fs(("UrgentEvaluationDone", p), ("ReadyForTransfer", p)),
        delete=_fs())


def transfer_patient(p: str, b: str) -> Action:
    """Pas de transfert avant la réservation du lit, ni sans médecin, ni avant
    l'évaluation urgente quand elle est requise (fluent ReadyForTransfer), ni vers un
    lit tombé hors service."""
    return Action(
        "TransferPatient", (p, b),
        preconditions=_fs(("PatientWaiting", p), ("BedAssigned", p, b), ("InService", b),
                          ("HasDoctor", p), ("ReadyForTransfer", p)),
        add=_fs(("InBed", p, b), ("Transferred", p), ("UnderTreatment", p)),
        delete=_fs())


def start_monitoring(p: str) -> Action:
    return Action(
        "StartMonitoring", (p,),
        preconditions=_fs(("Transferred", p), ("HasDoctor", p), ("ReadyForTransfer", p)),
        add=_fs(("MonitoringActive", p), ("UnderTreatment", p)),
        delete=_fs(("PatientWaiting", p)))


def start_monitoring_without_bed(p: str) -> Action:
    """Patient dont les exigences ne demandent aucun lit (bed_type = None)."""
    return Action(
        "StartMonitoring", (p,),
        preconditions=_fs(("NoBedRequired", p), ("HasDoctor", p), ("ReadyForTransfer", p)),
        add=_fs(("MonitoringActive", p), ("UnderTreatment", p)),
        delete=_fs(("PatientWaiting", p)))


def re_evaluate(p: str) -> Action:
    return Action(
        "ReEvaluate", (p,),
        preconditions=_fs(("MonitoringActive", p)),
        add=_fs(("ReEvaluated", p)),
        delete=_fs())


def release_resource(p: str, rid: str, kind: str, resource_type: str | None = None,
                     in_service: bool = True, urgent_required: bool = False) -> Action:
    """Libère une ressource d'un patient. Libérer un médecin ou un lit rouvre sa prise
    en charge (PatientWaiting) ; libérer une salle ne la rouvre pas.

    Si la ressource est en panne (`in_service=False`), elle ne redevient PAS disponible.
    """
    held = (ASSIGNED_PREDICATE[kind], p, rid)
    pre, add, delete = {held}, set(), {held}
    if in_service:
        pre.add(("InService", rid))
        add.add(("Available", rid))
        delete.add(("NotAvailable", rid))
    if kind in ("doctor", "bed"):
        add.add(("PatientWaiting", p))
        delete |= {("MonitoringActive", p), ("ReEvaluated", p)}
    if kind == "doctor":
        delete |= {("HasDoctor", p), ("UrgentEvaluationDone", p)}
        if urgent_required:                       # un nouveau médecin doit réévaluer
            delete.add(("ReadyForTransfer", p))
    if kind == "bed":
        delete |= {("InBed", p, rid), ("Transferred", p), ("UnderTreatment", p)}
        if resource_type == "ICU":
            delete.add(("PatientAssignedToICU", p))
    return Action("ReleaseResource", (p, rid), frozenset(pre), frozenset(add), frozenset(delete))


# ---------------------------------------------------------------- état de planification
def planning_fluents(state: Any, knowledge: Iterable[Fluent] = (),
                     progress: Iterable[Fluent] = ()) -> Fluents:
    """Construit l'état de planification S à partir :
    - de l'environnement du Membre 1 (`state_to_facts`),
    - des conclusions de la KB du Membre 2 (`knowledge`),
    - de l'avancement des soins déjà exécutés (`progress`).

    Convention : PatientWaiting(p) reste vrai tant que la prise en charge n'est pas
    terminée (MonitoringActive absent), même si une partie des ressources est affectée.
    """
    progress = frozenset(progress)
    base = {f for f in state_to_facts(state) if f[0] not in {"PatientWaiting", "UnderTreatment"}}
    base |= {f for f in knowledge if f and f[0] in KNOWLEDGE_PREDICATES}
    base |= progress

    resources = {**state.doctors, **state.beds, **state.rooms, **state.equipment}
    for rid, res in resources.items():
        if rid not in state.out_of_service:
            base.add(("InService", rid))
        if not res.available:
            base.add(("NotAvailable", rid))

    for pid in state.patients:
        if ("MonitoringActive", pid) in progress:
            base.add(("UnderTreatment", pid))
        else:
            base.add(("PatientWaiting", pid))
        if ("Transferred", pid) in progress:
            base.add(("UnderTreatment", pid))
        held = state.assignments.get(pid, {})
        if "doctor" in held and held["doctor"] not in state.out_of_service:
            base.add(("HasDoctor", pid))          # un médecin hors service ne compte pas
        if "bed" in held and state.beds[held["bed"]].type == "ICU":
            base.add(("PatientAssignedToICU", pid))
        if ("RequiresUrgentEvaluation", pid) not in base or ("UrgentEvaluationDone", pid) in progress:
            base.add(("ReadyForTransfer", pid))
        if held.get("bed") in state.out_of_service:      # le lit occupé est tombé en panne
            base -= {("InBed", pid, held["bed"]), ("Transferred", pid)}
    return frozenset(base)


# ---------------------------------------------------------------- reconstruction
def ground(step: tuple[str, ...], state: Any, knowledge: Iterable[Fluent] = ()) -> Action:
    """Retrouve l'action STRIPS complète à partir du tuple du contrat n°8."""
    name, args = step[0], tuple(step[1:])
    simple = {"AssignDoctor": assign_doctor, "ReserveICUBed": reserve_icu_bed,
              "ReserveBed": reserve_bed, "AssignRoom": assign_room,
              "AssignEquipment": assign_equipment,
              "UrgentEvaluation": urgent_evaluation, "TransferPatient": transfer_patient,
              "ReEvaluate": re_evaluate}
    if name in simple:
        return simple[name](*args)
    if name == "StartMonitoring":
        pid = args[0]
        if ("NoBedRequired", pid) in set(knowledge):
            return start_monitoring_without_bed(pid)
        return start_monitoring(pid)
    if name == "ReleaseResource":
        pid, rid = args
        urgent = ("RequiresUrgentEvaluation", pid) in set(knowledge)
        for kind, coll in (("doctor", state.doctors), ("bed", state.beds), ("room", state.rooms),
                           ("equipment", state.equipment)):
            if rid in coll:
                return release_resource(
                    pid, rid, kind, getattr(coll[rid], "type", None),
                    in_service=rid not in state.out_of_service, urgent_required=urgent)
        raise ValueError(f"ressource inconnue : {rid}")
    raise ValueError(f"action inconnue : {name}")


# ---------------------------------------------------------------- effets sur l'environnement
def apply_to_environment(action: Action, state: Any) -> None:
    """Répercute l'action sur l'environnement du Membre 1 (affectations / libérations).
    Les actions purement cliniques ne modifient que les fluents d'avancement."""
    name = action.name
    if name == "AssignDoctor":
        state.assign(action.patient, doctor=action.args[1])
    elif name in ("ReserveICUBed", "ReserveBed"):
        state.assign(action.patient, bed=action.args[1])
    elif name == "AssignRoom":
        state.assign(action.patient, room=action.args[1])
    elif name == "AssignEquipment":
        state.assign(action.patient, equipment=action.args[1])
    elif name == "ReleaseResource":
        release_one(state, *action.args)
    elif name == "StartMonitoring":
        state.patients[action.patient].status = "under_treatment"


def release_one(state: Any, pid: str, rid: str) -> None:
    """Libère UNE ressource (`State.release` du Membre 1 libère tout le patient).
    Une ressource en panne reste indisponible."""
    held = state.assignments.get(pid, {})
    kind = next((k for k, v in held.items() if v == rid), None)
    if kind is None:
        raise ValueError(f"{rid} n'est pas affecté à {pid}")
    del held[kind]
    if not held:
        del state.assignments[pid]
        state.patients[pid].status = "waiting"
    if rid not in state.out_of_service:
        state._resource(rid).available = True
    state._touch(f"Libération de {rid} (patient {pid})")


def progress_of(fluents: Iterable[Fluent]) -> set[Fluent]:
    """Partie « avancement des soins » d'un état de planification."""
    return {f for f in fluents if f[0] in PROGRESS_PREDICATES}
