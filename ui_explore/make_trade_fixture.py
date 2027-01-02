#!/usr/bin/env python3
"""Compose the Trade Calculator's fixtures by running the REAL producers over a synthetic league.

`#497` built the pricing half of these from the committed chart alone. `#498` added the ROSTER
FIT read, which needs rosters: depth is a comparison against the rest of the league, so a
fixture with one seated team would give every position a peer list of one and rate nothing
honestly. `data/sleeper_snapshots/` is empty on a fresh clone, so the league here is synthetic,
which `CLAUDE.md` sanctions: "Build synthetic snapshots from real capture ids instead."

WHAT IS REAL AND WHAT IS COMPOSED. The PLAYERS are real -- every id comes from
`build_players_db_from_capture` and every price from a real `DataMerger` over the committed
Draft Sharks exports. The LEAGUE is composed: twelve seats dealt round-robin from the capture's
own offensive players, which is what gives each position a real spread of peer rooms.

BOTH RATEABLE AND UNRATEABLE ROOMS ARE REACHED, AND NEITHER IS FAKED. `depth_rating` returns
None when no team in the league has a cell at that position, so an offensive league that is
handed a defender has a genuinely unrateable room -- Fred Warner prices at LB off the Dynasty
Rankings and nobody here rosters a linebacker. That is a real state of a real league, not a
constructed one, and it is the state `#438` is about: a room nothing could rate must not render
like a healthy one.

    python3 ui_explore/make_trade_fixture.py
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
import trade_pricing as tp

LEAGUE = "The Dynasty Collective"
TEAMS = 12
ME = 1
#: Players per seat. Enough that a room has more than one occupant at the positions the trade
#: touches -- a league of one-deep rooms makes every trade a rung change and tells you nothing.
PER_TEAM = 14

#: The trade, typed the way the owner would type it, and CHOSEN so the two reads DISAGREE.
#: Searched rather than invented: sending the best receiver and a first for three cheaper
#: pieces comes back `material` and `unfavorable` on price while moving two thin rooms up a
#: rung, which is the state the owner's standing rule is about -- "there are going to be
#: multiple valid options, which means that not taking the engine's #1 isn't inherently
#: wrong". An agreeing trade was the first thing this fixture rendered and it makes the
#: synthesis look like a summary instead of a finding.
#:
#: It also carries every LINE state in one page: chart prices, a Dynasty Rankings fallback, a
#: future pick, a consideration, and a defender at a position nobody in this league rosters.
SEND = "Ja'Marr Chase\n" + tp.pick_label(2027, 1)
RECEIVE = "Trey McBride\nTony Pollard\nFred Warner\n$25 FAAB"
#: The one-side-unpriced arm: a real name against two that match nothing.
HALF_SEND = "Trey McBride"
HALF_RECEIVE = "Zzzz Notaplayer\nQqqq Alsonot"


def snapshot(players_db, now: float) -> dict:
    """Twelve seats dealt round-robin from the capture's offensive players."""
    ids = [pid for pid, row in players_db.items()
           if (row or {}).get("position") in ("QB", "RB", "WR", "TE")][:TEAMS * PER_TEAM]
    rosters = [{"roster_id": i, "owner_id": f"u{i}", "players": ids[i - 1::TEAMS],
                "starters": [], "settings": {"wins": 0, "losses": 0}}
               for i in range(1, TEAMS + 1)]
    return {
        "synced_at": now,
        "league": {"league_id": "TRADEFIX", "name": LEAGUE, "total_rosters": TEAMS,
                   "roster_positions": ["QB", "RB", "RB", "WR", "WR", "TE", "FLEX",
                                        "BN", "BN", "BN"],
                   "scoring_settings": {"rec": 1.0},
                   "settings": {"num_teams": TEAMS, "type": 2}},
        "rosters": rosters,
        "users": [{"user_id": f"u{i}", "display_name": f"Team {i}"} for i in range(1, TEAMS + 1)],
        "nfl_state": {"week": 1, "season": "2026"},
    }


def frame(trade, why, fit, fit_why):
    """The page's fixture. NO `league_id` (`#490`, `#497`): a standalone file must not grow a
    form that submits to a route no file can reach."""
    return {"league_name": LEAGUE, "trade": trade, "trade_why": why,
            "trade_fit": fit, "trade_fit_why": fit_why}


