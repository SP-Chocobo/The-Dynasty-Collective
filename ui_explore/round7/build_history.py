#!/usr/bin/env python3
"""THE SEVENTH ROOM -- DRAFT HISTORY: every board this league has stored, and whether it still
holds.

`#444`. The producer was already clean: `draft_history_ui` imports no Streamlit and has held
`league_history`, `record_summary` and `stored_candidate_rows` since before the retirement
started. So unlike `#411`, `#440` and `#442`, this room needed a PAGE rather than a lift --
which is exactly why `HANDOFF` named it the cheapest port left.

IT FOUND A PRODUCER GAP ANYWAY, and that is the item rather than the page. `record_summary`
reported which staleness questions THE RECORD could not answer and said nothing about the ones
THE CALLER could not pose. `stamp_is_current` skips a comparison whose live counterpart is
None -- correctly, and its own docstring says so -- so a surface holding no `live_pool_scope`
gets `current=True` and would print STILL CURRENT over a board that is not. Measured at `#444`:
one record, `pool_scope="rookies_only"`, returns `current=False` with a reason under `app.py`
and `current=True` here, with `unanswerable` EMPTY in both. `draft_history_ui.stamp_gaps` is
the fix and this page places it.

WHY THIS ROOM CANNOT ASK THAT QUESTION, stated once here because it is a fact about the SERVER
and not about any record: `pool_scope` is `st.session_state.draft_room_pool_scope`. It exists
nowhere in `live_source` or `server`, so there is no live value to compare against. That is a
gap in this surface, not in the stored board, and the page says which it is.

THE STATE IS THE ENGINE'S OWN SENTENCE. `stamp_is_current` returns a plain reason string "a UI
can show verbatim", and every one of its five not-current branches returns a non-empty one --
so `app.py`'s `reason or "stale"` fallback is UNREACHABLE. Verified by reading all five
returns, not assumed. This page places the reason and carries no fallback, because inventing
the word "stale" where a reason is contracted to exist would be `#187` in the one place the
contract already holds.

NO CANDIDATE TABLE ON THIS PAGE. `stored_candidate_rows` returns thirteen columns per
candidate, which is "every variable" on a page whose question is "which boards did I store,
and do they still hold" -- so it does not belong here, and the owner's standing rule is why.
It is on the per-record page at `/league/{id}/draft-history/{snapshot_id}`, which `#444b`
BUILT (`build_detail`, below).

THIS DOCSTRING SAID "NOT BUILT" UNTIL `#444b`, and before that it claimed the candidates were
"one click away" at that URL while nothing served it -- `#398`'s shape, a docstring naming
something that does not exist. Corrected twice in two items, which is the argument for
`build` still taking `detail_href` as a PARAMETER: the link renders only when a caller
supplies one, so the page cannot promise a door the server has not opened.

BOTH PAGES LIVE HERE, and that is deliberate (`#126`). `state_block`, `gap_block`,
`config_block`, `meta_line` and `surface_gap_note` have one home and two callers, so a board
cannot report one state in the list and another on its own page.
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
import draft_history_ui as dhu
import shared_reasons as SR  # `#453`: which reasons are true of a SET
import league_config


def _by_path(name, path):
    """Load a module BY PATH -- round5 and round7 both hold `build_landing.py` (`#397`)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


_R5_DASH = _by_path("r7h_build_dashboard", ROOT / "ui_explore" / "round5" / "build_dashboard.py")
absent, esc = _R5_DASH.absent, _R5_DASH.esc
reason_notes = _R5_DASH.reason_notes   # `#453`
LAND = _by_path("r7h_build_landing", HERE / "build_landing.py")

LOUD = ROOT / "ui_explore" / "history_fixture.json"
QUIET = ROOT / "ui_explore" / "history_none_fixture.json"
OUT = HERE / "history.html"
OUT_QUIET = HERE / "history_none.html"

TYPE_FLOOR_REM = 0.75

STILL_CURRENT = "Still current"

INTRO = ("Every board this league has stored, newest first. A board is recorded each time a "
         "debate runs on one.")


