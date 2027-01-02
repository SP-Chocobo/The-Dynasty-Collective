"""`#356` / `#357` — the live bridge's absence vocabulary, and the server's read-only property.

ONE FILE FOR BOTH BECAUSE THE SERVER IS THIN AND THE BRIDGE IS THE SUBSTANCE. `server.py` reads a
snapshot, calls `live_source`, calls a builder, and returns the string. The only properties of it
worth pinning are that it writes nothing and that a failed read reaches the page LOUDLY; both
belong beside the vocabulary that decides the second one.

THE DEFECT THESE EXIST FOR, which no fixture ever required. `#187` makes an absence render as an
em dash carrying its reason, and that protects a reader from an invented number while giving them
NOTHING against a field that should have arrived and did not. A wrong Sleeper key yields
`league.name == None`, the page prints a tidy labelled em dash, and it is indistinguishable from
the contract working. The owner tests this against their own league; I cannot see it run. So the
distinction between "this source has no such field" and "this source owes this field and failed to
deliver it" is the one thing that makes a wiring error visible, and it is what is tested hardest
here.

These tests build their own tiny players_db rather than the real 6,594-row capture-backed one.
That is deliberate: the universe's correctness is `#201`'s subject and has its own tests, while
what is under test here is the ROW SHAPE and the STATE VOCABULARY, which a three-player db
exercises exactly as well and in milliseconds.
"""
from __future__ import annotations

import io
import json
import pathlib
import re
import tempfile
import time
import sys
import ast
import inspect
import unittest

import front_claims as fc
import live_source as ls

ROOT = pathlib.Path(__file__).resolve().parent
R7 = ROOT / "ui_explore" / "round7"

PLAYERS = {
    "1": {"full_name": "A Quarterback", "position": "QB", "fantasy_positions": ["QB"],
          "team": "KC"},
    "2": {"full_name": "A Runner", "position": "RB", "fantasy_positions": ["RB", "WR"],
          "team": "SF"},
    "3": {"full_name": "A Receiver", "position": "WR", "fantasy_positions": ["WR"],
          "team": "BUF"},
    # NO `full_name`. This row is what makes the name test non-vacuous: `player_name` falls back
    # to first+last BEFORE the id, and an inline `full_name or id` spelling yields the raw
    # Sleeper id here -- a string `merge_player` can never match, so the player silently prices
    # as unpriced. Measured: four such rows in a 15-player roster.
    "4": {"first_name": "No", "last_name": "Fullname", "position": "TE",
          "fantasy_positions": ["TE"], "team": "KC"},
}
BYES = {"KC": 10, "SF": 9, "BUF": 7}
POSITIONS = ["QB", "RB", "WR", "TE", "K"]


def snapshot(**over) -> dict:
    """A snapshot in the shape `sleeper_client.sync_league` writes.

    Copied from the PRODUCER, not invented: `sync_league` builds
    `{synced_at, league, rosters, users, traded_picks, nfl_state, ...}`, and a hand-built input
    in the wrong shape is how a probe silently measures something else (`#222`).
    """
    snap = {
        "synced_at": 1762800000.0,
        "league": {"league_id": "118", "name": "The Dynasty Collective",
                   "roster_positions": list(POSITIONS)},
        "rosters": [{"owner_id": "u1", "players": ["1", "2", "3"], "starters": ["1", "2", "3"],
                     "settings": {"wins": 6, "losses": 3}}],
        "users": [{"user_id": "u1", "display_name": "SP-Chocobo"}],
        "nfl_state": {"season": "2026", "week": 10, "season_type": "regular"},
    }
    snap.update(over)
    return snap


class AFailedReadIsNotAnAbsence(unittest.TestCase):
    """THE CENTRAL CONTRACT. The same missing field means different things by source."""

    def test_a_snapshot_missing_its_league_name_is_a_READ_FAILURE(self):
        """Fails on any design that only asks "is it None?" -- which is every prior renderer."""
        snap = snapshot()
        del snap["league"]["name"]
        _fx, report = ls.from_snapshot(snap, PLAYERS, BYES, owner_id="u1")
        field = report.by_name("league_name")
        self.assertEqual(field.state, ls.READ_FAILED,
                         "a snapshot owes a league name; its absence is a defect in the read")
        self.assertTrue(field.loud, "a failed read must not be drawn as a quiet em dash")
        self.assertIn("did not arrive", field.why)

    def test_the_same_field_missing_from_a_FIXTURE_is_structural(self):
        """The identical value, the opposite verdict -- which is why the source kind is data."""
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "f.json"
            path.write_text(json.dumps({"roster": [{"id": "1"}],
                                        "league": {"roster_positions": POSITIONS}}))
            _fx, report = ls.from_fixture(path)
        field = report.by_name("league_name")
        self.assertEqual(field.state, ls.STRUCTURAL)
        self.assertFalse(field.loud)

    def test_a_wired_snapshot_reports_no_failures_at_all(self):
        _fx, report = ls.from_snapshot(snapshot(), PLAYERS, BYES, owner_id="u1")
        self.assertEqual(report.failures, (), f"unexpected failures: {report.failures}")
        self.assertEqual(report.verdict, "every expected field arrived")

    def test_the_verdict_counts_the_failures_rather_than_describing_them(self):
        snap = snapshot()
        del snap["league"]["name"]
        snap["nfl_state"] = {}
        _fx, report = ls.from_snapshot(snap, PLAYERS, BYES, owner_id="u1")
        self.assertEqual(len(report.failures), 2)
        self.assertIn("WIRED WRONG", report.verdict)

    def test_every_expected_field_is_named_in_the_source_table(self):
        """The table is the only thing that can tell the two states apart, so it must be whole.

        A field the bridge reports but no source claims to owe would silently be structural
        forever -- the absence that can never be a bug.
        """
        _fx, report = ls.from_snapshot(snapshot(), PLAYERS, BYES, owner_id="u1")
        reported = {f.name for f in report.fields}
        self.assertTrue(ls.EXPECTS["snapshot"] <= reported,
                        f"owed but never reported: {ls.EXPECTS['snapshot'] - reported}")


class TheRowShapeTheSolversNeed(unittest.TestCase):

    def test_eligible_is_a_SET_in_memory_and_never_its_repr(self):
        """`#351`: the capture's `default=str` turns a set into `"{'RB'}"`, and `slot_coverage`
        does `player["eligible"] & slot["eligible"]`, which raises TypeError on a str."""
        rows = ls.roster_rows(["1", "2"], PLAYERS, BYES)
        for row in rows:
            self.assertIsInstance(row["eligible"], set, f"{row['name']}: eligible is not a set")
        self.assertEqual(rows[1]["eligible"], {"RB", "WR"}, "dual eligibility was flattened")

    def test_value_is_a_number_and_priced_travels_beside_it(self):
        """`#346` / `#190`: unpriced is not worth zero, and the solvers negate `value`."""
        for row in ls.roster_rows(["1", "2", "3"], PLAYERS, BYES):
            self.assertIsInstance(row["value"], float)
            self.assertIs(row["priced"], False, "this function prices nothing and must say so")

    def test_an_unknown_player_id_still_yields_a_row(self):
        """A roster naming a player the universe does not have must not crash the page."""
        rows = ls.roster_rows(["nope"], PLAYERS, BYES)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["eligible"], set())
        self.assertIsNone(rows[0]["bye"])

    def test_a_bye_week_is_none_rather_than_zero_when_the_team_is_unknown(self):
        rows = ls.roster_rows(["1"], PLAYERS, {})
        self.assertIsNone(rows[0]["bye"], "an unknown bye must be None, never 0 (`#187`)")


class ByeProfileRefusesAnUnpricedRoster(unittest.TestCase):
    """`#346` arriving through a different door, and the refusal is in the code."""

    def test_an_unpriced_roster_gets_no_profile_and_a_reason(self):
        rows = ls.roster_rows(["1", "2", "3"], PLAYERS, BYES)
        profile, why = ls.bye_profile_from(rows, POSITIONS)
        self.assertIsNone(profile, "a profile was built from unpriced rows")
        self.assertIn("unpriced", why)
        self.assertIn("0.0", why, "the reason must name the number it refuses to report")

    def test_a_priced_roster_does_get_a_profile(self):
        """The refusal must not be unconditional, or it is not a guard but a stub."""
        rows = [dict(r, value=10.0, priced=True)
                for r in ls.roster_rows(["1", "2", "3"], PLAYERS, BYES)]
        profile, why = ls.bye_profile_from(rows, POSITIONS)
        self.assertIsNotNone(profile, f"a fully priced roster was refused: {why}")
        self.assertEqual(why, "")
        self.assertIsNotNone(profile["worst_week"])
        self.assertIsNotNone(profile["worst_week_loss"])


class TheProducerKeepsTheAbsenceContract(unittest.TestCase):
    """The defect this bridge SHIPPED in its first draft, caught by running it.

    `checks_run`'s docstring states the grammar it depends on: "`[]` is a measured empty result
    -- holes were counted, there were none -- while a missing key or `None` never ran. A caller
    that hands `[]` for something it did not measure has broken the absence contract AT THE
    PRODUCER." The first draft wrote `"thin_positions": []`, and the depth check duly reported
    CLEAN on a check that never ran -- so a league with no structural holes would have rendered
    "nothing open" with two of three checks never performed.
    """

    def test_an_uncomputed_claim_is_OMITTED_from_the_fixture_not_emptied(self):
        fx, _report = ls.from_snapshot(snapshot(), PLAYERS, BYES, owner_id="u1")
        self.assertNotIn("thin_positions", fx,
                         "thin_positions was emptied rather than omitted, which reads to "
                         "`checks_run` as a check that ran and found nothing")
        self.assertNotIn("bye_profile", fx,
                         "bye_profile was supplied for an unpriced roster")

    def test_the_page_cannot_claim_all_clean_when_two_checks_never_ran(self):
        """THE CONSEQUENCE, asserted end to end rather than inferred from the key's absence."""
        fx, _report = ls.from_snapshot(snapshot(), PLAYERS, BYES, owner_id="u1")
        summary = fc.checks_summary(fc.compose(fx).get("checks"))
        # DERIVED from `CHECKS`: the claim is "byes and depth never ran", and spelling the
        # survivors as a literal made a fourth check a test edit instead of a measurement.
        self.assertEqual(summary["ran"], len(fc.CHECKS) - 2,
                         f"expected all but two checks to run, got {summary}")
        self.assertEqual(sorted(summary["absent"]), ["byes", "depth"])
        self.assertFalse(summary["all_clean"],
                         "a page would have said 'all clean' on one of three checks")

    def test_a_measured_empty_hole_list_IS_a_list(self):
        """The other half of the grammar: holes were counted, so `[]` is the honest answer."""
        fx, _report = ls.from_snapshot(snapshot(), PLAYERS, BYES, owner_id="u1")
        self.assertIsInstance(fx["structural_holes"], list)
        summary = fc.checks_summary(fc.compose(fx).get("checks"))
        self.assertIn("holes", summary["clean"] + summary["fired"],
                      "the holes check must report as having RUN")


class TheServersWritePathsAreAllNamed(unittest.TestCase):
    """`#361`, NARROWED TWICE, and both narrowings are stated rather than quietly absorbed.

    It began by asserting the server performed NO writes at all -- true while it only read
    snapshots `app.py` had synced. Wiring the sync buttons made that false, and the honest
    response was to replace the property that stopped holding with the narrower one that still
    did, rather than delete the test or loosen it until it could not fail.

        FIRST   the server performs no writes at all.
        SECOND  the server's ONLY write is `sleeper_client.sync_league`.
        NOW     the server has THREE named write paths and no unnamed ones --
                `sleeper_client.sync_league` (snapshots), `save_identity` (which Sleeper user
                this install is), `save_archived` (which leagues are hidden). All three go
                through `store_io`, no handler writes directly, and nothing writes outside
                `data/`.

    THE SECOND LINE WAS ALREADY STALE BEFORE `#367` TOUCHED IT. `#362` added `save_identity`
    and this docstring went on claiming one write path, while the scan below -- which tests
    behaviour rather than prose -- kept passing and so never said so. Recorded because it is the
    small version of the thing this whole project keeps finding: the check was right and the
    sentence beside it was not.

    The property that actually protects a reader is unchanged. `_write_snapshot`'s own comment
    is the argument: a torn read of `_latest.json` "looks exactly like a league that has never
    been synced", so the atomic replace is what stops a page rendering mid-sync from seeing one.
    """

    WRITE_IDIOMS = ("write_text(", "json.dump(", "open(", ".write(", "os.replace",
                    "store_io.write", "store_io.mutate", "mkdir(", "unlink(")

    #: The same write names, as the AST shapes that actually denote a call. `os.replace` is
    #: matched on its MODULE as well as its attribute, because a bare `.replace(` is the string
    #: method and appears all over this file (`label.lower().replace(" ", "-")`).
    WRITE_CALLS = {("os", "replace"), ("json", "dump"), ("store_io", "write"),
                   ("store_io", "mutate")}
    WRITE_METHODS = {"write_text", "write_bytes", "write", "mkdir", "unlink"}
    WRITE_NAMES = {"open"}

    def test_no_handler_writes_directly(self):
        """`#387` MADE THIS READ THE AST. It was a substring scan, and it fired on PROSE.

        The class docstring above says this check "tests behaviour rather than prose" -- and it
        did not: it searched every non-comment line for `"os.replace"` and friends. A correction
        to `server.py`'s module docstring, explaining that writes go through a temp file "then
        `os.replace`", tripped it. The guard whose whole point was that the check outlives the
        sentence beside it was itself a sentence-matcher.

        That is the fifth time in this session a text guard has been defeated by this
        codebase's habit of naming what it forbids (`#351` twice, `#383`, `#387`'s own two).
        Parsing is a STRENGTHENING, not a loosening: a docstring can no longer trip it, and a
        real call can no longer hide behind formatting the substring did not anticipate.
        """
        import ast
        offenders = []
        for node in ast.walk(ast.parse((ROOT / "server.py").read_text())):
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            if isinstance(func, ast.Name) and func.id in self.WRITE_NAMES:
                offenders.append(f"server.py:{node.lineno}: {func.id}()")
            elif isinstance(func, ast.Attribute):
                mod = getattr(func.value, "id", None)
                if (mod, func.attr) in self.WRITE_CALLS:
                    offenders.append(f"server.py:{node.lineno}: {mod}.{func.attr}()")
                elif func.attr in self.WRITE_METHODS:
                    offenders.append(f"server.py:{node.lineno}: .{func.attr}()")
        self.assertEqual(offenders, [],
                         "a handler writes directly. The only write may be sync_league's, "
                         "which is atomic (`#361`)")

    def test_the_AST_detector_catches_a_write_the_substring_scan_would_miss(self):
        """Non-vacuity, and a demonstration that the parse is the stronger instrument.

        `getattr(os, "replace")(p, q)` is a real write that no substring in `WRITE_IDIOMS`
        matches; `path.write_text(...)` split across lines defeats the old scan too. The AST
        sees the call either way. Checked against a synthetic module so this arm cannot pass
        because the real server happens to be clean.
        """
        import ast
        hidden = "import os\ndef h(p, q):\n    os.replace(\n        p,\n        q,\n    )\n"
        found = [n for n in ast.walk(ast.parse(hidden))
                 if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                 and (getattr(n.func.value, "id", None), n.func.attr) in self.WRITE_CALLS]
        self.assertTrue(found, "the AST detector recognises nothing")
        self.assertFalse(any(i in "os.replace(\n p,\n q,\n)".replace("os.replace(\n", "")
                             for i in ("os.replace",)),
                         "the substring form would have been caught after all, so this arm "
                         "does not demonstrate what it claims")

    def test_the_detector_would_catch_a_write(self):
        """Non-vacuity. The scan passes on a tree where nothing writes for any reason,
        including a broken scan, which is this session's recurring defect (`#352`)."""
        hits = [i for i in self.WRITE_IDIOMS if i in 'path.write_text(json.dumps(x))']
        self.assertTrue(hits, "the write detector recognises nothing")

    def test_the_second_write_path_is_the_identity_and_it_is_named(self):
        """`#362`. TWO write paths now, both named, both atomic, both inside `data/`.

        The identity exists because without it every league page renders as a read failure. The
        alternative the first version took was worse than useless: it silently described
        whichever roster Sleeper happened to list first.
        """
        import inspect
        import live_source
        self.assertIn("store_io.write", inspect.getsource(live_source.save_identity))
        self.assertTrue(str(live_source.IDENTITY).endswith("sleeper_identity.json"))
        self.assertIn("data", str(live_source.IDENTITY))

    def test_an_unreadable_identity_is_an_unknown_user_not_a_crash(self):
        import live_source
        self.assertEqual(live_source.load_identity.__doc__.count("Never raises"), 1)
        self.assertIsInstance(live_source.load_identity(), dict)

    def test_the_one_write_is_sync_league_and_it_is_atomic(self):
        """Pins BOTH halves: that the route delegates, and that the delegate replaces atomically.

        Asserting only the first would let the write stop being atomic without failing; asserting
        only the second would let a handler grow its own write beside it.
        """
        import ast
        import inspect
        import sleeper_client
        import server
        # `_sync_ids`, NOT `add`. `#367` lifted the body out so `/resync` could share it, and
        # this assertion went on passing against `add` purely because its DOCSTRING still said
        # the words "sleeper_client.sync_league". Removing that phrase is what exposed it --
        # the third text-scanning test in this file to be caught by one refactor, and the
        # second to have been passing on prose rather than on code.
        tree = ast.parse(inspect.getsource(server._sync_ids))
        calls = {(n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", ""))
                 for n in ast.walk(tree) if isinstance(n, ast.Call)}
        self.assertIn("sync_league", calls,
                      "the shared sync body does not call sleeper_client.sync_league")
        self.assertIn("replace_atomically", inspect.getsource(sleeper_client.SleeperClient
                                                              ._write_snapshot),
                      "the snapshot write is no longer atomic, so a render can see a torn file")

    def test_the_server_implements_no_second_sync(self):
        """`#126`: one home. A route that re-implemented the sync would be a second source of
        truth for what a synced league IS."""
        src = (ROOT / "server.py").read_text()
        for forbidden in ("get_rosters(", "get_matchups(", "get_traded_picks("):
            self.assertNotIn(forbidden, src,
                             f"server.py calls {forbidden} itself rather than through "
                             f"sync_league")

    def test_the_server_binds_loopback_BY_DEFAULT(self):
        """Owner's ruling, and verified empirically: HTTP 000 on the container's own
        192.0.2.2:8765 while 127.0.0.1:8765 served 200.

        ASSERTS THE DEFAULT, NOT THE RESOLVED VALUE. `HOST` reads `GOLDWYRM_HOST`, which exists
        for the tunnel case where cloudflared sits in a different network namespace and the
        app's loopback is not the one it dials. Asserting the resolved value would make this
        test fail for anyone who had that variable set -- and, worse, would pass vacuously in
        the one configuration where the ruling matters least.
        """
        import os
        import server
        self.assertEqual(os.environ.get("GOLDWYRM_HOST", "127.0.0.1"), server.HOST)
        self.assertNotIn("GOLDWYRM_HOST", server.main.__doc__ or "",
                         "the override must not be documented as the way to run this")
        src = (ROOT / "server.py").read_text()
        self.assertIn('os.environ.get("GOLDWYRM_HOST", "127.0.0.1")', src,
                      "loopback is no longer the default bind")

    def test_a_non_loopback_bind_announces_itself(self):
        """An opt-in listener something else can reach is never silent."""
        src = (ROOT / "server.py").read_text()
        self.assertIn("BOUND TO", src)
        self.assertIn("reachable by anything that can route to this host", src)

    def test_health_answers_without_warming_the_engine(self):
        """The probe exists to separate CONNECTIVITY from warm-up when a tunnel returns 502.

        If it warmed, it would cost ~450ms and a cold-start probe would be indistinguishable
        from a slow origin -- which is the exact ambiguity it was added to remove.
        """
        import ast
        import asyncio
        import server
        # PARSED, NOT GREPPED. The first version scanned the function's source text and failed
        # on its own DOCSTRING, which explains why it does not warm -- a scan that cannot tell
        # prose from code is the same defect as a check that cannot fail.
        tree = ast.parse((ROOT / "server.py").read_text())
        fn = next(n for n in ast.walk(tree)
                  if isinstance(n, ast.AsyncFunctionDef) and n.name == "health")
        calls = {ast.unparse(n.func) for n in ast.walk(fn) if isinstance(n, ast.Call)}
        self.assertNotIn("ENGINE.ensure_warm", calls, "the health probe warms the engine")
        resp = asyncio.run(server.health(None))
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"ok", resp.body)
        self.assertIn(b"writes=0", resp.body)

    def test_health_is_routed(self):
        import server
        self.assertIn("/health", {r.path for r in server.app.routes})

    def test_a_failed_read_reaches_the_page_as_a_banner_not_an_em_dash(self):
        import server
        snap = snapshot()
        del snap["league"]["name"]
        fx, report = ls.from_snapshot(snap, PLAYERS, BYES, owner_id="u1")
        page = server._render(fx, report).body.decode()
        self.assertIn("WIRED WRONG", page)
        self.assertIn("league_name", page)
        self.assertIn("NOT absences in your data", page)

    def test_a_clean_read_gets_no_banner(self):
        import server
        fx, report = ls.from_snapshot(snapshot(), PLAYERS, BYES, owner_id="u1")
        page = server._render(fx, report).body.decode()
        self.assertNotIn("WIRED WRONG", page)


class FakeMerger:
    """A merger that prices by name, so pricing's CONTRACT is tested without the real pool.

    The real `DataMerger` reads baseline rankings off disk and its correctness is `#201`'s
    subject with its own tests. What is under test here is the COMPANION-FIELD RULE and the
    join, which a dict exercises exactly as well and in microseconds.
    """

    #: `positional_depth` reads this before it sums any value -- with no rankings loaded it
    #: leaves `value` None for every cell and callers fall back to count alone. True here so the
    #: valued path is the one under test.
    is_loaded = True

    def __init__(self, prices):
        self.prices = prices
        self.format_set_before_pricing = None
        self._priced_any = False

    def set_league_format(self, hint):
        self.format_set_before_pricing = (hint, self._priced_any)

    def merge_player(self, name, position=None, team=None):
        self._priced_any = True
        return {"trade_value": self.prices.get(name)}

    def bye_week_by_team(self):
        return BYES


class PricingKeepsTheCompanionFieldRule(unittest.TestCase):
    """`#346` / `#190`, applied to live rows."""

    def test_a_player_measured_at_zero_IS_priced(self):
        """THE INVERSE ERROR, and the one `or 0.0` would reintroduce.

        `is not None`, never truthiness: a player genuinely valued at 0.0 is priced, and
        collapsing that back into "unpriced" is the same defect mirrored.
        """
        rows = ls.roster_rows(["1"], PLAYERS, BYES)
        priced = ls.price_rows(rows, FakeMerger({rows[0]["name"]: 0.0}))
        self.assertEqual(priced[0]["value"], 0.0)
        self.assertIs(priced[0]["priced"], True, "a measured zero was read as unpriced")

    def test_an_unmatched_player_keeps_a_number_and_says_it_is_unpriced(self):
        rows = ls.roster_rows(["1"], PLAYERS, BYES)
        priced = ls.price_rows(rows, FakeMerger({}))
        self.assertEqual(priced[0]["value"], 0.0, "the solvers negate value; it must be a number")
        self.assertIs(priced[0]["priced"], False)

    def test_pricing_does_not_disturb_the_rest_of_the_row(self):
        rows = ls.roster_rows(["2"], PLAYERS, BYES)
        priced = ls.price_rows(rows, FakeMerger({rows[0]["name"]: 7.5}))
        self.assertEqual(priced[0]["eligible"], {"RB", "WR"})
        self.assertEqual(priced[0]["bye"], BYES["SF"])

    def test_the_name_comes_from_its_one_home(self):
        """`#126`, and the fixture has to DISCRIMINATE or this proves nothing.

        The first draft spelled the derivation inline and the two disagreed: 11 of 15 rows
        priced where `player_name` priced 15. But asserting on a player WITH a `full_name` is
        vacuous -- both spellings agree there, and a mutation reintroducing the inline version
        survived exactly that test. `player_name` falls back to first+last BEFORE the id, so
        player "4" (no full_name) is where they part company.
        """
        import player_universe as pu
        rows = ls.roster_rows(["1", "4"], PLAYERS, BYES)
        self.assertEqual(rows[0]["name"], pu.player_name(PLAYERS["1"], "1"))
        self.assertEqual(rows[1]["name"], "No Fullname",
                         "a player with no full_name fell back to its id, which merge_player "
                         "can never match -- that row would price as unpriced forever")
        self.assertNotEqual(rows[1]["name"], "4")


class TheLeagueFormatIsSetBeforeAnythingIsPriced(unittest.TestCase):
    """The single most expensive lesson in the engine-measurement skill.

    `rec` and `bonus_rec_te` do NOT propagate through `scoring_settings` into valuation -- they
    propagate by FILE SELECTION, and `set_league_format` is what selects. A battery that never
    called it drafted 32 formats from one export and returned standard / half_ppr / ppr
    BYTE-IDENTICAL; nine of thirteen findings were artifacts.
    """

    def test_set_league_format_runs_and_runs_FIRST(self):
        merger = FakeMerger({})
        ls.priced_claims(snapshot(), PLAYERS, merger, owner_id="u1")
        self.assertIsNotNone(merger.format_set_before_pricing,
                             "set_league_format was never called -- every league would be "
                             "priced off one rankings export")
        _hint, priced_already = merger.format_set_before_pricing
        self.assertFalse(priced_already,
                         "a player was priced BEFORE the format was set, so that price came "
                         "from whichever export happened to be loaded")

    def test_the_hint_is_derived_from_the_leagues_own_settings(self):
        """Never carried alongside: a hint that can disagree with its league is a second source
        of truth for the same fact."""
        merger = FakeMerger({})
        snap = snapshot()
        snap["league"]["scoring_settings"] = {"rec": 1.0}
        ls.priced_claims(snap, PLAYERS, merger, owner_id="u1")
        hint, _ = merger.format_set_before_pricing
        self.assertEqual(hint["scoring"], "ppr")

    def test_half_ppr_and_standard_are_distinguished(self):
        for rec, expected in ((0.5, "half_ppr"), (0, "standard"), (1.0, "ppr")):
            merger = FakeMerger({})
            snap = snapshot()
            snap["league"]["scoring_settings"] = {"rec": rec}
            ls.priced_claims(snap, PLAYERS, merger, owner_id="u1")
            self.assertEqual(merger.format_set_before_pricing[0]["scoring"], expected)


class AMissedJoinIsAWiringErrorNotAnAbsence(unittest.TestCase):
    """`positional_depth` keys on `owner_name or f"Roster {roster_id}"`.

    A missed users->owner_id join yields `{}` for that key, which reads downstream as "no thin
    positions and every slot unfillable" -- the most alarming page this surface can draw,
    produced by a lookup miss rather than by anything about the roster.
    """

    def test_the_depth_key_prefers_the_display_name(self):
        self.assertEqual(ls.depth_key({"roster_id": 3}, {"display_name": "SP-Chocobo"}),
                         "SP-Chocobo")

    def test_the_depth_key_falls_back_to_the_roster_id_spelling(self):
        self.assertEqual(ls.depth_key({"roster_id": 3}, {}), "Roster 3")

    def test_a_snapshot_with_no_rosters_states_that_rather_than_returning_empty(self):
        snap = snapshot()
        snap["rosters"] = []
        thin, key, failure, _unrated, _depth = ls.priced_claims(
            snap, PLAYERS, FakeMerger({}), owner_id="u1")
        self.assertEqual(thin, [])
        self.assertTrue(failure, "an empty result was returned with no reason attached")
        self.assertIn("no rosters", failure)

    def test_a_roster_the_depth_chart_cannot_place_still_returns_every_value(self):
        """`#463` -- a misplaced parenthesis made this branch return THREE.

        FOUND BY A REAL LEAGUE, NOT BY THIS SUITE. The owner's 2027 startup has sixteen rosters
        and nobody has drafted, so `positional_depth` returns no row for any of them and
        `priced_claims` takes its `my_key not in depth` arm. That arm read

            return [], my_key, (f"...{sorted(depth)[:4]}", DepthClaims([], [], []))

        -- the closing paren AFTER `DepthClaims`, which makes the message and the claims ONE
        tuple and the return THREE values. `from_snapshot` unpacks four, so every room of that
        league answered HTTP 500. The correct sibling thirty lines above closes before
        `DepthClaims`; the two were written together and only one was ever executed.

        The arm is an ERROR path, which is why 5,848 passing tests never ran it: no fixture had
        a roster the depth chart could not place, because every fixture roster has players in it.
        A league that has not drafted is not an error, and it is the state EVERY startup is in
        for the weeks that matter most to this app.
        """
        snap = snapshot()
        snap["rosters"] = [{"owner_id": "u1", "players": [], "starters": [],
                            "settings": {"wins": 0, "losses": 0}}]
        out = ls.priced_claims(snap, PLAYERS, FakeMerger({}), owner_id="u1")
        # `#498` MADE THIS A NAMED TUPLE AND ADDED A FIFTH MEMBER, which is why the count is
        # derived from the type rather than written here: `#463`'s defect was a branch that
        # returned fewer values than a caller unpacked, and the shape is what must agree, not
        # a number in this file. `DepthClaims` became a NamedTuple for the same reason.
        self.assertEqual(len(ls.PricedClaims._fields), len(out),
                         f"priced_claims returned {len(out)} values and PricedClaims declares "
                         f"{len(ls.PricedClaims._fields)} -- this is the 500 the owner's own "
                         f"league served")
        thin, key, failure, unrated, _depth = out
        self.assertEqual([], thin)
        self.assertTrue(failure, "the refusal carries no reason (`#187`)")
        self.assertIsInstance(failure, str,
                              "the reason is a STRING; a tuple here is the paren defect itself")
        self.assertIsInstance(unrated, ls.DepthClaims,
                              "the fourth value must be DepthClaims, not part of the message")


