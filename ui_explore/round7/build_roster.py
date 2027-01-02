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
import live_source as LS     # `#453`: the one home for WHY a row is unpriced
import shared_reasons as SR  # `#453`: which reasons are true of a SET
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
reason_notes = _R5_DASH.reason_notes   # `#453`: the set's reason, typeset once
LAND = _by_path("r7_build_landing", HERE / "build_landing.py")

LOUD = ROOT / "ui_explore" / "front_fixture.json"
QUIET = ROOT / "ui_explore" / "seats" / "seat11.json"
OUT = HERE / "roster.html"
OUT_QUIET = HERE / "roster_quiet.html"
#: `#451d`. THE HELD-PICKS STATE AS ITS OWN COMMITTED PAGE, for the reason `#445` recorded:
#: three rendering gates hand-listed eight of twenty pages and the twelve they missed were
#: every empty-state variant. `#451b` and `#451c` added the League and Draft Room twins.
OUT_PLACEHOLDER = HERE / "roster_placeholders.html"

TYPE_FLOOR_REM = 0.75
NON_TEXT_FLOOR = 3.0
#: Every token this page draws as a MARK rather than as text. Checked against the ground it is
#: actually drawn on, by a gate that reads THIS tuple -- see `assert_marks_are_visible`.
MARKS = (("starter tick", "status-ok"), ("thin flag", "tie-b"), ("bye stamp", "gold"))

#: `#453`: ONE HOME, with the code that sets `priced` -- see `build_matchup.UNPRICED_REASON`
#: for the other copy this replaced.
UNPRICED_REASON = LS.WHY_UNPRICED
#: `#479`. The SAME one home, one field over. A row with no dynasty price but a real point
#: projection gets THIS reason instead, so `#453`'s marker grouping splits the footnote by
#: itself: the owner's own roster had 17 cells sharing one reason, and 11 of them were
#: projected players reading as though the engine knew nothing about them.
UNPRICED_BUT_PROJECTED_REASON = LS.WHY_UNPRICED_BUT_PROJECTED


def value_absence_reason(row) -> str:
    """WHICH absence this cell is, read off the producer's flags and never off the number.

    `projected` is the companion flag `price_rows` sets with `is not None` semantics, so a
    player genuinely projected at 0.0 still counts as projected (`#465d`). Reading the number
    instead would put him back in the wrong group, which is the falsy-zero defect this
    repository has now closed three times at three different layers."""
    return UNPRICED_BUT_PROJECTED_REASON if row.get("projected") else UNPRICED_REASON
NO_BYE_REASON = ("no bye week is on file for this player's team, so nothing here can say which "
                 "week he is out")
NO_TEAM_REASON = "no NFL team is on file for this player"
#: `#453`: NAMED so the plan can be keyed on it. It was spelled inline in `depth_claim`, which
#: meant the only way to ask "is this reason repeated on this page" was to re-type 294
#: characters and hope they matched.
BY_HEADCOUNT_REASON = ("this room was rated by comparing how many players are in it, not what "
                       "they are worth: at least one team in the league has no price on file "
                       "at this position, so there is no value average to rate against. A room "
                       "counted and found ordinary is not the same claim as a room priced and "
                       "found ordinary")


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
    # `#451d`: THE PLACEHOLDER POSITION IS NOT A GROUP ON THIS PAGE. Its rows are rookie picks
    # and `picks_block` lists them; left here as well, a reader would meet the same three roster
    # slots twice -- once as kickers priced at an unpriced 0.0 and once as the picks they stand
    # in for, which is `#438`'s one-rendering-two-facts with the arrow reversed. The producer
    # decides which position that is; this reads its answer (`#338`).
    held.discard(str((fx.get("held_picks") or {}).get("slot") or ""))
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


def depth_claim(fx, position: str, marks) -> str:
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
                + absent(BY_HEADCOUNT_REASON, marks.mark_for(BY_HEADCOUNT_REASON))
                + "</span>")
    return out


