"""
Where the OWNER stands on a claim the front page is making.

`#447`. The owner's standing rule has governed every surface in this app except the one a
session starts on:

> "for any pick you make, there are going to be multiple valid options, which means that not
> taking the engine's #1 isn't inherently wrong"

The Matchup room serves it ("taking none of them is also valid -- the cost is what it costs,
not a verdict"); the Draft Room serves it by placing `necessity_label`, the engine's own word.
The CLAIM BAND served neither. It listed "no K on the roster" and "thin at RB" as tasks, with
no way to say "I have looked at that and I am choosing to live with it" -- so a roster the
owner had deliberately built stayed flagged forever, and the page read as a scolding rather
than as options. The owner's words, 2026-12-24:

> "not 100% agreeing with what the dashboard thinks is the most optimal variant is not
> inherently a wrong decision, so there should also be a manual override on a decision that it
> is recommending to let that be cleared out"

WHY THIS IS NOT `todo_log`, checked before it was written (`#126`, and `#446` is the item that
taught this project to look first). That module is the right SHAPE -- per league, archived with
a reason and a date, "never silently close or delete one", the user has final say -- and the
wrong SUBJECT. A todo is an objective someone CREATED, addressed by a stable small id. A claim
is DERIVED from the roster on every render and has no id to dismiss; it exists only as long as
the roster makes it true. Dismissing a todo retires a thing; accepting a claim does not make it
go away, and must not.

ACCEPTING A CLAIM DOES NOT HIDE IT. The claim is still true and still rendered -- what changes
is that it stops DEMANDING attention. That distinction is the whole design: a page that deleted
the row would be agreeing with the owner that the problem is gone, which is not what they said.
"""
from __future__ import annotations

import time
from datetime import datetime
from pathlib import Path
from typing import Optional

import store_io

STANDING_PATH = Path("data/claim_standing.json")

#: What the owner has said about a claim. `ACCEPTED` is the only standing a claim can be put
#: into today; the constant exists so a surface places the word rather than spelling it, and so
#: a second standing (deferred-until-a-date, say) has somewhere to go that is not a bare string.
ACCEPTED = "accepted"

#: What the owner is told they are doing, in the page's own words. Here rather than in a
#: builder because it is a statement about the DECISION, not about a layout (`#338`), and both
#: the control and the accepted row have to say the same thing (`#126`).
ACCEPTING_MEANS = (
    "Accepting this does not fix it and does not hide it \u2014 the claim stays on the page and "
    "stays true. It stops asking you to act, because you already decided."
)

WHY_IT_CAN_RETURN = (
    "If the shape of the problem changes \u2014 a position gets thinner, a different slot opens "
    "\u2014 that is a different claim, and it will ask again."
)


def _load_all() -> dict:
    return store_io.read(STANDING_PATH, {})


def _save_all(data: dict) -> bool:
    """Returns whether the bytes landed. `#446` is why this is a bool: `store_io.write` can
    decline, its docstring argues that declining in silence is the failure that looks handled,
    and `league_prefs` threw that verdict away for months."""
    return store_io.write(STANDING_PATH, data)


