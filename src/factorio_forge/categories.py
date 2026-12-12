"""A recipe's crafting categories and result yields, in either form the data states them.

Factorio 2.0 gives a recipe one `category`; 2.1 replaced it with a list,
`categories`, and a recipe may name more than one (`yumako-processing` is
both `organic` and `crafting` there). A recipe that states
neither is `crafting`. Draftsman passes the prototype through as written, so
which key is present depends on the game version the data was extracted
from, and every reader goes through here instead of `recipe["category"]`.
"""

from __future__ import annotations

from typing import Any


def recipe_categories(recipe: dict[str, Any]) -> tuple[str, ...]:
    """Every category the recipe belongs to, `("crafting",)` if it states none."""
    listed = recipe.get("categories")
    if listed:
        return tuple(listed)
    return (recipe.get("category") or "crafting",)


def primary_category(recipe: dict[str, Any]) -> str:
    """The recipe's first category: the one to name it by and key choices on."""
    return recipe_categories(recipe)[0]


def crafts(machine: dict[str, Any], recipe: dict[str, Any]) -> bool:
    """Whether the machine's `crafting_categories` reach any of the recipe's."""
    offered = machine.get("crafting_categories") or ()
    return any(category in offered for category in recipe_categories(recipe))


def expected_amount(part: dict[str, Any]) -> float:
    """A recipe part's average amount per craft, chance included.

    `amount` is exact when present, otherwise the midpoint of `amount_min` and
    `amount_max`. Factorio 2.0 states the chance as `probability`; 2.1 as
    `independent_probability` (its own roll) or `shared_probability` (a
    `{min, max}` slice of one roll shared by the results, so its width is the
    chance).
    """
    if "amount" in part:
        amount = float(part["amount"])
    else:
        low = float(part.get("amount_min", 0))
        amount = (low + float(part.get("amount_max", low))) / 2
    chance = part.get("probability", part.get("independent_probability", 1))
    shared = part.get("shared_probability")
    if isinstance(shared, dict):
        chance = float(shared.get("max", 1)) - float(shared.get("min", 0))
    elif shared is not None:
        chance = shared
    return amount * float(chance)
