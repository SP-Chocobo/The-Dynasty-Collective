#!/usr/bin/env python3
"""Compose the Import Audit room's two fixtures by running the REAL producer over snapshots.

`#409`. `data/sleeper_snapshots/` is empty on a fresh clone, so the snapshots here are
synthetic -- which `CLAUDE.md` sanctions ("Build synthetic snapshots from real capture ids
instead"). Nothing in this room is priced, so no player universe is needed: an audit reports
what a SYNC brought back, and the shapes it reads are the ones `sleeper_client.sync_league`
writes -- `league`, `rosters`, `users`, `projection_request`, `projection_attempts`,
`season_projection_coverage`, `matchups`, `drafts`, `draft_picks`, `synced_at`.

TWO PAGES, AND THE SECOND IS NOT AN EDGE CASE. The loud one is a healthy import with one real
blemish; the quiet one is a league with no snapshot at all, which is what the owner sees before
the first sync of a newly tracked league and after a failed one. `#389` and `#397` both found
that the quiet page is the one most likely to render a blank where a reason belongs.

THE CLOCK IS REAL. `synced_at` is `time.time()` at composition, so `age_seconds` is a true
interval rather than one measured against a frozen fixture clock -- `#397` rendered
"pulled 535339m ago" on picks ninety seconds old by getting this wrong.

    python3 ui_explore/make_audit_fixture.py
"""
import json
import pathlib
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import live_source as ls

LOUD_OUT = HERE / "audit_fixture.json"
QUIET_OUT = HERE / "audit_none_fixture.json"


def loud_snapshot() -> dict:
    """A healthy import with ONE honest blemish: week 16 was asked for before Sleeper had
    published it, so an earlier attempt came back empty and the audit says `partial` rather
    than hiding it. A fixture where everything is green cannot show that the reason column
    works, and the reason column is the whole room."""
    return {
        "synced_at": time.time() - 9 * 60,
        "league": {
            "name": "The Dynasty Collective",
            "scoring_settings": {f"stat_{i}": 1.0 for i in range(31)},
            "roster_positions": ["QB", "RB", "RB", "WR", "WR", "TE", "FLEX", "FLEX",
                                 "SUPER_FLEX", "BN", "BN", "BN", "BN", "BN", "BN"],
        },
        "rosters": [{"roster_id": i, "owner_id": f"u{i}"} for i in range(1, 13)],
        "users": [{"user_id": f"u{i}", "display_name": f"Manager {i}"} for i in range(1, 13)],
        "projection_request": {"season": "2024", "week": 15, "season_type": "regular",
                               "count": 912},
        "projection_attempts": [
            {"season": "2024", "week": 16, "season_type": "regular", "count": 0},
            {"season": "2024", "week": 15, "season_type": "regular", "count": 912},
        ],
        "season_projection_coverage": {"weeks_answered": list(range(1, 18)),
                                       "weeks_failed": [18], "players": 1204, "error": None},
        "matchups": [{"roster_id": i, "matchup_id": (i + 1) // 2} for i in range(1, 13)],
        "drafts": [{"draft_id": "d_synthetic", "status": "complete"}],
        "draft_picks": [{"pick_no": n} for n in range(1, 181)],
        # `#410`. A snapshot written by a current sync carries this; one written before it does
        # not, and the room says different things about the two. The loud page shows the
        # CURRENT state, because a fixture that shows the stale one teaches a reader that the
        # app cannot do something it can.
        "players_summary": {"total": 6595,
                            "present": {"age": 6402, "injury_status": 311,
                                        "years_exp": 6388, "fantasy_positions": 6595}},
    }


def main() -> int:
    loud, why = ls.import_audit_from(loud_snapshot())
    assert why == "", f"the loud snapshot was refused: {why}"
    states = {r["state"] for r in loud["rows"]}
    # The maker checks that the fixture carries the cases its page claims to render (`#397`):
    # a green-only fixture proves nothing about the column that exists for the others.
    # `#410` changed what this can require. The loud page is now a HEALTHY current sync, so
    # `not captured` no longer appears on it -- that state belongs to a snapshot taken before
    # the players summary existed, and is covered by the producer's own tests rather than by
    # dressing the primary page as stale.
    assert {"arrived", "partial"} <= states, f"loud fixture is too clean: {states}"
    assert all(r["why"] for r in loud["rows"] if r["state"] != "arrived"), \
        "a non-arrived row carries no reason, which is the one thing this room may not do"
    LOUD_OUT.write_text(json.dumps(
        {"league_name": "The Dynasty Collective", "import_audit": loud, "import_audit_why": "",
         "_provenance": {"source": "synthetic", "format": "12T_superflex",
                         "composed": "ui_explore/make_audit_fixture.py"}}, indent=2) + "\n")

    none, none_why = ls.import_audit_from({})
    assert none is None and none_why, "the empty snapshot must refuse WITH a reason"
    QUIET_OUT.write_text(json.dumps(
        {"league_name": "The Dynasty Collective", "import_audit": None,
         "import_audit_why": none_why,
         "_provenance": {"source": "synthetic", "composed": "ui_explore/make_audit_fixture.py"}},
        indent=2) + "\n")

    for path in (LOUD_OUT, QUIET_OUT):
        print(f"{path}  {path.stat().st_size:,} bytes")
    print(f"states in the loud fixture: {sorted(states)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
