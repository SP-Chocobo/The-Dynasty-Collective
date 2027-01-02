#!/usr/bin/env python3
"""`#498`: what a trade does to your roster -- the Trade Calculator's second read.

THE DEFECT THIS MODULE WAS EXTRACTED TO STOP is one line of `app.py`, recorded in place before
it was fixed: `_DEPTH_RANK.get(label, 2)` turned `depth_label`'s documented "cannot be measured"
into a measured, mid-league "Average" and fed the difference straight into the score -- while
the detail line two statements below rendered the same quantity honestly as "unknown". One
screen, one quantity, two answers. Half these tests exist for that single `.get` default.
"""
import ast
import pathlib
import unittest

import depth_ratings
import trade_fit as tf
import trade_pricing as tp

ROOT = pathlib.Path(__file__).resolve().parent


def cell(count, value=None, valued=0):
    return {"count": count, "value": value, "valued_count": valued}


def row(position=None, value=None, **kw):
    base = {"label": "x", "value": value, "position": position, "source": None,
            "external": [], "composite": None, "consideration": False, "ambiguous": False}
    return {**base, **kw}


#: A league where one position is rateable and another is not, built the way the real one is:
#: `depth_rating` returns None when NO team has a cell at a position, so "DL" is unrateable
#: here because nobody rosters one -- not because a flag was set.
LEAGUE = {
    "mine": {"WR": cell(3, 30.0, 3), "TE": cell(1, 5.0, 1)},
    "them": {"WR": cell(3, 30.0, 3), "TE": cell(3, 40.0, 3)},
    "other": {"WR": cell(3, 30.0, 3), "TE": cell(3, 40.0, 3)},
}


class TheRankOrderIsTheProducersOwnStrings(unittest.TestCase):
    def test_every_label_depth_ratings_can_return_has_a_rank(self):
        """A hand-copied spelling would fall out of the lookup and land in the absent branch,
        which is the defect this module exists to make impossible to do silently."""
        for label in (depth_ratings.STRONG, depth_ratings.AVERAGE, depth_ratings.WEAK,
                      depth_ratings.NO_PLAYERS_LABEL):
            with self.subTest(label=label):
                self.assertIn(label, tf.DEPTH_RANK)

    def test_the_map_holds_nothing_else(self):
        self.assertEqual(4, len(tf.DEPTH_RANK))

    def test_the_order_is_the_one_a_reader_would_expect(self):
        self.assertLess(tf.DEPTH_RANK[depth_ratings.NO_PLAYERS_LABEL],
                        tf.DEPTH_RANK[depth_ratings.WEAK])
        self.assertLess(tf.DEPTH_RANK[depth_ratings.WEAK],
                        tf.DEPTH_RANK[depth_ratings.AVERAGE])
        self.assertLess(tf.DEPTH_RANK[depth_ratings.AVERAGE],
                        tf.DEPTH_RANK[depth_ratings.STRONG])

    def test_no_label_is_respelled_as_a_literal(self):
        """Asked of the syntax tree, not of the text: a comment quoting a label is prose, and
        grepping for the string would be defeated by this module's own docstring -- the quote
        trap this register has recorded six times."""
        tree = ast.parse((ROOT / "trade_fit.py").read_text())
        literals = {n.value for n in ast.walk(tree)
                    if isinstance(n, ast.Constant) and isinstance(n.value, str)}
        for label in tf.DEPTH_RANK:
            with self.subTest(label=label):
                self.assertNotIn(label, literals,
                                 f"{label!r} is spelled here as well as in depth_ratings")


class APositionIsDerivedFromThePricedRows(unittest.TestCase):
    def test_only_rows_with_a_position_count(self):
        self.assertEqual(["RB", "WR"],
                         tf.touched_positions([row("WR", 10.0), row(None, None)],
                                              [row("RB", 5.0)]))

    def test_a_pick_or_a_consideration_touches_no_position(self):
        self.assertEqual([], tf.touched_positions(
            [row(None, 29.0), row(None, None, consideration=True)], []))

    def test_a_position_on_both_sides_is_named_once(self):
        self.assertEqual(["WR"], tf.touched_positions([row("WR", 1.0)], [row("WR", 2.0)]))

    def test_THE_INVARIANT_THE_SUMS_REST_ON(self):
        """A ROW WITH A POSITION IS A PRICED ROW. Every `price_line` branch that sets
        `position` also sets `value`, which is why `after_cell` can sum values over the rows at
        a position without filtering for price. Pinned against the producer rather than
        assumed, because the day it stops being true the sums go quietly wrong."""
        tree = ast.parse((ROOT / "trade_pricing.py").read_text())
        fn = next(n for n in ast.walk(tree)
                  if isinstance(n, ast.FunctionDef) and n.name == "price_line")
        for node in ast.walk(fn):
            if not isinstance(node, ast.Return) or not isinstance(node.value, ast.Dict):
                continue
            keys = {k.value for k in node.value.keys if isinstance(k, ast.Constant)}
            with self.subTest(line=node.lineno):
                if "position" in keys:
                    self.assertIn("value", keys,
                                  "a return sets a position without a value; the fit's sums "
                                  "would silently include an unpriced row")


