"""Bloc 4 (Membre 5) - Formulation de l'allocation des ressources comme recherche.

Avertissement : prototype pédagogique de simulation, sans aucun usage médical réel.

Formulation
-----------
- Exigences : pour chaque patient, ce que le raisonnement logique (Membre 2) a dérivé
  (priorité, besoin USI, spécialité, type de lit, salle d'examen).
- "Créneaux" (slots) : chaque exigence devient un créneau à décider : lit, médecin, salle,
  équipement (ex. moniteur requis par `RequiresEquipment(P,Monitor)`).
  Les créneaux sont rangés dans un ordre fixe (patients par priorité décroissante puis
  ordre d'arrivée ; pour un patient : lit, médecin, salle, équipement). Cet ordre évite d'explorer
  les mêmes affectations dans des ordres différents.
- État : (indice du prochain créneau, ressources déjà utilisées, affectations partielles).
  Les ressources restantes = ressources disponibles - ressources utilisées.
- Actions : ReserveICU(P,ICU1), AssignBed(P,E1), AssignDoctor(P,D1), AssignRoom(P,R1),
  AssignEquipment(P,M1),
  ou Wait(P,kind) quand le créneau reste non satisfait (attente / redirection).
- Transition : la ressource choisie est marquée utilisée, on passe au créneau suivant.
- But : tous les créneaux ont reçu une décision.
- Coût : attente pondérée par la priorité + pénalités (voir constantes ci-dessous).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Mapping, NamedTuple

# ---------------------------------------------------------------- paramètres du coût
PRIORITY_WEIGHT: dict[int, float] = {3: 100.0, 2: 20.0, 1: 5.0, 0: 1.0}   # 3 critique, 2 élevée, 1 modérée, 0 standard
SLOT_WEIGHT: dict[str, float] = {"bed": 1.0, "doctor": 1.0, "room": 0.5, "equipment": 0.5}
ASSIGN_COST = 1.0                 # coût d'usage d'une ressource (efficacité)
ALT_SPECIALTY_FACTOR = 0.25       # médecin d'une spécialité acceptable mais non principale
WRONG_SPECIALTY_FACTOR = 0.5      # médecin hors des spécialités requises
ICU_FALLBACK_FACTOR = 0.5         # patient USI placé faute de mieux en lit d'urgence
SPECIALIST_MISUSE_PENALTY = 2.0   # spécialiste donné à un patient sans besoin de spécialité
FIFO_EPSILON = 0.01               # départage : à priorité égale, le plus ancien d'abord

GENERAL = "General"
ICU, EMERGENCY = "ICU", "Emergency"


# ---------------------------------------------------------------- données
@dataclass(frozen=True)
class Requirement:
    """Exigences d'un patient, normalisées (priorité 3 = critique, 2 = élevée, 1 = modérée, 0 = standard)."""
    pid: str
    priority: int
    icu: bool
    specialty: str | None
    specialties: tuple[str, ...]
    bed_type: str | None          # "ICU" | "Emergency" | None (pas de lit requis)
    exam_room: bool
    equipment: str | None = None  # type d'équipement requis (ex. "Monitor") ou None

    @property
    def weight(self) -> float:
        return PRIORITY_WEIGHT[self.priority]


@dataclass(frozen=True)
class Resource:
    """Ressource disponible : kind = bed | doctor | room | equipment ;
    attr = type de lit, spécialité ou type d'équipement."""
    rid: str
    kind: str
    attr: str | None = None

    @property
    def symmetry_class(self) -> tuple[str, str | None]:
        """Deux ressources de même classe sont interchangeables (même coût partout)."""
        return (self.kind, self.attr)


@dataclass(frozen=True)
class Slot:
    """Une exigence à satisfaire : `kind` pour le patient `req.pid` (rang `rank`)."""
    req: Requirement
    kind: str
    rank: int


class Action(NamedTuple):
    name: str                     # ReserveICU | AssignBed | AssignDoctor | AssignRoom | AssignEquipment | Wait
    pid: str
    resource: str | None          # None pour Wait
    cost: float
    note: str = ""                # "" | degraded | alt_specialty | misuse | (kind pour Wait)

    def label(self) -> str:
        arg = self.resource if self.resource else self.note
        return f"{self.name}({self.pid},{arg})"


