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

import data_merger as dm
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


def chart_years(merger) -> list:
    """Every four-digit year the chart's own row names carry, ascending.

    The chart's generic rows are "2027 Random Rd 1", "2028 Random Rd 1" and so on, and the
    EXACT slots carry no year at all -- which is the whole reason the class is an inference.
    Extracted so `class_caveat` and `inferred_class_year` read one derivation rather than two
    (`#126`); the first version spelled this twice and the copies were one edit from drifting.
    """
    rows = getattr(merger, "trade_values", None)
    if rows is None or getattr(rows, "empty", True) or "name" not in rows:
        return []
    out = set()
    for name in rows["name"].astype(str):
        head = name.split()[:1]
        if head and head[0].isdigit() and len(head[0]) == 4:
            out.add(int(head[0]))
    return sorted(out)


def inferred_class_year(merger) -> Optional[int]:
    """Which rookie class these exact slots are, INFERRED -- or None when nothing says.

    THE EARLIEST YEAR THE CHART NAMES. A chart dated 2026-08-20 whose generic rows start at
    2027 is pricing the 2027 class in its exact rows; nothing in the data states that, which is
    what `WHY_CLASS_IS_INFERRED` carries. Derived rather than passed in, so no caller hardcodes
    a year that goes wrong the day a newer chart loads (`#414`, `#448`).
    """
    years = chart_years(merger)
    return years[0] if years else None


def class_caveat(merger, year: Optional[int] = None) -> Optional[str]:
    """Why "these slots are the {year} class" is an inference and not a quoted fact.

    None when no chart is loaded -- there is then no claim to caveat, and the absence of a
    price is its own report (`#187`). `year` defaults to the chart's own earliest named year,
    so the common caller passes nothing and cannot disagree with the data.
    """
    stamp = source_stamp(merger)
    if stamp["why"]:
        return None
    years = chart_years(merger)
    year = year if year is not None else (years[0] if years else None)
    return WHY_CLASS_IS_INFERRED.format(
        year=year if year is not None else "an unnamed", dated=stamp["dated"] or "an unstated date",
        first_future=(years[0] if years else "its generic rows"))


#: `#495`, the owner's condition, in his own words: *"set a condition for the reevaluation as
#: expected rookies get updated for that season from the data sources. If they don't feed any
#: information, you've nothing to value them off of."*
#:
#: THIS REPLACES A CALENDAR WITH AN ARRIVAL, AND THAT IS THE WHOLE POINT. `#494` is the entry
#: that earned it: a test measured "is the class being drafted priced by slot?" through a proxy
#: that tracked the CALENDAR, the calendar moved, the proxy fired, and a session published a
#: conclusion about the data that was false. A condition keyed on whether rows have ARRIVED
#: cannot fail that way -- it is a property of the data, not of the date.
#:
#: WHY ZERO IS THE EXPECTED ANSWER AND NOT A GAP. Sleeper lists a player once an NFL team has
#: him, and `rookie_draft`'s own note records that Draft Sharks' Dynasty Rankings "only cover
#: players already on NFL rosters". An incoming class therefore has NO rows anywhere in this
#: app until the NFL draft puts its players on rosters. That is not a missing feed; it is what
#: there is to know, and `#187` says an absence like that carries its reason rather than
#: reading as a failure.
WHY_CLASS_HAS_NOT_ARRIVED = (
    "no source here carries a single player of the {year} class, and none can yet: Sleeper "
    "lists a player once an NFL team signs him and the dynasty rankings cover players already "
    "on NFL rosters, so an incoming class has no rows until the NFL draft. These picks can be "
    "priced by their SLOT and by nothing else -- that is not a gap in the data, it is what "
    "there is to know about them."
)

#: The other side of the same fact: the class HAS arrived, so the slot price can now be read
#: against the players who will actually be taken at it.
WHY_CLASS_HAS_ARRIVED = (
    "{n} players of the {year} class are now in this app's player database, so these slot "
    "prices can be read against the players who would actually be taken at them. The chart "
    "below was published before they arrived."
)

#: And the case where nothing can be said at all, which is neither of the above (`#187`).
WHY_CLASS_COVERAGE_UNKNOWN = (
    "this read carries no NFL season, so a player's years of experience names no draft class "
    "and nothing here can say whether the {year} class has arrived"
)