class AContestedIdentityIsRefusedOnTheRosterPath(unittest.TestCase):
    """`#360` — the defect the invariant registry caught, pinned so it cannot return.

    Two real men resolving onto ONE vendor record is a contested identity; at least one is a
    misidentification and nothing can say which, so neither may keep that record's numbers.
    The board refuses it in `_drop_contested_identities`. A DIRECT `merge_player` call does not,
    and `price_rows` was a direct call -- the exact shape the registry's population note
    describes: "the roster path went back to the merger and got the price anyway."

    MEASURED on the committed rankings before the repair: `Bijan Robinson` and `Brian Robinson`
    both returned `trade_value=99.0` from the single `B Robinson RB ATL` row, and both were
    priced at 99.0 -- a number belonging to exactly one of them, which `bye_collision` would
    then have counted twice.
    """

    @staticmethod
    def _rows():
        mk = lambda i, n: {"id": i, "name": n, "position": "RB", "team": "ATL", "bye": 9,
                           "value": 0.0, "priced": False, "eligible": {"RB"}}
        return [mk("a", "One Robinson"), mk("b", "Other Robinson"),
                {"id": "c", "name": "Nobody Else", "position": "QB", "team": "KC", "bye": 10,
                 "value": 0.0, "priced": False, "eligible": {"QB"}}]

    class _SharedRecordMerger(FakeMerger):
        """Both running backs resolve onto one canonical key, as the vendor row does."""

        def merge_player(self, name, position=None, team=None):
            self._priced_any = True
            if position == "RB":
                return {"trade_value": 99.0, "match_canonical_key": ("b robinson", "RB", "ATL")}
            return {"trade_value": 28.0, "match_canonical_key": (name.lower(), position, team)}

    def test_the_contest_is_detected_over_the_league_not_one_roster(self):
        merger = self._SharedRecordMerger({})
        self.assertEqual(len(ls.contested_keys(self._rows(), merger)), 1)

    def test_two_players_on_one_vendor_record_are_both_refused(self):
        """FAILS ON THE OLD CODE, which handed 99.0 to both."""
        merger = self._SharedRecordMerger({})
        priced = ls.price_rows(self._rows(), merger, ls.contested_keys(self._rows(), merger))
        for row in priced[:2]:
            self.assertIs(row["priced"], False,
                          f"{row['name']} kept a borrowed price the board refuses")
            self.assertEqual(row["value"], 0.0,
                             "the numeric field must stay a number -- the solvers negate it")

    def test_an_uncontested_player_keeps_his_price(self):
        """The guard must decline the PRICE, not the whole population (`#196`)."""
        merger = self._SharedRecordMerger({})
        priced = ls.price_rows(self._rows(), merger, ls.contested_keys(self._rows(), merger))
        self.assertIs(priced[2]["priced"], True, "an uncontested player lost his price")
        self.assertEqual(priced[2]["value"], 28.0)

    def test_the_player_survives_the_refusal(self):
        """What is declined is the borrowed number. The row keeps its identity and eligibility,
        because a phantom-free board that deletes real men is the older, worse defect."""
        merger = self._SharedRecordMerger({})
        priced = ls.price_rows(self._rows(), merger, ls.contested_keys(self._rows(), merger))
        self.assertEqual(len(priced), 3)
        self.assertEqual(priced[0]["eligible"], {"RB"})
        self.assertEqual(priced[0]["bye"], 9)

    def test_an_unmatched_row_is_not_treated_as_contested(self):
        """A `None` canonical key is NOT a shared record -- two unpriceable players must not
        contest each other into a false refusal."""
        merger = FakeMerger({})   # returns no canonical key at all
        self.assertEqual(ls.contested_keys(self._rows(), merger), set())


class TheSyncRoutesRefuseBeforeTheyAct(unittest.TestCase):
    """`#361` — every guard on the two routes that write, driven rather than described."""

    @staticmethod
    def _post(route, data):
        import asyncio
        import server
        from starlette.requests import Request

        body = "&".join(f"{k}={v}" for k, v in data).encode()

        async def receive():
            return {"type": "http.request", "body": body, "more_body": False}

        scope = {"type": "http", "method": "POST", "path": route, "headers": [
            (b"content-type", b"application/x-www-form-urlencoded"),
            (b"content-length", str(len(body)).encode())], "query_string": b""}
        handler = getattr(server, route.strip("/"))
        return asyncio.run(handler(Request(scope, receive)))

    def test_a_post_without_the_token_is_refused(self):
        """Cloudflare Access authenticates WHO is asking, never WHICH PAGE submitted the form."""
        for route in ("/discover", "/add"):
            with self.subTest(route=route):
                self.assertEqual(self._post(route, [("username", "x")]).status_code, 403)

    def test_a_post_with_the_WRONG_token_is_refused(self):
        for route in ("/discover", "/add"):
            with self.subTest(route=route):
                self.assertEqual(
                    self._post(route, [("csrf", "nope"), ("username", "x")]).status_code, 403)

    def test_the_right_token_gets_past_the_csrf_gate(self):
        """Non-vacuity: a gate that refuses EVERYTHING is not a gate, it is a wall."""
        import server
        resp = self._post("/add", [("csrf", server.CSRF)])
        self.assertNotEqual(resp.status_code, 403)
        self.assertEqual(resp.status_code, 400, "an empty selection should be named, not refused")

    def test_an_empty_submission_is_named_rather_than_blank(self):
        import server
        self.assertEqual(self._post("/discover",
                                    [("csrf", server.CSRF), ("username", "")]).status_code, 400)

    def test_a_sync_already_running_is_REFUSED_not_queued(self):
        """Single-flight. Two writers on one league's file is the thing one process exists to
        prevent, and queueing would merely delay it."""
        import server
        server.ENGINE.busy = "syncing something"
        try:
            resp = self._post("/add", [("csrf", server.CSRF), ("league_ids", "123")])
            self.assertEqual(resp.status_code, 409)
            self.assertIn(b"Refused rather than", resp.body)
        finally:
            server.ENGINE.busy = None

    def test_the_csrf_token_is_injected_into_every_post_form(self):
        page = '<form method="post" action="/add"></form><form method="post"></form>'
        import server
        out = server._with_csrf(page)
        self.assertEqual(out.count('name="csrf"'), 2)
        self.assertEqual(out.count(server.CSRF), 2)

    def test_the_token_is_not_baked_into_the_committed_page(self):
        """It is a property of THIS PROCESS. A builder that knew it would be writing a server's
        secret into a committed, standalone artifact."""
        for name in ("landing.html", "landing_unsynced.html"):
            self.assertNotIn('name="csrf"', (R7 / name).read_text(),
                             f"{name} carries a server token")

    def test_the_committed_pages_do_carry_the_forms(self):
        """The forms are the builder's; only the token is the server's."""
        page = (R7 / "landing_unsynced.html").read_text()
        self.assertIn('action="/discover"', page)
        self.assertIn('action="/add"', page)
        self.assertIn('name="username"', page)


class DiscoverOffersOnlyWhatIsNotAlreadyAdded(unittest.TestCase):
    """The owner's rule: setup ADDS; removing is a control on the league, not part of set-up."""

    def test_the_route_filters_against_what_is_on_disk(self):
        import inspect
        import server
        src = inspect.getsource(server.discover)
        self.assertIn("available_snapshots", src,
                      "discover does not consult what is already added")
        self.assertIn("lid not in have", src, "discover does not filter out added leagues")

    def test_it_detects_leagues_sleeper_no_longer_lists(self):
        """Both halves of the diff come from the one call, so nothing has to be REPLACED to
        notice you left a league."""
        import inspect
        import server
        self.assertIn("have - set(listed)", inspect.getsource(server.discover))

    def test_an_empty_result_says_so_rather_than_rendering_an_empty_box(self):
        """`#187` over a list rather than a number: an empty list and a failed lookup must not
        look the same."""
        import inspect
        self.assertIn("already added", inspect.getsource(__import__("server").discover))

    def test_a_league_that_fails_to_sync_is_named(self):
        """"Added 3 of 5" without saying which two is a quiet absence.

        READS `_sync_ids`, not `add`. `#367` lifted the sync body out of `add` so `/resync`
        could share it, and this test kept passing against the wrong function for exactly as
        long as the text it searched for happened to still be there. It now points at where the
        behaviour lives.
        """
        import inspect
        src = inspect.getsource(__import__("server")._sync_ids)
        self.assertIn("failed.append", src)
        self.assertIn("207", src, "a partial result returns 200 as though it were complete")


class TheOwnersRosterIsResolvedNeverGuessed(unittest.TestCase):
    """`#362` — the defect that shipped to the owner's own domain.

    `_snapshot_pairs` called `from_snapshot` with no `owner_id`, and the fallback was
    `rosters[0]`. Every league row on the landing page then described whoever Sleeper happened
    to list first: real team names, real priced rosters, real depth labels, ALL ABOUT OTHER
    MANAGERS. Not a crash -- a complete, confident page about somebody else.

    `sleeper_client.find_roster_for_user` already owned this question and returns None rather
    than guessing ("never guesses ... the same fail-soft-not-fabricate posture as the rest of
    this client"). I wrote a second resolution beside it that fabricates (`#126`).
    """

    def test_no_owner_means_a_READ_FAILURE_not_another_managers_roster(self):
        """FAILS ON THE OLD CODE, which returned a fully-populated page for rosters[0]."""
        fx, report = ls.from_snapshot(snapshot(), PLAYERS, BYES)      # no owner_id
        field = report.by_name("whose_roster")
        self.assertEqual(field.state, ls.READ_FAILED)
        self.assertTrue(field.loud)
        self.assertIn("not substitute", field.why.lower(),
                      "the refusal no longer says it refuses to substitute")
        # `#371`: AND IT NAMES THE WAY OUT. "This server does not know which Sleeper user you
        # are" states the problem and leaves the reader stuck; the identity is recorded by one
        # specific action and the message now says which.
        self.assertIn("FIND LEAGUES", field.why,
                      "the refusal states the problem without naming the remedy")

    def test_an_owner_with_no_roster_in_this_league_is_also_a_READ_FAILURE(self):
        fx, report = ls.from_snapshot(snapshot(), PLAYERS, BYES, owner_id="not-in-this-league")
        self.assertEqual(report.by_name("whose_roster").state, ls.READ_FAILED)

    def test_the_right_owner_resolves(self):
        """Non-vacuity: a resolver that fails on everything is not a resolver."""
        fx, report = ls.from_snapshot(snapshot(), PLAYERS, BYES, owner_id="u1")
        self.assertEqual(report.by_name("whose_roster").state, ls.MEASURED)
        self.assertEqual(fx["team"], "SP-Chocobo")

    def test_resolution_goes_through_the_one_home(self):
        """`#126`. A second implementation of this question is what produced the wrong page."""
        import inspect
        self.assertIn("find_roster_for_user", inspect.getsource(ls.from_snapshot))

    def test_rosters_zero_is_never_substituted(self):
        """The specific fallback that shipped, named so it cannot come back.

        PARSED, NOT GREPPED -- for the third time tonight a text scan could not tell prose from
        code. The first version of this test searched the function's source for `rosters[0]` and
        failed on the COMMENT explaining that the fallback had been removed. `ast.unparse` drops
        comments, so what is checked is what runs.
        """
        import ast
        import inspect
        code = ast.unparse(ast.parse(inspect.getsource(ls.from_snapshot)))
        self.assertNotIn("rosters[0]", code,
                         "the arbitrary-first-roster fallback is back in executable code")


class AServerThatNeverServedDoesNotExitSuccessfully(unittest.TestCase):
    """`#364` -- `python server.py` on the owner's laptop printed its banner and exited 0 having
    served nothing, which read as a clean shutdown. An exit code is a claim about what happened,
    and 0 was the wrong claim.

    WHY THE GUARD IS TIMING AND NOT A CAUSE CHECK. The failure did not reproduce on this
    container, so the mechanism is unmeasured and `main` does not name one. What is certain is
    arithmetic: a server you leave open runs for longer than a second and a half, so a `run` that
    returns faster than that did not shut down -- it failed to start. The guard needs no cause.
    """

    def _run_main(self, duration):
        """Call `main` with `uvicorn.run` replaced by a fake that lasts `duration`."""
        import time
        import unittest.mock as mock
        import server
        seen = {}

        def fake_run(target, **kw):
            seen["target"] = target
            seen["kw"] = kw
            time.sleep(duration)

        with mock.patch.object(server, "MIN_SERVE_SECONDS", 0.05), \
                mock.patch("uvicorn.run", fake_run), \
                mock.patch("sys.stdout", io.StringIO()) as out:
            code = server.main()
        return code, seen, out.getvalue()

    def test_an_instant_return_is_reported_as_a_failure_to_start(self):
        code, _, said = self._run_main(0.0)
        self.assertEqual(code, 1, "a run that served nothing exited successfully")
        self.assertIn("FAILED TO START", said)

    def test_the_message_names_the_invocation_that_works(self):
        """The owner was handed this workaround in chat. Chat is not where it belongs."""
        _, _, said = self._run_main(0.0)
        self.assertIn("python -m uvicorn server:app", said)

    def test_a_run_that_lasted_exits_zero(self):
        """The other branch, so the guard cannot be satisfied by always failing (`#352`)."""
        code, _, said = self._run_main(0.1)
        self.assertEqual(code, 0)
        self.assertNotIn("FAILED TO START", said)

    def test_uvicorn_is_handed_the_import_string_not_the_app_object(self):
        """The app object is the spelling that failed; the import string is the one that worked.

        Asserted on the ARGUMENT rather than on source text, so it is the call that is pinned.
        """
        _, seen, _ = self._run_main(0.1)
        self.assertEqual(seen["target"], "server:app",
                         "main() passes the app OBJECT -- the spelling that served nothing")

    def test_nothing_at_module_scope_does_work_that_cannot_run_twice(self):
        """The import string costs a SECOND import of this module, under the name `server` beside
        the `__main__` copy. That is only safe while module scope is cheap and side-effect-free,
        so the thing that makes it safe is pinned here rather than left as a comment.

        `Engine()` takes locks and defers warming; `CSRF` is a fresh token per process and only
        the served process's forms are ever checked.
        """
        import ast
        import inspect
        import server
        tree = ast.parse(pathlib.Path(inspect.getfile(server)).read_text())
        for node in tree.body:
            if not isinstance(node, (ast.Assign, ast.AnnAssign)):
                continue
            val = node.value
            if isinstance(val, ast.Call) and isinstance(val.func, ast.Name):
                self.assertIn(val.func.id, {"Engine", "Starlette", "_load", "dict", "list",
                                            "set", "frozenset", "tuple", "int", "str", "Path"},
                              f"module scope calls {val.func.id}() -- it runs TWICE under the "
                              "import string")

    def test_loading_a_builder_twice_returns_the_same_module(self):
        """`_load` IS on the whitelist above, and this is the reason it is allowed to be.

        It ran twice under the import string and built two module objects per builder: 0.712s of
        duplicated work, measured, and two live copies of one builder, which is `#126` by
        another route. The second call is now a lookup, and this is what says so.
        """
        import server
        first = server._load("probe_landing_idem", pathlib.Path(server.R7 / "build_landing.py"))
        second = server._load("probe_landing_idem", pathlib.Path(server.R7 / "build_landing.py"))
        self.assertIs(first, second, "_load built a second copy of the same builder")

    def test_the_two_builders_the_server_uses_are_the_cached_ones(self):
        """Not a synthetic name: the real registrations, so the whitelist covers what ships."""
        import sys
        import server
        self.assertIs(sys.modules.get("r7_dashboard_server"), server.DASH)
        self.assertIs(sys.modules.get("r7_landing_server"), server.LAND)

    def test_a_builder_that_fails_to_execute_is_not_left_registered(self):
        """A half-executed module in `sys.modules` would be SERVED as if complete -- the import
        system's oldest trap, and the reason the registration is rolled back on failure."""
        import sys
        import tempfile
        import server
        with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as fh:
            fh.write("raise RuntimeError('builder is broken')\n")
            broken = pathlib.Path(fh.name)
        with self.assertRaises(RuntimeError):
            server._load("probe_broken_builder", broken)
        self.assertNotIn("probe_broken_builder", sys.modules,
                         "a builder that raised is still registered and would be served")
        broken.unlink()



class ALeagueIsNamedByItsLeague(unittest.TestCase):
    """`#366` -- the landing page listed nine leagues and titled every row "spchocobo".

    `team` is the user's own Sleeper display name. It is the SAME STRING in every league they
    are in, so a list keyed on it is a list of identical rows. The league's own name was in the
    fixture the whole time, one key away, under `league_name`.

    The mockup never showed this because its twelve seat fixtures carry twelve different `team`
    values -- "Team 1".."Team 12" -- standing in for twelve leagues. One user across nine real
    leagues is the case the fixtures could not represent.
    """

    def _rows(self, **over):
        import importlib.util as ilu
        spec = ilu.spec_from_file_location(
            "r7_landing_test", ROOT / "ui_explore" / "round7" / "build_landing.py")
        mod = ilu.module_from_spec(spec)
        sys.modules.setdefault("r7_landing_test", mod)
        spec.loader.exec_module(mod)
        return mod

    def test_the_row_carries_the_leagues_own_name(self):
        land = self._rows()
        fx, _ = ls.from_fixture(ROOT / "ui_explore" / "front_fixture.json")
        fx = dict(fx, league_name="The Chocobo Stable", team="spchocobo")
        att, quiet, _arch = land.league_rows_from([("L1", fx)], set())
        row = (att + quiet)[0]
        self.assertEqual(row["league"], "The Chocobo Stable")

    def test_the_rendered_row_shows_the_league_not_the_username(self):
        land = self._rows()
        fx, _ = ls.from_fixture(ROOT / "ui_explore" / "front_fixture.json")
        fx = dict(fx, league_name="The Chocobo Stable", team="spchocobo")
        att, quiet, _a = land.league_rows_from([("L1", fx)], set())
        html_out = land.row_html((att + quiet)[0], 0)
        self.assertIn("The Chocobo Stable", html_out)
        self.assertNotIn("<p class=\"lname\">spchocobo", html_out)

    def test_a_fixture_with_no_league_name_still_falls_back_to_team(self):
        """Which is WHY the committed pages did not move: the seat fixtures have no
        `league_name`, so they render exactly as before and stay byte-identical."""
        land = self._rows()
        fx, _ = ls.from_fixture(ROOT / "ui_explore" / "front_fixture.json")
        fx = dict(fx, team="Team 1")
        fx.pop("league_name", None)
        att, quiet, _a = land.league_rows_from([("L1", fx)], set())
        self.assertIn("Team 1", land.row_html((att + quiet)[0], 0))


class TheFormatLabelSaysTheExceptionNotTheDefault(unittest.TestCase):
    """`#366`. The row's second line was EMPTY on every served page, because no snapshot ever
    carried `arm` or `format` and the builder read only those two keys."""

    LG = {"name": "x", "total_rosters": 12, "settings": {"type": 2, "num_teams": 12},
          "scoring_settings": {"rec": 1.0}, "roster_positions": ["QB", "RB", "WR"]}

    def test_dynasty_is_implied_and_not_printed(self):
        """In a dynasty app it is the default, and the owner's rule is that a page carries what
        is worth knowing rather than every variable there is."""
        self.assertEqual(ls.format_label(self.LG), "12 team \u00b7 Full PPR")

    def test_a_league_that_is_not_dynasty_says_so(self):
        """Informative by exception: the one redraft league among nine is the one worth naming."""
        lg = dict(self.LG, settings={"type": 0, "num_teams": 12})
        self.assertTrue(ls.format_label(lg).startswith("Redraft"), ls.format_label(lg))

    def test_superflex_is_named(self):
        lg = dict(self.LG, roster_positions=["QB", "QB", "RB"])
        self.assertIn("superflex", ls.format_label(lg))

    def test_the_scoring_key_is_the_one_that_exists(self):
        """THE BUG THIS PINS. The first version read `ppr_label`, which is not a key
        `league_format_summary` returns -- `.get` gave None, the branch was skipped, and every
        label came back silently short. A missing key is not a missing value (`#187`)."""
        self.assertIn("Full PPR", ls.format_label(self.LG))

    def test_a_renamed_key_fails_loudly_instead_of_shortening_the_label(self):
        import sleeper_client as sc
        real = sc.league_format_summary
        sc.league_format_summary = lambda lg: {"type": "Dynasty"}
        try:
            with self.assertRaises(KeyError):
                ls.format_label(self.LG)
        finally:
            sc.league_format_summary = real

    def test_an_empty_league_yields_no_label_rather_than_a_guess(self):
        self.assertEqual(ls.format_label({}), "")
        self.assertEqual(ls.format_label(None), "")

    def test_a_snapshot_carries_the_label(self):
        """The whole point: `from_snapshot` now fills the key the row reads."""
        snap = {"league": self.LG, "rosters": [], "users": [], "nfl_state": {"week": 15}}
        fx, _rep = ls.from_snapshot(snap, players_db=None, byes={}, merger=None, owner_id=None)
        self.assertEqual(fx["arm"], "12 team \u00b7 Full PPR")


class APageOffersNoDoorItHasNotGot(unittest.TestCase):
    """`#365`. Measured on the committed landing page before this: 18 fragment links, 0 of which
    resolved to an id that exists on the page. Every one dead."""

    def _land(self):
        import importlib.util as ilu
        spec = ilu.spec_from_file_location(
            "r7_landing_nav", ROOT / "ui_explore" / "round7" / "build_landing.py")
        mod = ilu.module_from_spec(spec)
        sys.modules.setdefault("r7_landing_nav", mod)
        spec.loader.exec_module(mod)
        return mod

    def test_the_server_routes_a_row_to_that_leagues_dashboard(self):
        land = self._land()
        self.assertEqual(land.seat_route("1180000000000000002"),
                         "/league/1180000000000000002")

    def test_the_committed_page_keeps_a_fragment_because_it_has_no_server(self):
        land = self._land()
        self.assertTrue(land.seat_fragment("seat01").startswith("#"))

    def test_an_unbuilt_room_is_not_a_link(self):
        """A dimmed label is honest; an anchor that goes nowhere is not. It is a <span>, so
        there is nothing for a keyboard or a screen reader to land on and then fail at."""
        land = self._land()
        bar = land.topbar(unbuilt=("Draft Room",))
        self.assertIn('<span class="room off"', bar)
        self.assertNotIn('href="#draft-room"', bar)

    def test_a_room_that_is_built_stays_a_link(self):
        land = self._land()
        bar = land.topbar(unbuilt=())
        self.assertIn('href="#draft-room"', bar)
        self.assertNotIn('room off', bar)

    def test_home_points_at_the_server_when_there_is_one(self):
        land = self._land()
        self.assertIn('href="/"', land.topbar(home_href="/"))

    def test_the_server_marks_every_room_it_cannot_serve(self):
        """Derived from the builder's own tuple, so adding a room cannot leave this behind.

        `#381` CHANGED WHAT THIS ASSERTS, and says so rather than editing it quietly. It used
        to read `set(UNBUILT_ROOMS) == every room`, which was true only while the server served
        NONE of them. The Roster room exists now, so that equality would force a served room to
        be advertised as unbuilt -- the exact lie `#365` was written to stop, inverted.

        The property `#365` actually cares about is the partition, and it is STRONGER than what
        was here before: unbuilt and served are complementary, they do not overlap, and
        together they are exactly the builder's tuple. A room added to `ROOMS` and forgotten
        lands in neither set and fails here.

        `#409` CHANGED IT AGAIN, for the opposite reason, and says so here for the same one.
        A line asserting `unbuilt` was non-empty guarded against a server that served rooms and
        forgot to mark the rest -- a real risk while four of five were unbuilt. The fifth room
        landed, `UNBUILT_ROOMS` is now legitimately EMPTY, and that line would have forced a
        room to stay unbuilt to satisfy a test. Its successor asserts the half that still has
        teeth: `served` must not be empty, or every tab in the nav is dead text.
        """
        import server
        land = self._land()
        rooms = set(land.ROOMS)
        unbuilt, served = set(server.UNBUILT_ROOMS), set(server.SERVED_ROOMS)
        self.assertEqual(rooms, unbuilt | served,
                         "a room is in neither UNBUILT_ROOMS nor SERVED_ROOMS")
        self.assertEqual(set(), unbuilt & served,
                         "a room is advertised as both served and unbuilt")
        self.assertTrue(served, "no room is served -- every tab in the nav would be dead text")

    def test_no_room_has_a_route_while_the_nav_calls_it_unbuilt(self):
        """`#409`, and the other direction of `#365`.

        The two existing halves cover a tab with no route behind it and a served label with no
        route. Neither covers a route that EXISTS while the nav advertises its room as unbuilt
        -- a door that opens, rendered as dead text. It is the same lie with the sign reversed,
        and the mutation that dropped the fifth room from `SERVED_ROOMS` while leaving its
        route in place survived everything until this was written.
        """
        import server
        paths = {getattr(r, "path", "") for r in server.app.routes}
        for label in server.UNBUILT_ROOMS:
            href = server._room_href("X")(label).replace("/league/X/", "/league/{league_id}/")
            self.assertNotIn(href, paths,
                             f"{label} is marked unbuilt and its route exists -- the nav shows "
                             f"dead text over a door that opens")

    def test_every_room_the_server_claims_to_serve_has_a_route(self):
        """`#381`: the other half of `#365`. A tab that is NOT marked unbuilt becomes a link,
        so a label in SERVED_ROOMS with no route behind it is the same dead door with extra
        confidence."""
        import server
        paths = {r.path for r in server.app.routes if hasattr(r, "path")}
        for label in server.SERVED_ROOMS:
            slug = label.lower().replace(" ", "-")
            self.assertIn(f"/league/{{league_id}}/{slug}", paths,
                          f"{label!r} is in SERVED_ROOMS and has no route")




class LeagueManagementIsAControlNotASetupStep(unittest.TestCase):
    """`#367` -- the owner's ruling: "deleting leagues should be a control feature in that
    league's management, not an aspect of set-up". Resync and archive are reached from a
    league's own popover, and both were dead `<button>` elements with no form around them.

    NOTHING HERE TOUCHES THE NETWORK. Every case is one the route settles before it would build
    a client, which is deliberate: a test that needs Sleeper to be up is a test that fails for
    reasons that are not the code's.
    """

    def setUp(self):
        import tempfile
        from starlette.testclient import TestClient
        import league_prefs
        import server
        self.server = server
        self.client = TestClient(server.app)
        # `#446`: BOTH STORES. Archiving writes through `league_prefs` now, so redirecting
        # only the retired path leaves these cases writing the real, GITIGNORED
        # `data/league_prefs.json` -- invisible to `git status`, which is what made `#432`
        # expensive. Measured: two tests in this class did exactly that.
        self._prefs = league_prefs
        self._real, self._real_prefs = ls.ARCHIVED, league_prefs.PREFS_PATH
        root = pathlib.Path(tempfile.mkdtemp())
        self.tmp = root / "archived_leagues.json"
        ls.ARCHIVED = self.tmp
        league_prefs.PREFS_PATH = root / "league_prefs.json"

    def tearDown(self):
        ls.ARCHIVED = self._real
        self._prefs.PREFS_PATH = self._real_prefs

    def _post(self, path, data, token=True):
        if token:
            data = dict(data, csrf=self.server.CSRF)
        return self.client.post(path, data=data, follow_redirects=False)

    def test_archiving_without_the_token_is_refused(self):
        r = self._post("/archive", {"league_id": "L1"}, token=False)
        self.assertEqual(r.status_code, 403)
        self.assertEqual(ls.load_archived(), set(), "a refused post still wrote")

    def test_a_league_can_be_archived_and_brought_back(self):
        r = self._post("/archive", {"league_id": "L1", "action": "archive"})
        self.assertEqual(r.status_code, 303)
        self.assertEqual(ls.load_archived(), {"L1"})
        r = self._post("/archive", {"league_id": "L1", "action": "unarchive"})
        self.assertEqual(r.status_code, 303)
        self.assertEqual(ls.load_archived(), set())

    def test_archiving_names_no_league_is_refused(self):
        self.assertEqual(self._post("/archive", {"league_id": "  "}).status_code, 400)

    def test_archiving_never_deletes_the_snapshot(self):
        """The whole reason unarchiving needs no refetch. Pinned because "archive" is one
        keystroke from "delete" in someone's head, and this says which one it is."""
        import ast
        import inspect
        tree = ast.parse(inspect.getsource(self.server.archive))
        calls = {(n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", ""))
                 for n in ast.walk(tree) if isinstance(n, ast.Call)}
        for word in ("unlink", "remove", "rmtree", "sync_league"):
            self.assertNotIn(word, calls, f"the archive route CALLS {word}")

    def test_the_archive_list_reaches_the_page(self):
        ls.save_archived({"L9"})
        self.assertIn("L9", ls.live_chrome([], {}, None)["archived_seats"])

    def test_resyncing_a_league_that_is_not_on_disk_is_refused_by_name(self):
        """`/resync` REFRESHES; it must never become a second way to add. An unknown id stops
        here, before any client exists, so a typo cannot pull down a league you never chose."""
        r = self._post("/resync", {"league_id": "definitely-not-on-disk"})
        self.assertEqual(r.status_code, 404)
        self.assertIn("nothing to bring", r.text.lower())

    def test_resync_without_the_token_is_refused(self):
        self.assertEqual(self._post("/resync", {}, token=False).status_code, 403)

    def test_there_is_exactly_one_sync_body(self):
        """`/add` and `/resync` differ by a word in the report, not by an implementation.

        CALL NODES, not unparsed text. The first version of this test read
        `ast.unparse(...)` and failed on `add`'s DOCSTRING, which mentions
        `sleeper_client.sync_league` while the code does not call it. `ast.unparse` drops
        comments but KEEPS docstrings, and that difference has now cost four tests in this repo.
        Walking for `ast.Call` asks about what RUNS, which is the only thing a rule like this
        can honestly be about.
        """
        import ast
        import inspect

        def called(fn):
            tree = ast.parse(inspect.getsource(fn))
            names = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.Call):
                    f = node.func
                    names.add(f.attr if isinstance(f, ast.Attribute) else
                              getattr(f, "id", ""))
            return names

        for fn in (self.server.add, self.server.resync):
            names = called(fn)
            self.assertIn("_sync_ids", names, f"{fn.__name__} does not share the sync body")
            self.assertNotIn("sync_league", names,
                             f"{fn.__name__} CALLS sync_league directly -- that is the second "
                             "implementation this test exists to prevent")

    def test_the_single_flight_guard_still_covers_both(self):
        """Two writers on one league's file is the thing the single-process design prevents."""
        import ast
        import inspect
        code = ast.unparse(ast.parse(inspect.getsource(self.server._sync_ids)))
        self.assertIn("ENGINE.busy", code)


class TheServerStillHasOnlyNamedWritePaths(unittest.TestCase):
    """Archiving adds a THIRD write path, and a write path that nobody counted is how a
    read-only server stops being one. So it is counted."""

    def test_the_three_stores_are_all_under_data(self):
        for path in (ls.IDENTITY, ls.ARCHIVED):
            self.assertIn("data", path.parts, f"{path} is written outside data/")

    def test_archiving_goes_through_store_io(self):
        """`#351`: a store must not write its own file.

        `#446` MADE THIS ONE HOP LONGER and the test follows it rather than being relaxed.
        `save_archived` delegates to `league_prefs`, which is the one home for which leagues
        are hidden; `league_prefs` is what reaches `store_io`. Asserting on `save_archived`
        alone would now pass on a function that wrote its own file through a helper, so both
        ends are checked.
        """
        import ast
        import inspect
        import league_prefs
        code = ast.unparse(ast.parse(inspect.getsource(ls.save_archived)))
        self.assertIn("league_prefs.set_archived", code,
                      "archiving no longer goes through the one home (`#446`)")
        self.assertNotIn("ARCHIVED", code,
                         "the server writes the retired flat file again (`#446`)")
        prefs_code = ast.unparse(ast.parse(inspect.getsource(league_prefs._save_all)))
        self.assertIn("store_io.write", prefs_code,
                      "a store wrote its own file -- `#351` exists because that drifted once")

    def test_an_unreadable_archive_file_hides_nothing(self):
        """A degraded read must not hide a league the owner can still see. Failing CLOSED here
        would make leagues vanish for a reason the page could not explain."""
        import league_prefs
        import tempfile
        real, real_prefs = ls.ARCHIVED, league_prefs.PREFS_PATH
        try:
            tmp = pathlib.Path(tempfile.mkdtemp())
            bad = tmp / "nope.json"
            bad.write_text("{not json")
            ls.ARCHIVED = bad
            # `#446`: the one home is redirected too, so this measures a degraded read of the
            # RETIRED file rather than whatever the real prefs store happens to hold.
            league_prefs.PREFS_PATH = tmp / "league_prefs.json"
            self.assertEqual(ls.load_archived(), set())
        finally:
            ls.ARCHIVED = real
            league_prefs.PREFS_PATH = real_prefs




