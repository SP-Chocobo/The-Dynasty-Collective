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


#: The sections only a PRICED BOARD puts on this page, by the class each one wears. Read by
#: `assert_the_census_never_stands_in_for_a_board`, and checked against a real board page by
#: `assert_the_board_marks_are_real` -- a gate searching for a class nothing emits passes for
#: the wrong reason, which is `#352`'s whole subject.
BOARD_MARKS = ('class="clock"', 'class="lead"', 'class="opts"', 'class="otbl"')
CENSUS_MARK = 'class="rcen"'


def assert_the_board_marks_are_real(page: str):
    """Every `BOARD_MARKS` entry must actually be on a page that priced a board."""
    missing = [m for m in BOARD_MARKS if m not in page]
    if missing:
        raise SystemExit(f"BOARD_MARKS names sections this board page does not contain: "
                         f"{missing}. The census placement gate would search for them, find "
                         f"nothing, and pass")


def assert_the_census_never_stands_in_for_a_board(page: str):
    """`#490`: the roster census may appear only BELOW a refusal, never beside a board.

    THREE THINGS THIS HOLDS, and each one would look like an improvement to a later editor:

      1. **The census never renders on a page that has a board.** It answers a smaller question
         than the board does -- what the roster holds, not what to take -- and a reader who
         meets both will read the smaller one as the board's summary.
      2. **It never comes FIRST.** `no_board(why)` owns the top of the page. A panel placed
         above a refusal softens it into a preamble, which is `#187` inverted: the absence
         stops carrying its reason because the reason stops being the first thing read.
      3. **The unit note is then true of the PAGE.** `unit_note` says "every value on this
         page", which holds only because the board -- whose figures are universal-value points,
         a different unit entirely -- is not on it. That is checks 1 and 2 earning their keep
         rather than a separate claim.

    It reads the RENDERED PAGE rather than the builder, because the defect it guards is an
    ordering, and an ordering is a property of the output (`#381`: four defects passed every
    green gate and were found only by rendering). `BOARD_MARKS` is the half that could rot
    silently -- a renamed section would leave this gate searching for a class no page emits and
    passing for that reason -- so `assert_the_board_marks_are_real` checks every one of them
    against the page that DOES carry a board, which is the same shape as `MARKS` above.
    """
    census = page.find(CENSUS_MARK)
    if census < 0:
        return                      # no panel on this page; nothing to order
    board_marks = [m for m in BOARD_MARKS if m in page]
    if board_marks:
        raise SystemExit(f"the roster census is on a page that also prices a board "
                         f"({board_marks}); it answers a smaller question and will be read as "
                         f"the board's summary")
    refusal = page.find('class="noboard"')
    if refusal < 0:
        raise SystemExit("the roster census is on a page carrying neither a board nor a "
                         "refusal -- one of the two has to be there, and the panel is not a "
                         "substitute for either")
    if refusal > census:
        raise SystemExit("the roster census renders ABOVE the refusal it follows; the reason a "
                         "board could not be built has to be the first thing on the page")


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


