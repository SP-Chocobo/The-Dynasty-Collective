#!/usr/bin/env python3
"""The League room: where every team actually stands, and where the record and the scoring
behind it disagree.

`#389`. The third room.

WHY A STANDINGS TABLE AT ALL, when `#383` rejected one. That item chose Matchup over League and
said why: "a standings table serves none of the owner's rule". That ruling was right about a
BARE table and it is the reason this page is not one. Sleeper already shows the owner his
record; a page that reprints it has cost him a click to learn nothing.

What this room adds is the one thing a standings screen never says out loud: THE LEAGUE'S TWO
ORDERINGS, SIDE BY SIDE. A team can be 8th by wins and 1st by points scored, and the two facts
are both measured, both already in the payload Sleeper returns, and never stated against each
other. `league_standings.standings_ranks` computes both (`#338` -- this page places them), and
the page states the pair for MY row in a sentence and for every other row in two columns.

AND IT STOPS THERE. It does not say "unlucky", because that needs a magnitude nobody has
argued for -- how many places apart is unlucky? `#56`: a bound is not a threshold. The owner's
rule asks for clean dissemination, not a verdict: "for any pick you make, there are going to be
multiple valid options, which means that not taking the engine's #1 isn't inherently wrong".
The same posture applies to a record. Two numbers, no adjective.

POINTS AGAINST IS MEASURED AND DELIBERATELY NOT A COLUMN. `team_standings` returns it and this
page leaves it out, because it is a fact about a team's OPPONENTS' scoring and this page is
about the two orderings of its own. "I dont need all the variables, i dont need every
everything." The footer says it exists rather than letting a reader wonder whether it was lost.
"""
from __future__ import annotations

import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
import league_format as LF   # `#442`
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "ui_explore" / "round5"))

import design_system as ds
import league_standings


def _by_path(name, path):
    """Load by PATH -- round5 and round7 both contain `build_landing.py` and
    `build_dashboard.py`, so a plain import binds by `sys.path` order and differs between a
    standalone run and `unittest discover` (`#381`)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(name, mod)
    spec.loader.exec_module(mod)
    return mod


_R5_DASH = _by_path("r5l_build_dashboard", ROOT / "ui_explore" / "round5" / "build_dashboard.py")
absent, esc = _R5_DASH.absent, _R5_DASH.esc
LAND = _by_path("r7l_build_landing", HERE / "build_landing.py")

LOUD = ROOT / "ui_explore" / "league_fixture.json"
QUIET = ROOT / "ui_explore" / "league_nogames_fixture.json"
OUT = HERE / "league.html"
OUT_QUIET = HERE / "league_nogames.html"
#: `#451b`. THE PLACEHOLDER STATE AS ITS OWN COMMITTED PAGE. The queue block renders only for
#: a league that runs the arrangement, so without this page no rendering gate ever measures it
#: -- which is exactly `#445`: three gates hand-listed eight of twenty pages and the twelve
#: they missed included every empty-state variant. A state that exists and is never committed
#: is a state nothing looks at.
OUT_PLACEHOLDER = HERE / "league_placeholders.html"

#: The owner's 16-team league, as its `roster_positions` really are. Used only to build the
#: page above; the page's NUMBERS all come from the producer.
PLACEHOLDER_ROSTER = (["QB", "RB", "RB", "WR", "WR", "TE", "FLEX", "FLEX", "FLEX", "SUPER_FLEX",
                       "DL", "DL", "LB", "LB", "DB", "DB", "IDP_FLEX", "IDP_FLEX", "IDP_FLEX",
                       "IDP_FLEX", "K", "K", "K"] + ["BN"] * 10)

TYPE_FLOOR_REM = 0.75
NON_TEXT_FLOOR = 3.0
#: Marks this page draws rather than writes. Checked by a gate that reads THIS tuple (`#381`).
MARKS = (("my row's rail", "gold"),)

NO_RECORD_REASON = (
    "this roster reports no won-lost record. Sleeper returns wins, losses and ties inside each "
    "roster's own `settings` block and this one carries none of them — which is not the "
    "same fact as a team that has played and stands at 0-0-0, so neither a record nor a rank "
    "is stated for it")


def assert_marks_are_visible():
    """Reads THIS file's `MARKS`. A gate that cannot fail on the file it guards is hollow."""
    bad = [(n, t, round(ds.contrast_ratio(t, "bg"), 2))
           for n, t in MARKS if ds.contrast_ratio(t, "bg") < NON_TEXT_FLOOR]
    if bad:
        raise SystemExit(f"marks below the {NON_TEXT_FLOOR}:1 non-text floor: {bad}")