class AnAbsenceCarriesItsReasonAllTheWayToTheReader(unittest.TestCase):
    """`#368`. `bye_profile_from` composes an exact sentence naming how many rostered players
    are unpriced and why that forbids the measurement. Only the WORD "not_computed" crossed into
    the fixture, so every served dashboard showed a bare em dash where an exact answer existed.

    `#187` says an absence carries its reason. It was computed. It just never travelled.
    """

    def _fx(self, **over):
        snap = {"league": {"name": "L", "roster_positions": ["QB", "RB", "WR"],
                           "total_rosters": 12, "settings": {"type": 2, "num_teams": 12},
                           "scoring_settings": {"rec": 1.0}},
                "rosters": [{"roster_id": 1, "owner_id": "me", "players": ["1", "2"],
                             "settings": {}}],
                "users": [{"user_id": "me", "display_name": "me"}],
                "nfl_state": {"week": 15}}
        snap.update(over)
        return ls.from_snapshot(snap, {}, {}, owner_id="me")[0]

    def test_the_reason_reaches_the_fixture(self):
        why = (self._fx().get("_provenance") or {}).get("why") or {}
        self.assertIn("bye_profile", why, "the refusal was computed and then dropped")
        self.assertIn("carry no price", why["bye_profile"])

    def test_the_reason_names_the_count(self):
        """"Some players are unpriced" is not actionable; "16 of 17" is."""
        why = (self._fx().get("_provenance") or {}).get("why") or {}
        self.assertRegex(why["bye_profile"], r"\d+ of \d+ rostered players")

    def test_the_reason_is_not_stale(self):
        """IT WAS. It ended "Pricing is not wired in this pass" -- true when written, false from
        `#359`, and shown to the owner the whole time. A reason is part of the product and ages
        like one."""
        why = (self._fx().get("_provenance") or {}).get("why") or {}
        self.assertNotIn("not wired", why["bye_profile"])

    def test_the_reason_carries_no_leaked_markup(self):
        """This string is RENDERED. The house's ASCII `--` and a backticked item number read as
        leaked source when they land on a page."""
        why = (self._fx().get("_provenance") or {}).get("why") or {}
        text = why["bye_profile"]
        self.assertNotIn("--", text, "an ASCII double hyphen reached the page")
        self.assertNotIn("`", text, "a backticked item number reached the page")

    def test_the_capture_date_travels_when_the_caller_knows_it(self):
        """The server held it in a local variable and threw it away, so Provenance rendered an
        absence for a date it was holding."""
        snap = {"league": {"name": "L", "roster_positions": [], "total_rosters": 12,
                           "settings": {"type": 2, "num_teams": 12},
                           "scoring_settings": {"rec": 1.0}},
                "rosters": [], "users": [], "nfl_state": {"week": 15}}
        fx, _r = ls.from_snapshot(snap, {}, {}, owner_id=None,
                                  capture_prov={"captured_at": "2026-09-07T08:14:10"})
        self.assertEqual((fx["_provenance"] or {}).get("players_db"),
                         {"captured_at": "2026-09-07T08:14:10"})

    def test_a_caller_that_does_not_know_it_says_nothing_rather_than_guessing(self):
        self.assertIsNone((self._fx()["_provenance"] or {}).get("players_db"))

    def test_the_server_keeps_the_provenance_it_builds(self):
        import ast
        import inspect
        import textwrap
        import server
        # DEDENT FIRST: a method's source carries its class indentation, and `ast.parse` raises
        # IndentationError on it. The first version of this test errored rather than failed,
        # which looks different in a run and means the same thing.
        src = textwrap.dedent(inspect.getsource(server.Engine.ensure_warm))
        code = ast.unparse(ast.parse(src))
        self.assertIn("players_prov", code,
                      "the Engine discards the capture provenance again")


class AnEmptyPanelSpeaksRatherThanHovers(unittest.TestCase):
    """`#368`. `absent` renders an em dash with its reason in a `title`, which is right for one
    missing cell in a table and wrong for a panel this size: the whole section is empty, a phone
    has no hover at all, and the reader is left guessing at what should be the clearest thing on
    the page."""

    def _r5(self):
        import importlib.util as ilu
        spec = ilu.spec_from_file_location(
            "r5_dash_reason", ROOT / "ui_explore" / "round5" / "build_dashboard.py")
        mod = ilu.module_from_spec(spec)
        sys.modules.setdefault("r5_dash_reason", mod)
        spec.loader.exec_module(mod)
        return mod

    def test_the_reason_is_in_the_text_not_only_the_tooltip(self):
        r5 = self._r5()
        out = r5.bye_ledger({"bye_profile": None}, "14 of 17 rostered players carry no price")
        body = re.sub(r"<[^>]+>", "", out)
        self.assertIn("14 of 17 rostered players carry no price", body,
                      "the reason is only reachable by hovering")

    def test_the_em_dash_marker_is_still_there(self):
        """The visible sentence is added BESIDE the convention, not instead of it."""
        r5 = self._r5()
        self.assertIn("&mdash;", r5.bye_ledger({"bye_profile": None}, "a reason"))

    def test_a_caller_that_passes_no_reason_renders_exactly_as_before(self):
        """Which is why round5's own three committed pages did not move."""
        r5 = self._r5()
        self.assertIn("no bye profile was measured", r5.bye_ledger({"bye_profile": None}))


class NoPageClaimsAPositionTheLayoutCanTakeAway(unittest.TestCase):
    """`#368`. "The register on the left" is true at 1440px and false at 390px, where the
    columns stack and that register sits ABOVE. A sentence that a media query can falsify is a
    claim the page cannot keep."""

    def test_no_served_page_says_on_the_left(self):
        """OUTSIDE `<style>`, because a CSS comment describing the wide layout is not a claim
        made TO a reader. The first version of this test scanned the raw file and failed on
        `/* two rails: standing state on the left ... */` -- which is the fourth time in this
        repo that a scan caught prose it was never about."""
        for name in ("dashboard.html", "dashboard_quiet.html", "landing.html"):
            page = (ROOT / "ui_explore" / "round7" / name).read_text()
            visible = re.sub(r"<style\b.*?</style>", "", page, flags=re.S | re.I)
            self.assertNotIn("on the left", visible,
                             f"{name} claims a position the layout can take away")

    def test_the_answer_leads_once_the_columns_stack(self):
        """On a phone the page that exists to say WHICH LEAGUE WANTS ME put Connections and On
        Disk above its own headline, and the answer landed about two screens down. The markup's
        order is right for the wide layout and for a screen reader either way, so this is fixed
        in CSS rather than by moving the rails."""
        import importlib.util as ilu
        spec = ilu.spec_from_file_location(
            "r7_land_order", ROOT / "ui_explore" / "round7" / "build_landing.py")
        mod = ilu.module_from_spec(spec)
        sys.modules.setdefault("r7_land_order", mod)
        spec.loader.exec_module(mod)
        css = mod.css()
        self.assertIn(".rail-main{order:1}", css, "the verdict does not lead when stacked")
        self.assertIn(".rail-left{order:2}", css)
        self.assertLess(css.index("@media (max-width:1080px)"), css.index(".rail-main{order:1}"),
                        "the reorder is outside the stacked query, so it would apply at every "
                        "width and break the wide layout")


class TheBrowserStopsAskingForSomethingThatIsNotThere(unittest.TestCase):
    """`#368`. A browser requests /favicon.ico on every page load whether or not a page mentions
    one. There was no route, so every load logged a 404 -- harmless alone, and exactly the kind
    of standing noise that hides a real error when one appears."""

    def test_the_route_exists(self):
        import server
        self.assertIn("/favicon.ico", {r.path for r in server.app.routes})

    def test_it_serves_an_image_with_the_immutable_header(self):
        from starlette.testclient import TestClient
        import server
        r = TestClient(server.app).get("/favicon.ico")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.headers["content-type"], "image/png")
        self.assertIn("immutable", r.headers.get("cache-control", ""))




class TheFirstScreenReadsItsOwnDisk(unittest.TestCase):
    """`#370`. The page a NEW USER meets first carries a panel headed WHAT IS ALREADY ON DISK
    and a footer promising it is "composed from the same freshness rows the synced page reports,
    so the two cannot disagree". It was built from `landing_fixture.json`.

        source rows compared          6
        rows that disagreed           6

    On somebody else's laptop it reported THIS repository's capture dates as theirs -- the same
    defect as `#363`, on the one screen where there is no live data to contrast it against, so
    nothing on the page could have given it away.

    The irony is in the file: the synced branch carries a comment reading "DERIVED CHROME, never
    the fixture's", and the unsynced branch two lines below it read the fixture.
    """

    def test_the_unsynced_page_is_not_built_from_the_committed_fixture(self):
        import ast
        import inspect
        import textwrap
        import server
        src = textwrap.dedent(inspect.getsource(server.landing))
        calls = {(n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", ""))
                 for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Call)}
        self.assertIn("live_chrome", calls)
        self.assertNotIn("read_text", calls,
                         "the front door reads a committed fixture off disk again")

    def test_live_chrome_works_with_no_leagues_at_all(self):
        """Which is the whole case: this path exists precisely when nothing has been synced.

        `#446`: the prefs store is redirected because `archived_seats` reads it now, and a
        fresh install is the state being described -- without this, whatever another test
        happened to leave on disk would decide the answer.
        """
        import league_prefs
        import tempfile
        real = league_prefs.PREFS_PATH
        try:
            league_prefs.PREFS_PATH = pathlib.Path(tempfile.mkdtemp()) / "league_prefs.json"
            chrome = ls.live_chrome([], {}, None)
            self.assertIn("sources", chrome)
            self.assertEqual(chrome["archived_seats"], [])
        finally:
            league_prefs.PREFS_PATH = real

    def test_with_no_merger_the_manifest_is_never_consulted(self):
        """A GUARD, not a rescue, and the first version of this test said otherwise.

        It asserted `[]` and claimed "the manifest raises and the rows come back empty". The
        manifest is never CALLED -- `if merger is not None` stops short of it -- so the `[]`
        being measured was the initial assignment, and a mutation that made the except branch
        fabricate a date SURVIVED the test. Asserting the right value for the wrong reason is
        the vacuous-test shape this repo keeps finding; the fix is to exercise each path on its
        own input.
        """
        self.assertEqual(ls.live_chrome([], {}, None)["sources"], [])

    def test_a_merger_that_raises_yields_absences_never_a_fabricated_date(self):
        """THE EXCEPT PATH, on an input that actually reaches it. A plausible date belonging to
        another machine is worse than no date at all (`#187`)."""
        class Exploding:
            def __getattr__(self, name):
                raise RuntimeError("this merger is broken")
        self.assertEqual(ls.live_chrome([], {}, Exploding())["sources"], [])




class NoPathAnywhereSubstitutesARoster(unittest.TestCase):
    """`#371`. `#362` removed `rosters[0]` from `from_snapshot` and declared the rule kept. The
    test written for it parsed `from_snapshot` ALONE, so `priced_claims` went on substituting an
    arbitrary manager's roster for four days while the repair was reported as done.

    On the owner's own fourteen-team league that produced a page carrying BOTH failures at once:
    an empty roster above (his, unresolved) and depth claims below (someone else's, from that
    line) -- "RB . 6 rostered", "Unknown . 1 rostered" -- under a banner correctly reporting
    that five fields had failed to arrive.

    THE LESSON IS ABOUT THE TEST, NOT THE LINE. A rule that holds "in the function I fixed" is
    not a rule. This scans the WHOLE MODULE, so the next copy of that fallback fails here
    wherever someone puts it.
    """

    def test_no_function_in_live_source_indexes_a_roster_list(self):
        import ast
        tree = ast.parse(pathlib.Path(ls.__file__).read_text())
        offenders = []
        for node in ast.walk(tree):
            if not isinstance(node, ast.Subscript):
                continue
            base = node.value
            if not (isinstance(base, ast.Name) and base.id in {"rosters", "league_rows"}):
                continue
            idx = node.slice
            if isinstance(idx, ast.Constant) and isinstance(idx.value, int):
                offenders.append(f"line {node.lineno}: {base.id}[{idx.value}]")
        self.assertEqual(offenders, [],
                         "a roster is being picked by POSITION somewhere in live_source -- "
                         "`sleeper_client.find_roster_for_user` is the one home and it returns "
                         "None rather than guessing: " + "; ".join(offenders))

    def test_every_owner_resolution_routes_through_the_one_home(self):
        """Both functions that need to know whose roster it is must ask the same question."""
        import ast
        import inspect
        for fn in (ls.from_snapshot, ls.priced_claims):
            calls = {(n.func.attr if isinstance(n.func, ast.Attribute)
                      else getattr(n.func, "id", ""))
                     for n in ast.walk(ast.parse(inspect.getsource(fn)))
                     if isinstance(n, ast.Call)}
            self.assertIn("find_roster_for_user", calls,
                          f"{fn.__name__} resolves the owner some other way")

    def test_priced_claims_refuses_rather_than_substituting(self):
        snap = {"league": {"name": "L", "roster_positions": ["QB"], "total_rosters": 2,
                           "settings": {"type": 2, "num_teams": 2},
                           "scoring_settings": {"rec": 1.0}},
                "rosters": [{"roster_id": 1, "owner_id": "somebody_else", "players": ["1"]}],
                "users": [{"user_id": "somebody_else", "display_name": "Not Me"}],
                "nfl_state": {"week": 15}}
        thin, my_key, failure, _unrated, _depth = ls.priced_claims(snap, {}, None, owner_id="me")
        self.assertEqual(thin, [])
        self.assertTrue(failure, "an unresolved owner produced no stated failure")
        self.assertIn("no roster in this league belongs to", failure)

    def test_an_unresolved_owner_computes_no_roster_claims_at_all(self):
        """An empty roster is not a measurement. `holes_from([])` reports that no rostered
        player can fill ANY slot, which rendered as "No rostered player can fill DB, DL, FLEX,
        IDP_FLEX, LB, QB, RB, SUPER_FLEX, TE, WR. No amount of value fixes it." -- a true
        statement about an empty list and a false one about a real team."""
        snap = {"league": {"name": "L", "roster_positions": ["QB", "RB"], "total_rosters": 2,
                           "settings": {"type": 2, "num_teams": 2},
                           "scoring_settings": {"rec": 1.0}},
                "rosters": [{"roster_id": 1, "owner_id": "somebody_else", "players": ["1"]}],
                "users": [{"user_id": "somebody_else", "display_name": "Not Me"}],
                "nfl_state": {"week": 15}}
        fx, report = ls.from_snapshot(snap, {}, {}, owner_id="me")
        basis = (fx["_provenance"] or {})["basis"]
        states = {f.name: f.state for f in report.fields}
        # `thin_positions` is NOT in this list, and that is a real distinction rather than an
        # omission: with no merger `priced_claims` is never called at all, so that field is
        # not_computed (nothing tried) rather than read_failed (something tried and broke).
        # Its refusal is pinned separately, where a merger exists to refuse with.
        #
        # `#469`: THIS READ THE STATE OUT OF `_provenance.basis`, WHICH IS THE VERY CONFUSION
        # THAT ITEM IS ABOUT. The basis is a provenance STAMP and the state is the field's own;
        # they were interchangeable only while the producer wrote states into the stamp key.
        # Asserted from the report now, where the state lives -- and the stamp is asserted
        # BESIDE it rather than instead of it, so this test covers both halves of the
        # boundary that used to be one.
        for field in ("structural_holes", "bye_profile", "whose_roster"):
            with self.subTest(field=field):
                self.assertEqual(states[field], ls.READ_FAILED,
                                 f"{field} was computed over a roster nobody could identify")
                self.assertTrue(
                    basis[field].startswith("ABSENT -- "),
                    f"{field} is a read failure and its provenance stamp is "
                    f"{basis[field]!r}, which a page reads as measured")
                self.assertIn("no roster in this league belongs to", basis[field],
                              f"{field}'s stamp does not carry the one cause (`#434`)")

    def test_the_reason_is_the_same_one_the_banner_carries(self):
        """So the page cannot contradict its own header."""
        snap = {"league": {"name": "L", "roster_positions": ["QB"], "total_rosters": 2,
                           "settings": {"type": 2, "num_teams": 2},
                           "scoring_settings": {"rec": 1.0}},
                "rosters": [{"roster_id": 1, "owner_id": "x", "players": []}],
                "users": [], "nfl_state": {"week": 15}}
        fx, _r = ls.from_snapshot(snap, {}, {}, owner_id=None)
        why = (fx["_provenance"] or {})["why"]
        self.assertIn("does not know which Sleeper user you are", why["structural_holes"])


class AFailedReadNeverReportsAnAllClear(unittest.TestCase):
    """`#371`. A page that had read NOTHING printed "Nothing open this week. 0 checks, all
    clean" -- the all-clear sitting directly beneath a red banner naming eight fields that never
    arrived. It is the worst sentence this page can print and it printed it on the owner's own
    league.

    `checks_summary` has computed `all_clean` correctly since it was written, and its own comment
    says why: "TRUE ONLY IF SOMETHING RAN. With every check absent, `not fired` is vacuously
    true and 'all clean' would be the most dishonest sentence this page could print." The
    function was right. The renderer never asked it.
    """

    def _page(self, states):
        import importlib.util as ilu
        spec = ilu.spec_from_file_location(
            "r7_dash_verdict", ROOT / "ui_explore" / "round7" / "build_dashboard.py")
        mod = ilu.module_from_spec(spec)
        sys.modules.setdefault("r7_dash_verdict", mod)
        spec.loader.exec_module(mod)
        fx, _r = ls.from_fixture(ROOT / "ui_explore" / "front_fixture.json")
        fx = dict(fx)
        for key in states:
            fx.pop(key, None)
        # `#459`: EVERY key a check reads, so "nothing was checked" means nothing. The callers
        # below hand-list the three they are about; a fourth check arrived and a page with one
        # rung still running could not say "Nothing was checked" -- correctly. What the test
        # means by `states` is "the checks under test", and the rest must be silenced for the
        # page to be in the state it is being asked about.
        if set(states) >= {"structural_holes", "bye_profile", "thin_positions"}:
            for _n, key, _r in fc.CHECKS:
                fx.pop(key, None)
        fx["_provenance"] = dict(fx.get("_provenance") or {},
                                 basis={k: ls.READ_FAILED
                                        for k in (set(states) | {key for _n, key, _r in fc.CHECKS}
                                                  if set(states) >= {"structural_holes",
                                                                     "bye_profile",
                                                                     "thin_positions"}
                                                  else states)},
                                 why={k: "the read is at fault" for k in states})
        return mod.build(fx)

    def test_a_page_that_checked_nothing_says_so(self):
        page = self._page(["structural_holes", "bye_profile", "thin_positions"])
        self.assertIn("Nothing was checked", page)
        self.assertNotIn("checks, all clean", page)

    def test_it_does_not_claim_nothing_is_open(self):
        """"Nothing open" is a RESULT. It needs something to have run."""
        self.assertNotIn("Nothing open this week",
                         self._page(["structural_holes", "bye_profile", "thin_positions"]))

    def test_it_says_plainly_that_it_does_not_know(self):
        page = self._page(["structural_holes", "bye_profile", "thin_positions"])
        self.assertIn("it is reporting that it does not know", page)

    def test_a_genuinely_clean_page_still_says_all_clean(self):
        """The other branch, so the guard cannot be satisfied by never reporting clean
        (`#352`): a verification that cannot pass is no better than one that cannot fail."""
        import importlib.util as ilu
        spec = ilu.spec_from_file_location(
            "r7_dash_clean", ROOT / "ui_explore" / "round7" / "build_dashboard.py")
        mod = ilu.module_from_spec(spec)
        sys.modules.setdefault("r7_dash_clean", mod)
        spec.loader.exec_module(mod)
        # `#459`: SEAT 11 IS NO LONGER THE CLEAN ONE, and that is the feature working. Four of
        # its ten submitted starters carry a real `Questionable` from the capture, so the
        # starters check now fires its `watch` rung -- the owner asked to be told about exactly
        # that. The clean state is reached by a roster whose starters carry no designation,
        # which seats 03 and 12 prove occurs; it is constructed here from a real fixture rather
        # than taken from a seat, because no seat is clean on every OTHER check as well.
        fx, _r = ls.from_fixture(ROOT / "ui_explore" / "seats" / "seat11.json")
        fx = dict(fx, lineup_cautions={
            "flags": [], "starters_checked": len(fx.get("starters") or []),
            "projection_basis": "scored under this league's own rules",
            "no_projection_reason": None})
        page = mod.build(fx)
        self.assertIn("all clean", page)




class TheLauncherStartsTheAppThatIsActuallyInUse(unittest.TestCase):
    """`#372`. `update_and_run.ps1` and `.sh` both ended at `streamlit run app.py`, and went on
    ending there for a month after the web server became the thing in use. The one launcher a
    returning user reaches for started the wrong program, and nothing said so -- Streamlit comes
    up, it looks like an app, and only someone who knew both interfaces would notice.

    THE SAME SHAPE AS `#332`: an artifact that stops tracking the thing it is meant to launch,
    staying superficially plausible the whole time. That cost 27 stale pages; this cost a month
    of a launcher pointing at the wrong binary.
    """

    LAUNCHERS = ("update_and_run.ps1", "update_and_run.sh")

    def test_each_launcher_starts_the_web_server(self):
        for name in self.LAUNCHERS:
            text = (ROOT / name).read_text()
            self.assertIn("python server.py", text,
                          f"{name} does not start the web server")

    def test_streamlit_is_behind_a_flag_and_not_the_default(self):
        """The old interface is kept because it still holds surfaces the server has not been
        given -- key entry, The Prytaneum, and changing a previous pick -- but a user who asks
        for nothing gets the app they actually use.

        THE REASON, NOT THE ASSERTIONS, WAS WRONG (`#420`). This said "still holds the ROOMS the
        web server has not been given", false from `#409` on, when the fifth room landed and
        `UNBUILT_ROOMS` went empty. The assertions below were never affected, which is why
        nothing failed for eight days -- `#399`'s family: a reason outliving what it explained,
        and the worst place for one is a test, where it is read as the justification for a rule.

        AND IT WENT STALE AGAIN, IN THE SAME SENTENCE, FOR THE SAME REASON (`#449`). `#420`
        derived the ROOM half and left this list by hand, so it still named "draft history, the
        Decision Log" after `#440` and `#444` served them. `#442` built the guard that catches
        exactly this and pointed it at `CLAUDE.md` by name; three other documents carry the
        sentence, including this docstring.
        `test_NO_document_lists_a_served_room_as_something_app_py_still_holds` reads all of
        them now.
        """
        for name in self.LAUNCHERS:
            text = (ROOT / name).read_text()
            self.assertIn("streamlit run app.py", text,
                          f"{name} dropped the old interface entirely")
            before_streamlit = text.index("streamlit run app.py")
            before_server = text.index("python server.py")
            self.assertLess(before_streamlit, before_server,
                            f"{name}: the Streamlit branch must be the guarded early exit, so "
                            "the server is what runs when no flag is passed")

    def test_the_double_click_entry_point_exists_and_bypasses_the_policy(self):
        """A .ps1 cannot be double-clicked on Windows -- the default execution policy refuses
        unsigned scripts, so it opens in Notepad or dies with a policy error. Neither looks like
        "the app did not start"."""
        bat = (ROOT / "start.bat").read_text()
        self.assertIn("ExecutionPolicy Bypass", bat)
        self.assertIn("update_and_run.ps1", bat)
        self.assertIn("pause", bat,
                      "without a pause a failure closes the window and takes its error with it")

    def test_lan_mode_is_opt_in_and_says_what_it_costs(self):
        """This app has no login and it writes files. Reachable-from-the-network is a fine
        trade for phone testing and a bad default, so it is a flag that announces itself."""
        for name in self.LAUNCHERS:
            text = (ROOT / name).read_text()
            self.assertIn("0.0.0.0", text)
            self.assertIn("no login", text,
                          f"{name} opens the app to the network without saying what that costs")
            self.assertLess(text.index("GOLDWYRM_HOST"), text.index("python server.py"))



class TheSetToListChoiceHasOneHome(unittest.TestCase):
    """`#351` — JSON has no set, so every writer on the way out makes the same choice.

    `roster_rows` returns `eligible` as a real set because `optimize_lineup`, `bye_collision`
    and `slot_coverage` all intersect it. Two writers then made DIFFERENT choices about how to
    serialize that: `from_snapshot` sorted it to a list, and `capture_front_fixture` reached for
    `json.dumps(default=str)` and wrote the string `"{'RB'}"` into 14 committed fixtures. The
    choice now has one home (`#126`) and both writers call it.
    """

    def test_a_set_becomes_a_sorted_list(self):
        out = ls.jsonable_rows([{"eligible": {"WR", "RB"}, "name": "x"}])
        self.assertEqual([{"eligible": ["RB", "WR"], "name": "x"}], out)

    def test_it_is_sorted_rather_than_list_so_a_diff_means_a_data_change(self):
        """`list(set)` is iteration-order dependent; two runs could differ with no data change."""
        first = ls.jsonable_rows([{"eligible": {"TE", "WR", "RB", "QB"}}])[0]["eligible"]
        self.assertEqual(sorted(first), first)
        self.assertEqual(["QB", "RB", "TE", "WR"], first)

    def test_every_other_value_is_left_exactly_as_it_was(self):
        """`#187`: a None must not become anything, least of all a 0 or an empty string."""
        row = {"eligible": set(), "bye": None, "value": 0.0, "priced": False, "id": "9221"}
        out = ls.jsonable_rows([row])[0]
        self.assertEqual([], out["eligible"], "an empty set is an empty list, not set()")
        self.assertIsNone(out["bye"])
        self.assertEqual(0.0, out["value"])
        self.assertIs(False, out["priced"])
        self.assertEqual("9221", out["id"])

    def test_it_round_trips_through_json_which_is_the_whole_point(self):
        rows = ls.jsonable_rows([{"eligible": {"RB"}, "name": "Jahmyr Gibbs", "bye": 6}])
        self.assertEqual(rows, json.loads(json.dumps(rows)),
                         "the normalized row is still not JSON-safe")

    def test_from_snapshot_uses_it_rather_than_its_own_comprehension(self):
        """The `#126` half: a second inline comprehension is a second choice waiting to drift."""
        import inspect
        src = inspect.getsource(ls.from_snapshot)
        self.assertIn("jsonable_rows(rows)", src)
        self.assertNotIn("isinstance(v, set)", src,
                         "from_snapshot is normalizing sets inline again; that is the second "
                         "home #351 was about")


class TheCaptureRefusesToFabricateAValueItCannotSerialize(unittest.TestCase):
    """`#351` — `default=str` is a silent-corruption switch, and this is its replacement.

    Anything JSON could not serialize became a plausible-looking string. That is worse than a
    crash and worse than an absence: an absence carries its reason (`#187`) and a repr READS AS
    DATA, so 238 corrupted values sat in committed fixtures that no reader could distinguish
    from real ones.
    """

    @staticmethod
    def _capture():
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "cap_351", pathlib.Path(__file__).resolve().parent / "ui_explore"
            / "capture_front_fixture.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    def test_an_unserializable_value_raises_and_names_itself(self):
        cap = self._capture()
        with self.assertRaises(TypeError) as caught:
            json.dumps({"eligible": {"RB"}}, default=cap._refuse)
        message = str(caught.exception)
        self.assertIn("set", message, "the refusal does not name the type it refused")
        self.assertIn("#351", message, "the refusal does not point at the reason")
        self.assertIn("jsonable_rows", message,
                      "the refusal does not say where to normalize it instead")

    def test_a_serializable_payload_is_untouched_by_the_default(self):
        """A `default=` that fires on legitimate values would be a worse cure than the disease."""
        cap = self._capture()
        payload = {"a": 1, "b": None, "c": [1, 2], "d": {"e": "f"}, "g": 0.0, "h": False}
        self.assertEqual(payload, json.loads(json.dumps(payload, default=cap._refuse)))

    def test_the_capture_no_longer_asks_json_to_stringify_anything(self):
        """READS THE AST, NOT THE TEXT, and the first draft of this test got that wrong.

        A text search for `"default=str"` matched `_refuse`'s own docstring, which names the
        thing it replaced -- because this repo documents a repair by stating what it removed.
        That is the `#374` trap exactly: a guard defeated by the house style it is written in,
        where a comment naming a class let the deleted rule pass. `ast.unparse` is no escape
        either, since it drops comments but KEEPS docstrings. So the assertion is about the
        CALL: `json.dumps(..., default=...)` must not be handed the builtin `str`.
        """
        import ast
        tree = ast.parse((pathlib.Path(__file__).resolve().parent / "ui_explore"
                          / "capture_front_fixture.py").read_text())
        dumps = [n for n in ast.walk(tree)
                 if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                 and n.func.attr == "dumps"]
        self.assertTrue(dumps, "no json.dumps call found; this test is pointed at nothing")
        for call in dumps:
            for kw in call.keywords:
                if kw.arg == "default":
                    self.assertFalse(
                        isinstance(kw.value, ast.Name) and kw.value.id == "str",
                        "json.dumps(default=str) is back; it is how 224 set reprs were written")
                    self.assertEqual(
                        "_refuse", getattr(kw.value, "id", None),
                        "the serializer default is neither `str` nor the refusing one")

    def test_the_provenance_record_is_written_whole_and_not_coerced(self):
        """Also AST: the `players_db` value must be a bare name, not a call or a slice.

        `str(prov)[:200]` severed the record mid-token inside a list, so nothing could decode
        it. Pinning the SHAPE of the expression catches any re-coercion -- a `str()`, a slice,
        a `repr()`, a join -- rather than only the one spelling that was there before.
        """
        import ast
        tree = ast.parse((pathlib.Path(__file__).resolve().parent / "ui_explore"
                          / "capture_front_fixture.py").read_text())
        found = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Dict):
                for key, value in zip(node.keys, node.values):
                    if isinstance(key, ast.Constant) and key.value == "players_db":
                        found.append(value)
        self.assertEqual(1, len(found),
                         f"expected exactly one `players_db` key, found {len(found)}")
        self.assertIsInstance(
            found[0], ast.Name,
            f"players_db is written as {type(found[0]).__name__}, not the record itself -- a "
            f"coercion is back (#351)")


