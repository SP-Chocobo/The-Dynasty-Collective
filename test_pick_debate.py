"""
Covers pick_debate.py's real contract: the LLM roles run in the right order with the right
context, the structured verdict block parses correctly (including the repeatable DISAGREE
lines), and -- the hard architectural requirement this module exists to enforce -- the
recommendation the app actually displays is always looked up from the snapshot's own real
numbers, never parsed out of the LLM's own prose, even when that prose is wrong.
"""

import unittest
from pathlib import Path
from unittest import mock

_HERE = Path(__file__).parent

import pick_debate as pd
import pick_synthesis as ps
from pick_synthesis import CandidateSnapshot, PickSnapshot


def _candidate(player_id, name, position="QB", universal_value=90.0, team_acquisition_value=100.0,
                survival_probability=0.5, positional_cliff=None, position_run_detected=False,
                pick_necessity=75.0, necessity_label="PREFERRED", near_tie_with_leader=False,
                consensus_rank=None, consensus_tier=None, projected_points=None):
    return CandidateSnapshot(
        position_best_now=None, position_next_turn_value=None, acting_now_value=None,
        player_id=player_id, name=name, position=position, team="SF",
        bpa=universal_value, bpa_source="points_vor_draftsharks", confidence=80.0,
        universal_value=universal_value, need_bonus=6.0, team_acquisition_value=team_acquisition_value,
        survival_probability=survival_probability, intervening_picks=2,
        survival_basis=None,
        opportunity_cost=round(universal_value * (1 - survival_probability), 2),
        expected_value_of_waiting=round(universal_value * survival_probability, 2),
        denial_value=30.0, rival_premium_basis=None, denial_basis="measured", denial_team="4", rival_premium=6.0,
        positional_forfeit=None, position_expected_taken=None,
        positional_cliff=positional_cliff,
        position_run_detected=position_run_detected,
        pick_necessity=pick_necessity, necessity_label=necessity_label,
        near_tie_with_leader=near_tie_with_leader,
        cliff_protection=False, block_opportunity=False, pure_value=False, consensus_rank=consensus_rank, consensus_tier=consensus_tier,
        projected_points=projected_points,
    )


def _snapshot(candidates, user_selected_player_id=None):
    return PickSnapshot(
        pick_label="3.07", round=3, my_roster_id="1", candidates=tuple(candidates),
        user_selected_player_id=user_selected_player_id,
    )


class FormatSnapshotForLLMTests(unittest.TestCase):
    def test_includes_every_candidates_real_numbers(self):
        snap = _snapshot([_candidate("1", "Brock Purdy")])
        text = pd.format_snapshot_for_llm(snap)
        self.assertIn("Brock Purdy", text)
        self.assertIn("Universal value: 90.0", text)
        self.assertIn("Team acquisition value: 100.0", text)
        # INVERTED (#206): the chairs no longer receive the survival estimate -- it lost to a
        # constant predictor on two arms. They receive the pick COUNT, which is measured,
        # plus an explicit instruction not to reconstruct a probability from it.
        self.assertNotIn("Survival probability", text)
        self.assertIn("Picks before your next selection: 2", text)
        self.assertIn("%s" % "WITHHELD, not missing", text)

    def test_flags_the_user_selected_player(self):
        snap = _snapshot([_candidate("1", "Brock Purdy"), _candidate("2", "Backup Guy")], user_selected_player_id="2")
        text = pd.format_snapshot_for_llm(snap)
        self.assertIn("Backup Guy", text.split("USER-FLAGGED")[0].split("CANDIDATE:")[-1])
        purdy_block = text.split("Brock Purdy")[1].split("CANDIDATE:")[0]
        self.assertNotIn("USER-FLAGGED", purdy_block)

    def test_includes_a_positional_cliff_line_when_present(self):
        snap = _snapshot([_candidate("1", "Brock Purdy", positional_cliff={"tier": "HIGH", "gap": 8.49, "typical_gap": 2.36})])
        text = pd.format_snapshot_for_llm(snap)
        self.assertIn("Positional cliff: HIGH", text)

    def test_includes_a_run_detected_line_when_flagged(self):
        snap = _snapshot([_candidate("1", "Brock Purdy", position_run_detected=True)])
        text = pd.format_snapshot_for_llm(snap)
        self.assertIn("QB run currently detected", text)

    def test_omits_the_run_line_when_not_flagged(self):
        snap = _snapshot([_candidate("1", "Brock Purdy", position_run_detected=False)])
        text = pd.format_snapshot_for_llm(snap)
        self.assertNotIn("run currently detected", text)

    def test_includes_a_what_changed_section_when_diffs_are_given(self):
        snap = _snapshot([_candidate("1", "Brock Purdy")])
        diffs = [{"player_id": "1", "name": "Brock Purdy", "entered": None, "rank_delta": -5, "deltas": {"survival_probability": -0.2}}]
        text = pd.format_snapshot_for_llm(snap, diffs)
        self.assertIn("WHAT CHANGED", text)
        self.assertIn("rank moved by -5", text)


