# Planet conditions

Read when: the design is for a planet other than Nauvis, or something freezes,
spoils or cannot be built there. Platforms: platform.md. Numbers are vanilla
Space Age 2.1; read modded ones from the profile.

## What forge does and does not do

Set `surface` in the request. `review` then drops recipes, machines and tiers
whose surface conditions fail there, counts only what that surface offers as
free, and says when a machine burns fuel or freezes. Every entity of the built
plan is tested the same way (`surface-conditions`; for a bare string,
`check <string> --surface <name>`). Rows still lay machines,
inserters, belts, pipes and poles only: **no heat pipes, no floor tiles
(concrete, ice platform, foundation), no lightning rods, no solar field**, and
nothing is checked for spoiling or freezing. `deliver` tests on a Nauvis-like
flat surface, so it confirms none of the below.

| | solar, % | notes |
|---|---|---|
| Nauvis | 100 | the default |
| Vulcanus | 400 | no water to pump; lava, calcite, sulfuric acid geysers |
| Gleba | 50 | spoilage, farming, biochambers |
| Fulgora | 20 | lightning; scrap on islands in heavy oil |
| Aquilo | 1 | everything freezes; ammoniacal ocean |

Some recipes and buildings work on one planet only (foundry, big mining drill
and turbo belt recipes on Vulcanus, and so on). Do not recite the list: the
review applies it.

## Aquilo: floor

- Belts, pipes, inserters, machines and heat pipes **cannot be built on bare
  ice** (`ice-rough`, `ice-smooth`) **or on ice platform**: they need concrete
  or stone path on top. Natural snow takes them as it is.
- Ice platform goes on the ammoniacal ocean and brash ice. Poles, chests and
  solar panels stand on bare ice platform.
- So a block there comes with a floor: tell the player how much concrete, or
  add the tiles to the blueprint by hand.

## Aquilo: heat

- A heat consumer freezes unless a heat source **above 30 degrees** touches it:
  1 tile around its footprint, diagonals included. One free tile between them
  is too far.
- Frozen without heat: belts, underground belts, splitters, inserters, pipes,
  pipes to ground, pumps, tanks, machines, furnaces, labs, drills, combinators,
  beacons, radars, roboports, gun, laser and rocket turrets.
- Not affected: poles, solar panels, accumulators, chests, lamps, constant
  combinators, walls, heat pipes, boilers and heat exchangers.
- Heat drawn: belt 10 kW, inserter 30-50 kW, underground belt end 50-200 kW,
  pipe 1 kW, pipe to ground 150 kW, machine 100-300 kW. Surface belts are far
  cheaper than undergrounds: dive only where something is in the way.
- Layout that works: a pair of belts between two heat pipe lines, and one tile
  between pairs for the shared heat pipe. An underground pair needs heat at
  both ends. Every heat pipe piece must connect to the heated network; where a
  rail or building cuts it, bring a branch round (a belt may dive under it).
- A heating tower works there (burns fuel at 250 %). A new long network takes
  minutes to warm up: do not judge it in the first seconds.

## Other planets

- **Vulcanus:** water comes from steam (acid neutralisation) condensed. Lava is
  a pumped raw material; building over it needs foundation.
- **Gleba:** items spoil -- fruit in an hour, nutrients in 5 minutes, jelly and
  mash in minutes. Keep belts short and moving, never dead-end them without a
  way to remove spoilage. Biochambers burn nutrients, which rows do not feed.
  Bacteria turn into ore after 60 s.
- **Fulgora:** lightning needs rods or collectors over the base; accumulators
  carry the night. Not checked: rod coverage and damage. Building over the
  oil ocean takes foundation.
