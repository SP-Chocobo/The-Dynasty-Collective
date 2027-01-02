"""
Covers rookie_draft.py's real-money invariants: worse records must produce earlier (more
valuable) slots, record signal must fade as the target draft gets further away, and the
whole pipeline must actually differentiate two teams with different records rather than
collapsing them to Draft Sharks' old flat per-round number.
"""

import unittest

import data_merger as dm
import rookie_draft as rd


class EstimatePickSlotTests(unittest.TestCase):
    def test_worse_record_produces_an_earlier_slot(self):
        worst = rd.estimate_pick_slot(wins=0, losses=10, ties=0, num_teams=12)
        best = rd.estimate_pick_slot(wins=10, losses=0, ties=0, num_teams=12)
        self.assertLess(worst, best)

    def test_undefeated_team_gets_the_last_slot(self):
        self.assertAlmostEqual(rd.estimate_pick_slot(10, 0, 0, 12), 12.0)

    def test_winless_team_gets_the_first_slot(self):
        self.assertAlmostEqual(rd.estimate_pick_slot(0, 10, 0, 12), 1.0)

    def test_no_games_played_yet_returns_the_middle_slot(self):
        self.assertAlmostEqual(rd.estimate_pick_slot(0, 0, 0, 12), 6.5)

    def test_ties_count_as_half_a_win(self):
        # 5-5-0 and 5-4-2 should land very close (5 wins + 1 tie-equivalent vs. 5 wins +
        # 1 real tie) -- ties shouldn't just be dropped or double-counted.
        a = rd.estimate_pick_slot(5, 5, 0, 12)
        b = rd.estimate_pick_slot(5, 4, 1, 12)
        self.assertAlmostEqual(a, b, delta=0.6)


class EstimateFuturePickValueTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.merger = dm.DataMerger()

    def test_returns_none_without_a_loaded_trade_value_chart(self):
        empty_merger = dm.DataMerger.__new__(dm.DataMerger)
        import pandas as pd
        empty_merger.trade_values = pd.DataFrame(columns=["name", "value", "asset_type"])
        result = rd.estimate_future_pick_value(
            empty_merger, wins=0, losses=10, ties=0, num_teams=12, round_num=1, seasons_until_draft=0,
        )
        self.assertIsNone(result)

    def test_a_worse_team_this_years_pick_prices_higher_than_a_better_teams(self):
        worst = rd.estimate_future_pick_value(
            self.merger, wins=0, losses=10, ties=0, num_teams=12, round_num=1, seasons_until_draft=0,
        )
        best = rd.estimate_future_pick_value(
            self.merger, wins=10, losses=0, ties=0, num_teams=12, round_num=1, seasons_until_draft=0,
        )
        self.assertIsNotNone(worst)
        self.assertIsNotNone(best)
        self.assertGreater(worst["value"], best["value"])

    def test_record_signal_fades_the_further_out_the_draft_is(self):
        # Same record (worst possible), different distance from the actual draft -- the
        # record-based estimate must count for less the further out the target year is,
        # so the blended value should drift toward the flat generic price, not stay pinned
        # to the full record-based number regardless of how speculative that is.
        generic = 29.0  # matches Draft Sharks' real "2027 Random Rd 1" flat price in the baseline
        this_year = rd.estimate_future_pick_value(
            self.merger, wins=0, losses=10, ties=0, num_teams=12, round_num=1,
            seasons_until_draft=0, generic_future_value=generic,
        )
        far_out = rd.estimate_future_pick_value(
            self.merger, wins=0, losses=10, ties=0, num_teams=12, round_num=1,
            seasons_until_draft=3, generic_future_value=generic,
        )
        # This year's estimate (fully trusting a 0-10 record) should be far above the flat
        # generic price; three years out should sit much closer to it.
        self.assertGreater(this_year["value"], far_out["value"])
        self.assertLess(abs(far_out["value"] - generic), abs(this_year["value"] - generic))

    def test_flat_generic_price_is_untouched_when_no_generic_value_given(self):
        # Without a generic_future_value to blend toward, the estimate is pure record-based
        # regardless of distance -- there's nothing else honest to fall back on.
        result = rd.estimate_future_pick_value(
            self.merger, wins=0, losses=10, ties=0, num_teams=12, round_num=1, seasons_until_draft=3,
        )
        self.assertEqual(result["value"], result["record_based_value"])

    def test_real_baseline_produces_a_meaningfully_different_price_for_two_records(self):
        # End-to-end against the real committed baseline (not a synthetic fixture) -- the
        # actual bug this module fixes: Draft Sharks' own flat future-pick price treats a
        # last-place team's next 1st and a championship team's identically.
        worst = rd.estimate_future_pick_value(
            self.merger, wins=1, losses=11, ties=0, num_teams=12, round_num=1, seasons_until_draft=0,
        )
        best = rd.estimate_future_pick_value(
            self.merger, wins=11, losses=1, ties=0, num_teams=12, round_num=1, seasons_until_draft=0,
        )
        self.assertGreater(worst["value"] - best["value"], 15.0, "the two records should price meaningfully apart")