def plan_strip(board) -> str:
    """`#492`. WHICH POSTURE THIS BOARD WAS PRICED IN, and whether anybody chose it.

    THE WHOLE POINT IS THE UNCHOSEN CASE. `draft_board_from` has passed `mode="balanced"` since
    `#397` -- a contender's posture, never entering upside scoring, roster fit kept at every
    round -- chosen by that file and stated to nobody. A reader could not tell that from a
    board priced `balanced` because the owner SAID he was contending, and those are different
    claims about the same numbers. The producer returns the plan beside the mode so this strip
    can say which one it is (`#190`), and the sentence is the producer's, not this page's
    (`#338`).

    NOTHING AT ALL on a board that carries no mode -- a fixture written before `#492` is the
    honest case, and a strip asserting "balanced" about a board nobody asked is the invented
    claim `#366` is about.
    """
    mode, why = board.get("board_mode"), board.get("board_mode_why")
    if not mode:
        return ""
    plan = board.get("team_plan")
    # NO LIFTED EM DASH WHERE THERE IS NO PLAN, and the first version had one. `absent(why, "")`
    # is the LIFTED form, which promises a typeset note for the set -- and two gates fired on
    # exactly that promise: "draft: lifts a reason and typesets no note", because the sentence
    # below is this strip's own `pnote` and not the `.rnote` the lifted-reason machinery looks
    # for. The deeper reading is that there was no cell-level reason to lift: nothing is
    # missing from a cell here, the board simply has no plan behind it, and the sentence under
    # the strip is the whole of the absence (`#187`). So the strip names the mode either way
    # and the plan only when there is one.
    label = f'<b>{esc(plan)}</b> ' if plan else ""
    return (f'<p class="pstrip">Priced for: {label}'
            f'<span class="pmode">{esc(mode)}</span></p>'
            # TYPESET, NOT ESCAPED (`#426`, `#435`). These sentences are written in source,
            # where a double hyphen is how this codebase spells an em dash. Rendered with
            # `esc` the strip printed a literal `--` one line under a real em dash in the
            # cell above it -- `#435`'s defect exactly, in a new sentence, found the same way
            # it was found the first time: by looking at the page.
            f'<p class="pnote">{_R5_DASH.typeset(str(why or ""))}</p>')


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


def agree(n: int, singular: str, plural: str) -> str:
    """`1 carries`, `2 carry`. FORMATTING, not derivation -- the same standing as `ordinal`.

    It exists because the first rendering of the census read "**1 carry neither**", which no
    test could have caught and one glance did (`#362`: every defect found since then was found
    by looking at a rendered page). The count is the producer's; this chooses the letter.
    """
    return f"{n} {singular if n == 1 else plural}"


def census_coverage_note(total) -> str:
    """WHAT THE ENGINE DOES NOT KNOW ABOUT THIS ROSTER, state by state, once for the set.

    `#479` split "unpriced" from "unmeasured" at the player level, because `#474b`/`#476`
    withhold a dynasty price wherever the vendor prices below its own zero and KEEP the point
    projection -- so a roster now carries players who are unmeasured as ASSETS and measured as
    PRODUCERS at the same time. A worth column that covered some of them without saying which
    is exactly the partial total `#187` forbids.

    A STATE AT ZERO GETS NO CLAUSE. "0 carry neither" spends a line saying nothing happened,
    which is the reassuring blank pointed the other way.

    IT NAMES THE COUNT AND NOT THE REASON, and that is `#126` rather than brevity.
    `live_source.WHY_UNPRICED_BUT_PROJECTED` is the one home for why such a player is in that
    state, it is phrased about one player, and the Roster room already places it per row. A
    second copy reworded to the plural here is the drift this repo keeps finding; a pointer to
    the room that says which players is not.
    """
    covers = (total or {}).get("value_covers") or {}
    if not covers.get("of"):
        return ""
    clauses = []
    if total.get("projected_only"):
        clauses.append(f'{agree(total["projected_only"], "carries", "carry")} a point '
                       f'projection and no dynasty price')
    if total.get("nothing"):
        clauses.append(f'{agree(total["nothing"], "carries", "carry")} neither')
    if total.get("unknown"):
        clauses.append(f'{agree(total["unknown"], "comes", "come")} from a capture taken '
                       f'before this app recorded whether a projection exists, so nothing '
                       f'here can say which of the two it is')
    if not clauses:
        return ('<p class="rccov">Every player here carries a dynasty price, so the worth '
                'column covers all of them.</p>')
    return (f'<p class="rccov">The worth column covers <b>{covers["priced"]} of '
            f'{covers["of"]}</b> &mdash; {"; ".join(clauses)}. The Roster room says which, '
            f'player by player.</p>')


