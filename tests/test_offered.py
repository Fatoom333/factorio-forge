"""What forge picks on its own is something a player can put down."""

from __future__ import annotations

import pytest
from draftsman.data import entities, items

from factorio_forge import layout, request, route
from prototypes import belt_set


def test_a_hidden_clone_of_a_splitter_is_not_picked(monkeypatch: pytest.MonkeyPatch) -> None:
    belt, _, splitter = belt_set()
    clone = "forge-test-hidden-splitter"
    monkeypatch.setitem(entities.raw, clone, dict(entities.raw[splitter]))
    monkeypatch.setitem(items.raw, clone, {"type": "item", "name": clone, "hidden": True, "place_result": clone})
    assert clone not in layout.offered_entities()
    assert route.related_splitter(belt) == splitter


def test_a_prototype_no_item_places_is_not_an_option(monkeypatch: pytest.MonkeyPatch) -> None:
    belt = belt_set()[0]
    clone = "forge-test-unplaceable-belt"
    monkeypatch.setitem(entities.raw, clone, dict(entities.raw[belt]))
    assert clone not in [option.name for option in request.options("belt", None)]