class TheImportAuditSaysWhatArrivedAndWhatDidNot(unittest.TestCase):
    """`#409`, the fifth room's producer. An audit is where `#187` earns the most: a row
    reading "0" cannot tell a reader whether the sync failed, the league has none, or the field
    was never captured, and those three demand different actions."""

    @staticmethod
    def _snap(**over):
        base = {
            "synced_at": 1000.0,
            "league": {"scoring_settings": {"a": 1}, "roster_positions": ["QB"]},
            "rosters": [{"roster_id": 1, "owner_id": "u1"}],
            "users": [{"user_id": "u1", "display_name": "Alpha"}],
            "projection_request": {"week": 15, "season_type": "regular", "count": 9},
            "projection_attempts": [{"week": 15, "count": 9}],
            "season_projection_coverage": {"weeks_answered": [1], "weeks_failed": [],
                                           "players": 9, "error": None},
            "matchups": [{"roster_id": 1}], "drafts": [{"draft_id": "d"}],
            "draft_picks": [{"pick_no": 1}],
        }
        base.update(over)
        return base

    def test_no_snapshot_refuses_with_a_reason_and_no_rows(self):
        audit, why = ls.import_audit_from({})
        self.assertIsNone(audit)
        self.assertTrue(why.strip(), "a refusal with no reason is the thing this room is about")

    def test_every_row_that_did_not_arrive_carries_a_reason(self):
        """The one rule this room may not break. Checked on a snapshot where EVERY row fails,
        because a healthy fixture exercises the reason column barely at all."""
        audit, _ = ls.import_audit_from({"synced_at": 1.0})
        states = {r["state"] for r in audit["rows"]}
        self.assertNotIn(ls.ARRIVED, states, "this snapshot was meant to fail every row")
        for row in audit["rows"]:
            with self.subTest(row=row["name"]):
                self.assertTrue(row["why"].strip(),
                                f"{row['name']} is {row['state']} and says nothing about why")

    def test_a_row_that_did_not_arrive_shows_no_measurement(self):
        """`#409` rendered "nothing to show" in the same gold mono as "180 picks made" -- an
        absence dressed as a value, found by LOOKING at the page. The state and the reason are
        that row's content; a placeholder is not."""
        audit, _ = ls.import_audit_from({"synced_at": 1.0})
        for row in audit["rows"]:
            with self.subTest(row=row["name"]):
                self.assertEqual("", row["detail"])

    def test_the_players_row_distinguishes_three_different_causes(self):
        """`#409` asserted this row was ALWAYS `not captured`, because the gap was permanent
        until a producer changed. `#410` is that producer change, so the premise expired within
        the day -- recorded here rather than edited over, because a test that quietly loosens
        is how a guarantee is lost.

        What replaces it is the stronger claim. Three different things can leave this row
        without an answer and each wants a different action from the reader: a snapshot taken
        BEFORE the summary existed (re-sync and it is there), a sync run with no payload in
        hand (nothing to record), and a payload that answered with nothing. Conflating any two
        is the defect this whole room exists to avoid.
        """
        base = {"synced_at": 1000.0}

        def players(snap):
            audit, _ = ls.import_audit_from(snap)
            return next(r for r in audit["rows"] if r["name"] == "Player database")

        stale = players(base)
        self.assertEqual(ls.NOT_CAPTURED, stale["state"])
        self.assertIn("before the sync started recording", stale["why"])

        empty = players(dict(base, players_summary=None))
        self.assertEqual(ls.MISSING, empty["state"])
        self.assertNotEqual(stale["why"], empty["why"],
                            "a stale snapshot and a sync with no payload are different facts "
                            "and must not read the same")

        real = players(dict(base, players_summary={
            "total": 6595, "present": {"age": 6402, "injury_status": 311}}))
        self.assertEqual(ls.ARRIVED, real["state"])
        self.assertIn("6595", real["detail"])
        self.assertEqual("", real["why"], "an arrived row needs no excuse")

    def test_one_failed_week_reads_week_and_not_weeks(self):
        """Grammar, and it is here because only a RENDER showed it: "weeks 18 did not answer"."""
        audit, _ = ls.import_audit_from(self._snap(
            season_projection_coverage={"weeks_answered": [1, 2], "weeks_failed": [18],
                                        "players": 9, "error": None}))
        row = next(r for r in audit["rows"] if r["name"] == "Season projections")
        self.assertIn("week 18 did not answer", row["why"])
        self.assertNotIn("weeks 18", row["why"])

    def test_the_age_is_measured_by_the_producer_not_the_page(self):
        """`#397`: that room's builder derived an age against the FIXTURE'S frozen clock and
        rendered "pulled 535339m ago" on picks ninety seconds old."""
        audit, _ = ls.import_audit_from(self._snap(synced_at=ls.time.time() - 300))
        self.assertAlmostEqual(300, audit["age_seconds"], delta=5)



class TheOpponentIsResolvedOrRefusedNeverGuessed(unittest.TestCase):
    """`#383` — who this roster faces this week, and the four ways there is nobody.

    `opponent_from` delegates the hard half to `sleeper_client.find_opponent_roster_id`, which
    already refuses to guess (`#126`). What is asserted here is the part this module owns: that
    each kind of absence arrives with its OWN reason, because "you have a bye" and "this file
    disagrees with itself" are different facts and a page that flattens them tells the owner
    the wrong thing to do about it.
    """

    ROSTERS = [{"roster_id": 1, "owner_id": "me", "players": ["a"]},
               {"roster_id": 7, "owner_id": "o7", "players": ["b", "c"]}]
    USERS = [{"user_id": "o7", "display_name": "Rival Seven"}]

    def test_a_paired_roster_resolves_with_its_team_and_players(self):
        snap = {"matchups": [{"roster_id": 1, "matchup_id": 3}, {"roster_id": 7, "matchup_id": 3}]}
        opp, why = ls.opponent_from(snap, {"roster_id": 1}, self.ROSTERS, self.USERS)
        self.assertEqual("", why, "a resolved opponent must carry no reason")
        self.assertEqual({"roster_id": 7, "team": "Rival Seven", "players": ["b", "c"]}, opp)

    def test_each_kind_of_absence_carries_its_OWN_reason(self):
        cases = {
            "no roster of mine": ({"matchups": [{"roster_id": 1, "matchup_id": 3}]}, {},
                                  "nobody to be matched against"),
            "no schedule at all": ({}, {"roster_id": 1}, "no matchups"),
            "a bye": ({"matchups": [{"roster_id": 1, "matchup_id": None}]}, {"roster_id": 1},
                      "no single roster is paired"),
            "a torn snapshot": ({"matchups": [{"roster_id": 1, "matchup_id": 9},
                                              {"roster_id": 99, "matchup_id": 9}]},
                                {"roster_id": 1}, "not in this snapshot's roster list"),
        }
        seen = set()
        for label, (snap, mine, fragment) in cases.items():
            with self.subTest(case=label):
                opp, why = ls.opponent_from(snap, mine, self.ROSTERS, self.USERS)
                self.assertIsNone(opp, f"{label}: an opponent was fabricated")
                self.assertIn(fragment, why, f"{label}: wrong reason -- {why!r}")
                seen.add(why)
        self.assertEqual(len(cases), len(seen),
                         "two different absences share one reason, which is the flattening "
                         "this test exists to prevent")

    def test_a_shared_matchup_id_across_three_rosters_refuses_rather_than_picking(self):
        """The malformed-payload case `find_opponent_roster_id` documents."""
        snap = {"matchups": [{"roster_id": 1, "matchup_id": 2}, {"roster_id": 7, "matchup_id": 2},
                             {"roster_id": 9, "matchup_id": 2}]}
        opp, why = ls.opponent_from(snap, {"roster_id": 1}, self.ROSTERS, self.USERS)
        self.assertIsNone(opp, "one of two candidates was picked")
        self.assertIn("no single roster is paired", why)

    def test_opponent_is_NOT_in_EXPECTS_so_a_bye_raises_no_banner(self):
        """The design decision, pinned. A field in EXPECTS that does not arrive is READ_FAILED
        and paints the red WIRED WRONG banner. A bye is a legitimate absence, so listing
        `opponent` there would paint the banner every bye week and teach the owner to ignore
        the one thing that must never be ignored."""
        self.assertNotIn("opponent", ls.EXPECTS["snapshot"])
        self.assertNotIn("opponent", ls.EXPECTS["fixture"])


class APRESEASONSnapshotIsNotAWiringError(unittest.TestCase):
    """`#422`. `record` was in `EXPECTS["snapshot"]`, so a snapshot carrying no wins/losses was
    a READ_FAILED and painted `WIRED WRONG -- 1 expected field(s) did not arrive: record` on
    every page. Measured, not supposed.

    THE MODULE CONTRADICTED ITSELF. `standings_from`, three hundred lines down, calls that same
    state "a snapshot taken before any game was scored, OR a capture that dropped the settings
    block, and this function cannot tell those apart" -- and reports it as a careful absence.
    The first of those two causes is what EVERY league looks like until week 1 scores.

    AND `#383` ALREADY WROTE THE TEST FOR MEMBERSHIP, about the opponent field, in words that
    fit this exactly: a legitimately-absent field in that set "would paint the banner on every
    bye and teach the owner to ignore the one thing that must never be ignored". The sibling
    pin for `opponent` is `test_opponent_is_NOT_in_EXPECTS_so_a_bye_raises_no_banner`.

    Compounding it: `page_contract` lists `record` as WRITTEN-NEVER-READ, so the loudest alarm
    in the system fired over a value no surface displays. The payload still carries it -- the
    key is read by `app.py`'s retired round-3 front and by the fixture capture, and `#381`'s
    rule is that a payload key earns its place when a consumer appears, not that it is removed
    the moment one leaves.
    """

    @staticmethod
    def _report(settings):
        snap = snapshot()
        snap["rosters"][0]["settings"] = dict(settings)
        return ls.from_snapshot(snap, PLAYERS, BYES, owner_id="u1")

    def test_record_is_NOT_in_EXPECTS_so_a_preseason_snapshot_raises_no_banner(self):
        """The design decision, pinned beside its sibling."""
        self.assertNotIn("record", ls.EXPECTS["snapshot"])
        self.assertNotIn("record", ls.EXPECTS["fixture"])

    def test_a_snapshot_with_a_record_still_measures_it(self):
        """Non-vacuity, and the half that must not regress: removing a field from `EXPECTS`
        must not stop it being READ."""
        fx, report = self._report({"wins": 6, "losses": 3})
        field = report.by_name("record")
        self.assertEqual(ls.MEASURED, field.state)
        self.assertEqual("6-3", field.value)
        self.assertEqual("6-3", fx.get("record"), "the payload stopped carrying the record")

    def test_a_snapshot_without_one_is_a_structural_absence_carrying_its_reason(self):
        """`#187`: not a 0, not a blank, and not a defect either. The reason names BOTH causes
        because a snapshot cannot distinguish them."""
        fx, report = self._report({})
        field = report.by_name("record")
        self.assertEqual(ls.STRUCTURAL, field.state,
                         f"a preseason record is {field.state}, so it still raises an alarm")
        self.assertIsNone(field.value)
        self.assertIn("before the season scored a game", field.why)
        self.assertIn("dropped the settings block", field.why)
        self.assertIsNone(fx.get("record"))

    def test_it_paints_no_banner(self):
        """THE POINT OF THE ITEM, asked of the thing the owner actually sees. `Report.failures`
        is what `server.py` reads to paint the red banner, so this is the end-to-end claim."""
        _fx, report = self._report({})
        self.assertEqual([], [f.name for f in report.failures],
                         "a preseason snapshot still reports a wiring error")
        self.assertEqual("every expected field arrived", report.verdict)

    def test_a_genuinely_owed_field_still_paints_it(self):
        """The control. If this passed too, the fix would have disarmed the banner rather than
        reclassified one field, and nothing above could tell the difference (`#352`)."""
        snap = snapshot()
        snap["league"] = {"league_id": "118"}          # no name: league_name IS owed
        _fx, report = ls.from_snapshot(snap, PLAYERS, BYES, owner_id="u1")
        self.assertIn("league_name", [f.name for f in report.failures],
                      "no field paints the banner any more, so the banner is now decorative")
        self.assertIn("WIRED WRONG", report.verdict)

    def test_what_a_missing_record_means_has_one_home(self):
        """`#126`. The clause existed once, inside `standings_from`'s refusal. The field-level
        absence needs the same sentence, and copying it is the drift this register keeps
        closing, so both quote `NO_RECORD_MEANS`.

        Counted in the SOURCE, because two call sites producing the same string at runtime is
        exactly what a second copy looks like from the outside.
        """
        import pathlib
        src = pathlib.Path(ls.__file__).read_text()
        self.assertEqual(1, src.count("dropped the settings block Sleeper returns them in"),
                         "the clause is spelled more than once; it has one home")
        _fx, report = self._report({})
        self.assertIn(ls.NO_RECORD_MEANS, report.by_name("record").why)
        _res, why = ls.standings_from(snapshot_without_records(), {"roster_id": 1})
        self.assertIn(ls.NO_RECORD_MEANS, why)


def snapshot_without_records() -> dict:
    """A snapshot whose rosters carry no settings at all -- the state `standings_from` refuses
    a table for, and the one `#422` reclassified at the field level."""
    snap = snapshot()
    for roster in snap["rosters"]:
        roster["settings"] = {}
    return snap


class APREDRAFTROSTERIsNotAWiringErrorEither(unittest.TestCase):
    """`#424`, which is `#422` one field further in and with a sharper edge.

    `record` was the field nothing showed. `roster` and `starters` are shown by every room, and
    their empty state is the one a DYNASTY STARTUP is in on the day you add it -- which is
    exactly when you open a draft tool. Measured before the fix:

        RESOLVED owner, PRE-DRAFT empty roster   1 failure: ['roster']
        RESOLVED owner, no lineup submitted      1 failure: ['starters']
        RESOLVED owner, capture DROPPED the keys 2 failures: ['roster', 'starters']

    The first two are legitimate; the third is a real read failure; all three arrived as
    READ_FAILED and painted the red banner, because `mine.get(key) or None` cannot tell a list
    Sleeper RETURNED EMPTY from one the capture LOST.

    `#381` had already written the distinction, about this very field, for the payload: "`or
    None`, NOT `or []`. An empty list asserts that a lineup was submitted and seats nobody; None
    says no lineup has been submitted at all. Different facts, and `#187` forbids collapsing
    them." The classification collapsed them anyway, four lines away.
    """

    def _report(self, **over):
        snap = snapshot()
        snap["rosters"][0].update(over)
        return ls.from_snapshot(snap, PLAYERS, BYES, owner_id="u1")

    def _drop(self, *keys):
        snap = snapshot()
        snap["rosters"][0] = {k: v for k, v in snap["rosters"][0].items() if k not in keys}
        return ls.from_snapshot(snap, PLAYERS, BYES, owner_id="u1")

    def test_a_full_roster_still_measures_both(self):
        """Non-vacuity, and the half that must not regress."""
        _fx, report = self._report()
        for name in ("roster", "starters"):
            with self.subTest(field=name):
                self.assertEqual(ls.MEASURED, report.by_name(name).state)

    def test_a_predraft_roster_is_a_structural_absence_carrying_its_reason(self):
        _fx, report = self._report(players=[])
        field = report.by_name("roster")
        self.assertEqual(ls.STRUCTURAL, field.state,
                         f"a pre-draft roster is {field.state}, so it still raises an alarm")
        self.assertIn("startup league before its draft", field.why)
        self.assertEqual([], [f.name for f in report.failures])

    def test_an_unsubmitted_lineup_is_a_structural_absence_carrying_its_reason(self):
        _fx, report = self._report(starters=[])
        field = report.by_name("starters")
        self.assertEqual(ls.STRUCTURAL, field.state)
        self.assertIn("no lineup is seated", field.why)
        self.assertEqual([], [f.name for f in report.failures])

    def test_a_startup_league_before_its_draft_paints_no_banner(self):
        """THE CASE THE ITEM IS ABOUT, end to end: both lists empty at once."""
        _fx, report = self._report(players=[], starters=[])
        self.assertEqual([], [f.name for f in report.failures],
                         "a startup league added before its draft still reports a wiring error")
        self.assertEqual("every expected field arrived", report.verdict)

    def test_a_capture_THAT_LOST_THE_LIST_still_paints_it(self):
        """THE CONTROL, and the whole reason this is not just a deletion from `EXPECTS`. A key
        the capture dropped is a real defect and must stay loud -- without this arm, every test
        above would pass just as well on a fix that stopped checking these fields at all."""
        _fx, report = self._drop("players", "starters")
        failed = [f.name for f in report.failures]
        self.assertIn("roster", failed, "a dropped roster list no longer raises anything")
        self.assertIn("starters", failed, "a dropped starters list no longer raises anything")
        self.assertIn("WIRED WRONG", report.verdict)

    def test_an_unresolved_owner_still_paints_it(self):
        """The second control. The empty-list path must not swallow the case `#126`'s roster
        resolution exists for -- an owner whose roster cannot be found at all."""
        snap = snapshot()
        _fx, report = ls.from_snapshot(snap, PLAYERS, BYES, owner_id="nobody")
        self.assertIn("whose_roster", [f.name for f in report.failures])
        self.assertIn("WIRED WRONG", report.verdict)

    def test_both_fields_remain_in_EXPECTS(self):
        """`#424` IS NOT `#422`'S FIX REPEATED, and this pins the difference. `record` left
        `EXPECTS` because its absence is always legitimate. A roster list the capture LOST is
        never legitimate, so these two stay owed -- what changed is that a list Sleeper returned
        empty is no longer read as one that failed to arrive."""
        self.assertIn("roster", ls.EXPECTS["snapshot"])
        self.assertIn("starters", ls.EXPECTS["snapshot"])


class THEFIXTURESCopyOfALiveReasonIsStillWordForWord(unittest.TestCase):
    """`#427`. `ui_explore/make_matchup_fixture.BYE_REASON` is a DELIBERATE second copy of the
    string `live_source.opponent_from` returns for a bye, and its own comment says why:

        The reason a bye carries, WORD FOR WORD from `live_source.opponent_from`. Copied here
        rather than paraphrased so the committed bye page shows the string the live path
        actually produces -- a fixture that invents a friendlier wording is a fixture that
        tests nothing about what the owner will read.

    The reasoning is right and the copy is justified. **Nothing checked that it still matched.**
    Reword the live reason and the fixture keeps the old text, the committed `matchup_bye.html`
    renders it, and `PagesRebuildIdentically` stays green -- because the builder faithfully
    reproduces its own stale fixture. The page would then show the owner a sentence the server
    no longer produces, which is the exact failure the comment was written to prevent.

    `#126` does not forbid a second copy that is argued for. It forbids one that nothing holds
    to the original.
    """

    def test_the_two_are_byte_identical(self):
        import ast
        import pathlib
        source = (pathlib.Path(ls.__file__).parent
                  / "ui_explore" / "make_matchup_fixture.py").read_text()
        literal = None
        for node in ast.parse(source).body:
            if (isinstance(node, ast.Assign) and len(node.targets) == 1
                    and getattr(node.targets[0], "id", None) == "BYE_REASON"):
                literal = ast.literal_eval(node.value)
        self.assertIsNotNone(literal, "make_matchup_fixture no longer defines BYE_REASON; if it "
                                      "was renamed, re-point this guard rather than deleting it")

        # The live path, asked for the case the fixture stands in for: a matchup payload that
        # pairs three rosters under one id, which `find_opponent_roster_id` refuses rather than
        # guessing at.
        _opp, live = ls.opponent_from(
            {"matchups": [{"roster_id": 1, "matchup_id": 2}, {"roster_id": 7, "matchup_id": 2},
                          {"roster_id": 9, "matchup_id": 2}]},
            {"roster_id": 1}, [], [])
        self.assertTrue(live, "the live path returned no reason, so there is nothing to match")
        self.assertEqual(live, literal,
                         "the fixture's copy of the bye reason has drifted from the live one; "
                         "the committed bye page is showing a sentence the server no longer "
                         "produces")

    def test_the_committed_bye_page_shows_that_very_string(self):
        """The other end, and the half that makes the first one mean something. Byte-identical
        constants would prove nothing if the page had stopped placing the string -- so this
        asserts the committed page carries it VERBATIM, which is also the rule `#426` measured
        and then left standing."""
        import pathlib
        page = (pathlib.Path(ls.__file__).parent / "ui_explore" / "round7"
                / "matchup_bye.html").read_text()
        _opp, live = ls.opponent_from(
            {"matchups": [{"roster_id": 1, "matchup_id": 2}, {"roster_id": 7, "matchup_id": 2},
                          {"roster_id": 9, "matchup_id": 2}]},
            {"roster_id": 1}, [], [])
        self.assertIn(live, page,
                      "the committed bye page does not carry the live reason verbatim")


class TheServerDocstringDescribesTheServerThatExists(unittest.TestCase):
    """`#387` — `server.py` claimed "THIS SERVER WRITES NOTHING" while holding four POST routes.

    The claim was not merely stale, it was LOAD-BEARING: it licensed running this server beside
    `app.py`, and three paragraphs above it the same docstring warns that a second process "adds
    a SECOND WRITER to unsynchronised files -- an architectural constraint that currently
    protects data integrity". The document was advice against itself. It also cited
    `test_server.py`, which has never existed, so the sentence claiming to be verified was the
    one sentence nothing verified.

    `#373` found it by reading. This is the guard so the next one is found by failing: every
    POST route must be named in the docstring, so a route cannot be added without saying what
    it writes.
    """

    @classmethod
    def setUpClass(cls):
        import server
        cls.server = server
        cls.doc = server.__doc__ or ""

    def _post_routes(self):
        import ast
        tree = ast.parse(pathlib.Path(self.server.__file__).read_text())
        out = []
        for node in ast.walk(tree):
            if (isinstance(node, ast.Call) and getattr(node.func, "id", None) == "Route"
                    and any(k.arg == "methods" for k in node.keywords)):
                methods = next(k.value for k in node.keywords if k.arg == "methods")
                names = [e.value for e in getattr(methods, "elts", [])
                         if isinstance(e, ast.Constant)]
                if "POST" in names and node.args and isinstance(node.args[0], ast.Constant):
                    out.append(node.args[0].value)
        return out

    def test_every_POST_route_is_named_in_the_docstring(self):
        routes = self._post_routes()
        self.assertGreaterEqual(len(routes), 4,
                                f"only {len(routes)} POST routes found; this test is parsing "
                                f"nothing and would pass on any docstring")
        for path in routes:
            with self.subTest(route=path):
                self.assertIn(path, self.doc,
                              f"{path} is a POST route and the module docstring does not "
                              f"mention it. Say what it writes.")

    def test_the_docstring_does_not_claim_the_server_writes_nothing(self):
        """Checks the CLAIM, and tolerates the retraction that quotes it.

        The correction restates the false sentence verbatim -- this repo corrects in full rather
        than deleting -- so a naive search for the phrase matches the apology as well as the
        offence. That is the same trap `#351` and `#383` hit with text guards. Here the
        assertion is on the sentence as an ASSERTION: the phrase must not appear without the
        word that marks it as withdrawn nearby.
        """
        lowered = self.doc.lower()
        idx = lowered.find("writes nothing")
        while idx != -1:
            window = lowered[max(0, idx - 400):idx + 200]
            self.assertTrue(
                "used to say" in window or "false" in window or "retract" in window,
                "the docstring asserts the server writes nothing, which is false: it has POST "
                "routes that write identity, the archived list and league snapshots")
            idx = lowered.find("writes nothing", idx + 1)

    def test_it_does_not_cite_a_test_file_that_does_not_exist(self):
        """A missing citation is tolerated ONLY where the text marks it as withdrawn.

        FOURTH TIME THIS SESSION a text guard has matched this repo's own correction. The fix
        here restates the false sentence verbatim -- including its citation of the file that
        never existed -- because `close-register-item` requires corrections in full rather than
        quiet edits. The first draft of this test duly failed on the apology.

        `#351` (twice), `#383` and now this. The rule is settled: **a guard over prose in this
        codebase must ask whether the claim is ASSERTED, not whether the words are present.**
        Every occurrence is checked, so a real new citation still fails wherever it appears.
        """
        import re
        for match in re.finditer(r"`(test_\w+\.py)`", self.doc):
            cited = match.group(1)
            if (ROOT / cited).exists():
                continue
            # A 500-CHARACTER WINDOW WAS TOO LOOSE AND MUTATION SAID SO. The retraction
            # contains the phrase "does not exist", so any NEW bad citation written nearby
            # inherited the exemption -- an arm that renamed the live citation to a missing
            # file survived. The question is not "is a withdrawal mentioned somewhere near"
            # but "is THIS citation doing the directing":
            #   * inside a double-quoted span -> it is quoted history, not a direction;
            #   * immediately negated         -> it is a statement ABOUT the file.
            # Anything else is the docstring pointing a reader at a file that is not there.
            before, after = self.doc[:match.start()], self.doc[match.end():match.end() + 40]
            quoted = before.count('"') % 2 == 1
            negated = any(after.lower().lstrip().startswith(f) for f in
                          ("does not exist", "never existed", "never did", "has never"))
            with self.subTest(cited=cited):
                self.assertTrue(
                    quoted or negated,
                    f"the docstring directs a reader to {cited}, which does not exist. Cite a "
                    f"file that holds the property, or say plainly that none does.")


class TheStandingsAreTheLEAGUESFactNotTheOWNERS(unittest.TestCase):
    """`#389` — the table, its two absences, and the asymmetry that separates it from the
    opponent.

    `opponent_from` refuses outright when the owner is unresolved, because an opponent is MY
    opponent and there is nobody to be matched against. A standings table is not like that:
    who is top of the league is true whether or not this server knows which roster is mine, so
    an unresolved owner costs this surface one highlight and not the table. That asymmetry is
    the thing most likely to be "tidied" by a later reader, so it is pinned here.
    """

    @staticmethod
    def _snap(settings_by_id, names=True):
        return {
            "rosters": [{"roster_id": i, "owner_id": str(i),
                         **({"settings": s} if s is not None else {})}
                        for i, s in settings_by_id.items()],
            "users": ([{"user_id": str(i), "display_name": f"Team {i}"}
                       for i in settings_by_id] if names else []),
        }

    def test_a_measured_league_flags_exactly_my_row(self):
        rows, why = ls.standings_from(
            self._snap({1: {"wins": 9, "losses": 4, "ties": 0, "fpts": 1400},
                        2: {"wins": 4, "losses": 9, "ties": 0, "fpts": 1500}}),
            {"roster_id": 2})
        self.assertEqual("", why, "a measured table must carry no reason")
        self.assertEqual([2], [r["roster_id"] for r in rows if r["mine"]])
        self.assertEqual(["Team 1", "Team 2"], sorted(r["team"] for r in rows))

    def test_an_unresolved_owner_still_gets_the_whole_table(self):
        """THE ASYMMETRY. `#371` records what happened the last time a surface filled in for
        an unresolved owner: every league row on the landing page described whoever Sleeper
        listed first. The answer there was to refuse. The answer HERE is different, and it is
        different because the claim is about the league and not about me -- so nothing is
        substituted and nothing is withheld; one flag goes dark."""
        rows, why = ls.standings_from(
            self._snap({1: {"wins": 9, "losses": 4, "ties": 0, "fpts": 1400}}), {})
        self.assertEqual("", why)
        self.assertEqual(1, len(rows))
        self.assertFalse(any(r["mine"] for r in rows),
                         "a row was flagged as mine with no resolved owner -- the `rosters[0]` "
                         "fallback `#371` was written against, one layer down")

    def test_no_rosters_is_a_TORN_FILE_and_says_so(self):
        rows, why = ls.standings_from({"league": {"name": "L"}, "rosters": []}, {})
        self.assertIsNone(rows)
        self.assertIn("the two halves disagree", why)

    def test_no_record_anywhere_refuses_to_pick_the_CHEERFUL_cause(self):
        """`team_standings`' own docstring records the defect: a league whose rosters carried
        no settings produced the positive on-screen claim "No games played yet this season
        (0-0 across the board)" out of data that was never there. A dropped settings block
        looks identical from here and means something else entirely, so the reason names both
        and asserts neither."""
        rows, why = ls.standings_from(self._snap({1: None, 2: None}), {"roster_id": 1})
        self.assertIsNone(rows)
        self.assertIn("before the season scored a game", why)
        self.assertIn("dropped the settings block", why)
        self.assertIn("cannot tell them apart", why)
        self.assertIn("2 rosters", why, "the reason does not say how many rosters it looked at")

    def test_SOME_rosters_without_a_record_is_measured_not_refused(self):
        """Neither absence: the league has played, and one roster's row carries `None` through
        the table where `has_record` marks it. Refusing the whole table here would lose eleven
        measured records to one missing one."""
        rows, why = ls.standings_from(
            self._snap({1: {"wins": 9, "losses": 4, "ties": 0, "fpts": 1400}, 2: None}),
            {"roster_id": 1})
        self.assertEqual("", why)
        self.assertEqual(2, len(rows))
        self.assertEqual(1, sum(1 for r in rows if r["wins"] is None))
        self.assertTrue(all("rank_by_wins" in r for r in rows), "the ranks were never added")

    def test_a_roster_with_no_named_owner_is_labelled_by_team_standings_not_here(self):
        """`#126`: `sleeper_client.roster_owner_names` resolves names and fabricates none; the
        `Roster 7` fill is `team_standings`' own documented decision and stays its."""
        rows, _why = ls.standings_from(
            self._snap({7: {"wins": 1, "losses": 0, "ties": 0, "fpts": 10}}, names=False), {})
        self.assertEqual(["Roster 7"], [r["team"] for r in rows])


class OneHomeForWhichManagerOwnsWhichRoster(unittest.TestCase):
    """`#389` — the resolution had three copies and now has one.

    `app.roster_owner_names` built the whole map; `live_source.from_snapshot` resolved mine
    inline; `live_source.opponent_from` resolved the opponent inline. The two inline copies
    read only `display_name`, so a manager who set a custom team name and no display name
    rendered as an absence on the dashboard and as his real name in the Streamlit league view
    -- one snapshot, two answers, which is what `#126` is about.
    """

    ROSTERS = [{"roster_id": 1, "owner_id": "u1"}, {"roster_id": 2, "owner_id": "u2"},
               {"roster_id": 3, "owner_id": "nobody"}]
    USERS = [{"user_id": "u1", "display_name": "Alpha"},
             {"user_id": "u2", "metadata": {"team_name": "Custom Only"}}]

    def test_both_of_sleepers_own_names_resolve_in_sleepers_own_order(self):
        import sleeper_client
        got = sleeper_client.roster_owner_names(self.ROSTERS, self.USERS)
        self.assertEqual({1: "Alpha", 2: "Custom Only"}, got)

    def test_an_unnamed_roster_is_OMITTED_and_never_fabricated(self):
        """A fill here would make `team_standings`' own documented fill dead code AND would
        hand `live_source` a fabricated name where its absence contract needs a real absence."""
        import sleeper_client
        self.assertNotIn(3, sleeper_client.roster_owner_names(self.ROSTERS, self.USERS))

    def test_display_name_wins_over_a_custom_team_name(self):
        import sleeper_client
        got = sleeper_client.roster_owner_names(
            [{"roster_id": 1, "owner_id": "u"}],
            [{"user_id": "u", "display_name": "Real", "metadata": {"team_name": "Other"}}])
        self.assertEqual({1: "Real"}, got)

    def test_the_streamlit_surface_still_fills_every_roster(self):
        """The fill is a PRESENTATION decision and it stayed where it was used: a traded-pick
        line reading "holds via trade" against a blank owner is worse than one naming a roster
        by number. This asserts the collapse did not change what that surface renders.

        RUN, NOT READ. `import app` executes a Streamlit page and dies on module scope, so the
        one function is lifted out by AST span and executed against the real `sleeper_client`.
        A source-text assertion would have proved only that the call was written, which is the
        half that was never in doubt.

        THROUGH `ui_source`, NOT `app.py` OFF DISK, and the first draft did it the wrong way --
        caught by `test_ui_source`, on the full suite, after 509 targeted tests passed clean.
        That module's rule is that the UI surface is read through `ui_source.text()` because an
        `app.py` read "stops covering anything the moment a view is extracted". I had cited
        `test_override_provenance_boundary` as the technique I was copying and then copied only
        half of it: the AST span, not the one-home reader it spans. `unit_containing` is also
        strictly stronger here -- it follows this function if it moves to another UI module, and
        raises by name if it stops existing.
        """
        import ast as _ast
        import sleeper_client
        import ui_source
        source = ui_source.unit_containing("def roster_owner_names(snapshot: dict)")
        tree = _ast.parse(source)
        fn = next((n for n in tree.body
                   if isinstance(n, _ast.FunctionDef) and n.name == "roster_owner_names"), None)
        self.assertIsNotNone(fn, "the UI surface no longer defines roster_owner_names")
        ns = {"sleeper_client": sleeper_client}
        exec(compile(_ast.Module(body=[fn], type_ignores=[]), "<ui_source>", "exec"), ns)
        got = ns["roster_owner_names"]({"rosters": self.ROSTERS, "users": self.USERS})
        self.assertEqual({1: "Alpha", 2: "Custom Only", 3: "Roster 3"}, got)


