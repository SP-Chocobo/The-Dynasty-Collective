#!/usr/bin/env python3
"""`#496`: what a trade is worth, lifted out of `app.py`'s render path.

THE FIRST MOVE ON A BUILD IS NOT ALWAYS TO BUILD. The owner's order put the trade calculator
second and `app.py` already had the pricing ladder -- six decisions, every one reachable only
by starting Streamlit, which is exactly the shape `CLAUDE.md`'s retirement rule names. `#411`
set the pattern: lift, then consume. These tests defend the lifted decisions; `render_trace`
defends that the lift changed nothing about what `app.py` renders.

THE DECISIONS, and why each is a decision rather than a detail:

  * WHICH SOURCE, in what order. The chart prices players and picks on ONE scale; Dynasty
    Rankings' `trade_value` is a rougher one and is the fallback rather than a peer.
  * FAAB IS A CATEGORY, not a line that failed to match.
  * AN AMBIGUOUS LINE LOSES ITS SECONDARY OPINIONS TOO, because they came from the same
    unresolvable text.
  * A SIDE'S TOTAL IS DECIDED BY THE LIST OF PRICED ROWS, not by their sum.
  * A BALANCE NEEDS TWO TOTALS and a percentage needs a POSITIVE denominator -- except
    when the difference is itself a measured zero, which needs none.
  * WHICH BAND a difference falls in is arithmetic; what to call it is typography (`#338`).
"""
import unittest

import trade_pricing as tp
import ui_source


class _Merger:
    """A merger with exactly the surface `trade_pricing` asks of it, and nothing else.

    WRITTEN TO THE INTERFACE, NOT TO `DataMerger`. The producer must not start reaching for a
    field this stand-in does not have without a test noticing, which is what makes the fake
    worth more here than the real object.
    """

    def __init__(self, chart=None, ranked=None, picks=None, external=None,
                 composite=None, loaded=True, has_asset_type=True):
        self.chart = chart or {}
        self.ranked = ranked or {}
        self.picks = picks or {}
        self._external = external or {}
        self._composite = composite or {}
        self.is_trade_values_loaded = loaded
        self.is_external_values_loaded = bool(external)
        self.trade_values = _Frame(has_asset_type)
        self.seen_df = []

    def merge_player(self, name, df=None, position=None, team=None):
        self.seen_df.append(df)
        table = self.chart if df is not None else self.ranked
        return dict(table.get(name, {"matched": False}))

    def pick_value(self, label):
        return self.picks.get(label)

    def external_player_values(self, name):
        return list(self._external.get(name, []))

    def composite_player_score(self, name):
        return self._composite.get(name)


class _Frame:
    """The smallest stand-in for the chart frame `_chart_players` filters."""

    def __init__(self, has_asset_type):
        self.empty = False
        self.columns = ["asset_type", "name", "value"] if has_asset_type else ["name", "value"]
        self.filtered = False

    def __getitem__(self, _mask):
        self.filtered = True
        return self

    def __eq__(self, _other):
        return self


class FaabIsACategoryNotAFailure(unittest.TestCase):
    """`#56` before `#56` existed: a league's budget can be $100 or $1000, so there is no
    conversion to a trade value anybody has argued for. Reading that as "not found" tells the
    owner he typed something wrong."""

    def test_dollars_are_a_consideration(self):
        self.assertTrue(tp.is_consideration("$25 FAAB"))

    def test_the_word_faab_is_enough(self):
        self.assertTrue(tp.is_consideration("some faab"))

    def test_waiver_priority_is_too(self):
        self.assertTrue(tp.is_consideration("waiver priority"))
        self.assertTrue(tp.is_consideration("Priority #1"))

    def test_a_player_name_is_not(self):
        self.assertFalse(tp.is_consideration("Ja'Marr Chase"))

    def test_the_row_carries_the_flag_and_the_reason_and_no_price(self):
        row = tp.price_line("$25 FAAB", _Merger())
        self.assertTrue(row["consideration"])
        self.assertIsNone(row["value"])
        self.assertIn("no conversion", row["why"])

    def test_it_is_NOT_reported_as_unmatched(self):
        row = tp.price_line("$25 FAAB", _Merger())
        self.assertNotIn("nothing in the loaded valuation data", row.get("why", ""))