#: THE ROLLOVER, and why this question needs no threshold of its own.
#:
#: The owner asked whether this reclassifies when the calendar turns, or at the Super Bowl.
#: NEITHER, and that is the design: a player's class is `season - years_exp`, and BOTH HALVES
#: COME FROM THE SAME SLEEPER PAYLOAD. Whenever Sleeper rolls the season over, the experience
#: numbers roll with it, so the arithmetic holds on either side of the line and nothing here
#: has to know where the line is. Measured on the owner's own capture, which is exactly the
#: awkward moment -- synced 2026-12-28, the calendar four days from 2027:
#:
#:     season "2026"   league_season "2026"   previous_season "2025"
#:     league_create_season "2027"   week 16   season_type "regular"
#:
#: Sleeper was still calling it the 2026 season days before the calendar turned, and the class
#: these picks are for is the one its own `league_create_season` names. The NFL's season label
#: already lags the calendar by design -- the 2026 season's Super Bowl is played in 2027 -- so
#: anchoring on the calendar would have been wrong by a month and a half every single year.
#:
#: THE RESIDUAL RISK IS A SKEW BETWEEN TWO FEEDS, AND IT IS NOT DETECTABLE FROM ONE CAPTURE.
#: `season` comes from the state endpoint and `years_exp` from the players endpoint, and
#: nothing guarantees they roll in the same minute. If the season rolled first, every class
#: would shift by one and last year's rookies would read as this year's incoming class -- a
#: false arrival.
#:
#: A GUARD FOR THIS WAS WRITTEN AND THEN REMOVED, which is recorded because the removal is the
#: finding. It reasoned that the class before the incoming one would empty out at the same
#: moment, and that "arrived, with the prior class empty" was the signature. Simulated against
#: the real capture -- `class_coverage(db, 2027, 2027)`, which is precisely the skew -- it did
#: not fire: the shift is UNIFORM, every class moves by one, and no class empties. The
#: signature does not exist. A verification that cannot fail is not one (`#352`), so it is
#: gone rather than standing as reassurance.
#:
#: SO THE SKEW IS NAMED AND UNGUARDED, and settling it needs an observation this repo cannot
#: make from where it stands: two captures, one either side of Sleeper's rollover, compared.
#: Every capture here was taken at one moment. Until then the risk is a sentence, not a check,
#: and saying so is better than a guard that would have read as one.


def class_members(players_db: dict, source_season, class_year) -> Optional[int]:
    """How many players of `class_year` the player database holds, or None if unanswerable.

    A PLAYER'S CLASS IS `source_season - years_exp`, which is the only derivation available and
    needs no field nobody publishes. A class AHEAD of the capture's season lands on a negative
    experience, which no row can carry -- so the count is 0 by construction rather than by
    absence, and that distinction is what `class_coverage` below turns into a sentence.

    None, not 0, when the season or the database is missing: "nobody told me which season this
    is" and "this class has no players" are different facts and a consumer must be able to tell
    them apart (`#187`).
    """
    try:
        season = int(str(source_season))
        year = int(str(class_year))
    except (TypeError, ValueError):
        return None
    if not players_db:
        return None
    want = season - year
    return sum(1 for row in players_db.values()
               if (row or {}).get("years_exp") is not None
               and int((row or {}).get("years_exp")) == want)


def class_coverage(players_db: dict, source_season, class_year) -> dict:
    """Whether the sources have fed anything about this rookie class yet, and what follows.

    `{class_year, source_season, players, arrived, why}`. `arrived` is THREE-VALUED in effect:
    True, False, or None alongside a `why` that says the question could not be asked at all.

    THE CONSUMER OF THIS IS A RE-EVALUATION CONDITION, not a warning. Nothing is wrong while a
    class has not arrived; what the surfaces gain is a sentence saying that the slot price is
    the whole of what is knowable, and a named moment at which it stops being so.
    """
    n = class_members(players_db, source_season, class_year)
    if n is None:
        return {"class_year": class_year, "source_season": source_season, "players": None,
                "arrived": None,
                "why": WHY_CLASS_COVERAGE_UNKNOWN.format(year=class_year or "unnamed")}
    if n:
        return {"class_year": class_year, "source_season": source_season, "players": n,
                "arrived": True,
                "why": WHY_CLASS_HAS_ARRIVED.format(n=n, year=class_year)}
    return {"class_year": class_year, "source_season": source_season, "players": 0,
            "arrived": False,
            "why": WHY_CLASS_HAS_NOT_ARRIVED.format(year=class_year)}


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


