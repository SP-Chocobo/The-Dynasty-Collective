#!/usr/bin/env python3
"""THE IN-LEAGUE DASHBOARD, IN THE ROUND-7 SHELL (`#350`).

What this is and -- more importantly -- what it is NOT.

IT IS NOT A FOURTH REDESIGN OF THE DASHBOARD. Three attempts at this surface have already been
made (`round5/build_dashboard.py`, and `round6`'s ledger/dispatch/standing), and the owner's
correction after the second was that I kept rebuilding the same job slightly differently
instead of building the thing that did not exist. So the CONTENT COMPOSITION here is imported
wholesale from `round5/build_dashboard.py` -- `claim_parts`, `claim_headline`, `expansion`,
`bye_ledger`, `verdict_prose`, `basis_note`, `pill`. Not one claim is composed in this file.

WHAT IS ACTUALLY NEW is the chrome: the room bar, the emblem, the league art band, the room
crest, and the two-rail layout, so that a league reads as the same product as the landing page
rather than as a separate artifact. That chrome is imported too (see below). This file is
therefore almost entirely ASSEMBLY, which is the point -- everything it draws already existed
and was already reviewed.

WHERE THE CHROME LIVES, AND THE DEBT THAT CREATES. It lives in `build_landing.py`, because that
is where it was built, measured and gated (`#349c`/`#349e` contrast-gated its top bar at nine
viewport widths). Importing it from there keeps ONE home (`#126`) and inherits those gates for
free. The cost is a module named for the landing page owning something shared, which is exactly
the kind of naming that rots. It is bounded on purpose: THE THIRD CONSUMER SHOULD TRIGGER AN
EXTRACTION into `chrome.py`. Two is not yet worth the risk, because the shell CSS cannot be
split by hand without a real chance of silently dropping a rule, and a CSS reorder destroys
byte-identity -- so the cheap safety check that made every other move here verifiable would not
be available for that one.

CLASS COLLISIONS, FOUND BEFORE THEY BIT. The imported content functions emit `.who` and
`.stamp`, and the chrome defines both for completely different jobs: `.who` is the right-aligned
Sleeper username block in the top bar and a flex row of away players in the bye ledger;
`.stamp` is a dashed badge and a line of dim prose. Every content rule here is therefore scoped
under `.dash`, which both raises specificity over the chrome's unscoped rules and keeps the top
bar's own `.who` out of reach. Checked by grepping the imported functions for their class
contract rather than by rendering and hoping.

A DEFECT THIS PAGE WILL SHOW YOU, AND IT IS NOT FIXED HERE. `#346` defect 1: the capture writes
`priced.get("trade_value") or 0.0`, so an UNPRICED player becomes a measured zero, and this page
prints `Dawson Knox 0` next to a TE card that says only one of two could be priced. The fix
belongs in `capture_front_fixture.py` (keep the numeric field, add `priced`), not in the
renderer -- `#338` says the render layer computes nothing, and quarantining it here would be a
second opinion about a quantity. It is left visible and said out loud rather than papered over.
"""
from __future__ import annotations

import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "ui_explore" / "round5"))
sys.path.insert(0, str(HERE))

import claim_standing as CS
import design_system as ds
import front_claims as fc
import player_universe as pu

# ---- THE CONTENT: every claim on this page is composed by round 5, not here -----------------
#
# LOADED BY PATH, NOT BY NAME, and that is not fussiness. This file is ALSO called
# `build_dashboard.py`, and its own directory is on `sys.path` -- so a plain
# `import build_dashboard` resolves to THIS MODULE importing itself, and fails with an
# ImportError naming a symbol that plainly exists in round 5. The error points at the symbol and
# the cause is the filename, which is exactly the kind of misdirection that costs an hour.
# Keeping the shared name is deliberate (it says what the file is), so the import is explicit.
import importlib.util as _ilu
_spec = _ilu.spec_from_file_location(
    "round5_dashboard", ROOT / "ui_explore" / "round5" / "build_dashboard.py")
_r5 = _ilu.module_from_spec(_spec)
_spec.loader.exec_module(_r5)
basis_note, bye_ledger, claim_headline = _r5.basis_note, _r5.bye_ledger, _r5.claim_headline
claim_parts, expansion, pill, verdict_prose = (_r5.claim_parts, _r5.expansion, _r5.pill,
                                               _r5.verdict_prose)
#: `#455`: THE UNIT IS STATED ONCE FOR THE PAGE, so every stamp on it is lifted. `""` is the
#: three-way `mark` contract's middle value (`#453`): lifted, and needing no marker, because
#: there is exactly one currency caveat in this codebase and every stamp here carries it. Round
#: 5's default is `None`, so its own committed pages keep the per-stamp tooltip and do not move.
LIFTED = ""
unit_note, CURRENCY = _r5.unit_note, _r5.CURRENCY_TRADE_VALUE
# ---- THE CHROME: one home, and it is the landing page's (see the module docstring) ----------
#
# ALSO LOADED BY PATH, AND FOR THE SAME REASON AS ROUND 5 ABOVE -- which I half-learned and then
# only half-applied. `build_landing.py` exists in BOTH round5 and round7. Run on its own this
# file's directory is first on sys.path and the plain import resolves correctly; under
# `unittest discover`, round5's directory is already on sys.path (its own tests put it there),
# so `from build_landing import ...` binds ROUND 5's module and fails with
# `ImportError: cannot import name 'asset_data_uri'` -- naming a symbol that plainly exists in
# the file I meant.
#
# It passed standalone and failed in the suite, which is exactly the trap `close-register-item`
# names: the full suite is what licenses a push, because a targeted run shares neither sys.path
# nor import order with it. Ten errors, one cause, and the cause was a filename I had already
# written a paragraph about twenty lines up.
_lspec = _ilu.spec_from_file_location("round7_landing", HERE / "build_landing.py")
_r7l = _ilu.module_from_spec(_lspec)
_lspec.loader.exec_module(_r7l)
asset_data_uri, assert_type_floor = _r7l.asset_data_uri, _r7l.assert_type_floor
assert_vars_resolve, shell_css = _r7l.assert_vars_resolve, _r7l.css
emblem, esc, font_vars = _r7l.emblem, _r7l.esc, _r7l.font_vars
hero_band, icon, panel = _r7l.hero_band, _r7l.icon, _r7l.panel
sechead, topbar = _r7l.sechead, _r7l.topbar
room_fragment = _r7l.room_fragment

