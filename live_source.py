"""`#356`: live state -> the shape the builders consume, and the vocabulary that keeps a wiring
error from looking like good behaviour.

THE DEFECT THIS EXISTS TO PREVENT, stated first because the whole design follows from it.

`#187` says an absence renders as an em dash CARRYING ITS REASON, never as a 0. That protects a
reader from an invented number and gives them **no protection at all** from a field that should
have arrived and did not. Read the wrong Sleeper key and `league.name` comes back `None`, and the
page renders

    — (this capture carries a league CONFIG but no league name)

which is indistinguishable from the contract working perfectly. The owner loads their league, sees
a tidy labelled absence, and has no way to tell it from a bug. **The absence contract can mask a
wiring error**, and it will do so silently and forever.

So a source must say not just THAT a field is missing but WHY IT IS ENTITLED TO BE:

    MEASURED     the source supplied it
    STRUCTURAL   this source genuinely cannot supply it -- a replayed draft has no submitted
                 lineup, so `starters` is not a defect, it is the shape of the data
    READ_FAILED  the source IS expected to supply it and did not. NOT an em dash. Loud.
    NOT_COMPUTED supplied, but a claim derived from it was deliberately NOT built, with the
                 reason attached

That distinction is impossible to draw from the data alone: `None` looks the same either way. It
comes from `EXPECTS` below -- per SOURCE KIND, the fields that source owes. A snapshot owes a
league name because every Sleeper league has one; a fixture does not, because a replayed draft
never had one.

WHY `NOT_COMPUTED` IS A SEPARATE STATE FROM AN ABSENCE, and it is `#346` again.

`bye_collision` and `bye_concentration` take a priced roster and build a maximisation by negating
`value`. Hand them rows whose `value` is the neutral `0.0` that unpriced rows carry, and they
return `value_lost: 0.0` for every week -- a measured-looking zero that actually means "nothing was
priced". That is exactly the defect `#346` fixed at source, re-entering through a different door.

So `bye_profile` IS NOT COMPUTED unless every row is priced, and the refusal is in the code rather
than in my memory of it. A caller cannot opt out.

WHAT THIS MODULE DOES NOT DO (`#338`): it computes no claim the engine computes. It assembles the
engine's own inputs, calls the engine's own functions, and labels what came back. `structural_holes`
is `lineup_optimizer.slot_coverage`'s answer, not a count this file derived.
"""
from __future__ import annotations

import dataclasses
import json
import pathlib
import time
from typing import Any, NamedTuple

import league_format
import league_standings
import lineup_optimizer as lo
import player_universe as pu
import rookie_picks as rp
import trade_fit
import trade_pricing as tp

ROOT = pathlib.Path(__file__).resolve().parent
SNAPSHOT_DIR = ROOT / "data" / "sleeper_snapshots"

MEASURED = "measured"
STRUCTURAL = "structurally_absent"
READ_FAILED = "read_failed"
NOT_COMPUTED = "not_computed"

#: Per SOURCE KIND, the fields that source OWES. A field absent from its own source's debts is
#: structurally absent and renders per `#187`; a field IN this set that did not arrive is a
#: READ_FAILED and must be loud.
#:
#: This table is the only thing that can tell the two apart, which is why it is data and not a
#: series of conditionals: a reader can check it against Sleeper's API in one sitting.
EXPECTS = {
    #: `#422`: `record` IS NOT HERE, and the reason is this file's own ruling three hundred
    #: lines down. `standings_from` calls a snapshot with no won-lost record "a snapshot taken
    #: before any game was scored, OR a capture that dropped the settings block" -- the first of
    #: which is LEGITIMATE and is what every league looks like until week 1 scores. `#383` wrote
    #: the test for membership here, about the opponent field, in words that fit this exactly:
    #: listing a legitimately-absent field "would paint the banner on every bye and teach the
    #: owner to ignore the one thing that must never be ignored". It was in this set, so a
    #: preseason snapshot produced `WIRED WRONG -- 1 expected field(s) did not arrive: record`
    #: on every page -- measured, not supposed -- naming a field `page_contract` lists as
    #: written-never-read, so no surface showed it either way.
    "snapshot": frozenset({"league_name", "current_week", "starters", "team",
                           "roster", "roster_positions"}),
    "fixture": frozenset({"roster", "roster_positions"}),
}

#: WHAT A MISSING WON-LOST RECORD MEANS -- one home (`#126`), two consumers below. Before
#: `#422` this clause existed once, inside `standings_from`'s refusal; the field-level absence
#: needed the same sentence and copying it would have been the drift this register keeps
#: closing. The two causes cannot be told apart from a snapshot, and saying so rather than
#: picking the cheerful one is the whole point (`#187`).
NO_RECORD_MEANS = ("either it was taken before the season scored a game, or the capture "
                   "dropped the settings block Sleeper returns them in")


@dataclasses.dataclass(frozen=True)
class Field:
    """One field, its value, and the state that says how to render it."""
    name: str
    value: Any
    state: str
    why: str = ""
    #: `#434`: the name of the field whose failure caused this one, or "" when this field IS
    #: its own cause. Six fields failing for one reason is one problem, not six, and only the
    #: builder that knows the reason can say which of them followed from which.
    because: str = ""

    @property
    def loud(self) -> bool:
        """Whether this must NOT be drawn as a quiet em dash."""
        return self.state == READ_FAILED


@dataclasses.dataclass(frozen=True)
class Report:
    """What a source yielded, field by field. The owner's first diagnostic."""
    kind: str
    identifier: str
    fields: tuple[Field, ...]
    synced_at: float | None = None

    def by_name(self, name: str) -> Field | None:
        return next((f for f in self.fields if f.name == name), None)

    @property
    def failures(self) -> tuple[Field, ...]:
        """Every field the source owed and did not deliver. Non-empty means a WIRING ERROR."""
        return tuple(f for f in self.fields if f.state == READ_FAILED)

    @property
    def root_failures(self) -> tuple[Field, ...]:
        """The failures that are their own cause -- the PROBLEMS, as opposed to their fallout.

        `#434`. An unresolved owner failed six fields and the banner counted six problems. It
        is one: `whose_roster` could not be resolved, and `team`, `roster`, `starters`,
        `structural_holes` and `bye_profile` are what follows from that.
        """
        return tuple(f for f in self.failures if not f.because)

    def consequences_of(self, name: str) -> tuple[Field, ...]:
        """Every failure that followed from the named one, in field order."""
        return tuple(f for f in self.failures if f.because == name)

    @property
    def verdict(self) -> str:
        """The headline, counting PROBLEMS rather than fields (`#434`).

        THE ONE HOME FOR THIS SENTENCE. `server.py` re-assembled a near-copy of it for the
        WIRED WRONG banner while asking this property for the `/status` heading, so one state
        had two wordings that nothing held together (`#126`). The banner now places this.
        """
        roots = self.root_failures
        if not roots:
            return "every expected field arrived"
        # THE COUNT AND THE WORDS AROUND IT AGREE. A first version read "1 problem(s) ...
        # because of them", which is the shape `#431` had already been corrected for in the
        # same week: the number was derived and the words beside it were literals.
        head = (f"WIRED WRONG -- {len(roots)} problem in the read" if len(roots) == 1
                else f"WIRED WRONG -- {len(roots)} problems in the read")
        followed = len(self.failures) - len(roots)
        if followed:
            head += (f", and {followed} more field could not be read because of it"
                     if followed == 1 else
                     f", and {followed} more fields could not be read because of "
                     f"{'it' if len(roots) == 1 else 'them'}")
        return head

    def as_rows(self) -> list[dict]:
        """Flat rows for the status surface. Data, never prose assembled here (`#338`)."""
        return [{"field": f.name, "state": f.state, "why": f.why,
                 "because": f.because, "present": f.value is not None} for f in self.fields]


def _state_for(name: str, value: Any, kind: str, why_structural: str = "") -> Field:
    """The one place the three absence states are decided."""
    if value is not None and value != [] and value != {}:
        return Field(name, value, MEASURED)
    if name in EXPECTS.get(kind, frozenset()):
        return Field(name, None, READ_FAILED,
                     f"a {kind} source is expected to carry {name} and it did not arrive -- "
                     f"this is a defect in the read, not an absence in the data")
    return Field(name, None, STRUCTURAL, why_structural or f"a {kind} source has no {name}")


#: WHAT AN EMPTY LIST ON A RESOLVED ROSTER MEANS -- one home each (`#126`), used below.
#: `#424`: these are the two states `#422` found at `record`, one field further in. A roster
#: Sleeper RETURNED and left empty is a measured emptiness; a roster the capture LOST is a
#: failed read. `mine.get(key) or None` collapsed them, so both arrived as READ_FAILED and
#: painted the banner.
NO_PLAYERS_MEANS = ("Sleeper returned this roster and its player list is empty -- a startup "
                    "league before its draft, or a team that has dropped everyone. That is not "
                    "the same as a capture that lost the list")
NO_LINEUP_MEANS = ("Sleeper returned this roster and its starters list is empty, so no lineup "
                   "is seated. That is not the same as a capture that lost the list")

#: `#468`: THE THIRD STATE, AND THE ONE THAT READ AS A FULL LINEUP. `NO_LINEUP_MEANS` above
#: distinguishes two states and the owner's own 2027 startup is in neither: Sleeper PRE-FILLS
#: the starters array with one empty-slot marker per starting slot, so the list is present,
#: non-empty, and holds nobody. Measured on his league: 16 rosters, `players: None`, and
#: `starters: ['0'] * 20` -- 320 entries across the league, every one of them the marker.
#:
#: A non-empty list read as MEASURED, so twenty unfilled slots were reported as twenty
#: submitted starters, and every downstream check then said so in its own words.
NO_ONE_SEATED_MEANS = ("Sleeper returned a starters list for this roster and EVERY entry in it "
                       "is its own empty-slot marker, so the slots exist and nobody is in any "
                       "of them. That is the shape of a roster before its draft, not a lineup "
                       "that was submitted and seats nobody")


#: `#468`: what a league whose season has not started carries instead of a week number.
_NO_WEEK_YET = ("this league's season has not started yet, so no week of it is in progress. "
                "Sleeper's week number is about the NFL's current season, not about this "
                "league")


def _week_for_league(league: dict, nfl: dict | None):
    """The week OF THIS LEAGUE, or None when its season has not begun (`#468`).

    `nfl_state` answers "what week is it in the NFL", and for every in-season league that is
    also the league's week. For a league queued a season ahead -- a startup drafting next
    spring -- it is not: the owner's 2027 league rendered "week 16" off the 2026 NFL state,
    which is a true fact about football placed where a fact about his league belongs.

    Compared as integers and only when BOTH seasons are readable as integers. A season this
    cannot parse yields the week unchanged rather than a guess (`#201`: no silent fallback,
    and withholding a real number on an unreadable comparison would be its own invention).
    """
    week = (nfl or {}).get("week")
    try:
        league_season = int(str((league or {}).get("season")).strip())
        nfl_season = int(str((nfl or {}).get("season")).strip())
    except (TypeError, ValueError):
        return week
    return None if league_season > nfl_season else week


#: `#469`: WHICH ENGINE CALL PRODUCED EACH FIELD, so the basis a page prints is the one its
#: own sub-heading promises -- "each with the engine call behind it". Keys are field names;
#: `test_live_source` asserts every value here resolves to a real callable, because a map that
#: names a function nobody wrote is `#398` with a different shape.
#:
#: Fields NOT listed came straight off the snapshot and say so; inventing a call name for them
#: would be worse than the generic sentence.
BASIS_CALL = {
    "roster_census": "live_source.roster_census",
    "structural_holes": "live_source.holes_from",
    "bye_profile": "live_source.bye_profile_from",
    "thin_positions": "depth_chart.positional_depth",
    "lineup_cautions": "player_universe.lineup_cautions",
}

#: What a field that was simply read out of the capture is measured against.
BASIS_OFF_SNAPSHOT = "read off the snapshot"


def basis_stamp(field) -> str:
    """One field -> the `<kind> -- <basis>` stamp every page's `basis_note` parses (`#469`).

    THE SHARED KEY HELD TWO VOCABULARIES AND THE PAGE ONLY SPOKE ONE. `_provenance.basis` was
    written here as `{f.name: f.state}` -- the field STATE vocabulary -- while `basis_note`
    parses a provenance STAMP (`MEASURED -- ...`, `CONSTRUCTED -- ...`, `ABSENT -- ...`) and
    `stamp_kind` dispatches on that leading token with "measured" as its FALLTHROUGH. A bare
    state name matches no token, falls through, and the page prints the word twice:

        measured &middot; measured          on a healthy rung
        measured &middot; not_computed      under a rung whose own header reads "not measured"

    Measured on the owner's leagues: every rung of every room, both drafted and undrafted.
    `front_page.py` writes real stamps into the same key and `ui_explore/seats/*.json` carry
    `CONSTRUCTED -- ...`, so the grammar was never in doubt -- this producer just did not speak
    it. `#459` closed the EMPTY-basis case in the same renderer and the state-name case walked
    through the same hole.

    An absence stamps its REASON, which `#368` had already carried across this boundary in a
    second map (`why`) that `basis_note` does not read. One key, one vocabulary, and the
    reason arrives where the page already looks for it.
    """
    why = (field.why or "").strip()
    if field.state == MEASURED:
        return f"measured -- {BASIS_CALL.get(field.name, BASIS_OFF_SNAPSHOT)}"
    # `#187`: the state is the fallback ONLY when there is no reason, which the absence
    # contract forbids anyway -- so it never reads as a sentence pretending to be one.
    return f"ABSENT -- {why or field.state}"


def _from_resolved_roster(name: str, mine: dict, key: str, kind: str, why_empty: str) -> Field:
    """A list field of MY roster, classified by whether the capture carried it (`#424`).

    Three outcomes, where `_state_for` alone could only give two:

      * a non-empty list                        -> MEASURED
      * the key is PRESENT and empty            -> STRUCTURAL, carrying `why_empty` (`#187`)
      * the key is ABSENT, or no roster resolved -> whatever `_state_for` says, i.e. READ_FAILED
        for anything in `EXPECTS`, which is right: the capture dropped something it owed.

    The unresolved-owner case deliberately keeps the old answer. `whose_roster` is already a
    READ_FAILED there and carries the real reason, so the banner still paints; see `#424`'s
    entry for why the resulting SIX failures for one cause were measured and left alone.
    """
    if mine and key in mine:
        value = mine.get(key)
        if value:
            # `#468`: A LIST OF EMPTY-SLOT MARKERS IS NOT A LIST OF PLAYERS. Sleeper pre-fills
            # `starters` with one marker per starting slot, so a pre-draft roster arrives with
            # a non-empty list holding nobody -- which this branch reported as MEASURED and
            # every reader downstream believed. `player_universe` already owns which entries
            # are markers (`#460`); this asks it rather than re-deciding (`#126`).
            if isinstance(value, (list, tuple)) and all(pu.is_unfilled_slot(v) for v in value):
                return Field(name, None, STRUCTURAL, NO_ONE_SEATED_MEANS)
            return Field(name, value, MEASURED)
        return Field(name, None, STRUCTURAL, why_empty)
    return _state_for(name, None, kind)


def failures_following_from(fields: list, root: str, root_why: str) -> list:
    """Mark the failures that followed from ONE root failure, and give them its reason.

    `#434`. An unresolved owner fails six fields. `whose_roster` is the problem; `team`,
    `roster`, `starters`, `structural_holes` and `bye_profile` are what follows from it. Only
    the builder that computed `owner_unresolved` knows that, so it says so here rather than
    leaving a page to infer it from six separate rows (`#338`).

    IT ALSO REPLACES THE REASON, and that is the half worth stating. Three of those six came
    back through `_state_for`, whose generic sentence is "a snapshot source is expected to
    carry team and it did not arrive -- **this is a defect in the read, not an absence in the
    data**". For this cause that sentence is FALSE: the read is fine, no roster belongs to this
    user. Three rows asserting a wrong cause, directly above three rows carrying the right one,
    is worse than noise -- a reader who believes the first three goes looking for a bug that
    does not exist.

    Only READ_FAILED fields are touched. A field that legitimately measured, or that is
    STRUCTURAL for its own stated reason, is not swept up because a neighbour failed.
    """
    out = []
    for field in fields:
        if field.name != root and field.state == READ_FAILED:
            out.append(dataclasses.replace(field, why=root_why, because=root))
        else:
            out.append(field)
    return out


def roster_rows(player_ids: list[str], players_db: dict, byes: dict) -> list[dict]:
    """The row shape every solver here indexes directly, built once.

    `eligible` IS A SET, not its repr. The capture's own serializer turns a set into `"{'RB'}"`
    via `default=str` (`#351`), and `slot_coverage` does `player["eligible"] & slot["eligible"]`,
    which raises `TypeError: unsupported operand type(s) for &: 'str' and 'set'`. Built in memory
    here, so the string never exists.

    `value` is 0.0 and `priced` is False for every row: THIS FUNCTION PRICES NOTHING. The pair is
    `#346`'s companion-field shape (`#190`) -- the neutral number the solvers need, with the real
    fact beside it. Any caller that wants a priced row must price it and set both.
    """
    rows = []
    for pid in player_ids or []:
        info = (players_db or {}).get(str(pid)) or {}
        team = info.get("team")
        rows.append({
            "id": str(pid),
            # `pu.player_name` IS THE ONE HOME for this (`#126`). The first draft spelled it
            # `full_name or last_name or id` inline, which is a SECOND IMPLEMENTATION of a
            # derivation the repo already owns -- and the two disagree. Measured: against a
            # 15-player roster chosen so every member IS in the rankings, the inline spelling
            # priced 11 while `player_name` priced all 15, because `merge_player` matches on the
            # name string. Four players silently unpriced, each of them then a measured-looking
            # 0.0 the bye guard has to refuse.
            "name": pu.player_name(info, str(pid)),
            "position": pu.player_position(info),
            "team": team,
            "bye": (byes or {}).get(team),
            "value": 0.0,
            "priced": False,
            "eligible": set(pu.player_eligible_positions(info)),
        })
    return rows


def jsonable_rows(rows: list[dict]) -> list[dict]:
    """Solver shape -> serializable shape: a `set` value becomes a SORTED list.

    `roster_rows` returns `eligible` as a real set because `optimize_lineup`, `bye_collision`
    and `slot_coverage` all do `player["eligible"] & slot["eligible"]`, which raises on a str or
    a list. JSON has no set, so EVERY writer on the way out has to make the same choice -- and
    `#351` is what happened when two of them made different ones. This module sorted;
    `ui_explore/capture_front_fixture.py` reached for `json.dumps(default=str)` and wrote the
    string `"{'RB'}"` into 14 committed fixtures, 224 values in all. One home, so there is one
    choice (`#126`).

    SORTED rather than `list()`, so the output is stable across runs and a fixture diff means a
    DATA change rather than a set-iteration-order change.
    """
    return [{k: (sorted(v) if isinstance(v, set) else v) for k, v in r.items()} for r in rows]


