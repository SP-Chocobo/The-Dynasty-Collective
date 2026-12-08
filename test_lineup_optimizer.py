"""
Covers lineup_optimizer.py's real correctness bar: the assignment must be the actual optimum,
not a greedy approximation that happens to work on easy cases. Includes a constructed case
where a naive greedy assignment (fill each slot with its single best available player, in
descending value order) provably gets the WRONG total -- the exact trap multi-position
eligibility creates and the reason this module uses scipy's exact solver instead.
"""

import unittest

import lineup_optimizer as lo


def _slot(label, eligible):
    return {"slot_id": label, "eligible": set(eligible)}


def _player(pid, value, eligible):
    return {"id": pid, "value": value, "eligible": set(eligible)}


class OptimizeLineupTests(unittest.TestCase):
    def test_single_eligible_position_is_a_trivial_assignment(self):
        players = [_player("qb1", 90, {"QB"}), _player("qb2", 40, {"QB"})]
        slots = [_slot("QB_0", {"QB"})]
        result = lo.optimize_lineup(players, slots)
        self.assertEqual(result["total_value"], 90)
        self.assertEqual(result["assignments"][0]["player_id"], "qb1")
        self.assertEqual(result["benched"], ["qb2"])

    def test_ineligible_player_is_never_forced_into_a_slot(self):
        players = [_player("qb1", 90, {"QB"})]
        slots = [_slot("RB_0", {"RB"})]
        result = lo.optimize_lineup(players, slots)
        self.assertEqual(result["total_value"], 0)
        self.assertEqual(result["assignments"], [])
        self.assertEqual(result["benched"], ["qb1"])

    def test_greedy_by_value_would_get_this_wrong_but_the_optimizer_does_not(self):
        # Constructed so naive greedy (fill each slot with its single best-value eligible
        # player, in descending value order, no look-ahead) provably picks a WORSE total than
        # the true optimum. Player A (value 100) is eligible for both slots (RB/WR). Player B
        # (value 95) is WR-only. Player C (value 90) is RB-only. There's one WR slot and one
        # RB slot -- no flex, so this isn't a tie: greedy processes players by value
        # descending, assigns A to whichever slot it's considered for first (say WR, since
        # it's eligible there and A is the best overall), then B can't take WR (taken) and C
        # takes RB, leaving B benched -- total 100 + 90 = 190. The true optimum is A->RB,
        # B->WR (C benched) = 100 + 95 = 195, strictly better. Unlike the A/B-only case this
        # replaced, there is exactly ONE optimal assignment here, so asserting the specific
        # by-slot pairing is safe regardless of the solver's internal tie-breaking.
        players = [
            _player("A_both", 100, {"RB", "WR"}),
            _player("B_wr_only", 95, {"WR"}),
            _player("C_rb_only", 90, {"RB"}),
        ]
        slots = [_slot("WR_0", {"WR"}), _slot("RB_0", {"RB"})]
        result = lo.optimize_lineup(players, slots)
        self.assertEqual(result["total_value"], 195)
        by_slot = {a["slot_id"]: a["player_id"] for a in result["assignments"]}
        self.assertEqual(by_slot["WR_0"], "B_wr_only")
        self.assertEqual(by_slot["RB_0"], "A_both")
        self.assertEqual(result["benched"], ["C_rb_only"])

    def test_multi_eligible_player_can_unlock_a_higher_total_than_either_single_slot_alone(self):
        # The actual Travis-Hunter-shaped case: one WR/DB-eligible player, a full WR room,
        # and one open IDP_FLEX slot. His flexibility should let the optimizer use him at
        # IDP_FLEX (his only real opening) while a stronger WR takes the WR slot -- something
        # a single-position-bucketed player could never do.
        players = [
            _player("hunter", 70, {"WR", "DB"}),
            _player("elite_wr", 95, {"WR"}),
            _player("replacement_db", 20, {"DB"}),
        ]
        slots = [_slot("WR_0", {"WR"}), _slot("IDP_FLEX_0", {"DL", "LB", "DB"})]
        result = lo.optimize_lineup(players, slots)
        by_slot = {a["slot_id"]: a["player_id"] for a in result["assignments"]}
        self.assertEqual(by_slot["WR_0"], "elite_wr")
        self.assertEqual(by_slot["IDP_FLEX_0"], "hunter")
        self.assertEqual(result["total_value"], 95 + 70)

    def test_empty_players_or_slots_is_a_safe_no_op(self):
        self.assertEqual(lo.optimize_lineup([], [_slot("QB_0", {"QB"})])["total_value"], 0.0)
        self.assertEqual(lo.optimize_lineup([_player("a", 10, {"QB"})], [])["benched"], ["a"])


