#!/usr/bin/env python3
"""`#495`: the re-evaluation condition is an ARRIVAL, not a date.

The owner's words, 2027-01-02: *"set a condition for the reevaluation as expected rookies get
updated for that season from the data sources. If they don't feed any information, you've
nothing to value them off of."*

WHY THAT IS THE RIGHT CONDITION AND A CALENDAR IS NOT. `#494` is the entry that earned it: a
test measured "is the class being drafted priced by slot?" through a proxy that tracked the
CALENDAR; the calendar moved; the proxy fired on a healthy tree; and a session read the red
test and published a conclusion about the DATA that was false. A condition keyed on whether
rows have arrived cannot fail that way, because it is a property of the data.

AND IT NEEDS NO THRESHOLD, which was the owner's follow-up question -- not the new year, not
the Super Bowl. A player's class is `season - years_exp` and both halves come from the same
Sleeper payload, so whenever Sleeper rolls the season over the experience numbers roll with
it. Measured on the owner's own capture, synced four days before the calendar turned: Sleeper
still called it `season "2026"`, and named `league_create_season "2027"` -- which is the class
these picks are for.
"""
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent

import rookie_picks as rp


def _db(**by_exp):
    """A player database with `n` players at each named years_exp. Keys are `e0`, `e1`, ..."""
    out, n = {}, 0
    for key, count in by_exp.items():
        exp = int(key[1:])
        for _ in range(count):
            n += 1
            out[str(n)] = {"full_name": f"P{n}", "years_exp": exp}
    return out


class AClassIsTheSeasonMinusTheExperience(unittest.TestCase):
    """The only derivation available, and it needs no field nobody publishes."""

    def test_a_rookie_belongs_to_the_captures_own_season(self):
        self.assertEqual(rp.class_members(_db(e0=5), 2026, 2026), 5)

    def test_last_years_rookies_belong_to_last_year(self):
        self.assertEqual(rp.class_members(_db(e1=7), 2026, 2025), 7)

    def test_a_class_AHEAD_of_the_capture_lands_on_a_negative_experience(self):
        """Which no row can carry -- so 0 by construction, not by absence."""
        self.assertEqual(rp.class_members(_db(e0=5, e1=7), 2026, 2027), 0)

    def test_only_the_asked_class_is_counted(self):
        db = _db(e0=5, e1=7, e2=11)
        self.assertEqual(rp.class_members(db, 2026, 2026), 5)
        self.assertEqual(rp.class_members(db, 2026, 2025), 7)
        self.assertEqual(rp.class_members(db, 2026, 2024), 11)

    def test_a_row_with_no_experience_at_all_is_counted_in_no_class(self):
        db = {"1": {"full_name": "Unknown"}, "2": {"full_name": "R", "years_exp": 0}}
        self.assertEqual(rp.class_members(db, 2026, 2026), 1)


class NoSeasonIsNotTheSameAsNoPlayers(unittest.TestCase):
    """`#187`'s sharpest edge again: "nobody told me which season this is" and "this class has
    no players" are different facts, and a consumer has to be able to tell them apart."""

    def test_no_season_is_unanswerable(self):
        self.assertIsNone(rp.class_members(_db(e0=5), None, 2027))

    def test_an_unparseable_season_is_unanswerable(self):
        self.assertIsNone(rp.class_members(_db(e0=5), "not a year", 2027))

    def test_an_empty_database_is_unanswerable(self):
        self.assertIsNone(rp.class_members({}, 2026, 2027))

    def test_the_coverage_report_says_which_it_is(self):
        unknown = rp.class_coverage(_db(e0=5), None, 2027)
        self.assertIsNone(unknown["arrived"])
        self.assertIsNone(unknown["players"])
        self.assertIn("no NFL season", unknown["why"])
        empty = rp.class_coverage(_db(e0=5), 2026, 2027)
        self.assertIs(empty["arrived"], False)
        self.assertEqual(empty["players"], 0)
        self.assertNotIn("no NFL season", empty["why"])


