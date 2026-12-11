"""Step 1: what the player asked for, pinned down before anything is designed.

The player's words go to Claude, and reading them is Claude's job. This module
is what that reading is checked against: a request is a small JSON file in the
shape every later step takes, and `review` says what in it is unknown or
locked, what was assumed and from where, runs the bill of materials so the
numbers are in the conversation early, and lists what only the player can
answer.

    {
      "said": "нужен блок на 2 батареи в секунду, пластины и кислота приходят поездом",
      "targets": [{"item": "battery", "per_second": 2}],
      "boundary": ["iron-plate", "copper-plate", "sulfuric-acid"],
      "tiers": {"belt": "fast-transport-belt"},
      "machine_choices": {"chemistry": "chemical-plant"},
      "recipe_choices": {},
      "effects": {"*": {"speed": 0, "productivity": 0, "consumption": 0}},
      "plot": {"width": 120, "height": 40},
      "style": ["mirrored rows, like the copper block"],
      "surface": "nauvis",
      "quality": "rare"
    }

Only `targets` is required. A rate is `per_second` or `per_minute`. What is
not given is filled from the player's own game where the companion mod's
export allows -- the fastest belt and inserters they have unlocked, the
fastest machines they can build -- and every such fill-in is listed, so it
can be confirmed or overridden rather than discovered in the blueprint.
Without an export the bill takes the most basic machine per category and asks
about the faster ones, and any machine needing more than power (fuel, heat, a
surface condition) is asked about whichever way it was chosen.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path

from draftsman.data import entities as entity_data
from draftsman.data import fluids as fluid_data
from draftsman.data import items as item_data

from . import bom, environment, layout, names
from . import quality as quality_rules
from . import surface as surfaces

ROLES = ("belt", "inserter", "long_inserter", "pole")


class RequestError(Exception):
    """The request file is malformed."""


@dataclass
class Spec:
    targets: list[tuple[str, float]]  # item or fluid, per second
    said: str = ""
    boundary: list[str] = field(default_factory=list)
    tiers: dict[str, str] = field(default_factory=dict)
    machine_choices: dict[str, str] = field(default_factory=dict)
    recipe_choices: dict[str, str] = field(default_factory=dict)
    effects: dict[str, bom.Effects] = field(default_factory=dict)
    plot: dict | None = None
    style: list[str] = field(default_factory=list)
    surface: str | None = None
    quality: str | None = None  # of every building; None is normal


@dataclass
class Option:
    name: str
    unlocked: bool | None
    detail: str
    rank: float


@dataclass
class Review:
    spec: Spec
    environment_note: str
    problems: list[str] = field(default_factory=list)
    assumptions: list[str] = field(default_factory=list)
    questions: list[str] = field(default_factory=list)
    tiers: dict[str, str] = field(default_factory=dict)
    bill: bom.BillOfMaterials | None = None
    bonuses: dict[str, float] = field(default_factory=dict)
    surface: str | None = None

    @property
    def ready(self) -> bool:
        return not self.problems and self.bill is not None

    def to_dict(self) -> dict:
        bill = None
        if self.bill is not None:
            bill = {
                "lines": [
                    {
                        "recipe": line.recipe, "machine": line.machine, "machines": line.machines,
                        "crafts_per_second": line.rate, "inputs": line.inputs, "outputs": line.outputs,
                        "power_watts": line.power,
                    }
                    for line in self.bill.lines
                ],
                "from_outside": self.bill.raw_materials,
                "total_power_watts": self.bill.total_power,
                "choices_made": [a.__dict__ for a in self.bill.ambiguities],
                "from_elsewhere": self.bill.from_elsewhere,
                "machine_needs": self.bill.machine_needs,
            }
        out = {
            "ready": self.ready,
            "environment": self.environment_note,
            "surface": self.surface,
            "problems": self.problems,
            "questions": self.questions,
            "assumptions": self.assumptions,
            "tiers": self.tiers,
            "bonuses": self.bonuses,
            "bill": bill,
        }
        if self.spec.quality:
            out["quality"] = self.spec.quality
        return out


# --------------------------------------------------------------------------
# reading the file
# --------------------------------------------------------------------------


def parse(data: dict) -> Spec:
    if not isinstance(data, dict):
        raise RequestError("a request is a JSON object")
    known = {"said", "targets", "boundary", "tiers", "machine_choices", "recipe_choices", "effects", "plot", "style", "surface", "quality"}
    unknown = set(data) - known
    if unknown:
        raise RequestError(f"unknown field(s): {', '.join(sorted(unknown))}")
    targets = []
    for entry in data.get("targets") or []:
        try:
            item = entry["item"]
            if "per_second" in entry:
                rate = float(entry["per_second"])
            elif "per_minute" in entry:
                rate = float(entry["per_minute"]) / 60
            else:
                raise KeyError("per_second")
        except (KeyError, TypeError, ValueError) as exc:
            raise RequestError(f"a target needs 'item' and 'per_second' or 'per_minute': {entry!r}") from exc
        targets.append((str(item), rate))
    if not targets:
        raise RequestError("a request needs at least one target")
    tiers = dict(data.get("tiers") or {})
    if set(tiers) - set(ROLES):
        raise RequestError(f"tiers are {', '.join(ROLES)}")
    effects = {}
    for category, values in (data.get("effects") or {}).items():
        try:
            effects[category] = bom.Effects(**values)
        except TypeError as exc:
            raise RequestError(f"effects for {category!r}: {exc}") from exc
    return Spec(
        targets=targets,
        said=str(data.get("said") or ""),
        boundary=[str(b) for b in data.get("boundary") or []],
        tiers=tiers,
        machine_choices=dict(data.get("machine_choices") or {}),
        recipe_choices=dict(data.get("recipe_choices") or {}),
        effects=effects,
        plot=data.get("plot"),
        style=[str(s) for s in data.get("style") or []],
        surface=str(data["surface"]) if data.get("surface") else None,
        quality=str(data["quality"]) if data.get("quality") not in (None, "", "normal") else None,
    )


def load(path: Path) -> Spec:
    try:
        return parse(json.loads(Path(path).read_text(encoding="utf-8-sig")))
    except json.JSONDecodeError as exc:
        raise RequestError(f"{path} is not valid JSON: {exc}") from exc


# --------------------------------------------------------------------------
# what the player has
# --------------------------------------------------------------------------


def _electric(data: dict) -> bool:
    source = data.get("energy_source")
    return isinstance(source, dict) and source.get("type") == "electric"


def options(role: str, found: environment.Environment | None, quality: str | None = None) -> list[Option]:
    """Every prototype that can fill a role, best first, marked unlocked or not."""
    bonuses = found.bonuses if found is not None else None
    picked: list[Option] = []
    offered = layout.offered_entities()
    for name, data in sorted(entity_data.raw.items()):
        if name not in offered:
            continue
        kind = data.get("type")
        try:
            if role == "belt" and kind == "transport-belt" and data.get("speed"):
                rate = layout.belt_throughput(name)
                detail, rank = f"{rate:g}/s ({rate / 2:g}/s a lane)", rate
            elif role in ("inserter", "long_inserter") and kind == "inserter" and _electric(data):
                reach = layout.inserter_reach(name)
                if reach != (1 if role == "inserter" else 2):
                    continue
                hand = layout.inserter_hand_size(name, bonuses) if bonuses is not None else 1
                rate = layout.inserter_rate(name, hand, quality)
                detail = f"hand {hand}, up to {rate:.3g} items/s chest to chest"
                rank = rate
            elif role == "pole" and kind == "electric-pole":
                w, h = layout.machine_size(name)
                supply = quality_rules.supply_area(name, quality)
                wire = quality_rules.wire_reach(name, quality)
                detail = f"{w}x{h}, supply {supply:g}, wire {wire:g}"
                # For rows, a pole that fits an arm line and covers most wins.
                rank = supply + wire / 100 - (10 if (w, h) != (1, 1) else 0)
            else:
                continue
        except layout.LayoutError:
            continue
        unlocked = found.can_build(name) if found is not None else None
        picked.append(Option(name, unlocked, detail, rank))
    picked.sort(key=lambda o: (o.unlocked is False, -o.rank, o.name))
    return picked


# --------------------------------------------------------------------------
# the review
# --------------------------------------------------------------------------


def _kind_of(name: str) -> str | None:
    if name in item_data.raw:
        return "item"
    if name in fluid_data.raw:
        return "fluid"
    return None


def _suggest(name: str, found) -> str:
    candidates = names.find(name.replace("-", " "), kinds=("item", "fluid"), limit=3, environment=found)
    if not candidates:
        return ""
    shown = ", ".join(
        f"{c.name} ({c.titles.get('ru') or c.titles.get('en') or ''})" for c in candidates
    )
    return f"; did you mean {shown}? (`factorio-forge find` searches the player's words)"


def _machine_question(
    ambiguity: bom.Ambiguity, bill: bom.BillOfMaterials, surface: str | None, quality: str | None
) -> str:
    """Which machine, asked rather than assumed when there is no export to say."""
    picked = next(line.machine for line in bill.lines if line.category == ambiguity.subject)

    def speed(name: str) -> float:
        return quality_rules.crafting_speed(name, quality)

    faster = sorted((n for n in ambiguity.candidates if speed(n) > speed(picked)), key=lambda n: (-speed(n), n))
    shown = []
    for name in faster:
        needs = bom.running_needs(name, surface)
        shown.append(f"{name} (speed {speed(name):g}" + (f"; {'; '.join(needs)}" if needs else "") + ")")
    return (
        f"Which machine for {ambiguity.subject}? Without an export the most basic is assumed: "
        f"{picked} (speed {speed(picked):g})."
        + (f" Faster, if the player has them: {', '.join(shown)}." if shown else "")
        + " Pin the answer in machine_choices."
    )


def review(spec: Spec, found: environment.Environment | None = None, note: str | None = None) -> Review:
    if found is None and note is None:
        found, note = environment.for_active_profile()
    result = Review(spec, note or "")
    raw = bom._mined_items() | bom._PUMPED_FLUIDS

    if found is not None and found.bonuses is not None:
        result.bonuses = dict(found.bonuses.force)
    elif found is not None:
        result.assumptions.append("the export predates bonuses (companion mod 0.7.0): inserter hands are taken as 1")
    else:
        result.assumptions.append(
            f"no export of the player's game ({note}): nothing below is checked against what is unlocked"
        )

    for item, rate in spec.targets:
        if _kind_of(item) is None:
            result.problems.append(f"target {item!r} is not an item or fluid in the active data{_suggest(item, found)}")
        elif rate <= 0:
            result.problems.append(f"target {item!r} needs a positive rate")
        elif found is not None and not names.is_unlocked(_kind_of(item), item, found, raw):
            result.problems.append(f"target {item!r} is not unlocked in the player's game")
    for item in spec.boundary:
        if _kind_of(item) is None:
            result.problems.append(f"boundary {item!r} is not an item or fluid{_suggest(item, found)}")

    quality = None
    try:
        quality = quality_rules.check(spec.quality)
    except quality_rules.QualityError as exc:
        result.problems.append(str(exc))
    if quality:
        result.assumptions.append(
            f"quality: every building is {quality}; whether the player has unlocked it or holds "
            "such items is not checked"
        )

    # a surface the data does not know is reported below
    standing_on = spec.surface if spec.surface in surfaces.names() else None
    for role in ROLES:
        chosen = spec.tiers.get(role)
        every = options(role, found, quality)
        available = [o for o in every if surfaces.refusal(o.name, standing_on) is None]
        if chosen is not None and (reason := surfaces.refusal(chosen, standing_on)):
            result.problems.append(f"{role} {chosen!r} cannot be placed on {standing_on}: {reason}")
            continue
        if chosen is not None:
            match = next((o for o in available if o.name == chosen), None)
            if match is None:
                result.problems.append(f"{role} {chosen!r} is not a prototype that can serve as {role}")
            elif match.unlocked is False:
                result.problems.append(f"{role} {chosen!r} is not unlocked in the player's game")
            result.tiers[role] = chosen
            continue
        usable = [o for o in available if o.unlocked is not False]
        if not usable:
            if standing_on and any(o.unlocked is not False for o in every):
                result.problems.append(f"no {role.replace('_', ' ')} the player has can be placed on {standing_on}")
            continue
        if found is None:
            result.questions.append(
                f"Which {role.replace('_', ' ')} does the player have? Without an export every "
                f"one looks available: {', '.join(o.name for o in available[:6])}"
            )
            continue
        best = usable[0]
        result.tiers[role] = best.name
        result.assumptions.append(f"{role}: {best.name} ({best.detail}), the best the player has unlocked")

    for category, machine in spec.machine_choices.items():
        if machine not in entity_data.raw:
            result.problems.append(f"machine {machine!r} for {category!r} is not in the active data")
        elif found is not None and not found.can_build(machine):
            result.problems.append(f"machine {machine!r} for {category!r} is not unlocked in the player's game")

    known_surfaces = surfaces.names()
    chosen = spec.surface
    if chosen is not None and chosen not in known_surfaces:
        result.problems.append(
            f"surface {chosen!r} is not in the active data; it has {', '.join(known_surfaces) or 'none'}"
        )
        chosen = None
    elif chosen is None and len(known_surfaces) == 1:
        chosen = known_surfaces[0]
        result.assumptions.append(f"surface: {chosen}, the only one this mod set has")
    elif chosen is None and len(known_surfaces) > 1:
        result.questions.append(
            f"Which planet or surface is this for? The mod set has {', '.join(known_surfaces)}. "
            "What is free to mine or pump, and which recipes and machines work, depend on it; "
            "until then everything minable anywhere is treated as free."
        )
    result.surface = chosen

    if not result.problems:
        request = bom.Request(
            targets=tuple(bom.Target(item, rate) for item, rate in spec.targets),
            boundary=frozenset(spec.boundary),
            recipe_choices=spec.recipe_choices,
            machine_choices=spec.machine_choices,
            effects=spec.effects,
            environment=found,
            surface=chosen,
            quality=quality,
        )
        try:
            result.bill = bom.compute(request)
        except bom.BillOfMaterialsError as exc:
            result.problems.append(f"bill of materials: {exc}")

    if result.bill is not None:
        for ambiguity in result.bill.ambiguities:
            if ambiguity.kind == "machine" and found is None:
                result.questions.append(_machine_question(ambiguity, result.bill, chosen, quality))
                continue
            result.assumptions.append(
                f"{ambiguity.kind} for {ambiguity.subject}: {ambiguity.detail} "
                f"(candidates: {', '.join(ambiguity.candidates)})"
            )
        for machine, needs in result.bill.machine_needs.items():
            text = f"{machine} needs more than power: {'; '.join(needs)}."
            if chosen is not None and not surfaces.allows(
                entity_data.raw[machine].get("surface_conditions"), chosen
            ):
                result.problems.append(f"{text} Pin another machine in machine_choices.")
            else:
                result.questions.append(
                    f"{text} Rows lay out power and nothing else: is that supplied, "
                    "or should another machine be pinned in machine_choices?"
                )
        if found is not None and found.bonuses is not None:
            researched = {
                line.recipe: found.bonuses.recipe_productivity[line.recipe]
                for line in result.bill.lines
                if line.recipe in found.bonuses.recipe_productivity
            }
            if researched:
                result.assumptions.append(
                    "researched recipe productivity applied: "
                    + ", ".join(f"{r} +{v:.0%}" for r, v in researched.items())
                )
        for item, where in result.bill.from_elsewhere.items():
            places = []
            if where["offered_on"]:
                places.append(f"free on {', '.join(where['offered_on'])}")
            if where["made_on"]:
                places.append(f"made on {', '.join(where['made_on'])}")
            result.questions.append(
                f"{item} cannot be had on {chosen} ({'; '.join(places) or 'nowhere in the data'}), and the bill "
                "needs it. Is it brought in? If so, add it to boundary."
            )
        if not spec.boundary:
            intermediate = sorted(
                {i for line in result.bill.lines for i in line.inputs if i not in raw and i not in dict(spec.targets)}
            )
            result.questions.append(
                "Nothing is marked as arriving from outside, so the bill goes all the way back to "
                f"{', '.join(sorted(result.bill.raw_materials)) or 'nothing'}. Which of these does the "
                f"player bring in instead (by train, from a bus)? {', '.join(intermediate[:12])}"
            )
        big = [line for line in result.bill.lines if line.machines > 0]
        if big:
            lines = ", ".join(f"{line.machines} x {line.machine} on {line.recipe}" for line in big)
            result.assumptions.append(f"machines: {lines}")

    if spec.plot is None:
        result.questions.append(
            "How much room is there, and what shape (width x height, or a city block of the "
            "player's grid)? Row lengths depend on it."
        )
    if not spec.style:
        result.questions.append(
            "Anything about how it should look -- like one of the player's existing blocks? "
            "`factorio-forge show-style` has what was measured."
        )
    return result
