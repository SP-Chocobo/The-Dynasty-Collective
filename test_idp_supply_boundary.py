"""#51, the IDP hostile-domain pass -- AND ITS SUPPLY DEFECT IS CLOSED. `#474` is the close.

This module was written because IDP is the one position family where this app's data sources
behave differently from everywhere else, and every valuation decision was designed against
offense. The pass found no arithmetic defect. It found a SUPPLY defect, and the supply arrived.

WHAT THE FILE USED TO STATE, measured against the then-committed baseline:

  * The vendor projected 0 of 415 IDP players -- not few, zero, for `projection` and `proj_3yr`
    alike -- against 264 of 280 offensive players.
  * It published a trade value for 76 of 415 (18%), against 94% of offense.
  * So the pool admitted 76 IDP players; 339 were matched and numberless.
  * League-wide IDP STARTER demand in `IDP_LEAGUE` is 84. Admitted supply was 76. DB came in at
    23 against 24, BELOW its own slot demand, before a single bench spot.
  * Simulated over 20 rounds, DB exhausted in round 14 and DL and LB in round 15, with 8 of the
    84 IDP starter slots unfillable by anyone. The board did not run out of PRICES; it ran out
    of ROWS.

WHAT IS TRUE NOW, same fixture, same league, measured 2026-12-29:

  | | then | now |
  |---|---|---|
  | IDP universe | 421 | **438** |
  | carrying `projection` | 0 | **438** |
  | carrying `trade_value` | 76 (18%) | 131 (30%) |
  | matched but numberless | 345 | **0** |
  | priced supply (DL/LB/DB) | 76 (24/29/23) | **438 (170/96/172)** |
  | supply / starter demand | 0.90x | **5.21x** |
  | the IDP pricing anchor | `position_relative_trade_value_vor`, confidence 35 | `points_vor_draftsharks`, confidence **80** |

THE REMEDY WAS NOT THE ONE THIS FILE PREDICTED, AND THAT IS THE PART WORTH KEEPING. It said:
"The real remedy is an INPUT, not a code change: live Sleeper IDP projections, scored through
this league's own scoring_settings... It is unreachable from this environment -- see #88 and
#120, both blocked on network access -- so acquiring the input is the scheduled work." The
input that arrived was neither Sleeper nor a network call: the SAME paid vendor publishes a
CSV export of the SAME tool carrying `1yr. Proj` and `3yr. Proj` on every row, and the owner
downloaded it. The absence was the PDF parser's, not the vendor's. Sleeper still contributes
0 IDP season points, so the sentence above was right that the data had to come from outside
and wrong about where outside was.

WHAT IS NOT CLOSED. `#474c` records the question this opens rather than settles: IDP is now
priced on a ONE-YEAR points projection where it used to be priced on a THREE-YEAR dynasty
value, and in a dynasty league the 3-year outlook is carried only by `time_horizon_adj`, which
is clamped at +/-10. That is a valuation question with an owner in it, not a supply one.

WHAT THIS FILE PINS. The numbers above, in the direction that matters: these tests fail if IDP
supply ever changes, in either direction. The old docstring said "a source landing real IDP
points is good news that should still stop the build and be read, not absorbed silently" --
it stopped the build on all seven of these tests and this is the reading. The inverted
assertions keep both directions: supply falling back under its own starter demand fails, and
so does the exact count drifting, because an inequality alone would let the pool shrink most
of the way back while still passing.
"""

import collections
import unittest

import data_merger as dm
import draft_room as dr
from player_universe import player_name, player_position
from run_idp_draft_validation import IDP_LEAGUE, _build_pool_players_db

IDP = ("DL", "LB", "DB")
# The finer vendor codes are real IDP positions too -- see data_merger.IDP_POSITIONS for why
# _position_group has to recognise both schemes.
IDP_ANY = ("DL", "LB", "DB", "DE", "DT", "S", "CB", "EDGE")
OFFENSE = ("QB", "RB", "WR", "TE")


