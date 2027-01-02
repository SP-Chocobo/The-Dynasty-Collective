"""WHAT A TRADE DOES TO YOUR ROSTER -- the second of the Trade Calculator's two reads.

`#498`. `#496` lifted what a trade is WORTH; this is the half that asks what it leaves you
holding, and the two are deliberately independent. A trade can be favorable on price and thin
your only startable room; a trade can cost you value and fix the hole that loses you weeks.
Neither is subordinate to the other and `overall_synthesis` at the foot of this module is the
one place that says so -- it describes the RELATIONSHIP between two already-decided verdicts
and never averages them into a single "real" answer.

THE DECISIONS THIS MODULE OWNS, each of which was inside `app.py`'s render path:

  * WHICH POSITIONS A TRADE TOUCHES. Only a priced player row carries a position; picks carry
    none, and a consideration carries none. So the set is derived rather than asked for.
  * THE HYPOTHETICAL ROOM. Count, value and `valued_count` after the assets move -- three
    numbers, and `valued_count` is the one that is easy to drop, because it is the SCOPE of
    `value` rather than a copy of `count` (`#190`).
  * THE RANK ORDER of `depth_ratings`' four labels, which is what makes "better" and "worse"
    comparable at all.
  * THAT AN UNMEASURABLE POSITION IS EXCLUDED, NEVER DEFAULTED. This is the load-bearing one
    and `app.py` records what the other way cost: `_DEPTH_RANK.get(label, 2)` turned "there is
    no league-wide data to compare this room against" into a measured, mid-league "Average"
    and fed the difference straight into the score -- while the detail line two statements
    below rendered the same quantity honestly as "unknown". One screen, one quantity, two
    answers.
  * THE VERDICT: favorable, unfavorable, neutral, or none with a reason.

WHAT IT DOES NOT OWN. `depth_ratings` decides what a room's label IS; `depth_chart` builds the
league-wide table; `live_source.depth_key` spells whose roster it is. This module compares.
"""
from __future__ import annotations

from typing import Optional

import depth_ratings

#: THE FOUR LABELS IN ORDER, and the only reason an order exists: without one, "your RB room
#: got better" is not a statement anything can check. The labels are `depth_ratings`' own
#: strings rather than copies -- a rename there moves this map with it, and a hand-copied
#: spelling would fall out of the lookup and land in the absent branch below, which is the
#: defect this module was extracted to stop happening silently.
DEPTH_RANK = {
    depth_ratings.NO_PLAYERS_LABEL: 0,
    depth_ratings.WEAK: 1,
    depth_ratings.AVERAGE: 2,
    depth_ratings.STRONG: 3,
}

FAVORABLE = "favorable"
UNFAVORABLE = "unfavorable"
NEUTRAL = "neutral"

#: Why there is no roster-fit read at all. Four causes, and they are four different facts: a
#: reader told "not computable" without which one cannot tell a missing roster from a league
#: with no peers to compare against (`#187`, `#479`).
WHY_NO_TEAM = (
    "this read compares your rooms against the rest of the league and there is no roster on "
    "file to call yours, so there is nothing to compare"
)
WHY_NO_DEPTH_CHART = (
    "no depth chart could be built for this league, so there are no peer rooms to rate any "
    "position against"
)
WHY_NO_POSITIONS = (
    "nothing in this trade carries a position. Picks and considerations change what you hold "
    "without changing a position room, so there is no depth to compare before and after"
)
WHY_NOTHING_MEASURABLE = (
    "every position this trade touches came back unrateable \u2014 there is no league-wide "
    "depth data at those positions to compare your rooms against, so there is no roster-fit "
    "read, which is different from a neutral one"
)

#: Why one position is left out of the comparison while others count.
WHY_POSITION_UNRATEABLE = (
    "depth here cannot be measured against the rest of the league, so this room is left out of "
    "the comparison rather than counted as average"
)


def touched_positions(send_rows, receive_rows) -> list[str]:
    """The positions this trade moves, sorted.

    DERIVED FROM THE ROWS, NOT ASKED FOR. `trade_pricing.price_line` sets `position` only on
    the two branches that also set `value`, so a row with a position is a priced player and a
    pick, a consideration, an ambiguous line and an unmatched line all carry none. That
    invariant is what makes the sums below safe, and a test pins it rather than trusting it.
    """
    out = {r.get("position") for r in (send_rows or []) if r.get("position")}
    out |= {r.get("position") for r in (receive_rows or []) if r.get("position")}
    return sorted(out)


def _at(rows, position) -> list[dict]:
    return [r for r in (rows or []) if r.get("position") == position]


