#!/usr/bin/env python3
"""`#461`: how fast value falls off in a 16-team, 20-starter dynasty league.

    python3 run_falloff_probe.py            # the owner's league and its control
    python3 run_falloff_probe.py --json     # the same, as data

THE QUESTION, in the owner's words on 2026-12-27: *"holy crap does value fall off fast"*, said
after mocking the 16-team 10-offense/10-defense league that drafts in spring 2027. The answer
is in `#461`; this file is HOW, not WHAT, so that the numbers can be re-derived rather than
re-remembered -- and re-run against this league's REAL scoring once it is known.

WHAT IS MEASURED, AND WHY IT IS `bpa`. `_scale_vor_to_bpa`'s own docstring: *"bpa IS vor: real
projected points above this position's replacement level. No reference, no rescale, no clip."*
So it is in POINTS, it is comparable across positions, and it is what a pick actually BUYS --
a player priced at replacement is worth nothing a drafter could not have had for free. Raw
`projected_points` would measure the player pool; `bpa` measures the league.

AND IT IS MEASURED PER ROUND, NOT PER RANK. Rank is not what a drafter feels. In a snake with
T teams your next turn is about 2T picks away, so "what is left when it is my turn again" is
the board at ranks T, 2T, 3T -- and comparing two league SHAPES over the same pool is the only
way to say a falloff is about this league rather than about the players in it.

THE CONTROL IS THE POINT. One process, one code version, one universe, one merger construction
per format; only `roster_positions` and `total_rosters` differ. Without it "value falls off
fast" is unfalsifiable -- every draft board falls off.

`replacement_level_capped` IS NOT A LEVEL. It is a BOOLEAN saying whether the level was capped,
and the first pass of this probe read it as points and printed `0.0` for all seven positions:
a plausible number about something else, which is the whole subject of
`.claude/skills/engine-measurement`. The levels are OBSERVED from `replacement_levels` through
a spy tagged FROM ITS ARGUMENTS (`#222`), never from call order -- that function runs many
times per board with different meanings, and the pre-draft ANCHOR call may not fire at all
because `_ANCHOR_CACHE` answers it.

A CROSS-CHECK RUNS EVERY TIME, and it is cheap because `bpa` is points above replacement: for
every position, `projected_points - bpa` must equal the level the spy captured. It agreed to
0.1 on all seven at `#461`. A probe whose two independent readings of one quantity disagree
has found something before it reports anything.

TWO LIMITS, STATED BECAUSE THEY BOUND EVERY NUMBER THIS PRINTS:

  * THE BOARD IS PRE-DRAFT. `picks=[]`, nobody taken. The falloff a drafter lives through also
    depends on WHO comes off, and drafters do not take in surplus order.
  * THE SCORING IS AN ASSUMPTION. This league's own rulebook is not known, so the capture's
    real settings are used with `rec: 1.0`. IDP scoring especially could move the defensive
    numbers, and `--scoring` exists to replace it.
"""
from __future__ import annotations

import json
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import data_merger as dm
import draft_battery as db
import draft_room as dr
import draft_strategy as ds
import pick_synthesis as ps
import run_draft_battery as rdb

#: The owner's league, 2026-12-27: "16 team, 10 offense slots, 10 defense slots" and
#: "Qb, 2rb, 2 wr, 1 te, 3 flex, 1 sf, 2 dl, 2 lb, 2 db, 4 idp flex".
OWNER_SLOTS = ["QB", "RB", "RB", "WR", "WR", "TE", "FLEX", "FLEX", "FLEX", "SUPER_FLEX",
               "DL", "DL", "LB", "LB", "DB", "DB",
               "IDP_FLEX", "IDP_FLEX", "IDP_FLEX", "IDP_FLEX"]

#: THE CONTROL: an ordinary shallow league, same pool, same process.
CONTROL_SLOTS = ["QB", "RB", "RB", "WR", "WR", "TE", "FLEX"]

#: The rounds reported. Round N's first pick is board rank N x teams, so these are "what is
#: still on the board when my turn comes round again".
ROUNDS = (1, 2, 3, 4, 6, 8, 12, 16, 20)

POSITIONS = ("QB", "RB", "WR", "TE", "DL", "LB", "DB")

#: How far apart the spy's level and `points - bpa` may sit before the probe calls it a
#: disagreement. A tenth of a point is rounding; anything more is two different quantities.
CROSS_CHECK_TOLERANCE = 0.6


class Observed:
    """The engine's own numbers, captured rather than recomputed (`#222`)."""

    def __init__(self):
        self.boards, self.levels = [], []
        self._board, self._levels = dr.compute_draft_board, dr.replacement_levels

    def __enter__(self):
        dr.compute_draft_board = self._board_spy
        dr.replacement_levels = self._levels_spy
        return self

    def __exit__(self, *exc):
        dr.compute_draft_board, dr.replacement_levels = self._board, self._levels
        return False

    def _board_spy(self, *a, **k):
        out = self._board(*a, **k)
        self.boards.append(out)
        return out

    def _levels_spy(self, *a, **k):
        out = self._levels(*a, **k)
        bound = dict(zip(("pool", "value_col", "roster_positions", "num_teams"), a))
        self.levels.append((tag_of({**bound, **k}), dict(out)))
        return out


def tag_of(kw: dict) -> str:
    """WHICH call this is, derived from its ARGUMENTS and never from call order (`#222`).

    Order is an implementation detail a cache can change, and `replacement_levels` answers a
    different question on each of its calls."""
    if kw.get("remaining_demand") is None and kw.get("flex_occupancy") is not None:
        return "ANCHOR(predraft, full pool)"
    if kw.get("value_col") == "trade_value":
        return "LIVE(trade_value)"
    return f"LIVE({kw.get('value_col')}, remaining pool)"


