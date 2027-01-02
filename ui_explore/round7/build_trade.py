#!/usr/bin/env python3
"""THE EIGHTH ROOM -- THE TRADE CALCULATOR: what each side of a trade is worth, and what the
difference between them is a difference OF.

`#497`, and the first room that takes INPUT. The other seven answer a question the snapshot
already contains; this one answers a question the owner asks, so the trade travels in the query
string and the page is a GET. That is not a detail: a price is a READ, `server.WRITES` stays
honest about what writes, reloading cannot resubmit anything, and the URL of a priced trade can
be sent to somebody.

WHAT THIS ROOM REFUSES TO DO, which is as much of the design as what it does --

- **no verdict.** `trade_pricing.verdict` returns one of four BAND NAMES and the page says what
  the band means. "Material" is a measurement of a gap, not advice about whether to take it, and
  the owner's standing rule is explicit that "not taking the engine's #1 isn't inherently
  wrong". A trade calculator is the surface where that is easiest to forget.
- **no page-level unit note.** `#455` lifted one caveat to cover a whole page, and that is
  correct when every figure on it comes from one scale. Here they do not: MEASURED at `#497`,
  the chart and the Dynasty Rankings fallback both top at 100 with medians 1.3 apart, yet
  disagree per player by up to 47 points. So the source rides on every ROW and the blanket
  sentence that would have been false is not written.
- **no roster browser.** `app.py` has one, and building a second here would be a second
  implementation of which assets a seat holds. The held picks a roster owns are already on the
  Roster room; this room prices what it is given.
- **no arithmetic of its own.** Every number, every total, every band and every reason comes
  off `fx["trade"]`, which `live_source.trade_from` assembles out of `trade_pricing` (`#338`).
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
import shared_reasons as SR
import trade_fit as tf
import trade_pricing as tp


def _by_path(name, path):
    """Load a module BY PATH -- round5 and round7 both hold `build_landing.py` (`#397`)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


_R5_DASH = _by_path("r7t_build_dashboard", ROOT / "ui_explore" / "round5" / "build_dashboard.py")
absent, esc, typeset = _R5_DASH.absent, _R5_DASH.esc, _R5_DASH.typeset
reason_notes = _R5_DASH.reason_notes   # `#453`: the set's reason, typeset once
LAND = _by_path("r7t_build_landing", HERE / "build_landing.py")

TYPE_FLOOR_REM = 0.75

#: What the boxes teach by example. `pick_label` rather than a literal, because `pick_value`
#: matches EXACTLY and a placeholder that taught a spelling the chart does not file picks under
#: would be the page inviting a silent miss (`#126`).
PLACEHOLDER = "One player or pick per line, e.g.\nJa'Marr Chase\n" + tp.pick_label(2027, 1)

#: The concession, in this room's terms. `trade_pricing` owns the half both surfaces share and
#: stops before the remedy; `app.py` points at The Prytaneum, which this room has not got, so it
#: points at the reader instead.
CANNOT_SEE = tp.WHAT_THIS_CANNOT_SEE + " your own read of these two rosters is for."

#: `#498`. What each fit verdict MEANS, in the room's words rather than the producer's name.
#: Stated here and not in `trade_fit` for the reason `#338` draws the line on: which of the
#: four a trade falls in is a derivation, what to call it is typography. A band with no
#: sentence would render as a bare category word, which is `#438`'s defect.
FIT_MEANS = {
    tf.FAVORABLE: "this leaves your rooms stronger than it found them",
    tf.UNFAVORABLE: "this thins a room you are already relying on",
    tf.NEUTRAL: "no room this trade touches changes rung",
}

#: `#498`: THE TWO READS ARE NOT TWO HALVES OF ONE ANSWER, and this is the sentence that stops
#: a reader averaging them. `trade_fit.overall_synthesis` says it per trade; this says it for
#: the page, because the shape is true whether or not a given trade has both reads.
TWO_READS = (
    "Price and roster fit are asked separately and neither outranks the other. A trade can be "
    "worth more than it costs you and still leave you unable to start a lineup; it can cost "
    "you value and fix the room that decides your season."
)