def player_row(row, starters: frozenset, marks) -> str:
    seated = str(row.get("id")) in starters
    team = row.get("team")
    bye = row.get("bye")
    priced = bool(row.get("priced"))
    _why = value_absence_reason(row)
    return f"""
<tr class="{'seated' if seated else 'bench'}">
  <td class="tick">{'<span class="seat" title="the optimizer seats this player in its best legal lineup">&#10003;</span>' if seated else ''}</td>
  <td class="pname">{esc(row.get('name') or '')}</td>
  <td class="team">{esc(team) if team else absent(NO_TEAM_REASON, marks.mark_for(NO_TEAM_REASON))}</td>
  <td class="pbye">{('<span class="byewk">' + esc(str(bye)) + '</span>') if bye is not None else absent(NO_BYE_REASON, marks.mark_for(NO_BYE_REASON))}</td>
  <td class="val">{esc(f"{float(row.get('value') or 0.0):.0f}") if priced else absent(_why, marks.mark_for(_why))}</td>
</tr>"""


def position_block(fx, position: str, rows: list[dict], starters: frozenset, marks) -> str:
    seated = sum(1 for r in rows if str(r.get("id")) in starters)
    return f"""
<section class="grp">
  <div class="ghead">{pill(position)}
    <span class="gcount">{len(rows)} rostered &middot; {seated} seated</span>
    {depth_claim(fx, position, marks)}
  </div>
  <table class="plist">
    <thead><tr><th class="tick"></th><th class="pname">Player</th><th class="team">Team</th>
      <th class="pbye">Bye</th><th class="val">Value</th></tr></thead>
    <tbody>{''.join(player_row(r, starters, marks) for r in rows)}</tbody>
  </table>
</section>"""