@dataclass(frozen=True)
class AllocState:
    next_slot: int
    used: frozenset[str]
    actions: tuple[Action, ...] = ()

    @property
    def key(self) -> tuple[int, frozenset[str]]:
        """Le coût futur ne dépend que du créneau courant et des ressources utilisées :
        deux chemins arrivant à la même clé sont équivalents (on garde le moins cher)."""
        return (self.next_slot, self.used)


# ---------------------------------------------------------------- normalisation
_FR_PRIORITY = {1: 3, 2: 2, 3: 1, 4: 0}   # contrat n°5 : 1 = le plus urgent


def _yes(value: Any) -> bool:
    return value is True or (isinstance(value, str) and value.lower() in {"oui", "yes", "true"})


def normalize_requirement(pid: str, raw: Mapping[str, Any]) -> Requirement:
    """Accepte le format de agent.py, celui de `export_search_requirements` (M2)
    et le contrat n°5 en français (`priorité` 1..4, `usi` oui/non, `type_lit`...)."""
    if "priority" in raw:
        priority = int(raw["priority"])
    elif "priorité" in raw:
        priority = _FR_PRIORITY.get(int(raw["priorité"]), 0)
    else:
        raise ValueError(f"{pid}: priorité absente des exigences")
    if priority not in PRIORITY_WEIGHT:
        raise ValueError(f"{pid}: priorité {priority} invalide (attendu 0, 1, 2 ou 3)")

    icu = _yes(raw.get("icu", raw.get("usi", False)))
    specialty = raw.get("specialty", raw.get("spécialité"))
    specs = raw.get("specialties", raw.get("spécialités")) or ([specialty] if specialty else [])
    if "bed_type" in raw or "type_lit" in raw:
        bed_type = raw.get("bed_type", raw.get("type_lit"))
    else:
        bed_type = EMERGENCY                 # format court de agent.py : un lit pour tous
    if icu:
        bed_type = ICU
    exam_room = _yes(raw.get("exam_room", raw.get("salle_examen", False)))
    equipment = raw.get("equipment", raw.get("équipement")) or None
    return Requirement(str(pid), priority, icu, specialty, tuple(specs), bed_type, exam_room,
                       equipment)


def normalize_requirements(requirements: Mapping[str, Mapping[str, Any]]) -> list[Requirement]:
    return [normalize_requirement(pid, raw) for pid, raw in requirements.items()]


def resources_from_state(state: Any) -> tuple[Resource, ...]:
    """Ressources libres de l'environnement du Membre 1 (State.available)."""
    doctors = [Resource(d.id, "doctor", d.specialty) for d in state.available("doctor")]
    beds = [Resource(b.id, "bed", b.type) for b in state.available("bed")]
    rooms = [Resource(r.id, "room", None) for r in state.available("room")]
    equipment = [Resource(e.id, "equipment", e.kind) for e in state.available("equipment")]
    return tuple(doctors + beds + rooms + equipment)


