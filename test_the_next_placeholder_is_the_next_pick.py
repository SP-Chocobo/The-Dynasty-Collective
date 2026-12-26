"""`#451`. A placeholder position is a QUEUE of rookie picks, not a pool of players.

THE OWNER'S LEAGUE, 2026-12-25: 16 teams, kicker slots standing in for 2027 rookie picks in the
take order. Their rule is what makes it computable:

> "have it just interpret kickers as those rookie picks. first kicker represents 1.01, second
> kicker represents 1.02, etc"

So the Nth placeholder taken LEAGUE-WIDE is the Nth pick, and the question "what is a kicker
worth here" has no answer at all -- only "what is the NEXT one worth" does. Measured against
the committed chart, 16 teams:

    taken   next is            worth
        0   Rookie Pick 1.01      83
        1   Rookie Pick 1.02      40
       11   Rookie Pick 1.12      19
    12-15   Rookie Pick 1.13-16   --   the chart prices 12 slots; this league drafts 16
       16   Rookie Pick 2.01      18
       32   Rookie Pick 3.01       9
       64   the queue is spent

`#450` measured what this replaces: three kicker slots put 18 kickers in the top 40 of this
league's board, best at row 18 of 1908, every one of them priced as a kicker. The SHAPE of that
was not even wrong -- the first placeholder off the board really is a top-five asset at 83 --
but the magnitude and the ordering both were.

THE CUT BETWEEN A SLOT'S OWN PRICE AND A ROUND'S FLAT ONE IS THE CHART'S COVERAGE, not a round
number. The owner first said "exact slots for first 2 rounds or so", then resolved it: "so maybe
use actual position exactly, if it's known, i guess is the only clean way to resolve it". The
round-based path is kept as an opt-in parameter and tested, so restoring it is one argument.
"""
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import rookie_picks as rp  # noqa: E402


class FakeMerger:
    """A chart of exactly the rows a test names. NOT a stand-in for the real one: the
    integration class below uses the committed chart, and these cases exist to pin behaviour
    the real data happens not to exercise (an empty chart, a deeper one)."""

    def __init__(self, prices=None, depth_names=None, dated="2026-08-20", source="chart.csv"):
        import pandas as pd
        self._prices = dict(prices or {})
        names = list(depth_names if depth_names is not None else self._prices)
        self.trade_values = pd.DataFrame(
            {"name": names, "source_date": [dated] * len(names),
             "source_file": [source] * len(names),
             "source_league_type": ["Dynasty"] * len(names),
             "source_scoring": ["PPR"] * len(names)}) if names else pd.DataFrame()

    def pick_value(self, label):
        return self._prices.get(label)


class TheQueuesArithmeticIsTheLeaguesNotTheCharts(unittest.TestCase):
    """`ordinal_to_slot` is a function and not a constant for one reason: a 16-team league's
    17th placeholder selection is the 2.01, and a 12-team chart would call it the 2.05."""

    def test_the_first_placeholder_is_the_one_oh_one(self):
        self.assertEqual(rp.ordinal_to_slot(1, 16), (1, 1))

    def test_the_round_turns_over_at_the_LEAGUES_size(self):
        self.assertEqual(rp.ordinal_to_slot(16, 16), (1, 16))
        self.assertEqual(rp.ordinal_to_slot(17, 16), (2, 1))

    def test_a_different_league_size_puts_the_same_ordinal_in_a_different_round(self):
        self.assertEqual(rp.ordinal_to_slot(13, 12), (2, 1))
        self.assertEqual(rp.ordinal_to_slot(13, 16), (1, 13))

    def test_a_position_before_the_draft_starts_is_not_a_position(self):
        for bad in (0, -1):
            with self.subTest(ordinal=bad):
                with self.assertRaises(ValueError):
                    rp.ordinal_to_slot(bad, 16)

    def test_a_league_with_no_teams_is_refused_rather_than_divided_by(self):
        with self.assertRaises(ValueError):
            rp.ordinal_to_slot(1, 0)


class TheDashboardSaysThePickNotTheSlotStandingIn(unittest.TestCase):

    def test_the_label_is_the_vendors_own_spelling(self):
        """It is also the chart's lookup key, which is why it is zero-padded."""
        self.assertEqual(rp.exact_slot_label(1, 1), "1.01")
        self.assertEqual(rp.exact_slot_label(4, 12), "4.12")

    def test_the_display_is_what_the_owner_asked_for(self):
        self.assertEqual(rp.display_name("1.01"), "Rookie Pick 1.01")

    def test_it_never_says_the_placeholder_positions_name(self):
        """"instead of using kickers, you can have our dashboard just say rookie pick 1.01"."""
        m = FakeMerger({"1.01": 83})
        self.assertNotIn("K", rp.asset_for(m, 1, 16, 2027).display.replace("Pick", ""))


