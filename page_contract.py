"""`#376`: THE ELEVENTH RATCHET -- every key a page reads, against every key a producer writes.

WHAT IT CATCHES, and why the suite could not. `#366` shipped a league row whose second line was
EMPTY on every served page for a month: the builder read `fx["arm"] or fx["format"]` and no
snapshot had ever carried either key. 4,600 tests were green throughout. Nothing was broken in
any way a test could see -- the page rendered, the markup was valid, the absence was simply
blank. It took the owner looking at nine identical rows to find it.

This compares the two populations mechanically:

    READ      every `fx["x"]` / `fx.get("x")` in every builder and claim composer
    WRITTEN   every key `from_snapshot` and `live_chrome` actually produce, measured by
              RUNNING them rather than by reading their source

A key read and never written is a DEAD READ -- a page asking a question nothing answers. A key
written and never read is dead weight, and worth knowing when it also sits in an expectation
contract, because then its absence alarms about something no surface shows.

WHY IT RUNS THE PRODUCERS INSTEAD OF PARSING THEM. The first version of this scanned source for
assignments and got seven false positives, because it knew about ONE producer and three readers
while the system has two of each. An instrument that does not know the system it measures is the
failure this register has recorded three times under "the wrong instrument" (`#222`). Running
them is the only way to be sure the key population is the real one.

BARE INVOCATION RUNS THE CHECK (`#355`). Five of the eight ratchets once printed help and exited
0 when run with no arguments, so a reviewer who ran them bare saw eight passes and no checks.
"""
from __future__ import annotations

import argparse
import ast
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent
BASELINE = ROOT / "PAGE_CONTRACT.json"

#: The surfaces that READ a fixture. Round 5 is here because round 7 imports its markup by path
#: and round 5's own pages still build (`#374`).
READERS = (
    "ui_explore/round7/build_landing.py",
    "ui_explore/round7/build_dashboard.py",
    "ui_explore/round7/build_roster.py",
    "ui_explore/round7/build_matchup.py",
    "ui_explore/round7/build_league.py",
    "ui_explore/round7/build_draft.py",
    "ui_explore/round7/build_audit.py",
    "ui_explore/round7/build_decisions.py",
    # `#444`: the seventh room. Added by hand for the reason recorded above --
    # this list cannot be derived without pulling in builders that read their own fixtures.
    "ui_explore/round7/build_history.py",
    # `#497`: the eighth room, and the gate earned its keep again on the way in. `trade` and
    # `trade_why` were declared in `from_snapshot` BEFORE the page existed, and this reported
    # both as written-never-read within the minute -- which is the correct answer at that
    # moment and the reason the key was declared there rather than appearing from a route.
    "ui_explore/round7/build_trade.py",
    "ui_explore/round5/build_dashboard.py",
    "front_claims.py",
)

#: HAND-KEPT, AND `#440` MEASURED WHAT THAT COSTS. Adding the sixth room meant remembering to
#: add it here; nothing would have failed if I had not, and the room would simply not have been
#: checked. Three other readers of a fixture are still absent from this list:
#:
#:     ui_explore/round3/build_empty.py     8 keys, none of them in the live payload
#:     ui_explore/round3/build_front.py     9 keys, all produced
#:     ui_explore/round5/build_landing.py   3 keys, all produced
#:
#: DERIVING THE LIST WOULD BE WRONG, and that is why it is still written out. `build_empty`
#: reads `empty_fixture.json` -- its OWN fixture, not the live payload -- so a derived rule
#: ("any module that reads `fx`") would report its eight keys as dead reads and be wrong about
#: every one. The property this list encodes is "reads the LIVE fixture", and nothing in the
#: source says which fixture a builder reads. The other two are safe to add and are left for
#: an item that can run the full suite behind the change.

#: OMITTED, NOT EMPTIED, by the absence contract (`#187`). A producer that cannot measure these
#: leaves the key out entirely, so they are legitimately absent from a measured run and are not
#: dead reads.
#: `unrated_positions` (`#438`) joins them for the same reason and from the same gate: it is
#: written only when the depth read SUCCEEDED, exactly as `thin_positions` is, so a run with no
#: merger produces neither. This gate caught it the hour it was added, which is the ratchet
#: working -- a key declared here is a contract stated, not a check skipped.
#: `count_rated_positions` (`#439`) is the third of the depth family and joins for the same
#: reason. It also DEMONSTRATED this gate working twice in one item: it was invisible while a
#: helper swallowed the key, and reported the moment the read was spelled at the call site
#: again.
BY_CONTRACT = frozenset({"bye_profile", "thin_positions", "unrated_positions",
                         "count_rated_positions"})

#: KEYS A SECOND PRODUCER WRITES, which is a different thing from a key omitted by the absence
#: contract and gets its own name rather than widening that one (`#126`). `keys_written` runs
#: `from_snapshot` and `live_chrome` -- every room's producer but one. The Decision Log room
#: asks `decision_log`, its own store with its own writer, and its route merges the answer into
#: the league's fx; so these are produced, measured, and invisible to a gate that only knows
#: about the snapshot.
FROM_ANOTHER_PRODUCER = frozenset({"decisions", "decisions_why"})


def keys_read(path: pathlib.Path) -> dict[str, list[str]]:
    """`fx["x"]` and `fx.get("x")`, with the line each was read at."""
    out: dict[str, list[str]] = {}
    for node in ast.walk(ast.parse(path.read_text())):
        name = key = None
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and node.func.attr == "get" and isinstance(node.func.value, ast.Name)
                and node.args and isinstance(node.args[0], ast.Constant)
                and isinstance(node.args[0].value, str)):
            name, key = node.func.value.id, node.args[0].value
        elif (isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name)
              and isinstance(node.slice, ast.Constant)
              and isinstance(node.slice.value, str)):
            name, key = node.value.id, node.slice.value
        if name in {"fx", "fixture"} and key:
            out.setdefault(key, []).append(f"{path.name}:{node.lineno}")
    return out


