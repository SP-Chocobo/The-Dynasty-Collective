#!/usr/bin/env python3
"""The Matchup room: who I am playing, and how the two rosters compare, position by position.

`#383`. The second room, and the first that puts two priced rosters on one page.

WHAT THIS ROOM DOES, AND WHAT IT DELIBERATELY DOES NOT YET DO. The owner's standing rule asks
for four things -- "clean who, why, and other valid options, at what cost". This room serves
WHO (which two teams, and which players each holds at what price) and it is honest that it does
not yet serve the second half:

    OTHER VALID OPTIONS AT WHAT COST is a LINEUP question -- for each of my starting slots,
    who else could fill it and what would taking him cost me against the optimum. The number
    exists (`optimize_lineup` returns a total, so forcing a candidate in and re-solving gives
    the cost exactly), but there is no helper for "the alternatives for THIS slot" and writing
    one belongs in `lineup_optimizer`, not here, because `#338` forbids the render layer
    deriving it. That is the next item, recorded rather than half-built -- `#336`'s rule, that
    a claim with nowhere to rank is not a repair, applies to a cost with nowhere to come from.

So this page compares HOLDINGS, says so, and does not imply it has compared lineups.

NO TOTALS, for the same reason the Roster room has none: summing `value` across players whose
`priced` flags differ adds measured numbers to stand-in zeros. Here it would be worse than on
one roster, because the two sides can have DIFFERENT coverage -- so a single total per side
would be a comparison between two different-sized measurements presented as one number. Each
side states its own coverage instead, which is `#190`'s rule that `valued_count` travels with
`count`.

THE TWO NUMBERS ARE NOT WRITTEN DOWN ANYWHERE HERE (`#436`). This paragraph used to name them
-- "15 of 16 priced against 13 of 16" -- and so did `coverage`'s docstring and the page's own
footnote. Three homes for a pair that one fixture happened to have, and the footnote printed
them at the owner beneath the two live counts. `footnote` asks `coverage`, like the columns do.
"""
from __future__ import annotations

import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
import league_format as LF   # `#442`: the one home for what a special format removes
import live_source as LS     # `#453`: the one home for WHY a row is unpriced
import shared_reasons as SR  # `#453`: which reasons are true of a SET
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "ui_explore" / "round5"))

import design_system as ds


def _by_path(name, path):
    """Load by PATH -- round5 and round7 both contain `build_landing.py` and
    `build_dashboard.py`, so a plain import binds by `sys.path` order and differs between a
    standalone run and `unittest discover`. `#381` hit this; see its entry."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(name, mod)
    spec.loader.exec_module(mod)
    return mod


_R5_DASH = _by_path("r5m_build_dashboard", ROOT / "ui_explore" / "round5" / "build_dashboard.py")
absent, esc, pill = _R5_DASH.absent, _R5_DASH.esc, _R5_DASH.pill
reason_notes = _R5_DASH.reason_notes   # `#453`: the set's reason, typeset once
LAND = _by_path("r7m_build_landing", HERE / "build_landing.py")
#: ONE HOME for "which positions, in what order, and how is a group sorted" (`#126`). The
#: Roster room settled those questions; a second copy here would be a second answer.
ROOM = _by_path("r7m_build_roster", HERE / "build_roster.py")

LOUD = ROOT / "ui_explore" / "matchup_fixture.json"
BYE = ROOT / "ui_explore" / "matchup_bye_fixture.json"
OUT = HERE / "matchup.html"
OUT_BYE = HERE / "matchup_bye.html"

TYPE_FLOOR_REM = 0.75
NON_TEXT_FLOOR = 3.0
#: Marks this page draws rather than writes. Checked by a gate that reads THIS tuple (`#381`).
MARKS = (("mine rail", "status-ok"), ("theirs rail", "tie-b"))

#: `#453` COLLAPSED THIS TO ONE HOME. It was spelled out here AND in `build_roster.py`,
#: byte-identical on the day it was found -- which is what every second copy in this codebase
#: has looked like the day before it drifted. It now lives with the code that sets `priced`.
UNPRICED_REASON = LS.WHY_UNPRICED
NO_TEAM_REASON = "no team name is on file for this roster"


def assert_marks_are_visible():
    """Reads THIS file's `MARKS`. A gate that cannot fail on the file it guards is hollow."""
    bad = [(n, t, round(ds.contrast_ratio(t, "bg"), 2))
           for n, t in MARKS if ds.contrast_ratio(t, "bg") < NON_TEXT_FLOOR]
    if bad:
        raise SystemExit(f"marks below the {NON_TEXT_FLOOR}:1 non-text floor: {bad}")


