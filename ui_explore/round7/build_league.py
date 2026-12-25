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
   it, or a reader sees an empty kicker slot and no explanation anywhere. */
.lgu .fchk{display:inline-flex;align-items:center;gap:7px;font:400 .85rem/1.3 var(--sans);
  color:var(--muted)}
/* `accent-color`, because a browser-default checkbox renders SYSTEM BLUE -- the one control
   on this page not wearing the palette, beside a gold select and a gold button. Found by
   looking at it; no gate measures a colour nobody declared. */
.lgu .fchk input{accent-color:var(--gold);width:15px;height:15px}
.lgu .fwhy2{margin:14px 0 0}
.lgu .fheld{margin:8px 0 0;font:400 .82rem/1.55 var(--sans);color:var(--dim);
  max-width:74ch}
.lgu .fform select{font:400 .9rem/1.3 var(--sans);color:var(--ink);background:var(--surface-2);border:1px solid var(--line);border-radius:7px;padding:7px 10px}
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
    on = " checked" if held else ""
    held_note = ("".join(f'<p class="fheld">{esc(why)}</p>' for why in held.values())
                 if held else "")
    return f"""
<section class="fmtp">
  <p class="fhead">Special format</p>
  <p class="fwhy">{esc(fx.get("special_format_why") or LF.WHY_MANUAL)}</p>
  <form class="fform" method="post" action="/format">
    <input type="hidden" name="league_id" value="{esc(lid)}">
    <select name="format" aria-label="Special format for this league">{opts}</select>
    <label class="fchk"><input type="checkbox" name="placeholders"
      value="{esc(LF.K_AS_PICKS)}"{on}> Kicker slots hold rookie picks</label>
    <button class="btn ghost" type="submit">Save</button>
  </form>
  <p class="fwhy fwhy2">{esc(fx.get("placeholder_why_manual") or LF.WHY_PLACEHOLDERS_ARE_MANUAL)}</p>
  {held_note}
</section>"""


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
</div>
</body></html>"""


def main(argv=None):
    assert_marks_are_visible()
    assert_no_class_is_already_claimed(css())
    LAND.assert_type_floor(css())
    LAND.assert_vars_resolve(ds.root_css_block(), LAND.font_vars(),
                             ds.position_pill_css_block(), LAND.css(), css())
    for path, fixture in ((OUT, LOUD), (OUT_QUIET, QUIET)):
        page = build(json.loads(fixture.read_text()))
        assert_sheet_ships(page, css())
        path.write_text(page)
        print(f"{path}  {len(page):,} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