class TheChartIsTriedFirstAndRankingsAreTheFallback(unittest.TestCase):

    def test_a_chart_hit_prices_off_the_chart(self):
        m = _Merger(chart={"Chase": {"matched": True, "value": 96.6, "position": "WR"}},
                    ranked={"Chase": {"matched": True, "trade_value": 12.0}})
        row = tp.price_line("Chase", m)
        self.assertEqual(row["value"], 96.6)
        self.assertEqual(row["source"], tp.SOURCE_CHART)

    def test_rankings_price_only_when_the_chart_misses(self):
        m = _Merger(ranked={"Deep": {"matched": True, "trade_value": 4.0, "position": "TE"}})
        row = tp.price_line("Deep", m)
        self.assertEqual(row["value"], 4.0)
        self.assertEqual(row["source"], tp.SOURCE_RANKINGS)

    def test_a_pick_prices_off_the_chart_between_the_two(self):
        """Dynasty Rankings has no pick data at all, so a pick can only ever be the chart's."""
        m = _Merger(picks={"1.01": 83})
        row = tp.price_line("1.01", m)
        self.assertEqual(row["value"], 83.0)
        self.assertEqual(row["source"], tp.SOURCE_CHART)
        self.assertIsNone(row["position"], "a pick has no position")

    def test_the_chart_column_is_value_not_trade_value(self):
        """The one table that skips the header-alias renaming."""
        m = _Merger(chart={"X": {"matched": True, "value": 30.0}})
        self.assertEqual(tp.price_line("X", m)["value"], 30.0)

    def test_nothing_anywhere_keeps_the_line_and_says_why(self):
        row = tp.price_line("Nobody At All", _Merger())
        self.assertEqual(row["label"], "Nobody At All")
        self.assertIsNone(row["value"])
        self.assertIn("unpriced piece is not a piece that is not there", row["why"])

    def test_no_chart_loaded_falls_straight_to_rankings(self):
        m = _Merger(ranked={"Y": {"matched": True, "trade_value": 7.0}},
                    picks={"1.01": 83}, loaded=False)
        self.assertEqual(tp.price_line("Y", m)["source"], tp.SOURCE_RANKINGS)
        self.assertIsNone(tp.price_line("1.01", m)["value"],
                          "a pick priced with no chart loaded came from somewhere else")


class PickLabelsNeverReachTheFuzzyMatcher(unittest.TestCase):
    """`app.py`'s own measurement: `merge_player` keys on (first-initial, last-token), so
    "2027 Random Rd 1" and "2028 Random Rd 1" both reduce to ("2", "1") and matching a pick
    label against the unfiltered chart can silently return a DIFFERENT YEAR'S pick."""

    def test_the_chart_lookup_is_handed_the_player_rows_only(self):
        m = _Merger(chart={})
        tp.price_line("2027 Random Rd 1", m)
        self.assertTrue(m.trade_values.filtered,
                        "the chart was searched unfiltered, so a pick label can reach the "
                        "fuzzy matcher and come back as another year's pick")

    def test_a_chart_without_the_column_is_passed_through_rather_than_guessed_at(self):
        m = _Merger(chart={}, has_asset_type=False)
        tp.price_line("anything", m)
        self.assertFalse(m.trade_values.filtered)

    def test_the_rankings_lookup_is_NOT_given_a_frame(self):
        """The fallback searches the whole rankings pool, which is the point of it."""
        m = _Merger()
        tp.price_line("someone", m)
        self.assertIn(None, m.seen_df)


class AnAmbiguousLineLosesEverythingItResolvedFrom(unittest.TestCase):
    """The secondary sources and the blended score came from the SAME unresolvable text, so
    they are exactly as uncertain as the price. `app.py` confirmed the other way round: an
    ambiguous line still had a specific player's real composite score reach the panel."""

    def _ambiguous(self, which):
        table = {"Allen": {"matched": True, "match_verified": False, "value": 44.0}}
        kw = {"chart": table} if which == "chart" else {"ranked": {
            "Allen": {"matched": True, "match_verified": False, "trade_value": 44.0}}}
        return _Merger(external={"Allen": [{"source": "KTC", "value": 50}]},
                       composite={"Allen": 47.5}, **kw)

    def test_the_chart_branch_flags_it_and_drops_the_price(self):
        row = tp.price_line("Allen", self._ambiguous("chart"))
        self.assertTrue(row["ambiguous"])
        self.assertIsNone(row["value"])

    def test_the_chart_branch_drops_the_secondary_opinions_too(self):
        row = tp.price_line("Allen", self._ambiguous("chart"))
        self.assertEqual(row["external"], [])
        self.assertIsNone(row["composite"])

    def test_the_rankings_branch_does_the_same(self):
        row = tp.price_line("Allen", self._ambiguous("rankings"))
        self.assertTrue(row["ambiguous"])
        self.assertIsNone(row["value"])
        self.assertEqual(row["external"], [])
        self.assertIsNone(row["composite"])

    def test_it_says_why_both_are_withheld_and_not_just_the_price(self):
        row = tp.price_line("Allen", self._ambiguous("chart"))
        self.assertIn("resolved from the same unresolvable text", row["why"])

    def test_a_VERIFIED_match_keeps_them(self):
        m = _Merger(chart={"Chase": {"matched": True, "match_verified": True, "value": 96.6}},
                    external={"Chase": [{"source": "KTC", "value": 90}]},
                    composite={"Chase": 93.0})
        row = tp.price_line("Chase", m)
        self.assertFalse(row["ambiguous"])
        self.assertEqual(row["composite"], 93.0)
        self.assertEqual(len(row["external"]), 1)

    def test_a_match_that_does_not_SAY_is_treated_as_verified(self):
        """An older resolution carries no flag; absent is not False here, because the flag
        means "this was checked and failed" rather than "this was not checked"."""
        m = _Merger(chart={"Z": {"matched": True, "value": 5.0}})
        self.assertFalse(tp.price_line("Z", m)["ambiguous"])


