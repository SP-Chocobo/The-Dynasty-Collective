#!/usr/bin/env python3
"""Compose the Matchup room's fixture from two COMMITTED seat fixtures.

`#383`. A fixture, like every other here, must be REPRODUCIBLE from inputs that are in the
tree -- `#332` cost a corrupted page when one builder was handed another's fixture, and the
answer each time has been that a builder gets its own file and a script makes that file.

WHY A COMPOSITION AND NOT A CAPTURE. The seat fixtures come from replaying a recorded draft,
which produces twelve rosters in one league and no matchup schedule -- a replayed draft has no
week, so it has no pairing either. Pairing two of those seats is therefore a CONSTRUCTION, and
it is stamped as one in `_provenance.basis.opponent` rather than presented as a measured
matchup. The live path measures it for real (`live_source.opponent_from` reads Sleeper's own
`matchups`); this file exists so the page can be built and tested without a league.

Both halves are real priced rosters from the same replayed league, so the comparison the page
draws is between two genuinely-priced sides -- which is the property the page is about.

    python3 ui_explore/make_matchup_fixture.py
"""
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import lineup_optimizer as lo
MINE = HERE / "seats" / "seat01.json"
THEIRS = HERE / "seats" / "seat07.json"
OUT = HERE / "matchup_fixture.json"
OUT_BYE = HERE / "matchup_bye_fixture.json"


def lineup_options(fx: dict) -> dict | None:
    """`#385`. `slot_alternatives` over MY roster, computed HERE because a fixture is data and
    the page that reads it must derive nothing (`#338`).

    The rows arrive from `#351`'s capture with `eligible` as a sorted LIST, and the solver
    intersects it as a set, so it is converted back here. That round trip is the price of a
    fixture being JSON, and doing it at the boundary -- rather than teaching the solver to
    accept both -- keeps one shape inside the engine.
    """
    rows = fx.get("roster") or []
    positions = (fx.get("league") or {}).get("roster_positions") or []
    if not rows or not positions:
        return None
    return lo.slot_alternatives([dict(r, eligible=set(r.get("eligible") or ())) for r in rows],
                                positions)


def compose(mine: dict, theirs: dict) -> dict:
    out = dict(mine)
    out["lineup_options"] = lineup_options(mine)
    out["opponent"] = {
        "roster_id": (theirs.get("_provenance") or {}).get("seat"),
        "team": theirs.get("team"),
        "roster": theirs.get("roster") or [],
    }
    # EMPTY, because there IS an opponent. `opponent_why` carries a reason only when
    # `opponent` is None; a reason beside a present opponent would be a contradiction, and the
    # page reads one or the other, never both.
    out["opponent_why"] = ""
    prov = dict(out.get("_provenance") or {})
    basis = dict(prov.get("basis") or {})
    basis["opponent"] = (
        "CONSTRUCTED -- seat 7 of the same replayed league, paired with seat 1 by this script. "
        "A replayed draft has no week and therefore no schedule, so no pairing can be measured "
        "from it. The live path measures the real one from Sleeper's own `matchups` via "
        "`live_source.opponent_from`; both rosters here are genuinely priced")
    prov["basis"] = basis
    out["_provenance"] = prov
    return out


#: The reason a bye carries, WORD FOR WORD from `live_source.opponent_from`. Copied here
#: rather than paraphrased so the committed bye page shows the string the live path actually
#: produces -- a fixture that invents a friendlier wording is a fixture that tests nothing
#: about what the owner will read (`#332`'s family: a builder fed a plausible-looking input).
BYE_REASON = ("no single roster is paired with yours this week \u2014 a bye, an unpaired "
              "roster, or a schedule this snapshot caught mid-generation")


def compose_bye(mine: dict) -> dict:
    """The SAME roster with nobody to play. Half the league is on a bye in any week that has
    one, so this is the common branch, not an edge case -- and it is the branch most likely to
    render a blank where a reason belongs."""
    out = dict(mine)
    out["lineup_options"] = lineup_options(mine)
    out["opponent"] = None
    out["opponent_why"] = BYE_REASON
    prov = dict(out.get("_provenance") or {})
    basis = dict(prov.get("basis") or {})
    basis["opponent"] = ("ABSENT -- this fixture is the bye case. The reason is copied verbatim "
                         "from live_source.opponent_from so the page shows the string the live "
                         "path produces")
    prov["basis"] = basis
    out["_provenance"] = prov
    return out


def main() -> int:
    mine = json.loads(MINE.read_text())
    theirs = json.loads(THEIRS.read_text())
    if mine.get("team") == theirs.get("team"):
        raise SystemExit("both halves name the same team; a roster cannot play itself")
    OUT.write_text(json.dumps(compose(mine, theirs), indent=1, sort_keys=True) + "\n")
    OUT_BYE.write_text(json.dumps(compose_bye(mine), indent=1, sort_keys=True) + "\n")
    for path in (OUT, OUT_BYE):
        print(f"{path}  {len(path.read_text()):,} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
