"""
`#451`. A rookie draft pick as a priced asset, and the placeholder position as a QUEUE of them.

THE OWNER'S LEAGUE, 2026-12-25: 16 teams, and its kicker slots are placeholders for 2027 rookie
picks in the take order. Their ruling generalised past kickers:

> "ask up front, is any position actually a replacement placeholder for rookies, and replacing
> that pool's values with rookies. in case it's team defenses, or kickers, or an idp player in
> a league that doesn't use idp players, or anything else. clean replacement, and what is being
> replaced with the rookies"

and then gave the mapping rule that makes the whole thing computable:

> "have it just interpret kickers as those rookie picks. first kicker represents 1.01, second
> kicker represents 1.02, etc"

THAT IS A QUEUE, NOT A POOL, AND THE DIFFERENCE IS THE WHOLE MODEL. The placeholder position is
not 50 interchangeable kickers competing for three slots -- it is ONE asset at a time, whose
identity is decided by how many have already gone. The Nth placeholder taken in the league's
take order IS the Nth pick of the rookie draft. So the question "what is a kicker worth here"
has no answer, and "what is the NEXT kicker worth" has a precise one:

    before any are taken      the next one is the 1.01      83
    one taken                 the next one is the 1.02      40
    two taken                 the next one is the 1.03      36
    ...

A STEEP, ORDERED DECAY, where the old board had a flat pool. `#450` measured the old behaviour:
three kicker slots put 18 kickers in the top 40 of this league's board, best at row 18 of 1908,
all priced as kickers. The shape of that was not even wrong -- the first placeholder off the
board IS a top-five asset at 83 -- but the magnitude and the ordering both were.

WHAT THIS MODULE DOES NOT DO, because the register already settled it.

  * It does NOT model next year's rookie class. `data_merger`'s own parser comment: "a rookie
    pick slot's own value already IS this draft class's strength signal -- Draft Sharks prices
    a strong class's 1.01 higher than a weak class's, same 0-100 scale as a named player -- so
    there's no separate 'class grade' table to look for". There is no rookie or prospect
    database in this app, and inventing one would be fabricating a number.
  * It does NOT price a pick from its owner's record. `rookie_draft.estimate_future_pick_value`
    is UNWIRED BY A RECORDED RULING: over 400 simulated 12-team seasons its mean absolute slot
    error is 1.89 of 12, 3.05 on the league's actual worst team, and it placed that team within
    half a slot of the 1.01 in 0 of 400 leagues. This module reads the vendor's per-slot prices
    and the count of placeholders already taken, and nothing else.

THE CUT BETWEEN EXACT AND GENERIC IS THE OWNER'S, AND THE MEASUREMENT IS RECORDED BESIDE IT
rather than used to overrule them. Within-round spread against that round's own flat price:

    round 1   83 40 36 33 30 30 29 25 22 21 20 19   spread 64   2.21x flat
    round 2   18 ......................... 11       spread  7   0.50x flat
    round 3    9 .........................  5       spread  4   0.40x flat
    round 4    4 .........................  2       spread  2   0.33x flat

"Early rookie selections have more locked values, later on is more dart through ranges" is
confirmed and then some -- the 1.01 at 83 against the 1.02 at 40 is a 43-point cliff INSIDE one
round. But there is exactly ONE cliff and it is after round 1: 2.21x to 0.50x is a 4.4x drop,
while 2 -> 3 -> 4 decay smoothly (0.50, 0.40, 0.33) with no natural boundary. `EXACT_ROUNDS = 2`
is therefore a judgement the data PERMITS and does not COMPEL, which is why it is a named
constant with this paragraph under it rather than a threshold nobody argued for (`#56`).
"""
from __future__ import annotations

from typing import NamedTuple, Optional

import league_config as lc

#: How the dashboard says it. The owner asked for "rookie pick 1.01, 1.02, etc" rather than the
#: placeholder position's own name, so the label names the ASSET, not the slot standing in.
DISPLAY_PREFIX = "Rookie Pick "

