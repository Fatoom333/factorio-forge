"""Command line entry point for factorio-forge."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__, paths


def _plural(count: int, one: str, many: str) -> str:
    return f"{count} {one if count == 1 else many}"


def _cmd_paths(_: argparse.Namespace) -> int:
    return paths.main()


def _cmd_init(_: argparse.Namespace) -> int:
    home = paths.ensure_layout()
    print(f"forge home ready: {home}")

    install = paths.factorio_install_dir()
    user_dir = paths.factorio_user_dir()
    if install is None or user_dir is None:
        print(
            "Factorio was not found automatically. Set the FACTORIO_PATH and/or "
            "FACTORIO_USER_DIR environment variables, then run this again.",
            file=sys.stderr,
        )
        return 1

    # Remember what detection found, so later runs do not repeat the search.
    config = paths.load_config()
    config["factorio_install_dir"] = str(install)
    config["factorio_user_dir"] = str(user_dir)
    version = paths.factorio_version()
    if version:
        config["factorio_version"] = version
    saved = paths.save_config(config)

    print(f"Factorio {version or '(unknown version)'} at {install}")
    print(f"config written: {saved}")
    return 0


def _resolve_save_path(raw: str) -> Path | None:
    """A save file from a path, or by name from the game's own save folder."""
    from . import save as save_module

    candidate = Path(raw)
    if candidate.is_file():
        return candidate

    for path in save_module.list_saves(include_autosaves=True):
        if path.stem.lower() == raw.lower():
            return path
    return None


def _cmd_create_profile(args: argparse.Namespace) -> int:
    from . import save as save_module
    from .profile import Profile, ProfileError

    save_path = _resolve_save_path(args.save)
    if save_path is None:
        print(f"no save named {args.save!r} was found.", file=sys.stderr)
        available = save_module.list_saves()
        if available:
            shown, rest = available[:15], available[15:]
            print("saves in the game's save folder (newest first):", file=sys.stderr)
            for path in shown:
                print(f"  {path.stem}", file=sys.stderr)
            if rest:
                print(f"  ... and {len(rest)} more", file=sys.stderr)
        return 1

    try:
        info = save_module.read_save_info(save_path)
    except save_module.SaveFormatError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    try:
        profile = Profile.from_save(info, name=args.name)
    except ProfileError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    if profile.name in Profile.list_all() and not args.force:
        print(
            f"a profile named {profile.name!r} already exists; pass --force to replace it",
            file=sys.stderr,
        )
        return 1

    profile.write()
    print(
        f"profile {profile.name!r} created from {info.name} "
        f"(Factorio {info.game_version_string}, {_plural(len(info.mods), 'mod', 'mods')})"
    )

    report = profile.prepare_mods(force=args.force)
    print(f"mods: {report.summary()}")
    for line in report.details():
        print(f"  {line}")
    if profile.mod_settings_source == "environment":
        print("startup settings: from the companion mod's export, which matches this mod set")
    else:
        print(
            "startup settings: the game's current mod-settings.dat "
            "(no /forge-export with exactly this mod set yet)"
        )
    if not report.ok:
        for mod in report.missing:
            print(f"  missing: {mod}", file=sys.stderr)
        for sub in report.outdated:
            print(f"  too old: {sub}", file=sys.stderr)
        print("cannot extract data until every mod is available.", file=sys.stderr)
        return 1

    result = profile.extract_data()
    if result.returncode != 0:
        print("data extraction failed:", file=sys.stderr)
        print(result.stderr[-2000:], file=sys.stderr)
        return 1

    counts = (profile.data_fingerprint or {}).get("counts", {})
    if counts:
        print("data extracted: " + ", ".join(f"{v} {k}" for k, v in sorted(counts.items())))
    print(f"ready — activate with: factorio-forge activate-profile {profile.name}")
    return 0


def _cmd_activate_profile(args: argparse.Namespace) -> int:
    from .profile import Profile, ProfileError

    try:
        profile = Profile.load(args.profile)
    except ProfileError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    try:
        profile.activate()
    except ProfileError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    print(f"profile {profile.name!r} is now active")
    return 0