def assert_no_class_is_already_claimed(sheet: str):
    """`#381`: scoping under `.lgu` does not stop an UNSCOPED shared rule applying here."""
    import re
    mine = set(re.findall(r"\.([A-Za-z][\w-]*)", re.sub(r"/\*.*?\*/", "", sheet, flags=re.S)))
    shared = re.sub(r"/\*.*?\*/", "",
                    LAND.css() + ds.position_pill_css_block() + ds.root_css_block(), flags=re.S)
    clash = sorted((mine - {"lgu"}) & set(re.findall(r"\.([A-Za-z][\w-]*)", shared)))
    if clash:
        raise SystemExit(f"{len(clash)} class name(s) this page styles are ALREADY styled by "
                         f"the shared stylesheet: {clash}. Rename them.")


def assert_sheet_ships(page: str, sheet: str):
    """`#381`: a gate on a stylesheet the page does not contain is not a gate."""
    anchors = [l.split("{", 1)[0].strip() for l in sheet.splitlines()
               if l.startswith(".lgu") and "{" in l]
    if len(anchors) < 6:
        raise SystemExit(f"only {len(anchors)} `.lgu` rules; this gate points at nothing")
    missing = [a for a in anchors if a not in page]
    if missing:
        raise SystemExit(f"{len(missing)} of {len(anchors)} rules are not in the built page -- "
                         f"the stylesheet was gated but never shipped: {missing[:4]}")


def ordinal(n) -> str:
    """`8` -> `8th`. FORMATTING, not derivation -- the same class of thing as `f"{v:.0f}"`, and
    not a breach of `#338`: the rank is the producer's, and this chooses the two letters
    English puts after it. 11th/12th/13th are the cases a naive `n % 10` gets wrong."""
    if n is None:
        return ""
    suffix = "th" if n % 100 in (11, 12, 13) else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


NO_TIES_REASON = (
    "this roster's record is reported without a ties field, so the third number is not shown "
    "rather than printed as a 0 \u2014 an unreported tie count and a measured zero ties are "
    "different facts (`#187`). The wins and losses are real and are stated")


def record_text(row) -> str:
    """`9-4-0`, or `8-5` and an absence when the snapshot reports no ties.

    `#391`. ONE HOME for the spelling, because the card and the table both state it and a
    second copy is how they come to disagree. Never fabricates the third number: `#389` learnt
    the cost of reading an absent `ties` as a reason to say nothing, and printing `-0` instead
    would be the opposite error -- asserting a measurement nobody made.
    """
    base = f'{row["wins"]}-{row["losses"]}'
    if row.get("ties") is None:
        return esc(base) + "-" + absent(NO_TIES_REASON)
    return esc(f'{base}-{row["ties"]}')


def standing_line(row) -> str:
    """MY row's two ranks, in a sentence. Reads both ranks from the producer and states them;
    it does not compare them, because the comparison is the reader's (`#56`).

    A row with a record always has both ranks, so the absent arm here is for the row that has
    neither -- which is reachable: my roster can be in the table with no settings block, and
    then the only honest sentence is that there is no record to place.
    """
    if row.get("rank_by_wins") is None or row.get("rank_by_points") is None:
        return f'<p class="mywhere">{absent(NO_RECORD_REASON)}</p>'
    return ('<p class="mywhere">You are <b>' + esc(ordinal(row["rank_by_wins"])) +
            ' by wins</b> and <b>' + esc(ordinal(row["rank_by_points"])) +
            ' by points scored</b>.</p>')


def mine_block(rows, why) -> str:
    """Where the reader stands, before the table he has to find himself in.

    `mine` IS THE PRODUCER'S FLAG, never a search done here (`#338`/`#126`). When no row
    carries it, the reason comes from the producer's own `whose_roster` basis -- the same
    sentence the dashboard's banner carries -- so this page cannot contradict the rest of the
    app about whether it knows who the reader is (`#371`).
    """
    mine = next((r for r in rows if r.get("mine")), None)
    if mine is None:
        return ('<section class="mycard none"><p class="mylabel">Where you stand</p>'
                '<p class="mywhere">' +
                (absent(why) if why else
                 absent("no row in this table is flagged as yours and the producer gave no "
                        "reason, which is itself a defect")) + '</p></section>')
    rec = (record_text(mine) if league_standings.has_displayable_record(mine) else None)
    return ('<section class="mycard"><p class="mylabel">Where you stand</p>'
            '<p class="myteam">' + (esc(mine["team"]) if mine.get("team") else
                                    absent("no manager name is on file for your roster")) +
            (f'<span class="myrec">{rec}</span>' if rec else '') + '</p>' +
            standing_line(mine) + '</section>')


