"""What a building's quality changes in the numbers forge relies on.

An order may name one quality for every building of a design. Everything here
reads the active profile's prototypes: a quality prototype states only what
differs from the engine's defaults, and a machine may state its own speeds.
Every function takes ``None`` for "no quality ordered" and then returns the
prototype's own number, untouched.

Of what forge computes, quality changes crafting speed (and, for machines that
say so, their power draw), inserter speed, and an electric pole's wire reach
and supply area. Belts, underground distances and pipes are the same.
"""

from __future__ import annotations

from draftsman.data import entities as entity_data
from draftsman.data import qualities as quality_data

# The engine's own limit on a supply area; wire reach grows past it.
_MAX_SUPPLY = 64.0


class QualityError(ValueError):
    """The active profile has no such quality."""


def names() -> list[str]:
    """The qualities of the active profile a player can pick, lowest first."""
    found = [(q.get("level", 0), name) for name, q in quality_data.raw.items() if not q.get("hidden")]
    return [name for _, name in sorted(found)]


def check(name: object) -> str | None:
    """The quality an order names, or None for a normal (or unnamed) one."""
    if name is None or name == "normal":
        return None
    if not isinstance(name, str) or name not in names():
        raise QualityError(
            f"quality {name!r} is not in the active profile's data; it has {', '.join(names()) or 'normal only'}"
        )
    return name


def _multiplier(quality: str, field: str) -> float:
    entry = quality_data.raw.get(quality) or {}
    default = entry.get("default_multiplier", 1 + 0.3 * entry.get("level", 0))
    return float(entry.get(field, default))


def crafting_speed(machine: str, quality: str | None = None) -> float:
    entry = entity_data.raw[machine]
    speed = float(entry["crafting_speed"])
    if quality is None or quality == "normal":
        return speed
    own = (entry.get("crafting_speed_quality_multiplier") or {}).get(quality)
    return speed * float(own if own is not None else _multiplier(quality, "crafting_machine_speed_multiplier"))


def energy_multiplier(machine: str, quality: str | None = None) -> float:
    """How much more a crafting machine draws; 1 unless its prototype says quality affects it."""
    entry = entity_data.raw[machine]
    if quality is None or quality == "normal" or not entry.get("quality_affects_energy_usage"):
        return 1.0
    own = (entry.get("energy_usage_quality_multiplier") or {}).get(quality)
    if own is not None:
        return float(own)
    return float((quality_data.raw.get(quality) or {}).get("crafting_machine_energy_usage_multiplier", 1.0))


def inserter_speed(inserter: str, quality: str | None = None) -> float:
    """Turns per tick."""
    speed = float(entity_data.raw[inserter].get("rotation_speed") or 0)
    if quality is None or quality == "normal":
        return speed
    return speed * _multiplier(quality, "inserter_speed_multiplier")


def _bonus(quality: str, field: str, per_level: int) -> float:
    entry = quality_data.raw.get(quality) or {}
    return float(entry.get(field, per_level * entry.get("level", 0)))


def wire_reach(pole: str, quality: str | None = None) -> float:
    base = float((entity_data.raw.get(pole) or {}).get("maximum_wire_distance") or 0)
    if quality is None or quality == "normal" or not base:
        return base
    return base + _bonus(quality, "electric_pole_wire_reach_bonus", 2)


def supply_area(pole: str, quality: str | None = None) -> float:
    base = float((entity_data.raw.get(pole) or {}).get("supply_area_distance") or 0)
    if quality is None or quality == "normal" or not base:
        return base
    return min(_MAX_SUPPLY, base + _bonus(quality, "electric_pole_supply_area_distance_bonus", 1))
