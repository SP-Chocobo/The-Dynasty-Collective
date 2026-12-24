#!/usr/bin/env python3
"""The Draft Room: who to take, why, and what each other valid option costs.

`#397`. The fourth room, and the one the owner's standing rule was written about:

    "clean who, why, and other valid options, at what cost. for any pick you make, there are
    going to be multiple valid options, which means that not taking the engine's #1 isn't
    inherently wrong"

**THE ENGINE ALREADY COMPUTES THAT LAST CLAUSE.** `pick_synthesis.NECESSITY_BASELINE` is 50.0
and its comment reads `"close call" / multiple legitimate paths -- the floor`, and
`_necessity_label` bands that as CLOSE CALL. So this page does not bolt a caveat onto a list of
costs the way the Matchup room has to; it PLACES the engine's own verdict per candidate
(`#338`). A CLOSE CALL beside the leader IS "not taking the #1 isn't inherently wrong", stated
by the thing that measured it.

WHAT IS DELIBERATELY NOT HERE. A candidate carries 57 fields -- universal_value, need_bonus,
eligibility_bonus, depth_exposure, displacement_adj, risk_adj, horizon_floor, rival_premium and
the rest. That is exactly the "every variable" the rule rejects, and a board that printed them
would be the old Streamlit card with new paint. One value ranks (`team_acquisition_value`), one
word explains (`necessity_label`), and the cost of each alternative is the difference between
the two -- three numbers on the page instead of every field a candidate carries.

**SURVIVAL IS WITHHELD AND THIS PAGE MUST NOT LEAK IT.**
`pick_synthesis.withheld_fields()` currently returns `survival_probability`,
`opportunity_cost` and `expected_value_of_waiting`, because the estimate "lost to a constant
predictor on two independent arms". The propagation rule is that a withheld quantity must not
reach a person "as itself or as a delta of itself", and four surfaces have already leaked the
family by printing derivatives beneath the block saying it was withheld. So this page ASKS the
one home rather than hard-coding what to hide, and the cost it does show is a
`team_acquisition_value` difference, which is not in that family.
"""
from __future__ import annotations

import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "ui_explore" / "round5"))

import design_system as ds
import live_source as ls
import pick_synthesis as ps


def _by_path(name, path):
    """Load by PATH -- round5 and round7 both contain `build_landing.py` (`#381`)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(name, mod)
    spec.loader.exec_module(mod)
    return mod


_R5_DASH = _by_path("r5d_build_dashboard", ROOT / "ui_explore" / "round5" / "build_dashboard.py")
absent, esc, pill = _R5_DASH.absent, _R5_DASH.esc, _R5_DASH.pill
LAND = _by_path("r7d_build_landing", HERE / "build_landing.py")

LOUD = ROOT / "ui_explore" / "draft_fixture.json"
QUIET = ROOT / "ui_explore" / "draft_none_fixture.json"
OUT = HERE / "draft.html"
OUT_QUIET = HERE / "draft_none.html"

TYPE_FLOOR_REM = 0.75
NON_TEXT_FLOOR = 3.0
#: Marks this page draws rather than writes. Checked by a gate that reads THIS tuple (`#381`).
MARKS = (("the leader's rail", "gold"), ("the staleness rail", "status-ok"))

#: How many alternatives are offered. The rule asks for "other valid options", not for the
#: whole board: 47 candidates priced, six shown. A reader who wants the 47th is not making the
#: decision this page is about.
ALTERNATIVES = 6


def assert_marks_are_visible():
    """Reads THIS file's `MARKS`. A gate that cannot fail on the file it guards is hollow."""
    bad = [(n, t, round(ds.contrast_ratio(t, "bg"), 2))
           for n, t in MARKS if ds.contrast_ratio(t, "bg") < NON_TEXT_FLOOR]
    if bad:
        raise SystemExit(f"marks below the {NON_TEXT_FLOOR}:1 non-text floor: {bad}")