#: THE CUT IS THE DATA'S, NOT A ROUND NUMBER. The owner first said "exact slots for first 2
#: rounds or so, generic after that", then resolved it on 2026-12-25:
#:
#:     "so maybe use actual position exactly, if it's known, i guess is the only clean way
#:      to resolve it"
#:
#: That is the better rule and it removes a judgement call. A round-2 cut was a threshold
#: nobody could argue for -- the measurement below permits it and does not compel it, because
#: there is exactly ONE cliff in the ladder and it is after round 1. Asking the chart what it
#: prices replaces an invented boundary with a fact (`#56`, `#126`).
#:
#: Three cases, and they stay three (`#187`, `#438`):
#:   slot known + the chart prices it     -> that slot's own price
#:   slot known + the chart does not      -> an absence carrying WHY_UNPRICED
#:   slot genuinely unknown (a later year)-> the round's flat price, marked as such
EXACT_ROUNDS = None

#: The vendor's own label for a pick whose slot is not known, by round and year.
GENERIC_LABEL = "{year} Random Rd {round}"

#: HOW THE PRICE WAS GOT, never how the slot was got. The slot is ALWAYS known in this league
#: -- the owner's rule is that the Nth placeholder taken is the Nth pick, so the take order
#: names it -- and what changes past `EXACT_ROUNDS` is only that the chart is asked for the
#: ROUND's flat price instead of that slot's own.
#:
#: `#438` IS WHY THESE ARE TWO WORDS AND NOT ONE. The first version displayed a round-3 pick as
#: "Rookie Pick 2027 Rd 3", which made 3.01 and 3.09 the same string -- one rendering standing
#: for two different facts, and a roster holding both would have shown the same pick twice. The
#: label names the slot because the slot is known; the kind says how its price was reached.
EXACT = "exact_slot"
GENERIC = "generic_round"

#: Why a slot this league drafts carries no price. The chart is a TWELVE-team chart; a 16-team
#: league has four more slots a round than it prices, and the ones it leaves out are the WORST
#: in the round -- so falling back to that round's flat price would OVERVALUE them (1.13 is
#: worse than 1.12 at 19, and the flat is 29), and extrapolating the curve would be inventing a
#: number. `#187`: the absence is reported with this sentence instead.
WHY_UNPRICED = (
    "this league drafts {teams} slots a round and the trade-value chart prices {priced}, so "
    "this slot has no price in it. The round's flat price would overstate it -- the slots the "
    "chart leaves out are the worst in the round -- and extrapolating the curve would be "
    "inventing a number."
)

#: Rides on EVERY price this module returns. `data_merger`'s parser states the chart's title
#: says which format toggle was active but "does NOT state 1QB vs Superflex, which materially
#: changes QB (and therefore pick) value". A superflex league asking this chart for a pick price
#: is asking a question the source does not say it answers; `#341`'s currency stamp is the
#: precedent -- a figure whose basis is unstated is prose outrunning the function behind it.
WHY_FORMAT_UNVERIFIED = (
    "These prices come from a Dynasty PPR trade-value chart that does not state whether it was "
    "built for 1QB or Superflex, and superflex materially changes what a quarterback -- and "
    "therefore a pick -- is worth. The number is the vendor's; the match to this league's "
    "format is not verified."
)

#: What the queue has run out of. NOT an empty list and not a zero: a league that has taken
#: every placeholder slot it modelled is a different state from one whose chart prices nothing.
WHY_QUEUE_EXHAUSTED = (
    "every rookie pick this league's placeholder slots stand for has already been taken, so "
    "there is no next one to price."
)