def assert_no_class_is_already_claimed(sheet: str):
    """`#381`: scoping under `.mup` does not stop an UNSCOPED shared rule applying here."""
    import re
    mine = set(re.findall(r"\.([A-Za-z][\w-]*)", re.sub(r"/\*.*?\*/", "", sheet, flags=re.S)))
    shared = re.sub(r"/\*.*?\*/", "",
                    LAND.css() + ds.position_pill_css_block() + ds.root_css_block(), flags=re.S)
    clash = sorted((mine - {"mup"}) & set(re.findall(r"\.([A-Za-z][\w-]*)", shared)))
    if clash:
        raise SystemExit(f"{len(clash)} class name(s) this page styles are ALREADY styled by "
                         f"the shared stylesheet: {clash}. Rename them.")


def assert_sheet_ships(page: str, sheet: str):
    """`#381`: a gate on a stylesheet the page does not contain is not a gate."""
    anchors = [l.split("{", 1)[0].strip() for l in sheet.splitlines()
               if l.startswith(".mup") and "{" in l]
    if len(anchors) < 6:
        raise SystemExit(f"only {len(anchors)} `.mup` rules; this gate points at nothing")
    missing = [a for a in anchors if a not in page]
    if missing:
        raise SystemExit(f"{len(missing)} of {len(anchors)} rules are not in the built page -- "
                         f"the stylesheet was gated but never shipped: {missing[:4]}")


def coverage(rows) -> tuple[int, int]:
    """`(priced, total)`. Counted, not derived: `#190`'s rule that a coverage count travels
    beside the thing it qualifies, so a reader can see that two sides measured to different
    depths are not the same measurement before comparing anything across them.

    THE ONE HOME for the pair (`#126`). Both column heads and the page's footnote ask this, so
    the sentence under the columns cannot disagree with the numbers in them."""
    rows = rows or []
    return sum(1 for r in rows if r.get("priced")), len(rows)


def side_column(label, team, rows, rail, league, marks) -> str:
    """`league` IS NOT OPTIONAL, and the first version of this made it so by accident.

    It passed `{"league": {}}` to `position_order`, so `roster_positions` was empty, the
    league-order branch matched nothing and every group fell through to the alphabetical
    fallback -- the page listed DEF, K, QB, RB, TE, WR instead of the league's own QB, RB, WR,
    TE, K, DEF. No error, no gate, a page that looked deliberate. Found by looking at it.

    The fallback itself is right (`#381`: a position the league never declares must still
    appear); what was wrong was reaching it with an empty league, which is the "missing key is
    not a missing value" shape (`#187`) one layer up.
    """
    priced, total = coverage(rows)
    groups = ROOM.grouped({"roster": rows, "starters": []})
    order = ROOM.position_order({"roster": rows, "league": league or {}})
    # `#453`: THE REGION IS THE PAIR, NOT THIS COLUMN, and the first build of this got it
    # wrong. Scoped per column, a side with three unpriced players lifted the sentence to a
    # note while the side with ONE kept it in a tooltip -- the same fact rendered two ways on
    # one screen, which is `#438` exactly. `test_a_reason_is_never_both_lifted_and_titled_on_
    # one_page` is what caught it; I had seen it in the render and talked myself out of it.
    # "Players no provider priced" is a fact about the PAGE, so the plan is made by the caller
    # across both columns and the note is placed once below them.
    def column(marks):
        blocks = ""
        for pos in order:
            blocks += f'''
<div class="pgrp">{pill(pos)}<ul class="plist">''' + "".join(
                f'''<li><span class="nm">{esc(r.get("name") or "")}</span>'''
                f'''<span class="vl">{esc(f"{float(r.get('value') or 0.0):.0f}") if r.get("priced") else absent(UNPRICED_REASON, marks.mark_for(UNPRICED_REASON))}</span></li>'''
                for r in groups[pos]) + "</ul></div>"
        return f'''
<section class="side {rail}">
  <div class="shead">
    <p class="slabel">{esc(label)}</p>
    <p class="steam">{esc(team) if team else absent(NO_TEAM_REASON, marks.mark_for(NO_TEAM_REASON))}</p>
    <p class="scov"><b>{priced}</b> of <b>{total}</b> priced</p>
  </div>
  {blocks}
</section>'''

    return column(marks)


