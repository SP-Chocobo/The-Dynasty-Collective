"""Real Sleeper standings -- wins/losses/ties/points, pulled directly off each roster's own
`settings` sub-dict (fields Sleeper's `/league/{id}/rosters` endpoint already returns, per
sleeper_client.get_rosters -- never previously read anywhere in this app).

Deliberately just facts: a team's actual won-lost record and scored/allowed points, never a
computed strength score. See the design-language reference's League "hard contract" --
strength is an entry point, never a conclusion -- this module IS that entry point, and it's a
real one already sitting in data this app fetches, not something invented for the purpose.
Any decomposition of "why is this team strong" (positional depth, roster construction, ...)
stays a separate, later concern; this module only ever answers "what's the actual record."
"""

from __future__ import annotations

from typing import Optional


def team_standings(rosters: list[dict], owner_names: dict) -> list[dict]:
    """One row per roster: {roster_id, team, wins, losses, ties, points_for, points_against},
    sorted by the league's own real record (wins desc, then points_for desc -- the standard
    tiebreak), never a computed rating. Every field is a direct read off Sleeper's own
    roster["settings"] sub-dict.

    ABSENCE IS NOT A ZERO. A roster whose settings block is missing entirely, or whose record
    fields are absent/null in it, has NO RECORD -- that is not the same fact as a team that
    has played and stands at 0-0-0, and this module used to render the two identically
    (`settings.get("wins", 0) or 0` collapsed a missing key, an explicit null AND an explicit
    zero into one indistinguishable 0). Downstream that mattered twice over: the League view
    prints W/L/T/PF straight from these fields, and it derives "has this season started" by
    summing them -- so a league whose rosters carried no settings at all produced the positive
    on-screen claim "No games played yet this season (0-0 across the board)" out of data that
    was never there. An absent field now reads as None; a real, measured 0 still reads as 0.

    ORDERING. Rows that carry a measured record sort exactly as before (wins desc, points_for
    desc). Rows with no record are never compared as numbers against ones that have it -- they
    order LAST, alphabetically among themselves, matching the rule this codebase already
    applies to absent values everywhere else (exclude, propagate, order last)."""
    rows = []
    for r in rosters:
        settings = r.get("settings") or {}
        roster_id = r.get("roster_id")
        rows.append({
            "roster_id": roster_id,
            "team": owner_names.get(roster_id, f"Roster {roster_id}"),
            "wins": _reported(settings, "wins"),
            "losses": _reported(settings, "losses"),
            "ties": _reported(settings, "ties"),
            "points_for": _decimal_points(settings, "fpts", "fpts_decimal"),
            "points_against": _decimal_points(settings, "fpts_against", "fpts_against_decimal"),
        })
    rows.sort(key=_sort_key)
    return rows


def has_record(row: dict) -> bool:
    """True when this row's won-lost record was actually reported -- the one test every caller
    should use before doing arithmetic on wins/losses/ties, so "no record" cannot be summed
    into a claim about how many games the league has played."""
    return all(row[field] is not None for field in ("wins", "losses", "ties"))


def has_displayable_record(row: dict) -> bool:
    """Wins and losses both reported -- the test for whether a record can be SHOWN or ORDERED.

    `#391`. NOT `has_record`, and the difference is the whole point. `has_record` additionally
    requires `ties`, because its stated job is to guard ARITHMETIC: "the one test every caller
    should use before doing arithmetic on wins/losses/ties, so 'no record' cannot be summed
    into a claim about how many games the league has played". Summing games played genuinely
    needs all three. Showing "8-5" does not, and neither does ordering by wins.

    `#389` BUILT THE LEAGUE ROOM ON THE WRONG ONE, and the cost was measured rather than
    imagined: on a snapshot whose rosters carry wins and losses but no `ties`, `standings_from`
    refused the WHOLE TABLE and the page said "none of the 12 rosters in this snapshot reports
    a won-lost record -- either it was taken before the season scored a game, or the capture
    dropped the settings block". Both halves false; the settings block was right there. The
    dashboard, reading the same snapshot by a different path, showed that roster at 8-5. Nine
    of forty-eight settings shapes disagreed, every one of them the ties-absent case.

    `_sort_key` had it one layer down too: a roster with a real record sorted as "unranked",
    alphabetically last, among teams it had beaten.

    `app.py`'s games-played total still uses `has_record` and must -- it adds all three fields.
    Two tests because there are two questions (`#126` is about one answer per question, not one
    function per word).
    """
    return row.get("wins") is not None and row.get("losses") is not None