class MarginalLineupValueTests(unittest.TestCase):
    def test_marginal_value_is_the_lineup_delta(self):
        roster = [_player("qb1", 80, {"QB"})]
        candidate = _player("qb2", 95, {"QB"})
        result = lo.marginal_lineup_value(roster, candidate, roster_positions=["QB", "BN"])
        # Best lineup was 80 (qb1 starts); adding a better QB flips who starts, net +15.
        self.assertEqual(result["without_candidate"], 80)
        self.assertEqual(result["with_candidate"], 95)
        self.assertEqual(result["marginal_value"], 15)

    def test_a_bench_quality_candidate_adds_zero_marginal_value(self):
        roster = [_player("qb1", 80, {"QB"})]
        candidate = _player("qb2", 20, {"QB"})  # worse than the current starter, one slot only
        result = lo.marginal_lineup_value(roster, candidate, roster_positions=["QB", "BN"])
        self.assertEqual(result["marginal_value"], 0)


class EligibilityBonusTests(unittest.TestCase):
    def test_single_position_player_gets_exactly_zero_bonus(self):
        # Both calls (full eligibility vs. primary-only) solve an IDENTICAL problem for a
        # single-position player -- the bonus must be exactly 0, never a rounding artifact.
        roster = [_player("wr1", 90, {"WR"})]
        result = lo.eligibility_bonus(
            roster, candidate_id="wr2", candidate_value=85, candidate_full_eligible={"WR"},
            candidate_primary_position="WR", roster_positions=["WR", "WR", "FLEX", "BN"],
        )
        self.assertEqual(result["eligibility_bonus"], 0.0)

    def test_multi_eligible_player_gets_a_real_positive_bonus_when_it_unlocks_a_scarce_slot(self):
        # A full WR room (no WR/FLEX opening) but an empty IDP_FLEX slot -- a WR/DB-eligible
        # player can fill that IDP_FLEX opening; a WR-only player of identical value could not.
        roster = [
            _player("wr_a", 90, {"WR"}), _player("wr_b", 85, {"WR"}), _player("wr_c", 80, {"WR"}),
        ]
        roster_positions = ["WR", "WR", "FLEX", "IDP_FLEX", "BN"]
        result = lo.eligibility_bonus(
            roster, candidate_id="hunter", candidate_value=70,
            candidate_full_eligible={"WR", "DB"}, candidate_primary_position="WR",
            roster_positions=roster_positions,
        )
        self.assertGreater(result["eligibility_bonus"], 0.0)
        self.assertEqual(result["marginal_value_primary_position_only"], 0.0, "WR-only, he shouldn't crack an already-full WR/FLEX room")
        self.assertEqual(result["marginal_value_full_eligibility"], 70.0, "DB eligibility should let him fill the open IDP_FLEX slot")

    def test_fast_path_for_single_position_players_still_reports_a_real_marginal_value(self):
        # candidate_full_eligible == {primary position} takes the short-circuit branch inside
        # eligibility_bonus (skips solving the assignment problem twice for an already-known
        # zero bonus) -- this must still report the real marginal value, not a stubbed 0.
        roster = [_player("qb1", 80, {"QB"})]
        result = lo.eligibility_bonus(
            roster, candidate_id="qb2", candidate_value=95, candidate_full_eligible={"QB"},
            candidate_primary_position="QB", roster_positions=["QB", "BN"],
        )
        self.assertEqual(result["eligibility_bonus"], 0.0)
        self.assertEqual(result["marginal_value_full_eligibility"], 15.0)
        self.assertEqual(result["marginal_value_primary_position_only"], 15.0)

    def test_bonus_is_zero_when_the_flexible_slot_is_already_taken(self):
        # Same player, but the IDP_FLEX slot is already filled by someone else on the roster
        # -- his DB eligibility shouldn't manufacture value that isn't actually there.
        roster = [
            _player("wr_a", 90, {"WR"}), _player("wr_b", 85, {"WR"}), _player("wr_c", 80, {"WR"}),
            _player("db_starter", 60, {"DB"}),
        ]
        roster_positions = ["WR", "WR", "FLEX", "IDP_FLEX", "BN"]
        result = lo.eligibility_bonus(
            roster, candidate_id="hunter", candidate_value=50,
            candidate_full_eligible={"WR", "DB"}, candidate_primary_position="WR",
            roster_positions=roster_positions,
        )
        self.assertEqual(result["eligibility_bonus"], 0.0)