def _cmd_notes(args: argparse.Namespace) -> int:
    import difflib

    from . import notes as notes_module
    from . import profile as profile_module
    from .profile import Profile, ProfileError

    words = list(args.topic or [])
    name = None
    if words:
        # the profile folder name as written, or as the profile loader would
        # normalise it (case does not matter)
        known = {p.casefold(): p for p in Profile.list_all()}
        for candidate in (words[0], profile_module.slugify(words[0])):
            if candidate.casefold() in known:
                name = known[candidate.casefold()]
                words.pop(0)
                break
    topic = " ".join(words).strip()
    name = name or Profile.active_profile_name()
    if not name:
        print("no active profile — name one, or activate it first", file=sys.stderr)
        return 1
    try:
        profile = Profile.load(name)
    except ProfileError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    if profile.is_active():
        digest = (profile.data_fingerprint or {}).get("digest", "")
        entries, _ = notes_module.load_index(profile.directory, salt=f"{profile.name}|{digest}")
    else:
        # the item lookup reads the active profile's data: do not cache what it gives here
        entries, _ = notes_module.load_index(profile.directory, use_cache=False)
        print(
            f"note: {profile.name} is not the active profile; items are matched against "
            f"{Profile.active_profile_name() or 'no'} data, so the index is not cached",
            file=sys.stderr,
        )
    if topic:
        found = notes_module.lookup(profile.directory, entries, topic)
        if not found:
            first = args.topic[0] if args.topic else ""
            if args.topic and len(args.topic) == len(words) and difflib.get_close_matches(
                first.casefold(), [p.casefold() for p in Profile.list_all()], n=1, cutoff=0.7
            ):
                # looks like a mistyped profile name rather than a topic
                print(Profile.missing_message(first), file=sys.stderr)
            print(f"no note matches {topic!r}; the index has:", file=sys.stderr)
            print(notes_module.format_index(entries), file=sys.stderr)
            return 1
        for entry, text in found:
            print(f"==== {entry.file}" + (f"#{entry.heading}" if entry.heading else "") + " ====")
            print(text.rstrip())
            print()
        return 0

    print(f"profile:   {profile.directory}")
    if profile.notes_dir.is_dir():
        print(f"notes:     {profile.notes_dir} (topic files)")
    if profile.notes_path.exists() or not profile.notes_dir.is_dir():
        print(f"notes:     {profile.notes_path}" + ("" if profile.notes_path.exists() else " (missing)"))
    reference = profile.directory / "reference"
    if reference.is_dir():
        files = sorted(p.name for p in reference.iterdir() if p.is_file())
        print(f"reference: {reference}" + (f" ({len(files)} files)" if files else " (empty)"))
    print()
    print(notes_module.format_index(entries) or "(no notes yet)")
    for missing in notes_module.unindexed(profile.directory, entries):
        print(f"warning: {missing} has no index line", file=sys.stderr)
    return 0


def _cmd_list_profiles(_: argparse.Namespace) -> int:
    from .profile import Profile

    names = Profile.list_all()
    if not names:
        marked = Profile.active_profile_name()
        print(f"no profiles in {paths.profiles_root()} yet — create one with "
              f"`factorio-forge create-profile \"<save>\" --name <name>`")
        if marked:
            print(
                f"(draftsman's data in this Python environment is marked as loaded for "
                f"{marked!r}, a profile this machine does not have)"
            )
        return 0

    active = Profile.active_profile_name()
    for name in names:
        profile = Profile.load(name)
        marker = "*" if name == active else " "
        extracted = "data extracted" if profile.has_extracted_data else "no data extracted"
        styled = "style measured" if profile.has_measured_style else "style not measured"
        source = f" (from {profile.source_save})" if profile.source_save else ""
        print(f"{marker} {name}{source} — {extracted}, {styled}")
    return 0


def _load_blueprint(args: argparse.Namespace):
    """Read a blueprint from a string or a file, explaining any refusal.

    Returns the blueprint, or None once it has said why it could not. Shared by
    every command that takes a blueprint, so they all fail the same way.
    """
    from draftsman.blueprintable import (
        Blueprint,
        BlueprintBook,
        get_blueprintable_from_string,
    )

    source = args.blueprint
    # A blueprint string starts with its version byte; anything else is a path.
    candidate = Path(source)
    if not source.startswith("0") and candidate.is_file():
        source = candidate.read_text(encoding="utf-8-sig").strip()

    try:
        # Parse generically: a book or a planner should be recognised and
        # explained, not reported as a broken blueprint.
        blueprint = get_blueprintable_from_string(source)
    except Exception as exc:
        # The underlying error is about base64 and zlib, which says nothing
        # about what the user did wrong.
        print("That is not a blueprint string.", file=sys.stderr)
        if not source.startswith("0"):
            print(
                "  A blueprint string begins with '0'. If you meant a file, the path "
                f"{args.blueprint!r} does not exist.",
                file=sys.stderr,
            )
        else:
            print(
                "  It begins correctly but does not decode, so it is probably "
                "truncated — copying from a chat window often cuts the end off.",
                file=sys.stderr,
            )
        print(
            "  Export it again from the game with the blueprint's export button.",
            file=sys.stderr,
        )
        print(f"  (underlying error: {exc})", file=sys.stderr)
        return None

    if isinstance(blueprint, BlueprintBook):
        contents = list(blueprint.blueprints)
        if getattr(args, "index", None) is None:
            print(
                f"That is a blueprint book holding {len(contents)} entries. "
                "Choose one with --index:",
                file=sys.stderr,
            )
            for i, item in enumerate(contents):
                label = getattr(item, "label", None) or "(unlabelled)"
                count = len(getattr(item, "entities", []))
                kind = type(item).__name__
                print(
                    f"  --index {i}   {label}  [{kind}, {_plural(count, 'entity', 'entities')}]",
                    file=sys.stderr,
                )
            return None
        if not 0 <= args.index < len(contents):
            print(
                f"The book has {len(contents)} entries, numbered 0 to {len(contents) - 1}.",
                file=sys.stderr,
            )
            return None
        blueprint = contents[args.index]

    if not isinstance(blueprint, Blueprint):
        print(
            f"A {type(blueprint).__name__} has no entities — it is a list of settings "
            "rather than a layout.",
            file=sys.stderr,
        )
        return None

    return blueprint


