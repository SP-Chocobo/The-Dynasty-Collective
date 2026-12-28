"""How far past the engine the hull reaches, counted so it cannot widen unnoticed.

Phase 2 of the post-freeze roadmap asked one question: what does `app.py` reach for that is NOT
the engine's public answer? The answer inverted the assumption -- the hull calls the vendor data
layer MORE times than it calls the engine (44 against 38). Every one of those 44 is something a
non-Streamlit client would have to reproduce, or that the API must answer.

WHY THIS IS A GUARD AND NOT JUST A REPORT. A markdown table of the census goes stale the first
time someone adds a call, and nothing says so -- which is the failure this repository spends most
of its instruments preventing. Executed, the census is a ratchet: a new reach fails the test, and
the fix is either to route it through the engine or to register it with a reason.

IT IS ALSO PHASE 6'S ACCEPTANCE TEST, BUILT EARLY. When the Streamlit app is rewritten as an API
client, the claim to prove is "it reaches the data layer zero times". That is this number going to
nought, mechanically, rather than by inspection. GROWTH is the regression here; shrinkage is the
project working.

WHAT IT DOES NOT CLAIM. A reach being in the data layer does not prove it is misplaced --
`pick_value` may belong to the engine or to a trade service, and this file does not decide that.
It counts where the hull goes, and refuses to let that number rise quietly.
"""

from __future__ import annotations

import argparse
import ast
import collections
import pathlib
import sys

HULL = pathlib.Path("app.py")

#: Modules that ARE the vendor data layer. Hand-assigned on purpose: "is this the data layer" is
#: a judgement about what a module is FOR, and a derived rule (does it read a file? live at
#: root?) would mis-sort most of them.
DATA_MODULES = frozenset({"data_merger", "sleeper_client", "league_format"})
#: `#446` CONSIDERED `league_prefs` FOR THIS SET AND LEFT IT OUT, recorded so the next reader
#: does not have to re-decide it. That item made `live_source` read and write league archiving
#: through `league_prefs`, which is a new dependency and not a new DATA reach: this file asks
#: how far the hull reaches past the ENGINE, and `league_prefs` is per-user app state, the same
#: kind of thing as `decision_log` and `draft_history`, neither of which is counted either.
#: Adding it would make the number measure something else without saying so.

#: Instance names in `app.py` that hold a data-layer object. `merger.merge_player(...)` is a reach
#: and is invisible to a module-level scan, which is how an earlier count of this boundary missed
#: 23 of its 44 call sites.
DATA_INSTANCES = frozenset({"merger", "client"})