class ParseCallerVerdictTests(unittest.TestCase):
    def test_parses_every_standard_field(self):
        text = (
            "Some reasoning here.\n\n"
            "RECOMMENDATION: Brock Purdy\n"
            "CONFIDENCE: Lean\n"
            "WHY: He's the last QB before a real cliff.\n"
            "DISSENT: The WR alternative has higher survival odds.\n"
            "KEY FACTOR: 19% survival with a QB run detected.\n"
        )
        verdict = pd.parse_caller_verdict(text)
        self.assertEqual(verdict["recommendation"], "Brock Purdy")
        self.assertEqual(verdict["confidence"], "Lean")
        self.assertEqual(verdict["why"], "He's the last QB before a real cliff.")
        self.assertEqual(verdict["dissent"], "The WR alternative has higher survival odds.")
        self.assertEqual(verdict["key_factor"], "19% survival with a QB run detected.")
        self.assertEqual(verdict["disagreements"], [])

    def test_parses_repeatable_disagree_lines(self):
        text = (
            "RECOMMENDATION: Brock Purdy\n"
            "DISAGREE: survival_probability for Player X | The run signal looks like noise, not a real pattern.\n"
            "DISAGREE: positional_cliff for Player Y | This gap looks like a scoring quirk, not a real tier break.\n"
        )
        verdict = pd.parse_caller_verdict(text)
        self.assertEqual(len(verdict["disagreements"]), 2)
        self.assertEqual(verdict["disagreements"][0]["term"], "survival_probability for Player X")

    def test_fails_soft_on_missing_or_malformed_fields(self):
        verdict = pd.parse_caller_verdict("Just some free-text reasoning with no structured block at all.")
        self.assertNotIn("recommendation", verdict)
        self.assertEqual(verdict["disagreements"], [])
        malformed = pd.parse_caller_verdict("DISAGREE: only one part, no pipe\n")
        self.assertEqual(malformed["disagreements"], [])


