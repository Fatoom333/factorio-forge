# Factorio 2.1: what changed for blueprints

Applies to a profile whose game version is 2.1 or newer (`factorio-forge
list-profiles` shows the save). A 2.0 profile has none of this.

## Circuits

Checked in the game (2.1.25), including a round trip of the blueprint through
draftsman: the game builds the same entities and wires from both.

- **Pipes and storage tanks connect to wires.** Setting:
  `control_behavior.circuit_mode_of_operation` -- on a pipe, 2 reads the whole
  pipeline segment; a tank reads its contents by default.
  `read_temperature: true` adds the temperature on `temperature_signal`
  (`signal-T` unless changed). Seen on the network: `water 50`,
  `signal-T 15`; `steam 500`, `signal-T 165`.
- **Which wire an entity listens to** is chosen per entity:
  `control_behavior.input_networks` / `output_networks`,
  `{"red": bool, "green": bool}`. Combinators keep the per-signal choice
  (`first_signal_networks` and the like).
- A circuit condition has no per-signal wire choice outside combinators.
- Draftsman leaves out settings that equal its defaults. Usually the game
  restores them; the exceptions are under "Draftsman gaps".

The rest of this section and "Building" are checked in the game (2.1.25)
unless marked **not checked**. Numbers are vanilla; read modded ones from the
profile.

### Boilers, heat exchangers, labs, land mines, heat pipes

- **Boiler:** enable/disable (`circuit_enabled`, `circuit_condition`; off stops
  steam) and `read_fuel`, which outputs the fuel including the item now
  burning. No fluid or temperature reading.
- **Heat exchanger:** enable/disable works. `read_fuel` gives nothing and is
  not saved in the blueprint.
- **Lab:**
  - `read_contents`: science packs inside.
  - `read_research_cost`: packs for **one research unit** of the current
    research (1 of each vanilla pack), not the total left; progress does not
    change it. Nothing without research.
  - `read_technology_level`: level of the current research on
    `technology_level_signal` (`signal-L`); nothing without research.
  - `set_research` with `conditions: [{condition, name, count}]`: the first
    passing condition in list order sets the research of the **whole force**,
    replacing a manual choice while it passes. When none passes, the research
    stays and manual additions queue behind it. `count` is saved; it had no
    visible effect on which infinite research was queued (below or above the
    current level).
  - `read_fuel` (burner labs): **not checked**.
- **Land mine:** enable/disable only, no output signals. Condition false: an
  enemy on it does not set it off. Condition **true detonates the armed mine
  by itself**, no enemy needed (2 ticks after the signal; a new mine with a
  true condition explodes as soon as it arms, 120 ticks). A wire without
  enable/disable leaves it an ordinary mine.
- **Heat pipe:** `read_temperature` (off by default) outputs on
  `temperature_signal` (`signal-T`).

### Radar `universe` mode

- `mode: 2` (1 is `surface`) **and** `universe_channel` (a signal). Without a
  channel nothing is carried.
- All universe radars with the same channel, on any surface including the
  sender's, share one network; red and green stay separate;
  `output_networks` limits which of them a radar puts out. Other channels are
  separate; `surface`-mode radars see none of it.
- Both ends need power.

### Space platform hub and cargo landing pad requests

- `set_requests: true`: positive item signals (with quality) become requests;
  the hub's are marked "import from any". Negative, fluid and virtual signals
  are ignored (hub).
- `read_contents` works together with it. If input and output use the same
  wires, the entity's own contents come back as requests, once per connected
  color (10 held, both colors: request 20). Separate them:
  `input_networks` red only, `output_networks` green only.
- Whether platforms and rockets then deliver: **not checked**.

### Selector combinator `Time` mode

- `operation: "time"` with `game_tick_signal`, `day_tick_signal`,
  `day_length_signal`. **An omitted signal is not output**; a string with only
  `operation` outputs nothing. Needs power.
- Game tick is one tick behind. Day tick counts from noon (daytime 0), is
  about `daytime * day length` (within one tick) and belongs to the
  combinator's surface; day length in ticks (Nauvis 25200, Vulcanus 5400).

### Draftsman gaps

- **Selector `Time`:** draftsman treats `signal-T` / `signal-D` / `signal-L`
  as defaults and leaves them out, so the game outputs nothing for them, also
  after merely re-encoding a game string. Use other signals, or add the keys to
  the exported JSON.
- **Platform hub:** `request_missing_construction_materials: true` is left out
  and the game imports that as **false**. Add it to the exported JSON.
- No attributes for `set_requests` / `read_contents` on the landing pad,
  `input_networks` / `output_networks` on boiler, lab, land mine and radar,
  or `read_fuel` on labs. Keys in an imported string are kept (with an
  "unrecognized keys" warning, seen on the pad and lab).
- Re-encoded strings gave the same settings in game for the boiler, lab, land
  mine, heat pipe, radar, landing pad, selector with other signals and
  mirrored inserter. The hub differed only through the lost flag.

## Building

- **Inserter onto a splitter:** the item goes to the splitter's input lines
  and is then split between both outputs. From the side it takes the far lane;
  from behind or from the front onto the left half of a north-facing splitter,
  the right lane.
- **Mirrored inserter:** blueprint key `mirror: true`; draftsman keeps it
  (`Inserter.mirror`). It matters when the drop belt runs along the inserter's
  axis: a plain inserter fills the belt's right lane, a mirrored one the left,
  whether the belt runs away or toward it (measured with the inserter dropping
  north). On a crossing belt both fill the far lane. Checked by flipping a placed inserter and by building strings; flipping
  a held blueprint by a player: **not checked**.
- **Quality capacity** (normal to legendary; the quality mod alone is enough):
  storage tank 25000 / 32500 / 40000 / 47500 / 62500; fluid wagon 50000 /
  65000 / 80000 / 95000 / 125000; cargo wagon slots 40 / 50 / 60 / 70 / 100;
  artillery wagon ammo slots unchanged.
- **Pumps and fluid wagons:** one pump between two parallel tracks (centers 4
  tiles apart) moves fluid wagon to wagon. On a north-south track an
  east-facing pump beside it unloads a wagon whose center is 3.5 tiles north to
  3 tiles south of the pump center (4 north and 3.5 south do not connect). A
  pump also unloads a wagon standing on a curved rail.
  Loading a wagon on a curve: **not checked**.
- **Filtered pipelines:** attaching an input-output port with a filter (boiler
  water) locks the whole pipeline, even an empty one, to that fluid until the
  entity is removed. A plain input port (chemical plant recipe input) does not
  lock it. Against a pipeline holding another fluid the boiler cannot be built
  by hand; created by script it stays unconnected.

## Recipes and data

- A recipe has a list `categories`; the singular `category` is gone, and
  several categories were merged or renamed (`hand-crafting` is new). Read
  them from the profile, never from memory of 2.0 names.
- `recycler` is a built-in mod of its own.
- Recipes that modded items recycle into can differ between the extracted data
  and the game when several recipes make the item.
