"""What a trade is worth, lifted out of `app.py`'s render path.

`#496`. The owner's build order put the trade calculator second, and the first move is not to
write one: `app.py` already has a pricing ladder with six decisions in it, every one of them
reachable only by starting Streamlit. `CLAUDE.md`'s retirement rule is explicit about what to
do with that -- "lift it to a producer and have the page place it" -- and `#411` is the
pattern: 300 non-comment lines that chose where an upload goes became `upload_routing` with
the page as a consumer. **Do NOT write a second implementation for the server.**

WHAT WAS LIFTED, decision by decision, with the reasoning kept because the reasoning is the
record. Every comment below that reads as a measurement came from `app.py` and is its, not
this file's invention:

  1. WHICH SOURCE PRICES A LINE, and in what order (`price_side`).
  2. WHETHER A LINE IS AN ASSET AT ALL -- FAAB and waiver priority are a category, not a
     failure to match (`CONSIDERATION`).
  3. WHAT AN AMBIGUOUS RESOLUTION COSTS -- the price AND the secondary opinions, because they
     came from the same unresolvable text.
  4. WHEN A SIDE HAS A TOTAL (`side_total`), which is a question about the LIST of priced rows
     and not about their sum.
  5. WHETHER A BALANCE EXISTS (`balance`), and what it is a percentage OF.
  6. WHICH BAND A BALANCE FALLS IN (`verdict`), as a name and a number rather than a sentence.

WHAT IS DELIBERATELY NOT HERE. `app.py`'s second read -- how a trade changes the roster's
positional depth -- is a larger lift with its own vocabulary (`depth_ratings`' four labels) and
its own failure recorded in place: "an unmatched key fell to the `.get(label, 2)` default and
every empty position room was reclassified as measured, mid-league Average". It is named in
`#496`'s entry as the next half rather than half-lifted here, because a producer that covers
one of two reads is a producer a page has to go around for the other.

THE VERDICT IS A BAND, NOT A SENTENCE, and that split is `#338`. Choosing which band a 7%
difference falls in is a derivation and belongs here; spelling it "Slight edge, favorable" with
a colour beside it is typography and belongs to whichever surface is rendering. `app.py` built
one string with an emoji in it, which is why no other surface could ever have shown the same
verdict without re-deciding the bands.
"""
from __future__ import annotations

import re
from typing import Optional

#: FAAB dollars and waiver priority are a REAL ASSET TYPE this tool was never going to price,
#: not a line that failed to match. `app.py`'s own reasoning, kept verbatim in substance: a
#: league's FAAB budget can be $100 or $1000, so there is no defensible universal
#: "$1 FAAB = X trade value" conversion to invent -- which is `#56` before `#56` was written.
#: Flagged as its own category rather than falling through to "not found in loaded data", which
#: reads as a typo when it is actually an asset class with no market price here.
CONSIDERATION = re.compile(r"\$\d|faab|waiver|priority", re.IGNORECASE)

#: Why a consideration line carries no number (`#187`).
WHY_CONSIDERATION = (
    "FAAB dollars and waiver priority are real pieces of a real trade and this app has no "
    "market price for either -- a league's budget can be $100 or $1000, so there is no "
    "conversion to a trade value that anybody has argued for. This is a missing price, not a "
    "line that failed to match."
)

#: Why an ambiguous line loses its price AND its secondary opinions.
WHY_AMBIGUOUS = (
    "this text matched more than one player and nothing in it says which, so no price is "
    "shown. The secondary sources and the blended score are withheld with it: they were "
    "resolved from the same unresolvable text, so they are exactly as uncertain as the price "
    "-- and a specific player's real score reaching the page beside a flag saying the line was "
    "ambiguous is the defect this withholding exists to prevent."
)

#: Why a line carries no price at all.
WHY_UNMATCHED = (
    "nothing in the loaded valuation data matches this line. It still counts as part of the "
    "trade -- an unpriced piece is not a piece that is not there."
)

#: Why a side has no total.
WHY_SIDE_UNPRICED = (
    "not one line on this side carries a price, so there is no total to state. That is not a "
    "total of zero: a side whose priced rows really do add to zero states a zero."
)

#: Why there is no balance between two sides.
WHY_NO_BALANCE = (
    "a balance is the difference between two totals and {which} has none, so there is nothing "
    "to take a difference of and no percentage of it to state"
)

