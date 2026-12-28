"""#203: a health adjustment to a price that was never produced.

`bpa` is NaN for a row the pricing layer could not value, so `universal_value` is NaN and
every consumer reads it as absent. `risk_adj` was the one term in that decomposition that went
on answering anyway -- measured on the production-shaped board, 102 of 1,510 unpriced rows
carried a confident -18.0. That is #166's shape (a quantity crossing a layer without the thing
that gives it meaning) failing toward the STRONGER claim: -18.0 reads as "measured and
penalised", not "unpriced".

SCOPE, and it is deliberately narrow. The owner ruled the MAGNITUDES stay -- the five priced
rows where risk_adj does real work keep -18.0, and no re-weighting is derived from a five-row
sample (#56). Only the absence is repaired.

The other decomposition terms are NOT touched, and each for its own stated reason: the tests at
the bottom pin those reasons so a later pass does not "tidy" them into the same treatment and
destroy a real measurement.
"""

from __future__ import annotations

import json
import math
import unittest
from pathlib import Path

import pandas as pd

import data_merger as dm
import draft_battery as db
import draft_room as dr
import run_draft_battery as rdb

CAPTURE = rdb.CAPTURE_PATH


#: D8. Something for a proportional penalty to be a proportion of. Not a measurement.
REFERENCE_PROJECTION = 200.0


class HealthPenaltyIsUnchangedTests(unittest.TestCase):
    """The ruling was: magnitudes stay, so pin them and the absence repair cannot drift into one.

    RESTATED AT D8, WHICH CHANGED THEM ON PURPOSE. The class keeps its job -- an *undecided* drift
    must fail here -- but it can no longer do that job by pinning points, because the unit is gone:
    the health discount is a share of the player's own projection, derived from the games each
    designation is taken to cost. So the pin moved down one level, to the derivation, where there is
    no literal left for anyone to quietly edit."""

    def test_the_table_still_holds_the_measured_magnitudes(self):
        # PER DESIGNATION, NOT BY DICT EQUALITY -- the third pin of this shape in the tree, and the
        # last. All three compared the table to a three-entry literal while guarding MAGNITUDES, so
        # all three failed when MANDATE 4 added "PUP" with IR's number (derived from their shared
        # four-game rule floor, not chosen). An equality on a growing table owns every future
        # addition to it and cannot tell a resize from a new member.
        import player_universe as pu
        for designation, games in (("IR", 4), ("PUP", 4), ("Out", 1), ("Doubtful", 0.5)):
            self.assertAlmostEqual(
                dr.HEALTH_DISCOUNT_RATE[designation], -(games / pu.SEASON_GAMES), places=9,
                msg=f"{designation} no longer costs the {games} games it is priced at")

    def test_a_priced_IR_row_with_no_games_reported_still_takes_the_full_penalty(self):
        # availability_basis None = the #191 haircut could not reach him (Sleeper reports no
        # games-played figure), so this penalty is the only thing standing in for it. "Full" now
        # means the whole four-game share of HIS OWN projection, which is the point of D8: the old
        # flat -18.0 was 10.4% of a 173-point player and 4.5% of a 400-point one.
        import player_universe as pu
        self.assertAlmostEqual(dr.health_penalty("IR", None, REFERENCE_PROJECTION),
                               -(4 / pu.SEASON_GAMES) * REFERENCE_PROJECTION, places=6)

    def test_the_penalty_scales_with_the_player_rather_than_charging_everyone_the_same(self):
        """D8's defect, stated as the property that replaces it. Two players, one designation: the
        more valuable man loses more points and the SAME SHARE of himself."""
        small = dr.health_penalty("IR", None, 100.0)
        large = dr.health_penalty("IR", None, 400.0)
        self.assertLess(large, small, "the more valuable player is not charged more points")
        self.assertAlmostEqual(small / 100.0, large / 400.0, places=9,
                               msg="the same designation charges two players different shares")

    def test_a_player_projected_to_score_nothing_is_charged_nothing(self):
        """Measured on the real capture: the flat table charged two IR players with 0.0 projected
        points a full -18.0 each -- an infinite proportional penalty on a man projected to score
        nothing. It changed no ordering, and it is the unit mismatch at its starkest."""
        self.assertEqual(dr.health_penalty("IR", None, 0.0), 0.0)

    def test_an_absent_projection_is_absent_and_not_a_free_pass(self):
        """`#187` at the one place D8 could have reopened the PUP hole -- RESTATED at the v4 blind
        pass, which showed the original reading of it was wrong.

        This asserted NaN, on the reasoning that 0.0 would read as "measured, this designation
        costs nothing". Two lenses found what that cost: a row priced on the TRADE-VALUE branch has
        a real `bpa` and no projection, so it reached here, took the NaN, and left the board with
        its price DELETED and no `absence_kind` beside the blank. Charging NaN did not express
        "unknown"; it discarded a price the engine had computed.

        The distinction the original missed: `#187` forbids reporting an ABSENT MEASUREMENT as a
        measured zero. There is no absent measurement here. The discount is a SHARE OF A
        PROJECTION, and where no projection exists the share of it this designation costs is
        genuinely nothing -- the row's price came from trade value, which this rate was never a
        proportion of. So 0.0 is the measured answer, and the PUP hole this class guards stays shut
        by the two assertions below it rather than by deleting a price."""
        self.assertEqual(dr.health_penalty("IR", None, None), 0.0)
        self.assertEqual(dr.health_penalty("IR", None, float("nan")), 0.0)
        #: The hole itself, still shut: a designation with a projection is still charged for it.
        self.assertLess(dr.health_penalty("IR", None, 100.0), 0.0)
        self.assertLess(dr.health_penalty("PUP", None, 100.0), 0.0)

    def test_the_haircut_still_suppresses_the_penalty_where_it_DID_fire(self):
        import player_universe as pu
        self.assertEqual(dr.health_penalty("IR", pu.RULE_FLOOR, REFERENCE_PROJECTION), 0.0)


