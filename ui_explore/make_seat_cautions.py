#!/usr/bin/env python3
"""`#459`: give the twelve COMMITTED seat fixtures their `lineup_cautions` field.

The seats predate the field. A capture that never measured something must not acquire a
measurement by hand (`#187`), so this does not compose one -- it RUNS THE REAL PRODUCER over
the real capture the seats were drafted from, and writes what it returns.

WHAT IS REAL AND WHAT IS ABSENT, stated because the distinction is this file's whole value:

  REAL    the designations. Every one of the 120 starter ids across the twelve seats resolves
          in `build_players_db_from_capture`'s 6,594-row universe, and 27 of them carry a real
          `injury_status` from that capture -- 25 Questionable, one IR, one NA.
  ABSENT  the projections. The capture holds SEASON sums, not the week's lines, and scoring a
          season sum would answer a different question in a different unit -- the currency
          failure `#455` is about. So `projections=None` is passed, the designation half runs,
          and every flag honestly carries `projected_points: None` with
          `no_projection_reason` saying why.

THAT MAKES THE SEATS THE PARTIAL STATE, WHICH IS THE REALISTIC ONE. A snapshot synced before
the week's projections land is exactly this, and `#456` is the standing argument for a state
having a committed page rather than being reasoned about: `dashboard_lineup.html` carries the
other state, where projections DID arrive and a starter projects zero.

THE OLD PREDICATE WOULD HAVE SEEN TWO OF THE TWENTY-SEVEN. `is_material_injury_status` excludes
Questionable by `#191`, on the valuation question -- which is right there and wrong here. The
owner ruled on 2026-12-27: "doubtful and questionable tags should hold appropriate levels of
caution as well in flagging". This is the measurement that shows what that ruling bought.

    python3 ui_explore/make_seat_cautions.py
"""
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import live_source as ls              # noqa: E402
import player_universe as pu          # noqa: E402
import run_draft_battery as rdb       # noqa: E402

SEATS = HERE / "seats"
#: The loud dashboard's fixture. Same capture, same treatment -- it is `build_dashboard`'s
#: `LOUD` and so the main committed page, and leaving it without the field would have left the
#: busiest page reporting the starters check as never run.
LOUD = HERE / "front_fixture.json"
#: THERE IS NO SECOND COPY TO KEEP IN STEP, and the first version of this script wrote one.
#: `ui_explore/quiet_fixture.json` was a byte-identical duplicate of `seat11.json` and `#405`
#: DELETED it -- two files from one capture that could drift with no error anywhere. A test
#: guards the deletion, and it is what caught this script re-creating the file. If a capture
#: ever needs that fixture again, point its `--out` at `seats/seat11.json`.


def main() -> int:
    players_db, _prov = rdb.build_players_db_from_capture()
    touched = 0
    for path in sorted(SEATS.glob("seat*.json")) + [LOUD]:
        fx = json.loads(path.read_text())
        cautions = pu.lineup_cautions(
            fx.get("starters") or None, players_db,
            # NOT the capture's season sums: see the module docstring.
            None,
            {},
        )
        fx["lineup_cautions"] = cautions
        # THE PROVENANCE TOO, in the shape `from_snapshot` writes it -- the field is stamped
        # there by `Field("lineup_cautions", cautions, MEASURED)`, and a fixture carrying the
        # value without the stamp is a page that cannot say where the value came from
        # (`#187`). `ls.MEASURED` rather than the string "measured", so a renamed state
        # reaches the fixtures too (`#126`).
        fx.setdefault("_provenance", {}).setdefault("basis", {})["lineup_cautions"] = (
            f"{ls.MEASURED} -- player_universe.lineup_cautions over the submitted starters")
        # `indent=1`, no `sort_keys`: the EXACT spelling these files already carry.
        # Reformatting them put 3,962 insertions in the diff for a 12-line change, which
        # is how a real change hides inside churn -- and the first run of this script did
        # exactly that before the diff was read.
        path.write_text(json.dumps(fx, indent=1) + "\n")
        n = len((cautions or {}).get("flags") or ())
        print(f"  {path.name}: {n} caution(s) of {(cautions or {}).get('starters_checked')} starters")
        touched += 1
    print(f"wrote {touched} seat fixture(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