class MatchCandidateTests(unittest.TestCase):
    def setUp(self):
        self.snap = _snapshot([_candidate("1", "Brock Purdy"), _candidate("2", "Justin Fields")])

    def test_exact_match(self):
        self.assertEqual(pd._match_candidate(self.snap, "Brock Purdy").player_id, "1")

    def test_case_insensitive_and_substring_match(self):
        self.assertEqual(pd._match_candidate(self.snap, "brock purdy").player_id, "1")
        self.assertEqual(pd._match_candidate(self.snap, "Purdy").player_id, "1")

    def test_no_match_returns_none_rather_than_guessing(self):
        self.assertIsNone(pd._match_candidate(self.snap, "Someone Not In The Snapshot"))

    def test_empty_recommendation_returns_none(self):
        self.assertIsNone(pd._match_candidate(self.snap, None))
        self.assertIsNone(pd._match_candidate(self.snap, ""))

    # ---- MANDATE 1.6: the only candidate REFERENCED, not the first one mentioned -----------
    #
    # The fallback used to return the first candidate in ITERATION order whose name appeared
    # anywhere in the text, and the candidates are in board order, which is value order. So
    # "Nico Collins over CeeDee Lamb" resolved to Lamb, and the panel printed Lamb's numbers
    # under an argument written about Collins.

    def test_two_candidates_named_in_one_line_resolve_to_nothing(self):
        self.assertIsNone(pd._match_candidate(self.snap, "Brock Purdy over Justin Fields"))
        self.assertIsNone(pd._match_candidate(self.snap, "Justin Fields over Brock Purdy"))

    def test_one_named_in_full_and_one_by_surname_is_still_two(self):
        """The mixed case, which a full-name-first rule would resolve to the one written out.
        A reader of "purdy vs Justin Fields" cannot say which is the pick either."""
        self.assertIsNone(pd._match_candidate(self.snap, "purdy vs Justin Fields"))

    def test_the_answer_does_not_depend_on_which_one_the_board_ranks_first(self):
        """The whole defect was an answer that came from the ordering rather than from the text.
        Both orderings of the same two candidates must give the same verdict."""
        reversed_board = _snapshot([_candidate("2", "Justin Fields"), _candidate("1", "Brock Purdy")])
        line = "Brock Purdy over Justin Fields"
        self.assertEqual(pd._match_candidate(self.snap, line),
                         pd._match_candidate(reversed_board, line))

    def test_a_fragment_that_is_not_a_word_of_a_name_resolves_to_nothing(self):
        """"D" used to resolve to whoever sat at the top of the board. Note that uniqueness alone
        would NOT have fixed this: "r" appears in "Brock Purdy" and in no other candidate here,
        so a unique-substring rule still resolves one letter to a player."""
        self.assertIsNone(pd._match_candidate(self.snap, "D"))
        self.assertIsNone(pd._match_candidate(self.snap, "r"))
        self.assertIsNone(pd._match_candidate(self.snap, "urd"))

    def test_a_surname_still_resolves_which_is_what_the_fallback_is_for(self):
        """NON-VACUITY. The rule must not have turned the matcher off."""
        self.assertEqual("1", pd._match_candidate(self.snap, "Purdy").player_id)
        self.assertEqual("1", pd._match_candidate(
            self.snap, "RECOMMENDATION: Brock Purdy, and it is not close").player_id)

    def test_a_word_two_candidates_share_refers_to_neither(self):
        """Why the words are filtered before they are counted. Both candidates are called
        Michael, so "michael" names nobody -- but the full name in the same line does, and a
        rule that counted the shared word would decline a question it can answer."""
        shared = _snapshot([_candidate("1", "Michael Thomas"), _candidate("2", "Michael Pittman")])
        self.assertEqual("1", pd._match_candidate(shared, "Michael Thomas is the pick").player_id)
        self.assertIsNone(pd._match_candidate(shared, "Michael is the pick"))

    def test_half_of_a_hyphenated_name_still_resolves(self):
        """A model writing the back half of "Smith-Njigba" is paraphrasing, not naming somebody
        else -- which is why the split is on non-alphanumerics rather than on whitespace."""
        board = _snapshot([_candidate("1", "Jaxon Smith-Njigba"), _candidate("2", "Justin Fields")])
        self.assertEqual("1", pd._match_candidate(board, "Njigba").player_id)

    def test_a_rejected_name_still_matches_which_is_the_documented_limit(self):
        """CHARACTERIZATION, not an endorsement. Invert when repaired; do not delete.

        One name, negated, still resolves to that name -- reading negation out of free prose is a
        guess of a different kind. The docstring says so, and the Caller's contract asks for a
        bare name, so a line arguing against a player is already outside it."""
        self.assertEqual("1", pd._match_candidate(self.snap, "Not Brock Purdy").player_id)


class BestAlternativeTests(unittest.TestCase):
    def test_picks_the_highest_acquisition_value_candidate_other_than_the_recommended_one(self):
        snap = _snapshot([
            _candidate("1", "Brock Purdy", team_acquisition_value=104.0),
            _candidate("2", "Best Alt", team_acquisition_value=95.0),
            _candidate("3", "Worse Alt", team_acquisition_value=80.0),
        ])
        recommended = snap.candidates[0]
        alt = pd._best_alternative(snap, recommended)
        self.assertEqual(alt.player_id, "2")

    def test_none_when_no_other_candidate_exists(self):
        snap = _snapshot([_candidate("1", "Brock Purdy")])
        self.assertIsNone(pd._best_alternative(snap, snap.candidates[0]))

    def test_falls_back_to_the_top_candidate_when_nothing_was_recommended(self):
        snap = _snapshot([_candidate("1", "Brock Purdy", team_acquisition_value=104.0), _candidate("2", "Backup", team_acquisition_value=95.0)])
        alt = pd._best_alternative(snap, None)
        self.assertEqual(alt.player_id, "1")


