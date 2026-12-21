"""Peer-relative depth rating -- Strong/Average/Weak/None, shared by every surface that needs
to say "how does this team's depth at this position compare to the rest of the league."

First built inside the Trade Calculator (app.py's own `_depth_label` closure); extracted here
(per Fable's League design review, finding F3) so the League Depth Map consumes the exact same
judgment instead of growing a second, independently-tuned opinion that could quietly drift
from this one. Thresholds are unchanged from the original -- relocated, not re-derived or
re-validated.
"""

from __future__ import annotations

from typing import NamedTuple, Optional

# Unchanged from the original Trade Calculator closure: >=1.3x the league-average at this
# position is Strong, <=0.7x is Weak, otherwise Average. Not re-tuned here.
_STRONG_RATIO = 1.3
_WEAK_RATIO = 0.7

# THE LABEL VOCABULARY, BOUND ONCE. Every one of these strings used to be hand-copied at each
# consumer -- the "no rostered players" one in four separate places (this module, two app.py
# sites, lineup_readiness) -- and they failed ASYMMETRICALLY under a rename: the two membership
# tests would go quietly silent (nothing matches, no thin position ever flagged again) while
# the Trade Calculator's own _DEPTH_RANK lookup would silently RECLASSIFY every empty position
# room as "Average", i.e. as measured mid-league depth. A rename must break loudly or not at
# all, so the producer names the vocabulary and every consumer imports it. Note the docstring
# above this module's own code wrote the em dash as an ASCII "--" and so already disagreed
# with the string it was describing; that is exactly the drift this closes.
STRONG = "Strong"
AVERAGE = "Average"
WEAK = "Weak"
NO_PLAYERS_LABEL = "None — no rostered players here"

#: Every label depth_label can return. None is NOT in here on purpose -- it is the absence
#: state ("cannot be measured"), not a rating, and a consumer that maps it to a rating is the
#: defect this vocabulary exists to make visible.
LABELS = (STRONG, AVERAGE, WEAK, NO_PLAYERS_LABEL)

#: The two labels that mean "this position room is a problem" -- shared by every surface that
#: flags thin positions, so "thin" cannot come to mean different things on two screens.
THIN_LABELS = (WEAK, NO_PLAYERS_LABEL)


#: WHAT A RATING WAS MADE ON (`#439`). `depth_rating` compares VALUE when every team's cell at
#: this position carries one, and falls back to HEADCOUNT when any of them does not -- and the
#: two are not the same claim. A room called Average on value is a room priced and found
#: ordinary; a room called Average on headcount is a room counted, with its prices unknown.
#: Measured on the committed capture: of six rooms, four were rated on value and two on count,
#: and the page drew all of them identically.
BASIS_VALUE = "value"
BASIS_COUNT = "headcount"
#: No rating was made, so nothing was used to make one. Paired with a label of `None`.
BASIS_NONE = ""


class Rating(NamedTuple):
    """`(label, why, basis)` -- the verdict, why there is none, and what it was made on."""
    label: Optional[str]
    why: str
    basis: str


def depth_rating(cell: dict, peer_cells: list[dict]) -> Rating:
    """The rating, the REASON when there is not one, and WHAT IT WAS MADE ON.

    `#438`. `depth_label` returned a bare `None` for "there is no basis to rate this", and
    `None` is a real third answer that this file's own `LABELS` comment already insists on:
    "it is the absence state (cannot be measured), not a rating, and a consumer that maps it
    to a rating is the defect this vocabulary exists to make visible."

    Every consumer dropped it anyway, because a bare `None` carries nothing to show. The
    Roster room rendered an unratable position EXACTLY like a healthy one -- no badge either
    way -- so a reader met a kicker room nothing could rate and read it as fine (`#187`).

    THE REASON IS DECIDED HERE because the branch that produces it is here. A caller
    re-deriving "was there no peer data, or was the average zero?" would be a second copy of
    this function's own control flow (`#126`).

    `cell`: `{"count": int, "value": Optional[float]}` for the team/position being rated.
    `peer_cells`: the same shape for every team at this position, this team's own cell
    included -- matching the original's "average over every team, self included" behaviour.
    """
    if not peer_cells:
        return Rating(None, "no team in this league has a cell at this position, so there "
                      "is nothing to compare against -- and an absolute cutoff would mean "
                      "nothing, since a 2-team best-ball league and a 14-team dynasty league "
                      "have very different normal depth", BASIS_NONE)
    if cell["count"] == 0:
        # AN EMPTY ROOM NEEDS NO COMPARISON, so nothing was used to rate it and it would be
        # wrong to claim either basis. The label says the whole of what is known.
        return Rating(NO_PLAYERS_LABEL, "", BASIS_NONE)
    use_value = cell["value"] is not None and all(c["value"] is not None for c in peer_cells)
    avg = (sum(c["value"] for c in peer_cells) if use_value else sum(c["count"] for c in peer_cells)) / len(peer_cells)
    if not avg:
        return Rating(None, (
            "every team in this league measures zero at this position, so there is no league "
            "average to rate against. This is an unmeasured room, not a healthy one" +
            (" -- no source prices anyone here" if use_value else
             " -- no team rosters anyone here")), BASIS_NONE)
    ratio = (cell["value"] if use_value else cell["count"]) / avg
    return Rating(STRONG if ratio >= _STRONG_RATIO else WEAK if ratio <= _WEAK_RATIO else AVERAGE,
                  "", BASIS_VALUE if use_value else BASIS_COUNT)


def depth_label(cell: dict, peer_cells: list[dict]) -> Optional[str]:
    """The label alone. ELEVEN CALLERS READ THIS and none of them wanted a tuple, so `#438`
    left the signature exactly as it was and put the reason on `depth_rating` beside it.

    Returns STRONG / AVERAGE / WEAK / NO_PLAYERS_LABEL (the team has zero players at this
    position) / None (there is no basis to rate it -- ask `depth_rating` for why)."""
    return depth_rating(cell, peer_cells)[0]