LOUD = ROOT / "ui_explore" / "front_fixture.json"
QUIET = ROOT / "ui_explore" / "seats" / "seat11.json"
PAGES = ((HERE / "dashboard.html", LOUD), (HERE / "dashboard_quiet.html", QUIET))
#: `#447`: THE ACCEPTED STATE GETS A COMMITTED PAGE OF ITS OWN. Built by `main` rather
#: than listed above, because what distinguishes it is a STANDING, not a fixture -- and
#: `#445` is why it exists at all: three geometry gates now read every committed page in
#: this directory, so a visual state with no page here is a state nothing measures.
OUT_ACCEPTED = HERE / "dashboard_accepted.html"
#: `#456`: THE PARTIAL STATE GETS ONE TOO, for the same reason and after the same failure.
#: `LOUD` has three claims and `QUIET` has none with every check clean, so the two fixtures
#: between them cover `open` and `all_clean` -- and the two states where this page was WRONG,
#: partial and none-ran, had no committed page at all. Three geometry gates read every page in
#: this directory and none of them could see a page that did not exist, which is how three
#: false sentences survived every green gate. Built by cutting ONE rung out of the quiet seat,
#: the way a league gets there in production (`#204`: production's inputs in production's
#: shape), rather than by writing the state out by hand.
OUT_PARTIAL = HERE / "dashboard_partial.html"

#: `#459`. THE TIERS NO REAL FIXTURE REACHES. The capture gives `ruled_out` and `game_time`
#: for free -- `dashboard.html` carries both -- but it holds no `projected_zero` (it has no
#: weekly projection lines at all) and its one `unrecognised` sits on a seat that is not a
#: committed page. `#445` is the standing rule: a visual state with no page here is a state
#: nothing measures, and three rendering gates read this directory.
#:
#: COMPOSED, AND STAMPED AS COMPOSED -- the same bargain `make_league_fixture` strikes for its
#: records. The designations are real strings from `player_universe`'s own vocabulary and the
#: flags go through `lineup_cautions`, so the SHAPE is production's (`#204`); what is invented
#: is that one roster carries all four at once, which is the point of a demonstration page.
OUT_TIERS = HERE / "dashboard_lineup.html"

#: This page is a ROOM, and the room is Matchup. The crest is the tribal mark banked in `#349i`;
#: it is drawn at 96px because `#349f` measured the medallion format dying below about 48.
ROOM = "Matchup"
ROOM_CREST = "room_matchup.webp"
CREST_PX = 96


def league_band():
    """The in-league art band -- a DIFFERENT image from the landing page's, deliberately.

    `#349e` chose it on the same measurements the landing band was chosen on, and gated it over
    this exact top bar at nine widths. The landing page is the hall you survey from; a league is
    one chamber inside it, so the landing band is the whole beast at distance and this one is
    the same beast close up. Same world, different room, which is the only job this image has.
    """
    return asset_data_uri("header_wyrm_league.jpg", "image/jpeg")


def room_crest():
    uri = asset_data_uri(ROOM_CREST, "image/webp")
    if not uri:
        return ""
    return (f'<img class="crestmark-room" src="{uri}" width="{CREST_PX}" height="{CREST_PX}" '
            f'alt="" aria-hidden="true">')


def seat_line(fx: dict, omit_league: bool = False) -> str:
    """WHO THIS IS ABOUT, with every absence labelled rather than blank (`#187`).

    `omit_league` drops the league's name from the line. The served page puts that name in the
    `<h1>` directly above, and repeating it there AND again under Provenance printed it three
    times on one screen -- "I dont need all the variables, i dont need every everything". The
    Provenance row still carries the full line, because that panel's job IS the full record.
    """
    from build_landing import absent
    bits = []
    team = str(fx.get("team") or "").strip()
    bits.append(f'<b>{esc(team)}</b>' if team else absent("no team name in this capture"))
    # `league_name` FIRST, and that ordering is `#366`. `from_snapshot` has always written the
    # league's name under `league_name`; this line read `league`, so every served dashboard
    # rendered the absence below while the name sat in the fixture one key away. Two names for
    # one fact (`#126`), and the page showed the emptier of them.
    #
    # `league` IS A CONFIG DICT in the committed fixtures, not a name --
    # {'roster_positions': [...], 'starting_slots': 10}. An earlier draft did
    # `str(fx.get("league") or "")` and printed that whole dict into the page header. Guard on
    # the TYPE, not on truthiness: a non-empty dict is truthy, so the falsy-check that reads as
    # a safe default was the thing that let it through.
    named = str(fx.get("league_name") or "").strip()
    league = fx.get("league")
    if named and omit_league:
        pass
    elif named:
        bits.append(esc(named))
    elif not omit_league:
        bits.append(esc(league.strip()) if isinstance(league, str) and league.strip()
                    else absent("this capture carries a league CONFIG but no league name"))
    # `#376`: SAME SHALLOW LOOKUP AS THE LANDING ROW. `format` has never been written at the
    # top level by anything; the seat fixtures carry it at `_provenance.format` and the live
    # path composes a label into `arm`. Asking the wrong key is answered with silence, which
    # here renders as a missing clause in the line that says WHO THIS PAGE IS ABOUT.
    arm = fx.get("arm") or (fx.get("_provenance") or {}).get("format")
    if arm:
        bits.append(f'<code>{esc(arm)}</code>')
    wk = fx.get("current_week")
    # `#468`: THE REASON IS THE PRODUCER'S, NOT THIS LINE'S. This read "no current week is on
    # file, so nothing here carries a deadline", which was the only cause there was until a
    # league queued a season ahead arrived -- for which the week IS on file and is simply not
    # this league's. `current_week_why` carries whichever cause applies; the hardcoded
    # sentence stays only as the fallback for a producer that sent none.
    bits.append(f'week <b>{esc(wk)}</b>' if wk is not None
                else absent(fx.get("current_week_why")
                            or "no current week is on file, so nothing here carries a deadline"))
    return " &middot; ".join(bits)