class AnUnarrivedClassIsNotAGap(unittest.TestCase):
    """The sentence the owner asked for: if nothing has been fed, the slot price is the whole
    of what is knowable, and saying so is better than implying something is missing."""

    def test_an_unarrived_class_says_the_slot_is_all_there_is(self):
        why = rp.class_coverage(_db(e1=40), 2026, 2027)["why"]
        self.assertIn("priced by their SLOT and by nothing else", why)
        self.assertIn("not a gap in the data", why)

    def test_it_says_WHY_no_source_can_carry_them_yet(self):
        why = rp.class_coverage(_db(e1=40), 2026, 2027)["why"]
        self.assertIn("NFL draft", why)

    def test_an_arrived_class_says_the_prices_can_now_be_read_against_players(self):
        got = rp.class_coverage(_db(e0=30), 2026, 2026)
        self.assertIs(got["arrived"], True)
        self.assertEqual(got["players"], 30)
        self.assertIn("30 players", got["why"])

    def test_every_branch_names_the_class_year(self):
        for season, year in ((2026, 2027), (2026, 2026), (None, 2027)):
            with self.subTest(season=season, year=year):
                self.assertIn(str(year), rp.class_coverage(_db(e0=3), season, year)["why"])

    def test_the_report_carries_both_anchors_it_reasoned_from(self):
        got = rp.class_coverage(_db(e0=3), 2026, 2027)
        self.assertEqual(got["source_season"], 2026)
        self.assertEqual(got["class_year"], 2027)


class TheRealCaptureIsTheCaseThisWasBuiltFor(unittest.TestCase):
    """Measured, not assumed. The owner's league drafts 2027 rookie picks and not one player
    of that class exists anywhere in this app."""

    @classmethod
    def setUpClass(cls):
        import run_draft_battery as rdb
        cls.db, cls.prov = rdb.build_players_db_from_capture()

    def test_the_capture_knows_its_own_season(self):
        self.assertEqual(int(self.prov["season"]), 2026)

    def test_the_class_being_played_has_arrived(self):
        got = rp.class_coverage(self.db, self.prov["season"], 2026)
        self.assertIs(got["arrived"], True)
        self.assertGreater(got["players"], 100)

    def test_the_class_the_PICKS_are_for_has_not(self):
        got = rp.class_coverage(self.db, self.prov["season"], 2027)
        self.assertIs(got["arrived"], False)
        self.assertEqual(got["players"], 0)

    def test_the_chart_names_that_same_class(self):
        """The two anchors agree, which is what makes the condition about the right year."""
        import data_merger as dm
        self.assertEqual(rp.inferred_class_year(dm.DataMerger()), 2027)


class NoGuardHereIsOneThatCannotFire(unittest.TestCase):
    """`#352`, recorded because a guard WAS written for this and then removed.

    It reasoned that a skew between Sleeper's two feeds -- the season rolling before the
    experience numbers -- would empty the class before the incoming one, and checked for that.
    Simulated against the real capture it did not fire: the shift is UNIFORM, every class moves
    by one and none empties. The signature does not exist.
    """

    def test_the_skew_really_is_invisible_from_one_capture(self):
        """The simulation that killed the guard, kept so nobody writes it again."""
        db = _db(e0=717, e1=1390, e2=653)
        honest = rp.class_coverage(db, 2026, 2027)
        skewed = rp.class_coverage(db, 2027, 2027)
        self.assertIs(honest["arrived"], False)
        self.assertIs(skewed["arrived"], True,
                      "a skewed read is indistinguishable from an arrival, which is why no "
                      "guard for it lives here")
        # and the class before it is populated in BOTH, which is what the removed guard
        # expected to differ.
        self.assertGreater(rp.class_members(db, 2026, 2025), 0)
        self.assertGreater(rp.class_members(db, 2027, 2026), 0)

    def test_the_removed_guard_left_no_constant_behind(self):
        """`#399`: a reason must not outlive the absence it explained."""
        self.assertFalse(hasattr(rp, "WHY_CLASS_FEEDS_DISAGREE"))

    def test_the_risk_is_named_in_the_source_rather_than_guarded(self):
        src = (ROOT / "rookie_picks.py").read_text()
        self.assertIn("two captures, one either side of Sleeper's rollover", src)