NO_PRICE_REASON = ("nothing priced this roster, so no option can be costed -- every "
                   "alternative would read as free, which is not a cheap decision but an "
                   "unmeasured one")


def options_block(fx) -> str:
    """`#385`. The owner's rule, placed: "other valid options, at what cost".

    Reads `lineup_options.bench_options`, which the PRODUCER already collapsed to one row per
    benched player at his cheapest slot. This function sorts nothing, totals nothing and
    decides nothing (`#338`) -- it places rows the engine ordered.

    An unpriced bench player is named under his own sentence rather than listed with a cost,
    because he has none: his row carries 0.0 as a stand-in, and printing that would make him
    read as the cheapest option on the page (`#346`/`#190`).
    """
    # `#442`. THE WHOLE PANEL IS MOOT IN BEST BALL, and it was still being printed. A format
    # that chooses the highest-scoring eligible lineup automatically has no start/sit decision,
    # so "what each would cost against the best legal lineup" prices a choice the owner cannot
    # make -- four costed rows under a headline naming options that do not exist. The numbers
    # are real and that is exactly the problem: they read as a recommendation.
    #
    # The costs are WITHHELD rather than re-captioned. `#346`'s rule is that a figure which
    # cannot mean what its column says must not be printed under that column, and there is no
    # honest second caption here: the cost of a decision nobody makes is not a smaller cost.
    moot = removed_note(fx, LF.NO_LINEUP_DECISION)
    if moot:
        return ('<section class="opts"><p class="ohead">No lineup decision in this format</p>'
                '<p class="osub">' + esc(moot) + ' Costs against a best legal lineup are not '
                'shown, because there is no alternative lineup to choose instead.</p></section>')

    opts = fx.get("lineup_options")
    if not opts:
        return ('<section class="opts"><p class="ohead">Other valid options</p>'
                '<p class="onone">' + absent(NO_PRICE_REASON) + '</p></section>')
    bench = opts.get("bench_options") or []
    unmeasured = opts.get("bench_unmeasured") or []
    name = {r.get("id"): r.get("name") for r in (fx.get("roster") or [])}

    rows = ""
    for b in bench:
        who = esc(name.get(b["player_id"]) or b["player_id"])
        cost = esc("{:.0f}".format(b["cost"]))
        # THE RESULTING TOTAL IS REACHABLE, which `lineup_optimizer` requires of anything that
        # shows one of its deltas: "RETURNS BOTH TOTALS, NEVER THE DELTA ALONE ... so a caller
        # (or a human auditing a recommendation) can see both lineups' actual totals, not just
        # trust a single subtracted number."
        #
        # IN A TITLE RATHER THAN A SECOND COLUMN. The owner's rule rejects "every variable", and
        # a second number on every row is exactly that -- but a cost with no way to check it is
        # the figure most likely to be trusted unseen, which is the risk that rule was written
        # against. Hovering is the same affordance `absent()` uses for its reasons.
        whole = esc("{:.0f}".format(b["lineup_value"]))
        rows += ('<li><span class="onm">' + who + '</span>'
                 '<span class="oslot">at ' + esc(b["label"]) + '</span>'
                 '<span class="ocost" title="best legal lineup with him starting: ' + whole +
                 '">&minus;' + cost + '</span></li>')
    body = ('<ul class="olist">' + rows + '</ul>' if bench else
            '<p class="onone">Every priced player on this roster is already starting, so there '
            'is no bench decision to make.</p>')

    # `#479`. TWO POPULATIONS, PLACED APART. This said "Also on the bench, with no price on
    # file: <17 names>. Not listed above because an unpriced player is unmeasured, not free."
    # After `#474b`/`#476` that sentence was wrong about most of them: Jaquan Brisker is
    # projected for 136 points, Julian Love 126, Xavier Hutchinson 123, and calling them
    # unmeasured understates the owner's own roster. The producer makes the split
    # (`bench_unmeasured_detail`); this places it and derives nothing (`#338`).
    extra = ""
    # THREE CASES, NOT TWO, and the third is the one `#187` exists for: an ABSENT flag is not
    # a known `False`. A producer that predates `#479` -- or any consumer handing this page
    # rows it built itself -- carries no `projected` key at all, and saying "nothing on file"
    # about a row whose production nobody asked about is a claim this page cannot support.
    # Caught by `test_every_committed_page_matches_its_builder`: the committed fixture has no
    # such key and the first version of this re-described all of its bench as blank.
    detail = {d["player_id"]: d for d in (opts.get("bench_unmeasured_detail") or [])}
    projected = [i for i in unmeasured if detail.get(i, {}).get("projected") is True]
    nothing = [i for i in unmeasured if detail.get(i, {}).get("projected") is False]
    unknown = [i for i in unmeasured
               if i not in set(projected) and i not in set(nothing)]
    if projected:
        named = ", ".join(
            "<b>" + esc(name.get(i) or i) + "</b> (" +
            esc("{:.0f}".format(detail[i]["projection"])) + ")"
            for i in projected)
        extra += ('<p class="ounmeasured">Also on the bench, with a point projection but no '
                  'dynasty price: ' + named + '. Not costed above because the cost of an '
                  'option is struck in asset value, and theirs is withheld &mdash; they are '
                  '<b>unmeasured as assets</b> and <b>measured as producers</b>, which are '
                  'answers to different questions.</p>')
    if nothing:
        named = ", ".join("<b>" + esc(name.get(i) or i) + "</b>" for i in nothing)
        extra += ('<p class="ounmeasured">And on the bench with nothing on file at all: ' +
                  named + '. Not listed above because an unpriced player is <b>unmeasured</b>, '
                  'not free.</p>')
    if unknown:
        # The pre-`#479` sentence, kept VERBATIM for rows whose production was never reported.
        # It says only what such a row supports: no price. It does not say "unmeasured as a
        # producer", because nobody asked.
        named = ", ".join("<b>" + esc(name.get(i) or i) + "</b>" for i in unknown)
        extra += ('<p class="ounmeasured">Also on the bench, with no price on file: ' + named +
                  '. Not listed above because an unpriced player is <b>unmeasured</b>, not '
                  'free.</p>')

    optimum = esc("{:.0f}".format(opts["optimum"]))
    return ('<section class="opts">'
            '<p class="ohead">Other valid options</p>'
            '<p class="osub">What each would cost against the best legal lineup '
            '(<b>' + optimum + '</b>). Taking none of them is also valid &mdash; the cost is '
            'what it costs, not a verdict.</p>' + body + extra + '</section>')