def league_of(slots, teams, name, scoring):
    return {"league_id": f"PROBE_{name}", "name": name,
            "roster_positions": list(slots) + ["BN"] * 10,
            "scoring_settings": scoring,
            "total_rosters": teams, "settings": {"type": 2}}


def measure(slots, teams, name, players_db, season, scoring):
    """One league shape, one board, and what the engine says about its falloff."""
    league = league_of(slots, teams, name, scoring)
    # A FRESH MERGER PER FORMAT. `set_league_format` MUTATES it and picks a different rankings
    # export; reusing one across shapes is how the battery once drafted 32 formats from one
    # file and came back byte-identical.
    merger = dm.DataMerger()
    merger.set_league_format(db.league_format_hint(league))
    order = ds.generate_pick_order([str(i) for i in range(1, teams + 1)],
                                   len(league["roster_positions"]), "snake")
    with Observed() as seen:
        started = time.time()
        ps.build_snapshot(merger, players_db, [], order, 0, "1", league,
                          pick_label="1.01", mode="balanced",
                          sleeper_projections=season,
                          sleeper_basis=dr.SLEEPER_BASIS_SEASON_SUM)
        seconds = time.time() - started
        board = seen.boards[-1]
        levels = next((lv for tag, lv in reversed(seen.levels)
                       if tag.startswith("LIVE(_points")), {})

    priced = [r for r in board if r.get("bpa") is not None]
    # `#187`: a measured zero or negative surplus is MEASURED. Counted apart from unpriced.
    startable = sorted([r for r in priced if (r.get("bpa") or 0.0) > 0],
                       key=lambda r: -(r.get("bpa") or 0.0))

    cross_check = []
    for pos, level in sorted(levels.items()):
        row = next((r for r in startable if r.get("position") == pos), None)
        if row is None or row.get("projected_points") is None:
            continue
        implied = float(row["projected_points"]) - float(row["bpa"])
        cross_check.append({"position": pos, "spy": round(float(level), 1),
                            "points_minus_bpa": round(implied, 1),
                            "agrees": abs(float(level) - implied) < CROSS_CHECK_TOLERANCE})

    def surplus_at(rank):
        return round(float(startable[rank - 1]["bpa"]), 1) if rank <= len(startable) else None

    by_position = {}
    for pos in POSITIONS:
        at = [r for r in startable if r.get("position") == pos]
        level = levels.get(pos)
        by_position[pos] = {
            "above_replacement": len(at),
            "per_team": round(len(at) / teams, 2) if teams else None,
            "replacement_points": None if level is None else round(float(level), 1),
            "top_surplus": round(float(at[0]["bpa"]), 1) if at else None,
            # The quartiles of the position's own startable room, so the SHAPE is visible
            # without printing every row.
            "quartiles": [round(float(at[min(len(at) - 1, int(len(at) * f))]["bpa"]), 1)
                          for f in (0.25, 0.5, 0.75)] if at else None,
        }

    starters = [s for s in slots if s != "BN"]
    return {
        "name": name, "teams": teams, "starters": len(starters),
        "starting_slots": len(starters) * teams,
        "seconds": round(seconds, 1), "board_rows": len(board), "priced": len(priced),
        "startable": len(startable),
        "startable_per_slot": round(len(startable) / (len(starters) * teams), 3),
        "rounds": {n: surplus_at(n * teams) for n in ROUNDS},
        "cross_check": cross_check,
        "by_position": by_position,
    }


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    as_json = "--json" in argv
    scoring = {**rdb.scoring_settings_from_capture(), "rec": 1.0}
    if "--scoring" in argv:
        scoring = json.loads(pathlib.Path(argv[argv.index("--scoring") + 1]).read_text())

    players_db, _prov = rdb.build_players_db_from_capture()
    season = rdb.season_projections_from_capture()

    results = [measure(OWNER_SLOTS, 16, "OWNER 16T / 20 starters", players_db, season, scoring),
               measure(CONTROL_SLOTS, 12, "CONTROL 12T / 7 starters", players_db, season,
                       scoring)]
    if as_json:
        print(json.dumps(results, indent=1))
        return 0

    print(f"universe {len(players_db)} players   season projections {len(season)}")
    for r in results:
        print(f"\n=== {r['name']}   board {r['board_rows']} rows, {r['priced']} priced, "
              f"{r['seconds']}s")
        print(f"    {r['startable']} above replacement for {r['starting_slots']} starting "
              f"slots ({r['startable_per_slot']} per slot)")
        bad = [c for c in r["cross_check"] if not c["agrees"]]
        print(f"    cross-check: {len(r['cross_check'])} positions, "
              f"{'ALL AGREE' if not bad else 'DISAGREE: ' + str(bad)}")
        first = r["rounds"][1]
        print(f"    {'round':>6} {'pick':>5} {'best surplus left':>18} {'of round 1':>11}")
        for n, value in r["rounds"].items():
            share = f"{value / first * 100:9.1f}%" if (value and first) else "        --"
            print(f"    {n:>6} {n * r['teams']:>5} {str(value):>18} {share:>11}")
        print(f"    {'pos':<5} {'above':>6} {'per team':>9} {'repl pts':>9} "
              f"{'top surplus':>12}   quartiles 25/50/75")
        for pos, d in r["by_position"].items():
            if not d["above_replacement"]:
                continue
            print(f"    {pos:<5} {d['above_replacement']:>6} {d['per_team']:>9} "
                  f"{str(d['replacement_points']):>9} {str(d['top_surplus']):>12}   "
                  f"{d['quartiles']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