def table(rows) -> str:
    """The table, in the order `team_standings` returned -- this function sorts nothing.

    A ROW WITH NO RECORD GETS ONE SPANNING CELL, not four absences. The four would each carry
    the same reason and read as four separate failures; it is one fact about one roster, and
    `#187` asks that the absence carry its reason, not that it be repeated per column.
    """
    body = ""
    for row in rows:
        cls = " me" if row.get("mine") else ""
        team = (esc(row["team"]) if row.get("team")
                else absent("no manager name is on file for this roster"))
        if not league_standings.has_displayable_record(row):
            # THE WORDS ARE ON THE PAGE, not only in the hover. `absent()` is built for a cell
            # under a column heading, where the dash is read against a label that says what is
            # missing; a cell spanning four columns has no such label, and rendered as a lone
            # dash this row read as damage rather than as a roster with no record. Found by
            # looking at it -- every gate was green (`#381`, `#383`).
            body += (f'<tr class="trow{cls}"><th scope="row">{team}</th>'
                     f'<td class="norec" colspan="4">No record reported '
                     f'{absent(NO_RECORD_REASON)}</td></tr>')
            continue
        pts = (esc(f'{row["points_for"]:.1f}') if row.get("points_for") is not None
               else absent("this roster reports a record but no points total, so Sleeper's "
                           "`settings.fpts` is absent where `settings.wins` is not"))
        prank = (esc(ordinal(row["rank_by_points"])) if row.get("rank_by_points") is not None
                 else absent("no points total, so there is nothing to rank"))
        body += (f'<tr class="trow{cls}"><th scope="row">{team}</th>'
                 f'<td class="rec">{record_text(row)}</td>'
                 f'<td class="pts">{pts}</td>'
                 f'<td class="rk">{esc(ordinal(row["rank_by_wins"]))}</td>'
                 f'<td class="rk">{prank}</td></tr>')
    return f'''
<table class="tbl">
  <caption class="tcap">In the league's own order: wins first, then points as the tiebreak.</caption>
  <thead><tr>
    <th scope="col">Team</th><th scope="col">W-L-T</th><th scope="col">Points</th>
    <th scope="col">By wins</th><th scope="col">By points</th>
  </tr></thead>
  <tbody>{body}</tbody>
</table>'''


def no_table(why) -> str:
    """`#187`: the absence carries the reason the PRODUCER gave, never one invented here."""
    return f'''
<section class="notbl">
  <p class="nhd">No standings</p>
  <p class="nwy">{esc(why) if why else absent("the producer gave no reason, which is itself a defect")}</p>
</section>'''