def opponent_from(snap: dict, mine: dict, rosters: list[dict],
                  users: list[dict]) -> tuple[dict | None, str]:
    """Who `mine` faces this week: `{roster_id, team, players}`, or `None` and the REASON.

    `#383`. Resolution goes through `sleeper_client.find_opponent_roster_id`, which already owns
    this question and already refuses to guess: a bye, an unpaired roster, an empty preseason
    schedule and a malformed payload sharing one `matchup_id` across three rosters all return
    None rather than a plausible opponent (`#126`).

    **NOT ADDED TO `EXPECTS["snapshot"]`, AND THAT IS THE DESIGN.** A field in that set which
    does not arrive is a READ_FAILED and raises the red WIRED WRONG banner. An opponent is
    LEGITIMATELY absent on a bye week and in the preseason -- listing it there would paint the
    banner on every bye and teach the owner to ignore the one thing that must never be ignored.
    So this returns its reason instead, and the surface renders an absence carrying it (`#187`).
    My own scoping note for this room said to add it to `EXPECTS`; writing it out is what showed
    that would be wrong.
    """
    matchups = (snap or {}).get("matchups") or []
    my_id = (mine or {}).get("roster_id")
    if my_id is None:
        return None, ("no roster in this league is yours, so there is nobody to be matched "
                      "against")
    if not matchups:
        return None, ("this snapshot carries no matchups \u2014 Sleeper had not posted a "
                      "schedule for the week it was taken, which is normal in the preseason")
    import sleeper_client as _sc
    opp_id = _sc.find_opponent_roster_id(matchups, my_id)
    if opp_id is None:
        return None, ("no single roster is paired with yours this week \u2014 a bye, an "
                      "unpaired roster, or a schedule this snapshot caught mid-generation")
    opp = next((r for r in rosters if r.get("roster_id") == opp_id), None)
    if opp is None:
        # The matchup names a roster the roster list does not contain. That is a torn snapshot,
        # not a bye, and saying so is the difference between "you have no opponent this week"
        # and "this file disagrees with itself".
        return None, (f"this week's matchup names roster {opp_id}, which is not in this "
                      f"snapshot's roster list \u2014 the two halves disagree")
    who = next((u for u in users if u.get("user_id") == opp.get("owner_id")), {})
    return {"roster_id": opp_id,
            "team": who.get("display_name"),
            "players": opp.get("players") or []}, ""


def draft_from(snap: dict) -> tuple[dict | None, str]:
    """What this snapshot knows about the league's draft, or `None` and the REASON.

    `#395`. `sleeper_client.sync_league` captures the chosen draft and its picks; this reads
    that capture and says, in one place, whether a draft board could be built from it. It does
    NOT build one: `compute_draft_board` costs a board build per call and every room shares
    `from_snapshot`, so pricing a draft here would tax the Roster, Matchup and League rooms for
    a claim none of them makes. The board belongs to the room that shows it.

    **A FAILED DRAFT FETCH IS NOT `READ_FAILED`, AND THAT IS DELIBERATE.** `Report.failures`
    counts every `READ_FAILED` field regardless of `EXPECTS`, and a non-empty failure set paints
    the red WIRED WRONG banner on every page. Most leagues are not drafting most of the year,
    and a league that never drafts on Sleeper at all would wear that banner permanently --
    which is `#383`'s ruling word for word: listing it "would paint the banner on every bye and
    teach the owner to ignore the one thing that must never be ignored". So the error travels
    as the reason of a NOT_COMPUTED field, visible on `/status`, silent on the pages.

    THE TIMESTAMP IS PART OF THE ANSWER, not a footnote. `app.py:5500` records what a draft
    board does when its picks are stale -- "Opening a draft already in round 4 showed round 1,
    with every drafted player still on the board as a candidate ... Nothing said the picks had
    not been pulled; the board said the opposite." A surface that cannot say when the picks
    were pulled must not show a board, so `pulled_at` is returned beside them and never
    separately derivable.
    """
    if snap is None or "drafts" not in snap:
        return None, ("this snapshot was taken before the sync captured drafts \u2014 it has no "
                      "`drafts` key at all. Re-sync this league and the draft arrives with it")
    error = snap.get("draft_error")
    if error:
        return None, (f"Sleeper did not answer for this league's drafts: {error}. The rest of "
                      f"the snapshot is unaffected \u2014 only the draft is missing")
    drafts = snap.get("drafts") or []
    if not drafts:
        return None, ("Sleeper lists no draft for this league. A league can exist without one, "
                      "so this is an absence in the data and not a failure of the read")
    picks = snap.get("draft_picks")
    chosen_id = snap.get("draft_picks_for")
    chosen = next((d for d in drafts if (d or {}).get("draft_id") == chosen_id), None)
    if chosen is None or picks is None:
        return None, (f"this snapshot lists {len(drafts)} draft(s) and carries no picks for any "
                      f"of them \u2014 the two halves disagree, which is a torn capture rather "
                      f"than a league without a draft")
    return {
        "draft_id": chosen_id,
        "status": chosen.get("status"),
        "type": chosen.get("type"),
        "season": chosen.get("season"),
        # `#126`: 3RR is marked on the draft's own settings, not on `type`, and
        # `draft_strategy.generate_pick_order` is the home for what that means. Carried raw
        # here so the room reads the engine's answer rather than re-deriving it.
        "settings": chosen.get("settings") or {},
        "picks": picks,
        "pick_count": len(picks),
        "pulled_at": snap.get("draft_picks_at"),
        "other_drafts": len(drafts) - 1,
    }, ""


def standings_from(snap: dict, mine: dict) -> tuple[list[dict] | None, str]:
    """Every roster's real record and points, ranked two ways, with MY row flagged -- or `None`
    and the REASON.

    `#389`. Goes through `league_standings`, which already owns this question and already
    refuses to fabricate: every field is a direct read off Sleeper's own `roster["settings"]`,
    an unreported field reads `None` rather than `0`, and `standings_ranks` adds two orderings
    of those same fields without inventing a quantity (`#126`, `#187`).

    THE ONE CLAIM ON THIS PAGE THAT SURVIVES AN UNRESOLVED OWNER, and the reason this function
    does not take `owner_unresolved` the way `opponent_from` does. Who is top of the league is
    a fact about the league, not about me; it is true whether or not this server knows which
    roster is mine. So the table is produced either way and only the `mine` flag goes dark --
    which is also why that flag is set HERE rather than on the page (`#338`): a surface that
    decided for itself which row was the reader's would have to resolve the owner a second
    time, and a second answer to that question is exactly what `#126` is about.

    TWO DISTINCT ABSENCES, NOT ONE. `league_standings.team_standings`' own docstring records
    what happens when they are flattened: a league whose rosters carried no settings at all
    produced the confident on-screen claim "No games played yet this season (0-0 across the
    board)" out of data that was never there. So:

      * no rosters in the snapshot is a TORN FILE -- the league exists and its teams do not;
      * rosters with no record anywhere is a snapshot taken before any game was scored, OR a
        capture that dropped the settings block, and this function cannot tell those apart.
        It says exactly that rather than picking the cheerful one.

    A league where SOME rosters report a record and others do not is neither: it is measured,
    and the unreported rows travel in the table carrying `None`, where
    `has_displayable_record` marks them.
    """
    rosters = (snap or {}).get("rosters") or []
    if not rosters:
        return None, ("this snapshot carries a league but no rosters \u2014 the two halves "
                      "disagree, so there is no table to build")
    import sleeper_client as _sc
    rows = league_standings.standings_ranks(
        league_standings.team_standings(rosters, _sc.roster_owner_names(
            rosters, (snap or {}).get("users") or [])))
    # `#391`: DISPLAYABLE, not `has_record`. This gate decides whether there is a table at
    # all, and reading it through the arithmetic test erased entire leagues over a `ties`
    # field the page never shows -- while telling the owner, falsely, that nothing reported a
    # record. See `league_standings.has_displayable_record`.
    if not any(league_standings.has_displayable_record(r) for r in rows):
        return None, (f"none of the {len(rows)} rosters in this snapshot reports a won-lost "
                      f"record \u2014 {NO_RECORD_MEANS}. These "
                      "are different facts and this read cannot tell them apart, so it reports "
                      "neither as a 0-0 standings table")
    my_id = (mine or {}).get("roster_id")
    for row in rows:
        # FLAGGED, NOT FILTERED. `my_id is None` leaves every row False, which is the honest
        # state when the owner did not resolve -- never row 0, the fallback `#371` records.
        row["mine"] = my_id is not None and row.get("roster_id") == my_id
    return rows, ""


def draft_history_from(snap: dict, merger, league_id: str | None = None,
                       live_players_db_stamp: str | None = None) -> tuple:
    """`#444`. Every stored board for this league, and whether each still holds.

    CHEAPER THAN THE DRAFT ROOM AND NOT FREE, which is why it is deferred to its route the way
    `draft_board_from` is rather than produced in `from_snapshot`. It PRICES NOTHING -- no
    board build, no network -- but it reads the whole history directory and runs a staleness
    comparison per record, and the other six rooms make no history claim.

    IT CANNOT ASK ONE OF THE FOUR STALENESS QUESTIONS, AND SAYS SO. `pool_scope` lives in
    Streamlit session state (`st.session_state.draft_room_pool_scope`); it does not exist
    anywhere in this hull, so this server has no live value to compare a record's against.
    `stamp_is_current` skips an uncompared stamp -- correctly, since an uncompared stamp is not
    a mismatch -- and the result is that a record whose pool differed reads as `current=True`.
    MEASURED at `#444`: the same record returns `current=False` with a reason under `app.py`
    and `current=True` under this call. `draft_history_ui.stamp_gaps` is what makes that
    visible instead of silent, and the room places it (`#187`).

    `live_players_db_stamp` IS supplied by the route, because the server holds a players_db.
    Passed in rather than computed here so this function does no fingerprinting of its own.
    """
    import draft_history_ui as dhu
    league = (snap or {}).get("league") or {}
    lid = str(league_id or league.get("league_id") or "")
    if not lid:
        return None, ("this snapshot carries no league id, so there is no history directory to "
                      "read \u2014 a stored board is filed under its league")
    draft_info, draft_why = draft_from(snap)
    # THE PICKS ARE THE LIVE SIDE of "have picks been made since". Without them the comparison
    # is not merely unanswered, it is unaskable, so the absence carries the draft's own reason
    # rather than a second opinion about why there is no draft (`#126`).
    if draft_info is None:
        return None, (f"stored boards are checked against the draft as it stands now, and "
                      f"there is no draft to check against: {draft_why}")
    history = dhu.league_history(
        lid, draft_info.get("picks") or [], merger,
        live_pool_scope=None,          # stated, not forgotten -- see the docstring
        live_players_db_stamp=live_players_db_stamp)
    return history, ""


#: Why a trade cannot be priced at all: no pricing source is loaded. DISTINCT FROM "nothing
#: matched", and the distinction is the whole point (`#479`). With no chart and no rankings every
#: line comes back unmatched with a per-line reason that is TRUE and misleading -- the reader is
#: told their spelling failed when in fact there was nothing to spell anything against.
WHY_NO_PRICING_SOURCE = (
    "neither the Trade Value Chart nor the Dynasty Rankings is loaded, so there is nothing to "
    "price either side against. That is not a spelling problem with what was entered: no "
    "valuation data reached this process at all \u2014 load a source and ask again"
)

#: Why a source's age is not on the page. A price whose date is unknown is still a price, but a
#: surface that states one without saying when it was measured is the defect `#414` is about.
WHY_NO_SOURCE_AGE = (
    "this source priced at least one line and the freshness manifest carries no date for it, so "
    "how old these numbers are cannot be stated"
)


def trade_source_ages(merger, snap: dict | None = None) -> tuple[list[dict] | None, str]:
    """When the sources a trade prices with were measured, newest first.

    NOT THE WHOLE MANIFEST. `freshness.build_freshness_manifest` answers "how old is everything
    this app knows", which is the right question for the landing page and the wrong one here: a
    trade price depends on exactly two of its rows, and listing the other five beside a balance
    is the "as much on the screen as you can fit" the owner's standing rule rejects.
    `trade_pricing.FRESHNESS_LABELS` is the one home for WHICH rows those are.
    """
    import freshness
    try:
        manifest = freshness.build_freshness_manifest(snap or {}, merger)
    except Exception as exc:                      # pragma: no cover - defensive
        return None, (f"the freshness manifest could not be read, so the age of the prices on "
                      f"this page cannot be stated: {type(exc).__name__}")
    rows = [{"source": tp.FRESHNESS_LABELS[label], "manifest_label": label,
             "as_of": as_of, "days": days,
             "why": "" if as_of else WHY_NO_SOURCE_AGE}
            for label, as_of, days in manifest if label in tp.FRESHNESS_LABELS]
    if not rows:
        return None, WHY_NO_PRICING_SOURCE
    return rows, ""


def trade_fit_from(snap: dict, players_db: dict, merger, trade: dict | None,
                   owner_id: str | None = None) -> tuple[dict | None, str]:
    """`#498`. What the priced trade does to the rooms it touches, or the reason there is none.

    THE SECOND READ, AND IT IS SEPARATE ON PURPOSE. A trade can be favorable on price and thin
    the only room you can start from; the two answers are independent by construction and
    `trade_fit.overall_synthesis` is the one place that describes their relationship. Assembling
    them into one number here would be the averaging that function exists to refuse.

    IT ASKS `priced_claims` RATHER THAN BUILDING A DEPTH CHART, and takes the chart that call
    already made. That function resolves whose roster this is, sets the league format before
    anything is priced, builds the player universe and calls `depth_chart.positional_depth` --
    four steps with four ways to disagree with the version every other room is looking at
    (`#126`). MEASURED at `#498`: the first call in a process costs **1.85-1.93s**, which pays
    for reading the format's rankings export, and every call after it **12-14ms**. There is no
    cache; the work is simply cheap once the export is read. (A profiled run of the warm call
    reported 43ms -- `build_player_universe` 36ms, `positional_depth` 7ms -- but that figure
    carries cProfile's own overhead and is a breakdown, not a cost.)

    ITS REFUSALS ARE CARRIED, NOT RESTATED. `priced_claims` already distinguishes "no roster
    belongs to you", "this league has not drafted" and "the join missed", each in its own
    words; a second sentence here would be a fifth spelling of four facts (`#126`, `#468`).
    """
    if not trade:
        return None, ("there is no priced trade to read a roster against \u2014 the fit is a "
                      "comparison between the rooms you hold now and the rooms you would hold "
                      "after, and nothing has been entered")
    read = priced_claims(snap, players_db, merger, owner_id)
    if read.join_fail:
        return None, read.join_fail
    return trade_fit.fit(read.depth, read.my_key, trade.get("send"), trade.get("receive"))


def trade_from(merger, send: str | None, receive: str | None,
               snap: dict | None = None) -> tuple[dict | None, str]:
    """`#497`. Both sides of a trade, priced, with every absence carrying its reason.

    THE ROOM'S ONE PRODUCER, and it derives nothing itself: `trade_pricing` owns the ladder, the
    totals, the balance and the bands (`#496`), and this assembles them into the shape a page
    places. The reason it exists at all rather than the route calling six producers is `#338` --
    six calls in a route handler is a render path making decisions about their order.

    AN EMPTY CALCULATOR IS ITS RESTING STATE, not a failure. Both boxes blank returns None with
    `trade_pricing.WHY_NOTHING_ASKED`, which the page shows as an invitation rather than a fault.

    THE TWO ABSENCES ARE DIFFERENT AND BOTH ARE REAL. "Nothing you typed matched" is a per-line
    reason from the ladder; "nothing is loaded to match against" is a whole-surface one, and
    returning the first when the second is true tells the owner their spelling is wrong when the
    data is simply missing.
    """
    asked = ((send or "").strip(), (receive or "").strip())
    if not any(asked):
        return None, tp.WHY_NOTHING_ASKED
    if not (getattr(merger, "is_trade_values_loaded", False)
            or getattr(merger, "is_loaded", False)):
        return None, WHY_NO_PRICING_SOURCE
    send_rows = tp.price_side(send or "", merger)
    recv_rows = tp.price_side(receive or "", merger)
    send_total, send_why = tp.side_total(send_rows)
    recv_total, recv_why = tp.side_total(recv_rows)
    bal = tp.balance(send_total, recv_total)
    band = tp.verdict(bal)
    ages, ages_why = trade_source_ages(merger, snap)
    return {
        "send": send_rows,
        "receive": recv_rows,
        "send_total": send_total,
        "send_total_why": send_why,
        "receive_total": recv_total,
        "receive_total_why": recv_why,
        "balance": bal,
        "band": band,
        # THE BAND'S MEANING TRAVELS WITH IT. A page that had the name and not the meaning would
        # have to spell out what "slight" is, which is the producer's sentence (`#126`, `#453`).
        "band_means": tp.BAND_MEANS.get(band) if band else None,
        "band_why": "" if band else (bal.get("why") or ""),
        "source_ages": ages,
        "source_ages_why": ages_why,
        # ECHOED so the boxes survive the round trip. The page may not reconstruct what was
        # asked from the rows: a consideration line carries no price and an unmatched line
        # carries no position, so rebuilding the text from the rows would lose nothing visible
        # and assert something that was never typed.
        "asked_send": asked[0],
        "asked_receive": asked[1],
    }, ""