def census_flex_note(flex) -> str:
    """The flex slots, NAMED rather than divided among the positions they admit.

    The producer refuses to distribute them and says why in its own docstring; this places the
    refusal instead of hiding it, because a reader who counts 6 dedicated slots on a 10-slot
    roster will otherwise think the page lost four.
    """
    if not flex:
        return ""
    # THE LEAGUE'S OWN SPELLING, underscores opened out and nothing else. `.title()` rendered
    # `FLEX` as "Flex", which is a word this app uses nowhere: every other committed page
    # spells a slot the way `roster_positions` does, and a page that renames a slot makes the
    # reader match it to the league's settings by guesswork.
    parts = [f'<b>{f["count"]} {esc(f["slot"].replace("_", " "))}</b> '
             f'({", ".join(esc(a) for a in f["admits"])})' for f in flex]
    return (f'<p class="rcflex">It also starts {", ".join(parts)}. A flex slot is not divided '
            f'among the positions above: the league says what each admits, never how much of '
            f'one belongs to which.</p>')


def money(value) -> str:
    """A trade-value figure, wearing the stamp whose caveat `unit_note` lifts (`#453`/`#455`).

    `mark=""` is the LIFTED form: no tooltip, no marker, the reason stated once as prose for
    the whole panel. The first rendering printed bare numbers and called `unit_note` anyway,
    and two gates caught it together -- `draft_none.html` "states a unit it never prices in"
    and "typesets a note covering nothing". They were right: the note exists to REPLACE the
    per-cell caveat these stamps would otherwise carry, so a note with no stamps under it is a
    sentence attached to nothing. Using `currency_stamp` rather than restating the caveat is
    the same `#126` choice `unit_note` itself is.
    """
    return _R5_DASH.currency_stamp(str(value), "")


def roster_census_block(census, why) -> str:
    """WHAT THE SEAT HOLDS, for the months when no board will build.

    `#490`. The Draft Room is the one route that prices a board, and every league the owner
    actually owns declines to price one -- each for its own good reason (`#478` timed six such
    refusals). So the room he opens between drafts answered nothing at all, while the two
    questions he has in that state are cheap: what does this roster hold against what the
    league makes it field, and how much of it has the engine actually measured.

    WHAT IS DELIBERATELY NOT HERE IS LEVERAGE. "Which position should I buy" is a scarcity
    claim, and there are two ways to make one and both are shut. Reading it off a stored board
    is forbidden by `draft_history`'s own contract -- "this store is OBSERVATIONAL HISTORY,
    never an engine input... must never be read back into valuation, candidate selection or
    scarcity" -- and pricing a fresh board is the most expensive thing this app does (`#488`:
    25.2s cold, and `#482` found fuzzy name matching is where it goes). A second route that
    priced one would double that cost to answer the question the Draft Room already answers
    whenever it CAN answer it. So this panel stops at the holding, and leverage stays with the
    board.

    IT RENDERS BELOW THE REFUSAL, NEVER INSTEAD OF IT. `no_board(why)` stays the first thing
    on the page and keeps its whole reason; a panel that softened it into "no board, but here
    is something else" would be the reassuring default `#187` exists to forbid.
    `assert_the_census_never_stands_in_for_a_board` is the gate that holds that, because a
    later edit that moved this above the refusal, or placed it beside a board, would look
    exactly like an improvement.
    """
    if not census:
        # TWO ABSENCES, TWO REASONS, AND THE SECOND IS NOT THE FIRST (`#187`). The board's
        # reason is about the draft; this one is about the roster, and they differ -- "Sleeper
        # lists no draft for this league" says nothing about whether a roster arrived. A line,
        # not a framed panel: a second box would claim a finding where there is only a gap.
        return (f'<p class="rcgone">Nor what the roster holds {absent(str(why))}</p>'
                if why else "")
    total = census["total"]
    rows = ""
    for b in census["positions"]:
        worth = (money(b["value"]) if b["value"] is not None
                 else absent(str(b.get("no_value_why") or "")))
        rows += (f'<tr><th scope="row">{esc(b["position"])}</th>'
                 f'<td>{b["dedicated_slots"]}</td><td>{b["held"]}</td>'
                 f'<td>{b["priced"]}</td><td class="rcw">{worth}</td></tr>')
    grand = (money(total["value"]) if total["value"] is not None
             else absent(str(total.get("no_value_why") or "")))
    return ('<section class="rcen">'
            '<p class="rchead">What this roster holds</p>'
            '<table class="rctbl">'
            '<caption class="rccap">Starts is what the league makes you field at that '
            'position. Priced is how many of the players you hold carry a dynasty price, and '
            'worth is their total &mdash; never the others\' zero.</caption>'
            '<thead><tr><th scope="col">Position</th><th scope="col">Starts</th>'
            '<th scope="col">Held</th><th scope="col">Priced</th>'
            '<th scope="col">Worth</th></tr></thead>'
            f'<tbody>{rows}</tbody>'
            f'<tfoot><tr class="rctot"><th scope="row">Together</th>'
            f'<td>{total["dedicated_slots"]}</td><td>{total["held"]}</td>'
            f'<td>{total["priced"]}</td><td class="rcw">{grand}</td></tr></tfoot>'
            '</table>'
            + census_flex_note(census.get("flex"))
            + census_coverage_note(total)
            # THE ONE HOME FOR THE UNIT, CALLED THE WAY THE DASHBOARD CALLS IT (`#126`, `#455`).
            # "dynasty trade value" as the unit renders "in dynasty trade value -- dynasty trade
            # value, not this league's points", because `CURRENCY_TRADE_VALUE` opens with its
            # own name. The note is true of the page and not merely of this panel only because
            # the panel renders in the branch where no board does; the gate below holds that.
            + _R5_DASH.unit_note("trade value", _R5_DASH.CURRENCY_TRADE_VALUE)
            + '</section>')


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
/* `#492`: the posture this board was priced in. Quiet on purpose -- it is a property of every
   number below it rather than one of them, which is the same standing the unit note has. */