class ReachabilityAndKnownDefectsTests(unittest.TestCase):
    """CHARACTERIZATION, not approval. Each test below pins behaviour the audit measured and
    recorded as a DEFECT in rookie_draft.py's own module note. They exist so the defects are
    executable rather than only prose, and so that anyone who fixes one is forced to read the
    note: a failure here means somebody changed the primitive, which is fine -- delete the test
    that failed and update the module note in the same change.

    The tests above this class are all sound unit tests of the function AS WRITTEN. What the
    audit found is that they exercise it at seasons_until_draft=0 and 3, and production can
    reach neither: the current year's draft is priced by exact slot rather than as a flat
    future pick, and the vendor publishes no flat row three years out. See the last test here."""

    @classmethod
    def setUpClass(cls):
        cls.merger = dm.DataMerger()

    def test_DEFECT_sample_size_is_ignored_so_one_game_equals_a_whole_season(self):
        # 0-1 in week one and 0-14 after a full season are different amounts of evidence by a
        # factor of fourteen. estimate_pick_slot divides them into the same win percentage and
        # returns the same answer, so the valuation is at its most extreme on its thinnest
        # evidence. Only the zero-games case is special-cased.
        after_one_game = rd.estimate_pick_slot(wins=0, losses=1, ties=0, num_teams=12)
        after_a_season = rd.estimate_pick_slot(wins=0, losses=14, ties=0, num_teams=12)
        self.assertEqual(after_one_game, after_a_season)
        self.assertAlmostEqual(after_one_game, 1.0)
        # And it propagates all the way to the price, identically.
        one = rd.estimate_future_pick_value(
            self.merger, 0, 1, 0, 12, 1, 1, generic_future_value=29.0)
        season = rd.estimate_future_pick_value(
            self.merger, 0, 14, 0, 12, 1, 1, generic_future_value=29.0)
        self.assertEqual(one["value"], season["value"])

    def test_DEFECT_slot_is_ordinal_but_is_computed_cardinally_without_the_league(self):
        # A rookie draft slot is reverse order of finish AMONG THIS LEAGUE'S TEAMS -- exactly
        # one team gets 1.01 no matter what the records look like. estimate_pick_slot maps a
        # team's own win percentage onto 1..num_teams in isolation, so in a league with no
        # extreme records it puts everybody near the middle and finds nobody's real slot.
        #
        # This league is legal and unremarkable: four teams at 5-9, four at 7-7, four at 9-5.
        # Its worst teams hold 1.01 through 1.04 and are worth 83/40/36/33.
        worst_record_in_this_league = rd.estimate_pick_slot(
            wins=5, losses=9, ties=0, num_teams=12)
        self.assertGreater(
            worst_record_in_this_league, 4.0,
            "if this now returns ~1.0 the primitive has been made league-relative -- good; "
            "delete this test and update rookie_draft.py's module note")
        # The population it would need is already available to the app.
        import league_standings
        rosters = [{"roster_id": i, "settings": {"wins": w, "losses": 14 - w}}
                   for i, w in enumerate([5, 5, 5, 5, 7, 7, 7, 7, 9, 9, 9, 9], start=1)]
        standings = league_standings.team_standings(rosters, {})
        self.assertEqual(len(standings), 12)
        self.assertEqual(min(r["wins"] for r in standings), 5,
                         "team_standings already returns every roster's record; the primitive "
                         "simply never asks for it")

    #: The spread between a 1-11 team's next first and an 11-1 team's next first at which the
    #: difference stops being a rounding artifact and starts being a real disagreement about
    #: what a pick is worth. The suite above uses it; named here so the two readings of it
    #: cannot drift (`#126`).
    MATERIALITY = 15.0

    def test_the_existing_suite_only_exercises_distances_production_cannot_reach(self):
        """The reachability result, pinned -- and RE-PINNED at `#494`, because the calendar
        rolled into 2027 and broke the proxy this test used to measure it by.

        WHAT THIS TEST IS ABOUT has not changed: `rookie_draft` is reached by nothing in the
        application (its own module note says so, and a grep confirms it), and the question is
        whether it would be worth wiring. A flat future-pick price is the only thing it could
        improve on.

        WHAT BROKE WAS A FALSE DICHOTOMY IN ITS OWN ASSERTION. It read `assertNotIn(0, ...)`
        under the reasoning that "the current-year draft is priced by exact slot INSTEAD of
        flat". The chart prices it BOTH WAYS and always did: 48 `rookie_pick_slot` rows give
        the class being drafted an exact price per slot (1.01=83 ... 4.12=2), and a
        `future_pick` row prices "a first in that year whose slot nobody knows yet", which is
        a different asset -- a traded pick before the standings settle. While the chart's
        earliest named year was in the future those two never collided; once the calendar
        reached it they sit at the same distance, and the proxy fired on a tree where nothing
        was wrong. `#490d` published that as "the baseline still prices that class as a future
        one rather than slot by slot", and that was WRONG; `#494` carries the correction.

        THE CLAIM IS STATED DIRECTLY NOW instead of by proxy, which is what the old assertion's
        own failure message was already reaching for.
        """
        import datetime
        import rookie_picks as rp
        year = datetime.date.today().year
        flat_by_distance = {
            yrs: self.merger.pick_value(f"{year + yrs} Random Rd 1") for yrs in range(0, 4)
        }
        reachable = sorted(y for y, v in flat_by_distance.items() if v is not None)
        self.assertTrue(reachable, "no flat future-pick row at any distance -- the baseline "
                                   "this test reasons about is missing, so it would prove "
                                   "nothing; failing instead")
        # THE CLASS BEING DRAFTED IS PRICED EXACTLY, so the estimator is never the only option
        # for it. This is the property the removed proxy was standing in for.
        self.assertEqual(rp.inferred_class_year(self.merger), year,
                         "the chart's earliest named class is no longer this calendar year, "
                         "so the distances below are measured from a different anchor than "
                         "the chart is")
        for slot in ("1.01", "1.12", "2.01"):
            self.assertIsNotNone(self.merger.pick_value(slot),
                                 f"{slot} has no exact price, so the class being drafted is "
                                 f"priced only generically and the estimator IS the only "
                                 f"option for it -- which is a different app than this one")
        # AND THE SPREAD AT DISTANCE 0 NOW CLEARS THE BAR, which is `#494`'s measurement and
        # is MORE evidence for the module note's "do NOT wire this", not less. Pinned as a
        # magnitude the way `test_DEFECT_slot_is_ordinal...` above pins its own: if this stops
        # holding, somebody fixed the primitive, and the record is what needs updating.
        spread = {}
        for yrs in reachable:
            flat = flat_by_distance[yrs]
            worst = rd.estimate_future_pick_value(
                self.merger, 1, 11, 0, 12, 1, yrs, generic_future_value=flat)
            best = rd.estimate_future_pick_value(
                self.merger, 11, 1, 0, 12, 1, yrs, generic_future_value=flat)
            spread[yrs] = worst["value"] - best["value"]
        self.assertGreaterEqual(
            spread[0], self.MATERIALITY,
            f"the spread at distance 0 is {spread.get(0)}, under the {self.MATERIALITY} bar -- "
            f"either the primitive was made league-relative (good; say so in the register and "
            f"delete this arm) or the chart changed shape")
        for yrs in reachable:
            if yrs == 0:
                continue
            self.assertLess(
                spread[yrs], self.MATERIALITY,
                f"at {yrs} season(s) out the spread now clears the {self.MATERIALITY} "
                f"materiality bar too; re-run the reach measurement before trusting it")

    def test_nothing_in_the_application_reaches_this_module(self):
        """THE SENTENCE THE WHOLE FILE RESTS ON, checked rather than believed.

        `rookie_draft`'s module note says "Nothing in the application imports rookie_draft; the
        module is reached only by its own tests", and every conclusion above is conditional on
        it -- a spread of 23.7 trade-value points is inert in dead code and is a live
        mispricing the moment something calls it. The note has been true since it was written
        and nothing held it there.

        THE TRADE CALCULATOR IS THE THING MOST LIKELY TO BREAK IT, which is why this exists
        now: pricing an offered pick whose slot is not settled is exactly what it would reach
        for, and `#494` measured what that would cost before anybody does.
        """
        import pathlib as _pl
        root = _pl.Path(__file__).resolve().parent
        callers = []
        for path in root.glob("*.py"):
            if path.name.startswith("test_") or path.name == "rookie_draft.py":
                continue
            src = path.read_text()
            for line in src.splitlines():
                bare = line.strip()
                if bare.startswith("#") or bare.startswith("*"):
                    continue
                if "import rookie_draft" in bare or "rookie_draft." in bare:
                    callers.append(f"{path.name}: {bare[:70]}")
        self.assertEqual([], callers,
                         "something in the application now reaches rookie_draft. Its own audit "
                         "note says it should NOT be wired, and the spread this file measures "
                         "stops being inert the moment it is")


if __name__ == "__main__":
    unittest.main()