def stored_board_from(snap: dict, merger, league_id: str, snapshot_id: str,
                      live_players_db_stamp: str | None = None) -> tuple:
    """`#444b`. ONE stored board: which board it was, whether it still holds, and its candidates.

    THE SAME STALENESS READ AS THE LIST, through the same `record_summary`, so a board cannot
    say one thing on the history page and another on its own (`#126`). That includes the
    surface-side gap: this server has no `live_pool_scope` here either, and the detail page
    says so in the same words the list does.

    THE CANDIDATE ROWS ARE THE RECORD'S OWN ORDER, unchanged. `stored_candidate_rows`'
    docstring is the rule and it is worth restating at the boundary: "it is what was on the
    screen, and re-sorting it would make this a new board rather than a stored one". Nothing
    here sorts, filters or totals.

    A MISSING RECORD IS AN ABSENCE WITH A REASON, not a 404 page with nothing on it (`#187`).
    The id travels in the URL, so a stale bookmark or a record deleted since the list was drawn
    is an ordinary outcome rather than an error.
    """
    import draft_history
    import draft_history_ui as dhu
    lid = str(league_id or "")
    sid = str(snapshot_id or "")
    if not lid or not sid:
        return None, "this request named no league or no stored board, so there is nothing to open"
    record = draft_history.load_snapshot_record(lid, sid)
    if record is None:
        return None, (f"no stored board with this id is on disk for this league. It may have "
                      f"been deleted since the history list was drawn, or the record may be "
                      f"damaged \u2014 a file that will not parse is skipped when the history "
                      f"is read, and counted on the history page rather than listed")
    draft_info, draft_why = draft_from(snap)
    if draft_info is None:
        return None, (f"this board is stored, but whether it still holds is checked against the "
                      f"draft as it stands now, and there is no draft to check against: "
                      f"{draft_why}")
    summary = dhu.record_summary(
        record, draft_info.get("picks") or [], merger,
        live_pool_scope=None,          # stated, not forgotten -- see `draft_history_from`
        live_players_db_stamp=live_players_db_stamp)
    return {"summary": summary,
            "rows": dhu.stored_candidate_rows(record),
            # THE COLUMN ORDER IS THE PRODUCER'S, carried so the page places rather than
            # re-derives it (`#338`). `stored_candidate_rows` keys its dicts by heading, and a
            # page iterating `dict` order would be depending on an insertion order nothing
            # promises.
            "columns": [h or f for f, h, _digits in dhu.CANDIDATE_COLUMNS]}, ""


#: `#492`. THE OWNER'S PLAN -> THE ENGINE'S OWN INPUT, and NO NEW MAGNITUDE, which is the whole
#: reason this mapping is defensible (`#56`). `compute_draft_board` has had three modes since
#: long before anybody asked for a team plan, each with its own argued-for behaviour, and a
#: team horizon is exactly the question those three answer. What `#492` adds is that the owner
#: gets to choose one, instead of this file choosing for him in silence.
#:
#: THE MODE STRINGS ARE THE ENGINE'S, NOT THIS FILE'S INVENTION, and a test derives them from
#: `draft_room`'s own source rather than trusting this dict: `compute_draft_board` compares
#: `mode` against bare literals and exports no constants for them, so a rename there would
#: otherwise leave these three silently unreachable and every plan would price identically.
PLAN_BOARD_MODE = {
    league_format.CONTENDING: "balanced",
    league_format.RETOOLING: "auto",
    league_format.REBUILDING: "upside",
}

#: The mode the served Draft Room has used since `#397` -- chosen by this file, stated to
#: nobody. It never enters upside scoring and keeps roster fit at every round, which is a
#: CONTENDER'S posture, so every league with no plan set has been drafting as if it were
#: contending and no page said so. Naming it is half of what `#492` is for.
UNPLANNED_BOARD_MODE = "balanced"

#: Why the board is priced the way it is when NOBODY HAS SAID. One home, because a page places
#: a reason and never composes one (`#338`).
#:
#: THERE IS NO PLANNED TWIN OF THIS SENTENCE, and the first draft had one: "you set this league
#: to Rebuilding, and the board is priced upside because of it". Rendered, it sat directly under
#: a strip already reading "Priced for: Rebuilding [upside]" -- one fact, twice, in two
#: typefaces, which is `#453`'s shape and was found by looking at the page. When a plan IS set
#: the strip says everything the strip needs to; what a reader does not have is what that plan
#: MEANS, and `league_format.PLAN_MEANS` is the one home for that.
WHY_NO_PLAN_CHOSE_THIS = ("no plan is set for this league, so the board is priced {mode} -- "
                          "which is a contender's posture, and has been the unstated default "
                          "since this room was built")


def board_mode_for(league_id: str | None) -> tuple[str, str, str | None]:
    """`(mode, why, plan)` -- how this league's board is priced and who decided.

    THREE VALUES BECAUSE THE PLAN IS NOT DERIVABLE FROM THE MODE (`#190`/`#346`). Contending
    and "nobody has said" both price `balanced`, so a consumer handed the mode alone cannot
    tell a stated intention from an unstated default -- which is exactly the distinction this
    item exists to make visible. `plan` is None for the second case and the sentence says so.

    THE TWO SENTENCES ANSWER DIFFERENT QUESTIONS, deliberately. With no plan, `why` explains
    why the board is priced at all the way it is -- nobody chose it. With a plan, the mode and
    the plan are both already on the page, so `why` carries what a reader does NOT have: what
    the plan they chose actually means.
    """
    plan = league_format.get_team_plan(league_id)
    if plan:
        return PLAN_BOARD_MODE[plan], league_format.PLAN_MEANS[plan], plan
    return (UNPLANNED_BOARD_MODE,
            WHY_NO_PLAN_CHOSE_THIS.format(mode=UNPLANNED_BOARD_MODE), None)


def draft_board_from(snap: dict, players_db: dict, merger, owner_id: str | None = None
                     ) -> tuple[dict | None, str]:
    """The board for MY NEXT PICK in this league's draft, or `None` and the REASON.

    `#397`. The fourth room's producer, and it is deliberately NOT part of `from_snapshot`:
    every room shares that call, a board build costs 0.3-1.4s, and the Roster, Matchup and
    League rooms make no draft claim. Pricing a draft inside it would tax three rooms for a
    fourth's answer.

    **THROUGH `pick_synthesis.build_snapshot`, NEVER `compute_draft_board` DIRECTLY**, for two
    reasons and the second is a trap. `CLAUDE.md` says the architecture is "`draft_room.py` is
    base valuation, `pick_synthesis.py` is the contextual layer on top of it", and `app.py`'s
    Draft Room goes through the contextual layer -- so a served room calling the base layer
    would answer a different question about the same league (`#126`). And **the two defaults
    disagree**: `build_snapshot(mode="balanced")` against `compute_draft_board(mode="auto")`,
    where auto switches to UPSIDE scoring once the round reaches `upside_round` and upside
    "drops universal_value/need_bonus/eligibility_bonus entirely". A direct call would have
    priced later rounds differently from the Streamlit room with nothing on either page saying
    so. `mode` is therefore passed EXPLICITLY here rather than defaulted.

    THE PRICING PREAMBLE IS `priced_claims`', not a new one: capture-backed universe,
    `set_league_format` BEFORE anything is priced, the hint DERIVED from the league's own
    settings, and the season projections from the same snapshot. **REFUSE BEFORE THE SIDE
    EFFECT** -- `set_league_format` mutates the shared merger, so a request that was always
    going to be refused must not reach in and change which rankings export every other caller
    prices against (`#371`).
    """
    import draft_battery as db
    import draft_room as dr
    import draft_strategy as ds
    import league_config as lc
    import pick_synthesis as ps
    import sleeper_client as _sc

    draft, why = draft_from(snap)
    if draft is None:
        return None, why
    league = (snap or {}).get("league") or {}
    rosters = (snap or {}).get("rosters") or []

    mine = _sc.find_roster_for_user(rosters, owner_id) if owner_id else None
    if mine is None:
        return None, (
            f"no roster in this league belongs to {owner_id!r}" if owner_id else
            "this server does not know which Sleeper user you are, so it cannot tell which "
            "seat in this draft is yours \u2014 and it will not pick one for you. Enter your "
            "Sleeper username on the home page and press FIND LEAGUES")
    my_roster_id = str(mine.get("roster_id"))

    # THE RAW SLEEPER DRAFT, not `draft_from`'s summary. `pick_order_for_draft` reads
    # `draft_order` (user_id -> slot), which the summary deliberately does not carry: that
    # summary is also `/status`'s field value, and a diagnostic has no business holding the
    # owner's league-mates' Sleeper ids.
    #
    # CAUGHT BY READING A REFUSAL THAT WAS PLAUSIBLE AND WRONG. Passing the summary made
    # `pick_order_for_draft` see no `draft_order` and answer "this draft's pick order and round
    # count are not set on Sleeper's side yet" -- about a draft whose order WAS set. The
    # measurement skill's whole subject is that the failure to fear is not a crash but a
    # plausible answer about something else, and a refusal is an answer.
    raw = next((d for d in ((snap or {}).get("drafts") or [])
                if (d or {}).get("draft_id") == draft["draft_id"]), None)
    if raw is None:
        return None, (f"this snapshot names draft {draft['draft_id']!r} as the one it pulled "
                      f"picks for and does not list it \u2014 a torn capture")
    order, order_why = ds.pick_order_for_draft(raw, rosters)
    if order is None:
        return None, order_why

    picks = draft.get("picks") or []
    on_the_clock = len(picks)
    if on_the_clock >= len(order):
        return None, (f"this draft's {len(order)} picks are all made \u2014 there is no next "
                      f"pick to recommend")
    # MY NEXT PICK, WHICH MAY BE THE ONE ON THE CLOCK. `find_next_pick_index` looks strictly
    # after its argument, so asking it about `on_the_clock - 1` includes the current pick
    # when that pick is mine -- the case the room exists for.
    target = (on_the_clock if str(order[on_the_clock]) == my_roster_id
              else ds.find_next_pick_index(order, my_roster_id, on_the_clock - 1))
    if target is None:
        return None, (f"your seat has no pick left in this {len(order)}-pick draft, so there "
                      f"is nothing to recommend")

    num_teams = lc.team_count(league, pick_order=order)
    rnd = lc.round_of(target, num_teams)
    slot = (target % num_teams) + 1 if num_teams else None
    label = f"{rnd}.{slot:02d}" if rnd and slot else "?"

    # `#450`: THE PLACEHOLDER SLOTS COME OUT BEFORE THE BOARD IS PRICED, not after.
    # `fills_required_slot` ranks a position that is the ONLY one eligible for a required slot
    # as unopposed, so three kicker slots put 18 kickers in the top 40 of this league's board
    # and the best of them at row 18 of 1908. Measured ON and OFF in one process against the
    # real universe: with the arrangement set, kickers leave the board entirely (1908 -> 1858
    # rows, exactly the 50 kickers) and the top 40 becomes QB 25 / WR 6 / RB 6 / TE 3.
    #
    # A COPY, never a mutation: `league` is the caller's snapshot payload and every other room
    # reads it. Stripping it in place would make the Roster room's slot list disagree with the
    # snapshot it came from, which is `#391`'s shape.
    # `#451c`: THE QUEUE IS READ FROM THE UNSTRIPPED LEAGUE, before the copy below removes the
    # placeholder slots. `placeholder_queue` counts those slots to know how deep the queue runs
    # ("3 K slots, so 3 rounds"), and the stripped copy has none of them -- reading it after
    # would report a queue zero rounds deep on exactly the leagues that have one.
    queue = placeholder_queue(league, picks[:target], players_db, merger,
                              season=(snap or {}).get("nfl_state", {}).get("season"))
    _kept = league_format.without_placeholder_slots(
        str(league.get("league_id") or "") or None, league.get("roster_positions") or [])
    if _kept != list(league.get("roster_positions") or []):
        league = dict(league, roster_positions=_kept)

    merger.set_league_format(db.league_format_hint(league))   # AFTER every refusal above
    board_mode, mode_why, plan = board_mode_for((league or {}).get("league_id"))
    board = ps.build_snapshot(
        merger, players_db, picks[:target], order, target, my_roster_id, league,
        pick_label=label,
        # EXPLICIT, NOT DEFAULTED. See the docstring: the two layers' defaults disagree and a
        # silent `auto` would price this room's later rounds unlike the Streamlit room's.
        # `#492`: it is still explicit and is now the OWNER'S, not this file's. With no plan
        # set `board_mode_for` returns the same "balanced" this line carried as a literal, so
        # an unplanned league prices byte-identically to before.
        mode=board_mode,
        sleeper_projections=(snap or {}).get("season_projections") or None,
        sleeper_basis=dr.SLEEPER_BASIS_SEASON_SUM)
    return {
        "board_mode": board_mode,
        "board_mode_why": mode_why,
        "team_plan": plan,
        "team_plan_why": "" if plan else league_format.WHY_NO_PLAN,
        "pick_label": board.pick_label,
        "round": board.round,
        "on_the_clock": on_the_clock,
        "my_next_index": target,
        "is_my_turn": target == on_the_clock,
        "waiting_picks": target - on_the_clock,
        "draft_id": draft["draft_id"],
        "draft_status": draft["status"],
        "pulled_at": draft["pulled_at"],
        # THE AGE IS MEASURED HERE, NOT AT RENDER (`#338`). The page placed
        # `age_seconds(pulled_at)` itself, which is a derivation -- and against a
        # fixture's fixed clock it rendered "pulled 535338m ago", a year, on a board
        # whose picks were 90 seconds old. Plausible-looking and wrong, which is the
        # failure this project fears most, on the one claim this room calls
        # non-negotiable. Measured at produce time it is correct for a live read AND
        # reproducible for a committed fixture.
        "picks_age_seconds": age_seconds(draft["pulled_at"]),
        "pick_count": draft["pick_count"],
        # `#396`: a SHORT pick order is a third state, not a failure. It travels so the page
        # can say every wait it shows is shorter than the real one.
        "order_caveat": order_why,
        "candidates": [dataclasses.asdict(c) for c in board.candidates],
        # `#451c`: THE SECOND RANKING, on the chart's own scale, which is the only scale the
        # rookie pick can appear on at all. The owner ruled for it on 2026-12-26 after `#451b`
        # measured why the pick cannot join the board's ordering. Built from the UNSTRIPPED
        # league above, because `placeholder_queue` has to see the K slots `_kept` removed --
        # the board must not price kickers AND the queue must know how many slots there are,
        # which are two different readings of one payload and the reason this takes `league`
        # before the copy rather than after.
        "second_ranking": rp.alongside(
            merger,
            [dataclasses.asdict(c) for c in board.candidates][:SECOND_RANKING_ROWS],
            ((queue or {}).get("next") and
             rp.PickAsset(**(queue or {})["next"])) or None),
        "placeholder_queue": queue,
        # `#437`: HOW MANY FIELDS A CANDIDATE CARRIES, from the dataclass rather than from a
        # page. The Draft Room's footnote spelled "fifty-seven" into prose, and
        # `test_display_contract_boundary` pins that same number against
        # `CandidateSnapshot` -- its own comment records the bump 56 -> 57 when `risk_basis`
        # landed. So the count moves, the pin fires, somebody bumps it, and the page goes on
        # saying fifty-seven. Read off the dataclass here, which is the one thing that cannot
        # be wrong about it.
        "measured_fields": len(dataclasses.fields(ps.CandidateSnapshot)),
    }, ""


#: How many of the board's own candidates the chart-unit panel re-ranks. THE SAME SET THE BOARD
#: SHOWS, which is the point: a reader compares two orderings of one list, and a panel drawing
#: from a different list would be answering a different question. `build_draft.ALTERNATIVES` is
#: 6 alternatives plus the leader, so seven; this is wider so the pick has neighbours on both
#: sides, and the page decides how many of them to draw (`#338`).
SECOND_RANKING_ROWS = 12


#: Why the players payload is not in the snapshot, in the one place a surface can read it.
#: `#408` measured this: `sync_league` IS HANDED the payload -- both `app.py` callers pass
#: `client.get_players()` in, because that call also warms the ~10MB cache -- and its own
#: docstring says "players_db IS IGNORED, and has been in every version of this file". So the
#: gap is not a missing fetch and cannot be closed by syncing again, which is exactly what a
#: reader would otherwise try. `#187`: the absence carries its reason rather than a 0.
PLAYERS_PREDATES_CAPTURE = (
    "this snapshot was taken before the sync started recording the player database, so nothing "
    "on disk can answer questions about player fields -- age, injury status, experience. "
    "Re-sync this league and it will be here (`#410`)."
)

ARRIVED, PARTIAL, MISSING, NOT_CAPTURED = "arrived", "partial", "missing", "not captured"