#: `#497`, and the owner's standing rule applied to a number that looks like a ruling. The
#: Matchup room says the same thing about a lineup ("taking none of them is also valid -- the
#: cost is what it costs, not a verdict"); this is that sentence about a trade.
A_GAP_IS_NOT_A_VERDICT = (
    "A gap is a measurement, not advice. Taking a trade this prices against you can be exactly "
    "right \u2014 for a roster that needs the position, for a window that closes this year, for "
    "a manager who will not trade with you twice. What the gap tells you is the size of what "
    "you are choosing, not whether to choose it."
)

WHERE_A_TRADE_IS_RECORDED = (
    "This room prices a trade and records nothing. Once a deal is real, log it in the Decision "
    "Log in app.py so there is something to check back against when it has played out."
)


def assert_no_class_is_already_claimed(sheet: str):
    """`#381`: scoping under `.trd` does not stop an UNSCOPED shared rule applying here."""
    import re
    mine = set(re.findall(r"\.([A-Za-z][\w-]*)", re.sub(r"/\*.*?\*/", "", sheet, flags=re.S)))
    shared = re.sub(r"/\*.*?\*/", "",
                    LAND.css() + ds.position_pill_css_block() + ds.root_css_block(), flags=re.S)
    clash = sorted((mine - {"trd"}) & set(re.findall(r"\.([A-Za-z][\w-]*)", shared)))
    if clash:
        raise SystemExit(f"{len(clash)} class name(s) this page styles are ALREADY styled by "
                         f"the shared stylesheet: {clash}. Rename them.")


def assert_sheet_ships(page: str, sheet: str):
    """`#381`: a gate on a stylesheet the page does not contain is not a gate."""
    anchors = [l.split("{", 1)[0].strip() for l in sheet.splitlines()
               if l.startswith(".trd") and "{" in l]
    if len(anchors) < 8:
        raise SystemExit(f"only {len(anchors)} `.trd` rules; this gate points at nothing")
    missing = [a for a in anchors if a not in page]
    if missing:
        raise SystemExit(f"{len(missing)} of {len(anchors)} rules are not in the built page -- "
                         f"the stylesheet was gated but never shipped: {missing[:4]}")


def assert_every_band_can_be_said(_=None):
    """Every band `trade_pricing.verdict` can return has a sentence on this page.

    `#438`'s shape: a band the page has no wording for would render as the name alone, which
    reads as a category rather than as a meaning. Asked of the PRODUCER's own table, so adding
    a fifth band fails the build here rather than shipping one bare word.
    """
    missing = [b for _bound, b in tp.BANDS if b not in tp.BAND_MEANS]
    if missing:
        raise SystemExit(f"{missing} can come back from verdict() and has no meaning to place")


def price(value) -> str:
    """One figure, with no currency stamp on it -- see the module docstring."""
    return f'<span class="tnum">{esc(f"{value:.0f}")}</span>'


#: The reason a line has no price and the producer said nothing about why. It is a DEFECT
#: report, not a state the ladder can produce -- every branch of `price_line` that withholds a
#: value sets a `why` -- so it is written once and a test asserts no committed fixture reaches it.
NO_REASON_GIVEN = ("this line has no price and the producer gave no reason for that, which is "
                   "itself a defect")