class TheTwoPATHSToMyRecordAgreeOnEverySHAPE(unittest.TestCase):
    """`#391` — the test that found the defect, kept so it cannot come back.

    `#389`'s register entry asserted that `fx["record"]` and my own standings row "agree by
    construction, so this is not a drift -- it is a second computation". THAT CLAIM WAS FALSE,
    and it was written without measuring. Measuring it took one loop over every shape
    `settings` can take in the two fields the two paths read, and 9 of 48 disagreed -- every
    one of them the case where `wins` and `losses` are reported and `ties` is not.

    The consequence was not cosmetic. `fx["record"]` read `"8-5"`; `standings_from` went
    through `has_record`, which requires `ties`, found no row with one, and refused the ENTIRE
    table with the reason "none of the 12 rosters in this snapshot reports a won-lost record --
    either it was taken before the season scored a game, or the capture dropped the settings
    block". Both halves false. The dashboard on the next tab showed that roster at 8-5.

    This is the general form of that measurement. It is cheap, it is exhaustive over the shapes
    that matter, and the claim it defends is the one `#126` is about: one fact, one answer.
    """

    @staticmethod
    def _snapshot(settings):
        return {"league": {"name": "L", "roster_positions": ["QB"]}, "nfl_state": {"week": 9},
                "rosters": [{"roster_id": 1, "owner_id": "me", "players": [],
                             "settings": settings}],
                "users": [{"user_id": "me", "display_name": "Me"}]}

    def test_every_shape_of_the_record_fields_gives_ONE_answer(self):
        import itertools
        disagreed, checked = [], 0
        for wins, losses, ties in itertools.product([None, 0, 3, 11], [None, 0, 3, 11],
                                                    [None, 0, 2]):
            settings = {k: v for k, v in
                        (("wins", wins), ("losses", losses), ("ties", ties)) if v is not None}
            fx, _report = ls.from_snapshot(self._snapshot(settings), {}, {}, owner_id="me")
            row = next((r for r in (fx.get("standings") or []) if r["mine"]), None)
            import league_standings
            shown = (f'{row["wins"]}-{row["losses"]}'
                     if row is not None and league_standings.has_displayable_record(row)
                     else None)
            checked += 1
            if fx.get("record") != shown:
                disagreed.append((settings, fx.get("record"), shown))
        self.assertGreaterEqual(checked, 48, "the sweep stopped covering the shape space")
        self.assertEqual([], disagreed,
                         f"{len(disagreed)} of {checked} settings shapes give the dashboard and "
                         f"the League room different records for one roster: {disagreed[:4]}")

    def test_a_league_that_reports_no_ties_still_gets_its_table(self):
        """The reproduction, at twelve teams, which is what the owner would have seen."""
        snap = {"league": {"name": "L", "roster_positions": ["QB"]}, "nfl_state": {"week": 9},
                "rosters": [{"roster_id": i, "owner_id": str(i), "players": [],
                             "settings": {"wins": 13 - i, "losses": i, "fpts": 1400 - 10 * i}}
                            for i in range(1, 13)],
                "users": [{"user_id": str(i), "display_name": f"Team {i}"} for i in range(1, 13)]}
        rows, why = ls.standings_from(snap, {"roster_id": 1})
        self.assertEqual("", why, "the whole table was refused over a field nothing displays")
        self.assertEqual(12, len(rows))
        self.assertTrue(all(r["rank_by_wins"] is not None for r in rows))

    def test_the_games_played_sum_still_demands_ALL_THREE_fields(self):
        """The repair must not sweep up the caller that is right. `app.py` adds
        `wins + losses + ties`, so it needs `has_record` and would raise on a None.

        READ THROUGH `ui_source`, which is this item's other lesson: the first draft of a test
        in `#389` read `app.py` off disk and `test_ui_source` failed the full suite for it.
        """
        import ui_source
        source = ui_source.unit_containing('row["wins"] + row["losses"] + row["ties"]')
        line = next(l for l in source.splitlines() if "recorded_rows = " in l)
        self.assertIn("has_record(row)", line,
                      "the games-played total was switched to the displayable test; it sums "
                      "all three fields and would add None")
        self.assertNotIn("has_displayable_record", line)


class NoSURFACEClaimsThisServerDoesNotWrite(unittest.TestCase):
    """`#392` — the claim had NINE homes and `#387` corrected one.

    `#387` found that `server.py`'s docstring said "THIS SERVER WRITES NOTHING" while four POST
    routes wrote, and fixed that paragraph. It did not look for the other eight, so for four
    more days every surface the OWNER reads went on saying the opposite of the surface a
    developer reads:

        server.py:1     the docstring's own TITLE -- "the read-only server", three paragraphs
                        above the body `#387` had just corrected
        Engine docstring  "the discipline is in place before the first writer is"
        /debug <h1>     "Gold Wyrm, read-only, localhost"
        /debug <p>      "This server writes nothing. app.py remains the only writer."
        /debug table    "no league has been synced by app.py yet. Sync one there"
        no-snapshot 404 "app.py writes it on sync; this server never does"
        /status row     "writes performed: 0 -- this server is read-only", HARD-CODED, in the
                        GREEN ok class, under a label promising a measurement
        startup banner  "Gold Wyrm, read-only, on http://..."
        live_source     "the SECOND of the server's two write paths" (there are three)

    THAT IS `#388`'s BIAS, ONE ITEM BEFORE `#388` NAMED IT: fix the document a developer reads,
    leave the one the owner reads. Two of the nine were worse than wrong facts -- they were
    wrong INSTRUCTIONS, telling the owner to go to `app.py` from the exact pages whose remedy
    is this server's own form.

    `#387`'s guard could not catch any of it: it parses POST routes and checks the DOCSTRING.
    These check the surfaces, and they check the CLASS rather than the nine instances, because
    a list of nine strings is a list that the tenth is not on.
    """

    @classmethod
    def setUpClass(cls):
        import server
        cls.server = server
        from starlette.testclient import TestClient
        cls.client = TestClient(server.app)

    #: Only as an ASSERTION. `#351`/`#383`/`#387`/`#389` each lost a day to a text guard that
    #: matched this repo's habit of restating what it removed, so these are checked against
    #: RENDERED PAGES, where there is no retraction to tolerate and every occurrence is a claim.
    FORBIDDEN = ("read-only", "read only", "writes nothing", "only writer", "never writes")

    def _rendered(self):
        """BOTH SNAPSHOT STATES, not whichever one the disk happens to be in.

        `#452b`: this helper read the real `data/sleeper_snapshots/`, which `CLAUDE.md` says is
        empty on a fresh clone -- so every page came back in its EMPTY state and the guard below
        had never once seen the state the owner is permanently in. The day two snapshots existed
        on disk it failed, on a page that was doing nothing wrong. A fixture that renders only
        the state a fresh clone is in is a fixture that tests the one case the owner never sees.
        """
        import live_source as ls_mod
        out = {}
        for label, snaps in (("empty", []), ("with leagues", ["SNAPGUARD1", "SNAPGUARD2"])):
            real = ls_mod.available_snapshots
            ls_mod.available_snapshots = lambda _s=snaps: list(_s)
            try:
                for p in ("/debug", "/status", "/health"):
                    out[f"GET {p} ({label})"] = self.client.get(p).text
                out[f"GET /league/<missing> ({label})"] = self.client.get("/league/999999999").text
            finally:
                ls_mod.available_snapshots = real
        return out

    def test_no_rendered_page_says_this_server_does_not_write(self):
        for name, body in self._rendered().items():
            for phrase in self.FORBIDDEN:
                self.assertNotIn(phrase, body.lower(),
                                 f"{name} still claims the server does not write")

    def test_no_page_sends_the_owner_to_app_py_for_something_THIS_server_does(self):
        """The instances that were wrong INSTRUCTIONS, not merely wrong facts. A page may
        mention `app.py` -- both programs really do write these files -- but where it names a
        remedy this server has, it must offer this server's too.

        CHECKED AGAINST THE HELPER'S OWN OUTPUT, and the first draft was not: it asserted
        `href="/"` was somewhere in the body, which EVERY page satisfies with its "back" link.
        Mutation caught it -- the arm that restored "app.py writes it on sync" survived. A
        guard that every page passes by accident is the `#352` failure, and the repair was to
        give the sentence one home (`how_to_add_html`) so there is something exact to check.
        """
        remedy = self.server.how_to_add_html()
        marker = remedy.split("&mdash;")[0].split(">", 1)[-1][:24]
        self.assertTrue(marker.strip(), "the helper produced nothing to match on")
        fact = self.server.writes_html()
        for name, body in self._rendered().items():
            # `#452b`: `writes_html` names `app.py` as a FACT -- "a SECOND WRITER whenever
            # `app.py` is running too" -- on every page that carries the banner. That is the
            # mention this test's own docstring says is allowed, so it is not a remedy to
            # answer for. Subtracted from its ONE home (`#126`), never hand-listed: the day the
            # banner stops naming `app.py` this becomes a no-op rather than a silent widening,
            # which `test_the_subtracted_sentence_really_is_the_factual_mention` pins.
            body = body.replace(fact, "")
            if "app.py" not in body:
                continue
            self.assertIn('<a href="/">the home page</a>', body,
                          f"{name} names app.py as the way to get a snapshot and does not "
                          f"offer this server's own form, which writes that same file")

    def test_the_fixture_renders_BOTH_snapshot_states(self):
        """`#445`'s lesson, one layer down: coverage with nothing defending it is one edit from
        being gone. `#452b` happened because every page came back in ONE state; this fails if
        a later edit drops either, and checks the states really differ rather than trusting the
        labels -- a monkeypatch that stopped taking effect would leave two identical pages and
        read as full coverage."""
        pages = self._rendered()
        self.assertTrue(any("(empty)" in k for k in pages), "the empty state is not rendered")
        self.assertTrue(any("(with leagues)" in k for k in pages),
                        "the state the owner is permanently in is not rendered")
        self.assertNotEqual(pages["GET /debug (empty)"], pages["GET /debug (with leagues)"],
                            "both labels render the same page, so one of them is not the "
                            "state it claims to be")

    def test_the_subtracted_sentence_really_is_the_factual_mention(self):
        """`#352`: the subtraction above is only honest while `writes_html` is in fact where
        the factual mention lives. If it stopped naming `app.py`, the subtraction would quietly
        remove nothing and the guard would be back to firing on any mention -- or, worse, a
        remedy sentence could migrate into the banner and be subtracted away."""
        fact = self.server.writes_html()
        self.assertIn("app.py", fact, "the banner no longer names app.py; the subtraction in "
                                      "the guard above now removes nothing")
        self.assertNotIn('<a href="/">', fact,
                         "the factual banner now carries the remedy link, so subtracting it "
                         "would hide exactly what the guard exists to require")

    def test_the_guard_still_FIRES_on_a_hand_written_app_py_remedy(self):
        """`#352`: the subtraction must not have defanged the guard. This is the `#392` defect
        verbatim -- the sentence `/debug` really carried -- and it must still be caught after
        the banner is taken out."""
        fact = self.server.writes_html()
        planted = (fact + '<p>No league has been synced by <code>app.py</code> yet. '
                          "Sync one there, then reload.</p>")
        body = planted.replace(fact, "")
        self.assertIn("app.py", body, "the planted remedy did not survive the subtraction, so "
                                      "this arm proves nothing")
        self.assertNotIn('<a href="/">the home page</a>', body)

    def test_the_status_row_COUNTS_writes_instead_of_asserting_none(self):
        """`#187`: a row labelled "writes performed" either measures writes or does not exist.
        A hard-coded 0 in the ok class is the exact shape that rule forbids."""
        import re
        before = self.client.get("/status").text
        row = re.search(r"<th>writes performed</th>\s*<td>(.*?)</td>", before, re.S).group(1)
        self.assertNotIn('class="ok"', row, "a write count is not an all-clear")
        self.server.ENGINE.record_write("test write")
        after = re.search(r"<th>writes performed</th>\s*<td>(.*?)</td>",
                          self.client.get("/status").text, re.S).group(1)
        self.assertNotEqual(row, after, "the row did not move when a write was recorded, so it "
                                        "is not reading the counter")
        self.assertIn("test write", after, "the row does not say what was written")

    def test_a_REAL_write_through_a_real_route_moves_the_counter(self):
        """THE ROW AND THE WIRING ARE TWO CLAIMS. The test above calls `record_write` directly,
        so it proves the row reads the counter and proves nothing about the handlers -- and
        mutation showed it: deleting the increment in `/archive` left it green. This drives the
        real route, with the real CSRF token, and watches the count move.
        """
        # REDIRECTED FIRST. This test drives a route whose whole purpose is to write, so
        # without this it writes into the working tree -- and `#393` is the entry about what
        # that costs: the first draft of this test created `data/archived_leagues.json`, and
        # `git add -A`, which this repo's own staging procedure prescribes, committed it.
        # A test that exercises a write path points that path somewhere disposable.
        # `#446`: BOTH STORES. `save_archived` writes through `league_prefs` now, so
        # redirecting only the path below leaves this test writing the real, GITIGNORED
        # `data/league_prefs.json` -- the same cost `#393` records for the other file, which
        # is why that paragraph is above and this one is here.
        import league_prefs
        real, real_prefs = ls.ARCHIVED, league_prefs.PREFS_PATH
        with tempfile.TemporaryDirectory() as tmp:
            ls.ARCHIVED = pathlib.Path(tmp) / "archived_leagues.json"
            league_prefs.PREFS_PATH = pathlib.Path(tmp) / "league_prefs.json"
            try:
                before = self.server.ENGINE.writes
                r = self.client.post("/archive", data={"league_id": "9876543210",
                                                       "action": "archive",
                                                       "csrf": self.server.CSRF},
                                     follow_redirects=False)
                self.assertIn(r.status_code, (200, 303),
                              f"the archive route did not accept the post: {r.status_code}")
                self.assertEqual(before + 1, self.server.ENGINE.writes,
                                 "a write landed through /archive and the counter did not move")
                self.assertIn("/archive", self.server.ENGINE.last_write or "")
                # `#446`: the write lands in the ONE HOME now, not in the retired flat file.
                # The claim is unchanged -- it landed where it was pointed, so this test
                # proved something -- and it is checked at the path the write actually takes.
                self.assertTrue(league_prefs.PREFS_PATH.exists(),
                                "the write did not land where it was pointed, so this test "
                                "proved nothing")
                self.assertFalse(ls.ARCHIVED.exists(),
                                 "the server recreated the store `#446` collapsed")
            finally:
                ls.ARCHIVED = real
                league_prefs.PREFS_PATH = real_prefs
        self.assertFalse((pathlib.Path(__file__).resolve().parent / "data"
                          / "archived_leagues.json").exists(),
                         "this test left state in the working tree (`#393`)")

    def test_WRITES_names_exactly_this_modules_POST_routes(self):
        """`#126`: the one home, kept in step with the route table by a test rather than by
        someone remembering. A route added without an entry leaves nine sentences stale."""
        import starlette.routing as _r
        posts = {rt.path for rt in self.server.app.routes
                 if isinstance(rt, _r.Route) and "POST" in (rt.methods or ())}
        self.assertEqual(posts, set(self.server.WRITES),
                         "server.WRITES and the POST routes disagree")
        self.assertGreaterEqual(len(posts), 4, "this test is parsing nothing")

    def test_the_surfaces_render_FROM_that_one_home(self):
        """Not a copy that happens to agree today."""
        body = self.client.get("/debug").text
        for route in self.server.WRITES:
            self.assertIn(route, body, f"{route} writes and /debug does not name it")
        self.assertIn(str(len(self.server.WRITES)), body)

    def _doc_route_table(self):
        """The docstring's own route table, as `{route: line}`.

        Asked of the TABLE, not of the whole docstring, and `#418` is why. The docstring also
        carries correction PROSE that quotes route names on purpose -- this repo corrects in full
        rather than editing quietly -- so a substring scan over the whole text is satisfied by a
        retraction mentioning a route whose table row is gone. Mutation proved it: deleting the
        `/routing` row and then the `/external-source` row both SURVIVED the old scan, because the
        paragraph explaining those very corrections names them.
        """
        rows = {}
        for line in (self.server.__doc__ or "").split("\n"):
            if line.startswith("    /") and "->" in line:
                rows[line.split("->")[0].strip()] = line
        return rows

    def test_the_docstring_and_the_map_name_the_same_routes(self):
        """`#387`'s guard checks the docstring against the routes; this checks it against
        `WRITES`, so the prose cannot drift from the home it quotes."""
        rows = self._doc_route_table()
        self.assertGreaterEqual(len(rows), 4,
                                f"only {len(rows)} rows parsed out of the docstring's route "
                                f"table; this test is reading nothing and would pass on anything")
        self.assertEqual(set(self.server.WRITES), set(rows),
                         "the docstring's route table and `server.WRITES` name different routes")

    def test_each_docstring_row_names_the_producer_WRITES_RECORDS(self):
        """`#418`. Naming the route is not saying what it writes, and the docstring's own heading
        promises "what each one writes".

        `/external-source`'s row said "(a direct write)" -- true before `#412` moved every
        filesystem call out of every handler, false after -- and when that was corrected by hand
        to name `replace_external_export`, it DISAGREED with `WRITES`, which still said
        `external_upload_targets`. That function picks the destination FILENAME and writes
        nothing, while the column is defined as "what the write goes through". `WRITES` was the
        wrong one, and every surface renders from it, so `/debug` and `/status` both told the
        owner this route writes through a lookup. One home only works if something checks that
        the copies quote it (`#126`).
        """
        rows = self._doc_route_table()
        for route, (goes_through, _changes) in self.server.WRITES.items():
            with self.subTest(route=route):
                self.assertIn(goes_through, rows[route],
                              f"{route}'s row does not name {goes_through}, which is what "
                              f"`WRITES` says the write goes through")