class EveryPickNamesItsOwnSlot(unittest.TestCase):
    """`#438`, CAUGHT IN THIS ITEM'S OWN FIRST DRAFT. Round-3 picks displayed as "Rookie Pick
    2027 Rd 3", so 3.01 and 3.09 were the same string and a roster holding both would have
    shown one pick twice. The slot is ALWAYS known here -- the take order names it -- so the
    label is always exact and the price's basis travels separately."""

    def setUp(self):
        self.m = FakeMerger({"2027 Random Rd 3": 10}, depth_names=["1.01"])

    def test_two_picks_in_one_round_are_two_different_strings(self):
        a = rp.asset_for(self.m, 33, 16, 2027, exact_rounds=2)
        b = rp.asset_for(self.m, 41, 16, 2027, exact_rounds=2)
        self.assertEqual((a.display, b.display), ("Rookie Pick 3.01", "Rookie Pick 3.09"))
        self.assertNotEqual(a.display, b.display)

    def test_even_though_they_share_a_price_and_say_so(self):
        a = rp.asset_for(self.m, 33, 16, 2027, exact_rounds=2)
        b = rp.asset_for(self.m, 41, 16, 2027, exact_rounds=2)
        self.assertEqual(a.value, b.value)
        self.assertEqual(a.priced_as, b.priced_as, "2027 Random Rd 3")
        self.assertEqual(a.kind, rp.GENERIC)

    def test_an_exact_price_names_the_slot_it_came_from(self):
        m = FakeMerger({"1.01": 83})
        self.assertEqual(rp.asset_for(m, 1, 16, 2027).priced_as, "1.01")


class TheChartsCoverageIsMeasuredNotAssumed(unittest.TestCase):

    def test_an_empty_chart_is_zero_and_not_a_guess(self):
        self.assertEqual(rp.chart_depth(FakeMerger()), 0)

    def test_it_reads_the_deepest_slot_the_chart_actually_carries(self):
        self.assertEqual(rp.chart_depth(FakeMerger(depth_names=["1.01", "1.12", "4.12"])), 12)

    def test_a_DEEPER_chart_reads_deeper(self):
        """A constant here would be wrong the first time a 16-team chart is loaded, which is
        exactly the change this league needs (`#126`)."""
        self.assertEqual(rp.chart_depth(FakeMerger(depth_names=["1.01", "1.16"])), 16)

    def test_rows_that_are_not_slots_are_not_counted(self):
        deep = FakeMerger(depth_names=["Ja'Marr Chase", "2027 Random Rd 1", "1.04"])
        self.assertEqual(rp.chart_depth(deep), 4)

    def test_a_row_that_only_LOOKS_like_a_slot_is_not_counted(self):
        """THE ARM THAT SURVIVED. Every row in the committed chart is either a clean `R.SS` or
        has no dot at all, so a scan loosened to "anything after a dot that is digits" gives
        the identical answer on the real data -- and would read a malformed row as a 123-slot
        round, which silently un-prices every real slot past it.

        A slot is `<round>.<two digits>` and all three clauses are load-bearing."""
        for bad in ("1.123", "A.05", "1.5"):
            with self.subTest(row=bad):
                self.assertEqual(rp.chart_depth(FakeMerger(depth_names=["1.04", bad])), 4)


class ASlotThisLeagueDraftsAndTheChartDoesNotPrice(unittest.TestCase):
    """`#187`. The chart is a TWELVE-team chart and this league drafts sixteen a round."""

    def setUp(self):
        self.m = FakeMerger({"1.12": 19, "2027 Random Rd 1": 29},
                            depth_names=["1.01", "1.12"])

    def test_it_comes_back_as_an_absence_carrying_its_reason(self):
        a = rp.asset_for(self.m, 13, 16, 2027)
        self.assertIsNone(a.value)
        self.assertIn("16 slots a round", a.why)
        self.assertIn("prices 12", a.why)

    def test_it_is_NOT_given_the_rounds_flat_price(self):
        """Which would OVERVALUE it: the slots the chart leaves out are the WORST in the
        round, so 1.13 is worse than 1.12 at 19 while the flat is 29."""
        a = rp.asset_for(self.m, 13, 16, 2027)
        self.assertNotEqual(a.value, 29)
        self.assertIsNone(a.value)

    def test_and_the_reason_says_why_the_flat_price_was_refused(self):
        self.assertIn("would overstate it", rp.asset_for(self.m, 13, 16, 2027).why)

    def test_the_slot_is_still_NAMED_even_though_it_is_not_priced(self):
        """A pick with no price is still a pick you are about to take."""
        self.assertEqual(rp.asset_for(self.m, 13, 16, 2027).display, "Rookie Pick 1.13")

    def test_a_league_the_chart_fully_covers_has_no_such_gap(self):
        """NON-VACUITY: a rule that reported every slot unpriced would pass the cases above."""
        self.assertEqual(rp.asset_for(self.m, 12, 12, 2027).value, 19)


