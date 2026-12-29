"""
Covers the hard invariants draft_room.py's own math must never violate (per its module
docstring), plus regression coverage for the real bugs caught building and auditing it: raw
trade_value used as a cross-positional anchor (silently buried elite IDP below replacement-
level offense), a missing-projection position collapsing every player to an identical score,
and eligibility_bonus being added into team_acquisition_value in the wrong units (see
EligibilityBonusWiringTests -- a real adversarial-audit finding, reproduced on real data
across two league formats, that the entire prior test corpus was structurally blind to
because every fixture here and elsewhere built single-position fantasy_positions). Uses the
real committed baseline, same as test_data_merger.py's CompositeScoreOnRealBaselineTests,
since these bugs only ever showed up against real data -- a small synthetic fixture didn't
have enough depth (or, for the third bug, enough real multi-position eligibility) to
reproduce any of them.
"""

import ast
import collections
import time
import unittest
from pathlib import Path

import pandas as pd

import data_merger as dm
import draft_room as dr
import draft_strategy as ds
import lineup_optimizer as lo
import pick_synthesis as ps
import player_universe as pu


def _priced(board):
    """The rows this board actually put a price on.

    Since the admission widening (#193), a player can reach the board on evidence that he is a
    real, currently relevant footballer -- a rookie, or a man on an NFL roster -- while nobody
    has yet published a number for him. Those rows carry universal_value None by contract and
    are ordered last; they are not a defect and must not be silently dropped from the board.

    But a test about ORDER, about a VALUE GAP, or about which row out-ranks which is a test
    about the priced field. An unpriced row has no position on that number line at all, so
    including it does not make such a test stricter -- it makes it crash on None, or compare
    against a value that was never produced. Every use of this helper is a test whose subject
    is the priced ordering; a test whose subject is admission or absence must NOT use it.
    """
    return [r for r in board if r.get("universal_value") is not None]


def _build_pool_players_db(positions=("QB", "RB", "WR", "TE", "DL", "LB", "DB")):
    """Every real baseline player, reconstructed into a Sleeper-shaped players_db the same
    way Draft Sharks itself abbreviates names (first-initial + full last name) -- see
    merge_player's docstring on why that's a fair stand-in rather than a test artifact."""
    merger = dm.DataMerger()
    proj = merger.projections
    players_db = {}
    pid = 0
    for pos in positions:
        sub = proj[proj["position"] == pos].sort_values("trade_value", ascending=False)
        for _, row in sub.iterrows():
            pid += 1
            parts = row["norm_name"].split()
            players_db[str(pid)] = {
                "first_name": parts[0].upper(), "last_name": " ".join(parts[1:]).title(),
                "position": pos, "fantasy_positions": [pos], "team": row.get("team"),
            }
    return merger, players_db


_SYNTH_DB = {
    f"{pos}{i}": {"position": pos, "fantasy_positions": [pos]}
    for pos in ("QB", "RB", "WR", "TE", "K", "DEF") for i in range(1, 600)
}