# ---------------------------------------------------------------------------
# `#451b`. WHERE A PICK SITS AMONG PLAYERS, AND WHY IT IS NOT A BOARD RANK.
#
# The owner asked for the pick to be valued "in the context of player value". The obvious
# reading -- put it on the draft board and let the engine rank it -- was BUILT AND MEASURED
# AGAINST THE REAL UNIVERSE, twice, and it does not work. Both arms, one process, the owner's
# 16-team league, nothing drafted, production inputs:
#
#   ONE ROW (the queue head alone, priced 83)
#       the 1.01 lands at row 301 of 1862, bpa 0.0, basis `pool_truncated`
#       WHY: `replacement_levels` prices a position against its own remaining supply, so a
#       one-row position IS its own replacement level. 83 - 83 = 0. A queue of one has no
#       replacement by construction, and the engine says so correctly.
#
#   THE WHOLE REMAINING LADDER (64 rows, 48 priced 83..2)
#       the 1.01 lands at row 88 of 1925, bpa 81.0, basis `live_starter_demand`
#       the VOR is now right -- the 48th of 64 picks really is worth about 2 -- and the rank
#       is still wrong, because 81.0 is 81 points of TRADE VALUE against a board whose top
#       rows carry hundreds of points. That is `#152`, stated in this engine's own module
#       docstring: "a trade_value VOR is in trade_value units... one number line is NOT one
#       unit". Depth below the league's placeholder demand also makes the engine report
#       `pool_truncated`, correctly: 12 priced slots against a demand of 48.
#
# AND THE UNITS CANNOT BE BRIDGED. `draft_room` has already measured the conversion and
# rejected it: mean |bpa - trade_value| = 11.7, max divergence 63.0, correlation 0.829
# (M Nabers bpa 18.0 vs trade_value 81.0). `#56` forbids inventing the magnitude that would
# close that gap. A draft pick has no points projection -- not a missing one, a nonexistent
# one, since a pick scores nothing -- so there is no number to put it on the points line with.
#
# WHAT IS LEFT IS THE ONE COMPARISON THAT IS ALREADY IN ONE UNIT. The chart prices named
# players too, on the same 0-100 scale as the picks, and that comparison needs no conversion:
#
#       Rookie Pick 1.01   83    5 named players priced above it, of 157
#       Rookie Pick 1.02   40   36
#       Rookie Pick 1.12   19   91
#       Rookie Pick 2.01   18   95
#       Rookie Pick 3.01    9  134
#
# That is what a surface places. It is NOT a board rank and must never be rendered as one.

#: `data_merger`'s own spelling for a chart row that is a person rather than a pick. The chart
#: carries three: `player`, `rookie_pick_slot`, `future_pick` -- and a SECOND source spells its
#: pick rows `pick`, so the filter is written as "is a player", never as "is not a pick".
PLAYER_ASSET = "player"

#: What the pick's row wears where a player's row wears a position. NOT a real position and
#: deliberately not one of `player_universe.FANTASY_POSITIONS`: a pick that rendered as "K"
#: here would be the exact confusion this whole item exists to remove.
PICK_POSITION = "PICK"

#: Why the comparison is in the chart's unit and not the board's. Travels with the number, so a
#: reader cannot mistake "5 named players above it" for "6th on your draft board" (`#346`).
WHY_NOT_A_BOARD_RANK = (
    "This counts the chart's own named players, on the chart's own 0-100 scale -- the one "
    "comparison that needs no conversion. It is not a draft-board rank: the board ranks "
    "projected points, a pick has none, and this engine has already measured that the two "
    "scales do not convert."
)


#: Why a column of these prices may be ADDED, and what the sum is not. `#451d` first reached
#: for `WHY_NOT_A_BOARD_RANK` here and that was wrong in a way worth recording: that sentence
#: is written for a panel that sits beside a draft board, and it explains "this is not a
#: board rank" on a page that shows no board rank at all. A reason borrowed into a context it
#: was not written for is `#399`'s shape -- it outlives its own subject.
WHY_PICKS_ADD = (
    "Every row here is the same vendor's price from the same chart, which is the scale a "
    "trade-value chart is published to be added on. The sum is dynasty asset value, not this "
    "league's points, and it covers only the picks that chart prices."
)