class TheCutIsTheChartsCoverage(unittest.TestCase):
    """The owner's resolution: "use actual position exactly, if it's known"."""

    def setUp(self):
        self.m = FakeMerger({"3.01": 9, "2027 Random Rd 3": 10},
                            depth_names=["1.01", "3.12"])

    def test_by_default_a_round_three_slot_gets_its_OWN_price(self):
        a = rp.asset_for(self.m, 33, 16, 2027)
        self.assertEqual((a.value, a.priced_as, a.kind), (9, "3.01", rp.EXACT))

    def test_the_round_based_cut_is_still_reachable_in_one_argument(self):
        """It reverses an explicit earlier instruction, so reversing it back is cheap."""
        a = rp.asset_for(self.m, 33, 16, 2027, exact_rounds=2)
        self.assertEqual((a.value, a.priced_as, a.kind), (10, "2027 Random Rd 3", rp.GENERIC))

    def test_the_default_is_the_charts_coverage_and_not_a_round_number(self):
        self.assertIsNone(rp.EXACT_ROUNDS)


class WhatTheNextPlaceholderIsWorth(unittest.TestCase):
    """THE ONE QUESTION A BOARD ACTUALLY ASKS."""

    def setUp(self):
        self.m = FakeMerger({"1.01": 83, "1.02": 40, "1.03": 36},
                            depth_names=["1.01", "1.12"])

    def test_with_none_taken_it_is_the_one_oh_one(self):
        self.assertEqual(rp.next_asset(self.m, 0, 16, 2027).display, "Rookie Pick 1.01")

    def test_and_it_decays_as_the_queue_drains(self):
        got = [rp.next_asset(self.m, n, 16, 2027).value for n in (0, 1, 2)]
        self.assertEqual(got, [83, 40, 36])

    def test_the_cliff_inside_round_one_is_real_and_not_smoothed(self):
        """83 to 40 is a 43-point drop between consecutive picks. A model that averaged the
        round would price both at 29 and lose the only thing that matters here."""
        self.assertEqual(rp.next_asset(self.m, 0, 16, 2027).value
                         - rp.next_asset(self.m, 1, 16, 2027).value, 43)

    def test_a_spent_queue_is_None_and_not_a_zero(self):
        self.assertIsNone(rp.next_asset(self.m, 64, 16, 2027, rounds=4))

    def test_the_last_pick_in_the_queue_still_answers(self):
        self.assertIsNotNone(rp.next_asset(self.m, 63, 16, 2027, rounds=4))

    def test_the_exhausted_sentence_exists_for_a_caller_to_place(self):
        self.assertIn("already been taken", rp.WHY_QUEUE_EXHAUSTED)


