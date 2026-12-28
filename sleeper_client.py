"""
Sleeper API client.

Talks to Sleeper's public, key-free REST API (https://api.sleeper.app/v1/) to
auto-discover leagues for a username and pull rosters, scoring settings,
taxi squads, and traded draft picks. Every league sync is cached to disk in
data/sleeper_snapshots/ so the dashboard has something to show even when
offline or rate-limited.
"""

from __future__ import annotations

import csv
import re
import json
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

import requests

import store_io

BASE_URL = "https://api.sleeper.app/v1"
ROOT_URL = "https://api.sleeper.app"  # projections/stats live outside /v1 — see get_weekly_projections
# Last-resort fallback only -- get_user_leagues derives the real season from Sleeper's own
# live /state/nfl on every call now, so this only matters if that endpoint itself is
# unreachable. Not something that needs bumping every year on its own.
DEFAULT_SEASON = "2026"
PLAYERS_CACHE_MAX_AGE_SECONDS = 24 * 60 * 60  # Sleeper asks that /players/nfl be pulled at most once/day

#: One name for the directory both the client and the freshness manifest look in, so the
#: manifest cannot drift onto a path the client stopped using.
DEFAULT_CACHE_DIR = "data/sleeper_snapshots"
PLAYERS_CACHE_FILENAME = "players_nfl.json"

#: #118: the three states the players database can actually be in -- and the fact that they are
#: indistinguishable to every consumer is the defect. `get_players` falls back to an
#: ARBITRARILY OLD cache when a live fetch fails (its second `cache_path.exists()` branch), so
#: from the outside a stale copy looks exactly like a healthy daily one, which is what these
#: three states exist to let a caller tell apart.
#:
#: The WORSE half of that sentence is now gone: `get_players` used to return `{}` when there was
#: no usable cache either -- an empty player universe indistinguishable from a league with no
#: players. It raises instead (#52 phase 7.5 / J-13, ruled), so only the staleness question
#: below is left, and staleness is a question these states can actually answer.
#:
#: DERIVED from the file's mtime and the window above, never stored: the window is Sleeper's own
#: documented request rather than a magnitude invented here (#56), and mtime is the one record
#: that outlives the process that wrote it. What mtime cannot say is WHY the file is old -- a
#: failed refetch and a session that simply never asked look identical on disk -- so the state is
#: named for what is observable ("beyond the window") and not for a cause it cannot see.
PLAYERS_WITHIN_WINDOW = "within_window"
PLAYERS_BEYOND_WINDOW = "beyond_window"
PLAYERS_ABSENT = "absent"


REQUEST_TIMEOUT = 15
SNAPSHOT_HISTORY_KEEP = 10  # timestamped snapshots kept per league beyond the always-current _latest.json

#: `#470`: THE ONLY KEYS A LIVE-DRAFT REFRESH MAY WRITE, and the owner's ruling of 2026-12-28
#: is why this is an allowlist rather than a denylist: "the live button must be INCAPABLE of
#: touching valuation. A warning would not do; the separation does."
#:
#: A denylist would have to name every valuation-bearing key and stay right about them forever;
#: a key added to the snapshot tomorrow would be writable by default, and the one thing this
#: separation exists to guarantee would quietly stop holding. With an allowlist, the default
#: for anything new is CARRIED OVER UNTOUCHED -- see `SleeperClient.refresh_draft_state`, which
#: asserts its own write set against this before writing anything.
#:
#: `synced_at` is NOT here, deliberately: it dates the whole snapshot and every freshness
#: surface reads it. `live_refreshed_at` is this refresh's own date, so the two ages -- and the
#: picks' own `draft_picks_at` -- stay three separate numbers (`#414`).
LIVE_REFRESH_KEYS = frozenset({
    "rosters",
    "drafts", "draft_picks", "draft_picks_for", "draft_picks_at", "draft_error",
    "live_refreshed_at",
})


def players_cache_age_seconds(
    cache_dir: str = DEFAULT_CACHE_DIR, now: Optional[float] = None,
) -> Optional[float]:
    """How old the players database on disk is, or None when there is none.

    None is ABSENCE, never 0.0: a cache that was never written and one written this instant are
    different facts, and only the second is a duration. Callers that sort on this put the None
    last rather than treating it as the freshest thing present.

    `now` is injectable for the same reason `league_config.config_age_seconds` takes one: the
    interesting case is the exact window boundary, and a test that sets an mtime and then reads
    the wall clock can never land on it -- microseconds pass in between, so `<` and `<=` come
    out identical and the test proves nothing. That vacuity was found by mutating this very
    comparison and watching the test survive.
    """
    cache_path = Path(cache_dir) / PLAYERS_CACHE_FILENAME
    if not cache_path.exists():
        return None
    return max(0.0, (time.time() if now is None else now) - cache_path.stat().st_mtime)


def players_cache_basis(cache_dir: str = DEFAULT_CACHE_DIR, now: Optional[float] = None) -> str:
    """Which of the three #118 states the players database is in. Derived on every call."""
    age = players_cache_age_seconds(cache_dir, now)
    if age is None:
        return PLAYERS_ABSENT
    return PLAYERS_WITHIN_WINDOW if age < PLAYERS_CACHE_MAX_AGE_SECONDS else PLAYERS_BEYOND_WINDOW


def players_freshness_entry(
    cache_dir: str = DEFAULT_CACHE_DIR, now: Optional[float] = None,
) -> tuple[str, Optional[str], Optional[int]]:
    """One `build_freshness_manifest` row for the players database: (label, as-of date, days).

    It lives here rather than in the manifest for the reason `describe_config_age` lives in
    league_config: the thing that knows what the state MEANS is the module that owns the cache,
    and a row assembled at the call site cannot be tested without importing the whole app.

    ABSENT returns None for both date and days. Not 0, and not omitted: the manifest's sort puts
    a None last, and "never fetched" is a state the reader needs to see rather than an entry to
    leave out -- an input that is silently missing looks exactly like an input that is fine.
    """
    now = time.time() if now is None else now
    age = players_cache_age_seconds(cache_dir, now)
    if age is None:
        return ("Sleeper player database — never fetched on this machine", None, None)
    as_of = datetime.fromtimestamp(now - age).date()
    beyond = age >= PLAYERS_CACHE_MAX_AGE_SECONDS
    label = "Sleeper player database"
    if beyond:
        # Names what is OBSERVABLE. A failed refetch and a session that never asked leave the
        # same mtime, so the label describes the consequence both share instead of guessing.
        label += " — past its daily refresh; a failed refresh silently keeps using this copy"
    return (label, as_of.isoformat(), (datetime.fromtimestamp(now).date() - as_of).days)


#: How long a shared season-projection file may be reused across leagues (`#337`).
#:
#: SHORTER THAN THE PLAYERS WINDOW ON PURPOSE. The players database is a roster of who exists
#: and changes slowly; these are PROJECTIONS, which Sleeper revises as a week develops. Six hours
#: keeps the win that matters -- syncing nine leagues back to back fetches eighteen weeks ONCE
#: instead of nine times -- without letting Tuesday's sums answer for Thursday.
SEASON_PROJECTIONS_CACHE_MAX_AGE_SECONDS = 6 * 60 * 60


def season_projections_cache_path(
    season: str, season_type: str, weeks: int, cache_dir: str = DEFAULT_CACHE_DIR,
) -> Path:
    """Where the shared season sums for one (season, season_type, weeks) live.

    KEYED, NOT GLOBAL. Two seasons or two season types are different quantities and a single
    file would let one answer for the other -- the same defect class as one figure with two
    homes, inverted: two figures with one home.

    THE WEEK COUNT IS PART OF THE KEY, and it is the half that is easy to leave out. An
    eleven-week sum and an eighteen-week sum are different claims about the same player --
    `get_season_projections`' own docstring says a total summed from 11 of 18 weeks will read as
    a weak player -- so a key that cannot tell them apart would serve the first to a caller who
    asked for the second. Nothing asks for a partial season through the shared path today, which
    is exactly why this belongs in the NAME rather than in a comment: the payload's coverage
    record carries `weeks_requested`, but a cache HIT never reads it, so the file must be
    unfindable by a caller wanting a different number rather than merely mislabelled for one.
    `#79` is the entry recording what it cost when a canonical record did not carry its own
    basis; this is that argument one level out, applied to the record's key instead of its body.

    `weeks` is required rather than defaulted because the only definition of 18 lives on
    `SleeperClient.REGULAR_SEASON_WEEKS` and a default here would be a second home for it
    (`#126`). This function formats a key; it does not decide how long a season is.
    """
    safe = re.sub(r"[^A-Za-z0-9_-]", "_", f"{season}_{season_type}_{int(weeks)}w")
    return Path(cache_dir) / f"season_projections_{safe}.json"


def season_projections_cache_age_seconds(
    season: str, season_type: str, weeks: int, cache_dir: str = DEFAULT_CACHE_DIR,
    now: Optional[float] = None,
) -> Optional[float]:
    """How old the shared sums are, or None when there are none.

    None is ABSENCE, never 0.0, for the reason `players_cache_age_seconds` says so: a file never
    written and one written this instant are different facts and only the second is a duration.
    """
    path = season_projections_cache_path(season, season_type, weeks, cache_dir)
    if not path.exists():
        return None
    return max(0.0, (time.time() if now is None else now) - path.stat().st_mtime)