#: The census as measured at `2918631`, the commit that first counted it. The number on the right
#: is a CEILING, not a target: it may fall freely -- that is Phase 6 happening -- and may not rise
#: without a deliberate edit here. Keyed by reach rather than by line, because line numbers move
#: under any edit and the set of distinct questions the hull asks does not.
CENSUS: dict[str, int] = {
    # EXPOSE -- the API must answer these. See evidence/boundary_audit/.
    # 5 -> 4: the depth chart's direct call left the hull with `positional_depth` when it
    # moved to depth_chart.py (a scoped piece of #137). The ceiling is tightened in the same
    # commit as the removal, because a ceiling left at the old number is slack the hull can
    # re-widen into without this file saying a word -- the same reason assertion_floors is
    # regenerated rather than left high after a genuine drop.
    "merger.merge_player": 4,
    "merger.pick_value": 4,
    "merger.composite_player_score": 1,
    "merger.external_player_values": 1,
    "merger.build_roster_table": 1,
    "merger.list_free_agents": 1,
    # `#465d`: EXPOSE, and it is the same shape as `composite_capable_source_names` below --
    # a question about WHICH SOURCES answered, which only the thing that loaded them can
    # answer. Two call sites, both of which previously spelled the answer out as a hardcoded
    # sentence instead of asking: the league header's disclosure caption and the Mock Draft
    # scoring radio's help text. Both sentences were wrong the day `#465` added a half-PPR
    # export, which is why this is a reach the hull SHOULD make rather than a fact it should
    # restate (`#126`, `#338`). The server needs it too when the Mock Draft is ported, so it
    # belongs on the API rather than inside a render path.
    "merger.scoring_source_coverage": 2,
    # MOVE SERVER-SIDE -- the client never talks to Sleeper.
    "client.sync_league": 2,
    "client.get_players": 2,
    "client.get_user": 1,
    "client.get_user_leagues": 1,
    "client.get_league": 1,
    "sleeper_client.SleeperClient": 1,
    "sleeper_client.compute_points_from_stats": 1,
    "sleeper_client.find_roster_for_user": 1,
    # `#389`: the third member of that same who-is-who family, and a reach the hull did not
    # make before because it was doing the work itself. The census is right that this is new;
    # it is new in the direction this boundary wants. `app.roster_owner_names` held its own
    # copy of "resolve a manager's name off `users`, keyed by `owner_id`" while `live_source`
    # held two more, and the hull's copy was the one that read `metadata.team_name` -- so one
    # snapshot gave two answers depending on which surface asked (`#126`). What the hull now
    # does is ASK A NAMED QUESTION instead of reimplementing a vendor-shape read, which is the
    # thing this file exists to push toward. The fill it still performs is presentation and
    # stays in the hull deliberately.
    "sleeper_client.roster_owner_names": 1,
    "sleeper_client.league_format_summary": 2,
    # 43 -> 41: both freshness entries left the hull with `build_freshness_manifest` when it
    # moved to freshness.py (#300, another scoped piece of #137). Delisted rather than set to 0,
    # which is the same choice `drops` makes for a module that disappears: an entry at 0 reads as
    # "this reach is expected to be absent", and nothing in this file wants to assert that about a
    # function it no longer knows. The ceiling tightens in the same commit as the removal, for the
    # reason the #137 comment above gives -- slack left behind is slack the hull re-widens into.
    "sleeper_client.priceable_season_projections": 1,
    # ADMIN SURFACE -- wants its own auth, not an endpoint on the product API.
    "merger.reload": 2,
    "merger.composite_capable_source_names": 1,
    "data_merger.DataMerger": 3,
    "data_merger.save_alias": 1,
    "data_merger.remove_alias": 1,
    # 1 -> GONE at `#412`, and the tightening belongs here rather than to the commit that
    # earned it. `#411` lifted the upload routing into `upload_routing`, which took the hull's
    # only `load_projection_file` call with it -- and left this ceiling at 1. A ceiling above
    # the measured reach is slack the hull can re-widen into without this file saying a word,
    # which is the rule stated at the top of this table and which `#411` did not follow. The
    # entry is deleted rather than set to 0 so a reappearance reads as NEW REACH.
    "data_merger.external_upload_targets": 1,
    # `#412`: TWO NEW REACHES, and both are the hull asking a question it used to answer itself.
    # `external_export_is_usable` was `pd.read_csv` plus `if "name" not in df.columns` inline in
    # the sidebar; `external_source_label` was a dict literal, held TWICE with different
    # contents. Both moved to the data layer so the SERVER's upload routes could ask the same
    # question without a second copy (`#126`/`#411`), which is the direction this census exists
    # to encourage -- the reach count rises because the duplication fell.
    "data_merger.external_export_is_usable": 1,
    "data_merger.external_source_label": 3,
    # `#432`: FOUR NEW REACHES THAT ARE NOT NEW ACCESS. The hull already read both of these
    # directories; it read them as CONSTANTS -- `from data_merger import GLOBAL_PROJECTIONS_DIR,
    # EXTERNAL_VALUES_DIR` -- and this census counts CALLS, so four existing reaches across the
    # boundary were invisible to it. `#432` made them functions, because a constant derived at
    # import time does not follow a redirect of what it derives from, and the moment they became
    # calls the census could see them.
    #
    # Worth stating plainly: THIS FILE UNDER-COUNTS THE BOUNDARY BY CONSTRUCTION. A data-layer
    # VALUE imported by name is as much a reach as a data-layer FUNCTION called by name, and
    # only the second is counted. The ceiling rising here records a measurement improving, not
    # the hull widening -- the same direction `#412`'s note above describes, from the other end.
    "data_merger.global_projections_dir": 3,
    "data_merger.external_values_dir": 1,
    "data_merger.recency_grade": 1,
    "data_merger.horizon_gap_lines": 1,
    # `#442`: WAS 2, now 1. `app.py`'s debate-context builder asked this directly; it now
    #: asks `format_state`, which answers the same question and the two it could not ask --
    #: who said so, and what the format removes. Tightened rather than left loose, because a
    #: ceiling above the measurement is a ratchet with slack in it.
    "league_format.get_format_override": 1,
    # `#442`. The hull asks the data layer whether this league carries a special format, and
    # that is the POINT of the item rather than a widening to be routed away: until it,
    # `app.py` was the only importer of `league_format`, so the owner's Best Ball / Chopped
    # toggle reached no served room at all.
    #
    # `#446` CORRECTED THIS NOTE. It said "`from_snapshot` asks once per fixture build", which
    # describes the design correctly and names the WRONG CALL for this number. `HULL` is
    # `app.py`: the reach counted here is `app.py`'s own, at its debate-context builder.
    # `live_source`'s call is real and is not counted, because this file measures how far ONE
    # file reaches, not how many callers a function has. A census entry that names a caller
    # the census cannot see is the next reader's trap.
    "league_format.format_state": 1,
    "league_format.set_format_override": 2,
}