def _cmd_render(args: argparse.Namespace) -> int:
    from . import render

    blueprint = _load_blueprint(args)
    if blueprint is None:
        return 1

    findings = []
    if args.check:
        from . import inspection

        findings = inspection.inspect(blueprint).findings

    output = Path(args.output) if args.output else Path("blueprint.html")
    written = render.write_html(blueprint, output, title=args.title, findings=findings)
    if findings:
        print(f"{_plural(len(findings), 'finding', 'findings')} marked on the drawing")
    bounds = render.measure(blueprint.entities, blueprint.tiles)
    print(f"{_plural(len(blueprint.entities), 'entity', 'entities')}, {bounds}")
    print(f"written: {written.resolve()}")
    return 0


def _cmd_map(args: argparse.Namespace) -> int:
    from . import textmap

    blueprint = _load_blueprint(args)
    if blueprint is None:
        return 1
    print(textmap.text_map(blueprint))
    return 0


def _cmd_check(args: argparse.Namespace) -> int:
    from . import inspection

    blueprint = _load_blueprint(args)
    if blueprint is None:
        return 1

    from . import report as presenting
    from . import surface

    if args.surface and not surface.exists(args.surface):
        print(f"{args.surface!r} is not a surface in the active data; it has {', '.join(surface.names()) or 'none'}",
              file=sys.stderr)
        return 1

    found = inspection.inspect(blueprint, args.surface)
    shown = presenting.from_inspection(found)
    hidden = 0
    if not args.all:
        kept = [f for f in shown.facts if f.kind == "count"]
        hidden = len(shown.facts) - len(kept)
        shown.facts = kept
    for line in presenting.format_lines(shown):
        print(line)
    if hidden:
        print(f"  ({_plural(hidden, 'more fact', 'more facts')} hidden; --all shows them)")
    # A blueprint with errors is still a valid blueprint, so this is not an
    # error exit; it is a report. Nothing here changes the blueprint.
    return 0


def _cmd_measure_style(args: argparse.Namespace) -> int:
    from .profile import Profile, ProfileError
    from .style import StyleError

    try:
        profile = Profile.load(args.profile)
    except ProfileError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    try:
        measured = profile.measure_style()
    except StyleError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    print(f"style measured from {_plural(len(measured.source_files), 'reference blueprint', 'reference blueprints')}")
    print(f"written: {profile.style_path.resolve()}")
    return 0


def _cmd_show_style(args: argparse.Namespace) -> int:
    from .profile import Profile, ProfileError
    from .style import StyleError

    try:
        profile = Profile.load(args.profile)
    except ProfileError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    try:
        measured = profile.load_style()
    except StyleError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    print(
        f"measured {measured.measured_at} from "
        f"{_plural(len(measured.source_files), 'reference blueprint', 'reference blueprints')}"
    )

    spacing = measured.layout.get("spacing") or {}
    if spacing:
        print("\nspacing")
        for name, info in sorted(spacing.items()):
            print(
                f"  {name}: {info['tiles']} tiles apart "
                f"({info['agreement'] * 100:.0f}% agreement, n={info['sample_size']})"
            )

    alignment = measured.layout.get("alignment") or {}
    if alignment:
        print(f"\nalignment: {alignment['step_x']}x{alignment['step_y']} tile grid")

    symmetry = measured.layout.get("symmetry") or {}
    if symmetry:
        print(
            f"symmetry: {symmetry['horizontal'] * 100:.0f}% horizontal, "
            f"{symmetry['vertical'] * 100:.0f}% vertical"
        )

    identity = measured.identity
    station_names = identity.get("station_names") or []
    if station_names:
        shown = ", ".join(station_names[:5])
        more = "…" if len(station_names) > 5 else ""
        print(f"\nstation names: {shown}{more}")
    if identity.get("annotations"):
        print(f"combinator annotations: {len(identity['annotations'])}")
    if identity.get("colors"):
        print(f"colours used: {len(identity['colors'])}")
    if identity.get("tag_keys"):
        print(f"tag keys: {', '.join(sorted(identity['tag_keys']))}")

    new = profile.new_reference_blueprints()
    if new:
        print(
            f"\n{_plural(len(new), 'new reference blueprint', 'new reference blueprints')} "
            "since this measurement — run measure-style again to include them"
        )

    return 0