def named_above(merger, value: Optional[int]) -> Optional[dict]:
    """How many NAMED PLAYERS the chart prices above `value`, in the chart's own unit.

    `{"above": n, "of": total, "why": WHY_NOT_A_BOARD_RANK}`, or None when there is nothing to
    compare against -- no chart, no player rows, or an unpriced slot. None rather than a zero,
    because "no player is priced above it" and "nothing could be compared" are the two readings
    `#187` exists to keep apart, and here the first is a real and meaningful answer.
    """
    if value is None:
        return None
    rows = getattr(merger, "trade_values", None)
    if rows is None or getattr(rows, "empty", True) or "asset_type" not in rows:
        return None
    players = rows[rows["asset_type"].astype(str) == PLAYER_ASSET]
    if players.empty:
        return None
    return {"above": int((players["value"].astype(float) > float(value)).sum()),
            "of": int(len(players)),
            "why": WHY_NOT_A_BOARD_RANK}


# ---------------------------------------------------------------------------
# `#451c`. THE SECOND RANKING, which the owner ruled for on 2026-12-26.
#
# `#451b` measured why the pick cannot join the board's own ordering: the board ranks projected
# POINTS and a pick has none, so the two scales share no line. The owner's answer was to add a
# SECOND ordering rather than drop the question, and the measurement says that is worth doing --
# this is not the board restated in other numbers.
#
# MEASURED on the owner's 16-team league, nothing drafted, production inputs:
#
#     the chart prices ALL TWELVE of the board's top twelve
#     the 1.01 at 83 lands SECOND of thirteen, between Bijan Robinson (84) and JSN (81)
#     the two orderings DISAGREE ON 34 OF 66 PAIRS -- 52%
#
#     board #1  Jahmyr Gibbs          313.3 points   chart 80
#     board #2  Christian McCaffrey   311.1 points   chart 40   <- the chart's LAST of twelve
#     board #3  Bijan Robinson        308.6 points   chart 84   <- the chart's first
#
# A 52% pair-flip rate is the whole argument for the panel. The chart is DYNASTY ASSET VALUE and
# the board is THIS SEASON'S PROJECTED POINTS under this league's own scoring, so a 29-year-old
# running back near the top of one is near the bottom of the other. Neither is wrong. The owner's
# standing rule is "other valid options, at what cost", and a second opinion that disagrees with
# the first half the time is exactly that.

#: Why the panel is worth a reader's attention, and what it is NOT. Carries the MEASURED
#: disagreement rather than asserting one, because a panel that merely restated the board in
#: other numbers would deserve to be cut (`#338`: the page places this, it does not count it).
WHY_TWO_ORDERINGS = (
    "This chart is dynasty asset value; the board is this season's projected points under your "
    "league's own scoring. They are different questions, so neither ordering corrects the "
    "other -- and the pick can only be ranked here, because a draft pick has no points "
    "projection at all."
)

#: Why a board candidate can be missing a chart price. The board admits a player on five
#: separate grounds (`draft_room._admits_to_pool`) and a trade-value chart is only one of them,
#: so an IDP or a deep bench arm reaches the board priced on points and nothing else. `#187`:
#: the row stays and says so, rather than being dropped from a ranking it belongs in.
WHY_NO_CHART_PRICE = (
    "this chart does not price this player, so he cannot be placed on it. He is on the board "
    "on other evidence -- a points projection -- which is a different question, not a worse "
    "answer."
)


class ChartRow(NamedTuple):
    """One asset on the chart's own scale: a board candidate, or the pick itself.

    `board_rank` is 1-based and None for the pick, which has no board rank BY CONSTRUCTION --
    that is the fact this whole panel exists to work around, and a 0 there would read as "best
    on the board" (`#187`).
    """
    name: str
    position: str
    value: Optional[int]
    is_pick: bool = False
    board_rank: Optional[int] = None
    why: Optional[str] = None