def _coverage_regression(previous: Optional[dict], incoming: dict) -> Optional[dict]:
    """How much season coverage this sync LOST against the one it is about to replace, or None.

    MANDATE 2.1(b). None means no regression, and that covers three different situations a reader
    never has to tell apart: there was no previous snapshot, the previous one was no better, or
    this one is whole. What it never means is "not checked" -- this is computed on every sync, at
    the one point where both records are in hand.

    Weeks ANSWERED is the comparison, rather than completeness, because the interesting case is
    quantitative: 18 weeks down to 9 is the loss worth naming, and both being incomplete does not
    make it not a loss."""
    if not previous:
        return None
    before = (previous.get("season_projection_coverage") or {}).get("weeks_answered") or []
    after = (incoming.get("season_projection_coverage") or {}).get("weeks_answered") or []
    if len(after) >= len(before):
        return None
    return {
        "weeks_before": len(before),
        "weeks_now": len(after),
        # The file the better sums are still in, so a reader is told where rather than that they
        # are gone. _write_snapshot names every timestamped snapshot this way.
        "previous_synced_at": previous.get("synced_at"),
    }


def season_projection_freshness_entry(
    snapshot: Optional[dict],
) -> tuple[str, Optional[str], Optional[int]]:
    """One `build_freshness_manifest` row for the season sums the board prices from.

    MANDATE 2.1(c). The coverage record existed, said exactly what it needed to say, and reached
    no surface a person looks at: the manifest listed the SYNC as the freshest input on the page
    while the sums that sync returned could be nine weeks of eighteen. The manifest's whole job is
    to say how current each input is, and this input's own completeness was missing from it.

    Here rather than at the call site for the reason `players_freshness_entry` is here: the module
    that owns the record is the one that knows what its states mean, and a row assembled inside
    `app.py` cannot be tested without importing the page.

    THE DATE IS THE SEASON ASKED FOR, not a fetch time. These are PROJECTIONS for a season, so
    "how old is this" is not the question a reader has -- "is it whole, and for which season" is.
    The days column is None for the same reason: there is no per-day staleness to report, and a
    fabricated 0 there would sort this row above inputs that genuinely are current today.
    """
    coverage = (snapshot or {}).get("season_projection_coverage") or {}
    projections = (snapshot or {}).get("season_projections") or {}
    season = coverage.get("season")
    if not projections and not coverage:
        return ("Sleeper season projections (the league-scored board) — never fetched", None, None)
    if coverage.get("error"):
        return (f"Sleeper season projections — FETCH FAILED ({coverage['error']}); the board is "
                f"priced from the vendor's projection instead of your league's own rules",
                season, None)
    answered = coverage.get("weeks_answered") or []
    requested = coverage.get("weeks_requested")
    # MANDATE 2.1(b): a sync that came back with LESS than the one it replaced says so here, and
    # says where the better sums still are. A recoverable loss nobody is told about is an
    # invisible one.
    regression = (snapshot or {}).get("season_projection_regression") or {}
    lost = ""
    if regression:
        when = regression.get("previous_synced_at")
        stamp = (datetime.fromtimestamp(when).strftime("%Y-%m-%d %H:%M")
                 if isinstance(when, (int, float)) else "an earlier sync")
        lost = (f" This sync returned FEWER weeks than the one it replaced "
                f"({regression.get('weeks_before')} -> {regression.get('weeks_now')}); the fuller "
                f"totals are still on disk in the snapshot from {stamp}.")
    if season_sum_is_complete(coverage):
        return (f"Sleeper season projections — {len(answered)} of {requested} weeks, "
                f"complete; the board is scored under your league's own rules{lost}", season, None)
    failed = coverage.get("weeks_failed") or []
    detail = (f"week(s) {', '.join(str(w) for w in failed)} did not answer" if failed
              else "no coverage record, so nothing establishes that the totals are whole")
    return (f"Sleeper season projections — INCOMPLETE: {len(answered)} of "
            f"{requested if requested is not None else '?'} weeks, {detail}. A partial sum is "
            f"refused rather than priced, so the board falls back to the vendor's "
            f"projection.{lost}", season, None)


class SleeperAPIError(RuntimeError):
    """Raised when the Sleeper API returns an unexpected response."""


def _looks_like_a_player_map(body) -> bool:
    """Whether `body` can be what /players/nfl claims to be: player_id -> player record.

    MANDATE 2.4. SHAPE ONLY, and a sample rather than a full scan -- the real body is ~10MB and
    ~11,000 entries, and a predicate that walked all of it on every fetch would cost more than the
    defect. A body whose first entries are mappings and whose keys are strings is one this client
    will persist; anything else (an error object, a list, a bare string) is refused and handled as a
    failed fetch. This makes NO claim about which players are present or how many: that is the
    caller's business, and a client that started ruling on it would be a second opinion about the
    pool."""
    if not isinstance(body, dict) or not body:
        return False
    sampled = 0
    for key, value in body.items():
        if not isinstance(key, str) or not isinstance(value, dict):
            return False
        sampled += 1
        if sampled >= 20:
            break
    return True


def _active_draft(drafts: list[dict]) -> Optional[dict]:
    """The one draft worth pulling picks for, or None.

    `#395`. IN PROGRESS WINS, because that is the draft a recommendation is about: Sleeper
    marks it `drafting` or `paused`. With none in progress the most recent by `start_time` is
    chosen, which is the same ordering `app.py`'s own draft picker defaults to -- so the served
    room and the Streamlit room open on the same draft rather than disagreeing about which
    draft the league is having.

    ONE DRAFT, NOT ALL OF THEM, and the cost is the reason: a dynasty league gains a draft every
    year, so pulling every draft's picks would make each sync a little slower forever. The
    picks of a finished draft are history, and `draft_history.py` already stores what the Draft
    Room showed for those.
    """
    live = [d for d in drafts or [] if (d or {}).get("status") in ("drafting", "paused")]
    pool = live or [d for d in drafts or [] if d]
    if not pool:
        return None
    return max(pool, key=lambda d: d.get("start_time") or 0)


#: The fields the Import Audit asks about. Counted as PRESENT-AND-NOT-NULL, which is the
#: question a reader has ("how many players carry an age?"); `sleeper_import_report._coverage`
#: is the richer instrument and splits absent from blank, and this does not duplicate it -- it
#: records the one number a snapshot can carry cheaply.
PLAYER_SUMMARY_FIELDS = ("age", "injury_status", "years_exp", "fantasy_positions")


def _players_summary(players_db) -> dict | None:
    """What the audit needs from a players payload, small enough to keep in every snapshot.

    `None` when no payload was handed in, which is a different fact from a payload with nothing
    in it (`#187`): the first means this sync had none to record, the second means Sleeper
    answered with nothing. The room says different things about them.
    """
    if not players_db:
        return None
    rows = [r for r in players_db.values() if isinstance(r, dict)]
    return {
        "total": len(rows),
        "present": {f: sum(1 for r in rows if r.get(f) is not None)
                    for f in PLAYER_SUMMARY_FIELDS},
    }