def _prototype_menu(kind: str) -> list[str]:
    """One line per prototype of a kind, with the numbers that tell them apart."""
    from draftsman.data import entities

    from . import layout

    lines = []
    for name, data in sorted(entities.raw.items()):
        if data.get("type") != kind:
            continue
        if kind == "transport-belt":
            detail = f"{layout.belt_throughput(name):g}/s ({layout.lane_throughput(name):g}/s a lane)"
        elif kind == "inserter":
            try:
                detail = (
                    f"reach {layout.inserter_reach(name)}, up to {layout.inserter_rate(name):.3g} items/s "
                    "per stack, chest to chest"
                )
            except layout.LayoutError:
                continue
        elif kind == "electric-pole":
            w, h = layout.machine_size(name)
            detail = (
                f"{w}x{h}, supply {data.get('supply_area_distance')}, "
                f"wire {data.get('maximum_wire_distance')}"
            )
        else:
            detail = ""
        lines.append(f"  {name}  {detail}")
    return lines


def _cmd_options(args: argparse.Namespace) -> int:
    """The numbers to decide a row layout with, for one recipe and machine."""
    import json
    import math

    from . import layout, rows
    from . import quality as quality_rules

    missing = [
        (flag, kind)
        for flag, kind, value in (
            ("--belt", "transport-belt", args.belt),
            ("--inserter", "inserter", args.inserter),
            ("--pole", "electric-pole", args.pole),
        )
        if value is None
    ]
    if missing:
        for flag, kind in missing:
            print(f"{flag}: choose one of", file=sys.stderr)
            for line in _prototype_menu(kind):
                print(line, file=sys.stderr)
        return 2

    def spec(counts: list[int], stack: str) -> rows.RowBlockSpec:
        return rows.RowBlockSpec(
            recipe=args.recipe, machine=args.machine, rows=counts, belt=args.belt,
            inserter=args.inserter, long_inserter=args.long_inserter, pole=args.pole,
            stack=stack, input_belts=args.input_belts, speed_bonus=args.speed_bonus,
            stack_size=args.stack_size, quality=quality,
        )

    try:
        quality = quality_rules.check(args.quality)
    except quality_rules.QualityError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    hands, hand_note = rows.hand_sizes(spec([1], "mirror"))
    try:
        alone = layout.row_capacity(
            args.recipe, args.machine, args.belt, inserter=args.inserter,
            long_inserter=args.long_inserter, input_belts=args.input_belts,
            stack_size=hands, speed_bonus=args.speed_bonus, quality=quality,
        )
        shared = layout.row_capacity(
            args.recipe, args.machine, args.belt, inserter=args.inserter,
            long_inserter=args.long_inserter, input_belts=args.input_belts,
            rows_per_input_belt=2, stack_size=hands, speed_bonus=args.speed_bonus, quality=quality,
        )
    except layout.LayoutError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    report: dict = {
        "recipe": args.recipe,
        "machine": args.machine,
        "machine_size": layout.machine_size(args.machine),
        "crafts_per_second_each": layout.crafts_per_second(args.recipe, args.machine, args.speed_bonus, quality),
        "per_machine": [f.__dict__ for f in alone.per_machine + alone.fluids_per_machine],
        "row_capacity": {"own_input_belts": alone.per_row, "input_belts_shared": shared.per_row},
        "limit": {"own_input_belts": alone.limit, "input_belts_shared": shared.limit},
        "input_lanes": alone.input_lanes,
        "inserters_per_machine": alone.inserters,
        "notes": ([hand_note] if hand_note else []) + alone.notes,
        "stacks": {},
        "suggestions": [],
    }
    if quality:
        report["quality"] = quality
    for stack in ("mirror", "repeat"):
        try:
            sample = rows.build_block(spec([2, 2], stack))
            report["stacks"][stack] = {"pitch_of_two_rows": sample.height / 2, "height_of_two_rows": sample.height}
        except layout.LayoutError as exc:
            report["stacks"][stack] = {"refused": str(exc)}

    if args.machines:
        for count in range(1, min(args.machines, 8) + 1):
            per_row = math.ceil(args.machines / count)
            counts = [per_row] * (count - 1) + [args.machines - per_row * (count - 1)]
            if counts[-1] < 1:
                continue
            try:
                block = rows.build_block(spec(counts, args.stack))
            except layout.LayoutError as exc:
                report["suggestions"].append({"rows": counts, "refused": str(exc)})
                continue
            overfull = [r.index + 1 for r in block.rows if r.capacity and r.machines > r.capacity]
            report["suggestions"].append({
                "rows": counts, "size": [block.width, block.height],
                "overfed_rows": overfull, "notes": block.notes,
            })
            if per_row <= 2:
                break

    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0

    w, h = report["machine_size"]
    print(f"{args.recipe} in {args.machine} ({w}x{h}), {report['crafts_per_second_each']:.4g} crafts/s each")
    for flow in alone.per_machine + alone.fluids_per_machine:
        print(f"  {flow.direction:3s} {flow.item}: {flow.rate:.4g}/s per machine")
    if alone.per_row:
        print(f"\none row keeps {alone.per_row} running on its own input belts")
        print(f"  because {alone.limit}")
        if shared.per_row != alone.per_row:
            print(f"  {shared.per_row} when its input belts are shared with a mirrored row")
    else:
        print(f"\n{alone.limit}")
    if alone.input_lanes:
        print("input lanes: " + "  |  ".join(" + ".join(lanes) for lanes in alone.input_lanes))
    if alone.inserters:
        print("inserters per machine: " + ", ".join(f"{k} x{n}" for k, n in alone.inserters.items()))
    for note in report["notes"]:
        print(f"  note: {note}")
    print()
    for stack, info in report["stacks"].items():
        if "refused" in info:
            print(f"{stack}: cannot be built -- {info['refused']}")
        else:
            print(f"{stack}: {info['pitch_of_two_rows']:g} tiles per row")
    if report["suggestions"]:
        print(f"\n{args.machines} machines, stacked {args.stack}:")
        for s in report["suggestions"]:
            shape = " + ".join(str(n) for n in s["rows"])
            if "refused" in s:
                print(f"  {shape}: refused -- {s['refused']}")
                continue
            warn = f"  (overfed rows: {s['overfed_rows']})" if s["overfed_rows"] else ""
            print(f"  {len(s['rows'])} row(s) of {shape}: {s['size'][0]}x{s['size'][1]}{warn}")
    return 0