def picks_block(fx) -> str:
    """`#451d`. THE ROOKIE PICKS THIS ROSTER HOLDS, in place of the players standing in for them.

    Nothing at all when the league runs no placeholder arrangement -- `held_picks` returns None
    for that, and a block about a setting nobody turned on is noise.

    THE OWNER'S RULE, LITERALLY: "a roster does not hold three kickers; it holds the 1.04, the
    2.01 and the 3.07, because those were the 4th, 17th and 39th placeholder selections
    league-wide". The player each pick stands in for is named beside it, because "clean
    replacement, and what is being replaced with the rookies" means a reader comparing this
    page with Sleeper has to be able to reconcile them.

    IN TAKE ORDER, which is the producer's order and not this page's (`#437`). A list of picks
    a roster holds is a list of draft positions, not a ranking.
    """
    hp = fx.get("held_picks")
    if not hp:
        return ""
    rows = ""
    for h in hp["held"]:
        price = (f'<span class="kval">{h["value"]}</span>' if h.get("value") is not None
                 else absent(str(h.get("why") or "this chart does not price this slot")))
        rows += (f'<tr><th scope="row">{esc(str(h["display"]))}</th>'
                 f'<td class="kstands">{esc(str(h["player_name"]))}</td>'
                 f'<td class="kval">{price}</td></tr>')
    if hp["unmatched"]:
        # A CAPTION ROW, NOT A BARE DASH, and `#451c` is why this exists one item later in a
        # different room: an em dash under a "Pick" heading says nothing on the page about what
        # kind of row it is, and its reason lives in a title no phone reader can reach (`#428`).
        # The words are here and the full sentence is in the reveal (`#426`).
        rows += ('<tr class="kgap"><td colspan="3">On the roster, not in the draft &mdash; '
                 'no pick to name</td></tr>')
    for u in hp["unmatched"]:
        # `#187`: a roster holding four placeholder slots and three pick identities must say
        # WHICH one it could not place, and why. Dropped, it would simply be gone.
        rows += (f'<tr class="kout"><th scope="row">{absent(str(u.get("why") or ""))}</th>'
                 f'<td class="kstands">{esc(str(u["player_name"]))}</td>'
                 f'<td class="kval"></td></tr>')
    if not rows:
        return (f'<section class="kpk"><p class="khead">{esc(str(hp["slot"]))} slots hold '
                f'rookie picks</p><p class="kwhy">This roster holds none of them.</p></section>')
    more = [hp["why"]]
    if hp["unmatched"]:
        # `#428`/`#426`: the reason on the em dash is a title, and a title has no reader on a
        # phone. Typeset here as well, exactly as `#451c` settled for the Draft Room.
        more.append(str(hp["unmatched"][0].get("why") or ""))
    if (hp.get("total") or {}).get("why"):
        more.append(str(hp["total"]["why"]))
    for key in ("class_why", "format_why"):
        if hp.get(key):
            more.append(str(hp[key]))
    # `#495`, THE OWNER'S CONDITION: whether the sources have fed anything about this class
    # yet. It belongs beside `class_why` because it is that sentence's other half -- one says
    # which class these slots are is an inference, this says whether there is anything but a
    # slot price to read them against. A dict rather than a string, so it is placed by key.
    if (hp.get("class_coverage") or {}).get("why"):
        more.append(str(hp["class_coverage"]["why"]))
    stamp = ""
    if hp.get("bank") or hp.get("dated"):
        stamp = ('<p class="ksrc">' + esc(str(hp.get("bank") or "an unnamed bank"))
                 + (f' &middot; {esc(str(hp["dated"]))}' if hp.get("dated")
                    else ' &middot; ' + absent("this chart carries no publication date, so "
                                               "nothing here can say how old the price is"))
                 + '</p>')
    return f"""
<section class="kpk">
  <p class="khead">Rookie picks you hold</p>
  <table class="ktbl">
    <thead><tr><th scope="col">Pick</th><th scope="col">Held as</th>
      <th scope="col">Value</th></tr></thead>
    <tbody>{rows}</tbody>
    {total_row(hp)}
  </table>
  {stamp}
  <details class="kmore"><summary>What these are and what they cost</summary>
    {"".join(f'<p class="kwhy">{esc(m)}</p>' for m in more)}
  </details>
</section>"""


def total_row(hp) -> str:
    """What the whole holding is worth, and WHAT THE TOTAL COVERS.

    `#187` makes the second half non-optional: a 16-team league drafting against a 12-slot
    chart holds picks the chart does not price, so "198" alone would quietly be a total of some
    of them. The producer counts both; this places them.
    """
    total = (hp or {}).get("total")
    if not total:
        return ""
    covers = ("all " + str(total["of"]) if total["priced"] == total["of"]
              else f'{total["priced"]} of {total["of"]}')
    # `#187`: a sum over nothing is an ABSENCE carrying its reason, never a 0 -- which would
    # read as "the picks you hold are worth nothing" when nothing was measured at all.
    figure = (f'<span class="kval">{total["value"]}</span>' if total["value"] is not None
              else absent(str(total.get("no_value_why") or "")))
    return (f'<tfoot><tr class="ktot"><th scope="row">Together</th>'
            f'<td class="kstands">{esc(covers)} priced</td>'
            f'<td class="kval">{figure}</td></tr></tfoot>')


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
/* `#451d`: the rookie picks this roster holds, in place of the players standing in for them. */
.roster .kpk{margin:0 0 26px;padding:14px 0 14px 16px;border-left:3px solid var(--gold)}
.roster .khead{margin:0 0 10px;font:600 1rem/1.2 var(--display);color:var(--gold-b);
  letter-spacing:.03em}
.roster table.ktbl{width:100%;max-width:34rem;border-collapse:collapse;font-size:.9rem}
.roster table.ktbl thead th{text-align:left;padding:0 12px 6px 0;font:400 .75rem/1 var(--display);
  letter-spacing:.11em;text-transform:uppercase;color:var(--dim);
  border-bottom:1px solid var(--line-2)}
