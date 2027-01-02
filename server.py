"""`#357`: milestone 1 -- the local server, on 127.0.0.1 only.

IT WRITES. The line above said "the read-only server" until `#392`, three paragraphs over a
body that `#387` had already corrected to say the opposite. See `WRITES` for which routes.

OWNER'S RULINGS THIS IMPLEMENTS (2026-11-08/09), recorded at `#354`:

  * 127.0.0.1 ONLY. No TLS, no exposure. Authentication is its own milestone, and the passphrase
    gate is decorative without HTTPS; binding to loopback makes the patience structural instead
    of disciplinary -- there is no exposed endpoint to get impatient about.
  * SERVER-RENDERED HTML, not a JSON API. `front_claims.compose` already decides which claims
    matter, in what order, with which figures. A JSON API would force a second implementation of
    that in JavaScript, which is `#126` (one home) and `#336b` (a renderer inventing a quantity)
    by construction. There is no performance argument on the other side: composition is 0.00ms
    median, 0.04ms worst.
  * ONE PROCESS. Not for speed. `app.py` persists state to local files with no locking and no
    notion of who is asking, so a second process does not add a worker -- it adds a SECOND WRITER
    to unsynchronised files. One process is an architectural constraint that currently protects
    data integrity.

THIS SERVER WRITES. The sentence here used to say the opposite -- "THIS SERVER WRITES NOTHING.
Every handler reads. That is what makes it safe to run beside `app.py`, which remains the only
writer ... `test_server.py` holds that property directly rather than trusting this paragraph."
Every clause of that was false, and it is restated rather than deleted because it licensed a
practice (`#387`; diagnosed at `#373`).

THE POST ROUTES, and what each one writes. **This paragraph carries no count on purpose**
(`#412`): it said "FOUR POST ROUTES" and two more arrived the same day a fifth room did, which
is how a number in prose goes stale while `WRITES` -- the one home -- stays right. Count it
from `WRITES` or from `writes_html`, never from here.

    /discover          ->  live_source.save_identity   who you are
    /archive           ->  live_source.save_archived   which leagues are hidden from the list
    /add               ->  sleeper_client.sync_league  data/sleeper_snapshots/<id>_latest.json
    /resync            ->  sleeper_client.sync_league  the SAME file `app.py` writes
    /upload            ->  upload_routing.apply        a provider file into its pool, or held
    /external-source   ->  data_merger.replace_external_export   one source's tracked export
    /routing           ->  bot_config.set_role_provider          which provider answers one chair
    /team-plan         ->  league_format.set_team_plan           what you are trying to do in
                                                                 one league -- the one input
                                                                 the engine cannot infer, and
                                                                 it picks the board's mode
    /format            ->  league_format.set_format_override     Best Ball / Chopped, which
                                                                 decides whether a room has an
                                                                 opponent or a lineup to choose
    /claim-standing    ->  claim_standing.accept       which claims the owner has ACCEPTED --
                                                       the only row here that is their opinion
                                                       rather than their data (`#447`)
    /refresh-draft     ->  sleeper_client.refresh_draft_state   WHO IS GONE, and nothing else:
                                                       rosters and draft picks, with every
                                                       valuation key carried across from the
                                                       snapshot it replaces (`#470`)

FOUR ROUTES REACH SLEEPER -- `/add`, `/resync`, `/discover` AND `/refresh-draft` -- and
`REACHES_SLEEPER` is the one home for which (`#419`). Every other route touches local files
only.

`#470` MADE IT FOUR, and the count in this sentence is exactly the thing `#412` warned about
one paragraph up: it said THREE for as long as there were three, and a word is not a
derivation. It is kept as prose because a guard DOES hold it to `REACHES_SLEEPER` -- the count
and the names both -- so this line cannot go stale silently the way the route table above it
once did. Ask the frozenset; this sentence is here to be checked, not trusted.

`#419` CORRECTED THIS SENTENCE. It said "ONLY `/add` AND `/resync` REACH SLEEPER", which was
false: `/discover` makes TWO Sleeper calls, `get_user` then `get_user_leagues`. `#418` rewrote
this very line hours earlier -- replacing a stale count, "The other four", with a derivation --
and in doing so made a FALSE claim more emphatic while fixing a true defect beside it. Deriving
the count did not help, because the error was in the NAMES. That is why the set is a constant a
test derives from the handlers now, rather than a sentence.

Two corrections here, both found by the suite after `#416` added `/routing` and neither caught
by a gate. This list omitted `/routing` -- which two tests in `test_live_source` do enforce --
and the line above it said "The other four", a COUNT, four lines under the paragraph that says
it carries no count on purpose. It is now a derivation. `/external-source` also said
"(a direct write)", which `#412` had already made false when it moved every filesystem call out
of every handler; the producer is named instead.

So the ONE PROCESS ruling three paragraphs above is not a note about performance: **this server
is the second writer it warns about**, whenever `app.py` is running too.

THE SEVERITY IS MEASURED, NOT ASSUMED, and it is smaller than that sounds. Every write goes
through `store_io.replace_atomically` -- a sibling temp file then `os.replace` -- so no reader
ever sees a prefix and there is NO TORN FILE. The failure mode is a LOST SYNC: sync the same
league in both processes and one silently replaces the other's snapshot. `_write_snapshot` also
keeps ten timestamped snapshots per league, so a lost sync is recoverable rather than
destructive.

Inside this process, `_sync_ids` refuses rather than queues while a sync is running, which is
why two of ITS routes cannot collide. That guard cannot see `app.py`, and nothing here can.

`test_server.py` does not exist and never did. What holds these properties is
`test_live_source.py`, which imports this module and asserts its routes, its room partition and
its refusals directly.

WHY THE STATUS SURFACE IS NOT A NICE-TO-HAVE. I cannot verify this against the owner's league --
`data/sleeper_snapshots/` holds nothing but a `.gitkeep`, and the committed league captures carry
settings with no rosters. So the page itself has to be the instrument, and the thing it must do
that no fixture ever needed is distinguish a STRUCTURAL absence from a FAILED READ. `#187` protects
a reader from an invented number and gives them none at all from a field that should have arrived:
a wrong Sleeper key renders as a tidy labelled em dash, indistinguishable from the contract working.
`live_source` draws that distinction; `/status` is where it is readable.

WARM-UP IS DONE ONCE AND HELD. The players universe (6,594 rows from the committed capture) and
the `DataMerger` cost ~0.9s to build and are then reused for every request -- which is the whole
reason one persistent process beats a per-request script, and the reason `compose` can be free.

Run it:  python3 server.py            (127.0.0.1:8765)
"""
from __future__ import annotations

import html
import importlib.util
import sys
import os
import secrets
import json
import pathlib
import re
import threading
import time

from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.gzip import GZipMiddleware
from starlette.responses import (HTMLResponse, PlainTextResponse, RedirectResponse,
                                 Response)
from starlette.routing import Route

import attachments
import bot_config
import claim_standing
import data_merger as dm
import front_claims as fc
import decision_log
import league_format
import league_prefs
import live_source as ls
import pick_synthesis
import page_assets as pa
import upload_batches
import upload_routing as ur

ROOT = pathlib.Path(__file__).resolve().parent
R7 = ROOT / "ui_explore" / "round7"
#: LOOPBACK BY DEFAULT, by the owner's ruling (`#354`): milestone 1 is not exposed, and binding
#: to 127.0.0.1 makes that structural rather than disciplinary -- there is no public listener to
#: get impatient about.
#:
#: THE OVERRIDE EXISTS FOR ONE REAL CASE, and it is not "make it public". cloudflared connects
#: to the origin over the loopback of ITS OWN network namespace. If the tunnel daemon and this
#: server are not in the same namespace -- cloudflared on Windows with the app in WSL, or either
#: one in Docker -- then `127.0.0.1:8765` from cloudflared's side is a DIFFERENT loopback with
#: nothing on it, and the tunnel returns 502 while the app is running perfectly. The fix is to
#: bind an address the daemon can actually reach and point the route there.
#:
#: Anything other than 127.0.0.1 is a listener something else can reach, so it is opt-in,
#: per-run, and announced on startup rather than silent.
HOST = os.environ.get("GOLDWYRM_HOST", "127.0.0.1")
PORT = int(os.environ.get("GOLDWYRM_PORT", "8765"))


def _load(name: str, path: pathlib.Path):
    """By PATH, not by name.

    `build_dashboard.py` and `build_landing.py` each exist in BOTH round5 and round7, and under
    any import that puts round5's directory on the path first, `import build_dashboard` resolves
    to the wrong one. That cost ten suite errors once already (`409b8a9`); the fix is to never
    let the name decide.

    IDEMPOTENT, and that is `#364`'s other half. `main()` hands uvicorn the import string, so
    this module is executed TWICE in one process -- once as `__main__`, once as `server` -- and
    an unguarded loader therefore built two module objects per builder. Measured: 0.712s of
    duplicated work, and, worse, two live copies of one builder (`#126`). Registering under the
    requested name and returning an existing registration makes the second execution a lookup.

    The name is still never allowed to RESOLVE the file -- `spec_from_file_location` takes the
    path, as above. The name is only the cache key, and it is this module's own invention
    (`r7_dashboard_server`), so it cannot collide with a real importable module.
    """
    cached = sys.modules.get(name)
    if cached is not None and getattr(cached, "__file__", None) == str(path):
        return cached
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    try:
        spec.loader.exec_module(mod)
    except BaseException:
        sys.modules.pop(name, None)   # a half-executed module must not be served as complete
        raise
    return mod


DASH = _load("r7_dashboard_server", R7 / "build_dashboard.py")
LAND = _load("r7_landing_server", R7 / "build_landing.py")
ROOM = _load("r7_roster_server", R7 / "build_roster.py")
MUP = _load("r7_matchup_server", R7 / "build_matchup.py")
LGU = _load("r7_league_server", R7 / "build_league.py")
DRF = _load("r7_draft_server", R7 / "build_draft.py")
AUD = _load("r7_audit_server", R7 / "build_audit.py")
DEC = _load("r7_decisions_server", R7 / "build_decisions.py")
HST = _load("r7_history_server", R7 / "build_history.py")
TRD = _load("r7_trade_server", R7 / "build_trade.py")