@unittest.skipUnless(CAPTURE.exists(), "needs the real capture")
class RiskAdjAbsenceOnTheRealBoardTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        with open(CAPTURE, encoding="utf-8") as handle:
            cap = json.load(handle)
        shape = cap["league_shape"]
        cls.league = {"roster_positions": shape["roster_positions"],
                      "scoring_settings": shape["scoring_settings"],
                      "total_rosters": shape["total_rosters"], "settings": {"type": 2}}
        merger = dm.DataMerger()
        merger.set_league_format(db.league_format_hint(cls.league))
        players_db, _ = rdb.build_players_db_from_capture()
        cls.board = dr.compute_draft_board(
            merger, players_db, [], my_roster_id="1", league=cls.league, mode="balanced",
            sleeper_projections=rdb.season_projections_from_capture(),
            sleeper_basis=dr.SLEEPER_BASIS_SEASON_SUM)
        cls.unpriced = [r for r in cls.board if r.get("universal_value") is None]
        cls.priced = [r for r in cls.board if r.get("universal_value") is not None]

    def test_the_population_is_not_vacuous(self):
        # A rate over an empty set is not a rate. Both halves have to exist for the rest of
        # this class to mean anything.
        self.assertGreater(len(self.unpriced), 100, "no unpriced rows -- tests below are vacuous")
        self.assertGreater(len(self.priced), 100, "no priced rows -- tests below are vacuous")

    def test_no_unpriced_row_carries_a_risk_adjustment(self):
        offenders = [(r["name"], r["injury_status"], r["risk_adj"])
                     for r in self.unpriced if r.get("risk_adj") is not None]
        self.assertEqual(offenders[:5], [],
                         f"{len(offenders)} unpriced rows explain a price that does not exist")

    def test_absence_is_None_and_never_a_float_nan(self):
        # NaN would satisfy the test above only if it were normalised; this is the guard that
        # the normalisation list actually carries risk_adj.
        floats = [r["name"] for r in self.unpriced
                  if isinstance(r.get("risk_adj"), float) and math.isnan(r["risk_adj"])]
        self.assertEqual(floats[:5], [])

    def test_every_priced_row_still_states_a_risk_adjustment(self):
        # The repair must not turn a measured 0.0 into an absence. A healthy priced player has
        # a MEASURED zero adjustment, which is information.
        missing = [r["name"] for r in self.priced if r.get("risk_adj") is None]
        self.assertEqual(missing[:5], [])

    def test_every_designated_priced_row_explains_its_own_risk_number(self):
        """`#466`: THIS ASSERTED `any(risk_adj != 0.0)` AND THAT POPULATION IS EMPTY ON THE
        REFRESHED BASELINE -- not because a repair went too far, but because no priced row
        currently carries BOTH a chargeable designation AND a non-zero projection. Measured on
        the real board, 143 priced rows carry a designation:

            99  immaterial_designation   Questionable, for which HEALTH_DISCOUNT_RATE holds
                                         no rate at all (see the note below -- owner question)
            34  already_in_projection    the rule floor already cut the games (`#191`)
             3  charged                  IR, and their projection is a MEASURED 0.0, so
                                         -0.235 x 0.0 = -0.0. Correct arithmetic.
             6  (no availability basis) + 4 unrecognised_designation

        So "some row has a non-zero penalty" is a claim about the DATA, and it stopped being
        true without anything breaking. What this test is for -- that a zero is never silent --
        is asserted directly instead, over all 143 rows rather than over whichever subset
        happens to be non-zero this month. That is a STRONGER claim: `#166` is the whole reason
        `risk_basis` exists beside the number, and a basis that disagreed with its number would
        now fail here where the old form could not see it.

        A CORRECTION TRAVELS WITH THIS. While diagnosing it I read `_points` off the OUTPUT row
        and got None, and concluded that `health_penalty`'s documented "no projection silently
        receives 0.0" hole was open. `_points` is not a key on the output row -- `projected_points`
        is, and it is a measured 0.0. The engine was right and the instrument was wrong, which is
        `engine-measurement`'s own warning: not a crash, a plausible number about something else.
        """
        designated = [r for r in self.priced if r.get("injury_status")]
        self.assertGreater(len(designated), 20,
                           "no priced row carries a designation at all -- this test and the "
                           "ones below it have no subject")
        bases = {dr.HEALTH_BASIS_CHARGED, dr.HEALTH_BASIS_IN_PROJECTION,
                 dr.HEALTH_BASIS_NO_PROJECTION, dr.HEALTH_BASIS_UNPRICED}
        for row in designated:
            with self.subTest(player=row["name"]):
                self.assertIn(row.get("risk_basis"), bases,
                              f"{row['name']} carries {row.get('injury_status')!r} and a "
                              f"risk_adj of {row.get('risk_adj')} with no basis naming why")
                # A NON-ZERO penalty may only ever be a charge, and only downwards.
                if row["risk_adj"] != 0.0:
                    self.assertEqual(row.get("risk_basis"), dr.HEALTH_BASIS_CHARGED,
                                     f"{row['name']} was charged {row['risk_adj']} under the "
                                     f"basis {row.get('risk_basis')!r}, which says it was not")
                    self.assertLess(row["risk_adj"], 0.0, row["name"])
                # ...and a ZERO must never claim it charged something it did not.
                elif row.get("risk_basis") == dr.HEALTH_BASIS_CHARGED:
                    self.assertEqual(
                        row.get("projected_points"), 0.0,
                        f"{row['name']}'s basis says charged and risk_adj is "
                        f"{row['risk_adj']}, but his projection is "
                        f"{row.get('projected_points')!r} -- a proportional charge on a "
                        f"non-zero projection cannot come out at zero")

    def test_universal_value_and_risk_adj_are_absent_together_or_present_together(self):
        # The pair contract, stated as one invariant over the whole board rather than two
        # separate counts.
        for row in self.board:
            self.assertEqual(row.get("universal_value") is None, row.get("risk_adj") is None,
                             f"{row['name']}: uv and risk_adj disagree about being measured")