.drf .pstrip{margin:-8px 0 2px;font:400 .88rem/1.5 var(--sans);color:var(--muted)}
.drf .pstrip b{color:var(--ink);font-weight:600}
.drf .pmode{font:400 .76rem/1 var(--mono);letter-spacing:.06em;color:var(--dim);
  border:1px solid var(--line-2);border-radius:5px;padding:3px 7px;margin-left:4px}
.drf .pnote{margin:0 0 18px;font:400 .8rem/1.55 var(--sans);color:var(--dim);max-width:62ch}
/* `#490`: the roster census, BELOW the refusal. The top margin is what keeps it from reading
   as part of the refusal box -- `.noboard` has its own border and this has none, so without
   the gap the two run together and the panel looks like the refusal's footer. */
.drf .rcen{margin:26px 0 0}
.drf .rchead{margin:0 0 3px;font:400 1.05rem/1.2 var(--display);color:var(--gold-b);
  letter-spacing:.04em}
.drf .rccap{caption-side:top;text-align:left;margin:0 0 10px;color:var(--dim);
  font:400 .82rem/1.55 var(--sans);max-width:62ch}
/* NARROWER THAN THE PAGE ON PURPOSE. At the column's full 54rem the five columns spread
   right across it and a reader scanned "QB" over an inch of empty ground to reach "1" --
   four short numbers do not need 54rem, and the caption beside them wraps at 62ch anyway. */
.drf table.rctbl{width:100%;max-width:38rem;border-collapse:collapse;font-size:.92rem}
/* THE HEADERS NEED THE SAME GUTTER THE CELLS HAVE. Copied from `otbl`, which has three
   columns and no horizontal padding on its headers and does not need any; at five columns on
   a 360px screen that rendered "STARTSHELD PRICED" with the first two words touching. Nothing
   overflowed, so the clipping gate was green on it -- it was found by looking (`#362`). */
.drf table.rctbl thead th{text-align:right;padding:0 0 7px 14px;
  font:400 .75rem/1 var(--display);
  letter-spacing:.11em;text-transform:uppercase;color:var(--dim);
  border-bottom:1px solid var(--line-2);white-space:nowrap}
