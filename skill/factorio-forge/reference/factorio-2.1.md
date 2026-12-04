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
- Draftsman leaves out settings that equal the game's default; that is not a
  loss.

From the game's changelog, **not checked in the game yet** -- confirm with
`/forge-circuit` or say it is unverified:

- boilers, heat exchangers, labs (contents, research cost, level, setting the
  research), land mines and heat pipes (temperature) connect to wires;
- radar has a `universe` mode carrying signals between surfaces;
- a space platform hub can set its requests from the circuit network;
- the selector combinator has a `Time` mode (tick, time of day, day length);
- a cargo landing pad can read contents and set requests at the same time.

## Building

From the changelog, not checked in the game yet:

- an inserter dropping onto a splitter always puts the item on the input lines;
- inserters can be flipped, so a mirrored blueprint keeps its drop lanes;
- storage tanks and cargo wagons hold more with quality;
- pumps reach fluid wagons from both ends, also on curved rails;
- a pipeline attached to a filtered port is locked to that fluid as a whole.

## Recipes and data

- A recipe has a list `categories`; the singular `category` is gone, and
  several categories were merged or renamed (`hand-crafting` is new). Read
  them from the profile, never from memory of 2.0 names.
- `recycler` is a built-in mod of its own.
- Recipes that modded items recycle into can differ between the extracted data
  and the game when several recipes make the item.