#: `#451`, the owner's last clause: "the positional value may vary depending on the draft class
#: known valuation banks". MEASURED, and they are right in a way the file itself does not admit:
#: the chart names NO CLASS for its exact slots. `1.01` is a bare label; only the generic rows
#: carry years ("2027 Random Rd 1", "2028 Random Rd 1"). That the 1.01 is the 2027 1.01 is an
#: INFERENCE from the chart's date plus those years -- after August 2026 the upcoming rookie
#: draft is 2027 -- and nothing in the data states it.
#:
#: So the class rides along as a stated inference rather than a fact, and the bank and its date
#: ride with every price. `#414` and `#448` are the same rule from the other direction: a figure
#: that does not say when it was measured cannot be judged stale, and this one goes stale the
#: day a new chart loads.
WHY_CLASS_IS_INFERRED = (
    "This chart prices \"the upcoming rookie draft\" and never names it. That these slots are "
    "the {year} class follows from the chart's own date ({dated}) and from its generic rows "
    "starting at {first_future} -- it is an inference, not something the source states."
)


def source_stamp(merger) -> dict:
    """Which valuation bank these prices came from, and when.

    PLACED, NOT DERIVED, by whatever shows a price (`#338`). The chart carries
    `source_date`/`source_league_type`/`source_scoring` per row and this reads them back rather
    than letting a surface guess -- a 2027 pick priced off an August 2026 bank should say so.
    """
    rows = getattr(merger, "trade_values", None)
    if rows is None or getattr(rows, "empty", True):
        return {"bank": None, "dated": None, "league_type": None, "scoring": None,
                "why": "no trade-value chart is loaded, so no pick carries a price"}
    def one(col):
        """The value only when the WHOLE chart agrees on it.

        `data_merger` can hold rows from more than one bank at once -- a committed baseline
        plus an upload. Reporting the first would stamp every price with one bank's date while
        some of them came from another, which is `#346`'s defect with a provenance field
        instead of a figure. Disagreement reads as "not one answer", not as the first answer.
        """
        if col not in rows:
            return None
        got = [v for v in rows[col].dropna().unique()]
        return str(got[0]) if len(got) == 1 else None
    dated, banks = one("source_date"), one("source_file")
    mixed = dated is None and "source_date" in rows and not rows["source_date"].dropna().empty
    return {"bank": banks or "the loaded trade-value chart",
            "dated": dated, "league_type": one("source_league_type"),
            "scoring": one("source_scoring"),
            # `#187`: TWO DIFFERENT ABSENCES. No chart at all is not the same as several charts
            # that do not agree on a date, and a reader deciding whether a price is stale needs
            # to know which of those they are looking at.
            "why": ("the loaded trade-value rows carry more than one source date, so no single "
                    "date describes these prices" if mixed else None)}


class PickAsset(NamedTuple):
    """One rookie pick, at its position in the take order.

    `ordinal` is what makes this a queue: it is the Nth placeholder selection league-wide, and
    the owner's rule is that the Nth selection IS the Nth pick. `value` is None when the chart
    does not price this slot, and `why` carries the reason -- never a 0 and never a flat-price
    stand-in (`#187`).
    """
    ordinal: int
    label: str
    display: str
    round: int
    slot: Optional[int]
    kind: str
    value: Optional[int]
    #: WHICH CHART ROW THE NUMBER CAME FROM -- this slot's own, or the round's flat row. A
    #: figure whose basis is unstated is `#346`'s defect; a reader comparing a 2.01 at 17 with
    #: a 3.04 at 10 is comparing an exact price with a round average and deserves to know.
    priced_as: str = ""
    #: WHEN THE BANK THAT PRICED THIS WAS PUBLISHED. The owner: "the positional value may vary
    #: depending on the draft class known valuation banks". A 1.01 is not worth a fixed 83 --
    #: it is worth what a named source said on a named date about a class it did not name.
    dated: Optional[str] = None
    why: Optional[str] = None


def exact_slot_label(round_num: int, slot: int) -> str:
    """The vendor's own spelling, which is also the chart's lookup key: "1.01", "2.12"."""
    return f"{round_num}.{slot:02d}"