def signature(claim: dict) -> str:
    """A stable identity for ONE claim, so an acceptance lapses when the problem changes.

    THE FIELDS ARE THE ONES THAT MAKE IT A DIFFERENT PROBLEM, and the choice is the whole
    design of this module:

      hole   the positions, sorted. Signing a K when K and DEF were both empty leaves a
             DIFFERENT hole, and the owner never accepted that one.
      thin   the position AND the count. Accepting "thin at RB with 2" does not accept
             "thin at RB with 1" -- the room got worse and that is a new question.
      bye    the worst week AND how many starters are out in it. A week whose cost grows is
             not the week that was accepted.
      lineup WHO is flagged and at what TIER, as a set (`#459`). A different starter is a
             different question, and the same starter going Questionable -> Out is a worse
             one, so both change the signature. The WEEK is deliberately not in it: "I know
             he is on IR and I am carrying him" is the same decision next Sunday, and a
             signature carrying the week would expire every acceptance every seven days.

    WHAT IT DELIBERATELY DOES NOT NOTICE, stated because a signature's blind spots are the
    thing that bites: a thin room whose COUNT holds but whose quality falls (two replacement
    bodies instead of two starters) keeps its signature, so an acceptance survives it. The
    engine's own `label` is excluded on purpose -- it is a ratio band against a league mean
    that moves every week, so including it would expire acceptances for reasons that have
    nothing to do with this roster. The honest summary is that this tracks the SHAPE of a
    problem, not its severity.
    """
    kind = claim.get("kind")
    if kind == "hole":
        return "hole:" + ",".join(sorted(str(p) for p in (claim.get("positions") or [])))
    if kind == "thin":
        return f"thin:{claim.get('position')}:{claim.get('count')}"
    if kind == "bye":
        return f"bye:{claim.get('worst_week')}:{claim.get('starters_out')}"
    if kind in ("lineup", "watch"):
        # SORTED, so the feed's ordering cannot make one roster look like two problems -- the
        # same reason `hole` sorts its positions.
        # `#460`: `key`, NOT `player_id`. An empty slot has no player, so two of them shared
        # one `None:empty_slot` identity and collapsed into a single signature -- accepting one
        # empty slot would have accepted them all. The producer supplies one identity per flag.
        return f"{kind}:" + ",".join(sorted(
            f"{f.get('key') or f.get('player_id')}:{f.get('tier')}"
            for f in (claim.get("flags") or [])))
    # A kind this module has never seen gets an identity anyway, rather than a crash or a
    # silent collapse onto another claim's signature (`#187`: a missing case is not an empty
    # one). It simply will not be acceptable until someone teaches this function about it.
    return f"{kind}:unrecognised"


def accepted_for(league_id: str) -> dict:
    """`{signature: record}` for one league. Records carry their own reason and date."""
    got = _load_all().get(str(league_id)) or {}
    return {str(k): v for k, v in got.items() if (v or {}).get("standing") == ACCEPTED}


def accept(league_id: str, claim: dict, note: str = "") -> bool:
    """Record that the owner has decided to live with this claim. Returns whether it landed.

    The CLAIM is passed rather than a bare signature so the record keeps what was accepted in
    readable form. A stored signature nobody can read back is a decision with no reasoning
    attached, which is the thing this repo's register exists not to produce.
    """
    data = _load_all()
    league = dict(data.get(str(league_id)) or {})
    sig = signature(claim)
    league[sig] = {
        "standing": ACCEPTED,
        "kind": claim.get("kind"),
        "signature": sig,
        "note": str(note or ""),
        "accepted_at": time.time(),
        "accepted_on": datetime.now().strftime("%Y-%m-%d"),
    }
    data[str(league_id)] = league
    return _save_all(data)


def clear(league_id: str, sig: str) -> bool:
    """Withdraw an acceptance, so the claim asks again. Returns whether it landed.

    THE RECORD IS REMOVED, not archived, and that is the one place this departs from
    `todo_log`'s posture. A todo is a thing that happened and its history is useful; an
    acceptance is a STANDING -- a state the owner is currently in. Keeping withdrawn standings
    would make `accepted_for` filter a growing pile to answer a yes/no question, for a history
    nobody has asked to read. If that history is ever wanted, it is an append-only log beside
    this, not a flag inside it.
    """
    data = _load_all()
    league = dict(data.get(str(league_id)) or {})
    if str(sig) not in league:
        return False
    league.pop(str(sig), None)
    if league:
        data[str(league_id)] = league
    else:
        data.pop(str(league_id), None)
    return _save_all(data)


def forget_league(league_id: str) -> None:
    """Drop every standing for one league, for the delete path that purges local data."""
    data = _load_all()
    if str(league_id) in data:
        data.pop(str(league_id), None)
        _save_all(data)