#: WHAT THIS SERVER WRITES -- the ONE HOME (`#126`), and `#392` is why it exists.
#:
#: The claim "this server is read-only" had SEVEN homes: this module's docstring title and its
#: body, the Engine docstring below, the `/debug` heading and its paragraph, the no-snapshot
#: 404, the `/status` row, and the startup banner. `#387` corrected ONE of them -- the
#: docstring body, which is the one a developer reads -- and every surface the OWNER reads went
#: on saying the opposite for four more days. That is `#388`'s bias exactly, one item earlier
#: than `#388` named it.
#:
#: Each value is `(what the write goes through, what it changes)`. The surfaces render FROM
#: this; none of them states a count or a verdict of its own, and a test pins that the keys are
#: exactly this module's POST routes, so a route added without an entry fails the build rather
#: than leaving six sentences stale.
WRITES = {
    "/discover": ("live_source.save_identity", "who you are"),
    "/archive": ("live_source.save_archived", "which leagues are hidden from the list"),
    #: `#419`: these two said "data/sleeper_snapshots/<id>_latest.json" and "the same file
    #: app.py writes" -- SINGULAR, and understated. `_write_snapshot` replaces `_latest.json`
    #: AND writes a timestamped sibling, which is the very thing the paragraph below cites as
    #: what makes a lost sync recoverable; and `sync_league` reaches
    #: `get_season_projections_shared`, which caches to disk across every league. So a sync
    #: touches at least three paths and the owner's surfaces named one.
    "/add": ("sleeper_client.sync_league",
             "two files in data/sleeper_snapshots/ (<id>_latest.json and a timestamped sibling) "
             "plus the shared season-projections cache"),
    "/resync": ("sleeper_client.sync_league", "the same paths `/add` writes, and the same ones "
                                              "`app.py` writes"),
    #: `#470`: THE ONE ROUTE THAT WRITES A SNAPSHOT WITHOUT RE-PRICING IT. It replaces
    #: `_latest.json` and writes NO timestamped sibling, because it does not move `synced_at`
    #: and a file named for a moment it does not describe is worse than no file. Every key
    #: outside `sleeper_client.LIVE_REFRESH_KEYS` is carried across untouched.
    "/refresh-draft": ("sleeper_client.refresh_draft_state",
                       "one league's data/sleeper_snapshots/<id>_latest.json -- rosters and "
                       "draft picks only, with every valuation key carried over from the file "
                       "it replaces"),
    #: `#419`: this said "a provider file into data/projections/<pool>", which is wrong twice.
    #: THREE of `upload_routing`'s five destinations have no pool at all -- REFERENCE, HELD and
    #: NEEDS_LEAGUE -- and a HELD file is deliberately left in staging, which is the outcome
    #: `CLAUDE.md` singles out as the one that must not be guessed at. The route also records an
    #: upload batch through `upload_batches.record`, a second write this never mentioned. Found
    #: by OBSERVING the filesystem around each route rather than reading the code.
    "/upload": ("upload_routing.apply",
                "a provider file into data/projections/<pool> when its content names one, else "
                "left in staging; plus a batch record in data/projections/_uploads.json"),
    #: `#418`: this said `data_merger.external_upload_targets`, which NAMES the destination file
    #: and writes nothing. The column is "what the write goes through" (see above), and the write
    #: goes through `replace_external_export` -- which consults `external_upload_targets` for the
    #: filename and then calls `store_io.replace_bytes_atomically`. Every surface renders FROM
    #: this map, so `/debug` and `/status` both told the owner that this route writes through a
    #: lookup. Found by mutating the docstring guard, which SURVIVED: see `#418`.
    "/external-source": ("data_merger.replace_external_export",
                         "one source's tracked export under data/baseline/external"),
    #: `#442`. The only write here that changes what a room CONCLUDES rather than what it is
    #: built from -- a Chopped league stops having an opponent, a Best Ball league stops
    #: pricing a lineup decision. Named as the file because that is what the owner can back up.
    #: `#450` ADDED A SECOND AXIS TO THIS ROUTE. Both land in the same file and both change
    #: what a room CONCLUDES, which is what this row has always been about.
    "/format": ("league_format.set_format_override",
                "the Best Ball / Chopped label AND which slots are pick placeholders, in "
                # THE PATH IS ITS OWN LITERAL, for the reason `#448` recorded three items ago
                # and this line promptly forgot: the runtime-store scanner reads any string
                # that BEGINS with `data/` as a path, so a path followed by prose in one
                # literal becomes a path nobody can check the .gitignore against.
                "data/league_formats.json"
                " -- between them they decide whether the rooms believe this league has an "
                "opponent, a lineup to choose, and a kicker to draft"),
    "/routing": ("bot_config.set_role_provider", "which provider answers for one chair"),
    #: `#492`. THE SECOND ROW HERE THAT IS THE OWNER'S OPINION, and the note below this one
    #: said "the ONLY row" until this arrived. Sleeper cannot report whether a manager is
    #: contending or rebuilding, no provider sells it, and no roster derives it -- so it is
    #: asked. It shares `data/league_formats.json` with `/format` rather than opening a second
    #: store for facts about one league, which is `#446`'s lesson.
    "/team-plan": ("league_format.set_team_plan",
                   "what you are trying to do in one league, in "
                   "data/league_formats.json"
                   " -- the one input the engine cannot infer, and it decides which of "
                   "draft_room's three board modes the Draft Room prices in"),
    #: `#447`. THE FIRST WRITE HERE THAT IS THE OWNER'S OPINION rather than their data. Every
    #: row above it records something measured or fetched; this records that the owner looked
    #: at a claim and chose to live with it. It changes what the pages ASK for, never what they
    #: report -- an accepted claim keeps its card, its figure and its basis note.
    #:
    #: THIS SAID "THE ONLY WRITE" UNTIL `#492`, which added a second (`/team-plan`) and had to
    #: correct the line by hand, because nothing derives "how many rows here are opinions". It
    #: is a count in prose, which is the shape this repo keeps finding stale -- the difference
    #: is that this one is a count of TWO, so it is written as an ordering instead.
    "/claim-standing": ("claim_standing.accept",
                        "which claims the owner has accepted, in "
                        # THE PATH IS ITS OWN LITERAL on purpose: the runtime-store scanner in
                        # `test_live_source` reads any string that BEGINS with `data/` as a
                        # path, so a path followed by prose in one literal becomes a path
                        # nobody can check the .gitignore against. Alone, it is checked.
                        "data/claim_standing.json"
                        " -- it stops them asking, and does not hide them or mark them "
                        "resolved"),
}

#: WHICH POST ROUTES REACH SLEEPER -- the one home (`#419`), for the same reason `WRITES` is one.
#:
#: A sentence in the docstring above carried this and was WRONG: it named two routes where there
#: are three. `/discover` resolves a username through `get_user` and then lists that account's
#: leagues through `get_user_leagues`, so it is network-bound exactly as `/add` and `/resync`
#: are -- it just does not import anything, which is the distinction the old sentence was
#: reaching for and conflated with not calling out at all.
#:
#: `test_live_source` DERIVES this set from the handlers' own call graphs and fails if it drifts,
#: so adding a route that touches `sleeper_client` cannot leave this list behind. It matters
#: beyond prose: these are the routes that can hang, time out or 502 on someone else's outage,
#: and the ones a test must not exercise for real (`LeagueManagementIsAControlNotASetupStep`
#: exists to stay on the near side of exactly that line).
REACHES_SLEEPER = frozenset({"/add", "/discover", "/resync", "/refresh-draft"})


def how_to_add_html(what: str = "a league") -> str:
    """HOW THE OWNER GETS A SNAPSHOT -- the one home for that sentence (`#126`).

    `#392` found this claim stated independently on the no-snapshot 404, the `/debug`
    empty-state and the `/status` snapshot row, and TWO of the three sent the owner to
    `app.py` for something `/add` on this very server does. A sentence repeated in three
    places is a sentence that will be right in two of them.

    Both programs really do write that file, so naming `app.py` is honest; naming it ALONE,
    from a page that carries the form, is the defect.
    """
    return (f'Add {html.escape(what)} from <a href="/">the home page</a> here, or sync in '
            f"<code>app.py</code> &mdash; both write the same file.")


def writes_html() -> str:
    """The sentence every surface uses, built from `WRITES`. Renders no count of its own."""
    routes = ", ".join(f"<code>{html.escape(r)}</code>" for r in sorted(WRITES))
    return (f"<b>This server writes.</b> {len(WRITES)} POST routes change files on disk "
            f"({routes}), so it is a SECOND WRITER whenever <code>app.py</code> is running "
            f"too. Every write is atomic, so there is no torn file; the risk is a lost sync.")


class Engine:
    """The warm, shared, READ-ONLY engine state.

    The lock is held for the WARM-UP only, so two concurrent first requests cannot each pay the
    0.9s and race to install a half-built universe. The ENGINE's own data -- the universe, the
    byes, the capture provenance -- does not mutate after warm-up, so readers never contend.

    `busy` is the single-flight guard that stops a second sync starting, and it is what the
    status surface's "active operation" reports. **THAT SYNC ARRIVED.** This docstring used to
    end "The field exists now so the discipline is in place before the first writer is", which
    was true when written and became false the day `/add` landed -- the seventh home of the
    claim `#392` collapsed. `WRITES` above names the four routes that write.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.started_at = time.time()
        self.players_db: dict | None = None
        #: The capture's OWN provenance, which `build_players_db_from_capture` returns and this
        #: threw away -- so Provenance rendered "Players captured --" for a date the server was
        #: holding in a local variable at the time (`#368`).
        self.players_prov: dict | None = None
        self.byes: dict | None = None
        self.merger = None
        #: `set_league_format` MUTATES the merger -- it selects a different rankings export, and
        #: that is how `rec` and `bonus_rec_te` reach a price at all (they do NOT propagate
        #: through scoring_settings). So pricing is not thread-safe on a shared merger, and ONE
        #: PROCESS DOES NOT MEAN SERIALISED WRITES once threads are involved. Every priced read
        #: takes this lock. Readers of already-rendered pages never touch it.
        self._price_lock = threading.Lock()
        self.warm_seconds: float | None = None
        self.warm_error: str | None = None
        self.busy: str | None = None
        self.last_result: str | None = None
        #: `#392`. COUNTED, NOT ASSERTED. `/status` carried the row
        #: `("writes performed", '<span class="ok">0 -- this server is read-only</span>')` --
        #: a hard-coded 0, in the GREEN "ok" class, under a label that promises a measurement,
        #: on the page whose whole job is to report what this process is doing. `#187` forbids
        #: exactly that shape. A row labelled "writes performed" either measures writes or does
        #: not exist, so it measures them now. A real 0 on a fresh boot is an honest 0.
        self._write_lock = threading.Lock()
        self.writes = 0
        self.last_write: str | None = None

    def record_write(self, what: str) -> None:
        """One completed write. Called where the write LANDS, never where it is attempted."""
        with self._write_lock:
            self.writes += 1
            self.last_write = what

    @property
    def warm(self) -> bool:
        return self.players_db is not None

    def ensure_warm(self) -> None:
        if self.warm or self.warm_error:
            return
        with self._lock:
            if self.warm or self.warm_error:
                return
            t0 = time.perf_counter()
            try:
                import data_merger as dm
                import run_draft_battery as rdb
                # NEVER build_players_db: that is a 764-row VENDOR RECONSTRUCTION in a
                # different id space with no eligibility, and only 373 ids collide with the
                # real universe -- coincidentally (`#201`). A live roster's Sleeper ids
                # resolve against the real universe and nothing else.
                #
                # `#464`: LIVE FIRST, CAPTURE AS A STATED FALLBACK. The capture is a dated
                # file and the gap is not small -- measured 2026-12-28, live carries 9,887
                # players through this same filter against the capture's 6,594. Nick Bosa,
                # Myles Garrett and Kwity Paye were absent outright, and defenders took it
                # worst, which is most of what read as `#450`'s "IDP pricing gap".
                #
                # THE FALLBACK IS LOUD, by `#201`'s own rule and `#187`'s. `get_players`
                # caches for a day, so this is not a per-start fetch; when it cannot answer,
                # the provenance carries WHY and every surface that states the player age
                # states that too, rather than quietly serving September.
                try:
                    import sleeper_client
                    self.players_db, self.players_prov = rdb.build_players_db_from_live(
                        sleeper_client.SleeperClient().get_players())
                except Exception as live_exc:
                    self.players_db, self.players_prov = rdb.build_players_db_from_capture()
                    self.players_prov["fallback_reason"] = (
                        f"Sleeper's player list could not be read "
                        f"({type(live_exc).__name__}: {live_exc}), so this is the committed "
                        f"capture instead -- players signed since then are missing entirely")
                self.merger = dm.DataMerger()
                self.byes = self.merger.bye_week_by_team()
                self.warm_seconds = time.perf_counter() - t0
                self.last_result = f"warm-up ok ({len(self.players_db)} players)"
            except Exception as exc:  # reported, never swallowed
                self.warm_error = f"{type(exc).__name__}: {exc}"
                self.last_result = f"warm-up FAILED -- {self.warm_error}"


ENGINE = Engine()

# `#446`. THE RETIRED ARCHIVE FILE IS FOLDED IN ONCE, HERE, before any request is served.
# An owner upgrading from the build where this server kept its own `data/archived_leagues.json`
# has those ids nowhere else; absorbing at startup means `app.py` and this server agree about
# hidden leagues from the first page either of them renders, rather than only after the next
# write. Silent and idempotent when there is nothing to absorb.
if ls.absorb_retired_archive():
    ENGINE.record_write("startup -- the retired archive file was folded into league preferences")


def _shell(title: str, body: str) -> str:
    """The status surface's own chrome. Deliberately plain: this is an instrument, not a page."""
    return (
        "<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
        f"<title>{html.escape(title)}</title><style>"
        ":root{--bg:#0b0d10;--fg:#e8eaed;--dim:#9aa3ad;--bad:#ff6b6b;--ok:#4ec9a0;"
        "--warn:#e0b050;--line:#232a32}"
        "@media(prefers-color-scheme:light){:root:not([data-theme=\"dark\"])"
        "{--bg:#fbfbfc;--fg:#15181c;--dim:#5b646e;--line:#dfe3e8}}"
        "body{margin:0;background:var(--bg);color:var(--fg);padding:28px 16px;"
        "font:400 15px/1.55 ui-monospace,SFMono-Regular,Menlo,monospace}"
        # A 16px GUTTER AND BREAKABLE CELLS. Measured: /status scrolled sideways 120px at
        # 390px wide, because its wire-check table carries long unbroken values (paths,
        # ids) and a table at width:100% still overflows when one cell cannot wrap.
        # `anywhere` rather than `break-word`: these are machine strings with no spaces
        # to break at, which is the whole case.
        "main{max-width:860px;margin:0 auto;padding:0 16px}"
        "h1{font-size:1.15rem;margin:0 0 4px}"
        "h2{font-size:.82rem;letter-spacing:.09em;text-transform:uppercase;color:var(--dim);"
        "margin:26px 0 8px;font-weight:600}"
        "table{border-collapse:collapse;width:100%;font-size:.86rem}"
        "td,th{text-align:left;padding:5px 10px 5px 0;border-bottom:1px solid var(--line);"
        "vertical-align:top;overflow-wrap:anywhere}th{color:var(--dim);font-weight:600}"
        ".bad{color:var(--bad);font-weight:700}.ok{color:var(--ok)}.warn{color:var(--warn)}"
        ".dim{color:var(--dim)}a{color:inherit}code{color:var(--dim)}"
        "</style></head><body><main>" + body + "</main></body></html>")


def _rows(pairs) -> str:
    return "".join(f"<tr><th>{html.escape(str(k))}</th><td>{v}</td></tr>" for k, v in pairs)


#: Per-process, regenerated on every restart. Cloudflare Access authenticates WHO is asking; it
#: says nothing about WHICH PAGE submitted the form, so a cross-site POST from a page the viewer
#: happens to have open would otherwise reach a route that writes. One token, compared on every
#: POST, is the cheapest thing that is not nothing.
CSRF = secrets.token_urlsafe(32)
_FORM_OPEN = re.compile(r'(<form\b[^>]*method="post"[^>]*>)', re.I)