def css() -> str:
    """League-only rules, EVERY ONE scoped under `.lgu`, with names the shared sheet does not
    already claim (`#381` -- scoping alone does not protect against an unscoped shared rule)."""
    return """
.lgu{max-width:52rem;margin:0 auto;padding:0 22px 64px;position:relative;z-index:2}
.lgu .lhead{display:flex;align-items:baseline;gap:14px;flex-wrap:wrap;margin:4px 0 18px}
.lgu .lhead h1{font:400 1.75rem/1.15 var(--display);color:var(--gold-b);margin:0;
  letter-spacing:.04em}
.lgu .lhead p{margin:0;color:var(--muted);font-size:.86rem}
.lgu .larm{font:400 .8rem/1 var(--mono);color:var(--dim)}
.lgu .fmtp{margin:34px 0 0;padding:18px 20px;border:1px solid var(--line);border-radius:10px;background:var(--surface-2);max-width:46rem}
.lgu .fhead{margin:0 0 6px;font:600 1rem/1.2 var(--display);color:var(--gold-b);letter-spacing:.03em}
.lgu .fwhy{margin:0 0 14px;font:400 .85rem/1.5 var(--sans);color:var(--muted)}
.lgu .fform{display:flex;gap:10px;flex-wrap:wrap;align-items:center}
/* `#450`: the second axis, and -- when it is on -- the sentence saying what those slots
   actually hold. `#187`: the claim leaves the board and the reason does not leave with
   it, or a reader sees an empty kicker slot and no explanation anywhere.
   `#451b` REPLACED THAT CONTROL WITH A SELECT, so `.fchk` and the swatch override it needed
   went with it (`#399`: a reason outliving its cause). The lesson survives as a rule rather
   than as dead CSS -- a browser-default tickbox paints SYSTEM BLUE, which is why this panel
   has none; the select below takes the palette explicitly. `#387` is why this comment does
   not spell the property or the input type: a text guard is defeated by prose naming what
   it forbids, and the guard for this one reads this file. */
.lgu .fwhy2{margin:14px 0 0}
/* `#492`: the plan panel is the format panel's twin and borrows its whole look deliberately --
   both are manual per-league settings and a second visual language for the second one would
   say they are different kinds of control when the only difference is what they are about.
   The one rule of its own is the gap, so the two read as two panels rather than one tall one. */
.lgu .planp{margin-top:22px}
.lgu .fheld{margin:8px 0 0;font:400 .82rem/1.55 var(--sans);color:var(--dim);
  max-width:74ch}
.lgu .fform select{font:400 .9rem/1.3 var(--sans);color:var(--ink);background:var(--surface-2);border:1px solid var(--line);border-radius:7px;padding:7px 10px}
/* `#451b`: the slot picker's own label, and the block that says what those slots hold. */
.lgu .fsel{display:inline-flex;align-items:center;gap:8px;font:400 .85rem/1.3 var(--sans);
  color:var(--muted);flex-wrap:wrap}
/* Sized to its own content. Left to `flex-wrap`'s defaults this select grew to fill the row --
   500px of control for a one-character value, which reads as the page's main input when it is
   the smaller of two. `min-width` keeps the "nothing" option legible. */
.lgu .fsel select{flex:0 1 auto;min-width:11rem;max-width:100%}
.lgu .qblk{margin:16px 0 0;padding:14px 16px;border-radius:8px;border:1px solid var(--line-2);
  border-left:3px solid var(--gold);background:var(--surface)}
.lgu .qhead{margin:0 0 8px;font:600 .9rem/1.3 var(--display);color:var(--gold-b);
  letter-spacing:.02em}
.lgu .qnext{margin:0 0 6px;font:400 .95rem/1.45 var(--sans);color:var(--ink)}
.lgu .qval{font:600 1rem/1 var(--mono);color:var(--gold-b)}
.lgu .qamong{margin:0 0 8px;font:400 .88rem/1.5 var(--sans);color:var(--muted)}
.lgu .qsrc{margin:0;font:400 .76rem/1.5 var(--mono);color:var(--dim);overflow-wrap:anywhere}
/* THE REVEAL. 44px of touch target on the summary, because `#428` measured what this panel
   costs a reader on a phone when the reason is only reachable by hover. */
.lgu .qmore{margin:12px 0 0}
.lgu .qmore summary{cursor:pointer;min-height:44px;display:flex;align-items:center;gap:9px;
  font:600 .75rem/1 var(--display);letter-spacing:.14em;text-transform:uppercase;
  color:var(--gold);list-style:none}
.lgu .qmore summary::-webkit-details-marker{display:none}
/* THE AFFORDANCE. `display:flex` on a summary removes the browser's own disclosure marker, so
   the first rendering of this read as a heading rather than a control -- a reader would never
   have opened it. Found by looking at the page; no gate measures whether a control looks like
   one. Drawn rather than left to the default so it wears the palette and rotates on open. */
.lgu .qmore summary::before{content:"";width:0;height:0;flex:none;
  border-left:5px solid currentColor;border-top:4px solid transparent;
  border-bottom:4px solid transparent;transition:transform .14s ease}
.lgu .qmore[open] summary::before{transform:rotate(90deg)}
.lgu .qmore[open] summary{color:var(--gold-b)}
@media (prefers-reduced-motion:reduce){.lgu .qmore summary::before{transition:none}}
.lgu .qblk .qwhy{margin:6px 0 0;font:400 .8rem/1.55 var(--sans);color:var(--dim);max-width:74ch}
.lgu .mycard{margin:0 0 26px;padding:16px 18px;border-radius:8px;
  border:1px solid var(--line-2);border-left:3px solid var(--gold);
  background:var(--surface-2)}
.lgu .mycard.none{border-left-color:var(--line-2)}
.lgu .mylabel{margin:0;font:400 .75rem/1 var(--display);letter-spacing:.14em;
  text-transform:uppercase;color:var(--dim)}
.lgu .myteam{margin:7px 0 0;font:400 1.3rem/1.2 var(--display);color:var(--ink);
  display:flex;align-items:baseline;gap:12px;flex-wrap:wrap}
.lgu .myrec{font:400 1rem/1 var(--mono);font-variant-numeric:tabular-nums;color:var(--gold)}
.lgu .mywhere{margin:9px 0 0;color:var(--muted);font-size:.92rem;max-width:46rem}
.lgu .mywhere b{color:var(--ink);font-weight:400}
.lgu table.tbl{width:100%;border-collapse:collapse;font-size:.92rem}
.lgu .tcap{caption-side:top;text-align:left;margin:0 0 10px;color:var(--dim);
  font-size:.82rem}
.lgu table.tbl thead th{text-align:right;padding:0 0 7px;font:400 .75rem/1 var(--display);
  letter-spacing:.11em;text-transform:uppercase;color:var(--dim);
  border-bottom:1px solid var(--line-2);white-space:nowrap}
.lgu table.tbl thead th:first-child{text-align:left}
.lgu tr.trow th{text-align:left;font:400 .95rem/1.3 var(--sans);color:var(--ink);
  padding:8px 14px 8px 0;border-bottom:1px solid var(--line);overflow-wrap:anywhere}
.lgu tr.trow td{text-align:right;padding:8px 0;border-bottom:1px solid var(--line);
  font-family:var(--mono);font-variant-numeric:tabular-nums;white-space:nowrap}
.lgu tr.trow td.rec{color:var(--ink)}
.lgu tr.trow td.pts{color:var(--muted)}
.lgu tr.trow td.rk{color:var(--dim);padding-left:16px}
.lgu tr.trow td.norec{text-align:left;padding-left:14px;font-family:var(--sans);
  white-space:normal;color:var(--muted)}
.lgu tr.me th{box-shadow:inset 3px 0 var(--gold);padding-left:11px;color:var(--gold-b)}
.lgu tr.me td.rec,.lgu tr.me td.rk,.lgu tr.me td.pts{color:var(--ink)}
.lgu .notbl{border:1px solid var(--line-2);border-radius:8px;padding:22px 24px;
  background:var(--surface-2)}
.lgu .nhd{margin:0;font:400 1.1rem/1.2 var(--display);color:var(--gold-b)}
.lgu .nwy{margin:8px 0 0;color:var(--muted);font-size:.9rem;max-width:44rem}
.lgu .lfoot{margin:30px 0 0;color:var(--dim);font-size:.82rem;max-width:50rem}
@media (max-width:620px){.lgu table.tbl{font-size:.86rem}
  .lgu tr.trow td.rk{padding-left:9px}}
"""


