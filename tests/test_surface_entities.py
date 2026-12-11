"""Entities against the surface they are to stand on.

A synthetic platform and conditions, so the rules hold without Space Age installed.
"""

from __future__ import annotations

import types

import pytest
from draftsman.blueprintable import Blueprint
from draftsman.data import entities as entity_data

from factorio_forge import inspection, plan, surface

CHEST = "wooden-chest"


@pytest.fixture(autouse=True)
def platform(monkeypatch):
    surfaces = types.SimpleNamespace(
        raw={"test-platform": {"surface_properties": {"gravity": 0}}},
        properties={"gravity": {"default_value": 10}},
    )
    monkeypatch.setattr(surface, "_surface_data", lambda: surfaces)
    monkeypatch.setitem(entity_data.raw[CHEST], "surface_conditions", [{"property": "gravity", "min": 0.1}])


def blueprint():
    made = Blueprint()
    made.entities.append(CHEST, tile_position=(0, 0))
    return made


def refused(report):
    return [f for f in report.findings if f.code == "surface-conditions"]


def test_the_refused_entity_is_reported_with_the_reason():
    (finding,) = refused(inspection.inspect(blueprint(), "test-platform"))
    assert finding.severity is inspection.Severity.PROBLEM
    assert finding.entities == (CHEST,)
    assert "gravity is 0 on test-platform, it needs at least 0.1" in finding.detail.lower()


def test_without_a_surface_nothing_is_added():
    assert not refused(inspection.inspect(blueprint()))


def test_a_plan_may_name_the_surface_for_its_own_entities():
    data = {"entities": [{"name": CHEST, "position": [0, 0]}], "surface": "test-platform"}
    assert refused(plan.build(data))
    del data["surface"]
    assert not refused(plan.build(data))


def test_an_unknown_surface_is_refused():
    with pytest.raises(plan.PlanError, match="not in the active data"):
        plan.build({"surface": "nowhere"})


def test_the_requests_surface_reaches_the_build(tmp_path):
    (tmp_path / "request.json").write_text(
        '{"targets": [{"item": "iron-gear-wheel", "per_second": 1}], "surface": "test-platform"}', encoding="utf-8")
    data = {"request": "request.json", "entities": [{"name": CHEST, "position": [0, 0]}]}
    planned, _ = plan.planned_from_request(data, tmp_path / "plan.json")
    assert refused(plan.build(data, planned))
    data["surface"] = "elsewhere"
    with pytest.raises(plan.PlanError, match="same"):
        plan.planned_from_request(data, tmp_path / "plan.json")


def test_a_pinned_tier_that_cannot_stand_there_is_a_problem(monkeypatch):
    from factorio_forge import request

    monkeypatch.setitem(entity_data.raw["inserter"], "surface_conditions", [{"property": "gravity", "min": 1}])
    order = {"targets": [{"item": "iron-gear-wheel", "per_second": 1}], "surface": "test-platform",
             "tiers": {"inserter": "inserter"}}
    reviewed = request.review(request.parse(order), found=None, note="no export")
    assert any("inserter 'inserter' cannot be placed on test-platform" in p for p in reviewed.problems)


def test_a_lightning_attractor_needs_a_surface_with_lightning(monkeypatch):
    surfaces = types.SimpleNamespace(
        raw={"test-platform": {"surface_properties": {"gravity": 0}},
             "test-storm": {"surface_properties": {}, "lightning_properties": {"search_radius": 10}}},
        properties={"gravity": {"default_value": 10}},
    )
    monkeypatch.setattr(surface, "_surface_data", lambda: surfaces)
    monkeypatch.setitem(entity_data.raw, "test-rod", {"name": "test-rod", "type": "lightning-attractor"})
    assert "no lightning" in surface.refusal("test-rod", "test-platform")
    assert surface.refusal("test-rod", "test-storm") is None
    assert surface.refusal("test-rod", None) is None