def import_audit_from(snap: dict) -> tuple[dict | None, str]:
    """What the last sync actually brought back, read off the snapshot it wrote.

    `#409`, the fifth room's producer. The Streamlit room of this name runs SIX LIVE NETWORK
    PROBES behind a button; every served GET room reads disk, and this server reaches Sleeper
    only on its four POST routes. `#408` scoped the difference rather than porting it: four of
    those six probes ask about things `sync_league` already writes down, so the honest room is
    not a smaller version of the Streamlit one -- it is a different question. The Streamlit
    room asks "what can Sleeper tell me right now"; this asks **"what did my last import
    actually bring back, and what is missing from it"**, which is the question a reader of a
    snapshot can have answered truthfully.

    Every row carries a `why` when it is not `ARRIVED`. That is `#187` and it is the whole
    point of an audit: a row reading "0" tells a reader nothing about whether the sync failed,
    the league has none, or the field was never captured, and those three demand different
    actions. The `players` row is the sharpest case -- its absence is permanent until a
    producer changes, and a reader who does not know that will re-sync forever.

    THE AGE IS COMPUTED HERE, not on the page. `#397` is the reason: that room's builder
    derived a pick age against the FIXTURE'S frozen clock and rendered "pulled 535339m ago" on
    picks ninety seconds old. A fixture is a moment in a file; `time.time()` on a page that
    renders it is a different moment, and the subtraction is meaningless. The producer holds
    the real clock (`#338`).

    Returns the audit and a refusal reason; the reason is non-empty only when there is no
    snapshot at all, because a snapshot that synced and got nothing still has things to SAY.
    """
    if not snap:
        return None, ("no snapshot has been synced for this league yet, so there is no import "
                      "to audit")

    # Deferred, as `opponent_from` defers it: `sleeper_client` reaches the network at import
    # time for nothing this module needs, and a reader must stay cheap to construct.
    import sleeper_client as _sc

    rows: list[dict] = []

    def row(name, state, detail, why=""):
        rows.append({"name": name, "state": state, "detail": detail, "why": why})

    league = snap.get("league") or {}
    scoring = (league or {}).get("scoring_settings") or {}
    slots = (league or {}).get("roster_positions") or []
    if league and scoring and slots:
        row("League settings", ARRIVED,
            f"{len(scoring)} scoring rules, {len(slots)} roster slots")
    else:
        row("League settings", MISSING, "",
            "the league object is absent or empty, so every room that prices a lineup is "
            "working from defaults rather than from this league's own rules")

    rosters = snap.get("rosters") or []
    users = snap.get("users") or []
    named = _sc.roster_owner_names(rosters, users) if rosters else {}
    if rosters and len(named) == len(rosters):
        row("Teams and owners", ARRIVED, f"{len(rosters)} teams, every one named")
    elif rosters:
        row("Teams and owners", PARTIAL, f"{len(rosters)} teams, {len(named)} named",
            "Sleeper returned no display name or team name for the rest; they are shown by "
            "roster number, which is a label and not a claim about who owns them")
    else:
        row("Teams and owners", MISSING, "",
            "no rosters came back, so no room can show a team")

    want = snap.get("projection_request") or {}
    attempts = snap.get("projection_attempts") or []
    empty = [a for a in attempts if not (a or {}).get("count")]
    if want.get("count"):
        detail = f"week {want.get('week')} {want.get('season_type')}, {want['count']} players"
        if empty:
            row("This week's projections", PARTIAL, detail,
                f"{len(empty)} earlier attempt{'' if len(empty) == 1 else 's'} came back empty "
                "before this one answered; "
                "Sleeper's weekly endpoint is unofficial and returns nothing for a week it has "
                "not published yet")
        else:
            row("This week's projections", ARRIVED, detail)
    else:
        row("This week's projections", MISSING, "",
            f"{len(attempts) or 'no'} attempt(s) returned no players. This endpoint is "
            "unofficial; the rest of the app works without it, priced from Draft Sharks")

    cov = snap.get("season_projection_coverage") or {}
    answered, failed = cov.get("weeks_answered") or [], cov.get("weeks_failed") or []
    if cov.get("error"):
        row("Season projections", MISSING, "", str(cov["error"]))
    elif answered and not failed:
        row("Season projections", ARRIVED,
            f"{len(answered)} weeks, {cov.get('players') or 0} players")
    elif answered:
        row("Season projections", PARTIAL,
            f"{len(answered)} weeks, {cov.get('players') or 0} players",
            f"{'week' if len(failed) == 1 else 'weeks'} "
            f"{', '.join(str(w) for w in failed)} did not answer, so a season total is "
            "summed over fewer weeks than the season has")
    else:
        row("Season projections", MISSING, "",
            "no week answered, so nothing here is priced from Sleeper's own season view")

    matchups = snap.get("matchups") or []
    if matchups:
        row("Matchups", ARRIVED, f"{len(matchups)} roster entries this week")
    else:
        row("Matchups", MISSING, "",
            "no matchup rows came back, so the Matchup room has no opponent to compare against")

    picks = snap.get("draft_picks") or []
    if snap.get("draft_error"):
        row("Draft", MISSING, "", str(snap["draft_error"]))
    elif picks:
        row("Draft", ARRIVED, f"{len(picks)} picks made")
    elif snap.get("drafts"):
        row("Draft", PARTIAL, "a draft exists, no picks yet",
            "the draft has not started, so the Draft Room prices an opening board rather than "
            "a live one")
    else:
        row("Draft", MISSING, "",
            "this league has no draft on Sleeper's side")

    # `#410`. THREE CASES, AND CONFLATING ANY TWO IS THE DEFECT THIS ROOM EXISTS TO AVOID.
    # The key MISSING means this snapshot predates `#410` -- a fresh sync fixes it. The key
    # present as None means the sync ran with no payload in hand -- a different cause with a
    # different answer. A real summary means the question can finally be answered.
    if "players_summary" not in snap:
        row("Player database", NOT_CAPTURED, "", PLAYERS_PREDATES_CAPTURE)
    elif not snap.get("players_summary"):
        row("Player database", MISSING, "",
            "this sync was run without a players payload in hand, so there was nothing to "
            "record. The app's own sync passes one; a snapshot written by something else may "
            "not")
    else:
        summary = snap["players_summary"]
        total = summary.get("total") or 0
        present = summary.get("present") or {}
        ages = present.get("age")
        if total and ages:
            row("Player database", ARRIVED,
                f"{total} players, {ages} with an age, "
                f"{present.get('injury_status') or 0} with an injury status")
        elif total:
            row("Player database", PARTIAL, f"{total} players",
                "the payload arrived but carries none of the fields this room reports on, so "
                "nothing here can speak to player age or health")
        else:
            row("Player database", MISSING, "",
                "the players endpoint answered with no players at all")
    return {"rows": rows, "age_seconds": age_seconds(snap.get("synced_at"))}, ""


def holes_from(rows: list[dict], roster_positions: list[str],
               placeholders: dict | None = None) -> list[str]:
    """`structural_holes` -- the engine's answer, not a count derived here.

    `slot_coverage` takes NO `value` by design: whether a player is legal in a slot has nothing
    to do with his price, so this claim is computable from an unpriced roster. That is why it is
    the one claim this pass can supply from a snapshot.

    `placeholders` is `league_format.placeholder_slots` -- `{label: why}` for slots that are not
    positions in this league (`#450`). A SLOT THAT HOLDS A 2027 ROOKIE PICK IS NOT A HOLE AT A
    POSITION: reporting it as one renders as "No K on the roster" when what is missing is a
    pick, and sends the Draft Room looking for a kicker to fill it. Dropped here rather than
    filtered by the page, because which slots mean what is a fact about the league and a page
    derives nothing (`#338`).
    """
    slots = lo.slots_from_roster_positions(list(roster_positions or []))
    if not slots:
        return []
    cover = lo.slot_coverage([{"id": r["id"], "eligible": r["eligible"]} for r in rows], slots)
    occupied = {a["slot_id"] for a in cover["occupied"]}
    skip = set(placeholders or {})
    return sorted({s["label"] for s in slots
                   if s["slot_id"] not in occupied and s["label"] not in skip})


def bye_profile_from(rows: list[dict], roster_positions: list[str]) -> tuple[dict | None, str]:
    """`bye_profile`, or a REFUSAL carrying its reason. Never a profile built from zeros.

    THE REFUSAL IS THE POINT. `bye_collision` negates `value` to build a maximisation, so an
    unpriced roster -- every row at the neutral 0.0 -- returns `value_lost: 0.0` for every week.
    That is a measured-looking zero meaning "nothing was priced", which is `#346`'s defect
    arriving through a different door. The guard is here, in the code, so a caller cannot reach
    the wrong answer by forgetting.
    """
    unpriced = [r for r in rows if not r.get("priced")]
    if unpriced:
        # THE SENTENCE A PERSON READS, not an internals note. It used to end "Pricing is not
        # wired in this pass", which was true when it was written and went stale at `#359` --
        # the same class of defect as `#363`, in a string the page shows to the owner. A reason
        # is part of the product (`#187`), so it ages like the product and is corrected like it.
        # WRITTEN AS ENGLISH, because this string is RENDERED. The previous version carried
        # the house's ASCII `--` and a backticked item number straight onto the page, where
        # they read as leaked markup. Comments can cite `#346`; a sentence the owner reads
        # should not have to.
        return None, (f"{len(unpriced)} of {len(rows)} rostered players carry no price, so a "
                      f"bye cost cannot be measured for this roster. The lineup solve subtracts "
                      f"value, and an unpriced player is worth 0.0 to it \u2014 so every week "
                      f"would come back as 0.0 lost, which reads as \u201cno bye damage\u201d "
                      f"when what it means is \u201cnot priced\u201d.")
    if not rows:
        return None, "no rostered players"
    shape = lo.bye_concentration(rows, list(roster_positions or []))
    weeks = lo.bye_collision(rows, list(roster_positions or []))
    worst = max(weeks, key=lambda w: weeks[w]["value_lost"]) if weeks else None
    return {
        "weeks": {str(w): rec["value_lost"] for w, rec in weeks.items()},
        "worst_week": int(worst) if worst is not None else None,
        "worst_week_loss": weeks[worst]["value_lost"] if worst is not None else None,
        "worst_week_detail": weeks.get(worst) if worst is not None else None,
        "concentration": shape.get("concentration"),
        "total_loss": sum(rec["value_lost"] for rec in weeks.values()),
    }, ""


def format_label(league: dict) -> str:
    """The short label a league wears in a list: "Dynasty . 12 team . Full PPR", superflex and
    TE premium appended only when true.

    `#366`. Composed HERE and not in a builder, because `#338` says the render layer computes
    nothing -- a page may place this string but may not derive it. The parts come from
    `sleeper_client.league_format_summary`, which is already the one home for reading a league's
    own settings (`#126`); this adds no second opinion about what a league IS, only how to say it
    in four words.

    Returns "" rather than a guess when the league carries nothing to say, so the absence
    contract (`#187`) is the caller's to apply.
    """
    if not isinstance(league, dict) or not league:
        return ""
    import sleeper_client as _sc
    sm = _sc.league_format_summary(league)
    bits = []
    # DYNASTY IS NOT SAID, because in this app it is the default and saying it on every row is
    # noise the owner explicitly does not want ("I dont need all the variables"). Keeper and
    # Redraft ARE said, because those are the exception and the exception is the information.
    if sm.get("type") and sm["type"] != "Dynasty":
        bits.append(str(sm["type"]))
    if sm.get("superflex"):
        bits.append("superflex")
    if sm.get("teams"):
        bits.append(f"{sm['teams']} team")
    # KEYED ON "scoring", and the first version of this read "ppr_label" -- a name that does not
    # exist in that dict. It raised nothing: `.get` returned None, the branch was skipped, and
    # every label silently came back one part shorter. A missing key is not a missing value
    # (`#187`), so the floor below turns that class of mistake into a failure instead of a
    # quieter sentence.
    if sm.get("scoring"):
        bits.append(str(sm["scoring"]) + (" TE+" if sm.get("te_premium") else ""))
    if len(bits) < 2:
        # Every real league has a size and a scoring rule, whatever else it is or is not. Fewer
        # than two parts means a key this function reads was renamed out from under it, which is
        # the defect that already happened once -- so it is loud rather than short.
        raise KeyError(
            f"league_format_summary gave only {len(bits)} of the 2 parts this label needs "
            f"({bits}); a key it reads has been renamed")
    return " \u00b7 ".join(bits)