FOOTER = """
  <p class="lfoot">Every figure here is Sleeper's own: wins, losses, ties and points come
    straight off each roster's record and nothing on this page rates a team. The two rank
    columns are orderings of those same two fields, so teams level on wins share a
    <b>By wins</b> number while the table itself still separates them by points. Points
    against is reported too and is not shown &mdash; it measures how much a team's opponents
    scored, which is a different question from the two this page puts side by side.</p>"""


def plan_panel(fx) -> str:
    """`#492`. WHAT YOU ARE TRYING TO DO IN THIS LEAGUE -- the one input the engine cannot infer.

    ITS OWN SECTION RATHER THAN A THIRD FIELD ON THE FORMAT FORM, and that is the design. A
    format is a fact about the league; a plan is a statement about the manager, and they are
    not the same kind of thing. `#450` already put a second axis on the format form and the
    Save button there now means two things; a third would make it three, and a button whose
    meaning is a list is how an owner changes something they did not mean to.

    AN UNSET PLAN IS AN ABSENCE WITH A REASON, never a default (`#187`). Contending and "nobody
    has said" both price the board the same way, so the only thing distinguishing them is that
    one was chosen -- which is exactly why the page must not quietly draw Contending as
    selected. The empty option is the selected one until the owner picks.

    WHAT IT DOES NOT REACH IS ON THE PAGE, in `league_format`'s own words. Every room could in
    principle read a team horizon; one of them can act on it today without a magnitude nobody
    has argued for (`#56`), so the panel says so rather than letting the owner infer more.
    """
    lid = fx.get("league_id")
    if not lid:
        return ('<section class="fmtp planp"><p class="fhead">What you are doing here</p>'
                '<p class="fwhy">' + absent(
                    "this page was built from a fixture that carries no league id, so there is "
                    "nothing for the form to name") + '</p></section>')
    chosen = fx.get("team_plan")
    options = fx.get("team_plan_options") or list(LF.TEAM_PLANS)
    opts = "".join(
        f'<option value="{esc(o)}"{" selected" if o == chosen else ""}>{esc(o)}</option>'
        for o in options)
    # THE REASON OR THE MEANING, NEVER BOTH. With no plan set the page owes an explanation of
    # why it is asking; with one set it owes what that word means. Printing both would put a
    # sentence about the absence under a filled-in control (`#399`).
    # TYPESET, NOT ESCAPED (`#426`, `#435`). These are producer sentences written in source,
    # where ` -- ` is how this codebase spells an em dash. THE NEIGHBOURING PANEL STILL USES
    # `esc` AND STILL PRINTS `--`, which is deliberate and is `#493`: 26 of them survive on
    # six committed pages, the fix is one swap per site, and doing half of them here would
    # give that item a half-clean baseline to gate against. Until it lands this page shows
    # both styles, which is named rather than hidden.
    note = (f'<p class="fheld">{_R5_DASH.typeset(fx.get("team_plan_means") or "")}</p>'
            if chosen else
            f'<p class="fwhy">{_R5_DASH.typeset(fx.get("team_plan_why") or LF.WHY_NO_PLAN)}</p>')
    return f"""
<section class="fmtp planp">
  <p class="fhead">What you are doing here</p>
  {note}
  <form class="fform" method="post" action="/team-plan">
    <input type="hidden" name="league_id" value="{esc(lid)}">
    <select name="plan" aria-label="What you are trying to do in this league">
      <option value=""{"" if chosen else " selected"}>nobody has said</option>{opts}</select>
    <button class="btn ghost" type="submit">Save</button>
  </form>
  <p class="fwhy fwhy2">{_R5_DASH.typeset(fx.get("team_plan_reach") or LF.WHAT_A_PLAN_STEERS)}</p>
</section>"""