def line_row(row: dict, marks) -> str:
    """One line of one side: what it matched, what it is worth, and which source said so.

    FOUR STATES AND THEY ARE NOT THE SAME (`#187`, `#479`). A priced row carries a number and a
    source. A CONSIDERATION is a real part of a real trade that this ladder does not price. An
    AMBIGUOUS line matched something the matcher would not stand behind. An UNMATCHED line found
    nothing. Each carries the producer's own reason and none of them renders as a blank or a 0.

    THE REASON GOES THROUGH `shared_reasons` (`#453`), because two lines that failed to match
    failed for ONE reason and printing it twice asserts two independent findings. Rendered
    before this went through the planner, `trade_unpriced.html` carried the same 106-character
    sentence in two adjacent rows -- the defect `#453` exists to remove, on its first page.
    """
    label = row.get("label") or ""
    pos = row.get("position")
    tag = f'<span class="tpos">{esc(pos)}</span>' if pos else ""
    if row.get("value") is not None:
        src = row.get("source") or ""
        body = (f'{price(row["value"])}'
                f'<span class="tsrc">{esc(src)}</span>')
        cls = "tr1"
    else:
        why = row.get("why") or NO_REASON_GIVEN
        body = absent(why, marks.mark_for(why))
        cls = "tr1 tno"
    return (f'<li class="{cls}"><span class="tlab">{esc(label)}{tag}</span>'
            f'<span class="tval">{body}</span></li>')


def side_block(title: str, rows, total, total_why: str, marks) -> str:
    """One side of the trade: its lines, then its total or the reason it has none.

    THE TOTAL'S ABSENCE GOES THROUGH THE PLANNER TOO. With neither side priced both totals
    carry the same sentence, and that is two copies of one finding exactly as the rows are.
    """
    if not rows:
        inner = f'<p class="twhy">{typeset(tp.WHY_NOTHING_ASKED)}</p>'
    else:
        inner = '<ul class="tlines">' + "".join(line_row(r, marks) for r in rows) + "</ul>"
    if total is not None:
        foot = (f'<p class="ttot"><span class="tlk">Total</span>{price(total)}</p>')
    else:
        why = total_why or "no reason was given for the missing total, which is itself a defect"
        foot = ('<p class="ttot"><span class="tlk">Total</span>'
                + absent(why, marks.mark_for(why)) + "</p>")
    return (f'<section class="tside"><p class="thd2">{esc(title)}</p>{inner}{foot}</section>')


def balance_block(trade: dict) -> str:
    """The difference, what it is a difference OF, and what that size is called.

    THE PERCENTAGE NAMES ITS DENOMINATOR. `balance`'s `pct` is a share of the LARGER side, and a
    percentage whose base is unstated is the kind of figure a reader supplies their own base for.
    """
    bal = trade.get("balance") or {}
    delta, pct, of = bal.get("delta"), bal.get("pct"), bal.get("of")
    band, means = trade.get("band"), trade.get("band_means")
    if delta is None or pct is None or band is None:
        why = trade.get("band_why") or bal.get("why") or ""
        return ('<section class="tbal"><p class="thd2">Balance</p><p class="twhy">'
                + (typeset(why) if why else absent(
                    "there is no balance and no reason on file for that, which is itself a "
                    "defect")) + "</p></section>")
    toward = "toward you" if bal.get("favorable") else "away from you"
    return f"""<section class="tbal">
  <p class="thd2">Balance</p>
  <p class="tbig">{price(abs(delta))}<span class="tdir">{esc(toward)}</span></p>
  <p class="tpct">{esc(f"{pct:.0f}%")} of the larger side ({price(of)})</p>
  <p class="tband"><span class="tbn">{esc(band)}</span>{esc(means)}</p>
</section>"""


def fit_row(read: dict) -> str:
    """One position room, before and after.

    THE ARROW ONLY WHERE THE LABEL MOVED. A room whose rung did not change still prints, with
    its headcount, because the reader asked about this position and "nothing changed" is a
    measurement -- but drawing an arrow between two identical words would make a non-event look
    like one. An UNRATEABLE room prints its reason instead of a second label (`#438`): a label
    and an absence must not share a rendering.
    """
    counts = f"{read['before_count']} to {read['after_count']}"
    if not read["rateable"]:
        # THE ABSENCE SITS WHERE THE LABEL WOULD, not after an empty one. Rendered with the
        # label slot left blank, this row read as a position with a missing first column --
        # which is a page showing a gap where it has a reason (`#187`).
        state = absent(read["why"])
    else:
        moved = read["after_label"] != read["before_label"]
        state = esc(read["before_label"] or "") + (
            f'<span class="tarr">&rarr;</span>{esc(read["after_label"] or "")}' if moved else "")
    return (f'<li class="tfr{"" if read["rateable"] else " tfx"}">'
            f'<span class="tlab">{esc(read["position"])}</span>'
            f'<span class="tfv">{state}'
            f'<span class="tfc">{esc(counts)}</span></span></li>')