@unittest.skipUnless(CAPTURE.exists(), "needs the real capture")
class WhatWasDeliberatelyNotChangedTests(RiskAdjAbsenceOnTheRealBoardTests):
    """Three terms that LOOK like the same defect and are not. Pinned so a later pass does not
    'fix' them into destroying a real measurement."""

    @staticmethod
    def _is_a_real_number(value) -> bool:
        """MUTATION SURVIVOR M3, recorded rather than smoothed over.

        These three tests were first written as `if r.get(field)`, and a mutation that replaced
        need_bonus with float("nan") on every unpriced row PASSED ALL 18. The reason is that
        `bool(float("nan"))` is True in Python: a NaN is truthy, so a truthiness check cannot
        distinguish "a number was emitted" from "the column was destroyed". That is the same
        conflation the absence contract exists to forbid, committed inside the instrument that
        is supposed to police it -- exactly the hazard the measurement discipline names.
        """
        return (isinstance(value, (int, float)) and not isinstance(value, bool)
                and not math.isnan(value))

    def test_need_bonus_survives_on_unpriced_rows_because_it_measures_the_ROSTER(self):
        # need_bonus answers "does THIS ROSTER have an unfilled slot at his position" -- true
        # or false regardless of whether anyone can price him. Nulling it would discard a
        # measurement that was genuinely taken. Whether an unpriced row should carry one at all
        # is a decision, not a defect, and it is not mine.
        carried = [r for r in self.unpriced
                   if self._is_a_real_number(r.get("need_bonus")) and r["need_bonus"] != 0.0]
        self.assertTrue(carried, "need_bonus was nulled on unpriced rows -- see #203's scope")

    def test_depth_basis_still_reports_vacant_because_that_IS_the_companion(self):
        # 'vacant' is depth_basis doing its job: it says the 0.0 beside it is "not measured
        # here", never "this position is safe". Removing it would remove the explanation, not
        # the overclaim.
        stated = [r for r in self.unpriced if isinstance(r.get("depth_basis"), str)]
        self.assertTrue(stated, "depth_basis was nulled -- the companion is the point")

    def test_time_horizon_adj_keeps_its_documented_zero(self):
        # "No multi-year dimension -> neither penalised nor rewarded" is a ruling with its own
        # docstring, not an unexamined default. Reopening it is a separate decision.
        zeros = [r for r in self.unpriced
                 if self._is_a_real_number(r.get("time_horizon_adj"))
                 and r["time_horizon_adj"] == 0.0]
        self.assertTrue(zeros)


if __name__ == "__main__":
    unittest.main()