class TheLadderExplainsTheQueueRatherThanConsumingIt(unittest.TestCase):

    def setUp(self):
        self.m = FakeMerger({"1.01": 83, "1.02": 40}, depth_names=["1.01", "1.12"])

    def test_it_runs_the_whole_queue_in_take_order(self):
        rungs = rp.ladder(self.m, 16, 2027, rounds=4)
        self.assertEqual(len(rungs), 64)
        self.assertEqual([a.ordinal for a in rungs[:3]], [1, 2, 3])

    def test_it_KEEPS_the_slots_the_chart_cannot_price(self):
        """A page showing only the priced ones would report a 12-slot round in a 16-team
        league (`#187`)."""
        rungs = rp.ladder(self.m, 16, 2027, rounds=1)
        self.assertEqual(len(rp.unpriced(rungs)), 14)
        self.assertEqual([a.label for a in rp.unpriced(rungs)][-1], "1.16")

    def test_priced_and_unpriced_partition_it(self):
        rungs = rp.ladder(self.m, 16, 2027, rounds=2)
        self.assertEqual(len(rp.priced(rungs)) + len(rp.unpriced(rungs)), len(rungs))

    def test_priced_comes_back_best_first(self):
        """FROM ANY ORDER. The arm that removed the sort survived because the ladder arrives in
        take order and the real chart descends monotonically, so take order and value order are
        the same list -- the test was reading the input, not the function. `priced` takes any
        list of assets, so this hands it one that is not already sorted."""
        rungs = rp.ladder(self.m, 16, 2027, rounds=1)
        self.assertEqual([a.value for a in rp.priced(rungs)], [83, 40])
        self.assertEqual([a.value for a in rp.priced(list(reversed(rungs)))], [83, 40])
        self.assertEqual([a.value for a in rp.priced([rungs[1], rungs[0]])], [83, 40])

    def test_a_roster_holds_PICKS_not_a_count_of_placeholders(self):
        """A roster does not hold "three kickers"; it holds the 1.01 and the 2.01, because
        those were the 1st and 17th placeholder selections league-wide."""
        held = rp.held_by([17, 1], self.m, 16, 2027)
        self.assertEqual([a.label for a in held], ["1.01", "2.01"])


class EveryPriceCarriesWhatIsNotVerifiedAboutIt(unittest.TestCase):

    def test_the_format_caveat_names_superflex(self):
        """`data_merger`'s own parser: the chart's title does not state 1QB vs Superflex, and
        superflex "materially changes QB (and therefore pick) value". This league IS superflex,
        so the number is the vendor's and the match to the format is not verified (`#341`)."""
        self.assertIn("Superflex", rp.WHY_FORMAT_UNVERIFIED)
        self.assertIn("not verified", rp.WHY_FORMAT_UNVERIFIED)

    def test_the_module_does_not_claim_to_model_the_rookie_class(self):
        """The register settled it: the vendor's pick price ALREADY carries the class-strength
        signal, and there is no prospect database here to build a second one from."""
        src = (ROOT / "rookie_picks.py").read_text()
        self.assertIn("does NOT model next year's rookie class", src)

    def test_and_does_not_reach_the_unwired_record_based_estimator(self):
        """`rookie_draft.estimate_future_pick_value` is unwired BY A RECORDED RULING: mean
        absolute slot error 1.89 of 12 over 400 simulated seasons, and it placed the league's
        worst team within half a slot of the 1.01 in 0 of 400."""
        src = (ROOT / "rookie_picks.py").read_text()
        self.assertNotIn("import rookie_draft", src)
        self.assertNotIn("estimate_future_pick_value(", src.split('"""', 2)[-1])


class EveryPriceSaysWhichBankAndWhen(unittest.TestCase):
    """The owner's last clause: "the positional value may vary depending on the draft class
    known valuation banks". A 1.01 is not worth a fixed 83 -- it is worth what a named source
    said on a named date about a class it did not name."""

    def test_the_date_rides_on_a_priced_asset(self):
        m = FakeMerger({"1.01": 83}, dated="2026-08-20")
        self.assertEqual(rp.asset_for(m, 1, 16, 2027).dated, "2026-08-20")

    def test_and_on_an_UNPRICED_one(self):
        """A slot with no price still came from a bank that did not price it, and when."""
        m = FakeMerger({"1.01": 83}, depth_names=["1.01"], dated="2026-08-20")
        a = rp.asset_for(m, 13, 16, 2027)
        self.assertIsNone(a.value)
        self.assertEqual(a.dated, "2026-08-20")

    def test_a_newer_bank_changes_it(self):
        """`#414`/`#448`: a figure that cannot say when it was measured cannot be judged stale,
        and this one goes stale the day a new chart loads."""
        self.assertEqual(rp.asset_for(FakeMerger({"1.01": 90}, dated="2027-02-01"),
                                      1, 16, 2027).dated, "2027-02-01")

    def test_the_stamp_names_the_bank(self):
        got = rp.source_stamp(FakeMerger({"1.01": 83}, source="draftsharks_2026.csv"))
        self.assertEqual(got["bank"], "draftsharks_2026.csv")
        self.assertEqual(got["scoring"], "PPR")
        self.assertIsNone(got["why"])

    def test_TWO_BANKS_THAT_DISAGREE_name_no_date_at_all(self):
        """THE ARM THAT SURVIVED. `data_merger` can hold rows from more than one bank at once
        -- a committed baseline plus an upload -- and my fixtures all used a single date, so a
        stamp that reported the FIRST one passed every case. Stamping every price with one
        bank's date while some came from another is `#346` with a provenance field instead of
        a figure."""
        import pandas as pd
        m = FakeMerger({"1.01": 83})
        m.trade_values = pd.DataFrame({
            "name": ["1.01", "1.02"], "source_date": ["2026-08-20", "2027-02-01"],
            "source_file": ["old.csv", "new.csv"],
            "source_league_type": ["Dynasty"] * 2, "source_scoring": ["PPR"] * 2})
        got = rp.source_stamp(m)
        self.assertIsNone(got["dated"])
        self.assertIn("more than one source date", got["why"])

    def test_and_that_is_a_DIFFERENT_absence_from_having_no_chart(self):
        """`#187`: a reader deciding whether a price is stale needs to know which of the two
        they are looking at."""
        self.assertIn("no trade-value chart is loaded", rp.source_stamp(FakeMerger())["why"])

    def test_no_chart_is_an_absence_carrying_its_reason(self):
        got = rp.source_stamp(FakeMerger())
        self.assertIsNone(got["dated"])
        self.assertIn("no trade-value chart is loaded", got["why"])