.drf table.rctbl thead th:first-child{text-align:left;padding-left:0}
.drf table.rctbl tbody th,.drf table.rctbl tfoot th{text-align:left;
  font:400 .95rem/1.3 var(--sans);color:var(--ink);padding:8px 14px 8px 0;
  border-bottom:1px solid var(--line)}
.drf table.rctbl tbody td,.drf table.rctbl tfoot td{text-align:right;padding:8px 0;
  border-bottom:1px solid var(--line);white-space:nowrap;
  font-variant-numeric:tabular-nums;padding-left:12px}
.drf table.rctbl td.rcw{font-family:var(--mono);color:var(--gold);min-width:4rem}
/* `td.rcw` SETS A COLOUR THE LIFTED STAMP INSIDE IT OVERRIDES, and that is left alone
   deliberately. A rule was added here to win the column's gold back on the stamp itself, and
   `assert_no_class_is_already_claimed` refused the build over it: a page sheet may not
   restyle a class the shared sheet owns. The gate is right -- muted is what a currency stamp
   looks like everywhere in this app, and a second look for one stamp is the drift the gate
   exists to stop. The gold stays on the absence cells, which wear no stamp.

   THIS COMMENT NAMES NO SELECTOR, AND THAT IS THE SECOND LESSON. It first quoted the refused
   rule in full, and `NoModifierSharesANameWithTheSharedSheet` read the quotation as a live
   selector and failed -- it does not strip comments, where the builder's own gate does. Same
   shape as `#475a` (a docstring that quoted a call and became a seventh call site) and `#487`
   (a comment that quoted the guard it described). Third time; describe, never quote. */
.drf tr.rctot th,.drf tr.rctot td{border-bottom:none;border-top:1px solid var(--line-2);
  color:var(--ink)}
.drf .rcflex,.drf .rccov{margin:10px 0 0;font:400 .84rem/1.6 var(--sans);color:var(--muted);
  max-width:62ch}
.drf .rcflex b,.drf .rccov b{color:var(--ink);font-weight:600}
.drf .rcgone{margin:14px 0 0;font:400 .88rem/1.6 var(--sans);color:var(--muted);max-width:44rem}
@media (max-width:620px){.drf td.overdict{padding-left:10px}
  .drf table.rctbl{font-size:.88rem}
  .drf table.rctbl tbody td,.drf table.rctbl tfoot td{padding-left:5px}
  .drf table.rctbl tbody th,.drf table.rctbl tfoot th{padding-right:5px}
  /* LETTER-SPACING COMES OFF, THE SIZE DOES NOT. `assert_type_floor` refuses anything under
     0.75rem and is right to: five uppercase headers that fit only by shrinking below the
     legibility floor are five headers that should have been four words shorter. */
  /* LETTER-SPACING IS WHAT COMES OFF, NOT THE SIZE. Five uppercase labels carry 31 letters,
     so .11em of tracking is ~17px of the 272px a phone gives this panel -- more than the two
     it was over by. `assert_type_floor` refuses anything under 0.75rem and the labels keep
     theirs. */
  .drf table.rctbl thead th{letter-spacing:normal;padding-left:6px}}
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
        body = (clock_strip(board) + plan_strip(board) + short + leader_block(leader)
                + options_block(leader, rest) + second_ranking_block(board)
                + withheld_block() + footer(board))
    else:
        # `#490`: THE REFUSAL FIRST, THEN WHAT CAN STILL BE SAID. Order is the whole of it --
        # `no_board(why)` keeps its full reason and keeps the top of the page, and the census
        # follows it rather than replacing it.
        body = no_board(why) + roster_census_block(fx.get("roster_census"),
                                                   fx.get("roster_census_why"))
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


def league_format_plan():
    """The plan the placeholder page is built under, read from the one home (`#126`)."""
    import league_format
    return league_format.REBUILDING