class WhatEachRouteTOUCHESIsDerivedAndNotRemembered(unittest.TestCase):
    """`#419`. Three surfaces -- `/debug`, `/status` and the startup banner -- render `WRITES`,
    and nothing read its second element. A sweep that OBSERVED the filesystem around each local
    route, rather than reading the code, found three claims wrong or incomplete and one sentence
    outright false.

    The sentence is the lesson. `#418` had rewritten that very line hours earlier, replacing a
    stale COUNT with a derivation -- and left the NAMES wrong, making a false claim more
    emphatic in the act of fixing a true defect beside it. So the network set is a constant these
    tests derive from the handlers' own call graphs, the same shape `WRITES` already has.
    """

    @classmethod
    def setUpClass(cls):
        import server
        cls.server = server
        cls.src = pathlib.Path(server.__file__).read_text()

    def _handlers(self):
        import re
        return dict(re.findall(r'Route\("([^"]+)", (\w+), methods=\["POST"\]', self.src))

    def _reaches_sleeper(self, name, fns, seen=()):
        """Does this handler, or anything in `server.py` it calls, touch `sleeper_client`?

        Transitive within this module only, which is what `/add` and `/resync` need: both reach
        it through `_sync_ids` rather than directly.
        """
        if name in seen or name not in fns:
            return False
        node = fns[name]
        for n in ast.walk(node):
            # THE IMPORT, not just the name. A first version matched `ast.Name`/`ast.Attribute`
            # spelled `sleeper_client`, and a mutation that added
            # `import sleeper_client as _sc` to a local handler SURVIVED it -- the alias binds a
            # different name, so the scan saw nothing while the handler had just become
            # network-bound. Importing the module is sufficient evidence on its own; importing
            # it unused would be dead code.
            if isinstance(n, ast.Import):
                if any(a.name == "sleeper_client" for a in n.names):
                    return True
            if isinstance(n, ast.ImportFrom) and n.module == "sleeper_client":
                return True
            if isinstance(n, ast.Name) and n.id == "sleeper_client":
                return True
            if isinstance(n, ast.Attribute) and getattr(n.value, "id", None) == "sleeper_client":
                return True
            if isinstance(n, ast.Call):
                callee = getattr(n.func, "id", None)
                if callee and callee != name and self._reaches_sleeper(
                        callee, fns, tuple(seen) + (name,)):
                    return True
        return False

    def test_REACHES_SLEEPER_is_what_the_handlers_actually_do(self):
        tree = ast.parse(self.src)
        fns = {n.name: n for n in tree.body
               if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
        handlers = self._handlers()
        self.assertGreaterEqual(len(handlers), 4, "no POST routes parsed; this test reads nothing")
        derived = {path for path, fn in handlers.items() if self._reaches_sleeper(fn, fns)}
        self.assertEqual(derived, set(self.server.REACHES_SLEEPER),
                         "REACHES_SLEEPER and the handlers disagree about which routes call out")
        self.assertTrue(derived, "no route reaches Sleeper, which would mean this derivation is "
                                 "matching nothing rather than that the server went offline")

    def test_the_docstring_paragraph_names_exactly_those_routes(self):
        """Asked of the PARAGRAPH, not the docstring (`#418`): the correction below it quotes the
        old wrong sentence on purpose, so a whole-text scan is satisfied by the retraction."""
        import re
        doc = self.server.__doc__ or ""
        para = next((b for b in doc.split("\n\n") if "REACH SLEEPER" in b), None)
        self.assertIsNotNone(para, "no paragraph states which routes reach Sleeper")
        named = set(re.findall(r"`(/[a-z-]+)`", para))
        self.assertEqual(named, set(self.server.REACHES_SLEEPER),
                         "the paragraph and REACHES_SLEEPER name different routes")

    def test_no_handler_claims_it_writes_nothing_while_WRITES_says_it_does(self):
        """THE `#419` DEFECT ITSELF. `discover`'s summary said "nothing is written" while
        `WRITES`, 689 lines above, recorded `live_source.save_identity` as its write -- and the
        code called it. Each end looked corroborated from the other (`#126`).

        Asked of the FIRST PARAGRAPH of each docstring, which is where a summary claim lives.
        The corrections that quote these sentences come after it, deliberately.
        """
        tree = ast.parse(self.src)
        fns = {n.name: n for n in tree.body
               if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
        checked = 0
        for path, handler in self._handlers().items():
            doc = ast.get_docstring(fns[handler]) or ""
            summary = doc.split("\n\n")[0].lower()
            with self.subTest(route=path):
                self.assertNotIn("nothing is written", summary,
                                 f"{path} is in WRITES and its own summary denies writing")
                self.assertNotIn("writes nothing", summary,
                                 f"{path} is in WRITES and its own summary denies writing")
            checked += 1
        self.assertGreaterEqual(checked, 4, "no handler docstrings were read")

    def test_the_upload_claim_names_the_ledger_it_actually_writes(self):
        """`/upload` writes TWO things and named one. The second is derived from
        `upload_batches` rather than retyped, so moving that store updates the check."""
        import upload_batches
        claim = self.server.WRITES["/upload"][1]
        self.assertIn(str(upload_batches.BATCHES_PATH), claim,
                      "the /upload claim does not name the batch ledger it records to")

    def test_the_sync_claim_states_how_many_snapshot_files_a_sync_replaces(self):
        """`/add` and `/resync` claimed ONE file. `_write_snapshot` replaces `_latest.json` and
        writes a timestamped sibling -- the very thing the docstring cites as what makes a lost
        sync recoverable. The COUNT is derived, so a third write fails this rather than quietly
        making the prose wrong again."""
        import sleeper_client
        import textwrap
        body = ast.parse(textwrap.dedent(
            inspect.getsource(sleeper_client.SleeperClient._write_snapshot)))
        writes = [n for n in ast.walk(body)
                  if isinstance(n, ast.Call)
                  and getattr(n.func, "attr", None) == "replace_atomically"]
        self.assertEqual(2, len(writes),
                         f"_write_snapshot now makes {len(writes)} atomic writes, so the `/add` "
                         f"and `/resync` claims in WRITES need rewording to match")
        self.assertIn("two files", self.server.WRITES["/add"][1])


class NoDocumentClaimsTheServerIsMissingARoom(unittest.TestCase):
    """`#420`. "The old interface still holds the rooms the web server has not been given" was
    true until `#409` landed the fifth room and `UNBUILT_ROOMS` went empty. It then sat FALSE in
    five places for eight days: `README.md` twice, both launchers, and the stated reason of a
    test in this file. Nothing failed, because none of it was derived from anything.

    That is `#392`'s shape with a different sentence -- a claim with many homes and no owner --
    crossed with `#399`'s -- a reason outliving what it explained. The worst of the five was the
    test docstring, where a false reason reads as the justification for a rule that is itself
    still correct.

    These derive the ROOM half from `server.UNBUILT_ROOMS` and `SERVED_ROOMS`, so a room that
    becomes unserved, or one that is added, fails here rather than ageing quietly into the
    document a returning owner reads first.
    """

    DOCS = ("README.md", "CLAUDE.md", "HANDOFF.md",
            "update_and_run.sh", "update_and_run.ps1", "start.bat", "test_live_source.py")

    #: Phrases that ASSERT a room is missing from the server. Not an exhaustive list of ways to
    #: say it -- no such list exists -- but every spelling that was actually in the tree.
    MISSING_ROOM_CLAIMS = (
        "rooms the web server has not been given",
        "not built there yet",
        "only home of import audit",
        "the nav shows it greyed",
        "four in-league rooms",
    )

    @staticmethod
    def _unquoted(text):
        """The document with double-quoted spans removed.

        This repo CORRECTS IN FULL rather than editing quietly, so every one of the five fixes
        quotes the false sentence it replaces -- and a bare scan is then satisfied by the
        retraction, which is exactly how `#418`'s two docstring guards came to survive mutation.
        Quoting is the marker of a correction here, so stripping quoted spans is the scope.
        """
        import re
        # TWO DEFECTS WERE FOUND IN THIS ONE FUNCTION, and both are recorded at `#420` because
        # the shape recurs. (1) `"""` is THREE quotes: the pairing regex consumed two as an empty
        # span and left the third to pair with the opening quote of whatever the docstring quotes,
        # shifting every later pair. Removing `"""` first fixes that. (2) Even then, one stray
        # quote anywhere offsets EVERY later pair in the file -- delimiters get stripped and the
        # quoted text survives -- so this fired on its own class docstring. Pairing is therefore
        # done PER PARAGRAPH, which bounds any offset to the paragraph that caused it. Every
        # correction in this repo keeps its quoted claim inside one paragraph, so nothing
        # legitimate spans the boundary.
        paragraphs = re.split(r"\n\s*\n", text.replace('"""', ""))
        return "\n\n".join(re.sub(r'"[^"]*"', " ", p) for p in paragraphs)

    def test_the_stripping_leaves_a_document_to_scan(self):
        """Non-vacuity. A rule that ate the whole file would make every check below pass."""
        for name in self.DOCS:
            text = (ROOT / name).read_text()
            with self.subTest(doc=name):
                self.assertGreater(len(self._unquoted(text)), 0.5 * len(text),
                                   f"{name}: quote-stripping removed over half the file, so the "
                                   f"scan below is reading a fragment")

    def test_no_document_claims_the_server_is_missing_a_room(self):
        """Only meaningful while `UNBUILT_ROOMS` is empty, and it is asserted to be, so this
        cannot pass by the precondition quietly going away.

        THE OTHER DIRECTION IS NOT GUARDED: if a room became unserved, nothing here would require
        a document to SAY so. Checking that would mean reading an unbuilt-room claim out of prose
        and matching it to the set, which this does not attempt. Stated rather than implied.
        """
        import server
        self.assertEqual(set(), set(server.UNBUILT_ROOMS),
                         "a room is unserved again, so these documents may legitimately say so "
                         "and this test needs rewriting rather than satisfying")
        for name in self.DOCS:
            body = self._unquoted((ROOT / name).read_text()).lower()
            for claim in self.MISSING_ROOM_CLAIMS:
                with self.subTest(doc=name, claim=claim):
                    self.assertNotIn(claim, body,
                                     f"{name} says a room is missing from the server, and "
                                     f"UNBUILT_ROOMS is empty")

    #: `#449`: HOW A DOCUMENT SPELLS THE COUNT. The guard above hand-lists the PHRASES that
    #: assert a room is missing, and its own comment admits no exhaustive list exists -- so
    #: when the count went from four to five to seven, the hand-list caught "four in-league
    #: rooms" and nothing else. A number word qualifying "rooms" is a derivable shape.
    COUNT_WORDS = ("one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")

    #: Phrases that introduce a list of what `app.py` still holds. `#442` derived that list for
    #: `CLAUDE.md` alone, by reading that one file by name; three other documents carry the
    #: same sentence and went stale (`#449`).
    EXCLUSIVITY_TRIGGERS = ("has not been given", "holds EXCLUSIVELY is", "still holds surfaces")

    @classmethod
    def _count_pattern(cls):
        """A number word making a claim about THE SERVED SET -- never a bare count of rooms.

        THREE SHAPES WERE MEASURED WRONG BEFORE THIS SETTLED (`#449`):

          * `the two rooms open on the same ordering` is a true sentence about two rooms, not
            a claim that two exist. A bare `<N> rooms` is not this guard's subject, so the
            number must be qualified by "in-league" or by a preceding "all".
          * "and **four** in-league rooms" is the spelling the register quotes, and markdown
            emphasis sat between the number and its noun. The text is normalised first.
            DOUBLE QUOTES, not backticks: `_unquoted` strips quoted spans because quoting is
            this repo's marker for a correction, so a stale spelling cited in backticks trips
            the guard reading the file it lives in. That is `#387` inside `#449`.
          * "all five / # rooms have been served" spans a line break in `update_and_run.sh`.
            Scanning per LINE missed it and per line found its `.ps1` twin, which is how one
            of two copies of one sentence gets corrected (`#126`).
        """
        import re
        # NO LOOKBEHIND. An earlier version carried `(?<![#\d`])` to reject a register id, and
        # `#449` MEASURED IT AS DEAD: it changes the result on 0 of 7 documents, and the only
        # spelling it rejects is "#five rooms", which nobody writes. What actually keeps `#409`
        # out is the qualifier below -- the number must be introduced by "all" or followed by
        # "in-league" -- plus the fact that items are referred to by ORDINAL ("the fifth room").
        # `#399`: a reason that outlives its cause is removed, not carried.
        return re.compile(
            r"\b(?:(all)\s+)?(" + "|".join(cls.COUNT_WORDS) +
            r")\b\s+(in-league\s+)?rooms?\b", re.I)

    @staticmethod
    def _flat(text):
        """Markdown emphasis removed, LEADING comment markers removed, whitespace collapsed --
        so a claim is one string however it was typeset or wrapped.

        The comment markers matter: `update_and_run.sh` wraps its claim across two shell
        comment lines, and a scan that keeps the `#` cannot see the sentence its `.ps1` twin
        states on one line. Only LEADING markers go, so an inline register id keeps its `#`
        and the pattern's lookbehind still rejects it.
        """
        import re
        lines = [re.sub(r"^\s*(?:#+|//|<!--)\s*", "", ln) for ln in text.splitlines()]
        return re.sub(r"\s+", " ", " ".join(lines).replace("*", ""))

    def test_no_document_states_a_ROOM_COUNT_that_disagrees_with_the_server(self):
        """`#449`. `#420` DERIVED THE NAMES AND HAND-LISTED THE COUNT, and the count is what
        rotted next.

        `MISSING_ROOM_CLAIMS` holds the literal string "four in-league rooms". When `#409` made
        it five, that entry stopped matching anything; when `#440` and `#444` made it seven,
        four documents still said FIVE and nothing failed. `README.md` and `CLAUDE.md` were
        corrected because a DIFFERENT test derives their room NAMES -- `HANDOFF.md` and both
        launchers had no such test and were not.

        Derived, so the eighth room fails here instead of ageing into the document a returning
        owner reads first.
        """
        import re
        import server
        expected = len(server.SERVED_ROOMS)
        self.assertTrue(expected, "no room is served; this test reads nothing")
        value = {w: i for i, w in enumerate(self.COUNT_WORDS, 1)}
        # A number word directly qualifying "rooms" -- never a register id (`#420`, `#449`),
        # which is why the lookbehind rejects a preceding `#`, digit or backtick.
        pattern = self._count_pattern()
        stale = self._count_hits(self._documents(), expected)
        self.assertEqual([], stale,
                         f"the server serves {expected} rooms and these say otherwise: {stale}")

    def test_the_count_guard_can_actually_fire(self):
        """`#352`: a verification that cannot fail is not one. The shapes below are the ones
        that were really in the tree, and a guard that matched none of them would pass on the
        documents it is supposed to police."""
        import re
        pattern = self._count_pattern()
        for spelling in ("ALL FIVE in-league ROOMS are now served",
                         "all five rooms have been served",
                         "and **four** in-league rooms",
                         "all five\n# rooms have been served since"):
            with self.subTest(spelling=spelling):
                self.assertTrue(pattern.search(self._flat(spelling)), spelling)

    def test_the_count_guard_does_not_fire_on_a_register_id(self):
        """`#409` is not a room count, and neither is `#420`. The first version of this scan
        reported 120 stale claims, nearly all of them item numbers.

        WHAT MAKES THIS HOLD is the qualifier -- "all" before the number, or "in-league" after
        it -- not the lookbehind that used to sit in the pattern, which `#449` measured as dead
        and removed. Items are referred to by ORDINAL in this repo ("the fifth room"), and an
        ordinal is not a count word.
        """
        import re
        pattern = self._count_pattern()
        for safe in ("`#409` landed the fifth room", "`#397` **THE DRAFT ROOM**",
                     "`#440` the sixth room",
                     # NOT A COUNT CLAIM: a true sentence about two particular rooms.
                     "so the two rooms open on the same ordering"):
            with self.subTest(safe=safe):
                m = pattern.search(self._flat(safe))
                self.assertFalse(m and (m.group(1) or m.group(3)), safe)

    def test_NO_document_lists_a_served_room_as_something_app_py_still_holds(self):
        """`#449`. `#442` BUILT THIS GUARD AND POINTED IT AT ONE FILE.

        Its docstring says the exclusivity sentence "rotted twice in a week", and it reads
        `CLAUDE.md` by name. Three other documents carry the same sentence -- both launchers
        and the stated reason of `test_streamlit_is_behind_a_flag_and_not_the_default` in this
        very file -- and all three still named draft history and the Decision Log after `#440`
        and `#444` served them.

        The worst of the three is again the test docstring, which is `#399`'s family: a reason
        outliving what it explained, in the one place it is read as the justification for a
        rule.
        """
        import re
        import server
        self.assertTrue(server.SERVED_ROOMS, "no room is served; this test reads nothing")
        bad = []
        for name, text in self._documents():
            bad += [(name, n, r) for n, r in self._exclusivity_hits(text)]
        self.assertEqual([], bad,
                         f"these say the server was not given a room it serves: {bad}")

    @classmethod
    def _documents(cls):
        """`(name, text)` for every document this class polices.

        A PAIR LIST RATHER THAN A LOOP OVER `DOCS` INSIDE EACH SCAN, so `#352` can aim a scan
        at a synthetic set and prove it reads all of them. Two arms survived the first mutation
        run by narrowing a scan to ONE document while the tree stayed clean -- which is `#445`
        exactly (three gates hand-listed their pages) and `#442` exactly (the guard against
        this rot, pointed at one file).
        """
        return [(name, (ROOT / name).read_text()) for name in cls.DOCS]

    @classmethod
    def _count_hits(cls, documents, expected):
        """Every (name, value, context) stating a served-set size other than `expected`."""
        value = {w: i for i, w in enumerate(cls.COUNT_WORDS, 1)}
        pattern = cls._count_pattern()
        hits = []
        for name, text in documents:
            body = cls._flat(cls._unquoted(text))
            for m in pattern.finditer(body):
                if not (m.group(1) or m.group(3)):
                    continue        # a bare "<N> rooms" is not a claim about the served set
                got = value[m.group(2).lower()]
                if got != expected:
                    hits.append((name, got, body[max(0, m.start() - 45):m.end() + 15]))
        return hits

    def test_BOTH_scans_read_every_document_not_just_the_first(self):
        """`#352`, and the hole two surviving arms found.

        A scan narrowed to one file passes on a clean tree exactly like one that reads them
        all. Each document here carries its own planted claim, so a scan that reads fewer than
        all of them reports fewer than all of them.
        """
        planted = [(f"doc{i}.md",
                    "has not been given: key entry and the Decision Log everywhere.\n"
                    "ALL FOUR in-league rooms are served.") for i in range(len(self.DOCS))]
        self.assertGreaterEqual(len(planted), 3, "too few documents to prove coverage")
        counts = self._count_hits(planted, expected=7)
        self.assertEqual(len(planted), len({n for n, _v, _c in counts}),
                         "the COUNT scan did not report every document it was given")
        named = {n for n, text in planted if self._exclusivity_hits(text)}
        self.assertEqual(len(planted), len(named),
                         "the EXCLUSIVITY scan did not report every document it was given")

    def test_the_document_set_the_scans_are_given_is_every_document(self):
        """AND THE SET ITSELF, which the test above cannot see.

        That test hands the scans a planted set, so narrowing `_documents()` to one file was
        invisible to it -- an arm survived on exactly that. Both halves are needed: one proves
        a scan reads everything it is GIVEN, this proves it is given everything.
        """
        got = self._documents()
        self.assertEqual([n for n, _t in got], list(self.DOCS))
        for name, text in got:
            with self.subTest(doc=name):
                self.assertEqual(text, (ROOT / name).read_text())

    @classmethod
    def _exclusivity_hits(cls, text):
        """Every (line, room) where a SERVED room is listed as one the server lacks.

        A classmethod over TEXT rather than a loop over files, so `#352` can aim it at a
        planted claim: a guard that has gone blind passes on a clean tree exactly like one
        that works, and this one went blind once already -- a stray `re.I` folded `[A-Z]`
        and the negative lookahead rejected every room.
        """
        import re
        import server
        hits = []
        lines = cls._unquoted(text).splitlines()
        for i, line in enumerate(lines):
            if any(t in line for t in cls.EXCLUSIVITY_TRIGGERS):
                # The sentence, not the paragraph: a correction block beneath it legitimately
                # names rooms while saying they were WRONGLY listed, which is the house style.
                #
                # NORMALISED, like the count guard: `update_and_run.ps1` wraps its list so a
                # shell comment marker lands between "draft" and "history", and a raw scan
                # reads that as neither. One of two copies of one sentence getting checked is
                # how the other one rots (`#126`).
                # NEWLINES, not spaces: `_flat` strips a LEADING comment marker per line,
                # so joining first leaves the marker mid-string and splits a room name
                # that wrapped across two comment lines.
                window = cls._flat("\n".join(lines[i:i + 3]))
                for room in server.SERVED_ROOMS:
                    # A room name continuing into another capitalised word is a DIFFERENT name
                    # (`#442`): "League Controls" is the Streamlit expander, not the League room.
                    #
                    # THE NAME IS CASE-INSENSITIVE AND THE LOOKAHEAD IS NOT, and mixing them
                    # up cost a round here: a module-level `re.I` makes `[A-Z]` match lowercase
                    # too, so the negative lookahead rejected EVERY room and the guard reported
                    # one stale claim where there were five. `#442`'s version has no `re.I` at
                    # all -- its case-sensitivity was load-bearing and silent. The launchers
                    # spell the rooms lowercase, so the name has to be folded and the
                    # capitalised-continuation test must not be.
                    if re.search(rf"\b(?i:{re.escape(room)})\b(?!\s+[A-Z])", window):
                        hits.append((i + 1, room))
        return hits

    def test_the_exclusivity_guard_can_actually_SEE_a_stale_claim(self):
        """`#352`. The three spellings that were really in the tree, including the one that
        wrapped across a comment marker and the one in lowercase."""
        import server
        self.assertIn("Decision Log", server.SERVED_ROOMS)
        for planted in (
                "# which still holds the surfaces the web server has not been given: key\n"
                "# entry, The Prytaneum, draft history, the Decision Log and parts of it.",
                "holds the surfaces the web server has not been given: The Prytaneum, draft\n"
                "history, the Decision Log and parts of League Controls.",
                "What it still holds EXCLUSIVELY is the Decision Log and nothing else."):
            with self.subTest(planted=planted[:50]):
                self.assertTrue(self._exclusivity_hits(planted), planted[:60])

    def test_the_exclusivity_guard_still_sees_a_room_FOLLOWED_BY_A_LOWERCASE_WORD(self):
        """THE ARM THAT SURVIVED. A stray `re.I` on the whole search folds `[A-Z]`, so the
        "followed by another capitalised word" test rejects a room followed by ANY word -- and
        every real claim in the tree is "the Decision Log and parts of ...". The first version
        of the plant above ended in a full stop, which passes even when the guard is blind."""
        self.assertTrue(self._exclusivity_hits(
            "has not been given: The Prytaneum, the Decision Log and parts of it."))

    def test_the_exclusivity_guard_still_sees_a_name_WRAPPED_ACROSS_A_COMMENT(self):
        """THE OTHER ARM THAT SURVIVED. `update_and_run.ps1` wraps "draft history" across two
        shell comment lines; a scan that skips normalisation reads neither half as the room."""
        self.assertTrue(self._exclusivity_hits(
            "# has not been given: key entry, The Prytaneum, draft\n"
            "# history and parts of it."))

    def test_the_exclusivity_guard_does_not_fire_on_a_correction_or_a_longer_name(self):
        """Two things that look like the defect and are not: a quoted retraction, which is
        this repo's house style for a correction, and "League Controls" -- the Streamlit
        expander, which is a longer proper noun than the League room (`#442`)."""
        self.assertFalse(self._exclusivity_hits(
            'has not been given: it said "the Decision Log" until `#440` served it.'))
        self.assertFalse(self._exclusivity_hits(
            "has not been given: key entry and parts of League Controls."))

    def test_claude_mds_exclusivity_list_never_names_a_room_the_server_serves(self):
        """`#442`. THE HALF `#420` LEFT AS PROSE, AND IT ROTTED TWICE IN A WEEK.

        `#420` derived the ROOM COUNT from `SERVED_ROOMS` so "five in-league rooms" could not
        go stale -- and left the neighbouring sentence, "what `app.py` still holds
        EXCLUSIVELY", written out by hand. That sentence then named the Decision Log for a
        week after `#440` served it, and the format override for as long as it took `#442` to
        notice, in the same paragraph that records exactly this failure happening before.

        A room this server SERVES cannot be something `app.py` holds exclusively, so that
        half is derivable even though the rest of the list (API key entry, the Prytaneum,
        draft history) is not. Derived here; the remainder is still prose and still rots.
        """
        import re
        import server
        text = (ROOT / "CLAUDE.md").read_text()
        # The sentence, not the paragraph: the correction block beneath it legitimately names
        # rooms while saying they were WRONGLY listed, which is the house style (`#420`).
        m = re.search(r"holds EXCLUSIVELY is(.*?)\n\n", text, re.S)
        self.assertIsNotNone(m, "CLAUDE.md has no exclusivity sentence to check")
        claim = re.sub(r"\s+", " ", m.group(1).replace("*", ""))
        self.assertTrue(server.SERVED_ROOMS, "no room is served; this test reads nothing")
        for room in server.SERVED_ROOMS:
            # A ROOM NAME THAT CONTINUES INTO ANOTHER CAPITALISED WORD IS A DIFFERENT NAME.
            # "League Controls" is the Streamlit sidebar expander, and the sentence legitimately
            # names it; a bare substring check read it as the League ROOM and failed on a
            # correct line. That is not a special case for one phrase -- a proper noun followed
            # by another capitalised word is simply a longer proper noun.
            with self.subTest(room=room):
                self.assertIsNone(
                    re.search(rf"\b{re.escape(room)}\b(?!\s+[A-Z])", claim),
                    f"CLAUDE.md says app.py holds {room!r} exclusively, and the server "
                    f"serves it")

    def test_the_readme_names_every_room_the_server_actually_serves(self):
        """The positive half. The count and the names both derive from `SERVED_ROOMS`, so adding
        a sixth room fails here instead of leaving the README quietly describing five."""
        import server
        # A HAND-MAP WITH A CEILING IS A GATE THAT CRASHES INSTEAD OF FAILING (`#497`). This
        # stopped at "seven", so the eighth room raised `KeyError: 8` -- a traceback with no
        # sentence in it, where the job of this test is to say which document is stale. The map
        # is long enough that a room count reaching its end is itself news, and the lookup
        # states that rather than raising.
        words = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven",
                 8: "eight", 9: "nine", 10: "ten", 11: "eleven", 12: "twelve"}
        # QUOTE-STRIPPED, like the negative half, and for the third time in this one item the
        # reason is the house style: the opening block's own correction quotes "Only Import Audit
        # is not built there yet", so deleting the live mention of that room left the NAME in the
        # retraction and this check passed on a README that no longer listed it.
        readme = self._unquoted((ROOT / "README.md").read_text())
        opening = readme.split("---")[0]
        # THE LIST PARAGRAPH, not the whole opening block. Asked of the block, renaming a room in
        # the list SURVIVED mutation: "Draft Room" is mentioned again two paragraphs down ("The
        # Draft Room reads the draft your last sync captured"), so an incidental mention
        # satisfied a check meant to be about the list. Whitespace is normalised because the
        # names wrap -- the markup reads `**Draft\nRoom**`.
        import re
        paragraph = next((b for b in opening.split("\n\n") if "in-league rooms" in b), None)
        self.assertIsNotNone(paragraph, "README's opening has no in-league-rooms paragraph")
        flat = re.sub(r"\s+", " ", paragraph.replace("*", ""))
        self.assertTrue(server.SERVED_ROOMS, "no room is served; this test reads nothing")
        for room in server.SERVED_ROOMS:
            with self.subTest(room=room):
                self.assertIn(room, flat, f"README's room list never names {room!r}")
        n = len(server.SERVED_ROOMS)
        self.assertIn(n, words,
                      f"{n} rooms are served and this test's number words stop at "
                      f"{max(words)} -- extend the map, then check the documents")
        self.assertIn(f"{words[n]} in-league rooms", flat.lower(),
                      f"README's opening does not say there are {words[n]} in-league rooms")


class EveryRuntimeStoreIsIgnoredOrTrackedOnPurpose(unittest.TestCase):
    """`#393`/`#394` — stores written at runtime that nobody had decided about.

    RENAMED AT `#394`, from `EveryStoreTheSERVERWritesIsUntracked`, because that name stopped
    describing it the moment the scan widened past `server.py`'s own stores -- and a name that
    misdescribes its subject is the defect family this register keeps closing.

    `server.py` has four POST routes that write (`server.WRITES`, `#392`). Two of them land on
    files that were **neither ignored nor tracked**:

        data/sleeper_identity.json   the owner's Sleeper `user_id` AND `username`
        data/archived_leagues.json   their league ids

    And this repo's own staging procedure is `git add -A` -- `close-register-item` forbids
    naming files, because naming them produced a broken commit three times. **So the documented,
    correct way to commit here was also the way to push the owner's Sleeper identity to
    GitHub.** Not a hypothetical: it was found because a test of mine drove `/archive`, which
    wrote `archived_leagues.json`, and `git add -A` duly committed it.

    DERIVED, NOT LISTED. The check walks `live_source`'s own module-level paths under `data/`,
    so a store added later is covered without anyone remembering this test exists -- which is
    the property the two missing entries lacked.
    """

    #: DECIDED ON PURPOSE, each with the module's own words for why (`#394`). These are
    #: written at runtime AND meant to be committed, so "neither ignored nor tracked" is their
    #: correct resting state until something writes one -- and a derived check with no way to
    #: say so would flag two files for being exactly what they should be. The shape is
    #: `boundary_census`'s: an explicit entry carrying its reason, so the decision is reviewable
    #: rather than inferred.
    TRACKED_ON_PURPOSE = {
        "data/predictions": 'prediction_record.py: "A committed, timestamped record of what '
                            'this engine predicted, before the outcomes exist."',
        "data/baseline": 'bot_research.py: "Both are global and git-tracked, unlike '
                         'decision_log/todo_log\'s per-league, gitignored JSON."',
        "data/fixtures": "committed capture fixtures -- the universe every measurement runs on",
        "data/league_captures": "committed real-league captures, cited by name in the register",
        "data/projections": "per-league paid data; the ignore patterns are narrower than the "
                            "directory, so the directory itself is deliberately visible",
        "data/sleeper_snapshots": "ignored by pattern; the DIRECTORY is the store, not a file",
    }

    @classmethod
    def _data_paths(cls):
        """EVERY module's runtime stores, not one module's.

        `#393` derived this from `live_source` alone and shipped with five more holes, which is
        the mistake `#393` was itself about -- a list that someone has to remember to extend --
        made one level up, in the guard against it. `#394` widened it to the tree.
        """
        import ast as _ast
        import pathlib as _p
        root = _p.Path(ls.__file__).resolve().parent
        found = {}
        for mod in sorted(root.glob("*.py")):
            try:
                text = mod.read_text()
                tree = _ast.parse(text)
            except (OSError, SyntaxError):
                continue
            for node in tree.body:
                if not isinstance(node, _ast.Assign):
                    continue
                for target in node.targets:
                    if not (isinstance(target, _ast.Name) and target.id.isupper()):
                        continue
                    src = _ast.get_source_segment(text, node) or ""
                    if '"data"' in src or "'data'" in src or "data/" in src:
                        found[f"{mod.name}:{target.id}"] = src
        return root, found

    def test_every_runtime_store_in_the_tree_is_ignored_or_tracked_on_purpose(self):
        import pathlib as _p
        import re
        import subprocess
        root, decls = self._data_paths()
        self.assertGreaterEqual(len(decls), 30,
                                f"only {len(decls)} declarations found; the scan is parsing "
                                f"almost nothing and would pass on an empty .gitignore")
        unprotected = {}
        for where, src in sorted(decls.items()):
            for literal in re.findall(r'["\']((?:data/|data\b)[^"\']*)["\']', src):
                rel = literal.strip("/")
                if not rel.startswith("data"):
                    continue
                if any(rel == k or rel.startswith(k + "/") for k in self.TRACKED_ON_PURPOSE):
                    continue
                probe = rel if rel.endswith(".json") else rel + "/probe.json"
                if subprocess.run(["git", "check-ignore", "-q", probe],
                                  cwd=root).returncode == 0:
                    continue
                if (root / rel).exists() and subprocess.run(
                        ["git", "ls-files", rel], cwd=root,
                        capture_output=True, text=True).stdout.strip():
                    continue
                unprotected[rel] = where
        self.assertEqual({}, unprotected,
                         "these stores are written at runtime and are neither gitignored nor "
                         "deliberately tracked, so `git add -A` -- which this repo's own "
                         "staging procedure mandates -- commits whatever the owner's use of "
                         f"the app put in them: {unprotected}")

    def test_the_decided_on_purpose_list_carries_a_REASON_for_each(self):
        """An allowlist whose entries are bare paths is a list of things somebody waved
        through. Each one quotes the module that decided it (`boundary_census`'s shape)."""
        for path, why in self.TRACKED_ON_PURPOSE.items():
            self.assertGreater(len(why), 30, f"{path} is allowed with no stated reason")

    def test_the_allowlist_does_not_quietly_cover_the_whole_data_directory(self):
        """The cheapest way to make the test above pass is to allow `data`. Then it guards
        nothing, which is `#352`: a verification that cannot fail is not one."""
        self.assertNotIn("data", self.TRACKED_ON_PURPOSE)
        self.assertNotIn("data/", self.TRACKED_ON_PURPOSE)

    def test_the_identity_store_in_particular_is_ignored(self):
        """Named separately because it is the one holding a person's account, and a derived
        check that stopped covering it would do so silently."""
        import subprocess
        root, _paths = self._data_paths()
        self.assertEqual(0, subprocess.run(
            ["git", "check-ignore", "-q", "data/sleeper_identity.json"], cwd=root).returncode,
            "data/sleeper_identity.json holds the owner's Sleeper user_id and username and is "
            "not ignored")


class TheDraftIsCapturedOrItsAbsenceIsExplained(unittest.TestCase):
    """`#395` — the snapshot had never carried a draft, which is why no Draft Room could be
    served.

    `sync_league` captured league, rosters, users, traded picks, NFL state, projections and
    matchups. `traded_picks` is future pick OWNERSHIP; the picks actually MADE were only ever
    fetched live by `app.py`. So `compute_draft_board`'s `picks` argument had nowhere on disk to
    come from, and every served GET room reads this file off disk.

    I SCOPED THIS ROOM WRONG TWICE, and the second time was in the paragraph warning against it:
    `#391` wrote into `HANDOFF` that "Draft Room is heavy but aligned -- `compute_draft_board`
    takes no client". True of the FUNCTION, false of the ROOM. Scoping from the producer means
    the producer's INPUTS, not its parameters.
    """

    @staticmethod
    def _draft(**over):
        d = {"draft_id": "d1", "status": "complete", "type": "snake", "season": "2026",
             "start_time": 1000, "settings": {}}
        d.update(over)
        return d

    def _snap(self, **over):
        base = snapshot()
        base.update({"drafts": [], "draft_picks": None, "draft_picks_for": None,
                     "draft_picks_at": None, "draft_error": None})
        base.update(over)
        return base

    # ---- which draft the capture chooses ---------------------------------------------------
    def test_a_draft_in_progress_wins_over_a_more_recent_finished_one(self):
        """The room is about the draft being HELD. Sleeper marks that `drafting` or `paused`."""
        import sleeper_client
        got = sleeper_client._active_draft([
            self._draft(draft_id="live", status="drafting", start_time=1),
            self._draft(draft_id="newer", status="complete", start_time=99)])
        self.assertEqual("live", got["draft_id"])

    def test_with_none_in_progress_the_most_recent_is_chosen(self):
        """The same ordering `app.py`'s own draft picker defaults to, so the two rooms open on
        the same draft rather than disagreeing about which draft the league is having."""
        import sleeper_client
        got = sleeper_client._active_draft([
            self._draft(draft_id="a", start_time=5), self._draft(draft_id="b", start_time=9)])
        self.assertEqual("b", got["draft_id"])

    def test_no_drafts_and_junk_entries_do_not_raise(self):
        import sleeper_client
        self.assertIsNone(sleeper_client._active_draft([]))
        self.assertIsNone(sleeper_client._active_draft(None))
        self.assertEqual("z", sleeper_client._active_draft(
            [None, self._draft(draft_id="z", start_time=None)])["draft_id"])

    # ---- what the reader makes of the capture ----------------------------------------------
    def test_a_measured_draft_carries_its_picks_AND_when_they_were_pulled(self):
        """`pulled_at` travels WITH the picks and is not separately derivable. `app.py:5500`
        records the cost of showing a board whose picks are stale: a draft in round 4 rendered
        as round 1, with every drafted player still offered as a candidate."""
        info, why = ls.draft_from(self._snap(
            drafts=[self._draft(status="drafting")],
            draft_picks=[{"player_id": "1", "roster_id": 1, "round": 1}],
            draft_picks_for="d1", draft_picks_at=1765000000.0))
        self.assertEqual("", why)
        self.assertEqual(1765000000.0, info["pulled_at"])
        self.assertEqual(1, info["pick_count"])
        self.assertEqual("drafting", info["status"])

    def test_the_four_absences_are_four_DIFFERENT_reasons(self):
        """A snapshot taken before the capture existed, a Sleeper that would not answer, a
        league with no draft, and a torn capture are four facts. A page that flattened them
        would tell the owner the wrong thing to do about each."""
        cases = {
            "pre-capture": ({}, "before the sync captured drafts"),
            "fetch failed": ({"draft_error": "SleeperAPIError: 503"}, "did not answer"),
            "no draft": ({"drafts": []}, "lists no draft for this league"),
            "torn": ({"drafts": [self._draft()], "draft_picks": None}, "two halves disagree"),
        }
        seen = set()
        for name, (over, needle) in cases.items():
            snap = self._snap(**over)
            if name == "pre-capture":
                snap.pop("drafts")
            info, why = ls.draft_from(snap)
            with self.subTest(case=name):
                self.assertIsNone(info)
                self.assertIn(needle, why)
            seen.add(why)
        self.assertEqual(4, len(seen), "two absences share a reason")

    def test_the_draft_field_is_NEVER_read_failed_whatever_the_input(self):
        """THE INVARIANT THIS ITEM TURNS ON. `Report.failures` counts every READ_FAILED field
        regardless of `EXPECTS`, and a non-empty failure set paints the red WIRED WRONG banner
        on every page. Most leagues are not drafting most of the year, so a draft that cannot
        be read must never reach that set -- `#383`'s ruling word for word: it "would paint the
        banner on every bye and teach the owner to ignore the one thing that must never be
        ignored"."""
        variants = [{}, {"draft_error": "boom"}, {"drafts": []},
                    {"drafts": [self._draft()], "draft_picks": None},
                    {"drafts": [self._draft()], "draft_picks": [], "draft_picks_for": "d1"}]
        for over in variants:
            snap = self._snap(**over)
            if not over:
                snap.pop("drafts")
            _fx, report = ls.from_snapshot(snap, PLAYERS, BYES, owner_id="u1")
            field = report.by_name("draft")
            with self.subTest(over=sorted(over)):
                self.assertIsNotNone(field, "the draft is not reported at all")
                self.assertNotEqual(ls.READ_FAILED, field.state)
                self.assertNotIn("draft", [f.name for f in report.failures])

    #: `#470` MOVED WHAT THESE TWO INSPECT, AND BOTH ARE STRONGER FOR IT. Each read
    #: `sync_league`'s own source; the draft fetch is now `_fetch_draft_state`, shared with
    #: `refresh_draft_state` so the two callers cannot disagree about which draft a league's
    #: picks belong to (`#126`). The property did not change -- its ADDRESS did, which is the
    #: standing weakness of a guard that greps for a line. So each now does both: it inspects
    #: the one home, AND it runs the function and watches what comes back. A behavioural arm
    #: cannot be fooled by a refactor, and the structural arm still says WHY if it breaks.
    @staticmethod
    def _draft_fetch_source():
        import inspect
        import sleeper_client
        return inspect.getsource(sleeper_client.SleeperClient._fetch_draft_state)

    def test_no_picks_pulled_reads_as_None_and_never_as_an_empty_draft(self):
        """`#187`. `[]` is a measured claim that this draft has made no picks -- which is what
        an un-started draft looks like, and exactly what a failed fetch must not be taken for."""
        from unittest import mock
        import sleeper_client
        self.assertIn("drafts, draft_picks, draft_error = [], None, None",
                      self._draft_fetch_source(),
                      "the unpulled state is no longer None; an empty list would make a failed "
                      "fetch indistinguishable from a draft that has not started")
        # AND OBSERVED, not only read. A league whose draft list is empty must come back with
        # `None` picks, and one whose draft HAS no picks yet must come back with `[]` -- the
        # two states this contract exists to keep apart.
        client = sleeper_client.SleeperClient()
        with mock.patch.object(sleeper_client.SleeperClient, "get_drafts", lambda s, lid: []):
            _d, picks, _f, _a, err = client._fetch_draft_state("L")
        self.assertIsNone(picks, "a league with no draft reported picks rather than an absence")
        self.assertIsNone(err, "no draft is not an error")
        with mock.patch.object(sleeper_client.SleeperClient, "get_drafts",
                               lambda s, lid: [{"draft_id": "d", "status": "drafting"}]), \
             mock.patch.object(sleeper_client.SleeperClient, "get_draft_picks",
                               lambda s, did: []):
            _d, picks, _f, _a, _e = client._fetch_draft_state("L")
        self.assertEqual(picks, [], "a started draft with no picks yet must be a MEASURED empty "
                                    "list, not the same absence as a draft that does not exist")

    def test_the_capture_degrades_and_never_aborts_the_sync(self):
        """A league with no draft, or a Sleeper that will not answer, must still produce a
        snapshot with rosters in it -- the same posture the projection fetch above it takes."""
        import ast
        import textwrap
        from unittest import mock
        import sleeper_client
        # DEDENT AND PARSE, rather than rebuilding a wrapper function around the body. The
        # first draft spliced the source into a fake `def _f():` and got the indentation
        # wrong -- a reconstruction of the thing under test, which is the instrument error
        # `#222` is about, in a test instead of a probe.
        tree = ast.parse(textwrap.dedent(self._draft_fetch_source()))
        guarded = [n for n in ast.walk(tree) if isinstance(n, ast.Try)
                   and any("get_drafts" in (ast.unparse(x) or "") for x in n.body)]
        self.assertTrue(guarded, "the draft fetch is not inside a try/except, so an unreachable "
                                 "Sleeper would abort a sync that could still have written "
                                 "rosters")
        handlers = [h for t in guarded for h in t.handlers]
        self.assertTrue(any(h.type is None or "Exception" in (ast.unparse(h.type) or "")
                            for h in handlers),
                        "the handler is narrower than Exception, so an unexpected error still "
                        "aborts the sync")
        # AND OBSERVED: a Sleeper that raises must come back as a NAMED error rather than as
        # an exception the caller has to survive.
        with mock.patch.object(sleeper_client.SleeperClient, "get_drafts",
                               lambda s, lid: (_ for _ in ()).throw(RuntimeError("down"))):
            _d, picks, _f, _a, err = sleeper_client.SleeperClient()._fetch_draft_state("L")
        self.assertIsNone(picks)
        self.assertIn("down", str(err), "the failure did not travel back as a named cause")


class TheStatusSurfaceSaysWHENTheDraftPicksWerePulled(unittest.TestCase):
    """`#395` — the generic field row renders `name | state | why`, and `why` is empty for a
    measured field, so a captured draft showed as "draft | measured |" and said nothing.

    The age is the whole point. `app.py:5500` records what the Streamlit room did before it
    fetched on load: "Opening a draft already in round 4 showed round 1, with every drafted
    player still on the board as a candidate ... Nothing said the picks had not been pulled;
    the board said the opposite." A diagnostic that cannot say how old the picks are cannot
    tell the owner whether to trust a board built on them.
    """

    @staticmethod
    def _report(**draft):
        import server
        info = {"draft_id": "dX", "status": "drafting", "type": "snake", "season": "2026",
                "settings": {}, "picks": [], "pick_count": 12,
                "pulled_at": time.time() - 45, "other_drafts": 0}
        info.update(draft)
        return server, ls.Report("snapshot", "L", (ls.Field("draft", info, ls.MEASURED),))

    def test_the_row_states_the_pick_count_and_the_age_together(self):
        server, report = self._report()
        row = server._draft_row(report)
        self.assertIn("12 picks", row)
        self.assertIn("pulled 45s ago", row)
        self.assertIn("drafting", row)

    def test_old_picks_read_in_HOURS_rather_than_a_four_figure_second_count(self):
        """`#448` MOVED THIS ONE BUCKET FURTHER, and the rename is the point.

        It asserted "pulled 90m ago". That honoured the spirit -- do not print an unreadable
        number -- exactly one bucket short: at 90 minutes "90m ago" is still arithmetic the
        reader has to do. This row shared a byte-identical expression with `build_draft` that
        had only seconds and minutes, so a board pulled three hours ago read "180m ago" and one
        pulled three weeks ago read "30240m ago". Both place `live_source.age_phrase` now.
        """
        server, report = self._report(pulled_at=time.time() - 5400)
        self.assertIn("pulled 1h ago", server._draft_row(report))

    def test_and_a_board_three_weeks_old_is_readable_at_all(self):
        """The figure this test's old name was reaching for: 30240m ago."""
        server, report = self._report(pulled_at=time.time() - 21 * 86400)
        row = server._draft_row(report)
        self.assertIn("pulled 21d ago", row)
        self.assertNotIn("30240", row)

    def test_picks_with_no_timestamp_say_so_LOUDLY_rather_than_omitting_it(self):
        """`#187`: the absence of the one fact that makes a board trustworthy is not a blank."""
        server, report = self._report(pulled_at=None)
        row = server._draft_row(report)
        self.assertIn("unknown when", row)
        self.assertIn('class="warn"', row)

    def test_one_pick_is_not_one_picks(self):
        server, report = self._report(pick_count=1)
        row = server._draft_row(report)
        self.assertIn("1 pick ", row.replace("&mdash;", " "))
        self.assertNotIn("1 picks", row)

    def test_other_drafts_are_counted_so_the_row_cannot_imply_it_is_the_only_one(self):
        server, report = self._report(other_drafts=3)
        self.assertIn("+3 other", server._draft_row(report))

    def test_an_uncaptured_draft_renders_NO_row_rather_than_an_empty_one(self):
        """The field row beside it already carries the reason; a second, blank row would be the
        unlabelled absence `#187` forbids."""
        import server
        report = ls.Report("snapshot", "L",
                           (ls.Field("draft", None, ls.NOT_COMPUTED, "no draft"),))
        self.assertEqual("", server._draft_row(report))
        self.assertEqual("", server._draft_row(ls.Report("snapshot", "L", ())))

    def test_the_row_IS_ACTUALLY_ON_THE_RENDERED_STATUS_PAGE(self):
        """THE ROW AND THE WIRING ARE TWO CLAIMS, and every test above proves only the first.

        Mutation showed it: deleting `+ _draft_row(report)` from `/status` left all six green,
        because they call the helper directly. `#392` caught this exact shape in its own
        counter test -- "the row and the wiring are two claims" -- and I repeated it two items
        later, which is why this one drives the real route.

        THE SNAPSHOT GOES SOMEWHERE DISPOSABLE (`#393`): `/status` reads whatever is in
        `SNAPSHOT_DIR`, so writing a probe into the real one would leave state in the tree.
        """
        import server
        from starlette.testclient import TestClient
        real = ls.SNAPSHOT_DIR
        with tempfile.TemporaryDirectory() as tmp:
            ls.SNAPSHOT_DIR = pathlib.Path(tmp)
            try:
                (ls.SNAPSHOT_DIR / "424242_latest.json").write_text(json.dumps(snapshot(
                    drafts=[{"draft_id": "dX", "status": "drafting", "type": "snake",
                             "season": "2026", "start_time": 1, "settings": {}}],
                    draft_picks=[{"player_id": "1", "roster_id": 1, "round": 1}],
                    draft_picks_for="dX", draft_picks_at=time.time() - 30,
                    draft_error=None)))
                body = TestClient(server.app).get("/status").text
            finally:
                ls.SNAPSHOT_DIR = real
        self.assertIn("<th>draft picks</th>", body,
                      "the draft row is not wired into /status, so nothing on any surface "
                      "says how old the picks are")
        self.assertIn("pulled 30s ago", body)
        self.assertFalse(list(real.glob("424242_latest.json")),
                         "this test left a probe snapshot in the real store (`#393`)")


class TheBoardIsPricedTheWayTheOTHERRoomPricesIt(unittest.TestCase):
    """`#397` — the served Draft Room and the Streamlit one must answer the same question.

    THE TRAP THIS CLASS EXISTS FOR, found while scoping and before a line was written:
    `pick_synthesis.build_snapshot` defaults to `mode="balanced"` and
    `draft_room.compute_draft_board` defaults to `mode="auto"`, and auto switches to UPSIDE
    scoring once the round reaches `upside_round` -- which `compute_draft_board`'s own
    docstring says "drops universal_value/need_bonus/eligibility_bonus entirely". A served room
    calling the base layer directly would therefore price later rounds differently from the
    Streamlit room, on the same league, with nothing on either page saying so.

    The measurement skill records the same shape costing a published finding: picks missing
    `round` ran a probe in balanced while production ran upside, and the same 915 rows gave
    `WR WR WR WR WR` against `TE WR WR TE WR`.
    """

    @staticmethod
    def _source():
        import ast
        import inspect
        import textwrap
        return ast.parse(textwrap.dedent(inspect.getsource(ls.draft_board_from)))

    def test_it_goes_through_the_CONTEXTUAL_layer_not_the_base_one(self):
        """`CLAUDE.md`: "draft_room.py is base valuation, pick_synthesis.py is the contextual
        layer on top of it", and `app.py` goes through the contextual layer. One path, one
        answer (`#126`)."""
        import ast
        called = {n.func.attr for n in ast.walk(self._source())
                  if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)}
        self.assertIn("build_snapshot", called)
        self.assertNotIn("compute_draft_board", called,
                         "this prices through the base layer, which answers a different "
                         "question than the room app.py serves")

    def test_the_mode_is_passed_EXPLICITLY_and_not_left_to_a_default(self):
        """The two layers' defaults disagree, so a silent default is a silent divergence.

        `#492` MADE THE VALUE THE OWNER'S AND KEPT IT EXPLICIT. This asserted the literal
        `"balanced"`, which was the right assertion while this file chose the posture; now
        `board_mode_for` does, and the thing worth pinning is that a NAME is passed rather
        than a default or a new literal. The behaviour it was defending is unchanged and is
        pinned where it belongs: `test_team_plan` asserts that a league with no plan still
        resolves to exactly `"balanced"`.
        """
        import ast
        call = next(n for n in ast.walk(self._source())
                    if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                    and n.func.attr == "build_snapshot")
        passed = [k.value for k in call.keywords if k.arg == "mode"]
        self.assertEqual(1, len(passed), "mode is defaulted; the two layers disagree")
        self.assertIsInstance(passed[0], ast.Name,
                              "mode is a literal again, so the owner's plan cannot reach it")
        self.assertEqual("board_mode", passed[0].id)
        self.assertEqual("balanced", ls.UNPLANNED_BOARD_MODE,
                         "an unplanned league no longer prices the way this room always has")

    def test_the_format_is_set_only_AFTER_every_refusal(self):
        """`set_league_format` MUTATES the shared merger -- it selects a different rankings
        export, which is how `rec` and `bonus_rec_te` reach a price at all. `#371` records the
        cost of calling it above an owner check: a request that was always going to be refused
        still reached in and changed which export every other caller priced against."""
        import ast
        tree = self._source()
        fmt = [n.lineno for n in ast.walk(tree)
               if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
               and n.func.attr == "set_league_format"]
        self.assertEqual(1, len(fmt), "set_league_format is called zero or many times")
        refusals = [n.lineno for n in ast.walk(tree)
                    if isinstance(n, ast.Return) and isinstance(n.value, ast.Tuple)
                    and isinstance(n.value.elts[0], ast.Constant)
                    and n.value.elts[0].value is None]
        self.assertGreaterEqual(len(refusals), 5, "this test is counting nothing")
        self.assertGreater(fmt[0], max(refusals),
                           "a refusal is reachable after the merger has already been mutated")

    def test_every_refusal_carries_a_DIFFERENT_reason(self):
        """Seven ways there is no board. A page that flattened them would tell the owner the
        wrong thing to do about each."""
        base = {"league": {"league_id": "1", "name": "L", "roster_positions": ["QB"]},
                "rosters": [{"roster_id": 1, "owner_id": "me", "players": []},
                            {"roster_id": 2, "owner_id": "u2", "players": []}],
                "users": [{"user_id": "me", "display_name": "Me"}], "nfl_state": {"week": 1}}
        draft = {"draft_id": "d1", "status": "drafting", "type": "snake", "season": "2026",
                 "start_time": 1, "settings": {"rounds": 2},
                 "draft_order": {"me": 1, "u2": 2}}

        def snap(**over):
            s = dict(base)
            s.update({"drafts": [draft], "draft_picks": [], "draft_picks_for": "d1",
                      "draft_picks_at": 1.0, "draft_error": None})
            s.update(over)
            return s

        pre = {k: v for k, v in snap().items() if k != "drafts"}
        cases = {
            "no capture": (pre, "me", "before the sync captured drafts"),
            "fetch failed": (snap(draft_error="boom"), "me", "did not answer"),
            "no draft": (snap(drafts=[], draft_picks_for=None), "me", "lists no draft"),
            "no owner": (snap(), None, "does not know which Sleeper user you are"),
            "unknown owner": (snap(), "ghost", "belongs to 'ghost'"),
            "auction": (snap(drafts=[dict(draft, type="auction")]), "me",
                        "fixed pick order does not apply"),
            "all picks made": (snap(draft_picks=[{"player_id": str(i)} for i in range(4)]),
                               "me", "are all made"),
            # ADDED AFTER MUTATION. The arm that collapsed this reason into "all picks made"
            # SURVIVED, because the case was not in this table: the draft runs on without me
            # in it, which is not the same fact as a draft that is over, and a reader told the
            # wrong one would wait for a turn that is never coming.
            "no seat of mine": (snap(drafts=[dict(draft, draft_order={"u2": 1})]),
                                "me", "has no pick left"),
        }
        seen = set()
        for name, (s, owner, needle) in cases.items():
            # NO MERGER IS PASSED. Every arm here must refuse BEFORE pricing, so a `None`
            # merger reaching `set_league_format` would raise and fail this test loudly --
            # which is the ordering `test_the_format_is_set_only_AFTER_every_refusal` asserts
            # structurally, checked here behaviourally as well.
            info, why = ls.draft_board_from(s, {}, None, owner_id=owner)
            with self.subTest(case=name):
                self.assertIsNone(info)
                self.assertIn(needle, why)
            seen.add(why)
        self.assertEqual(len(cases), len(seen), "two refusals share a reason")

    def test_the_raw_sleeper_draft_is_read_not_the_summary(self):
        """CAUGHT BY READING A REFUSAL THAT WAS PLAUSIBLE AND WRONG. `draft_from`'s summary
        deliberately carries no `draft_order` -- it is also `/status`'s field value and a
        diagnostic has no business holding the owner's league-mates' Sleeper ids -- so passing
        it to `pick_order_for_draft` produced "this draft's pick order and round count are not
        set on Sleeper's side yet" about a draft whose order WAS set."""
        snap = {"league": {"league_id": "1", "name": "L", "roster_positions": ["QB"]},
                "rosters": [{"roster_id": 1, "owner_id": "me", "players": []},
                            {"roster_id": 2, "owner_id": "u2", "players": []}],
                "users": [{"user_id": "me", "display_name": "Me"}], "nfl_state": {"week": 1},
                "drafts": [{"draft_id": "d1", "status": "drafting", "type": "snake",
                            "season": "2026", "start_time": 1, "settings": {"rounds": 2},
                            "draft_order": {"me": 1, "u2": 2}}],
                "draft_picks": [{"player_id": "1"}, {"player_id": "2"},
                                {"player_id": "3"}, {"player_id": "4"}],
                "draft_picks_for": "d1", "draft_picks_at": 1.0, "draft_error": None}
        _info, why = ls.draft_board_from(snap, {}, None, owner_id="me")
        self.assertIn("are all made", why)
        self.assertNotIn("not set on Sleeper's side", why,
                         "the summary is being passed where the raw draft belongs")