def _with_csrf(page: str) -> str:
    """Inject the token into every POST form the builder emitted.

    Done HERE rather than in the builder on purpose: the token is a property of this process,
    and a builder that knew about it would be emitting a server's secret into a committed,
    standalone artifact.
    """
    return _FORM_OPEN.sub(
        lambda m: m.group(1) + f'<input type="hidden" name="csrf" value="{CSRF}">', page)


async def _csrf_ok(request) -> tuple[bool, dict]:
    form = await request.form()
    return secrets.compare_digest(str(form.get("csrf") or ""), CSRF), form


def _notice(title: str, body: str, status: int = 200) -> HTMLResponse:
    return HTMLResponse(_shell(title, body), status_code=status)


def _where(request) -> str:
    """Where this page is ACTUALLY being reached, from the request rather than a constant.

    The first version hardcoded "localhost" in the heading -- and then the page was served at a
    real domain through a tunnel and went on saying localhost. A page asserting something about
    itself that stopped being true is the defect this whole project exists to avoid, and I put
    one in the title bar. The `Host` header is the fact; `HOST` is only what we asked to bind.
    """
    host = (request.headers.get("host") or f"{HOST}:{PORT}").split(":")[0]
    if host in ("127.0.0.1", "localhost", "::1"):
        return "localhost"
    return f"{host} &mdash; PUBLICLY REACHABLE"


def _as_of_phrases(pairs):
    """`{league_id: html}` -- when each league was last synced, or why that is not known.

    `#448`. `live_chrome` already walked these same timestamps to take a max and threw the
    individual values away, so a league synced four days ago rendered identically to one
    synced a minute ago, under a header reporting the fresher of the two.

    MEASURED AT REQUEST TIME, never written into the fixture. `#414` and `make_draft_fixture`
    are the same trap from two directions: an age frozen into a built file rendered
    "pulled 535339m ago" on picks ninety seconds old. The committed landing page passes no
    `as_of` at all and its rows simply carry none, which is correct -- a standalone example
    page has no clock to be stale against.
    """
    out = {}
    for lid, fx in pairs:
        stamp = (fx.get("_provenance") or {}).get("synced_at")
        phrase = ls.age_phrase(ls.age_seconds(stamp)) if stamp else None
        # BOTH BRANCHES CARRY THE LABEL. `absent()` is an em dash whose reason lives in a
        # `title`, which is right beside a named field and wrong on its own: rendered bare it
        # was a dash alone on a line under a sentence about resyncing, saying neither what was
        # missing nor why without a hover. `#409` is the same defect -- an empty-state page
        # that rendered its entire reason as an em dash -- and it was found the same way.
        out[lid] = "Last synced " + (
            f'{html.escape(phrase)}.' if phrase else
            LAND.absent("this snapshot carries no sync time, so its age cannot be measured"))
    return out


def _priced(league_id):
    """ONE league's fixture off its snapshot, or None if the cache cannot be read. Read-only.

    `#447` extracted this from `_snapshot_pairs` rather than writing the sequence a second
    time (`#126`). `/claim-standing` needs exactly one league priced -- it has a league id from
    a form, not a path param, so `_fx_for_league` (which reads `request.path_params`) does not
    reach -- and the lock is not optional here either: `from_snapshot` calls
    `set_league_format`, which mutates the merger every other route shares.
    """
    try:
        snap = json.loads(ls.snapshot_path(league_id).read_text())
    except (json.JSONDecodeError, OSError):
        return None           # a corrupt cache is a cache miss; /status reports it
    with ENGINE._price_lock:
        fx, _report = ls.from_snapshot(snap, ENGINE.players_db, ENGINE.byes,
                                       capture_prov=ENGINE.players_prov,
                                       owner_id=ls.load_identity().get("user_id"),
                                       merger=ENGINE.merger)
    return fx


def _eligible_slots(league_id) -> list:
    """Which of THIS league's slots could stand in for rookie picks. Read-only.

    Reads the snapshot's own `roster_positions` and hands them to the one home for the
    question. NOT `_priced`, which builds a whole fixture: this route needs one list and
    pricing a board to get it would cost seconds on a form POST. An unreadable snapshot
    returns an EMPTY list, which the caller reports as "this league lists none" rather than
    treating as permission -- a cache miss must not widen what a write accepts.
    """
    try:
        snap = json.loads(ls.snapshot_path(league_id).read_text())
    except (json.JSONDecodeError, OSError):
        return []
    league = (snap or {}).get("league") or {}
    return league_format.eligible_placeholder_slots(league.get("roster_positions") or [])


def _snapshot_pairs():
    """`(league_id, fixture)` for every snapshot on disk, priced. Read-only."""
    pairs = []
    for league_id in ls.available_snapshots():
        fx = _priced(league_id)
        if fx is not None:
            pairs.append((league_id, fx))
    return pairs


async def landing(request):
    """THE FRONT DOOR. The real landing page, not a file listing.

    What was here before was a developer index -- a list of fixtures and diagnostics -- and
    pointing a domain at it meant the product's first screen was a debug view. `build_unsynced`
    is the page the design has always called "THE FIRST SCREEN, and the one a new user actually
    meets", and it carries the connect rail. The fixture index moved to `/debug`, which is where
    a fixture index belongs.
    """
    ENGINE.ensure_warm()
    pairs = _snapshot_pairs() if ENGINE.warm else []
    if pairs:
        # DERIVED CHROME, never the fixture's. The first version passed `landing_fixture.json`
        # here alongside live rows, so the page reported another user's name, a hardcoded sync
        # age and an API key the owner does not have (`#363`).
        # `link=LAND.seat_route` is `#365`: each league row opens THAT league's dashboard.
        # Without it the rows carry the committed page's fragment hrefs, which resolve to
        # nothing -- measured: 0 of 18 fragment links on that page hit an id that exists.
        # `#447`: THE OWNER'S STANDINGS, PER LEAGUE. A claim they have accepted stops ranking
        # the row it is on, so the queue reorders itself as calls are cleared -- which is the
        # ruling: "the order of tasks that it presents to you as needing your attention needs
        # to update in real-time as you clear them".
        page = LAND.build(ls.live_chrome(pairs, ls.load_identity(), ENGINE.merger),
                          link=LAND.seat_route, unbuilt=UNBUILT_ROOMS,
                          seat_pairs=pairs, standin=None,
                          accepted={lid: claim_standing.accepted_for(lid) for lid, _ in pairs},
                          # `#448`: EACH LEAGUE'S OWN AGE, measured HERE because a built file
                          # has no clock. The phrase is the producer's (`ls.age_phrase`); the
                          # absence reason is this route's, because only the server knows the
                          # snapshot was read and carried no time.
                          as_of=_as_of_phrases(pairs))
    else:
        # DERIVED HERE TOO (`#370`). The branch above carries a comment saying "DERIVED CHROME,
        # never the fixture's" -- and this branch, two lines below it, read the fixture. It is
        # the page a NEW USER meets first, its panel is headed WHAT IS ALREADY ON DISK, and its
        # own footer claims it is "composed from the same freshness rows the synced page
        # reports, so the two cannot disagree". Measured: 6 of 6 source rows disagreed. On
        # somebody else's laptop it reported THIS repository's capture dates as theirs.
        #
        # `build_unsynced` reads exactly one key, `sources`, so `live_chrome` over no leagues is
        # the whole fix. With no merger the manifest raises, `live_chrome` catches it and the
        # rows render as measured absences -- which is honest, and strictly better than a date
        # that belongs to someone else's machine.
        page = LAND.build_unsynced(ls.live_chrome([], ls.load_identity(), ENGINE.merger),
                                   unbuilt=UNBUILT_ROOMS)
    page, found = pa.externalize(_with_csrf(page))
    ASSETS.update(found)
    return HTMLResponse(page)


async def index(request):
    ENGINE.ensure_warm()
    snaps = ls.available_snapshots()
    fixtures = sorted(p.name for p in (ROOT / "ui_explore").glob("*_fixture.json"))
    if snaps:
        snap_html = "".join(
            f'<tr><th><a href="/league/{html.escape(s)}">{html.escape(s)}</a></th>'
            f'<td class="dim">snapshot</td></tr>' for s in snaps)
    else:
        # NOT an empty table. An empty list here means nothing has synced yet, and saying so is
        # the difference between a diagnostic and a blank page.
        #
        # `#392`, FOUND BY LOOKING AT THIS PAGE while fixing the others: it said "no league has
        # been synced by `app.py` yet. Sync one there, then reload" -- sending the owner to the
        # other program from a server whose own home page has the form. Ninth instance of one
        # claim, and the second of them that cost a wrong instruction rather than a wrong fact.
        snap_html = ('<tr><td colspan="2" class="warn">No snapshot on disk. '
                     '<code>data/sleeper_snapshots/</code> is empty. '
                     + how_to_add_html() + "</td></tr>")
    fx_html = "".join(
        f'<tr><th><a href="/fixture/{html.escape(f)}">{html.escape(f)}</a></th>'
        f'<td class="dim">committed fixture &mdash; NOT your league</td></tr>' for f in fixtures)
    return HTMLResponse(_shell("Gold Wyrm — local", (
        "<h1>Gold Wyrm, localhost</h1>"
        '<p class="warn">' + writes_html() + "</p>"
        "<h2>Your leagues</h2><table>" + snap_html + "</table>"
        "<h2>Fixtures</h2><table>" + fx_html + "</table>"
        '<h2>Diagnostics</h2><table><tr><th><a href="/status">/status</a></th>'
        '<td class="dim">engine, freshness, active operation, per-field wire check</td>'
        "</tr></table>")))


#: THE ROOMS THIS SERVER CANNOT SERVE. Per-league views that live in `app.py` and have no route
#: here, so every page this server renders marks them as unbuilt rather than offering a tab that
#: does nothing (`#365`). Derived from the builder's own tuple MINUS the ones this server now
#: serves, never restated, so adding a room cannot leave this list behind (`#126`) and removing
#: a route cannot leave a dead tab lit.
SERVED_ROOMS = ("Roster", "Matchup", "League", "Draft Room", "Import Audit",
                "Decision Log", "Draft History", "Trade Calculator")
UNBUILT_ROOMS = tuple(label for label in LAND.ROOMS if label not in SERVED_ROOMS)


#: Extracted images, keyed by content hash. Written only by `_render`, and a hash key always maps
#: to identical bytes, so two threads racing on the same key write the same value -- which is why
#: this needs no lock. It is a cache, not state: an entry missing is a 404 on one image, and the
#: next render of that page puts it back.
ASSETS: dict[str, pa.Asset] = {}


def _render(fx, report, build=None) -> HTMLResponse:
    """Build the page, externalise its images, and put the source's verdict ABOVE it when the
    wire is wrong.

    A banner rather than a quiet field, because a failed read must not be mistakable for the
    absence contract behaving well -- which is the entire reason this module exists.
    """
    # `home="/"` gives the served dashboard a way back to the league list. The COMMITTED
    # dashboards are standalone files with no server, so they are built without it and get no
    # link rather than a dead one.
    # `build` lets a second room reuse this whole path -- image externalisation, the
    # WIRED WRONG banner, the asset cache -- instead of reimplementing it (`#126`, `#381`).
    # Defaulting to the dashboard keeps every existing caller unchanged.
    # `#470`: `_with_csrf` BELONGS HERE TOO, AND ITS ABSENCE BROKE A SHIPPED BUTTON. Only
    # `landing` injected the token, so every POST form on a ROOM page went out without one and
    # `_csrf_ok` refused it with 403. That is not hypothetical: the dashboard emits
    # `/claim-standing` -- `#447`'s "Reopen this call" -- whenever a claim has been accepted,
    # and that form reaches the owner through this function. Found while wiring `/refresh-draft`
    # into the Draft Room, by asking where the token comes from rather than assuming.
    #
    # It stays out of the BUILDERS for the reason `_with_csrf` gives: the token is a property
    # of this process, and a builder that knew about it would emit a server's secret into a
    # committed standalone page. Injecting on the way out is exactly right; it was just only
    # being done on one of the two ways out.
    page, found = pa.externalize(_with_csrf(
        (build or (lambda f: DASH.build(f, home="/", unbuilt=UNBUILT_ROOMS)))(fx)))
    ASSETS.update(found)
    if report.failures:
        # `#434`: THE SENTENCE COMES FROM THE REPORT. This re-assembled a near-copy of
        # `Report.verdict` -- the same state in two wordings, with nothing holding them
        # together (`#126`) -- and it counted FIELDS, so one unresolved owner read as six
        # problems. What is placed here is the headline plus the ROOT causes and their
        # reasons; the fields that merely followed are on `/status`, where there is room.
        # ONE DASH STYLE IN ONE SENTENCE (`#435`). This separator was `&mdash;` and
        # `Report.verdict` spells its own dash `--`, so the banner rendered "WIRED WRONG --
        # 1 problem ... whose_roster — no roster ..." with both in a single line. Found by
        # rendering the page, like every defect since `#362`; no test could have said it.
        causes = "; ".join(f"{f.name} -- {html.escape(f.why)}"
                           for f in report.root_failures)
        banner = (
            '<div style="background:#2a0f12;color:#ffb3b3;border-bottom:2px solid #ff6b6b;'
            'padding:12px 16px;font:600 14px/1.5 ui-monospace,Menlo,monospace">'
            f"{html.escape(report.verdict)}. {causes}. "
            # KEPT, and `test_a_failed_read_reaches_the_page_as_a_banner_not_an_em_dash`
            # is why it is still here: the first version of `#434` dropped this sentence
            # along with the count it was attached to, with no argument for dropping it.
            # It is the claim that sends the reader to the WIRING rather than to their
            # league -- the whole difference between READ_FAILED and a real absence -- and
            # it is as true of a roster that cannot be resolved as of a field that did not
            # arrive. A guard caught a quiet weakening, which is what it is for.
            "These are NOT absences in your data; the read is at fault. "
            '<a href="/status" style="color:#fff">/status</a></div>')
        page = page.replace("<body>", "<body>" + banner, 1)
    return HTMLResponse(page)