# ---------------------------------------------------------------- problème
class AllocationProblem:
    """Problème de recherche : exigences + ressources -> allocation de coût minimal."""

    def __init__(self, requirements: Iterable[Requirement], resources: Iterable[Resource]):
        indexed = list(enumerate(requirements))
        ordered = sorted(indexed, key=lambda ir: (-ir[1].priority, ir[0]))
        self.requirements: tuple[Requirement, ...] = tuple(r for _, r in ordered)
        self.resources: tuple[Resource, ...] = tuple(resources)
        ids = [r.rid for r in self.resources]
        if len(ids) != len(set(ids)):
            raise ValueError("identifiants de ressources dupliqués")
        self.n_patients = len(self.requirements)
        self.slots: tuple[Slot, ...] = tuple(self._build_slots())

    def _build_slots(self) -> Iterable[Slot]:
        for rank, req in enumerate(self.requirements):
            if req.bed_type is not None:
                yield Slot(req, "bed", rank)
            yield Slot(req, "doctor", rank)
            if req.exam_room:
                yield Slot(req, "room", rank)
            if req.equipment:
                yield Slot(req, "equipment", rank)

    # -- formulation
    def initial_state(self) -> AllocState:
        return AllocState(0, frozenset())

    def is_goal(self, state: AllocState) -> bool:
        return state.next_slot == len(self.slots)

    def free_resources(self, used: frozenset[str]) -> list[Resource]:
        return [r for r in self.resources if r.rid not in used]

    def actions(self, state: AllocState) -> list[Action]:
        """Actions applicables au créneau courant. Une seule ressource par classe de
        symétrie (la première libre) : les autres donneraient exactement le même coût."""
        slot = self.slots[state.next_slot]
        options = self._options(slot, self.free_resources(state.used))
        options.append(self._wait_action(slot))
        return options

    def result(self, state: AllocState, action: Action) -> AllocState:
        used = state.used | {action.resource} if action.resource else state.used
        return AllocState(state.next_slot + 1, frozenset(used), state.actions + (action,))

    # -- coût
    def _penalty(self, slot: Slot, factor: float) -> float:
        """Pénalité proportionnelle à l'attente pondérée + départage FIFO."""
        base = slot.req.weight * SLOT_WEIGHT[slot.kind] * factor
        return base + FIFO_EPSILON * (self.n_patients - slot.rank)

    def _wait_action(self, slot: Slot) -> Action:
        return Action("Wait", slot.req.pid, None, self._penalty(slot, 1.0), slot.kind)

    def _options(self, slot: Slot, free: list[Resource]) -> list[Action]:
        seen: set[tuple[str, str | None]] = set()
        out: list[Action] = []
        for res in free:
            if res.kind != slot.kind or res.symmetry_class in seen:
                continue
            if slot.kind == "equipment" and res.attr != slot.req.equipment:
                continue                          # seul le type d'équipement requis convient
            if slot.kind == "bed" and res.attr == ICU and slot.req.bed_type != ICU:
                continue                          # USI réservée aux besoins USI (ReserveICUBed exige CriticalRisk)
            seen.add(res.symmetry_class)
            out.append(self.step_action(slot, res))
        return out

    def step_action(self, slot: Slot, res: Resource) -> Action:
        req, pid = slot.req, slot.req.pid
        if slot.kind == "room":
            return Action("AssignRoom", pid, res.rid, ASSIGN_COST)
        if slot.kind == "equipment":
            return Action("AssignEquipment", pid, res.rid, ASSIGN_COST)
        if slot.kind == "doctor":
            return self._doctor_action(slot, res)
        if res.attr == ICU:                       # seulement proposé aux besoins USI (voir _options)
            return Action("ReserveICU", pid, res.rid, ASSIGN_COST)
        if req.bed_type == ICU:
            cost = ASSIGN_COST + self._penalty(slot, ICU_FALLBACK_FACTOR)
            return Action("AssignBed", pid, res.rid, cost, "degraded")
        return Action("AssignBed", pid, res.rid, ASSIGN_COST)

    def _doctor_action(self, slot: Slot, res: Resource) -> Action:
        req, pid = slot.req, slot.req.pid
        if req.specialty in (None, GENERAL):
            extra = SPECIALIST_MISUSE_PENALTY if res.attr != GENERAL else 0.0
            return Action("AssignDoctor", pid, res.rid, ASSIGN_COST + extra, "misuse" if extra else "")
        if res.attr == req.specialty:
            return Action("AssignDoctor", pid, res.rid, ASSIGN_COST)
        if res.attr in req.specialties:
            cost = ASSIGN_COST + self._penalty(slot, ALT_SPECIALTY_FACTOR)
            return Action("AssignDoctor", pid, res.rid, cost, "alt_specialty")
        cost = ASSIGN_COST + self._penalty(slot, WRONG_SPECIALTY_FACTOR)
        return Action("AssignDoctor", pid, res.rid, cost, "degraded")

    # -- heuristique
    def min_slot_cost(self, slot: Slot, free: list[Resource]) -> float:
        """Coût minimal possible pour ce créneau si les ressources n'étaient pas partagées."""
        costs = [a.cost for a in self._options(slot, free)]
        costs.append(self._wait_action(slot).cost)
        return min(costs)

    def heuristic(self, state: AllocState) -> float:
        """h(n) = somme, sur les créneaux restants, du coût minimal de chacun calculé avec
        les ressources encore libres, en relâchant la contrainte "une ressource = un patient".
        Relaxation => admissible ; les ressources libres ne font que diminuer => cohérente."""
        free = self.free_resources(state.used)
        return sum(self.min_slot_cost(s, free) for s in self.slots[state.next_slot:])