def _input_file_problem(path: Path) -> str | None:
    """One line saying why an input file cannot be read, or None if it can.

    The reason comes from the path itself: Windows reports a folder as a
    permission error, so the exception type cannot be trusted.
    """
    if path.is_dir():
        return f"error: {path}: is a folder, not a file"
    if not path.exists():
        return f"error: {path}: file does not exist"
    return None


def _load_input(loader, path: Path, error_type: type[Exception]):
    """Run a file loader; report an unreadable or invalid input in one line.

    Returns (result, exit code); the code is 0 on success and 2 on a bad input file.
    """
    problem = _input_file_problem(path)
    if problem:
        print(problem, file=sys.stderr)
        return None, 2
    try:
        return loader(path), 0
    except PermissionError:
        print(f"error: {path}: permission denied", file=sys.stderr)
    except OSError as exc:
        print(f"error: {path}: {exc.strerror or exc}", file=sys.stderr)
    except error_type as exc:
        print(str(exc), file=sys.stderr)
    return None, 2


def _cmd_build(args: argparse.Namespace) -> int:
    """A layout plan in; blueprint string, drawing and report out."""
    import json
    import re

    from . import plan, render
    from . import report as presenting

    data, code = _load_input(plan.load, Path(args.plan), plan.PlanError)
    if code:
        return code
    try:
        planned, warned = None, []
        if data.get("request"):
            # Rates the request asks for, next to what the blocks can do at full load.
            planned, warned = plan.planned_from_request(data, Path(args.plan))
        result = plan.build(data, planned)
    except plan.PlanError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    result.warnings.extend(warned)

    slug = re.sub(r"[^A-Za-z0-9._-]+", "-", result.label).strip("-") or "layout"
    out = Path(args.output) if args.output else Path(args.plan).resolve().parent
    out.mkdir(parents=True, exist_ok=True)
    string_path = out / f"{slug}.txt"
    string_path.write_text(result.blueprint.to_string(), encoding="utf-8")
    report_path = out / f"{slug}.report.json"
    report_path.write_text(json.dumps(presenting.build_dict(result), indent=2, ensure_ascii=False), encoding="utf-8")
    html_path = None
    if not args.no_render:
        html_path = render.write_html(result.blueprint, out / f"{slug}.html", title=result.label, findings=result.findings)

    for line in presenting.format_lines(presenting.from_build(result), result.label):
        print(line)
    print(f"\nblueprint: {string_path.resolve()}")
    print(f"report:    {report_path.resolve()}")
    if html_path:
        print(f"drawing:   {html_path.resolve()}")
    return 0