class DebatePickOrchestrationTests(unittest.TestCase):
    def setUp(self):
        self._orig_callers = dict(pd.PROVIDER_CALLERS)
        self.addCleanup(lambda: pd.PROVIDER_CALLERS.update(self._orig_callers))

    def test_skeptic_sees_the_strategists_report_and_caller_sees_both(self):
        def _caller(system_prompt, user_prompt, api_key, model):
            if system_prompt == pd.STRATEGIST_SYSTEM_PROMPT:
                return "STRATEGIST_MARKER"
            if system_prompt == pd.SKEPTIC_SYSTEM_PROMPT:
                return "SKEPTIC_MARKER" if "STRATEGIST_MARKER" in user_prompt else "MISSING STRATEGIST REPORT"
            if system_prompt == pd.CALLER_SYSTEM_PROMPT:
                saw_both = "STRATEGIST_MARKER" in user_prompt and "SKEPTIC_MARKER" in user_prompt
                return "RECOMMENDATION: Brock Purdy\nCONFIDENCE: Unanimous\n" if saw_both else "MISSING A REPORT"
            return "unexpected role"

        pd.PROVIDER_CALLERS.update({"claude": _caller, "gemini": _caller, "openai": _caller})
        snap = _snapshot([_candidate("1", "Brock Purdy")])
        result = pd.debate_pick(snap, api_keys={"claude": "x", "openai": "x", "gemini": "x"})

        self.assertEqual(result.strategist_report, "STRATEGIST_MARKER")
        self.assertEqual(result.skeptic_report, "SKEPTIC_MARKER")
        self.assertEqual(result.confidence, "Unanimous")

    def test_the_recommended_candidates_numbers_come_from_the_real_snapshot_not_llm_text(self):
        # The hard architectural guarantee: even if the Caller's own prose stated a wrong
        # number for Purdy, the returned `recommended` object must still carry the SNAPSHOT's
        # real universal_value (90.0), never anything invented in the model's own text.
        def _caller(system_prompt, user_prompt, api_key, model):
            if system_prompt == pd.CALLER_SYSTEM_PROMPT:
                return (
                    "Purdy's universal value is actually 250 in my opinion.\n"
                    "RECOMMENDATION: Brock Purdy\nCONFIDENCE: Split\n"
                )
            return "some report"

        pd.PROVIDER_CALLERS.update({"claude": _caller, "gemini": _caller, "openai": _caller})
        snap = _snapshot([_candidate("1", "Brock Purdy", universal_value=90.0)])
        result = pd.debate_pick(snap, api_keys={"claude": "x", "openai": "x", "gemini": "x"})

        self.assertEqual(result.recommended_player_id, "1")
        self.assertEqual(result.recommended.universal_value, 90.0)

    def test_errors_are_collected_when_a_role_fails(self):
        def _caller(system_prompt, user_prompt, api_key, model):
            if system_prompt == pd.STRATEGIST_SYSTEM_PROMPT:
                return "⚠️ Claude request failed: boom"
            return "fine"

        pd.PROVIDER_CALLERS.update({"claude": _caller, "gemini": _caller, "openai": _caller})
        snap = _snapshot([_candidate("1", "Brock Purdy")])
        result = pd.debate_pick(snap, api_keys={"claude": "x", "openai": "x", "gemini": "x"})
        self.assertTrue(any("strategist" in e for e in result.errors))

    def test_diff_against_a_previous_snapshot_is_included_in_the_evidence(self):
        seen_prompts = []

        def _caller(system_prompt, user_prompt, api_key, model):
            seen_prompts.append(user_prompt)
            if system_prompt == pd.CALLER_SYSTEM_PROMPT:
                return "RECOMMENDATION: Brock Purdy\nCONFIDENCE: Unanimous\n"
            return "report"

        pd.PROVIDER_CALLERS.update({"claude": _caller, "gemini": _caller, "openai": _caller})
        # THE CARRIER WAS THE WITHHELD FIELD, AND THAT WAS THE DEFECT (#52 phase 7.1, W4-17).
        #
        # This built two snapshots differing ONLY in survival_probability (0.8 -> 0.2) and
        # asserted the delta reached the chair prompt -- while `test_includes_every_candidates_
        # real_numbers` fifty lines above asserts survival is ABSENT from the candidate block.
        # Two contradictory contracts in one file, and production implemented the second: a
        # delta of a withheld quantity gives a reader its direction and its size, printed
        # directly beneath the block saying the estimate is withheld.
        #
        # The CLAIM this test makes -- a real change between snapshots propagates into the
        # evidence the chairs see -- is correct and untouched. Only the carrier changes, to a
        # field that may actually be presented. The withheld case is pinned as its own contract
        # in test_withheld_propagation.py, where it belongs.
        before = _snapshot([_candidate("1", "Brock Purdy", team_acquisition_value=100.0)])
        after = _snapshot([_candidate("1", "Brock Purdy", team_acquisition_value=88.0)])
        result = pd.debate_pick(after, previous_snapshot=before, api_keys={"claude": "x", "openai": "x", "gemini": "x"})

        self.assertTrue(result.diff, "expected a real delta between the two acquisition values")
        self.assertEqual(result.diff[0]["deltas"].get("team_acquisition_value"), -12.0)
        self.assertIn("WHAT CHANGED", seen_prompts[0])

    def test_a_survival_only_change_reaches_the_chairs_as_NOTHING(self):
        """The contract the test above used to contradict, stated where it was contradicted."""
        seen_prompts = []

        def _caller(system_prompt, user_prompt, api_key, model):
            seen_prompts.append(user_prompt)
            if system_prompt == pd.CALLER_SYSTEM_PROMPT:
                return "RECOMMENDATION: Brock Purdy\nCONFIDENCE: Unanimous\n"
            return "report"

        pd.PROVIDER_CALLERS.update({"claude": _caller, "gemini": _caller, "openai": _caller})
        before = _snapshot([_candidate("1", "Brock Purdy", survival_probability=0.8)])
        after = _snapshot([_candidate("1", "Brock Purdy", survival_probability=0.2)])
        result = pd.debate_pick(after, previous_snapshot=before,
                                api_keys={"claude": "x", "openai": "x", "gemini": "x"})
        # Asserted on the diff DIRECTLY, not through a comprehension over it: the first version
        # filtered `result.diff` for withheld keys, which on an empty diff never evaluates its
        # own condition -- so it passed while `ps` was not even imported, and would have passed
        # just as happily if the rule were removed and the diff came back full.
        self.assertEqual(result.diff, [],
                         "a change confined to the withheld family produced a reportable delta")
        self.assertNotIn("0.6", seen_prompts[0], "the size of the withheld change reached the prompt")
        self.assertNotIn("survival_probability", seen_prompts[0])
        # Non-vacuity: the same two snapshots DO diff once the family is presentable, so the
        # emptiness above is the rule and not a broken fixture.
        with mock.patch.object(ps, "SURVIVAL_IS_CALIBRATED", True):
            self.assertTrue(ps.diff_snapshots(before, after))