def format_panel(fx) -> str:
    """`#442`. The Best Ball / Chopped control, served rather than Streamlit-only.

    WHY IT IS ON THIS PAGE. It is a per-league fact, so it cannot live on the landing rail
    beside the chair routing; and of the six rooms this is the one about the league itself
    rather than about a week or a roster.

    WHY THE CHOICE IS OFFERED AT ALL, in the page's own words rather than a tooltip
    (`#426`): `league_format.WHY_MANUAL` is the producer's sentence saying these two formats
    are the ones Sleeper does not reliably expose. A control whose whole justification is
    "we cannot detect this" must say so where it is used, because the owner is the only
    source of truth for it.

    NO TOKEN HERE; `server._with_csrf` injects it into every POST form on the way out, the
    same as `routing_form`.
    """
    lid = fx.get("league_id")
    if not lid:
        return ('<section class="fmtp"><p class="fhead">Special format</p>'
                '<p class="fwhy">' + absent(
                    "this page was built from a fixture that carries no league id, so there is "
                    "nothing for the form to name") + '</p></section>')
    current = fx.get("special_format") or LF.STANDARD
    opts = "".join(
        f'<option value="{esc(f)}"{" selected" if f == current else ""}>{esc(f)}</option>'
        for f in LF.FORMAT_OPTIONS)
    # `#450`: THE SECOND AXIS, ON THE SAME FORM AND THE SAME WRITE. Independent of the format
    # -- a Chopped league can also run its kicker slots as pick placeholders -- so it is its own
    # control rather than a fourth option in the list above.
    held = fx.get("placeholder_slots") or {}
    held_note = ("".join(f'<p class="fheld">{esc(why)}</p>' for why in held.values())
                 if held else "")
    # `#451b`: A SELECT, NOT A CHECKBOX, and the options are the LEAGUE'S OWN SLOTS. `#450`
    # shipped a fixed "Kicker slots hold rookie picks" tickbox, which can only express the one
    # league it was written for -- the owner's ruling is "is ANY position actually a
    # replacement placeholder for rookies... in case it's team defenses, or kickers, or an idp
    # player in a league that doesn't use idp players, or anything else".
    options = list(fx.get("placeholder_options") or ())
    chosen = next(iter(held), "")
    if options:
        slot_opts = "".join(
            f'<option value="{esc(o)}"{" selected" if o == chosen else ""}>{esc(o)}</option>'
            for o in options)
        slot_control = (
            '<label class="fsel">Stands in for rookie picks'
            '<select name="placeholders" aria-label="Which slot holds rookie picks">'
            f'<option value=""{"" if chosen else " selected"}>nothing &mdash; '
            f'every slot is a position</option>{slot_opts}</select></label>')
    else:
        # `#365`: no dead doors. A league with no position slot has nothing to choose, so the
        # control is not drawn at all and the reason is stated in its place.
        slot_control = (
            '<p class="fheld">' + absent(
                "this league lists no position slot that could stand in for rookie picks") +
            '</p>')
    # `#451b`: WHEN THERE IS A QUEUE, IT OWNS THE PLACEHOLDER STORY. The block leads with
    # "K slots hold rookie picks" and carries the slot's own sentence in its reveal, so running
    # both would put one fact on the page twice in two typefaces (`#126`, `#438`). With no
    # queue -- an unsynced league, no valuation bank -- the sentence is all there is, and it
    # stays where `#450` put it.
    queue = queue_block(fx)
    why_opts = fx.get("placeholder_options_why")
    tail = queue if queue else (
        held_note + (f'<p class="fheld">{esc(why_opts)}</p>' if why_opts else ""))
    return f"""
<section class="fmtp">
  <p class="fhead">Special format</p>
  <p class="fwhy">{esc(fx.get("special_format_why") or LF.WHY_MANUAL)}</p>
  <form class="fform" method="post" action="/format">
    <input type="hidden" name="league_id" value="{esc(lid)}">
    <select name="format" aria-label="Special format for this league">{opts}</select>
    {slot_control}
    <button class="btn ghost" type="submit">Save</button>
  </form>
  <p class="fwhy fwhy2">{esc(fx.get("placeholder_why_manual") or LF.WHY_PLACEHOLDERS_ARE_MANUAL)}</p>
  {tail}
</section>"""