def _fx_for_league(request):
    """`(fx, report, None, snap)` once a league's snapshot is priced, or `(None, None, response, None)`.

    `#397`: THE SNAPSHOT COMES BACK TOO. The Draft Room prices a board from the raw snapshot,
    and the alternative was reading the same file a second time in that route -- a second read
    is a second chance to disagree with the first about what this league is.

    EXTRACTED, not copied. `#126`: this was the body of `league`, and the Roster room needs the
    identical sequence -- warm the engine, find the snapshot, read it, price it under the lock
    because `set_league_format` mutates the shared merger. A second route that reimplemented
    any of that would be a second home for the guard order, and the lock is not optional.
    """
    ENGINE.ensure_warm()
    league_id = request.path_params["league_id"]
    path = ls.snapshot_path(league_id)
    if not path.exists():
        return None, None, HTMLResponse(_shell("No snapshot", (
            f"<h1>No snapshot for {html.escape(league_id)}</h1>"
            f'<p class="warn">Expected <code>{html.escape(str(path))}</code>.</p>'
            # `#392`: THIS PAGE USED TO SEND THE OWNER TO THE OTHER PROGRAM. It said
            # "`app.py` writes it on sync; this server never does" -- on the one page whose
            # remedy is this server's OWN form. `/add` has written that exact file since it
            # landed, so the sentence was both false and the most expensive place to be false.
            f'<p class="dim">{how_to_add_html("this league")}</p>'
            '<p><a href="/">back</a></p>')), status_code=404), None
    if not ENGINE.warm:
        return None, None, HTMLResponse(_shell("Engine cold", (
            "<h1>Engine did not warm</h1>"
            f'<p class="bad">{html.escape(ENGINE.warm_error or "unknown")}</p>')),
            status_code=503), None
    try:
        snap = json.loads(path.read_text())
    except (json.JSONDecodeError, OSError) as exc:
        return None, None, HTMLResponse(_shell("Unreadable snapshot", (
            f"<h1>Snapshot unreadable</h1><p class=\"bad\">{html.escape(str(exc))}</p>"
            '<p class="dim">Re-sync in app.py; a corrupt cache is a cache miss, not data '
            "loss.</p>")), status_code=500), None
    # Priced under the lock, because `set_league_format` mutates the shared merger.
    with ENGINE._price_lock:
        ENGINE.busy = f"pricing {league_id}"
        try:
            fx, report = ls.from_snapshot(
                snap, ENGINE.players_db, ENGINE.byes, capture_prov=ENGINE.players_prov,
                owner_id=(request.query_params.get("owner")
                          or ls.load_identity().get("user_id")),
                merger=ENGINE.merger)
            ENGINE.last_result = f"rendered {league_id}: {report.verdict}"
        except Exception as exc:
            ENGINE.last_result = f"render FAILED for {league_id}: {type(exc).__name__}: {exc}"
            raise
        finally:
            ENGINE.busy = None
    return fx, report, None, snap


def _room_href(league_id):
    """Where a room tab points on a SERVED page: that league's own room, not a fragment.

    `#365` ruled that a mockup may carry a tab that goes nowhere and a served page may not, and
    `#381` is the other half of it -- now that one room exists, the tab for it has to lead
    there. Only the server knows the league id, which is why this is a closure here and a
    parameter in the builders. A room this server does not serve never reaches this function:
    `topbar` renders it as text from `UNBUILT_ROOMS` instead.
    """
    return lambda label: f"/league/{league_id}/{label.lower().replace(' ', '-')}"


async def league(request):
    fx, report, refusal, snap = _fx_for_league(request)
    if refusal is not None:
        return refusal
    league_id = request.path_params["league_id"]
    href = _room_href(league_id)
    # `#447`: the dashboard is where an accepted claim KEEPS its card -- with its figure, its
    # basis note and the way back. The landing row only ever shows the top claim, so a surface
    # that merely stopped asking would have no page left saying the claim is still true.
    standings = claim_standing.accepted_for(league_id)
    return _render(fx, report,
                   build=lambda f: DASH.build(f, home="/", unbuilt=UNBUILT_ROOMS, room_href=href,
                                              accepted=standings))


async def roster(request):
    """`#381`, the first of the five rooms this server can actually serve.

    Same fx, a different page. The banner logic is `_render`'s and is not repeated here: a
    failed read must look the same in every room, or a reader learns the shape of one page's
    warning and misses another's.
    """
    fx, report, refusal, snap = _fx_for_league(request)
    if refusal is not None:
        return refusal
    href = _room_href(request.path_params["league_id"])
    return _render(fx, report,
                   build=lambda f: ROOM.build(f, home="/", unbuilt=UNBUILT_ROOMS, room_href=href))


async def matchup(request):
    """`#383`. Same fx as the dashboard and the roster -- the opponent is resolved and priced in
    `from_snapshot`, so this route builds a page and derives nothing."""
    fx, report, refusal, snap = _fx_for_league(request)
    if refusal is not None:
        return refusal
    href = _room_href(request.path_params["league_id"])
    return _render(fx, report,
                   build=lambda f: MUP.build(f, home="/", unbuilt=UNBUILT_ROOMS, room_href=href))


async def league_room(request):
    """`#389`, the third room. NAMED `league_room`, not `league`, because `league` is already
    this module's dashboard handler and rebinding it would have silently replaced the route at
    `/league/{league_id}` with this one -- a shadowing that no test asserts against and that
    `python3 -c "import server"` reports as nothing at all.

    Same fx again. `standings_from` resolved the table, the ranks and which row is the owner's,
    so this route builds a page and derives nothing (`#338`).
    """
    fx, report, refusal, snap = _fx_for_league(request)
    if refusal is not None:
        return refusal
    href = _room_href(request.path_params["league_id"])
    return _render(fx, report,
                   build=lambda f: LGU.build(f, home="/", unbuilt=UNBUILT_ROOMS, room_href=href))


async def draft_room(request):
    """`#397`, the fourth room, and the only one that prices a board.

    THE BOARD IS BUILT HERE AND NOWHERE ELSE. `from_snapshot` writes `draft_board: None` with
    a reason beside it, so every room's reads are answered and `page_contract` has a producer
    to check against -- but it does not PRICE one, because a board build is **4.5-4.9s warm and
    29-33s cold** (`#482`, re-measured on the production route) and the Roster, Matchup and
    League rooms make no draft claim. This route fills the key it was handed empty.

    THIS DOCSTRING SAID "about two seconds warm" UNTIL `#482`, which was `#452`'s own corrected
    figure one revision stale and then another 12-19% out of date. The number here exists to
    justify NOT pricing a board in `from_snapshot`, and at 30 seconds cold that argument is
    stronger than when it was written -- but a figure in prose is a figure with a date, so
    re-measure rather than quoting this one.

    UNDER THE SAME LOCK, for the same reason `_fx_for_league` takes it: `set_league_format`
    mutates the shared merger, and `draft_board_from` calls it.
    """
    fx, report, refusal, snap = _fx_for_league(request)
    if refusal is not None:
        return refusal
    with ENGINE._price_lock:
        ENGINE.busy = f"pricing a draft board for {request.path_params['league_id']}"
        try:
            board, why = ls.draft_board_from(
                snap, ENGINE.players_db, ENGINE.merger,
                owner_id=(request.query_params.get("owner")
                          or ls.load_identity().get("user_id")))
        finally:
            ENGINE.busy = None
    fx = dict(fx, draft_board=board, draft_board_why=why or fx.get("draft_board_why"))
    href = _room_href(request.path_params["league_id"])
    return _render(fx, report,
                   build=lambda f: DRF.build(f, home="/", unbuilt=UNBUILT_ROOMS, room_href=href))


async def import_audit(request):
    """`#409`, the fifth room — and the last of `build_landing.ROOMS` to be served.

    IT ASKS A DIFFERENT QUESTION FROM ITS STREAMLIT NAMESAKE, deliberately. That room runs six
    live network probes behind a button; this server reaches Sleeper only on `/add` and
    `/resync`, so a GET that probed would be both slow and a second writer's kind of surprise.
    NAMED RATHER THAN COUNTED (`#412`): this read "only on its four POST routes (`WRITES`)",
    and `#412` added two POST routes that make no network call at all -- so the count went
    stale AND the claim stopped being true of every route it pointed at. `#408` measured the alternative instead: four of those six probes ask about
    things `sync_league` already writes down, so this reports WHAT THE LAST IMPORT BROUGHT
    BACK, off the snapshot, with every gap naming its reason.

    No lock and no pricing. The audit reads keys the snapshot already holds, so unlike
    `draft_room` there is nothing here to build and nothing to serialise against.
    """
    fx, report, refusal, _snap = _fx_for_league(request)
    if refusal is not None:
        return refusal
    # Nothing to fill in. `from_snapshot` already produced `import_audit` and its reason,
    # because unlike a draft board the audit costs nothing to make -- so this route recomputing
    # it would be a second home for one answer (`#126`), and the two could disagree.
    href = _room_href(request.path_params["league_id"])
    return _render(fx, report,
                   build=lambda f: AUD.build(f, home="/", unbuilt=UNBUILT_ROOMS, room_href=href))


async def trade_calculator(request):
    """`#497`, the eighth room: what each side of a trade is worth.

    THE ONLY ROOM WHOSE CONTENT COMES FROM THE REQUEST. `send` and `receive` are free text in
    the query string, so a reload re-prices exactly what the URL says and nothing is
    resubmitted -- and `server.WRITES` stays the complete list of what this server writes,
    because pricing a trade writes nothing.

    THE PRICE LOCK IS TAKEN, AND THIS DOCSTRING SAID THE OPPOSITE FOR ONE COMMIT (`#498`).
    `trade_from` alone needs no lock -- it reads `merge_player`, `pick_value` and the freshness
    manifest and mutates nothing. THE ROSTER-FIT READ DOES: `trade_fit_from` goes through
    `priced_claims`, which calls `set_league_format` before anything is priced, and that
    MUTATES the shared merger. A route that reached in and changed which rankings export every
    other request prices against, without the lock, is `#371`'s defect with a new caller.

    NO BOARD, NO NETWORK. Still the cheapest room in the building after the resting ones: two
    dataframe lookups per line, plus one depth chart measured at 12-14ms warm.
    """
    fx, report, refusal, snap = _fx_for_league(request)
    if refusal is not None:
        return refusal
    lid = request.path_params["league_id"]
    owner = request.query_params.get("owner") or ls.load_identity().get("user_id")
    trade, why = ls.trade_from(ENGINE.merger,
                               request.query_params.get("send"),
                               request.query_params.get("receive"),
                               snap=snap)
    with ENGINE._price_lock:
        fit, fit_why = ls.trade_fit_from(snap, ENGINE.players_db, ENGINE.merger, trade,
                                         owner_id=owner)
    # THE LEAGUE ID IS THE FORM'S ACTION and only the server has one (`#338`, `#492`). A
    # committed page carries none and states what the control would be for instead.
    fx = dict(fx, trade=trade, trade_why=why or fx.get("trade_why"),
              trade_fit=fit, trade_fit_why=fit_why or fx.get("trade_fit_why"), league_id=lid)
    href = _room_href(lid)
    return _render(fx, report,
                   build=lambda f: TRD.build(f, home="/", unbuilt=UNBUILT_ROOMS,
                                             room_href=href))


async def draft_history_room(request):
    """`#444`, the seventh room: every board this league has stored, and whether it still holds.

    DEFERRED LIKE THE DRAFT ROOM, FOR A SMALLER VERSION OF THE SAME REASON. This prices nothing
    -- no board build, no network -- but it reads the whole history directory and runs one
    staleness comparison per stored record, and the six other rooms make no history claim. So
    `from_snapshot` writes `draft_history: None` with its reason and this route fills it, which
    is `#397`'s pattern exactly.

    NO PRICE LOCK. `draft_board_from` takes `ENGINE._price_lock` because it calls
    `set_league_format`, which MUTATES the shared merger. `draft_history_from` does not: it
    reads `merger.freshest_date` and nothing else, so it needs no exclusive access and taking
    the lock would block the one route that genuinely needs it.
    """
    fx, report, refusal, snap = _fx_for_league(request)
    if refusal is not None:
        return refusal
    history, why = ls.draft_history_from(
        snap, ENGINE.merger, league_id=request.path_params["league_id"],
        live_players_db_stamp=pick_synthesis.players_db_stamp(ENGINE.players_db))
    fx = dict(fx, draft_history=history,
              draft_history_why=why or fx.get("draft_history_why"))
    lid = request.path_params["league_id"]
    href = _room_href(lid)
    # `#444b`: the page may not derive a URL (`#338`), and only the server knows the league
    # id -- the same reason `room_href` is a closure here and a parameter in the builder.
    return _render(fx, report,
                   build=lambda f: HST.build(
                       f, home="/", unbuilt=UNBUILT_ROOMS, room_href=href,
                       detail_href=lambda sid: f"/league/{lid}/draft-history/{sid}"))