def fit_block(fx) -> str:
    """`#498`. What this trade does to the rooms it touches.

    THE ROOMS ARE NAMED EVEN WHEN NOTHING MOVED RUNG, because "no change" is a measurement and
    the reader asked about these positions. A panel that showed only the rooms that shifted
    would make a neutral trade look unexamined.

    AN UNRATEABLE ROOM IS LISTED AND EXCLUDED, never quietly folded into a neutral: `#438`'s
    rule, and `app.py` records what the other way cost -- an unmatched label fell to a default
    and every empty position room was reclassified as a measured, mid-league Average.
    """
    fit = fx.get("trade_fit")
    if not fit:
        why = fx.get("trade_fit_why") or ""
        return ('<section class="tbal tfit"><p class="thd2">Roster fit</p><p class="twhy">'
                + (typeset(why) if why else absent(
                    "there is no roster-fit read and no reason on file for that, which is "
                    "itself a defect")) + "</p></section>")
    rows = "".join(fit_row(r) for r in fit["positions"])
    verdict = fit["verdict"]
    if verdict:
        head = (f'<p class="tband"><span class="tbn">{esc(verdict)}</span>'
                f'{esc(FIT_MEANS[verdict])}</p>')
    else:
        head = f'<p class="twhy">{typeset(fit["why"])}</p>'
    return f"""<section class="tbal tfit">
  <p class="thd2">Roster fit</p>
  {head}
  <ul class="tlines tfl2">{rows}</ul>
</section>"""


def synthesis_block(fx) -> str:
    """What the two reads say about each other, when both of them said something.

    `trade_fit.overall_synthesis` DESCRIBES A RELATIONSHIP and never averages: a real
    disagreement reads "depends on your objective", not "here is the real answer". It returns
    None when either side had nothing to say, and this renders nothing then rather than a
    sentence about silence -- the two panels above have already each said why (`#399`).
    """
    trade, fit = fx.get("trade") or {}, fx.get("trade_fit") or {}
    name, sentence = tf.synthesis(tf.raw_verdict(trade.get("balance") or {}),
                                  fit.get("verdict"))
    if name is None:
        return ""
    # THE EMPHASIS IS THIS PAGE'S, NOT THE PRODUCER'S (`#338`, `#400`). `app.py` puts an
    # emoji in front of the diverging sentence; on this ground one blue glyph beside eight
    # gold ones reads as a different system, so the disagreement is marked by weight and a
    # rule instead. `synthesis` hands back the NAME precisely so a surface can do that.
    cls = "tsyn tsyn-diverge" if name == tf.DIVERGE else "tsyn"
    return f'<p class="{cls}">{esc(sentence)}</p>' 


def ages_block(trade: dict) -> str:
    """WHEN the prices on this page were measured (`#413`, `#414`).

    Only the sources a trade prices WITH, which is `trade_pricing.FRESHNESS_LABELS`' job to say
    -- the whole manifest beside a balance is the "everything on the screen" the owner's rule
    rejects.
    """
    ages = trade.get("source_ages")
    if not ages:
        return ('<p class="tage">'
                + absent(trade.get("source_ages_why") or "the age of these prices is unstated "
                                                         "and no reason was given")
                + "</p>")
    parts = []
    for row in ages:
        if row.get("as_of"):
            days = row.get("days")
            old = f", {days}d old" if isinstance(days, int) else ""
            parts.append(f'<span class="tasrc">{esc(row["source"])}</span>'
                         f'{esc(row["as_of"])}{esc(old)}')
        else:
            parts.append(f'<span class="tasrc">{esc(row.get("source") or "")}</span>'
                         + absent(row.get("why") or ""))
    return '<p class="tage">Priced off ' + " &middot; ".join(parts) + "</p>"


