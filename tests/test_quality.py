"""Quality as an order parameter: the numbers it changes, and that every entity carries it.

The numbers asserted are the engine's: what Factorio 2.1 answers for these
prototypes (`LuaEntityPrototype.get_crafting_speed(quality)` and friends).
"""

import pytest
from draftsman.data import entities as entity_data
from draftsman.data import qualities as quality_data

from factorio_forge import bom, plan, quality, request, rows

NEEDED = ("assembling-machine-1", "inserter", "medium-electric-pole", "transport-belt")
pytestmark = pytest.mark.skipif(
    any(n not in entity_data.raw for n in NEEDED), reason="the active data lacks the entities used here"
)

BLOCK = {
    "type": "rows", "recipe": "iron-gear-wheel", "machine": "assembling-machine-1", "rows": [4],
    "belt": "transport-belt", "inserter": "inserter", "pole": "medium-electric-pole", "stack_size": 1,
}


@pytest.fixture
def with_rare(monkeypatch):
    """A `rare` of level 2 stating nothing but its level, whether or not the profile has the quality mod."""
    monkeypatch.setitem(quality_data.raw, "rare", {"name": "rare", "level": 2})


def test_no_quality_and_normal_are_the_prototypes_own_numbers():
    assert quality.check(None) is None and quality.check("normal") is None
    pole = entity_data.raw["medium-electric-pole"]
    assert quality.wire_reach("medium-electric-pole") == pole["maximum_wire_distance"]
    assert quality.supply_area("medium-electric-pole", "normal") == pole["supply_area_distance"]


def test_engine_defaults(with_rare):
    machine = entity_data.raw["assembling-machine-1"]
    pole = entity_data.raw["medium-electric-pole"]
    assert quality.crafting_speed("assembling-machine-1", "rare") == pytest.approx(machine["crafting_speed"] * 1.6)
    assert quality.inserter_speed("inserter", "rare") == pytest.approx(entity_data.raw["inserter"]["rotation_speed"] * 1.6)
    assert quality.wire_reach("medium-electric-pole", "rare") == pole["maximum_wire_distance"] + 4
    assert quality.supply_area("medium-electric-pole", "rare") == pole["supply_area_distance"] + 2


def test_a_machine_may_state_its_own_speed(with_rare, monkeypatch):
    machine = dict(entity_data.raw["assembling-machine-1"], crafting_speed_quality_multiplier={"rare": 7})
    monkeypatch.setitem(entity_data.raw, "assembling-machine-1", machine)
    assert quality.crafting_speed("assembling-machine-1", "rare") == pytest.approx(machine["crafting_speed"] * 7)


def test_the_bill_needs_fewer_machines(with_rare):
    def line(ordered):
        got = bom.compute(bom.Request(
            targets=(bom.Target("iron-gear-wheel", 16),), boundary=frozenset({"iron-plate"}),
            machine_choices={bom.primary_category(bom.recipe_data.raw["iron-gear-wheel"]): "assembling-machine-1"},
            quality=ordered,
        ))
        return got.lines[0]

    normal, rare = line(None), line("rare")
    assert rare.machines == -(-normal.machines * 10 // 16)  # ceil(n / 1.6), n a whole number here


def test_every_entity_of_a_plan_carries_the_quality(with_rare):
    result = plan.build({"blocks": [BLOCK], "quality": "rare"})
    entities = list(result.blueprint.entities)
    assert entities and {e.quality for e in entities} == {"rare"}
    assert not result.problems
    normal = plan.build({"blocks": [BLOCK]})
    assert {e.quality for e in normal.blueprint.entities} == {"normal"}
    assert result.blocks[0].crafts_per_second == pytest.approx(normal.blocks[0].crafts_per_second * 1.6)


def test_poles_further_apart_than_the_normal_reach_are_wired(with_rare):
    reach = entity_data.raw["medium-electric-pole"]["maximum_wire_distance"]
    entities = [{"name": "medium-electric-pole", "position": [x, 0]} for x in (0, int(reach) + 3)]
    result = plan.build({"entities": entities, "quality": "rare"})
    assert result.power_networks == 1
    assert plan.build({"entities": entities}).power_networks == 2
    assert not result.warnings


def test_an_unknown_quality_is_refused_with_the_reason():
    with pytest.raises(plan.PlanError, match="quality 'mythic' is not in the active profile"):
        plan.build({"blocks": [BLOCK], "quality": "mythic"})
    review = request.review(request.parse(
        {"targets": [{"item": "iron-gear-wheel", "per_second": 1}], "quality": "mythic"}), note="no export")
    assert any("mythic" in p for p in review.problems)
    with pytest.raises(rows.LayoutError, match="mythic"):
        rows.build_block(rows.RowBlockSpec(**{k: v for k, v in BLOCK.items() if k != "type"}, quality="mythic"))


def test_quality_belongs_to_the_order_not_to_a_block():
    with pytest.raises(plan.PlanError, match="unknown field"):
        plan.build({"blocks": [{**BLOCK, "quality": "normal"}]})


def test_plan_and_request_must_name_the_same_quality(tmp_path, with_rare):
    (tmp_path / "request.json").write_text(
        '{"targets": [{"item": "iron-gear-wheel", "per_second": 1}], "quality": "rare"}', encoding="utf-8")
    with pytest.raises(plan.PlanError, match="orders rare quality"):
        plan.planned_from_request({"request": "request.json"}, tmp_path / "plan.json")



def test_a_machine_that_outruns_its_belt_is_told_which_belt_carries_it(monkeypatch):
    from factorio_forge import chain, layout

    monkeypatch.setitem(quality_data.raw, "huge", {"name": "huge", "level": 40})  # 13x the crafting speed
    line = bom.MachineLine("iron-gear-wheel", "assembling-machine-1", "crafting", rate=1.0, machines=1, power=0.0)
    tiers = {"belt": "transport-belt", "inserter": "inserter", "long_inserter": None, "pole": "medium-electric-pole"}
    with pytest.raises(chain.ChainError, match="outruns its belt") as caught:
        chain._rows_stage(0, line, 0.0, tiers, "huge")
    named = [o.name for o in request.options("belt", None) if f'"belt": "{o.name}"' in str(caught.value)]
    assert len(named) == 1
    layout.row_capacity("iron-gear-wheel", "assembling-machine-1", named[0], quality="huge")  # does not raise
    assert chain._belt_that_carries(line, 0.0, None, "transport-belt") == ""  # normal: the belt is not the limit