async def decision_log_room(request):
    """`#440`, the sixth room -- and the first whose producer is not the snapshot.

    `decision_log` is its own store with its own writer, so unlike every other room here this
    route asks a SECOND producer and merges its answer into the league's fx. It still derives
    nothing: `decision_rows` decides which columns a reader sees, in what order, and that the
    newest comes first, all of which lived inside `app.py`'s Streamlit render path until this
    item lifted them out (`#338`, `#411`).

    READ ONLY. Recording how a call turned out is a write and stays in `app.py`, which has the
    keys; the page says so at its foot rather than leaving a reader to find out (`#431`).
    """
    fx, report, refusal, _snap = _fx_for_league(request)
    if refusal is not None:
        return refusal
    league_id = request.path_params["league_id"]
    rows = decision_log.decision_rows(league_id)
    fx = dict(fx, decisions=rows,
              decisions_why="" if rows else decision_log.NO_DECISIONS_MEANS)
    href = _room_href(league_id)
    return _render(fx, report,
                   build=lambda f: DEC.build(f, home="/", unbuilt=UNBUILT_ROOMS, room_href=href))


async def fixture(request):
    name = request.path_params["name"]
    path = (ROOT / "ui_explore" / name).resolve()
    # Path containment, checked rather than assumed.
    if path.parent != (ROOT / "ui_explore").resolve() or not path.exists():
        return PlainTextResponse("no such fixture", status_code=404)
    fx, report = ls.from_fixture(path)
    return _render(fx, report)


async def health(request):
    """A liveness probe that does NOT warm the engine.

    Every other route calls `ensure_warm`, which builds a 6,594-player universe and a DataMerger
    -- around 450ms here and longer on a cold disk. A tunnel or proxy checking whether the origin
    is up should not pay that, and more usefully: if THIS answers through the tunnel while `/`
    does not, the problem is warm-up time or a request timeout, not connectivity. If neither
    answers, nothing is listening on this port from the tunnel's point of view.
    """
    return PlainTextResponse(
        f"ok  warm={ENGINE.warm}  uptime={ls.age_seconds(ENGINE.started_at):.0f}s  "
        f"writes=0\n")


async def asset(request):
    """Serve one content-addressed image, cached for a year and never revalidated.

    `immutable` is only honest because the NAME IS THE CONTENT HASH: change the image and the
    URL changes with it, so a stale entry is unreachable rather than wrong. The two halves are
    one decision (`#358`).
    """
    item = ASSETS.get(request.path_params["name"])
    if item is None:
        # A cold server has rendered no page yet, so it holds no assets. Saying so beats a bare
        # 404: the fix is to load the page that references it, not to hunt for a missing file.
        return PlainTextResponse(
            "no such asset in this process. Assets are extracted when a page renders; "
            "load the page first.", status_code=404)
    return Response(item.body, media_type=item.content_type,
                    headers={"Cache-Control": pa.CACHE_CONTROL})


def _draft_row(report) -> str:
    """The draft capture, with WHEN ITS PICKS WERE PULLED (`#395`).

    The generic field row renders `name | state | why`, and `why` is empty for a measured
    field -- so a captured draft showed as "draft | measured |" and said nothing about which
    draft, how far in, or how old the picks are. The age is the point: `app.py:5500` records a
    board that showed round 1 while the draft was in round 4, with every drafted player still
    offered, because nothing said the picks had not been pulled.

    PLACES, DERIVES NOTHING (`#338`): the fields are `live_source.draft_from`'s and the age is
    `ls.age_seconds`', the same call the sync row above uses.
    """
    field = report.by_name("draft")
    if field is None or field.value is None:
        return ""
    d = field.value
    age = ls.age_seconds(d.get("pulled_at"))
    # `#448`: THIS WAS A BYTE-IDENTICAL COPY of `build_draft`'s expression -- the same two
    # buckets, the same rounding, spelled twice. Both place `age_phrase` now; the verb and the
    # absence wording stay here, because this is a status table and that one is a draft strip.
    when = ('<span class="warn">unknown when</span>' if age is None
            else f"pulled {ls.age_phrase(age, finest=ls.AGE_SECONDS)}")
    extra = f" (+{d['other_drafts']} other)" if d.get("other_drafts") else ""
    n = d["pick_count"]
    return (f'<tr><th>draft picks</th><td>{n} pick{"" if n == 1 else "s"} &mdash; {when}</td>'
            f'<td class="dim">{html.escape(str(d.get("season") or "?"))} '
            f'{html.escape(str(d.get("type") or "?"))}, '
            f'{html.escape(str(d.get("status") or "?"))}{html.escape(extra)}</td></tr>')


async def status(request):
    ENGINE.ensure_warm()
    snaps = ls.available_snapshots()
    engine_rows = [
        ("engine initialized", f'<span class="ok">yes</span> &mdash; '
         f'{len(ENGINE.players_db):,} players, warm-up '
         f'{ENGINE.warm_seconds * 1000:.0f}ms' if ENGINE.warm
         else f'<span class="bad">NO</span> &mdash; {html.escape(ENGINE.warm_error or "?")}'),
        ("server uptime", f"{ls.age_seconds(ENGINE.started_at):.0f}s"),
        ("active operation", html.escape(ENGINE.busy) if ENGINE.busy
         else '<span class="dim">none</span>'),
        ("last operation result", html.escape(ENGINE.last_result or "—")),
        # `#392`: MEASURED. This row read `0 -- this server is read-only`, hard-coded, in the
        # green "ok" class, under a label promising a count, while four POST routes wrote.
        ("writes performed",
         (f'<span class="warn">{ENGINE.writes}</span> &mdash; last: '
          f'{html.escape(ENGINE.last_write)}' if ENGINE.writes else
          '<span class="dim">0</span> &mdash; none yet in this process. '
          f'{len(WRITES)} routes can write')),
        # `#392`, TENTH INSTANCE, and it was my own new test that found it rather than my
        # list: "0 -- app.py has not synced" names the other program as the thing that syncs,
        # on a server with four routes that do. The count is measured and stays; the attribution
        # was the claim. Guarding the CLASS caught what enumerating nine instances did not.
        ("leagues with a snapshot", str(len(snaps)) if snaps
         else '<span class="warn">0</span> &mdash; ' + how_to_add_html()),
    ]
    body = ["<h1>Status</h1><h2>Server</h2><table>" + _rows(engine_rows) + "</table>"]

    for league_id in snaps:
        try:
            snap = json.loads(ls.snapshot_path(league_id).read_text())
            with ENGINE._price_lock:
                fx, report = ls.from_snapshot(snap, ENGINE.players_db, ENGINE.byes, capture_prov=ENGINE.players_prov,
                                              merger=ENGINE.merger)
        except Exception as exc:
            body.append(f'<h2>{html.escape(league_id)}</h2>'
                        f'<p class="bad">{html.escape(type(exc).__name__)}: '
                        f'{html.escape(str(exc))}</p>')
            continue
        age = ls.age_seconds(report.synced_at)
        cls = "bad" if report.failures else "ok"
        # `#434`: a row that merely FOLLOWED from another failure says so, in the state cell,
        # beside the same reason its cause carries. Six rows with one reason read as six
        # problems; six rows where one is the problem and five say which problem read as one.
        rows = "".join(
            f'<tr><th>{html.escape(r["field"])}</th>'
            f'<td class="{"bad" if r["state"] == ls.READ_FAILED and not r["because"] else "dim"}">'
            f'{html.escape(r["state"])}'
            + (f' <span class="dim">(follows {html.escape(r["because"])})</span>'
               if r["because"] else "")
            + f'</td><td class="dim">{html.escape(r["why"][:120])}</td></tr>'
            for r in report.as_rows())
        body.append(
            f'<h2>{html.escape(league_id)}</h2>'
            f'<p class="{cls}">{html.escape(report.verdict)}</p>'
            f'<table><tr><th>last successful sync</th><td>'
            f'{"%.0fs ago" % age if age is not None else "<span class=\'warn\'>unknown</span>"}'
            f'</td><td class="dim">data version: synced_at='
            f'{html.escape(str(report.synced_at))}</td></tr>'
            + _draft_row(report)
            + f'<tr><th>claims composed</th><td>{len(fc.compose(fx)["shown"])} shown</td>'
            f'<td class="dim">checks: '
            f'{html.escape(json.dumps(fc.checks_summary(fc.compose(fx).get("checks"))["absent"]))}'
            f' absent</td></tr>' + rows + "</table>")
    return HTMLResponse(_shell("Status", "".join(body)))


#: GZIP IS KEPT, AND MEASURED TO BE THE WRONG TRADE FOR MILESTONE 1. Starlette compresses nothing
#: by default -- the dashboard went over the wire at 226,303 bytes with `Accept-Encoding: gzip`
#: on the request and no `Content-Encoding` on the response. Turning it on, measured here:
#:
#:     plain   226,303 bytes    3.6 ms
#:     gzip    151,936 bytes   11.5-12.0 ms
#:
#: So it buys 74KB for ~8ms of CPU, and milestone 1 is LOOPBACK ONLY, where those 74KB cost
#: nothing to send. On this binding it is a net latency loss, and saying otherwise would be
#: quoting the byte count and hiding the clock.
#:
#: It stays for two reasons, both stated rather than assumed. It is the right trade the moment
#: there is a network (milestone 2), and 12ms is imperceptible either way. And the arithmetic
#: CHANGES once the real repair lands: 83% of this page is three inlined base64 images, and
#: JPEG/PNG/WebP are already compressed, so gzip is currently paying full price to recover
#: base64's inflation and nothing more. Content-address those three and the HTML drops to ~38KB,
#: where gzip reaches ~10KB for almost no CPU. THE ORDER MATTERS: content-addressing first, then
#: this is free. Doing it the other way round -- which is the order I did it in -- optimises the
#: part that cannot be compressed.
async def discover(request):
    """FIND, never import -- but it is two Sleeper calls and it DOES write (`#419`).

    This said "One cheap call to Sleeper; nothing is written." Both halves were false. It calls
    `get_user` and then `get_user_leagues`, and it calls `ls.save_identity` below -- which
    `WRITES`, 689 lines above, has always recorded as this route's write. A handler contradicting
    the one home is worse than either being wrong alone, because each looks corroborated from the
    other end (`#126`). What the sentence was reaching for is true and is kept: discovery does not
    IMPORT a league.

    Splitting discovery from the import is the whole point: a wrong username fails in a second
    instead of after a long silent POST, and you choose what to add rather than having ten
    leagues imported in one swing. It also yields BOTH halves of the diff in one call -- leagues
    Sleeper lists that are not on disk, and leagues on disk Sleeper no longer lists, which is how
    a league you have left is detected without replacing anything.
    """
    ok, form = await _csrf_ok(request)
    if not ok:
        return _notice("Refused", "<h1>Refused</h1><p class=\"bad\">This form did not carry "
                       "this server's token. Reload the page and try again.</p>", 403)
    username = str(form.get("username") or "").strip()
    if not username:
        return _notice("No username", '<h1>No username</h1><p class="warn">Nothing to look '
                       'up.</p><p><a href="/">back</a></p>', 400)

    import sleeper_client
    client = sleeper_client.SleeperClient()
    try:
        user = client.get_user(username)
        leagues = client.get_user_leagues(user["user_id"]) if user else []
    except Exception as exc:
        return _notice("Lookup failed", f'<h1>Lookup failed</h1><p class="bad">'
                       f'{html.escape(type(exc).__name__)}: {html.escape(str(exc))}</p>'
                       f'<p><a href="/">back</a></p>', 502)
    if user is None:
        return _notice("No such account", f'<h1>No Sleeper account '
                       f'&ldquo;{html.escape(username)}&rdquo;</h1>'
                       f'<p class="warn">Sleeper returned nothing for that username.</p>'
                       f'<p><a href="/">back</a></p>', 404)

    # REMEMBER WHO ASKED. Without it, every league page renders as a read failure -- which is
    # honest but useless, and the alternative the first version chose was to silently describe
    # whichever roster Sleeper listed first.
    if ls.save_identity(user["user_id"], username):
        ENGINE.record_write("/discover -- who you are")
    # `#446`. ANY PREFERENCES SET BEFORE THIS MOMENT BELONG TO THE OWNER NOW. The landing page
    # renders, and leagues can be archived, before `/discover` has ever run -- those ids are
    # keyed under `league_prefs.NO_IDENTITY`, and without this they would appear to vanish the
    # instant an account was found. Reported rather than silent: a write the owner did not ask
    # for is still a write.
    if league_prefs.adopt_prefs(league_prefs.NO_IDENTITY, str(user["user_id"])):
        ENGINE.record_write("/discover -- league preferences set before sign-in moved to you")

    have = set(ls.available_snapshots())
    listed = {str(l.get("league_id")): l for l in leagues}
    new = {lid: l for lid, l in listed.items() if lid not in have}
    gone = sorted(have - set(listed))

    if not new:
        # AN EMPTY LIST AND A FAILED LOOKUP MUST NOT LOOK THE SAME (`#187` over a list, not a
        # number). Saying "all of them are already added" is a different fact from showing a box
        # with nothing in it.
        body = (f"<h1>Nothing new to add</h1><p class=\"ok\">All "
                f"{len(listed)} league(s) on &ldquo;{html.escape(username)}&rdquo; are already "
                f"added.</p>")
    else:
        rows = "".join(
            f'<tr><td><input type="checkbox" name="league_ids" value="{html.escape(lid)}" '
            f'checked id="L{html.escape(lid)}"></td>'
            f'<th><label for="L{html.escape(lid)}">{html.escape(str(l.get("name") or lid))}'
            f'</label></th>'
            f'<td class="dim">{html.escape(str(l.get("season") or "&mdash;"))} &middot; '
            f'{html.escape(str(l.get("total_rosters") or "?"))} teams</td></tr>'
            for lid, l in sorted(new.items(), key=lambda kv: str(kv[1].get("name") or "")))
        body = (f"<h1>{len(new)} league(s) to add</h1>"
                f'<p class="dim">Already added: {len(listed) - len(new)} of {len(listed)}. '
                f"Untick anything you do not want.</p>"
                f'<form method="post" action="/add">'
                f'<input type="hidden" name="csrf" value="{CSRF}">'
                f"<table>{rows}</table>"
                f'<p><button class="btn" type="submit">Add selected</button> '
                f'<span class="dim">a few seconds each</span></p></form>')
    if gone:
        body += ('<h2>You no longer appear in</h2><p class="warn">' +
                 ", ".join(html.escape(g) for g in gone) +
                 '</p><p class="dim">Tracked here, not listed by Sleeper for this account: left, '
                 "removed, or deleted. Nothing was changed &mdash; removing local data is a "
                 "control on that league, not part of setup.</p>")
    body += '<p><a href="/">back</a></p>'
    return _notice("Found", body)