class SleeperClient:
    def __init__(self, cache_dir: str = DEFAULT_CACHE_DIR):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.session = requests.Session()

    # -- low-level ---------------------------------------------------------

    def _get(self, path: str, base: str = BASE_URL) -> Any:
        url = f"{base}{path}"
        try:
            resp = self.session.get(url, timeout=REQUEST_TIMEOUT)
        except requests.RequestException as exc:
            raise SleeperAPIError(f"Failed to reach Sleeper API at {url}: {exc}") from exc
        if resp.status_code == 404:
            return None
        if not resp.ok:
            raise SleeperAPIError(f"Sleeper API {url} returned {resp.status_code}: {resp.text[:200]}")
        if not resp.text:
            return None
        # MANDATE 2.4: A 200 WITH A NON-JSON BODY ESCAPED AS JSONDecodeError. Every method on this
        # client is documented to fail soft -- callers catch SleeperAPIError and carry on with less
        # data -- and a decode failure walked straight past all of them, so an HTML error page or a
        # truncated response served with a 200 crashed the caller instead of degrading it. A gateway
        # or captive portal returning 200 + HTML is the ordinary case, not an exotic one.
        #
        # Raised, not swallowed: this IS a failure, and the one thing worse than the wrong exception
        # type is no exception at all. The body's first 200 characters go in the message, because
        # "invalid JSON" and "invalid JSON that begins <!DOCTYPE html>" point at different causes.
        try:
            return resp.json()
        except ValueError as exc:  # json.JSONDecodeError subclasses ValueError
            raise SleeperAPIError(
                f"Sleeper API {url} returned {resp.status_code} with a body that is not JSON: "
                f"{resp.text[:200]}"
            ) from exc

    # -- user / league discovery --------------------------------------------

    def get_user(self, username: str) -> Optional[dict]:
        return self._get(f"/user/{username}")

    def get_user_leagues(self, user_id: str, season: Optional[str] = None, sport: str = "nfl") -> list[dict]:
        # A hardcoded default season here would silently go stale every year -- confirmed:
        # DEFAULT_SEASON used to be a bare "2026" constant, so on the season rollover a caller
        # that didn't pass one explicitly (app.py's own sync never has) would keep querying the
        # wrong year and just see "no leagues found" with no indication why. Derive it from
        # Sleeper's own live /state/nfl instead when the caller doesn't pass one, falling back
        # to DEFAULT_SEASON only if that call itself fails (offline, API outage) -- same
        # fail-soft posture get_nfl_state already has.
        if season is None:
            state = self.get_nfl_state()
            season = (state or {}).get("season") or DEFAULT_SEASON
        leagues = self._get(f"/user/{user_id}/leagues/{sport}/{season}")
        return leagues or []

    def get_league(self, league_id: str) -> Optional[dict]:
        return self._get(f"/league/{league_id}")

    def get_rosters(self, league_id: str) -> list[dict]:
        return self._get(f"/league/{league_id}/rosters") or []

    def get_league_users(self, league_id: str) -> list[dict]:
        return self._get(f"/league/{league_id}/users") or []

    def get_traded_picks(self, league_id: str) -> list[dict]:
        return self._get(f"/league/{league_id}/traded_picks") or []

    def get_drafts(self, league_id: str) -> list[dict]:
        return self._get(f"/league/{league_id}/drafts") or []

    def get_draft(self, draft_id: str) -> Optional[dict]:
        """One draft's own metadata -- type (snake/linear/auction), status, settings (rounds,
        roster/starter slot counts), draft_order. Distinct from `get_drafts` (a league's list
        of drafts) and `get_draft_picks` (that draft's picks so far).

        **THIS METHOD HAS NO CALLER, and the sentence that used to sit here named one that does
        not call it either** (`#398`). It read: "see draft_room.py, the only current caller,
        for how the three combine into a live draft-pick recommendation." Measured --
        `draft_room.py` does not mention any of the three, and `get_draft` is called from
        nowhere in the tree. Every clause was false, and `#395` made the last one worse by
        adding the real callers somewhere else.

        WHERE THE THREE ACTUALLY COMBINE. `app.py`'s Draft Room lists a league's drafts with
        `get_drafts`, lets the owner pick one, and polls `get_draft_picks`; `sync_league` above
        does the same pair to capture the active draft into the snapshot the served Draft Room
        reads (`#395`). Neither needs this method: `get_drafts` already returns each draft's own
        `settings` and `draft_order`, which is everything a caller would come here for.

        SO IT IS DEAD, AND IT IS NOT REMOVED HERE. That is the same posture `sync_league`'s
        unused `players_db` parameter is kept under -- "It stays in the signature rather than
        being dropped unilaterally" -- because deleting a public method of a vendor client is a
        decision about intent, not a defect repair. Recorded rather than guessed at.
        """
        return self._get(f"/draft/{draft_id}")

    def get_draft_picks(self, draft_id: str) -> list[dict]:
        """Every pick made in this draft so far, in draft order -- Sleeper has no push/websocket
        feed for third parties, so a live view re-polls this on demand (a Refresh action, not a
        background timer) same as every other "live-ish" read this client already does."""
        return self._get(f"/draft/{draft_id}/picks") or []

    def get_matchups(self, league_id: str, week: int) -> list[dict]:
        """One entry per roster for this week -- {roster_id, matchup_id, points, starters,
        starters_points, players, custom_points, ...}. Two entries sharing the same non-null
        matchup_id are playing each other that week; a roster with no matchup yet (a bye, or a
        week before Sleeper has generated a schedule -- preseason, most commonly) carries
        matchup_id: null. Unlike get_weekly_projections, this is one of Sleeper's own
        documented, stable v1 endpoints, not a reverse-engineered one -- still returns [] on
        any failure or empty response, matching every other list-returning method here."""
        return self._get(f"/league/{league_id}/matchups/{week}") or []

    # -- player database (large, cached daily) ------------------------------

    def get_players(self, force_refresh: bool = False) -> dict[str, dict]:
        cache_path = self.cache_dir / PLAYERS_CACHE_FILENAME
        if not force_refresh and cache_path.exists():
            age = time.time() - cache_path.stat().st_mtime
            if age < PLAYERS_CACHE_MAX_AGE_SECONDS:
                cached = self._read_players_cache(cache_path)
                if cached is not None:
                    return cached
                # Corrupt but not yet stale -- fall through to a live re-fetch below rather
                # than raising, same fail-soft posture as every other method here.

        try:
            players = self._get("/players/nfl")
        except SleeperAPIError:
            players = None

        # MANDATE 2.4: `if players:` ACCEPTED ANY TRUTHY BODY AND CACHED IT FOR 24 HOURS. Sleeper's
        # /players/nfl answers with a mapping of player_id -> player record; an error-shaped JSON
        # object ({"error": "..."}), or a list, or a bare string, is all truthy, and writing one here
        # poisons the cache for a day -- every page load then reads it back, hands it to callers
        # expecting a mapping, and raises, with no in-app path to refetch before the age expires.
        #
        # The check is deliberately SHAPE, not content: a mapping whose values are mappings. It says
        # nothing about which players are in it or how many, because this client has no business
        # ruling on that -- it only refuses to persist something that cannot be what it claims.
        if players is not None and not _looks_like_a_player_map(players):
            # Treated exactly as a failed fetch, which is what it is, so the fall-through below
            # serves the previous cache (even a stale one) rather than a body we cannot read.
            players = None

        if players:
            # ATOMIC (#52 phase 7.5 / J-13). This was `write_text`, the exact pattern store_io's
            # own docstring measures at 91,956 empty reads of 98,405 under one concurrent
            # writer -- because write_text TRUNCATES before it writes, so a reader arriving
            # mid-write sees an empty file. app.py calls get_players() at top level on every
            # rerun, and Streamlit serves many tabs from one process, so that reader is real.
            #
            # store_io.replace_atomically, NOT store_io.write: a cache must stay replaceable.
            # See that function's own docstring for why giving this file the store's
            # damaged-bytes protection would be a worse bug than the one being fixed.
            store_io.replace_atomically(cache_path, json.dumps(players))
            return players

        if cache_path.exists():
            cached = self._read_players_cache(cache_path)
            if cached is not None:
                return cached

        # NO EMPTY UNIVERSE (#52 phase 7.5 / J-13, ruled). This returned {} -- a player
        # universe indistinguishable from "there are no players". Every caller then built a
        # board, a roster table or a sync against nothing and reported the result as though it
        # were an answer. The absence contract this app applies to every other quantity says a
        # missing measurement is not a measurement; a missing player universe is not an empty
        # league.
        #
        # Raising rather than returning None because there is no useful partial answer here and
        # no caller could do anything with one: app.py's two call sites already sit inside
        # handlers that fall back to the "sync a league" empty state, which is the correct
        # behaviour, and sleeper_import_report is a CLI where a clear error beats silent empty
        # output.
        raise SleeperAPIError(
            "no player universe available: the live fetch failed and the local players cache is "
            "missing or unreadable. Nothing downstream can be computed from an empty player "
            "list, so this refuses rather than returning one."
        )

    def players_cache_age_seconds(self, now: Optional[float] = None) -> Optional[float]:
        """This client's players-database age -- the module function, bound to its cache_dir."""
        return players_cache_age_seconds(str(self.cache_dir), now)

    def players_cache_basis(self, now: Optional[float] = None) -> str:
        """This client's players-database state -- the module function, bound to its cache_dir."""
        return players_cache_basis(str(self.cache_dir), now)

    @staticmethod
    def _read_players_cache(cache_path: Path) -> Optional[dict[str, dict]]:
        """None (never raises) on a corrupt cache file -- this is a ~10MB re-fetchable cache,
        not durable data, so an interrupted write just means "treat it as a cache miss," not
        an app-crashing exception every future page load until someone manually deletes it."""
        try:
            return json.loads(cache_path.read_text())
        except (json.JSONDecodeError, OSError):
            return None

    # -- native weekly stat-category projections (undocumented endpoint) ----
    #
    # Sleeper's own apps compute the "proj" points you see in-app by pulling a
    # per-player, per-stat-category projection (pass_yd, rush_td, rec, ...)
    # and multiplying it by your league's own scoring_settings — the same
    # weights get_league() already returns. That projections endpoint is NOT
    # part of Sleeper's documented v1 API; it's reverse-engineered from what
    # their own clients call, so it could change or disappear without notice.
    # Every method here fails soft (returns {} / None) rather than raising,
    # so a shape change or outage degrades this one feature, not the app.

    def get_nfl_state(self) -> Optional[dict]:
        """Current NFL season/week, e.g. {'season': '2026', 'week': 3, 'season_type': 'regular'}."""
        try:
            return self._get("/state/nfl")
        except SleeperAPIError:
            return None

    def _weekly_stat_lines(self, kind: str, season: str, week: int,
                           season_type: str = "regular") -> dict[str, dict]:
        """player_id -> {stat_category: value} for one week, from EITHER weekly endpoint.

        BOTH ENDPOINTS TAKE season_type IN THE QUERY STRING. MEASURED, not inferred, and the
        previous belief was the opposite. `get_weekly_stats` carried a confident docstring --
        "season_type goes in the PATH here, not the query string ... mirrored from that
        hard-won note rather than re-derived" -- reasoning from an offhand parenthetical in
        get_weekly_projections' comment, "(as its stats endpoint does)". Nobody ran it. It was
        a guess laundered into documentation and then mirrored as fact.

        Measured on a networked machine, 2024 week 5:

            /stats/nfl/regular/2024/5               404, 0 rows      <- what shipped
            /stats/nfl/2024/5?season_type=regular   200, list, 2074  <- live
            /stats/nfl/2024/5                       400 bad-request

        So every consumer of actual stats -- `outcome_record`, `get_season_stats`,
        `measure_projection_accuracy` -- was fetching nothing. It went unnoticed because all of
        them need `api.sleeper.app`, which the audit sandbox denies, so this path had NEVER ONCE
        executed against the real API.

        WHAT IS SHARED HERE AND WHAT IS NOT. The URL shape and the normalisation are shared,
        because they were duplicated verbatim and the duplication is what let one copy go stale.
        The ERROR POSTURE is deliberately NOT: projections fail soft because a missing projection
        degrades a board gracefully, and stats RAISE because a missing outcome does not -- an
        empty result is indistinguishable from "nobody scored". So this helper does not catch,
        and each caller applies its own contract.

        BOTH RESPONSE SHAPES, because Sleeper serves both: projections as a dict keyed by
        player_id, stats as a LIST of records each carrying its own.
        """
        data = self._get(f"/{kind}/nfl/{season}/{week}?season_type={season_type}", base=ROOT_URL)
        if not data:
            return {}

        result: dict[str, dict] = {}
        if isinstance(data, dict):
            for pid, entry in data.items():
                stats = entry.get("stats", entry) if isinstance(entry, dict) else None
                if stats:
                    result[str(pid)] = stats
        elif isinstance(data, list):
            for entry in data:
                if not isinstance(entry, dict):
                    continue
                pid = entry.get("player_id")
                stats = entry.get("stats")
                if pid and stats:
                    result[str(pid)] = stats
        return result

    def get_weekly_projections(self, season: str, week: int, season_type: str = "regular") -> dict[str, dict]:
        """player_id -> {stat_category: projected_value, ...} for one week.

        FAILS SOFT: an unreachable API is an empty week, because a missing projection degrades a
        board gracefully. Its stats sibling raises instead -- see that method."""
        try:
            return self._weekly_stat_lines("projections", season, week, season_type)
        except SleeperAPIError:
            return {}

    #: Weeks summed for a season projection. 18 is the NFL regular season's WEEK COUNT, not a
    #: games-played assumption: each team byes once, and a bye week simply returns no row for
    #: that player, so it contributes nothing. That is the point -- see get_season_projections.
    REGULAR_SEASON_WEEKS = 18

    def get_season_projections(
        self, season: str, season_type: str = "regular", weeks: Optional[int] = None,
        weekly_out: Optional[dict] = None,
    ) -> tuple[dict[str, dict], dict]:
        """player_id -> {stat_category: SEASON TOTAL}, summed from every week, plus a coverage
        record describing how that total was assembled.

        WHY A SUM RATHER THAN ONE WEEK SCALED. The engine needs a season-shaped number scored
        under THIS league's rules. Sleeper publishes per-category projections weekly; the vendor
        publishes a season POINT TOTAL that cannot be re-scored, because you cannot recover
        stats from a total. Summing the weeks is the only construction that gets both halves
        right -- real season shape AND the league's own scoring (#180).

        Multiplying one week by a fixed factor was the alternative and is worse in a way that
        matters: it assumes every week is the average week. Summing does not. A bye week returns
        no row and contributes nothing; a player projected out for six games contributes six
        fewer weeks; a player whose usage is expected to climb contributes his real later weeks.
        None of that survives a single-week extrapolation.

        THE COVERAGE RECORD IS NOT OPTIONAL. A total summed from 11 of 18 weeks is a different
        claim from one summed from 18, and a consumer that cannot tell them apart will read a
        partial season as a weak player. So this returns (totals, coverage) rather than a bare
        dict, and coverage carries the weeks REQUESTED, the weeks that actually ANSWERED, and
        the per-player week count. A caller that wants to reject thin coverage can; one that
        drops the second element has made that choice visibly rather than by accident.

        A week that errors is recorded as a failed week and does NOT abort the sum -- one bad
        response should not cost the other seventeen -- but it is never silently treated as a
        week of zeros, which would understate every player in the league by exactly that week.

        weekly_out: a dict this fills with {week: {player_id: stats}} as it goes, for a caller
        that needs the per-week lines and not only their sum -- `#30`'s streaming replacement
        level is the one. Omitted, nothing changes and nothing extra is kept.
        """
        return self._sum_weeks(self.get_weekly_projections, season, season_type, weeks,
                               weekly_out=weekly_out)

    def _sum_weeks(self, fetch, season: str, season_type: str, weeks: Optional[int],
                   weekly_out: Optional[dict] = None):
        """The week-summing construction, shared by the projected and the realized season.

        ONE HOME FOR THIS, not two (`#126`). `get_season_projections` and `get_season_stats` ask
        different endpoints the same question -- "what does a whole season of this look like, per
        stat category, so a league can score it under its own rules" -- and every property that
        makes the answer trustworthy lives here: a failed week is recorded rather than summed as
        zeros, a non-numeric category is skipped rather than coerced, and the coverage record
        travels with the totals so a partial season cannot be mistaken for a weak one. Copying
        this loop would mean two places to fix the next time one of those is wrong.

        THE COVERAGE RECORD CARRIES ITS OWN SEASON, and that is load-bearing rather than tidy:
        the projected season and a realized season are different years by definition, and `#79`
        is the entry recording what it cost when a canonical record did not carry the season it
        came from.
        """
        wanted = int(weeks or self.REGULAR_SEASON_WEEKS)
        totals: dict[str, dict] = {}
        weeks_present: dict[str, int] = {}
        answered: list[int] = []
        failed: list[int] = []
        for week in range(1, wanted + 1):
            rows = fetch(season, week, season_type)
            if not rows:
                failed.append(week)
                continue
            answered.append(week)
            if weekly_out is not None:
                # #30. The per-week lines, kept only when a caller asks for them. AN
                # OUT-PARAMETER rather than a changed return type, so every existing caller is
                # untouched -- the same idiom `replacement_levels.truncated_out` uses. The sum
                # below is unchanged and still the primary answer; this is the half of the data
                # the engine needed and was throwing away, and re-fetching it would cost
                # eighteen more requests for rows already in hand.
                weekly_out[str(week)] = rows
            for pid, stats in rows.items():
                bucket = totals.setdefault(pid, {})
                counted = False
                for category, value in (stats or {}).items():
                    try:
                        bucket[category] = bucket.get(category, 0.0) + float(value)
                    except (TypeError, ValueError):
                        continue          # a non-numeric category is skipped, never coerced to 0
                    counted = True
                if counted:
                    weeks_present[pid] = weeks_present.get(pid, 0) + 1
        coverage = {
            "season": season,
            "season_type": season_type,
            "weeks_requested": wanted,
            "weeks_answered": answered,
            "weeks_failed": failed,
            "players": len(totals),
            "weeks_present_by_player": weeks_present,
        }
        return totals, coverage

    def get_season_stats(
        self, season: str, season_type: str = "regular", weeks: Optional[int] = None,
    ) -> tuple[dict[str, dict], dict]:
        """player_id -> {stat_category: SEASON TOTAL ACTUAL} for `season`, plus its coverage.

        THE REALIZED COUNTERPART TO `get_season_projections`, and the half this engine has never
        had. Everything validating it so far compares the engine to itself; a completed season's
        production is the only number available here that came from outside.

        `season` IS THE YEAR BEING ASKED FOR, and it is never the projection's year. A caller
        wanting last season's production passes last season. The returned coverage record
        carries that year, so a consumer holding both a projection total and a realized total
        can always say which is which -- `#79` is what it cost when a record did not.

        AN ABSENT PRIOR SEASON IS NOT A ZERO, and this is the trap worth naming loudly. Every
        rookie has no prior year at all; so does a player who missed the season, and anyone
        Sleeper had no rows for. A consumer that reads a missing entry as "produced nothing"
        makes every incoming rookie the worst player in his position instantly -- the exact
        defect class `#174` and `#187` were opened for. This returns a dict with NO KEY for such
        a player, never a key with zeros, and any reader must keep those apart
        (EXCLUDE / PROPAGATE / ORDER LAST, never `0.0`).

        PRIOR-SEASON PRODUCTION IS A PUBLIC FACT, which is why it may be captured and committed
        where a vendor's projection may not. What a player actually did is the same class of
        thing as his name, team and position, all of which this repo's input policy already
        admits verbatim while excluding a vendor's own model output, layout and branding. This
        sits on the cleaner side of that line rather than testing it.

        RAW STATS, NEVER POINTS -- see `get_weekly_stats`. Fantasy points are a function of
        (stats, a league's scoring settings), so storing points would bake in one rulebook and
        be useless for every other. One fetch, every scoring format.

        WHAT IT BUYS, AND THE LIMIT. Two things currently impossible here: a second independent
        anchor for IDP, which has one source and zero vendor coverage (0 of 91 LB, 0 of 153 DB,
        0 of 171 DL); and projection error by position, the only way to settle whether IDP
        production is noisier than offence rather than asserting it. But ONE prior season
        measures BIAS, not variance -- it is a single observation per player. Week-to-week
        variance needs the weekly rows kept unaggregated, which `get_weekly_stats` supplies and
        this summing deliberately discards.
        """
        return self._sum_weeks(self.get_weekly_stats, season, season_type, weeks)

    def get_weekly_stats(self, season: str, week: int, season_type: str = "regular") -> dict[str, dict]:
        """player_id -> {stat_category: ACTUAL_value, ...} for one completed week.

        The realized counterpart to get_weekly_projections, and the missing half of every
        question about whether this engine's numbers mean anything. Everything validating the
        engine so far compares it to itself; this is the only endpoint that supplies an
        external answer.

        THE URL SHAPE WAS WRONG, AND THIS PARAGRAPH IS WHY IT SURVIVED. It read: "season_type
        goes in the PATH here, not the query string -- the opposite of get_weekly_projections
        ... mirrored from that hard-won note rather than re-derived." That was inferred from an
        offhand parenthetical, "(as its stats endpoint does)", in the projections comment. It was
        never executed. Measured on a networked machine: the path form returns **404 and zero
        rows**; the query form returns 200 and 2,074. Both endpoints take it in the query string.
        The URL now comes from _weekly_stat_lines, which both methods share, so there is no
        second copy to go stale.

        RETURNS RAW STATS, NEVER POINTS. Fantasy points are a function of (stats, a league's
        scoring settings), so a capture that stored points would bake in one league's rules
        and be unusable for any other. compute_points_from_stats already converts, at the
        moment a specific league asks. One fetch, every scoring format.

        Raises rather than returning {} when the API cannot be reached -- unlike its
        projections sibling, which fails soft because a missing projection degrades a board
        gracefully. A missing OUTCOME does not degrade gracefully: an empty result would be
        indistinguishable from "nobody scored", and a validation record built on that would
        report the engine as catastrophically wrong about a week that simply never downloaded.
        """
        # Not wrapped: SleeperAPIError propagates, which is this method's documented contract
        # and the difference from its projections sibling.
        return self._weekly_stat_lines("stats", season, week, season_type)

    def get_season_projections_shared(
        self, season: str, season_type: str = "regular",
        weekly_out: Optional[dict] = None, now: Optional[float] = None,
    ) -> tuple[dict, dict]:
        """Season sums for (season, season_type), fetched ONCE and shared across every league.

        WHY THIS EXISTS (`#337`). `get_season_projections` sums eighteen weekly fetches, and
        `sync_league` called it per league -- so a manager in nine leagues paid 9 x 18 = 162
        requests for a quantity that does not vary by league, and a manager in twenty paid 360.
        Sleeper's projections are per player per week; the league's own scoring is applied
        downstream, not baked in here. One fetch answers for all of them.

        IT IS A SHARED FETCH, NOT A SHARED TRUTH. The sums still land in each snapshot exactly as
        before, so no consumer changes and `season_projection_freshness_entry` keeps reading the
        snapshot it was written against. What is shared is the WORK, and the snapshot records
        which of the two paths produced its numbers so a reader can tell a fresh fetch from a
        reused file.

        The cache carries its own `fetched_at` rather than leaning on mtime alone, because a file
        copied or restored keeps its contents and loses its mtime, and the age is the half that
        decides whether it may be reused.
        """
        now = time.time() if now is None else now
        weeks = self.REGULAR_SEASON_WEEKS
        path = season_projections_cache_path(season, season_type, weeks, self.cache_dir)
        age = season_projections_cache_age_seconds(
            season, season_type, weeks, self.cache_dir, now)
        if age is not None and age < SEASON_PROJECTIONS_CACHE_MAX_AGE_SECONDS:
            try:
                held = json.loads(path.read_text())
                if weekly_out is not None:
                    weekly_out.update(held.get("weekly") or {})
                coverage = dict(held.get("coverage") or {})
                coverage["reused_from_shared_cache"] = True
                coverage["fetched_at"] = held.get("fetched_at")
                return held.get("projections") or {}, coverage
            except (OSError, ValueError, TypeError):
                # A torn or hand-edited file is not a reason to serve wrong sums. Fall through
                # and fetch, exactly as an absent file would.
                pass

        weekly: dict = {}
        projections, coverage = self.get_season_projections(
            season, season_type, weekly_out=weekly)
        if weekly_out is not None:
            weekly_out.update(weekly)
        coverage = dict(coverage or {})
        coverage["reused_from_shared_cache"] = False
        coverage["fetched_at"] = now
        # Only a fetch that actually answered is worth sharing. Writing an empty or errored
        # result would hand the next eight leagues the failure instead of a retry.
        if projections and not coverage.get("error"):
            try:
                # ATOMIC, through store_io.replace_atomically and never `write_text`
                # (`#52` phase 7.5 / J-13). `write_text` TRUNCATES before it writes, so a
                # reader arriving mid-write sees an empty file -- and THIS cache is read by
                # every league's sync, so a torn read during one league's write sends the next
                # league back for eighteen fetches, degrading the exact cost `#337` exists to
                # remove. Atomicity is therefore load-bearing here rather than hygienic.
                #
                # replace_atomically, NOT store_io.write: its own docstring draws the line --
                # a STORE refuses to overwrite bytes it has found damaged because they are the
                # only copy, while a CACHE is re-fetchable by definition and a corrupt one
                # SHOULD be replaced. Giving this the store's protection would make a torn
                # cache permanently un-refreshable. It also makes the parent directory, so the
                # mkdir this replaced was its job rather than ours.
                store_io.replace_atomically(path, json.dumps(
                    {"fetched_at": now, "season": season, "season_type": season_type,
                     "weeks": weeks,
                     "projections": projections, "weekly": weekly,
                     "coverage": {k: v for k, v in coverage.items()
                                  if k not in ("reused_from_shared_cache",)}}))
            except OSError:
                pass        # a cache that cannot be written is a slow sync, not a failed one
        return projections, coverage

    # -- aggregate sync -------------------------------------------------------

    def _fetch_draft_state(self, league_id: str):
        """`(drafts, draft_picks, picks_for, picks_at, draft_error)` for a league (`#470`).

        Lifted out of `sync_league` so the live-draft refresh can make THIS call and no other.
        The comment block in `sync_league` that explains why the picks carry their own
        timestamp still sits at its call site, because that is where a reader meets them.

        DEGRADES, NEVER ABORTS: a league with no draft, or a Sleeper that will not answer,
        must still leave a usable snapshot behind. `draft_picks` comes back `None` rather than
        `[]` when nothing was pulled -- an empty list is a measured claim that the draft has
        made no picks, which is what an un-started draft looks like and exactly what a failed
        fetch must not be mistaken for (`#187`).
        """
        drafts, draft_picks, draft_error = [], None, None
        picks_for, picks_at = None, None
        try:
            drafts = self.get_drafts(league_id)
            chosen = _active_draft(drafts)
            if chosen is not None:
                picks_for = chosen.get("draft_id")
                draft_picks = self.get_draft_picks(str(picks_for))
                picks_at = time.time()
        except Exception as exc:                        # noqa: BLE001 -- degrade, never abort
            draft_error = f"{type(exc).__name__}: {exc}"
        return drafts, draft_picks, picks_for, picks_at, draft_error

    def refresh_draft_state(self, league_id: str) -> dict:
        """WHO IS GONE, AND NOTHING ELSE. The owner's live-draft refresh (`#470`).

        THE OWNER RULED TWO BUTTONS, NOT ONE, on 2026-12-28, and the reason is not speed:

            "During a draft the only thing that may move is who is gone, never what anyone is
            worth. If both shift at once you cannot tell whether the board reordered because
            someone was picked or because a value changed under you."

        **A warning would not do; the separation does.** So this is not `sync_league` with
        arguments -- it is a different function that CANNOT reach valuation, because the only
        network calls it makes are `get_rosters` and `_fetch_draft_state`, and every other key
        of the snapshot is carried across from the one already on disk by object identity.

        WHAT THAT BUYS, CONCRETELY: `season_projections`, `weekly_projections`, `projections`,
        their coverage records and `players_summary` are the same objects they were, so a board
        priced before and after differs only in which players are still available. A reader who
        sees the board reorder knows a pick caused it.

        `synced_at` IS NOT MOVED, deliberately, and that is the half most likely to be
        "tidied". It dates the whole snapshot, and every freshness surface reads it; advancing
        it here would tell the owner his projections were fetched moments ago when they are as
        old as they ever were. The live refresh dates itself in `live_refreshed_at`, beside the
        picks' own `draft_picks_at`, so three different ages stay three different numbers
        (`#414`).

        Returns a report: `{"ok", "league_id", "picks", "rosters", "why"}` -- `picks` and
        `rosters` are counts, `why` names the cause when `ok` is False and is "" when it is not.
        A missing snapshot is refused BY NAME rather than quietly fetched: this route can only
        ever refresh a league the owner already chose, which is `/resync`'s posture too.
        """
        existing = self.load_latest_snapshot(league_id)
        if not existing:
            return {"ok": False, "league_id": league_id, "picks": None, "rosters": None,
                    "why": (f"{league_id} has no snapshot on disk, so there is nothing to bring "
                            f"the draft up to date ON. Add the league first -- a live refresh "
                            f"deliberately cannot fetch a league it has never seen, because "
                            f"that would be a full sync wearing this button's name")}
        try:
            rosters = self.get_rosters(league_id)
            drafts, picks, picks_for, picks_at, draft_error = self._fetch_draft_state(league_id)
        except Exception as exc:                        # noqa: BLE001
            # CARRIES ON WITH WHAT IS ON DISK AND SAYS SO (the owner's ruling, same date).
            # Nothing is written, so the snapshot a room reads is the one it was already
            # reading -- a failed refresh must not be able to leave a league worse off.
            return {"ok": False, "league_id": league_id, "picks": None, "rosters": None,
                    "why": (f"Sleeper did not answer ({type(exc).__name__}: {exc}), so nothing "
                            f"was written. The board is still showing what it was showing")}

        # THE WHOLE GUARANTEE IS THIS LOOP. Start from what is on disk, assign ONLY the
        # allowlisted keys, and a key that does not appear in `LIVE_REFRESH_KEYS` is carried
        # across untouched -- including one added to the snapshot years from now, which is why
        # the carry-over is the default and the write is the exception.
        updated = dict(existing)
        fresh = {
            "rosters": rosters,
            "drafts": drafts,
            "draft_picks": picks,
            "draft_picks_for": picks_for,
            "draft_picks_at": picks_at,
            "draft_error": draft_error,
            "live_refreshed_at": time.time(),
        }
        assert set(fresh) <= LIVE_REFRESH_KEYS, (
            f"a live refresh tried to write {sorted(set(fresh) - LIVE_REFRESH_KEYS)}, which the "
            f"allowlist does not cover")
        updated.update(fresh)
        self._write_latest_only(league_id, updated)
        return {"ok": True, "league_id": league_id,
                "picks": None if picks is None else len(picks),
                "rosters": len(rosters or []), "why": ""}

    def _write_latest_only(self, league_id: str, snapshot: dict) -> None:
        """Replace `_latest.json` and write NO timestamped sibling (`#470`).

        `_write_snapshot` writes both, and names the sibling after `synced_at`. A live refresh
        does not move `synced_at`, so calling it here would OVERWRITE the timestamped file the
        original sync left -- replacing a record of what that sync returned with something it
        did not. The history is a history of SYNCS; a refresh of who is gone is not one, and a
        file named for a moment it does not describe is worse than no file.
        """
        store_io.replace_atomically(self.cache_dir / f"{league_id}_latest.json",
                                    json.dumps(snapshot, indent=2))

    def sync_league(self, league_id: str, players_db: Optional[dict[str, dict]] = None) -> dict:
        """Pull everything for one league and cache a timestamped snapshot.

        players_db IS IGNORED, and has been in every version of this file -- an audit sweep for
        parameters accepted and never read found it, and its history shows it was never wired,
        not that a consumer was removed. It stays in the signature rather than being dropped
        unilaterally: the two callers (app.py) pass client.get_players() into it, and that call
        also warms the ~10MB players cache, so removing the parameter means deciding what
        happens to that side effect at each call site. That is a UI-side call for the owner, not
        something to change inside a valuation audit. Recorded here so nobody reads the
        signature and concludes the returned snapshot is players_db-aware. It is not: nothing
        below touches this argument."""
        league = self.get_league(league_id)
        if league is None:
            raise SleeperAPIError(f"League {league_id} not found")

        nfl_state = self.get_nfl_state() or {}
        season = nfl_state.get("season") or league.get("season")
        week = nfl_state.get("week")
        # The state endpoint reports the segment currently being played
        # (including preseason/postseason).  Hard-coding "regular" made a
        # healthy sync look like it had no projections outside that segment.
        season_type = nfl_state.get("season_type") or "regular"
        projections: dict[str, dict] = {}
        projection_attempts: list[dict] = []
        projection_request = {"season": season, "week": week, "season_type": season_type}
        if season and week is not None:
            # During preseason Sleeper's state reports the preseason game
            # number.  For a normal fantasy roster screen the useful next
            # projection is regular-season week 1, so prefer it and retain
            # the preseason request only as a fallback.
            candidates = [(str(season_type), int(week))]
            if season_type == "pre":
                candidates = [("regular", 1), ("pre", int(week))]
            seen: set[tuple[str, int]] = set()
            for candidate_type, candidate_week in candidates:
                if (candidate_type, candidate_week) in seen:
                    continue
                seen.add((candidate_type, candidate_week))
                try:
                    candidate = self.get_weekly_projections(str(season), candidate_week, candidate_type)
                except (TypeError, ValueError):
                    candidate = {}
                projection_attempts.append({
                    "season": season,
                    "week": candidate_week,
                    "season_type": candidate_type,
                    "count": len(candidate),
                })
                if candidate:
                    projections = candidate
                    projection_request = projection_attempts[-1].copy()
                    projection_request.pop("count", None)
                    break

        # Tied to the exact week projections above resolved to (not the raw nfl_state week
        # directly) -- during preseason that's the regular-season-1 fallback, and matchups
        # don't exist for a preseason week anyway (no schedule generated yet), so this keeps
        # "which week is this snapshot about" a single decision instead of two that could
        # silently disagree.
        # #180: the board needs a SEASON-shaped number scored under THIS league's rules. The
        # weekly fetch above stays exactly as it was -- matchups and the freshness stamp read
        # it -- and this adds the season sum alongside rather than replacing it, so a failure
        # here degrades to the previous behaviour instead of emptying the board.
        season_projections: dict[str, dict] = {}
        # #30. The per-week lines behind the sum, captured on the way past rather than
        # re-fetched. The board derives the streaming replacement level for K and DEF from
        # these; with them absent it computes no floor and behaves exactly as before.
        weekly_projections: dict[str, dict] = {}
        season_projection_coverage: dict = {"weeks_answered": [], "weeks_failed": [],
                                            "players": 0, "error": None}
        if season:
            try:
                # `#337`: shared across leagues. Eighteen weekly fetches used to run once
                # PER LEAGUE for a quantity that does not vary by league.
                season_projections, season_projection_coverage = self.get_season_projections_shared(
                    str(season), str(projection_request.get("season_type") or season_type),
                    weekly_out=weekly_projections)
            except Exception as exc:                    # noqa: BLE001 -- degrade, never abort
                season_projection_coverage = {
                    "weeks_answered": [], "weeks_failed": [], "players": 0,
                    "error": f"{type(exc).__name__}: {exc}"}

        matchup_week = projection_request.get("week")
        matchups = self.get_matchups(league_id, int(matchup_week)) if matchup_week is not None else []

        # `#395`: THE DRAFT, WHICH THIS SNAPSHOT HAS NEVER CARRIED. `traded_picks` is future
        # pick OWNERSHIP; the picks actually MADE in a draft were only ever fetched live by
        # `app.py`'s Draft Room. That is why the served Draft Room could not be built: every
        # GET room reads this file off disk, and `compute_draft_board`'s `picks` argument had
        # nowhere on disk to come from.
        #
        # THE PICKS CARRY THEIR OWN TIMESTAMP, and that is not decoration. `app.py:5500`
        # records what a draft board does when its picks are stale: "Opening a draft already in
        # round 4 showed round 1, with every drafted player still on the board as a candidate
        # ... Nothing said the picks had not been pulled; the board said the opposite." A stale
        # draft board is WORSE than no draft board, because it offers players who are gone. So
        # the capture records WHICH draft it pulled and WHEN, and a surface that cannot show
        # both has no business showing the board.
        #
        # DEGRADES, NEVER ABORTS, like the projection fetch above: a league with no draft, or a
        # Sleeper that will not answer, must still produce a snapshot with rosters in it.
        # `#470`: ONE HOME, TWO CALLERS. `refresh_draft_state` needs exactly this fetch and
        # nothing else, and a second copy of it would be a second chance to disagree about
        # which draft a league's picks belong to (`#126`).
        drafts, draft_picks, picks_for, picks_at, draft_error = self._fetch_draft_state(league_id)

        snapshot = {
            "synced_at": time.time(),
            # `#410`, and it closes what `#408` measured. `players_db` was IGNORED here in
            # every version of this file -- both callers pass `client.get_players()` in because
            # that call warms the ~10MB cache, and the payload was then discarded. The Import
            # Audit room (`#409`) could therefore say nothing about player fields and had to
            # print a row explaining that re-syncing would never help.
            #
            # A SUMMARY, NOT THE PAYLOAD. Keeping 6,595 player records would multiply every
            # snapshot on disk for an audit that needs counts; keeping the counts costs a few
            # hundred bytes and answers the question the room actually asks.
            "players_summary": _players_summary(players_db),
            "league": league,
            "rosters": self.get_rosters(league_id),
            "users": self.get_league_users(league_id),
            "traded_picks": self.get_traded_picks(league_id),
            "nfl_state": nfl_state,
            "projection_request": projection_request,
            "projection_attempts": projection_attempts,
            # Season totals per raw stat category, summed from every week that answered, plus
            # the coverage record that says WHICH weeks those were. A consumer must read the
            # coverage before trusting a total: 11 of 18 weeks summed is a different claim from
            # 18, and nothing downstream can recover that from the number alone.
            "season_projections": season_projections,
            "season_projection_coverage": season_projection_coverage,
            # #30. The SAME weeks that produced the sum above, kept per week. The board needs
            # both shapes and they must come from one fetch: a season sum answers "what is this
            # player worth all year", and the per-week lines answer "what is the best player on
            # the WIRE worth this week", which is the only honest replacement level for a
            # position you stream. Two fetches would be two seasons' worth of drift risk for
            # one claim (#79).
            "weekly_projections": weekly_projections,
            "projections": projections,
            "matchups": matchups,
            # `#395`. `drafts` is every draft this league has; `draft_picks` is the picks of
            # the ONE this capture chose, named by `draft_picks_for` so no surface can
            # misattribute them, and dated by `draft_picks_at` so none can show them undated.
            #
            # `None`, NOT `[]`, when nothing was pulled. An empty list is a measured claim that
            # the draft has made no picks -- which is exactly what an un-started draft looks
            # like and exactly what a failed fetch must not be mistaken for (`#187`).
            "drafts": drafts,
            "draft_picks": draft_picks,
            "draft_picks_for": picks_for,
            "draft_picks_at": picks_at,
            "draft_error": draft_error,
        }

        # MANDATE 2.1(b): DID THIS SYNC COME BACK WITH LESS THAN THE ONE IT REPLACES?
        #
        # `_write_snapshot` replaces `_latest.json` unconditionally, so an 18-week sync became a
        # 9-week one with the failure buried in a JSON field nothing read -- and the freshness
        # manifest went on reporting that sync as the freshest input on the page. Nothing was
        # DESTROYED: ten timestamped snapshots per league survive pruning, so the better one is
        # still on disk. What was missing is anything saying so, which made a recoverable loss an
        # invisible one.
        #
        # Recorded, not prevented. Refusing the overwrite would trade projection freshness for
        # ROSTER freshness -- the same sync carries the rosters, and keeping the older snapshot
        # keeps an older roster too. Which staleness a person would rather have is a product
        # decision, not one this function should make silently, so it is stated for a reader and
        # left open.
        snapshot["season_projection_regression"] = _coverage_regression(
            self.load_latest_snapshot(league_id), snapshot)
        self._write_snapshot(league_id, snapshot)
        return snapshot

    def _write_snapshot(self, league_id: str, snapshot: dict) -> None:
        # Both atomic, same reason as the players cache above: `_latest.json` is read by every
        # rerun while a sync may be rewriting it, and a torn read of it looks exactly like a
        # league that has never been synced.
        ts = int(snapshot.get("synced_at", time.time()))
        body = json.dumps(snapshot, indent=2)
        store_io.replace_atomically(self.cache_dir / f"{league_id}_{ts}.json", body)
        store_io.replace_atomically(self.cache_dir / f"{league_id}_latest.json", body)
        self._prune_old_snapshots(league_id)

    def _prune_old_snapshots(self, league_id: str, keep: int = SNAPSHOT_HISTORY_KEEP) -> None:
        """Nothing in this app actually reads a timestamped {league_id}_{ts}.json back
        (load_latest_snapshot only ever reads the _latest.json alongside it) -- every real
        sync still wrote and kept one forever, so a league synced daily for a season
        accumulates hundreds of files nothing ever opens again. Keep a bounded recent history
        (newest-timestamp-first) rather than either deleting the ability to look back entirely
        or leaving it truly unbounded."""
        pattern = f"{league_id}_*.json"
        latest_name = f"{league_id}_latest.json"
        timestamped = sorted(
            (p for p in self.cache_dir.glob(pattern) if p.name != latest_name),
            key=lambda p: p.stat().st_mtime, reverse=True,
        )
        for p in timestamped[keep:]:
            p.unlink(missing_ok=True)

    def load_latest_snapshot(self, league_id: str) -> Optional[dict]:
        path = self.cache_dir / f"{league_id}_latest.json"
        if not path.exists():
            return None
        try:
            return json.loads(path.read_text())
        except (json.JSONDecodeError, OSError):
            # Re-syncable (sync_league() rebuilds this from Sleeper's live API), so a corrupt
            # cache is just a cache miss, not an app-crashing exception -- same posture as
            # "no snapshot cached yet" a few lines up.
            return None