def _cmd_find(args: argparse.Namespace) -> int:
    """The player's words matched to prototype names, with names in their language."""
    from . import bom, environment, names

    found, why = environment.for_active_profile()
    kinds = tuple(args.kind) if args.kind else names.KINDS
    raw = bom._mined_items() | bom._PUMPED_FLUIDS
    text = " ".join(args.words)
    results = names.find(text, kinds=kinds, limit=args.limit, environment=found, raw=raw)
    for phrase, missing, note in names.absent_slang(text):
        print(f"«{phrase}» is known slang for {missing}, which this mod set does not have" + (f" ({note})" if note else ""))
    if not results:
        print("nothing matches; try fewer or other words, English, or the internal name")
        return 1
    for c in results:
        state = {True: "unlocked", False: "LOCKED", None: ""}[c.unlocked]
        titles = " / ".join(t for t in (c.titles.get("ru"), c.titles.get("en")) if t)
        print(f"{c.name:44s} {'+'.join(c.kinds):22s} {state:9s} {titles}")
        if c.via:
            print(f"{'':44s} ^ {c.via}")
    if found is None:
        print(f"\n(unlocked state unknown: {why})")
    return 0


def _cmd_available(args: argparse.Namespace) -> int:
    """What the player has to build with, and the bonuses that change the numbers."""
    from . import environment, request

    found, why = environment.for_active_profile()
    print(f"game state: {why}")
    roles = [args.role] if args.role else list(request.ROLES)
    for role in roles:
        print(f"\n{role}:")
        for option in request.options(role, found):
            if option.unlocked is False and not args.all:
                continue
            state = {True: "", False: "  LOCKED", None: "  (unknown)"}[option.unlocked]
            print(f"  {option.name:36s} {option.detail}{state}")
    if found is not None and found.bonuses is not None:
        print("\nbonuses:")
        for name, value in sorted(found.bonuses.force.items()):
            if value:
                print(f"  {name}: {value:g}")
        for recipe, value in sorted(found.bonuses.recipe_productivity.items()):
            print(f"  productivity of {recipe}: +{value:.0%}")
    elif found is not None:
        print("\nbonuses: not in this export (companion mod before 0.7.0); export again")
    return 0


def _cmd_review(args: argparse.Namespace) -> int:
    """Step 1: check a request against the player's game before designing anything."""
    import json

    from . import request

    spec, code = _load_input(request.load, Path(args.request), request.RequestError)
    if code:
        return code
    result = request.review(spec)
    if args.json:
        print(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))
        return 0 if result.ready else 1

    print(f"game state: {result.environment_note}")
    print(f"surface: {result.surface or 'not chosen'}")
    for heading, entries in (
        ("problems -- fix before designing", result.problems),
        ("ask the player", result.questions),
        ("assumed -- say so, or confirm", result.assumptions),
    ):
        if entries:
            print(f"\n{heading}:")
            for entry in entries:
                print(f"  - {entry}")
    if result.tiers:
        print("\ntiers: " + ", ".join(f"{role} {name}" for role, name in result.tiers.items()))
    if result.bill is not None:
        print("\nbill of materials:")
        for line in result.bill.lines:
            outputs = ", ".join(f"{k} {v:.4g}/s" for k, v in line.outputs.items())
            print(f"  {line.machines:4d} x {line.machine} on {line.recipe} -> {outputs}")
        if result.bill.raw_materials:
            print("  from outside: " + ", ".join(f"{k} {v:.4g}/s" for k, v in sorted(result.bill.raw_materials.items())))
        print(f"  power: {result.bill.total_power / 1e6:.3g} MW")
    if not result.ready:
        print("\nnot ready: fix the problems first")
    elif result.questions:
        print("\nno problems; ask the questions, or say what you assume, before designing")
    else:
        print("\nready to design")
    return 0 if result.ready else 1


def _cmd_chain(args: argparse.Namespace) -> int:
    """An order in; a draft plan for every stage, built once, out."""
    from . import chain

    code = chain.run(args)
    return code