class ExternalAndCompositeNeverFeedTheNumber(unittest.TestCase):
    """A second source with a wildly different scale must not silently skew a number this app
    treats as pricing."""

    def test_the_value_is_the_charts_and_not_a_blend(self):
        m = _Merger(chart={"C": {"matched": True, "value": 20.0}},
                    external={"C": [{"source": "KTC", "value": 9000}]},
                    composite={"C": 8000.0})
        self.assertEqual(tp.price_line("C", m)["value"], 20.0)

    def test_a_side_total_sums_values_and_not_composites(self):
        m = _Merger(chart={"C": {"matched": True, "value": 20.0}},
                    composite={"C": 8000.0})
        total, _why = tp.side_total(tp.price_side("C\nC", m))
        self.assertEqual(total, 40.0)


class ASidesTotalIsDecidedByTheListAndNotTheSum(unittest.TestCase):
    """`app.py`'s record of the other reading: one misspelled name in each box rendered
    "0 / 0 / +0%" under a caption correctly saying nothing had matched."""

    def test_no_priced_row_means_no_total_and_a_reason(self):
        total, why = tp.side_total([{"value": None}, {"value": None}])
        self.assertIsNone(total)
        self.assertIn("not a total of zero", why)

    def test_priced_rows_that_add_to_zero_total_ZERO(self):
        total, why = tp.side_total([{"value": 0.0}, {"value": 0.0}])
        self.assertEqual(total, 0.0)
        self.assertEqual(why, "")

    def test_one_priced_row_among_many_still_gives_a_total(self):
        total, _why = tp.side_total([{"value": None}, {"value": 12.0}, {"value": None}])
        self.assertEqual(total, 12.0)

    def test_an_empty_side_has_no_total(self):
        self.assertIsNone(tp.side_total([])[0])


class ABalanceNeedsTwoTotalsAndAPercentageNeedsADenominator(unittest.TestCase):

    def test_both_sides_priced_gives_a_delta_toward_you(self):
        bal = tp.balance(40.0, 60.0)
        self.assertEqual(bal["delta"], 20.0)
        self.assertTrue(bal["favorable"])

    def test_the_percentage_is_of_the_LARGER_side(self):
        bal = tp.balance(40.0, 60.0)
        self.assertEqual(bal["of"], 60.0)
        self.assertAlmostEqual(bal["pct"], 100 * 20 / 60)

    def test_sending_more_is_not_favorable(self):
        self.assertFalse(tp.balance(60.0, 40.0)["favorable"])

    def test_one_side_unpriced_is_no_balance_and_names_WHICH(self):
        bal = tp.balance(None, 60.0)
        self.assertIsNone(bal["delta"])
        self.assertIsNone(bal["pct"])
        self.assertIn("the send side", bal["why"])
        self.assertNotIn("the receive side", bal["why"])

    def test_neither_side_priced_names_both(self):
        why = tp.balance(None, None)["why"]
        self.assertIn("the send side", why)
        self.assertIn("the receive side", why)

    def test_two_measured_zeros_are_a_MEASURED_even_and_not_an_absence(self):
        """`#187` CUTS THE OTHER WAY HERE, and the first version of this producer had it
        backwards. Both sides priced and both totalling zero is not an unmeasurable state: the
        difference between them is exactly 0, which is what the formula returns everywhere else
        it is defined. Reporting it as absent made `app.py` re-derive the 0.0 in its render
        path to keep the card reading as it always had -- a decision back in the layer `#338`
        says computes nothing."""
        bal = tp.balance(0.0, 0.0)
        self.assertEqual(bal["delta"], 0.0)
        self.assertEqual(bal["pct"], 0.0)
        self.assertEqual(bal["of"], 0.0)
        self.assertIs(bal["why"], tp.WHY_ZERO_AGAINST_ZERO)
        self.assertEqual(tp.verdict(bal), tp.EVEN)

    def test_a_non_zero_difference_with_no_positive_denominator_has_no_percentage(self):
        """THE BRANCH IS UNREACHABLE TODAY AND IS STILL TESTED, because `max()` of two negative
        totals is negative and a percentage taken of it comes back with the wrong SIGN rather
        than failing. Every source prices at or above zero -- the chart and the rankings are
        both non-negative and `#474` truncated the baseline at zero -- so nothing in production
        reaches this; the denominator rule is written as a rule rather than relying on that."""
        bal = tp.balance(-10.0, -5.0)
        self.assertEqual(bal["delta"], 5.0)
        self.assertIsNone(bal["pct"])
        self.assertIs(bal["why"], tp.WHY_NO_DENOMINATOR)
        self.assertIsNone(tp.verdict(bal))