class IDPSourceCoverageTests(unittest.TestCase):
    """What the committed sources actually carry at IDP, before any board is built."""

    @classmethod
    def setUpClass(cls):
        cls.merger = dm.DataMerger()
        cls.proj = cls.merger.projections

    def _slice(self, positions):
        return self.proj[self.proj["position"].isin(positions)]

    def test_every_committed_idp_row_now_carries_a_point_projection(self):
        # THIS TEST WAS test_no_committed_source_projects_a_single_idp_player, removed and
        # renamed at #474, and it asserted the two counts below were ZERO. Its message --
        # "the IDP universe moved; re-read this whole module" -- is what fired, and re-reading
        # the module is what #474 did. The vendor's CSV export of the same tool carries
        # `1yr. Proj` and `3yr. Proj` on every row it publishes; the old absence was the PDF
        # parse's, not the vendor's.
        #
        # STILL EXACT NUMBERS RATHER THAN INEQUALITIES, for the reason the old comment gave:
        # the #52 phase 1.1 identity repair moved this count by exactly six, and an inequality
        # would have absorbed that silently. Same discipline, opposite claim.
        idp = self._slice(IDP)
        self.assertEqual(len(idp), 438, "the IDP universe moved; re-read this whole module")
        self.assertEqual(int(idp["projection"].notna().sum()), 438)
        self.assertEqual(int(idp["proj_3yr"].notna().sum()), 438)

    def test_offense_and_kdst_are_projected_which_is_what_makes_idp_the_outlier(self):
        """Non-vacuity. Without this, "zero projections" could be a broken column read."""
        offense = self._slice(OFFENSE)
        self.assertGreater(offense["projection"].notna().sum(), 0.9 * len(offense))
        kdst = self._slice(("K", "DEF"))
        self.assertEqual(kdst["projection"].notna().sum(), len(kdst))

    def test_idp_prices_on_points_now_and_the_dynasty_value_is_the_sparse_column(self):
        """THE OLD NAME OF THIS TEST STATED THE OLD WORLD IN ITS OWN WORDS -- it was
        test_the_trade_value_branch_is_the_only_idp_pricing_path_and_it_covers_18_percent,
        removed at #474. Both halves of that sentence are now false: the trade_value branch is
        not the only IDP pricing path, it is NO IDP pricing path (measured: 438 of 438 priced
        IDP rows carry `points_vor_draftsharks`), and the 18% is 30%.

        WHAT IS SPARSE NOW IS THE DYNASTY VALUE, NOT THE POINTS, and that is a deliberate
        property rather than a gap: #465c truncates `trade_value` at zero, so the 307 rows the
        vendor prices below zero carry no value and a real projection. #474b has the
        measurement on why the ROW is kept -- the owner's league starts 160 defenders and
        dropping those rows priced only 114 of them."""
        idp = self._slice(IDP)
        self.assertEqual(int(idp["trade_value"].notna().sum()), 131)
        self.assertEqual(int(idp["projection"].notna().sum()), len(idp),
                         "every IDP row must carry the quantity IDP is now priced on")
        offense = self._slice(OFFENSE)
        # THIS ASSERTED `> 0.9` AT `#474d` AND `#476` MADE IT 0.744 -- MY OWN TEST, ONE ITEM
        # LATER. The 0.9 was inherited from `#51`'s framing, where offense's 94% coverage is
        # "what makes 18% a gap rather than a norm". That contrast was between a vendor who
        # priced all of offense and one who priced a fifth of IDP. It is now between two halves
        # of the pool truncated THE SAME WAY, so a share is no longer the comparison: offense
        # withholds 143-160 of 394 and IDP 307 of 438, both at the vendor's own zero crossing.
        #
        # The reference line that survives is the one that still means something -- offense is
        # priced MORE DENSELY than IDP by the vendor's cross-positional scale, which is `#51`'s
        # actual observation and is independent of where either file is cut. Asserted as a
        # relationship rather than a level, which is the shape `#465c` recommended for exactly
        # this reason: "asserting the relationship does not rot when the provider updates".
        offense_share = offense["trade_value"].notna().sum() / len(offense)
        idp_share = idp["trade_value"].notna().sum() / len(idp)
        self.assertGreater(offense_share, idp_share,
                           f"offense ({offense_share:.3f}) is no longer priced more densely "
                           f"than IDP ({idp_share:.3f}) -- the vendor's cross-positional scale "
                           f"has changed shape, which is the premise #51 rests on")
        self.assertEqual(int(offense["projection"].notna().sum()), len(offense),
                         "an offensive row lost its point projection -- that is the quantity "
                         "both halves of the pool are now priced on")

    def test_external_values_carries_idp_ranks_and_no_idp_values_at_all(self):
        """The reason external_values is not a latent fix. A rank is not a value, and admitting
        one as a value is the cross-register laundering #61/#70 removed."""
        ev = self.merger.external_values
        idp_rows = ev[ev["position"].isin(IDP_ANY)]
        self.assertGreater(len(idp_rows), 300, "precondition: there ARE IDP rows here")
        self.assertEqual(int(idp_rows["value_1qb"].notna().sum()), 0)
        self.assertEqual(int(idp_rows["value_2qb"].notna().sum()), 0)
        self.assertGreater(int(idp_rows["rank"].notna().sum()), 0,
                           "they carry a rank -- which is exactly the thing not to admit")


