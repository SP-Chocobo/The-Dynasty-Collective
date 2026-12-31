"""#201: the battery certifies the engine, so it must draft from the universe the engine gets.

`run_draft_battery.build_players_db` reconstructed every player from the VENDOR projections
table -- first initial, surname, position, team. That table has no health column, so every
player in it carried `injury_status: None`, `risk_adj` was 0.00 for all of them, and the
battery's whole life was spent certifying a board with no health signal on it.

HOW IT WAS FOUND, because the shape of the discovery is the argument for this test. A four-arm
risk_adj ablation came back "0 players moved" in every arm -- a clean, plausible null result.
It was not a null result: the status counter on the board was EMPTY. Nothing had been ablated
because nothing was there. A null finding and an unexercised instrument are indistinguishable
from the outside, and only naming the population apart tells them apart (the measurement skill's
own rule: print `n`, and if ON and OFF are identical, find out why before concluding).

WHAT ELSE WAS UNEXERCISED, not just risk_adj: `fantasy_positions` was a single-element list per
player, so #172's multi-position eligibility could not fire; `years_exp` and `status` were absent
entirely, so #193's rookie and not-currently-playing admission clauses were never reached.
Every battery arm's claim about those is a claim about a pool that could not express them.

THE OLD BUILDER IS KEPT, NOT DELETED. run_demand_reach_audit.py recorded its results against
that pool, and silently re-pointing it at a different universe would make a recorded experiment
describe something else under the same name -- the hazard test_measurement_script_boundary
enforces for RISK_ADJ. It keeps its name and gains a docstring saying what it cannot express.

Every test here was mutation-checked -- see MUTATIONS at the bottom.
"""
import ast
import json
import os
import tempfile
import unittest
from pathlib import Path

import data_merger as dm
import run_draft_battery as rdb

_HERE = os.path.dirname(os.path.abspath(__file__))


class TheBatteryDraftsFromTheRealUniverseTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.players, cls.provenance = rdb.build_players_db_from_capture()

    def test_the_pool_carries_a_health_signal_at_all(self):
        """The one property whose absence made every previous battery arm health-blind."""
        statuses = {info.get("injury_status") for info in self.players.values()}
        self.assertTrue(statuses - {None},
                        "the battery pool has no injury_status on any player -- #201, again")

    def test_it_carries_the_designations_the_engine_actually_prices(self):
        present = set(self.provenance["injury_statuses_present"])
        self.assertIn("IR", present)
        # And the ones #202 says have no RISK_ADJ entry are present too, which is what makes
        # that item measurable at all rather than a claim about a pool nobody drafted from.
        self.assertIn("PUP", present)

    def test_it_carries_the_other_fields_that_were_never_exercised(self):
        sample = next(iter(self.players.values()))
        for field in ("fantasy_positions", "years_exp", "status", "team"):
            with self.subTest(field=field):
                self.assertIn(field, sample)

    def test_multi_position_players_exist_in_it(self):
        # #172 cannot fire on a pool where every fantasy_positions list has one element.
        multi = [p for p in self.players.values() if len(p.get("fantasy_positions") or []) > 1]
        self.assertGreater(len(multi), 0)