def assert_no_class_is_already_claimed(sheet: str):
    """`#381`: scoping under `.drf` does not stop an UNSCOPED shared rule applying here."""
    import re
    mine = set(re.findall(r"\.([A-Za-z][\w-]*)", re.sub(r"/\*.*?\*/", "", sheet, flags=re.S)))
    shared = re.sub(r"/\*.*?\*/", "",
                    LAND.css() + ds.position_pill_css_block() + ds.root_css_block(), flags=re.S)
    clash = sorted((mine - {"drf"}) & set(re.findall(r"\.([A-Za-z][\w-]*)", shared)))
    if clash:
        raise SystemExit(f"{len(clash)} class name(s) this page styles are ALREADY styled by "
                         f"the shared stylesheet: {clash}. Rename them.")


def assert_sheet_ships(page: str, sheet: str):
    """`#381`: a gate on a stylesheet the page does not contain is not a gate."""
    anchors = [l.split("{", 1)[0].strip() for l in sheet.splitlines()
               if l.startswith(".drf") and "{" in l]
    if len(anchors) < 6:
        raise SystemExit(f"only {len(anchors)} `.drf` rules; this gate points at nothing")
    missing = [a for a in anchors if a not in page]
    if missing:
        raise SystemExit(f"{len(missing)} of {len(anchors)} rules are not in the built page -- "
                         f"the stylesheet was gated but never shipped: {missing[:4]}")


def assert_no_withheld_quantity_is_on_the_page(page: str, board: dict):
    """THE PROPAGATION RULE, AS A BUILD GATE (`#52` phase 7.1, `pick_synthesis.withheld_fields`).

    A withheld quantity must not reach a person "as itself or as a delta of itself". Four
    surfaces have already leaked this family -- one printed the deltas directly beneath the
    block saying the estimate was withheld.

    TWO CHECKS, AND THE FIRST DRAFT HAD NEITHER. It searched the raw HTML for each withheld
    value formatted to 0 and 1 decimals, and reported **188 leaks** on a clean page: a survival
    probability of 1.0 renders as "1", which occurs in "round 1" and "pick 1.09" and a dozen
    other honest places. A gate that cannot tell a leak from a coincidence fires on everything,
    and a gate that fires on everything gets switched off.

      1. **AST over this file.** No withheld field name may be read off a candidate anywhere in
         the builder. This is about CODE, so it asks the code (`#387`) -- it cannot
         false-positive on a number and it catches the leak before a value exists.
      2. **No percentage on the rendered page.** This room states no percentage of any kind, by
         design, and `NN%` is exactly the shape a survival estimate takes and the shape a reader
         recognises. One character, unambiguous.
    """
    import ast
    import re
    withheld = ps.withheld_fields()
    if not withheld:
        return                      # calibrated: nothing to withhold, nothing to check
    read = set()
    for node in ast.walk(ast.parse(pathlib.Path(__file__).read_text())):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and node.func.attr == "get" and node.args
                and isinstance(node.args[0], ast.Constant)):
            read.add(node.args[0].value)
        elif isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Constant):
            read.add(node.slice.value)
    leaked = sorted(withheld & read)
    if leaked:
        raise SystemExit(f"this builder reads withheld field(s) {leaked} -- a withheld quantity "
                         f"must not reach a person as itself or as a delta of itself")
    # STYLE AND SCRIPT BLOCKS GO FIRST. Stripping tags alone leaves their CONTENTS, and this
    # page's own stylesheet says `width:100%` -- which the first run duly reported as a leaked
    # percentage. Every text guard in this repo strips those two elements before reading a page
    # (`test_round7_pages_say_only_what_they_can` does it in three places); copying that form
    # rather than re-deriving it is the point of `#126`.
    visible = re.sub(r"<[^>]+>", " ",
                     re.sub(r"<(script|style)\b.*?</\1>", "", page, flags=re.S | re.I))
    percents = re.findall(r"\d+\s*%", visible)
    if percents:
        raise SystemExit(f"this page states a percentage ({percents[:3]}); it shows none by "
                         f"design, and `NN%` is the shape a withheld survival estimate takes")


def cost_of(leader, other) -> float | None:
    """What taking `other` instead of the leader costs, in the units that RANK the board.

    `team_acquisition_value` is `draft_room`'s own final score and is NOT in the withheld
    family, so a difference of two of them is a presentable claim. An unpriced candidate has no
    cost -- not a cost of zero, which would make him read as the cheapest option on the page
    (`#346`).
    """
    a, b = leader.get("team_acquisition_value"), other.get("team_acquisition_value")
    return None if a is None or b is None else a - b