def capture_date(players_db):
    """The capture date out of `_provenance.players_db`, as a DATE.

    `#351`, CLOSED. This used to decode a STRINGIFIED DICT, because the capture wrote
    `str(prov)[:200]`: the record arrived as text, truncated mid-token inside a list, and
    `ast.literal_eval` -- the right tool, and not a reconstruction (`#222`), since it DECODES a
    repr rather than inventing a parse rule -- could never succeed on it. So every
    fixture-backed dashboard rendered an absence carrying its reason while a real capture date
    sat in the capture, unreachable. That was correct behaviour on damaged input, and the damage
    was upstream.

    The producer is fixed and both producers now emit the dict, so the decoder is gone with it:
    the render layer decodes nothing (`#338`). Anything that is not a dict still returns None,
    so a shape nobody anticipated renders an absence with its reason rather than a guess
    (`#187`).
    """
    if not isinstance(players_db, dict):
        return None
    stamp = players_db.get("captured_at") or players_db.get("as_of")
    # A DATE, not a timestamp: the page says when, and the engine has no clock to say how long
    # ago, so it must not imply one (`standing`'s restraint in `#345d`, kept).
    return str(stamp)[:10] if stamp else None


def dash_css() -> str:
    """Dashboard-only rules. EVERY ONE SCOPED UNDER `.dash` -- see the docstring on collisions."""
    return """
.roomhead{display:flex;align-items:center;gap:20px;margin:4px 0 20px;position:relative;z-index:2}
/* A CIRCULAR MASK, NOT `mix-blend-mode`. The crest's own ground measures (0,0,0), so screen
   SHOULD composite it to nothing -- and it did not, because `.roomhead` carries `z-index:2` to
   sit above the art band, and a positioned element with a z-index creates a stacking context,
   which ISOLATES the blend from the page backdrop. The image then blended against nothing and
   rendered its square. Masking to the circle the crest already is removes the corners entirely,
   so it needs no blend, no stacking context and no isolation rule to reason about. */
.crestmark-room{display:block;flex:0 0 auto;opacity:.95;border-radius:50%;
  -webkit-mask-image:radial-gradient(circle at 50% 50%,#000 68%,transparent 71%);
  mask-image:radial-gradient(circle at 50% 50%,#000 68%,transparent 71%)}
.roomhead h1{font:400 1.75rem/1.15 var(--display);color:var(--gold-b);margin:0;
  letter-spacing:.04em}
.roomhead p{margin:7px 0 0;color:var(--muted);font-size:.86rem}
.roomhead code{font:400 .8rem/1 var(--mono);color:var(--dim)}

.dash .lead{display:grid;grid-template-columns:auto 1fr;gap:24px;align-items:center;
  padding:22px 26px;border:1px solid var(--line-2);border-radius:9px;position:relative;
  background:linear-gradient(180deg,var(--surface),var(--surface-2));overflow:hidden}
.dash .lead::before{content:"";position:absolute;inset:0;pointer-events:none;
  background:repeating-linear-gradient(135deg,transparent 0 5px,rgba(176,162,138,.05) 5px 6px);
  mask-image:linear-gradient(105deg,#000,transparent 62%)}
.dash .big{font:600 3.4rem/1 var(--mono);color:var(--gold-b);letter-spacing:-.03em;
  font-variant-numeric:tabular-nums;position:relative;text-shadow:0 0 26px rgba(249,222,153,.26)}
.dash .u{display:block;font:600 .78rem/1 var(--display);letter-spacing:.2em;
  text-transform:uppercase;color:var(--gold);margin-top:8px;position:relative}
.dash .lead h1{font:400 1.5rem/1.2 var(--display);color:var(--gold-b);margin:0 0 8px;
  position:relative}
.dash .lead p{margin:0;color:var(--muted);font-size:.9rem;max-width:62ch;position:relative}
.dash .lead p.sub{margin-top:6px;color:var(--dim);font-size:.82rem}

.dash .claim{border:1px solid var(--line);border-left-width:4px;border-radius:8px;
  padding:17px 19px;margin:12px 0 0;
  background:linear-gradient(180deg,var(--surface),var(--surface-2))}
.dash .claim.hole{border-left-color:var(--gold-b)}
.dash .claim.bye{border-left-color:var(--gold)}
.dash .claim.thin{border-left-color:var(--tie-b)}
/* `#459`. CRIMSON OVER AMBER, and the ORDER is the point: the owner asked that these
   hold APPROPRIATE levels of caution, so a watch item must not out-shout a problem. The
   first spelling used `--status-bad` (#7b7059, a muted brown) for the problem and
   `--amber` (#d4700a) for the watch -- which painted the lower rung BRIGHTER than the
   higher one, the ruling inverted in CSS. These two are also the only claim colours that
   are not warm golds, because this is the only rung about a PERSON failing rather than a
   structure or a week. */
.dash .claim.lineup{border-left-color:var(--crimson-b)}
.dash .claim.watch{border-left-color:var(--amber)}
.dash .chead{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.dash .chead h3{font:400 1.04rem/1.3 var(--sans);color:var(--ink);margin:0}
.dash .claim p{margin:9px 0 0;color:var(--muted);font-size:.9rem;line-height:1.55}
.dash .row{display:flex;gap:9px;flex-wrap:wrap;margin-top:14px}
/* `#447`: AN ACCEPTED CALL IS QUIETER, NOT GONE. The left rail -- which is what says "this
   is a hole / a bye / a thin room" -- goes neutral, because the claim has stopped asking;
   the card keeps its figure, its basis note and its route, because the claim is still true. */
.dash .claim.isaccepted{border-left-color:var(--line-2);background:var(--surface)}
.dash .claim p.accepted{color:var(--dim);font-size:.84rem}
.dash .standnote{margin:12px 0 0;color:var(--dim);font-size:.84rem;line-height:1.55;
  max-width:72ch}
.dash .claim p.accepted i{color:var(--muted);font-style:italic}
.dash .inlineform{display:contents}
.dash .basis{display:block;margin-top:9px;font:400 .78rem/1.5 var(--mono);color:var(--dim)}
.dash .stamp{display:block;font:400 .83rem/1.55 var(--sans);color:var(--dim);margin:12px 0 0;
  border:0;padding:0;letter-spacing:0;text-transform:none}
.dash .n{font-family:var(--mono);font-weight:600;color:var(--ink)}

/* the bye ledger -- the owner's favourite panel, imported unchanged from round 5 */
.dash .led{width:100%;border-collapse:collapse;font-size:.86rem}
.dash .led th{text-align:left;font:600 .75rem/1 var(--display);letter-spacing:.18em;
  text-transform:uppercase;color:var(--gold);padding:0 10px 9px 0;white-space:nowrap}
.dash .led td{padding:9px 10px 9px 0;border-top:1px solid var(--line);vertical-align:top}
.dash .wk{font:600 .84rem/1 var(--mono);color:var(--ink);white-space:nowrap}
.dash .who{display:flex;flex-wrap:wrap;gap:6px;align-items:center}
.dash .chip{display:inline-flex;align-items:center;gap:5px;font-size:.82rem;color:var(--muted)}
.dash .barcell{width:40%;min-width:110px}
/* `#374`: THESE SIX RULES WERE IMPORTED AS MARKUP AND NEVER AS STYLE.
   `build_dashboard` takes `bye_ledger`, `expansion` and `pill` from round 5 by path, but round 7
   writes its own `dash_css`, and round 5's stylesheet did not come with them. Measured on the
   committed page: 12 `<span class="bar">`, 16 `<s>`, one `tr.peak`, one `table.weeks` and two
   `.pill` -- all emitted, none styled. So the bars rendered 0x0 and transparent, 40% of the
   ledger was an empty reserved column, and every value rendered STRUCK THROUGH, which on a panel
   about value lost reads as "does not count".

   The rule that WAS here, `.dash .barcell div`, targeted a `div` the markup has never emitted --
   written against round 7's own earlier markup and dead from the moment round 5's was imported.
   It is replaced rather than left, because a dead rule beside a live one is the next reader's
   trap.

   The module docstring says this contract was "checked by grepping the imported functions for
   their class contract rather than by rendering and hoping". That grep looked for COLLISIONS and
   found two. It could not see ABSENCES. Rendering would have -- `#352` in a new shape. */
.dash .bar{display:block;height:9px;border-radius:2px;min-width:3px}
.dash .bar.recede{background:var(--dim)}
.dash .bar.mid{background:var(--gold)}
.dash .bar.hot{background:linear-gradient(90deg,var(--gold),var(--gold-b))}
.dash .chip i{width:8px;height:8px;border-radius:2px;flex:0 0 auto}
.dash .chip s{font-family:var(--mono);color:var(--muted);text-decoration:none;font-size:.78rem}
.dash .led tbody tr.peak td{background:rgba(117,80,36,.14)}
.dash .led .peak .wk{color:var(--gold-b)}
.dash .led .peak .n{color:var(--gold-b)}
.dash table.weeks{width:100%;border-collapse:collapse;font-size:.84rem}
.dash .weeks th{font:400 .76rem/1 var(--display);letter-spacing:.14em;text-transform:uppercase;
  text-align:left;color:var(--muted);padding:6px 12px 6px 0}
.dash .weeks td{padding:6px 0}
.dash .weeks td.n{font-family:var(--mono);text-align:right;padding-right:14px;color:var(--ink);
  font-variant-numeric:tabular-nums}
.dash .weeks .barcell{width:46%;min-width:0}
.dash .ledfoot{display:flex;gap:18px;flex-wrap:wrap;margin-top:13px;font-size:.84rem;
  color:var(--muted)}
.dash .slots{display:flex;flex-wrap:wrap;gap:7px;margin:8px 0 0;padding:0;list-style:none}
.dash .slots li{font:400 .8rem/1 var(--mono);color:var(--muted);border:1px solid var(--line-2);
  border-radius:4px;padding:6px 9px}
.dash .kv{margin:0;display:grid;grid-template-columns:auto 1fr;gap:7px 14px;font-size:.85rem}
.dash .kv dt{color:var(--dim)}
.dash .kv dd{margin:0;color:var(--ink)}
.dash .popnote{margin:10px 0 0;font-size:.8rem;color:var(--dim);line-height:1.55}
.dash [popover]{border:1px solid var(--line-2);border-radius:9px;padding:20px 22px;
  max-width:34rem;background:linear-gradient(180deg,var(--surface),var(--surface-2));
  color:var(--ink);box-shadow:0 18px 60px rgba(0,0,0,.66)}
.dash [popover]::backdrop{background:rgba(0,0,0,.64)}
.backlink{color:var(--gold-b);text-decoration:none;border-bottom:1px solid var(--line-2)}
.backlink:hover{color:var(--gold)}
.dash [popover] h4{font:400 1.05rem/1.25 var(--sans);margin:0 0 12px;color:var(--gold-b)}
.dash .popclose{margin-top:16px}

.checkrow{display:grid;grid-template-columns:auto 1fr;gap:11px;align-items:start;
  padding:11px 0;border-bottom:1px solid var(--line)}
.checkrow:last-of-type{border-bottom:0}
.checkrow b{display:block;font:600 .76rem/1 var(--display);letter-spacing:.17em;
  text-transform:uppercase;color:var(--gold);margin-bottom:5px}
.checkrow span{font-size:.85rem;color:var(--muted)}
.checkrow .basis{margin-top:6px}

@media (max-width:1080px){
  .dash .lead{grid-template-columns:1fr;gap:14px}
  .roomhead{gap:14px}
  .crestmark-room{width:64px;height:64px}
}
/* `#445`: THE BYE LEDGER CLIPPED 3px ON A PHONE, and the bar column is why. Measured at
   390px: `.pbody` has 19px of padding each side, so the table gets 306px, while the four
   columns' minimum widths sum to 328 -- Week 54, Lost 50, bar 110, Away 114. The binding
   term is `min-width:110px` on a column that is 36% of the space available. The panel
   clips (`overflow-x:hidden`), so the Away column's right padding was cut and the point
   values sat flush against the edge.

   THE BAR IS THE THING THAT SHRINKS, deliberately. It is a magnitude cue for a number
   printed beside it; the NAMES and the VALUES are the facts, and `#187`'s spirit is that
   what gets squeezed must not be an answer. Measured after: 285 of 306, clean. */
@media (max-width:640px){
  .dash .barcell{width:22%;min-width:56px}
}
"""