class TheHypotheticalRoom(unittest.TestCase):
    def test_count_moves_by_what_changed_hands(self):
        after = tf.after_cell(cell(3, 30.0, 3), "WR", [row("WR", 10.0)], [row("WR", 4.0)] * 2)
        self.assertEqual(4, after["count"])

    def test_value_moves_with_it(self):
        after = tf.after_cell(cell(3, 30.0, 3), "WR", [row("WR", 10.0)], [row("WR", 4.0)])
        self.assertEqual(24.0, after["value"])

    def test_an_empty_room_is_no_players_NOT_no_price_data(self):
        """`before["value"]` is None when the team owns nobody here. Letting that short-circuit
        the after-value to None would report a room that just received a priced asset as
        unmeasurable."""
        after = tf.after_cell(cell(0, None, 0), "TE", [], [row("TE", 12.0)])
        self.assertEqual(12.0, after["value"])
        self.assertEqual(1, after["count"])

    def test_valued_count_is_the_SCOPE_of_value_and_not_the_headcount(self):
        """`#190`. A room of seven whose value covers one is a floor, not a total, and the two
        numbers describe different sets while sitting in one cell."""
        after = tf.after_cell(cell(7, 20.0, 1), "WR", [], [row("WR", 5.0)])
        self.assertEqual(8, after["count"])
        self.assertEqual(2, after["valued_count"])
        self.assertNotEqual(after["count"], after["valued_count"])

    def test_it_cannot_go_below_zero(self):
        after = tf.after_cell(cell(1, 5.0, 0), "WR", [row("WR", 5.0)], [])
        self.assertEqual(0, after["valued_count"])


class AnUnrateableRoomIsExcludedNeverDefaulted(unittest.TestCase):
    """THE ONE THE MODULE EXISTS FOR."""

    def test_a_position_no_team_rosters_is_unrateable(self):
        read = tf.position_read(LEAGUE, "mine", "DL", [], [row("DL", 3.0)])
        self.assertFalse(read["rateable"])
        self.assertIsNone(read["shift"])
        self.assertTrue(read["why"])

    def test_it_is_NOT_counted_as_average(self):
        """The default that broke it was `2`, which is Average's rank."""
        read = tf.position_read(LEAGUE, "mine", "DL", [], [row("DL", 3.0)])
        self.assertNotEqual(tf.DEPTH_RANK[depth_ratings.AVERAGE], read["shift"])
        self.assertIsNone(read["shift"])

    def test_it_contributes_nothing_to_the_score(self):
        out, why = tf.fit(LEAGUE, "mine", [], [row("DL", 3.0), row("TE", 30.0)])
        self.assertEqual("", why)
        self.assertEqual(["DL"], out["unrateable"])
        self.assertEqual(1, out["rated"])

    def test_every_touched_room_unrateable_is_NOT_a_neutral(self):
        """A neutral says "measured, and nothing moved". This says "nothing could be
        measured", and `overall_synthesis` reads the difference."""
        out, why = tf.fit(LEAGUE, "mine", [], [row("DL", 3.0)])
        self.assertEqual("", why)
        self.assertIsNone(out["verdict"])
        self.assertIs(out["why"], tf.WHY_NOTHING_MEASURABLE)
        self.assertIsNone(tf.overall_synthesis("favorable", out["verdict"]))

    def test_it_is_still_REPORTED(self):
        """Excluded from the arithmetic, named on the page. A silent exclusion is the same
        defect in a quieter costume (`#187`)."""
        out, _ = tf.fit(LEAGUE, "mine", [], [row("DL", 3.0), row("TE", 30.0)])
        self.assertIn("DL", [r["position"] for r in out["positions"]])