.roster table.ktbl thead th:last-child{text-align:right;padding-right:0}
.roster table.ktbl tbody th{text-align:left;font:400 .95rem/1.35 var(--sans);color:var(--ink);
  padding:6px 12px 6px 0;border-bottom:1px solid var(--line);overflow-wrap:anywhere}
.roster table.ktbl td{padding:6px 12px 6px 0;border-bottom:1px solid var(--line);
  font:400 .86rem/1.35 var(--sans);color:var(--dim);overflow-wrap:anywhere}
.roster table.ktbl td.kval{text-align:right;padding-right:0;white-space:nowrap;
  font-family:var(--mono);font-variant-numeric:tabular-nums;color:var(--muted)}
.roster .kval span.kval{color:var(--gold-b);font-weight:600}
.roster tr.kout th{color:var(--muted)}
/* The caption row above the rows this page cannot name a pick for. `#451c` learnt that a bare
   em dash under a column heading says nothing on the page about what kind of row it is. */
.roster tr.kgap td{padding:14px 0 5px;font:400 .76rem/1.4 var(--display);letter-spacing:.1em;
  text-transform:uppercase;color:var(--dim);border-top:1px solid var(--line)}
.roster tr.ktot th{padding-top:9px;color:var(--gold-b);border-bottom:none}
.roster tr.ktot td{padding-top:9px;border-bottom:none}
.roster .ksrc{margin:8px 0 0;font:400 .76rem/1.5 var(--mono);color:var(--dim);
  overflow-wrap:anywhere}
.roster .kmore{margin:10px 0 0}
.roster .kmore summary{cursor:pointer;min-height:44px;display:flex;align-items:center;gap:9px;
  font:600 .75rem/1 var(--display);letter-spacing:.14em;text-transform:uppercase;
  color:var(--gold);list-style:none}
.roster .kmore summary::-webkit-details-marker{display:none}
/* Drawn rather than defaulted: `display:flex` on a summary removes the browser's own marker,
   which `#451b` found by rendering the League room's reveal as a heading. */
.roster .kmore summary::before{content:"";width:0;height:0;flex:none;
  border-left:5px solid currentColor;border-top:4px solid transparent;
  border-bottom:4px solid transparent;transition:transform .14s ease}
.roster .kmore[open] summary::before{transform:rotate(90deg)}
.roster .kmore[open] summary{color:var(--gold-b)}
.roster .kwhy{margin:6px 0 0;font:400 .8rem/1.55 var(--sans);color:var(--dim);max-width:74ch}
@media (prefers-reduced-motion:reduce){.roster .kmore summary::before{transition:none}}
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
    # `#453`: THE REGION IS THE WHOLE PLAYER TABLE, not one position block. "No provider
    # priced this player" is true of players across every block, and so is "rated by
    # headcount" -- a set that stops at a position boundary is not the set either fact is
    # about. `two_pass` renders the blocks once to learn which reasons the region uses and
    # again to typeset them, so the question "is this cell absent" keeps ONE implementation,
    # the render's own (`#126`).
    order = position_order(fx)
    # THE NOTES ARE PART OF THE REGION'S RENDER, not a separate call, so there is no plan to
    # pass around outside `two_pass`. On pass one `Collector.notes` is empty, so pass one
    # typesets none -- and `reason_notes` never calls `mark_for`, so it cannot pollute what
    # pass one collects. They land after the blocks, the footnote position, beside the footer
    # that already discusses what an em dash on this page means.
    blocks = SR.two_pass(lambda marks: "".join(
        position_block(fx, pos, groups[pos], starters, marks) for pos in order)
        + reason_notes(marks.notes))
    return f"""{LAND.head('Roster', css())}
{LAND.topbar(None, None, home=bool(home), active='Roster', home_href=home, unbuilt=unbuilt, room_href=room_href or LAND.room_fragment)}
<div class="roster">
  <div class="rhead">
    <h1>Roster</h1>
    <p>{esc(team) if team else absent("no team name is on file for this seat")}</p>
    {f'<code>{esc(league)}</code>' if league else ''}
  </div>
  {holes_strip(fx)}
  {picks_block(fx)}
  {blocks}
  <!-- `#453`: THIS FOOTER USED TO END ITS SECOND SENTENCE WITH "an unpriced player and a
       player measured at zero are different facts" -- the same clause `live_source.WHY_UNPRICED`
       carries, which the note above now typesets in full. Two copies 300px apart, and the
       second one only became visible once the first stopped hiding in a tooltip. The POLICY
       ("never a zero") is this page's own claim and stays; the EXPLANATION belongs to the
       reason, which states it where the dashes are. -->
  <p class="rfoot">Every figure here is one the engine returned &mdash; this page places values
    and derives none of them. A missing value is an em dash carrying its reason, never a zero.
    Depth labels are <code>positional_depth</code>'s, not this page's opinion of how short a
    list looks.</p>
</div>
</body></html>"""