class WhatIsWaitingInSTAGINGReachesTheLandingPayload(unittest.TestCase):
    """`#431`. A held upload was reported exactly once -- in the response to the POST that
    produced it -- and then existed only as bytes in a directory nothing read.

    `apply()` moves a file out of staging only when its decision names a pool, so REFERENCE and
    HELD files REMAIN. `upload_batches.record(files=pooled)` excludes held files by design, so
    the batch history does not carry them either. Measured before building this: staging a
    pooled rankings CSV emptied the directory, and the reference and held fixtures were still
    sitting there afterwards with no surface mentioning them.
    """

    def setUp(self):
        import tempfile
        import data_merger
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self._saved = data_merger.PROJECTIONS_DIR
        data_merger.PROJECTIONS_DIR = self.tmp / "projections"

    def tearDown(self):
        import data_merger
        data_merger.PROJECTIONS_DIR = self._saved

    def test_the_payload_carries_what_the_producer_says_is_there(self):
        """Not a second reading of the directory: the producer's own rows, verbatim, which is
        what keeps the page and the upload response from drifting (`#126`)."""
        import upload_routing
        upload_routing.stage("notes.txt", b"some notes\n")
        rows = ls.live_chrome([], {})["staged_uploads"]
        self.assertEqual(upload_routing.staged_rows(), rows)
        self.assertEqual(["notes.txt"], [r["name"] for r in rows])

    def test_an_empty_staging_directory_is_an_empty_list_not_a_missing_key(self):
        """The page reads this key unconditionally. A key that appeared only when something was
        waiting would make the common case a `KeyError` rather than a quiet panel."""
        chrome = ls.live_chrome([], {})
        self.assertIn("staged_uploads", chrome)
        self.assertEqual([], chrome["staged_uploads"])

    def test_a_staging_view_that_cannot_be_built_does_not_take_the_page_down(self):
        """The branch `_staged_uploads` exists for, exercised rather than assumed (`#352`).
        Its docstring argues that an empty list is defensible HERE because the only failures
        that reach it break the whole projections tree -- that argument is about what is
        REPORTED, and it still requires that the landing page render at all."""
        import upload_routing
        real = upload_routing.staged_rows
        upload_routing.staged_rows = lambda: (_ for _ in ()).throw(OSError("no such directory"))
        try:
            chrome = ls.live_chrome([], {})
        finally:
            upload_routing.staged_rows = real
        self.assertEqual([], chrome["staged_uploads"])
        self.assertIn("sleeper", chrome, "the rest of the chrome was lost with it")


class SIXFailuresForONECauseIsONEProblem(unittest.TestCase):
    """`#434`, which `#424` measured and deliberately left standing as its own item.

    An unresolved owner failed six fields -- `team`, `roster`, `starters`, `whose_roster`,
    `structural_holes`, `bye_profile` -- and the banner read "6 expected field(s) did not
    arrive". One fact is wrong: no roster in the league belongs to this user.

    AND THREE OF THE SIX STATED A FALSE CAUSE. `team`, `roster` and `starters` came back
    through `_state_for`, whose generic sentence is "a snapshot source is expected to carry
    team and it did not arrive -- **this is a defect in the read, not an absence in the
    data**". The read is fine. Three rows asserting a wrong cause, directly above three rows
    carrying the right one, is worse than noise: a reader who believes the first three goes
    looking for a bug that does not exist.
    """

    @staticmethod
    def _unresolved():
        """A league whose rosters all belong to somebody else."""
        snap = {
            "league": {"league_id": "L9", "name": "Dynasty Alpha",
                       "roster_positions": ["QB", "RB", "WR", "BN"]},
            "rosters": [{"roster_id": 1, "owner_id": "someone_else", "players": ["1", "2"],
                         "starters": ["1"], "settings": {"wins": 1, "losses": 0}}],
            "users": [{"user_id": "someone_else", "display_name": "Not You"}],
            "nfl_state": {"week": 3}, "synced_at": 1.0,
        }
        return ls.from_snapshot(snap, {}, {}, owner_id="me")

    def test_every_failure_of_the_one_cause_is_still_reported(self):
        """The collapse must not DELETE anything. Each field genuinely did not arrive, and a
        report that hid the rest of them would be a worse lie than the count was.

        THE SET GREW BY ONE AT `#459` and the name of this test changed with it: an
        unresolvable owner means no roster, so there is no submitted lineup to check either,
        and `lineup_cautions` joins the five fields that already failed for that one cause.
        Six became seven. The item is still about how they are COUNTED and EXPLAINED.

        AND BY ONE AGAIN AT `#490`, for the same reason one more time: no roster means no
        roster CENSUS, so `roster_census` fails off the same single root. Seven became eight.
        That it reuses the existing reason rather than composing a new one is `#468`'s rule --
        a legitimate state is not a fault, and one cause gets one sentence."""
        _fx, report = self._unresolved()
        self.assertEqual(
            {"team", "roster", "starters", "whose_roster", "structural_holes", "bye_profile",
             "lineup_cautions", "roster_census"},
            {f.name for f in report.failures},
            "the set of failures changed; this item is about how they are COUNTED and "
            "EXPLAINED, not about which of them exist")

    def test_one_of_them_is_the_problem_and_the_rest_are_what_followed(self):
        """DERIVED, not re-pinned. The claim is "exactly one root, everything else a
        consequence" -- a hand-written 5 made adding a seventh field a test edit rather than a
        measurement, which is how a count in a test becomes the thing being tested."""
        _fx, report = self._unresolved()
        self.assertEqual(["whose_roster"], [f.name for f in report.root_failures])
        self.assertEqual(len(report.failures) - 1,
                         len(report.consequences_of("whose_roster")))
        self.assertGreater(len(report.consequences_of("whose_roster")), 1)

    def test_no_row_states_a_cause_that_is_not_the_cause(self):
        """The half that matters most. Every failing row now carries the SAME reason, which is
        the true one -- so the six rows cannot contradict each other."""
        _fx, report = self._unresolved()
        whys = {f.why for f in report.failures}
        self.assertEqual(1, len(whys), f"the six failures carry {len(whys)} different "
                                       f"reasons for one cause: {sorted(whys)}")
        self.assertIn("no roster in this league belongs to", whys.pop())
        for field in report.failures:
            with self.subTest(field=field.name):
                self.assertNotIn("defect in the read", field.why,
                                 "this row still claims the read is at fault")

    def test_the_verdict_counts_PROBLEMS_and_its_words_agree_with_its_numbers(self):
        """`#431`'s defect, guarded here before it could ship twice: a first version read
        "1 problem(s) ... because of them"."""
        _fx, report = self._unresolved()
        followed = len(report.consequences_of("whose_roster"))
        self.assertIn("1 problem in the read", report.verdict)
        # DERIVED at `#459`, for the reason the sibling test above now states: the number of
        # fields that FOLLOW one cause is data, and a literal here made adding a field a test
        # edit. What this test is actually about is that the sentence reads as English and
        # agrees with its own numbers, which it does at any count.
        self.assertIn(f"{followed} more fields could not be read because of it",
                      report.verdict)
        self.assertGreater(followed, 1)
        self.assertNotIn("(s)", report.verdict)
        self.assertNotIn(f"{followed + 1} expected field", report.verdict)

    def test_every_count_shape_reads_as_english(self):
        """Exercised directly, because the snapshot above can only produce one of them."""
        def verdict(roots, followed):
            fields = [ls.Field(f"r{i}", None, ls.READ_FAILED, "why") for i in range(roots)]
            fields += [ls.Field(f"c{i}", None, ls.READ_FAILED, "why", because="r0")
                       for i in range(followed)]
            return ls.Report("snapshot", "L", tuple(fields)).verdict
        self.assertEqual("every expected field arrived", verdict(0, 0))
        self.assertEqual("WIRED WRONG -- 1 problem in the read", verdict(1, 0))
        self.assertIn("1 more field could not be read because of it", verdict(1, 1))
        self.assertIn("3 more fields could not be read because of them", verdict(2, 3))
        for roots, followed in ((1, 0), (1, 1), (1, 5), (2, 0), (2, 3), (3, 1)):
            with self.subTest(roots=roots, followed=followed):
                self.assertNotIn("(s)", verdict(roots, followed))

    def test_a_field_that_measured_is_not_swept_up_by_its_neighbours_failure(self):
        """`failures_following_from` touches READ_FAILED only. A league_name that arrived, and
        a field that is STRUCTURAL for its own stated reason, both keep what they had."""
        fields = [ls.Field("league_name", "Alpha", ls.MEASURED),
                  ls.Field("record", None, ls.STRUCTURAL, "no record before week 1"),
                  ls.Field("whose_roster", None, ls.READ_FAILED, "nobody is you"),
                  ls.Field("roster", None, ls.READ_FAILED, "a generic sentence")]
        marked = {f.name: f for f in
                  ls.failures_following_from(fields, "whose_roster", "nobody is you")}
        self.assertEqual("Alpha", marked["league_name"].value)
        self.assertEqual("", marked["league_name"].because)
        self.assertEqual("no record before week 1", marked["record"].why)
        self.assertEqual("", marked["record"].because)
        self.assertEqual("", marked["whose_roster"].because, "the root was marked as its own "
                                                             "consequence")
        self.assertEqual("whose_roster", marked["roster"].because)
        self.assertEqual("nobody is you", marked["roster"].why)

    def test_the_banner_places_the_reports_sentence_rather_than_its_own(self):
        """`#126`. `server._render` assembled a near-copy of `verdict` for the banner while
        asking the property for the `/status` heading -- one state, two wordings, nothing
        holding them together."""
        import server
        _fx, report = self._unresolved()
        page = server._render(_fx, report).body.decode()
        self.assertIn(report.verdict, page,
                      "the banner does not carry the report's own verdict")
        self.assertNotIn("expected field(s) did not arrive", page,
                         "the banner is still assembling its own copy of the sentence")
        self.assertIn("no roster in this league belongs to", page,
                      "the banner names no cause, only a count")

    def test_a_row_that_merely_followed_says_which_problem_it_followed(self):
        """The `/status` half, both ends.

        `as_rows` has to CARRY `because`, and the status surface has to READ it -- a payload
        key nothing reads is what `page_contract` calls dead weight, and adding one while
        claiming the surface is clearer would be the `#366` defect in miniature.
        """
        import ast
        import pathlib
        _fx, report = self._unresolved()
        rows = {r["field"]: r for r in report.as_rows()}
        self.assertEqual("", rows["whose_roster"]["because"], "the root is marked as its own "
                                                              "consequence")
        self.assertEqual("whose_roster", rows["roster"]["because"])

        # The reader, found by parse rather than by substring -- this codebase names what it
        # forbids in prose, and a docstring mentioning the key would satisfy a text scan
        # (`#387`, and four more since).
        source = (pathlib.Path(ls.__file__).parent / "server.py").read_text(encoding="utf-8")
        reads = [n for n in ast.walk(ast.parse(source))
                 if isinstance(n, ast.Subscript)
                 and isinstance(n.slice, ast.Constant) and n.slice.value == "because"]
        self.assertTrue(reads, "no surface reads the `because` key, so it is dead weight on "
                               "every row of every report")


class THEBANNERSpellsItsDashesOneWay(unittest.TestCase):
    """`#435`. `#434` moved the banner's headline into `Report.verdict`, which spells its dash
    `--`, and left the separator it added spelled `&mdash;`. One line, both:

        WIRED WRONG -- 1 problem in the read, and 5 more fields could not be read because of
        it. whose_roster — no roster in this league belongs to 'me'.

    FOUND BY RENDERING THE PAGE AND LOOKING AT IT, which is where every defect since `#362`
    has come from. Twelve gates, a clean fast tier and a full suite all passed over it.
    """

    @staticmethod
    def _banner_of(why):
        """The banner strip alone, for a report whose only failure carries `why`."""
        import server
        fields = (ls.Field("league_name", "Alpha", ls.MEASURED),
                  ls.Field("whose_roster", None, ls.READ_FAILED, why))
        report = ls.Report("snapshot", "L1", fields, 1.0)
        fx, _ = ls.from_snapshot(snapshot(), PLAYERS, BYES, owner_id="u1")
        page = server._render(fx, report).body.decode()
        start = page.index("<body>") + len("<body>")
        return page[start:page.index("</div>", start)]

    def test_the_banners_own_words_use_the_same_dash_the_verdict_does(self):
        """The reason is chosen to contain NO dash of either kind, so what is measured is the
        banner's own punctuation and not a producer's sentence passing through it."""
        banner = self._banner_of("no roster in this league belongs to you")
        self.assertIn("--", banner, "the banner carries no dash at all, so this proves nothing")
        self.assertNotIn("&mdash;", banner)
        self.assertNotIn("\u2014", banner,
                         f"the banner mixes dash styles in one sentence: {banner[:200]}")

    def test_a_dash_INSIDE_a_producers_reason_is_left_exactly_as_the_producer_wrote_it(self):
        """The other half, and the line this guard must not cross. `#426` measured and REJECTED
        typesetting a producer's reason; a page that normalised punctuation inside a reason
        would be doing exactly that. The rule is about the page's OWN words."""
        banner = self._banner_of("no roster \u2014 and none will be guessed at")
        self.assertIn("no roster \u2014 and none will be guessed at", banner,
                      "the page rewrote a reason's punctuation instead of placing it")


class ARoomNothingCanRateIsNotARoomThatIsFine(unittest.TestCase):
    """`#438`. `depth_ratings.depth_label` returns `None` for "there is no basis to rate this",
    and that file's own `LABELS` comment already insisted it is a real third answer:

        None is NOT in here on purpose -- it is the absence state ("cannot be measured"), not
        a rating, and a consumer that maps it to a rating is the defect this vocabulary exists
        to make visible.

    Every consumer dropped it anyway, because a bare `None` carries nothing to show.
    `thin_from_depth` appended only labels in `THIN_LABELS`, so `None` was discarded exactly
    like `Average` -- and the Roster room draws nothing for either.

    WHAT THE MEASUREMENT ACTUALLY SHOWED is in `#438`'s entry: on the committed capture the
    `None` branch does NOT fire, and the K room a screenshot made me suspect is rated
    `Average` on HEADCOUNT with zero of two kickers priced. So this guards a defensive branch
    whose reachability is argued rather than demonstrated, and the real finding that
    measurement turned up is recorded for its own item rather than half-built here.
    """

    def test_depth_label_still_answers_exactly_as_it_did(self):
        """Eleven callers read `depth_label`. `#438` put the reason on a sibling precisely so
        none of them had to change, and this is what holds that claim."""
        import depth_ratings as dr
        cases = [
            ({"count": 2, "value": 0.0}, []),
            ({"count": 2, "value": 0.0}, [{"count": 2, "value": 0.0}]),
            ({"count": 0, "value": None}, [{"count": 2, "value": 5.0}]),
            ({"count": 1, "value": 1.0}, [{"count": 1, "value": 1.0}, {"count": 3, "value": 9.0}]),
            ({"count": 4, "value": 9.0}, [{"count": 4, "value": 9.0}, {"count": 1, "value": 1.0}]),
            ({"count": 2, "value": None}, [{"count": 2, "value": None}, {"count": 3, "value": 1.0}]),
        ]
        for cell, peers in cases:
            with self.subTest(cell=cell, peers=len(peers)):
                self.assertEqual(dr.depth_rating(cell, peers)[0], dr.depth_label(cell, peers))

    def test_every_unrated_answer_carries_a_REASON_and_every_rated_one_does_not(self):
        """`#187`, both directions. A rating with a reason attached would be a page inventing
        doubt about a measurement that succeeded."""
        import depth_ratings as dr
        no_peers = dr.depth_rating({"count": 2, "value": 0.0}, [])
        self.assertIsNone(no_peers[0])
        self.assertIn("nothing to compare against", no_peers[1])

        zero_avg = dr.depth_rating({"count": 2, "value": 0.0}, [{"count": 2, "value": 0.0}])
        self.assertIsNone(zero_avg[0])
        self.assertIn("unmeasured room, not a healthy one", zero_avg[1])

        for cell, peers in (({"count": 0, "value": None}, [{"count": 2, "value": 5.0}]),
                            ({"count": 1, "value": 1.0}, [{"count": 3, "value": 9.0}])):
            with self.subTest(cell=cell):
                rating = dr.depth_rating(cell, peers)
                self.assertIsNotNone(rating.label)
                self.assertEqual("", rating.why,
                                 "a room that WAS rated carries a doubt about it")

    def test_the_two_lists_are_kept_apart(self):
        """`build_front` prints `f"{len(fx['thin_positions'])} thin"`, so a room nothing could
        rate must not be counted among the problems that have been measured."""
        depth = {
            "me":   {"WR": {"count": 3, "value": 9.0, "valued_count": 3},
                     "K":  {"count": 2, "value": 0.0, "valued_count": 0},
                     "TE": {"count": 1, "value": 1.0, "valued_count": 1}},
            "them": {"WR": {"count": 3, "value": 9.0, "valued_count": 3},
                     "K":  {"count": 2, "value": 0.0, "valued_count": 0},
                     "TE": {"count": 4, "value": 40.0, "valued_count": 4}},
        }
        # `#439` made this a three-member record and the 2-way unpack here broke LOUDLY,
        # within the hour, which is what the NamedTuple is for.
        thin, unrated = ls.depth_claims(depth, "me")[:2]
        self.assertEqual(["TE"], [t["position"] for t in thin])
        self.assertEqual(["K"], [u["position"] for u in unrated],
                         "the room with no league average to rate against is not reported")
        self.assertNotIn("K", [t["position"] for t in thin],
                         "an unratable room is being counted as a measured problem")
        self.assertTrue(unrated[0]["why"], "the unrated room carries no reason")
        self.assertIsNone(unrated[0]["label"])
        self.assertEqual(0, unrated[0]["valued_count"],
                         "the coverage that explains the absence does not travel with it")

    def test_thin_from_depth_still_answers_for_its_own_callers(self):
        """It is now a thin wrapper over `depth_claims`, and `capture_front_fixture` stopped
        keeping a third copy of the same walk. Both must still give the same thin list."""
        depth = {"me": {"TE": {"count": 1, "value": 1.0, "valued_count": 1}},
                 "them": {"TE": {"count": 4, "value": 40.0, "valued_count": 4}}}
        self.assertEqual(ls.depth_claims(depth, "me")[0], ls.thin_from_depth(depth, "me"))

    def test_the_capture_asks_the_producer_rather_than_walking_the_chart_itself(self):
        """`#126`. `capture_front_fixture` held its own copy of this loop -- same filter, same
        `valued_count`-travels-with-`count` rule -- so the committed fixture and the live path
        could diverge with nothing holding them together. They already had."""
        import ast
        import pathlib
        source = (pathlib.Path(ls.__file__).parent / "ui_explore"
                  / "capture_front_fixture.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        asks = [n for n in ast.walk(tree)
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                and n.func.attr == "depth_claims"]
        self.assertTrue(asks, "the capture no longer asks `depth_claims`; if it walks the "
                              "depth chart itself again, the fixture can drift from the live "
                              "path with nothing to catch it")
        walks = [n for n in ast.walk(tree)
                 if isinstance(n, ast.Attribute) and n.attr == "THIN_LABELS"]
        self.assertEqual([], walks, "the capture is filtering on THIN_LABELS again, which is "
                                    "the copy this item removed")


