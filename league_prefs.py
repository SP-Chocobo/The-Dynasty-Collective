"""
Per-Sleeper-user league display preferences.

Sleeper has no concept of hiding or reordering leagues in its API — that's
purely a front-end convenience, so it's tracked here and persisted to
data/league_prefs.json, keyed by Sleeper user_id, independent of which
league is currently selected.
"""

from __future__ import annotations

import json
from pathlib import Path
import store_io


PREFS_PATH = Path("data/league_prefs.json")


def _load_all() -> dict:
    # #102: atomic, locked, and no longer able to turn a torn read into an empty store
    # that the next write persists -- see store_io's own docstring for the measurement.
    return store_io.read(PREFS_PATH, {})


def _save_all(data: dict) -> bool:
    """Returns whether the bytes landed -- and `#446` is why it says so at all.

    `store_io.write` returns a bool DELIBERATELY: it "can decline, and used to decline in
    silence (`#52` phase 7.5)", and its own docstring argues that "a store the app quietly
    works around is exactly the failure that looks handled". This function threw that bool
    away, so no caller of this module could tell a landed write from a declined one.

    STATED AS WHAT WAS MEASURED, not more. The bool was DISCARDED -- that is the whole of the
    finding. No instance of `store_io.write` declining a prefs write has been observed, and
    claiming one would be inventing evidence for a fix that needs none: a function that can
    decline, wired to a caller that reports declines, must pass the verdict along.

    FOUND BY DELEGATING TO IT. `#446` routed `live_source.save_archived` through here, and
    that caller -- `/archive` -- already reports a write that did not land.
    """
    return store_io.write(PREFS_PATH, data)


def get_prefs(user_id: str) -> dict:
    """{'order': [league_id, ...], 'archived': [league_id, ...]} for one Sleeper user."""
    return _load_all().get(user_id, {"order": [], "archived": []})


def _set_prefs(user_id: str, prefs: dict) -> bool:
    """Returns whether the write landed (`#446`)."""
    data = _load_all()
    data[user_id] = prefs
    return _save_all(data)


#: `#446`. The key prefs are stored under before any Sleeper identity is known.
#:
#: The server renders a landing page before `/discover` has run, and `load_archived` is called
#: on every one of those renders. Keying that on `None` would make the archived set vanish the
#: moment an identity arrived; keying it on a SENTINEL makes the two states nameable, and
#: `adopt_prefs` is what moves them across once the owner is known. It is `""` rather than a
#: word because a Sleeper user_id is a digit string, so no real user can ever collide with it.
NO_IDENTITY = ""


def archived_for(user_id: str) -> set:
    """`#446`. THE ONE HOME for "which leagues are hidden" -- a flat set, for callers that
    hold no opinion about order.

    IT HAD TWO HOMES AND THEY HAD DRIFTED COMPLETELY. `app.py` wrote `prefs["archived"]` here;
    `server.py` wrote a separate `data/archived_leagues.json` through
    `live_source.save_archived`, a flat set with no user and no order. Measured at `#446`, on
    two leagues: archiving one in Streamlit left the server showing it, and archiving the other
    on the server left Streamlit showing THAT -- each surface reporting the opposite of the
    other, in both directions, about the same two leagues.

    This store wins rather than the server's because it is a SUPERSET: it carries the display
    ORDER too, which the server's file has no field for and which the owner can set today in a
    surface that is being retired.
    """
    return {str(x) for x in get_prefs(user_id).get("archived", [])}


@store_io.atomic(lambda *a, **k: PREFS_PATH)
def set_archived(user_id: str, league_ids) -> bool:
    """Replace the hidden set for one user, and say whether it landed. Order is untouched."""
    prefs = get_prefs(user_id)
    prefs["archived"] = sorted(str(i) for i in league_ids)
    prefs[SUPERSEDES_LEGACY] = True
    return _set_prefs(user_id, prefs)