def room_title(fx: dict) -> str:
    """What this page is ABOUT, which is a league and not a room (`#366`).

    `ROOM` is the mockup's name for this layout -- the Matchup room -- and it shipped as the
    served `<h1>`, so opening any of nine leagues gave a page headed "Matchup" with no way to
    tell which league you were looking at. A fixture that names its league is titled by it; the
    committed fixtures carry no `league_name`, so those pages keep `ROOM` and rebuild
    byte-identically.
    """
    return str(fx.get("league_name") or "").strip() or ROOM


def build(fx: dict, *, home: str | None = None, unbuilt=(), room_href=None,
          accepted=None) -> str:
    """`room_href` is `#381`: the served page's room tabs need real URLs, and only the
    server knows the league id they belong to. None keeps the committed mockups on
    `room_fragment`, whose tabs are dead BY DESIGN (`#365`), so those pages do not move."""
    title = room_title(fx)
    # Absence reasons the source layer computed. Empty for the committed fixtures, which is why
    # those pages do not move.
    why = (fx.get("_provenance") or {}).get("why") or {}
    # The nav rail marks a ROOM as current. When this page is one league rather than the mockup's
    # Matchup room, no room is current, and highlighting one would be a claim about where you are
    # that is not true.
    active = ROOM if title == ROOM else None
    # `#447`: A FORM MUST NAME THE LEAGUE IT ACTS ON, and only the live path knows one.
    # `live_source` writes `league_id` (`#442`); the committed fixtures carry none, so
    # those pages get the accepted MARK with no control -- correct, because a standalone
    # file has no server to post to and a dead button is worse than no button (`#365`).
    league_id = str(fx.get("league_id") or "").strip()
    band = fc.compose(fx, accepted=accepted)
    shown, hidden = band["shown"], band["hidden"]
    summary = fc.checks_summary(band["checks"])
    basis = (fx.get("_provenance") or {}).get("basis") or {}
    from build_landing import absent

    # ---- the lead claim. COMPOSED BY ROUND 5; this only places it. -------------------------
    n = len(shown) + len(hidden)
    words = {0: "Nothing", 1: "One thing", 2: "Two things", 3: "Three things", 4: "Four things"}
    # THREE CASES, NOT TWO (`#371`). "No claims" was being read as "all clear", so a page that
    # had failed to read ANYTHING printed "Nothing open this week. 0 checks, all clean" -- the
    # all-clear sitting directly beneath a red banner naming eight fields that never arrived.
    #
    # `checks_summary` has always computed `all_clean` correctly, and its own comment says why:
    # "TRUE ONLY IF SOMETHING RAN. With every check absent, `not fired` is vacuously true and
    # 'all clean' would be the most dishonest sentence this page could print." The function was
    # right; this renderer simply never asked it (`#338` from the other direction -- not the
    # page computing something it should not, but the page ignoring what was computed for it).
    # `#456`: THREE STATES, NOT TWO, AND THE PAGE WAS BRANCHING ON A BOOLEAN.
    #
    # `all_clean` means "everything ran AND nothing fired" -- `front_claims` says so and is
    # right. What this page did was treat `not all_clean` as "nothing ran", which is a
    # different claim and false whenever SOME check ran. Measured on both synthetic leagues:
    # the page printed "2 of 3 checks ran" as its figure and "Nothing was checked." as its
    # headline, two lines apart, with "holes clean, depth clean" in the ladder beside them.
    # `#438`'s ruling (one rendering must not stand for two facts) on a headline.
    #
    # PARTIAL IS THE STATE THE OWNER IS ACTUALLY IN. It is what both leagues return, because
    # the bye ledger needs prices and `#450` recorded the IDP pricing gap. A page that answers
    # "I know nothing" when it knows two things out of three sends its reader to look again at
    # work already done.
    #
    # Classified ONCE and placed three times (`#338`), because the headline, the prose and the
    # standing stamp were three separate two-way branches on the same fact and would drift
    # apart again. `build_landing.summary_sentence` composes the same four states correctly and
    # has done all along, which is how this was found.
    verdict = ("open" if shown
               else "all_clean" if summary["all_clean"]
               else "partial" if summary["ran"]
               else "none_ran")
    headline = (f'{words.get(n, str(n) + " things")} {"is" if n == 1 else "are"} open.' if n
                else "Nothing open this week." if verdict == "all_clean"
                else "Nothing open in the checks that ran." if verdict == "partial"
                else "Nothing was checked.")
    # `#455`: ONLY WHERE THERE IS A VALUE TO QUALIFY. With no claim shown this page's
    # figure is a COUNT of checks, not a price, and a note about the currency of values
    # that are not on the page is `#366` exactly -- a surface stating something no
    # producer filled. `claim_parts` and `verdict_prose` are the only stamp sites and
    # both run only inside this branch, so the note and the stamps appear together.
    unit = ''          # decided below, from what the lead ACTUALLY emitted
    if shown:
        lead = claim_parts(shown[0], LIFTED)
        figure = (f'<div><span class="big">{lead["figure"]}</span>'
                  f'<span class="u">{lead["unit"]}</span></div>')
        prose = verdict_prose(shown + hidden, fx, LIFTED)
        sub = f'<p class="sub">{lead["eyebrow"]} &middot; {lead["headline"]}</p>'
        # `#459` CORRECTS `#455`'s PROXY. The condition was `if shown`, standing in for "this
        # lead prices something" -- true while every claim kind carried a trade-value figure,
        # and false the moment one carried a COUNT OF STARTERS instead. `dashboard_lineup.html`
        # and `dashboard_quiet.html` both stated the currency caveat over a page with no price
        # on it, which is the `#366` the comment above was written to prevent, arriving by the
        # one route the comment did not consider.
        #
        # ASKED OF THE OUTPUT, NOT OF THE CLAIM KIND. `currency_stamp` marks a lifted stamp
        # with its own class, so "did this lead price anything" is answerable from the markup
        # and cannot go stale when a sixth rung arrives.
        unit = unit_note('trade value', CURRENCY) if 'currency lift' in figure + prose else ''
    elif verdict == "all_clean":   # `#456`: the SAME classification, not the boolean again
        figure = (f'<div><span class="big">{summary["ran"]}</span>'
                  f'<span class="u">checks, all clean</span></div>')
        prose = ("Every check this page runs came back clean. The register on this page is what "
                 "was examined to say so.")
        sub = f'<p class="sub">{esc(", ".join(summary["clean"]))}</p>'
    else:
        # A CHECK THAT DID NOT RUN IS NOT A CLEAN CHECK. The figure counts what DID run, so it
        # reads 0 when nothing did, and the unit says which word applies rather than borrowing
        # the reassuring one.
        missing = summary["absent"]
        figure = (f'<div><span class="big">{summary["ran"]}</span>'
                  f'<span class="u">of {len(band["checks"])} checks ran</span></div>')
        prose = ("What ran raised nothing. What could not be measured is named below, so "
                 "this is not an all-clear \u2014 it is a partial result, and the gap is the "
                 "part that could change it." if verdict == "partial" else
                 # `#468`: "THE BANNER ABOVE" IS NOT ALWAYS THERE, AND AFTER THIS ITEM IT
                 # USUALLY IS NOT. The banner paints on a READ FAILURE; once a legitimate
                 # pre-draft league stopped being reported as one, this page ran zero checks
                 # with no banner above it and told the reader to go read a banner that does
                 # not exist. Found by rendering the owner's own 2027 startup, not by any of
                 # the twelve gates (`#362`).
                 #
                 # The reasons are on THIS page either way -- every absent rung carries its
                 # own, and the line just below names which rungs they are -- so pointing
                 # there is true whether a banner painted or not, and it points at something
                 # the reader can actually see.
                 "This page could not run its checks, so it is not reporting that anything is "
                 "fine \u2014 it is reporting that it does not know. Each check below says "
                 "why it could not run.")
        sub = (f'<p class="sub">not measured: {esc(", ".join(missing))}</p>' if missing
               else "")

    cards, pops = [], []
    # `#447`: ONE SENTENCE FOR THE WHOLE BAND, AT THE BOUNDARY IT DESCRIBES. `front_claims`
    # sorts accepted claims last, so they are a contiguous block and this reads as the divider
    # into it -- which also makes that sort visible instead of leaving a reader to infer why
    # the order changed. Said once however many cards follow it (`#444`).
    said_it = False
    for i, c in enumerate(shown):
        if c.get("accepted") and not said_it:
            said_it = True
            cards.append(f'<p class="standnote">{esc(CS.ACCEPTING_MEANS)} '
                         f'{esc(CS.WHY_IT_CAN_RETURN)}</p>')
        # `detail=True` is `#375`: the bye popover becomes the worst week's six measured figures
        # instead of a week table that was a strict SUBSET of the ledger 400px below it.
        # Round 5 keeps the old behaviour on the default, so its committed pages do not move.
        parts, exp, pid = (claim_parts(c, LIFTED),
                           expansion(c, fx, detail=True, currency_mark=LIFTED), f"exp{i}")
        pos = c.get("position") or (c.get("positions") or [None])[0]
        controls = [f'<a class="btn ghost" href="#{esc(c["route"].lower().replace(" ", "-"))}">'
                    f'{esc(c["route"])} &rsaquo;</a>']
        if exp:
            controls.insert(0, f'<button class="btn" popovertarget="{pid}">'
                               f'{icon("layers", 16)}What it is made of</button>')
            pops.append(f'<div id="{pid}" popover><h4>{parts["eyebrow"]}</h4>{exp}'
                        f'<div class="popclose"><button class="btn ghost" popovertarget="{pid}" '
                        f'popovertargetaction="hide">Close</button></div></div>')
        key = fc.KEY_FOR_RUNG.get(c["kind"], "")   # `#459`: derived, see `front_claims`
        # `#447`: AN ACCEPTED CALL STILL GETS ITS CARD, with its figure and its basis note
        # intact. The owner ruled that deviating from the engine's recommendation is not
        # inherently wrong, so what accepting changes is whether the claim is ASKING -- not
        # whether it is true, and not whether it is readable. The producer's own sentence
        # says so; this places it rather than rewriting it.
        got = c.get("accepted")
        stand = ""
        if got:
            note = str(got.get("note") or "").strip()
            # WHEN, not only THAT. A standing with no date is a decision whose age cannot be
            # judged, and the owner's ruling is about keeping the queue current. `accepted_on`
            # is the producer's field; a record without one says so rather than printing a
            # blank or today's date (`#187`).
            when = str(got.get("accepted_on") or "").strip()
            stamp = (f'Accepted {esc(when)}' if when
                     else 'Accepted &middot; <i>no date on this record</i>')
            # WHAT ACCEPTING MEANS IS SAID ONCE, ABOVE THE BAND, NOT ONCE PER CARD. `#444`'s
            # fourth mutation arm is exactly this shape: a page-level note that a test checked
            # appeared, and never checked stopped repeating. Two accepted claims would have
            # printed the same forty-word paragraph twice, three lines apart.
            stand = (f'<p class="accepted"><b>{stamp}</b>'
                     + (f' &middot; <i>{esc(note)}</i>' if note else "") + '</p>')
        if got and league_id:
            controls.append(
                f'<form method="post" action="/claim-standing" class="inlineform">'
                f'<input type="hidden" name="league_id" value="{esc(league_id)}">'
                f'<input type="hidden" name="signature" value="{esc(c["signature"])}">'
                f'<input type="hidden" name="action" value="clear">'
                f'<input type="hidden" name="back" value="league">'
                f'<button class="btn ghost" type="submit">Reopen this call</button></form>')
        cards.append(
            f'<article class="claim {esc(c["kind"])}{" isaccepted" if got else ""}">'
            f'<div class="chead">{pill(pos) if pos else ""}'
            f'<h3>{parts["headline"]} &middot; {parts["figure"]} {parts["unit"]}</h3></div>'
            f'<p>{parts["body"]}</p>{stand}{basis_note(basis, key)}'
            f'<div class="row">{"".join(controls)}</div></article>')
    if not cards:
        # "Nothing is standing" is a RESULT, and it needs something to have run. With every
        # check read_failed it repeated the all-clear the lead has just refused to give, two
        # lines under it (`#371`).
        cards.append(
            '<p class="stamp">Nothing is standing. The register on this page is what '
            'was examined to say so.</p>' if verdict == "all_clean" else
            '<p class="stamp">Nothing is standing in what was examined. What could not be '
            'measured is named above, so this is a partial result rather than an '
            'all-clear.</p>' if verdict == "partial" else
            '<p class="stamp">No claim is made either way. Nothing was examined, so '
            'there is nothing to stand on.</p>')
    if hidden:
        cards.append('<p class="stamp">Also standing: '
                     + "; ".join(claim_headline(c) for c in hidden) + ".</p>")

    # ---- the register: what ran, each with its basis. `checks_run` (`#342`) drives it. -----
    rows = []
    for check in band["checks"]:
        key = fc.KEY_FOR_CHECK.get(check["name"], "")   # `#459`: derived
        glyph = {"clean": ("check", "ok"), "fired": ("crown", ""),
                 "absent": ("search", "off")}.get(check["state"], ("check", ""))
        said = {"clean": "nothing found", "fired": "raised something",
                "absent": "not measured"}.get(check["state"], check["state"])
        rows.append(f'<div class="checkrow">{icon(glyph[0], 17, "ic " + glyph[1])}'
                    f'<div><b>{esc(check["name"])}</b><span>{esc(said)}</span>'
                    f'{basis_note(basis, key)}</div></div>')

    # A LINK ONLY WHEN THERE IS SOMEWHERE TO GO. The committed pages are standalone files with
    # no server behind them, so they get no back link rather than a dead one -- the defect this
    # whole pass exists to stop repeating (`#365`).
    back = (f'<a class="backlink" href="{esc(home)}">&lsaquo; All leagues</a> &middot; '
            if home else "")
    prov = (fx.get("_provenance") or {})
    captured = capture_date(prov.get("players_db"))
    prov_rows = (f'<dl class="kv"><dt>Seat</dt><dd>{seat_line(fx)}</dd>'
                 f'<dt>Players captured</dt><dd>'
                 f'{"<code>" + esc(captured) + "</code>" if captured else absent("the capture carries no date")}'
                 f'</dd><dt>Record</dt><dd>off this page &mdash; it asks nothing of you</dd></dl>')

    return f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Cinzel:wght@400;600&family=JetBrains+Mono:wght@400;600&display=swap">