def placeholder_fixture():
    """The loud roster PLUS the picks it holds, for `OUT_PLACEHOLDER`.

    THE PICKS COME FROM THE PRODUCER, against a synthetic draft built from the fixture's OWN
    roster (`#451b`'s rule, reused): a committed page whose numbers were typed into the builder
    would look right whatever `held_picks` did. `league_format.FORMATS_PATH` is redirected into
    a throwaway tree for the duration, because a page build must not write to the owner's
    per-league settings (`#432`).
    """
    import shutil
    import tempfile
    import data_merger
    import league_format
    import live_source
    import player_universe as pu
    fx = json.loads(LOUD.read_text())
    rows = fx.get("roster") or []
    # Four of this roster's own players stand in for picks, so the page shows a real join
    # rather than a hand-built one -- and the FOURTH is deliberately left out of the draft, so
    # the unmatched arm is on a committed page too (`#187`).
    stand_ins = [str(r["id"]) for r in rows][:4]
    # `#495`: see `build_league.placeholder_fixture` -- `years_exp` and a season, so this page
    # walks the class-arrival derivation instead of reaching its sentence by having no data.
    players_db = {str(r["id"]): {"full_name": r.get("name"),
                                 "years_exp": 3,
                                 "fantasy_positions": ["K" if str(r["id"]) in stand_ins
                                                       else (r.get("position") or "RB")]}
                  for r in rows}
    picks, n = [], 0
    for r in rows:
        pid = str(r["id"])
        if pid == stand_ins[-1]:
            continue                      # never drafted -> the unmatched row
        n += 1
        picks.append({"player_id": pid, "roster_id": 1, "pick_no": n, "round": 1})
    league = {"league_id": "BUILD-HELD", "roster_positions": ["QB", "RB", "WR", "TE",
                                                             "K", "K", "K", "K", "BN"],
              "total_rosters": 16, "settings": {"num_teams": 16}}
    mine = {"roster_id": 1, "players": [str(r["id"]) for r in rows]}
    tmp = pathlib.Path(tempfile.mkdtemp())
    keep = league_format.FORMATS_PATH
    try:
        league_format.FORMATS_PATH = tmp / "league_formats.json"
        league_format.set_placeholder_arrangement("BUILD-HELD", "K")
        fx["held_picks"] = live_source.held_picks(
            league, mine, picks, players_db, data_merger.DataMerger(), season=2026)
    finally:
        league_format.FORMATS_PATH = keep
        shutil.rmtree(tmp, ignore_errors=True)
    # ...and the rows those picks stand in for carry that position here too, so `position_order`
    # has a group to suppress. Without it the page would prove nothing about the suppression.
    for r in rows:
        if str(r["id"]) in stand_ins:
            r["position"] = "K"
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