def after_cell(before: dict, position: str, send_rows, receive_rows) -> dict:
    """The room as it would stand after the trade: `{count, value, valued_count}`.

    `before["value"]` IS None WHENEVER THE TEAM OWNS NOBODY HERE -- that is "no players", not
    "no price data", so it enters the sum as 0 rather than short-circuiting the whole after
    value to None even when a priced asset is moving in. `app.py`'s own note, kept.

    `valued_count` TRAVELS WITH `value` (`#190`). It is the scope of the sum, not a second
    spelling of the headcount, and a consumer that took one for the other would read a floor as
    a total. It cannot go below zero: a roster cannot send more priced players at a position
    than it was recorded as holding, and if the arithmetic says otherwise the record is wrong,
    not the roster.
    """
    sent, received = _at(send_rows, position), _at(receive_rows, position)
    value_out = sum(r["value"] for r in sent if r.get("value") is not None)
    value_in = sum(r["value"] for r in received if r.get("value") is not None)
    priced_out = sum(1 for r in sent if r.get("value") is not None)
    priced_in = sum(1 for r in received if r.get("value") is not None)
    return {
        "count": before.get("count", 0) - len(sent) + len(received),
        "value": (before.get("value") or 0) - value_out + value_in,
        "valued_count": max(before.get("valued_count", 0) - priced_out + priced_in, 0),
    }


def _label(depth: dict, team_key: str, position: str, cell: dict | None = None):
    """One team's label at one position, against every other team's room at that position.

    A THIN LOOKUP AND NOT A SECOND OPINION: `depth_ratings.depth_label` makes the judgment and
    is shared with the League Depth Map. `cell` lets a caller ask what the label would be
    AFTER a trade by passing the hypothetical room instead of the real one -- same peers, same
    rule, a different subject.
    """
    peers = [rooms[position] for rooms in depth.values() if position in rooms]
    real = depth.get(team_key, {}).get(
        position, {"count": 0, "value": None, "valued_count": 0})
    return depth_ratings.depth_label(cell if cell is not None else real, peers)


def position_read(depth: dict, team_key: str, position: str, send_rows, receive_rows) -> dict:
    """One position, before and after, and whether it can be rated at all.

    `rateable` IS A SEPARATE FACT FROM THE LABELS (`#438`). `depth_label` returns None to mean
    "there is no peer data here for an above-or-below read to mean anything", and a page that
    drew that the same way it draws a real label would be showing two facts in one rendering.
    """
    before = depth.get(team_key, {}).get(
        position, {"count": 0, "value": None, "valued_count": 0})
    after = after_cell(before, position, send_rows, receive_rows)
    before_label = _label(depth, team_key, position)
    after_label = _label(depth, team_key, position, cell=after)
    before_rank = DEPTH_RANK.get(before_label)
    after_rank = DEPTH_RANK.get(after_label)
    rateable = before_rank is not None and after_rank is not None
    return {
        "position": position,
        "before_label": before_label,
        "after_label": after_label,
        "before_count": before.get("count", 0),
        "after_count": after["count"],
        "rateable": rateable,
        "shift": (after_rank - before_rank) if rateable else None,
        "why": "" if rateable else WHY_POSITION_UNRATEABLE,
    }


def fit(depth: dict, team_key: Optional[str], send_rows, receive_rows) -> tuple[dict | None, str]:
    """What this trade does to the rooms it touches, or the reason there is no read.

    THE SCORE IS A SUM OF RANK SHIFTS OVER THE RATEABLE POSITIONS ONLY, and "only" is the whole
    of it. A position that cannot be rated contributes nothing and is NAMED, so its exclusion is
    visible on the page rather than silently folded into a neutral.

    NO MAGNITUDE IS INVENTED (`#56`). The verdict is the SIGN of the sum and nothing else: a
    threshold for "meaningful" would be a number nobody has argued for, and a one-rung move at
    one position is a real change in what you can start.
    """
    if not team_key:
        return None, WHY_NO_TEAM
    if not depth:
        return None, WHY_NO_DEPTH_CHART
    positions = touched_positions(send_rows, receive_rows)
    if not positions:
        return None, WHY_NO_POSITIONS
    reads = [position_read(depth, team_key, p, send_rows, receive_rows) for p in positions]
    rateable = [r for r in reads if r["rateable"]]
    if not rateable:
        return {"verdict": None, "positions": reads, "improved": [], "worsened": [],
                "unrateable": [r["position"] for r in reads], "rated": 0,
                "why": WHY_NOTHING_MEASURABLE}, ""
    score = sum(r["shift"] for r in rateable)
    return {
        "verdict": FAVORABLE if score > 0 else (UNFAVORABLE if score < 0 else NEUTRAL),
        "positions": reads,
        "improved": [r["position"] for r in rateable if r["shift"] > 0],
        "worsened": [r["position"] for r in rateable if r["shift"] < 0],
        "unrateable": [r["position"] for r in reads if not r["rateable"]],
        "rated": len(rateable),
        "why": "",
    }, ""


#: The two verdicts that point somewhere. `NEUTRAL` and `BALANCED` do not, which is why the
#: synthesis below treats them as a third thing rather than as a tie.
_DIRECTIONAL = {FAVORABLE, UNFAVORABLE}