# -- helpers for interpreting a synced league --------------------------------

def compute_points_from_stats(stats: dict, scoring_settings: dict) -> float:
    """Apply a league's own scoring_settings to a raw per-category stat projection.

    This reproduces exactly what Sleeper's own apps do to show a "proj" points
    column: stats and scoring_settings share Sleeper's stat-category naming
    (pass_yd, rec, rush_td, ...), so the weighted sum is this league's native,
    scoring-accurate point projection for the week.
    """
    total = 0.0
    for category, weight in (scoring_settings or {}).items():
        value = (stats or {}).get(category)
        if value:
            total += float(value) * float(weight)
    return round(total, 2)


# -- regenerating a committed baseline rankings CSV from a live sync ----------
#
# data/baseline/rankings/*.csv is the offline pool DataMerger reads when there's no
# live connection. Most of those files come from a vendor PDF, which means they carry
# that vendor's OWN scoring assumptions baked into their point totals. These two
# helpers exist to write one from Sleeper instead, so a position's points come from
# THIS league's scoring_settings rather than a vendor's guess at them.
#
# That distinction is measurable, not cosmetic. Scored under one real league's kicking
# settings, the K1-vs-K12 gap is 11 points; the same 12 kickers carry a 33-point gap in
# Draft Sharks' export and 31 in CBS's. A vendor export doesn't just shift the level
# (which VOR would absorb) -- it changes the SPREAD, which is exactly what VOR reads as
# positional separation. Whichever vendor supplies a position's points is therefore
# deciding how sharply that position separates, which is a scoring-settings question
# that only the league itself can answer.
#
# Deliberately position-agnostic: `positions` is just a filter over whatever the caller
# asks for, and nothing here knows or cares which positions are "streamers." A position
# gets league-scored points because the caller asked for it, never because of what it is.

