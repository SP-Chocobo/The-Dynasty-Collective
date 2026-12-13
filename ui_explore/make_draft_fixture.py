#!/usr/bin/env python3
"""Compose the Draft Room's fixtures by running the REAL producer over a synthetic draft.

`#397`. `data/sleeper_snapshots/` is empty on a fresh clone and no committed capture carries a
draft, so the league here is synthetic -- which `CLAUDE.md` sanctions: "Build synthetic
snapshots from real capture ids instead."

WHAT IS REAL AND WHAT IS NOT, stated because the distinction is this file's value. The PLAYERS
are real: every id comes from `build_players_db_from_capture`'s 6,594-row universe, priced by a
real `DataMerger` against real season projections from the same capture, which is the fixture
discipline `.claude/skills/engine-measurement` exists to enforce. The LEAGUE and the DRAFT ORDER
are composed -- twelve seats, three rounds, seven picks made -- and stamped as composed.

ONE SNAPSHOT PRODUCES BOTH HALVES. `from_snapshot` makes the page's chrome and
`draft_board_from` makes the board, from the SAME dict. `#383`'s matchup fixture pairs two
separately-captured seats and has to stamp the pairing as constructed; here that is avoidable,
and a fixture whose header names one league while its board prices another is a page that
cannot be read.

    python3 ui_explore/make_draft_fixture.py
"""
import json
import pathlib
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import data_merger as dm
import live_source as ls
import run_draft_battery as rdb

OUT = HERE / "draft_fixture.json"
OUT_NONE = HERE / "draft_none_fixture.json"

TEAMS = 12
ROUNDS = 3
PICKS_MADE = 7            #: mid-first-round: seat 9 is one pick away, so `waiting_picks` is 1
ME = 9
#: HOW OLD THE PICKS ARE WHEN THIS FIXTURE IS MADE. The page's whole staleness claim is about
#: this gap, and a fixture at zero seconds would let the gate pass on a page that never
#: rendered an age.
#:
#: MEASURED FROM A REAL CLOCK, not a fixed constant, and the first draft used a constant --
#: `NOW = 1765000000.0` with `pulled_at = NOW - 90`. `picks_age_seconds` is the distance from
#: `pulled_at` to the real present, so the committed page rendered **"pulled 535339m ago"**: a
#: year, on picks the fixture says are ninety seconds old. A fixed fake clock cannot carry a
#: real age.
#:
#: The cost is that `synced_at` and `draft_picks_at` differ between runs of this script, and
#: so does the age by a few seconds: it is measured when `draft_board_from` runs, which is
#: after the universe is loaded and the board is priced, so the rendered figure is this
#: constant PLUS that cost. It lands in whole minutes and reads the same across runs. The raw
#: timestamps are rendered by nothing.
PULLED_AGO = 90.0


def snapshot(players_db, season, with_draft: bool, now: float) -> dict:
    ids = [p for p, r in players_db.items()
           if (r or {}).get("position") in ("QB", "RB", "WR", "TE")][:60]
    rosters = [{"roster_id": i, "owner_id": f"u{i}", "players": [], "starters": []}
               for i in range(1, TEAMS + 1)]
    draft = {"draft_id": "dFIX", "status": "drafting", "type": "snake", "season": "2026",
             "start_time": 1, "settings": {"rounds": ROUNDS},
             "draft_order": {f"u{i}": i for i in range(1, TEAMS + 1)}}
    picks = [{"player_id": ids[i], "roster_id": (i % TEAMS) + 1, "round": 1, "pick_no": i + 1}
             for i in range(PICKS_MADE)]
    snap = {
        "synced_at": now,
        "league": {"league_id": "FIX", "name": "Probe Dynasty", "total_rosters": TEAMS,
                   "roster_positions": ["QB", "RB", "RB", "WR", "WR", "TE", "FLEX",
                                        "BN", "BN", "BN"],
                   "scoring_settings": {"rec": 1.0},
                   "settings": {"num_teams": TEAMS, "type": 2}},
        "rosters": rosters,
        "users": [{"user_id": f"u{i}", "display_name": f"Team {i}"} for i in range(1, TEAMS + 1)],
        "nfl_state": {"week": 1, "season": "2026"},
        "season_projections": season,
    }
    if with_draft:
        snap.update({"drafts": [draft], "draft_picks": picks, "draft_picks_for": "dFIX",
                     "draft_picks_at": now - PULLED_AGO, "draft_error": None})
    else:
        # SLEEPER LISTS NO DRAFT. Not a failure, and not the same thing as a snapshot taken
        # before the capture existed -- `draft_from` keeps those apart and so must this pair.
        snap.update({"drafts": [], "draft_picks": None, "draft_picks_for": None,
                     "draft_picks_at": None, "draft_error": None})
    return snap