def format_badge(fx) -> str:
    """`#442`. The special format, marked as the OWNER'S WORD rather than Sleeper's.

    `league_format.WHY_PROVENANCE_TRAVELS` is the reason this is a badge with a title and not
    one more word in the subtitle line: every other fact in that line is Sleeper's own answer,
    and "shown as a bare peer of Dynasty this reads as one more detected fact, which is the
    one thing it is not". The producer supplies both the label and the sentence; this places
    them (`#338`).
    """
    label = fx.get("special_format")
    if not label:
        return ""
    why = fx.get("special_format_why") or ""
    prov = fx.get("special_format_provenance") or ""
    return ('<span class="fmt" title="' + esc(why) + '">' + esc(label) +
            ('<span class="fmtp">' + esc(prov) + '</span>' if prov else '') + '</span>')


def removed_note(fx, question) -> str:
    """The producer's sentence for a question this format does not have, or "".

    Keyed by the QUESTION, so this page never names a format and never decides what one
    means -- `league_format.REMOVED_BY` owns that, and a room asks only whether its own
    headline still stands.
    """
    return (fx.get("format_removes") or {}).get(question) or ""


def footnote(fx) -> str:
    """Why coverage is stated per side, in THIS page's own numbers (`#436`).

    IT USED TO QUOTE LITERALS. "comparing a 15-of-16 measurement against a 13-of-16 one" was
    fixed prose that happened to be the loud fixture's numbers, printed directly beneath the
    two live counts the columns derive. Measured: un-pricing three of my own players moved the
    columns to 10 of 16 and this paragraph did not move. On the owner's real league it would
    state two numbers that are not theirs, under two that are.

    AND IT CLAIMED TWO SIDES ON A PAGE WITH ONE. The bye page has no opponent, so "comparing X
    against Y" described a comparison the page had not made -- `#399`'s shape, a sentence
    outliving the thing it explains.

    `coverage` is the one home for the pair (`#126`): the columns ask it and so does this, so
    the paragraph cannot disagree with the heads above it.
    """
    mine = coverage(fx.get("roster"))
    # `#442`. ASK THE FORMAT, NOT JUST THE FIXTURE. `build` suppresses the opponent column
    # for a format that has none, and the first version of that change rebound `opp` only
    # inside `build` -- so this function still saw the snapshot's nominal opponent and
    # printed "Coverage is stated per side: 13 of 16 here against 15 of 16 there" beneath a
    # page showing ONE side. That is `#436` again, in the very paragraph whose docstring
    # records `#436`: a footnote stating numbers that are not this page's.
    opp = None if removed_note(fx, LF.NO_OPPONENT) else fx.get("opponent")
    if not opp:
        # `#442`: "this week" is the BYE reading. A Chopped league has no opponent in any
        # week, so the clause has to follow the cause the page is actually reporting -- the
        # same correction the heading above needed, in the one other sentence that names it.
        when = 'in this format' if removed_note(fx, LF.NO_OPPONENT) else 'this week'
        return ('<p class="mfoot">Your roster is priced in one pass: '
                f'<b>{mine[0]}</b> of <b>{mine[1]}</b> have a price on file. With no opponent '
                f'{when} there is no second side, so nothing is compared and no total is '
                'struck here.</p>')
    theirs = coverage(opp.get("roster"))
    same = "" if mine != theirs else (
        ' They happen to match this week, which is not something to rely on: the next sync '
        'can move either one.')
    return ('<p class="mfoot">Both rosters are priced in one pass with one contested set, so '
            'the same player carries the same number on either side. Coverage is stated per '
            f'side: <b>{mine[0]}</b> of <b>{mine[1]}</b> here against <b>{theirs[0]}</b> of '
            f'<b>{theirs[1]}</b> there &mdash; comparing two measurements of different reach '
            f'without saying so is how a total becomes a lie.{same}</p>')