def queue_block(fx) -> str:
    """`#451b`. WHAT IS IN THE PLACEHOLDER SLOTS INSTEAD, named and priced.

    Nothing at all when the league runs no arrangement -- `placeholder_queue` returns None for
    that, and a panel of absences about a setting nobody turned on is noise, not information.

    THE OWNER'S RULE, APPLIED LITERALLY: "clean who, why, and other valid options, at what
    cost". WHO is the pick. AT WHAT COST is its price in the chart's own unit, beside how many
    named players that chart prices above it -- the one comparison that needs no conversion
    between scales.

    AND THE FIRST DRAFT OF THIS BLOCK BROKE THE OTHER HALF OF THE SAME RULE, which is why the
    reveal exists. Rendered, it was SIX consecutive grey caveat paragraphs -- roughly 180 words
    -- under a two-line fact: what the pick is, what it costs, where it sits. Every one of
    those paragraphs is true and worth having; none of them is what the reader came for.
    "Emphasize clean dissemination of information over just having as much on the screen as you
    can fit. I dont need all the variables, i dont need every everything."

    So the four lines the owner asked for stay on the page and everything that QUALIFIES them
    goes one click away, in full. Found by looking at the rendered page; every gate was green
    on the version that buried it.

    A `<details>`, NOT A TOOLTIP. `#428` measured what a tooltip costs on a phone -- 27
    absences lost their reason entirely -- and `#426` is the ruling that a reason lifted out of
    a tooltip must be typeset as prose rather than re-hidden in another one. This hides nothing
    from a reader who wants it and needs no script.
    """
    q = fx.get("placeholder_queue")
    if not q:
        return ""
    nxt, among = q.get("next"), q.get("among_players")
    head = (f'<p class="qhead">{esc(str(q.get("slot")))} slots hold rookie picks '
            f'&mdash; {q.get("taken")} taken</p>')
    if not nxt:
        # `#187`: the queue has a reason for having no next pick, and it is not the same reason
        # as "no chart is loaded". Whichever applies, the producer said which, and here there
        # is nothing to qualify -- so no reveal, and the sentence is typeset in full.
        return ('<div class="qblk">' + head
                + f'<p class="qamong">{esc(str(q.get("next_why") or ""))}</p>'
                + ('' if q.get("next_why") else
                   '<p class="qamong">' + absent("no reason was recorded, which is itself a "
                                                 "defect") + '</p>')
                + '</div>')
    price = (f'<span class="qval">{nxt["value"]}</span>'
             if nxt.get("value") is not None
             else absent(str(nxt.get("why") or q.get("next_why") or "unpriced")))
    shown = [head,
             f'<p class="qnext">Next: <b>{esc(str(nxt["display"]))}</b> &middot; {price}</p>']
    if among:
        shown.append(f'<p class="qamong">{among["above"]} of the {among["of"]} named players in '
                     f'that same chart price above it.</p>')
    # THE BANK AND ITS DATE STAY ON THE PAGE, as one short line rather than a sentence. A price
    # that does not say when it was published cannot be judged stale (`#414`, `#448`), so this
    # is not a qualification -- it is part of the figure.
    if q.get("bank") or q.get("dated"):
        shown.append('<p class="qsrc">' + esc(str(q.get("bank") or "an unnamed bank"))
                     + (f' &middot; {esc(str(q["dated"]))}' if q.get("dated")
                        else ' &middot; ' + absent("this chart carries no publication date, so "
                                                   "nothing here can say how old the price is"))
                     + '</p>')
    # ...and everything that QUALIFIES the figure goes behind the reveal, in full.
    more = []
    if among:
        more.append(str(among["why"]))
    for key in ("why", "class_why", "format_why", "depth_why"):
        if q.get(key):
            more.append(str(q[key]))
    # `#495`, THE OWNER'S CONDITION: whether the sources have fed anything about this class
    # yet. It belongs beside `class_why` because it is that sentence's other half -- one says
    # which class these slots are is an inference, this says whether there is anything but a
    # slot price to read them against. A dict rather than a string, so it is placed by key.
    if (q.get("class_coverage") or {}).get("why"):
        more.append(str(q["class_coverage"]["why"]))
    if q.get("unpriced"):
        # `#187` ON THE SLOTS THEMSELVES, and NAMED rather than counted away: "1.13 has no
        # price" is a different thing to know from "4 are unpriced". The chart is a TWELVE-slot
        # chart and this league drafts sixteen a round; the four it leaves out are the WORST in
        # the round, so the round's flat price would overstate them.
        un = list(q["unpriced"])
        more.append(f'{len(un)} of the slots this league drafts carry no price in that chart: '
                    + ", ".join(un) + ".")
    if fx.get("placeholder_options_why"):
        more.append(str(fx["placeholder_options_why"]))
    if more:
        shown.append('<details class="qmore"><summary>What this price does and does not say'
                     '</summary>'
                     + "".join(f'<p class="qwhy">{esc(m)}</p>' for m in more)
                     + '</details>')

    return '<div class="qblk">' + "".join(shown) + "</div>"