#: The price read's own "neither way". It is a separate word from `NEUTRAL` because the two
#: answer different questions -- one is about a number, the other about a roster -- and a
#: synthesis that could not tell them apart could not report a disagreement between them.
BALANCED = "Balanced"


def raw_verdict(balance: dict) -> Optional[str]:
    """A priced balance, in the SHARED verdict vocabulary the synthesis compares.

    `trade_pricing.verdict` answers how BIG the gap is; this answers which WAY, in the three
    words `overall_synthesis` knows. The translation lived in `app.py`'s render path, which
    meant the served room could not call the synthesis at all without re-deriving it -- and a
    second derivation of "which way" would be free to disagree with the first about the one
    thing the synthesis exists to compare (`#126`, `#498`).

    IT ANSWERS "Balanced" FOR TWO MEASURED ZEROS, where `app.py` answered nothing. That gate
    was `if larger_total and _band`, and `#496` recorded what it left behind: cards reading
    `0 / 0 / +0%` with the verdict line simply absent, which is an absence with no reason two
    lines under three correct numbers. Both sides were priced and the difference is exactly
    zero, so the trade is balanced and the page may say so.
    """
    import trade_pricing
    band = trade_pricing.verdict(balance)
    if band is None:
        return None
    if band == trade_pricing.EVEN:
        return BALANCED
    return FAVORABLE if (balance or {}).get("favorable") else UNFAVORABLE


#: The five things two verdicts can say about each other, NAMED. `#338`, and the same split
#: `#496` made for the price bands: which of the five a pair falls in is a derivation, how to
#: typeset it is the surface's. The sentences here carry NO glyph for that reason --
#: `overall_synthesis` below adds `app.py`'s one back, because that surface has shown it for
#: months and a lift must change nothing.
DIVERGE = "diverge"
AGREE = "agree"
EVEN_BOTH = "even"
PRICE_ONLY = "price only"
ROSTER_ONLY = "roster only"

#: The one glyph in this family, and it belongs to exactly one branch. `app.py` puts it in
#: front of the diverging sentence; the served room draws its own emphasis instead.
DIVERGE_GLYPH = "\u2194\ufe0f"


def synthesis(raw_verdict_: Optional[str],
              fit_verdict: Optional[str]) -> tuple[Optional[str], str]:
    """`(name, sentence)` for what the two reads say about each other, or `(None, "")`.

    Raw Value and Roster Fit are computed independently -- this only describes the RELATIONSHIP
    between two already-decided verdicts and never re-derives either one. Neither is subordinate
    to the other by construction: a real disagreement says "depends on your objective," not
    "here's the real answer."

    `(None, "")` WHEN EITHER SIDE HAD NOTHING TO SAY. That is not an absence needing a reason
    here -- each read has already said on the page why it could not answer, and a third sentence
    about the silence would be a reason attached to a reason (`#399`).
    """
    if not raw_verdict_ or not fit_verdict:
        return None, ""
    raw_directional = raw_verdict_ in _DIRECTIONAL
    fit_directional = fit_verdict in _DIRECTIONAL
    if raw_directional and fit_directional:
        if raw_verdict_ != fit_verdict:
            return DIVERGE, ("Depends on your objective \u2014 Raw Value and Roster Fit point "
                             "in different directions.")
        return AGREE, f"Both reads agree \u2014 {raw_verdict_}."
    if raw_verdict_ == BALANCED and fit_verdict == NEUTRAL:
        return EVEN_BOTH, "Both reads are essentially even \u2014 no strong case either way."
    if raw_directional and fit_verdict == NEUTRAL:
        return PRICE_ONLY, (f"Raw Value is {raw_verdict_}; Roster Fit is neutral \u2014 the "
                            f"case for this trade rests on the numbers alone.")
    if fit_directional and raw_verdict_ == BALANCED:
        return ROSTER_ONLY, (f"Raw Value is essentially even; Roster Fit is {fit_verdict} "
                             f"\u2014 the case for this trade rests on roster construction "
                             f"alone.")
    return None, ""


def overall_synthesis(raw_verdict_: Optional[str], fit_verdict: Optional[str]) -> Optional[str]:
    """`app.py`'s form of the above: one string, with its glyph on the diverging branch.

    MOVED HERE FROM `trade_ledger_ui` AT `#498`, and the move is a correction rather than a
    tidy-up: that module's own docstring says it "never prices an asset, computes a verdict, or
    reads roster depth itself", and this computes a verdict. Verified byte-identical over all
    25 verdict pairs before the move, and again after `synthesis` was factored out of it.
    """
    name, sentence = synthesis(raw_verdict_, fit_verdict)
    if name is None:
        return None
    return f"{DIVERGE_GLYPH} {sentence}" if name == DIVERGE else sentence