def _sort_key(row: dict):
    # `#391`: DISPLAYABLE, not `has_record`. Ordering reads `wins`, so requiring `ties` here
    # pushed real records to the bottom of the table under the heading "unranked".
    unranked = not has_displayable_record(row)
    return (
        unranked,
        0 if unranked else -row["wins"],
        0 if unranked or row["points_for"] is None else -row["points_for"],
        row["team"] if unranked else "",
    )


def _reported(settings: dict, key: str) -> Optional[int]:
    """The raw field if Sleeper reported one, None if it did not. Deliberately NOT
    `.get(key, 0) or 0`: that form is doubly collapsing -- the default already covers a missing
    key, and the `or 0` additionally rewrites an explicit null and cannot tell either from a
    real 0."""
    value = settings.get(key)
    return None if value is None else value


def _decimal_points(settings: dict, whole_key: str, decimal_key: str) -> Optional[float]:
    """Sleeper splits points into a whole-number field and a separate 0-99 decimal remainder
    (fpts=110, fpts_decimal=42 means 110.42) -- combined here once rather than making every
    caller remember the split.

    None when the whole-points field itself was never reported: no points total exists to
    state, and 0.0 would be a claim that this team has scored nothing. The remainder field is
    a refinement of a total that is already there, so a reported whole with no remainder is
    read at whole-point precision rather than discarding the total we do have."""
    whole = _reported(settings, whole_key)
    if whole is None:
        return None
    decimal = _reported(settings, decimal_key) or 0
    return round(whole + decimal / 100, 2)


def standings_ranks(rows: list[dict]) -> list[dict]:
    """`rows` with `rank_by_wins` and `rank_by_points` added -- the league's own two orderings
    of facts it already reports, so a record and the scoring behind it can be read against each
    other.

    `#389`. THIS INVENTS NO QUANTITY. Both ranks are positions in an ordering of a field
    `team_standings` already returns; nothing is scaled, weighted or combined. That matters
    because this module's whole premise is that it states records and never rates teams --
    "strength is an entry point, never a conclusion" -- and a rank is the weakest thing that
    can be said about a column without saying anything new.

    AND IT DRAWS NO CONCLUSION. A team 2nd by points and 8th by wins has been unlucky, and this
    function does not say so, because saying so needs a magnitude nobody has argued for -- how
    many places apart is "unlucky"? `#56`: a bound is not a threshold. The two numbers sit side
    by side and the reader draws it, which is also the owner's rule ("clean dissemination ...
    I dont need all the variables") rather than a verdict dressed as a measurement.

    WINS ALONE, NOT THE DISPLAY SORT, AND THIS IS THE LOAD-BEARING CHOICE. `_sort_key` breaks
    equal wins with `points_for`, because that is the standard tiebreak for showing a table.
    Reusing it here would make `points_for` partly DETERMINE `rank_by_wins`, so the two ranks
    could never disagree for the reason the page exists to show -- the comparison would be
    against itself and would read as a clean null result. Equal wins therefore SHARE a rank
    (standard competition ranking: 1, 2, 2, 4), and so do equal points.

    `rank_by_wins` IS NOT A RANK BY RECORD, deliberately -- and the name is spelled out here
    rather than backticked as a field, because no such field exists and a backticked name reads
    as a reference to real code (`prose_names` fires on exactly that). Ranking a *record* means deciding
    what to do about ties and unequal games played, and this function decides neither; it ranks
    the one field it names. The engine-measurement rule applies to ordinals as much as to board
    rows: label it with what it actually measured, never with the conclusion a reader wants.

    ABSENT, NOT LAST. A row whose `wins` was never reported gets `rank_by_wins: None` -- it is
    not ranked 12th, because that is a claim it finished behind someone. Same for points. `None`
    and a real rank are different facts and `#187` forbids collapsing them.
    """
    out = [dict(row) for row in rows]
    for field, name in (("wins", "rank_by_wins"), ("points_for", "rank_by_points")):
        # `has_displayable_record` guards `wins`: a row reporting wins but not losses has no
        # record, and ranking it by the half that arrived would put a torn row in among whole
        # ones. `#391` corrected this from `has_record`, which additionally required `ties` and
        # therefore unranked every roster in a league that does not report them.
        ok = [r for r in out
              if r.get(field) is not None
              and (field != "wins" or has_displayable_record(r))]
        ordered = sorted(ok, key=lambda r: -r[field])
        seen = 0
        for i, row in enumerate(ordered):
            if i == 0 or row[field] != ordered[i - 1][field]:
                seen = i + 1          # standard competition ranking: equal values share a rank
            row[name] = seen
        for row in out:
            row.setdefault(name, None)
    return out