def _normalize_for_trade_value(name: str) -> str:
    """Lowercased, punctuation-free name key for matching a carried-forward trade value.

    Deliberately local and minimal rather than importing data_merger's normalize_name:
    this only has to match two spellings of the same committed baseline row ("B Aubrey"),
    and importing the merger here would invert the dependency direction between the API
    client and the thing that reads its output.
    """
    return "".join(ch for ch in name.lower() if ch.isalnum() or ch.isspace()).strip()


def build_baseline_projection_rows(
    projections: dict[str, dict],
    players_db: dict[str, dict],
    scoring_settings: dict,
    season_factor: int,
    positions: Optional[list[str]] = None,
    source_date: Optional[str] = None,
    trade_values: Optional[dict[str, float]] = None,
) -> list[dict]:
    """Score a week of Sleeper projections into baseline-rankings CSV rows.

    projections/players_db/scoring_settings come straight off SleeperClient
    (get_weekly_projections, get_players, and the league's own scoring_settings).

    season_factor is injected rather than imported so this module stays free of a
    dependency on draft_room -- callers pass draft_room.SLEEPER_WEEKLY_TO_SEASON_FACTOR,
    keeping one definition of "how a weekly projection becomes a season-equivalent"
    rather than a second copy drifting here.

    proj_3yr is left empty because Sleeper supplies no multi-year outlook, and an empty
    proj_3yr is genuinely neutral downstream -- score_row only applies time_horizon_adj
    to rows carrying a real multi-year outlook, so a blank column contributes exactly
    0.0 rather than a manufactured growth signal.

    trade_values (normalized name -> value) exists because Sleeper supplies no trade value
    either, and build_available_pool currently DROPS any player whose merged row has
    trade_value None -- so a refresh that wrote points alone would silently empty the
    refreshed position off the draft board. Callers pass the values already sitting in the
    committed pool (DataMerger.projections/trade_values) to carry that real data forward.
    Anything absent stays absent: a missing trade value is left None so the pool's own
    admission rule still decides, rather than being invented here to force a row in.

    Rows scoring <= 0 are dropped: under any real scoring settings that means the
    player has no projection at all (retired, unsigned, season-ending IR), not that
    they project to be bad, and carrying them would drag a position's replacement
    rank down onto players who will never be drafted.
    """
    wanted = {p.upper() for p in positions} if positions else None
    scored: list[tuple[float, dict]] = []
    for pid, stats in (projections or {}).items():
        meta = (players_db or {}).get(str(pid))
        if not meta:
            continue
        position = (meta.get("position") or "").upper()
        if wanted is not None and position not in wanted:
            continue
        points = compute_points_from_stats(stats, scoring_settings) * float(season_factor)
        if points <= 0:
            continue
        first = (meta.get("first_name") or "").strip()
        last = (meta.get("last_name") or "").strip()
        # "B Aubrey", matching the initial+surname convention every other committed
        # baseline CSV uses, so norm_name matching collapses onto the same key.
        name = f"{first[:1]} {last}".strip() if last else (meta.get("full_name") or "").strip()
        if not name:
            continue
        carried = (trade_values or {}).get(_normalize_for_trade_value(name))
        scored.append((points, {
            "name": name,
            "team": (meta.get("team") or "").strip(),
            "position": position,
            "projection": round(points, 1),
            "proj_3yr": "",
            "trade_value": "" if carried is None else carried,
            "source_date": source_date or time.strftime("%Y-%m-%d"),
        }))

    scored.sort(key=lambda pair: -pair[0])
    rows = []
    for index, (_points, row) in enumerate(scored, start=1):
        rows.append({**row, "rank": float(index)})
    return rows


