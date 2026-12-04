"""Tests for following belt lanes through a finished build, against the active data.

Most of these lay belts by hand -- a belt, its underground and its splitter
of one speed, asked of the data by what they are (`prototypes.belt_set`) --
and declare what enters with a plan's `inputs`, so the item names can be
anything: the tracker only moves names from lane to lane. Where a recipe
matters (what a machine makes, what its inserters take) the recipe is asked
of the data by its shape, as everywhere in the suite.
"""

from __future__ import annotations

import pytest
from draftsman.blueprintable import Blueprint
from draftsman.data import entities, items, recipes

import prototypes
from factorio_forge import fluids, inspection, lanes, plan, rows
from test_route import block_spec, chained_recipes, codes, point

NORTH, EAST, SOUTH, WEST = 0, 4, 8, 12
LEFT, RIGHT = lanes.LEFT, lanes.RIGHT


def belt(x, y, d, name=None) -> dict:
    return {"name": name or prototypes.belt_set()[0], "position": [x, y], "direction": d}


def underground(x, y, d, io) -> dict:
    return {"name": prototypes.belt_set()[1], "position": [x, y], "direction": d, "io_type": io}


def line(x0, x1, y, d=EAST) -> list[dict]:
    return [belt(x, y, d) for x in range(x0, x1 + 1)]


def column(x, y0, y1, d) -> list[dict]:
    return [belt(x, y, d) for y in range(y0, y1 + 1)]


def built(entities_=(), inputs=(), blocks=(), connections=()) -> plan.BuildResult:
    return plan.build({"label": "lanes", "entities": list(entities_), "inputs": list(inputs),
                       "blocks": list(blocks), "connections": list(connections)})


def traced(result: plan.BuildResult, inputs=(), in_ports=()) -> lanes.LaneMap:
    feeds = [lanes.Feed(tuple(i["at"]), (i["items"][0], i["items"][-1])) for i in inputs]
    return lanes.trace(list(result.blueprint.entities), feeds, in_ports)


def items_at(lane_map, tile) -> tuple[set, set]:
    left, right = lane_map.at(tile)
    return set(left.items), set(right.items)


def lane_codes(result) -> list[str]:
    return sorted(c for c in codes(result) if c.startswith("lanes-") or c == "route-lanes-disagree")


def take(at) -> dict:
    return {"at": list(at), "items": ["a", "b"]}


