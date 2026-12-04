# factorio-forge

Generate Factorio blueprints from a description — tailored to your own save, your
mod set and the way *you* build.

[Русская версия](README.ru.md)

The main way to use it is through [Claude Code](https://claude.com/claude-code):
the [skill](skill/factorio-forge/SKILL.md) in this repository tells Claude how
to turn your request into a plan, build it with these tools, read their checks
and hand you a blueprint. The tools are an ordinary command-line program and
work without Claude too.

## Status

Version 0.1.0, one developer, developed on Windows with Factorio 2.0; the test
suite, profiles and the in-game check also run on Linux with Factorio 2.1. Below is
what exists today, not a plan.

**Works and is covered by the test suite** (`python -m pytest`, about 440
tests):

- **Profiles from a save** — the save's mod set is read from the save file's
  header; each profile gets its own mod folder of hard-linked archives
  (copied when the profiles are on another drive, see
  [Where things are stored](#where-things-are-stored)); newer mod versions
  are used and recorded, older or missing ones are refused
  (`create-profile`, `activate-profile`, `list-profiles`,
  [docs/profiles.md](docs/profiles.md)).
- **Game data extraction** through
  [a fork of factorio-draftsman](https://github.com/Fatoom333/factorio-draftsman/tree/main-forge),
  which runs the game's own Lua data stage over the profile's mods. The
  extraction needs the installed game, so the automatic tests do not run it;
  it has been used on a Krastorio 2 save and on a Space Age save with 42 mods.
- **Render** — a blueprint string drawn as one self-contained HTML page
  (`render`), or printed as a text tile map with a legend (`map`)
  ([docs/rendering.md](docs/rendering.md)).
- **Check** — what looks wrong in a blueprint, without changing it (`check`,
  [docs/checking.md](docs/checking.md)). Underground pairing is held against
  144 underground entities whose partners were recorded in a running game.
- **Request review** — the player's words turned into prototype names (slang,
  the names this mod set shows, the base game's names), locked items and
  tiers reported, and the questions only the player can answer listed
  (`find`, `review`, [docs/request.md](docs/request.md)).
- **Bill of materials** — machines per recipe for a target rate, with
  researched productivity applied (printed by `review`). Machines are the
  fastest the player can build, or without an export the most basic, with
  the faster ones asked about; a machine that needs fuel or heat is flagged.
- **Row layout** — rows of machines with their belts, inserters, poles and
  pipes, how many machines a row can keep running, mirrored, repeated and
  rotated blocks (`options`, `build`, [docs/layout.md](docs/layout.md)). Every
  recipe shape in a Krastorio 2 profile (63 shapes) was built this way.
- **Routing between block ports** — belts and pipes from one block's port to
  another's, with underground belts and pipe-to-ground, obeying the game's
  rules (no side-loading, no pipe touching another fluid, no underground
  stealing another pair) ([docs/layout.md](docs/layout.md)). One source can
  feed several destinations through splitters, a second item can be merged
  onto one lane of a route, and two sources can be joined a lane each.
- **Lane tracking** — every belt of a build, routed or placed by hand, is
  followed lane by lane: each input port says what arrives, and an
  ingredient that never arrives, an item nothing takes, or two items sharing
  a lane are reported ([docs/checking.md](docs/checking.md)). With the
  request named in the plan, ports show the planned rates next to full load.
- **Companion mod export** — what only the running game knows (research,
  bonuses, startup settings) is read from the
  [companion mod](#the-companion-mod)'s export, and used only when its mod set
  matches the profile.
- **Building style** measured from your own reference blueprints
  (`measure-style`, `show-style`).

**Checked in the game (lane rules):** an underground pair at exactly its
reach connects and one tile more does not (basic and fast tiers); the hood
rule (`lanes.hood_passes`) holds; a belt fed from one side only by an
underground exit or a splitter output is a curve and keeps both lanes, so the
router may turn right behind an exit ([docs/layout.md](docs/layout.md),
"Lanes"); the K2 tanks hold their prototype volume.

**Works, but not yet confirmed in the game:**

- A routed pipe-to-ground pair at *exactly* its maximum reach (belts were
  checked, pipes were not).
- Side-loading onto an underground *exit*: the lane tracker reports it as not
  tracked.
- A fast-tier turn after one straight belt behind an exit (the turn right
  behind the exit and the basic-tier turn after one straight belt were
  checked).

**Does not exist:**

- Balancers, splitters with a priority or filter, and swapping the lanes of a
  belt already laid. These are placed by hand in the plan, and the same
  checks -- the lane tracker included -- run over them.
- Map terrain: water, cliffs, ore and an existing base are not obstacles
  unless you reserve those tiles yourself.
- Trains: no stations, rails or train blocks.
- Generators for whole blocks (a complete smelting column, a science block).
  The tools build rows and route between them; Claude or you decide the
  blocks.
- Modules and beacons as entities: a speed bonus only changes the numbers.

## What it is

Most blueprint tools give you a generic, correct-in-a-vacuum design. This one aims
to give you a blueprint that drops straight into *your* base: the same city-block
grid, the same rail spacing, the same belt tier, the same train length, using the
recipes that actually exist in your modpack.

It does that by building a **profile** for each of your saves — the mod set, the
game data as that mod set resolves it, and a building style measured from
blueprints you already use — and generating inside that profile's conventions.

## How it works

- **The mod set of a save** is read from the header of the save file itself, with
  no need to launch the game. Nothing beyond that header is parsed: the rest is
  Factorio's internal format and not worth fighting.
- **Blueprint strings, entity data and collision boxes** come from
  [`factorio-draftsman`](https://github.com/redruin1/factorio-draftsman), which
  runs Factorio's real Lua data lifecycle over your installed mods. Mod
  interactions are resolved by the game's own rules rather than guessed.
- **Your base and its research state** come from a small companion mod that
  exports them from inside the game, where the game itself acts as the parser.
- **Your building style** is measured from reference blueprints rather than
  asked for in a questionnaire, and kept with the profile.
- **Your preferences and corrections** accumulate in the profile's `notes/`
  folder (one file per topic; a lone `notes.md` also works), in your own words.
  `factorio-forge notes` prints an index built from them, one line per file or
  section with the items it mentions; `factorio-forge notes <topic or item>`
  prints the matching notes ("красная схема" finds the ones about
  `advanced-circuit`). The index is rebuilt only when a note changes.

## Requirements

- Factorio 2.0 or 2.1 installed (any mod set, Space Age optional)
- Python 3.10 or newer (tested with 3.12). On Windows, install it from
  [python.org](https://www.python.org/downloads/windows/), which also installs
  the `py` launcher used below.
- Git: `pip` fetches the draftsman fork from GitHub
- [Claude Code](https://claude.com/claude-code), to use the skill (optional)

## Setup

The checkout can live in any folder; the skill and the commands only need its
path.

**Windows (PowerShell):**

```powershell
git clone https://github.com/Fatoom333/factorio-forge
cd factorio-forge
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\factorio-forge.exe paths
```

`py -3` takes the newest Python 3 installed, which has to be 3.10 or newer.
`py -0p` lists the installed versions and where they are; to use a particular
one, name it: `py -3.11 -m venv .venv`.

The commands call the environment's programs by path, so nothing needs
activating. To type plain `factorio-forge` instead, activate it with
`.\.venv\Scripts\Activate.ps1`; if PowerShell refuses to run scripts, allow
them for your user once with
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

**Linux and macOS:**

```bash
git clone https://github.com/Fatoom333/factorio-forge
cd factorio-forge
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[dev]"
.venv/bin/factorio-forge paths
```

`python3 --version` has to say 3.10 or newer. If it is older, name a newer
one that is installed: `python3.12 -m venv .venv`.

> **Note.** This installs `factorio-draftsman` from
> [a fork](https://github.com/Fatoom333/factorio-draftsman/tree/main-forge)
> rather than from PyPI. No released version can extract game data for the mod
> sets this project targets; the fork is upstream `main` plus three fixes
> reported upstream and the extraction of resources, asteroid chunks and
> surfaces. See [docs/draftsman-notes.md](docs/draftsman-notes.md) and
> [FORK.md](https://github.com/Fatoom333/factorio-draftsman/blob/main-forge/FORK.md).

`paths` shows where the game, its saves and its mods were found. Every path is
detected automatically, primarily by reading the paths Factorio itself recorded
in its last log — which works for Steam libraries on any drive, standalone
installs and all three platforms. Nothing needs configuring unless detection
fails. If it finds no game, start Factorio once so it writes that log, or
set `FACTORIO_PATH` (see [Where things are stored](#where-things-are-stored)).

Next to each path it found on its own, `paths` says where the path came from:
an environment variable, the config file, the platform's default location, or
the game's log, with that log's date. If there are two game data folders (one
left over from an earlier install, or the game's data kept on another drive than
the Windows profile), the one whose log is newest is picked, because that is
where the game ran last; on Windows the same AppData path on the drive where the game is installed is
also checked (no list of drive letters), and a folder anywhere else is used only
if the game's log names it, otherwise set `FACTORIO_USER_DIR`. `paths` shows the
age of a log older than 30 days and warns when the chosen folder's log is that
old or another folder has a newer one; set `FACTORIO_USER_DIR` to the right folder. When the
log in the chosen folder says the game now writes somewhere else, `paths` says
that too.

If a command says that the active profile is missing, the marker that names it
is kept with draftsman's data in the Python environment, not with the profiles,
so an environment copied from another machine can name a profile this machine
does not have. The message lists where profiles are looked for, which exist, and
the `create-profile` or `activate-profile` command to run.

`render` and `check` work right away against the base game's data bundled with
draftsman. For anything modded, make a profile from your save and activate it
(below, shown as plain `factorio-forge`; on Windows without activation that is
`.\.venv\Scripts\factorio-forge.exe`):

```powershell
factorio-forge create-profile "My save"
factorio-forge activate-profile my-save
```

`create-profile` takes a save's name as the game lists it, or a path to the
`.zip`, and prints the profile's name and the `activate-profile` line to run.
It names every mod it could not simply link, and why: a repacked one had macOS
junk (a `__MACOSX` folder) in its archive, copied ones sit on another drive.
Every mod the save uses must be in the game's mod folder. Activating a profile
replaces the game data of the draftsman installed in this environment; see
[docs/profiles.md](docs/profiles.md).

## The Claude skill

The skill is the folder [skill/factorio-forge/](skill/factorio-forge/) (`SKILL.md` plus `reference/`).
Claude Code reads personal skills from `~/.claude/skills/` (on Windows
`%USERPROFILE%\.claude\skills\`). Link the skill folder there, so a `git pull`
updates it, or copy it.

**Windows (PowerShell), from the `factorio-forge` folder:**

```powershell
New-Item -ItemType Directory -Force "$env:USERPROFILE\.claude\skills" | Out-Null
New-Item -ItemType Junction -Path "$env:USERPROFILE\.claude\skills\factorio-forge" -Target "$PWD\skill\factorio-forge"
```

A junction needs no administrator rights. To copy instead:
`Copy-Item -Recurse skill\factorio-forge "$env:USERPROFILE\.claude\skills\"`.

**Linux and macOS, from the `factorio-forge` folder:**

```bash
mkdir -p ~/.claude/skills
ln -s "$PWD/skill/factorio-forge" ~/.claude/skills/factorio-forge
```

To copy instead: `cp -r skill/factorio-forge ~/.claude/skills/`.

Claude opens the files in `reference/` only when a topic comes up, so link
or copy the whole folder, not `SKILL.md` alone.

The skill runs the tools with this checkout's Python
(`.venv\Scripts\python.exe -m factorio_forge.cli` on Windows,
`.venv/bin/python -m factorio_forge.cli` elsewhere), so Claude has to know
where the checkout is. Start Claude Code in the `factorio-forge` folder, or
tell it the folder's path in the conversation; with the skill linked rather
than copied, Claude can also find the checkout by following the link. Then
ask for a blueprint in your own words, for example "a block making 2
batteries a second for my Krastorio save". The skill keeps each design's
files (request, plan, built blueprint) in `work/<design>/` inside the
checkout; `work/` is ignored by git.

## The companion mod

What only the running game knows — what you have researched, the bonuses it
gave you, the exact startup settings — is exported by a small mod,
[factorio-forge-companion](https://github.com/Fatoom333/factorio-forge-companion).
It is **not on the Factorio mod portal yet**: download the `.zip` from its
[releases](https://github.com/Fatoom333/factorio-forge-companion/releases),
put it into the mod folder that `factorio-forge paths` shows as `mods_dir`,
and enable it in the game. The tools read the research export
from version 0.7.0 on.

To see which version you have, look at the game's Mods menu, or for the
`factorio-forge-companion_<version>.zip` with the highest version in the mod
folder: when there are several, the game loads the highest, so older zips can
stay.

In the save, type `/forge-export` in the console or press Export in the mod's
window. Without the export the tools still work, but ask about tiers instead of
knowing them and treat inserter hands as 1.

The export can be made before or after `create-profile`. It is a single file
that every export replaces, and the tools read research and bonuses from it
each time they run, as long as its mod set is exactly the active profile's;
after exporting from another save, export again from this one. When they
differ, `available` and `review` say how (mods only in the export, only in the
profile, other versions), which export it was (tick, play time, when the file
was written) and what to do. Only the
startup settings are taken once, by `create-profile`: from a matching export
if there is one, otherwise from the game's current `mod-settings.dat`, which is
the same unless you have changed startup settings since playing that save.
`create-profile` says which it used; to switch to the export, export and run it
again with `--force` (notes and reference blueprints stay).

## Drawing a blueprint

Anything that is already a blueprint string can be looked at:

```bash
factorio-forge render "0eNqlk...=" -o layout.html
```

Entities are drawn at their real footprint, coloured by family and marked with
their direction; hovering shows recipes, priorities and the rest. The page is a
single self-contained file with nothing to fetch. See
[docs/rendering.md](docs/rendering.md).

For a quick look without a browser, `factorio-forge map "0eNqlk...="` prints
the blueprint one character per tile, with coordinates and a legend.

## Checking a blueprint

```bash
factorio-forge check "0eNqlk...="
```

Reports what looks wrong — an underground belt with no other end, an inserter
reaching nothing, filters set on an inserter with filtering switched off —
without changing anything. Add `--check` to `render` to see the findings marked
on the drawing. Both also take a file containing the string. See
[docs/checking.md](docs/checking.md).

## Documentation

- [Profiles](docs/profiles.md) — what a profile is, how mod sets are resolved,
  and why extraction happens once
- [The request](docs/request.md) — step 1: what is asked for, and what the game
  knows
- [Layout](docs/layout.md) — from a decision to a checked blueprint
- [Rendering](docs/rendering.md) — how a blueprint is drawn, and what is
  deliberately left out
- [Checking](docs/checking.md) — what is reported, why nothing is corrected,
  and how false alarms are kept down
- [Notes on factorio-draftsman](docs/draftsman-notes.md) — what we rely on, what
  was verified by hand, and why the dependency points at a fork

## Where things are stored

Code lives in the repository. Your data does not.

| What | Where |
| --- | --- |
| Profiles, extracted game data, local config | `%APPDATA%\factorio-forge\` (Windows) |
| | `~/.local/share/factorio-forge/` (Linux) |
| | `~/Library/Application Support/factorio-forge/` (macOS) |

Override the location with the `FACTORIO_FORGE_HOME` environment variable. The
game's own location can be overridden with `FACTORIO_PATH` and `FACTORIO_USER_DIR`,
though it is normally detected.

A profile's mod archives are hard links to the ones in the game's mod folder
(`mods_dir` in `paths`) and take no space. A hard link cannot cross drives,
though: when the profiles and the mod folder are on different drives, the
archives are copied, and one profile can take hundreds of megabytes (230 MB
for a Space Age save with 42 mods); `create-profile` reports how much it
copied. To keep hard links, point `FACTORIO_FORGE_HOME` at a folder on the mod
folder's drive before creating profiles, on Windows for example
`setx FACTORIO_FORGE_HOME "D:\factorio-forge"`, then open a new terminal (and
restart Claude Code, so the skill sees it too). Profiles made before stay in
the old folder; create them again.

Extracted game data is generated on your machine and never committed: it depends
on your game version and mod set, and it is not ours to redistribute.

## Licence

MIT for this project's own code. Factorio is a trademark of Wube Software; this
is an unofficial community tool and ships no game assets or game data.