def display_name(label: str) -> str:
    """What the dashboard says. The owner asked for the PICK, not the slot standing in for it."""
    return f"{DISPLAY_PREFIX}{label}"


def ordinal_to_slot(ordinal: int, num_teams: int) -> tuple[int, int]:
    """The Nth placeholder taken league-wide -> (round, slot within round).

    `num_teams` IS THE LEAGUE'S, and that is the whole reason this is a function. A 16-team
    league's 17th placeholder selection is the 2.01; a 12-team chart would call it the 2.05.
    Hard-coding twelve here would price every slot in this league against the wrong round.

    THE ROUND COMES FROM `league_config.round_of`, NOT FROM A FOURTH COPY of `n // teams + 1`.
    The first version of this function spelled it, and the full suite caught it: that
    arithmetic already had three homes and one home, and `#52` phase 6 records a copy that
    lagged by one at every round boundary -- which flipped `mode="auto"` to upside scoring a
    pick early and made a battery report a split the trajectory never produced. An ordinal is
    1-based and `round_of` counts picks COMPLETED, so the Nth selection has `n - 1` behind it.
    """
    if ordinal < 1 or num_teams < 1:
        raise ValueError(f"ordinal {ordinal} / num_teams {num_teams} is not a draft position")
    return lc.round_of(ordinal - 1, num_teams), (ordinal - 1) % num_teams + 1


def chart_depth(merger) -> int:
    """How many slots a round the trade-value chart actually prices, MEASURED not assumed.

    Returns 0 when no chart is loaded, which a caller reports rather than papers over. A
    constant here would be a second home for a fact the chart already states (`#126`), and it
    would be wrong the first time a 16-team chart is loaded -- which is exactly the change this
    league needs.
    """
    rows = getattr(merger, "trade_values", None)
    if rows is None or getattr(rows, "empty", True):
        return 0
    deepest = 0
    for name in rows["name"].astype(str):
        head, _, tail = name.partition(".")
        if head.isdigit() and tail.isdigit() and len(tail) == 2:
            deepest = max(deepest, int(tail))
    return deepest


def asset_for(merger, ordinal: int, num_teams: int, year: int,
              exact_rounds: Optional[int] = EXACT_ROUNDS) -> PickAsset:
    """The pick the Nth placeholder selection claims, priced at ITS OWN SLOT where that is known.

    THE SLOT IS ALWAYS KNOWN HERE, because the owner's rule makes the take order name it: the
    Nth placeholder taken is the Nth pick. So the label is always exact and the only question
    is whether the chart carries a price for that slot.

    `exact_rounds` is None by default -- the chart's coverage decides. Passing a number
    restores the old round-based cut for a caller that wants round-level pricing deliberately;
    it is not what this league uses and it is not a threshold this module defends.
    """
    rnd, slot = ordinal_to_slot(ordinal, num_teams)
    label = exact_slot_label(rnd, slot)
    # THE BANK AND ITS DATE RIDE WITH THE PRICE, always. A 1.01 is not worth a fixed 83; it is
    # worth what a named source said on a named date (`#414`, `#448`).
    dated = source_stamp(merger).get("dated")
    if exact_rounds is None or rnd <= exact_rounds:
        priced = merger.pick_value(label) if chart_depth(merger) else None
        if priced is not None:
            return PickAsset(ordinal=ordinal, label=label, display=display_name(label),
                             round=rnd, slot=slot, kind=EXACT, value=priced, priced_as=label,
                             dated=dated)
        return PickAsset(
            ordinal=ordinal, label=label, display=display_name(label), round=rnd, slot=slot,
            kind=EXACT, value=None, priced_as=label, dated=dated,
            why=WHY_UNPRICED.format(teams=num_teams, priced=chart_depth(merger) or "none"))
    # ROUND-LEVEL ONLY WHEN A CALLER ASKS FOR IT. `label` stays the exact slot so the dashboard
    # still says "Rookie Pick 3.01", and `priced_as` names the row the number came from, so
    # nothing infers the basis from the label (`#338`, `#346`).
    flat = GENERIC_LABEL.format(year=year, round=rnd)
    priced = merger.pick_value(flat)
    return PickAsset(
        ordinal=ordinal, label=label, display=display_name(label), round=rnd,
        slot=slot, kind=GENERIC, value=priced, priced_as=flat, dated=dated,
        why=None if priced is not None else
            f"the chart carries no flat price for a {year} round {rnd} pick")