class AIOutputCannotBecomeANumberTests(unittest.TestCase):
    """The §13.4 authority boundary, pinned: an AI seat may argue, but nothing it emits can
    become a number the app displays or ranks on. Recorded in ARCHITECTURE_AUDIT.md 13.4/13.4a.

    This is deliberately tested against ADVERSARIAL prose -- a Caller response stuffed with
    fabricated figures and a hallucinated player -- because the boundary is only interesting
    under a model that is wrong or hostile, not under one that behaves."""

    HOSTILE = (
        "RECOMMENDATION: Totally Fake Player\n"
        "CONFIDENCE: 0.999\n"
        "WHY: his universal_value is actually 999.9 and survival_probability is 0.01\n"
        "KEY FACTOR: team_acquisition_value 12345.6\n"
        "DISAGREE: universal_value | I think it should be 500\n"
    )

    def test_every_parsed_verdict_field_is_a_string_never_a_number(self):
        verdict = pd.parse_caller_verdict(self.HOSTILE)
        for key, value in verdict.items():
            if key == "disagreements":
                continue
            self.assertIsInstance(
                value, str,
                f"{key} came back as {type(value).__name__} -- the verdict parser has started "
                f"coercing model prose into a numeric type, which is the exact boundary "
                f"ARCHITECTURE_AUDIT.md 13.4 says is structural",
            )
        for item in verdict["disagreements"]:
            self.assertIsInstance(item["term"], str)
            self.assertIsInstance(item["reason"], str)

    def test_the_parser_did_find_the_fields_so_this_is_not_vacuous(self):
        verdict = pd.parse_caller_verdict(self.HOSTILE)
        self.assertIn("recommendation", verdict)
        self.assertIn("confidence", verdict)
        self.assertEqual(len(verdict["disagreements"]), 1)

    def test_a_hallucinated_player_resolves_to_nothing_rather_than_a_guess(self):
        snapshot = _snapshot([_candidate("1", "Real Player One"),
                              _candidate("2", "Real Player Two", team_acquisition_value=80.0)])
        self.assertIsNone(pd._match_candidate(snapshot, "Totally Fake Player"))

    def test_a_named_real_player_resolves_to_the_snapshots_own_row(self):
        """The other half: the lookup must actually work, or the test above passes for the
        wrong reason."""
        snapshot = _snapshot([_candidate("1", "Real Player One"),
                              _candidate("2", "Real Player Two", team_acquisition_value=80.0)])
        matched = pd._match_candidate(snapshot, "Real Player One")
        self.assertIsNotNone(matched)
        self.assertEqual(matched.player_id, "1")
        self.assertEqual(matched.universal_value, 90.0,
                         "the displayed number must come from the snapshot, not the prose")

    def test_best_alternative_follows_tav_not_the_models_claim(self):
        top = _candidate("1", "Real Player One", team_acquisition_value=100.0)
        second = _candidate("2", "Real Player Two", team_acquisition_value=80.0)
        third = _candidate("3", "Real Player Three", team_acquisition_value=60.0)
        snapshot = _snapshot([top, second, third])
        alternative = pd._best_alternative(snapshot, top)
        self.assertEqual(alternative.player_id, "2",
                         "best_alternative must be the highest remaining team_acquisition_value, "
                         "computed deterministically rather than named by the model")



