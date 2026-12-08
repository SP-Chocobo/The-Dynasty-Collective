#!/usr/bin/env python3
"""Compose the League room's two fixtures from the twelve COMMITTED seat fixtures.

`#389`. Same discipline as `#383`'s matchup fixture and for the same reason (`#332`): a builder
gets its OWN file, and a script in the tree makes that file from inputs in the tree.

WHAT IS REAL HERE AND WHAT IS CONSTRUCTED, stated because the distinction is the whole value of
this file. The twelve team identities are real -- they come from replaying a recorded draft. The
RECORDS ARE NOT: a replayed draft plays no games, so every seat carries `record: None` and
Sleeper's `settings.wins` has nowhere to come from. The records below are therefore composed,
and they are stamped as composed in `_provenance.basis.standings`.

THE ROWS THEMSELVES ARE NOT COMPOSED. This script builds a snapshot in Sleeper's own shape and
runs it through `live_source.standings_from` -- the real producer, the real `team_standings`
reads off `settings`, the real `standings_ranks`. So the fixture's rows are exactly what the
live path emits, including the decimal-points recombination and the shared ranks; only the
input records are invented. A fixture built by hand-writing the output rows would have tested
the page against a shape nothing produces, which is the `#332` defect with the arrow reversed.

AND THE ABSENCE REASON IS NOT COPIED. `#383`'s bye fixture copies its reason verbatim from the
producer and documents the copy; here the no-record snapshot is simply run through the producer
too, so there is no second copy of the string to drift (`#126`).

    python3 ui_explore/make_league_fixture.py
"""
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import live_source as ls
import league_standings

SEATS = HERE / "seats"
MINE_SEAT = 1
OUT = HERE / "league_fixture.json"
OUT_NOGAMES = HERE / "league_nogames_fixture.json"

#: roster_id -> (wins, losses, ties, fpts, fpts_decimal, fpts_against, fpts_against_decimal).
#: COMPOSED, and composed to exercise the three things the page is about rather than to look
#: like a plausible season:
#:
#:   * SEAT 1 IS MINE AND IT IS THE UNLUCKY TEAM -- 8th by wins, 1st by points. That divergence
#:     is the one claim this room adds over Sleeper's own standings screen, so the fixture must
#:     contain one; a fixture where the two orderings agree would render a page that looks
#:     correct and demonstrates nothing.
#:   * SEATS 2 AND 4 ARE TIED AT 9 WINS and separated by points, so `rank_by_wins` SHARES a
#:     value across two rows while the table's own order does not. That is the case the
#:     footer explains, and it is the case a reader would otherwise read as an off-by-one.
#:   * SEAT 7 HAS NO SETTINGS BLOCK AT ALL, so its row carries `None` through the table and
#:     `has_displayable_record` marks it. `#187`: a roster with no record is not a roster at
#:     0-0, and this is the fixture that makes the page prove it keeps them apart.
#:   * SEAT 9 REPORTS WINS AND LOSSES AND NO `ties` (`t` is None below, so the key is omitted
#:     rather than set). `#391`: this case was NOT in the fixture when `#389` shipped, and its
#:     absence is exactly why no gate caught the defect -- the room read `has_record`, which
#:     requires all three fields, as its display gate, so a league that reports no ties had its
#:     ENTIRE table refused under a reason that was false. The fixture enumerated "has a
#:     record" and "has no record" because those were the two branches I thought of; the
#:     absence contract has a third, and a fixture built from the branches you enumerated
#:     cannot find the one you did not.
RECORDS = {
    1:  (5,  8, 0, 1538, 40, 1455, 10),
    2:  (9,  4, 0, 1402, 10, 1301, 55),
    3:  (3, 10, 0, 1120, 55, 1388, 20),
    4:  (9,  4, 0, 1455, 20, 1288, 75),
    5:  (7,  6, 0, 1388,  0, 1340, 30),
    6:  (6,  7, 0, 1290, 75, 1355, 85),
    8:  (8,  5, 0, 1310,  0, 1266, 40),
    9:  (4,  9, None, 1205, 40, 1402, 65),   # `#391`: wins and losses, no `ties` key at all
    10: (7,  6, 0, 1366, 80, 1333, 15),
    11: (2, 11, 0, 1098, 25, 1420, 50),
    12: (10, 3, 0, 1420, 90, 1210, 95),
}


def seat(n: int) -> dict:
    return json.loads((SEATS / f"seat{n:02d}.json").read_text())