#: Both sides measured, both totalling zero. THIS IS NOT AN ABSENCE and must not be reported as
#: one: every row was priced and the difference between the two sides is a MEASURED zero. The
#: ratio `0/0` is undefined, but the quantity the percentage stands for -- how much more value
#: one side is getting -- is determined, and it is none.
WHY_ZERO_AGAINST_ZERO = (
    "both sides total a measured zero, so the difference between them is zero and neither side "
    "is getting more value than the other"
)

#: No positive denominator AND a non-zero difference. UNREACHABLE while every source prices at
#: or above zero, which all of them do -- the trade value chart and the rankings are both
#: non-negative and `#474` truncated the baseline at zero. It is written rather than assumed
#: because `max()` of two negatives is negative, and a percentage taken of it would come back
#: with the wrong SIGN rather than fail.
WHY_NO_DENOMINATOR = (
    "the larger side does not total above zero, so there is no denominator to state this "
    "difference as a share of"
)

#: THE SOURCES, in the order they are tried, named once so a surface can say which priced a
#: row without knowing the ladder (`#126`).
SOURCE_CHART = "Trade Value Chart"
SOURCE_RANKINGS = "Dynasty Rankings"

#: THE BANDS, as data. `app.py` carried these as four branches building four strings with
#: emoji in them; the NUMBERS are the decision and the sentence is the surface's.
#:
#: NOT EMPIRICALLY BACKTESTED AND SAYING SO, which is this repo's standing posture for a
#: constant nobody derived. `app.py`'s own note records where they came from: "validated
#: against a broad calibration pass (durable dynasty principles plus WebSearch-confirmed 2026
#: consensus anchors: 1.01 ~= a top-tier young RB, the 1.02-1.05 superflex range being one
#: interchangeable tier) rather than tuned to match any one external site's own cutoffs".
#: Four tiers rather than two was a deliberate choice there and is preserved here unchanged --
#: `#452`'s rule applied to a lift: a move that is supposed to change nothing must change
#: nothing.
EVEN = "even"
SLIGHT = "slight"
MEANINGFUL = "meaningful"
MATERIAL = "material"
BANDS = ((5.0, EVEN), (10.0, SLIGHT), (20.0, MEANINGFUL), (None, MATERIAL))

#: What each band means, in words a surface places rather than writes (`#338`).
BAND_MEANS = {
    EVEN: "essentially even -- within a few percent either way",
    SLIGHT: "a slight edge",
    MEANINGFUL: "a meaningful edge",
    MATERIAL: "a material difference",
}


def is_consideration(line: str) -> bool:
    """Is this line FAAB, waiver priority or cash rather than a priceable asset?"""
    return bool(CONSIDERATION.search(line or ""))


def _chart_players(merger):
    """The chart's PLAYER rows only, which is a correctness requirement and not a filter.

    `app.py`'s own measurement, kept because it is the reason this function exists:
    `merge_player`'s fuzzy matcher keys on (first-initial, last-token), which is reasonable for
    player names. Pick labels break it -- "2027 Random Rd 1" and "2028 Random Rd 1" both reduce
    to the same ("2", "1") key, so matching a pick label against the unfiltered chart can
    silently return a DIFFERENT YEAR'S pick at the same slot. Keeping pick labels out of that
    matcher entirely is what makes `pick_value`'s exact lookup below immune to it.
    """
    rows = getattr(merger, "trade_values", None)
    if rows is None or getattr(rows, "empty", True):
        return rows
    if "asset_type" not in getattr(rows, "columns", []):
        return rows
    return rows[rows["asset_type"] == "player"]