def no_opponent(why, head="No opponent this week") -> str:
    """`#187`: the absence carries the reason the PRODUCER gave, never one invented here.

    THE HEADING IS A PARAMETER BECAUSE THE CAUSES ARE NOT THE SAME, and rendering `#442`
    is what caught it. Reusing this branch for a Chopped league -- correctly, since there
    is one home for "this page has no second side" -- printed the format's own sentence
    under "No opponent THIS WEEK", which says a bye. In Chopped there is no opponent in any
    week, so the heading contradicted the reason directly beneath it (`#399`: a heading
    outliving the cause it was written for). Default unchanged, so the bye path reads as
    before and the caller that knows better says so.
    """
    return f'''
<section class="nobody">
  <p class="nhead">{esc(head)}</p>
  <p class="nwhy">{esc(why) if why else absent("the producer gave no reason, which is itself a defect")}</p>
</section>'''


def css() -> str:
    """Matchup-only rules, EVERY ONE scoped under `.mup`, with names the shared sheet does not
    already claim (`#381` -- scoping alone does not protect against an unscoped shared rule)."""
    return """
.mup{max-width:70rem;margin:0 auto;padding:0 22px 64px;position:relative;z-index:2}
.mup .mhead{display:flex;align-items:baseline;gap:14px;flex-wrap:wrap;margin:4px 0 18px}
.mup .mhead h1{font:400 1.75rem/1.15 var(--display);color:var(--gold-b);margin:0;
  letter-spacing:.04em}
.mup .mhead p{margin:0;color:var(--muted);font-size:.86rem}
.mup .arm{font:400 .8rem/1 var(--mono);color:var(--dim)}
.mup .fmt{display:inline-flex;align-items:baseline;gap:6px;padding:3px 9px;border:1px solid var(--line);border-radius:999px;font:600 .8rem/1.1 var(--sans);color:var(--ink);background:var(--surface-2);cursor:help}
.mup .fmtp{font:400 .75rem/1 var(--mono);color:var(--dim);letter-spacing:.02em}
.mup .opts{margin:0 0 28px;padding:16px 18px;border-radius:8px;
  border:1px solid var(--line-2);background:var(--surface-2)}
.mup .ohead{margin:0;font:400 1.05rem/1.2 var(--display);color:var(--gold-b);
  letter-spacing:.04em}
.mup .osub{margin:6px 0 14px;color:var(--muted);font-size:.84rem;max-width:56rem}
.mup .osub b{color:var(--ink);font-family:var(--mono)}
.mup ul.olist{list-style:none;margin:0;padding:0;display:grid;
  grid-template-columns:repeat(auto-fit,minmax(16rem,1fr));gap:2px 20px}
.mup ul.olist li{display:flex;align-items:baseline;gap:10px;padding:6px 0;
  border-bottom:1px solid var(--line)}
.mup .onm{color:var(--ink);font-size:.92rem;flex:1;min-width:0;overflow-wrap:anywhere}
.mup .oslot{color:var(--dim);font:400 .76rem/1 var(--mono);flex:0 0 auto}
.mup .ocost{font:400 .95rem/1 var(--mono);font-variant-numeric:tabular-nums;
  color:var(--gold);flex:0 0 auto;min-width:3rem;text-align:right}
.mup .onone{margin:0;color:var(--muted);font-size:.86rem}
.mup .ounmeasured{margin:13px 0 0;color:var(--dim);font-size:.82rem;max-width:56rem}
.mup .ounmeasured b{color:var(--muted)}
.mup .pair{display:grid;grid-template-columns:1fr 1fr;gap:26px;align-items:start}
.mup .side{border-top:2px solid var(--line-2);padding-top:12px;min-width:0}
.mup .side.ours{border-top-color:var(--status-ok)}
.mup .side.theirs{border-top-color:var(--tie-b)}
.mup .shead{margin:0 0 16px}
.mup .slabel{margin:0;font:400 .75rem/1 var(--display);letter-spacing:.14em;
  text-transform:uppercase;color:var(--dim)}
.mup .steam{margin:5px 0 0;font:400 1.1rem/1.2 var(--display);color:var(--ink)}
.mup .scov{margin:4px 0 0;font-size:.8rem;color:var(--muted)}
.mup .scov b{font-family:var(--mono);color:var(--ink)}
.mup .pgrp{display:flex;gap:10px;align-items:flex-start;margin:0 0 12px}
.mup ul.plist{list-style:none;margin:0;padding:0;flex:1;min-width:0}
.mup ul.plist li{display:flex;justify-content:space-between;gap:10px;padding:4px 0;
  border-bottom:1px solid var(--line);font-size:.9rem}
.mup .nm{color:var(--ink);overflow-wrap:anywhere}
/* `#453`: `min-width:0` IS THE WHOLE FIX FOR THE PHONE BLOWOUT, and this sheet already knew
   the rule -- `.onm`, `.side` and `ul.plist` all carry it, and this one flex item holding an
   absence did not. A flex item defaults to `min-width:auto`, which forbids shrinking below its
   CONTENT; when `#429`'s touch reveal put a 192-character sentence inside this cell, the cell
   grew to its 1515px max-content and took the document from 390px to 1614px. With shrinking
   allowed the same sentence wraps to 244px and grows DOWNWARD, which is what a reader wants.
   Measured, not reasoned: a scan of every titled absence on all 20 committed pages found this
   to be the ONLY one sitting in a non-shrinking flex item, and
   `test_a_reason_cannot_widen_the_page_it_explains` is that scan, kept. */
.mup .vl{font-family:var(--mono);font-variant-numeric:tabular-nums;color:var(--muted);
  flex:0 1 auto;min-width:0}
.mup .nobody{border:1px solid var(--line-2);border-radius:8px;padding:22px 24px;
  background:var(--surface-2)}
.mup .nhead{margin:0;font:400 1.1rem/1.2 var(--display);color:var(--gold-b)}
.mup .nwhy{margin:8px 0 0;color:var(--muted);font-size:.9rem;max-width:44rem}
.mup .mfoot{margin:30px 0 0;color:var(--dim);font-size:.82rem;max-width:48rem}
@media (max-width:760px){.mup .pair{grid-template-columns:1fr;gap:30px}}
"""