class IDPPoolAdmissionTests(unittest.TestCase):
    """Why 339 of 415 never reach the board, and why the answer is 'source coverage'."""

    @classmethod
    def setUpClass(cls):
        cls.merger = dm.DataMerger()
        cls.players_db = _build_pool_players_db(cls.merger)

    def test_every_dropped_idp_player_matched_a_record_that_was_simply_empty(self):
        """Identity vs coverage, and they have different remedies. If these were unmatched, the
        fix would be at the name boundary (#82's territory). They are matched and numberless, so
        the fix is a data source."""
        tally = collections.Counter()
        for player_id, info in self.players_db.items():
            position = player_position(info)
            if position not in IDP:
                continue
            match = self.merger.merge_player(
                player_name(info, player_id), position=position, team=info.get("team"))
            if not match.get("matched"):
                tally["unmatched"] += 1
            elif match.get("trade_value") is None and match.get("projection") is None:
                tally["matched_but_numberless"] += 1
            else:
                tally["admitted"] += 1
        self.assertEqual(tally["unmatched"], 0,
                         "an identity failure appeared -- that is a DIFFERENT defect from this one")
        # WAS 345 MATCHED-BUT-NUMBERLESS AND 76 ADMITTED. #474 took that to 0 and 438: every
        # IDP row the vendor publishes now carries a number, so there is no numberless
        # population left to count. The unmatched assertion above is the one that still earns
        # its keep in both directions -- it separates an identity failure from a coverage one,
        # and those have different remedies whichever way the coverage goes.
        self.assertEqual(tally["matched_but_numberless"], 0)
        self.assertEqual(tally["admitted"], 438)