def from_snapshot(snap: dict, players_db: dict, byes: dict,
                  owner_id: str | None = None, merger=None,
                  capture_prov: dict | None = None) -> tuple[dict, Report]:
    """A snapshot `sleeper_client.sync_league` wrote -> the fixture shape, plus its report.

    The snapshot is READ, never written. This module holds no lock and performs no mutation,
    which is what makes a reader safe beside `app.py`'s single writer (`#354`).
    """
    kind = "snapshot"
    league = (snap or {}).get("league") or {}
    rosters = (snap or {}).get("rosters") or []
    users = (snap or {}).get("users") or []
    nfl = (snap or {}).get("nfl_state") or {}

    # WHOSE ROSTER THIS PAGE IS ABOUT, resolved through the one home that already owns the
    # question (`#126`). `sleeper_client.find_roster_for_user` returns None rather than guessing
    # -- "never guesses ... the same fail-soft-not-fabricate posture as the rest of this client"
    # -- and the first version of this function ignored it and fell back to `rosters[0]`.
    #
    # THAT FALLBACK SHIPPED. Every league row on the landing page described whoever Sleeper
    # happened to list first: real team names, real priced rosters, real depth labels, all about
    # OTHER MANAGERS. Not a crash -- a complete, confident page about somebody else, which is the
    # exact failure this project's measurement discipline exists for. An unknown owner is a
    # READ_FAILED (below), never a quietly substituted roster.
    import sleeper_client as _sc
    mine = _sc.find_roster_for_user(rosters, owner_id) if owner_id else None
    owner_unresolved = "" if mine else (
        f"no roster in this league belongs to {owner_id!r}" if owner_id else
        "this server does not know which Sleeper user you are, so it cannot tell which roster "
        "is yours \u2014 and it will not substitute another one. Enter your Sleeper username "
        "on the home page and press FIND LEAGUES: that records who you are. It adds nothing "
        "and changes none of your leagues")
    mine = mine or {}
    # `#468`: AN EMPTY ROSTER IS NOT A MEASUREMENT EITHER, AND NOTHING SAID SO. `#422`/`#424`
    # are both "a legitimate state painted as a fault", and this is the third: the owner's 2027
    # startup resolves its owner perfectly and holds NO PLAYERS, because nobody has drafted.
    # Every claim built from the roster then described an empty list rather than his team --
    # `holes_from([])` reporting that no rostered player can fill ANY slot ("No rostered player
    # can fill DB, DL, FLEX, IDP_FLEX, LB, QB, RB, SUPER_FLEX, TE, WR"), twenty unfilled slots
    # read as twenty submitted starters, and a depth chart with no rows read as a broken join.
    #
    # The comment above `holes_from` already names this exact sentence as a false statement
    # about a team, and the guard built for it is `owner_unresolved` -- which pre-draft is NOT.
    # Same false claim, second route in.
    #
    # NOT_COMPUTED, never READ_FAILED: the read is fine and the league is fine; there is simply
    # nothing yet to measure. The reason names the DRAFT rather than the wiring, and says what
    # will change it, because "go check your wiring" is the wrong instruction here.
    #: `#468`. Computed once; both the field and the fixture read it (`#126`).
    _league_week = _week_for_league(league, nfl)
    _draft_status = str((league.get("status") or "")).strip()
    roster_unfilled = "" if (owner_unresolved or (mine.get("players") or [])) else (
        "your roster in this league holds no players yet"
        + (f", and Sleeper reports the league as {_draft_status!r}" if _draft_status else "")
        + ". Nothing below is a fault in the read or a gap in your data -- there is nothing to "
          "measure until the draft happens. These checks will start answering the moment your "
          "first pick lands")
    user = next((u for u in users if u.get("user_id") == mine.get("owner_id")), {})
    settings = mine.get("settings") or {}
    wins, losses = settings.get("wins"), settings.get("losses")

    positions = league.get("roster_positions") or []
    rows = roster_rows(mine.get("players") or [], players_db, byes)

    # `#383`. Resolved BEFORE pricing so the opponent's roster goes through the same
    # `price_rows` call with the same contested set, below. With no resolved owner there is no
    # "mine", so there is nobody to be matched against and the reason says exactly that rather
    # than reporting a bye.
    opponent, opponent_why = (None, owner_unresolved) if owner_unresolved else \
        opponent_from(snap, mine, rosters, users)
    # `#389`. NOT GATED ON `owner_unresolved`, unlike the opponent above, and the asymmetry is
    # the finding rather than an oversight: who is top of this league is a fact about the
    # league. `standings_from` flags my row when it can and flags nothing when it cannot, so an
    # unresolved owner costs this surface one highlight instead of the whole table.
    standings, standings_why = standings_from(snap, mine)
    draft_info, draft_why = draft_from(snap)
    # CHEAP: `draft_from` reads the capture and prices nothing. When a draft IS there, the
    # reason says why no board came with it rather than leaving the key bare (`#187`).
    draft_board_why = draft_why or (
        "this snapshot carries a draft and this read did not price it \u2014 a board build is "
        "by far the most expensive thing this app does, and the rooms that share this call "
        "make no draft claim. The Draft Room prices it on request")
    # `#490`: THIS SENTENCE SAID "costs about two seconds" AND THE OWNER READS IT. `#452`
    # measured 4.14s and `#482` re-measured the real route at 4.5-4.9s warm and 29-33s COLD --
    # so the figure was 2x out warm and 15x out cold, on a page rather than in a docstring.
    # `#482` corrected `server.py`'s copy of it and left this one, which is the second home it
    # had (`#126`). It now states the SHAPE and no magnitude at all, because `#482b` is the
    # entry about a figure in prose being read past its own caveat: a sentence with no number
    # in it cannot go 15x stale.
    #: `#385`. None until a merger prices the roster: an unpriced roster would make every
    #: option cost 0.0 against an optimum of 0.0, which is not a cheap decision, it is no
    #: measurement at all (`#187`).
    options = None

    # WITH A MERGER, THE EXPENSIVE CLAIMS BECOME AVAILABLE. Without one the page still renders,
    # and the two claims it cannot make say so rather than reporting a measured-looking zero.
    thin: list[dict] = []
    claims = None
    thin_state, thin_why = NOT_COMPUTED, (
        "positional depth needs the priced universe (`depth_chart.positional_depth` over a "
        "merger-backed pool); no merger was supplied to this read")
    if merger is not None:
        # The contest is counted over EVERY player identified in this league, not over the one
        # roster being rendered -- counting over the rendered roster alone is the original
        # defect, where the contest evaporates if the other claimant sits elsewhere.
        league_rows = []
        for other in rosters:
            league_rows.extend(roster_rows(other.get("players") or [], players_db, byes))
        # `#383`: ONE contested set, computed over the whole league, used for BOTH sides. Two
        # sets would be two pricings, and a comparison between two pricings is not a
        # comparison -- the same player could carry a different number on each half of the
        # page with nothing on it to say why.
        contested = contested_keys(league_rows, merger)
        rows = price_rows(rows, merger, contested)
        if opponent is not None:
            opponent = dict(opponent, roster=jsonable_rows(
                price_rows(roster_rows(opponent["players"], players_db, byes),
                           merger, contested)))
        # `#385`: COMPUTED HERE, BEFORE `jsonable_rows` FLATTENS THE SETS. `slot_alternatives`
        # intersects `eligible` against each slot, so it needs the solver shape -- the same
        # reason `#351` had to be careful about where that conversion happens.
        #
        # MINE ONLY, deliberately. The opponent's bench is not a decision I can make; printing
        # what HE could do instead would be "every variable" (the owner's rule rejects it) and
        # would also invite reading his alternatives as predictions, which they are not.
        if rows and positions:
            import lineup_optimizer as _lo
            options = _lo.slot_alternatives(rows, positions)
        thin, _my_key, join_fail, claims, _depth = priced_claims(
            snap, players_db, merger, owner_id)
        if join_fail:
            # A MISSED JOIN IS A WIRING ERROR, NOT AN ABSENCE, and this is the one place the
            # distinction is load-bearing: an empty depth row renders as "no thin positions",
            # which is a page that looks healthy and is lying.
            #
            # `#468`: BUT `join_fail` NOW CARRIES TWO CAUSES AND ONLY ONE OF THEM IS WIRING.
            # A roster with no players has no depth row, and that is arithmetic rather than a
            # fault -- `priced_claims` says so in its own words now, and this is the one field
            # that was still painting the owner's undrafted 2027 league as WIRED WRONG after
            # the other four were fixed. One field, one verdict: the banner counts problems in
            # the read, so a single mis-stated state is a whole false headline.
            #
            # `roster_unfilled` is preferred as the REASON over the depth chart's own, so the
            # fields that follow from one cause carry one sentence (`#434`).
            thin, claims = [], None
            thin_state = NOT_COMPUTED if roster_unfilled else READ_FAILED
            thin_why = roster_unfilled or join_fail
        else:
            thin_state, thin_why = MEASURED, ""

    # `#371`: WITH NO RESOLVED OWNER THERE IS NO ROSTER, so nothing roster-derived is computed.
    # `rows` is empty in that case, and `holes_from([])` dutifully reports that no rostered
    # player can fill ANY slot -- which rendered on the owner's own league as "No rostered
    # player can fill DB, DL, FLEX, IDP_FLEX, LB, QB, RB, SUPER_FLEX, TE, WR. No amount of value
    # fixes it." That is a true statement about an empty list and a false one about his team,
    # and it sat directly beneath a banner saying the read had failed.
    #
    # An empty list is not a measurement of anything. These become READ_FAILED carrying the same
    # reason the banner carries, so the page cannot contradict its own header.
    # `#450`: WHICH SLOTS ARE NOT POSITIONS IN THIS LEAGUE. Read here, beside the claim it
    # changes, rather than threaded in as a parameter: the id is already derivable from the
    # league payload, and `league_format` is the one home for manual per-league facts.
    _holes_lid = str(league.get("league_id") or "")
    placeholders = league_format.placeholder_slots(_holes_lid or None)
    if owner_unresolved or roster_unfilled:
        holes, profile, refusal = None, None, ""
        # `#468` again: an unresolved owner is a READ failure and an undrafted roster is a
        # legitimate state, so the census reuses whichever sentence already describes the
        # cause rather than composing a third one (`#126`).
        census, census_why = None, (owner_unresolved or roster_unfilled)
    else:
        holes = holes_from(rows, positions, placeholders)
        profile, refusal = bye_profile_from(rows, positions)
        census, census_why = roster_census(rows, positions)

    # `#459`: THE OWNER'S SUBMITTED LINEUP, not the one `optimize_lineup` would recommend.
    # `lineup_cautions` returns None when no lineup was submitted, which is the state
    # `NO_LINEUP_MEANS` already has a sentence for one field up -- so the absence is reused
    # rather than re-worded (`#126`).
    # `#460`: THE SLOT LABELS, so an empty slot can be NAMED rather than numbered.
    # `slots_from_roster_positions` is the one home for which roster_positions entries are
    # starting slots (`#126`), and it is applied here rather than inside `player_universe`
    # because that module imports nothing of this app's and should keep it that way.
    import lineup_optimizer as _lo
    _slot_labels = [s["label"] for s in _lo.slots_from_roster_positions(positions or [])]
    cautions = None if (owner_unresolved or roster_unfilled) else pu.lineup_cautions(
        mine.get("starters") or None, players_db,
        (snap or {}).get("projections"),
        (league.get("scoring_settings") or {}),
        _slot_labels,
    )

    fields = [
        _state_for("league_name", league.get("name"), kind),
        # `#468`: A FUTURE SEASON HAS NO CURRENT WEEK, AND THIS ONE PRINTED THE NFL'S.
        # `nfl_state` is about the NFL, not about this league: on the owner's 2027 startup it
        # correctly reads week 16 of the 2026 regular season, and the dashboard rendered
        # "Die-hards · superflex · 16 team · Full PPR TE+ · week 16" for a league whose season
        # has not begun. The week was right about football and meaningless about the league,
        # which is the `#187` distinction -- a number that cannot apply is not a measurement.
        # `_state_for` CANNOT EXPRESS THIS ONE, and that is why the Field is built by hand.
        # `current_week` is in EXPECTS, and EXPECTS is checked BEFORE the structural fallback,
        # so any None becomes READ_FAILED with "this is a defect in the read" -- which is right
        # for a capture that lost the week and false for a league that does not have one yet.
        # The comment above `NO_PLAYERS_MEANS` describes exactly this shape at `record`; this
        # is the same split one field further in.
        #
        #   league has a week                   -> MEASURED
        #   league does not, but the NFL does   -> STRUCTURAL: its season has not started
        #   neither has one                     -> the capture lost it, so READ_FAILED
        (Field("current_week", _league_week, MEASURED) if _league_week is not None
         else Field("current_week", None, STRUCTURAL, _NO_WEEK_YET)
         if (nfl or {}).get("week") is not None
         else _state_for("current_week", None, kind)),
        _state_for("team", user.get("display_name"), kind),
        _from_resolved_roster("roster", mine, "players", kind, NO_PLAYERS_MEANS),
        _state_for("roster_positions", positions or None, kind),
        _from_resolved_roster("starters", mine, "starters", kind, NO_LINEUP_MEANS),
        _state_for("record", f"{wins}-{losses}" if wins is not None and losses is not None
                   else None, kind,
                   f"this snapshot reports no won-lost record for your roster \u2014 "
                   f"{NO_RECORD_MEANS}"),
        (Field("whose_roster", user.get("display_name") or mine.get("roster_id"), MEASURED)
         if not owner_unresolved
         else Field("whose_roster", None, READ_FAILED, owner_unresolved)),
        # `#468`: THE EMPTY-ROSTER CASE IS NOT_COMPUTED, NOT READ_FAILED. An unresolved owner
        # is a real read failure and keeps READ_FAILED; a roster nobody has drafted into is a
        # legitimate state, and painting it as a fault is what `#422` and `#424` are about.
        (Field("roster_census", census, MEASURED) if census is not None
         else Field("roster_census", None,
                    READ_FAILED if owner_unresolved else NOT_COMPUTED, census_why)),
        (Field("structural_holes", holes, MEASURED) if not (owner_unresolved or roster_unfilled)
         else Field("structural_holes", None,
                    READ_FAILED if owner_unresolved else NOT_COMPUTED,
                    owner_unresolved or roster_unfilled)),
        (Field("bye_profile", profile, MEASURED) if profile is not None
         else Field("bye_profile", None,
                    READ_FAILED if owner_unresolved else NOT_COMPUTED,
                    owner_unresolved or roster_unfilled or refusal)),
        (Field("thin_positions", thin, MEASURED) if thin_state == MEASURED
         else Field("thin_positions", None, thin_state, thin_why)),
        # `#459`. NOT_COMPUTED rather than READ_FAILED when no lineup was submitted: a roster
        # with an empty starters array is a real preseason state, not a broken read, and
        # `#422`/`#424` are both about a legitimate state painted as a fault.
        (Field("lineup_cautions", cautions, MEASURED) if cautions is not None
         else Field("lineup_cautions", None,
                    READ_FAILED if owner_unresolved else NOT_COMPUTED,
                    owner_unresolved or roster_unfilled or NO_LINEUP_MEANS)),
        # `#395`. REPORTED, NOT YET IN THE PAYLOAD, and that is `#381`'s shape deliberately
        # repeated: `starters` was measured and reported as a field long before it entered
        # `fx`, because nothing read it, and `page_contract` would call an unread payload key
        # dead weight. `/status` renders every field in this list, so the capture has a real
        # consumer from its first commit; the payload keys arrive with the room.
        (Field("draft", draft_info, MEASURED) if draft_info is not None
         else Field("draft", None, NOT_COMPUTED, draft_why)),
    ]
    if owner_unresolved:
        # `#434`: ONE PROBLEM, not six. Every other failure here is downstream of the roster
        # that could not be resolved, and each now carries that reason rather than a generic
        # "defect in the read" that is false for this cause.
        fields = failures_following_from(fields, "whose_roster", owner_unresolved)
    report = Report(kind, str(league.get("league_id") or "?"), tuple(fields),
                    (snap or {}).get("synced_at"))

    # `#409`: cheap -- pure dict reads off this same snapshot -- so it is produced here
    # rather than deferred to its route, and every room carries it for free.
    import_audit, import_audit_why = import_audit_from(snap)

    fx = {
        "league": {"roster_positions": positions,
                   "starting_slots": len(lo.slots_from_roster_positions(list(positions)))},
        "league_name": league.get("name"),
        # `#366`: the row's second line. Absent from every snapshot until now, so
        # `row["arm"] or row["format"]` was None and the line rendered EMPTY.
        "arm": format_label(league),
        "team": user.get("display_name"),
        "record": report.by_name("record").value,
        "current_week": _league_week,
        # `#468`. The REASON travels beside the value, the way `opponent_why` does, because
        # the page had its own sentence for this absence -- "no current week is on file" --
        # and that sentence is now false: the week IS on file, it just is not this league's.
        # A render layer that owns a reason owns a fact (`#338`), and two homes for one
        # absence drift the moment a second cause appears, which is what just happened.
        "current_week_why": (
            _NO_WEEK_YET if _league_week is None and (nfl or {}).get("week") is not None
            else ""),
        # `#381`: THE PAYLOAD CARRIES IT BECAUSE SOMETHING FINALLY READS IT. `starters` has
        # been measured and reported as a field since this function existed (see `fields`
        # above, and `EXPECTS["snapshot"]`), but it never went into the payload, because no
        # page consumed it. The Roster room is its first consumer, and `page_contract` (`#376`)
        # is what caught the gap: the FIXTURE payload carries `starters` and this one did not,
        # so a room marking seated players would have worked on every committed mockup and
        # shown zero on every real league -- `#366`'s defect exactly, which shipped for a month
        # with 4,600 tests green.
        #
        # `or None`, NOT `or []`. An empty list asserts that a lineup was submitted and seats
        # nobody; None says no lineup has been submitted at all. Different facts, and `#187`
        # forbids collapsing them -- the reason travels in the field's basis.
        "starters": mine.get("starters") or None,
        # `#383`. None when there is no opponent, and `opponent_why` beside it says why --
        # a bye and a torn snapshot are different facts and the page must not flatten them.
        "opponent": opponent,
        "opponent_why": opponent_why,
        # `#389`. The League room. `None` with `standings_why` beside it when the snapshot
        # cannot support a table -- a torn file and a league that has not scored a game are
        # different facts and neither renders as 0-0.
        "standings": standings,
        "standings_why": standings_why,
        # `#397`. THE DRAFT ROOM'S KEYS, WRITTEN HERE AND FILLED BY THE ROUTE.
        #
        # `draft_board_from` is NOT called from this function, deliberately: a board build is
        # ~1.8s warm and every room shares this call, so the Roster, Matchup and League rooms
        # would each pay it for a claim none of them makes. The Draft Room's route prices the
        # board and replaces `draft_board` with the real one.
        #
        # SO WHY WRITE THEM AT ALL? Because `page_contract` (`#376`) surveys THIS function's
        # payload, and a page reading a key no producer writes is a DEAD READ -- the ratchet
        # that caught `#381`'s `starters` gap before a line reached the tree. Writing the pair
        # here with an honest absence means the room's reads are answered on every fx, priced
        # or not, rather than only on the one route that fills them.
        "draft_board": None,
        "draft_board_why": draft_board_why,
        # `#444`. THE DRAFT HISTORY ROOM'S KEYS, on the same terms and for the same reason.
        # `draft_history_from` prices nothing, but it reads a directory and runs a staleness
        # comparison per stored record, and the six other rooms make no history claim. Written
        # here with an honest absence so `page_contract` sees a producer for the room's reads.
        # `#444b`. ONE stored board, on the same deferral terms: its id lives in the URL and
        # this function has not seen one, so the key is written with an honest absence and the
        # detail route fills it.
        "stored_board": None,
        "stored_board_why": (
            "a stored board is opened by its own id, and this read was not given one \u2014 "
            "the Draft History room lists the boards and each links to its own page"),
        "draft_history": None,
        "draft_history_why": (
            "this read did not open the stored-board history \u2014 it costs a directory read "
            "and one staleness comparison per record, and the rooms that share this call make "
            "no history claim. The Draft History room reads it on request"),
        # `#497`. THE TRADE ROOM'S KEY, deferred for a reason none of the others share: the
        # trade does not exist in the snapshot at all. It is ASKED -- two boxes of free text in
        # the query string -- so this call has not merely declined to compute it, it has not
        # been told what to compute. Written here with its own absence so `page_contract` sees
        # a producer for the room's reads rather than a key that appears from a route.
        "trade": None,
        "trade_why": (
            "this read was not given a trade to price \u2014 both sides are free text the "
            "owner enters, and a snapshot carries no proposal. The Trade Calculator prices "
            "what is typed into it"),
        # `#498`. THE SECOND READ'S KEY, on the same terms: a roster-fit comparison needs a
        # priced trade to compare against, and this read has not been given one.
        "trade_fit": None,
        "trade_fit_why": (
            "a roster-fit read compares the rooms you hold now against the rooms you would "
            "hold after a trade, and this read was not given a trade"),
        # `#409`. Unlike `draft_board`, which is left None because PRICING one costs seconds
        # and three rooms make no draft claim, the audit is pure dict reads off this same
        # snapshot -- so it is produced here rather than deferred to its route, and every room
        # carries it for free. `page_contract` is what insisted: the page read these two keys
        # and nothing wrote them, which is `#381`'s dead read found before a render.
        "import_audit": import_audit,
        "import_audit_why": import_audit_why,
        # `#385`. `lineup_options` is None when nothing priced the roster, so the surface
        # renders an absence rather than a table of free swaps.
        "lineup_options": options,
        "roster": jsonable_rows(rows),
        # `#490`. CHEAP and shared: a census walks the roster once and reads no baseline, so
        # every room gets it for microseconds -- unlike the board, which is why that one is
        # `None` with a reason two keys up. The Draft Room places it on its EMPTY state, where
        # the owner has no next pick and the room has nothing else true to say.
        "roster_census": census,
        "roster_census_why": census_why,
        "structural_holes": holes,
        "lineup_cautions": cautions,
        "_provenance": {
            "source": kind, "synced_at": (snap or {}).get("synced_at"),
            # `#469`: the STAMP grammar, not the state vocabulary. See `basis_stamp`.
            "basis": {f.name: basis_stamp(f) for f in fields},
            # `#368`: the STATE crossed this boundary and the REASON did not. `bye_profile_from`
            # composes an exact sentence -- "7 of 25 rostered players are unpriced, and
            # `bye_collision` negates `value` ..." -- and the page rendered a generic em dash
            # instead, because the only thing that travelled was the word "not_computed".
            # `#187` says an absence carries its reason. It was computed; it just never arrived.
            "why": {f.name: f.why for f in fields if f.why},
            # What the ids were resolved against, so Provenance can DATE the capture instead of
            # rendering an absence for something the server is holding.
            "players_db": capture_prov,
        },
    }
    # `thin_positions` AND `bye_profile` ARE OMITTED, NOT EMPTIED, and the difference is the
    # whole contract. `checks_run`'s docstring states the grammar: "`[]` is a measured empty
    # result -- holes were counted, there were none -- while a missing key or `None` never ran. A
    # caller that hands `[]` for something it did not measure has broken the absence contract AT
    # THE PRODUCER, and that is its defect to fix, not this function's to guess around."
    #
    # The first draft of this function wrote `"thin_positions": []`, and `checks_run` duly
    # reported the depth check CLEAN on a check that had never run -- which would have let a
    # league with no structural holes render as "nothing open" while two of three checks were
    # never performed. Caught by running it, and it is the producer-side half of the same defect
    # this module's own vocabulary exists to name.
    #
    # `structural_holes` stays as a list including when empty, because it WAS measured: an empty
    # list there is the honest answer.
    if profile is not None:
        fx["bye_profile"] = profile
    if thin_state == MEASURED:
        # `#438`: TRAVELS WITH `thin_positions`, under the same MEASURED gate, because it is
        # the other half of the same reading. An EMPTY list here is a real answer -- every
        # room was rateable -- which is why it is written whenever the depth read succeeded
        # and omitted entirely when it did not, exactly as `thin_positions` is.
        fx["unrated_positions"] = claims.unrated if claims else []
        # `#439`: the rooms rated on HEADCOUNT rather than on price. Travels with its
        # siblings, under the same MEASURED gate, for the same reason.
        fx["count_rated_positions"] = claims.count_rated if claims else []
        # A list, including when empty: depth WAS measured, so `[]` is the honest answer and
        # `checks_run` must see the depth check as having RUN.
        fx["thin_positions"] = thin

    # `#442`. THE SPECIAL FORMAT, WHICH NO SERVED ROOM COULD SEE UNTIL THIS ITEM.
    #
    # `app.py` was the only importer of `league_format`, so the owner's Best Ball / Chopped
    # toggle was written by Streamlit, read by Streamlit, and invisible to all six rooms the
    # server has been serving since 2026-11-09. The Matchup room was the sharp end: it prices
    # "Other valid options ... against the best legal lineup" for a format that chooses the
    # lineup automatically, and names an Opponent for a format that has no single opponent.
    #
    # UNCONDITIONAL, unlike its neighbours above, and that is deliberate. There is no gate to
    # put it behind: the override either exists or it does not, and `format_state` answers for
    # both without a network call or a measurement that can fail. An empty label is not an
    # absence needing a reason (`#187`) -- it is the answer "no special format is set", which
    # is why `why_manual` travels even then: a surface offering the choice needs to say why the
    # choice is the owner's to make whether or not they have made it.
    import league_format as _lf
    _lid = str(league.get("league_id") or "")
    # The id travels with the claim because the CONTROL needs it: a form that changes this
    # league's format has to name the league, and a page may not derive one (`#338`).
    fx["league_id"] = _lid
    _fmt = _lf.format_state(_lid or None)
    fx["special_format"] = _fmt.label
    fx["special_format_why"] = _fmt.why_manual
    fx["special_format_provenance"] = _fmt.provenance
    # Keyed by the QUESTION each room asks, so a page tests its own headline rather than
    # matching on a format name it would then have to know the meaning of (`#338`).
    fx["format_removes"] = dict(_fmt.removed)
    # `#492`: WHAT THIS TEAM IS TRYING TO DO, on every room rather than only the one that can
    # act on it. A setting the owner cannot see is a setting he cannot trust he set, and the
    # Draft Room -- the one room it steers -- is also the one room that refuses to render in
    # most of his leagues, so placing it only there would hide it exactly where it is live.
    #
    # `board_mode_for` is NOT called here. It answers about a BOARD, every room shares this
    # call, and a room with no board that printed "priced balanced" would be claiming a
    # pricing it never did (`#366`). The plan is the owner's word and travels everywhere; what
    # the engine does with it is the Draft Room's to say.
    _plan = _lf.get_team_plan(_lid or None)
    fx["team_plan"] = _plan
    fx["team_plan_why"] = "" if _plan else _lf.WHY_NO_PLAN
    fx["team_plan_means"] = _lf.PLAN_MEANS.get(_plan) if _plan else None
    # The options, derived from the one home rather than hand-listed on the form (`#420`).
    fx["team_plan_options"] = list(_lf.TEAM_PLANS)
    fx["team_plan_reach"] = _lf.WHAT_A_PLAN_STEERS
    # `#450`: WHICH SLOTS THIS LEAGUE USES AS PLACEHOLDERS, and why each one is not a position.
    # Keyed by SLOT LABEL for the same reason `format_removes` is keyed by question: a page
    # tests the thing it is about to print rather than matching on an arrangement name whose
    # meaning it would then have to know (`#338`).
    #
    # THE REASON TRAVELS EVEN THOUGH THE CLAIM IS GONE. `holes_from` has already dropped K from
    # `structural_holes`, so without this a reader sees a roster with an empty kicker slot and
    # no claim about it, which is a silent absence -- the thing `#187` exists to forbid. With
    # it, a room can say the slot holds a 2027 pick and the engine is not pricing one.
    fx["placeholder_slots"] = dict(placeholders)
    fx["placeholder_why_manual"] = _lf.WHY_PLACEHOLDERS_ARE_MANUAL
    # `#451b`: AND WHAT IS IN THOSE SLOTS INSTEAD. `placeholder_slots` says the slot is not a
    # position; this says which pick the next one holds and what the chart prices it at. The
    # two are not one field: the first is true with no valuation bank loaded and no draft to
    # count, the second needs both, and `#438` is what happens when one rendering stands for
    # two facts.
    fx["placeholder_queue"] = placeholder_queue(
        league, (draft_info or {}).get("picks") or [], players_db, merger,
        season=(snap or {}).get("nfl_state", {}).get("season"))
    # WHICH SLOTS THIS LEAGUE COULD CHOOSE, derived from the league rather than hand-listed on
    # the form (`#420`). A league with no position slot at all offers nothing, and the control
    # says so instead of presenting an empty select.
    fx["placeholder_options"] = _lf.eligible_placeholder_slots(positions)
    # The refusal, placed only where there is a refusal to explain. A league with no flex slot
    # has nothing excluded, so the sentence would be prose about a surface that is not there --
    # `#366`'s family with the arrow reversed, which `#444`'s footer already taught once.
    # `#451d`: WHICH ROOKIE PICKS THIS ROSTER HOLDS. Written here, after `draft_info`, because
    # the join needs the draft's take order and `roster_rows` runs well before it. A SEPARATE
    # fact rather than a rewrite of those rows -- they feed four solvers that ask "who can fill
    # this seat", which is a question about players (see `held_picks`' own docstring).
    fx["held_picks"] = held_picks(
        league, mine, (draft_info or {}).get("picks") or [], players_db, merger,
        season=(snap or {}).get("nfl_state", {}).get("season"))
    fx["placeholder_options_why"] = (
        _lf.WHY_FLEX_CANNOT_STAND_IN
        if any(str(sl) in pu.FLEX_SLOT_POSITIONS for sl in (positions or ())) else None)
    return fx, report