class TheVerdictIsTheSignAndNothingElse(unittest.TestCase):
    def test_a_room_gaining_a_rung_is_favorable(self):
        out, _ = tf.fit(LEAGUE, "mine", [], [row("TE", 30.0), row("TE", 30.0)])
        self.assertEqual(tf.FAVORABLE, out["verdict"])
        self.assertEqual(["TE"], out["improved"])

    def test_a_room_losing_one_is_unfavorable(self):
        out, _ = tf.fit(LEAGUE, "mine", [row("WR", 25.0)], [])
        self.assertEqual(tf.UNFAVORABLE, out["verdict"])
        self.assertEqual(["WR"], out["worsened"])

    def test_no_rung_moves_is_neutral_and_that_is_a_MEASUREMENT(self):
        out, _ = tf.fit(LEAGUE, "mine", [row("WR", 1.0)], [row("WR", 1.0)])
        self.assertEqual(tf.NEUTRAL, out["verdict"])
        self.assertEqual(1, out["rated"])

    def test_NO_MAGNITUDE_IS_INVENTED(self):
        """`#56`. A threshold for "meaningful" would be a number nobody has argued for, so the
        producer holds no numeric constant except the four ranks.

        AND THE SET CHECK ALONE IS NOT ENOUGH, which mutation showed rather than argued:
        `score > 1` reuses a number the rank map already contributes, so the set comes back
        unchanged and the guard sees nothing. The comparison itself is checked too -- the
        verdict is the SIGN of the score, so every bound it is tested against must be zero."""
        tree = ast.parse((ROOT / "trade_fit.py").read_text())
        nums = [n.value for n in ast.walk(tree)
                if isinstance(n, ast.Constant) and isinstance(n.value, (int, float))
                and not isinstance(n.value, bool)]
        self.assertEqual(sorted(set(nums)), [0, 1, 2, 3],
                         f"trade_fit holds numbers beyond the rank order: {sorted(set(nums))}")
        fn = next(n for n in ast.walk(tree)
                  if isinstance(n, ast.FunctionDef) and n.name == "fit")
        bounds = [c.value for node in ast.walk(fn)
                  if isinstance(node, ast.Compare) and isinstance(node.left, ast.Name)
                  and node.left.id in {"score", "shift"}
                  for c in node.comparators if isinstance(c, ast.Constant)]
        self.assertTrue(bounds, "nothing in `fit` compares the score at all")
        self.assertEqual({0}, set(bounds),
                         f"the verdict is tested against {sorted(set(bounds))}, not the sign")


class EveryRefusalSaysWHICH(unittest.TestCase):
    """`#187`, `#479`: four causes, four sentences. "Not computable" alone cannot tell a
    missing roster from a league with no peers."""

    def test_no_team(self):
        out, why = tf.fit(LEAGUE, None, [row("WR", 1.0)], [])
        self.assertIsNone(out)
        self.assertIs(why, tf.WHY_NO_TEAM)

    def test_no_chart(self):
        out, why = tf.fit({}, "mine", [row("WR", 1.0)], [])
        self.assertIsNone(out)
        self.assertIs(why, tf.WHY_NO_DEPTH_CHART)

    def test_no_positions(self):
        out, why = tf.fit(LEAGUE, "mine", [row(None, 29.0)], [])
        self.assertIsNone(out)
        self.assertIs(why, tf.WHY_NO_POSITIONS)

    def test_the_four_reasons_are_four_different_sentences(self):
        reasons = {tf.WHY_NO_TEAM, tf.WHY_NO_DEPTH_CHART, tf.WHY_NO_POSITIONS,
                   tf.WHY_NOTHING_MEASURABLE}
        self.assertEqual(4, len(reasons))


class ThePriceReadSpeaksTheSharedVocabulary(unittest.TestCase):
    def test_a_gap_toward_you_is_favorable(self):
        self.assertEqual(tf.FAVORABLE, tf.raw_verdict(tp.balance(100.0, 150.0)))

    def test_a_gap_away_is_unfavorable(self):
        self.assertEqual(tf.UNFAVORABLE, tf.raw_verdict(tp.balance(150.0, 100.0)))

    def test_an_even_band_is_Balanced(self):
        self.assertEqual(tf.BALANCED, tf.raw_verdict(tp.balance(100.0, 101.0)))

    def test_two_measured_zeros_are_Balanced_where_app_py_said_NOTHING(self):
        """`#496` recorded the gate this replaces: `if larger_total and _band` left the verdict
        line simply absent under three correct numbers."""
        self.assertEqual(tf.BALANCED, tf.raw_verdict(tp.balance(0.0, 0.0)))

    def test_no_balance_is_no_verdict(self):
        self.assertIsNone(tf.raw_verdict(tp.balance(None, 100.0)))

    def test_BALANCED_is_not_NEUTRAL(self):
        """Two words for two questions. A synthesis that could not tell them apart could not
        report a disagreement between them."""
        self.assertNotEqual(tf.BALANCED, tf.NEUTRAL)