def form(fx) -> str:
    """The two boxes. A GET, because pricing a trade writes nothing.

    NO LEAGUE ID, NO FORM (`#365`, and `#492`'s pattern). A committed page is a standalone file
    with no server behind it, so it states what the control would be for rather than offering a
    door it has not got.
    """
    lid = fx.get("league_id")
    trade = fx.get("trade") or {}
    if not lid:
        # NOT AN `absent()` (`#187` is about a missing VALUE). What is missing here is a
        # CONTROL, and a dash with its reason behind a reveal renders as "PRICE A TRADE --",
        # which is what the first build of this page actually showed. The sentence is the
        # content of this section on a committed page, so it is prose.
        return ('<section class="tform"><p class="thd2">Price a trade</p>'
                '<p class="twhy">On the served page this is two boxes and a button: the assets '
                'on each side, one per line. This file is a standalone mockup with no server '
                'behind it, so there is nothing for a form to submit to and none is drawn '
                '\u2014 the trade below was priced when the page was built.</p></section>')
    send = trade.get("asked_send") or ""
    recv = trade.get("asked_receive") or ""
    return f"""<section class="tform">
  <p class="thd2">Price a trade</p>
  <form class="tfm" method="get" action="/league/{esc(str(lid))}/trade-calculator">
    <label class="tfl">You send
      <textarea name="send" rows="5" placeholder="{esc(PLACEHOLDER)}">{esc(send)}</textarea>
    </label>
    <label class="tfl">You receive
      <textarea name="receive" rows="5" placeholder="{esc(PLACEHOLDER)}">{esc(recv)}</textarea>
    </label>
    <button type="submit">Price it</button>
  </form>
</section>"""