# ---------------------------------------------------------------------------
# `#451b`. THE PLACEHOLDER QUEUE, as one fact a page can place.
#
# `#450` stripped the placeholder slots out of the board so no kicker would be priced into
# them, which was half the job: it stopped the wrong answer without producing the right one.
# The owner's rule says what the right one is -- "first kicker represents 1.01, second kicker
# represents 1.02, etc" -- and that makes the next placeholder selection a NAMED, PRICED asset.
#
# WHY A PRODUCER AND NOT A PAGE (`#338`). Every number here is derived: which position stands
# in, how many of its selections the draft already holds, which pick that makes the next one,
# what the chart prices it at, when that chart was published, and how many named players it
# prices above it. A page places the sentence; it decides none of this.

#: Why the queue is only as deep as the league's own placeholder slots. A team can also stash a
#: pick on the bench, so this is a FLOOR rather than a count -- stated because `#187` requires
#: a bound to say what kind of bound it is, and `#56` forbids padding it by a guessed margin.
WHY_QUEUE_DEPTH = (
    "This league starts {per_team} {slot} slots, so the queue runs {per_team} rounds deep -- "
    "{total} picks across {teams} teams. A team that stashes one on the bench would make it "
    "deeper, and nothing in the league payload says whether anyone will."
)


def placeholder_queue(league: dict, picks, players_db, merger,
                      season=None) -> Optional[dict]:
    """What the next placeholder selection in this league actually is, and what it is worth.

    None when the league runs no placeholder arrangement -- NOT an empty dict, because "nobody
    said these slots mean anything else" is the honest reading and a page should place nothing
    rather than a row of absences (`#187`).

    Returns, when there IS an arrangement:
      slot / why          which position stands in, and why its empty slot is not a hole
      taken / ordinals    how many of its selections the draft holds, and which ordinals
      next                the PickAsset the next one claims, or None with `next_why`
      among_players       where that pick's price sits among the chart's named players
      bank / dated        which valuation bank priced it, and when
      class_why           why the class is an inference rather than a quoted fact
      format_why          the chart does not state 1QB vs Superflex
      unpriced            the slots this league drafts that the chart does not price
      depth_why           how deep the queue runs and why that is a floor

    `merger` is OPTIONAL at every caller in this module, so a missing one is a stated absence
    rather than a crash: the slot and the count are still true without a chart, and only the
    PRICES go away.
    """
    import league_config as lc
    lid = str((league or {}).get("league_id") or "") or None
    slot = league_format.get_placeholder_arrangement(lid)
    if not slot:
        return None
    roster = list((league or {}).get("roster_positions") or [])
    per_team = roster.count(slot)
    # THE BASIS, NOT JUST THE COUNT, and a test is why. `team_count` never returns 0 -- it
    # FLOORS AT ONE and says so in its basis -- so `if not teams` was dead code (`#399`) and
    # the live behaviour was worse than the branch it could not reach: a floor of one makes
    # every placeholder selection the first of its round, so the 17th would read "Rookie Pick
    # 17.01" instead of "2.01". Plausible-looking and wrong, which is the failure this project
    # fears most. A queue built on a guessed team count is refused with its reason (`#187`).
    teams, teams_basis = lc.team_count_with_basis(league or {}, picks=list(picks or []))
    ordinals = league_format.placeholders_taken(picks, players_db, slot)
    out = {
        "slot": slot,
        "why": league_format.PLACEHOLDER_SLOT_WHY.format(slot=slot),
        "taken": len(ordinals),
        "ordinals": list(ordinals),
        "per_team": per_team,
        "teams": teams,
        "depth_why": (WHY_QUEUE_DEPTH.format(per_team=per_team, slot=slot, teams=teams,
                                             total=per_team * teams)
                      if per_team and teams else None),
        "next": None, "next_why": None, "among_players": None,
        "bank": None, "dated": None, "class_why": None, "class_coverage": None,
        "format_why": rp.WHY_FORMAT_UNVERIFIED, "unpriced": [],
    }
    if merger is None:
        out["next_why"] = ("no valuation bank is loaded on this read, so the next pick has a "
                           "name but no price")
        return out
    if teams_basis == lc.TEAM_BASIS_FLOOR:
        # `#187`: the ordinal maps onto a slot only through the TEAM COUNT, so without a real
        # one there is no pick to name -- a different absence from a chart that prices nothing.
        out["next_why"] = ("this league's team count could not be determined -- no pick order, "
                           "no roster total and no drafted picks -- and the Nth placeholder "
                           "taken only names a pick against a team count")
        return out
    nxt = rp.next_asset(merger, len(ordinals), teams, rp.inferred_class_year(merger) or 0,
                        rounds=per_team)
    stamp = rp.source_stamp(merger)
    out["bank"], out["dated"] = stamp.get("bank"), stamp.get("dated")
    out["class_why"] = rp.class_caveat(merger)
    # `#495`, the owner's condition: whether the sources have fed ANYTHING about this class
    # yet. Written beside `class_why` because it is that sentence's other half -- one says the
    # class is an inference, this says whether there is anything but a slot price to read.
    out["class_coverage"] = rp.class_coverage(
        players_db, season, rp.inferred_class_year(merger))
    out["unpriced"] = [a.label for a in rp.unpriced(
        rp.ladder(merger, teams, rp.inferred_class_year(merger) or 0, rounds=per_team))]
    if nxt is None:
        out["next_why"] = rp.WHY_QUEUE_EXHAUSTED
        return out
    out["next"] = dict(nxt._asdict())
    out["next_why"] = nxt.why
    out["among_players"] = rp.named_above(merger, nxt.value)
    return out


#: Why a rostered placeholder player can carry no pick identity. The owner's rule indexes the
#: DRAFT's take order, so a player who arrived any other way -- waivers, a trade, a league that
#: imported its rosters -- has no ordinal, and `#187` forbids inventing one. Counting him as
#: "the next pick" would rename every pick after him.
WHY_NOT_DRAFTED = (
    "this player is on the roster but not in the draft's picks, so there is no place in the "
    "take order to read a pick from. He arrived by waiver, trade or import, and the owner's "
    "rule -- the Nth placeholder taken is the Nth pick -- only indexes the draft."
)

#: Why the whole block cannot be built. A different absence from the one above: there, one
#: player has no ordinal; here, no draft was captured at all, so nobody does.
WHY_NO_DRAFT_CAPTURED = (
    "this snapshot carries no draft picks, so nothing can say which pick any of these slots "
    "stands for. Re-sync once the draft exists and they will be named."
)


#: Why a roster can hold picks and still have no total. Not the same fact as holding none:
#: there IS a holding, and this chart prices none of it -- which for a 16-team league drafting
#: against a 12-slot chart is the ordinary case at the back of a round, not an error.
WHY_NO_TOTAL = (
    "this chart prices none of the picks on this roster, so there is no total to state. A sum "
    "over nothing is not a value of nothing."
)


def held_picks(league: dict, mine: dict, picks, players_db, merger,
               season=None) -> Optional[dict]:
    """Which rookie picks MY roster holds, read off the draft's own take order.

    None when the league runs no placeholder arrangement -- a roster that holds no placeholder
    slots has no picks to name, and a block of absences about a setting nobody turned on is
    noise rather than information.

    `#451c` gave the BOARD the queue's head; this is the other half the owner asked for on
    2026-12-25: "a roster does not hold three kickers; it holds the 1.04, the 2.01 and the
    3.07, because those were the 4th, 17th and 39th placeholder selections league-wide".

    WHY IT IS A SEPARATE FACT AND NOT A REWRITE OF `roster_rows`. Those rows feed
    `optimize_lineup`, `bye_collision`, `slot_coverage` and the Matchup room, all of which ask
    "who can fill this seat" -- a question about PLAYERS. Renaming a row there would change
    four solvers to fix a display, and `#450` has already taken these slots out of the lineup
    arithmetic. The page suppresses the group and places this instead.

    Returns `{slot, held: [...], unmatched: [...], why, bank, dated, class_why, format_why}`.
    `held` rows carry the pick; `unmatched` rows carry the player and the reason there is no
    pick to name (`#187`), because a roster holding four placeholder slots and three pick
    identities must say which one it could not place.
    """
    import league_config as lc
    lid = str((league or {}).get("league_id") or "") or None
    slot = league_format.get_placeholder_arrangement(lid)
    if not slot:
        return None
    teams, teams_basis = lc.team_count_with_basis(league or {}, picks=list(picks or []))
    mine_ids = [str(p) for p in ((mine or {}).get("players") or [])]
    # WHO ON THIS ROSTER OCCUPIES A PLACEHOLDER SLOT. Read through `pu.player_position`, the
    # one home for the question (`#126`), against the roster rather than the draft -- a player
    # drafted into one of these slots and since dropped is not held by anybody.
    at_slot = [pid for pid in mine_ids
               if pu.player_position((players_db or {}).get(pid) or {}) == slot]
    out = {
        "slot": slot,
        "why": league_format.PLACEHOLDER_SLOT_WHY.format(slot=slot),
        "held": [], "unmatched": [],
        # `total` IS IN THE BASE SHAPE, and a test of this module's own found out why: the
        # early return below built a dict without it, so one of five return paths handed a
        # consumer a MISSING KEY where the others hand None. `#187` is exactly that -- a
        # missing key is not a missing value -- and a page doing `hp["total"]` would work on
        # four leagues and raise on the fifth.
        "total": None,
        "bank": None, "dated": None, "class_why": None,
        "format_why": rp.WHY_FORMAT_UNVERIFIED,
    }
    if not at_slot:
        return out
    by_player = {s["player_id"]: s["ordinal"]
                 for s in league_format.placeholder_selections(picks, players_db, slot)}
    def named(pid):
        return pu.player_name((players_db or {}).get(pid) or {}, pid)
    if not picks:
        out["unmatched"] = [{"player_id": pid, "player_name": named(pid),
                             "why": WHY_NO_DRAFT_CAPTURED} for pid in at_slot]
        return out
    if merger is None or teams_basis == lc.TEAM_BASIS_FLOOR:
        # The ordinal is known and the PICK is not: without a chart there is no price, and
        # without a real team count the ordinal names no slot. Two different absences from
        # "he was never drafted", so they do not borrow that sentence (`#187`).
        why = ("no valuation bank is loaded on this read, so these slots have a pick each and "
               "no price" if merger is None else
               "this league's team count could not be determined, and the Nth placeholder "
               "taken only names a pick against a team count")
        out["unmatched"] = [{"player_id": pid, "player_name": named(pid),
                             "why": WHY_NOT_DRAFTED if pid not in by_player else why}
                            for pid in at_slot]
        return out
    stamp = rp.source_stamp(merger)
    out["bank"], out["dated"] = stamp.get("bank"), stamp.get("dated")
    out["class_why"] = rp.class_caveat(merger)
    out["class_coverage"] = rp.class_coverage(
        players_db, season, rp.inferred_class_year(merger))
    year = rp.inferred_class_year(merger) or 0
    for pid in at_slot:
        ordinal = by_player.get(pid)
        if ordinal is None:
            out["unmatched"].append({"player_id": pid, "player_name": named(pid),
                                     "why": WHY_NOT_DRAFTED})
            continue
        asset = rp.asset_for(merger, ordinal, teams, year)
        row = dict(asset._asdict())
        # THE PLAYER TRAVELS WITH THE PICK. The owner's rule is a REPLACEMENT, and "clean
        # replacement, and what is being replaced with the rookies" means a surface must be
        # able to say which roster slot this pick is standing in -- otherwise a reader looking
        # at Sleeper and at this page cannot reconcile them.
        row["player_id"] = pid
        row["player_name"] = named(pid)
        out["held"].append(row)
    # IN TAKE ORDER, which is also pick order. Sorting by VALUE would put the 1.04 above the
    # 2.01 anyway today, and would invert the moment a chart prices a later slot higher -- a
    # list of picks a roster holds is a list of draft positions, not a ranking (`#437`).
    out["held"].sort(key=lambda r: r["ordinal"])
    # WHAT THE WHOLE HOLDING IS WORTH, and WHAT THE TOTAL COVERS. Derived here, not at render
    # (`#338`), and the two companions are not optional: a 16-team league drafting against a
    # 12-slot chart holds picks the chart does not price, so a bare sum would quietly be a
    # total of SOME of them. `#187` -- the figure says what it is a total of.
    priced = [r for r in out["held"] if r.get("value") is not None]
    out["total"] = {
        # A SUM OVER NOTHING IS NOT ZERO, and a test of this module's own found it: a roster
        # holding one pick the chart does not price rendered "Together / 0 of 1 priced / 0".
        # Arithmetically a sum over an empty set is 0; as a claim, "the picks you hold are
        # worth nothing" is false, and `#346` is precisely a figure that reads as measured
        # when nothing measured it. The absence carries `WHY_NO_TOTAL` instead (`#187`).
        "value": sum(int(r["value"]) for r in priced) if priced else None,
        "no_value_why": None if priced else WHY_NO_TOTAL,
        "priced": len(priced),
        "of": len(out["held"]),
        # Summing is arithmetic on ONE scale, not an invented magnitude (`#56`). The sentence
        # is `WHY_PICKS_ADD` and NOT `WHY_NOT_A_BOARD_RANK`: the first draft reached for the
        # latter, which is written for the panel beside a draft board and explains "this is
        # not a board rank" on a page that shows none (`#399`).
        "why": rp.WHY_PICKS_ADD,
    } if out["held"] else None
    return out


def from_fixture(path: pathlib.Path) -> tuple[dict, Report]:
    """A committed fixture -> itself, plus a report that says so.

    Exists so the seam is verifiable WITHOUT a real league, and so the status surface can never
    be ambiguous about which it is showing. A page rendered from a fixture that does not SAY it
    came from a fixture is the `#332` stale-page defect with a live server attached.
    """
    kind = "fixture"
    fx = json.loads(path.read_text())
    basis = ((fx.get("_provenance") or {}).get("basis") or {})
    fields = [
        _state_for("league_name", fx.get("league_name"), kind,
                   basis.get("league_name", "a battery arm is not a league's name")),
        _state_for("current_week", fx.get("current_week"), kind,
                   basis.get("current_week", "a replayed draft has no point in the season")),
        _state_for("team", fx.get("team"), kind, basis.get("team", "")),
        _state_for("roster", fx.get("roster") or None, kind),
        _state_for("roster_positions", (fx.get("league") or {}).get("roster_positions") or None,
                   kind),
        _state_for("starters", fx.get("starters"), kind,
                   basis.get("starters", "a drafted roster has no submitted lineup")),
        _state_for("record", fx.get("record"), kind,
                   basis.get("record", "no capture holds a result")),
        _state_for("structural_holes", fx.get("structural_holes"), kind),
        _state_for("bye_profile", fx.get("bye_profile"), kind),
        _state_for("thin_positions", fx.get("thin_positions"), kind),
    ]
    return fx, Report(kind, path.name, tuple(fields), None)


def snapshot_path(league_id: str) -> pathlib.Path:
    return SNAPSHOT_DIR / f"{league_id}_latest.json"


def available_snapshots() -> list[str]:
    """League ids with a snapshot on disk. Empty is the normal state of a fresh checkout."""
    if not SNAPSHOT_DIR.exists():
        return []
    return sorted(p.name[: -len("_latest.json")]
                  for p in SNAPSHOT_DIR.glob("*_latest.json"))


def age_seconds(synced_at: float | None, now: float | None = None) -> float | None:
    """Freshness, or None. NOT rendered as 0 when unknown (`#187`)."""
    if synced_at is None:
        return None
    return max(0.0, (time.time() if now is None else now) - float(synced_at))


#: How fine the smallest bucket goes. A DRAFT CLOCK and a SNAPSHOT are asking different
#: questions and that difference is real, not drift: a board pulled 45 seconds ago is a
#: different thing from one pulled 5 minutes ago, and a league synced 45 seconds ago is not
#: meaningfully different from one synced 5 minutes ago. One parameter, so the BUCKETS stay in
#: one home while the granularity stays the caller's.
AGE_SECONDS = "seconds"
AGE_MINUTES = "minutes"