def assert_no_class_is_already_claimed(sheet: str):
    """`#381`: scoping a rule under `.hst` does not protect it from an unscoped shared rule
    that already claims the same class name."""
    import re
    # EVERY CLASS IN THE SELECTOR, not just the first. The version this was copied from reads
    # a leading-class pattern, so a compound selector was checked on its FIRST class only and
    # the modifier beside it was never checked at all. One of this room's modifiers shared a
    # name with a shared-sheet rule that sets `display:grid`, and it boxed every engine
    # verdict on the board page into a one-column grid. Found by looking at the rendered page
    # -- the gate written to prevent exactly this was green.
    #
    # MEASURED across all seven builders when the regex was tightened: only this file clashed,
    # on three modifiers. The six older rooms are clean under the stricter rule, so this
    # closes a hole without papering over anything that had already fallen through it.
    mine = set()
    for selector in re.findall(r"\.hst ([^{]+)\{", sheet):
        mine |= set(re.findall(r"\.([a-z0-9-]+)", selector))
    shared = set(re.findall(r"(?<!\.hst )\.([a-z0-9-]+)\s*\{", LAND.css()))
    clash = mine & shared
    assert not clash, f"these class names are already claimed by the shared sheet: {sorted(clash)}"


def assert_sheet_ships(page: str, sheet: str):
    """The page must carry its own rules, not merely define them (`#381`)."""
    probe = sheet.strip().splitlines()[0].strip()
    assert probe and probe in page, f"this room's stylesheet is not in the page: {probe!r}"


def state_block(row) -> str:
    """Whether this board still holds, in the ENGINE'S words (`#338`).

    `stamp_is_current` contracts that False always arrives with "a plain reason string a UI can
    show verbatim", and all five of its not-current returns honour it -- so there is no
    fallback here. `app.py` carried one (`reason or "stale"`) and it is unreachable; a page
    that invented the word "stale" would be answering by omission the one time the producer
    guarantees it does not have to.
    """
    if row.get("current"):
        return f'<p class="hstate isnow">{esc(STILL_CURRENT)}</p>'
    reason = row.get("reason")
    if not reason:
        # NOT a fallback sentence: the producer guarantees a reason here, so its absence is a
        # defect in the producer and this says that rather than papering it (`#187`).
        return ('<p class="hstate stale">' + absent(
            "this board reports as not current and the producer gave no reason, which the "
            "staleness contract says cannot happen -- so the contract has been broken") +
            '</p>')
    return f'<p class="hstate stale">{esc(reason)}</p>'


def gap_block(row) -> str:
    """The questions this comparison could not ask, each naming WHICH SIDE is why (`#444`).

    Two causes, kept apart deliberately. A record that predates a field cannot be asked
    whatever this server holds; a question this surface cannot pose might be answerable from a
    different one. Merging them into "unanswerable" is what let a server-side gap render as
    nothing at all.
    """
    # RECORD-SIDE ONLY. A surface-side gap has the same cause on every card -- this server
    # holds no live pool scope -- so repeating it under each board was four copies of one
    # sentence about the server, which is exactly the "every everything" the owner's standing
    # rule rejects. It is stated once, at the page level, by `surface_gap_note`. Found by
    # looking at the rendered page; the per-card version was correct and unreadable.
    gaps = [g for g in (row.get("stamp_gaps") or [])
            if g.get("side") == dhu.SIDE_RECORD]
    if not gaps:
        return ""
    items = "".join(
        '<li><span class="gq">' + esc(g.get("question") or "") + '</span>'
        '<span class="gside">' + esc(g.get("side") or "") + '</span>'
        '<span class="gwhy">' + esc(g.get("why") or "") + '</span></li>'
        for g in gaps)
    return ('<div class="hgaps"><p class="ghead">Could not be asked</p>'
            '<ul class="glist">' + items + '</ul></div>')