def build(fx, home=None, unbuilt=(), room_href=None) -> str:
    rows, why = fx.get("standings"), fx.get("standings_why")
    # THE FOOTER TRAVELS WITH THE TABLE IT DESCRIBES. It explains the two rank columns and
    # names the one measured field they leave out, and on the no-standings page there were no
    # columns for it to be about -- prose describing a surface that is not rendered, which is
    # `#366`'s family with the arrow reversed. Found by looking at the second page; every gate
    # was green on it.
    body = (mine_block(rows, (fx.get("_provenance") or {}).get("why", {}).get("whose_roster"))
            + table(rows) + FOOTER) if rows else no_table(why)
    arm = (fx.get("_provenance") or {}).get("format")
    return f"""{LAND.head('League', css())}
{LAND.topbar(None, None, home=bool(home), active='League', home_href=home,
             unbuilt=unbuilt, room_href=room_href or LAND.room_fragment)}
<div class="lgu">
  <div class="lhead"><h1>League</h1>
    <p>{esc(fx.get("league_name")) if fx.get("league_name") else absent("this capture carries a league CONFIG but no league name")}</p>
    {f'<code class="larm">{esc(arm)}</code>' if arm else ''}
  </div>
  {body}
  {format_panel(fx)}
  {plan_panel(fx)}
</div>
</body></html>"""


def placeholder_fixture():
    """The loud fixture PLUS a real placeholder queue, for `OUT_PLACEHOLDER`.

    THE QUEUE COMES FROM THE PRODUCER, not from a hand-written dict. A committed page whose
    numbers were typed here would be a page nobody can be wrong about -- it would look right
    whatever `placeholder_queue` did, which is the opposite of what a committed page is for.

    `league_format.FORMATS_PATH` IS REDIRECTED INTO A THROWAWAY TREE for the duration. The
    arrangement is a per-league fact in the owner's own store, and a page build must not write
    to it; the tests do the same thing for the same reason (`#432`).
    """
    import shutil
    import tempfile
    import data_merger
    import live_source
    fx = json.loads(LOUD.read_text())
    # NO `roster_positions` HERE. `page_contract` caught the first version writing one: this
    # panel reads `placeholder_options`, which the producer derives FROM the roster, and a
    # fixture key no page reads is the dead half of `#366`.
    # AND A LEAGUE ID, WITHOUT WHICH THE PANEL DOES NOT RENDER AT ALL. Found while building
    # this page: `league_fixture.json` carries `league_id: null`, so `format_panel` has always
    # taken its "no league id" branch on BOTH committed pages -- which means `#442`'s format
    # select and `#450`'s placeholder control have never once been measured by a rendering
    # gate, only by tests that call `format_panel` directly with a fixture of their own. This
    # is the first committed page on which the control itself exists.
    fx["league_id"] = "BUILD-PLACEHOLDER"
    league = {"league_id": "BUILD-PLACEHOLDER", "roster_positions": list(PLACEHOLDER_ROSTER),
              "total_rosters": 16, "settings": {"num_teams": 16}}
    # Five placeholder selections already made, so the page shows a queue mid-drain rather than
    # its first row -- the 1.01 is the one value everything about this is easiest to get right.
    # `#495`: `years_exp` AND A SEASON, so the committed page exercises the class-arrival
    # arithmetic rather than stumbling into the right sentence. Without them `class_members`
    # counts nothing and reports "not arrived" for the accidental reason that no row carries
    # an experience at all -- the right words off a path the page never walked. These five are
    # established players in the 2026 season, so the incoming class lands on a negative
    # experience no row can hold, which is the real derivation.
    players = {str(i): {"full_name": f"Placeholder {i}", "fantasy_positions": ["K"],
                        "years_exp": 3}
               for i in range(5)}
    season = 2026
    picks = [{"player_id": str(i)} for i in range(5)]
    tmp = pathlib.Path(tempfile.mkdtemp())
    keep = LF.FORMATS_PATH
    try:
        LF.FORMATS_PATH = tmp / "league_formats.json"
        LF.set_placeholder_arrangement("BUILD-PLACEHOLDER", "K")
        fx["placeholder_slots"] = LF.placeholder_slots("BUILD-PLACEHOLDER")
        fx["placeholder_queue"] = live_source.placeholder_queue(
            league, picks, players, data_merger.DataMerger(), season=season)
    finally:
        LF.FORMATS_PATH = keep
        shutil.rmtree(tmp, ignore_errors=True)
    fx["placeholder_why_manual"] = LF.WHY_PLACEHOLDERS_ARE_MANUAL
    fx["placeholder_options"] = LF.eligible_placeholder_slots(PLACEHOLDER_ROSTER)
    fx["placeholder_options_why"] = LF.WHY_FLEX_CANNOT_STAND_IN
    return fx


def main(argv=None):
    assert_marks_are_visible()
    assert_no_class_is_already_claimed(css())
    LAND.assert_type_floor(css())
    LAND.assert_vars_resolve(ds.root_css_block(), LAND.font_vars(),
                             ds.position_pill_css_block(), LAND.css(), css())
    for path, fixture in ((OUT, LOUD), (OUT_QUIET, QUIET), (OUT_PLACEHOLDER, None)):
        page = build(placeholder_fixture() if fixture is None
                     else json.loads(fixture.read_text()))
        assert_sheet_ships(page, css())
        path.write_text(page)
        print(f"{path}  {len(page):,} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