def keys_written() -> set[str]:
    """MEASURED BY RUNNING THE PRODUCERS, never by reading them."""
    sys.path.insert(0, str(ROOT))
    import live_source as ls
    snap = {
        "league": {"name": "L", "roster_positions": ["QB", "RB"], "total_rosters": 12,
                   "settings": {"type": 2, "num_teams": 12},
                   "scoring_settings": {"rec": 1.0}},
        "rosters": [{"roster_id": 1, "owner_id": "me", "players": [], "starters": [],
                     "settings": {"wins": 1, "losses": 2}}],
        "users": [{"user_id": "me", "display_name": "Me"}],
        "nfl_state": {"week": 9},
    }
    produced = set(ls.from_snapshot(snap, {}, {}, owner_id="me")[0])
    produced |= set(ls.live_chrome([], {"username": "u", "user_id": "i"}, None))
    return produced | set(BY_CONTRACT) | set(FROM_ANOTHER_PRODUCER)


def survey() -> dict:
    read: dict[str, list[str]] = {}
    for rel in READERS:
        for key, locs in keys_read(ROOT / rel).items():
            read.setdefault(key, []).extend(locs)
    written = keys_written()
    return {
        "_comment": ("Keys the pages read vs keys the producers write. A DEAD READ is a page "
                     "asking a question nothing answers -- `#366` shipped one for a month and "
                     "4,600 tests stayed green. Regenerate with --write only after deciding "
                     "each new entry is intended."),
        "dead_reads": {k: sorted(set(v)) for k, v in sorted(read.items()) if k not in written},
        "written_never_read": sorted(written - set(read) - BY_CONTRACT),
    }


#: What `--write` records against a written-never-read key nobody has explained yet. `--check`
#: REFUSES it, so regenerating the baseline cannot bless a new entry in silence (`#423`).
NEEDS_REASON = "TODO -- say why this key is produced every request and shown nowhere"


def _reasons(now: dict, was: dict) -> dict:
    """The tolerated written-never-read keys, each carrying why it is tolerated.

    `#423`. `dead_reads` has always carried the file:line of every read, so a reader could see
    what it was about. `written_never_read` was a bare list of names: it recorded WHAT without
    WHY, which is `#187`'s complaint about pages, applied to this file's own baseline. `#422`
    is what showed it costs something -- `record` sat on that list through the whole item, and
    the one fact that made it urgent (a producer poised to raise the loudest alarm in the system
    over it) was nowhere near the place that tolerated it.

    Existing reasons are PRESERVED across a regeneration; a key nobody has explained gets
    `NEEDS_REASON`, which `--check` then rejects.
    """
    kept = was.get("written_never_read") or {}
    if isinstance(kept, list):          # the pre-`#423` shape
        kept = {k: "" for k in kept}
    return {k: (kept.get(k) or NEEDS_REASON) for k in now["written_never_read"]}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--write", action="store_true", help="record the current survey as baseline")
    # EXPLICIT, THOUGH BARE INVOCATION ALREADY CHECKS. The other ten ratchets take `--check`, and
    # a reviewer who runs the row of them with one flag must not silently skip this one (`#355`).
    ap.add_argument("--check", action="store_true", help="compare against the baseline (default)")
    args = ap.parse_args(argv)

    now = survey()
    if args.write:
        import store_io
        try:
            prior = json.loads(BASELINE.read_text())
        except (OSError, json.JSONDecodeError):
            prior = {}
        now = dict(now, written_never_read=_reasons(now, prior))
        ok = store_io.write(BASELINE, now)
        print(f"{'wrote' if ok else 'FAILED TO WRITE'} {BASELINE.name} -- "
              f"{len(now['dead_reads'])} dead read(s), "
              f"{len(now['written_never_read'])} written-never-read")
        return 0 if ok else 1

    try:
        was = json.loads(BASELINE.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        print(f"no usable baseline ({exc}); run --write once", file=sys.stderr)
        return 1

    new_dead = sorted(set(now["dead_reads"]) - set(was.get("dead_reads") or {}))
    new_unread = sorted(set(now["written_never_read"]) - set(was.get("written_never_read") or []))
    if new_dead or new_unread:
        for k in new_dead:
            print(f"DEAD READ: a page reads `{k}` and no producer writes it -- "
                  f"{', '.join(now['dead_reads'][k])}", file=sys.stderr)
        for k in new_unread:
            print(f"WRITTEN, NEVER READ: `{k}` is produced every request and no page shows it",
                  file=sys.stderr)
        return 1

    # `#423`: TOLERATED IS NOT THE SAME AS EXPLAINED. A key may sit on this list for a good
    # reason -- a payload key whose consumer has not been built yet, or has been retired -- but
    # the baseline has to SAY which, or the list decays into a set of names nobody can audit.
    # Regenerating with --write stamps NEEDS_REASON against anything new, and this is where that
    # comes due.
    kept = was.get("written_never_read") or {}
    unexplained = sorted(k for k, why in (kept.items() if isinstance(kept, dict) else [])
                         if not why or why.startswith("TODO"))
    if isinstance(kept, list):
        unexplained = sorted(kept)
    if unexplained:
        for k in unexplained:
            print(f"UNEXPLAINED: `{k}` is written and never read, and the baseline does not say "
                  f"why that is intended -- edit {BASELINE.name}", file=sys.stderr)
        return 1
    print(f"page contract holds -- {len(now['dead_reads'])} known dead read(s), "
          f"{len(now['written_never_read'])} known written-never-read, no growth")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