#: `#446`. Set by any write that states a preference, in EITHER surface. While it is absent,
#: `live_source.load_archived` merges the server's retired `data/archived_leagues.json` in
#: memory so an owner upgrading does not get hidden leagues back; once the owner has said what
#: they want, that file is superseded and stops being read.
#:
#: IT IS SET BY WRITES AND NEVER BY A READ. The first version of this item absorbed the legacy
#: file during `load_archived`, which made a READ mutate the store -- and every test that
#: redirected only the server's path then wrote into the real, gitignored
#: `data/league_prefs.json`. `#432` is the same shape and this item reproduced it.
SUPERSEDES_LEGACY = "supersedes_legacy"


@store_io.atomic(lambda *a, **k: PREFS_PATH)
def adopt_prefs(from_user: str, to_user: str) -> bool:
    """Move one key's preferences onto another, without overwriting anything already there.

    `#446`'s second state: the server archives a league before `/discover`, so those ids land
    under `NO_IDENTITY`; the owner then discovers their account and the ids must follow rather
    than disappear. Returns whether anything moved, so a caller can say so instead of guessing.

    REFUSES TO CLOBBER. If the destination already carries preferences, the source is merged
    into its archived set and its order is left alone -- an identity that already has an order
    chose it, and a sentinel key never did.
    """
    if from_user == to_user:
        return False
    data = _load_all()
    src = data.get(from_user)
    if not src:
        return False
    dst = data.get(to_user) or {"order": [], "archived": []}
    merged = sorted(set(dst.get("archived") or []) | set(src.get("archived") or []))
    moved = merged != sorted(dst.get("archived") or []) or not data.get(to_user)
    dst["archived"] = merged
    if not dst.get("order"):
        dst["order"] = list(src.get("order") or [])
    data[to_user] = dst
    data.pop(from_user, None)
    return _save_all(data) and moved


def _full_order(user_id: str, leagues: list[dict]) -> list[str]:
    """All discovered league ids, saved order first, newly-discovered ones appended."""
    prefs = get_prefs(user_id)
    discovered_ids = [lg["league_id"] for lg in leagues]
    ordered_ids = [lid for lid in prefs.get("order", []) if lid in discovered_ids]
    new_ids = [lid for lid in discovered_ids if lid not in ordered_ids]
    return ordered_ids + new_ids


def sorted_leagues(user_id: str, leagues: list[dict]) -> tuple[list[dict], list[dict]]:
    """Split leagues into (visible, archived), both in the user's saved display order."""
    prefs = get_prefs(user_id)
    archived_ids = set(prefs.get("archived", []))
    by_id = {lg["league_id"]: lg for lg in leagues}

    visible, archived = [], []
    for lid in _full_order(user_id, leagues):
        (archived if lid in archived_ids else visible).append(by_id[lid])
    return visible, archived


@store_io.atomic(lambda *a, **k: PREFS_PATH)
def toggle_archive(user_id: str, league_id: str) -> bool:
    prefs = get_prefs(user_id)
    archived = set(prefs.get("archived", []))
    archived.symmetric_difference_update({league_id})
    prefs["archived"] = list(archived)
    # `#446`: EITHER SURFACE supersedes the server's retired file. Once the owner has said
    # which leagues they want hidden, re-merging a store they cannot see would overrule them.
    prefs[SUPERSEDES_LEGACY] = True
    return _set_prefs(user_id, prefs)


@store_io.atomic(lambda *a, **k: PREFS_PATH)
def move_league(user_id: str, leagues: list[dict], league_id: str, direction: int) -> None:
    """direction: -1 moves the league earlier in the display order, +1 moves it later."""
    order = _full_order(user_id, leagues)
    idx = order.index(league_id)
    new_idx = idx + direction
    if 0 <= new_idx < len(order):
        order[idx], order[new_idx] = order[new_idx], order[idx]
    prefs = get_prefs(user_id)
    prefs["order"] = order
    _set_prefs(user_id, prefs)


@store_io.atomic(lambda *a, **k: PREFS_PATH)
def forget_league(user_id: str, league_id: str) -> None:
    """Drop a league from this user's saved order/archived lists entirely (used by hard delete)."""
    prefs = get_prefs(user_id)
    prefs["order"] = [lid for lid in prefs.get("order", []) if lid != league_id]
    prefs["archived"] = [lid for lid in prefs.get("archived", []) if lid != league_id]
    _set_prefs(user_id, prefs)
