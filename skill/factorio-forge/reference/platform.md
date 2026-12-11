# Space platforms

Read when: the design stands on a space platform, or the player asks for a
ship, asteroid collection or thrusters. Numbers are vanilla Space Age 2.1; read
modded ones from the profile. Statements are checked in the game (2.1.25) or
read from its prototypes unless marked otherwise.

## What forge does and does not do

- With `"surface": "space-platform"` in the request, `review` keeps only the
  recipes, machines and tiers whose surface conditions hold there and counts
  asteroid chunks as free.
- Every entity of a `build`/`chain`/`edit` plan with that surface, hand-placed
  ones included, is tested too: one that cannot stand there is an error
  (`surface-conditions`) with the property and the range it needs; so is a
  lightning rod or collector, which needs a surface with lightning. For a bare
  string: `check <string> --surface space-platform`.
- It does not lay platform foundation, does not check the floor rules below,
  and does not place or size collectors, thrusters, turrets, solar panels or
  cargo bays. The layout of a platform is yours, tile by tile where needed.
- `deliver` places on a flat test surface with Nauvis-like properties: it
  refuses crushers, collectors, thrusters and the hub there, and says nothing
  about platform floor. Check a platform design on a platform in a copy of the
  save.

## What can stand there

- Not allowed: chests of any kind, burner devices (stone and steel furnace,
  burner inserter, boiler), roboports, rails. Store items in the hub (cargo
  bays add slots) or on belts.
  A blueprint pasted on a platform leaves such entities out without a word and
  places the rest.
- Allowed: crusher and asteroid collector (platform only), electric furnace,
  assembling machines, chemical plant, foundry, lab, turrets, accumulators,
  tanks, beacons. Recipes have conditions of their own (the foundry recipe, for
  one, is not craftable there): the review applies them.
- Hub 59 slots, each cargo bay +20, more with quality. A bay counts only when
  connected to the hub, though the game lets it be placed apart.
- The hub cannot be deconstructed. A blueprint that contains the hub must use
  the **same quality** as the platform's hub, or its wires and settings are
  silently lost on pasting.

## Floor rules

- **Asteroid collector** (3x3, facing north): the two rear rows on foundation,
  the front row and 3 more rows ahead empty space. It hangs over the edge.
  Reach: radius 7.5, centred 5 tiles ahead.
- **Thruster** (4x5): cannot be rotated or mirrored, always exhausts south. It
  stands on foundation, and the strip as wide as itself must be empty for 88
  tiles behind it.
- Foundation that would close a ring around empty space is not built from
  ghosts: the last tile stays a ghost. Fill enclosed holes, or leave them open
  to the outside.

## Thrust, weight and speed

- Weight is foundation (200 per tile) plus the hub (40 000). Speed depends on
  fuel and oxidizer flow and on weight; platform width does not matter.
- A thruster takes 6-120 units/s of each fluid; effectivity falls from 1 to
  0.51 towards full flow. More thrusters on the same flow give slightly more
  speed for more weight.
- Chemical plant, per 2 s at speed 1: 10 water + 2 carbon -> 75 fuel;
  10 water + 2 iron ore -> 75 oxidizer. Water: 1 ice -> 20.
- Pipe connections: fuel on the west side at the front row and the east side at
  the third row; oxidizer the other way round.
- Speed limiter: hub `read_speed` (signal V, km/s) wired to a pump on the fuel
  line, enabled while `V < limit`.

## Asteroids, chunks, defence

- Chunk crushing (2 s): 20 iron ore, 10 carbon or 5 ice, and the chunk comes
  back with 30 % chance.
- In flight, collectors at the nose catch nearly everything; mid-hull and rear
  ones almost nothing (chunks hit the foundation first). Side collectors beside
  the nose add to the front row. Put crushing near the nose, with room to
  store ore, ice and carbon.
- Chunks stack to 1 and can flood the hub. Filter collectors by circuit on
  hub contents **plus** what is already on the belts.
- Between the inner planets expect medium asteroids, on routes to Aquilo also
  big, beyond it big and huge. Orbits of Vulcanus, Gleba and Fulgora have
  medium ones, Aquilo's orbit has big ones: a parked platform needs turrets too.
- Gun turrets handle small and medium. Big and huge have a flat physical
  resistance of 2000-3000: gun ammo is no use, plan rocket turrets or better.
- Ammunition decides survival: count magazines per trip, buffer them (hub or a
  long belt), and slow down when the buffer drops -- faster flight uses them
  faster. A single long belt from the nose is a single point of failure.

## Power

Solar output in space, percent of nominal: Vulcanus 600, Nauvis 300, Gleba
200, Fulgora 120, Aquilo 60. Size panels for the worst place on the route.

## Hub requests

- A request section pasted from a blueprint arrives **switched off**, whatever
  the string says. Tell the player to enable it.
- To send surplus to the planet: a request with minimum 0 and a **maximum**
  (0 sends everything down to the landing pad). A minimum alone keeps the
  surplus aboard. Too low a maximum on an input throws it away before the
  machines take it.
- Setting requests from circuits: factorio-2.1.md.