def surface_gap_note(rows) -> str:
    """The staleness questions THIS SERVER cannot ask, stated once for the whole page.

    A surface-side gap is a fact about the caller, not about any stored board, so it is the
    same sentence on every card. Collected across the rows rather than hardcoded here, because
    which questions a surface can ask is the producer's answer (`#338`) -- if the server ever
    gains a live pool scope, this paragraph disappears on its own.
    """
    questions = []
    for row in rows:
        for gap in row.get("stamp_gaps") or []:
            if gap.get("side") == dhu.SIDE_SURFACE and gap.get("question") not in questions:
                questions.append(gap.get("question"))
    if not questions:
        return ""
    listed = "; ".join(esc(str(q)) for q in questions)
    # THE SENTENCE AGREES WITH HOW MANY BOARDS IT COVERS, and the first version did not. It
    # was written for the list page -- "could not be asked of ANY BOARD", "not of the
    # RECORDS" -- and the detail page reuses this function for a single board, where both
    # read as describing something the page is not showing (`#399`). Derived from the rows
    # rather than passed as a flag, so a one-row list gets the same correction for free.
    one_board = len(rows) == 1
    scope = "this board" if one_board else "any board"
    subject = "this record" if one_board else "the records"
    theirs = "its" if one_board else "theirs"
    if len(questions) == 1:
        return ('<p class="hsurf"><b>One question could not be asked of ' + scope + ':</b> '
                + listed + '. That is a limit of this page, not of ' + subject +
                ' &mdash; it holds no live value to compare ' + theirs + ' against, so a '
                'board can read as still current without that having been checked.</p>')
    return ('<p class="hsurf"><b>Some questions could not be asked of ' + scope + ':</b> '
            + listed + '. Those are limits of this page, not of ' + subject +
            ' &mdash; it holds no live values to compare ' + theirs + ' against, so a '
            'board can read as still current without those having been checked.</p>')


def config_block(row) -> str:
    """Whether the league parsed cleanly when this board was priced (`#443`).

    Through `league_config.split_ambiguities`, the same producer `app.py`'s two surfaces use
    since `#443` collapsed them. All three states are distinguished: never asked, asked and
    clean, asked and answered.
    """
    split = league_config.split_ambiguities(row.get("config_ambiguities"))
    if not split.checked:
        return ('<p class="hcfg quiet">This board predates the configuration check, so whether '
                'its league parsed cleanly was never asked.</p>')
    if not split.loud and not split.quiet:
        return ""
    out = ""
    if split.loud:
        out += ('<p class="hcfg loud">Priced on a league configuration that did not parse '
                'cleanly, from defaults wherever it was silent: '
                + esc("; ".join(split.loud)) + '</p>')
    if split.quiet:
        out += ('<p class="hcfg quiet">' + esc("  ".join(split.quiet)) +
                ' &mdash; disclosed for completeness; it changed no number on this board.</p>')
    return out


def meta_line(row) -> str:
    """The three facts that identify a stored board, each absent-safe (`#187`)."""
    bits = []
    if row.get("candidate_count") is not None:
        bits.append(f'<span class="hm">{esc(str(row["candidate_count"]))} candidates</span>')
    if row.get("decision_regime"):
        bits.append(f'<span class="hm">{esc(str(row["decision_regime"]))}</span>')
    if row.get("round") is not None:
        bits.append(f'<span class="hm">round {esc(str(row["round"]))}</span>')
    return f'<p class="hmeta">{"".join(bits)}</p>' if bits else ""


def board_block(row, detail_href=None) -> str:
    label = row.get("pick_label")
    date = row.get("date")
    sid = row.get("snapshot_id")
    head = (esc(str(label)) if label else
            absent("this record carries no pick label, so which pick it was cannot be named"))
    when = (f'<span class="hdate">{esc(str(date))}</span>' if date else
            '<span class="hdate">' + absent("this record carries no date") + '</span>')
    # THE LINK IS A PARAMETER, not derived here (`#338`): only the server knows the league id,
    # the same reason `room_href` is passed in rather than built by a builder.
    more = (f'<a class="hmore" href="{esc(detail_href(sid))}">the candidates</a>'
            if detail_href and sid else "")
    return (f'<article class="hcard">'
            f'<p class="hpick">{head}{when}</p>'
            f'{state_block(row)}{meta_line(row)}{config_block(row)}{gap_block(row)}{more}'
            f'</article>')