class TheOldBuilderIsTheContrastNotTheDefaultTests(unittest.TestCase):
    """Non-vacuity for everything above: the two builders must genuinely differ, or the repair
    is decoration."""

    def test_the_vendor_reconstruction_still_has_no_health_signal(self):
        players = rdb.build_players_db(dm.DataMerger(), recorded_universe=True)
        statuses = {info.get("injury_status") for info in players.values()}
        self.assertEqual(statuses - {None}, set(),
                         "if the old builder now carries status, this test's premise is stale")

    def test_the_battery_entry_point_uses_the_CAPTURE_builder(self):
        """Statically, so a revert cannot pass quietly. The unit tests above would all still
        pass if main() went back to the reconstruction -- they exercise the function, not the
        wiring, and that gap is exactly how the original defect survived."""
        with open(os.path.join(_HERE, "run_draft_battery.py"), encoding="utf-8") as handle:
            tree = ast.parse(handle.read())
        main = next(n for n in tree.body
                    if isinstance(n, ast.FunctionDef) and n.name == "main")
        called = {n.func.id for n in ast.walk(main)
                  if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
        self.assertIn("build_players_db_from_capture", called)
        self.assertNotIn("build_players_db", called)


class TheReconstructionRefusesToBeTheDefaultTests(unittest.TestCase):
    """#222. #201 closed this at the BATTERY's entry point; a hand-written probe walked around
    it. The board probe called build_players_db while the draft called the capture builder --
    two populations whose id spaces overlap on 373 ids coincidentally, so neither crashed and
    neither looked empty. It surfaced when 311 of 312 picks were not on the board, four
    findings later. The guard is a runtime raise at the call, not another static scan, because
    the caller that needs stopping has not been written yet."""

    def test_it_raises_while_a_capture_exists(self):
        with self.assertRaises(RuntimeError) as caught:
            rdb.build_players_db(dm.DataMerger())
        self.assertIn("build_players_db_from_capture", str(caught.exception),
                      "the error must name the function to use instead")

    def test_a_recorded_measurement_may_still_have_its_pool(self):
        """Non-vacuity, and the reason the guard is a flag rather than a deletion:
        run_demand_reach_audit.py's published numbers are stated against this pool."""
        players = rdb.build_players_db(dm.DataMerger(), recorded_universe=True)
        self.assertGreater(len(players), 0)

    def test_with_no_capture_present_there_is_nothing_to_prefer(self):
        with tempfile.TemporaryDirectory() as tmp:
            players = rdb.build_players_db(dm.DataMerger(),
                                           capture_path=Path(tmp) / "absent.json")
        self.assertGreater(len(players), 0)

    def test_the_recorded_consumer_declares_itself(self):
        """Statically: if run_demand_reach_audit ever drops the flag the guard will raise and
        someone will 'fix' it by silently re-pointing the audit at the capture, which is the
        one thing #201 said not to do. Pin the intent where it is expressed."""
        with open(os.path.join(_HERE, "run_demand_reach_audit.py"), encoding="utf-8") as handle:
            tree = ast.parse(handle.read())
        calls = [n for n in ast.walk(tree)
                 if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                 and n.func.attr == "build_players_db"]
        self.assertTrue(calls, "the recorded consumer no longer calls the reconstruction")
        for call in calls:
            self.assertIn("recorded_universe", {k.arg for k in call.keywords})


class AMissingCaptureIsLoudTests(unittest.TestCase):

    def test_it_raises_rather_than_falling_back(self):
        """No silent fallback, deliberately. Degrading to the reconstruction is precisely how
        this stayed invisible: the battery went on emitting plausible reports about a universe
        nobody had chosen."""
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "nope.json"
            with self.assertRaises(FileNotFoundError):
                rdb.build_players_db_from_capture(path=missing)


class TheRunRecordsWhichUniverseItUsedTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        _, cls.provenance = rdb.build_players_db_from_capture()

    def test_the_provenance_names_the_source_and_its_date(self):
        for field in ("source", "captured_at", "players_in_capture", "players_in_pool"):
            with self.subTest(field=field):
                self.assertIsNotNone(self.provenance.get(field))

    def test_the_report_carries_the_universe_block(self):
        """A battery is a dated measurement against a dated pool. #201 is what happens when
        that goes unrecorded, so the report says it."""
        with open(os.path.join(_HERE, "run_draft_battery.py"), encoding="utf-8") as handle:
            source = handle.read()
        tree = ast.parse(source)
        # Scans main AND the report builder it delegates to. #213b moved the report dict out
        # of main into _battery_report so the mid-run and end-of-run writes share one shape;
        # a scan pinned to main alone then found an empty set and reported the universe block
        # missing when it had simply moved.
        owners = [n for n in tree.body
                  if isinstance(n, ast.FunctionDef) and n.name in ("main", "_battery_report")]
        self.assertTrue(owners, "neither main nor _battery_report was found")
        keys = set()
        for owner in owners:
          for node in ast.walk(owner):
            if isinstance(node, ast.Dict):
                keys |= {k.value for k in node.keys
                         if isinstance(k, ast.Constant) and isinstance(k.value, str)}
        self.assertIn("universe", keys)


# MUTATIONS -- each applied, this file re-run, the named test observed to FAIL, then reverted:
#   1. build_players_db_from_capture strips injury_status from each row
#        -> TheBatteryDraftsFromTheRealUniverse.test_the_pool_carries_a_health_signal_at_all FAILED
#   2. main() reverted to build_players_db(merger)
#        -> TheOldBuilderIsTheContrastNotTheDefault.test_the_battery_entry_point_uses... FAILED
#      (and NOTHING else failed -- which is the whole reason that test is static)
#   3. build_players_db_from_capture falls back to {} instead of raising on a missing file
#        -> AMissingCaptureIsLoud.test_it_raises_rather_than_falling_back FAILED
#   4. the "universe" key dropped from the report dict
#        -> TheRunRecordsWhichUniverseItUsed.test_the_report_carries_the_universe_block FAILED
#   5. build_players_db (old) given a synthetic injury_status
#        -> TheOldBuilderIsTheContrastNotTheDefault.test_the_vendor_reconstruction_still... FAILED
#   6. the #222 guard's condition inverted to `if recorded_universe and capture_path.exists()`
#        -> TheReconstructionRefusesToBeTheDefault.test_it_raises_while_a_capture_exists FAILED,
#           test_a_recorded_measurement_may_still_have_its_pool ERRORED (RuntimeError), and
#           TheOldBuilderIsTheContrast.test_the_vendor_reconstruction_still_has_no_health_signal
#           ERRORED too -- not predicted, and the right answer: it is the OTHER caller that
#           legitimately asks for the reconstruction, so it moves with this flag by construction
#   7. the guard's message reworded to drop the name of the replacement function
#        -> ...test_it_raises_while_a_capture_exists FAILED (an error that does not say what to
#           use instead is how a caller ends up passing recorded_universe=True to shut it up)
#   8. the guard made unconditional (`if not recorded_universe:`, ignoring capture_path)
#        -> ...test_with_no_capture_present_there_is_nothing_to_prefer ERRORED (RuntimeError).
#           This is the non-vacuity of the OTHER direction: there is nothing to prefer when no
#           capture exists, and a guard that raises anyway is a different rule than the one #201
#           and #222 argue for
#   9. recorded_universe=True dropped from run_demand_reach_audit.py's call
#        -> ...test_the_recorded_consumer_declares_itself FAILED


class TheLiveUniverseIsPreferredAndTheFallbackSaysSo(unittest.TestCase):
    """`#464` -- `#201` chose the capture over a reconstruction. The capture then went stale.

    MEASURED 2026-12-28, the first time this app was pointed at a real Sleeper account: live
    `/players/nfl` carries **12,229 players, 9,887 through the same position filter, against the
    capture's 6,594**. Nick Bosa, Myles Garrett, Trey Hendrickson and Kwity Paye were absent
    outright -- not stale, ABSENT -- and all eight unknown ids on the owner's own 48-man roster
    were defenders. One of them, rendered on the dashboard as "5991 projects zero under this
    league's scoring", was Maxx Crosby; the engine had no health record for him because it had
    no record of him at all, so an ABSENT PLAYER was being reported as a projection of zero.

    THAT IS WHY MOST OF `#450`'s "IDP PRICING GAP" IS A COVERAGE GAP. The Draft Sharks IDP
    export joins at 78.8% against the capture and **99.8% against live** -- twenty-one points
    from changing nothing but which list the engine reads.

    `#201`'s rule is kept, not weakened: NO SILENT FALLBACK. The capture is still there and is
    still used when Sleeper cannot answer -- but the provenance then carries WHY, because a
    page that states "Players captured 2026-09-07" with no reason looks identical to one that
    chose September on purpose (`#187`).
    """

    def test_live_matches_the_capture_builder_s_contract(self):
        """Derived, not hand-listed: whatever keys the capture's provenance has, live has."""
        payload = {"1": {"player_id": "1", "first_name": "A", "last_name": "B",
                         "position": "DE", "fantasy_positions": ["DL"], "team": "SF",
                         "status": "Active", "age": 27, "years_exp": 5,
                         "injury_status": None}}
        db, prov = rdb.build_players_db_from_live(payload)
        _cap_db, cap_prov = rdb.build_players_db_from_capture()
        self.assertEqual(sorted(cap_prov), sorted(prov),
                         "the two builders must be interchangeable to their callers")
        self.assertIn("1", db)

    def test_it_trims_to_the_capture_s_own_field_set(self):
        """A live record carries dozens of fields the engine never reads. Keeping them whole
        would make the two universes differently shaped, which is how a swap stops being a
        swap."""
        fields = rdb.capture_field_set()
        payload = {"9": dict({f: "x" for f in fields},
                             player_id="9", fantasy_positions=["DL"],
                             hashtag="#nope", search_rank=11, metadata={"junk": 1})}
        db, _ = rdb.build_players_db_from_live(payload)
        self.assertEqual(set(fields), set(db["9"]),
                         "live records must be trimmed to exactly the capture's fields")

    def test_the_field_set_derives_from_the_capture_file(self):
        """Hand-writing it in both places is `#126`'s defect: it drifts the first time Sleeper
        adds a column, and nothing fails."""
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "cap.json"
            p.write_text(json.dumps({"players": {"1": {"zzz_only_here": 1, "player_id": "1"}}}))
            self.assertIn("zzz_only_here", rdb.capture_field_set(p),
                          "the field set is hand-written, not derived from the capture")

    def test_a_live_read_that_fails_leaves_its_reason_in_the_provenance(self):
        """THE HALF THAT MATTERS. A silent fall back to September is exactly `#201`'s defect
        wearing a newer coat: plausible output about a universe nobody chose."""
        import server
        eng = server.Engine()
        import sleeper_client
        real = sleeper_client.SleeperClient.get_players
        sleeper_client.SleeperClient.get_players = lambda self, *a, **k: (_ for _ in ()).throw(
            RuntimeError("no network here"))
        try:
            eng.ensure_warm()
        finally:
            sleeper_client.SleeperClient.get_players = real
        self.assertIsNotNone(eng.players_db, "the fallback must still serve a universe")
        reason = (eng.players_prov or {}).get("fallback_reason")
        self.assertTrue(reason, "it fell back to the capture and said nothing about why")
        self.assertIn("no network here", reason,
                      "the reason does not name what actually went wrong")


if __name__ == "__main__":
    unittest.main()