class TheVerdictIsABandAndNotASentence(unittest.TestCase):
    """`#338`. Which band a 7% difference falls in is a derivation; calling it "Slight edge"
    with a colour beside it is typography. `app.py` built one string with an emoji in it,
    which is why no other surface could have shown the same verdict without re-deciding."""

    def test_the_four_bands(self):
        for pct, want in ((0.0, tp.EVEN), (4.9, tp.EVEN), (5.0, tp.SLIGHT), (9.9, tp.SLIGHT),
                          (10.0, tp.MEANINGFUL), (19.9, tp.MEANINGFUL),
                          (20.0, tp.MATERIAL), (300.0, tp.MATERIAL)):
            with self.subTest(pct=pct):
                self.assertEqual(tp.verdict({"pct": pct}), want)

    def test_no_percentage_is_no_band(self):
        self.assertIsNone(tp.verdict({"pct": None}))
        self.assertIsNone(tp.verdict({}))
        self.assertIsNone(tp.verdict(None))

    def test_every_band_has_a_meaning_a_surface_can_place(self):
        for _bound, name in tp.BANDS:
            with self.subTest(band=name):
                self.assertIn(name, tp.BAND_MEANS)

    def test_no_band_name_carries_its_own_typography(self):
        """A band that arrived with an emoji or a colour in it would be a second surface's
        decision smuggled into the producer."""
        for name, means in tp.BAND_MEANS.items():
            with self.subTest(band=name):
                self.assertTrue(name.isascii() and name.islower())
                self.assertTrue(means.isascii(), "a band's meaning carries a glyph")


class AppIsAConsumerAndNotASecondImplementation(unittest.TestCase):
    """`CLAUDE.md`: "Do NOT write a second implementation for the server. One producer, two
    consumers, until the Streamlit consumer is deleted." This is the half that holds it."""

    #: READ THROUGH `ui_source`, NEVER OFF DISK. `test_ui_source` enforces it and its reason is
    #: this file's own subject: an `app.py` read stops covering anything the moment the view
    #: moves out, and the `assertNotIn` half goes green rather than red when it does.
    #: `unit_containing` hands back the one UI module holding the anchor, so the AST parses are
    #: parsing a module rather than a concatenation of them.
    @classmethod
    def setUpClass(cls):
        cls.src = ui_source.unit_containing('hcol1.subheader("Trade Calculator")')

    def test_app_calls_the_producer(self):
        self.assertIn("trade_pricing.price_side(text, merger)", self.src)
        self.assertIn("trade_pricing.side_total(", self.src)
        self.assertIn("trade_pricing.balance(", self.src)
        self.assertIn("trade_pricing.verdict(", self.src)

    def test_app_no_longer_owns_the_ladder(self):
        """Asked of the syntax tree: the lifted decisions must not survive as a second copy."""
        import ast
        tree = ast.parse(self.src)
        names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
        names |= {n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
        self.assertNotIn("_CONSIDERATION_RE", names,
                         "app.py still decides what a consideration is")
        self.assertNotIn("_tvc_players", names,
                         "app.py still decides which chart rows the matcher may see")

    def test_the_bands_are_not_spelled_twice(self):
        """The four bounds are `trade_pricing`'s. A literal 5/10/20 ladder back in the render
        path is the drift `#126` exists to stop."""
        import ast
        tree = ast.parse(self.src)
        bounds = []
        for node in ast.walk(tree):
            if not isinstance(node, ast.Compare) or not isinstance(node.left, ast.Name):
                continue
            if node.left.id != "delta_pct":
                continue
            # `is None` is not a band. The thing this guards is a NUMERIC bound coming back
            # into the render path -- the first version failed on `delta_pct is None`, which
            # is a presence check and the exact opposite of a magnitude.
            bounds += [c.value for c in node.comparators
                       if isinstance(c, ast.Constant) and isinstance(c.value, (int, float))]
        self.assertEqual([], bounds,
                         f"app.py compares delta_pct against {bounds} again; the bands are "
                         f"trade_pricing.BANDS")


if __name__ == "__main__":
    unittest.main()