def inserter_between(pick, drop) -> tuple[str, int, tuple[int, int]]:
    """A one-tile inserter, its direction and its tile, taking from `pick` and putting at `drop`."""
    name = prototypes.inserter_reaching(1)
    tile = ((pick[0] + drop[0]) // 2, (pick[1] + drop[1]) // 2)
    for direction in (0, 4, 8, 12):
        bp = Blueprint()
        entity = bp.entities.append(name, tile_position=tile, direction=direction)
        got = inspection.inserter_reach(entity)
        if got and lanes._floor(got[0]) == tuple(pick) and lanes._floor(got[1]) == tuple(drop):
            return name, direction, tile
    pytest.skip(f"{name} cannot be turned to take from {pick} and put at {drop}")


# --------------------------------------------------------------------------
# the rules
# --------------------------------------------------------------------------


class TestRules:
    def test_a_straight_line_keeps_its_lanes(self) -> None:
        inputs = [{"at": [0, 0], "items": ["a", "b"]}]
        result = built(line(0, 5, 0), inputs)
        assert items_at(traced(result, inputs), (5, 0)) == ({"a"}, {"b"})
        assert lane_codes(result) == []

    @pytest.mark.parametrize("turn", [NORTH, SOUTH])
    def test_curves_keep_lanes(self, turn: int) -> None:
        step = -1 if turn == NORTH else 1
        inputs = [{"at": [0, 0], "items": ["a", "b"]}]
        result = built(line(0, 1, 0) + [belt(2, 0, turn), belt(2, step, turn), belt(2, 2 * step, turn)], inputs)
        lane_map = traced(result, inputs)
        assert lane_map.nodes[(2, 0)].shape == "curve"
        assert items_at(lane_map, (2, 2 * step)) == ({"a"}, {"b"})

    @pytest.mark.parametrize("side", ["left", "right"])
    def test_a_side_load_fills_the_near_lane(self, side: str) -> None:
        # Travelling east, the left side is north.
        y, d = (-2, SOUTH) if side == "left" else (2, NORTH)
        step = 1 if side == "left" else -1
        inputs = [{"at": [0, 0], "items": ["m"]}, {"at": [2, y], "items": ["a", "b"]}]
        result = built(line(0, 4, 0) + [belt(2, y, d), belt(2, y + step, d)], inputs)
        left, right = items_at(traced(result, inputs), (4, 0))
        near, far = (left, right) if side == "left" else (right, left)
        assert near == {"m", "a", "b"} and far == {"m"}

    def test_a_t_junction_puts_each_side_on_its_own_lane(self) -> None:
        inputs = [{"at": [2, -2], "items": ["a"]}, {"at": [2, 2], "items": ["b"]}]
        sides = [belt(2, -2, SOUTH), belt(2, -1, SOUTH), belt(2, 2, NORTH), belt(2, 1, NORTH)]
        result = built(line(2, 4, 0) + sides, inputs)
        assert items_at(traced(result, inputs), (4, 0)) == ({"a"}, {"b"})

    def test_an_underground_pair_keeps_lanes(self) -> None:
        reach = prototypes.underground_reach_of(prototypes.belt_set()[1])
        exit_x = 1 + min(reach, 3)
        inputs = [{"at": [0, 0], "items": ["a", "b"]}]
        placed = [belt(0, 0, EAST), underground(1, 0, EAST, "input"), underground(exit_x, 0, EAST, "output"),
                  belt(exit_x + 1, 0, EAST)]
        result = built(placed, inputs)
        assert items_at(traced(result, inputs), (exit_x + 1, 0)) == ({"a"}, {"b"})

    @pytest.mark.parametrize("side", ["left", "right"])
    def test_the_hood_passes_one_lane(self, side: str) -> None:
        reach = prototypes.underground_reach_of(prototypes.belt_set()[1])
        exit_x = 2 + min(reach, 3)
        y, d, step = (-2, SOUTH, 1) if side == "left" else (2, NORTH, -1)
        inputs = [{"at": [2, y], "items": ["a", "b"]}]
        placed = [underground(2, 0, EAST, "input"), underground(exit_x, 0, EAST, "output"),
                  belt(exit_x + 1, 0, EAST), belt(2, y, d), belt(2, y + step, d)]
        result = built(placed, inputs)
        passes = lanes.hood_passes(side)
        through = {"left": "a", "right": "b"}[passes]
        blocked = {"a", "b"} - {through}
        left, right = items_at(traced(result, inputs), (exit_x + 1, 0))
        assert (left, right) == (({through}, set()) if side == "left" else (set(), {through}))
        (stuck,) = [f for f in result.findings if f.code == "lanes-not-taken"]
        assert stuck.severity is inspection.Severity.SUSPECT and blocked.pop() in stuck.summary

    def test_a_splitter_sends_each_lane_to_both_outputs(self) -> None:
        _, _, splitter = prototypes.belt_set()
        inputs = [{"at": [0, 0], "items": ["a", "b"]}]
        placed = line(0, 1, 0) + [{"name": splitter, "position": [2, 0], "direction": EAST}] + line(3, 4, 0) + line(3, 4, 1)
        result = built(placed, inputs)
        lane_map = traced(result, inputs)
        assert items_at(lane_map, (4, 0)) == ({"a"}, {"b"})
        assert items_at(lane_map, (4, 1)) == ({"a"}, {"b"})
        assert lane_codes(result) == []

    @pytest.mark.parametrize("side", ["left", "right"])
    def test_a_filter_splitter_sends_its_item_one_way_and_the_rest_the_other(self, side: str) -> None:
        _, _, splitter = prototypes.belt_set()
        a, b, c = sorted(items.raw)[:3]  # a filter names a real item; the tracer only moves names
        inputs = [{"at": [0, 0], "items": [a, f"{a}+{b}+{c}"]}]
        sorter = {"name": splitter, "position": [2, 0], "direction": EAST}
        result = built(line(0, 1, 0) + [sorter] + line(3, 4, 0) + line(3, 4, 1), inputs)
        (placed,) = [e for e in result.blueprint.entities if e.name == splitter]
        placed.filter, placed.output_priority = a, side
        lane_map = traced(result, inputs)
        # Travelling east, the left output is the north one (y = 0).
        kept, rest = ((4, 0), (4, 1)) if side == "left" else ((4, 1), (4, 0))
        assert items_at(lane_map, kept) == ({a}, {a})
        assert items_at(lane_map, rest) == (set(), {b, c})
        assert lane_map.unchecked == []

    def test_lane_of_point_agrees_with_the_arm_fitting(self) -> None:
        name = prototypes.inserter_reaching(1)
        arm = rows.fit_arm(name, "output", 3)
        drop = fluids.rotate(tuple(entities.raw[name]["insert_position"]), arm.direction)
        point_ = (0.5 + drop[0], 0.5 + drop[1])
        tile = lanes._floor(point_)
        # Travelling east, with the machine above (north): the far lane is the right one.
        assert lanes.lane_of_point(tile, EAST, point_) == (RIGHT if arm.far_lane else LEFT)

    @pytest.mark.parametrize("stack", ["repeat", "mirror"])
    @pytest.mark.parametrize("shape", ["one", "chain"])
    def test_out_ports_carry_what_the_block_says(self, stack: str, shape: str) -> None:
        if shape == "one":
            recipe, machine = prototypes.crafting_setup(1, 0, 1, 0)
        else:
            (recipe, machine), _ = chained_recipes()
        result = plan.build({"blocks": [{**block_spec(recipe, machine, [2, 2]), "stack": stack}]})
        entities_ = list(result.blueprint.entities)
        known = {i: recipe for i, e in enumerate(entities_) if e.name == machine}
        lane_map = lanes.trace(entities_, (), (), known)
        outs = [p for p in result.blocks[0].ports if p["kind"] == "belt" and p["io"] == "out"]
        assert outs
        for port in outs:
            left, right = lane_map.at((port["x"], port["y"]))
            assert (set(left.items), set(right.items)) == tuple(set(lanes._parts(i)) for i in port["items"])


# --------------------------------------------------------------------------
# findings
# --------------------------------------------------------------------------


def block_and_port(shape=(2, 0, 1, 0), at=(0, 0)):
    recipe, machine = prototypes.crafting_setup(*shape)
    block = {**block_spec(recipe, machine, [2]), "at": list(at)}
    first = plan.build({"blocks": [block]})
    port = next(p for p in first.blocks[0].ports if p["io"] == "in" and p["kind"] == "belt")
    return block, port


def feed_port(port, items) -> dict:
    dx, dy = inspection.STEP[port["direction"]]
    start = point(port["x"] - 6 * dx, port["y"] - 6 * dy, port["direction"], items=items)
    return {"from": start, "to": {"block": 0, "port": port["index"]}}


class TestFindings:
    def test_block_to_block_is_clean(self) -> None:
        (first_recipe, first_machine), (second_recipe, second_machine) = chained_recipes()
        maker = block_spec(first_recipe, first_machine, [2])
        alone = plan.build({"blocks": [maker]})
        out = next(p for p in alone.blocks[0].ports if p["io"] == "out")
        user = {**block_spec(second_recipe, second_machine, [2]), "at": [alone.blocks[0].width + 10, 0]}
        in_index = next(p["index"] for p in plan.build({"blocks": [user]}).blocks[0].ports
                        if p["io"] == "in" and p["kind"] == "belt")
        result = built(blocks=[maker, user],
                       connections=[{"from": {"block": 0, "port": out["index"]}, "to": {"block": 1, "port": in_index}}])
        assert result.routes[0].ok
        # Block 0's raw inputs are the player's supply, and this plan declares none.
        (raw,) = [f for f in result.findings if f.code == "lanes-unknown"]
        assert raw.summary.startswith("block 0 port") and raw.severity is inspection.Severity.SUSPECT
        assert lane_codes(result) == ["lanes-unknown"]
        port = result.blocks[1].ports[in_index]
        assert port["arrives"] is not None and any(port["arrives"])

    def test_a_wrong_item_never_arrives(self) -> None:
        block, port = block_and_port((1, 0, 1, 0))
        result = built(blocks=[block], connections=[feed_port(port, ["not-an-ingredient"])])
        assert "lanes-missing" in codes(result)

    def test_swapped_ingredients_are_only_a_note(self) -> None:
        block, port = block_and_port()
        w0, w1 = port["items"]
        result = built(blocks=[block], connections=[feed_port(port, [w1, w0])])
        (swapped,) = [f for f in result.findings if f.code.startswith("lanes-")]
        assert swapped.code == "lanes-swapped" and swapped.severity is inspection.Severity.NOTE

    def test_swapped_point_lanes_are_wrong(self) -> None:
        belt_, _, _ = prototypes.belt_set()
        result = built(connections=[{"kind": "belt", "belt": belt_, "from": point(0, 0, items=["a", "b"]),
                                     "to": point(8, 0, items=["b", "a"])}])
        (wrong,) = [f for f in result.findings if f.code == "lanes-wrong"]
        assert "swapped" in wrong.detail

    def test_an_unused_item_alone_is_suspect_and_shared_is_a_problem(self) -> None:
        block, port = block_and_port((1, 0, 1, 0))
        wanted = port["items"][0]
        alone = built(blocks=[block], connections=[feed_port(port, ["junk", wanted])])
        (stuck,) = [f for f in alone.findings if f.code == "lanes-not-taken"]
        assert stuck.severity is inspection.Severity.SUSPECT
        shared = built(blocks=[block], connections=[feed_port(port, [f"junk+{wanted}", ""])])
        (stuck,) = [f for f in shared.findings if f.code == "lanes-not-taken"]
        assert stuck.severity is inspection.Severity.PROBLEM and wanted in stuck.summary

    def test_two_ingredients_on_one_lane_are_mixed(self) -> None:
        block, port = block_and_port()
        w0, w1 = port["items"]
        result = built(blocks=[block], connections=[feed_port(port, [f"{w0}+{w1}", ""])])
        assert "lanes-mixed" in codes(result)

    def test_a_split_where_one_branch_takes_overflows(self) -> None:
        _, _, splitter = prototypes.belt_set()
        name, direction, tile = inserter_between((4, 0), (4, -2))
        placed = (line(0, 1, 0) + [{"name": splitter, "position": [2, 0], "direction": EAST}] + line(3, 4, 0)
                  + line(3, 4, 1) + [belt(5, 1, WEST)]
                  + [{"name": name, "position": list(tile), "direction": direction},
                     {"name": prototypes.small_chest(), "position": [4, -2]}])
        result = built(placed, [{"at": [0, 0], "items": ["a"]}])
        assert "lanes-overflow" in codes(result)
        assert not [f for f in result.findings if f.code == "lanes-not-taken"]

    def test_an_undeclared_head_is_unknown_until_declared(self) -> None:
        block, port = block_and_port(at=(10, 0))
        x, y = port["x"], port["y"]
        hand = line(x - 4, x - 1, y) + column(x - 2, y - 2, y - 1, SOUTH)
        w0, w1 = port["items"]
        side = [{"at": [x - 2, y - 2], "items": [w0]}]
        result = built(hand, side, blocks=[block])
        assert "lanes-unknown" in codes(result)
        declared = built(hand, side + [{"at": [x - 4, y], "items": ["", w1]}], blocks=[block])
        assert lane_codes(declared) == []
        with pytest.raises(plan.PlanError, match="no belt"):
            built(hand, [{"at": [x - 4, y - 5], "items": ["a"]}], blocks=[block])
        with pytest.raises(plan.PlanError, match="fed from behind"):
            built(hand, [{"at": [x - 3, y], "items": ["a"]}], blocks=[block])

    def test_a_side_fed_tile_takes_no_input(self) -> None:
        placed = line(0, 2, 0) + column(3, -2, 0, NORTH)
        with pytest.raises(plan.PlanError, match="fed from its side"):
            built(placed, [{"at": [0, 0], "items": ["a", "b"]}, {"at": [3, 0], "items": ["c"]}])

    def test_an_undeclared_hand_head_inside_the_build_is_unknown(self) -> None:
        block, port = block_and_port(at=(10, 0))
        x, y = port["x"], port["y"]
        # A chest further out puts the head of the hand line inside the build.
        hand = line(x - 4, x - 1, y) + [{"name": prototypes.small_chest(), "position": [x - 8, y]}]
        result = built(hand, blocks=[block])
        assert "lanes-unknown" in codes(result)
        declared = built(hand, [{"at": [x - 4, y], "items": list(port["items"])}], blocks=[block])
        assert lane_codes(declared) == []

    def test_a_belt_into_a_pole_is_a_dead_end(self) -> None:
        placed = line(0, 3, 0) + [{"name": prototypes.small_pole(), "position": [4, 0]}]
        result = built(placed, [{"at": [0, 0], "items": ["a"]}])
        stuck = [f for f in result.findings if f.code == "lanes-not-taken"]
        assert {f.severity for f in stuck} == {inspection.Severity.SUSPECT} and len(stuck) == 2

    def test_an_open_end_is_quiet_and_a_block_line_tail_is_closed(self) -> None:
        result = built(line(0, 3, 0), [{"at": [0, 0], "items": ["a"]}])
        assert lane_codes(result) == []
        block, port = block_and_port((1, 0, 1, 0))
        fed = built(blocks=[block], connections=[feed_port(port, [port["items"][0]])])
        lane_map = lanes.trace(list(fed.blueprint.entities), (), [(port["x"], port["y"])])
        assert any(key[0][1] == port["y"] for key in lane_map.closed)

    def test_a_filter_is_respected(self) -> None:
        name = prototypes.inserter_reaching(1)
        if not entities.raw[name].get("filter_count"):
            pytest.skip(f"{name} takes no filters")
        _, direction, tile = inserter_between((2, 0), (2, 2))
        bp = Blueprint()
        for x in range(5):
            bp.entities.append(prototypes.belt_set()[0], tile_position=(x, 0), direction=EAST)
            bp.entities.append(prototypes.belt_set()[0], tile_position=(x, 2), direction=EAST)
        a, b = sorted(n for n, d in items.raw.items() if isinstance(d, dict))[:2]
        bp.entities.append(name, tile_position=tile, direction=direction, use_filters=True,
                           filters=[{"index": 1, "name": a}])
        lane_map = lanes.trace(list(bp.entities), [lanes.Feed((0, 0), (a, b)), lanes.Feed((0, 2), ("", ""))])
        left, right = lane_map.at((4, 2))
        assert left.items | right.items == {a}

    def test_a_loop_ends(self) -> None:
        loop = [belt(0, 0, EAST), belt(1, 0, SOUTH), belt(1, 1, WEST), belt(0, 1, NORTH), belt(-1, 0, EAST)]
        result = built(loop, [{"at": [-1, 0], "items": ["a"]}])
        lane_map = traced(result, [{"at": [-1, 0], "items": ["a"]}])
        assert "a" in lane_map.at((1, 1))[0].items | lane_map.at((1, 1))[1].items

    def test_a_machine_short_of_an_ingredient_starves(self) -> None:
        recipe, machine = prototypes.crafting_setup(2, 0, 1, 0)
        if prototypes._footprint(entities.raw[machine]) != (3, 3):
            pytest.skip(f"{machine} is not 3x3")
        name, direction, tile = inserter_between((1, -2), (1, 0))
        ingredient = lanes._solid(recipes.raw[recipe]["ingredients"])
        first = sorted(ingredient)[0]
        placed = line(-1, 3, -2) + [{"name": name, "position": list(tile), "direction": direction},
                                    {"name": machine, "position": [0, 0], "recipe": recipe}]
        result = built(placed, [{"at": [-1, -2], "items": [first]}])
        (starved,) = [f for f in result.findings if f.code == "lanes-starved"]
        assert sorted(ingredient - {first})[0] in starved.summary

        block, port = block_and_port()
        short = built(blocks=[block], connections=[feed_port(port, [port["items"][0], ""])])
        assert "lanes-missing" in codes(short) and "lanes-starved" not in codes(short)


# --------------------------------------------------------------------------
# moved from the router's lane checks
# --------------------------------------------------------------------------


class TestPointLanes:
    def build(self, start, goal) -> plan.BuildResult:
        belt_, _, _ = prototypes.belt_set()
        return built(connections=[{"kind": "belt", "belt": belt_, "from": point(0, 0, items=start),
                                   "to": point(8, 0, items=goal)}])

    def test_unknown_lanes_are_noted(self) -> None:
        result = self.build(None, ["a"])
        assert "lanes-unknown" in codes(result)
        assert "lanes-wrong" not in codes(result)

    @pytest.mark.parametrize("source", [["", "a"], ["a", ""]])
    def test_one_item_for_both_lanes_takes_it_from_either(self, source) -> None:
        result = self.build(source, ["a"])
        assert result.routes[0].ok
        assert "lanes-wrong" not in codes(result)

    def test_one_item_for_both_lanes_still_wants_that_item(self) -> None:
        assert "lanes-wrong" in codes(self.build(["b", ""], ["a"]))

    def test_a_mixed_lane_carries_both(self) -> None:
        assert "lanes-wrong" not in codes(self.build(["", "a+b"], ["", "b"]))


# --------------------------------------------------------------------------
# outside supply: sources, and the checks they allow
# --------------------------------------------------------------------------


def feed_line(port, length=4) -> tuple[list[dict], tuple[int, int]]:
    """Hand-placed belts running into an in port; the tile of their head."""
    dx, dy = inspection.STEP[port["direction"]]
    tiles = [(port["x"] - k * dx, port["y"] - k * dy) for k in range(length, 0, -1)]
    return [belt(x, y, port["direction"]) for x, y in tiles], tiles[0]


def with_head_source(items, rate=None, planned=None) -> dict:
    """A plan: one block, hand belts into its in port, one source at the head of those belts."""
    block, port = block_and_port()
    if planned is not None:
        block = {**block, "planned": planned}
    hand, head = feed_line(port)
    source = {"id": "feed", "at": list(head), "direction": port["direction"], "items": items}
    if rate is not None:
        source["rate"] = rate
    return {"label": "sources", "blocks": [block], "entities": hand, "sources": [source]}


def finding(result, code):
    (found,) = [f for f in result.findings if f.code == code]
    return found


class TestSources:
    def test_a_declared_source_replaces_the_question_mark(self) -> None:
        block, port = block_and_port()
        w0, w1 = port["items"]
        hand, head = feed_line(port)
        unnamed = plan.build({"blocks": [block], "entities": hand})
        unknown = finding(unnamed, "lanes-unknown")
        assert unknown.severity is inspection.Severity.SUSPECT
        assert "block 0 port" in unknown.summary and "sources" in unknown.detail
        named = plan.build(with_head_source([w0, w1], port["rate"]))
        assert lane_codes(named) == []
        assert named.blocks[0].ports[port["index"]]["arrives"] == [w0, w1]

    def test_a_source_can_sit_at_a_block_port(self) -> None:
        block, port = block_and_port()
        w0, w1 = port["items"]
        result = plan.build({"blocks": [block], "sources": [
            {"block": 0, "port": port["index"], "items": [w0, w1], "rate": port["rate"]}]})
        assert lane_codes(result) == []
        assert result.blocks[0].ports[port["index"]]["arrives"] == [w0, w1]

    def test_swapped_lanes_with_the_right_items_are_a_note_that_says_it_does_not_matter(self) -> None:
        _, port = block_and_port()
        w0, w1 = port["items"]
        result = plan.build(with_head_source([w1, w0]))
        swapped = finding(result, "lanes-swapped")
        assert [f.code for f in result.findings if f.code.startswith("lanes-")] == ["lanes-swapped"]
        assert swapped.severity is inspection.Severity.NOTE and "does not matter" in swapped.summary

    def test_a_missing_item_is_a_problem_and_the_wrong_item_is_named(self) -> None:
        _, port = block_and_port()
        w0, w1 = port["items"]
        result = plan.build(with_head_source([w0, "junk"]))
        missing = finding(result, "lanes-missing")
        assert missing.severity is inspection.Severity.PROBLEM and w1 in missing.summary
        wrong = finding(result, "lanes-wrong-item")
        assert wrong.severity is inspection.Severity.PROBLEM
        assert "right lane" in wrong.summary and "junk" in wrong.summary
        # The lane the stray item sits on does not matter: lane order is free at a block port.
        other = plan.build(with_head_source(["junk", w0]))
        assert "left lane" in finding(other, "lanes-wrong-item").summary
        assert w1 in finding(other, "lanes-missing").summary

    def test_nothing_arriving_is_a_problem_where_a_route_ends(self) -> None:
        block, port = block_and_port()
        result = built(blocks=[block], connections=[feed_port(port, ["", ""])])
        nothing = finding(result, "lanes-nothing")
        assert nothing.severity is inspection.Severity.PROBLEM and "block 0 port" in nothing.summary

    def test_an_unconnected_port_is_a_fragment_until_the_plan_declares_supply(self) -> None:
        block, port = block_and_port()
        assert lane_codes(plan.build({"blocks": [block]})) == []
        belt_name = prototypes.belt_set()[0]
        # A source on a belt far off stretches the build's box, so the port reads "- | -".
        far = {"name": belt_name, "position": [-50, 100], "direction": EAST}
        result = plan.build({"blocks": [block], "entities": [far],
                             "sources": [{"id": "far", "at": [-50, 100], "direction": EAST, "items": ["a"]}]})
        assert finding(result, "lanes-nothing").severity is inspection.Severity.SUSPECT
        # One that stays in the port's rows leaves the port reading "? | ?": still a finding naming it.
        near = {"name": belt_name, "position": [port["x"] + 60, port["y"]], "direction": port["direction"]}
        result = plan.build({"blocks": [block], "entities": [near], "sources": [
            {"id": "near", "at": [port["x"] + 60, port["y"]], "direction": port["direction"], "items": ["a"]}]})
        unknown = finding(result, "lanes-unknown")
        assert unknown.severity is inspection.Severity.SUSPECT
        assert "block 0 port" in unknown.summary and "sources" in unknown.detail

    def test_a_raw_input_beside_a_connection_is_asked_about_once(self) -> None:
        (first_recipe, first_machine), (second_recipe, second_machine) = chained_recipes()
        maker = block_spec(first_recipe, first_machine, [2])
        alone = plan.build({"blocks": [maker]})
        out = next(p for p in alone.blocks[0].ports if p["io"] == "out")
        user = {**block_spec(second_recipe, second_machine, [2]), "at": [alone.blocks[0].width + 10, 0]}
        in_index = next(p["index"] for p in plan.build({"blocks": [user]}).blocks[0].ports
                        if p["io"] == "in" and p["kind"] == "belt")
        result = built(blocks=[maker, user], connections=[
            {"from": {"block": 0, "port": out["index"]}, "to": {"block": 1, "port": in_index}}])
        unknown = [f for f in result.findings if f.code == "lanes-unknown"]
        assert len(unknown) == 1 and unknown[0].severity is inspection.Severity.SUSPECT
        assert "block 0 port" in unknown[0].summary and "sources" in unknown[0].detail

    def side_load(self, port, length=4):
        """Hand belts into the port plus an undeclared belt side-loading one lane; yields each side's entities."""
        hand, head = feed_line(port)
        dx, dy = inspection.STEP[port["direction"]]
        mid = (head[0] + dx * 2, head[1] + dy * 2)
        for side in (1, -1):
            px, py = -dy * side, dx * side
            toward = next(d for d in (NORTH, EAST, SOUTH, WEST) if inspection.STEP[d] == (-px, -py))
            yield head, hand + [belt(mid[0] + px * 2, mid[1] + py * 2, toward),
                                belt(mid[0] + px, mid[1] + py, toward)]

    def test_an_unknown_beside_a_known_item_is_still_asked_about(self) -> None:
        block, port = block_and_port()
        w0, w1 = port["items"]
        for head, placed in self.side_load(port):
            source = {"at": list(head), "direction": port["direction"], "items": [w0, ""]}
            result = plan.build({"blocks": [block], "entities": placed, "sources": [source]})
            arrives = result.blocks[0].ports[port["index"]]["arrives"]
            if "?" not in " ".join(arrives):
                continue
            unknown = finding(result, "lanes-unknown")
            assert unknown.severity is inspection.Severity.SUSPECT
            assert "block 0 port" in unknown.summary and "sources" in unknown.detail
            # Both wanted items arrive on the known lane or are unknown; every way, one question.
            full = plan.build({"blocks": [block], "entities": placed,
                               "sources": [{**source, "items": [w0, w1]}]})
            assert "lanes-missing" not in codes(full)
            assert [f.severity for f in full.findings if f.code == "lanes-unknown"] == [inspection.Severity.SUSPECT]
            assert "else rides the lane" in finding(full, "lanes-unknown").summary
            return
        pytest.fail("no side load put an unknown on a lane")

    def test_a_rate_short_of_the_order_is_a_problem(self) -> None:
        _, port = block_and_port()
        w0, w1 = port["items"]
        rate = finding(plan.build(with_head_source([w0, w1], 0.01, planned=1.0)), "lanes-rate")
        assert rate.severity is inspection.Severity.PROBLEM and "asks for" in rate.summary
        assert lane_codes(plan.build(with_head_source([w0, w1], 1000, planned=1.0))) == []
        # No declared rate: nothing to compare.
        assert lane_codes(plan.build(with_head_source([w0, w1], None, planned=1.0))) == []

    def test_a_rate_short_of_full_load_is_only_a_note(self) -> None:
        _, port = block_and_port()
        w0, w1 = port["items"]
        rate = finding(plan.build(with_head_source([w0, w1], 0.01)), "lanes-rate")
        assert rate.severity is inspection.Severity.NOTE and "full load" in rate.summary

    def test_rates_add_up_over_a_side_load_and_stop_at_a_splitter(self) -> None:
        placed = line(0, 4, 0) + [belt(2, 2, NORTH), belt(2, 1, NORTH)]
        result = built(placed, [{"at": [0, 0], "items": ["m"]}, {"at": [2, 2], "items": ["a"]}])
        feeds = [lanes.Feed((0, 0), ("m", "m"), 2.0), lanes.Feed((2, 2), ("a", "a"), 3.0)]
        lane_map = lanes.trace(list(result.blueprint.entities), feeds)
        assert lane_map.arriving_rate((4, 0)) == 5.0
        assert lane_map.arriving_rate((1, 0)) == 2.0
        _, _, splitter = prototypes.belt_set()
        cut = line(0, 1, 0) + [{"name": splitter, "position": [2, 0], "direction": EAST}] + line(3, 4, 0) + line(3, 4, 1)
        result = built(cut, [{"at": [0, 0], "items": ["a"]}])
        lane_map = lanes.trace(list(result.blueprint.entities), [lanes.Feed((0, 0), ("a", "a"), 2.0)])
        assert lane_map.arriving_rate((4, 0)) is None and lane_map.arriving_rate((1, 0)) == 2.0

    def test_a_sources_mistakes_are_refused(self) -> None:
        block, port = block_and_port()
        w0, w1 = port["items"]
        hand, head = feed_line(port)
        ahead = [head[0] + inspection.STEP[port["direction"]][0], head[1] + inspection.STEP[port["direction"]][1]]
        good = {"at": list(head), "direction": port["direction"], "items": [w0, w1]}
        out = next(p for p in plan.build({"blocks": [block]}).blocks[0].ports if p["io"] == "out")

        def refuse(match, sources) -> None:
            with pytest.raises(plan.PlanError, match=match):
                plan.build({"blocks": [block], "entities": hand, "sources": sources})

        refuse("unknown field", [{**good, "speed": 1}])
        refuse("needs the 'direction'", [{k: v for k, v in good.items() if k != "direction"}])
        refuse("flows", [{**good, "direction": (port["direction"] + 4) % 16}])
        refuse("no belt", [{**good, "at": [head[0] + 50, head[1]]}])
        refuse("items are", [{**good, "items": []}])
        refuse("rate is", [{**good, "rate": -1}])
        refuse("rate is", [{**good, "rate": float("nan")}])
        refuse("rate is", [{**good, "rate": float("inf")}])
        refuse("used twice", [{**good, "id": "x"}, {**good, "id": "x", "at": ahead}])
        refuse("already the source", [good, {**good, "id": "again"}])
        refuse("not a port", [{"block": 0, "port": 99, "items": [w0]}])
        refuse("does not exist", [{"block": 3, "port": 0, "items": [w0]}])
        refuse("not both", [{**good, "block": 0, "port": port["index"]}])
        refuse("fed from behind", [{**good, "at": ahead}])
        refuse("a source feeds", [{"block": 0, "port": out["index"], "items": [w0]}])
        refuse("is a list", {"id": "x"})

    def test_a_source_at_a_port_a_connection_ends_at_is_refused(self) -> None:
        block, port = block_and_port()
        w0, w1 = port["items"]
        with pytest.raises(plan.PlanError, match="a connection brings it"):
            plan.build({"blocks": [block], "connections": [feed_port(port, [w0, w1])],
                        "sources": [{"block": 0, "port": port["index"], "items": [w0, w1]}]})

    def test_a_source_where_a_connection_starts_is_refused(self) -> None:
        block, port = block_and_port()
        w0, w1 = port["items"]
        connection = feed_port(port, [w0, w1])
        start = connection["from"]
        with pytest.raises(plan.PlanError, match="starts; give the items and rate on the connection"):
            plan.build({"blocks": [block], "connections": [connection], "sources": [
                {"at": start["at"], "direction": port["direction"], "items": [w0, w1]}]})


class TestTargets:
    def test_targets_size_the_ports_for_the_order(self) -> None:
        block, port = block_and_port()
        alone = plan.build({"blocks": [block]})
        out = next(p for p in alone.blocks[0].ports if p["io"] == "out" and p["kind"] == "belt")
        product = next(i for lane in out["items"] for i in lane.split("+") if i)
        assert alone.blocks[0].ports[port["index"]]["planned_rate"] is None
        ordered = plan.build({"blocks": [block], "targets": [{"item": product, "per_second": 0.01}]})
        shown = ordered.blocks[0].ports[port["index"]]
        # The order asks for 0.01 of the product; the output port at full load makes out["rate"] of it.
        assert shown["planned_rate"] == pytest.approx(shown["rate"] * 0.01 / out["rate"])
        assert 0 < shown["planned_rate"] < shown["rate"]

    def test_a_plan_names_its_order_once(self) -> None:
        block, _ = block_and_port()
        with pytest.raises(plan.PlanError, match="names its order once"):
            plan.build({"blocks": [block], "request": "r.json", "targets": [{"item": "x", "per_second": 1}]})

    def test_bad_targets_are_refused(self) -> None:
        block, _ = block_and_port()
        with pytest.raises(plan.PlanError, match="targets"):
            plan.build({"blocks": [block], "targets": [{"item": "x"}]})
        with pytest.raises(plan.PlanError, match="targets is a list"):
            plan.build({"blocks": [block], "targets": {"item": "x"}})


# --------------------------------------------------------------------------
# what the game does
#
# Each case below is a layout that was built in the game on an empty surface,
# fed iron-plate on the left lane and copper-plate on the right lane of the
# source belt (2 items a second over both lanes), with every belt end at the
# output emptied and the items counted per lane. The test states what the
# game delivered; the tracer has to say the same.
# --------------------------------------------------------------------------

IRON, COPPER = "iron-plate", "copper-plate"
FAST = {"belt": "fast-transport-belt", "ug": "fast-underground-belt"}
BASIC = {"belt": "transport-belt", "ug": "underground-belt"}


def tier_belt(tier, x, y, d) -> dict:
    return {"name": tier["belt"], "position": [x, y], "direction": d}


def tier_underground(tier, x, y, io) -> dict:
    return {"name": tier["ug"], "position": [x, y], "direction": EAST, "io_type": io}


def trace_game_case(placed, source, out):
    inputs = [{"at": list(source), "items": [IRON, COPPER]}]
    result = built(placed, inputs)
    lane_map = traced(result, inputs)
    left, right = lane_map.at(out)
    assert not left.unknown and not right.unknown, "the game answered, so nothing may stay unknown"
    return items_at(lane_map, out), lane_map


class TestAgainstTheGame:
    @pytest.mark.parametrize("variant", ["feeder from the north", "feeder from the south"])
    def test_a_belt_pushing_into_an_entrance_gets_one_lane_under_the_hood(self, variant: str) -> None:
        """Game: a feeder on the north side of an east-facing entrance delivers only copper-plate,
        on the exit's left (north) lane; a feeder on the south side delivers only iron-plate, on
        the right (south) lane. The feeder's lane on the entrance's open back gets in."""
        north = variant == "feeder from the north"
        y0, d, step = (-4, SOUTH, 1) if north else (14, NORTH, -1)
        feeder = [tier_belt(BASIC, 5, y0 + i * step, d) for i in range(4)]
        row = 0 if north else 10
        placed = feeder + [tier_underground(BASIC, 5, row, "input"), tier_underground(BASIC, 8, row, "output"),
                           tier_belt(BASIC, 9, row, EAST), tier_belt(BASIC, 10, row, EAST),
                           {"name": "stone-wall", "position": [4, row]}]
        (left, right), _ = trace_game_case(placed, (5, y0), (10, row))
        assert (left, right) == (({COPPER}, set()) if north else (set(), {IRON}))

    @pytest.mark.parametrize("tier", [BASIC, FAST], ids=["basic", "fast"])
    @pytest.mark.parametrize("turn", [NORTH, SOUTH], ids=["left turn", "right turn"])
    def test_a_belt_fed_only_by_an_exit_from_the_side_is_a_curve(self, tier, turn: int) -> None:
        """Game: the belt right behind an underground exit, turned to either side with nothing
        behind it, is a curve: iron-plate stays on its left lane and copper-plate on its right."""
        step = -1 if turn == NORTH else 1
        placed = [tier_belt(tier, x, 0, EAST) for x in (-3, -2, -1)]
        placed += [tier_underground(tier, 0, 0, "input"), tier_underground(tier, 3, 0, "output")]
        placed += [tier_belt(tier, 4, i * step, turn) for i in range(4)]
        (left, right), lane_map = trace_game_case(placed, (-3, 0), (4, 3 * step))
        assert lane_map.nodes[(4, 0)].shape == "curve"
        assert (left, right) == ({IRON}, {COPPER})
        assert not lane_map.unchecked

    @pytest.mark.parametrize("turn", [NORTH, SOUTH], ids=["left turn", "right turn"])
    def test_a_belt_fed_only_by_a_splitter_output_from_the_side_is_a_curve(self, turn: int) -> None:
        """Game: the belt at one output of a splitter whose input is on one half only, turned to
        either side with nothing behind it and the other output empty, is a curve: iron-plate on
        its left lane, copper-plate on its right, everything coming out of that one output."""
        step = -1 if turn == NORTH else 1
        y = 20 if turn == NORTH else 30
        placed = [tier_belt(BASIC, x, y, EAST) for x in (-3, -2, -1)]
        out_y = y if turn == NORTH else y + 1
        placed += [tier_belt(BASIC, 1, out_y + i * step, turn) for i in range(4)]
        placed.append({"name": prototypes.belt_set()[2], "position": [0, y + 0.5], "direction": EAST})
        (left, right), lane_map = trace_game_case(placed, (-3, y), (1, out_y + 3 * step))
        assert (left, right) == ({IRON}, {COPPER})
        assert not lane_map.unchecked

    @pytest.mark.parametrize("tier,over,pairs", [(BASIC, 0, True), (BASIC, 1, False), (FAST, 0, True), (FAST, 1, False)],
                             ids=["basic at its reach", "basic one past", "fast at its reach", "fast one past"])
    def test_an_underground_pair_reaches_exactly_its_maximum_distance(self, tier, over: int, pairs: bool) -> None:
        """Game: a basic pair five tiles apart and a fast pair seven apart (their max_distance in
        that mod set) carry iron-plate on the left lane and copper-plate on the right; one tile
        further apart nothing arrives. The reach is read from the profile, since mods change it."""
        reach = entities.raw[tier_underground(tier, 0, 0, "input")["name"]]["max_distance"]
        gap = reach + over
        placed = [tier_belt(tier, x, 0, EAST) for x in (-3, -2, -1)]
        placed += [tier_underground(tier, 0, 0, "input"), tier_underground(tier, gap, 0, "output"),
                   tier_belt(tier, gap + 1, 0, EAST), tier_belt(tier, gap + 2, 0, EAST)]
        (left, right), _ = trace_game_case(placed, (-3, 0), (gap + 2, 0))
        assert (left, right) == (({IRON}, {COPPER}) if pairs else (set(), set()))

    @pytest.mark.parametrize("tier", [BASIC])
    @pytest.mark.parametrize("turn", [NORTH, SOUTH], ids=["left turn", "right turn"])
    def test_a_turn_after_one_straight_belt_behind_an_exit_keeps_the_lanes(self, tier, turn: int) -> None:
        """Game (basic tier only; the fast tier was not measured): an exit, one straight belt, then
        a turn to either side: iron-plate stays on the left lane and copper-plate on the right."""
        step = -1 if turn == NORTH else 1
        placed = [tier_belt(tier, x, 0, EAST) for x in (-3, -2, -1)]
        placed += [tier_underground(tier, 0, 0, "input"), tier_underground(tier, 3, 0, "output"),
                   tier_belt(tier, 4, 0, EAST)]
        placed += [tier_belt(tier, 5, i * step, turn) for i in range(4)]
        (left, right), _ = trace_game_case(placed, (-3, 0), (5, 3 * step))
        assert (left, right) == ({IRON}, {COPPER})