def _synthetic_picks(counts, num_teams=12):
    """Remaining demand is per-team now, so a fixture has to say WHICH roster took what, not
    only how many went league-wide. Round-robin is the realistic reading of "N of these have
    gone" and the one the old league-wide subtraction assumed without saying so."""
    out = []
    for position, n in counts.items():
        for i in range(int(n)):
            out.append({"player_id": f"{position}{i + 1}",
                        "roster_id": str(len(out) % num_teams + 1),
                        "round": len(out) // num_teams + 1, "pick_no": len(out) + 1})
    return out


LIGHT_IDP_LEAGUE = {
    "roster_positions": ["QB", "RB", "RB", "WR", "WR", "TE", "FLEX", "FLEX", "IDP_FLEX", "BN", "BN", "BN"],
    "total_rosters": 12, "settings": {"type": 2},
}


class StarterSlotCountsTests(unittest.TestCase):
    def test_flex_slots_split_across_their_eligible_positions(self):
        counts = dr.starter_slot_counts(["QB", "RB", "RB", "WR", "WR", "TE", "FLEX", "FLEX", "BN"])
        self.assertAlmostEqual(counts["RB"], 2 + 2 / 3)
        self.assertAlmostEqual(counts["WR"], 2 + 2 / 3)
        self.assertAlmostEqual(counts["TE"], 1 + 2 / 3)
        self.assertEqual(counts["QB"], 1.0)

    def test_superflex_inflates_qb_count_making_replacement_level_league_specific(self):
        # The exact real-world case a static per-position replacement constant can't handle:
        # SUPER_FLEX genuinely changes how many QBs a league needs, so replacement level has
        # to fall out of THIS league's own roster_positions, not a generic assumption.
        one_qb = dr.starter_slot_counts(["QB", "RB", "WR", "BN"])
        superflex = dr.starter_slot_counts(["QB", "RB", "WR", "SUPER_FLEX", "BN"])
        self.assertGreater(superflex["QB"], one_qb["QB"])

    def test_super_flex_slot_is_heavily_qb_weighted_not_split_evenly(self):
        # The real bug this constant fixes: splitting SUPER_FLEX evenly across QB/RB/WR/TE
        # (this module's original, generic flex-slot logic) badly understated real superflex
        # QB demand -- confirmed directly, the #1-projected QB by raw season points ranked
        # outside the top 30 overall on a real superflex board before this existed. A real
        # competitive superflex league fills that slot with a QB the vast majority of the
        # time, not a roughly-even split the way an ordinary RB/WR/TE FLEX slot behaves.
        counts = dr.starter_slot_counts(["QB", "SUPER_FLEX", "BN"])
        self.assertAlmostEqual(counts["QB"], 1.0 + dr.SUPER_FLEX_QB_SHARE)
        remaining_share = (1.0 - dr.SUPER_FLEX_QB_SHARE) / 3
        self.assertAlmostEqual(counts["RB"], remaining_share)
        self.assertAlmostEqual(counts["WR"], remaining_share)
        self.assertAlmostEqual(counts["TE"], remaining_share)

    def test_an_ordinary_flex_slot_still_splits_evenly_unlike_super_flex(self):
        # SUPER_FLEX is the one deliberate exception -- every other flex type must still
        # split evenly, since RB/WR/TE genuinely do compete roughly interchangeably for an
        # ordinary FLEX slot in real drafting behavior.
        counts = dr.starter_slot_counts(["RB", "WR", "TE", "FLEX", "BN"])
        self.assertAlmostEqual(counts["RB"], 1 + 1 / 3)
        self.assertAlmostEqual(counts["WR"], 1 + 1 / 3)
        self.assertAlmostEqual(counts["TE"], 1 + 1 / 3)


class ReplacementLevelMonotonicityTests(unittest.TestCase):
    """replacement_levels is the actual mechanism behind "a deep position gets a smaller
    scarcity bonus" -- the exact property the whole IDP-depth discussion needed proven, not
    just asserted. Pure, DataMerger-free synthetic DataFrames so each property is isolated
    from real-data noise: change exactly one thing, hold everything else constant."""

    def _pool(self, values: list[float], position: str = "RB") -> pd.DataFrame:
        return pd.DataFrame({"position": [position] * len(values), "value": values})

    def test_a_deeper_pool_of_good_players_raises_replacement_level(self):
        # Same replacement RANK (say, 24th), but the players sitting near that rank are
        # genuinely better in the deep pool -- so replacement level itself should rise.
        thin = self._pool([100 - i * 4 for i in range(30)])  # steep drop-off
        deep = self._pool([100 - i * 1 for i in range(30)])  # shallow drop-off, same length
        thin_level = dr.replacement_levels(thin, "value", ["RB"] * 2, num_teams=12)["RB"]
        deep_level = dr.replacement_levels(deep, "value", ["RB"] * 2, num_teams=12)["RB"]
        self.assertGreater(deep_level, thin_level)

    def test_a_stronger_replacement_level_shrinks_a_top_players_vor(self):
        # Same top-of-position value in both pools; only the depth behind them differs.
        # The top player's VOR (value - replacement) must be smaller against the deeper,
        # stronger replacement pool -- this is the actual "IDP is deep, so elite IDP's
        # scarcity premium should be smaller than an equally-thin offense position's" check.
        thin = self._pool([99] + [100 - i * 4 for i in range(1, 30)])
        deep = self._pool([99] + [100 - i * 1 for i in range(1, 30)])
        thin_level = dr.replacement_levels(thin, "value", ["RB"] * 2, num_teams=12)["RB"]
        deep_level = dr.replacement_levels(deep, "value", ["RB"] * 2, num_teams=12)["RB"]
        self.assertLess(99 - deep_level, 99 - thin_level)

    def test_more_starting_slots_at_a_position_raises_the_replacement_rank(self):
        # More usable slots at a position pushes the replacement rank deeper into the pool
        # (a worse player becomes "replacement"), which is what actually drives a heavier-IDP
        # league's real scarcity premium -- see test_draft_room's
        # test_heavier_idp_league_ranks_the_same_players_earlier for the full-pipeline version.
        pool = self._pool([100 - i for i in range(40)])
        light = dr.replacement_levels(pool, "value", ["RB"], num_teams=12)["RB"]
        heavy = dr.replacement_levels(pool, "value", ["RB"] * 3, num_teams=12)["RB"]
        self.assertLessEqual(heavy, light)


class ReplacementRanksTests(unittest.TestCase):
    """replacement_ranks (and its _remaining_demand_rank helper, shared with
    replacement_levels' own non-floor branch) is the real per-league depth signal
    pick_synthesis.narrow_candidates uses for position-view depth -- see
    pick_synthesis.POSITION_VIEW_DEPTH_CAP. Exercises the exact boundary cases the position-
    view-depth feature was designed against: remaining demand at, below, and well above the
    display cap, plus draft progression (demand shrinking as a position gets drafted out)."""

    def test_matches_replacement_levels_own_rank_via_the_value_at_that_rank(self):
        # Cross-check against the existing, separately-tested replacement_levels: the VALUE
        # it reports for a position must be the pool's value at exactly the rank
        # replacement_ranks reports for that same position (same formula, two return shapes).
        pool = pd.DataFrame({"position": ["RB"] * 30, "value": [100 - i for i in range(30)]})
        rank = dr.replacement_ranks(["RB"] * 2, num_teams=12)["RB"]
        level = dr.replacement_levels(pool, "value", ["RB"] * 2, num_teams=12)["RB"]
        expected_idx = min(rank - 1, len(pool) - 1)
        self.assertEqual(level, float(pool.sort_values("value", ascending=False).iloc[expected_idx]["value"]))

    def test_boundary_remaining_demand_at_and_below_the_display_cap(self):
        # 6 teams x one named RB slot = 6 remaining demand -- below POSITION_VIEW_DEPTH_CAP
        # (12); replacement_ranks itself is never capped (that's
        # pick_synthesis.position_view_depth's job) -- it always reports the real, uncapped
        # league demand.
        ranks = dr.replacement_ranks(["RB"], num_teams=6)
        self.assertEqual(ranks["RB"], 6)

    def test_boundary_remaining_demand_exactly_at_the_display_cap(self):
        ranks = dr.replacement_ranks(["RB"], num_teams=12)  # 12 teams x one RB slot = 12
        self.assertEqual(ranks["RB"], 12)

    def test_boundary_remaining_demand_well_above_the_display_cap(self):
        # A real superflex/2WR league shape: WR gets ~2.7 slot share/team -> ~33 at 12 teams,
        # well past where any display cap would bind -- replacement_ranks itself still reports
        # the true, uncapped number.
        roster_positions = ["QB", "RB", "RB", "WR", "WR", "TE", "FLEX", "FLEX", "SUPER_FLEX"]
        ranks = dr.replacement_ranks(roster_positions, num_teams=12)
        self.assertGreater(ranks["WR"], 30)

    def test_remaining_demand_shrinks_as_the_position_gets_drafted(self):
        # Draft progression: the same league's WR rank must fall as WRs actually get drafted,
        # and once every team's WR slots are full it reports ABSENCE -- not the old floor of
        # 1, which said "one slot still needs filling" about a position where none does.
        roster_positions = ["QB", "RB", "RB", "WR", "WR", "TE", "FLEX", "FLEX"]
        none_drafted = dr.replacement_ranks(roster_positions, num_teams=12)["WR"]
        some = dr.replacement_ranks(
            roster_positions, num_teams=12, picks=_synthetic_picks({"WR": 10}), players_db=_SYNTH_DB)["WR"]
        exhausted = dr.replacement_ranks(
            roster_positions, num_teams=12, picks=_synthetic_picks({"WR": 500}), players_db=_SYNTH_DB)["WR"]
        self.assertLess(some, none_drafted)
        self.assertIsNone(exhausted)

    def test_a_position_this_league_cannot_start_has_no_rank_rather_than_one(self):
        # Zero starting slots is zero starter demand. Reporting rank 1 there claimed a
        # replacement player exists for a position the league never starts -- the same
        # 0-becomes-1 conflation, arriving from the roster settings instead of the draft.
        ranks = dr.replacement_ranks(["QB", "RB", "WR", "TE"], num_teams=12)
        self.assertIsNone(ranks["DL"])


class DraftedCountsByPositionPublicWrapperTests(unittest.TestCase):
    def test_matches_the_internal_helper_exactly(self):
        picks = [{"player_id": "1", "roster_id": "1"}, {"player_id": "2", "roster_id": "2"}]
        players_db = {
            "1": {"position": "WR", "fantasy_positions": ["WR"]},
            "2": {"position": "RB", "fantasy_positions": ["RB"]},
        }
        self.assertEqual(
            dr.drafted_counts_by_position(picks, players_db),
            dr._drafted_counts_by_position(picks, players_db),
        )

    def test_its_docstring_no_longer_claims_a_caller_that_does_not_exist(self):
        """The docstring used to justify this wrapper by naming pick_synthesis.narrow_candidates
        as its caller, "via replacement_ranks". That path does not exist -- replacement_ranks
        reaches the same counts through remaining_starter_demand. This pins the corrected claim:
        no production module outside draft_room references the wrapper. It fails the day someone
        wires it, which is the day the docstring has to be updated again."""
        import os, re
        here = os.path.dirname(os.path.abspath(__file__))
        production = [
            f for f in sorted(os.listdir(here))
            if f.endswith(".py") and not f.startswith(("test_", "run_", "compare_", "bot_"))
            and f != "draft_room.py"
        ]
        self.assertGreater(len(production), 10,
                           "the scan found almost no production modules -- it would pass "
                           "vacuously, so the guard fails instead")
        pattern = re.compile(r"\bdrafted_counts_by_position\b")
        offenders = []
        for name in production:
            with open(os.path.join(here, name), encoding="utf-8", errors="replace") as handle:
                if pattern.search(handle.read()):
                    offenders.append(name)
        self.assertEqual(offenders, [],
                         "drafted_counts_by_position now has a production consumer; its "
                         "docstring says it has none and must be corrected")


class CliffAnchoredQBReplacementTests(unittest.TestCase):
    """The startable-floor replacement model for superflex QB (see qb_startable_floor and
    replacement_levels' startable_floors) -- chosen over the reverted flat bench-demand
    constant specifically for its stability, so stability is what gets tested: on a cliff-
    shaped pool the boundary must be invariant to threshold wiggle, the dynamics must
    collapse correctly as the startable tier drains, and everything without a floor must be
    bit-identical to the demand model."""

    # A synthetic curve with the real baseline's structure: a flat startable tier, a sharp
    # cliff, then scrubs -- 24 QBs from 340 down to 248 (4/rank), then 200, 130, 60, 30.
    CLIFF_CURVE = [340 - i * 4 for i in range(24)] + [200.0, 130.0, 60.0, 30.0]

    def _pool(self, values):
        return pd.DataFrame({"position": ["QB"] * len(values), "value": values})

    def test_floor_based_rank_counts_remaining_startables_not_demand(self):
        pool = self._pool(self.CLIFF_CURVE)
        # floor at 150: 25 QBs at/above it (24 flat-tier + the 200) -- replacement is the
        # 25th, the last startable, NOT the demand model's 12 x slot-share rank.
        level = dr.replacement_levels(
            pool, "value", ["QB", "SUPER_FLEX"], num_teams=12, startable_floors={"QB": 150.0},
        )["QB"]
        self.assertEqual(level, 200.0)

    def test_boundary_is_invariant_across_the_cliffs_whole_threshold_band(self):
        # The entire point of anchoring to the cliff: any threshold inside the gap between
        # the last startable (200) and the first backup (130) identifies the same boundary.
        pool = self._pool(self.CLIFF_CURVE)
        levels = {
            dr.replacement_levels(pool, "value", ["QB", "SUPER_FLEX"], num_teams=12,
                                  startable_floors={"QB": t})["QB"]
            for t in (135.0, 150.0, 165.0, 180.0, 195.0)
        }
        self.assertEqual(levels, {200.0})

    def test_replacement_rises_as_startables_drain_and_collapses_at_exhaustion(self):
        # Dynamic behavior for free: drafted startables leave the pool, the above-floor
        # count shrinks, replacement rises toward the top -- and once nothing above the
        # floor remains there is no startable replacement to report at all, the same domain
        # boundary the remaining-demand branch declines on.
        floor = {"QB": 150.0}
        drained = self._pool(self.CLIFF_CURVE[20:])   # 4 startables + 200 remain above floor
        level_drained = dr.replacement_levels(drained, "value", ["QB", "SUPER_FLEX"],
                                              num_teams=12, startable_floors=floor)["QB"]
        self.assertEqual(level_drained, 200.0)  # still the last one above the floor
        exhausted = self._pool([130.0, 60.0, 30.0])   # nothing startable left at all
        level_exhausted = dr.replacement_levels(exhausted, "value", ["QB", "SUPER_FLEX"],
                                                num_teams=12, startable_floors=floor)
        # No startable player left is not "the best leftover is the replacement". This was the
        # second, independent copy of the >= 1 clamp; it now declines like the demand branch.
        self.assertNotIn("QB", level_exhausted)

    def test_positions_without_a_floor_are_identical_to_the_demand_model(self):
        pool = pd.DataFrame({
            "position": ["QB"] * 28 + ["RB"] * 30,
            "value": self.CLIFF_CURVE + [300 - i * 5 for i in range(30)],
        })
        roster = ["QB", "RB", "RB", "SUPER_FLEX"]
        with_floors = dr.replacement_levels(pool, "value", roster, num_teams=12,
                                            startable_floors={"QB": 150.0})
        without = dr.replacement_levels(pool, "value", roster, num_teams=12)
        self.assertEqual(with_floors["RB"], without["RB"])
        self.assertNotEqual(with_floors["QB"], without["QB"])

    def test_the_floor_makes_SUPER_FLEX_QB_SHARE_inert_at_QB_and_live_only_elsewhere(self):
        """CHARACTERIZATION OF A DEFECT (#184), not an endorsement of it.

        Two constants answer the same question -- "what is the QB replacement level in a
        superflex league?" -- and they do not compose: SUPER_FLEX_QB_SHARE sets QB starter
        demand, the startable floor overrides that answer unconditionally, so raising the
        share cannot make a QB more valuable. Its ONLY surviving effect is to take demand
        AWAY from RB/WR/TE, which raises their replacement level and makes them cheaper.
        Every superflex league takes this path -- compute_draft_board passes a QB floor
        whenever SUPER_FLEX is in roster_positions -- so the share is half-dead in the only
        format that reads it.

        Measured consequence on real data (12T_ppr_SF, empty board, anchor cache cleared
        between arms): moving the share 0.85 -> 1.00 moved QB bpa on 0 of 39 rows, and moved
        RB/TE/WR bpa on 225 of 225, all downward. That one-sidedness is why #178's derived
        1.000 was reverted at the pre-registered gate despite the derivation being sound.

        THIS TEST IS EXPECTED TO FAIL when the two are made to compose. That failure is the
        point: it is the tripwire that sends whoever fixes it to #184 rather than letting
        them rediscover the collision. Do not "repair" it by loosening the assertions.
        """
        pool = pd.DataFrame({
            "position": ["QB"] * 28 + ["RB"] * 30,
            "value": self.CLIFF_CURVE + [300 - i * 5 for i in range(30)],
        })
        roster = ["QB", "RB", "RB", "SUPER_FLEX"]

        def levels(share, floors):
            original = dr.SUPER_FLEX_QB_SHARE
            dr.SUPER_FLEX_QB_SHARE = share
            try:
                return dr.replacement_levels(pool, "value", roster, num_teams=12,
                                             startable_floors=floors)
            finally:
                dr.SUPER_FLEX_QB_SHARE = original

        floors = {"QB": 150.0}
        low, high = levels(0.85, floors), levels(1.0, floors)
        self.assertEqual(
            low["QB"], high["QB"],
            "#184: the floor no longer overrides QB demand. If that is deliberate, this "
            "constant is now live at QB and the reverted #178 derivation (share = 1.000) "
            "should be re-run against the behavioural gate before this test is changed.")

        # The other half of the same defect: the share is not inert, it is inert ONLY at QB.
        self.assertNotEqual(
            low["RB"], high["RB"],
            "#184: the share stopped reaching RB. It is supposed to be live on the "
            "flex-eligible complement -- that is the whole of its surviving effect.")
        self.assertGreater(
            high["RB"], low["RB"],
            "#184: raising QB's slot share must RAISE the RB replacement level (less RB "
            "demand => a shallower starter pool => a higher bar), which is what makes every "
            "RB cheaper without making any QB dearer.")

        # And without the floor the constant works as designed at QB, which is what makes
        # this a composition defect rather than a broken constant.
        self.assertNotEqual(levels(0.85, None)["QB"], levels(1.0, None)["QB"])

    #: THE PLATEAU THIS BAND ONCE SAT ON IS GONE, AND THAT IS A FINDING, NOT A BUG (`#465d`).
    #: One test here asserted that 0.45, 0.50, 0.55 and 0.60 all admit the SAME number of
    #: quarterbacks -- a stability basin -- and on the baseline that chose the constant they
    #: did. On the 2026-12-28 refresh they do not, and nothing about the code changed:
    #:
    #:      frac   floor    QBs clearing        QB24 = 183.00
    #:      0.45  119.25      29                QB25 = 180.00
    #:      0.50  132.50      28                QB26 = 168.00
    #:      0.55  145.75      27                QB27 = 153.00
    #:      0.60  159.00      26                QB28 = 139.00
    #:                                          QB29 = 121.00
    #:
    #: The right-hand column is the cause: the projection curve around the startable boundary
    #: is now a SMOOTH RAMP, so every 0.05 of the constant costs about one quarterback. The
    #: old curve had a cliff there, which is what made the constant insensitive.
    #:
    #: WHETHER 0.5 IS STILL THE RIGHT CONSTANT IS A DECISION, NOT A TEST (`#56`: a bound is
    #: not a threshold, and a magnitude nobody has argued for must not be invented to fit a
    #: sample). So the two halves of the old assertion are split: the ARITHMETIC invariant,
    #: which belongs to this code and is provable, is asserted below; the DATA property, which
    #: belonged to the vendor's curve, is recorded in POST_AUDIT_PLAN.md as an open question
    #: rather than pinned here. This is deliberately LESS than the old test caught, and the
    #: register entry says so.

    @staticmethod
    def _qb_projections(merger):
        proj = merger.projections
        return proj[(proj["position"] == "QB")
                    & proj["projection"].notna()]["projection"].astype(float)

    def test_the_floor_admits_fewer_quarterbacks_as_it_rises(self):
        # The arithmetic invariant, and the one a genuinely broken floor would violate: a
        # HIGHER bar can never admit MORE players. Monotone non-increasing across a wide band,
        # not the four points the old plateau happened to cover.
        merger = dm.DataMerger()
        qb = self._qb_projections(merger)
        if len(qb) < dr.QB_STARTABLE_ANCHOR_RANK:
            self.skipTest("baseline carries too few projected QBs to anchor")
        anchor = float(qb.nlargest(dr.QB_STARTABLE_ANCHOR_RANK).iloc[-1])
        counts = [(round(f / 100, 2), int((qb >= (f / 100) * anchor).sum()))
                  for f in range(20, 85, 5)]
        for (lo_f, lo_n), (hi_f, hi_n) in zip(counts, counts[1:]):
            self.assertGreaterEqual(
                lo_n, hi_n,
                f"raising the floor from {lo_f} to {hi_f} ADMITTED more quarterbacks "
                f"({lo_n} -> {hi_n}) -- the comparison is inverted somewhere: {counts}")

    def test_the_floor_is_not_degenerate_on_the_real_baseline(self):
        # The two outcomes that would void the mechanism outright rather than merely move it:
        # a floor every quarterback clears prices the whole position as startable, and one
        # none clears prices none. Both are checkable without choosing a magnitude.
        merger = dm.DataMerger()
        qb = self._qb_projections(merger)
        floor = dr.qb_startable_floor(merger)
        if floor is None:
            self.skipTest("no floor on this baseline")
        clearing = int((qb >= floor).sum())
        self.assertGreater(clearing, 0,
                           f"no quarterback clears the floor ({floor}), so none can be priced")
        self.assertLess(clearing, len(qb),
                        f"every one of {len(qb)} quarterbacks clears the floor ({floor}), so "
                        f"it separates nothing")

    def test_no_floor_when_baseline_has_too_few_qbs(self):
        class _FakeMerger:
            projections = pd.DataFrame({"position": ["QB"] * 5, "projection": [300.0] * 5})
        self.assertIsNone(dr.qb_startable_floor(_FakeMerger()))


class PoolScopeTests(unittest.TestCase):
    """pool_scope's rookie detection is real source data (KeepTradeCut's own export already
    flags current-class rookies -- see _rookie_lookup), not a maintained list, so these run
    against the real committed baseline rather than a synthetic fixture."""

    @classmethod
    def setUpClass(cls):
        cls.merger, cls.players_db = _build_pool_players_db(("RB", "WR", "QB", "TE"))

    def test_rookies_only_and_veterans_only_partition_the_all_scope_pool(self):
        usable = {"QB", "RB", "WR", "TE"}
        all_pool = dr.build_available_pool(self.merger, self.players_db, set(), usable, pool_scope="all")
        rookies = dr.build_available_pool(self.merger, self.players_db, set(), usable, pool_scope="rookies_only")
        vets = dr.build_available_pool(self.merger, self.players_db, set(), usable, pool_scope="veterans_only")
        self.assertGreater(len(rookies), 0, "expected real rookies in the baseline")
        self.assertEqual(len(rookies) + len(vets), len(all_pool))
        self.assertEqual(set(rookies["player_id"]) & set(vets["player_id"]), set())

    def test_rookies_only_pool_is_usable_by_compute_draft_board(self):
        board = dr.compute_draft_board(
            self.merger, self.players_db, [], my_roster_id="99", league=LIGHT_IDP_LEAGUE,
            mode="balanced", pool_scope="rookies_only",
        )
        self.assertGreater(len(board), 5, "expected a real rookie draft board")


class DemandPicksSplitTests(unittest.TestCase):
    """compute_draft_board's demand_picks parameter: real regression coverage for the rookie-
    draft-against-a-real-roster bug found this pass -- seeding `picks` with a real prior-
    season startup draft's full history (so need_bonus/eligibility_bonus see a team's actual
    roster) also fed that same history into replacement_levels' remaining-demand accounting,
    collapsing whichever position the EARLIER, separate draft phase happened to exhaust (WR/RB
    in a normal startup) while leaving a lightly-drafted position (QB in a 1QB league)
    artificially wide open. Confirmed directly against real baseline data: a backup-tier rookie
    QB outranked a legitimate rookie WR purely from this history-scope confusion.

    demand_picks lets a caller supply a SEPARATE, correctly-scoped pick history for
    replacement_levels/round detection, independent of `picks` (which still drives pool
    filtering and need_bonus/eligibility_bonus, unchanged)."""

    @classmethod
    def setUpClass(cls):
        cls.merger, cls.players_db = _build_pool_players_db(("QB", "RB", "WR"))
        cls.league = {
            "roster_positions": ["QB", "RB", "RB", "WR", "WR", "FLEX", "FLEX", "BN", "BN", "BN"],
            "total_rosters": 12, "settings": {"type": 2},
        }

    def _fresh_top_players(self, n=10):
        """The top N players by universal_value on a genuinely untouched board -- the ground
        truth every other board in this class gets compared against."""
        board = dr.compute_draft_board(
            self.merger, self.players_db, [], my_roster_id="99", league=self.league, mode="balanced",
        )
        return board[:n]

    def _lower_tier_history(self, exclude_ids: set) -> list[dict]:
        """A real, large prior-phase pick history built ENTIRELY from lower-tier real players
        (never touching `exclude_ids`, the top players this class actually measures) --
        heavily WR/RB, almost no QB, mirroring a real 1QB startup draft's own position mix, so
        the top-of-board players stay available and comparable across every board built here."""
        board = dr.compute_draft_board(
            self.merger, self.players_db, [], my_roster_id="99", league=self.league, mode="balanced",
        )
        lower_tier = [r for r in board if r["player_id"] not in exclude_ids][20:]
        picks = []
        pick_no = 1
        # WR AND RB TAKEN SEPARATELY, in counts that MAKE the premise rather than hoping the
        # board's own ordering happens to supply it. This used to slice the top 80 WR/RB rows in
        # board order, so which of the two positions the history exhausted was a property of how
        # the board happened to rank them -- and when the flex share stopped being an even split
        # (#216) the mix shifted and WR stopped being exhausted, failing a test whose SUBJECT
        # (demand_picks' scope) had not changed at all. 60 receivers round-robin over 12 rosters
        # is 5 each, past any team's WR starting demand; 20 running backs is at most 2 each,
        # inside it. The consuming test asserts both, so a future ordering change cannot quietly
        # take the premise away again.
        wr = [r for r in lower_tier if r["position"] == "WR"][:60]
        rb = [r for r in lower_tier if r["position"] == "RB"][:20]
        qb = [r for r in lower_tier if r["position"] == "QB"][:1]
        for row in wr + rb + qb:
            roster_id = str((pick_no - 1) % 12 + 1)
            picks.append({"pick_no": pick_no, "round": 1, "roster_id": roster_id, "player_id": row["player_id"]})
            pick_no += 1
        return picks

    def test_demand_picks_none_matches_omitting_the_parameter_entirely(self):
        with_none = dr.compute_draft_board(
            self.merger, self.players_db, [], my_roster_id="99", league=self.league, mode="balanced", demand_picks=None,
        )
        without_param = dr.compute_draft_board(
            self.merger, self.players_db, [], my_roster_id="99", league=self.league, mode="balanced",
        )
        self.assertEqual(with_none, without_param)

    def test_demand_picks_wiring_reaches_replacement_levels_with_the_right_scope(self):
        # bpa/universal_value are POOL-RELATIVE (_scale_vor_to_bpa scales against whichever
        # player holds the single largest _vor in the CURRENT pool) -- comparing a fixed
        # player's bpa across two scenarios is the wrong level to test the demand_picks wiring
        # at, since the reference itself can shift under an unrelated player even when that
        # player's own standing is unaffected (confirmed while writing this test: the #1
        # overall real player's bpa moved simply because a DIFFERENT player's _vor grew past
        # his once demand was correctly un-collapsed, not because his own value changed).
        # replacement_levels' own OUTPUT (the actual dict this bug lives in) is the direct,
        # unambiguous claim: a position whose real demand is already exceeded in `picks`
        # collapses to "replacement = the single best remaining player" (a HIGH value, per its
        # own docstring) when that history feeds drafted_counts directly (old behavior) --
        # demand_picks=[] must keep that position's replacement level at its normal, DEEPER
        # (lower-value) rank instead, since nothing has actually been drafted in the current
        # phase.
        fresh_top = self._fresh_top_players(n=10)
        top_ids = {r["player_id"] for r in fresh_top}
        history = self._lower_tier_history(exclude_ids=top_ids)
        self.assertGreater(len(history), 50, "fixture's own real pool too thin to build a real prior-phase history")
        qb_drafted = sum(1 for p in history if self.players_db[p["player_id"]]["position"] == "QB")
        wr_rb_drafted = sum(1 for p in history if self.players_db[p["player_id"]]["position"] in ("WR", "RB"))
        self.assertLessEqual(qb_drafted, 1, "fixture must leave QB demand essentially untouched")
        self.assertGreater(wr_rb_drafted, 60, "fixture must genuinely exceed real WR/RB league-wide demand")
        # THE PREMISE, asserted rather than assumed. Every roster must be past its WR starting
        # demand (so WR is DECLINED below) and short of its RB demand (so RB stays priced at a
        # shallower rank). Without this the test can fail for a reason that has nothing to do
        # with demand_picks -- which is exactly how it failed once.
        per_team = collections.Counter()
        for p in history:
            per_team[(p["roster_id"], self.players_db[p["player_id"]]["position"])] += 1
        rosters = {p["roster_id"] for p in history}
        wr_slots = dr.starter_slot_counts(self.league["roster_positions"])["WR"]
        rb_slots = dr.starter_slot_counts(self.league["roster_positions"])["RB"]
        for roster_id in rosters:
            self.assertGreaterEqual(per_team[(roster_id, "WR")], wr_slots,
                                    f"roster {roster_id} must be past its WR starting demand")
            self.assertLess(per_team[(roster_id, "RB")], rb_slots,
                            f"roster {roster_id} must still be short of its RB starting demand")

        pool = dr.build_available_pool(
            self.merger, self.players_db, set(), {"QB", "RB", "WR"},
        )
        proj_pool = pool[pool["projection"].notna()].copy()
        proj_pool["_points"] = proj_pool["projection"].astype(float)
        roster_positions = self.league["roster_positions"]
        num_teams = self.league["total_rosters"]

        unsplit_demand = dr.remaining_starter_demand(roster_positions, num_teams, history, self.players_db)
        levels_unsplit = dr.replacement_levels(proj_pool, "_points", roster_positions, num_teams, unsplit_demand)
        levels_split = dr.replacement_levels(proj_pool, "_points", roster_positions, num_teams)

        # Same bug, now visible in its honest form. Fed the prior phase's history, every team's
        # WR/RB starting slots read as already filled -- which is TRUE of those rosters -- so
        # the starter-demand model correctly declines to price WR/RB at all rather than
        # collapsing their replacement level up toward the best remaining player, which is what
        # the >= 1 clamp used to do. demand_picks=[] asks the same question of a fresh league
        # and gets a real, deeper, lower-value rank back.
        # WR is the position that history genuinely exhausts (67 of its 81 picks): every
        # team's WR slots read as filled, so WR is declined rather than priced off a collapsed
        # rank-1 anchor. RB is only lightly touched by the same history, so it stays priced --
        # at a shallower, higher-value rank, which is the honest consequence of some of its
        # demand having been met, not a collapse.
        self.assertNotIn("WR", levels_unsplit)
        self.assertIn("WR", levels_split)
        self.assertGreater(levels_unsplit["RB"], levels_split["RB"])
        # QB demand is essentially untouched by that history either way, so QB stays priced
        # and its level shouldn't swing much between the two.
        self.assertAlmostEqual(levels_unsplit["QB"], levels_split["QB"],
                               delta=max(levels_split["QB"] * 0.1, 5.0))

    def test_compute_draft_board_actually_passes_demand_picks_to_the_demand_model(self):
        # The direct wiring proof -- decoupled from _scale_vor_to_bpa's pool-relative scaling
        # entirely (see the test above for why that scaling makes per-player bpa the wrong
        # level to assert this at): spy on the demand call compute_draft_board makes
        # internally, and confirm it actually receives demand_picks (not `picks`) when given
        # one.
        #
        # RE-POINTED. This used to spy on _drafted_counts_by_position, and it passed -- but
        # commit 05a4abb had removed that census from every consumer, so the test was proving
        # that the right picks reached a computation whose result was then discarded. The
        # intent it protects is real and unchanged; remaining_starter_demand is where
        # demand_source is actually consumed now, so that is where the proof belongs. Asserted
        # over EVERY call rather than a single one, so an added second demand call site cannot
        # quietly slip `picks` through.
        import unittest.mock as mock

        my_picks = [{"pick_no": 1, "round": 1, "roster_id": "1", "player_id": "1"}]
        demand_picks = [{"pick_no": 1, "round": 1, "roster_id": "1", "player_id": "2"}]

        def picks_arguments(spy):
            # remaining_starter_demand(roster_positions, num_teams, picks, players_db)
            seen = [call.args[2] if len(call.args) > 2 else call.kwargs.get("picks")
                    for call in spy.call_args_list]
            self.assertTrue(seen, "compute_draft_board never consulted the demand model at all "
                                  "-- this test would pass vacuously, so it fails instead")
            return seen

        real_fn = dr.remaining_starter_demand
        with mock.patch.object(dr, "remaining_starter_demand", side_effect=real_fn) as spy:
            dr.compute_draft_board(
                self.merger, self.players_db, my_picks, my_roster_id="99", league=self.league,
                mode="balanced", demand_picks=demand_picks,
            )
        for seen in picks_arguments(spy):
            self.assertIs(seen, demand_picks,
                          "the demand model was fed `picks` when demand_picks was supplied")

        with mock.patch.object(dr, "remaining_starter_demand", side_effect=real_fn) as spy2:
            dr.compute_draft_board(
                self.merger, self.players_db, my_picks, my_roster_id="99", league=self.league, mode="balanced",
            )
        for seen in picks_arguments(spy2):
            self.assertIs(seen, my_picks,
                          "with no demand_picks, the demand model must see `picks` itself")

    def test_the_discarded_drafted_counts_census_stays_gone(self):
        """Commit 05a4abb removed the census from every consumer and left the producer in
        compute_draft_board. It was recomputed on every board build and read by nothing. This
        pins the removal, so a future edit cannot silently reintroduce a computed-and-discarded
        census under the same name."""
        import inspect, re
        source = inspect.getsource(dr.compute_draft_board)
        assignments = re.findall(r"^\s*(\w+)\s*=\s*_drafted_counts_by_position\(", source,
                                 flags=re.MULTILINE)
        self.assertEqual(assignments, [],
                         "compute_draft_board computes a drafted-counts census again; if it is "
                         "genuinely consumed now, update this test, and if it is not, remove it")

    def test_demand_picks_does_not_affect_need_bonus_or_pool_filtering(self):
        # need_bonus/eligibility_bonus and drafted_ids pool exclusion must still read the FULL
        # `picks` regardless of demand_picks -- only replacement_levels/round detection change.
        my_picks = [
            {"pick_no": 1, "round": 1, "roster_id": "99", "player_id": "1"},
            {"pick_no": 2, "round": 1, "roster_id": "99", "player_id": "2"},
        ]
        with_demand_split = dr.compute_draft_board(
            self.merger, self.players_db, my_picks, my_roster_id="99", league=self.league, mode="balanced",
            demand_picks=[],
        )
        without_split = dr.compute_draft_board(
            self.merger, self.players_db, my_picks, my_roster_id="99", league=self.league, mode="balanced",
        )
        # Same players excluded from the pool either way.
        self.assertEqual({r["player_id"] for r in with_demand_split}, {r["player_id"] for r in without_split})
        # need_bonus is identical for every remaining player -- demand_picks never touches it.
        need_a = {r["player_id"]: r["need_bonus"] for r in with_demand_split}
        need_b = {r["player_id"]: r["need_bonus"] for r in without_split}
        self.assertEqual(need_a, need_b)


class RookieDraftRosterContextTieredGateTests(unittest.TestCase):
    """Permanent regression battery for the behavioral contract validated in
    run_rookie_roster_context_experiment.py (real data, both directions confirmed): roster
    context may reorder comparable candidates; it must never manufacture superiority over a
    meaningful tier gap. Kept as a standing test, not a one-off script result, because this is
    exactly the kind of behavioral invariant that matters more than an isolated unit check --
    it's a contract about what the ENGINE BELIEVES, not just what one function returns.

    Runs against the real committed baseline (rookies_only pool, demand_picks=[] via the split
    fixed alongside this test -- see DemandPicksSplitTests), same convention as every other
    real-data test in this file. A real rookie class shifting between data refreshes could
    change WHICH specific player is the standout; every assertion below is written against
    whatever the real board's own top-2 gap currently is, never a hardcoded name."""

    @classmethod
    def setUpClass(cls):
        cls.merger, cls.players_db = _build_pool_players_db(("QB", "RB", "WR", "TE"))
        cls.league = {
            "roster_positions": ["QB", "RB", "RB", "WR", "WR", "TE", "FLEX", "FLEX", "BN", "BN", "BN", "BN"],
            "total_rosters": 12, "settings": {"type": 2},
        }
        cls.veteran_ids: dict[str, list[str]] = {}
        vet_board = dr.compute_draft_board(
            cls.merger, cls.players_db, [], my_roster_id="00", league=cls.league, mode="balanced",
            pool_scope="veterans_only",
        )
        for row in vet_board:
            cls.veteran_ids.setdefault(row["position"], []).append(row["player_id"])

    def _roster_history(self, roster_id: str, mix: dict) -> list[dict]:
        picks, pick_no = [], 1
        for pos, n in mix.items():
            for pid in self.veteran_ids.get(pos, [])[:n]:
                picks.append({"pick_no": pick_no, "round": 1, "roster_id": roster_id, "player_id": pid})
                pick_no += 1
        return picks

    def _rookie_board(self, history: list[dict]) -> list[dict]:
        board = dr.compute_draft_board(
            self.merger, self.players_db, history, my_roster_id="test", league=self.league, mode="balanced",
            pool_scope="rookies_only", demand_picks=[],
        )
        return sorted(_priced(board), key=lambda r: -r["final_score"])

    def _baseline_board(self) -> list[dict]:
        return sorted(
            _priced(dr.compute_draft_board(
                self.merger, self.players_db, [], my_roster_id="test", league=self.league, mode="balanced",
                pool_scope="rookies_only", demand_picks=[],
            )),
            key=lambda r: -r["universal_value"],
        )

    def _max_need_bonus_for(self, position: str) -> float:
        """The REAL, position-specific ceiling on need_bonus -- read directly off a real board
        rather than assumed from the flat NEED_BONUS_MAX constant, which only single-dedicated-
        slot positions with real flex share can ever fully reach (QB/TE in this league's own
        roster_positions cap well below it; only RB/WR's extra dedicated slot + flex share gets
        close). Every rookie in this fixture's players_db is single-position, so eligibility_
        bonus is always 0 -- need_bonus is the entire possible context swing here."""
        starved_mix = {"QB": 1, "RB": 1, "WR": 1, "TE": 1}
        starved_mix[position] = 0
        board = self._rookie_board(self._roster_history("test", starved_mix))
        candidates_at_pos = [r for r in board if r["position"] == position]
        self.assertTrue(candidates_at_pos, f"no real rookie at {position} to measure its own need_bonus ceiling")
        return max(r["need_bonus"] for r in candidates_at_pos)

    def test_a_real_standout_survives_maximal_roster_need_at_the_number_two_players_position(self):
        baseline = self._baseline_board()
        self.assertGreaterEqual(len(baseline), 2, "rookie pool too thin to exercise this fixture")
        leader, second = baseline[0], baseline[1]
        gap = leader["universal_value"] - second["universal_value"]
        # eligibility_bonus is 0 for every candidate here (single-position rookies), so
        # need_bonus is the entire possible context swing -- this position's own real ceiling,
        # not the flat NEED_BONUS_MAX constant (which only some positions can ever fully reach).
        max_possible_context_swing = self._max_need_bonus_for(second["position"])
        self.assertGreater(
            gap, max_possible_context_swing,
            "fixture's own real tier gap is too small to exercise the standout-protection contract "
            "this run -- not a failure, but this test needs a real class where one exists",
        )

        # A roster maximally starved for the #2 player's OWN position -- the most favorable
        # possible context for flipping the standout, and it still must not.
        board = self._rookie_board(self._roster_history("test", {**{p: 1 for p in ("QB", "RB", "WR", "TE")}, second["position"]: 0}))
        self.assertEqual(
            board[0]["player_id"], leader["player_id"],
            "roster need for the #2 player's own position flipped a real tier-gap standout -- "
            "context manufactured superiority over a meaningful gap, the exact failure mode this "
            "contract exists to catch",
        )

    def test_roster_context_can_break_a_real_near_tie(self):
        # The other half of the contract: context must not be inert either. Find a real
        # cross-position near-tie pair in the top of the board -- gap no larger than a loose
        # upper bound on how much need_bonus COULD move the pair together (trailer's own
        # ceiling plus leader's own ceiling; see _max_need_bonus_for) -- then VERIFY
        # empirically by actually computing the "trailer's position starved" board, rather
        # than asserting the prediction holds.
        #
        # Why not just assert on the ceiling prediction directly (the original design here):
        # the "starved_mix" history gives every non-trailer position exactly 1 filled, which
        # only fully zeroes a single-dedicated-slot position's (QB/TE) own need_bonus -- a
        # leader sitting at a 2-dedicated-slot position (RB/WR) still carries a real residual
        # need_bonus in that same scenario (confirmed live: a real WR leader kept a 4.72
        # need_bonus after "1 filled", not 0), so a bound comparing only the trailer's own
        # ceiling against the gap can pass its filter while the leader's own concurrent bump
        # keeps it ahead anyway. Caught by the superflex variant of this class, where a
        # WR-leader/RB-trailer near-tie pair hit exactly this case. Verifying empirically
        # (actually computing the board for every filtered candidate, advancing past any that
        # don't really close) fixes this for both the standard and superflex leagues rather
        # than special-casing one.
        baseline = self._baseline_board()[:12]
        ceiling_cache: dict[str, float] = {}

        def ceiling(pos: str) -> float:
            if pos not in ceiling_cache:
                ceiling_cache[pos] = self._max_need_bonus_for(pos)
            return ceiling_cache[pos]

        near_tie_pair = None
        for i, leader in enumerate(baseline):
            for trailer in baseline[i + 1:]:
                if trailer["position"] == leader["position"]:
                    continue  # same position: need_bonus can't differentiate them
                gap = leader["universal_value"] - trailer["universal_value"]
                if not (0 < gap <= ceiling(trailer["position"]) + ceiling(leader["position"])):
                    continue
                board = self._rookie_board(self._roster_history(
                    "test", {**{p: 1 for p in ("QB", "RB", "WR", "TE")}, trailer["position"]: 0},
                ))
                board_by_id = {r["player_id"]: r for r in board}
                if board_by_id[trailer["player_id"]]["final_score"] >= board_by_id[leader["player_id"]]["final_score"]:
                    near_tie_pair = (leader, trailer)
                    break
            if near_tie_pair:
                break
        if near_tie_pair is None:
            self.skipTest(
                "no real cross-position near-tie in the current baseline's top 12 where starving "
                "the trailer's own position actually closes the gap -- not a failure, this test "
                "needs a class where one exists"
            )
        # Finding a real pair where the empirical check above held IS the assertion -- context
        # demonstrably moved a real near-tie, the failure mode being guarded against is
        # silently finding none and reporting a false pass, which skipTest prevents above.


class SuperflexRookieDraftRosterContextTieredGateTests(RookieDraftRosterContextTieredGateTests):
    """Priority-4 extension of the tiered-gate contract above: same two-sided behavioral
    invariant (a real tier gap survives maximal roster need; a real near-tie is breakable by
    it), run against a superflex league shape instead of standard 1QB. Inherits every test
    method unchanged -- only setUpClass differs, by adding SUPER_FLEX to roster_positions,
    matching draft_room.build_mock_league's own real superflex shape.

    This matters as its own case, not just a parameterization: SUPER_FLEX gives QB a real
    flex share via SUPER_FLEX_QB_SHARE (0.85 of a slot, not an even split -- see that
    constant's own comment), so a rookie QB's need_bonus ceiling here is
    higher than in the standard-1QB class above. Real superflex rookie drafts see QB
    desperation far more often and more severely than 1QB drafts do (this was the user's own
    domain point motivating this audit item), so the standout-protection contract has to be
    re-proven here, not assumed to transfer from the 1QB case.
    """

    @classmethod
    def setUpClass(cls):
        cls.merger, cls.players_db = _build_pool_players_db(("QB", "RB", "WR", "TE"))
        cls.league = {
            "roster_positions": [
                "QB", "RB", "RB", "WR", "WR", "TE", "FLEX", "FLEX", "SUPER_FLEX", "BN", "BN", "BN",
            ],
            "total_rosters": 12, "settings": {"type": 2},
        }
        cls.veteran_ids: dict[str, list[str]] = {}
        vet_board = dr.compute_draft_board(
            cls.merger, cls.players_db, [], my_roster_id="00", league=cls.league, mode="balanced",
            pool_scope="veterans_only",
        )
        for row in vet_board:
            cls.veteran_ids.setdefault(row["position"], []).append(row["player_id"])

    def test_a_real_qb_standout_survives_maximal_superflex_qb_need(self):
        # The scenario the base class's generic top-2 test can't guarantee it hits: a real
        # tier gap specifically AT QB, under the higher superflex QB need_bonus ceiling. If
        # the current real rookie board's top-2 QB gap happens to be too small to exercise
        # this, that's a real, reportable fixture limitation (skip with a clear reason), not
        # a failure to paper over.
        board = self._baseline_board()
        qbs = sorted((r for r in board if r["position"] == "QB"), key=lambda r: -r["universal_value"])
        if len(qbs) < 2:
            self.skipTest("fewer than 2 real rookie QBs on the current baseline board")
        leader, second = qbs[0], qbs[1]
        gap = leader["universal_value"] - second["universal_value"]
        qb_ceiling = self._max_need_bonus_for("QB")
        if gap <= qb_ceiling:
            self.skipTest(
                "current real rookie QB class has no tier gap exceeding its own superflex "
                "need_bonus ceiling -- not a failure, this test needs a class where one exists"
            )
        # Maximal superflex QB need: nothing else drafted at all, so both the dedicated slot
        # and the SUPER_FLEX flex share are wide open.
        starved = self._rookie_board(self._roster_history("test", {"RB": 1, "WR": 1, "TE": 1}))

        # The claim is about the QB ORDERING, not about the whole board's #1 -- and that
        # distinction is the whole point. `gap` above is a WITHIN-QB gap (leader vs. second
        # QB); it licenses a claim about how the QBs sit relative to each other under maximal
        # QB need, and nothing whatsoever about whether a QB outranks the best rookie RB. The
        # previous version asserted `starved[0]` was the QB leader, which quietly conflated the
        # two registers. It survived only because the old [0,100] bpa clip flattened this
        # rookie QB class onto a single value, so the within-QB gap never cleared the skip
        # gate above and the assertion never ran. With bpa as real vor the class separates
        # honestly -- and the top rookie RB sits 256 points above HIS replacement while the
        # best rookie QB sits exactly AT his, so the RB leading the board is the engine working,
        # not context manufacturing anything. Need is near-identical for both (4.72 vs 4.85).
        starved_qbs = [r for r in starved if r["position"] == "QB"]
        self.assertTrue(starved_qbs, "the starved board lost every rookie QB")
        self.assertEqual(
            starved_qbs[0]["player_id"], leader["player_id"],
            "maximal superflex QB need flipped a real rookie QB tier-gap standout among the QBs "
            "-- context manufactured superiority over a meaningful gap under the higher "
            "SUPER_FLEX ceiling",
        )
        # And the standout must not be quietly demoted on the full board either: with a real
        # tier gap at his own position, maximal need for that position may not push a lesser
        # QB above him anywhere in the ordering.
        starved_ids = [r["player_id"] for r in starved]
        self.assertLess(starved_ids.index(leader["player_id"]),
                        starved_ids.index(second["player_id"]),
                        "the second QB overtook the tier-gap standout on the full board")


class DataIntegrityTests(unittest.TestCase):
    """Sanity checks on the pool draft_room.py actually scores, decoupled from the scoring
    math itself -- a scoring-behavior test failing because the underlying data was thin or
    malformed is a different bug than the formula being wrong, and conflating the two is
    exactly what burned time earlier while building this (a suspicious IDP result that
    turned out to be a real, separate data gap -- see RealBaselineIDPBugRegressionTests)."""

    @classmethod
    def setUpClass(cls):
        cls.merger, cls.players_db = _build_pool_players_db()
        cls.pool = dr.build_available_pool(
            cls.merger, cls.players_db, set(), {"QB", "RB", "WR", "TE", "DL", "LB", "DB"},
        )

    def test_every_usable_position_has_enough_players_for_a_real_replacement_curve(self):
        counts = self.pool["position"].value_counts()
        for position in ("QB", "RB", "WR", "TE", "DL", "LB", "DB"):
            self.assertGreater(counts.get(position, 0), 20, f"{position} pool too thin to trust a replacement rank")

    def test_no_player_is_missing_a_position(self):
        self.assertTrue(self.pool["position"].notna().all())
        self.assertFalse((self.pool["position"] == "").any())

    def test_trade_value_is_numeric_and_non_negative(self):
        self.assertTrue(pd.api.types.is_numeric_dtype(self.pool["trade_value"]))
        self.assertTrue((self.pool["trade_value"].dropna() >= 0).all())

    def test_idp_positions_now_carry_projection_data_like_every_other_position(self):
        # THIS TEST PREDICTED ITS OWN EXPIRY AND THEN EXPIRED. Its old name, now removed, was
        # `test_idp_positions_are_the_ones_actually_missing_projection_data` -- renamed here, and
        # it asserted that DL/LB/DB carry NO projection. Its comment said: "if Draft Sharks' baseline ever
        # starts projecting IDP, this test should start failing, which is the signal to remove
        # the within-position-percentile fallback and simplify back to pure VOR."
        #
        # `#474` is that event. HALF THE INSTRUCTION WAS ALREADY WRONG, and recording why is
        # the point: the fallback needed NO removing, because it is data-driven. It fires
        # per-row where a row has no projection, so it stopped firing for IDP on its own --
        # measured on a HEAVY_IDP board, same code, only the two pool files toggled:
        # position_relative_trade_value_vor 62 -> 0, points_vor_draftsharks 0 -> 114.
        #
        # Whether the branch is now DEAD is a separate question this test does not answer and
        # must not pretend to: it fires on none of HEAVY_IDP, LIGHT_IDP or 12T_ppr_K_DEF, but
        # three arms are not a proof of unreachability, and `draft_room`'s own note says the
        # branch was already down to two rows before `#474`. That is its own item.
        # `.any()` IS THE WRONG VERB HERE AND MUTATION SAID SO. Inverting the old
        # `assertFalse(...any())` into `assertTrue(...any())` turns a strong claim ("NO IDP row
        # is projected") into one that a SINGLE row satisfies. The default merger loads 130 rows
        # from ppr_idp and 1 from superflex_idp, so dropping the projection column from either
        # file ALONE left the other supplying one row and the test passed -- two mutation arms
        # survived that way. Only dropping it from both was caught. `.all()` is the claim the
        # data actually supports: both files are 100% populated by construction, and a baseline
        # IDP row with no projection is worth failing on (`#187` -- an absence carries a reason,
        # and here there is none to carry).
        for position in ("DL", "LB", "DB"):
            with self.subTest(position=position):
                col = self.pool.loc[self.pool["position"] == position, "projection"]
                self.assertGreater(len(col), 20, f"{position} pool vanished; count first")
                missing = int(col.isna().sum())
                self.assertEqual(
                    missing, 0,
                    f"{position}: {missing} of {len(col)} pool rows lost their point "
                    f"projection -- that many are back on the trade_value anchor")
        for position in ("RB", "WR"):
            self.assertTrue(self.pool.loc[self.pool["position"] == position, "projection"].notna().any())


class HalfPprCoverageIsDerivedNotDeclaredTests(unittest.TestCase):
    """THE LIMITATION THIS CLASS USED TO PIN IS PARTLY CLOSED, AND THE CLASS PREDICTED ITS OWN
    EXPIRY. It was `HalfPprIsAKnownDataLimitationTests`, it asserted that a half_ppr and a ppr
    league produce BYTE-IDENTICAL boards because no dedicated Half-PPR export existed, and its
    docstring said: "If a real Half-PPR export is ever added, THIS test should start failing --
    that is the signal to also update app.py's disclosure text and the Mock Draft scoring
    radio's help tooltip, not just this assertion."

    `#465` added `dynasty_half_ppr_superflex_rankings.csv`. The test failed exactly as written,
    and the two `app.py` sentences it named were both wrong -- which is the `#126` shape, three
    homes for one fact. The fix was not a new sentence in three places: the coverage is now
    DERIVED by `DataMerger.scoring_source_coverage()` from the rows that loaded, and both
    surfaces place its reason.

    What is asserted here is the producer's CONTRACT and the one claim about boards that is
    now true -- never a row count, which a baseline refresh moves by design."""

    SCORINGS = ("standard", "half_ppr", "ppr")

    def _coverage(self, scoring, superflex=False):
        merger = dm.DataMerger(league_format={
            "scoring": scoring, "superflex": superflex, "te_premium": False})
        return merger, merger.scoring_source_coverage()

    def test_every_scoring_flavour_gets_a_state_and_a_reason(self):
        # `#187`: an absence carries its reason. There is no state in which this producer may
        # answer with a blank, including the state where nothing is loaded.
        for scoring in self.SCORINGS:
            for superflex in (False, True):
                with self.subTest(scoring=scoring, superflex=superflex):
                    _, cov = self._coverage(scoring, superflex)
                    self.assertEqual(cov["requested"], scoring)
                    self.assertIn(cov["state"], ("served", "partial", "approximated"))
                    self.assertTrue(str(cov["reason"]).strip(),
                                    "a coverage verdict arrived with no reason")
                    self.assertIn(scoring, cov["reason"],
                                  "the reason does not name the flavour it is about")

    def test_the_state_follows_the_counts_it_reports(self):
        # The producer must not be able to say "served" while reporting substitutes, which is
        # the failure that would let a page print a reassurance the data does not support.
        for scoring in self.SCORINGS:
            for superflex in (False, True):
                with self.subTest(scoring=scoring, superflex=superflex):
                    _, cov = self._coverage(scoring, superflex)
                    dedicated = cov["dedicated_rows"]
                    substituted = sum(cov["substituted"].values())
                    if cov["state"] == "served":
                        self.assertGreater(dedicated, 0)
                        self.assertEqual(substituted, 0)
                    elif cov["state"] == "partial":
                        self.assertGreater(dedicated, 0)
                        self.assertGreater(substituted, 0)
                    else:
                        self.assertEqual(dedicated, 0)

    def test_the_warning_bit_fires_for_a_minority_and_stays_quiet_for_a_majority(self):
        """`mostly_own_scoring` is the one bit a surface keys on, and it exists because
        `state` is too fine for the job: on this baseline NO flavour is fully served, so a
        caption keyed on `state != "served"` warned on every league -- six added captions in
        render_trace, one per view, for a trace league that is 93% served. A warning that
        fires everywhere is the owner's standing rule failing toward noise.

        Asserted as the RELATION between the bit and the counts, not as which formats warn
        today, so a baseline refresh that changes coverage changes the answer rather than
        failing this."""
        for scoring in self.SCORINGS:
            for superflex in (False, True):
                with self.subTest(scoring=scoring, superflex=superflex):
                    _, cov = self._coverage(scoring, superflex)
                    dedicated = cov["dedicated_rows"]
                    total = dedicated + sum(cov["substituted"].values())
                    if not total:
                        self.assertIsNone(cov["mostly_own_scoring"],
                                          "no rows loaded, so this bit must be None rather "
                                          "than a False that reads as a coverage verdict")
                        continue
                    self.assertEqual(cov["mostly_own_scoring"], dedicated * 2 > total,
                                     f"the bit disagrees with its own counts: {cov}")
        # NON-VACUITY: at least one format must sit on each side, or this asserts nothing.
        bits = {(sc, sf): self._coverage(sc, sf)[1]["mostly_own_scoring"]
                for sc in self.SCORINGS for sf in (False, True)}
        self.assertIn(True, bits.values(), f"no format reads as mostly its own scoring: {bits}")
        self.assertIn(False, bits.values(),
                      f"no format reads as mostly another flavour's, so the warning this bit "
                      f"gates can never fire: {bits}")

    def test_a_baseline_with_no_offensive_rankings_answers_None_not_False(self):
        """`#187`, AND MUTATION IS WHY THIS EXISTS. The arm that made `mostly_own_scoring`
        return `bool(...)` instead of None-when-nothing-loaded SURVIVED: the real baseline
        always has offensive ranking rows, so the branch asserting None was unreachable and
        the claim was decorative. A `False` here would read as "measured, and mostly another
        flavour's chart" when the truth is "no offensive ranking row loaded at all" -- a
        missing key is not a missing value, and that is the distinction the whole engine is
        built on.

        The frames below are in production's SHAPE (`#204`), not production's values: a
        `source_file` column is all this producer reads, and every row in them is a source it
        correctly declines to count -- IDP exports carry no offensive scoring flavour and
        Sleeper's are scored by the league's own rulebook."""
        class _OnlyIdpAndSleeper:
            league_format = {"scoring": "ppr", "superflex": False, "te_premium": False}
            projections = pd.DataFrame({"source_file": [
                "ppr_idp_rankings.corrected.csv", "superflex_idp_rankings.corrected.csv",
                "sleeper_kicker_projections.csv", "sleeper_dst_projections.csv"]})

        cov = dm.DataMerger.scoring_source_coverage(_OnlyIdpAndSleeper())
        self.assertIsNone(cov["mostly_own_scoring"],
                          "a baseline with no offensive rankings reported a coverage verdict "
                          f"rather than an absence: {cov}")
        self.assertEqual(cov["dedicated_rows"], 0)
        self.assertEqual(cov["substituted"], {})
        self.assertTrue(str(cov["reason"]).strip(), "the absence arrived with no reason")

    def test_an_unloaded_baseline_says_so_rather_than_reporting_a_gap(self):
        # The other absence, and it must not read as a coverage finding either: no rows at
        # all is an unloaded merger, not a baseline that fails to cover this flavour.
        class _Unloaded:
            league_format = {"scoring": "half_ppr", "superflex": False, "te_premium": False}
            projections = None

        cov = dm.DataMerger.scoring_source_coverage(_Unloaded())
        self.assertEqual(cov["requested"], "half_ppr")
        self.assertEqual(cov["dedicated_rows"], 0)
        self.assertIn("not", cov["reason"].lower(),
                      f"the reason does not distinguish unloaded from uncovered: {cov}")

    def test_half_ppr_is_served_by_at_least_one_export_of_its_own(self):
        # The inverted claim, and the only one that changed: `#465` added a real half-PPR
        # export, so half_ppr is no longer approximated outright. Direction, not a count.
        _, cov = self._coverage("half_ppr", superflex=True)
        self.assertNotEqual(
            cov["state"], "approximated",
            "no half_ppr export is reaching the board; dynasty_half_ppr_superflex_rankings.csv "
            f"has stopped being selected: {cov}")
        self.assertGreater(cov["dedicated_rows"], 0)

    def test_a_half_ppr_board_is_no_longer_identical_to_a_full_ppr_one(self):
        # What the old test asserted, inverted. The boards agreed because one file served both
        # flavours; a half-PPR export exists now, so they must not.
        merger_ppr = dm.DataMerger(league_format={
            "scoring": "ppr", "superflex": True, "te_premium": False})
        merger_half = dm.DataMerger(league_format={
            "scoring": "half_ppr", "superflex": True, "te_premium": False})
        ppr_files = set(merger_ppr.projections["source_file"].astype(str))
        half_files = set(merger_half.projections["source_file"].astype(str))
        self.assertNotEqual(
            ppr_files, half_files,
            "a half_ppr and a ppr league still load the identical set of exports")
        self.assertTrue(
            any("half_ppr" in f for f in half_files - ppr_files),
            f"the files unique to half_ppr carry no half_ppr export: {half_files - ppr_files}")

    def test_no_surface_hardcodes_the_sentence_this_producer_replaced(self):
        """THE RATCHET, and the reason this is a repair rather than an edit. The stale claim
        had three homes and went wrong in all three at once; a derived producer only helps
        while nobody writes the sentence back by hand."""
        banned = ("no dedicated half ppr", "no dedicated half-ppr",
                  "boards come out identical", "byte-identical boards")
        offenders = []
        for path in sorted(Path(".").glob("*.py")):
            if path.name == Path(__file__).name:
                continue
            try:
                tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
            except SyntaxError:
                continue
            # STRING LITERALS ONLY, DELIBERATELY, AND THIS IS THE SECOND TIME IN ONE SESSION
            # THAT MATTERED. A first cut read the whole file and caught the `#465d` comments
            # that RECORD the stale sentence, which would have pushed me toward a blanket
            # exemption -- the exact hole mutation found in `#462`'s correction-record arm.
            # A claim only reaches a surface as a literal; a comment is history and must stay
            # quotable. Docstrings are Constants too, and that is intended: a docstring
            # asserting the old behaviour is as wrong as a caption.
            for node in ast.walk(tree):
                if not (isinstance(node, ast.Constant) and isinstance(node.value, str)):
                    continue
                low = node.value.lower()
                for phrase in banned:
                    if phrase in low:
                        offenders.append(f"{path.name}:{node.lineno}: {phrase!r}")
        self.assertEqual(offenders, [],
                         "a half-PPR coverage claim is spelled out in code again; ask "
                         "DataMerger.scoring_source_coverage() instead: " + "; ".join(offenders))


class RealBaselineIDPBugRegressionTests(unittest.TestCase):
    """The two concrete bugs caught building this module, both only reproducible against
    real baseline data -- see class docstring."""

    @classmethod
    def setUpClass(cls):
        cls.merger, cls.players_db = _build_pool_players_db()

    def test_idp_players_are_not_all_identically_scored(self):
        # Draft Sharks' baseline has zero `projection` values for any IDP position -- a
        # naive points-VOR fallback collapsed every IDP player to the exact same score
        # (confirmed live: Myles Garrett, Maxx Crosby, and eight other real names all landed
        # on bpa=53.1). A real fallback must actually differentiate real players.
        #
        # LIGHT_IDP_LEAGUE has exactly one IDP_FLEX slot -- real league-wide demand for IDP is
        # tiny (~4 total slots split three ways), so most of the pool genuinely sits AT OR
        # BELOW replacement level once VOR is computed honestly, and correctly clips to the
        # same ~0 score rather than being artificially spread out (see
        # test_heavier_idp_league_ranks_the_same_players_earlier below for the same pool
        # showing rich differentiation once real demand actually exists). The bar here is
        # "not literally the original identical-score bug", not "broadly differentiated
        # regardless of real demand" -- a low, deliberately un-generous threshold.
        board = dr.compute_draft_board(
            self.merger, self.players_db, [], my_roster_id="99", league=LIGHT_IDP_LEAGUE, mode="balanced",
        )
        idp_scores = {r["name"]: r["bpa"] for r in board if r["position"] in ("DL", "LB", "DB")}
        self.assertGreater(len(idp_scores), 20, "expected real IDP depth in the baseline")
        self.assertGreater(len(set(idp_scores.values())), 4, "IDP players collapsed to too few distinct scores")

    def test_elite_idp_outranks_a_replacement_level_idp_at_the_same_position(self):
        board = dr.compute_draft_board(
            self.merger, self.players_db, [], my_roster_id="99", league=LIGHT_IDP_LEAGUE, mode="balanced",
        )
        by_name = {r["name"]: i for i, r in enumerate(board)}
        garrett_rank = next((i for n, i in by_name.items() if "Garrett" in n and "DL" == board[i]["position"]), None)
        self.assertIsNotNone(garrett_rank, "Myles Garrett not found in the board")
        dl_ranks = [i for i, r in enumerate(board) if r["position"] == "DL"]
        # Elite should sit in the better half of the DL pool, not buried near the bottom --
        # this was the original bug: raw trade_value anchoring buried Garrett/Crosby below
        # nearly every offensive skill player, at rank ~172-176 of 191.
        self.assertLess(garrett_rank, dl_ranks[len(dl_ranks) // 2])

    def test_elite_idp_does_not_outrank_elite_offense_in_a_light_idp_league(self):
        # The other direction of the same bug class: a light-IDP league (one IDP_FLEX slot)
        # should still take true offensive stars before any IDP player -- IDP's real value
        # here is capped by how little roster demand this league actually has for it.
        board = dr.compute_draft_board(
            self.merger, self.players_db, [], my_roster_id="99", league=LIGHT_IDP_LEAGUE, mode="balanced",
        )
        first_idp_rank = next(i for i, r in enumerate(board) if r["position"] in ("DL", "LB", "DB"))
        self.assertGreater(first_idp_rank, 5, "an IDP player reached the top of a light-IDP league's board")

    def test_heavier_idp_league_ranks_the_same_players_earlier(self):
        # Replacement level must actually be league-specific (not a fixed positional
        # constant) -- a league that starts far more IDP should value the same players
        # higher than one that barely uses them, since replacement level itself is worse.
        heavy_idp_league = dict(LIGHT_IDP_LEAGUE, roster_positions=[
            "QB", "RB", "RB", "WR", "WR", "TE", "DL", "DL", "LB", "LB", "DB", "DB", "BN",
        ])
        light_board = dr.compute_draft_board(
            self.merger, self.players_db, [], my_roster_id="99", league=LIGHT_IDP_LEAGUE, mode="balanced",
        )
        heavy_board = dr.compute_draft_board(
            self.merger, self.players_db, [], my_roster_id="99", league=heavy_idp_league, mode="balanced",
        )
        light_rank = next(i for i, r in enumerate(light_board) if r["position"] in ("DL", "LB", "DB"))
        heavy_rank = next(i for i, r in enumerate(heavy_board) if r["position"] in ("DL", "LB", "DB"))
        self.assertLess(heavy_rank, light_rank)

    def test_three_idp_positions_top_player_do_not_all_tie_at_the_maximum_score(self):
        # The exact artifact an independent audit caught in the first working version: each
        # position's WITHIN-POSITION-percentile fallback pinned its own top player to bpa=100
        # regardless of real demand, so DL/LB/DB's three best remaining players all tied at
        # the identical maximum score and landed in the top 25 of the WHOLE light-IDP-league
        # board -- a pure normalization artifact, not real relative value. Fixed by folding
        # the trade_value fallback into the same shared linear VOR scale as the points-
        # anchored group, so a locally-renormalized small subgroup can't out-score real data.
        board = dr.compute_draft_board(
            self.merger, self.players_db, [], my_roster_id="99", league=LIGHT_IDP_LEAGUE, mode="balanced",
        )
        top_by_position = {}
        for pos in ("DL", "LB", "DB"):
            rows = [r for r in _priced(board) if r["position"] == pos]
            if rows:
                top_by_position[pos] = max(r["bpa"] for r in rows)
        self.assertGreaterEqual(len(top_by_position), 2, "need at least two IDP positions represented")
        self.assertFalse(
            all(v == 100.0 for v in top_by_position.values()),
            f"every IDP position's top player pinned to the maximum score again: {top_by_position}",
        )


#: ONE HOME for the trade_value branch's fixture (`#126`). `#474` gave the vendor's IDP export
#: a point projection on every row, so NO committed row reaches `compute_draft_board`'s
#: `~has_proj` branch any more -- measured at 0 across all 800 rows of `merger.projections`.
#: Two test modules exist to price that branch and both went vacuous at once, so the state is
#: built rather than borrowed. `test_replacement_anchor_boundary` imports this; keep it here,
#: because a second copy that drifts is the defect this repo keeps finding.
def blind_one_position(merger, position):
    """Withhold `position`'s POINTS while leaving its trade_values, so rows that carry a value
    reach the trade_value branch and rows that do not reach NO_PRICEABLE_INPUT. Returns the
    number of rows that will actually reach the branch.

    `#352`: every arm fails LOUDLY if the edit misses. A fixture that quietly builds nothing
    looks identical to one whose assertions all pass, which is how a live pricing branch ends
    up with no test. `#187`: the absence carries its reason rather than becoming a 0, and the
    state vocabulary is the merger's own, not a string invented here, so `state_vocabulary`
    keeps covering it."""
    proj = merger.projections
    rows = proj["position"] == position
    assert bool(rows.any()), f"FIXTURE MISSED: no {position} rows to blind"
    proj.loc[rows, "projection"] = float("nan")
    proj.loc[rows, "proj_3yr"] = float("nan")
    proj.loc[rows, "projection_source"] = ""
    proj.loc[rows, "proj_3yr_source"] = ""
    proj.loc[rows, "proj_3yr_state"] = "unknown"
    proj.loc[rows, "proj_3yr_reason"] = (
        "withheld by a test fixture so the trade_value anchor has a population to price")
    reached = int((rows & proj["trade_value"].notna()).sum())
    assert reached > 0, (
        f"FIXTURE MISSED: blinding {position} left 0 rows with a trade_value, so the branch "
        f"under test is still unreached and every assertion resting on it is vacuous")
    return reached


class TradeValueAnchorBranchTests(unittest.TestCase):
    """#123. compute_draft_board has three anchors, and only two of them were ever tested
    DIRECTLY. The trade_value branch (`if (~has_proj).any()`) is wired identically to the
    points branch above it, but every synthetic universe in this suite is built FROM the
    projection set, so nothing in it ever entered that branch on purpose -- the class above
    exercises the branch's CONSEQUENCES (rank order, differentiation) without ever naming the
    branch or checking its arithmetic.

    IT USED TO BE REACHABLE ON REAL COMMITTED DATA and `#474` ended that. This paragraph said
    "76 rows in the real baseline carry a trade_value with no projection of any kind (DL 24,
    LB 29, DB 23)", which was the old IDP files' coverage. The refreshed export carries a point
    projection on every row it publishes, so **ZERO rows in the whole baseline now reach this
    branch** -- measured across all 800 rows of `merger.projections`, not inferred.

    So the branch state is BUILT DELIBERATELY here, which is `#466`'s rule earned on this exact
    shape: a fixture that "relied on some of its own priceable players failing to price anyway"
    went half-tested with nothing saying so when the data stopped obliging. `blind_one_position`
    reproduces the condition the branch exists FOR -- "a position Draft Sharks has zero real
    projection data for at all" -- by withholding DL's points while leaving DL's trade_values
    alone. That is the real condition, not a pretend one; what changed is that the vendor no
    longer puts any position in it, so the fixture has to.

    DO NOT "simplify" this back to reading real rows. The branch is wired identically to the
    points branch above it and nothing else in this suite exercises it; if this class stops
    reaching it, a live arm of the pricing path has no test at all. Whether the branch should
    still EXIST is a separate question `#474` left open with its own measurement.

    Deliberately NOT tested here, with the reason, because the alternative is a fixture that
    pretends: the branch's own NaN arm (`if r["position"] in tv_replacement else nan`) is
    unreachable. _fill_omitted_from_anchor fills every position replacement_levels omits from
    the PRE-DRAFT pool, and the pre-draft pool is a superset of the live one, so a position
    that reaches this branch always has a level by the time the lambda runs. Measured across
    four demand states (see the exhaustion test below): 0 unpriced rows in every one. The
    absence contract is exercised in this branch at build_available_pool's EXCLUDE arm
    instead, which is the last test in the class."""

    #: ALL THREE, not one. A first attempt blinded DL alone and
    #: `test_bpa_on_the_branch_is_trade_value_minus_one_level_per_position` failed with
    #: `['DL'] != ['DB', 'DL', 'LB']` -- correctly, because that test's whole subject is that
    #: the branch computes ONE REPLACEMENT LEVEL PER POSITION, which a single position cannot
    #: demonstrate. Blinding all three also reproduces the condition that actually held before
    #: `#474`: it was every IDP position that carried no projection, not one of them.
    BLINDED_POSITIONS = ("DL", "LB", "DB")

    @classmethod
    def setUpClass(cls):
        cls.merger, cls.players_db = _build_pool_players_db()
        cls.branch_rows_built = sum(blind_one_position(cls.merger, pos)
                                    for pos in cls.BLINDED_POSITIONS)
        cls.heavy_league = dict(LIGHT_IDP_LEAGUE, roster_positions=[
            "QB", "RB", "RB", "WR", "WR", "TE", "DL", "DL", "LB", "LB", "DB", "DB", "BN",
        ])
        cls.light_board = cls._board(LIGHT_IDP_LEAGUE, [])
        cls.heavy_board = cls._board(cls.heavy_league, [])

    @classmethod
    def _board(cls, league, picks):
        return dr.compute_draft_board(
            cls.merger, cls.players_db, picks, my_roster_id="99", league=league, mode="balanced",
        )

    @staticmethod
    def _branch(board):
        return [r for r in board if r["bpa_source"] == "position_relative_trade_value_vor"]

    @staticmethod
    def _points(board):
        """Rows anchored on POINTS. Deliberately not "everything that is not the trade_value
        branch": since #193 bpa_source is a three-way space -- a points source, the trade_value
        branch, or NO_PRICEABLE_INPUT for a row admitted on evidence the player is real with no
        number attached. Defining this arm by negation would silently sweep that third state in
        and make the partition assertion below false for the wrong reason."""
        return [r for r in board if str(r["bpa_source"]).startswith("points_vor")]

    @staticmethod
    def _unpriced(board):
        return [r for r in board if r["bpa_source"] == dr.NO_PRICEABLE_INPUT]

    def test_the_trade_value_branch_is_taken_and_labels_itself(self):
        # Non-vacuity for every other test in this class: if the real baseline ever gains IDP
        # projections (#49), this branch stops firing and these tests lose their subject --
        # loudly, here, rather than by silently passing on an empty population.
        rows = self._branch(self.light_board)
        # DERIVED FROM THE FIXTURE, NOT A LITERAL. This said `> 50`, which was a figure from
        # the old baseline's 76 trade-value-only rows; `#474` removed those and the literal
        # then measured nothing but its own staleness. `branch_rows_built` is the count
        # `blind_one_position` ASSERTED it created, so this compares the branch's output
        # against the population the fixture guaranteed and cannot rot when the data moves.
        self.assertEqual(
            len(rows), self.branch_rows_built,
            f"the fixture put {self.branch_rows_built} trade-value-only rows in the pool and "
            f"the branch priced {len(rows)} of them")
        self.assertGreater(self.branch_rows_built, 1,
                           "one row is not a population; the branch's per-position arithmetic "
                           "cannot be read off it")
        self.assertEqual({r["position"] for r in rows}, {"DL", "LB", "DB"})
        # The branch's precondition, read off the output: no points source had anything.
        # projected_points is None here, never fabricated -- see compute_draft_board's docstring.
        self.assertTrue(all(r["projected_points"] is None for r in rows))
        # And the converse, so the label is a partition rather than a one-way marker.
        self.assertTrue(all(r["projected_points"] is not None for r in self._points(self.light_board)))
        # The third arm, and the proof the partition is exhaustive: every row lands in exactly
        # one of the three, and the no-number arm carries no points either.
        self.assertEqual(
            len(self._branch(self.light_board)) + len(self._points(self.light_board))
            + len(self._unpriced(self.light_board)),
            len(self.light_board), "bpa_source is not a partition of the board")
        self.assertTrue(all(r["projected_points"] is None for r in self._unpriced(self.light_board)))

    def test_bpa_on_the_branch_is_trade_value_minus_one_level_per_position(self):
        """The arithmetic itself, which nothing else in the suite reads. bpa is unscaled VOR
        (see _scale_vor_to_bpa), so `trade_value - bpa` must recover a SINGLE replacement level
        per position -- a per-row or per-subgroup constant would mean the branch is computing
        something other than one position-relative VOR."""
        proj = self.merger.projections
        trade_value = {
            (row["norm_name"], row["position"]): row["trade_value"]
            for _, row in proj.iterrows()
        }
        implied = collections.defaultdict(set)
        for r in self._branch(self.light_board):
            key = (r["name"].lower(), r["position"])
            self.assertIn(key, trade_value, f"{r['name']} did not join back to its source row")
            implied[r["position"]].add(round(trade_value[key] - r["bpa"], 6))
        self.assertEqual(sorted(implied), ["DB", "DL", "LB"])
        for position, levels in implied.items():
            self.assertEqual(
                len(levels), 1,
                f"{position} implies more than one replacement level: {sorted(levels)}",
            )
            # A level of 0.0 would mean "replacement is a worthless player", which for a
            # position with real starter demand is the degenerate anchor, not a measurement.
            self.assertGreater(next(iter(levels)), 0.0)

    def test_the_branch_keeps_below_replacement_players_negative(self):
        """The same signed-measurement rule the points branch is held to (#74/#75). A clip at
        zero here would flatten every below-replacement IDP into one indistinguishable value
        AND make them indistinguishable from a genuine boundary zero."""
        priced = [r["bpa"] for r in self._branch(self.light_board)]
        self.assertTrue(any(v < 0 for v in priced), "no below-replacement row survived the branch")
        self.assertTrue(any(v > 0 for v in priced), "no above-replacement row in the branch")
        self.assertGreater(len(set(priced)), 20, "the branch collapsed real players onto too few values")

    def test_the_branch_is_priced_against_this_leagues_own_demand(self):
        """The branch shares replacement_levels with the points path, so its level has to move
        with the league's real IDP demand -- not sit on a fixed positional constant. The class
        above pins the RANK consequence of this; this pins the branch's own number."""
        light = sorted(r["bpa"] for r in self._branch(self.light_board))
        heavy = sorted(r["bpa"] for r in self._branch(self.heavy_board))
        self.assertEqual(len(light), len(heavy), "the two leagues priced different populations")
        # Six IDP starters per team instead of a third of one shared flex slot: replacement
        # level is a far worse player, so the same pool prices out higher throughout.
        self.assertGreater(heavy[len(heavy) // 2], light[len(light) // 2])
        self.assertGreater(max(heavy), max(light))

    def test_a_trade_value_row_does_not_out_compete_a_projected_one(self):
        """The half of the original IDP bug this branch exists to not re-introduce: a locally
        renormalized handful reaching the top of the whole board.

        Recorded honestly, because the test would otherwise read as proof of something it does
        not prove: the two branches share a NUMBER LINE, not a UNIT. A points VOR is in
        projected points (real max 379); a trade_value VOR is in Draft Sharks' 0-100 trade
        scale, and within that scale IDP is capped far lower again (real per-position maxima
        30/35/15 against 100 for WR). So the ceiling below is partly a demand judgment and
        partly a unit artifact, and in the heavy-IDP league -- 72 IDP starters against 76
        priceable IDP players -- it is mostly the artifact. That is #51's supply defect
        (no IDP points source at all), whose remedy is an input, not this arithmetic; see
        #152 for the measurement. The assertion here is the narrow one the branch does
        guarantee, not the broad one the old prose claimed."""
        for label, board in (("light", self.light_board), ("heavy", self.heavy_board)):
            branch, points = self._branch(board), self._points(board)
            self.assertLess(
                max(r["bpa"] for r in branch), max(r["bpa"] for r in points),
                f"{label}: a trade_value row out-priced every projected player",
            )
            top = board[:25]
            self.assertEqual(
                0, sum(1 for r in top if r["bpa_source"] == "position_relative_trade_value_vor"),
                f"{label}: a trade_value fallback row reached the top 25 of the board",
            )

    def test_both_replacement_bases_are_reachable_inside_this_branch(self):
        """_fill_omitted_from_anchor is called on the trade_value path too, and its effect is
        recorded rather than folded into an indistinguishable price. Both states have to be
        reachable here or the column is decorative on this branch."""
        by_position = collections.defaultdict(list)
        for pid, p in self.players_db.items():
            by_position[p["position"]].append(pid)
        picks = []
        for position in ("DL", "LB", "DB"):
            for pid in by_position[position][:10]:
                picks.append({"player_id": pid, "roster_id": str(len(picks) % 12 + 1),
                              "round": len(picks) // 12 + 1, "pick_no": len(picks) + 1})
        exhausted = self._branch(self._board(LIGHT_IDP_LEAGUE, picks))
        self.assertGreater(len(exhausted), 20, "drafting emptied the branch's population")
        self.assertEqual({r["replacement_basis"] for r in self._branch(self.light_board)},
                         {"live_starter_demand"})
        self.assertEqual({r["replacement_basis"] for r in exhausted}, {"predraft_anchor"})

    def test_no_row_reaching_this_branch_is_left_unpriced(self):
        """The measurement behind the class docstring's claim that the branch's NaN arm is
        unreachable. Four demand states, from untouched to nearly drained; if a repair ever
        makes an unpriced row reachable here, this fires and the docstring above needs
        rewriting -- which is the point of asserting a negative rather than assuming it."""
        by_position = collections.defaultdict(list)
        for pid, p in self.players_db.items():
            by_position[p["position"]].append(pid)
        for taken in (0, 4, 10, 20):
            picks = []
            for position in ("DL", "LB", "DB"):
                for pid in by_position[position][:taken]:
                    picks.append({"player_id": pid, "roster_id": str(len(picks) % 12 + 1),
                                  "round": len(picks) // 12 + 1, "pick_no": len(picks) + 1})
            rows = self._branch(self._board(LIGHT_IDP_LEAGUE, picks))
            self.assertGreater(len(rows), 10, f"{taken} taken: the branch stopped firing")
            self.assertEqual(
                [], [r["name"] for r in rows if r["bpa"] is None],
                f"{taken} taken: the trade_value branch left rows unpriced",
            )

    def test_a_player_with_neither_number_is_admitted_unpriced_rather_than_priced_at_zero(self):
        """Where the absence contract actually lives on this path -- RESTATED for #193.

        This test used to assert EXCLUSION: a player with no number of any kind never reached
        the board at all. That was the old admission gate's guarantee and the owner has ruled it
        out, for a reason this test's own population illustrates -- "no vendor number" was
        standing in for "not a real player", and it is not the same claim. Most of the real IDP
        field has no trade_value, and a rostered linebacker is a real footballer whether or not
        a paid export got round to him.

        So the contract moves from EXCLUDE to PROPAGATE-AND-ORDER-LAST, which is the arm the
        absence contract prefers everywhere else in this engine. The thing that must never
        happen is unchanged and is what this still pins: the branch is never handed a row it
        would have to invent a number for. Such a row is admitted, priced at None, ordered last,
        and labelled NO_PRICEABLE_INPUT rather than borrowing the trade_value branch's name.

        Matched on (name, position) rather than name alone: the baseline abbreviates to a first
        initial, so a bare-name check reports false hits across positions (13 of them, all
        spurious, on this exact fixture)."""
        proj = self.merger.projections
        by_key = {(r["name"].lower(), r["position"]): r for r in self.light_board}
        unnumbered = 0
        reached = 0
        for position in ("DL", "LB", "DB"):
            sub = proj[proj["position"] == position]
            neither = sub[sub["trade_value"].isna() & sub["projection"].isna()]
            unnumbered += len(neither)
            for name in neither["norm_name"]:
                row = by_key.get((name, position))
                if row is None:
                    continue    # not every baseline name resolves back through the fixture
                reached += 1
                self.assertIsNone(row["bpa"], f"{name} ({position}) was priced from nothing")
                self.assertIsNone(row["universal_value"], f"{name} ({position})")
                self.assertIsNone(row["confidence"], f"{name} ({position})")
                self.assertEqual(row["bpa_source"], dr.NO_PRICEABLE_INPUT, f"{name} ({position})")
        self.assertGreater(unnumbered, 100, "no unnumbered IDP rows in the baseline at all")
        self.assertGreater(reached, 0, "vacuous: no unnumbered row reached the board to check")

class InvariantTests(unittest.TestCase):
    """The hard invariants named in draft_room.py's own module docstring, enforced as real
    tests rather than just asserted in a comment."""

    @classmethod
    def setUpClass(cls):
        cls.merger, cls.players_db = _build_pool_players_db(("RB", "WR"))

    def test_need_bonus_cannot_flip_a_large_universal_value_gap(self):
        """MANDATE 3.3: THE OLD BODY WAS A TAUTOLOGY, not merely vacuous on this fixture.

        It took the TOP and BOTTOM priced rows, asserted their gap exceeded NEED_BONUS_MAX, then
        asserted `top - (bottom + NEED_BONUS_MAX) > 0` -- which is the same statement rearranged.
        The second assertion could not fail unless the first already had, and neither one ever read
        a `need_bonus` the board had actually computed. It also picked the widest pair on the board
        (a gap near 380 against a cap of 12), so even as a claim about the extremes it was asking
        whether 380 beats 12.

        What the invariant actually says: if two priced rows differ in universal_value by more than
        the cap, no need_bonus either of them can earn may reverse their order. So it is tested
        over EVERY qualifying pair, with the board's own numbers, on a roster where need_bonus
        genuinely varies -- three RBs already taken, which collapses RB need to 0.33 while WR stays
        at 8.33. A flat need_bonus cannot reverse anything, so a board carrying one value everywhere
        would make this pass no matter what the code did."""
        opening = dr.compute_draft_board(
            self.merger, self.players_db, [], my_roster_id="99", league=LIGHT_IDP_LEAGUE, mode="balanced",
        )
        taken = [row for row in _priced(opening) if row["position"] == "RB"][:3]
        self.assertEqual(len(taken), 3, "fixture has too few priced RBs to move need off its flat value")
        board = dr.compute_draft_board(
            self.merger, self.players_db,
            [{"player_id": row["player_id"], "roster_id": "99"} for row in taken],
            my_roster_id="99", league=LIGHT_IDP_LEAGUE, mode="balanced",
        )
        rows = [(row["universal_value"], row["need_bonus"]) for row in _priced(board)
                if row.get("need_bonus") is not None]
        self.assertGreater(len(rows), 50, "vacuous: too few priced rows carrying a need_bonus")

        # THE CAP IS WHAT MAKES THE INVARIANT POSSIBLE, so it is asserted rather than assumed.
        for _value, bonus in rows:
            self.assertGreaterEqual(bonus, 0.0)
            self.assertLessEqual(bonus, dr.NEED_BONUS_MAX)

        # NON-VACUITY, both halves: the term must vary, and there must be qualifying pairs.
        spread = max(bonus for _v, bonus in rows) - min(bonus for _v, bonus in rows)
        self.assertGreater(spread, 1.0,
                            "need_bonus is flat across this board, so nothing here could reverse "
                            "an order and the test would pass against any implementation")

        qualifying = tightest = 0
        for high_value, high_bonus in rows:
            for low_value, low_bonus in rows:
                gap = high_value - low_value
                if gap <= dr.NEED_BONUS_MAX:
                    continue
                qualifying += 1
                if tightest == 0 or gap < tightest:
                    tightest = gap
                self.assertGreater(
                    (high_value + high_bonus) - (low_value + low_bonus), 0,
                    f"a universal_value gap of {gap:.3f} -- wider than the {dr.NEED_BONUS_MAX} cap "
                    f"-- was reversed by need_bonus ({high_bonus} against {low_bonus})")
        self.assertGreater(qualifying, 1000, "vacuous: almost no pair exceeds the cap")
        # And the population reaches the EDGE of the cap, so this is not only testing easy pairs.
        self.assertLess(tightest, dr.NEED_BONUS_MAX * 1.5,
                        f"the tightest qualifying gap is {tightest:.3f}, far above the "
                        f"{dr.NEED_BONUS_MAX} cap -- the boundary case is not being exercised")

    def test_bpa_magnitude_tracks_the_real_vor_gap_not_a_percentile_rank(self):
        # An independent audit caught this directly: percentile-ranking VOR (rather than
        # scaling it linearly) threw away the actual SIZE of the gap between players -- a
        # real 60-point VOR gap between the #1 and #8 remaining players compressed to a
        # 2.8-point bpa gap, small enough that the additive adjustment terms below it (which
        # can swing several times that) ended up deciding the board instead of the anchor.
        # bpa must scale with the real gap: a much bigger VOR gap must produce a much bigger
        # bpa gap, not a roughly-equal one.
        board = dr.compute_draft_board(
            self.merger, self.players_db, [], my_roster_id="99", league=LIGHT_IDP_LEAGUE, mode="balanced",
        )
        # THE OLD PROXY IS WITHDRAWN, AND IT IS WORTH SAYING WHY. This test used to compare two
        # four-player windows -- (#1 - #4) against (#4 - #8) -- and require them to differ by
        # more than 0.5, on the reasoning that rank-based spacing is ~uniform and linear VOR
        # scaling is not. It went red when both windows came back 33.0 (188.0 -> 155.0 -> 122.0):
        # a coincidence, in a pool where bpa was a perfectly linear points scale the whole time.
        # Whether two arbitrary windows happen to be equal says nothing about linear-vs-rank, so
        # the proxy could fail on a healthy engine and pass on a percentile-ranked one. It is
        # replaced below by the property itself.
        #
        # `bpa` is now `_vor` verbatim (`_scale_vor_to_bpa` returns `vor.astype(float)`), and
        # every player at one position is measured against ONE replacement level. So within a
        # position the level cancels and the difference between two players' bpa must equal the
        # difference between their projected points EXACTLY. A percentile rank cannot satisfy
        # that for a single pair, let alone all of them; a rescaled-to-100 bpa could not either.
        # Measured here: 8161 same-position pairs, worst deviation 0.0.
        by_position = {}
        for row in board:
            if (row.get("bpa") is not None and row.get("projected_points") is not None
                    and row.get("bpa_source") == "points_vor_draftsharks"):
                by_position.setdefault(row["position"], []).append(
                    (row["name"], float(row["bpa"]), float(row["projected_points"])))
        pairs = 0
        for position, rows in by_position.items():
            for i in range(len(rows)):
                for j in range(i + 1, len(rows)):
                    pairs += 1
                    self.assertAlmostEqual(
                        rows[i][1] - rows[j][1], rows[i][2] - rows[j][2], delta=0.01,
                        msg=(f"{position}: {rows[i][0]} vs {rows[j][0]} -- bpa gap "
                             f"{rows[i][1] - rows[j][1]} does not match the real points gap "
                             f"{rows[i][2] - rows[j][2]}, so bpa is no longer the real VOR"))
        self.assertGreater(pairs, 1000, "vacuous: too few same-position priced pairs to check")

        # And the other half of the same claim, stated positively: a rank scale spaces players
        # ~uniformly, so its consecutive gaps would all be about equal. Real VOR gaps are not.
        gaps = [a[1] - b[1] for rows in by_position.values() for a, b in zip(rows, rows[1:])]
        self.assertGreater(len(gaps), 50, "vacuous: no consecutive pairs to measure spacing over")
        self.assertGreater(max(gaps) - min(gaps), 10.0,
                            "consecutive bpa gaps are near-uniform, which is what a percentile "
                            "rank produces and what real points-above-replacement does not")
        self.assertGreater(board[0]["bpa"] - board[7]["bpa"], 10.0,
                            "fixture's spread too flat to exercise this")

    def test_replacement_level_reflects_remaining_demand_not_static_league_demand(self):
        # An independent audit caught this directly: with a STATIC target rank (num_teams x
        # starters, held constant regardless of how many were already drafted), draining a
        # position past its real demand made replacement level collapse toward the bottom of
        # an ever-thinning pool -- which made every remaining player at that position look
        # artificially scarce right when nobody actually needed one anymore (confirmed live:
        # a 12-team 1-WR-slot-equivalent league ranked a deep, already-oversupplied position's
        # 19th-drafted player as a top-10 overall pick). Once real demand is exhausted, VOR
        # for the position must NOT climb back up -- it must stay flat/near its floor.
        board0 = dr.compute_draft_board(
            self.merger, self.players_db, [], my_roster_id="99", league=LIGHT_IDP_LEAGUE, mode="balanced",
        )
        rb_sorted = [r for r in board0 if r["position"] == "RB"]
        # Draft away far more RBs than this league's real starting demand for RB.
        rb_demand = round(LIGHT_IDP_LEAGUE["total_rosters"] * dr.starter_slot_counts(LIGHT_IDP_LEAGUE["roster_positions"])["RB"])
        overdrafted = rb_sorted[: rb_demand + 15]
        picks = [{"roster_id": str(i % 12 + 1), "player_id": r["player_id"], "round": 1} for i, r in enumerate(overdrafted)]
        board1 = dr.compute_draft_board(
            self.merger, self.players_db, picks, my_roster_id="99", league=LIGHT_IDP_LEAGUE, mode="balanced",
        )
        best_remaining_rb = next(r for r in board1 if r["position"] == "RB")
        best_remaining_rank = board1.index(best_remaining_rb)
        # The original bug put an overdrafted position's best remainder near the TOP of the
        # whole board (single digits) -- it must instead stay buried, reflecting that real
        # demand for this position is already exhausted.
        self.assertGreater(best_remaining_rank, 20, "an overdrafted position's leftover climbed toward the top of the board")

    def test_need_bonus_favors_an_unfilled_dedicated_slot_over_already_satisfied_flex_demand(self):
        # An independent audit caught this directly: a flat per-slot rate scaled with how
        # many TOTAL roster slots a position has, so a team with ZERO players at a position
        # scored a smaller bonus than a team that already had its dedicated slots filled and
        # merely wanted one more for bench/flex depth -- confirmed live (a real league shape:
        # a team with zero QBs scored +3.0, a team wanting a fourth WR scored +9.0, backwards
        # from real draft urgency). An unfilled MANDATORY slot must outweigh already-satisfied
        # flex-only demand. Self-contained within this fixture's own RB/WR positions: fill
        # RB's dedicated slots exactly (no excess), leave WR's dedicated slots completely
        # empty, and confirm WR's need_bonus (an unfilled mandatory slot) beats what an
        # already-satisfied-plus-one RB would score.
        board = dr.compute_draft_board(
            self.merger, self.players_db, [], my_roster_id="1", league=LIGHT_IDP_LEAGUE, mode="balanced",
        )
        rb_dedicated = dr.dedicated_slot_counts(LIGHT_IDP_LEAGUE["roster_positions"])["RB"]
        rb_picks = [r["player_id"] for r in board if r["position"] == "RB"][:rb_dedicated + 1]  # one past dedicated
        picks = [{"roster_id": "1", "player_id": pid, "round": 1} for pid in rb_picks]
        board_after = dr.compute_draft_board(
            self.merger, self.players_db, picks, my_roster_id="1", league=LIGHT_IDP_LEAGUE, mode="balanced",
        )
        excess_rb_need_bonus = next(r["need_bonus"] for r in board_after if r["position"] == "RB")
        empty_wr_need_bonus = next(r["need_bonus"] for r in board_after if r["position"] == "WR")
        self.assertGreater(empty_wr_need_bonus, excess_rb_need_bonus)

    def test_injury_never_increases_universal_value(self):
        healthy = dict(self.players_db)
        injured_id = next(iter(healthy))
        injured = dict(healthy)
        injured[injured_id] = dict(injured[injured_id], injury_status="IR")

        board_healthy = dr.compute_draft_board(
            self.merger, healthy, [], my_roster_id="99", league=LIGHT_IDP_LEAGUE, mode="balanced",
        )
        board_injured = dr.compute_draft_board(
            self.merger, injured, [], my_roster_id="99", league=LIGHT_IDP_LEAGUE, mode="balanced",
        )
        by_id_healthy = {r["player_id"]: r["universal_value"] for r in board_healthy}
        by_id_injured = {r["player_id"]: r["universal_value"] for r in board_injured}
        if injured_id in by_id_injured:
            self.assertLessEqual(by_id_injured[injured_id], by_id_healthy.get(injured_id, float("inf")))

    def test_risk_adj_uses_sleepers_real_full_word_injury_vocabulary(self):
        # Regression for a real bug found and fixed this session: RISK_ADJ used to key on
        # single-letter codes ("O"/"D"/"Q") for everything except "IR". Every OTHER
        # injury_status literal anywhere else in this exact codebase (test_lineup_readiness.py,
        # test_screen_context.py, app.py's own INJURY_OK_STATUSES) uses the full word instead,
        # and since player_universe.py/draft_room.py's own players_db construction both pass
        # injury_status straight through from Sleeper's raw payload with zero transformation,
        # the abbreviated keys never matched a real value -- confirmed directly: a real player
        # set to injury_status="Out" lost exactly 0.0 universal_value pre-fix, not the -10.0
        # RISK_ADJ documented as the intended penalty. Only "IR" worked, since it's already an
        # abbreviation in Sleeper's own real vocabulary too -- exactly the one status the
        # pre-existing injury test (immediately above) happened to cover, so nothing caught this.
        # D8 renamed the table and changed its unit from points to a share of the player's own
        # projection, so the magnitudes below are gone. WHAT THIS TEST IS ACTUALLY ABOUT SURVIVES
        # INTACT: the keys are Sleeper's real full words, not abbreviations. That is the bug it was
        # written for -- "Out" matching nothing -- and it is asserted on the keys, which is where
        # the bug lived, rather than on numbers that were never its subject.
        self.assertIsNotNone(dr.HEALTH_DISCOUNT_RATE.get("Out"))
        self.assertIsNotNone(dr.HEALTH_DISCOUNT_RATE.get("Doubtful"))
        self.assertIsNotNone(dr.HEALTH_DISCOUNT_RATE.get("IR"))
        for abbreviation in ("O", "D", "Q", "PU"):
            self.assertIsNone(dr.HEALTH_DISCOUNT_RATE.get(abbreviation),
                              f"{abbreviation!r} is an abbreviation Sleeper never sends")
        # "Questionable" was here at -1.5 and is GONE by owner ruling (#191) -- inverted, not
        # deleted, so the vocabulary repair this test records stays pinned for the statuses
        # that survived it.
        self.assertIsNone(dr.HEALTH_DISCOUNT_RATE.get("Questionable"))

        healthy = dict(self.players_db)
        pid = next(iter(healthy))
        out_status = dict(healthy)
        out_status[pid] = dict(out_status[pid], injury_status="Out")

        board_healthy = dr.compute_draft_board(
            self.merger, healthy, [], my_roster_id="99", league=LIGHT_IDP_LEAGUE, mode="balanced",
        )
        board_out = dr.compute_draft_board(
            self.merger, out_status, [], my_roster_id="99", league=LIGHT_IDP_LEAGUE, mode="balanced",
        )
        uv_healthy = next((r["universal_value"] for r in board_healthy if r["player_id"] == pid), None)
        uv_out = next((r["universal_value"] for r in board_out if r["player_id"] == pid), None)
        healthy_row = next((r for r in board_healthy if r["player_id"] == pid), None)
        if uv_healthy is not None and uv_out is not None:
            # LIGHT_IDP_LEAGUE is dynasty (settings.type == 2), so this board-level check now
            # reflects experiment "D"'s trajectory-aware scaling on top of RISK_ADJ's own
            # -10.0 vocabulary value -- the vocabulary itself (asserted directly above,
            # unscaled) is still exactly -10.0; a REDRAFT league would still lose the full,
            # unscaled discount here (see
            # RiskAdjTrajectoryScalingTests.test_redraft_league_is_byte_identical_to_before_this_change).
            # This test's own player isn't a fixed, known trajectory, so the expected scale is
            # computed the same way production does, from that player's own healthy
            # time_horizon_adj -- not hardcoded to any one player's number.
            th = healthy_row["time_horizon_adj"]
            expected_scale = 1.0 if th <= 0 else 1.0 - (1.0 - dr.DYNASTY_RISK_ADJ_MIN_SCALE) * (th / dr.TIME_HORIZON_CLAMP[1])
            #: D8: the discount is a share of HIS OWN projection, so the expected loss is built
            #: from the healthy row instead of from the literal 10.0 the flat table used to hold.
            expected_loss = abs(dr.HEALTH_DISCOUNT_RATE["Out"]
                                * healthy_row["projected_points"]) * expected_scale
            #: delta, not places: `universal_value` is rounded to 2 decimals, so a DIFFERENCE of
            #: two of them carries up to 0.01 of rounding error. The old flat magnitudes were whole
            #: numbers and hid that; a share of a projection does not divide evenly, so the
            #: tolerance has to be stated. 0.02 is two rounding steps and nothing looser.
            self.assertAlmostEqual(
                uv_healthy - uv_out, expected_loss, delta=0.02,
                msg="a player marked 'Out' should lose his own Out-share of projected points, "
                "scaled by experiment D's trajectory-aware factor in this dynasty-league fixture",
            )

    def test_trajectory_aware_risk_adj_fixes_the_thin_bpa_sign_flip_this_test_used_to_flag(self):
        # HISTORY, kept for attribution: this test originally FLAGGED a real calibration gap --
        # RISK_ADJ was applied unconditionally, the same in dynasty as in redraft, and risk_adj
        # was the only unclamped term in universal_value = bpa + time_horizon_adj + risk_adj
        # (bpa clamped [0,100], time_horizon_adj clamped [-10,10]). On the committed baseline, a
        # real player (R Pearsall: bpa=0.0, time_horizon_adj=+10.0 -- his ENTIRE value case is
        # forward trajectory) went from universal_value=10.0 to -8.0 under a bare IR flag --
        # negative, from a current-week status alone, on exactly the player type whose value is
        # supposed to be long-horizon. A uniform dynasty scale (experiment "A") fixed this case
        # but couldn't express WHY it should be fixed -- it scaled every dynasty player's
        # penalty by the same flat factor regardless of trajectory.
        #
        # Experiment "D" (now production, draft_room.DYNASTY_RISK_ADJ_MIN_SCALE) directly
        # addresses this: RISK_ADJ's four magnitudes are STILL unchanged (-18/-10/-5/-1.5), but
        # the scaling now depends on the injured player's OWN time_horizon_adj -- a flat/
        # declining trajectory keeps the full penalty, a genuinely forward-looking one gets
        # real (but never total) relief. Stress-tested on the full real offense pool before
        # promotion (run_risk_adj_D_pathology_stress_test.py): zero D-only ordering reversals
        # at any healthy-value-gap size, and D never overrides a 25+ point real value gap.
        young_rising = next(
            r for r in dr.compute_draft_board(
                self.merger, self.players_db, [], my_roster_id="99", league=LIGHT_IDP_LEAGUE, mode="balanced",
            )
            if r.get("time_horizon_adj") == dr.TIME_HORIZON_CLAMP[1]  # at the positive clamp
        )
        pdb_ir = dict(self.players_db)
        pdb_ir[young_rising["player_id"]] = dict(pdb_ir[young_rising["player_id"]], injury_status="IR")
        board_ir = dr.compute_draft_board(
            self.merger, pdb_ir, [], my_roster_id="99", league=LIGHT_IDP_LEAGUE, mode="balanced",
        )
        row_ir = next((r for r in board_ir if r["player_id"] == young_rising["player_id"]), None)
        self.assertIsNotNone(row_ir, "the flagged player must still be on the board")

        # THE FORMULA, asserted unconditionally. At the exact positive clamp this player's own
        # d_scale IS DYNASTY_RISK_ADJ_MIN_SCALE (the floor), and the flag must move his
        # universal_value by exactly that scaled penalty and by nothing else -- risk_adj is the
        # only term an injury status is allowed to touch.
        #: D8: the penalty is a share of HIS OWN projection, so the expected value is built from
        #: the row rather than looked up. The claim is unchanged -- at the positive clamp his
        #: d_scale is the floor, and risk_adj must be exactly the floored penalty.
        self.assertAlmostEqual(
            row_ir["risk_adj"],
            dr.HEALTH_DISCOUNT_RATE["IR"] * row_ir["projected_points"]
            * dr.DYNASTY_RISK_ADJ_MIN_SCALE, places=6)
        self.assertAlmostEqual(row_ir["universal_value"],
                               young_rising["universal_value"] + row_ir["risk_adj"], places=2)

        # THE SIGN CLAUSE, and why it is now guarded by a skip rather than by a silent `if`.
        # The original gate read `bpa < abs(RISK_ADJ["IR"]) * MIN_SCALE - TIME_HORIZON_CLAMP[1]`
        # -- that is bpa < -4.6, which the old [0,100] clip made unreachable, so this block
        # never ran and the test passed by never testing anything. "Thin bpa" means SMALL, so
        # it is stated as |bpa| now that bpa is vor in real points and carries a real sign. It
        # is also compared against the HEALTHY row rather than against zero: a player already
        # below replacement while healthy is negative for reasons that have nothing to do with
        # an injury flag, and asserting "universal_value >= 0" there would be asserting his
        # position's scarcity, not experiment D. If the real pool contains no such player this
        # run, that is a reportable fixture limitation, not a pass.
        #: D8: "thin bpa" is bounded by what the IR discount can actually take off THIS player,
        #: which is a share of his own projection rather than a table entry.
        thin_bound = abs(dr.HEALTH_DISCOUNT_RATE["IR"] * young_rising["projected_points"]) \
            * dr.DYNASTY_RISK_ADJ_MIN_SCALE
        if abs(young_rising["bpa"]) > thin_bound or young_rising["universal_value"] < 0.0:
            self.skipTest(
                "no max-positive-trajectory player in the current real pool is also thin-bpa "
                f"and non-negative while healthy (best available: bpa={young_rising['bpa']:.1f} "
                f"against a thin bound of {thin_bound:.1f}, healthy universal_value="
                f"{young_rising['universal_value']:.1f}) -- the sign clause has no subject to "
                "observe, which is a fixture limitation and must not read as a pass"
            )
        self.assertGreaterEqual(
            row_ir["universal_value"], 0.0,
            "trajectory-aware risk_adj (experiment D) should keep a thin-bpa, "
            "max-positive-trajectory player's universal_value from crossing zero on an IR "
            "flag alone -- if this regresses, either the D formula or its constants changed",
        )

    def _wr_need_bonus_after(self, held: int):
        board = dr.compute_draft_board(
            self.merger, self.players_db, [], my_roster_id="99", league=LIGHT_IDP_LEAGUE, mode="balanced",
        )
        wr_ids = [r["player_id"] for r in board if r["position"] == "WR"][:held]
        my_picks = [{"roster_id": "99", "player_id": pid, "round": 1} for pid in wr_ids]
        board2 = dr.compute_draft_board(
            self.merger, self.players_db, my_picks, my_roster_id="99", league=LIGHT_IDP_LEAGUE,
            mode="balanced",
        )
        return [r["need_bonus"] for r in board2 if r["position"] == "WR"]

    def test_need_bonus_is_zero_once_a_position_is_fully_satisfied(self):
        """FULLY SATISFIED MEANS EVERY SLOT A WR COULD OCCUPY, and this league declares FOUR of
        them: two dedicated WR slots and TWO FLEX. The fixture used to hold three WRs and assert
        zero, which the old arithmetic granted because it charged each pick beyond the dedicated
        slots a WHOLE flex share -- so the third WR consumed 1.0 against a remaining WR flex share
        of 0.667 and the position read as satisfied while one FLEX slot sat empty.

        Mandate 2.6 reads the slots instead of the picks, so it takes four."""
        self.assertTrue(all(nb == 0 for nb in self._wr_need_bonus_after(4)))

    def test_and_it_is_NOT_zero_while_a_flex_slot_a_WR_could_fill_is_still_open(self):
        """The other side of the same invariant, which is the part that changed. Three WRs cover
        WR, WR and one FLEX; the second FLEX is open and a fourth WR could start in it, so WR need
        is not zero -- it is that slot's own share of WR, and no more."""
        after_three = self._wr_need_bonus_after(3)
        self.assertTrue(after_three, "no WR rows survived the fixture; the test proves nothing")
        self.assertTrue(all(nb > 0 for nb in after_three))
        self.assertTrue(all(nb < dr.NEED_BONUS_PER_FLEX_SHARE for nb in after_three),
                        "one third of one FLEX appearance is the whole remaining claim")

    def test_the_need_ladder_falls_by_slots_and_reaches_zero(self):
        """Monotone in the slots covered, which is what makes it a demand reading rather than a
        pick count: 1 -> 2 closes the dedicated slot, 2 -> 3 and 3 -> 4 close one FLEX each, and a
        FIFTH WR changes nothing because there is nothing left for him to open up."""
        ladder = [self._wr_need_bonus_after(n) for n in (1, 2, 3, 4, 5)]
        for rows in ladder:
            self.assertTrue(rows, "a rung of the ladder has no WR rows")
        tops = [max(rows) for rows in ladder]
        self.assertEqual(tops, sorted(tops, reverse=True), f"need rose as slots filled: {tops}")
        self.assertEqual(tops[3], 0.0)
        self.assertEqual(tops[4], 0.0)

    def test_need_bonus_is_the_only_thing_that_differs_between_two_teams_at_the_same_draft_state(self):
        # universal_value has to be genuinely team-agnostic -- what ANY manager watching this
        # exact draft state would compute. Same picks list (so the same remaining pool, same
        # replacement levels) evaluated for two different rosters must produce identical
        # universal_value per player; only need_bonus (and therefore final_score) may differ.
        # Comparing the same team before/after ITS OWN picks doesn't isolate this, since
        # drafting also shrinks the shared pool for everyone -- this holds the pool fixed and
        # varies only which roster is asking.
        board = dr.compute_draft_board(
            self.merger, self.players_db, [], my_roster_id="99", league=LIGHT_IDP_LEAGUE, mode="balanced",
        )
        picks = [{"roster_id": "1", "player_id": r["player_id"], "round": 1} for r in board[:3]]

        team_a = {r["player_id"]: r for r in dr.compute_draft_board(
            self.merger, self.players_db, picks, my_roster_id="97", league=LIGHT_IDP_LEAGUE, mode="balanced",
        )}
        team_b = {r["player_id"]: r for r in dr.compute_draft_board(
            self.merger, self.players_db, picks, my_roster_id="98", league=LIGHT_IDP_LEAGUE, mode="balanced",
        )}
        for player_id, row_a in list(team_a.items())[:30]:
            row_b = team_b[player_id]
            self.assertEqual(row_a["universal_value"], row_b["universal_value"], player_id)

    def test_dynasty_time_horizon_adjustment_is_neutral_outside_dynasty_leagues(self):
        redraft_league = dict(LIGHT_IDP_LEAGUE, settings={"type": 0})
        board = dr.compute_draft_board(
            self.merger, self.players_db, [], my_roster_id="99", league=redraft_league, mode="balanced",
        )
        self.assertTrue(all(r["time_horizon_adj"] == 0 for r in board))

    def test_upside_mode_confidence_is_never_added_into_the_score(self):
        # The exact mistake an earlier version of upside_score made -- adding raw
        # cross-source variance directly to the score, rewarding "we don't know" as if it
        # were "this player has upside." Confidence must only ever be a separate field.
        board = dr.compute_draft_board(
            self.merger, self.players_db, [], my_roster_id="99", league=LIGHT_IDP_LEAGUE, mode="upside",
        )
        for row in board[:20]:
            # growth_signal is rounded to 1 decimal for display; final_score was computed
            # from the unrounded value, so allow for that display-rounding drift here --
            # the invariant under test is "confidence isn't in this sum at all", not exact
            # float reproduction of an already-rounded display field.
            self.assertAlmostEqual(
                row["final_score"], row["bpa"] + dr.TIME_HORIZON_SLOPE * row["growth_signal"], delta=0.1,
            )


class RiskAdjTrajectoryScalingTests(unittest.TestCase):
    """Calibration experiment "D" -- now production, superseding experiment "A" (a uniform
    dynasty-wide 0.5x scale, which fixed the flagship sign-flip case but could not express
    that an injury should matter less for a player whose value is genuinely forward-looking
    than for one whose value is already realized in current production). D scales RISK_ADJ's
    same four magnitudes by the injured player's OWN time_horizon_adj: full penalty at or below
    a neutral/declining trajectory, real (but never total, floored at
    DYNASTY_RISK_ADJ_MIN_SCALE) relief for a genuinely positive one. Stress-tested on the real
    250-player offense pool before promotion (run_risk_adj_D_pathology_stress_test.py): zero
    D-only ordering reversals at any healthy-value-gap size, never overrides a 25+ point real
    gap. See draft_room.DYNASTY_RISK_ADJ_MIN_SCALE's own comment for the full evidence trail."""

    REDRAFT_LEAGUE = {
        "roster_positions": ["QB", "RB", "RB", "WR", "WR", "TE", "FLEX", "FLEX", "BN", "BN"],
        "total_rosters": 12, "settings": {"type": 1},  # NOT dynasty
    }
    DYNASTY_LEAGUE = LIGHT_IDP_LEAGUE  # settings.type == 2

    @classmethod
    def setUpClass(cls):
        cls.merger, cls.players_db = _build_pool_players_db(("RB", "WR"))

    def _row_for_status(self, league: dict, status, pid: str) -> dict:
        pdb = dict(self.players_db)
        pdb[pid] = dict(pdb[pid], injury_status=status)
        board = dr.compute_draft_board(self.merger, pdb, [], my_roster_id="99", league=league, mode="balanced")
        return next(r for r in board if r["player_id"] == pid)

    def _risk_adj_for_status(self, league: dict, status, pid: str) -> float:
        return self._row_for_status(league, status, pid)["risk_adj"]

    def _unscaled_penalty(self, league: dict, status: str, pid: str) -> float:
        """D8: the discount is a share of THIS player's projection, so the number experiment D
        scales cannot be looked up in a table any more -- it has to be built from the same row the
        board priced. That is the whole of what changed in these four tests; the claims are the
        same. Reading the projection off the row rather than recomputing it also keeps the
        comparison honest if the pricing path ever adjusts points before the discount applies."""
        row = self._row_for_status(league, status, pid)
        return dr.HEALTH_DISCOUNT_RATE[status] * row["projected_points"]

    def _expected_d_scale(self, time_horizon_adj: float) -> float:
        if time_horizon_adj <= 0:
            return 1.0
        return 1.0 - (1.0 - dr.DYNASTY_RISK_ADJ_MIN_SCALE) * (time_horizon_adj / dr.TIME_HORIZON_CLAMP[1])

    def test_the_magnitudes_are_unchanged_by_this_experiment(self):
        """Experiment D changed only WHETHER/HOW the penalties apply, never their sizes.

        The set is three, not four: "Questionable" was removed later and for an unrelated
        reason (#191 -- it is not really an injury status, and Sleeper projects such players
        for a full season). That removal is a change to the VOCABULARY, which is exactly what
        this test says experiment D did not make -- so it is recorded here rather than allowed
        to look like drift in D's own scope.

        AND THE ASSERTION IS NOW PER DESIGNATION, for the same reason. It compared the whole table
        to a three-entry literal and so failed when MANDATE 4 added "PUP", whose magnitude is IR's
        because GAMES_MISSED_FLOOR gives them the same four-game floor. That is a membership change
        with no new number in it -- exactly the thing this test is NOT about -- while a dict equality
        cannot tell a resize from an addition.

        AND THE MAGNITUDES THEMSELVES MOVED AT D8, on an owner ruling, which is the one thing this
        test was written to forbid -- so it can no longer be expressed as points. What experiment D
        must not do is change the SIZE of the discount; what D8 did was change its UNIT, from flat
        points to a share of the player's own projection. Those are different claims.

        THE PREVIOUS VERSION OF THIS TEST CHECKED NOTHING, and it was written in this range by the
        same hand that is now fixing it (D-F6). It read, for each designation,
        `HEALTH_DISCOUNT_RATE[d] == -(games / SEASON_GAMES)` -- and `HEALTH_DISCOUNT_RATE` IS that
        expression, comprehended over `GAMES_MISSED_PRICED`. Both sides moved together: raising IR
        from four games to eight passed. The docstring called that "pinning the derivation", which
        is exactly the error -- a derivation compared to itself pins nothing, and the claim being
        made here is about MAGNITUDES, so magnitudes are what must be literal.

        Coverage was never lost (two sibling tests pin the literal game counts), but this test's
        stated claim was not the one it checked, which is `#133`'s shape in a test body.
        """
        expected = {"IR": -4 / 17, "PUP": -4 / 17, "Out": -1 / 17, "Doubtful": -0.5 / 17}
        # MEMBERSHIP FIRST, and separately: an ADDED designation is a vocabulary change, which is
        # the thing this test says experiment D did not make, and it must not read as a resize.
        self.assertEqual(set(dr.HEALTH_DISCOUNT_RATE), set(expected),
                         "the priced designations changed -- that is a VOCABULARY change, not the "
                         "magnitude change this test forbids; update the literals deliberately")
        for designation, rate in sorted(expected.items()):
            with self.subTest(designation=designation):
                self.assertAlmostEqual(
                    dr.HEALTH_DISCOUNT_RATE[designation], rate, places=9,
                    msg=f"{designation}'s discount SIZE moved, which experiment D must not do")
        # AND THE SEASON ITSELF IS A LITERAL, because the rates above are shares of it: a changed
        # SEASON_GAMES rescales every discount while leaving the game counts alone, and no
        # assertion over the table alone would see it.
        self.assertEqual(pu.SEASON_GAMES, 17)

    def test_redraft_league_is_byte_identical_to_before_this_change(self):
        # A non-dynasty league must see EXACTLY the old flat discount -- this experiment is
        # explicitly dynasty-scoped, per the user's own instruction.
        pid = next(iter(self.players_db))
        for status in dr.HEALTH_DISCOUNT_RATE:
            with self.subTest(status=status):
                self.assertAlmostEqual(
                    self._risk_adj_for_status(self.REDRAFT_LEAGUE, status, pid),
                    self._unscaled_penalty(self.REDRAFT_LEAGUE, status, pid), places=6)

    def test_dynasty_league_gives_full_penalty_to_a_flat_or_declining_trajectory_player(self):
        board = dr.compute_draft_board(
            self.merger, self.players_db, [], my_roster_id="99", league=self.DYNASTY_LEAGUE, mode="balanced",
        )
        declining = next((r for r in board if r["time_horizon_adj"] <= 0), None)
        if declining is None:
            self.skipTest("fixture has no real flat/declining-trajectory player to exercise this")
        for status in dr.HEALTH_DISCOUNT_RATE:
            with self.subTest(status=status):
                self.assertAlmostEqual(
                    self._risk_adj_for_status(self.DYNASTY_LEAGUE, status, declining["player_id"]),
                    self._unscaled_penalty(self.DYNASTY_LEAGUE, status, declining["player_id"]),
                    places=6,
                    msg="a flat/declining trajectory should keep the FULL penalty under D",
                )

    def test_dynasty_league_scales_a_positive_trajectory_player_by_the_d_formula(self):
        board = dr.compute_draft_board(
            self.merger, self.players_db, [], my_roster_id="99", league=self.DYNASTY_LEAGUE, mode="balanced",
        )
        rising = max(board, key=lambda r: r["time_horizon_adj"])
        if rising["time_horizon_adj"] <= 0:
            self.skipTest("fixture has no real positive-trajectory player to exercise this")
        expected_scale = self._expected_d_scale(rising["time_horizon_adj"])
        for status in dr.HEALTH_DISCOUNT_RATE:
            with self.subTest(status=status):
                self.assertAlmostEqual(
                    self._risk_adj_for_status(self.DYNASTY_LEAGUE, status, rising["player_id"]),
                    self._unscaled_penalty(self.DYNASTY_LEAGUE, status, rising["player_id"])
                    * expected_scale, places=6,
                )

    def test_healthy_players_are_unaffected_in_either_league_type(self):
        # No injury_status at all -- RISK_ADJ.get(...) falls through to its 0.0 default in both
        # branches, so is_dynasty must not introduce any discount out of nothing.
        pid = next(iter(self.players_db))
        self.assertEqual(self._risk_adj_for_status(self.REDRAFT_LEAGUE, None, pid), 0.0)
        self.assertEqual(self._risk_adj_for_status(self.DYNASTY_LEAGUE, None, pid), 0.0)

    def test_injury_still_never_increases_universal_value_under_d(self):
        # The pre-existing hard invariant (module docstring) must survive D: a smaller
        # discount is still a discount, never a boost, in either league type, for any
        # trajectory including the most positive one.
        board = dr.compute_draft_board(
            self.merger, self.players_db, [], my_roster_id="99", league=self.DYNASTY_LEAGUE, mode="balanced",
        )
        rising = max(board, key=lambda r: r["time_horizon_adj"])
        for league in (self.REDRAFT_LEAGUE, self.DYNASTY_LEAGUE):
            with self.subTest(league_type=league["settings"]["type"]):
                pdb = dict(self.players_db)
                pid = rising["player_id"]
                healthy_board = dr.compute_draft_board(
                    self.merger, pdb, [], my_roster_id="99", league=league, mode="balanced",
                )
                healthy_uv = next(r["universal_value"] for r in healthy_board if r["player_id"] == pid)
                pdb_hurt = dict(pdb)
                # "Out", not "Questionable". Questionable was removed from RISK_ADJ by owner
                # ruling (#191), so using it here would compare a player against himself and
                # pass with hurt_uv == healthy_uv -- a vacuous test of a real invariant.
                pdb_hurt[pid] = dict(pdb_hurt[pid], injury_status="Out")
                hurt_board = dr.compute_draft_board(
                    self.merger, pdb_hurt, [], my_roster_id="99", league=league, mode="balanced",
                )
                hurt_uv = next(r["universal_value"] for r in hurt_board if r["player_id"] == pid)
                self.assertLessEqual(hurt_uv, healthy_uv)
                self.assertLess(hurt_uv, healthy_uv,
                                "no penalty was applied at all -- the invariant is untested here")

    def test_d_never_gives_full_forgiveness_even_at_the_positive_clamp(self):
        # The floor: even the most extreme forward trajectory keeps DYNASTY_RISK_ADJ_MIN_SCALE
        # of the penalty -- "injury doesn't matter" was explicitly flagged as a failure mode to
        # rule out before D could go to production.
        self.assertGreater(dr.DYNASTY_RISK_ADJ_MIN_SCALE, 0.0)
        self.assertAlmostEqual(self._expected_d_scale(dr.TIME_HORIZON_CLAMP[1]), dr.DYNASTY_RISK_ADJ_MIN_SCALE)


# `EligibilityBonusWiringTests` WAS HERE -- 6 tests, DELETED at the 6.1b ruling (#52).
#
# It covered lineup_optimizer's wiring of eligibility_bonus INTO team_acquisition_value: the
# bonus is positive when a multi-eligible candidate unlocks an open IDP_FLEX, is expressed in
# bpa units rather than trade_value units, never exceeds the candidate's own trade_value, is
# bounded by ELIGIBILITY_BONUS_MAX, and cannot flip a large universal_value gap.
#
# DELETED, NOT PATCHED, and the distinction is the same one the invariant registry makes: every
# one of those assertions is about a term the board no longer computes. There is no weaker
# version of them to keep -- a test of a retired subject is not a guarantee being lowered, it is
# a guarantee whose subject left. Rewriting them to assert "the term is absent" would pin the
# removal rather than any behaviour, and `test_term_lifetimes` plus the registry's
# "multi-position eligibility has a population to price" invariant already hold that ground.
#
# WHAT SURVIVES, deliberately: `lineup_optimizer.eligibility_bonus` is untouched and its own
# suite in `test_lineup_optimizer.py` still covers it. 6.1b retired a BOARD TERM, not the
# calculation -- so the function keeps its tests and only the wiring lost its own.
#
# ONE OF THE SIX WAS NOT A TERM TEST, and it is the one to think about before assuming this
# deletion is pure subtraction: `test_full_board_stays_fast_even_when_most_candidates_are_
# multi_eligible` was a PERFORMANCE guard. It existed because pricing the term called
# lineup_optimizer once per multi-eligible candidate, so a board thick with them got slow.
# Retiring the term removes those calls entirely, which is why the guard goes with it -- the
# cost it watched cannot be incurred any more. The retirement should therefore make boards
# slightly FASTER in IDP-heavy formats, which is a claim nobody has measured and which no
# longer has a test watching it either way.
#
# The invariant registry is what would reopen this: if a vendor refresh restores active
# offence dual-eligibility, its census moves and the ruling that deleted these tests expires.



class ProjectedPointsTests(unittest.TestCase):
    """projected_points -- the raw season point projection universal_value's own VOR anchor is
    built from, exposed directly and independently of the scarcity-adjusted score (see
    compute_draft_board's own docstring: "who's simply projected to score the most" is a real,
    separate question a manager may want to weigh on its own terms)."""

    @classmethod
    def setUpClass(cls):
        cls.merger, cls.players_db = _build_pool_players_db(("RB", "WR"))

    def test_balanced_mode_exposes_the_real_projection_offense_has(self):
        board = dr.compute_draft_board(
            self.merger, self.players_db, [], my_roster_id="99", league=LIGHT_IDP_LEAGUE, mode="balanced",
        )
        for row in board[:10]:
            self.assertIsNotNone(row["projected_points"])
            self.assertGreater(row["projected_points"], 0.0)

    def test_upside_mode_also_exposes_projected_points(self):
        board = dr.compute_draft_board(
            self.merger, self.players_db, [], my_roster_id="99", league=LIGHT_IDP_LEAGUE, mode="upside",
        )
        for row in board[:10]:
            self.assertIsNotNone(row["projected_points"])
            self.assertGreater(row["projected_points"], 0.0)

    def test_matches_the_real_draft_sharks_projection_for_a_points_anchored_player(self):
        board = dr.compute_draft_board(
            self.merger, self.players_db, [], my_roster_id="99", league=LIGHT_IDP_LEAGUE, mode="balanced",
        )
        points_anchored = next(r for r in board if r["bpa_source"] == "points_vor_draftsharks")
        match = self.merger.merge_player(points_anchored["name"], position=points_anchored["position"], team=points_anchored["team"])
        self.assertAlmostEqual(points_anchored["projected_points"], match["projection"], places=2)

    def test_none_when_no_real_points_source_exists(self):
        # A pool with no real vendor projection falls back to trade_value VOR (see
        # build_available_pool's docstring) -- projected_points must stay None there, never a
        # fabricated number standing in for a real projection that doesn't exist.
        #
        # THE PREMISE USED TO BE FREE AND `#474` ENDED THAT. This comment said "an IDP-only pool
        # with no real Draft Sharks projection data", which the vendor's old export made true by
        # accident; it now projects every IDP row, and this test read 194.0 where it expected
        # None. The absence is BUILT now, so the property is exercised whether or not a vendor
        # obliges -- `blind_one_position` above, and `#466` on why that is the rule.
        idp_merger, idp_players_db = _build_pool_players_db(("DL", "LB", "DB"))
        for _position in ("DL", "LB", "DB"):
            blind_one_position(idp_merger, _position)
        board = dr.compute_draft_board(
            idp_merger, idp_players_db, [], my_roster_id="99", league=LIGHT_IDP_LEAGUE, mode="balanced",
        )
        for row in board[:10]:
            self.assertIsNone(row["projected_points"])


class BuildMockLeagueTests(unittest.TestCase):
    def test_superflex_adds_a_super_flex_starter_slot(self):
        league = dr.build_mock_league(teams=12, superflex=True, scoring="ppr", te_premium=False, dynasty=True)
        self.assertIn("SUPER_FLEX", league["roster_positions"])

    def test_non_superflex_has_no_super_flex_slot(self):
        league = dr.build_mock_league(teams=12, superflex=False, scoring="ppr", te_premium=False, dynasty=True)
        self.assertNotIn("SUPER_FLEX", league["roster_positions"])

    def test_scoring_maps_to_the_rec_scoring_setting(self):
        for scoring, expected in dr.MOCK_SCORING_REC_VALUES.items():
            league = dr.build_mock_league(teams=12, superflex=False, scoring=scoring, te_premium=False, dynasty=False)
            self.assertEqual(league["scoring_settings"]["rec"], expected)

    def test_te_premium_adds_a_bonus_rec_te_only_when_requested(self):
        with_bonus = dr.build_mock_league(teams=12, superflex=False, scoring="ppr", te_premium=True, dynasty=False)
        without_bonus = dr.build_mock_league(teams=12, superflex=False, scoring="ppr", te_premium=False, dynasty=False)
        self.assertIn("bonus_rec_te", with_bonus["scoring_settings"])
        self.assertNotIn("bonus_rec_te", without_bonus["scoring_settings"])

    def test_dynasty_flag_maps_to_settings_type_2(self):
        dynasty_league = dr.build_mock_league(teams=12, superflex=False, scoring="ppr", te_premium=False, dynasty=True)
        redraft_league = dr.build_mock_league(teams=12, superflex=False, scoring="ppr", te_premium=False, dynasty=False)
        self.assertEqual(dynasty_league["settings"]["type"], 2)
        self.assertNotEqual(redraft_league["settings"]["type"], 2)

    def test_total_rosters_matches_teams(self):
        league = dr.build_mock_league(teams=10, superflex=False, scoring="ppr", te_premium=False, dynasty=False)
        self.assertEqual(league["total_rosters"], 10)


class SimulateOpponentPicksTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.merger, cls.players_db = _build_pool_players_db(("QB", "RB", "WR", "TE"))
        cls.league = dr.build_mock_league(teams=4, superflex=False, scoring="ppr", te_premium=False, dynasty=True)

    def test_stops_exactly_when_the_users_roster_is_on_the_clock(self):
        pick_order = ["1", "2", "3", "4"]
        picks = dr.simulate_opponent_picks(
            [], pick_order, my_roster_id="3", num_teams=4,
            merger=self.merger, players_db=self.players_db, league=self.league,
        )
        self.assertEqual(len(picks), 2)
        self.assertEqual([p["roster_id"] for p in picks], ["1", "2"])

    def test_does_nothing_when_the_user_is_already_on_the_clock(self):
        pick_order = ["1", "2", "3", "4"]
        picks = dr.simulate_opponent_picks(
            [], pick_order, my_roster_id="1", num_teams=4,
            merger=self.merger, players_db=self.players_db, league=self.league,
        )
        self.assertEqual(picks, [])

    def test_picks_are_all_distinct_players(self):
        # my_roster_id "99" never comes up, so this runs the full 3 rounds x 4 teams --
        # every one of build_available_pool's undrafted-only filtering has to actually work
        # across repeated calls, or the same top-ranked player would get "drafted" twice.
        pick_order = ["1", "2", "3", "4"] * 3
        picks = dr.simulate_opponent_picks(
            [], pick_order, my_roster_id="99", num_teams=4,
            merger=self.merger, players_db=self.players_db, league=self.league,
        )
        self.assertEqual(len(picks), 12)
        drafted_ids = [p["player_id"] for p in picks]
        self.assertEqual(len(drafted_ids), len(set(drafted_ids)))

    def test_does_not_mutate_the_input_picks_list(self):
        pick_order = ["1", "2", "3", "4"]
        original: list[dict] = []
        dr.simulate_opponent_picks(
            original, pick_order, my_roster_id="3", num_teams=4,
            merger=self.merger, players_db=self.players_db, league=self.league,
        )
        self.assertEqual(original, [])

    def test_stops_at_the_end_of_the_draft_if_the_user_has_no_more_picks(self):
        pick_order = ["2", "3", "4", "1"]  # user (roster 1) only picks last
        picks = dr.simulate_opponent_picks(
            [], pick_order, my_roster_id="99", num_teams=4,  # not even in this draft
            merger=self.merger, players_db=self.players_db, league=self.league,
        )
        self.assertEqual(len(picks), 4)


class CalibrationConstantsDoNotDriftSilentlyTests(unittest.TestCase):
    """Mutation testing found these three constants could be changed to a materially
    different value with the entire 963-test suite still green. That is not an argument for
    any particular value -- it is that nothing recorded what the current one BUYS, so a
    later edit could not tell a deliberate retune from an accident. Each test below pins a
    consequence, not the number.
    """

    def test_two_empty_dedicated_slots_is_not_yet_maximum_urgency(self):
        # need_bonus = min(PER_DEDICATED_SLOT * empty + PER_FLEX_SHARE * flex, MAX). With
        # PER_DEDICATED_SLOT at 4.0 against a MAX of 12.0, the cap is reached only by a
        # position group that is genuinely THREE deep and completely empty; two empty slots
        # still leaves headroom, so "very urgent" and "maximally urgent" stay distinguishable.
        # Doubling PER_DEDICATED_SLOT silently collapses that: two empty slots saturate the
        # cap and every deeper shortage becomes indistinguishable from it.
        #
        # No FLEX slot here on purpose, so flex_share is 0 and the dedicated term is the only
        # thing under test.
        league = {
            "roster_positions": ["QB", "RB", "RB", "WR", "TE", "BN", "BN", "BN"],
            "total_rosters": 12, "settings": {"type": 2}, "scoring_settings": {},
        }
        merger, db = _build_pool_players_db(("QB", "RB", "WR", "TE"))
        board = dr.compute_draft_board(
            merger, db, [], my_roster_id="1", league=league, mode="balanced",
        )
        rbs = [r for r in board if r["position"] == "RB"]
        self.assertTrue(rbs, "no RB on the board")
        need = rbs[0]["need_bonus"]
        self.assertGreater(need, 0.0, "two empty dedicated RB slots must create real demand")
        self.assertLess(
            need, dr.NEED_BONUS_MAX,
            "two empty dedicated slots reached the need_bonus cap -- nothing distinguishes "
            "them from a three-deep empty position group any more",
        )

    def test_auto_mode_switches_to_upside_exactly_at_the_documented_round(self):
        # The boundary itself is a calibration decision (see UPSIDE_MODE_DEFAULT_ROUND's own
        # comment). What must not happen is it moving without anyone noticing: this is the
        # round where the board's whole scoring formula changes, and a draft that crosses it
        # earlier than intended silently switches every remaining pick to upside-only scoring.
        # The literal is deliberate -- change it here, on purpose, or not at all.
        self.assertEqual(dr.UPSIDE_MODE_DEFAULT_ROUND, 15)
        merger, db = _build_pool_players_db(("QB", "RB", "WR", "TE"))
        league = {
            "roster_positions": ["QB", "RB", "RB", "WR", "WR", "TE", "FLEX"] + ["BN"] * 13,
            "total_rosters": 8, "settings": {"type": 2}, "scoring_settings": {},
        }

        def board_mode(round_no):
            # round_no is the round BEING DECIDED, so the board it is given has the
            # PRECEDING rounds complete -- round 15 is decided off 14 finished rounds, not
            # 15. This fixture used to build 8 * round_no picks and call that round_no,
            # which is the same off-by-one the board itself carried: reading the count of
            # completed rounds as the current round. Both are corrected together; the claim
            # the two assertions below make is unchanged.
            picks = [
                {"pick_no": i + 1, "round": i // 8 + 1, "roster_id": str(i % 8 + 1), "player_id": pid}
                for i, pid in enumerate(list(db)[:8 * (round_no - 1)])
            ]
            rows = dr.compute_draft_board(
                merger, db, picks, my_roster_id="1", league=league, mode="auto",
            )
            return rows[0]["mode"] if rows else None

        self.assertEqual(board_mode(dr.UPSIDE_MODE_DEFAULT_ROUND - 1), "balanced")
        self.assertEqual(board_mode(dr.UPSIDE_MODE_DEFAULT_ROUND), "upside")

    def test_the_superflex_slot_goes_to_a_qb_the_large_majority_of_the_time(self):
        # SUPER_FLEX_QB_SHARE splits the SUPER_FLEX slot's demand between QB and the other
        # flex-eligible positions. Halving it survived the suite, and it is exactly the
        # number M1's cliff-anchored QB replacement rests on: QB starter demand in a
        # superflex league sets where replacement lands, which sets every QB's VOR.
        # The claim being pinned is the one the constant's own comment makes -- the slot is
        # filled by a QB the LARGE majority of the time, not close to a coin flip. #178
        # derived that majority as the WHOLE slot (1.000 in both SF formats, both yardsticks),
        # but #184 found the derived value cannot be APPLIED -- the startable floor pins the
        # superflex QB replacement level and this share only ever reaches RB/WR/TE -- so the
        # committed value stayed 0.85. This test deliberately pins the weaker "large majority"
        # claim, which both values satisfy, so it survives that argument being settled either
        # way and keeps finding a drift toward the even split.
        counts = dr.starter_slot_counts(["QB", "RB", "RB", "WR", "WR", "TE", "SUPER_FLEX"])
        qb_share_of_the_superflex_slot = counts["QB"] - 1.0
        self.assertGreater(
            qb_share_of_the_superflex_slot, 0.75,
            "the SUPER_FLEX slot stopped being a predominantly-QB slot",
        )
        # ...and the remainder really does go to the other eligible positions, rather than
        # being dropped on the floor.
        non_qb = sum(counts.get(p, 0.0) for p in ("RB", "WR", "TE"))
        self.assertAlmostEqual(non_qb, 5.0 + (1.0 - qb_share_of_the_superflex_slot), places=6)

    def test_the_narrowed_field_is_wide_enough_to_measure_a_standout_against(self):
        # DEFAULT_NARROW_COUNT feeds pick_necessity's standout component, which is a margin
        # over the best OTHER candidate. Shrinking it to 2 survived the suite, but it makes
        # "stands out from the field" a comparison against a single alternative, which is a
        # different and much weaker claim than the one necessity reports.
        self.assertGreaterEqual(ps.DEFAULT_NARROW_COUNT, 5)

    def test_the_horizon_error_bar_spans_a_plausible_positional_run(self):
        # horizon_sensitivity is the floor's error bar: how far it moves across
        # +/-HORIZON_SENSITIVITY_WINDOW ranks. Its own docstring names the mechanism that
        # moves it -- "consumption is exactly the quantity a positional run shifts by that
        # much" -- so the window has to be at least as wide as a run this engine will
        # actually detect, or the error bar cannot represent the event it exists to model.
        self.assertGreaterEqual(dr.HORIZON_SENSITIVITY_WINDOW, ds.RUN_LOOKBACK)

    def test_the_weekly_to_season_factor_is_the_length_of_an_nfl_season(self):
        # Not a tuning knob: every NFL team plays exactly 17 games, and this constant exists
        # to turn Sleeper's WEEKLY projection into a season-equivalent so it shares a scale
        # with Draft Sharks' season numbers. Any other value silently rescales every
        # Sleeper-sourced projection -- which today means the entire K and DST pool -- against
        # an offensive pool that was never rescaled, reintroducing exactly the cross-source
        # unit mismatch this conversion exists to remove.
        self.assertEqual(dr.SLEEPER_WEEKLY_TO_SEASON_FACTOR, 17)


class EveryBasisLabelHasTheQuantityItDescribesTests(unittest.TestCase):
    """#166. A basis column explains how a NUMBER was produced. Where no number was produced it
    has nothing to explain, and a label that speaks anyway asserts a production that did not
    happen.

    MEASURED, before this existed: on a HEAVY_IDP opening board, 76 of 340 rows (LB 29, DL 24,
    DB 23) carried horizon_basis="imputed" beside horizon_floor=None and waiting_cost=None --
    and draft_board_ui renders "That floor is an estimate: ... the average of the positions that
    still can be measured is assumed for it" on exactly that value. Zero of the 76 carried
    APPETITE_UNAVAILABLE, which already existed and is the honest answer.

    The cause was two functions with different coverage domains, one labelling the other's
    output: positional_bench_appetite_basis answers "could this position's decay rate be
    measured", horizon_replacement answers "is there a floor here at all". IDP answers no to both
    but only the first produces a label.

    WHY IT NEEDS AN IDP LEAGUE. Every offensive-only format is all-measured AND all-floored, so
    the pairing holds vacuously there -- checked directly across three states of a real 10T_ppr
    draft (264 / 194 / 125 rows): zero rows with any of these quantities absent, so zero
    violations possible. A version of this test written against an offensive board would pass
    forever without ever exercising the property. It takes IDP to make the domains diverge."""

    @classmethod
    def setUpClass(cls):
        cls.merger, cls.players_db = _build_pool_players_db()

    #: basis column -> the quantity whose production it explains.
    #:
    #: identity_basis is deliberately ABSENT, and the exclusion is a ruling rather than an
    #: oversight: it records the provenance of the row's IDENTITY (which match path produced
    #: this player, and whether it was verified -- #107), not the production of a number. Its
    #: partner is the row's own existence, and every row on a board exists by construction, so
    #: pairing it here would assert a property that cannot fail.
    PAIRS = (("horizon_basis", "horizon_floor"),
             ("replacement_basis", "universal_value"),
             ("depth_basis", "depth_exposure"))

    def _board(self):
        return dr.compute_draft_board(
            self.merger, self.players_db, [], my_roster_id="99", league=LIGHT_IDP_LEAGUE,
            mode="balanced",
        )

    def test_no_row_carries_a_basis_label_for_a_quantity_it_does_not_have(self):
        board = self._board()
        self.assertGreater(len(board), 50, "vacuous: no real board to check")
        for basis, quantity in self.PAIRS:
            with self.subTest(basis=basis):
                offenders = [r for r in board
                             if r.get(quantity) is None
                             and r.get(basis) not in (None, dr.APPETITE_UNAVAILABLE,
                                                      lo.EXPOSURE_NOT_APPLICABLE)]
                self.assertEqual(
                    [(r["position"], r["name"], r.get(basis)) for r in offenders[:3]], [],
                    f"{basis} explains how {quantity} was produced, and {len(offenders)} row(s) "
                    f"carry it where {quantity} is absent",
                )

    def test_the_idp_rows_that_have_no_floor_say_unavailable_rather_than_imputed(self):
        """The specific regression, named. Not folded into the sweep above because a sweep that
        went vacuous would still pass, and this states the actual measured population.

        AND IT WENT VACUOUS, WHICH IS THE GUARD EARNING ITS KEEP. `#474` gave every IDP row a
        `proj_3yr`, so no row on this league's board had a missing floor and the
        `assertGreater(len(floorless), 0)` above fired with "vacuous: this league produced no
        floorless rows". It reported that instead of passing on an empty list -- which is the
        whole reason this test is separate from the sweep. The floorless population is BUILT
        now (`blind_one_position`), on its own merger so the class's other tests keep reading
        the unmodified board."""
        merger, players_db = _build_pool_players_db()
        for _position in ("DL", "LB", "DB"):
            blind_one_position(merger, _position)
        board = dr.compute_draft_board(
            merger, players_db, [], my_roster_id="99", league=LIGHT_IDP_LEAGUE, mode="balanced")
        floorless = [r for r in board if r.get("horizon_floor") is None]
        self.assertGreater(len(floorless), 0,
                           "vacuous: this league produced no floorless rows, so the property "
                           "under test was never exercised")
        self.assertEqual(
            sorted({str(r.get("horizon_basis")) for r in floorless}), [dr.APPETITE_UNAVAILABLE])

    def test_a_row_that_HAS_a_floor_still_reports_a_real_appetite_basis(self):
        """Non-vacuity in the other direction: forcing every row to 'unavailable' would satisfy
        both tests above while destroying the signal. The floored rows must still discriminate."""
        board = self._board()
        floored = [r for r in board if r.get("horizon_floor") is not None]
        self.assertGreater(len(floored), 50, "vacuous: no floored rows")
        bases = {str(r.get("horizon_basis")) for r in floored}
        self.assertTrue(
            bases & {dr.APPETITE_MEASURED, dr.APPETITE_IMPUTED},
            f"floored rows report only {bases} -- the appetite basis has stopped saying anything",
        )


SUPERFLEX_LEAGUE = {
    "roster_positions": ["QB", "RB", "RB", "WR", "WR", "TE", "FLEX", "SUPER_FLEX"] + ["BN"] * 7,
    "total_rosters": 12, "settings": {"type": 2},
}


class WhereTheAbsenceContractIsReachableTests(unittest.TestCase):
    """#165. Unpriced rows live at ONE position in ONE league shape, and several write-ups in
    this register -- including my own first two probes -- reasoned about them somewhere else.

    `_fill_omitted_from_anchor` fills every position `replacement_levels` omitted for EXHAUSTED
    DEMAND from the pre-draft anchor, and pointedly refuses to fill the one the
    `startable_floors` branch declined. `startable_floors` is set in exactly one place: QB, when
    SUPER_FLEX is in roster_positions. So `universal_value` is None only at QB, only in a
    superflex league, and only once no remaining QB clears `qb_startable_floor`.

    MEASURED before this existed. HEAVY_IDP, LIGHT_IDP, 10T_ppr and 12T_ppr carry ZERO unpriced
    rows -- on the opening board and at every depth of a full draft's consumption (216 and 132
    picks). In a 12-team superflex the floor is 163.5, 28 of 39 QBs clear it, and draining 27
    leaves 0 unpriced while draining 28 leaves 11. The battery agrees from the other side: all
    33 formats report "every player priced" -- though see #170: that battery line measures
    against the PRE-DRAFT ruler and is 0 by construction, so it corroborates nothing here. The
    knife-edge below stands on its own.

    WHAT THIS PREVENTS, stated against the over-hardening rule. Not "the implementation should
    stay as written". The demonstrated failure is reasoning about the absence contract against a
    population that does not contain it: #165's own write-up and #168's both located unpriced
    players in IDP formats, where the trade_value fallback prices every row, and the conclusions
    drawn there were about nothing. Anchoring the declined branch would make the contract
    unreachable and every absence test below it vacuous; widening absence to another position
    would move the population out from under the register's conclusions without saying so.

    MUTATION-CHECKED 5 of 6, and the sixth is stated rather than hidden. Caught: anchoring the
    declined floor (2 tests), dropping the not-missing early return, never setting
    startable_floors, an anchor that fills nothing, and replacement_levels declining every
    demand-ranked position (2 tests). NOT caught: an anchor that omits IDP positions from its
    COVERAGE. The reason is a real limit of reach, not an oversight -- in LIGHT_IDP no position
    is missing from replacement_levels in the first place, so the anchor is never asked to cover
    one and a hole in its coverage cannot show. Pinning that would need a league where a
    position's demand genuinely exhausts, which is a different fixture and a different finding."""

    @classmethod
    def setUpClass(cls):
        # Format FIRST, then the pool -- set_league_format reloads, so a players_db built
        # before it can describe a different export than the board is scored against.
        cls.merger = dm.DataMerger()
        cls.merger.set_league_format(
            {"scoring": "ppr", "superflex": True, "te_premium": False})
        proj, players_db, pid = cls.merger.projections, {}, 0
        for pos in ("QB", "RB", "WR", "TE", "DL", "LB", "DB"):
            sub = proj[proj["position"] == pos].sort_values("trade_value", ascending=False)
            for _, row in sub.iterrows():
                pid += 1
                parts = row["norm_name"].split()
                players_db[str(pid)] = {
                    "first_name": parts[0].upper(), "last_name": " ".join(parts[1:]).title(),
                    "position": pos, "fantasy_positions": [pos], "team": row.get("team"),
                }
        cls.players_db = players_db

    def _board(self, league, picks=()):
        return dr.compute_draft_board(self.merger, self.players_db, list(picks),
                                      my_roster_id="99", league=league, mode="balanced")

    def test_the_anchor_fills_exhausted_demand_and_never_the_declined_floor(self):
        """The branch rule itself, in isolation. WR was omitted because its demand ran out and
        is anchorable; QB was omitted because nobody cleared its floor, which is a different
        claim -- "there is no startable replacement here" -- and anchoring it would answer a
        question the engine deliberately declined."""
        levels = {"RB": 100.0}
        filled = dr._fill_omitted_from_anchor(
            levels, {"QB", "RB", "WR"}, {"QB": 163.5},
            lambda: {"QB": 150.0, "WR": 90.0},
        )
        self.assertEqual(filled, {"WR"})
        self.assertEqual(levels, {"RB": 100.0, "WR": 90.0})
        self.assertNotIn(
            "QB", levels,
            "the startable_floors branch declined QB; anchoring it would convert 'no startable "
            "replacement exists' into a price, which is the conflation replacement_levels "
            "returns None to avoid",
        )

    def test_no_anchor_is_built_when_nothing_was_omitted(self):
        """Guards the cost, which is the reason the early return exists: building the pre-draft
        anchor is a second full pool construction (~544ms)."""
        built = []

        def _anchor():
            built.append(1)
            return {"QB": 150.0}

        filled = dr._fill_omitted_from_anchor({"QB": 1.0}, {"QB"}, None, _anchor)
        self.assertEqual((filled, built), (set(), []))

    def test_a_league_without_superflex_prices_every_row(self):
        """The negative half, and the one that makes the register's IDP reasoning checkable:
        with no SUPER_FLEX there is no startable floor, so every position replacement_levels
        omits is anchorable and nothing can go unpriced."""
        board = self._board(LIGHT_IDP_LEAGUE)
        self.assertGreater(len(board), 50, "vacuous: no real board to check")
        # Scoped to rows that HAD something to price. Since #193 there is a second, entirely
        # independent route to unpriced -- a player admitted on evidence he is real, with no
        # number attached -- and it has nothing to do with startable floors. Counting those
        # here would not make the check stricter; it would make it a different check, and the
        # class's subject is what the FLOOR does. The no-number arm is pinned separately by
        # TradeValueAnchorBranchTests, and is excluded by its own label rather than by a
        # value test, so a floor-induced absence can never hide inside this filter.
        priceable = [r for r in board if r["bpa_source"] != dr.NO_PRICEABLE_INPUT]
        self.assertGreater(len(priceable), 50, "vacuous: nothing priceable on this board")
        unpriced = [r for r in priceable if r.get("universal_value") is None]
        self.assertEqual(
            [(r["position"], r["name"]) for r in unpriced[:5]], [],
            f"{len(unpriced)} priceable row(s) unpriced in a league with no startable floor",
        )

    def test_superflex_qb_goes_unpriced_only_once_none_clears_the_floor(self):
        """The knife-edge, which is also this class's non-vacuity proof: the same predicate that
        reports zero above reports a real population here, so the zeros are a measurement and
        not a broken check."""
        floor = dr.qb_startable_floor(self.merger)
        self.assertIsNotNone(floor, "vacuous: no QB startable floor, so the branch never runs")

        opening = self._board(SUPERFLEX_LEAGUE)
        qbs = sorted((r for r in opening if r["position"] == "QB"),
                     key=lambda r: r.get("projected_points") or -1.0, reverse=True)
        clearing = [r for r in qbs if (r.get("projected_points") or -1.0) >= floor]
        self.assertGreater(len(clearing), 1, "vacuous: fewer than two QBs clear the floor")
        # Priceable rows only -- see the sibling test above for why the no-number arm (#193)
        # is a different question than the startable floor's.
        self.assertEqual([r["name"] for r in opening
                          if r.get("universal_value") is None
                          and r["bpa_source"] != dr.NO_PRICEABLE_INPUT], [],
                         "the opening board should price every priceable row")

        def _drain(n):
            picks = [{"player_id": str(r["player_id"]), "roster_id": "1"} for r in qbs[:n]]
            return [r for r in self._board(SUPERFLEX_LEAGUE, picks)
                    if r.get("universal_value") is None
                    and r["bpa_source"] != dr.NO_PRICEABLE_INPUT]

        one_left = _drain(len(clearing) - 1)
        none_left = _drain(len(clearing))
        self.assertEqual(
            [(r["position"], r["name"]) for r in one_left[:3]], [],
            "one QB still clears the floor, so QB still has a replacement level",
        )
        self.assertGreater(
            len(none_left), 0,
            "with no QB left above the floor, replacement_levels declines QB and the anchor "
            "refuses to fill it -- the rows below must be unpriced, not priced against a "
            "fabricated level",
        )
        self.assertEqual(
            sorted({r["position"] for r in none_left}), ["QB"],
            "absence must stay confined to the position whose floor was declined",
        )


if __name__ == "__main__":
    unittest.main()