def unreadable_note(history) -> str:
    """Damaged records COUNTED, never dropped silently.

    `list_snapshot_records` skips a file it cannot parse, so without this a corrupted history
    is indistinguishable from a shorter one -- `league_history`'s own docstring says as much,
    and this is the surface that says it out loud.
    """
    bad = history.get("unreadable_count") or 0
    if not bad:
        return ""
    stored = history.get("stored_count") or 0
    # TWO DIFFERENT SUBJECTS IN ONE SENTENCE, and the first version got it wrong by agreeing
    # both with the same number. "1 of 5 stored RECORD is on disk" -- the noun agrees with how
    # many are stored, the verb with how many could not be read. `#431` fixed "1 file are held
    # back" on a sibling surface and this function's comment CITED `#431` while making the
    # mirror-image mistake; it was found by reading the rendered page, not by the citation.
    #
    # (This comment used to spell those two roles in capitals, which `prose_names` read as a
    # quotation of a constant by that name in an unrelated probe -- the gate is right that an
    # all-caps word is a name here, so the roles are spelled out instead.)
    noun = "record" if stored == 1 else "records"
    verb = "is" if bad == 1 else "are"
    return (f'<p class="hbad">{bad} of {esc(str(stored))} stored {noun} {verb} on disk but '
            f'could not be read, and so {verb} not listed below. '
            f'A damaged file is skipped silently when the history is loaded, so it is counted '
            f'here rather than quietly shortening this list.</p>')


def no_boards(why) -> str:
    """`#187`: the absence carries the PRODUCER's reason, never one invented here."""
    return f'''
<section class="hnone">
  <p class="nhead">No stored boards</p>
  <p class="nwhy">{esc(why) if why else absent("the producer gave no reason, which is itself a defect")}</p>
</section>'''


#: Which of a candidate's measures belong together, and in what order. GROUPED RATHER THAN
#: TABULATED, because thirteen columns across is `#430`'s sideways scroll and the owner's rule
#: rejects it on any surface ("I dont need all the variables"). The grouping is a PRESENTATION
#: fact -- which measures a reader holds in mind at once -- so it lives here; WHICH measures
#: exist and in what order is `draft_history_ui.CANDIDATE_COLUMNS`, and the page checks itself
#: against that rather than restating it.
GROUPS = (
    ("What it costs", ("Acquisition value", "Universal value")),
    ("What this roster needs", ("Need", "Necessity", "necessity_label")),
    ("What waiting risks", ("Survival", "Forfeit", "Rival premium")),
    ("How sure", ("Confidence", "Injury")),
)

#: The identity columns, drawn as the card's headline rather than as measures.
IDENTITY = ("Player", "Pos", "Team")

WITHHELD_MEANS = ("A withheld figure EXISTS and is not trusted, which is not the same as one "
                  "that was never measured \u2014 those carry the absence mark instead.")


def assert_every_column_is_placed():
    """`#366` in the one direction a page can check about itself: every column the producer
    returns must be drawn somewhere, or a measure the record carries renders nowhere.

    Run at build time rather than asserted in prose, because `CANDIDATE_COLUMNS` has grown
    twice already (schema 4 added `injury_status`, schema 5 the config check) and a column
    added without a home here would simply vanish from the page.
    """
    placed = set(IDENTITY) | {c for _h, cols in GROUPS for c in cols}
    known = {h or f for f, h, _d in dhu.CANDIDATE_COLUMNS}
    missing = known - placed
    assert not missing, f"these stored columns are drawn nowhere on the board page: {sorted(missing)}"
    stray = placed - known
    assert not stray, f"these columns are drawn and the producer does not return them: {sorted(stray)}"


def measure(row, column, marks, classes="") -> str:
    """One measure, keeping the THREE states the producer distinguishes (`#187`).

    `presentable_text` has already decided between a value, the absence mark and "withheld",
    and the three mean different things: measured, never measured, and measured but not
    trusted. This marks the last two so they do not read as values, and invents nothing.
    """
    import pick_synthesis as ps
    value = row.get(column)
    if value is None or value == ps.ABSENT_FIGURE:
        why = "this board stored no value for " + str(column)
        return (f'<span class="mv noval {classes}">'
                + absent(why, marks.mark_for(why)) + '</span>')
    if value == ps.WITHHELD_CARD_TEXT:
        return f'<span class="mv withheld {classes}" title="{esc(WITHHELD_MEANS)}">{esc(value)}</span>'
    return f'<span class="mv {classes}">{esc(str(value))}</span>'