class SlotAlternativesTests(unittest.TestCase):
    """`#384` — "other valid options, at what cost", which is the owner's standing rule and
    the thing nothing in this repo computed until now.

    The correctness bar is that the cost is EXACT, not an estimate and not a comparison of one
    player's value against another's. Displacing a starter reshuffles every flex slot behind
    him, so `olave.value - doubs.value` is the wrong number; the right one is the difference
    between two solved lineups. These tests check that against an independently re-solved
    lineup rather than against this function's own arithmetic.
    """

    POSITIONS = ["QB", "RB", "RB", "WR", "WR", "TE", "FLEX", "BN", "BN"]

    def _roster(self):
        return [
            _player("qb1", 29.0, {"QB"}), _player("qb2", 15.0, {"QB"}),
            _player("rb1", 95.0, {"RB"}), _player("rb2", 42.0, {"RB"}),
            _player("wr1", 52.0, {"WR"}), _player("wr2", 24.0, {"WR"}),
            _player("wr3", 20.0, {"WR"}), _player("wr4", 16.0, {"WR"}),
            _player("te1", 23.0, {"TE"}),
        ]

    def test_the_optimum_is_optimize_lineups_own_total(self):
        roster = self._roster()
        out = lo.slot_alternatives(roster, self.POSITIONS)
        direct = lo.optimize_lineup(roster, lo.slots_from_roster_positions(self.POSITIONS))
        self.assertEqual(direct["total_value"], out["optimum"])

    def test_every_cost_is_the_difference_between_two_SOLVED_lineups(self):
        """Re-solved here independently, so the function cannot agree with itself."""
        roster = self._roster()
        slots = lo.slots_from_roster_positions(self.POSITIONS)
        out = lo.slot_alternatives(roster, self.POSITIONS)
        checked = 0
        for slot in out["slots"]:
            rest = [s for s in slots if s["slot_id"] != slot["slot_id"]]
            for alt in slot["alternatives"]:
                cand = next(p for p in roster if p["id"] == alt["player_id"])
                others = [p for p in roster if p["id"] != cand["id"]]
                want = round(cand["value"] + lo.optimize_lineup(others, rest)["total_value"], 2)
                with self.subTest(slot=slot["slot_id"], alt=alt["player_id"]):
                    self.assertEqual(want, alt["lineup_value"])
                    self.assertEqual(round(out["optimum"] - want, 2), alt["cost"])
                checked += 1
        self.assertGreater(checked, 8, f"only {checked} alternatives checked; the sweep is not "
                                       f"reaching the data it is meant to check")

    def test_a_cost_is_never_the_naive_value_difference(self):
        """The trap this function exists to avoid, demonstrated on this roster.

        Starting wr4 (16.0) over wr1 (52.0) does NOT cost 36.0: wr1 drops into the FLEX slot
        and displaces wr3, so the real cost is far smaller. A caller who subtracted values
        would overstate it by a factor of several."""
        out = lo.slot_alternatives(self._roster(), self.POSITIONS)
        wr_slot = next(s for s in out["slots"]
                       if s["started"] and s["started"]["player_id"] == "wr1")
        alt = next(a for a in wr_slot["alternatives"] if a["player_id"] == "wr4")
        self.assertLess(alt["cost"], 36.0 - 1,
                        "the cost equals the naive value difference, so the lineup was never "
                        "re-solved")
        self.assertGreater(alt["cost"], 0.0)

    def test_an_unpriced_candidate_is_unmeasured_and_never_ranked(self):
        """`#346`/`#190` with the sign flipped, which is worse: an unpriced row carries 0.0 as
        a stand-in, so ranking him by cost would put him top of every list as a free swap."""
        roster = self._roster() + [dict(_player("teX", 0.0, {"TE"}), priced=False)]
        out = lo.slot_alternatives(roster, self.POSITIONS)
        te = next(s for s in out["slots"] if s["label"] == "TE")
        self.assertIn("teX", te["unmeasured"])
        self.assertNotIn("teX", [a["player_id"] for a in te["alternatives"]])
        for slot in out["slots"]:
            self.assertNotIn("teX", [a["player_id"] for a in slot["alternatives"]],
                             f"{slot['slot_id']}: an unpriced player was ranked as an option")

    def test_a_started_player_says_whether_he_was_priced(self):
        """Found by running this on the real fixture: a position where EVERY candidate is
        unpriced seats one of them at 0.0, and a bare value reads as "worth nothing"."""
        roster = [dict(_player("k1", 0.0, {"K"}), priced=False),
                  dict(_player("k2", 0.0, {"K"}), priced=False)]
        out = lo.slot_alternatives(roster, ["K", "BN"])
        started = out["slots"][0]["started"]
        self.assertIsNotNone(started, "the solver seated nobody in the only slot")
        self.assertIs(False, started["priced"])
        self.assertEqual(0.0, started["value"])

    def test_an_alternative_says_whether_it_is_a_call_up_or_a_rearrangement(self):
        """Two different answers to "who else could start here", and conflating them misleads:
        a player the optimum already seats elsewhere vacates that slot when moved."""
        out = lo.slot_alternatives(self._roster(), self.POSITIONS)
        qb = next(s for s in out["slots"] if s["label"] == "QB")
        bench = next(a for a in qb["alternatives"] if a["player_id"] == "qb2")
        self.assertIsNone(bench["currently"], "a benched player is reported as seated")
        rb = next(s for s in out["slots"]
                  if s["started"] and s["started"]["player_id"] == "rb1")
        swap = next(a for a in rb["alternatives"] if a["player_id"] == "rb2")
        self.assertIsNotNone(swap["currently"], "a seated player is reported as benched")
        self.assertTrue(swap["currently"].startswith("RB"))

    def test_alternatives_are_ordered_cheapest_first_with_call_ups_before_swaps(self):
        """THE TIE-BREAK NEEDS A ROSTER THAT ACTUALLY TIES, and the first version of this did
        not have one. On the main roster a bench call-up always costs more than a
        rearrangement, so every equal-cost run contained only one kind and the ordering held
        whichever way the tie-break pointed -- mutation flipped the term and the test survived.

        Three identical receivers for two identical slots produce the tie directly: the
        optimum seats two, benches one, and all three are interchangeable at cost 0.0.
        """
        same = [_player("a", 20.0, {"WR"}), _player("b", 20.0, {"WR"}),
                _player("c", 20.0, {"WR"})]
        out = lo.slot_alternatives(same, ["WR", "WR", "BN"])
        tied = next((s for s in out["slots"]
                     if len({a["cost"] for a in s["alternatives"]}) == 1
                     and len({a["currently"] is None for a in s["alternatives"]}) == 2), None)
        self.assertIsNotNone(tied, "no slot offers a call-up and a swap at the SAME cost, so "
                                   "this test cannot see the tie-break it exists to check")
        kinds = [a["currently"] is None for a in tied["alternatives"]]
        self.assertEqual([True, False], kinds,
                         "at equal cost the bench call-up must come first: 'start him instead' "
                         "is a smaller change than 'move two people'")
        for slot in out["slots"] + lo.slot_alternatives(self._roster(), self.POSITIONS)["slots"]:
            keys = [(a["cost"], a["currently"] is not None) for a in slot["alternatives"]]
            self.assertEqual(sorted(keys), keys, f"{slot['slot_id']} is not ordered")

    def test_a_candidate_who_cannot_fill_the_slot_never_appears(self):
        out = lo.slot_alternatives(self._roster(), self.POSITIONS)
        qb = next(s for s in out["slots"] if s["label"] == "QB")
        self.assertEqual({"qb2"}, {a["player_id"] for a in qb["alternatives"]},
                         "a non-quarterback was offered for the QB slot")

    def test_the_seated_player_is_not_an_alternative_to_himself(self):
        out = lo.slot_alternatives(self._roster(), self.POSITIONS)
        for slot in out["slots"]:
            if slot["started"]:
                self.assertNotIn(slot["started"]["player_id"],
                                 [a["player_id"] for a in slot["alternatives"]])


