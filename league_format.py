"""
Manual league format override — Best Ball and Chopped mode.

Sleeper's public API reliably exposes dynasty/keeper/redraft via
settings.type (see sleeper_client.league_format_summary), which has been
used since early in this project without issue. Best Ball and "Chopped"
(a newer, elimination-style Sleeper mode: no 1v1 matchups, the whole field
competes each week, the lowest scorer is eliminated and their roster hits
waivers, trades disabled) are a different matter — their exact API
encoding hasn't been verified against a live league in this dev environment,
so rather than guess a field name and risk silent misdetection, this is a
manual, explicit, per-league override the user sets themselves. Always
correct regardless of what Sleeper's actual field turns out to be.

Keyed by league_id (a property of the league itself), not by Sleeper user
like league_prefs.py's display ordering/archiving.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import NamedTuple, Optional
import player_universe as pu
import store_io


FORMATS_PATH = Path("data/league_formats.json")

STANDARD = "Standard"
BEST_BALL = "Best Ball"
CHOPPED = "Chopped"
FORMAT_OPTIONS = (STANDARD, BEST_BALL, CHOPPED)

# Strategic guidance injected into the debate context when a league is marked
# as one of these — not just a label, since the reasoning genuinely differs.
FORMAT_GUIDANCE = {
    BEST_BALL: (
        "This league is BEST BALL: your highest-scoring eligible lineup is selected automatically "
        "each week — there is no start/sit decision, and typically no waivers or trades either "
        "(rosters are usually locked after the draft). Most week-to-week roster-management questions "
        "don't apply here. If asked one anyway, say so plainly rather than inventing a start/sit call "
        "that doesn't exist in this format, and redirect toward what's actually decidable: draft-day "
        "roster construction, depth at each position, and bye-week/stacking coverage across your "
        "*whole* roster (since every rostered player can produce a scoring week, not just starters)."
    ),
    CHOPPED: (
        "This league is CHOPPED: there are no 1v1 matchups — every team competes against the entire "
        "field each week, and the single lowest scorer is ELIMINATED, their full roster dumped onto "
        "waivers. Trades are disabled in this format — never suggest or evaluate a trade here. "
        "Start/sit calls should weight floor and safety over ceiling more than in a normal league: "
        "surviving one bad week against the whole field matters more than a boom week against one "
        "opponent, since elimination is about not being dead last, not about outscoring a specific "
        "team. Treat 'standing' as distance from the elimination cutoff, not win-loss record. Because "
        "eliminated teams' full rosters hit waivers at once (not a gradual drip), the free-agent pool "
        "can shift sharply week to week — weigh that when reasoning about pickups."
    ),
}


def _load_all() -> dict:
    # #102: atomic, locked, and no longer able to turn a torn read into an empty store
    # that the next write persists -- see store_io's own docstring for the measurement.
    return store_io.read(FORMATS_PATH, {})


def _save_all(data: dict) -> None:
    store_io.write(FORMATS_PATH, data)


def _entry(data: dict, league_id: str) -> dict:
    """One league's manual facts, read from EITHER shape (`#450`).

    This store was `{league_id: "Chopped"}` -- a bare string -- for as long as the format was
    the only manual fact about a league. A second, INDEPENDENT axis arrived with `#450`, so a
    league can now carry a dict. Both shapes are read rather than migrated, because `app.py`
    still writes the old one and a migration that only one of two writers knows about is how
    `#446` produced two stores that could not see each other.
    """
    got = data.get(str(league_id))
    if isinstance(got, str):
        return {"format": got}
    return dict(got or {})


def get_format_override(league_id: str) -> Optional[str]:
    """None means no override — treat the league as standard (normal week-to-week management)."""
    return _entry(_load_all(), league_id).get("format")


@store_io.atomic(lambda *a, **k: FORMATS_PATH)
def set_format_override(league_id: str, format_value: Optional[str]) -> None:
    """Pass None or STANDARD to clear the override."""
    data = _load_all()
    entry = _entry(data, league_id)
    if not format_value or format_value == STANDARD:
        entry.pop("format", None)
    else:
        entry["format"] = format_value
    _write_entry(data, league_id, entry)
    _save_all(data)


def _write_entry(data: dict, league_id: str, entry: dict) -> None:
    """Store one league's facts in the NARROWEST shape that holds them.

    A league with only a format keeps the bare string `app.py` has always written, so nothing
    this item does makes the file unreadable to the program it is shared with. The dict appears
    only when there is a second fact to hold.
    """
    key = str(league_id)
    entry = {k: v for k, v in entry.items() if v}
    if not entry:
        data.pop(key, None)
    elif set(entry) == {"format"}:
        data[key] = entry["format"]
    else:
        data[key] = entry


# ---------------------------------------------------------------------------
# `#492`. WHAT THIS TEAM IS TRYING TO DO IN THIS LEAGUE.
#
# THE THIRD INDEPENDENT AXIS IN THIS STORE, and it is here rather than in a module of its own
# for `#446`'s reason: two stores holding facts about one league cannot see each other, and
# this one already holds two such facts with `_entry`/`_write_entry` built to carry more.
#
# IT IS THE SECOND THING IN THIS APP THAT IS THE OWNER'S OPINION RATHER THAN HIS DATA, and
# `server.WRITES` says of the first -- `claim_standing.accept` -- that it is "the only row here
# that is their opinion rather than their data". It is not the only one any more. Sleeper
# cannot report this, no provider sells it, and no amount of looking at a roster derives it: a
# 6-6 team holding young assets is contending or rebuilding depending entirely on what its
# manager intends. That is why it is ASKED rather than inferred, and why an unset plan has to
# read as "nobody has said" instead of as a default (`#187`).
#
# WHY THE WORDS ARE THESE THREE. They are the dynasty vocabulary the owner used -- "contending
# in this league and rebuilding in that one" -- plus the middle state both of those leave out.
# "Retooling" rather than "Balanced" on purpose: the engine already has a board mode called
# `balanced` and a plan sharing its name would make two different facts one word (`#70`).
CONTENDING = "Contending"
RETOOLING = "Retooling"
REBUILDING = "Rebuilding"
TEAM_PLANS = (CONTENDING, RETOOLING, REBUILDING)

#: What each word means, in football rather than in code. A page PLACES these and does not
#: write its own (`#338`).
#:
#: THE ENGINE HALF IS DELIBERATELY NOT HERE. Which board mode each plan reaches is a fact about
#: `draft_room`, and this module knows nothing about the engine and must not start to -- it is
#: imported by `app.py`, by the pages and by the server, none of which should pull the engine
#: in to read a stored string. `live_source` owns the translation, beside the call it steers.
PLAN_MEANS = {
    CONTENDING: (
        "You are trying to win this season. The player who helps the lineup now is worth more "
        "to you than the one who will be better in two years."
    ),
    RETOOLING: (
        "You are neither all-in nor tearing down. Take the best player available and let how "
        "late it is decide how much future you are buying."
    ),
    REBUILDING: (
        "You are trading this season for the next two. Growth matters more than this year's "
        "production, and whether a player fits the lineup you are currently fielding matters "
        "least of all."
    ),
}

#: Why an unset plan is an absence rather than a default (`#187`).
WHY_NO_PLAN = (
    "Nobody has said what you are doing in this league. Sleeper cannot report it and no "
    "ranking sells it -- a 6-6 team holding young assets is contending or rebuilding depending "
    "entirely on what its manager intends -- so it is asked rather than guessed."
)

#: WHAT A PLAN DOES NOT REACH, stated on the page that offers it. Every room could in
#: principle read a team horizon; exactly one of them can act on it today without a magnitude
#: nobody has argued for (`#56`), so the others say so rather than implying more.
WHAT_A_PLAN_STEERS = (
    "This steers the Draft Room's board and nothing else yet. The Roster and Matchup rooms "
    "answer about this week, and making them weight a young player over a better one needs a "
    "number nobody has argued for -- so they show the plan and do not act on it."
)


def get_team_plan(league_id: str | None) -> Optional[str]:
    """Which plan the owner has set for this league, or None if he has not set one.

    None is a real answer and not a failure: `WHY_NO_PLAN` is the sentence that goes with it.
    A stored value this module no longer recognises reads as None for `set_format_override`'s
    own reason -- a value nothing can interpret reaches a consumer as a silent no-op and looks
    exactly like "nothing set".
    """
    if not league_id:
        return None
    got = _entry(_load_all(), league_id).get("plan")
    return got if got in TEAM_PLANS else None


@store_io.atomic(lambda *a, **k: FORMATS_PATH)
def set_team_plan(league_id: str, plan: Optional[str]) -> None:
    """Pass None to clear, or one of `TEAM_PLANS`.

    A plan this app cannot interpret is REFUSED rather than stored, which is the rule both
    other setters in this module follow and for the same reason.
    """
    if plan is not None and plan not in TEAM_PLANS:
        raise ValueError(f"{plan!r} is not one of {TEAM_PLANS}")
    data = _load_all()
    entry = _entry(data, league_id)
    if plan:
        entry["plan"] = plan
    else:
        entry.pop("plan", None)
    _write_entry(data, league_id, entry)
    _save_all(data)


# ---------------------------------------------------------------------------
# #442. WHAT A SPECIAL FORMAT REMOVES, and who said so.
#
# Everything below was lifted out of `app.py`'s render path, where it was
# unreachable without importing Streamlit (`#338`, `#411`). Two facts lived
# inside widget arguments: WHICH formats Sleeper detects (a `help=` string on
# the selectbox) and THAT the label is the owner's word rather than Sleeper's
# (a comment plus a prose paragraph in the debate-context builder). Both are
# facts about the domain, not about a page, and the served rooms need them --
# until this item, NO served room could read any of it, because `app.py` was
# the only importer of this module.

DETECTED = "detected"   # Sleeper's own answer, from settings.type
USER_SET = "user-set"   # the owner chose it; Sleeper does not reliably say

#: Why Best Ball and Chopped are typed in by hand while the others are not.
#: Was the `help=` on `app.py`'s selectbox. Stated once, placed by any surface
#: that offers the choice.
WHY_MANUAL = (
    "Dynasty, Keeper and Redraft are detected from Sleeper. Best Ball and Chopped are not "
    "reliably exposed by its API, so they are set by hand here -- which means this one rests "
    "on it having been set correctly, unlike every other fact about the league."
)

#: Why the label has to travel with its provenance wherever it is shown beside
#: detected facts. Was a comment at `app.py:1809` and a paragraph it appended to
#: the debate context; the comment called this "the highest-consequence user
#: override in this app", which is the argument for the paragraph existing at all.
WHY_PROVENANCE_TRAVELS = (
    "Every other field describing a league is Sleeper's own answer. Shown as a bare peer of "
    "\"Dynasty\" this reads as one more detected fact, which is the one thing it is not."
)

# The questions a special format REMOVES, each absence carrying its reason (`#187`).
#
# NOT a second description of what these formats ARE -- `FORMAT_GUIDANCE` above is
# that, written as prose for a debate chair, and `#126` forbids a second copy. This
# names something `FORMAT_GUIDANCE` does not: WHICH QUESTION A ROOM ASKS stops having
# an answer. A page cannot act on a paragraph; it can act on "this room's question is
# not live in this format, and here is the sentence saying why".
NO_LINEUP_DECISION = "no_lineup_decision"
NO_OPPONENT = "no_opponent"
NO_TRADES = "no_trades"

REMOVED_BY = {
    BEST_BALL: {
        NO_LINEUP_DECISION: (
            "Best Ball picks your highest-scoring eligible lineup automatically, so there is no "
            "start/sit decision for a cost to be measured against."
        ),
        NO_TRADES: (
            "Best Ball rosters are usually locked after the draft -- no waivers, no trades."
        ),
    },
    CHOPPED: {
        NO_OPPONENT: (
            "Chopped has no 1v1 matchups: every team competes against the whole field each week "
            "and the lowest scorer is eliminated, so there is no single opponent to compare with."
        ),
        NO_TRADES: (
            "Trades are disabled in Chopped."
        ),
    },
}


class FormatState(NamedTuple):
    """The special-format claim a surface places: the label, who said it, what it removes.

    `label` is "" when no override is set -- NOT "Standard". The selectbox needs a
    selected option and turns the absence into `STANDARD` for that purpose, but a page
    reporting what a league IS must not print "Standard" as though it had been measured:
    the honest reading of no override is that nobody has said, and `removed` is empty
    because an unset toggle removes nothing.
    """
    label: str
    provenance: str
    why_manual: str
    removed: dict


def format_state(league_id: str | None) -> FormatState:
    """The one home for "does this league carry a special format, and what does it cost".

    Takes a league_id rather than a league dict on purpose: this fact is not IN the
    league payload, which is exactly why it is typed in by hand. Returns an empty-label
    state for None so a caller with no league selected needs no special case.
    """
    label = get_format_override(league_id) if league_id else None
    if not label or label == STANDARD:
        return FormatState("", "", WHY_MANUAL, {})
    return FormatState(str(label), USER_SET, WHY_MANUAL, dict(REMOVED_BY.get(label, {})))


# ---------------------------------------------------------------------------
# `#450`. A SLOT THAT IS NOT A POSITION.
#
# The owner's 16-team league runs KICKER SLOTS AS PLACEHOLDERS FOR 2027 ROOKIE PICKS, in the
# take order. Sleeper has no way to say that -- the slot code is `K` and the API is telling the
# truth about what it is -- so, like Best Ball and Chopped, it is a manual per-league fact.
# The owner ruled on 2026-12-25 that it belongs here rather than in a new pseudo-position.
#
# NOT A FOURTH `FORMAT_OPTIONS` ENTRY, and this is the design, not a shortcut. That list is
# single-choice, and these axes are INDEPENDENT: a Chopped league can also run kicker slots as
# pick placeholders, and a single list would make the owner choose which truth to record.
#
# WHAT IT IS FOR. `league_usable_positions` expands `roster_positions`, so `K` is a real
# position to this engine: `holes_from` reports an empty K slot as a structural hole, which
# renders as "No K on the roster" when what is missing is 2027 picks. The alarm is accidentally
# right and the VALUE behind it is wrong -- the engine would price actual kickers into those
# slots. Measured at `#450`: 13 kickers carry a trade value in the committed baseline, and not
# one of them is a draft pick.

#: THE LEGACY TOKEN, and it is read rather than migrated (`#446`). `#450` stored the
#: ARRANGEMENT ("kickers stand in") where `#451b` stores the SLOT ("K"), because the owner's
#: ruling generalised past kickers:
#:
#:     "ask up front, is any position actually a replacement placeholder for rookies... in case
#:      it's team defenses, or kickers, or an idp player in a league that doesn't use idp
#:      players, or anything else. clean replacement, and what is being replaced with the
#:      rookies"
#:
#: A named arrangement per combination cannot express that -- it would need one constant per
#: position, each carrying the same sentence with a different word in it, which is `#126`'s
#: defect written out longhand. So the stored value is the slot label itself, and anything
#: already saved under the old token still reads.
K_AS_PICKS = "k_as_picks"

#: Old stored value -> the slot it meant. A league saved before `#451b` keeps working without a
#: migration, which is deliberate: a migration only one of two writers knows about is how
#: `#446` produced two stores that could not see each other.
LEGACY_ARRANGEMENTS = {K_AS_PICKS: "K"}

#: Why an empty placeholder slot is not a missing player, with the slot's own name in it.
#:
#: A TEMPLATE RATHER THAN A MAP. `#450` wrote this sentence once per arrangement; with the slot
#: free to be any of nine positions that is nine copies of one sentence, and the ninth would
#: have drifted from the first.
PLACEHOLDER_SLOT_WHY = (
    "This league uses its {slot} slots as placeholders for rookie picks in the take order, so "
    "an empty one is a missing PICK, not a missing {slot} -- and what a {slot} is worth says "
    "nothing about what belongs there."
)

#: Why this is typed in rather than read. Same argument as `WHY_MANUAL` and deliberately NOT
#: the same sentence: that one is about a format Sleeper encodes unreliably, this one is about
#: a fact Sleeper cannot encode at all.
WHY_PLACEHOLDERS_ARE_MANUAL = (
    "Sleeper has no field for \"this slot is a placeholder\" -- it reports the slot code the "
    "league was built with, and that is a true answer to a different question. So this is set "
    "by hand, and the rooms believe it because you said it."
)

#: Why a FLEX slot cannot be the placeholder. `player_universe.FLEX_SLOT_POSITIONS` maps FLEX to
#: {RB, WR, TE} and IDP_FLEX to {DL, LB, DB}, so there is no population whose members fill only
#: that slot -- "the Nth FLEX taken" is not a sequence anyone drafts, because every RB, WR and
#: TE selection is also a candidate for it. The owner's rule needs a position, and `#187`
#: requires the refusal to say so rather than silently offering fewer options.
WHY_FLEX_CANNOT_STAND_IN = (
    "A flex slot holds several positions, so there is no \"Nth one taken\" to map onto the "
    "Nth pick -- the placeholder has to be a position whose selections are countable on their "
    "own."
)


def eligible_placeholder_slots(roster_positions) -> list:
    """Which of THIS league's slots could stand in for rookie picks, in roster order.

    DERIVED FROM THE LEAGUE, never a fixed list (`#126`, `#420`). The owner's league offers K;
    a league with an unused DL slot offers DL; a league with neither offers nothing, and a
    surface says that rather than showing a control with no options.

    `player_universe.FANTASY_POSITIONS` is the one home for "is this slot label a position",
    which is also what excludes BN / IR / TAXI and every flex code -- see
    `WHY_FLEX_CANNOT_STAND_IN` for why the flex exclusion is a rule and not an oversight.
    """
    seen, out = set(), []
    for slot in list(roster_positions or []):
        label = str(slot)
        if label in pu.FANTASY_POSITIONS and label not in seen:
            seen.add(label)
            out.append(label)
    return out


def get_placeholder_arrangement(league_id: str | None) -> Optional[str]:
    """Which SLOT LABEL stands in for rookie picks in this league, or None.

    Returns a position label ("K", "DEF", "DL"), translating the legacy arrangement token on
    the way out so one reader does not have to know both shapes.
    """
    if not league_id:
        return None
    got = _entry(_load_all(), league_id).get("placeholders")
    if not got:
        return None
    label = LEGACY_ARRANGEMENTS.get(str(got), str(got))
    return label if label in pu.FANTASY_POSITIONS else None


@store_io.atomic(lambda *a, **k: FORMATS_PATH)
def set_placeholder_arrangement(league_id: str, arrangement: Optional[str]) -> None:
    """Pass None to clear, or a position label to set.

    A slot label this app cannot interpret is REFUSED rather than stored, for
    `set_format_override`'s own reason: a stored value nothing can read reaches
    `placeholder_slots` as a silent no-op and looks exactly like "no arrangement set".

    WHETHER THIS LEAGUE HAS THAT SLOT is NOT checked here, and that is deliberate. This module
    is keyed by league_id precisely because the fact is not in the league payload -- it has no
    `roster_positions` to check against, and inventing a second source for them would be the
    `#126` defect. The caller that holds the league checks; `eligible_placeholder_slots` is the
    one home for the question.
    """
    label = LEGACY_ARRANGEMENTS.get(str(arrangement), arrangement) if arrangement else None
    if label is not None and label not in pu.FANTASY_POSITIONS:
        raise ValueError(f"{arrangement!r} is not a position that can stand in for picks")
    data = _load_all()
    entry = _entry(data, league_id)
    if label:
        entry["placeholders"] = label
    else:
        entry.pop("placeholders", None)
    _write_entry(data, league_id, entry)
    _save_all(data)


def placeholder_slots(league_id: str | None) -> dict:
    """`{slot_label: why}` for every slot in this league that is NOT a position.

    Empty for a league with no arrangement set, which is the honest reading: nobody has said
    these slots mean anything other than what Sleeper calls them.
    """
    label = get_placeholder_arrangement(league_id)
    return {label: PLACEHOLDER_SLOT_WHY.format(slot=label)} if label else {}


def placeholder_reason(league_id: str | None, slot_label: str) -> Optional[str]:
    """Why `slot_label` is not a position in this league, or None if it is one.

    None means the slot is a real position -- a caller asks this to decide whether its own
    claim about that slot stands, and `#187` makes the two cases different objects rather than
    a falsy string.
    """
    return placeholder_slots(league_id).get(str(slot_label))


def without_placeholder_slots(league_id: str | None, roster_positions) -> list:
    """`roster_positions` with this league's placeholder slots REMOVED.

    THE OVERRIDE IS WORTHLESS IF IT ONLY REACHES THE CLAIM. Measured at `#450`, on the owner's
    16-team league with three K slots, nothing drafted, the real universe and the league's own
    format set -- and RE-MEASURED at `#451b`, which found `#450`'s figures were produced by a
    probe that left `sleeper_basis` at its WEEKLY default while passing SEASON projections.
    That multiplies by 17 at exactly the positions Draft Sharks does not project, kickers among
    them, so `#450`'s "18 of the top 40" is the probe's own artifact. See `#451b`'s register
    entry for the correction and the production figures.

    WHAT SURVIVES THE CORRECTION is the reason this function exists: a kicker is still priced
    as a kicker in a league where no kicker belongs in those slots, whatever rank that lands at.
    `fills_required_slot` still sees slots only kickers are eligible for and ranks them as
    unopposed, and the VALUE behind the claim is still a kicker's.

    REMOVED RATHER THAN REMAPPED. Mapping them onto `BN` would hand the league extra bench
    seats it does not have, which trades a wrong valuation for a wrong roster size. What is
    true is that this league has twenty real starting slots and three placeholders, so the
    placeholders come out and the slot count comes down with them.
    """
    skip = set(placeholder_slots(league_id))
    return [slot for slot in list(roster_positions or []) if slot not in skip]


def placeholder_selections(picks, players_db, slot_label: str | None) -> list:
    """`[{ordinal, player_id, roster_id}]` for every placeholder selection, in take order.

    ONE WALK, AND IT IS THE ONE HOME FOR THE OWNER'S RULE (`#126`). "First kicker represents
    1.01, second kicker represents 1.02, etc" turns a count of placeholder-position selections
    into a pick identity, and two consumers need two different cuts of the same walk: the QUEUE
    wants how many have gone league-wide, and a ROSTER wants which of them are its own. Walking
    the picks twice would be two implementations of one rule, and `#52` records what a second
    copy of pick arithmetic costs when the copies drift.

    Ordinals are 1-based and league-wide, in the draft's own order, because that is what the
    owner's rule indexes. `pu.player_position` is the one home for a player's position; a pick
    whose player is not in `players_db` is SKIPPED rather than counted, since nothing can say
    whether it was a placeholder -- counting it would move every later ordinal by one and
    rename every pick after it.
    """
    if not slot_label:
        return []
    out, n = [], 0
    for pick in list(picks or []):
        pid = str((pick or {}).get("player_id") or "")
        info = (players_db or {}).get(pid)
        if not info:
            continue
        n += 1
        if pu.player_position(info) == str(slot_label):
            # `roster_id` is kept as Sleeper gave it AND as a string, because the two readers of
            # it disagree on type elsewhere in this app -- `league_config.team_count_with_basis`
            # records a history mixing `0` and `"0"` that read as two teams to one rule and one
            # roster to another. A caller compares with `str()` on both sides.
            out.append({"ordinal": n, "player_id": pid,
                        "roster_id": (pick or {}).get("roster_id")})
    return out


def placeholders_taken(picks, players_db, slot_label: str | None) -> list:
    """The ORDINALS of this league's placeholder selections, in take order.

    THE QUEUE'S WHOLE INPUT, and a projection of `placeholder_selections` rather than a second
    walk. It returns the ordinals rather than a count because `rookie_picks.held_by` needs to
    know WHICH of them a roster holds, and a bare count cannot say.
    """
    return [s["ordinal"] for s in placeholder_selections(picks, players_db, slot_label)]


def removes(league_id: str | None, question: str) -> Optional[str]:
    """The reason `question` is not live for this league, or None if it is live.

    None means the question stands -- a room asks this to decide whether its own
    headline is answerable, and `#187` makes the two cases different objects rather
    than a falsy string.
    """
    return format_state(league_id).removed.get(question)