def main():
    merger = dm.DataMerger()
    assert merger.is_trade_values_loaded, "no chart loaded; this fixture would be invented"
    players_db, _prov = rdb.build_players_db_from_capture()
    snap = snapshot(players_db, time.time())
    owner = f"u{ME}"

    priced, why = ls.trade_from(merger, SEND, RECEIVE, snap=snap)
    assert priced and not why, why
    fit, fit_why = ls.trade_fit_from(snap, players_db, merger, priced, owner_id=owner)
    assert fit and not fit_why, fit_why

    half, why2 = ls.trade_from(merger, HALF_SEND, HALF_RECEIVE, snap=snap)
    assert half and not why2, why2
    half_fit, half_fit_why = ls.trade_fit_from(snap, players_db, merger, half, owner_id=owner)

    nothing, why3 = ls.trade_from(merger, "", "", snap=snap)
    assert nothing is None and why3 == tp.WHY_NOTHING_ASKED, (nothing, why3)
    none_fit, none_fit_why = ls.trade_fit_from(snap, players_db, merger, nothing,
                                               owner_id=owner)
    assert none_fit is None and none_fit_why, "the resting arm must carry a reason"

    files = {
        "trade_fixture.json": frame(priced, "", fit, fit_why),
        "trade_unpriced_fixture.json": frame(half, "", half_fit, half_fit_why),
        "trade_none_fixture.json": frame(None, why3, none_fit, none_fit_why),
    }
    for name, fx in files.items():
        assert "league_id" not in fx, name
        (HERE / name).write_text(json.dumps(fx, indent=2, sort_keys=True) + "\n")
        print(f"{name}  trade={'set' if fx['trade'] else 'None'}  "
              f"fit={fx['trade_fit']['verdict'] if fx['trade_fit'] else 'None'}")

    # ---- ABSOLUTE CHECKS. Not a restatement of the arms above (`#490` arm K): every state the
    # page draws must actually occur across the committed fixtures, or the page has branches
    # nothing has ever rendered.
    rows = [r for fx in files.values() for side in ("send", "receive")
            for r in ((fx["trade"] or {}).get(side) or [])]
    for label, hits in (("priced", [r for r in rows if r["value"] is not None]),
                        ("consideration", [r for r in rows if r["consideration"]]),
                        ("unmatched", [r for r in rows if r["value"] is None
                                       and not r["consideration"] and not r["ambiguous"]])):
        assert hits, f"no committed fixture row reaches the {label} state"
        print(f"  line state {label}: {len(hits)}")

    reads = [r for fx in files.values() if fx["trade_fit"]
             for r in fx["trade_fit"]["positions"]]
    rateable = [r for r in reads if r["rateable"]]
    unrateable = [r for r in reads if not r["rateable"]]
    assert rateable, "no committed fixture rates a single position room"
    assert unrateable, ("no committed fixture reaches an UNRATEABLE room -- the one state "
                        "`#438` is about would render on no page")
    moved = [r for r in rateable if r["shift"]]
    assert moved, "no committed fixture moves a room a rung, so the arrow renders nowhere"
    print(f"  fit reads: {len(rateable)} rateable ({len(moved)} changed rung), "
          f"{len(unrateable)} unrateable")
    verdicts = {fx["trade_fit"]["verdict"] for fx in files.values() if fx["trade_fit"]}
    print(f"  verdicts reached: {sorted(v or 'none' for v in verdicts)}")

    # THE SYNTHESIS MUST REACH ITS DISAGREEMENT BRANCH on a committed page. It is the one
    # sentence that says the two reads are not two halves of one answer, and a fixture where
    # they agree renders it as a summary -- which is exactly the reading `overall_synthesis`
    # exists to refuse.
    import trade_fit as tf
    syn = [tf.overall_synthesis(tf.raw_verdict((fx["trade"] or {}).get("balance") or {}),
                                (fx["trade_fit"] or {}).get("verdict"))
           for fx in files.values()]
    said = [x for x in syn if x]
    assert said, "no committed page carries a synthesis at all"
    assert any("different directions" in x for x in said), (
        f"no committed page reaches the DISAGREEMENT branch; got {said}")
    print(f"  synthesis: {said}")


main()