async def add(request):
    """Bring in leagues this install does not have. One of three named write paths.

    It routes through `_sync_ids`, which is the single shared sync body -- `/resync` uses the
    same one, so the two differ by a word in the report and not by an implementation (`#126`).
    It composes nothing and derives nothing (`#338`). The write itself is
    `_write_snapshot`'s atomic replace, which is why a page rendering mid-sync cannot see a torn
    file -- `_write_snapshot`'s own comment notes that a torn read "looks exactly like a league
    that has never been synced".
    """
    ok, form = await _csrf_ok(request)
    if not ok:
        return _notice("Refused", "<h1>Refused</h1><p class=\"bad\">This form did not carry "
                       "this server's token.</p>", 403)
    ids = [str(v).strip() for v in form.getlist("league_ids") if str(v).strip()]
    one = str(form.get("league_id") or "").strip()
    if one:
        ids.append(one)
    if not ids:
        return _notice("Nothing selected", '<h1>Nothing selected</h1>'
                       '<p><a href="/">back</a></p>', 400)

    return _sync_ids(ids, "Added")


async def favicon(request):
    """The browser asks for this on every page load whether or not a page mentions it.

    There was no route, so every load logged a 404 in the console -- harmless on its own, and
    exactly the kind of standing noise that hides a real error when one appears. Measured on the
    landing page, which was otherwise clean. Served from the emblem the pages already carry, so
    it adds no new asset; `immutable` is safe here for the same reason it is on `/assets`: the
    bytes are fixed for the life of the build.
    """
    art = ROOT / "assets" / "wyrm_emblem.png"
    if not art.exists():
        # NOT a 500, and not an empty 200 pretending to be an icon: 404 is the honest answer to
        # "do you have one", and the browser's own default is a better answer than a blank.
        return PlainTextResponse("no icon on this install", status_code=404)
    return Response(art.read_bytes(), media_type="image/png",
                    headers={"Cache-Control": pa.CACHE_CONTROL})


def _sync_ids(ids, verb: str):
    """Pull these leagues from Sleeper and report, naming anything that failed.

    ONE sync body, shared by `/add` and `/resync` (`#126`). The two routes differ only in what
    the owner meant -- "bring in a league I do not have" versus "refresh one I do" -- and that
    difference is a word in the report, not a second implementation that could drift.
    """
    if ENGINE.busy:
        # SINGLE-FLIGHT: refused, never queued. A second sync while one runs would have two
        # writers on one league's file, which is the one thing the single-process design exists
        # to prevent.
        return _notice("Busy", f'<h1>Already working</h1><p class="warn">'
                       f'{html.escape(ENGINE.busy)}</p><p class="dim">Refused rather than '
                       f'queued.</p><p><a href="/">back</a></p>', 409)

    done, failed = [], []
    with ENGINE._price_lock:
        ENGINE.busy = f"syncing {len(ids)} league(s)"
        try:
            import sleeper_client
            client = sleeper_client.SleeperClient()
            for lid in ids:
                try:
                    client.sync_league(lid)
                    # COUNTED PER LEAGUE, not per request: `/resync` with no id writes every
                    # snapshot on disk, and one row saying "1 write" for twelve files would be
                    # the fabricated figure `#392` was about, in the other direction.
                    ENGINE.record_write(f"{verb.lower()} {lid}")
                    done.append(lid)
                except Exception as exc:
                    failed.append((lid, f"{type(exc).__name__}: {exc}"))
        finally:
            ENGINE.busy = None
            ENGINE.last_result = f"synced {len(done)}, failed {len(failed)}"

    if not failed:
        return RedirectResponse("/", status_code=303)
    # A LEAGUE THAT FAILED IS NAMED. "Added 3 of 5" without saying which two is a quiet absence.
    body = (f'<h1>{html.escape(verb)} {len(done)}, failed {len(failed)}</h1><table>' +
            "".join(f'<tr><th>{html.escape(lid)}</th><td class="bad">{html.escape(why)}</td></tr>'
                    for lid, why in failed) +
            '</table><p><a href="/">back</a></p>')
    return _notice(f"Partly {verb.lower()}", body, 207)


async def resync(request):
    """Refresh leagues ALREADY on disk: one when `league_id` is given, otherwise every one.

    Separate from `/add` because the two are different intentions, and because resyncing
    everything must never be reachable by typing an id wrong. It adds nothing: an id with no
    snapshot on disk is refused by name rather than quietly fetched, so this route can only ever
    refresh what the owner already chose.
    """
    ok, form = await _csrf_ok(request)
    if not ok:
        return _notice("Refused", "<h1>Refused</h1><p class=\"bad\">This form did not carry "
                       "this server's token. Reload the page and try again.</p>", 403)
    one = str(form.get("league_id") or "").strip()
    have = set(ls.available_snapshots())
    if one and one not in have:
        return _notice("Not on disk", f'<h1>Nothing to refresh</h1><p class="warn">'
                       f'{html.escape(one)} has no snapshot here, so there is nothing to bring '
                       f'up to date. Add it first.</p><p><a href="/">back</a></p>', 404)
    ids = [one] if one else sorted(have)
    if not ids:
        return _notice("Nothing synced yet", '<h1>No leagues yet</h1><p class="warn">Nothing '
                       'has been added, so there is nothing to refresh.</p>'
                       '<p><a href="/">back</a></p>', 400)
    return _sync_ids(ids, "Refreshed")


async def refresh_draft(request):
    """The owner's LIVE-DRAFT REFRESH: who is gone, and nothing else (`#470`).

    DELIBERATELY NOT `_sync_ids`. That body calls `sync_league`, which re-fetches projections
    and rewrites every valuation-bearing key -- which is precisely what the owner ruled this
    button must be INCAPABLE of doing, on 2026-12-28:

        "During a draft the only thing that may move is who is gone, never what anyone is
        worth. If both shift at once you cannot tell whether the board reordered because
        someone was picked or because a value changed under you."

    So the separation is structural rather than a convention this handler is trusted to keep:
    `refresh_draft_state` carries every key it does not write across from the snapshot on disk,
    and asserts its own write set against `LIVE_REFRESH_KEYS` before writing anything.

    IT TAKES A LEAGUE ID AND REFUSES WITHOUT ONE. `/resync` with no id refreshes everything,
    which is right for a maintenance action and wrong for this one: a draft is one league's,
    and a button on one league's Draft Room that quietly touched twelve would be a surprise
    exactly when the owner has least attention to spare.
    """
    ok, form = await _csrf_ok(request)
    if not ok:
        return _notice("Refused", "<h1>Refused</h1><p class=\"bad\">This form did not carry "
                       "this server's token. Reload the page and try again.</p>", 403)
    lid = str(form.get("league_id") or "").strip()
    if not lid:
        return _notice("No league", '<h1>Which league?</h1><p class="warn">A live refresh is '
                       'one league\'s draft, so it needs that league named. Use it from the '
                       'league\'s own Draft Room.</p><p><a href="/">back</a></p>', 400)
    if ENGINE.busy:
        # SINGLE-FLIGHT, same reason as `_sync_ids`: two writers on one league's file is the
        # thing the single-process design exists to prevent. Refused, never queued -- a queued
        # refresh that lands after the next pick is worse than one that says it did not run.
        return _notice("Busy", f'<h1>Already working</h1><p class="warn">'
                       f'{html.escape(ENGINE.busy)}</p><p class="dim">Refused rather than '
                       f'queued.</p><p><a href="/league/{html.escape(lid)}/draft-room">back to '
                       f'the board</a></p>', 409)

    import sleeper_client
    with ENGINE._price_lock:
        ENGINE.busy = f"refreshing {lid}'s draft"
        try:
            report = sleeper_client.SleeperClient().refresh_draft_state(lid)
        finally:
            ENGINE.busy = None
    if report["ok"]:
        ENGINE.record_write(f"draft refresh {lid}")
        ENGINE.last_result = (f"draft refresh {lid}: {report['rosters']} rosters, "
                              f"{report['picks']} picks")
        return RedirectResponse(f"/league/{lid}/draft-room", status_code=303)

    # A FAILED REFRESH CARRIES ON AND SAYS SO (the owner's ruling, same date). Nothing was
    # written, so the board is still showing what it was showing -- which the notice says in
    # those words rather than leaving the owner to wonder whether he is now looking at half
    # of something.
    ENGINE.last_result = f"draft refresh {lid} failed"
    return _notice("Not refreshed",
                   f'<h1>The board was not refreshed</h1>'
                   f'<p class="warn">{html.escape(report["why"])}.</p>'
                   f'<p><a href="/league/{html.escape(lid)}/draft-room">back to the board</a>'
                   f'</p>', 502)


async def archive(request):
    """Hide a league from the list, or bring it back. LOCAL ONLY, and nothing is deleted.

    No network, so it cannot fail upstream and is instant. The snapshot is untouched: unarchiving
    restores the row exactly as it was with no refetch. The owner ruled this belongs to a
    league's own management rather than to set-up, which is why it is reached from that league's
    popover and not from the ADD panel.
    """
    ok, form = await _csrf_ok(request)
    if not ok:
        return _notice("Refused", "<h1>Refused</h1><p class=\"bad\">This form did not carry "
                       "this server's token.</p>", 403)
    lid = str(form.get("league_id") or "").strip()
    if not lid:
        return _notice("No league", '<h1>No league named</h1><p><a href="/">back</a></p>', 400)
    want_on = str(form.get("action") or "").strip() != "unarchive"
    have = ls.load_archived()
    now = (have | {lid}) if want_on else (have - {lid})
    saved = ls.save_archived(now) if now != have else None
    if saved:
        ENGINE.record_write(f"/archive -- {len(now)} league(s) hidden")
    if now != have and not saved:
        # A WRITE THAT DID NOT LAND IS REPORTED. Redirecting to a page that still shows the old
        # state would read as "it did not work" at best and be silently wrong at worst.
        return _notice("Could not save", '<h1>The archive list did not save</h1>'
                       '<p class="bad">Nothing changed. <code>data/</code> may not be '
                       'writable.</p><p><a href="/">back</a></p>', 500)
    return RedirectResponse("/", status_code=303)