def clock_strip(board) -> str:
    """WHEN THIS BOARD IS ABOUT, AND HOW OLD ITS PICKS ARE.

    `app.py:5500` records what a draft board does when nothing says its picks are stale:
    "Opening a draft already in round 4 showed round 1, with every drafted player still on the
    board as a candidate ... Nothing said the picks had not been pulled; the board said the
    opposite." A stale board is worse than no board, so the age is a claim on the strip rather
    than a footnote under it.
    """
    age = board.get("picks_age_seconds")
    when = (absent("these picks carry no timestamp, so there is no way to tell how much of "
                   "this draft this board has seen") if age is None
            # `#448`: the SECONDS bucket, because a board pulled 45 seconds ago is a different
            # thing from one pulled 5 minutes ago -- the one real difference between this
            # surface's question and the league list's. The buckets above it are shared, so a
            # board pulled three hours ago no longer reads "180m ago".
            else esc(f"pulled {ls.age_phrase(age, finest=ls.AGE_SECONDS)}"))
    turn = ("<b>it is your pick</b>" if board.get("is_my_turn") else
            f'<b>{board["waiting_picks"]}</b> pick' +
            ("" if board["waiting_picks"] == 1 else "s") + " before yours")
    return (f'<section class="clock"><p class="cnow">Pick '
            f'<b>{esc(board["pick_label"])}</b><span class="csep">&middot;</span>'
            f'round {esc(str(board["round"]))}<span class="csep">&middot;</span>{turn}</p>'
            f'<p class="cage">{esc(str(board["pick_count"]))} picks made, {when}</p></section>')


def leader_block(leader) -> str:
    """WHO, and WHY in the engine's own word."""
    return (
        '<section class="lead"><p class="llabel">The engine\'s pick</p>'
        f'<p class="lwho">{esc(leader.get("name") or leader.get("player_id"))}'
        f'<span class="lpos">{pill(leader.get("position") or "?")}</span>'
        f'<span class="lteam">{esc(leader.get("team") or "")}</span></p>'
        f'<p class="lverdict">{esc(leader["necessity_label"])}</p></section>')


def options_block(leader, rest) -> str:
    """OTHER VALID OPTIONS, AT WHAT COST -- and the engine's verdict on each.

    THE PAGE DOES NOT SAY "but taking another is fine". It does not have to: every row carries
    `necessity_label`, and CLOSE CALL is `pick_synthesis`' own word for "multiple legitimate
    paths". Placing a measured verdict beats restating a rule beside it (`#338`).
    """
    rows = ""
    for c in rest:
        cost = cost_of(leader, c)
        rows += (
            '<tr><th scope="row">' + esc(c.get("name") or c.get("player_id")) + '</th>'
            '<td class="opos">' + pill(c.get("position") or "?") + '</td>'
            '<td class="ocost">' +
            (esc(f"{cost:.1f}") if cost is not None else
             absent("no provider priced this player, so there is no cost to state. An "
                    "unpriced player is unmeasured, not free")) + '</td>'
            '<td class="overdict">' + esc(c["necessity_label"]) + '</td></tr>')
    return (
        '<section class="opts"><p class="ohead">Other valid options, and what each costs</p>'
        '<table class="otbl"><caption class="ocap">Cost is this board\'s own ranking value '
        'given up against the pick above &mdash; not a prediction, and not a verdict.</caption>'
        '<thead><tr><th scope="col">Player</th><th scope="col"></th>'
        '<th scope="col">Costs</th><th scope="col">The engine calls it</th></tr></thead>'
        f'<tbody>{rows}</tbody></table></section>')


def withheld_block() -> str:
    """WHAT IS NOT ON THIS PAGE, AND WHY -- in `pick_synthesis`' own words, never paraphrased.

    `WITHHELD_REASON` exists precisely so four surfaces do not each keep a hand-copied sentence
    that goes stale the day `SURVIVAL_IS_CALIBRATED` flips (`#126`).
    """
    withheld = ps.withheld_fields()
    if not withheld:
        return ""
    # THE PRODUCER'S ORDER, NOT THE ALPHABET (`#437`). This used to `sorted()` the set, which
    # put `survival_probability` LAST -- and `WITHHELD_REASON` is singular ("this number is
    # computed, and it failed its calibration check") because it is about that one. A reader
    # met three peers and a sentence about one of them, with no way to tell which.
    # `SURVIVAL_DERIVED_FIELDS` is already ordered headline-first and its own comment gives
    # the two formulas, so the page has only to place it (`#338`, `#434`).
    order = [f for f in ps.SURVIVAL_DERIVED_FIELDS if f in withheld]
    order += sorted(withheld.difference(order))   # anything a later family adds
    names = ", ".join(f"<code>{esc(f)}</code>" for f in order)
    return (f'<section class="wheld"><p class="whead">Not shown: {names}</p>'
            f'<p class="wwhy">{esc(ps.WITHHELD_REASON)}</p></section>')