class TheSynthesisDescribesAndNeverAverages(unittest.TestCase):
    def test_a_disagreement_is_reported_as_one(self):
        name, sentence = tf.synthesis(tf.FAVORABLE, tf.UNFAVORABLE)
        self.assertEqual(tf.DIVERGE, name)
        self.assertIn("different directions", sentence)

    def test_it_never_picks_a_winner(self):
        for a, b in ((tf.FAVORABLE, tf.UNFAVORABLE), (tf.UNFAVORABLE, tf.FAVORABLE)):
            with self.subTest(raw=a, fit=b):
                self.assertEqual(tf.DIVERGE, tf.synthesis(a, b)[0])

    def test_silence_on_either_side_is_silence(self):
        self.assertEqual((None, ""), tf.synthesis(None, tf.FAVORABLE))
        self.assertEqual((None, ""), tf.synthesis(tf.FAVORABLE, None))

    def test_the_sentences_carry_no_glyph(self):
        """`#338`, `#400`: typography is the surface's. `overall_synthesis` adds `app.py`'s one
        back for the one branch that had it."""
        pairs = [(a, b) for a in (tf.FAVORABLE, tf.UNFAVORABLE, tf.BALANCED, tf.NEUTRAL)
                 for b in (tf.FAVORABLE, tf.UNFAVORABLE, tf.BALANCED, tf.NEUTRAL)]
        for a, b in pairs:
            _name, sentence = tf.synthesis(a, b)
            with self.subTest(raw=a, fit=b):
                self.assertTrue(sentence.isascii() or "\u2014" in sentence,
                                f"a glyph reached the producer's sentence: {sentence!r}")
                self.assertNotIn(tf.DIVERGE_GLYPH, sentence)

    def test_the_legacy_form_is_the_sentence_plus_that_one_glyph(self):
        for a in (None, tf.FAVORABLE, tf.UNFAVORABLE, tf.BALANCED, tf.NEUTRAL):
            for b in (None, tf.FAVORABLE, tf.UNFAVORABLE, tf.BALANCED, tf.NEUTRAL):
                name, sentence = tf.synthesis(a, b)
                legacy = tf.overall_synthesis(a, b)
                with self.subTest(raw=a, fit=b):
                    if name is None:
                        self.assertIsNone(legacy)
                    elif name == tf.DIVERGE:
                        self.assertEqual(f"{tf.DIVERGE_GLYPH} {sentence}", legacy)
                    else:
                        self.assertEqual(sentence, legacy)


class OverallSynthesisTests(unittest.TestCase):
    """MOVED FROM `test_trade_ledger_ui` AT `#498`, with the function it tests, and otherwise
    unchanged -- same nine cases, same assertions, calling `trade_fit` instead of
    `trade_ledger_ui`. Kept whole rather than rewritten, because a moved test that is also
    edited cannot tell you whether the move changed anything."""

    def test_both_directional_and_matching_reads_as_agreement(self):
        result = tf.overall_synthesis("favorable", "favorable")
        self.assertIn("agree", result)
        self.assertIn("favorable", result)

    def test_both_directional_and_opposite_reads_as_depends_on_objective(self):
        result = tf.overall_synthesis("favorable", "unfavorable")
        self.assertIn("Depends on your objective", result)

    def test_balanced_and_neutral_is_the_fully_even_case(self):
        result = tf.overall_synthesis("Balanced", "neutral")
        self.assertIn("essentially even", result)

    def test_directional_raw_with_neutral_fit_credits_raw_alone(self):
        result = tf.overall_synthesis("favorable", "neutral")
        self.assertIn("numbers alone", result)

    def test_balanced_raw_with_directional_fit_credits_fit_alone(self):
        result = tf.overall_synthesis("Balanced", "unfavorable")
        self.assertIn("roster construction alone", result)

    def test_missing_raw_verdict_returns_none(self):
        self.assertIsNone(tf.overall_synthesis(None, "favorable"))

    def test_missing_fit_verdict_returns_none(self):
        self.assertIsNone(tf.overall_synthesis("favorable", None))

    def test_both_missing_returns_none(self):
        self.assertIsNone(tf.overall_synthesis(None, None))

    def test_never_treats_either_verdict_as_the_master_read(self):
        # Symmetry check: swapping which side is "favorable" and which is "unfavorable"
        # produces the same disagreement framing either way, not a different message
        # depending on which argument position carries the stronger verdict.
        a = tf.overall_synthesis("favorable", "unfavorable")
        b = tf.overall_synthesis("unfavorable", "favorable")
        self.assertEqual(a, b)


if __name__ == "__main__":
    unittest.main()