class BothSurfacesPlaceItAndNeitherComposesIt(unittest.TestCase):
    """`#338`. The page places the producer's sentence; it writes none of its own."""

    def test_the_league_page_carries_it(self):
        html = (ROOT / "ui_explore/round7/league_placeholders.html").read_text()
        self.assertIn("no source here carries a single player", html)

    def test_the_roster_page_carries_it(self):
        html = (ROOT / "ui_explore/round7/roster_placeholders.html").read_text()
        self.assertIn("no source here carries a single player", html)

    def test_the_committed_pages_walked_the_real_derivation(self):
        """NOT the right words off a path the page never took. The synthetic players carry a
        `years_exp` and the call carries a season, so `class_members` does real arithmetic --
        without them it counts nothing and reports "not arrived" by ACCIDENT, with no way to
        tell the two apart from the rendered page.

        ASKED OF THE SYNTAX TREE, NOT OF THE TEXT. The first version grepped each builder for
        the string `years_exp` and SURVIVED the mutation that removed the key, because the
        comment above the key explains what it is for and contains the word. That is the fifth
        time in two sessions a check has been defeated by prose naming what it guards --
        `#475a`, `#487`, `#490`, `#492`. Parse it.
        """
        import ast
        for builder in ("build_league.py", "build_roster.py"):
            tree = ast.parse((ROOT / "ui_explore/round7" / builder).read_text())
            keys, seasons = set(), set()
            for node in ast.walk(tree):
                if isinstance(node, ast.Dict):
                    keys |= {k.value for k in node.keys
                             if isinstance(k, ast.Constant) and isinstance(k.value, str)}
                if isinstance(node, ast.Call):
                    seasons |= {kw.arg for kw in node.keywords if kw.arg == "season"}
            with self.subTest(builder=builder):
                self.assertIn("years_exp", keys,
                              "the synthetic players carry no experience, so the class count "
                              "is 0 because nothing could be counted rather than because the "
                              "class has not arrived")
                self.assertIn("season", seasons,
                              "no season reaches the producer, so the committed page reports "
                              "the question as unanswerable rather than answered")

    def test_the_roster_builder_places_it(self):
        """ASKED OF THE BUILDER, NOT OF THE COMMITTED PAGE. A mutation that stops the builder
        placing this leaves the committed HTML untouched and a page-reading test green -- the
        same hole that survived `#492`'s first battery, repeated here and caught the same way.

        Through the builder's OWN fixture, so the block is fed the shape it really gets rather
        than one hand-built here, which would pass whatever the producer did (`#451b`).
        """
        mod = self._mod("r7_roster_495", "build_roster.py")
        self.assertIn("no source here carries a single player",
                      mod.picks_block(mod.placeholder_fixture()))

    def test_the_league_builder_places_it(self):
        mod = self._mod("r7_league_495", "build_league.py")
        self.assertIn("no source here carries a single player",
                      mod.queue_block(mod.placeholder_fixture()))

    @staticmethod
    def _mod(name, filename):
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            name, ROOT / "ui_explore/round7" / filename)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    def test_the_producer_writes_the_key_on_every_path_that_answers(self):
        """`#366` from the other side: a page that reads a key no producer fills renders
        nothing, and the rendering tests above would not notice."""
        import data_merger
        import live_source as ls
        league = {"league_id": "X", "roster_positions": ["QB", "K", "K", "K", "BN"],
                  "total_rosters": 12, "settings": {"num_teams": 12}}
        import league_format as lf
        import shutil, tempfile
        tmp = pathlib.Path(tempfile.mkdtemp())
        keep = lf.FORMATS_PATH
        try:
            lf.FORMATS_PATH = tmp / "f.json"
            lf.set_placeholder_arrangement("X", "K")
            got = ls.placeholder_queue(league, [], _db(e1=9), data_merger.DataMerger(),
                                       season=2026)
        finally:
            lf.FORMATS_PATH = keep
            shutil.rmtree(tmp, ignore_errors=True)
        self.assertIsNotNone(got, "the producer refused a league that runs an arrangement")
        self.assertIn("class_coverage", got,
                      "the producer stopped writing the condition, so every surface that "
                      "places it renders nothing and says nothing about why")
        self.assertIsNotNone(got["class_coverage"])

    def test_neither_builder_writes_the_sentence_itself(self):
        for builder in ("build_league.py", "build_roster.py"):
            src = (ROOT / "ui_explore/round7" / builder).read_text()
            with self.subTest(builder=builder):
                self.assertNotIn("no source here carries", src)


if __name__ == "__main__":
    unittest.main()