def no_board(why) -> str:
    """`#187`: the absence carries the reason the PRODUCER gave, never one invented here."""
    return ('<section class="noboard"><p class="nhd">No board</p>'
            f'<p class="nwy">{esc(why) if why else absent("the producer gave no reason, which is itself a defect")}</p>'
            '</section>')


def css() -> str:
    """Draft-only rules, EVERY ONE scoped under `.drf`, with names the shared sheet does not
    already claim (`#381` -- scoping alone does not protect against an unscoped shared rule)."""
    return """
.drf{max-width:54rem;margin:0 auto;padding:0 22px 64px;position:relative;z-index:2}
.drf .dhead{display:flex;align-items:baseline;gap:14px;flex-wrap:wrap;margin:4px 0 18px}
.drf .dhead h1{font:400 1.75rem/1.15 var(--display);color:var(--gold-b);margin:0;
  letter-spacing:.04em}
.drf .dhead p{margin:0;color:var(--muted);font-size:.86rem}
.drf .darm{font:400 .8rem/1 var(--mono);color:var(--dim)}
.drf .clock{margin:0 0 22px;padding:13px 16px;border-radius:8px;
  border:1px solid var(--line-2);border-left:3px solid var(--status-ok);
  background:var(--surface-2)}
.drf .cnow{margin:0;color:var(--ink);font-size:.98rem}
.drf .cnow b{font-family:var(--mono);color:var(--gold)}
.drf .csep{color:var(--dim);margin:0 9px}
.drf .cage{margin:5px 0 0;color:var(--muted);font-size:.84rem}
.drf .lead{margin:0 0 26px;padding:16px 18px;border-radius:8px;
  border:1px solid var(--line-2);border-left:3px solid var(--gold);background:var(--surface-2)}
.drf .llabel{margin:0;font:400 .75rem/1 var(--display);letter-spacing:.14em;
  text-transform:uppercase;color:var(--dim)}
.drf .lwho{margin:7px 0 0;font:400 1.45rem/1.2 var(--display);color:var(--ink);
  display:flex;align-items:center;gap:11px;flex-wrap:wrap}
.drf .lpos{display:inline-flex}
.drf .lteam{font:400 .82rem/1 var(--mono);color:var(--dim)}
.drf .lverdict{margin:9px 0 0;font:400 .9rem/1 var(--mono);letter-spacing:.08em;
  color:var(--gold-b)}
.drf .opts{margin:0 0 26px}
.drf .ohead{margin:0 0 4px;font:400 1.05rem/1.2 var(--display);color:var(--gold-b);
  letter-spacing:.04em}
.drf .ocap{caption-side:top;text-align:left;margin:0 0 10px;color:var(--dim);font-size:.82rem}
.drf table.otbl{width:100%;border-collapse:collapse;font-size:.92rem}
.drf table.otbl thead th{text-align:right;padding:0 0 7px;font:400 .75rem/1 var(--display);
  letter-spacing:.11em;text-transform:uppercase;color:var(--dim);
  border-bottom:1px solid var(--line-2);white-space:nowrap}
.drf table.otbl thead th:first-child{text-align:left}
.drf table.otbl tbody th{text-align:left;font:400 .95rem/1.3 var(--sans);color:var(--ink);
  padding:8px 14px 8px 0;border-bottom:1px solid var(--line);overflow-wrap:anywhere}
.drf table.otbl tbody td{text-align:right;padding:8px 0;border-bottom:1px solid var(--line);
  white-space:nowrap}
.drf td.opos{text-align:left;width:1%;padding-right:14px}
.drf td.ocost{font-family:var(--mono);font-variant-numeric:tabular-nums;color:var(--gold);
  min-width:4rem}
.drf td.overdict{font:400 .76rem/1 var(--mono);letter-spacing:.06em;color:var(--dim);
  padding-left:18px}
.drf .wheld{margin:0 0 22px;padding:13px 16px;border-radius:8px;border:1px dashed var(--line-2)}
.drf .whead{margin:0;color:var(--muted);font-size:.85rem}
.drf .whead code{font-family:var(--mono);color:var(--dim)}
.drf .wwhy{margin:7px 0 0;color:var(--dim);font-size:.82rem;max-width:50rem}
.drf .noboard{border:1px solid var(--line-2);border-radius:8px;padding:22px 24px;
  background:var(--surface-2)}
.drf .nhd{margin:0;font:400 1.1rem/1.2 var(--display);color:var(--gold-b)}
.drf .nwy{margin:8px 0 0;color:var(--muted);font-size:.9rem;max-width:44rem}
.drf .dfoot{margin:28px 0 0;color:var(--dim);font-size:.82rem;max-width:50rem}
.drf .short{margin:0 0 20px;color:var(--amber);font-size:.85rem;max-width:50rem}
@media (max-width:620px){.drf td.overdict{padding-left:10px}}
"""