<style>{ds.root_css_block()}{font_vars()}{ds.position_pill_css_block()}{shell_css()}{dash_css()}</style>
</head><body>
<div class="wrap dash">
{topbar(None, league_band(), home=False, active=active, home_href=home, unbuilt=unbuilt, room_href=room_href or room_fragment)}

  <div class="roomhead">
    {room_crest()}
    <div>
      <h1>{esc(title)}</h1>
      <p>{seat_line(fx, omit_league=title != ROOM)}</p>
    </div>
  </div>

  <div class="shell">
    <div class="rail-left">
      {panel("check", "What was checked",
             '<p class="sub">Every check this page ran, in ladder order, each with the engine '
             'call behind it.</p>' + "".join(rows))}
      {panel("disk", "Provenance", prov_rows)}
    </div>

    <div class="rail-main">
      <section class="lead">
        {figure}
        <div><h1>{headline}</h1><p>{prose}</p>{sub}</div>
      </section>
      {unit}
      {"".join(cards)}
      {sechead("chart", "The bye weeks",
               "Each week below is the lineup solved again with that week&rsquo;s byes removed. "
               "The figure is value lost, not bodies away.")}
      {panel("swap", "Week by week", bye_ledger(fx, why.get("bye_profile", "")))}
    </div>
  </div>
  {"".join(pops)}

  <p class="foot">{back}
    One league, in depth. Which league wants you is the landing page&rsquo;s question, not this
    one&rsquo;s.<br>
    Every figure here is the engine&rsquo;s own; this page arranges them and computes nothing.
  </p>