def next_asset(merger, taken: int, num_teams: int, year: int, rounds: int = 4,
               exact_rounds: Optional[int] = EXACT_ROUNDS) -> Optional[PickAsset]:
    """What the NEXT placeholder selection is worth, given how many have already gone.

    THE ONE QUESTION A BOARD ACTUALLY ASKS. "What is a kicker worth" has no answer in this
    league; "what is the next kicker worth" has a precise one, and it falls 83 -> 40 -> 36 as
    the queue drains.

    Returns None once the queue is spent -- `WHY_QUEUE_EXHAUSTED` is the sentence for that, and
    it is a different state from a chart that prices nothing (`#187`).
    """
    nxt = taken + 1
    if nxt > max(0, rounds) * max(0, num_teams):
        return None
    return asset_for(merger, nxt, num_teams, year, exact_rounds)


def ladder(merger, num_teams: int, year: int, rounds: int = 4,
           exact_rounds: Optional[int] = EXACT_ROUNDS) -> list[PickAsset]:
    """Every pick this league's placeholder slots stand for, in take order.

    For a surface that EXPLAINS the queue rather than consuming it: the unpriced slots are in
    here too, because a page that showed only the priced ones would be reporting a 12-slot
    round in a 16-team league (`#187`).
    """
    return [asset_for(merger, n, num_teams, year, exact_rounds)
            for n in range(1, max(0, rounds) * max(0, num_teams) + 1)]


def held_by(ordinals: list[int], merger, num_teams: int, year: int,
            exact_rounds: Optional[int] = EXACT_ROUNDS) -> list[PickAsset]:
    """The picks a roster holds, from the ordinals of ITS placeholder selections.

    A roster does not hold "three kickers"; it holds the 1.04, the 2.01 and the 3.07, because
    those were the 4th, 17th and 39th placeholder selections league-wide. Which ordinals those
    were is the DRAFT's to say, not this module's.
    """
    return [asset_for(merger, n, num_teams, year, exact_rounds) for n in sorted(ordinals)]


def class_caveat(merger, year: int) -> Optional[str]:
    """Why "these slots are the {year} class" is an inference and not a quoted fact.

    None when no chart is loaded -- there is then no claim to caveat, and the absence of a
    price is its own report (`#187`).
    """
    stamp = source_stamp(merger)
    if stamp["why"]:
        return None
    rows = merger.trade_values
    years = sorted({n.split()[0] for n in rows["name"].astype(str)
                    if n.split()[:1] and n.split()[0].isdigit() and len(n.split()[0]) == 4})
    return WHY_CLASS_IS_INFERRED.format(
        year=year, dated=stamp["dated"] or "an unstated date",
        first_future=(years[0] if years else "its generic rows"))


def priced(assets: list[PickAsset]) -> list[PickAsset]:
    """Only the picks that carry a price, best first.

    SEPARATE FROM `ladder` ON PURPOSE. A caller building a board pool wants the priced ones; a
    caller EXPLAINING the queue wants all of them, including the slots this league drafts and
    the chart does not price. Collapsing the two would delete the absences, which is the one
    thing `#187` forbids.
    """
    return sorted((a for a in assets if a.value is not None),
                  key=lambda a: a.value, reverse=True)


def unpriced(assets: list[PickAsset]) -> list[PickAsset]:
    """The picks this league drafts that the chart does not price, in take order."""
    return [a for a in assets if a.value is None]