def reaches(path: pathlib.Path = HULL) -> collections.Counter:
    """Every data-layer call site in the hull, as `{"owner.function": count}`.

    Catches BOTH shapes: `module.func(...)` for an imported module, and `instance.method(...)`
    for a held data-layer object. Missing the second is how this boundary reads as half its real
    size.
    """
    tree = ast.parse(path.read_text(encoding="utf-8"))

    alias_to_module, name_to_module = {}, {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                root = a.name.split(".")[0]
                if root in DATA_MODULES:
                    alias_to_module[a.asname or a.name] = root
        elif isinstance(node, ast.ImportFrom) and node.module:
            root = node.module.split(".")[0]
            if root in DATA_MODULES:
                for a in node.names:
                    name_to_module[a.asname or a.name] = root

    found: collections.Counter = collections.Counter()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name):
            base = func.value.id
            if base in alias_to_module:
                found[f"{alias_to_module[base]}.{func.attr}"] += 1
            elif base in DATA_INSTANCES:
                found[f"{base}.{func.attr}"] += 1
        elif isinstance(func, ast.Name) and func.id in name_to_module:
            found[f"{name_to_module[func.id]}.{func.id}"] += 1
    return found


def widened(path: pathlib.Path = HULL) -> list[str]:
    """Reaches that are new, or more numerous than the census allows. Shrinkage is not reported:
    a reach going away is the whole point of the work this file guards."""
    found = reaches(path)
    out = []
    for reach, count in sorted(found.items()):
        allowed = CENSUS.get(reach)
        if allowed is None:
            out.append(f"NEW REACH: {reach} x{count} -- the hull now asks the data layer a "
                       f"question it did not before. Route it through the engine, or add it to "
                       f"CENSUS with a reason.")
        elif count > allowed:
            out.append(f"{reach}: {allowed} -> {count} call sites")
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--check", action="store_true", help="fail if the boundary widened")
    parser.add_argument("--list", action="store_true",
                        help="print the inventory instead of checking it")
    args = parser.parse_args(argv)

    found = reaches()
    total, allowed_total = sum(found.values()), sum(CENSUS.values())
    if args.list:
        for reach, count in sorted(found.items(), key=lambda kv: (-kv[1], kv[0])):
            ceiling = CENSUS.get(reach)
            mark = " NEW" if ceiling is None else ("" if count <= ceiling else " WIDENED")
            print(f"  {reach:48s} {count:3d}{mark}")
        print(f"\n{total} data-layer reaches in {HULL} (census allows {allowed_total})")
        return 0

    grew = widened()
    if grew:
        for line in grew:
            print(line)
        return 1
    gone = allowed_total - total
    print(f"the boundary has not widened: {total} data-layer reaches, census allows "
          f"{allowed_total}" + (f" ({gone} fewer than recorded -- that is progress)" if gone else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