</div>
</body></html>"""


def main(argv=None):
    assert_type_floor(shell_css() + dash_css())
    assert_vars_resolve(ds.root_css_block(), font_vars(), ds.position_pill_css_block(),
                        shell_css(), dash_css())
    for out, fixture in PAGES:
        out.write_text(build(json.loads(fixture.read_text())))
        print(f"{out}  {len(out.read_text()):,} bytes  from {fixture.name}")

    # `#447`. THE STANDING IS SYNTHESIZED FROM THE FIXTURE'S OWN CLAIMS, never written out by
    # hand: the signature is `front_claims`' to compute and this asks it for one, so the page
    # cannot come to disagree with what the producer would actually match (`#126`). The league
    # id is injected because only a live league has one, and without it the card renders the
    # mark with no control -- which is the state this page exists to show WITH the control.
    loud = json.loads(LOUD.read_text())
    loud["league_id"] = "committed-example"
    # `#459`: NOT SIMPLY `shown[0]`. An accepted claim sorts LAST (`#447`), so on a band at
    # its CAP the claim you accept is the one that falls off -- and this page, whose whole job
    # is to show an accepted card WITH its control, rendered none. It was `shown[0]` until the
    # starters check added a fourth claim to this fixture and pushed the total past CAP.
    #
    # So: take the first claim that is still VISIBLE once accepted. That is a property of the
    # band, so it is asked of the band rather than reasoned about here, and it cannot go stale
    # when a fixture gains or loses a claim again.
    def _standing_for(claim):
        return {claim["signature"]: {
            "standing": CS.ACCEPTED, "kind": claim["kind"], "signature": claim["signature"],
            "note": "carrying this on purpose \u2014 the cost of fixing it is worse",
            "accepted_on": "2026-12-24"}}

    standing = {}
    for candidate in fc.compose(loud)["shown"]:
        trial = _standing_for(candidate)
        if any(c.get("accepted") for c in fc.compose(loud, accepted=trial)["shown"]):
            standing = trial
            break
    assert standing, ("no claim in this fixture stays visible once accepted, so the page "
                      "cannot show the state it exists to show")
    OUT_ACCEPTED.write_text(build(loud, accepted=standing))
    print(f"{OUT_ACCEPTED}  {len(OUT_ACCEPTED.read_text()):,} bytes  "
          f"from {LOUD.name} + one accepted standing")

    # `#456`. THE KEY COMES FROM THE PRODUCER'S OWN LADDER, not from a name typed here, so a
    # renamed or reordered rung cannot leave this building a page in a state it no longer
    # describes. `checks_run` reads `None` as "never ran" (`#187`), which is what a producer
    # that could not measure something actually writes.
    partial = json.loads(QUIET.read_text())
    partial[fc.CHECKS[1][1]] = None
    OUT_PARTIAL.write_text(build(partial))
    print(f"{OUT_PARTIAL}  {len(OUT_PARTIAL.read_text()):,} bytes  "
          f"from {QUIET.name} with {fc.CHECKS[1][1]} unmeasured")

    # THROUGH THE PRODUCER, never hand-written rows. A page built from flags typed here would
    # demonstrate a shape nothing emits, which is `#332`'s defect with the arrow reversed.
    tiers = json.loads(QUIET.read_text())
    demo_db = {
        "d1": {"full_name": "Rashee Rice", "position": "WR", "injury_status": "IR"},
        "d2": {"full_name": "Brian Thomas Jr.", "position": "WR", "injury_status": "Sus"},
        "d3": {"full_name": "Trey McBride", "position": "TE", "injury_status": "Doubtful"},
        "d4": {"full_name": "Jaxon Smith-Njigba", "position": "WR",
               "injury_status": "Questionable"},
        "d5": {"full_name": "Cam Little", "position": "K"},
        "d6": {"full_name": "Bo Nix", "position": "QB"},
    }
    # `#460`: AND AN EMPTY SLOT, which is the tier no roster in the capture reaches and the
    # only one that is certain. `"0"` is Sleeper's own marker, passed through the producer
    # exactly as a real unfilled lineup would arrive.
    tiers["lineup_cautions"] = pu.lineup_cautions(
        list(demo_db) + ["0"], demo_db,
        # `d5` has a line that scores NOTHING; `d6` has one that scores. The difference between
        # a measured zero and an unmeasured player is the whole `#187` half of this feature, so
        # the page has to show one of each.
        {"d1": {"rec": 2}, "d2": {"rec": 1}, "d3": {"rec": 3}, "d4": {"rec": 4},
         "d5": {}, "d6": {"rec": 9}},
        {"rec": 1.0},
        # The league's own lineup shape, so the empty slot is NAMED rather than numbered.
        ["WR", "WR", "TE", "WR", "K", "QB", "FLEX"],
    )
    OUT_TIERS.write_text(build(tiers))
    print(f"{OUT_TIERS}  {len(OUT_TIERS.read_text()):,} bytes  "
          f"from {QUIET.name} + a COMPOSED lineup carrying every caution tier")
    return 0


if __name__ == "__main__":
    sys.exit(main())