def compose(with_draft: bool) -> dict:
    merger = dm.DataMerger()
    players_db, prov = rdb.build_players_db_from_capture()
    season = rdb.season_projections_from_capture()
    snap = snapshot(players_db, season, with_draft, time.time())
    fx, _report = ls.from_snapshot(snap, players_db, {}, owner_id=f"u{ME}",
                                   capture_prov=prov, merger=merger)
    board, why = ls.draft_board_from(snap, players_db, merger, owner_id=f"u{ME}")
    fx["draft_board"] = board
    fx["draft_board_why"] = why
    prov_out = dict(fx.get("_provenance") or {})
    basis = dict(prov_out.get("basis") or {})
    basis["draft_board"] = (
        "REAL PLAYERS, REAL PRICING, COMPOSED LEAGUE -- every player id comes from the "
        "capture-backed 6,594-row universe and is priced by a real DataMerger against season "
        "projections from the same capture. The twelve seats, the three rounds and the seven "
        "picks made are this script's; no committed capture carries a draft"
        if with_draft else
        "ABSENT -- this fixture is the no-draft case, which is what most leagues look like "
        "most of the year. The reason on the page is the producer's own")
    prov_out["basis"] = basis
    fx["_provenance"] = prov_out
    return fx


def main() -> int:
    loud = compose(True)
    quiet = compose(False)

    board = loud["draft_board"]
    if board is None:
        raise SystemExit(f"the board did not build: {loud['draft_board_why']}")
    # THE FIXTURE MUST CONTAIN THE CASES ITS GATES CLAIM TO CHECK (`#352`).
    if board["is_my_turn"]:
        raise SystemExit("this fixture is on my own clock; it exists to show a WAIT, and the "
                         "waiting-picks claim would be untestable")
    if not board["waiting_picks"]:
        raise SystemExit("nothing is between me and my pick, so the wait is not exercised")
    age = board.get("picks_age_seconds")
    if age is None or not (PULLED_AGO - 5 <= age <= PULLED_AGO + 60):
        raise SystemExit(f"the picks' age is {age}, not about {PULLED_AGO:.0f}s -- the page's "
                         f"staleness claim would render a figure this script did not intend")
    labels = {c["necessity_label"] for c in board["candidates"]}
    if len(labels) < 2:
        raise SystemExit(f"every candidate shares one necessity label ({labels}); the page "
                         f"cannot demonstrate that the engine distinguishes them")
    if not any(c.get("team_acquisition_value") is not None for c in board["candidates"]):
        raise SystemExit("no candidate is priced, so no option can be costed")
    if quiet["draft_board"] is not None or not quiet["draft_board_why"]:
        raise SystemExit("the no-draft fixture carries a board, or carries no reason")

    OUT.write_text(json.dumps(loud, indent=1, sort_keys=True, default=str) + "\n")
    OUT_NONE.write_text(json.dumps(quiet, indent=1, sort_keys=True, default=str) + "\n")
    for path in (OUT, OUT_NONE):
        print(f"{path}  {len(path.read_text()):,} bytes")
    print(f"pick {board['pick_label']}  waiting {board['waiting_picks']}  "
          f"{len(board['candidates'])} candidates  labels={sorted(labels)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