def snapshot(with_records: bool) -> dict:
    """The twelve seats as Sleeper's own `rosters` + `users` payload.

    `owner_id` is the seat's own number as a string, and `users` carries a matching
    `display_name` taken from the seat fixture -- so `sleeper_client.roster_owner_names`
    resolves every team by the same path the live read uses, rather than this script handing
    `team_standings` a name map it built itself.
    """
    rosters, users = [], []
    for n in range(1, 13):
        fx = seat(n)
        roster = {"roster_id": n, "owner_id": str(n), "players": []}
        if with_records and n in RECORDS:
            w, l, t, pf, pfd, pa, pad = RECORDS[n]
            roster["settings"] = {"wins": w, "losses": l, "fpts": pf,
                                  "fpts_decimal": pfd, "fpts_against": pa,
                                  "fpts_against_decimal": pad}
            # OMITTED, NOT SET TO None. Sleeper either sends the field or does not; a key
            # present with a null is a third shape and this fixture is not claiming to have
            # seen one. `_reported` reads both as absent anyway, so the distinction costs
            # nothing here and keeps the fixture honest about what it is modelling.
            if t is not None:
                roster["settings"]["ties"] = t
        rosters.append(roster)
        users.append({"user_id": str(n), "display_name": fx.get("team")})
    return {"rosters": rosters, "users": users}


def compose(with_records: bool) -> dict:
    mine = seat(MINE_SEAT)
    out = dict(mine)
    rows, why = ls.standings_from(snapshot(with_records),
                                  {"roster_id": MINE_SEAT})
    out["standings"], out["standings_why"] = rows, why

    # `#126`: THE FIXTURE MUST NOT DISAGREE WITH ITSELF. The seat carries `record: None`
    # because a replayed draft plays no games, and the composed standings give my roster a
    # record -- two statements about one fact, which is how a fixture teaches a page to render
    # a contradiction. `record` is rewritten from MY OWN composed row, by the same `f"{w}-{l}"`
    # spelling `live_source.from_snapshot` uses, so the two agree by construction here exactly
    # as they agree by construction in the live read, where both come off `mine["settings"]`.
    my_row = next((r for r in (rows or []) if r.get("mine")), None)
    if my_row is not None and league_standings.has_displayable_record(my_row):
        out["record"] = f"{my_row['wins']}-{my_row['losses']}"
    else:
        out["record"] = None

    prov = dict(out.get("_provenance") or {})
    basis = dict(prov.get("basis") or {})
    basis["standings"] = (
        "COMPOSED RECORDS, REAL PRODUCER -- the twelve teams are a real replayed league and it "
        "played no games, so `settings.wins` is invented by ui_explore/make_league_fixture.py. "
        "The rows are not: they come from live_source.standings_from over a snapshot in "
        "Sleeper's own shape, so the ranks, the decimal-points recombination and the "
        "no-record row are the live path's own output"
        if with_records else
        "ABSENT -- this fixture is the no-record case, which is what a real preseason snapshot "
        "looks like. The reason on the page comes from running the producer, not from copying "
        "its wording")
    basis["record"] = ("COMPOSED -- rewritten from my own composed standings row so the "
                       "fixture does not state two different records for one roster"
                       if out["record"] else
                       "ABSENT -- a replayed draft plays no games, so no record exists")
    prov["basis"] = basis
    out["_provenance"] = prov
    return out


def main() -> int:
    loud = compose(True)
    quiet = compose(False)

    rows = loud["standings"]
    if not rows or len(rows) != 12:
        raise SystemExit(f"expected 12 standings rows, got {rows and len(rows)}")
    # THE FIXTURE MUST CONTAIN THE CASES IT CLAIMS TO. A fixture that quietly stops exercising
    # the divergence, the shared rank or the absent row would leave three gates passing over
    # a page that no longer demonstrates any of them (`#352`).
    mine = next(r for r in rows if r["mine"])
    if mine["rank_by_wins"] == mine["rank_by_points"]:
        raise SystemExit("my row's two ranks agree; this fixture exists to show them diverging")
    wins_ranks = [r["rank_by_wins"] for r in rows if r["rank_by_wins"] is not None]
    if len(wins_ranks) == len(set(wins_ranks)):
        raise SystemExit("no two rows share a `rank_by_wins`; the tie case is not exercised")
    if not any(not league_standings.has_displayable_record(r) for r in rows):
        raise SystemExit("every row has a record; the absent-row case is not exercised")
    # `#391`: the third branch of the absence contract -- a record that CAN be shown and
    # cannot be summed. Its absence from this fixture is what let `#389` ship the defect.
    partial = [r for r in rows
               if league_standings.has_displayable_record(r) and not league_standings.has_record(r)]
    if not partial:
        raise SystemExit("no row reports wins and losses without ties; the case `#391` was "
                         "about is not exercised and its gates guard nothing")
    if quiet["standings"] is not None or not quiet["standings_why"]:
        raise SystemExit("the no-record fixture carries a table, or carries no reason")

    OUT.write_text(json.dumps(loud, indent=1, sort_keys=True) + "\n")
    OUT_NOGAMES.write_text(json.dumps(quiet, indent=1, sort_keys=True) + "\n")
    for path in (OUT, OUT_NOGAMES):
        print(f"{path}  {len(path.read_text()):,} bytes")
    print(f"mine: {mine['team']}  {mine['wins']}-{mine['losses']}-{mine['ties']}  "
          f"wins#{mine['rank_by_wins']}  points#{mine['rank_by_points']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