def _cmd_base(args: argparse.Namespace) -> int:
    """A survey of a running base in; why it makes too little, what to build, what to mend."""
    import json

    from . import buildout, chain, diagnose, survey

    if args.drafts and not args.output:
        print("error: --drafts writes files: say where with -o <folder>", file=sys.stderr)
        return 2
    snapshot, code = _load_input(survey.load, Path(args.survey), survey.SurveyError)
    if code:
        return code
    try:
        asked = chain.parse_targets(args.target or [])
    except chain.ChainError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    targets = {t["item"]: t["per_second"] if "per_second" in t else t["per_minute"] / 60 for t in asked}
    out_dir = Path(args.output) if args.output else None
    found = diagnose.diagnose(snapshot, targets)
    result = buildout.report(found, snapshot, out_dir=out_dir, drafts=args.drafts)
    kept = None
    if args.save_good:
        from . import library

        try:
            kept = library.save_from_survey(snapshot)
        except library.LibraryError as exc:
            print(f"error: library: {exc}", file=sys.stderr)
            return 1
    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "base.json").write_text(
            json.dumps(_with_library(result.to_dict(), kept), indent=2, ensure_ascii=False), encoding="utf-8")
    if args.json:
        print(json.dumps(_with_library(result.to_dict(), kept), indent=2, ensure_ascii=False))
    else:
        print(result.text())
        if kept is not None:
            print("\nlibrary:" if kept else "\nlibrary: no block of two or more machines ran evenly enough to keep")
            for row in kept:
                extra = "" if row["saved"] else f": {row['reason']}"
                print(f"  {'saved' if row['saved'] else 'skipped'} {row['name']} ({row['machines']} x {row['recipe']}){extra}")
        if out_dir is not None:
            print(f"\nwritten: {(out_dir / 'base.json').resolve()}")
    return 0