class IDPSupplyNowFillsTheLeagueTests(unittest.TestCase):
    """THE FINDING THIS CLASS EXISTED TO STATE IS CLOSED, AND THE CLASS IS KEPT TO DEFEND THE
    CLOSE. It was IDPSupplyCannotFillTheLeagueTests and its subject was that admitted supply
    sat BELOW the league's own starting-lineup demand -- 76 priced against 84 slots, a ratio
    of 0.90. #474 landed the vendor's own IDP point projection and the ratio is 5.21.

    The module docstring asked for exactly this and said what to do about it: "A source landing
    real IDP points is good news that should still stop the build and be read, not absorbed
    silently." It stopped the build on all seven tests here, and this is the reading."""

    @classmethod
    def setUpClass(cls):
        cls.merger = dm.DataMerger()
        cls.players_db = _build_pool_players_db(cls.merger)
        cls.board = dr.compute_draft_board(
            cls.merger, cls.players_db, [], my_roster_id="1", league=IDP_LEAGUE, mode="balanced")
        # PRICED supply, not admitted supply -- the two stopped being the same thing at #193.
        # A player is now admitted on evidence he is a real, currently relevant footballer (on
        # an NFL roster, or a rookie) rather than on evidence that someone published a number
        # for him, so the IDP field carries 415 admitted rows of which 76 can be priced. The
        # finding this class states has always been about the field the engine can RANK: a row
        # it cannot price cannot fill a starting slot in any recommendation it makes. Scoping
        # to priced reproduces every number in this class unchanged (76 total; LB 29, DL 24,
        # DB 23; offense 264), which is the evidence that the widening moved admission and left
        # the finding itself exactly where it was.
        cls.priced = [row for row in cls.board if row["final_score"] is not None]
        cls.supply = collections.Counter(
            row["position"] for row in cls.priced if row["position"] in IDP)
        slots = collections.Counter(p for p in IDP_LEAGUE["roster_positions"] if p != "BN")
        teams = IDP_LEAGUE["total_rosters"]
        cls.demand = {position: slots[position] * teams for position in IDP}
        # IDP_FLEX draws from the same three positions, so it is real demand on the same supply.
        cls.total_demand = sum(cls.demand.values()) + slots["IDP_FLEX"] * teams

    def test_the_admitted_idp_pool_now_fills_the_leagues_idp_starting_slots(self):
        """The inverted claim, pinned in BOTH directions. `assertGreater` alone would let the
        pool quietly shrink back toward the old shortfall as long as it stayed above 84, which
        is why the supply total is exact -- the same reason the old test pinned 76 rather than
        asserting a shortfall."""
        total_supply = sum(self.supply.values())
        self.assertEqual(total_supply, 438)
        self.assertEqual(self.total_demand, 84)
        self.assertGreater(total_supply, self.total_demand,
                           "supply fell back below demand -- the refresh regressed, or the "
                           "truncation was re-applied to the ROW (see #474b)")

    def test_every_idp_position_clears_its_own_slot_demand_with_margin(self):
        """DB was the position BELOW its own demand (23 against 24) and DL the one with zero
        margin (24 against 24). Both now clear it several times over. Per position rather than
        in aggregate, because an aggregate that clears can still hide one starved position --
        which is precisely how the old finding presented."""
        self.assertEqual(self.supply["DB"], 172)
        self.assertEqual(self.supply["DL"], 170)
        self.assertEqual(self.supply["LB"], 96)
        for position in IDP:
            with self.subTest(position=position):
                self.assertEqual(self.demand[position], 24)
                self.assertGreater(self.supply[position], self.demand[position],
                                   f"{position} fell back under its own starter demand")

    def test_offense_has_real_margin_in_the_same_league_so_this_is_not_a_pool_wide_bug(self):
        """Non-vacuity for the shortfall, and the contrast that makes it a finding rather than a
        fact about fantasy football. Same board, same call, same fixture, same league: offense
        clears its own starter demand 2.75x while IDP comes in at 0.90x. The pool is not
        globally thin; it is thin at exactly the position family no committed source projects."""
        offense_supply = sum(1 for row in self.priced if row["position"] in OFFENSE)
        slots = collections.Counter(p for p in IDP_LEAGUE["roster_positions"] if p != "BN")
        offense_demand = (sum(slots[p] for p in OFFENSE) + slots["FLEX"]) * IDP_LEAGUE["total_rosters"]
        # 264 before #52 phase 1.1 and 2 MORE after it, which is a net of two opposite effects
        # and worth stating because the number alone hides both. Four offensive players came
        # back (Jordan Love among them, a startable superflex QB the loader had been deleting
        # outright). Two did not, and the reason recorded here was WRONG -- see below.
        #
        # 266 -> 267 (MANDATE 2.3), AND THE OLD EXPLANATION IS WITHDRAWN. This comment used to
        # say the pool carried "two K Williams rows at the SAME position on the SAME club, which
        # no name, position or team test can split", so the contested-identity guard withheld the
        # one price belonging to exactly one of them -- "that refusal is the engine working, not a
        # shortfall". Measured at dc2de79, there were THREE rows named K Williams:
        #
        #     RB  LAR  fantasy_football_dynasty_rankings.csv   hint ""
        #     RB  LAR  te_premium_dynasty_rankings.csv         hint "RB"
        #     WR  NE   te_premium_dynasty_rankings.csv         hint "WR"
        #
        # The first two are ONE PLAYER from two files. They failed to collapse only because
        # `_identity_hint` was stamped per file, so the same man carried "" in one and "RB" in the
        # other and the dedup key saw two people. The guard was withholding a price from a player
        # who deserved one, and this comment had rationalised that as correct behaviour.
        #
        # 2.3 propagates the hint across files; the duplicate collapses, the surviving RB/LAR row
        # prices, and supply is 267. The WR/NE row is a different man and still stands apart. The
        # ratio claim below is what this test is actually about and is untouched either way.
        # 267 -> 293 (`#465d`), AND THE PIN IS RETIRED RATHER THAN BUMPED A FOURTH TIME. The
        # refreshed Draft Sharks exports price 26 more offensive players, which is the data
        # getting better; the three bumps above are the same literal being re-fitted to each
        # new baseline. The comment directly above this one already said where the content is:
        # "The ratio claim below is what this test is actually about and is untouched either
        # way." So the ratio is asserted and the count is not, because the count is a
        # measurement with a date and the ratio is the finding.
        #
        # THE BAR IS NOT INVENTED (`#56`). `offense_demand` is arithmetic from this league's
        # own roster_positions, so "offense clears its own starter demand more than twice over"
        # is a claim about the league, not a threshold chosen to fit a sample -- and it is the
        # claim that makes IDP's 0.90x a GAP rather than a norm. A silent collapse in offensive
        # coverage still fails here: at 2.0x the floor is 192 priced offensive players, and
        # this session measured what crossing it looks like (withholding negative trade values
        # took offense from >90% coverage to 74.4%, which camouflaged the IDP gap instead of
        # fixing it -- see `#465c`).
        self.assertEqual(offense_demand, 96,
                         "this league's own starter demand changed; the fixture moved, not "
                         "the finding")
        offense_ratio = offense_supply / offense_demand
        idp_ratio = sum(self.supply.values()) / self.total_demand
        self.assertGreater(
            offense_ratio, 2.0,
            f"offense no longer clears its own starter demand twice over: {offense_supply} "
            f"priced against {offense_demand} starters ({offense_ratio:.2f}x). Measured "
            f"2026-12-28 at 293/96 = 3.05x; if coverage has fallen, the IDP contrast below "
            f"is camouflaged rather than fixed")
        # WAS assertLess(idp_ratio, 1.0) -- the shortfall this whole module was written about.
        # #474 took it to 5.21x. The contrast the test is named for survives the inversion and
        # is worth keeping for it: the two position families are now within 2x of each other
        # (3.05x offense against 5.21x IDP) where they used to sit on opposite sides of 1.0.
        self.assertGreater(idp_ratio, 1.0,
                           f"IDP fell back under its own starter demand ({idp_ratio:.2f}x) -- "
                           f"#51's supply defect has reopened")

    def test_every_admitted_idp_row_is_priced_off_the_points_branch_and_says_so(self):
        """THE OLD NAME SAID "off the trade_value branch" and that was #51's whole premise --
        the trade_value branch IS the IDP path. #474 ended it: every priced IDP row now carries
        `points_vor_draftsharks` and confidence 80.0, the SAME anchor and the same grade as
        offense. That equality is the finding, and it is why this is still pinned: the board
        used to have to say IDP was priced on a weaker basis, and now it does not have to."""
        idp_rows = [row for row in self.priced if row["position"] in IDP]
        self.assertEqual(len(idp_rows), 438)
        self.assertEqual({row["bpa_source"] for row in idp_rows},
                         {"points_vor_draftsharks"})
        self.assertEqual({row["confidence"] for row in idp_rows}, {80.0})
        # The converse half, restated for the post-#193 contract: admission is no longer "we
        # have a number", so the invariant is not "every admitted row is priced" but "every row
        # that is NOT priced says exactly that, and never borrows a pricing branch's label".
        # AND THE ABSENCE ARM HAS TO BE BUILT NOW, for the reason #466 gives: this fixture's
        # players_db is reconstructed FROM merger.projections, so after #474 every row in it
        # carries a number and the unpriced population fell to zero. The guard below reported
        # that honestly rather than passing on an empty list. A defender the baseline cannot
        # price under ANY spelling is therefore added deliberately -- admitted on the "real
        # footballer" clause #193 widened admission to, priced by nothing.
        unpriceable_db = dict(self.players_db)
        unpriceable_db["idp_absence_fixture"] = {
            "first_name": "Zzqx", "last_name": "Unpriceable", "position": "LB",
            "fantasy_positions": ["LB"], "team": "FA", "years_exp": 0,
        }
        absence_board = dr.compute_draft_board(
            self.merger, unpriceable_db, [], my_roster_id="1", league=IDP_LEAGUE,
            mode="balanced")
        unpriced_idp = [row for row in absence_board
                        if row["position"] in IDP and row["final_score"] is None]
        self.assertGreater(len(unpriced_idp), 0,
                           "the deliberately unpriceable defender priced anyway, or never "
                           "reached the board -- either way the absence label is untested")
        self.assertEqual({row["bpa_source"] for row in unpriced_idp}, {dr.NO_PRICEABLE_INPUT})
        self.assertEqual({row["confidence"] for row in unpriced_idp}, {None})
        offense_rows = [row for row in self.priced if row["position"] in OFFENSE]
        self.assertEqual({row["bpa_source"] for row in offense_rows}, {"points_vor_draftsharks"})
        self.assertEqual({row["confidence"] for row in offense_rows}, {80.0})


if __name__ == "__main__":
    unittest.main()