def chart_price(merger, name: str, position: Optional[str] = None) -> Optional[int]:
    """What THIS chart prices one named player at, or None.

    READS `trade_values` DIRECTLY, the way `pick_value` and `named_above` do, and NOT through
    `merge_player` -- which is the opposite of what `#126` usually asks for, so here is the
    measurement that forces it.

    `merge_player` resolves across every loaded frame, and `set_league_format` selects a
    different rankings export, so a player's resolved `trade_value` MOVES with the league's
    format hint while a pick's does not:

        hint                      Bijan   CMC    1.01   2.01   chart rows
        none                        99     47      83     18      215
        standard / superflex        71     30      83     18      215
        ppr / superflex             99     47      83     18      215
        standard / 1qb             100     42      83     18      215

    The pick row never moves because `pick_value` reads one committed chart by exact name. So
    a panel that priced its players through `merge_player` and its pick through `pick_value`
    would put two different charts in one column -- `#204`'s shape, inside a single table, and
    invisible because every number looks reasonable. Both sides read the same 157 rows here.

    `position` is accepted and deliberately unused: the chart keys on name alone, and taking
    the argument keeps the call sites honest about what they have rather than inviting a
    second lookup that does use it.
    """
    rows = getattr(merger, "trade_values", None)
    if rows is None or getattr(rows, "empty", True) or "norm_name" not in rows:
        return None
    want = dm.normalize_name(str(name))
    hit = rows[(rows["norm_name"] == want)
               & (rows["asset_type"].astype(str) == PLAYER_ASSET)]
    if hit.empty:
        return None
    try:
        return int(hit.iloc[0]["value"])
    except (TypeError, ValueError):
        return None


def alongside(merger, candidates, asset: Optional[PickAsset]) -> Optional[dict]:
    """The board's candidates and the queue head, ranked together on the CHART's scale.

    `candidates` is the board's own list, in the board's own order -- dicts with `name` and
    `position`, which is what `live_source.draft_board_from` already carries. THE ORDER IT
    ARRIVES IN IS THE BOARD'S and is recorded as `board_rank`; this function re-orders a COPY
    and never the caller's list (`#391`).

    Returns None when there is no pick to place -- no arrangement, no chart, an unpriced slot --
    because the panel's entire reason for existing is the asset that cannot be ranked any other
    way. A chart ranking of players alone is the board's job.

    `disagreements`/`pairs` are MEASURED here, not asserted in prose: a panel that ordered the
    board's candidates the same way the board does would be a second rendering of one fact
    (`#438`), and the only honest way to know is to count the flips.
    """
    if asset is None or asset.value is None:
        return None
    rows = []
    for rank, cand in enumerate(list(candidates or []), 1):
        name = str((cand or {}).get("name") or "")
        if not name:
            continue
        position = (cand or {}).get("position") or None
        value = chart_price(merger, name, position)
        rows.append(ChartRow(name=name, position=str(position or "?"), value=value,
                             board_rank=rank,
                             why=None if value is not None else WHY_NO_CHART_PRICE))
    if not rows:
        return None
    pick = ChartRow(name=asset.display, position=PICK_POSITION, value=int(asset.value),
                    is_pick=True)
    priced = [r for r in rows if r.value is not None]
    # THE FLIP COUNT, over the priced rows only -- an unpriced row has no place on this scale
    # and pairing it with one would be comparing a number with an absence.
    pairs = flips = 0
    for i, a in enumerate(priced):
        for b in priced[i + 1:]:
            pairs += 1
            if (a.board_rank < b.board_rank) != (a.value > b.value):
                flips += 1
    ordered = sorted(priced + [pick], key=lambda r: -r.value)
    return {
        "rows": [dict(r._asdict()) for r in ordered],
        # THE UNPRICED ROWS TRAVEL SEPARATELY, in the BOARD's order, because they have no place
        # in a ranking by price and sorting them to the bottom would read as "worth least"
        # (`#346`). They are listed so a reader can see who the panel could not place.
        "unplaced": [dict(r._asdict()) for r in rows if r.value is None],
        "pick_rank": next(i for i, r in enumerate(ordered, 1) if r.is_pick),
        "of": len(ordered),
        "disagreements": flips,
        "pairs": pairs,
        "why": WHY_TWO_ORDERINGS,
        "dated": asset.dated,
    }