def candidate_card(row, index, marks) -> str:
    """One stored candidate, in the position the record put it in.

    THE ORDER IS THE RECORD'S and the index is shown, because that order IS the finding on
    this page: it is what was on the screen. `stored_candidate_rows` refuses to re-sort for
    the same reason, and a page that numbered them after re-sorting would undo that silently.
    """
    name = row.get("Player")
    head = (esc(str(name)) if name else
            absent("this stored candidate carries no name, so who it was cannot be recovered"))
    pos, team = row.get("Pos"), row.get("Team")
    tags = "".join(f'<span class="ctag">{esc(str(v))}</span>' for v in (pos, team) if v)
    groups = ""
    for label, columns in GROUPS:
        cells = "".join(
            f'<div class="mcell"><span class="mk">{esc(c)}</span>{measure(row, c, marks)}</div>'
            for c in columns if c != "necessity_label")
        # THE ENGINE'S OWN WORD FOR THE PICK sits with the need measures rather than as a
        # column heading of its own -- `CANDIDATE_COLUMNS` gives it an empty heading for
        # exactly that reason, and `#397` is why it is placed at all: where a page can show
        # the engine's verdict it should, rather than restate the owner's rule beside it.
        if "necessity_label" in columns:
            # THROUGH `measure`, LIKE EVERY OTHER CELL. The first version read the value
            # directly and escaped it, which looked right because `stored_candidate_rows`
            # turns None into the absence mark -- a TRUTHY string. So a candidate the engine
            # gave no verdict for printed a bare em dash with no reason attached, which is the
            # one thing `#187` forbids, in the cell most likely to be read as a judgement.
            cells += ('<div class="mcell wide"><span class="mk">the engine&rsquo;s word</span>'
                      + measure(row, "necessity_label", marks, classes="evword")
                      + '</div>')
        groups += f'<div class="mgroup"><p class="mh">{esc(label)}</p>{cells}</div>'
    return (f'<article class="ccard"><p class="bname"><span class="cidx">{index}</span>{head}'
            f'{tags}</p><div class="mgrid">{groups}</div></article>')


def no_board(why) -> str:
    """`#187`: a stale bookmark is an ordinary outcome, and it says which one."""
    return f'''
<section class="hnone">
  <p class="nhead">This board could not be opened</p>
  <p class="nwhy">{esc(why) if why else absent("the producer gave no reason, which is itself a defect")}</p>
  <p class="nback"><a href="..">back to Draft History</a></p>
</section>'''


def build_detail(fx, home=None, unbuilt=(), room_href=None, back_href="..") -> str:
    """ONE stored board's candidates (`#444b`).

    THE HEADER IS THE HISTORY ROOM'S, through the same four functions, so a board cannot say
    one thing in the list and another on its own page (`#126`). That is why this lives in this
    module rather than its own: `state_block`, `gap_block`, `config_block` and `meta_line` have
    one home and two callers.
    """
    board = fx.get("stored_board")
    why = fx.get("stored_board_why")
    if not board:
        body = no_board(why)
        head_bits, pick = "", None
    else:
        summary = board.get("summary") or {}
        pick = summary.get("pick_label")
        rows = board.get("rows") or []
        head_bits = (state_block(summary) + meta_line(summary) + config_block(summary)
                     + gap_block(summary) + surface_gap_note([summary]))
        # `#453`: THE REGION IS THE WHOLE CANDIDATE LIST. "This board stored no value for
        # Injury" was true of three candidates and printed three times; a column the record
        # did not keep is a fact about the RECORD, not about each player in it.
        body = (SR.two_pass(lambda marks:
                    "".join(candidate_card(r, i + 1, marks) for i, r in enumerate(rows))
                    + reason_notes(marks.notes)) if rows else
                '<p class="hnotice">This record stored no candidate rows, so there is nothing '
                'to show here. The board was recorded; its candidate list was empty.</p>')
    title = (esc(str(pick)) if pick else "Stored board")
    return f"""{LAND.head('Stored board', css())}
{LAND.topbar(None, None, home=bool(home), active='Draft History', home_href=home,
             unbuilt=unbuilt, room_href=room_href or LAND.room_fragment)}
<div class="hst">
  <div class="hhd"><h1>{title}</h1>
    <p>{esc(fx.get("league_name")) if fx.get("league_name") else absent("this capture carries a league CONFIG but no league name")}</p>
    <p><a class="hmore" href="{esc(back_href)}">all stored boards</a></p>
  </div>
  <p class="hnotice">{esc(dhu.STORED_BOARD_NOTICE)}</p>
  {head_bits}
  {body}
</div>
</body></html>"""