class WhichDraftClassTheseSlotsAreForIsAnInference(unittest.TestCase):
    """MEASURED: the chart names NO class for its exact slots. `1.01` is a bare label and only
    the generic rows carry years. That it is the 2027 1.01 follows from the chart's date plus
    those years -- and nothing in the data states it, so nothing may present it as stated."""

    def test_the_caveat_says_the_source_never_names_the_class(self):
        m = FakeMerger({"1.01": 83, "2027 Random Rd 1": 29},
                       depth_names=["1.01", "2027 Random Rd 1"])
        why = rp.class_caveat(m, 2027)
        self.assertIn("never names it", why)
        self.assertIn("inference, not something the source states", why)

    def test_it_shows_its_working(self):
        m = FakeMerger({"1.01": 83, "2027 Random Rd 1": 29},
                       depth_names=["1.01", "2027 Random Rd 1"], dated="2026-08-20")
        why = rp.class_caveat(m, 2027)
        self.assertIn("2026-08-20", why)
        self.assertIn("2027", why)

    def test_no_chart_means_no_claim_to_caveat(self):
        self.assertIsNone(rp.class_caveat(FakeMerger(), 2027))


class AgainstTheCommittedChart(unittest.TestCase):
    """The unit cases above pin behaviour; these pin the NUMBERS, against the real data a
    board would price from."""

    @classmethod
    def setUpClass(cls):
        import data_merger
        cls.m = data_merger.DataMerger()

    def test_the_chart_prices_twelve_slots_a_round(self):
        self.assertEqual(rp.chart_depth(self.m), 12)

    def test_the_one_oh_one_is_eighty_three(self):
        self.assertEqual(rp.next_asset(self.m, 0, 16, 2027).value, 83)

    def test_the_first_four_of_the_queue(self):
        got = [(a.display, a.value) for a in
               (rp.next_asset(self.m, n, 16, 2027) for n in range(4))]
        self.assertEqual(got, [("Rookie Pick 1.01", 83), ("Rookie Pick 1.02", 40),
                               ("Rookie Pick 1.03", 36), ("Rookie Pick 1.04", 33)])

    def test_this_leagues_four_unpriced_slots_a_round(self):
        rungs = rp.ladder(self.m, 16, 2027, rounds=1)
        self.assertEqual([a.label for a in rp.unpriced(rungs)],
                         ["1.13", "1.14", "1.15", "1.16"])

    def test_a_twelve_team_league_has_none(self):
        self.assertEqual(rp.unpriced(rp.ladder(self.m, 12, 2027, rounds=4)), [])

    def test_the_round_turns_over_to_a_real_price(self):
        self.assertEqual(rp.next_asset(self.m, 16, 16, 2027).value, 18)

    def test_the_real_bank_and_its_date(self):
        got = rp.source_stamp(self.m)
        self.assertEqual(got["dated"], "2026-08-20")
        self.assertEqual((got["league_type"], got["scoring"]), ("Dynasty", "PPR"))

    def test_the_committed_chart_really_does_not_name_its_class(self):
        """The measurement the caveat rests on, asserted rather than assumed."""
        names = set(self.m.trade_values["name"].astype(str))
        self.assertIn("1.01", names)
        self.assertNotIn("2027 1.01", names)
        self.assertTrue(any(n.startswith("2027 ") for n in names))
