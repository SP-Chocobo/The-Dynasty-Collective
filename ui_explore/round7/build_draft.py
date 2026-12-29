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
#: `#451c`. THE SECOND-RANKING STATE AS ITS OWN COMMITTED PAGE. The panel renders only for a
#: league that runs a placeholder arrangement, so without this page no rendering gate ever
#: measures it -- `#445`, where three gates hand-listed eight of twenty pages and the twelve
#: they missed were every empty-state variant. `#451b` added the League room's twin.
OUT_PLACEHOLDER = HERE / "draft_placeholders.html"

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


def second_ranking_block(board) -> str:
    """`#451c`. THE SAME CANDIDATES, ON THE CHART'S OWN SCALE, with the rookie pick among them.

    NOTHING AT ALL when the league runs no placeholder arrangement -- `rookie_picks.alongside`
    returns None for that, and a second ordering of players alone is the board's own job.

    WHY A SECOND ORDERING IS NOT A SECOND RENDERING OF ONE FACT (`#438`). Measured on the
    owner's league: the board and this chart put **33 of the 66 pairs in opposite order**, and
    the board's #2 is the chart's 12th of 12. They answer different questions -- dynasty asset
    value against this season's projected points -- and the producer COUNTS the flips rather
    than letting this page assert that they differ.

    THE UNPLACED ROWS ARE IN THE TABLE, AND THE FIRST RENDERING LEFT THEM OUT. On the committed
    fixture the single candidate this chart does not price is the BOARD'S #1 -- so the panel
    ranked eleven options and silently dropped the most important one, with the explanation
    folded into a reveal nobody would open. The most consequential absence was the least
    visible, which is `#187` and `#346` at once. They are rows now, carrying their reason in
    place, under a caption that says they are not on this scale rather than worth least.

    The ranked table is not truncated either: the flips at the extremes are the most
    informative rows on it. What goes behind the reveal is everything that QUALIFIES it, the
    same shape `#451b` settled for the League room.
    """
    sr = (board or {}).get("second_ranking")
    if not sr:
        return ""
    rows = ""
    for r in sr["rows"]:
        where = ("<span class=\"srpick\">the pick</span>" if r["is_pick"]
                 else f'board #{r["board_rank"]}')
        rows += (f'<tr class="{"srrow ispick" if r["is_pick"] else "srrow"}">'
                 f'<td class="srval">{r["value"]}</td>'
                 f'<th scope="row">{esc(r["name"])}</th>'
                 f'<td class="srwhere">{where}</td></tr>')
    unplaced = sr.get("unplaced") or []
    if unplaced:
        rows += ('<tr class="srgap"><td colspan="3">Not on this chart, so not ranked here'
                 '</td></tr>')
        for u in unplaced:
            rows += (f'<tr class="srrow srout"><td class="srval">'
                     f'{absent(str(u.get("why") or ""))}</td>'
                     f'<th scope="row">{esc(u["name"])}</th>'
                     f'<td class="srwhere">board #{u["board_rank"]}</td></tr>')
    # ONE FACT, ONE RENDERING (`#126`, `#438`). The first version added a second paragraph
    # saying "a draft pick has no points projection, so this is the only ordering it can appear
    # in" -- which is the closing clause of `WHY_TWO_ORDERINGS` itself, moved out of the lede
    # into a reveal that already carried it. Rendered, the two sat one above the other.
    more = [sr["why"]]
    if unplaced:
        # `#428`: the em dash beside an unplaced row carries its reason in a TITLE, and on a
        # phone a title has no reader. The sentence is typeset here as well, which is `#426`'s
        # ruling -- a reason lifted out of a tooltip is prose, not another tooltip.
        more.append(str(unplaced[0].get("why") or ""))
    if sr.get("dated"):
        more.append(f'These prices were published {sr["dated"]}.')
    pick = sr["rows"][sr["pick_rank"] - 1]
    return (
        '<section class="srnk">'
        '<p class="srhead">The same options, on the dynasty trade-value chart</p>'
        f'<p class="srlede"><b>{esc(pick["name"])}</b> is worth {pick["value"]} here, '
        f'{ordinal(sr["pick_rank"])} of the {sr["of"]} this chart prices.</p>'
        f'<table class="srtbl"><tbody>{rows}</tbody></table>'
        f'<p class="srflip">Of the {sr["pairs"]} ways to pair these players, the board and this '
        f'chart put <b>{sr["disagreements"]}</b> in the opposite order.</p>'
        '<details class="srmore"><summary>Why there are two orderings</summary>'
        + "".join(f'<p class="srwhy">{esc(m)}</p>' for m in more)
        + '</details></section>')