async def claim_standing_route(request):
    """THE OWNER'S OVERRIDE on a claim this server is making. Local only, no network.

    The owner ruled on 2026-12-24 that "not 100% agreeing with what the dashboard thinks is the
    most optimal variant is not inherently a wrong decision, so there should also be a manual
    override on a decision that it is recommending to let that be cleared out". This is it.

    THE CLAIM IS RE-COMPOSED BEFORE IT IS ACCEPTED, rather than taking the form's word for it.
    The form carries a signature; `front_claims.compose` carries the claims. Accepting a
    signature that no live claim matches would record a standing on a problem the engine is not
    reporting -- a decision about nothing, which would then sit in the store forever waiting for
    a claim of that shape to appear and arrive pre-dismissed. CLEARING skips that check on
    purpose: withdrawing an acceptance must work even when the claim it was about has already
    gone, or a stale record would be unremovable.
    """
    ok, form = await _csrf_ok(request)
    if not ok:
        return _notice("Refused", "<h1>Refused</h1><p class=\"bad\">This form did not carry "
                       "this server's token.</p>", 403)
    lid = str(form.get("league_id") or "").strip()
    sig = str(form.get("signature") or "").strip()
    if not lid or not sig:
        return _notice("Nothing named", '<h1>No claim named</h1><p class="bad">A standing needs '
                       'both a league and a claim.</p><p><a href="/">back</a></p>', 400)
    # A CLOSED VOCABULARY, never a URL from the form. `back` decides which of the two surfaces
    # that carry this control to return to; anything unrecognised goes to the league list.
    where = f"/league/{lid}" if str(form.get("back") or "") == "league" else "/"
    clearing = str(form.get("action") or "").strip() == "clear"

    if clearing:
        landed = claim_standing.clear(lid, sig)
        if not landed:
            # NOT AN ERROR BY ITSELF. `clear` returns False both when the write declined and
            # when there was no such standing -- and the second is the common case of a double
            # submit, where the page the owner is sent back to is already correct.
            if sig in claim_standing.accepted_for(lid):
                return _notice("Could not save", '<h1>The standing did not save</h1>'
                               '<p class="bad">Nothing changed. <code>data/</code> may not be '
                               f'writable.</p><p><a href="{html.escape(where)}">back</a></p>', 500)
        else:
            ENGINE.record_write(f"/claim-standing -- reopened {sig} in {lid}")
        return RedirectResponse(where, status_code=303)

    ENGINE.ensure_warm()
    fx = _priced(lid)
    if fx is None:
        return _notice("No snapshot", '<h1>That league has no readable snapshot</h1>'
                       '<p class="bad">A claim can only be accepted while the engine is making '
                       f'it.</p><p><a href="{html.escape(where)}">back</a></p>', 404)
    band = fc.compose(fx)
    claim = next((c for c in band["shown"] + band["hidden"] if c.get("signature") == sig), None)
    if claim is None:
        # THE CLAIM STOPPED BEING TRUE BETWEEN RENDER AND SUBMIT, which is the good outcome:
        # the roster changed and the thing resolved itself. Saying so is better than recording
        # a standing nobody will ever see, and better than a silent redirect.
        return _notice("Already gone", '<h1>That call is no longer open</h1>'
                       '<p>The engine is not making this claim any more, so there is nothing '
                       'to accept. Nothing was recorded.</p>'
                       f'<p><a href="{html.escape(where)}">back</a></p>', 409)
    if not claim_standing.accept(lid, claim, str(form.get("note") or "")):
        return _notice("Could not save", '<h1>The standing did not save</h1>'
                       '<p class="bad">Nothing changed. <code>data/</code> may not be '
                       f'writable.</p><p><a href="{html.escape(where)}">back</a></p>', 500)
    ENGINE.record_write(f"/claim-standing -- accepted {sig} in {lid}")
    return RedirectResponse(where, status_code=303)


def _reprice_from_new_files(what: str) -> None:
    """Tell the warm engine that the files underneath it changed, and record the write.

    `ENGINE.merger` is None until `ensure_warm` builds it, and an upload must not pay a warm-up
    it does not need: a COLD engine has no merger to refresh, and the one it builds on its next
    warm reads the new files anyway. So the reload is conditional, and that is not an absence
    being swallowed (`#187`) -- it is "there is nothing loaded yet to refresh".

    FOUND BY A SMOKE TEST, not by a type: uploading to a server nobody had browsed yet raised
    `AttributeError: 'NoneType' object has no attribute 'reload'` on the first file that reached
    a pool. Every other writer here either warms first or touches no engine state.
    """
    if ENGINE.merger is not None:
        ENGINE.merger.reload()
    ENGINE.record_write(what)


#: What each destination is CALLED on the receipt, and which of `_shell`'s own classes it
#: wears. One home, so the page cannot grow a second vocabulary for the producer's states
#: (`#368` is what happens when it does). No new stylesheet: `_shell` already ships
#: `.ok/.warn/.bad/.dim` and a table, and an upload receipt is an instrument, not a page.
UPLOAD_OUTCOMES = {
    ur.POOL_SHARED: ("ok", "filed in the shared pool"),
    ur.POOL_LEAGUE: ("ok", "filed in this league's own pool"),
    ur.REFERENCE: ("dim", "kept as reference material"),
    ur.HELD: ("warn", "HELD — not imported"),
    ur.NEEDS_LEAGUE: ("bad", "not filed"),
}


def _upload_report_html(rows, pooled) -> str:
    """One line per file: what happened to it, and the producer's OWN reason for it.

    The page places `decision.reason` rather than composing its own sentence (`#338`). That is
    not a style preference here: `upload_routing` is the only thing that knows why a file was
    held or refused, and a receipt that paraphrased it would be a second home for the rule
    (`#126`) -- the exact defect `#411` lifted out of `app.py`.
    """
    body = [f"<h1>{len(rows)} file(s) received</h1>"]
    if pooled:
        body.append(f'<p class="ok">{len(pooled)} went into a pool, so the engine reprices from '
                    f"them now.</p>")
    body.append("<table><tr><th>file</th><th>what happened</th><th>why</th></tr>")
    for name, decision in rows:
        cls, what = UPLOAD_OUTCOMES[decision.destination]
        body.append(f'<tr><td><code>{html.escape(name)}</code></td>'
                    f'<td class="{cls}">{html.escape(what)}</td>'
                    f'<td class="dim">{html.escape(decision.reason)}</td></tr>')
    body.append("</table>")
    held = [n for n, d in rows if d.destination == ur.HELD]
    if held:
        # SAID OUT LOUD, because a held file is the one outcome a person has to act on and the
        # one this server deliberately will not resolve for them.
        body.append('<h2>what to do about a held file</h2>'
                    f'<p class="dim">It is still in <code>{html.escape(str(ur.staging_dir()))}'
                    "</code>, not deleted and not imported. This server does not ask a Moderator "
                    "about it — no API keys are wired up here yet, and guessing is the one thing "
                    "that must not happen to a redraft board. Resolve it in <code>app.py</code>, "
                    "which has the keys, or re-export it from the dynasty tool.</p>")
    body.append('<p><a href="/">back</a></p>')
    return "".join(body)


async def upload(request):
    """Take provider files and put each where `upload_routing` says it goes.

    THE DECISION IS NOT MADE HERE (`#411`). Every destination, and the reason for it, comes from
    `upload_routing.decide`; this route stages the bytes, applies what the decision names, and
    reports one line per file. `app.py`'s own uploader consumes the same producer, so the two
    surfaces cannot disagree about where a file belongs.

    IT DOES NOT ASK A MODERATOR, and that is the design rather than a shortfall. A PDF whose
    table parses as Dynasty Rankings while its own first page says REDRAFT comes back HELD;
    `app.py` offers that to the Moderator because it has keys wired up and this server does not.
    A held file is REPORTED with its reason and left staged — never guessed, because a redraft
    board silently merged into dynasty rankings is exactly the wrong signal.
    """
    ok, form = await _csrf_ok(request)
    if not ok:
        return _notice("Refused", "<h1>Refused</h1><p class=\"bad\">This form did not carry "
                       "this server's token. Reload the page and try again.</p>", 403)
    uploads = [f for f in form.getlist("files") if getattr(f, "filename", "")]
    if not uploads:
        return _notice("No file", '<h1>No file chosen</h1><p class="warn">Pick at least one '
                       'file to upload.</p><p><a href="/">back</a></p>', 400)

    league_id = str(form.get("league_id") or "").strip() or None
    if league_id and league_id not in set(ls.available_snapshots()):
        return _notice("Not on disk", f'<h1>No such league here</h1><p class="warn">'
                       f'{html.escape(league_id)} has no snapshot, so a roster-specific export '
                       f'could not be attached to it.</p><p><a href="/">back</a></p>', 404)

    rows, pooled = [], []
    for item in uploads:
        data = await item.read()
        # NO FILESYSTEM CALL IN THIS HANDLER (`#412`). `test_no_handler_writes_directly` forbids
        # every write call in `server.py` so the one atomic mechanism cannot be bypassed, and
        # the producers that own these files do the writing. `stage` also reduces the multipart
        # filename to a basename, which is where that belongs: the name is attacker-controlled.
        staged = ur.stage(str(item.filename), data)
        name = staged.name
        decision = ur.decide(staged, league_id=league_id)
        if decision.lands_in_a_pool:
            pooled.append(ur.pool_relpath(ur.apply(decision, staged)))
        elif decision.destination == ur.REFERENCE:
            ur.discard(staged)
            attachments.save_attachment(name, data)
        # HELD and NEEDS_LEAGUE leave the staged file exactly where it is. One is waiting for a
        # judgment and the other for a league; deleting either would throw away an upload the
        # owner just made, and neither is a failure to be cleaned up after.
        rows.append((name, decision))

    if pooled:
        _reprice_from_new_files(f"/upload -- {len(pooled)} file(s) into a pool")
        # The batch names ONLY what reached a pool: reference material does not feed precedence,
        # so recording it would make the batch claim a scope it does not have.
        upload_batches.record(name="uploaded from the server", files=pooled)
    return _notice("Uploaded", _upload_report_html(rows, pooled))


async def external_source(request):
    """Replace one external valuation source's export with a fresher copy of the same shape.

    IT OVERWRITES THE EXACT TRACKED FILENAME, which is why the source is chosen from a list
    rather than typed. `load_external_values` never dedupes within a source, so a fresh file
    saved under any other name would sit ALONGSIDE the baseline as a second, separately
    percentiled (source, file) pair — double-counting that source's opinion in the composite
    instead of refreshing it. `data_merger.external_upload_targets` is the one home for which
    filename that is, and `external_export_is_usable` for what makes a file acceptable.
    """
    ok, form = await _csrf_ok(request)
    if not ok:
        return _notice("Refused", "<h1>Refused</h1><p class=\"bad\">This form did not carry "
                       "this server's token. Reload the page and try again.</p>", 403)
    targets = dm.external_upload_targets()
    source = str(form.get("source") or "").strip()
    if source not in targets:
        listed = ", ".join(f"<code>{html.escape(s)}</code>" for s in sorted(targets))
        return _notice("Unknown source", f'<h1>Not a source this app reads</h1>'
                       f'<p class="warn">{html.escape(source) or "Nothing"} is not one of '
                       f'{listed}.</p><p><a href="/">back</a></p>', 400)
    item = form.get("file")
    if not getattr(item, "filename", ""):
        return _notice("No file", '<h1>No file chosen</h1><p class="warn">Pick a CSV to replace '
                       'this source&rsquo;s export.</p><p><a href="/">back</a></p>', 400)
    raw = await item.read()
    usable, why = dm.external_export_is_usable(raw)
    if not usable:
        return _notice("Not that export", f'<h1>That file was not saved</h1>'
                       f'<p class="bad">{html.escape(why)}</p>'
                       f'<p class="dim">The baseline export for this source is '
                       f'<code>{html.escape(targets[source])}</code>, and a replacement needs '
                       f'the same column shape.</p><p><a href="/">back</a></p>', 400)
    dm.replace_external_export(source, raw)
    _reprice_from_new_files(f"/external-source -- {source}/{targets[source]} ({why})")
    return RedirectResponse("/", status_code=303)


async def routing(request):
    """Point one chair at one provider, and optionally pin a model for it.

    NO CREDENTIAL CROSSES THIS ROUTE, by the owner's ruling (2026-12-17). Key ENTRY stays in the
    environment: `GOLDWYRM_HOST` is overridable for the cloudflared case, so "loopback only" is a
    default and not an invariant, and a key posted here would travel through whatever that
    override reaches. This route reads and writes `bot_config` only -- which model answers for
    which chair is configuration, not a secret -- and the page beside it shows which credentials
    are SET without ever naming a value, which the registry already answers from the environment.

    ONE CHAIR PER REQUEST, because the form asks for one (see `build_landing.routing_form`): four
    chairs times three fields is twelve inputs in a rail panel, and the owner's standing rule is
    clean dissemination over everything that fits.
    """
    ok, form = await _csrf_ok(request)
    if not ok:
        return _notice("Refused", "<h1>Refused</h1><p class=\"bad\">This form did not carry "
                       "this server's token. Reload the page and try again.</p>", 403)
    role = str(form.get("role") or "").strip()
    provider = str(form.get("provider") or "").strip()
    if role not in bot_config.ROLES:
        return _notice("Unknown chair", f'<h1>Not a chair</h1><p class="warn">'
                       f'{html.escape(role) or "Nothing"} is not one of '
                       f'{", ".join("<code>%s</code>" % r for r in bot_config.ROLES)}.</p>'
                       f'<p><a href="/">back</a></p>', 400)
    if provider not in bot_config.PROVIDERS:
        return _notice("Unknown provider", f'<h1>Not a registered provider</h1>'
                       f'<p class="warn">{html.escape(provider) or "Nothing"} is not registered. '
                       f'The registry lists '
                       f'{", ".join("<code>%s</code>" % p for p in bot_config.PROVIDERS)}.</p>'
                       f'<p><a href="/">back</a></p>', 400)

    # The model is OPTIONAL and an empty one is meaningful: it clears any pin, so the chair runs
    # the provider's own default. `set_role_model` stores the empty string and
    # `load_role_models` reads it back as absent, so "" is not a silent no-op.
    model = str(form.get("model") or "").strip()
    saved = bot_config.set_role_provider(role, provider)
    saved = bot_config.set_role_model(role, model) and saved
    if not saved:
        # REPORTED, not redirected. A redirect to a page still showing the old chair would read
        # as "it did not take" at best and be silently wrong at worst -- the same reason
        # `/archive` reports a failed write rather than bouncing.
        return _notice("Could not save", '<h1>The chair did not change</h1>'
                       '<p class="bad">Nothing was written. <code>data/</code> may not be '
                       'writable.</p><p><a href="/">back</a></p>', 500)
    label = bot_config.ROLE_INFO[role]["label"]
    ENGINE.record_write(f"/routing -- {label} -> {bot_config.PROVIDER_LABELS.get(provider, provider)}")
    return RedirectResponse("/", status_code=303)