def price_line(line: str, merger) -> dict:
    """One line of a trade -> `{label, value, position, source, why, ...}`.

    THE LADDER, in order, and the order is the decision: the Trade Value Chart prices players
    and picks on ONE comparable scale and is the closest this app has to a trade-pricing tool;
    Dynasty Rankings' own `trade_value` column is a different, rougher scale (format-based
    overall rank, not built for pricing a trade) and is the fallback rather than a peer. A pick
    only ever prices off the chart, because Dynasty Rankings has no pick data at all.

    A LINE IS NEVER DROPPED. An unpriced line still belongs in the trade and in whatever a
    surface shows, carrying the reason it has no number (`#187`).

    `external` and `composite` are ANNOTATIONS and never feed `value`. `app.py`'s reason, kept:
    a second source with a wildly different scale must not silently skew a number this app
    treats as pricing, so the arithmetic stays on one scale throughout.
    """
    label = (line or "").strip()
    base = {"label": label, "value": None, "position": None, "source": None,
            "external": [], "composite": None, "consideration": False, "ambiguous": False}
    if not label:
        return base
    if is_consideration(label):
        return {**base, "consideration": True, "why": WHY_CONSIDERATION}

    external = (merger.external_player_values(label)
                if getattr(merger, "is_external_values_loaded", False) else [])
    composite = merger.composite_player_score(label)
    loaded = bool(getattr(merger, "is_trade_values_loaded", False))

    chart = merger.merge_player(label, df=_chart_players(merger)) if loaded else {}
    if chart.get("matched") and not chart.get("match_verified", True):
        return {**base, "ambiguous": True, "why": WHY_AMBIGUOUS}
    # The chart's own column is `value`, not `trade_value` -- it is the one table that skips
    # the CSV/JSON header-alias renaming (see `merge_player`'s own note).
    chart_price = chart.get("trade_value", chart.get("value"))
    if chart.get("matched") and chart_price is not None:
        return {**base, "value": float(chart_price), "position": chart.get("position"),
                "source": SOURCE_CHART, "external": external, "composite": composite}

    pick = merger.pick_value(label) if loaded else None
    if pick is not None:
        return {**base, "value": float(pick), "source": SOURCE_CHART,
                "external": external, "composite": composite}

    ranked = merger.merge_player(label)
    if ranked.get("matched") and ranked.get("trade_value") is not None:
        if not ranked.get("match_verified", True):
            return {**base, "ambiguous": True, "why": WHY_AMBIGUOUS}
        return {**base, "value": float(ranked["trade_value"]),
                "position": ranked.get("position"), "source": SOURCE_RANKINGS,
                "external": external, "composite": composite}

    return {**base, "why": WHY_UNMATCHED, "external": external, "composite": composite}


def price_side(text: str, merger) -> list[dict]:
    """One priced row per non-empty line of `text`, in the order they were written."""
    return [price_line(line, merger)
            for line in (text or "").splitlines() if line.strip()]


def side_total(rows) -> tuple[Optional[float], str]:
    """`(total, why)` for one side of a trade.

    IT IS THE LIST OF PRICED ROWS THAT DECIDES WHETHER A TOTAL EXISTS, NOT ITS SUM, and
    `app.py` records what the other reading cost: typing one misspelled name into each box
    rendered "0 / 0 / +0%" in a card labelled Balance, in the same viewport as a caption
    correctly saying nothing had matched -- the prose and the numbers contradicting each other
    on one screen. A side whose priced rows genuinely add up to 0 is a MEASURED zero and still
    returns 0.0.
    """
    priced = [r["value"] for r in (rows or []) if r.get("value") is not None]
    if not priced:
        return None, WHY_SIDE_UNPRICED
    return float(sum(priced)), ""


def balance(send_total: Optional[float], receive_total: Optional[float]) -> dict:
    """What the two totals say against each other, or the absence and its reason.

    `{delta, pct, favorable, of, why}`. `delta` is what you RECEIVE minus what you SEND, so a
    positive number is value coming toward you. `pct` is that difference as a share of the
    LARGER side, which is the one choice here worth naming: a percentage needs a denominator
    and the larger total is the one that does not make a lopsided trade read as infinite.
    """
    which = [name for name, total in (("the send side", send_total),
                                      ("the receive side", receive_total)) if total is None]
    if which:
        return {"delta": None, "pct": None, "favorable": None, "of": None,
                "why": WHY_NO_BALANCE.format(which=" and ".join(which))}
    larger = max(send_total, receive_total)
    delta = receive_total - send_total
    # A PERCENTAGE NEEDS A POSITIVE DENOMINATOR, and zero-against-zero is the one state that
    # reaches here without one. It is still not an absence -- `delta` is then exactly 0, the
    # same measured no-difference the formula returns everywhere else it is defined, so it
    # keeps the 0.0 rather than reporting two measured sides as unmeasurable.
    if larger > 0:
        pct, why = abs(delta) / larger * 100, ""
    elif delta == 0:
        pct, why = 0.0, WHY_ZERO_AGAINST_ZERO
    else:
        pct, why = None, WHY_NO_DENOMINATOR
    return {"delta": delta, "of": larger, "favorable": delta > 0, "pct": pct, "why": why}