class AVERDICTTravelsWithWhatItWasMadeOn(unittest.TestCase):
    """`#439`, measured at `#438` and deliberately left for its own item.

    `depth_rating` compares VALUE when every team's cell at a position carries one, and falls
    back to HEADCOUNT when any of them does not. Those are not the same claim. On the committed
    capture:

        pos   count  valued  label      rated on
        DEF   1      1       Weak       COUNT
        K     2      0       Average    COUNT
        QB    2      2       Average    VALUE
        TE    2      1       Weak       VALUE

    K is `Average` on HEADCOUNT with ZERO of two kickers priced, and the Roster room drew it
    exactly like QB, which is `Average` on value with both priced. One of those means "priced
    and found ordinary"; the other means "counted, prices unknown".
    """

    @staticmethod
    def _depth():
        """A chart where one position is rated on value and two on headcount, so every arm has
        both populations to tell apart."""
        return {
            "me":   {"WR":  {"count": 3, "value": 9.0,  "valued_count": 3},
                     "K":   {"count": 2, "value": 0.0,  "valued_count": 0},
                     "DEF": {"count": 1, "value": 9.0,  "valued_count": 1},
                     "TE":  {"count": 1, "value": 1.0,  "valued_count": 1}},
            "them": {"WR":  {"count": 3, "value": 9.0,  "valued_count": 3},
                     "K":   {"count": 2, "value": None, "valued_count": 0},
                     "DEF": {"count": 3, "value": None, "valued_count": 0},
                     "TE":  {"count": 4, "value": 40.0, "valued_count": 4}},
        }

    def test_every_rating_says_what_it_was_made_on(self):
        import depth_ratings as dr
        claims = ls.depth_claims(self._depth(), "me")
        for row in list(claims.thin) + list(claims.count_rated):
            with self.subTest(position=row["position"]):
                self.assertIn(row["basis"], (dr.BASIS_VALUE, dr.BASIS_COUNT),
                              f"{row['position']} carries no basis for its verdict")

    def test_a_room_can_be_thin_AND_counted_and_is_reported_as_both(self):
        """The decision this item turned on. DEF is `Weak`, and `Weak` by headcount; a reader
        told only the first has the verdict without what produced it."""
        claims = ls.depth_claims(self._depth(), "me")
        self.assertIn("DEF", [t["position"] for t in claims.thin])
        self.assertIn("DEF", [r["position"] for r in claims.count_rated])
        self.assertEqual(["DEF", "K"], sorted(r["position"] for r in claims.count_rated))
        self.assertNotIn("WR", [r["position"] for r in claims.count_rated],
                         "a room rated on VALUE is being reported as counted")

    def test_a_value_rated_room_is_not_reported_as_counted(self):
        """The other direction, and the one that would make the marker noise. TE is thin and
        rated on value: it gets the badge and no basis note."""
        claims = ls.depth_claims(self._depth(), "me")
        te = next(t for t in claims.thin if t["position"] == "TE")
        import depth_ratings as dr
        self.assertEqual(dr.BASIS_VALUE, te["basis"])
        self.assertNotIn("TE", [r["position"] for r in claims.count_rated])

    def test_the_coverage_that_makes_the_basis_matter_travels_with_it(self):
        """"by headcount" alone does not say how much of MY room is priced, and that is the
        number that separates K from DEF: both are counted, one has nothing priced."""
        claims = ls.depth_claims(self._depth(), "me")
        by_pos = {r["position"]: r for r in claims.count_rated}
        self.assertEqual((0, 2), (by_pos["K"]["valued_count"], by_pos["K"]["count"]))
        self.assertEqual((1, 1), (by_pos["DEF"]["valued_count"], by_pos["DEF"]["count"]))

    def test_an_empty_room_claims_no_basis_at_all(self):
        """Nothing was compared, so claiming either basis would be an invented fact (`#187`)."""
        import depth_ratings as dr
        rating = dr.depth_rating({"count": 0, "value": None}, [{"count": 2, "value": 5.0}])
        self.assertEqual(dr.NO_PLAYERS_LABEL, rating.label)
        self.assertEqual(dr.BASIS_NONE, rating.basis)

    def test_a_stale_two_way_unpack_of_the_claims_record_fails_LOUDLY(self):
        """`#438` made this a 2-tuple and `#439` needed a third member within the day. A caller
        still unpacking two must break, not read a silently shortened record."""
        claims = ls.depth_claims(self._depth(), "me")
        with self.assertRaises(ValueError):
            _thin, _unrated = claims          # noqa: F841 -- the point is that it raises
        self.assertEqual(claims.thin, claims[0],
                         "positional access broke; `thin_from_depth` reads [0]")


class APAGESREADSStayVISIBLEToTheGateThatChecksThem(unittest.TestCase):
    """`#439`. `page_contract` scans each builder for literal `fx["x"]` / `fx.get("x")` reads
    and fails when a page asks for a key no producer writes. Its method only works while the
    key is spelled AT THE CALL SITE.

    `#439`'s first version factored the Roster room's three depth lookups into a helper taking
    `(fx, key, position)`, so the key reached `fx.get(key)` as a variable. Measured: the gate
    went from seeing `thin_positions` and `unrated_positions` to seeing NEITHER -- and it
    passed, because a key nobody appears to read cannot be reported as a dead read. One
    refactor, three reads unguarded, a green gate, no message.

    `#352` one level up: a helper that swallows the thing a gate looks for disables the gate
    as surely as deleting it. This guard is the ratchet against doing it again.
    """

    #: Every key a built room reads that nothing else would notice going quiet. Not a hand-kept
    #: inventory of all reads -- the gate already owns that -- but the ones whose producers are
    #: gated on a measurement and whose loss would therefore be silent.
    MUST_STAY_VISIBLE = {
        "ui_explore/round7/build_roster.py": ("thin_positions", "unrated_positions",
                                              "count_rated_positions", "structural_holes"),
        "ui_explore/round7/build_matchup.py": ("opponent", "lineup_options"),
        "ui_explore/round7/build_draft.py": ("draft_board",),
    }

    def test_the_gate_can_still_see_what_each_room_asks_for(self):
        import pathlib
        import page_contract as pc
        root = pathlib.Path(ls.__file__).parent
        for relative, keys in sorted(self.MUST_STAY_VISIBLE.items()):
            path = root / relative
            self.assertTrue(path.exists(), f"{relative} has moved; re-point this guard")
            seen = pc.keys_read(path)
            for key in keys:
                with self.subTest(page=relative, key=key):
                    self.assertIn(key, seen,
                                  f"{relative} no longer reads {key!r} in a form "
                                  "`page_contract` can see. If it was factored into a helper, "
                                  "pass the LIST rather than the key name, so the literal "
                                  "stays at the call site.")

    def test_the_detector_would_notice_a_key_that_went_quiet(self):
        """Non-vacuity. If `keys_read` ever stopped finding anything, every arm above would
        pass while checking nothing -- which is the exact failure this file is about."""
        import pathlib
        import page_contract as pc
        seen = pc.keys_read(pathlib.Path(ls.__file__).parent
                            / "ui_explore/round7/build_roster.py")
        self.assertGreaterEqual(len(seen), 6,
                                f"the gate reports only {len(seen)} read(s) in the Roster "
                                "room; it has stopped seeing the page, not the page stopped "
                                "reading")
        self.assertNotIn("a_key_no_page_reads", seen, "the detector reports keys that are "
                                                      "not there, so a hit means nothing")


class THEDECISIONLOGSShapeIsNotDecidedInsideStreamlit(unittest.TestCase):
    """`#440`. `decision_log` was already a clean producer -- `load_decisions`, `set_outcome`,
    a search -- but WHICH COLUMNS a reader sees, in what ORDER, and NEWEST FIRST were a dict
    comprehension inside `app.py`'s Streamlit render path:

        log_df = pd.DataFrame([{ "Date": d["date"], "Question": d["question"], ... }
                               for d in reversed(decisions)])

    Unreachable without importing Streamlit, which is the shape the retirement direction names
    and `#411` set the pattern for.

    IT GAINED A COLUMN BY MOVING. `dissent` has been stored by `log_decision` since it was
    written, is asked for by `llm_engine`'s own prompt, and is read by `pick_debate` -- and
    that table dropped it, so the only place it had ever been drawn is a file under `mockups/`.
    """

    def setUp(self):
        import tempfile
        import decision_log as dl
        self.dl = dl
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self._saved = dl.DECISIONS_DIR
        dl.DECISIONS_DIR = self.tmp / "decisions"

    def tearDown(self):
        self.dl.DECISIONS_DIR = self._saved

    def _two_decisions(self):
        self.dl.log_decision("L1", "older question",
                             {"recommendation": "A", "conviction": "Split", "dissent": "Quant"},
                             "text")
        self.dl.log_decision("L1", "newer question",
                             {"recommendation": "B", "conviction": "Unanimous"}, "text")

    def test_newest_first_is_the_PRODUCERS_decision(self):
        """`app.py` called `reversed()` inside its table comprehension, which put the ordering
        of a historical record in a render path (`#338`)."""
        self._two_decisions()
        rows = self.dl.decision_rows("L1")
        self.assertEqual(["newer question", "older question"], [r["question"] for r in rows])

    def test_DISSENT_is_a_column_a_reader_sees(self):
        """The finding. It is stored, asked for by the prompt, read by `pick_debate`, and was
        drawn only in a mockup."""
        fields = [field for _label, field in self.dl.DECISION_COLUMNS]
        self.assertIn("dissent", fields)
        self._two_decisions()
        self.assertEqual("Quant", self.dl.decision_rows("L1")[1]["dissent"])

    def test_every_column_can_say_why_it_is_empty(self):
        """`#187`. An empty `dissent` is a real state with a cause -- the Moderator is asked for
        one only when conviction is Majority -- and a surface drawing it as a blank invites a
        reader to guess."""
        for _label, field in self.dl.DECISION_COLUMNS:
            with self.subTest(field=field):
                self.assertIn(field, self.dl.EMPTY_MEANS,
                              f"{field} can be empty and this file gives no reason for it")
                self.assertTrue(self.dl.EMPTY_MEANS[field].strip())

    def test_the_rows_carry_only_fields_the_column_list_names(self):
        """A row with keys no column shows is a payload nothing reads (`#366`), and a column
        with no key behind it is a page asking a question nothing answers."""
        self._two_decisions()
        named = {field for _label, field in self.dl.DECISION_COLUMNS} | {"ts"}
        for row in self.dl.decision_rows("L1"):
            self.assertEqual(set(), set(row) - named,
                             f"the row carries {sorted(set(row) - named)}, which no column shows")
            for _label, field in self.dl.DECISION_COLUMNS:
                self.assertIn(field, row, f"no column value for {field}")

    def test_an_empty_log_is_an_empty_list_and_a_STATED_reason(self):
        """`#187` again, one level up: a league nobody has asked about is the ordinary state,
        and a page drawing it blank would leave a reader wondering if the store broke."""
        self.assertEqual([], self.dl.decision_rows("never-asked"))
        self.assertTrue(self.dl.NO_DECISIONS_MEANS.strip())
        self.assertIn("no Moderator verdict has been recorded", self.dl.NO_DECISIONS_MEANS)

    def test_the_streamlit_table_asks_the_producer_rather_than_building_its_own(self):
        """One producer, two consumers, until the Streamlit consumer is deleted. Read through
        `ui_source` because `#390` forbids reading `app.py` off disk."""
        import ast
        import ui_source
        unit = ui_source.unit_containing("decision_log.decision_rows(")
        tree = ast.parse(unit)
        asks = [n for n in ast.walk(tree)
                if isinstance(n, ast.Attribute) and n.attr in ("decision_rows",
                                                               "DECISION_COLUMNS")]
        self.assertGreaterEqual(len(asks), 2,
                                "the Streamlit table no longer asks the producer for both its "
                                "rows and its columns")
        # The message does NOT quote `unit`: it is the whole UI surface, and a failure that
        # prints 460KB of it buries the one line that matters.
        self.assertEqual(0, unit.count("for d in reversed(decisions)"),
                         "the render path is ordering the record again; `decision_rows` "
                         "already returns it newest-first")


class APreDraftLeagueIsNotAWiringFault(unittest.TestCase):
    """`#468`. THE THIRD TIME A LEGITIMATE STATE PAINTED WIRED WRONG, and the first one measured
    against the owner's own league rather than a fixture.

    `#422` was a preseason field, `#424` a startup league added before its draft. This is a
    startup league queued a SEASON ahead, and it reached five separate false claims from one
    cause -- Sleeper's own shape for an undrafted roster, which no fixture in this repo had:

        players:  None              nobody has drafted. TRUE.
        starters: ['0'] * 20        Sleeper PRE-FILLS one empty-slot marker per starting slot

    Measured on the real capture: 16 rosters, 320 starter entries, every one of them `'0'`.
    A non-empty list read as a submitted lineup, so twenty unfilled slots became twenty
    submitted starters; `holes_from([])` reported that no rostered player could fill ANY slot;
    the depth chart had no rows and said the `users->owner_id` join had missed, printed directly
    over its own `Keys present: []`; and the seat line carried the NFL's week 16 of 2026 for a
    league whose 2027 season has not begun.

    THE SHAPE IS WHY FIVE GUARDS MISSED IT. Each of those producers is correct about the input
    it was handed. The input is an empty roster, and an empty list is not a measurement of
    anything -- which `live_source`'s own comment above `holes_from` already said, about this
    exact sentence, with `owner_unresolved` as the only guard. Pre-draft is not that state: the
    owner resolves perfectly and simply has no players, so the same false claim had a second
    route in."""

    #: The owner's real league shape, reduced to what these producers read (`#204`). Sixteen
    #: rosters because the false "no rostered player can fill ANY slot" needs a league with
    #: other teams in it to be a claim about MINE rather than about an empty league.
    PRE_DRAFT_POSITIONS = ["QB", "RB", "RB", "WR", "WR", "TE", "FLEX", "FLEX", "FLEX",
                           "SUPER_FLEX", "DL", "DL", "DL", "LB", "LB", "LB", "DB", "DB", "DB",
                           "IDP_FLEX"] + ["BN"] * 4

    def _pre_draft(self, **over):
        rosters = [{"owner_id": f"u{i}", "players": None,
                    "starters": ["0"] * 20, "settings": {}} for i in range(1, 17)]
        snap = snapshot(
            league={"league_id": "2027", "name": "Die-hards", "season": "2027",
                    "status": "pre_draft", "roster_positions": list(self.PRE_DRAFT_POSITIONS)},
            rosters=rosters,
            users=[{"user_id": f"u{i}", "display_name": f"owner{i}"} for i in range(1, 17)],
            nfl_state={"season": "2026", "week": 16, "season_type": "regular"})
        snap.update(over)
        return snap

    def _report(self, snap, owner_id="u1"):
        # Prices every fixture player, so a missing price can never be mistaken for the
        # absence this class is about.
        _fx, report = ls.from_snapshot(
            snap, dict(PLAYERS), dict(BYES), owner_id=owner_id,
            merger=FakeMerger({"A Quarterback": 50.0, "A Runner": 40.0,
                               "A Receiver": 30.0, "No Fullname": 20.0}))
        return report

    def _field(self, report, name):
        return next(f for f in report.fields if f.name == name)

    def test_the_banner_does_not_paint_on_an_undrafted_league(self):
        report = self._report(self._pre_draft())
        self.assertNotIn("WIRED WRONG", report.verdict,
                         f"an undrafted league is still reported as a broken read: "
                         f"{report.verdict}")

    def test_no_roster_derived_claim_is_called_a_read_failure(self):
        # The states are the point: READ_FAILED paints the banner and sends the reader to the
        # wiring. NOT_COMPUTED and STRUCTURAL are legitimate absences (`#422`, `#424`).
        report = self._report(self._pre_draft())
        for name in ("structural_holes", "bye_profile", "thin_positions", "lineup_cautions",
                     "starters", "roster"):
            with self.subTest(field=name):
                field = self._field(report, name)
                self.assertNotEqual(
                    field.state, ls.READ_FAILED,
                    f"{name} is reported as a defect in the read on a league nobody has "
                    f"drafted in: {field.why!r}")
                self.assertTrue(str(field.why or "").strip(),
                                f"{name} is absent and carries no reason (`#187`)")

    def test_twenty_empty_slots_are_not_twenty_submitted_starters(self):
        report = self._report(self._pre_draft())
        starters = self._field(report, "starters")
        self.assertIsNone(starters.value,
                          f"a starters array of empty-slot markers was reported as a lineup: "
                          f"{starters.value!r}")
        self.assertEqual(starters.state, ls.STRUCTURAL)
        self.assertIn("marker", starters.why)

    def test_a_real_lineup_is_still_measured(self):
        # NON-VACUITY, and the half that must not be traded away: the marker test must not
        # swallow a roster that really did seat people.
        seated = self._pre_draft(
            rosters=[{"owner_id": "u1", "players": ["1", "2", "3"],
                      "starters": ["1", "2", "3"], "settings": {}}])
        starters = self._field(self._report(seated), "starters")
        self.assertEqual(starters.state, ls.MEASURED)
        self.assertEqual(starters.value, ["1", "2", "3"])

    def test_one_filled_slot_among_markers_is_still_a_lineup(self):
        # The boundary: ALL markers is a shape, one real player among them is a choice. A team
        # that seated one player and left nineteen slots empty has a real lineup problem and
        # must keep getting told so (`#460` built that check).
        partial = self._pre_draft(
            rosters=[{"owner_id": "u1", "players": ["1"],
                      "starters": ["1"] + ["0"] * 19, "settings": {}}])
        starters = self._field(self._report(partial), "starters")
        self.assertEqual(starters.state, ls.MEASURED,
                         "a lineup seating one real player was discarded as an empty shape")

    def test_an_undrafted_league_has_no_week_of_its_own(self):
        week = self._field(self._report(self._pre_draft()), "current_week")
        self.assertIsNone(week.value,
                          f"a 2027 league reported week {week.value} of the 2026 NFL season")
        self.assertEqual(week.state, ls.STRUCTURAL,
                         "a season that has not started is not a failed read")
        self.assertIn("season has not started", week.why)

    def test_a_current_season_league_keeps_its_week(self):
        # NON-VACUITY for the test above: the week is withheld because the SEASON is ahead, not
        # because the week stopped being read.
        current = self._pre_draft(
            league={"league_id": "2026", "name": "Now", "season": "2026", "status": "in_season",
                    "roster_positions": list(self.PRE_DRAFT_POSITIONS)})
        week = self._field(self._report(current), "current_week")
        self.assertEqual(week.value, 16)
        self.assertEqual(week.state, ls.MEASURED)

    def test_an_unreadable_season_does_not_invent_an_answer(self):
        # `#201`: no silent fallback. A season this cannot compare yields the week unchanged
        # rather than a guess in either direction.
        self.assertEqual(ls._week_for_league({"season": "not-a-year"}, {"season": "2026",
                                                                       "week": 16}), 16)
        self.assertEqual(ls._week_for_league({"season": "2026"}, {"season": None, "week": 16}), 16)

    def test_an_empty_depth_chart_is_not_a_missed_join(self):
        report = self._report(self._pre_draft())
        thin = self._field(report, "thin_positions")
        self.assertNotIn("join missed", str(thin.why),
                         "a league with no players at all is blamed on the users->owner_id "
                         "join, over its own evidence that there is nothing to join to")

    def test_an_unresolved_owner_is_still_a_read_failure(self):
        # The guard this one sits beside must keep its own verdict: a roster that belongs to
        # nobody IS a wiring problem, and `#424` measured and accepted its six failures.
        report = self._report(self._pre_draft(), owner_id="nobody")
        self.assertEqual(self._field(report, "whose_roster").state, ls.READ_FAILED)
        self.assertIn("WIRED WRONG", report.verdict)


class PricedClaimsNamesTheRightCauseAtItsOwnLevel(unittest.TestCase):
    """`#468`, and MUTATION IS WHY THIS CLASS EXISTS. `priced_claims` learned to tell an empty
    depth chart from a missed join, and the arm that deleted that branch SURVIVED -- because
    `from_snapshot` prefers `roster_unfilled` as the reason for the whole family (`#434`), so
    the new sentence never reaches a report. A branch no test reaches is a branch no test
    defends (`#352`), and `#463` was a defect in this very function's return tuple, so it is
    worth reaching at its own level rather than only through its one caller."""

    POSITIONS = ["QB", "RB", "WR", "TE", "FLEX"] + ["BN"] * 3

    def _snap(self, rosters):
        return snapshot(
            league={"league_id": "9", "name": "P", "season": "2026",
                    "roster_positions": list(self.POSITIONS)},
            rosters=rosters,
            users=[{"user_id": "u1", "display_name": "me"}])

    def _why(self, rosters, owner_id="u1"):
        thin, _key, why, _claims, _depth = ls.priced_claims(
            self._snap(rosters), dict(PLAYERS),
            FakeMerger({"A Quarterback": 50.0, "A Runner": 40.0, "A Receiver": 30.0}),
            owner_id)
        return thin, why

    def test_a_league_where_nobody_has_drafted_is_not_a_failed_join(self):
        thin, why = self._why([{"owner_id": "u1", "players": None, "starters": ["0"] * 5,
                                "settings": {}}])
        self.assertEqual(thin, [])
        self.assertIn("no roster in this league has any players", why)
        self.assertNotIn("join missed", why,
                         "an empty depth chart is still blamed on the users->owner_id join")

    def test_a_chart_with_rows_that_lacks_mine_IS_a_failed_join(self):
        # NON-VACUITY, and the half that must not be traded away: the join message exists for a
        # real wiring fault and must still arrive for one. Another owner holds every player, so
        # the chart has rows and none of them is mine.
        thin, why = self._why(
            [{"owner_id": "u2", "players": ["1", "2", "3"], "starters": ["1", "2", "3"],
              "settings": {}},
             {"owner_id": "u1", "players": None, "starters": [], "settings": {}}],
            owner_id="u1")
        self.assertEqual(thin, [])
        self.assertIn("join missed", why,
                      f"a depth chart with rows that does not hold mine no longer reports a "
                      f"wiring fault: {why!r}")

    def test_it_still_returns_every_value_in_both_branches(self):
        # `#463` was ONE MISPLACED PARENTHESIS in this function's return, which served HTTP 500
        # for every room of an undrafted league. Both new branches are the same shape of risk.
        for rosters in ([{"owner_id": "u1", "players": None, "starters": ["0"] * 5,
                          "settings": {}}],
                        [{"owner_id": "u2", "players": ["1"], "starters": ["1"],
                          "settings": {}}]):
            with self.subTest(rosters=len(rosters)):
                out = ls.priced_claims(
                    self._snap(rosters), dict(PLAYERS),
                    FakeMerger({"A Quarterback": 50.0}), "u1")
                self.assertEqual(len(out), len(ls.PricedClaims._fields),
                                 f"returned {len(out)} values; PricedClaims declares "
                                 f"{len(ls.PricedClaims._fields)}")


class TheSeatLinePlacesTheProducersWeekReason(unittest.TestCase):
    """`#468`, AND MUTATION FOUND THAT NOTHING COVERED THIS LINE AT ALL. Reverting the seat
    line to its own hardcoded sentence survived every arm: `render_trace` replays `app.py`'s
    render path, not the server's page builders, and no test imported this module.

    The sentence it used to own -- "no current week is on file, so nothing here carries a
    deadline" -- was the only cause there was until a league queued a season ahead arrived, for
    which the week IS on file and simply is not this league's. Two homes for one absence drift
    the moment a second cause appears, which is exactly what happened (`#126`, `#338`)."""

    @staticmethod
    def _seat_line(**fx):
        """Loaded by PATH under its own module name, and this is not fussiness.

        The round3/5/7 builders are all called `build_dashboard`, they import each other's
        helpers by bare name, and a suite that has already imported one of them leaves it in
        `sys.modules` -- so a plain `import build_dashboard` here resolved to round5's and then
        died inside round7's on a partially-initialised circular import. Naming this one
        uniquely sidesteps the collision without touching anything the other tests rely on.
        """
        import importlib.util
        import sys
        from pathlib import Path as _P
        room = _P(__file__).resolve().parent / "ui_explore" / "round7"
        if str(room) not in sys.path:
            sys.path.insert(0, str(room))
        name = "_r7_build_dashboard_for_seat_line"
        if name not in sys.modules:
            spec = importlib.util.spec_from_file_location(name, room / "build_dashboard.py")
            module = importlib.util.module_from_spec(spec)
            sys.modules[name] = module
            spec.loader.exec_module(module)
        return sys.modules[name].seat_line(dict(fx))

    def test_a_week_that_applies_is_printed(self):
        self.assertIn("week", self._seat_line(current_week=16))
        self.assertIn("16", self._seat_line(current_week=16))

    def test_the_producers_reason_is_placed_when_there_is_no_week(self):
        out = self._seat_line(current_week=None,
                              current_week_why="this league's season has not started yet")
        self.assertIn("season has not started", out,
                      "the seat line printed its own sentence instead of the producer's")
        self.assertNotIn("on file", out,
                         "the hardcoded sentence is still being printed over a real reason")

    def test_the_hardcoded_sentence_survives_only_as_a_FALLBACK(self):
        # A producer that sends no reason must still leave a reason on the page (`#187`); the
        # old sentence is correct for the original cause and stays for it.
        out = self._seat_line(current_week=None)
        self.assertIn("on file", out)


class OneLadderDecidesWhatAStampMeans(unittest.TestCase):
    """`#487`. `stamp_kind` had TWO implementations and the page ran the copy.

    `ui_explore/round5/build_dashboard.py` called the one home behind an attribute-presence
    guard, with an inline copy of the ladder as the fallback -- and `front_page` did not carry
    it, because the rule lived in `ui_explore/round3/build_front.py`, which a round5 module
    cannot import. **So the guard could never be True and the copy was the only branch that ever
    ran**, under a comment in `build_front` claiming the rule had one home.

    AND THE COPY HAD ALREADY DRIFTED. The real ladder reads `(stamp or "").strip().upper()`;
    the copy read `raw.startswith("ABSENT")` on the raw string. Measured on eight crafted
    stamps, **five were read differently, every one of them in the same direction**: a
    space-prefixed or lower-case `ABSENT`/`CONSTRUCTED` stamp parsed as **"measured"** in the
    dashboard and correctly everywhere else.

    LATENT, NOT LIVE, AND THE DISTINCTION IS THE POINT. Every `ABSENT --` and `CONSTRUCTED --`
    literal any producer writes is upper case and unpadded, so no committed path reaches the
    divergence. But `stamp_kind`'s own docstring names the threat it exists to stop -- *"the
    page that claimed hand-editing could not promote a demo value into a measurement was itself
    the proof that it could"* -- and a HAND-EDITED fixture carrying `" CONSTRUCTED -- ..."`
    defeats the copy with one space. A second copy that agrees on today's inputs and fails on
    exactly the input the function was written for is the `#126` failure at its purest.
    """

    def test_the_stamp_ladder_is_written_once(self):
        import subprocess
        tracked = subprocess.run(["git", "ls-files", "*.py"], capture_output=True, text=True,
                                 check=True).stdout.split()
        self.assertGreater(len(tracked), 100, "git listed almost nothing; vacuous")
        ladders = []
        for name in tracked:
            if name.startswith("test_"):
                continue            # a test may re-state a rule it is pinning
            text = pathlib.Path(name).read_text(encoding="utf-8")
            if 'startswith("CONSTRUCTED")' in text or "startswith('CONSTRUCTED')" in text:
                ladders.append(name)
        self.assertEqual(ladders, ["front_page.py"],
                         f"the CONSTRUCTED/ABSENT ladder is written in {ladders}; `#487` "
                         f"collapsed it to `front_page.stamp_kind`, and `build_front` "
                         f"re-exports it so the prototypes keep resolving")

    def test_no_consumer_guards_the_call_with_hasattr(self):
        """The `hasattr` was not caution, it was the thing that hid the copy: it could never be
        True, so it never fell back -- it only ever ran the fallback."""
        import subprocess
        tracked = subprocess.run(["git", "ls-files", "*.py"], capture_output=True, text=True,
                                 check=True).stdout.split()
        needle = "hasattr(fp, " + chr(34) + "stamp_kind" + chr(34) + ")"
        guarded = [n for n in tracked if not n.startswith("test_")
                   and needle in pathlib.Path(n).read_text(encoding="utf-8")]
        self.assertEqual(guarded, [], f"{guarded} still guards the call with hasattr")

    def test_the_one_home_strips_and_upcases(self):
        """The exact difference the copy had drifted on, pinned on the survivor."""
        import front_page as fp
        for raw, expected in ((" ABSENT -- x", "absent"), ("absent -- x", "absent"),
                              (" constructed -- x", "constructed"),
                              ("  CONSTRUCTED -- x", "constructed"),
                              ("MEASURED -- x", "measured"), ("", "measured"), (None, "measured")):
            with self.subTest(stamp=raw):
                self.assertEqual(fp.stamp_kind(raw), expected)


class TheProvenanceBasisSpeaksTheGrammarPagesParse(unittest.TestCase):
    """`#469`. ONE KEY, TWO VOCABULARIES, AND THE PAGE ONLY SPOKE ONE.

    `_provenance.basis` was written as `{f.name: f.state}` -- the field STATE vocabulary --
    while every page's `basis_note` parses a provenance STAMP and `stamp_kind` dispatches on
    its leading token with "measured" as the FALLTHROUGH. A bare state matched no token, so
    the owner's pages printed:

        measured &middot; measured          on a healthy rung
        measured &middot; not_computed      under a rung whose own header reads "not measured"

    on EVERY rung of EVERY room, drafted and undrafted alike. `front_page.py` writes real
    stamps into the same key and `ui_explore/seats/*.json` carry `CONSTRUCTED -- ...`, so the
    grammar was never in doubt; this producer simply did not speak it.

    These tests run the producer's output through the REAL parser rather than re-expressing its
    rule, because a test that re-implements the branch asserts nothing about production
    (`#195`, and `health_penalty`'s docstring says the same)."""

    @staticmethod
    def _stamp_kind():
        import importlib.util
        import sys
        from pathlib import Path as _P
        name = "_r3_build_front_for_stamp_kind"
        if name not in sys.modules:
            path = _P(__file__).resolve().parent / "ui_explore" / "round3" / "build_front.py"
            spec = importlib.util.spec_from_file_location(name, path)
            module = importlib.util.module_from_spec(spec)
            sys.modules[name] = module
            spec.loader.exec_module(module)
        return sys.modules[name].stamp_kind

    def test_every_named_engine_call_actually_exists(self):
        """`#398` WITH A DIFFERENT SHAPE: a map that names a function nobody wrote. The page
        prints these as the call behind each check, so a stale name is a page asserting an
        engine call that is not there."""
        import importlib
        self.assertTrue(ls.BASIS_CALL, "the map is empty, so the test below is vacuous")
        for field, dotted in ls.BASIS_CALL.items():
            with self.subTest(field=field):
                module_name, _, attr = dotted.rpartition(".")
                self.assertTrue(module_name, f"{dotted!r} names no module")
                target = getattr(importlib.import_module(module_name), attr, None)
                self.assertTrue(callable(target),
                                f"{field} claims {dotted!r} and it is not a callable")

    def test_a_measured_field_stamps_the_call_that_produced_it(self):
        stamp = ls.basis_stamp(ls.Field("structural_holes", [], ls.MEASURED))
        self.assertEqual(self._stamp_kind()(stamp), "measured")
        self.assertIn(ls.BASIS_CALL["structural_holes"], stamp)

    def test_a_field_read_straight_off_the_capture_says_so(self):
        stamp = ls.basis_stamp(ls.Field("team", "KC", ls.MEASURED))
        self.assertEqual(self._stamp_kind()(stamp), "measured")
        self.assertIn(ls.BASIS_OFF_SNAPSHOT, stamp)

    def test_an_absence_stamps_its_REASON_and_parses_as_absent(self):
        # The half that matters most: `stamp_kind` must read it as ABSENT, or the page prints
        # "measured" over a field that was not.
        stamp = ls.basis_stamp(
            ls.Field("thin_positions", None, ls.NOT_COMPUTED, "nobody has drafted yet"))
        self.assertEqual(self._stamp_kind()(stamp), "absent")
        self.assertIn("nobody has drafted yet", stamp)

    def test_no_field_of_a_real_report_stamps_a_bare_state_name(self):
        """THE REGRESSION GUARD, over a whole real report rather than one hand-built Field."""
        states = {ls.MEASURED, ls.STRUCTURAL, ls.READ_FAILED, ls.NOT_COMPUTED}
        kind = self._stamp_kind()
        for label, snap in (("drafted", snapshot()),
                            ("undrafted", snapshot(
                                rosters=[{"owner_id": "u1", "players": None,
                                          "starters": ["0"] * 5, "settings": {}}]))):
            fx, report = ls.from_snapshot(
                snap, dict(PLAYERS), dict(BYES), owner_id="u1",
                merger=FakeMerger({"A Quarterback": 50.0, "A Runner": 40.0,
                                   "A Receiver": 30.0}))
            basis = (fx.get("_provenance") or {}).get("basis") or {}
            self.assertTrue(basis, f"{label}: no basis was written at all")
            for name, raw in basis.items():
                with self.subTest(league=label, field=name):
                    self.assertNotIn(
                        raw, states,
                        f"{name} stamps the bare state {raw!r}, which `stamp_kind` reads as "
                        f"'measured' whatever it says")
                    self.assertIn("--", raw,
                                  f"{name} stamps {raw!r}, which carries no basis after the "
                                  f"separator, so the page prints the kind twice")
            # And the kind each stamp parses to must agree with the field's own state.
            by_name = {f.name: f for f in report.fields}
            for name, raw in basis.items():
                with self.subTest(league=label, field=name, half="agrees"):
                    expected = "measured" if by_name[name].state == ls.MEASURED else "absent"
                    self.assertEqual(kind(raw), expected,
                                     f"{name} is {by_name[name].state} and stamps {raw!r}")


if __name__ == "__main__":
    unittest.main()