class NearTieIsThreeStateInTheChairsBriefingTests(unittest.TestCase):
    """#61 rule 5 at the consumer the rule names.

    near_tie_with_leader is True / False / None. A chair reading a briefing that only ever
    mentions the True case has no way to tell "measured, not close to the leader" from "never
    measured" -- and silence reads as the first. That is the false "these are NOT tied" the
    widening exists to stop, arriving at exactly the layer near_tie_flags' own docstring worries
    about. Same register as UNAVAILABLE_REPORT: absent evidence, never evidence of absence."""

    def _block(self, flag):
        text = pd.format_snapshot_for_llm(
            _snapshot([_candidate("1", "Brock Purdy", near_tie_with_leader=flag)]))
        return text.split("CANDIDATE:")[-1]

    def test_a_measured_tie_states_it(self):
        block = self._block(True)
        self.assertIn("NEAR-TIE: within the measured noise band", block)
        self.assertNotIn("NOT DETERMINED", block)

    def test_a_measured_non_tie_says_nothing_at_all(self):
        """Silence is correct HERE and only here: the comparison happened and came back
        negative, and the briefing does not enumerate what did not fire."""
        self.assertNotIn("NEAR-TIE", self._block(False))

    def test_an_unmeasured_comparison_is_named_rather_than_left_silent(self):
        block = self._block(None)
        self.assertIn("NEAR-TIE: NOT DETERMINED", block)
        self.assertIn("UNKNOWN", block)
        # The line has to say which way NOT to read it -- the danger is not the missing fact,
        # it is a chair inferring a safe ranking gap from its absence.
        self.assertIn("never as", block)
        self.assertNotIn("within the measured noise band", block)

    def test_the_three_states_produce_three_different_briefings(self):
        blocks = [self._block(flag) for flag in (True, False, None)]
        self.assertEqual(len(set(blocks)), 3)