def ordinal(n) -> str:
    """`6` -> `6th`. FORMATTING, not derivation -- the rank is the producer's and this chooses
    the two letters English puts after it. 11th/12th/13th are what a naive `n % 10` gets wrong,
    and a 13-row table reaches exactly that case."""
    suffix = "th" if n % 100 in (11, 12, 13) else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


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
/* `#470`: the live-draft refresh. `flex-wrap` and the full-width note are the phone case --
   `#428`/`#430` are both this page's own history of a control that fitted on a desktop and
   pushed the page sideways on a handset, and the Draft Room is the surface most likely to be
   read on one. */
.drf .drefresh{display:flex;align-items:center;gap:14px;flex-wrap:wrap;margin:-6px 0 20px}
.drf .drefresh form{margin:0}
/* `--sans` and `--muted`, NOT `--body`/`--ink-2`: those are not defined on this page, and
   `assert_vars_resolve` refused the build over it -- a `var()` inside a `font:` shorthand
   drops the WHOLE rule silently, so the note would have shipped unstyled with nothing saying
   so. The gate caught it before the page was written, which is what it is for. */
.drf .drefresh p{margin:0;font:400 .82rem/1.45 var(--sans);color:var(--muted);
  flex:1 1 20rem;min-width:0}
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
/* `#451c`: the second ordering, on the chart's own scale. A RAIL rather than a card, so it
   reads as a companion to the options table above it and not as a rival verdict. */
.drf .srnk{margin:0 0 26px;padding:14px 0 14px 16px;border-left:3px solid var(--gold)}
.drf .srhead{margin:0 0 6px;font:600 1rem/1.2 var(--display);color:var(--gold-b);
  letter-spacing:.03em}
.drf .srlede{margin:0 0 12px;font:400 .92rem/1.5 var(--sans);color:var(--ink);max-width:46rem}
.drf table.srtbl{width:100%;max-width:34rem;border-collapse:collapse;font-size:.9rem}
.drf tr.srrow td.srval{width:3.4rem;text-align:right;padding:5px 12px 5px 0;
  font-family:var(--mono);font-variant-numeric:tabular-nums;color:var(--muted)}
.drf tr.srrow th{text-align:left;font:400 .92rem/1.35 var(--sans);color:var(--ink);
  padding:5px 12px 5px 0;overflow-wrap:anywhere}
.drf tr.srrow td.srwhere{text-align:right;padding:5px 0;white-space:nowrap;
  font:400 .78rem/1.35 var(--mono);color:var(--dim)}
.drf tr.ispick td.srval,.drf tr.ispick th{color:var(--gold-b)}
/* The rows this chart cannot place. A CAPTION ROW rather than a quiet reordering, because the
   first rendering dropped them and the one it dropped was the board's #1. */
.drf tr.srgap td{padding:14px 0 5px;font:400 .76rem/1.4 var(--display);letter-spacing:.1em;
  text-transform:uppercase;color:var(--dim);border-top:1px solid var(--line)}
.drf tr.srout th{color:var(--muted)}
.drf .srpick{color:var(--gold-b);font-family:var(--sans)}
.drf .srflip{margin:12px 0 0;font:400 .88rem/1.5 var(--sans);color:var(--muted);max-width:46rem}
.drf .srflip b{color:var(--ink);font-weight:400}
.drf .srmore{margin:10px 0 0}
.drf .srmore summary{cursor:pointer;min-height:44px;display:flex;align-items:center;gap:9px;
  font:600 .75rem/1 var(--display);letter-spacing:.14em;text-transform:uppercase;
  color:var(--gold);list-style:none}
.drf .srmore summary::-webkit-details-marker{display:none}
/* The affordance, drawn rather than defaulted -- `display:flex` on a summary removes the
   browser's own, which `#451b` found by rendering the League room's reveal as a heading. */
.drf .srmore summary::before{content:"";width:0;height:0;flex:none;
  border-left:5px solid currentColor;border-top:4px solid transparent;
  border-bottom:4px solid transparent;transition:transform .14s ease}