def css() -> str:
    return """
.hst{max-width:62rem;margin:0 auto;padding:0 22px 64px;position:relative;z-index:2}
.hst .hhd{display:flex;align-items:baseline;gap:14px;flex-wrap:wrap;margin:4px 0 10px}
.hst .hhd h1{margin:0;font:400 2.1rem/1 var(--display);color:var(--gold-b);letter-spacing:.02em}
.hst .hhd p{margin:0;font:400 .95rem/1.3 var(--sans);color:var(--muted)}
.hst .hintro{margin:0 0 6px;font:400 .95rem/1.55 var(--sans);color:var(--muted);max-width:46rem}
.hst .hnotice{margin:0 0 22px;font:400 .85rem/1.55 var(--sans);color:var(--dim);max-width:46rem}
.hst .hsurf{margin:0 0 20px;padding:12px 15px;border-left:3px solid var(--line-2);
  background:var(--surface-2);font:400 .85rem/1.55 var(--sans);color:var(--muted);max-width:46rem}
.hst .hsurf b{color:var(--ink);font-weight:600}
.hst .hbad{margin:0 0 20px;padding:12px 15px;border-left:3px solid var(--status-bad);
  background:var(--surface-2);font:400 .85rem/1.5 var(--sans);color:var(--ink);max-width:46rem}
.hst .hcard{margin:0 0 14px;padding:16px 18px;border:1px solid var(--line);border-radius:10px;
  background:var(--surface-2)}
.hst .hpick{margin:0 0 8px;display:flex;align-items:baseline;gap:12px;flex-wrap:wrap;
  font:600 1.15rem/1.2 var(--display);color:var(--ink);letter-spacing:.02em}
.hst .hdate{font:400 .8rem/1 var(--mono);color:var(--dim);letter-spacing:.02em}
.hst .hstate{margin:0 0 8px;font:400 .9rem/1.45 var(--sans)}
.hst .hstate.isnow{color:var(--status-ok)}
.hst .hstate.stale{color:var(--muted)}
.hst .hmeta{margin:0 0 8px;display:flex;gap:14px;flex-wrap:wrap}
.hst .hm{font:400 .78rem/1 var(--mono);color:var(--dim);letter-spacing:.02em}
.hst .hcfg{margin:0 0 8px;font:400 .85rem/1.5 var(--sans);max-width:44rem}
.hst .hcfg.loud{color:var(--ink);padding-left:11px;border-left:3px solid var(--status-bad)}
.hst .hcfg.quiet{color:var(--dim)}
.hst .hgaps{margin:0 0 8px;padding:10px 13px;border:1px dashed var(--line-2);border-radius:8px}
.hst .ghead{margin:0 0 6px;font:600 .78rem/1 var(--sans);color:var(--dim);
  letter-spacing:.07em;text-transform:uppercase}
.hst .glist{margin:0;padding:0;list-style:none;display:flex;flex-direction:column;gap:6px}
.hst .glist li{display:flex;flex-wrap:wrap;align-items:baseline;gap:8px}
.hst .gq{font:400 .85rem/1.4 var(--sans);color:var(--ink)}
.hst .gside{font:400 .75rem/1 var(--mono);color:var(--dim);padding:2px 7px;
  border:1px solid var(--line-2);border-radius:999px;letter-spacing:.02em}
.hst .gwhy{font:400 .8rem/1.4 var(--sans);color:var(--dim);flex:1 1 16rem;min-width:0}
.hst .hmore{display:inline-block;margin-top:4px;font:400 .85rem/1 var(--sans);
  color:var(--gold-b);text-decoration:none;border-bottom:1px solid var(--line-2);padding-bottom:2px}
.hst .hmore:hover{border-bottom-color:var(--gold-b)}
.hst .hnone{margin:18px 0 0;padding:20px 22px;border:1px solid var(--line);border-radius:10px;
  background:var(--surface-2);max-width:46rem}
.hst .nhead{margin:0 0 8px;font:400 1.3rem/1.2 var(--display);color:var(--gold-b)}
.hst .nwhy{margin:0;font:400 .92rem/1.55 var(--sans);color:var(--muted)}
.hst .nback{margin:12px 0 0;font:400 .88rem/1.4 var(--sans)}
.hst .nback a{color:var(--gold-b);text-decoration:none;border-bottom:1px solid var(--line-2)}
.hst .ccard{margin:0 0 14px;padding:16px 18px;border:1px solid var(--line);border-radius:10px;
  background:var(--surface-2)}
.hst .bname{margin:0 0 12px;display:flex;align-items:baseline;gap:10px;flex-wrap:wrap;
  font:600 1.1rem/1.2 var(--display);color:var(--ink);letter-spacing:.02em}
.hst .cidx{font:400 .78rem/1 var(--mono);color:var(--dim);min-width:1.6rem}
.hst .ctag{font:400 .75rem/1 var(--mono);color:var(--dim);padding:2px 7px;
  border:1px solid var(--line-2);border-radius:999px;letter-spacing:.02em}
.hst .mgrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(13rem,1fr));gap:14px}
.hst .mgroup{min-width:0}
.hst .mh{margin:0 0 7px;font:600 .75rem/1 var(--sans);color:var(--dim);
  letter-spacing:.07em;text-transform:uppercase}
.hst .mcell{display:flex;align-items:baseline;justify-content:space-between;gap:10px;
  padding:3px 0;border-bottom:1px solid var(--line-2);min-width:0}
.hst .mcell.wide{border-bottom:none;padding-top:9px;flex-direction:column;align-items:flex-start;gap:3px}
.hst .mcell.wide .mv{text-align:left;white-space:normal}
.hst .mk{font:400 .8rem/1.35 var(--sans);color:var(--muted);min-width:0;overflow-wrap:anywhere}
.hst .mv{font:400 .88rem/1.35 var(--mono);color:var(--ink);text-align:right;
  font-variant-numeric:tabular-nums;white-space:nowrap}
.hst .mv.withheld{color:var(--status-bad);font-style:italic;cursor:help;white-space:normal}
.hst .mv.noval{color:var(--dim)}
.hst .mv.evword{font:400 .85rem/1.35 var(--sans);color:var(--gold-b);white-space:normal;
  text-align:right}
@media (max-width:640px){
  .hst{padding:0 16px 48px}
  .hst .glist li{flex-direction:column;gap:3px}
  .hst .mgrid{grid-template-columns:1fr}
}
"""