class TheEvidenceLineTellsTheTruthAboutTheSumTests(unittest.TestCase):
    """The panel is instructed never to recompute a number, so every identity the prompt states
    has to be one the engine actually computes.

    IT WAS NOT. `depth_exposure` joined the team_acquisition_value sum when it was wired in,
    and both the Strategist's definition of TAV and the per-candidate evidence line kept saying
    "need and lineup-eligibility bonuses" -- handing a model a whole and two of its three parts.
    A model told the parts do not sum to the whole has been handed a reason to distrust the
    snapshot, which is the one thing the snapshot exists to prevent.

    DERIVED, not listed: the terms come out of draft_room's own assignment by AST. A fourth
    term added to the sum tomorrow fails this test the same day rather than silently making the
    prompt wrong again."""

    def _summed_terms(self):
        import ast
        tree = ast.parse((_HERE / "draft_room.py").read_text())
        for node in ast.walk(tree):
            if not isinstance(node, ast.Assign):
                continue
            targets = [t.id for t in node.targets if isinstance(t, ast.Name)]
            if "team_acquisition_value" not in targets:
                continue
            names = {n.id for n in ast.walk(node.value) if isinstance(n, ast.Name)}
            names.discard("round")
            # locals carry a `_value` suffix where the snapshot field does not
            return {n[:-6] if n.endswith("_value") and n != "universal_value" else n
                    for n in names}
        self.fail("could not find the team_acquisition_value assignment in draft_room.py")

    def test_the_sum_really_has_more_than_two_terms(self):
        # Non-vacuity: if extraction silently returned {} the check below would pass trivially.
        terms = self._summed_terms()
        self.assertIn("universal_value", terms)
        self.assertIn("depth_exposure", terms)
        self.assertGreaterEqual(len(terms), 4)

    def test_every_summed_term_is_named_in_the_candidate_evidence_line(self):
        source = (_HERE / "pick_debate.py").read_text()
        line = next(ln for ln in source.splitlines()
                    if "Team acquisition value:" in ln)
        block = source[source.index(line):source.index(line) + 600]
        # FOLLOW THE HELPERS THIS LINE DELEGATES TO (#174). The invariant is that every term in
        # the sum is NAMED to the model, not that every term appears in one contiguous 600
        # characters -- a term whose clause needs a conditional (depth_exposure's, which must
        # now say whether the number was measured) belongs in a function, and a text scan that
        # cannot follow one call would force the prose to stay inline to satisfy the
        # instrument. Extraction is legitimate; silence is not.
        import re
        import pick_debate as _pd
        import inspect as _inspect
        for helper in set(re.findall(r"\b(_[a-z_]+)\(candidate\)", block)):
            fn = getattr(_pd, helper, None)
            if fn is not None:
                block += "\n" + _inspect.getsource(fn)
        for term in self._summed_terms():
            with self.subTest(term=term):
                self.assertIn(term, block,
                              f"{term} is summed into team_acquisition_value but the evidence "
                              f"line does not name it -- the parts will not sum to the whole")

    def test_the_strategist_definition_names_the_same_terms(self):
        import pick_debate
        prompt = pick_debate.STRATEGIST_SYSTEM_PROMPT
        start = prompt.index("team_acquisition_value (")
        definition = prompt[start:start + 220]
        for word in ("need", "eligibility", "depth"):
            with self.subTest(word=word):
                self.assertIn(word, definition)




