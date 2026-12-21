#!/usr/bin/env python3
"""The Roster room: what I hold, what it is worth, and where the engine says it is thin.

FIRST OF THE FIVE UNBUILT ROOMS, and a RENDER job rather than an engine one: every value on
this page is already in `fx` when the page is called. Nothing here derives a number
(`#338`), and the two places that could be tempted to are called out below.

WHAT THIS ROOM IS FOR, against the owner's standing rule:

    "clean who, why, and other valid options, at what cost. i dont need all the variables,
     i dont need every everything"

WHO is the roster. WHY is the value beside each name plus whether the optimizer seats him.
OTHER VALID OPTIONS and AT WHAT COST are deliberately NOT attempted here -- they are the open
product gap, they belong to the rooms that compare candidates, and faking them on a holdings
page would be worse than leaving them to the room that will earn them.

WHAT IS DELIBERATELY NOT RENDERED, because "every variable" is the thing the rule rejects:

    eligible    which lineup slots a player can fill. An engine detail: `optimize_lineup`,
                `bye_collision` and `slot_coverage` intersect it. `position` already tells a
                human what they need. (It is also what `#351` corrupted for months without a
                page noticing -- precisely because no page read it.)
    id          Sleeper's player id. Useful to the engine, noise to a reader.

THE TWO DERIVATIONS THIS PAGE DOES NOT DO:

 1. DEPTH. A position group's shortness is visible in the group itself, but "Weak" is a
    MEASURED claim with its own basis -- `depth_chart.positional_depth` plus
    `depth_ratings.depth_label`, the same judgment the Trade Calculator uses. The page PLACES
    `fx["thin_positions"]`; it never looks at `len(rows)` and calls a group thin. A weaker
    second opinion computed in the render layer is exactly `#126`'s second home.
 2. TOTALS. No roster total, no average, no "your WRs are worth N". Summing `value` across
    players whose `priced` flags differ would add measured numbers to stand-in zeros and
    present the result as one figure -- `#346`'s defect with more arithmetic on top.

POSITION ORDER COMES FROM THE LEAGUE, NOT FROM A LIST IN THIS FILE. `fx["league"]
["roster_positions"]` is the league's own declaration, so the page reads QB before RB because
this league says so. Slot labels that are not player positions (FLEX, BN) fall out on their
own: the order is filtered to the positions the roster actually contains, so nothing here has
to know what FLEX means. A position on the roster that the league never declares is appended
alphabetically rather than dropped -- a player with nowhere to start is exactly who must not
vanish from a holdings page.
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


def _by_path(name, path):
    """Load a module BY PATH, because round5 and round7 both contain `build_landing.py` and
    `build_dashboard.py`.

    A plain `import build_landing` picks whichever directory sits earlier on `sys.path`, and the
    first draft of this file got round5's -- which has no `assert_type_floor`, so the build died
    on an AttributeError rather than on anything about this page. Silently getting the OTHER
    round's module is the `#332` family: one builder handed another builder's file, which cost a
    corrupted page once already. An explicit path cannot be reordered into a different meaning,
    and it is what the test harness does for the same reason.

    Round 5 is the right source for the shared render vocabulary (`absent`, `esc`, `pill` live
    there, and round 7's own landing builder imports them from there); round 7 is the right
    source for the chrome and the build-time gates. Naming each file says so.
    """
    import importlib.util
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(name, mod)
    spec.loader.exec_module(mod)
    return mod


_R5_DASH = _by_path("r5_build_dashboard", ROOT / "ui_explore" / "round5" / "build_dashboard.py")
absent, esc, pill = _R5_DASH.absent, _R5_DASH.esc, _R5_DASH.pill
LAND = _by_path("r7_build_landing", HERE / "build_landing.py")

LOUD = ROOT / "ui_explore" / "front_fixture.json"
QUIET = ROOT / "ui_explore" / "seats" / "seat11.json"
OUT = HERE / "roster.html"
OUT_QUIET = HERE / "roster_quiet.html"

TYPE_FLOOR_REM = 0.75
NON_TEXT_FLOOR = 3.0
#: Every token this page draws as a MARK rather than as text. Checked against the ground it is
#: actually drawn on, by a gate that reads THIS tuple -- see `assert_marks_are_visible`.
MARKS = (("starter tick", "status-ok"), ("thin flag", "tie-b"), ("bye stamp", "gold"))

UNPRICED_REASON = ("no provider priced this player, so he has no trade value here. This is not "
                   "a value of zero -- an unpriced player and a player measured at zero are "
                   "different facts and the page keeps them apart")
NO_BYE_REASON = ("no bye week is on file for this player's team, so nothing here can say which "
                 "week he is out")
NO_TEAM_REASON = "no NFL team is on file for this player"


def assert_marks_are_visible():
    """A mark nobody can see is not a quiet mark, it is a missing one.

    THIS READS THIS FILE'S OWN `MARKS`, and that is the whole point. `build_landing` has a
    function of the same name closing over ITS six tokens; imported and called from here it
    would check that page's marks, pass unconditionally, and tell me nothing about these three.
    A gate that cannot fail on the file it guards is the hollow-instrument failure this register
    has caught seven times now (`build_landing.assert_marks_are_visible` names six of them).
    """
    bad = [(name, token, round(ds.contrast_ratio(token, "bg"), 2))
           for name, token in MARKS if ds.contrast_ratio(token, "bg") < NON_TEXT_FLOOR]
    if bad:
        raise SystemExit(f"marks below the {NON_TEXT_FLOOR}:1 non-text floor: {bad}")


def position_order(fx) -> list[str]:
    """The league's declared order, filtered to the positions this roster actually holds.

    Returns ONLY an ordering -- no value is computed, nothing is counted. A position the roster
    holds but the league never declares is appended alphabetically, because a player with
    nowhere to start must still appear on a page listing what I hold.
    """
    held = {str(r.get("position") or "") for r in (fx.get("roster") or [])}
    held.discard("")
    declared, seen = [], set()
    for slot in (fx.get("league") or {}).get("roster_positions") or []:
        if slot in held and slot not in seen:
            seen.add(slot)
            declared.append(slot)
    return declared + sorted(held - seen)


def grouped(fx) -> dict[str, list[dict]]:
    """Roster rows by position, each group ordered by value descending with unpriced LAST.

    `not r["priced"]` sorts first in the key so an unpriced player never outranks a priced one
    on a 0.0 stand-in -- the ordering reads the `priced` flag rather than the number, which is
    `#190`/`#346`'s whole point about what the two fields mean.
    """
    out: dict[str, list[dict]] = {}
    for row in fx.get("roster") or []:
        out.setdefault(str(row.get("position") or ""), []).append(row)
    seated = frozenset(str(s) for s in (fx.get("starters") or []))
    for rows in out.values():
        # Value is primary. `seated` only breaks a tie, and it is there because the page MARKS
        # seated players: with a name tiebreak alone the K group listed an unseated kicker above
        # the seated one, both unpriced and both therefore at 0.0, which made the tick column
        # look arbitrary. It never outranks value, so it cannot reorder a priced list.
        rows.sort(key=lambda r: (not r.get("priced"), -float(r.get("value") or 0.0),
                                 str(r.get("id")) not in seated, str(r.get("name") or "")))
    return out


def _claim_for(claims, position: str) -> dict:
    """The one claim in `claims` about this position, or `{}`. Looked up, not decided.

    IT TAKES THE LIST, NOT THE KEY, AND THAT IS NOT A STYLE CHOICE. `#439`'s first version
    took `(fx, key, position)` and did `fx.get(key)` inside -- which hid the key from
    `page_contract`, whose whole method is to scan each builder for literal `fx["x"]` and
    `fx.get("x")` reads. Measured: the gate went from seeing `thin_positions` and
    `unrated_positions` to seeing neither, and it passed, because a key nobody appears to read
    cannot be a dead read. One refactor, three reads unguarded, a green gate.

    `#352`'s rule one level up: a verification that cannot fail is not one, and a helper that
    swallows the thing a gate looks for disables it as surely as deleting the gate.
    """
    for claim in claims or []:
        if claim.get("position") == position:
            return claim
    return {}


def depth_claim(fx, position: str) -> str:
    """Everything the producer says about one position room, PLACED. The page decides neither
    what thin means, nor what unratable means, nor what a rating was made on.

    `#438`: TWO ABSENCES WERE DRAWN THE SAME WAY. This returned `""` both for a position with
    no thin claim and for one whose claim had no label -- and `depth_ratings.depth_label`
    returns `None` for "there is no basis to rate this", which the producer discarded exactly
    as it discarded `Average`.

    `#439`: AND A VERDICT CAME WITHOUT ITS BASIS. `depth_rating` compares VALUE when every
    team's cell at a position carries one and falls back to HEADCOUNT when any does not, and
    the two are not the same claim. Measured on the committed capture: K was `Average` on
    HEADCOUNT with ZERO of two kickers priced, and this page drew it exactly like QB, which
    was `Average` on value with both priced. One of those means "priced and ordinary"; the
    other means "counted, prices unknown".

    THE TWO PARTS COMPOSE RATHER THAN EXCLUDE. DEF is Weak AND rated on headcount; a reader
    told only the first has the verdict without what produced it.
    """
    unrated = _claim_for(fx.get("unrated_positions"), position)
    if unrated:
        why = unrated.get("why")
        return ('<span class="unrated">not rated '
                + (absent(why) if why else
                   absent("the producer marked this room unrated and gave no reason, "
                          "which is itself a defect"))
                + "</span>")

    out = ""
    thin = _claim_for(fx.get("thin_positions"), position)
    if thin.get("label"):
        # `value_label` already carries its own parenthetical and its own coverage note; it is
        # composed by `depth_chart.depth_value_label` and reprinted verbatim.
        out += (f'<span class="flag" title="measured by positional_depth and '
                f'depth_ratings.depth_label, the same judgment the Trade Calculator uses">'
                f'{esc(thin["label"])}{esc(thin.get("value_label") or "")}</span>')

    counted = _claim_for(fx.get("count_rated_positions"), position)
    if counted:
        valued, total = counted.get("valued_count"), counted.get("count")
        coverage = (f"{valued} of {total} priced" if valued is not None and total is not None
                    else "")
        out += ('<span class="basis">by headcount'
                + (f" &middot; {esc(coverage)}" if coverage else "")
                + absent("this room was rated by comparing how many players are in it, not "
                         "what they are worth: at least one team in the league has no price "
                         "on file at this position, so there is no value average to rate "
                         "against. A room counted and found ordinary is not the same claim "
                         "as a room priced and found ordinary")
                + "</span>")
    return out


def player_row(row, starters: frozenset) -> str:
    seated = str(row.get("id")) in starters
    team = row.get("team")
    bye = row.get("bye")
    priced = bool(row.get("priced"))
    return f"""
<tr class="{'seated' if seated else 'bench'}">
  <td class="tick">{'<span class="seat" title="the optimizer seats this player in its best legal lineup">&#10003;</span>' if seated else ''}</td>
  <td class="pname">{esc(row.get('name') or '')}</td>
  <td class="team">{esc(team) if team else absent(NO_TEAM_REASON)}</td>
  <td class="pbye">{('<span class="byewk">' + esc(str(bye)) + '</span>') if bye is not None else absent(NO_BYE_REASON)}</td>
  <td class="val">{esc(f"{float(row.get('value') or 0.0):.0f}") if priced else absent(UNPRICED_REASON)}</td>
</tr>"""


def position_block(fx, position: str, rows: list[dict], starters: frozenset) -> str:
    seated = sum(1 for r in rows if str(r.get("id")) in starters)
    return f"""
<section class="grp">
  <div class="ghead">{pill(position)}
    <span class="gcount">{len(rows)} rostered &middot; {seated} seated</span>
    {depth_claim(fx, position)}
  </div>
  <table class="plist">
    <thead><tr><th class="tick"></th><th class="pname">Player</th><th class="team">Team</th>
      <th class="pbye">Bye</th><th class="val">Value</th></tr></thead>
    <tbody>{''.join(player_row(r, starters) for r in rows)}</tbody>
  </table>
</section>"""


def holes_strip(fx) -> str:
    """`structural_holes`, placed. An EMPTY list is a measured result and says so."""
    holes = fx.get("structural_holes")
    if holes is None:
        return (f'<p class="strip">Unfilled starting slots {absent("no slot coverage was run, "
                f"so nothing here can say whether every starting slot can be filled")}</p>')
    if not holes:
        return ('<p class="strip clear">Every starting slot can be filled &mdash; measured by '
                '<code>slot_coverage</code>, not assumed.</p>')
    return ('<p class="strip bad">Unfilled starting slots: '
            + " &middot; ".join(f'<b>{esc(h)}</b>' for h in holes) + '</p>')


def css() -> str:
    """Roster-only rules, EVERY ONE scoped under `.roster`."""
    return """
/* POSITION AND Z-INDEX ARE LOAD-BEARING, not decoration. `topbar` draws an art band, and the
   shared stylesheet lifts a FIXED LIST of containers above it --
   `.crestmark,.rooms,.conn,.shell,.hr,.foot,.verdict{position:relative;z-index:2}`. A new room's
   container is not on that list, so without this the whole page renders UNDER the band's scrim:
   the heading, the slot-coverage strip and the league code all came back washed out in a
   screenshot while their computed colours were correct and every gate passed. Declared here
   rather than by adding `.roster` to the shared rule, so the shared sheet does not have to know
   about each room. */
.roster{max-width:62rem;margin:0 auto;padding:0 22px 64px;position:relative;z-index:2}
.roster .rhead{display:flex;align-items:baseline;gap:14px;flex-wrap:wrap;margin:4px 0 6px}
.roster .rhead h1{font:400 1.75rem/1.15 var(--display);color:var(--gold-b);margin:0;
  letter-spacing:.04em}
.roster .rhead p{margin:0;color:var(--muted);font-size:.86rem}
.roster .rhead code{font:400 .8rem/1 var(--mono);color:var(--dim)}
.roster .strip{margin:14px 0 26px;padding:11px 14px;border-radius:7px;font-size:.86rem;
  border:1px solid var(--line);color:var(--muted);background:var(--surface-2)}
.roster .strip.clear{border-color:var(--line-2)}
.roster .strip.bad{border-color:var(--gold);color:var(--ink)}
.roster .strip b{color:var(--ink);font-family:var(--mono);font-weight:600}
.roster .strip code{font:400 .8rem/1 var(--mono);color:var(--dim)}
.roster .grp{margin:0 0 30px}
.roster .ghead{display:flex;align-items:center;gap:11px;flex-wrap:wrap;margin:0 0 8px}
.roster .gcount{font:400 .78rem/1 var(--display);letter-spacing:.12em;text-transform:uppercase;
  color:var(--dim)}
.roster .basis{font:400 .75rem/1 var(--mono);color:var(--dim);display:inline-flex;align-items:baseline;gap:5px}
.roster .unrated{font:400 .76rem/1 var(--mono);color:var(--dim);display:inline-flex;align-items:baseline;gap:5px}
.roster .flag{font:400 .78rem/1 var(--mono);color:var(--tie-b);border:1px solid var(--line-2);
  border-radius:3px;padding:3px 7px}
.roster table.plist{width:100%;border-collapse:collapse}
.roster .plist th{text-align:left;font:400 .75rem/1 var(--display);letter-spacing:.12em;
  text-transform:uppercase;color:var(--dim);padding:0 10px 7px;border-bottom:1px solid var(--line)}
.roster .plist td{padding:9px 10px;border-bottom:1px solid var(--line);font-size:.92rem;
  color:var(--ink);vertical-align:middle}
.roster .plist th.tick,.roster .plist td.tick{width:26px;padding-right:0}
.roster .plist th.val,.roster .plist td.val{text-align:right;font-family:var(--mono);
  font-variant-numeric:tabular-nums}
.roster .plist th.pbye,.roster .plist td.pbye{width:5.5rem}
.roster .plist th.team,.roster .plist td.team{width:5rem;color:var(--muted);
  font-family:var(--mono);font-size:.85rem}
/* BOTH states declared, not one plus a default. An emitted class with no rule is `#374`'s
   defect exactly -- the first draft of this file emitted `tr.seated` and styled only
   `tr.bench`, which my own class-coverage check caught before it shipped. */
.roster tr.seated td.pname{color:var(--ink)}
.roster tr.bench td.pname{color:var(--muted)}
.roster .seat{color:var(--status-ok);font-size:.92rem}
.roster .byewk{font-family:var(--mono);font-size:.85rem;color:var(--gold)}
.roster .rfoot{margin:34px 0 0;color:var(--dim);font-size:.82rem;max-width:46rem}
@media (max-width:620px){
  .roster{padding:0 16px 48px}
  .roster .plist th.team,.roster .plist td.team{display:none}
}
"""


def assert_no_class_is_already_claimed(sheet: str):
    """A class this page styles must not ALSO be styled by the shared stylesheet.

    SCOPING YOUR OWN RULES IS NOT ENOUGH, and that is the whole lesson. Every rule in `css()`
    is scoped under `.roster`, exactly as `build_dashboard` scopes its under `.dash`. It did not
    help: the SHARED sheet's rules are unscoped, so `.who` there applies to a `td.who` here no
    matter how carefully the local rule is scoped, and the local rule only wins on the
    properties it happens to set.

    MEASURED IN A BROWSER, on the first build of this page -- five of twenty class names were
    already claimed, and three produced visible defects a passing build said nothing about:

        .who    font:...;color:var(--muted);TEXT-ALIGN:RIGHT   -> every player name right-aligned
        .stamp  inline-flex;border:1px dashed;padding:6px 9px  -> every bye week in a dashed chip
        .foot   border-top;position:relative;z-index:2         -> a rule from another page's layout
        .ok     color:var(--status-ok);display:inline-flex     -> would have hit `.strip.ok`
        .bye    (compound selectors only, no direct hit)

    The page still built, passed the type floor, passed variable resolution, passed the
    sheet-ships gate, rendered with no console error and no horizontal overflow. Only looking at
    it found this, which is this repo's standing observation about screenshots -- so the finding
    is turned into a gate rather than a note, because the NEXT room will pick names too.
    """
    import re
    bare = re.sub(r"/\*.*?\*/", "", sheet, flags=re.S)
    mine = set(re.findall(r"\.([A-Za-z][\w-]*)", bare)) - {"roster"}
    shared = re.sub(r"/\*.*?\*/", "",
                    LAND.css() + ds.position_pill_css_block() + ds.root_css_block(), flags=re.S)
    claimed = set(re.findall(r"\.([A-Za-z][\w-]*)", shared))
    clash = sorted(mine & claimed)
    if clash:
        raise SystemExit(
            f"{len(clash)} class name(s) this page styles are ALREADY styled by the shared "
            f"stylesheet, so the shared rule applies to this page's markup too: {clash}. "
            f"Rename them -- scoping the local rule under `.roster` does not undo it.")


def assert_sheet_ships(page: str, sheet: str):
    """THE GATE THAT WAS MISSING, and the reason it is here rather than in a test.

    Every other gate in this file checks the STYLESHEET. None of them could tell that the
    stylesheet was not in the PAGE. The first working version of this builder wrote a complete
    `.roster` sheet, passed the type floor on it, passed the variable-resolution check on it,
    rendered a page with no horizontal overflow and no console error -- and shipped 61KB of
    markup with none of its own rules, because `build_landing.head` emitted that module's
    `css()` and nothing else. The value column was not right-aligned and the phone breakpoint
    did not fire; both measured in a browser, neither visible to any gate.

    A gate aimed at text the page does not contain is the hollow instrument this register has
    recorded under that name repeatedly. So this one checks the two things together: that a
    recognisable rule from the sheet is present in the page, and that the sheet is non-trivial.
    """
    anchors = [line.split("{", 1)[0].strip() for line in sheet.splitlines()
               if line.startswith(".roster") and "{" in line]
    if len(anchors) < 8:
        raise SystemExit(f"the roster stylesheet declares only {len(anchors)} `.roster` rules; "
                         f"this gate is pointed at nothing")
    missing = [a for a in anchors if a not in page]
    if missing:
        raise SystemExit(f"{len(missing)} of {len(anchors)} roster rules are NOT in the built "
                         f"page -- the stylesheet was gated but never shipped: {missing[:4]}")


def build(fx, home=None, unbuilt=(), room_href=None) -> str:
    """`room_href` is `#381`: only the server knows which league the room tabs belong to.
    None keeps this builder's own committed pages on `room_fragment` (`#365`)."""
    starters = frozenset(str(s) for s in (fx.get("starters") or []))
    groups = grouped(fx)
    team = fx.get("team")
    league = (fx.get("_provenance") or {}).get("format")
    blocks = "".join(position_block(fx, pos, groups[pos], starters)
                     for pos in position_order(fx))
    return f"""{LAND.head('Roster', css())}
{LAND.topbar(None, None, home=bool(home), active='Roster', home_href=home, unbuilt=unbuilt, room_href=room_href or LAND.room_fragment)}
<div class="roster">
  <div class="rhead">
    <h1>Roster</h1>
    <p>{esc(team) if team else absent("no team name is on file for this seat")}</p>
    {f'<code>{esc(league)}</code>' if league else ''}
  </div>
  {holes_strip(fx)}
  {blocks}
  <p class="rfoot">Every figure here is one the engine returned &mdash; this page places values
    and derives none of them. A missing value is an em dash carrying its reason, never a zero:
    an unpriced player and a player measured at zero are different facts. Depth labels are
    <code>positional_depth</code>'s, not this page's opinion of how short a list looks.</p>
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