def css() -> str:
    """Trade-room-only rules, EVERY ONE scoped under `.trd`, with names the shared sheet does
    not already claim (`#381` -- scoping alone does not protect against an unscoped rule)."""
    return """
.trd{max-width:62rem;margin:0 auto;padding:0 22px 64px;position:relative;z-index:2}
.trd .thd{display:flex;align-items:baseline;gap:14px;flex-wrap:wrap;margin:4px 0 6px}
.trd .thd h1{font:400 1.75rem/1.15 var(--display);color:var(--gold-b);margin:0;
  letter-spacing:.04em}
.trd .thd p{margin:0;color:var(--muted);font-size:.86rem}
.trd .tintro{margin:0 0 18px;color:var(--muted);font-size:.86rem;max-width:52rem}
.trd .tage{margin:0 0 20px;color:var(--dim);font-size:.8rem;max-width:52rem}
.trd .tasrc{font:400 .75rem/1 var(--display);letter-spacing:.1em;text-transform:uppercase;
  color:var(--muted);margin-right:7px}
.trd .tform{border:1px solid var(--line);border-radius:8px;background:var(--surface-2);
  padding:14px 16px 16px;margin:0 0 22px}
.trd .thd2{margin:0 0 10px;font:400 .78rem/1 var(--display);letter-spacing:.12em;
  text-transform:uppercase;color:var(--dim)}
.trd .tfm{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:14px 16px;
  align-items:end}
.trd .tfl{display:flex;flex-direction:column;gap:5px;color:var(--muted);font-size:.84rem}
.trd .tfl textarea{font:400 .88rem/1.45 var(--mono);color:var(--ink);
  background:var(--surface);border:1px solid var(--line-2);border-radius:6px;padding:8px 10px;
  resize:vertical;min-height:5.6rem}
.trd .tfm button{grid-column:1/-1;justify-self:start;font:400 .82rem/1 var(--display);
  letter-spacing:.1em;text-transform:uppercase;color:var(--ink);background:var(--surface);
  border:1px solid var(--gold-b);border-radius:6px;padding:9px 20px;cursor:pointer}
.trd .tsides{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:16px;
  margin:0 0 18px;align-items:start}
.trd .tside{border:1px solid var(--line);border-radius:8px;background:var(--surface-2);
  padding:14px 16px}
.trd .tlines{list-style:none;margin:0;padding:0}
.trd .tr1{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:3px 14px;
  align-items:baseline;padding:7px 0;border-bottom:1px solid var(--line-2)}
.trd .tlab{color:var(--ink);font-size:.92rem;overflow-wrap:anywhere}
.trd .tpos{font:400 .75rem/1 var(--display);letter-spacing:.1em;color:var(--dim);
  margin-left:8px}
.trd .tval{text-align:right;overflow-wrap:anywhere}
.trd .tnum{font:400 1.02rem/1.1 var(--mono);color:var(--gold-b)}
.trd .tsrc{display:block;font:400 .75rem/1.3 var(--display);letter-spacing:.08em;
  text-transform:uppercase;color:var(--dim)}
.trd .twhy{margin:0;color:var(--muted);font-size:.84rem;max-width:44rem}
.trd .ttot{display:flex;align-items:baseline;gap:12px;margin:12px 0 0;padding:10px 0 0;
  border-top:1px solid var(--line);flex-wrap:wrap}
.trd .tlk{font:400 .76rem/1 var(--display);letter-spacing:.12em;text-transform:uppercase;
  color:var(--dim)}
.trd .tbal{border:1px solid var(--line);border-radius:8px;background:var(--surface-2);
  padding:14px 16px;margin:0 0 18px}
.trd .tbig{margin:0;display:flex;align-items:baseline;gap:10px;flex-wrap:wrap}
.trd .tbig .tnum{font-size:1.9rem}
.trd .tdir{color:var(--muted);font-size:.88rem}
.trd .tpct{margin:6px 0 0;color:var(--muted);font-size:.86rem}
.trd .tband{margin:10px 0 0;display:flex;align-items:baseline;gap:10px;flex-wrap:wrap;
  color:var(--ink);font-size:.9rem}
.trd .tbn{font:400 .76rem/1 var(--display);letter-spacing:.14em;text-transform:uppercase;
  color:var(--gold-b);border:1px solid var(--line-2);border-radius:4px;padding:4px 8px}
.trd .tsay{margin:0 0 14px;color:var(--ink);font-size:.88rem;max-width:50rem;
  border-left:2px solid var(--gold-b);padding-left:14px}
.trd .tfoot{margin:22px 0 0;color:var(--dim);font-size:.82rem;max-width:50rem}
.trd .tfoot+.tfoot{margin-top:9px}
.trd .tpair{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:16px;
  align-items:start;margin:0 0 18px}
.trd .tpair .tbal{margin:0}
.trd .tfl2{margin:10px 0 0}
.trd .tfr{display:grid;grid-template-columns:4.5rem minmax(0,1fr);gap:3px 12px;
  align-items:baseline;padding:6px 0;border-bottom:1px solid var(--line-2)}
.trd .tfv{color:var(--ink);font-size:.88rem;overflow-wrap:anywhere}
.trd .tarr{color:var(--dim);margin:0 7px}
.trd .tfc{display:block;font:400 .76rem/1.3 var(--mono);color:var(--dim)}
.trd .tfx .tlab{color:var(--dim)}
.trd .tsyn{margin:0 0 12px;color:var(--ink);font-size:.95rem;max-width:50rem}
.trd .tsyn-diverge{border-left:2px solid var(--gold-b);padding-left:14px;
  color:var(--gold-b)}
.trd .tnote2{margin:0 0 14px;color:var(--muted);font-size:.84rem;max-width:50rem}
@media (max-width:760px){.trd .tsides,.trd .tfm,.trd .tpair{grid-template-columns:minmax(0,1fr)}}
"""