async def set_format(request):
    """Set or clear the Best Ball / Chopped override for one league (`#442`).

    THE FIRST WRITE THIS SERVER MAKES THAT CHANGES WHAT A ROOM CONCLUDES, rather than what it
    is built from. `/add` and `/resync` fetch; `/upload` files; `/archive` and `/routing` set
    preferences. This one changes whether the Matchup room believes it has an opponent and
    whether it prices a lineup decision at all -- which is exactly why it existed only in
    `app.py` until now and why that was the defect: the toggle was reachable only from the
    surface being retired, and no served room read it.

    NO DETECTED FORMAT PASSES THROUGH HERE. Dynasty, Keeper and Redraft come from Sleeper's own
    `settings.type` and this route cannot set them -- `league_format.FORMAT_OPTIONS` is the
    whole accepted set, and posting anything else is refused rather than stored, because a
    stored label this server does not understand would reach `REMOVED_BY` as a silent no-op and
    look exactly like "no special format".
    """
    ok, form = await _csrf_ok(request)
    if not ok:
        return _notice("Refused", "<h1>Refused</h1><p class=\"bad\">This form did not carry "
                       "this server's token. Reload the page and try again.</p>", 403)
    league_id = str(form.get("league_id") or "").strip()
    choice = str(form.get("format") or "").strip()
    if not league_id:
        return _notice("No league", '<h1>No league named</h1><p class="warn">This form posted '
                       'no league id, so nothing was changed.</p><p><a href="/">back</a></p>', 400)
    if choice not in league_format.FORMAT_OPTIONS:
        return _notice("Unknown format", '<h1>Not a format this app knows</h1>'
                       f'<p class="warn">{html.escape(choice) or "Nothing"} is not one of '
                       + ", ".join("<code>%s</code>" % html.escape(f)
                                   for f in league_format.FORMAT_OPTIONS)
                       + '.</p><p><a href="/">back</a></p>', 400)
    try:
        # STANDARD CLEARS, and `set_format_override` already owns that rule -- "Pass None or
        # STANDARD to clear the override". Not re-decided here (`#126`).
        league_format.set_format_override(league_id, choice)
    except Exception:
        return _notice("Could not save", '<h1>The format did not change</h1>'
                       '<p class="bad">Nothing was written. <code>data/</code> may not be '
                       'writable.</p><p><a href="/">back</a></p>', 500)
    # `#450`: THE SECOND AXIS, ON THE SAME FORM. A league can be Chopped AND run its kicker
    # slots as pick placeholders, so this is NOT a fourth format option -- it is an independent
    # setting that happens to be set from the same panel. Posted as its own field; an absent
    # field clears it, which is what an unchecked checkbox sends.
    #
    # REFUSED RATHER THAN STORED when unknown, for `set_format_override`'s own reason: a stored
    # value this app cannot interpret reaches `placeholder_slots` as a silent no-op and looks
    # exactly like "no arrangement set".
    # `#451b`: VALIDATED AGAINST THIS LEAGUE'S OWN SLOTS, not against a fixed list. `#450`
    # accepted one arrangement token; the owner's ruling made the placeholder any position the
    # league actually has a slot for, so the accepted set is the league's own and
    # `eligible_placeholder_slots` is its one home (`#126`, `#420`).
    arrangement = str(form.get("placeholders") or "").strip() or None
    allowed = _eligible_slots(league_id)
    if arrangement is not None and arrangement not in allowed:
        return _notice("Not a slot this league has", '<h1>Not a slot this league has</h1>'
                       f'<p class="warn">{html.escape(arrangement)} is not one of '
                       + (", ".join("<code>%s</code>" % html.escape(o) for o in allowed)
                          if allowed else "this league's position slots, and it lists none")
                       + '. The format was saved; this was not.</p>'
                       f'<p><a href="/league/{html.escape(league_id)}/league">back</a></p>', 400)
    try:
        league_format.set_placeholder_arrangement(league_id, arrangement)
    except Exception:
        return _notice("Could not save", '<h1>The placeholder setting did not change</h1>'
                       '<p class="bad">The format was saved; this was not. <code>data/</code> '
                       'may not be writable.</p><p><a href="/">back</a></p>', 500)

    state = league_format.format_state(league_id)
    slots = league_format.placeholder_slots(league_id)
    ENGINE.record_write(f"/format -- {league_id} -> {state.label or 'no special format'}"
                        + (f", placeholder slots {sorted(slots)}" if slots else ""))
    return RedirectResponse(f"/league/{league_id}/league", status_code=303)


async def set_team_plan(request):
    """Set or clear what the owner is trying to do in one league (`#492`).

    THE SECOND WRITE THIS SERVER MAKES THAT IS AN OPINION RATHER THAN DATA. `/claim-standing`
    was the first. Everything else here records something measured or fetched; these two record
    what the owner thinks, and nothing on Sleeper's side can check either of them.

    AN EMPTY CHOICE CLEARS, and that is the one case worth stating: clearing is not the same as
    choosing Contending even though both price the board `balanced`. `live_source.board_mode_for`
    returns the plan beside the mode precisely so a page can tell a stated intention from an
    unstated default (`#190`), and a route that quietly turned "none" into "Contending" would
    destroy that distinction at the only point where the owner expresses it.

    REFUSED RATHER THAN STORED when unknown, for `set_format_override`'s own reason: a stored
    plan this app cannot interpret reads back as None and looks exactly like "nothing set".
    """
    ok, form = await _csrf_ok(request)
    if not ok:
        return _notice("Refused", "<h1>Refused</h1><p class=\"bad\">This form did not carry "
                       "this server's token. Reload the page and try again.</p>", 403)
    league_id = str(form.get("league_id") or "").strip()
    choice = str(form.get("plan") or "").strip() or None
    if not league_id:
        return _notice("No league", '<h1>No league named</h1><p class="warn">This form posted '
                       'no league id, so nothing was changed.</p><p><a href="/">back</a></p>', 400)
    if choice is not None and choice not in league_format.TEAM_PLANS:
        return _notice("Unknown plan", '<h1>Not a plan this app knows</h1>'
                       f'<p class="warn">{html.escape(choice)} is not one of '
                       + ", ".join("<code>%s</code>" % html.escape(pln)
                                   for pln in league_format.TEAM_PLANS)
                       + '.</p><p><a href="/">back</a></p>', 400)
    try:
        league_format.set_team_plan(league_id, choice)
    except Exception:
        return _notice("Could not save", '<h1>The plan did not change</h1>'
                       '<p class="bad">Nothing was written. <code>data/</code> may not be '
                       'writable.</p><p><a href="/">back</a></p>', 500)
    ENGINE.record_write(f"/team-plan -- {league_id} -> {choice or 'no plan set'}")
    return RedirectResponse(f"/league/{league_id}/league", status_code=303)


async def stored_board_page(request):
    """`#444b`: ONE stored board's candidates, opened by its own id.

    THE SAME STALENESS READ AS THE LIST, through `record_summary` in both, so a board cannot
    say one thing on the history page and another on its own (`#126`).

    A MISSING RECORD IS A PAGE, NOT A 404. The id travels in the URL, so a stale bookmark or a
    record deleted since the list was drawn is an ordinary outcome -- `stored_board_from`
    returns the reason and the page places it (`#187`). Returning a bare 404 would be the one
    response that says nothing about which of those happened.
    """
    fx, report, refusal, snap = _fx_for_league(request)
    if refusal is not None:
        return refusal
    lid = request.path_params["league_id"]
    board, why = ls.stored_board_from(
        snap, ENGINE.merger, lid, request.path_params["snapshot_id"],
        live_players_db_stamp=pick_synthesis.players_db_stamp(ENGINE.players_db))
    fx = dict(fx, stored_board=board, stored_board_why=why or fx.get("stored_board_why"))
    href = _room_href(lid)
    return _render(fx, report,
                   build=lambda f: HST.build_detail(
                       f, home="/", unbuilt=UNBUILT_ROOMS, room_href=href,
                       back_href=f"/league/{lid}/draft-history"))


app = Starlette(
    routes=[
        Route("/", landing),
        Route("/debug", index),
        Route("/discover", discover, methods=["POST"]),
        Route("/add", add, methods=["POST"]),
        Route("/resync", resync, methods=["POST"]),
        Route("/refresh-draft", refresh_draft, methods=["POST"]),
        Route("/archive", archive, methods=["POST"]),
        Route("/claim-standing", claim_standing_route, methods=["POST"]),
        Route("/upload", upload, methods=["POST"]),
        Route("/external-source", external_source, methods=["POST"]),
        Route("/routing", routing, methods=["POST"]),
        Route("/format", set_format, methods=["POST"]),
        Route("/team-plan", set_team_plan, methods=["POST"]),
        Route("/status", status),
        Route("/health", health),
        Route("/league/{league_id}", league),
        Route("/league/{league_id}/roster", roster),
        Route("/league/{league_id}/matchup", matchup),
        Route("/league/{league_id}/league", league_room),
        Route("/league/{league_id}/draft-room", draft_room),
        # The path is NOT chosen here. `_room_href` derives it from the room LABEL, so the
        # nav and the route cannot drift (`#365`); naming this "/audit" made the tab point
        # at a door that did not exist, and the guard said so before any render.
        Route("/league/{league_id}/import-audit", import_audit),
        Route("/league/{league_id}/decision-log", decision_log_room),
        Route("/league/{league_id}/trade-calculator", trade_calculator),
        Route("/league/{league_id}/draft-history", draft_history_room),
        Route("/league/{league_id}/draft-history/{snapshot_id}", stored_board_page),
        Route("/fixture/{name}", fixture),
        Route("/assets/{name}", asset),
        Route("/favicon.ico", favicon),
    ],
    middleware=[Middleware(GZipMiddleware, minimum_size=1024)],
)


#: A `uvicorn.run` that returns faster than this did not shut down -- it never started.
#: `#364`: on the owner's Windows laptop (Python 3.14) `python server.py` printed its banner and
#: exited 0 in well under a second, having served nothing, while `python -m uvicorn server:app`
#: on the same machine worked. **THE CAUSE IS NOT PROVEN AND IS NOT CLAIMED HERE** -- it did not
#: reproduce on this Linux container, so there is nothing measured to name. What IS known is the
#: symptom and the working invocation, and the guard below is built on the symptom alone: a run
#: this short is reported as a failure to start, with a non-zero exit, whatever the cause.
MIN_SERVE_SECONDS = 1.5


def main() -> int:
    import time

    import uvicorn
    where = "loopback only" if HOST in ("127.0.0.1", "localhost") else (
        f"*** BOUND TO {HOST} -- reachable by anything that can route to this host ***")
    print(f"Gold Wyrm on http://{HOST}:{PORT}  ({where})")
    # `#392`: the banner said "read-only" while four POST routes wrote. The owner reads this
    # line every time they start the program, and `app.py` may be running beside it.
    print(f"  WRITES on {', '.join(sorted(WRITES))} -- do not sync here and in app.py at once")
    print(f"  probe:  curl -s http://{HOST}:{PORT}/health     (does not warm the engine)")
    started = time.monotonic()
    # The IMPORT STRING, not the `app` object: this is the spelling the owner's working
    # invocation used, so it is the spelling shipped. It costs a second import of this module
    # under the name `server` (the first is `__main__`), which is why nothing at module scope
    # may do work -- `Engine()` only takes locks, and warming is lazy and per-process.
    uvicorn.run("server:app", host=HOST, port=PORT, log_level="warning")
    served = time.monotonic() - started
    if served < MIN_SERVE_SECONDS:
        print(f"\nFAILED TO START: uvicorn returned after {served:.2f}s having served nothing.")
        print("  A server that shut down cleanly ran for as long as you left it open; this did")
        print("  not run at all. Exiting non-zero so this is not mistaken for a clean stop.")
        print(f"\n  Try:  python -m uvicorn server:app --host {HOST} --port {PORT}")
        print("  and report what that prints -- it is the same app through uvicorn's own CLI.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