BASELINE_RANKINGS_COLUMNS = [
    "name", "team", "position", "rank", "projection", "proj_3yr", "trade_value", "source_date",
]


def write_baseline_projection_csv(rows: list[dict], path: Path) -> Path:
    """Write build_baseline_projection_rows output to a baseline rankings CSV.

    Refuses to write an empty file: an unreachable API and a genuinely empty
    projection set are indistinguishable here, and silently truncating a committed
    baseline to a header row would delete a working offline pool on a bad network day.
    """
    if not rows:
        raise ValueError(f"refusing to write an empty baseline CSV to {path}")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=BASELINE_RANKINGS_COLUMNS)
        writer.writeheader()
        for row in rows:
            writer.writerow({column: row.get(column, "") for column in BASELINE_RANKINGS_COLUMNS})
    return path


def season_sum_is_complete(coverage: Optional[dict]) -> bool:
    """Whether a season-sum coverage record describes a WHOLE season of answers.

    MANDATE 2.1. `_sum_weeks`' own docstring says "a caller that wants to reject thin coverage
    can; one that drops the second element has made that choice visibly rather than by accident"
    -- and every caller that PRICES dropped it. `season_projection_coverage` was written by this
    module and read by no module that prices: `grep -c season_projection_coverage app.py` returned
    0, and its only consumers were in a CLI.

    Complete means every week that was REQUESTED answered, and at least one was. Relative to the
    request, deliberately: what a season is (whether week 18 counts) is a separate, open question
    about `REGULAR_SEASON_WEEKS`, and this function does not need it settled to say whether the
    fetch it is looking at finished.

    ABSENT IS NOT COMPLETE. A missing or empty record means nothing established that the sum is
    whole, and #187's rule applies to a completeness claim exactly as it does to a number."""
    if not coverage:
        return False
    if coverage.get("error"):
        return False
    answered = coverage.get("weeks_answered") or []
    requested = coverage.get("weeks_requested")
    if not answered:
        return False
    if coverage.get("weeks_failed"):
        return False
    return requested is None or len(answered) == int(requested)