def build(fx, home=None, unbuilt=(), room_href=None) -> str:
    trade = fx.get("trade")
    why = fx.get("trade_why")
    if trade:
        # `adjacent=False` (`#453`): the notes sit BELOW a two-column grid, so a reader cannot
        # tell which dashes they cover without a marker. That is a fact about this layout,
        # which `shared_reasons` cannot see and this page can.
        sides = (SR.two_pass(lambda marks:
                 '<div class="tsides">'
                 + side_block("You send", trade.get("send"), trade.get("send_total"),
                              trade.get("send_total_why") or "", marks)
                 + side_block("You receive", trade.get("receive"), trade.get("receive_total"),
                              trade.get("receive_total_why") or "", marks)
                 + "</div>" + reason_notes(marks.notes),
                 adjacent=False)
                 + '<div class="tpair">' + balance_block(trade) + fit_block(fx) + '</div>'
                 + synthesis_block(fx)
                 + f'<p class="tnote2">{typeset(TWO_READS)}</p>'
                 + f'<p class="tsay">{typeset(A_GAP_IS_NOT_A_VERDICT)}</p>')
        ages = ages_block(trade)
        # THE FALLBACK NOTE ONLY WHERE A FALLBACK WAS USED (`#399`): a sentence explaining a
        # source no row on this page came from is a reason attached to nothing.
        used = {r.get("source") for r in (trade.get("send") or []) + (trade.get("receive") or [])}
        fallback = (f'<p class="tfoot">{typeset(tp.WHAT_A_FALLBACK_PRICE_IS)}</p>'
                    if tp.SOURCE_RANKINGS in used else "")
    else:
        sides = (f'<section class="tbal"><p class="thd2">Nothing priced yet</p>'
                 f'<p class="twhy">{typeset(why) if why else absent("the producer gave no reason, which is itself a defect")}</p>'
                 f"</section>")
        ages, fallback = "", ""
    return f"""{LAND.head('Trade Calculator', css())}
{LAND.topbar(None, None, home=bool(home), active='Trade Calculator', home_href=home,
             unbuilt=unbuilt, room_href=room_href or LAND.room_fragment)}
<div class="trd">
  <div class="thd"><h1>Trade Calculator</h1>
    <p>{esc(fx.get("league_name")) if fx.get("league_name") else absent("this capture carries a league CONFIG but no league name")}</p>
  </div>
  <p class="tintro">{typeset(CANNOT_SEE)}</p>
  {ages}
  {form(fx)}
  {sides}
  {fallback}
  <p class="tfoot">{esc(WHERE_A_TRADE_IS_RECORDED)}</p>
</div>
</body></html>"""


def pages() -> dict:
    """WHICH COMMITTED PAGES THIS BUILDER MAKES -- the one home (`#492`).

    `main()` and the rebuild gate both read this. A gate that built the pages its own way
    diverged from `main()` the first time an argument changed, which is how `#492` found a
    gate checking something the builder does not produce.
    """
    return {
        HERE / "trade.html": (ROOT / "ui_explore" / "trade_fixture.json", {}),
        HERE / "trade_none.html": (ROOT / "ui_explore" / "trade_none_fixture.json", {}),
        HERE / "trade_unpriced.html": (ROOT / "ui_explore" / "trade_unpriced_fixture.json", {}),
    }


def main(argv=None):
    assert_no_class_is_already_claimed(css())
    assert_every_band_can_be_said()
    LAND.assert_type_floor(css())
    LAND.assert_vars_resolve(ds.root_css_block(), LAND.font_vars(),
                             ds.position_pill_css_block(), LAND.css(), css())
    for path, (fixture, kwargs) in pages().items():
        page = build(json.loads(fixture.read_text()), **kwargs)
        assert_sheet_ships(page, css())
        path.write_text(page)
        print(f"{path}  {len(page):,} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