def _with_library(data: dict, kept: list[dict] | None) -> dict:
    if kept is not None:
        data["library"] = kept
    return data


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="factorio-forge",
        description="Generate Factorio blueprints tailored to your own save and style.",
    )
    parser.add_argument("--version", action="version", version=f"factorio-forge {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("paths", help="show every path this tool resolves on this machine").set_defaults(
        func=_cmd_paths
    )
    sub.add_parser("init", help="create the data directory and remember where Factorio is").set_defaults(
        func=_cmd_init
    )

    create = sub.add_parser(
        "create-profile", help="create a profile from a save and extract its game data"
    )
    create.add_argument("save", help="a save file path, or the name of a save in the game's save folder")
    create.add_argument("--name", help="name for the profile (default: derived from the save name)")
    create.add_argument(
        "--force", action="store_true", help="replace an existing profile of the same name"
    )
    create.set_defaults(func=_cmd_create_profile)

    activate = sub.add_parser(
        "activate-profile", help="put a profile's game data in front of draftsman"
    )
    activate.add_argument("profile", help="the profile to activate")
    activate.set_defaults(func=_cmd_activate_profile)

    sub.add_parser(
        "list-profiles", help="list every profile, and which one is active"
    ).set_defaults(func=_cmd_list_profiles)

    notes = sub.add_parser(
        "notes",
        help="the index of a profile's notes; with a topic or item, the notes about it",
    )
    notes.add_argument(
        "topic", nargs="*",
        help="[profile] [topic or item, in any words]; without a topic, the index of the active profile's notes",
    )
    notes.set_defaults(func=_cmd_notes)

    draw = sub.add_parser("render", help="draw a blueprint string as an HTML page")
    draw.add_argument("blueprint", help="a blueprint string, or a file containing one")
    draw.add_argument("-o", "--output", help="where to write (default: blueprint.html)")
    draw.add_argument("--title", help="heading for the page (default: the blueprint's label)")
    draw.add_argument(
        "--index", type=int, help="which entry to draw, when the string is a blueprint book"
    )
    draw.add_argument(
        "--check", action="store_true", help="run the checks and mark what they find"
    )
    draw.set_defaults(func=_cmd_render)

    text = sub.add_parser("map", help="print a blueprint as a text tile map with a legend")
    text.add_argument("blueprint", help="a blueprint string, or a file containing one")
    text.add_argument(
        "--index", type=int, help="which entry to show, when the string is a blueprint book"
    )
    text.set_defaults(func=_cmd_map)

    look = sub.add_parser(
        "check", help="report what looks wrong in a blueprint, without changing it"
    )
    look.add_argument("blueprint", help="a blueprint string, or a file containing one")
    look.add_argument(
        "--all", action="store_true", help="show every fact, not just the count of entities checked"
    )
    look.add_argument("--surface", help="the planet or surface it is to stand on: also report what cannot there")
    look.set_defaults(func=_cmd_check)

    measure_style = sub.add_parser(
        "measure-style", help="measure a base's building style from its reference blueprints"
    )
    measure_style.add_argument("profile", help="the profile to measure")
    measure_style.set_defaults(func=_cmd_measure_style)

    show_style = sub.add_parser("show-style", help="show a base's previously measured style")
    show_style.add_argument("profile", help="the profile to show")
    show_style.set_defaults(func=_cmd_show_style)

    find = sub.add_parser("find", help="match the player's words to item, fluid, recipe and entity names")
    find.add_argument("words", nargs="+")
    find.add_argument("--kind", action="append", choices=("item", "fluid", "recipe", "entity"))
    find.add_argument("--limit", type=int, default=12)
    find.set_defaults(func=_cmd_find)

    available = sub.add_parser("available", help="belts, inserters and poles the player has, and their bonuses")
    available.add_argument("role", nargs="?", choices=("belt", "inserter", "long_inserter", "pole"))
    available.add_argument("--all", action="store_true", help="include locked ones")
    available.set_defaults(func=_cmd_available)

    review = sub.add_parser("review", help="step 1: check a request against the player's game")
    review.add_argument("request", help="a request JSON file (see factorio_forge/request.py)")
    review.add_argument("--json", action="store_true")
    review.set_defaults(func=_cmd_review)

    options = sub.add_parser(
        "options", help="the numbers to decide a row layout with: capacity, limits, pitch, sizes"
    )
    options.add_argument("recipe")
    options.add_argument("machine")
    options.add_argument("--belt")
    options.add_argument("--inserter", help="serves the nearer input belt and the output")
    options.add_argument("--long-inserter", help="serves a second input belt, further out")
    options.add_argument("--pole")
    options.add_argument("--input-belts", type=int)
    options.add_argument(
        "--stack-size", type=int, help="inserter hand size (default: from the companion mod's export of research)"
    )
    options.add_argument("--speed-bonus", type=float, default=0.0, help="module/beacon speed, 0.5 = +50%%")
    options.add_argument("--quality", help="quality of every building (default: normal)")
    options.add_argument("--machines", type=int, help="also suggest row splits for this many machines")
    options.add_argument("--stack", choices=("mirror", "repeat"), default="mirror")
    options.add_argument("--json", action="store_true")
    options.set_defaults(func=_cmd_options)

    build = sub.add_parser("build", help="build a layout plan into a checked blueprint, drawing and report")
    build.add_argument("plan", help="a plan JSON file (see factorio_forge/plan.py)")
    build.add_argument("-o", "--output", help="directory to write into (default: beside the plan)")
    build.add_argument("--no-render", action="store_true")
    build.set_defaults(func=_cmd_build)

    chain_cmd = sub.add_parser(
        "chain", help="an order (request.json, or item=rate words) to a draft plan for every stage, built once"
    )
    chain_cmd.add_argument("order", nargs="+", help="a request JSON file, or words like advanced-circuit=1 (per second; =60/m per minute)")
    chain_cmd.add_argument("-o", "--output", default="chain-plan.json", help="the plan file to write (default: chain-plan.json)")
    chain_cmd.add_argument("--boundary", help="comma-separated goods that arrive from outside (with item=rate words)")
    chain_cmd.add_argument("--surface", help="the planet or surface (with item=rate words)")
    chain_cmd.add_argument("--quality", help="quality of every building (with item=rate words; default: normal)")
    chain_cmd.add_argument("--no-build", action="store_true", help="write the plan only")
    chain_cmd.add_argument("--no-render", action="store_true")
    chain_cmd.set_defaults(func=_cmd_chain)

    base = sub.add_parser(
        "base", help="read a survey of a running base: why it makes too little, what to build, what to fix"
    )
    base.add_argument("survey", help="survey.json written by the companion mod (/forge-survey)")
    base.add_argument("--target", action="append", metavar="ITEM=RATE",
                      help="a rate wanted (per second; =60/m per minute); the gap to it becomes a cause. Repeatable")
    base.add_argument("-o", "--output", help="a folder to write base.json and, with --drafts, the drafts into")
    base.add_argument("--drafts", action="store_true", help="also draft each thing to build with chain (needs -o)")
    base.add_argument("--json", action="store_true", help="print the report as JSON")
    base.add_argument("--save-good", action="store_true",
                      help="also keep the evenly running blocks in the active profile's library (as library add-from-survey)")
    base.set_defaults(func=_cmd_base)

    from . import measure

    measure.register(sub)

    from . import edit

    edit.register(sub)

    from . import library

    library.register(sub)

    from . import ingame

    ingame.register(sub)

    return parser


def _speak_utf8() -> None:
    """Write UTF-8 whatever the console's code page.

    Output piped or captured on Windows gets the locale's code page (cp1252,
    cp1251), which has no arrows for the text map and no dash for `check`;
    printing them would crash rather than look odd.
    """
    for stream in (sys.stdout, sys.stderr):
        encoding = (getattr(stream, "encoding", None) or "").lower().replace("-", "")
        if encoding != "utf8" and hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def main(argv: list[str] | None = None) -> int:
    _speak_utf8()
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