def footer(board) -> str:
    """How many fields a candidate carries, PLACED rather than spelled (`#437`).

    This was `FOOTER`, a module constant reading "Each candidate carries fifty-seven measured
    fields". `test_display_contract_boundary` pins that same number against
    `CandidateSnapshot`, and its own comment records the bump **56 -> 57** when `risk_basis`
    landed -- so the count moves, the pin fires, somebody bumps the pin, and this page goes on
    saying fifty-seven. `draft_board_from` reads it off the dataclass now.

    THREE IS NOT DERIVED AND SHOULD NOT BE. It is how many columns this page chose to show,
    which is this file's own decision and is written three lines below in the markup. The
    engine's field count is the engine's fact; the page's column count is the page's.
    """
    count = (board or {}).get("measured_fields")
    how_many = (f"<b>{esc(str(count))}</b> measured fields" if count else
                absent("this board carries no count of a candidate's fields, so the page "
                       "cannot say how much of the engine is behind each row"))
    return (f'<p class="dfoot">Each candidate carries {how_many}. Three are on this page: '
            "the one the board ranks by, the engine's word for how urgent the pick is, and "
            "the difference between them. The rest are in the engine, not hidden &mdash; "
            "they are the working, and this is the answer.</p>")


def build(fx, home=None, unbuilt=(), room_href=None) -> str:
    board, why = fx.get("draft_board"), fx.get("draft_board_why")
    if board and board.get("candidates"):
        cands = board["candidates"]
        leader, rest = cands[0], cands[1:1 + ALTERNATIVES]
        short = (f'<p class="short">{esc(board["order_caveat"])}</p>'
                 if board.get("order_caveat") else "")
        body = (clock_strip(board) + short + leader_block(leader)
                + options_block(leader, rest) + withheld_block() + footer(board))
    else:
        body = no_board(why)
    arm = (fx.get("_provenance") or {}).get("format")
    return f"""{LAND.head('Draft Room', css())}
{LAND.topbar(None, None, home=bool(home), active='Draft Room', home_href=home,
             unbuilt=unbuilt, room_href=room_href or LAND.room_fragment)}
<div class="drf">
  <div class="dhead"><h1>Draft Room</h1>
    <p>{esc(fx.get("league_name")) if fx.get("league_name") else absent("this capture carries a league CONFIG but no league name")}</p>
    {f'<code class="darm">{esc(arm)}</code>' if arm else ''}
  </div>
  {body}
</div>
</body></html>"""


def main(argv=None):
    assert_marks_are_visible()
    assert_no_class_is_already_claimed(css())
    LAND.assert_type_floor(css())
    LAND.assert_vars_resolve(ds.root_css_block(), LAND.font_vars(),
                             ds.position_pill_css_block(), LAND.css(), css())
    for path, fixture in ((OUT, LOUD), (OUT_QUIET, QUIET)):
        fx = json.loads(pathlib.Path(fixture).read_text())
        page = build(fx)
        assert_sheet_ships(page, css())
        assert_no_withheld_quantity_is_on_the_page(page, fx.get("draft_board"))
        path.write_text(page)
        print(f"{path}  {len(page):,} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