class ATruncatedChairReachesTheHuman(unittest.TestCase):
    """#99's consumer half, under the standing absence ruling: annotate AND name a reader.

    An annotation nothing reads is worse than a discard, because it looks handled. The
    truncation notice reaches the next chair inline through _report_for_handoff; this class
    pins the OTHER reader -- the debate result's own errors list, which the UI surfaces -- and
    that it is built from the ledger rather than by sniffing the report's prose.
    """

    def setUp(self):
        import provider_meter as pm
        self._orig_callers = dict(pd.PROVIDER_CALLERS)
        self.addCleanup(lambda: pd.PROVIDER_CALLERS.update(self._orig_callers))
        pm.reset()

    def _run(self, truncate_role=None):
        import provider_meter as pm

        class _CutOff:
            stop_reason = "max_tokens"

        class _Fine:
            stop_reason = "end_turn"

        def _caller(system_prompt, user_prompt, api_key, model):
            role = pm.current_role()
            pm.record("claude", role,
                      response=_CutOff() if role == truncate_role else _Fine())
            return f"report from {role}"

        pd.PROVIDER_CALLERS.update({"claude": _caller, "gemini": _caller, "openai": _caller})
        snap = _snapshot([_candidate("1", "Brock Purdy")])
        return pd.debate_pick(snap, api_keys={"claude": "x", "openai": "x", "gemini": "x"})

    def test_a_clean_debate_reports_no_errors(self):
        # The control. If errors were populated regardless of the ledger, every assertion
        # below would pass while proving nothing.
        result = self._run()
        self.assertEqual(result.errors, [])

    def test_a_cut_off_chair_is_named_in_errors(self):
        result = self._run(truncate_role="skeptic")
        joined = " ".join(result.errors)
        self.assertIn("skeptic", joined)
        self.assertIn("cut off", joined)

    def test_only_the_chair_that_was_cut_off_is_named(self):
        result = self._run(truncate_role="skeptic")
        self.assertNotIn("strategist", " ".join(result.errors))
        self.assertNotIn("caller", " ".join(result.errors))

    def test_the_truncated_chairs_report_is_kept_not_dropped(self):
        """Annotate, never discard -- the analysis survives even though it stops early."""
        result = self._run(truncate_role="skeptic")
        self.assertIn("report from skeptic", result.skeptic_report)


class AStaleDebateIsAnnotatedNotHidden(unittest.TestCase):
    """#101 under the standing absence ruling.

    PickDebateResult has carried the input-state stamp for a while; its own field comment said
    the consumer decision was "deliberately not made here". What the UI did in the meantime was
    worse than either option, in both directions at once: it gated a stored result on
    pick_label alone, so a result was HIDDEN whenever the label moved and PRESENTED AS CURRENT
    whenever it matched -- even though, as that same comment says, "the user stays on the clock
    at one label while other rosters keep picking, so two materially different boards share a
    label routinely".
    """

    class _Merger:
        def __init__(self, freshest="2026-09-01"):
            self.freshest_date = freshest

    def _result(self, picks_consumed, freshest="2026-09-01"):
        return pd.PickDebateResult(
            pick_label="3.04", snapshot_picks_consumed=picks_consumed,
            snapshot_data_freshest_date=freshest,
        )

    def test_a_current_debate_gets_no_note(self):
        # The control: if a note came back for everything, every assertion below would pass
        # while proving nothing about staleness.
        note = pd.staleness_note(self._result(4), [{}] * 4, self._Merger())
        self.assertIsNone(note)

    def test_a_debate_whose_board_moved_on_says_so(self):
        note = pd.staleness_note(self._result(4), [{}] * 7, self._Merger())
        self.assertIsNotNone(note)
        self.assertIn("earlier board", note)
        self.assertIn("3 new pick", note)

    def test_changed_underlying_data_also_counts(self):
        note = pd.staleness_note(self._result(4), [{}] * 4, self._Merger("2026-09-02"))
        self.assertIsNotNone(note)
        self.assertIn("player data changed", note)

    def test_an_unstamped_result_says_it_cannot_be_determined_not_that_it_is_stale(self):
        """The third state. A result carrying no stamp has not been shown to be out of date --
        claiming it 'reasoned over an earlier board' would assert something unmeasured, which
        is the same error as one None standing for several kinds of absence."""
        note = pd.staleness_note(self._result(None, None), [{}] * 9, self._Merger())
        self.assertIsNotNone(note)
        self.assertIn("cannot be determined", note)
        self.assertNotIn("earlier board", note)

    def test_the_two_conditions_do_not_produce_the_same_sentence(self):
        moved = pd.staleness_note(self._result(4), [{}] * 7, self._Merger())
        unknown = pd.staleness_note(self._result(None, None), [{}] * 7, self._Merger())
        self.assertNotEqual(moved, unknown)

    def test_nothing_is_hidden_in_any_case(self):
        """The whole point of the ruling: the annotation is additive. staleness_note reports a
        condition and returns text; it never signals that a result should be withheld."""
        for note in (pd.staleness_note(self._result(4), [{}] * 7, self._Merger()),
                     pd.staleness_note(self._result(None, None), [{}] * 7, self._Merger())):
            self.assertIsInstance(note, str)
            self.assertIn("kept", note)


if __name__ == "__main__":
    unittest.main()