def age_phrase(seconds: float | None, *, finest: str = AGE_MINUTES) -> str | None:
    """How old, IN WORDS -- the buckets only, never the verb.

    `#448`, AND IT IS A `#126` COLLAPSE. "How old is this" had FIVE homes and three answers.
    Measured on the same inputs before this existed:

        age     live_chrome   build_audit   build_draft + server.py (byte-identical copies)
        0s      &mdash;       moments ago   0s ago
        45s     0m ago        moments ago   45s ago
        90s     1m ago        1m ago        2m ago        <- one ROUNDS, two TRUNCATE
        3d      72h ago       3d ago        4320m ago
        21d     504h ago      21d ago       30240m ago

    Two of those are unreadable at exactly the ages that matter most, and `live_chrome`'s
    `&mdash;` for a MEASURED ZERO is `#187` inverted -- the absence mark standing in for a
    value that was measured and is simply small.

    THE VERB STAYS WITH THE SURFACE ("synced", "pulled"). That is the rule `front_claims`
    already follows and its docstring states: the engine returns the label, the surface writes
    the sentence. A producer that shipped "synced 4d ago" would make this page's voice a thing
    every other surface had to override.

    TRUNCATES, never rounds. At 90 seconds, "2m ago" says two minutes have passed and they have
    not. Two of the three old homes already truncated; the third is the one this corrects.

    Returns None when `seconds` is None, so the caller renders ITS OWN reason (`#187`): why an
    age is missing differs by surface, and a producer that guessed the sentence would be
    answering a question it cannot see.
    """
    if seconds is None:
        return None
    seconds = max(0.0, float(seconds))
    if finest == AGE_SECONDS and seconds < 60:
        return f"{int(seconds)}s ago"
    minutes = int(seconds // 60)
    if minutes < 1:
        return "moments ago"
    if minutes < 60:
        return f"{minutes}m ago"
    hours = minutes // 60
    return f"{hours}h ago" if hours < 48 else f"{hours // 24}d ago"


# ---------------------------------------------------------------------------------------------
# PRICING (`#359`) -- assembled in PRODUCTION'S SHAPE, because the shape is what goes wrong.
#
# The engine-measurement skill's whole subject is that every measurement error in this repo was a
# FIXTURE error, not a reasoning error: the harness silently produced a plausible number about
# something else. So this copies the production caller (`ui_explore/capture_front_fixture.py`)
# rather than assembling an input that merely looks right. Four things it insists on:
#
#   1. `build_players_db_from_capture`, never `build_players_db` -- 6,594 rows in Sleeper's id
#      space versus a 764-row VENDOR RECONSTRUCTION whose 373 colliding ids are DIFFERENT PLAYERS.
#   2. `set_league_format` BEFORE anything is priced. `rec` and `bonus_rec_te` do NOT propagate
#      through `scoring_settings` into valuation -- they propagate by FILE SELECTION. A battery
#      that skipped this drafted 32 formats from one export and returned standard / half_ppr /
#      ppr BYTE-IDENTICAL; nine of thirteen findings were artifacts.
#   3. The hint is DERIVED from the league's own settings (`league_format_hint`), never carried
#      alongside -- a hint that can disagree with its league is a second source of truth.
#   4. Season projections and the universe come from the SAME capture.
#
# A LIVE LEAGUE SUPPLIES ITS OWN SCORING. The capture reads `scoring_settings_from_capture()`
# because a battery arm has no league behind it; a snapshot carries the real
# `league["scoring_settings"]`, which is the whole point of `#341`'s currency ruling.


def contested_keys(all_rows: list[dict], merger) -> set:
    """Vendor records that MORE THAN ONE identified player resolves onto.

    THE DEFECT THIS EXISTS FOR, measured on the committed rankings. `merge_player("Bijan
    Robinson", RB, ATL)` and `merge_player("Brian Robinson", RB, ATL)` BOTH return
    `trade_value=99.0`: the vendor publishes one `B Robinson RB ATL` row between two real men,
    no name/position/team test can split it, and the board therefore refuses that number to
    both (`_drop_contested_identities`). A direct `merge_player` call does not -- which is
    exactly the historical bug the invariant registry records: "`_team_roster_players`
    re-resolves each rostered player through the MERGER, where the contested price still sits,
    so a player drafted out of a contested pair kept the very number the pool refused him."

    `price_rows` was that same shape, and shipped the same 99.0 to both Robinsons until the
    registry's census moved and said so.

    THE POPULATION IS EVERY PLAYER IDENTIFIED IN THE LEAGUE, not the one roster being rendered.
    Counting over my own fifteen rows would reproduce the original defect precisely: the contest
    would EVAPORATE whenever the other claimant sat on somebody else's roster, which is the
    common case. Counted over every rostered player in the snapshot, Bijan and Brian contest
    each other wherever either one sits.

    IT IS STILL NARROWER THAN THE POOL'S, and that is stated rather than papered over: the board
    counts over the identified universe, this counts over the league's identified players. A
    contest with a player on NO roster in this league is invisible here. That residue is
    recorded at `#360` rather than silently accepted -- it is smaller than the defect it
    replaces, and it is not zero.
    """
    seen: dict = {}
    for row in all_rows:
        got = merger.merge_player(row["name"], position=row.get("position"),
                                  team=row.get("team")) or {}
        key = got.get("match_canonical_key")
        if key is None:
            continue
        seen.setdefault(key, set()).add(row["id"])
    return {key for key, ids in seen.items() if len(ids) > 1}


#: WHY A ROW IS UNPRICED -- the ONE HOME for that sentence (`#126`, collapsed at `#453`).
#:
#: It had TWO: `build_matchup.UNPRICED_REASON` and `build_roster.UNPRICED_REASON`, byte-identical
#: at the moment they were found, which is what every second copy in this codebase has looked
#: like on the day before it drifted. It belongs HERE rather than in either page because this is
#: the module that decides the fact: `price_rows` sets `priced` below, and `roster_rows` writes
#: `"priced": False` for a row it could not reach a merger for at all. A sentence explaining a
#: field lives with the code that sets the field.
WHY_UNPRICED = ("no provider priced this player, so he has no trade value here. This is not "
                "a value of zero -- an unpriced player and a player measured at zero are "
                "different facts and the page keeps them apart")

#: AND "UNPRICED" IS NOT "UNMEASURED" ANY MORE, which is `#479`. `#474b` and `#476` withhold a
#: dynasty `trade_value` wherever the vendor prices below its own zero and KEEP the row's point
#: projection, so 307 IDP rows and ~150 offensive rows per file now carry production and no
#: asset price. On the owner's own roster that reads as 17 players with "no price on file" --
#: Jaquan Brisker at 136 projected points among them, Julian Love at 126, Xavier Hutchinson at
#: 123. They are UNMEASURED AS ASSETS and MEASURED AS PRODUCERS, both at once, and a page with
#: one column has to lie about one of them. That is `#438`'s shape exactly: a single label
#: meaning both "rated, fine" and "could not be rated".
WHY_UNPRICED_BUT_PROJECTED = (
    "no provider priced this player as a dynasty asset, but the engine does have a point "
    "projection for him -- he is unmeasured as an asset and measured as a producer, which are "
    "different facts about different questions")


def price_rows(rows: list[dict], merger, contested: set | None = None) -> list[dict]:
    """`#346`'s companion-field shape, applied to live rows. Returns NEW rows.

    `is not None`, NOT truthiness: a player genuinely valued at 0.0 IS priced, and `or 0.0` is
    exactly what erased that distinction. The numeric field keeps a number because the solvers
    negate it; `priced` travels beside it carrying what the number cannot (`#190`).

    A CONTESTED RESOLUTION IS REFUSED, not borrowed. What is declined is the PRICE, never the
    player (`#196`): the row survives, keeps its identity and its eligibility, and is simply
    unpriced -- a state the solvers already handle and the page already renders honestly.
    """
    contested = contested or set()
    out = []
    for row in rows:
        got = merger.merge_player(row["name"], position=row.get("position"),
                                  team=row.get("team")) or {}
        tv = got.get("trade_value")
        proj = got.get("projection")
        if got.get("match_canonical_key") in contested:
            # `#196`: neither claimant may keep the one record's numbers -- and that has to
            # cover BOTH of them. A contested identity whose asset price is refused while its
            # projection is handed over is the same borrowed number wearing the other hat.
            tv = proj = None
        out.append({**row,
                    "value": float(tv) if tv is not None else 0.0,
                    "priced": tv is not None,
                    # `#479`. The SAME companion shape one field over: the number keeps a
                    # number because consumers do arithmetic on it, and the flag carries what
                    # the number cannot. `is not None`, never truthiness -- a player genuinely
                    # projected at 0.0 IS projected, and that is the distinction the owner
                    # ruled on (2026-12-27: "if a projection says 0 even if they arent ruled
                    # fully out yet, worth an eye").
                    "projection": float(proj) if proj is not None else 0.0,
                    "projected": proj is not None})
    return out


#: Why a roster census could not be taken, by cause. One home, because the page places a
#: reason and never composes one (`#338`), and an absence without its reason is the defect
#: `#187` exists to forbid.
WHY_NO_CENSUS = {
    "no_roster": ("this capture carries no roster for your seat, so there is nothing to take "
                  "a census of -- that is a gap in the import, not an empty team"),
    "no_slots": ("this league's roster_positions did not arrive, so there is no starting "
                 "requirement to measure a roster against"),
}

#: Slots that hold no player and must never be counted as a starting requirement for one.
#: `#450` is why this is a named set rather than a guess: the owner's 16-team league uses K as
#: a PLACEHOLDER for 2027 rookie picks, so a K slot there is not a demand for a kicker.
NON_PLAYER_SLOTS = frozenset({"BN", "TAXI", "IR"})


def roster_census(roster: list[dict] | None, roster_positions: list[str] | None
                   ) -> tuple[dict | None, str]:
    """What this roster HOLDS against what the league REQUIRES, split by what is known.

    `#490`, and it exists because the owner has no next pick in any league he owns -- so the
    one room that prices a board correctly refuses on all six, and the question he actually has
    between drafts ("what is my roster worth and where is it thin") had no surface at all.

    FOUR STATES PER PLAYER, NOT TWO. `#479` split "unpriced" from "unmeasured" at the player
    level; this is the same split counted at the roster level, which is what makes the census
    worth more than the `priced` flag it replaces:

        priced          a provider priced him as a dynasty asset
        projected_only  no price, but the engine holds a point projection -- measured as a
                        PRODUCER, unmeasured as an ASSET, which are different questions
        nothing         neither, and the row says so
        unknown         the row carries no `projected` flag AT ALL, which is not the same as
                        carrying False (`#187`). Rows captured before `#479` are in this state
                        and the page must not call them "nothing on file".

    FLEX SLOTS ARE NAMED, NEVER DISTRIBUTED. `dedicated_slots` counts only the slots that one
    position alone can fill. A FLEX slot admits several, and splitting it across them -- "0.33
    of a FLEX belongs to RB" -- would invent a requirement the league never stated (`#56`: a
    bound is not a threshold, and this would be a magnitude nobody argued for). They come back
    in `flex` with what each admits, taken from `player_universe.FLEX_SLOT_POSITIONS`, which is
    the one home `lineup_optimizer` already reads for exactly this.

    THE POSITIONS COME BACK IN THE LEAGUE'S OWN ORDER -- the sequence `roster_positions` lists
    them in, which Sleeper writes in football order -- and anything held at a position the
    league names no dedicated slot for is appended after it. A page places them as given and
    must not re-sort them, which is `#437`'s rule: the producer ordered this family.

    `value` sums the PRICED rows only and `value_covers` says how many of how many, because a
    total over some of them is the defect `total_row` already records for held picks. A roster
    with no priced row at all returns `value: None` with a reason rather than `0.0`.
    """
    if not roster:
        return None, WHY_NO_CENSUS["no_roster"]
    if not roster_positions:
        return None, WHY_NO_CENSUS["no_slots"]

    import player_universe as pu

    # DICT INSERTION ORDER IS THE LEAGUE'S OWN ORDER, and that is the whole ordering decision
    # (`#338`). Sleeper lists `roster_positions` in football order -- QB, RB, RB, WR, WR, TE,
    # FLEX -- so reading it in sequence gives a reader the order they expect without this
    # module inventing a rank or borrowing one from a UI module. Sorting alphabetically instead
    # put DB and DL at the top of an IDP roster; hard-coding QB-first would have been a second
    # copy of an order `data_merger.POSITION_CODES` and `draft_board_ui` already spell, and a
    # producer that imports a UI module to borrow one is worse than either.
    dedicated: dict[str, int] = {}
    flex: dict[str, int] = {}
    for slot in roster_positions:
        raw = str(slot).strip().upper()
        if raw in NON_PLAYER_SLOTS:
            continue
        if raw in pu.FLEX_SLOT_POSITIONS:
            flex[raw] = flex.get(raw, 0) + 1
        else:
            dedicated[raw] = dedicated.get(raw, 0) + 1

    def state_of(row: dict) -> str:
        if row.get("priced"):
            return "priced"
        flag = row.get("projected")
        if flag is True:
            return "projected_only"
        if flag is False:
            return "nothing"
        return "unknown"          # absent is not False (`#187`)

    held: dict[str, list[dict]] = {}
    for row in roster:
        held.setdefault(str(row.get("position") or "").strip().upper(), []).append(row)

    def block(position: str, rows: list[dict]) -> dict:
        counts = {"priced": 0, "projected_only": 0, "nothing": 0, "unknown": 0}
        total = 0.0
        for row in rows:
            counts[state_of(row)] += 1
            if row.get("priced"):
                total += float(row.get("value") or 0.0)
        out = {"position": position, "dedicated_slots": dedicated.get(position, 0),
               "held": len(rows), **counts,
               "value_covers": {"priced": counts["priced"], "of": len(rows)}}
        out["value"] = round(total, 1) if counts["priced"] else None
        if out["value"] is None:
            out["no_value_why"] = ("no player at this position carries a dynasty price, so "
                                   "there is no total to take -- not a total of zero")
        return out

    # The league's slots first, in the league's order; then whatever the roster holds that the
    # league named no dedicated slot for -- a K in a league with no K slot is a real holding and
    # a real 0 of demand, so it is a row, not a silence.
    order = list(dedicated) + sorted(set(held) - set(dedicated))
    positions = [block(pos, held.get(pos, [])) for pos in order]
    grand = {k: sum(p[k] for p in positions)
             for k in ("held", "priced", "projected_only", "nothing", "unknown")}
    priced_value = [p["value"] for p in positions if p["value"] is not None]
    grand["dedicated_slots"] = sum(p["dedicated_slots"] for p in positions)
    grand["value"] = round(sum(priced_value), 1) if priced_value else None
    grand["value_covers"] = {"priced": grand["priced"], "of": grand["held"]}
    if grand["value"] is None:
        grand["no_value_why"] = ("not one player on this roster carries a dynasty price, so "
                                 "there is no total to take -- not a total of zero")
    return {"positions": positions,
            "flex": [{"slot": s, "count": n,
                      "admits": sorted(pu.FLEX_SLOT_POSITIONS[s])}
                     for s, n in sorted(flex.items())],
            "total": grand}, ""


def thin_from_depth(depth: dict, my_key: str) -> list[dict]:
    """The thin-position claims, derived by the engine's own labeller.

    `valued_count` travels WITH `count` because they describe different sets: every rostered
    player raises count, only the priced ones raise value. `depth_label` ranks on `value` and
    never looks at `valued_count`, so a room weak only because its coverage is partial is
    labelled weak all the same -- a consumer holding both numbers can say so (`#190`/`#339`).
    """
    return depth_claims(depth, my_key)[0]


class DepthClaims(NamedTuple):
    """What is worth saying about each of my position rooms, in three separate lists.

    A NAMED TUPLE SO A STALE UNPACK BREAKS LOUDLY. `#438` made this a plain 2-tuple and `#439`
    had to add a third member within the day; a caller still unpacking two gets a ValueError
    rather than a silently shortened read, and `[0]` keeps working for the one that wants only
    the thin list.
    """
    #: Rooms the engine calls a problem -- `depth_ratings.THIN_LABELS`.
    thin: list
    #: Rooms it could not rate at all, each carrying why (`#438`).
    unrated: list
    #: Rooms it rated on HEADCOUNT rather than on price (`#439`). A room can be in this list
    #: AND in `thin`: DEF is Weak, and Weak by headcount, and both are worth knowing.
    count_rated: list


def depth_claims(depth: dict, my_key: str) -> DepthClaims:
    """What the engine says about each of my position rooms, kept in SEPARATE lists because
    they are separate claims (`#438`, `#439`).

    TWO LISTS, NOT ONE. `thin_positions` already has consumers that treat every entry as thin
    -- `build_front` prints `f"{len(fx['thin_positions'])} thin"` -- so an unratable room
    folded into that list would be counted as a problem it has not been measured to be. They
    are different facts and they travel separately.

    THE DEFECT THIS CLOSES. `depth_label` returns `None` for "there is no basis to rate this",
    and this loop appended only labels in `THIN_LABELS` -- so `None` was discarded exactly like
    `Average` and `Strong`. On the rendered Roster page a K room whose two kickers are both
    unpriced showed NO badge, identical to QB, RB and WR, and a reader had no way to tell "fine"
    from "nothing could measure this". Found by looking at the page; every gate was green.
    """
    import depth_chart
    import depth_ratings
    thin, unrated, count_rated = [], [], []
    for position in sorted(depth.get(my_key, {})):
        peers = [cells[position] for cells in depth.values() if position in cells]
        cell = depth[my_key][position]
        rating = depth_ratings.depth_rating(cell, peers)
        row = {"position": position, "count": cell["count"],
               "valued_count": cell.get("valued_count"),
               "basis": rating.basis,
               "value_label": depth_chart.depth_value_label(cell)}
        if rating.label in depth_ratings.THIN_LABELS:
            thin.append(dict(row, label=rating.label))
        elif rating.label is None:
            # `#187`: the absence carries the reason `depth_ratings` gave it, never one
            # invented here and never a blank.
            unrated.append(dict(row, label=None, why=rating.why))
        # `#439`: NOT AN `elif`. A room can be thin AND rated on headcount -- DEF is both --
        # and a reader told only the first has been told the verdict without its basis.
        if rating.basis == depth_ratings.BASIS_COUNT:
            count_rated.append(dict(row, label=rating.label))
    return DepthClaims(thin, unrated, count_rated)


def depth_key(roster: dict, user: dict) -> str:
    """Whose roster the page is about, spelled the way `positional_depth` keys its chart.

    It keys on `owner_name or f"Roster {roster_id}"`. A MISSED users->owner_id JOIN therefore
    yields `{}` for this key, which reads downstream as "no thin positions and every slot
    unfillable" -- the most alarming page this surface can draw, produced by a lookup miss. The
    capture asserts loudly here; this returns the key and the CALLER checks membership, so the
    miss becomes a `read_failed` rather than a traceback or, worse, a quiet lie.
    """
    return (user or {}).get("display_name") or f"Roster {(roster or {}).get('roster_id')}"


class PricedClaims(NamedTuple):
    """What `priced_claims` measured, NAMED so a stale unpack breaks loudly.

    `DepthClaims` above is a NamedTuple for exactly this reason and `#463` is the entry that
    earned it: a misplaced parenthesis made one branch return three values where the caller
    unpacked four, and a REAL LEAGUE found it rather than the suite. `#498` added a fifth
    member, which under the old bare tuple would have broken every caller positionally for no
    reason -- so the shape is named now and a caller asks for what it wants.

    `depth` IS THE CHART THIS CALL ALREADY BUILT, handed back rather than thrown away. The
    Trade Calculator's roster-fit read needs the same table, and rebuilding it would be four
    steps (resolve the roster, set the format, build the universe, chart it) with four ways to
    disagree with the version every other room is looking at (`#126`).
    """
    #: Rooms the engine calls a problem. `claims.thin` is the same list; both are kept because
    #: every existing caller reads this one and `#438` put the other two beside it.
    thin: list
    #: Whose roster this is, spelled the way `positional_depth` keys its chart.
    my_key: str
    #: Empty when the read succeeded. A WIRING ERROR, never an absence (`#371`, `#468`).
    join_fail: str
    claims: "DepthClaims"
    #: team -> position -> {count, value, valued_count}, or `{}` on any refusal above.
    depth: dict


def priced_claims(snap: dict, players_db: dict, merger, owner_id: str | None = None) -> PricedClaims:
    """-> `(thin_positions, my_key, failure, unrated_positions)` for one league.

    THE FOURTH MEMBER IS `#438`'s, and it is a fourth rather than a member of the first for a
    reason: `thin_positions` is counted as a list of problems by `build_front`, and a room
    nothing could rate is not a problem that has been measured. See `depth_claims`.

    THE MERGER IS MUTATED HERE (`set_league_format`), so a caller sharing one merger across
    threads must serialise this call. `server.Engine` holds it under a lock for exactly that
    reason: one process does not mean serialised writes once threads are involved.
    """
    import draft_battery as db
    import depth_chart
    import player_universe as pu_

    league = (snap or {}).get("league") or {}
    rosters = (snap or {}).get("rosters") or []
    users = (snap or {}).get("users") or []
    if not rosters:
        return PricedClaims([], "", "the snapshot carries no rosters",
                            DepthClaims([], [], []), {})

    # `#371`: THE SECOND HOME OF THE FALLBACK `#362` REMOVED. That item took `rosters[0]` out
    # of `from_snapshot` and left it here, and the test written for it parsed `from_snapshot`
    # alone -- so this line went on substituting an arbitrary manager's roster while the repair
    # was reported as done. On the owner's own fourteen-team league the result was a page with
    # BOTH failures on it at once: an empty roster above (his, unresolved) and depth claims
    # below (someone else's, from this line).
    #
    # Routed to `sleeper_client.find_roster_for_user`, which is the one home and returns None
    # rather than guessing. An unresolved owner is a stated FAILURE on the rail this function
    # already has -- `join_fail` -- never a substitution.
    import sleeper_client as _sc
    mine = _sc.find_roster_for_user(rosters, owner_id) if owner_id else None
    if mine is None:
        return PricedClaims([], "", (
            f"no roster in this league belongs to {owner_id!r}" if owner_id else
            "this server does not know which Sleeper user you are, so it cannot tell which "
            "roster is yours \u2014 and it will not substitute another one. Enter your Sleeper "
            "username on the home page and press FIND LEAGUES: that records who you are. It "
            "adds nothing and changes none of your leagues"), DepthClaims([], [], []), {})
    # REFUSE BEFORE THE SIDE EFFECT. `set_league_format` MUTATES the shared merger, and it used
    # to run above the owner check -- so a request this function was always going to refuse
    # still reached in and changed which rankings export every other caller would price against.
    # Resolving first costs nothing and takes no lock that is not needed (`#371`).
    merger.set_league_format(db.league_format_hint(league))   # BEFORE anything is priced

    user = next((u for u in users if u.get("user_id") == mine.get("owner_id")), {})
    my_key = depth_key(mine, user)

    universe = pu_.build_player_universe(
        players_db, rosters, users=users,
        projections=(snap or {}).get("season_projections") or None,
        scoring_settings=league.get("scoring_settings"))
    depth = depth_chart.positional_depth(universe, merger)
    if my_key not in depth:
        # `#468`: TWO CAUSES, ONE SENTENCE, AND THE WRONG ONE WAS PRINTED ON THE OWNER'S OWN
        # LEAGUE. This read "the users->owner_id join missed" unconditionally, over its own
        # `Keys present: []` -- which is the evidence AGAINST that explanation. A chart with
        # no rows at all is a league nobody has drafted in: there is nothing to join to, and
        # the join is fine. A chart WITH rows that does not hold mine is the real wiring fault
        # the sentence was written for. The difference is one `if` and it is the difference
        # between "go fix your wiring" and "your draft has not happened yet".
        if not depth:
            return PricedClaims([], my_key, (
                "no roster in this league has any players, so there is no depth chart to read "
                "a row out of. That is a league before its draft, not a failed join -- the "
                "rows appear as picks land"), DepthClaims([], [], []), {})
        return PricedClaims([], my_key, (
            f"the depth chart has no row for {my_key!r} -- the users->owner_id join missed, and "
            f"an empty row reads downstream as 'no thin positions and every slot unfillable'. "
            f"Keys present: {sorted(depth)[:4]}"), DepthClaims([], [], []), depth)
    claims = depth_claims(depth, my_key)
    return PricedClaims(claims.thin, my_key, "", claims, depth)


# ---------------------------------------------------------------------------------------------
# WHO THE VIEWER IS (`#362`). One small record, because a page that cannot answer this renders
# every claim as a READ_FAILED -- correct, and useless.

IDENTITY = ROOT / "data" / "sleeper_identity.json"


def load_identity() -> dict:
    """`{"user_id", "username"}` or `{}`. Never raises: an unreadable file is an unknown user,
    which the page already knows how to say."""
    try:
        return json.loads(IDENTITY.read_text()) or {}
    except (json.JSONDecodeError, OSError):
        return {}


def save_identity(user_id: str, username: str) -> bool:
    """Through `store_io`, like every other store here (`#361`). Returns whether it landed.

    One of the server's named write paths, beside `sleeper_client.sync_league` and
    `save_archived`. It replaces atomically and writes nothing outside `data/`.

    `#392`: THIS SENTENCE USED TO COUNT THEM -- "the SECOND of the server's two write paths" --
    and `save_archived` below calls itself "the THIRD", so the count was already wrong the day
    the third arrived. A running total in prose is a second home for a fact that `server.WRITES`
    now owns, and this is the eighth place that one claim had drifted.
    """
    import store_io
    return store_io.write(IDENTITY, {
        "_comment": ("Which Sleeper user this install is. Written when an account lookup "
                     "succeeds; read when deciding WHOSE roster each league page is about. "
                     "Without it every claim renders as a read failure rather than silently "
                     "describing another manager's team."),
        "user_id": str(user_id), "username": str(username)})


#: Leagues hidden from the list. A LOCAL idea only -- Sleeper has no concept of it, which is why
#: archiving can never fail upstream and never needs the network (`#367`).
ARCHIVED = ROOT / "data" / "archived_leagues.json"


def absorb_retired_archive() -> bool:
    """Fold the retired flat file into the one home, ONCE, at startup (`#446`).

    WHY STARTUP AND NOT A READ. The first version did this inside `load_archived`, which made a
    READ mutate a store: every test redirecting only `ARCHIVED` began writing the real,
    gitignored `data/league_prefs.json`, polluting the tree invisibly -- `#432`'s shape,
    reproduced by this item.

    WHY NOT THE FIRST WRITE EITHER. `load_archived` merges the legacy set in memory meanwhile,
    so the SERVER honours it -- but `league_prefs.sorted_leagues`, which `app.py` reads, does
    not, and the two surfaces disagreeing about hidden leagues is the defect this item exists
    to remove. Absorbing at startup closes that window instead of narrowing it.

    Idempotent and silent when there is nothing to do: an owner with no retired file, or one
    whose preferences already supersede it, writes nothing. Returns whether anything moved, so
    the caller can report a write the owner did not ask for rather than making it quietly.
    """
    import league_prefs
    legacy = legacy_archived()
    if not legacy:
        return False
    key = _prefs_key()
    prefs = league_prefs.get_prefs(key)
    if prefs.get(league_prefs.SUPERSEDES_LEGACY):
        return False
    return bool(league_prefs.set_archived(
        key, {str(x) for x in (prefs.get("archived") or [])} | legacy))


def _prefs_key() -> str:
    """Which `league_prefs` key this server's archiving belongs to (`#446`).

    The identity, when there is one; `league_prefs.NO_IDENTITY` before `/discover` has run.
    Both states are real -- the landing page renders either way -- and naming the second is
    what lets `adopt_prefs` move those ids onto the owner once they are known, instead of
    them appearing to vanish.
    """
    import league_prefs
    return str(load_identity().get("user_id") or "") or league_prefs.NO_IDENTITY


def legacy_archived() -> set:
    """What the RETIRED flat file holds, read directly and never written (`#446`).

    `data/archived_leagues.json` was this server's own archive store until `#446` found it was
    the second of two and that the two had drifted completely. It is still read ONCE, by
    `load_archived`, so an owner who archived leagues here does not silently get them back.
    Never raises: an unreadable file means nothing to absorb, which is what a fresh install has.
    """
    try:
        got = json.loads(ARCHIVED.read_text()) or {}
    except (json.JSONDecodeError, OSError):
        return set()
    return {str(x) for x in (got.get("league_ids") or [])}


def load_archived() -> set:
    """The set of league ids hidden from the list, or an empty set.

    THROUGH `league_prefs` SINCE `#446`, which is the one home for this fact. This function
    keeps its name and shape because `server.WRITES`, the `/archive` route and the landing
    page all speak in it, and a rename would have been a second vocabulary for the same
    collapse.

    IT ABSORBS THE LEGACY FILE ONCE. An owner who archived leagues on this server before the
    collapse has them in `data/archived_leagues.json` and nowhere else, so the first read folds
    those ids into the prefs and marks the key as absorbed. The legacy file is NOT deleted: it
    is evidence of what was there, and deleting the owner's data to tidy up is not this
    function's call to make.

    Never raises. A degraded read means nothing is archived, which is what a fresh install
    renders -- a failed read must not hide a league the owner can still see.
    """
    import league_prefs
    try:
        prefs = league_prefs.get_prefs(_prefs_key())
        current = {str(x) for x in (prefs.get("archived") or [])}
        # THE LEGACY SET IS MERGED IN MEMORY, AND THIS FUNCTION WRITES NOTHING. The first
        # version absorbed on read, which is how a READ came to mutate a store: every test in
        # the suite that redirected `ARCHIVED` but not `league_prefs.PREFS_PATH` started
        # writing into the real `data/league_prefs.json`, and because that file is gitignored
        # it polluted the tree invisibly -- `#432`'s shape exactly, caused by this item.
        #
        # Merging instead is also the better contract: the owner's old ids are honoured until
        # they say otherwise IN EITHER SURFACE, and `supersedes_legacy` is set by the writes
        # that say so. Nothing is lost and no read has a side effect.
        if not prefs.get("supersedes_legacy"):
            current |= legacy_archived()
        return current
    except (OSError, ValueError):
        return set()


def save_archived(ids) -> bool:
    """Through `league_prefs` since `#446`, which is the one home. Returns whether it landed.

    IT USED TO WRITE `data/archived_leagues.json`, a flat set with no user and no order, while
    `app.py` wrote `prefs["archived"]` -- two stores for one fact, drifted completely. Writing
    the legacy file as WELL would have been the worst of both: a third state to reconcile and
    a second thing to keep in step. It is left exactly as it was, and read once by
    `load_archived`.

    One of the server's named write paths, beside `sleeper_client.sync_league` and
    `save_identity` (`server.WRITES` is the one home for which routes reach them, `#392`). No
    league data is copied: an archived league's snapshot stays as it was, and unarchiving
    restores the row with no refetch.
    """
    import league_prefs
    try:
        return bool(league_prefs.set_archived(_prefs_key(), ids))
    except (OSError, ValueError):
        return False


def live_chrome(pairs, identity, merger=None) -> dict:
    """The landing page's STANDING STATE, derived rather than borrowed (`#363`).

    THE DEFECT THIS EXISTS FOR, and it shipped to the owner's own domain. `build()` reads five
    keys off its fixture -- `sleeper`, `sources`, `configured_credentials`, `archived_seats`,
    `left_leagues` -- and the server handed it `landing_fixture.json` while supplying live rows.
    So the league rows were real and EVERYTHING FRAMING THEM WAS THE FIXTURE'S, rendered as fact:

      * "cincandella" and "synced 4 hours ago" -- the fixture's `sleeper` block. The owner typed
        a different username and the page never read it. `synced_at_human` is a hardcoded string
        -- that key is `synced_oldest_human` since `#448`, named here as it was then because
        this paragraph is an account of what happened, not a description of what exists.
      * "Claude  configured" -- the fixture's `configured_credentials`. The owner has no
        Anthropic key. The page asserted a credential that does not exist.
      * the Draft Sharks dates and "62d" -- the fixture's `sources`.
      * "twelve seats of one replayed league standing in for twelve leagues" -- the `STANDIN`
        note, over nine real leagues.

    One defect, four symptoms, and the worst of them claimed a configured API key. A page half
    derived from live data and half from a fixture is more dangerous than one that is entirely a
    mockup, because nothing marks the seam.

    EVERY VALUE HERE IS DERIVED OR ABSENT. `#187` applies: what cannot be known renders as an
    absence carrying its reason, never as a fixture's plausible stand-in.
    """
    import providers
    # `#448`: THE HEADER REPORTED THE NEWEST, which answers the wrong question. "Is my data
    # current?" is answered by the WORST league, not the best -- and with the max, a league
    # synced four days ago sat under a headline reading "synced 1m ago". Both are kept and the
    # page says which is which; the figure it leads with is the oldest.
    stamps = [fx.get("_provenance", {}).get("synced_at") for _lid, fx in pairs]
    known = [t for t in stamps if t]
    newest = max(known, default=None)
    oldest = min(known, default=None)
    age = age_seconds(newest) if newest else None
    sources = []
    if merger is not None:
        try:
            import freshness
            snap = {"synced_at": newest} if newest else {}
            sources = [{"label": lbl, "as_of": as_of, "days": days}
                       for lbl, as_of, days in freshness.build_freshness_manifest(snap, merger)]
        except Exception:
            sources = []          # reported as absent below, never as a fabricated date
    return {
        "sleeper": {
            "username": identity.get("username") or "&mdash;",
            "user_id": identity.get("user_id") or "&mdash;",
            # A BUILT FILE HAS NO CLOCK, but a SERVER DOES -- this is the one place the round-7
            # restraint (`#345d`) legitimately lifts, because the age is measured at request
            # time from the snapshot's own `synced_at` rather than implied by a static page.
            #
            # `#448` RENAMED THIS KEY RATHER THAN REDEFINING IT. It was `synced_at_human` and
            # it meant the NEWEST; it now means the OLDEST. A key that keeps its name and
            # changes its meaning is the worst of both -- every reader still compiles and every
            # reader is now wrong -- so the rename forces each consumer to be looked at, and
            # `page_contract` fails on any builder still asking the old question.
            "synced_oldest_human": age_phrase(age_seconds(oldest)) or "&mdash;",
            "synced_newest_human": age_phrase(age) or "&mdash;",
            #: HOW MANY LEAGUES THAT OLDEST IS THE OLDEST OF. With one league there is no
            #: "oldest" to speak of and the page says so by not saying it.
            "synced_count": len(known),
            "synced_at_basis": ("measured -- the OLDEST snapshot's own synced_at, read at "
                                "request time; the newest is carried beside it"
                                if oldest else
                                "ABSENT -- no snapshot carries a sync time"),
        },
        "sources": sources,
        # MEASURED FROM THE ENVIRONMENT, not from a fixture. A provider is configured only if
        # its own `is_configured` callable says so -- the registry already owns that question
        # (`#348`), and the fixture's list claimed a key the owner does not have.
        "configured_credentials": [providers.get(pid).key_field for pid in providers.ids()
                                   if providers.get(pid).is_configured()],
        # ARCHIVING IS BUILT NOW (`#367`), so this is read from its store rather than being the
        # measured "none" it used to be. Still never borrowed from a fixture.
        "archived_seats": sorted(load_archived()),
        # `left_leagues` is still empty, and still measured rather than borrowed: detecting a
        # league you have LEFT needs Sleeper's current list to compare against, which only
        # `/discover` fetches. Nothing on this path can see it, so "none" is what is known.
        "left_leagues": [],
        # `#431`: WHAT IS STILL WAITING IN STAGING, each row carrying why. `apply()` moves a file
        # only when its decision names a pool, so REFERENCE, HELD and NEEDS_LEAGUE stay behind --
        # and a HELD file is the one outcome this project refuses to guess at. Nothing read that
        # directory, so its reason was reported once on the upload response and then nowhere.
        # Imported INSIDE the function: `upload_routing` pulls in `data_merger`, and this
        # module's import surface is kept thin on purpose.
        "staged_uploads": _staged_uploads(),
    }


def _staged_uploads() -> list[dict]:
    """`upload_routing`'s view of the staging directory, EMPTY if that view cannot be built.

    THE EMPTY LIST IS NOT A REPORTED ABSENCE, and saying so is the point of this docstring. A
    first version claimed it carried "the reason reported rather than an exception reaching the
    page (`#187`)" -- it carries no reason at all, and a docstring asserting a guarantee the
    code does not give is worse than no docstring (`#398`).

    It is defensible HERE, and only here, for a reason worth stating. `staged_rows` already
    gives every file it can see a reason, the unreadable ones included. What this catches is the
    view failing WHOLESALE: the import, or the directory refusing to be listed. Both mean
    `data_merger.PROJECTIONS_DIR` is unreadable -- which breaks the merger, every room that
    prices anything, and the upload form this panel sits beside. There is no state in which this
    is the only broken thing, so the quiet empty list hides no failure a reader would otherwise
    have been told about. A landing page that raised instead would hide all of them.
    """
    try:
        import upload_routing
        return upload_routing.staged_rows()
    except Exception:
        return []