def with_board_mode(fx, plan=None):
    """`#492`. The board's posture, from the PRODUCER, onto a fixture that predates it.

    BOTH ARMS HAVE TO REACH A COMMITTED PAGE or the strip is measured by nothing, which is
    `#445`'s lesson and `#490`'s most recent repeat: the UNPLANNED case is what every league
    the owner owns looks like today, and the PLANNED case is the one the setting exists for.
    `plan=None` takes the first, a plan name the second.

    `league_format.FORMATS_PATH` is redirected into a throwaway tree for the duration, because
    a page build must not write to the owner's per-league settings (`#432`) -- the same move
    `build_roster.placeholder_fixture` makes, for the same reason.

    NOT A REGENERATION OF THE FIXTURE. `#490b` records why: `ui_explore/draft_fixture.json`
    predates three items, and rebuilding it here to pick up one key would drag the other
    changes in uninspected.
    """
    import shutil
    import tempfile
    import league_format
    board = fx.get("draft_board")
    if not board:
        return fx
    tmp = pathlib.Path(tempfile.mkdtemp())
    keep = league_format.FORMATS_PATH
    try:
        league_format.FORMATS_PATH = tmp / "league_formats.json"
        if plan:
            league_format.set_team_plan("BUILD-PLAN", plan)
        mode, why, got = ls.board_mode_for("BUILD-PLAN")
    finally:
        league_format.FORMATS_PATH = keep
        shutil.rmtree(tmp, ignore_errors=True)
    fx = dict(fx)
    fx["draft_board"] = {**board, "board_mode": mode, "board_mode_why": why,
                         "team_plan": got,
                         "team_plan_why": "" if got else league_format.WHY_NO_PLAN}
    return fx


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
    # `#492`: this page carries the PLANNED arm of the posture strip. Rebuilding is the plan
    # whose board mode differs most from the unplanned default, so a reader comparing the two
    # committed pages sees the setting actually doing something.
    return with_board_mode(fx, league_format_plan())


def pages() -> dict:
    """`{name: html}` for every committed page this builder owns.

    ONE HOME FOR HOW EACH PAGE IS BUILT (`#126`, `#332`). `main()` wrote the pages and
    `test_round7_pages_say_only_what_they_can._pages` rebuilt them to compare -- two
    descriptions of one pipeline, and they diverged the moment `#492` added a step: the gate
    called `build(fixture)` while `main` called `build(with_board_mode(fixture))`, so the
    committed page was correct and the gate said it was stale. A rebuild gate that builds the
    page a different way is not checking the page.

    `draft_placeholders` joins the comparison here for the first time, which `#445` is the
    argument for: it was written by `main` and rebuilt by nothing.
    """
    out = {}
    for name, fixture in (("draft", LOUD), ("draft_none", QUIET), ("draft_placeholders", None)):
        fx = (placeholder_fixture() if fixture is None
              else with_board_mode(json.loads(pathlib.Path(fixture).read_text())))
        out[name] = build(fx)
    return out


def main(argv=None):
    assert_marks_are_visible()
    assert_no_class_is_already_claimed(css())
    LAND.assert_type_floor(css())
    LAND.assert_vars_resolve(ds.root_css_block(), LAND.font_vars(),
                             ds.position_pill_css_block(), LAND.css(), css())
    # `#492`: THROUGH `pages()`, so the gate that rebuilds these and this loop cannot build
    # them differently. The loud page carries the UNPLANNED posture arm -- no plan set, board
    # priced the way this app has priced it since `#397` with nobody saying so -- and the
    # placeholder page carries the planned one.
    where = {"draft": OUT, "draft_none": OUT_QUIET, "draft_placeholders": OUT_PLACEHOLDER}
    for name, page in pages().items():
        assert_sheet_ships(page, css())
        assert_no_withheld_quantity_is_on_the_page(page, None)
        assert_the_census_never_stands_in_for_a_board(page)
        # A page WITHOUT the refusal is a page with a board, which is the same test
        # `assert_the_census_never_stands_in_for_a_board` makes from the other side.
        if 'class="noboard"' not in page:
            assert_the_board_marks_are_real(page)
        where[name].write_text(page)
        print(f"{where[name]}  {len(page):,} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
