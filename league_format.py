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


def get_format_override(league_id: str) -> Optional[str]:
    """None means no override — treat the league as standard (normal week-to-week management)."""
    return _load_all().get(league_id)


@store_io.atomic(lambda *a, **k: FORMATS_PATH)
def set_format_override(league_id: str, format_value: Optional[str]) -> None:
    """Pass None or STANDARD to clear the override."""
    data = _load_all()
    if not format_value or format_value == STANDARD:
        data.pop(league_id, None)
    else:
        data[league_id] = format_value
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


def removes(league_id: str | None, question: str) -> Optional[str]:
    """The reason `question` is not live for this league, or None if it is live.

    None means the question stands -- a room asks this to decide whether its own
    headline is answerable, and `#187` makes the two cases different objects rather
    than a falsy string.
    """
    return format_state(league_id).removed.get(question)