def build(fx, home=None, unbuilt=(), room_href=None, detail_href=None) -> str:
    history = fx.get("draft_history")
    why = fx.get("draft_history_why")
    rows = (history or {}).get("rows") or []
    body = ("".join(board_block(r, detail_href) for r in rows) if rows
            else no_boards(why if history is None else
                           "no board has been stored for this league yet. One is recorded each "
                           "time a debate runs on a board."))
    note = unreadable_note(history) if history else ""
    surface = surface_gap_note(rows)
    count = f"{len(rows)} stored" if rows else ""
    return f"""{LAND.head('Draft History', css())}
{LAND.topbar(None, None, home=bool(home), active='Draft History', home_href=home,
             unbuilt=unbuilt, room_href=room_href or LAND.room_fragment)}
<div class="hst">
  <div class="hhd"><h1>Draft History</h1>
    <p>{esc(fx.get("league_name")) if fx.get("league_name") else absent("this capture carries a league CONFIG but no league name")}</p>
    {f'<p>{esc(count)}</p>' if count else ''}
  </div>
  <p class="hintro">{esc(INTRO)}</p>
  <p class="hnotice">{esc(dhu.STORED_BOARD_NOTICE)}</p>
  {note}
  {surface}
  {body}
</div>
</body></html>"""


DETAIL = ROOT / "ui_explore" / "board_fixture.json"
DETAIL_NONE = ROOT / "ui_explore" / "board_gone_fixture.json"
OUT_DETAIL = HERE / "board.html"
OUT_DETAIL_NONE = HERE / "board_gone.html"


def main(argv=None):
    assert_every_column_is_placed()
    assert_no_class_is_already_claimed(css())
    LAND.assert_type_floor(css())
    LAND.assert_vars_resolve(ds.root_css_block(), LAND.font_vars(),
                             ds.position_pill_css_block(), LAND.css(), css())
    for path, fixture, fn in ((OUT, LOUD, build), (OUT_QUIET, QUIET, build),
                              (OUT_DETAIL, DETAIL, build_detail),
                              (OUT_DETAIL_NONE, DETAIL_NONE, build_detail)):
        page = fn(json.loads(fixture.read_text()))
        assert_sheet_ships(page, css())
        path.write_text(page)
        print(f"{path}  {len(page):,} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