def build(fx, home=None, unbuilt=(), room_href=None) -> str:
    opp, why = fx.get("opponent"), fx.get("opponent_why")
    # `#442`. CHOPPED HAS NO OPPONENT AT ALL, and the page was naming one. Sleeper can still
    # report a nominal matchup row for an elimination league, so the snapshot may well carry
    # an `opponent` -- rendering it put a head-to-head comparison on a page whose format has
    # no head-to-head. The format's own sentence replaces the pair, through the SAME branch
    # the bye week already uses, so there is one home for "this page has no second side".
    no_opp = removed_note(fx, LF.NO_OPPONENT)
    head = "No opponent this week"
    if no_opp:
        opp, why, head = None, no_opp, "No opponent in this format"
    league = fx.get("league") or {}
    # `adjacent=False` (`#453`): the note sits BELOW a two-column grid, so a reader cannot
    # tell which dashes it covers without a marker. That is a fact about this layout, which
    # `shared_reasons` cannot see and this page can.
    body = (SR.two_pass(lambda marks:
            f'<div class="pair">'
            f'{side_column("You", fx.get("team"), fx.get("roster"), "ours", league, marks)}'
            f'{side_column("Opponent", opp.get("team"), opp.get("roster"), "theirs", league, marks)}'
            f'</div>{reason_notes(marks.notes)}',
            adjacent=False)) if opp else no_opponent(why, head)
    # WITH NO OPPONENT, THE ABSENCE LEADS (`#436`). Rendered, the bye page opened with a table
    # of costed alternatives and said "No opponent this week" underneath it -- so a reader met
    # the answer to "what else could I start" before the answer to "who am I playing". The
    # normal page keeps options first: there the pair is right below, and the options panel is
    # the owner's own rule ("other valid options, at what cost") rather than a buried state.
    panels = f"{options_block(fx)}\n  {body}" if opp else f"{body}\n  {options_block(fx)}"
    # BOTH SIDES READ THE SAME LEAGUE, deliberately: they are in it together, so a difference
    # in group order between the two columns could only come from a bug.
    arm = (fx.get("_provenance") or {}).get("format")
    return f"""{LAND.head('Matchup', css())}
{LAND.topbar(None, None, home=bool(home), active='Matchup', home_href=home,
             unbuilt=unbuilt, room_href=room_href or LAND.room_fragment)}
<div class="mup">
  <div class="mhead"><h1>Matchup</h1>
    <p>{esc(fx.get("league_name")) if fx.get("league_name") else absent("this capture carries a league CONFIG but no league name")}</p>
    {format_badge(fx)}
    {f'<code class="arm">{esc(arm)}</code>' if arm else ''}
  </div>
  {panels}
  {footnote(fx)}
</div>
</body></html>"""


def main(argv=None):
    assert_marks_are_visible()
    assert_no_class_is_already_claimed(css())
    LAND.assert_type_floor(css())
    LAND.assert_vars_resolve(ds.root_css_block(), LAND.font_vars(),
                             ds.position_pill_css_block(), LAND.css(), css())
    for path, fixture in ((OUT, LOUD), (OUT_BYE, BYE)):
        page = build(json.loads(fixture.read_text()))
        assert_sheet_ships(page, css())
        path.write_text(page)
        print(f"{path}  {len(page):,} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