class BenchOptionsTests(unittest.TestCase):
    """`#385` — the decision view: each benched player ONCE, at his cheapest slot.

    The per-slot table repeats itself on a real roster, because interchangeable receivers are
    alternatives for every WR and FLEX slot at the same price. Measured on the owner's fixture:
    the same three names at the same three costs, four times over. Collapsing that is a
    derivation, so it happens here and not in a page (`#338`).
    """

    POSITIONS = ["QB", "RB", "RB", "WR", "WR", "TE", "FLEX", "BN", "BN"]

    def _roster(self):
        return [
            _player("qb1", 29.0, {"QB"}), _player("qb2", 15.0, {"QB"}),
            _player("rb1", 95.0, {"RB"}), _player("rb2", 42.0, {"RB"}),
            _player("wr1", 52.0, {"WR"}), _player("wr2", 24.0, {"WR"}),
            _player("wr3", 20.0, {"WR"}), _player("wr4", 16.0, {"WR"}),
            _player("te1", 23.0, {"TE"}),
        ]

    def test_each_benched_player_appears_exactly_once(self):
        out = lo.slot_alternatives(self._roster(), self.POSITIONS)
        ids = [b["player_id"] for b in out["bench_options"]]
        self.assertEqual(len(ids), len(set(ids)), f"a player is offered twice: {ids}")
        # and the per-slot table DOES repeat him, which is what makes the collapse worth doing
        per_slot = [a["player_id"] for s in out["slots"] for a in s["alternatives"]
                    if a["currently"] is None]
        self.assertGreater(len(per_slot), len(ids),
                           "the per-slot table does not repeat anyone, so this roster cannot "
                           "demonstrate what the collapse is for")

    def test_a_player_is_offered_at_his_CHEAPEST_slot(self):
        """THE ROSTER HERE IS CHOSEN SO THE COSTS ACTUALLY DIFFER BY SLOT, and the first
        version of this test used one where they could not.

        The solver reshuffles so well that a candidate's cost is usually the SAME at every slot
        he can fill: removing any slot just drops the lowest-valued placement, and the
        remaining players flex into whatever is left. Mutation proved it -- flipping `<` to `>`
        in the cheapest-slot selection changed nothing, because min and max were equal.

        Costs diverge only where ELIGIBILITY blocks the reshuffle. Here a dual-eligible
        candidate can take a QB slot (the other quarterback still plays, so little is lost) or
        the WR slot (which strands a 40-point receiver who cannot play quarterback): 20.0
        against 35.0. The assertion below is now capable of failing.
        """
        locked = [_player("qb1", 30.0, {"QB"}), _player("qb2", 25.0, {"QB"}),
                  _player("wr1", 40.0, {"WR"}), _player("cand", 5.0, {"QB", "WR"})]
        out = lo.slot_alternatives(locked, ["QB", "QB", "WR", "BN"])
        spread = {a["cost"] for s in out["slots"] for a in s["alternatives"]
                  if a["player_id"] == "cand"}
        self.assertGreater(len(spread), 1,
                           "this candidate costs the same at every slot, so the cheapest-slot "
                           "choice cannot be observed and this test proves nothing")
        chosen = next(b for b in out["bench_options"] if b["player_id"] == "cand")
        self.assertEqual(min(spread), chosen["cost"])
        self.assertEqual("QB", chosen["label"], "the dearer slot was named")

        out = lo.slot_alternatives(self._roster(), self.POSITIONS)
        for option in out["bench_options"]:
            costs = [a["cost"] for s in out["slots"] for a in s["alternatives"]
                     if a["player_id"] == option["player_id"] and a["currently"] is None]
            with self.subTest(player=option["player_id"]):
                self.assertEqual(min(costs), option["cost"],
                                 "a more expensive way to start the same man is not a second "
                                 "option, it is a worse version of the same one")
                named = next(a for a in next(s for s in out["slots"]
                                             if s["slot_id"] == option["slot_id"])["alternatives"]
                             if a["player_id"] == option["player_id"])
                self.assertEqual(option["cost"], named["cost"],
                                 "the slot named is not the slot the cost came from")

    def test_only_BENCHED_players_appear_never_rearrangements(self):
        out = lo.slot_alternatives(self._roster(), self.POSITIONS)
        seated = {a["player_id"] for s in out["slots"] if s["started"]
                  for a in [s["started"]]}
        for option in out["bench_options"]:
            self.assertNotIn(option["player_id"], seated,
                             "a player the optimum already starts is offered as a bench call-up")

    def test_cheapest_first(self):
        out = lo.slot_alternatives(self._roster(), self.POSITIONS)
        costs = [b["cost"] for b in out["bench_options"]]
        self.assertEqual(sorted(costs), costs)

    def test_unpriced_bench_players_are_named_once_and_never_costed(self):
        roster = self._roster() + [dict(_player("teX", 0.0, {"TE"}), priced=False),
                                   dict(_player("teY", 0.0, {"TE"}), priced=False)]
        out = lo.slot_alternatives(roster, self.POSITIONS)
        self.assertEqual(["teX", "teY"], out["bench_unmeasured"])
        self.assertNotIn("teX", [b["player_id"] for b in out["bench_options"]])
        self.assertNotIn("teY", [b["player_id"] for b in out["bench_options"]])

    def test_a_roster_with_nobody_benched_offers_nothing(self):
        """An empty list is a measured answer here -- every priced player is already starting
        -- and must not be confused with "not computed"."""
        out = lo.slot_alternatives([_player("qb1", 29.0, {"QB"})], ["QB", "BN"])
        self.assertEqual([], out["bench_options"])
        self.assertEqual([], out["bench_unmeasured"])


if __name__ == "__main__":
    unittest.main()