def priceable_season_projections(snapshot: Optional[dict]) -> tuple[Optional[dict], Optional[str]]:
    """The season sums a board MAY price from, and the reason when it may not.

    MANDATE 2.1(a). `_derive_points_and_source` gives a season-summed total precedence over the
    vendor's complete season projection EVERYWHERE, because a league-scored season number is the
    better answer -- when it is a season. With weeks 10-18 failing it is not, and the measured
    result was 39 of the top 40 rows moving 3+ places, Jayden Daniels 31 -> 321 with
    universal_value 107.34 -> -38.42, quarterbacks clearing the startable floor falling 31/355 to
    10/355, and the top ten of a SUPERFLEX board containing no quarterbacks at all -- with
    `bpa_source`, `replacement_basis` and `absence_kind` unchanged on every row.

    REFUSE, rather than price it with a lower confidence. A partial sum understates every player
    by the weeks it is missing, and placing it in the confidence order would need a number for how
    much a truncated season is worth, which nobody has derived (`#56`). Refusing costs the
    league-scoring benefit for this sync and returns the board to exactly what it was before
    `#180` -- a defensible number -- while pricing from the truncation cannot be defended at all.

    THE REASON TRAVELS WITH THE REFUSAL, because a silent fallback is the other half of this same
    defect: the board would quietly stop being league-scored and nothing would say so. A caller
    shows the string."""
    coverage = (snapshot or {}).get("season_projection_coverage")
    projections = (snapshot or {}).get("season_projections") or None
    if projections is None:
        # A FAILED FETCH IS NOT AN ABSENT ONE (E-F5). When the season fetch fails outright the
        # sync stores `season_projections = {}` and sets `coverage.error` -- and `{} or None` is
        # None, so this early return handed the caller no refusal string and the Draft Room
        # rendered NO WARNING while the board was vendor-priced. The silent fallback to
        # vendor-only that the paragraph above calls "the other half of this same defect" was
        # reachable through the one branch that skipped the paragraph's own machinery.
        #
        # The two cases must stay separated, which is why this is not simply moved below: with
        # NOTHING EVER SYNCED there is no coverage record, nothing was attempted, and a
        # vendor-priced board is the correct and unremarkable pre-sync state -- warning there
        # would train the reader to ignore the warning that matters.
        #
        # ASK THE AUTHORITY, NOT FOR AN `error` KEY (E-F5, reopened and re-closed). The first
        # repair tested `coverage["error"]`, which `sync_league` writes only when
        # `get_season_projections` RAISES. It does not raise on the ordinary outright failure:
        # `get_weekly_projections` FAILS SOFT by its own docstring, catching `SleeperAPIError`
        # and returning `{}` per week, so an unreachable Sleeper appends every week to
        # `weeks_failed` and `_sum_weeks` builds a coverage record with NO `error` key at all.
        # Measured on this tree, driving the real `_sum_weeks` with a raising transport: 7
        # coverage keys, none of them `error`, 18 weeks failed, and the guard returned no
        # refusal -- a silently vendor-priced board, which is the exact defect E-F5 claims to
        # have closed, still reachable through the sibling branch.
        #
        # `season_sum_is_complete` is the module's one answer to "did this fetch finish" and is
        # what the priced path below already asks (`#126`). A record that exists and is not
        # complete is a failure whether or not anyone caught an exception over it.
        if coverage and not season_sum_is_complete(coverage):
            error = (coverage or {}).get("error")
            failed = (coverage or {}).get("weeks_failed") or []
            if error:
                detail = f"the projection fetch failed outright ({error})"
            elif failed:
                detail = (f"every week requested failed to answer ({len(failed)} of them)"
                          if not ((coverage or {}).get("weeks_answered") or []) else
                          f"week(s) {', '.join(str(w) for w in failed)} did not answer")
            else:
                detail = "the coverage record does not describe a whole season"
            return None, (
                f"This board is NOT scored under your league's own rules: {detail}, so there "
                f"are no season totals to price from. The board falls back to the vendor's "
                f"complete season projection. Re-sync this league to restore league scoring."
            )
        return None, None
    if season_sum_is_complete(coverage):
        return projections, None
    failed = (coverage or {}).get("weeks_failed") or []
    error = (coverage or {}).get("error")
    if error:
        detail = f"the projection fetch failed outright ({error})"
    elif failed:
        weeks = ", ".join(str(w) for w in failed)
        detail = (f"week(s) {weeks} did not answer, so the season totals are a sum of "
                  f"{len(((coverage or {}).get('weeks_answered') or []))} weeks, not a season")
    else:
        detail = "no coverage record accompanies them, so nothing establishes that they are whole"
    return None, (
        f"This board is NOT scored under your league's own rules: {detail}. A partial sum "
        f"understates every player by the weeks it is missing, so it is refused rather than "
        f"priced, and the board falls back to the vendor's complete season projection. Re-sync "
        f"this league to restore league scoring."
    )