def verdict(bal: dict) -> Optional[str]:
    """Which band this balance falls in, or None when there is no balance to band.

    A NAME, NOT A SENTENCE (`#338`). The surface decides how to say it and what colour to put
    beside it; this decides which of the four it is.
    """
    pct = (bal or {}).get("pct")
    if pct is None:
        return None
    for bound, name in BANDS:
        if bound is None or pct < bound:
            return name
    return MATERIAL


#: HOW A FUTURE PICK IS SPELLED, which is the chart's spelling and not a choice. `app.py` built
#: this f-string in FOUR places -- two roster reads, the clickable held-pick line, and the text
#: box's own placeholder -- and `pick_value` matches EXACTLY, so a fifth spelling anywhere is a
#: pick that silently prices at nothing. `#126`.
FUTURE_PICK_LABEL = "{season} Random Rd {round}"


def pick_label(season, round_) -> str:
    """The exact label the Trade Value Chart files a future pick under.

    Exact because it has to be: `pick_value` looks the label up by normalized name with no
    fuzzy fallback, and `_chart_players` above exists to keep pick labels AWAY from the fuzzy
    matcher -- "2027 Random Rd 1" and "2028 Random Rd 1" reduce to the same key, so a near-miss
    would return a different year's pick rather than nothing.
    """
    return FUTURE_PICK_LABEL.format(season=season, round=round_)


#: Why there is no trade to price. NOT AN ERROR: an empty calculator is its resting state, and
#: a surface that paints that as a failure has mistaken a blank form for a broken one.
WHY_NOTHING_ASKED = (
    "no trade has been entered yet \u2014 put the assets on each side in the boxes above, one "
    "per line, and this prices both sides off the data already loaded here"
)

#: HOW `freshness.build_freshness_manifest` LABELS THE TWO SOURCES THIS MODULE PRICES WITH.
#: The manifest is the ONE HOME for when a source was measured (`#413`, `#414`); this is the one
#: home for WHICH of its rows a trade price actually depends on, so a page can state the age of
#: the numbers it used rather than the age of every source in the app. Matched by exact label
#: rather than by substring, and a test asserts both labels are present in a real manifest --
#: a rename over there must fail loudly here instead of quietly dropping the date off the page.
FRESHNESS_LABELS = {
    "Draft Sharks Trade Value Chart": SOURCE_CHART,
    "Draft Sharks Dynasty Rankings": SOURCE_RANKINGS,
}


#: WHAT A PRICED TRADE IS NOT, in `app.py`'s own words, lifted because the second surface would
#: otherwise have written its own version of the same concession. It belongs with the pricing
#: rather than with either page: the ladder is what makes the claim, so the ladder owns the
#: limits of it. The owner's standing rule is the reason it is not optional -- a balance shown
#: without it reads as a verdict, and "there are going to be multiple valid options" is the
#: part of the rule that a number on a screen erases fastest.
#: IT STOPS BEFORE THE REMEDY, and that is deliberate. `app.py` ends this sentence with "is
#: exactly what the panel is for" -- The Prytaneum, which the served room does not have. The
#: CONCESSION is shared; what to do about it is each surface's own, and a constant that carried
#: one surface's remedy would have the other editing the producer's sentence to fit.
WHAT_THIS_CANNOT_SEE = (
    "Dynasty trades aren't algebra, so treat this as a rough read, not a verdict: what it "
    "can't see (roster fit, a coach's usage pattern, next week's injury news) is exactly what"
)


#: WHAT A FALLBACK PRICE IS, for a surface that shows rows from both sources side by side.
#: MEASURED at `#497` over the 156 players the chart and the rankings both price: both scales
#: top at 100 and their medians sit 1.3 points apart, so summing a chart price with a fallback
#: one does not distort the arithmetic -- but per player they disagree by as much as 47 points
#: and the ratio between them spans 0.19 to 25.0. So the two are comparable in SIZE and not
#: interchangeable in JUDGMENT, which is exactly why every row carries its own `source` and why
#: a page-level "all values are X" note would be false here (`#455`'s unit note does not apply).
WHAT_A_FALLBACK_PRICE_IS = (
    "a row priced off the Dynasty Rankings is one the Trade Value Chart had no line for. The "
    "two run on the same 0-100 scale, so the totals add up, but they are separate judgments "
    "and can put the same player in different places \u2014 the source is on every row for that "
    "reason."
)