.drf .srmore[open] summary::before{transform:rotate(90deg)}
.drf .srmore[open] summary{color:var(--gold-b)}
.drf .srwhy{margin:6px 0 0;font:400 .8rem/1.55 var(--sans);color:var(--dim);max-width:74ch}
@media (prefers-reduced-motion:reduce){.drf .srmore summary::before{transition:none}}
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


def refresh_control(fx) -> str:
    """The owner's LIVE-DRAFT REFRESH button (`#470`), or nothing when there is no league.

    A CONTROL ONLY WHEN THERE IS SOMETHING TO POST TO, which is `#365`'s rule for links
    applied to a form: `live_source` writes `league_id` and the committed fixtures carry none,
    so a standalone page gets no button rather than one that posts into the void. The
    dashboard's claim-standing form reads the same key the same way.

    IT RENDERS IN THE HEADER RATHER THAN ON THE CLOCK STRIP, and that is deliberate twice
    over. `clock_strip` already owns how old the picks are -- "12 picks made, pulled 45s ago"
    -- and repeating it here would be the second copy this repo keeps finding (`#126`). And
    the header renders even when there is NO BOARD, which is the state where refreshing is
    most likely to be the thing that helps: a draft that had not started when the snapshot was
    taken has no board to show, and the button is how it gets one.

    THE SENTENCE UNDER IT IS THE RULING, SAID ONCE. The owner's reason for two buttons was
    never speed -- "during a draft the only thing that may move is who is gone, never what
    anyone is worth" -- so the page says what this button does NOT do, because that is the
    property the owner is relying on while he is making a pick.
    """
    league_id = str(fx.get("league_id") or "").strip()
    if not league_id:
        return ""
    return (f'<div class="drefresh">'
            f'<form method="post" action="/refresh-draft">'
            f'<input type="hidden" name="league_id" value="{esc(league_id)}">'
            f'<button class="btn" type="submit">Refresh the board</button></form>'
            f'<p>Pulls who has been taken, and nothing else &mdash; every valuation stays '
            f'exactly as it is.</p></div>')


def build(fx, home=None, unbuilt=(), room_href=None) -> str:
    board, why = fx.get("draft_board"), fx.get("draft_board_why")
    if board and board.get("candidates"):
        cands = board["candidates"]
        leader, rest = cands[0], cands[1:1 + ALTERNATIVES]
        short = (f'<p class="short">{esc(board["order_caveat"])}</p>'
                 if board.get("order_caveat") else "")
        body = (clock_strip(board) + short + leader_block(leader)
                + options_block(leader, rest) + second_ranking_block(board)
                + withheld_block() + footer(board))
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
  {refresh_control(fx)}
  {body}
</div>
</body></html>"""


def placeholder_fixture():
    """The loud board PLUS a real second ranking, for `OUT_PLACEHOLDER`.

    THE RANKING COMES FROM THE PRODUCER (`#451b`'s rule, which this reuses): a committed page
    whose numbers were typed into the builder is a page nobody can be wrong about -- it would
    look right whatever `rookie_picks.alongside` did.
    """
    import data_merger
    import rookie_picks
    fx = json.loads(LOUD.read_text())
    merger = data_merger.DataMerger()
    # Five placeholder selections already made, so the page shows a queue mid-drain rather than
    # its first row -- the 1.01 is the one value everything about this is easiest to get right.
    asset = rookie_picks.asset_for(merger, 6, 16,
                                   rookie_picks.inferred_class_year(merger) or 0)
    fx["draft_board"] = dict(fx["draft_board"])
    fx["draft_board"]["second_ranking"] = rookie_picks.alongside(
        merger, fx["draft_board"]["candidates"][:ls.SECOND_RANKING_ROWS], asset)
    return fx


def main(argv=None):
    assert_marks_are_visible()
    assert_no_class_is_already_claimed(css())
    LAND.assert_type_floor(css())
    LAND.assert_vars_resolve(ds.root_css_block(), LAND.font_vars(),
                             ds.position_pill_css_block(), LAND.css(), css())
    for path, fixture in ((OUT, LOUD), (OUT_QUIET, QUIET), (OUT_PLACEHOLDER, None)):
        fx = placeholder_fixture() if fixture is None else json.loads(pathlib.Path(fixture).read_text())
        page = build(fx)
        assert_sheet_ships(page, css())
        assert_no_withheld_quantity_is_on_the_page(page, fx.get("draft_board"))
        path.write_text(page)
        print(f"{path}  {len(page):,} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