def find_roster_for_user(rosters: list[dict], user_id: str) -> Optional[dict]:
    for roster in rosters:
        if roster.get("owner_id") == user_id:
            return roster
    return None


def roster_owner_names(rosters: list[dict], users: list[dict]) -> dict:
    """roster_id -> the manager's own name, for every roster whose owner this snapshot names.

    `#389`. The third member of the who-is-who family, beside `find_roster_for_user` and
    `find_opponent_roster_id`, and extracted because the resolution had grown THREE copies
    (`#126`): `app.roster_owner_names` built the whole map, `live_source.from_snapshot`
    resolved mine inline, and `live_source.opponent_from` resolved the opponent inline. Three
    answers to one question is how two of them drift.

    NAMES ONLY -- A ROSTER WITH NO NAMED OWNER IS SIMPLY ABSENT FROM THIS MAP, never filled
    with `Roster 7`. The fill is a presentation decision and it already has a home in
    `league_standings.team_standings`, which documents its own: `owner_names.get(roster_id,
    f"Roster {roster_id}")`. Putting a second fill here would make that one dead code and
    would hand `live_source` a fabricated name where its absence contract (`#187`) needs a
    real absence it can report.

    `display_name` THEN `metadata.team_name`, which is the order Sleeper's own interface
    prefers them in, and both are names a human typed -- neither is derived. `app`'s copy
    already read both; the two `live_source` copies read only `display_name`, so a manager who
    set a custom team name and no display name rendered as an absence on the dashboard and as
    his real name in the Streamlit league view. Same snapshot, two answers.
    """
    by_user = {}
    for u in users or []:
        name = u.get("display_name") or (u.get("metadata") or {}).get("team_name")
        if name:
            by_user[str(u.get("user_id"))] = name
    out = {}
    for r in rosters or []:
        name = by_user.get(str(r.get("owner_id")))
        if name:
            out[r.get("roster_id")] = name
    return out


def find_opponent_roster_id(matchups: list[dict], my_roster_id: int) -> Optional[int]:
    """Given one week's raw get_matchups() list, the roster_id playing my_roster_id this week,
    or None if unresolved -- a bye week, an unpaired roster, or an empty/not-yet-generated
    schedule (preseason most commonly). Never guesses: if more than one other roster somehow
    shares my_roster_id's matchup_id (a malformed or unusual payload), this returns None rather
    than picking one, the same fail-soft-not-fabricate posture as the rest of this client."""
    my_entry = next((m for m in matchups if m.get("roster_id") == my_roster_id), None)
    if my_entry is None or my_entry.get("matchup_id") is None:
        return None
    opponents = [
        m.get("roster_id") for m in matchups
        if m.get("roster_id") != my_roster_id and m.get("matchup_id") == my_entry["matchup_id"]
    ]
    return opponents[0] if len(opponents) == 1 else None


def league_format_summary(league: dict) -> dict:
    """Human-readable summary of scoring/roster settings shown in the header bar."""
    settings = league.get("settings", {}) or {}
    scoring_settings = league.get("scoring_settings", {}) or {}
    roster_positions = league.get("roster_positions", []) or []

    is_superflex = roster_positions.count("SUPER_FLEX") > 0 or roster_positions.count("QB") > 1
    is_ppr = scoring_settings.get("rec", 0) >= 1
    is_half_ppr = scoring_settings.get("rec", 0) == 0.5
    ppr_label = "Full PPR" if is_ppr else ("Half PPR" if is_half_ppr else "Standard")
    # Sleeper's own key for a per-reception bonus specific to TEs -- a league scoring TE
    # receptions any higher than its general "rec" setting is exactly what "TE premium" means
    # (Draft Sharks' own TE-premium exports are built around this same idea -- see
    # data_merger._detect_rankings_format's docstring for how that maps onto which Dynasty
    # Rankings file this app prefers for a league configured this way).
    is_te_premium = scoring_settings.get("bonus_rec_te", 0) > 0

    return {
        "name": league.get("name", "Unnamed League"),
        "season": league.get("season"),
        "type": "Dynasty" if settings.get("type") == 2 else ("Keeper" if settings.get("type") == 1 else "Redraft"),
        "teams": settings.get("num_teams", len(league.get("roster_positions", []) and [])) or league.get("total_rosters"),
        "superflex": is_superflex,
        "scoring": ppr_label,
        "te_premium": is_te_premium,
        "taxi_slots": settings.get("taxi_slots", 0),
        "roster_positions": roster_positions,
    }
