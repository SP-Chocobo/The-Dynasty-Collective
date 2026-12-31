"""§18 — data semantics: what does the system know, and can it say which kind of not-knowing?

The one-bit absence contract (a value is present or it is not) is already implemented end to
end and defended by test_absence_survives_consumers.py: EXCLUDE / PROPAGATE / ORDER LAST, no
consumer substituting a number for absence. §18 asks the second bit -- WHICH absence -- and this
file covers the one place the codebase answers it.

  ENFORCED
    * data_merger's three horizon states survive their own producer (R16). merge_player carries
      proj_3yr_state and proj_3yr_reason, and horizon_gap_lines turns them into context the
      panel actually receives. Before R16 both states arrived at every consumer as the same
      missing key: "a team defense has no career arc to project" and "this player has one and
      nothing loaded publishes it" were indistinguishable on 500 of 764 canonical rows.
    * horizon_gap_lines says nothing when nothing is absent, never re-words the engine's own
      reason strings, and never counts a row that has no state to report.
    * The state never disagrees with the value: every "known" row has a multi-year figure and
      every non-known row has none, with a reason on all of them.
    * An AI-generated claim reaches the composite as a LABELLED, weight-throttled component --
      never silently, and never with force. Measured: a planted finding lands at weight 0.025
      against 0.61-0.87 for the structured sources, moving a real composite by 0.0.

  CHARACTERIZED (pinned, not endorsed; each cites its register item)
    * The board carries WHICH anchor produced a value (bpa_source) but no reason for any input
      it lacked, so the kind-of-absence distinction stops before the decision boundary (#112).
    * "unchecked" -- information nobody has looked for yet -- has no representation anywhere
      in production (#112).
"""

import ast
import json
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd

import bot_research
import data_merger as dm
import draft_room
import llm_engine
import ui_source


_APP_SOURCE = ui_source.text()

_NOT_APPLICABLE_REASON = "a team defense has no career arc to project; no source publishes one"


def _app_function(name: str) -> str:
    for node in ast.parse(_APP_SOURCE).body:
        if isinstance(node, ast.FunctionDef) and node.name == name:
            return ast.get_source_segment(_APP_SOURCE, node) or ""
    raise AssertionError(f"app.py has no top-level function named {name!r}")


class HorizonGapLinesTests(unittest.TestCase):
    """The pure reporting half of R16, exercised on hand-built rows so the assertions do not
    move with a baseline refresh."""

    KNOWN = {"name": "A", "proj_3yr": 900.0, "proj_3yr_state": "known", "proj_3yr_reason": ""}
    DEF = {"name": "D", "proj_3yr": None, "proj_3yr_state": "not_applicable",
           "proj_3yr_reason": _NOT_APPLICABLE_REASON}
    IDP = {"name": "B", "proj_3yr": None, "proj_3yr_state": "unknown",
           "proj_3yr_reason": "no multi-year figure from any source carrying this player"}
    KICKER = {"name": "K", "proj_3yr": None, "proj_3yr_state": "unknown",
              "proj_3yr_reason": "no multi-year figure on the sleeper_transcribed basis that prices this position"}
    UNMATCHED = {"name": "U", "proj_3yr": None}

    def test_nothing_absent_says_nothing(self):
        self.assertEqual(dm.horizon_gap_lines([self.KNOWN, self.KNOWN]), [])

    def test_an_empty_roster_says_nothing(self):
        self.assertEqual(dm.horizon_gap_lines([]), [])

    def test_the_two_opposite_states_are_counted_and_labelled_separately(self):
        text = "\n".join(dm.horizon_gap_lines([self.KNOWN, self.DEF, self.IDP, self.KICKER]))
        self.assertIn("NOT APPLICABLE (1)", text)
        self.assertIn("UNKNOWN (2)", text)
        self.assertIn("3 player(s)", text)

    def test_the_engines_own_reason_strings_are_used_verbatim(self):
        # Re-wording a reason here would put this module's paraphrase in front of the panel
        # instead of what the engine actually determined.
        text = "\n".join(dm.horizon_gap_lines([self.DEF, self.IDP]))
        self.assertIn(_NOT_APPLICABLE_REASON, text)
        self.assertIn("no multi-year figure from any source carrying this player", text)

    def test_two_different_reasons_in_one_state_both_survive(self):
        text = "\n".join(dm.horizon_gap_lines([self.IDP, self.KICKER]))
        self.assertIn("carrying this player", text)
        self.assertIn("sleeper_transcribed", text)

    def test_a_repeated_reason_is_not_repeated(self):
        text = "\n".join(dm.horizon_gap_lines([self.IDP, dict(self.IDP, name="B2")]))
        self.assertEqual(text.count("no multi-year figure from any source carrying this player"), 1)
        self.assertIn("UNKNOWN (2)", text)   # ...but both players are still counted

    def test_a_row_with_no_state_at_all_is_never_counted(self):
        # An unmatched player has no horizon state to report. Counting it would invent one.
        self.assertEqual(dm.horizon_gap_lines([self.UNMATCHED]), [])
        text = "\n".join(dm.horizon_gap_lines([self.DEF, self.UNMATCHED]))
        self.assertIn("1 player(s)", text)

    def test_a_known_row_with_a_missing_value_is_never_counted(self):
        # Contradictory input (state says known, value absent) is not this function's to
        # resolve -- it reports states it can trust, and stays silent otherwise.
        self.assertEqual(dm.horizon_gap_lines([dict(self.KNOWN, proj_3yr=None)]), [])

    def test_the_indent_is_a_parameter_not_a_hardcoded_context_shape(self):
        self.assertTrue(dm.horizon_gap_lines([self.DEF], indent="")[0].startswith("A blank"))


class HorizonStateSurvivesTheMergerTests(unittest.TestCase):
    """R16's carrying half, against the real committed baseline."""

    @classmethod
    def setUpClass(cls):
        cls.merger = dm.DataMerger()
        cls.pool = cls.merger.projections

    def _one(self, state: str) -> dict:
        rows = self.pool[self.pool["proj_3yr_state"] == state]
        self.assertFalse(rows.empty, f"the baseline carries no {state} row to test with")
        row = rows.iloc[0]
        return self.merger.merge_player(row["name"], position=row["position"], team=row.get("team"))

    def test_every_state_reaches_a_consumer(self):
        for state in ("known", "unknown", "not_applicable"):
            with self.subTest(state=state):
                self.assertEqual(self._one(state).get("proj_3yr_state"), state)

    def test_a_non_known_state_arrives_with_its_reason(self):
        for state in ("unknown", "not_applicable"):
            with self.subTest(state=state):
                self.assertTrue(self._one(state).get("proj_3yr_reason"))

    def test_the_two_opposite_absences_are_now_distinguishable_downstream(self):
        # This is the assertion that failed before R16: both arrived as the same missing key.
        na, unknown = self._one("not_applicable"), self._one("unknown")
        self.assertIsNone(na.get("proj_3yr"))
        self.assertIsNone(unknown.get("proj_3yr"))
        self.assertNotEqual(na["proj_3yr_state"], unknown["proj_3yr_state"])

    def test_a_table_with_no_such_column_gains_no_invented_state(self):
        # The Free Agent Finder and the Trade Value Chart have no multi-year figure to have a
        # state about. Built here rather than read off a baseline that may or may not carry a
        # free-agent export, so this asserts the guard rather than skipping when it matters.
        stateless = pd.DataFrame([{
            "name": "A Star", "norm_name": dm.normalize_name("A Star"),
            "position": "WR", "team": "CIN", "value": 100.0,
        }])
        out = self.merger.merge_player("A Star", df=stateless)
        self.assertTrue(out["matched"])
        self.assertNotIn("proj_3yr_state", out)
        self.assertNotIn("proj_3yr_reason", out)

    def test_the_state_vocabulary_is_closed(self):
        self.assertEqual(set(self.pool["proj_3yr_state"]), {"known", "unknown", "not_applicable"})

    def test_the_state_never_disagrees_with_the_value(self):
        known = self.pool[self.pool["proj_3yr_state"] == "known"]
        absent = self.pool[self.pool["proj_3yr_state"] != "known"]
        self.assertTrue(known["proj_3yr"].notna().all())
        self.assertTrue(absent["proj_3yr"].isna().all())

    def test_every_non_known_row_states_why(self):
        absent = self.pool[self.pool["proj_3yr_state"] != "known"]
        unexplained = absent[absent["proj_3yr_reason"].isna() | (absent["proj_3yr_reason"] == "")]
        self.assertTrue(unexplained.empty, f"{len(unexplained)} rows absent with no reason")

    def test_every_state_in_the_vocabulary_is_represented_in_the_pool(self):
        """Non-vacuity for everything above: if the baseline were all-known this file would be
        passing on an empty set.

        THIS WAS A SHARE AND `#474` SHOWED WHY THAT WAS THE WRONG SHAPE. It asserted non-known
        rows exceeded 25% of the pool -- a magnitude nobody argued for (`#56`), true only while
        IDP carried no multi-year figure at all. `#474` landed `proj_3yr` on every IDP row and
        the share fell to 8.6% (69 of 800), so a test whose subject is "the distinction is
        real" failed on a refresh that made the DATA better and the distinction no less real.

        What non-vacuity actually requires is that each state be REACHED, which is derived from
        the vocabulary rather than tuned to a proportion. Measured 2026-12-29: known 731,
        unknown 37 (kickers, "no multi-year figure on the sleeper_transcribed basis"),
        not_applicable 32 (team defenses, "no career arc to project"). Two distinct non-known
        states with two distinct reasons -- the share can fall to one row of each without the
        tests above going vacuous, and if any state empties out this fails."""
        present = set(self.pool["proj_3yr_state"].dropna())
        for state in ("known", "unknown", "not_applicable"):
            with self.subTest(state=state):
                self.assertIn(state, present,
                              f"no row in the pool is {state}, so the rows that would carry "
                              f"that reason are not being checked by anything above")
        non_known = int((self.pool["proj_3yr_state"] != "known").sum())
        self.assertGreater(non_known, 0)


class ContextConsumesTheStateTests(unittest.TestCase):
    """app.py is a Streamlit script and cannot be imported (see test_debate_chip_wiring.py);
    checked AST-scoped to build_context rather than by scanning the whole file."""

    def test_build_context_reports_the_gap_rather_than_leaving_a_blank(self):
        self.assertIn("horizon_gap_lines(roster_table)", _app_function("build_context"))

    def test_the_helper_is_imported_from_the_module_that_computes_the_state(self):
        self.assertIn("horizon_gap_lines", _APP_SOURCE.split("from league_format")[0])


def _keys_naming_more_than_one_group(projections) -> set:
    """name_keys that cover more than one position GROUP in the committed pool -- the keys
    _compute_percentiles refuses to assign a bot_research percentile to. Derived from the pool
    rather than listed, so it cannot go stale against it (#126)."""
    groups: dict = {}
    for norm, pos in zip(projections["norm_name"], projections["position"]):
        if pd.isna(pos):
            continue
        groups.setdefault(dm.name_key(norm), set()).add(dm.identity_namespace(pos))
    return {key for key, seen in groups.items() if len(seen) > 1}


class AiClaimsCannotSilentlyBecomeAuthoritativeTests(unittest.TestCase):
    """§18's last question, measured end to end rather than argued."""

    @classmethod
    def setUpClass(cls):
        cls.baseline = dm.DataMerger()
        priced = cls.baseline.projections[cls.baseline.projections["proj_3yr_state"] == "known"]
        # THE TARGET HAS TO BE ABLE TO CARRY A RESEARCH COMPONENT AT ALL, and `priced.iloc[0]`
        # is not guaranteed to be (#52 phase 6). _compute_percentiles segments the bot_research
        # pool by position group, and a name_key naming TWO groups names no pool -- so those
        # rows are deliberately ranked in neither and carry no percentile. This fixture took
        # whatever sorted first, which is "J Allen": the one name in this repository that is
        # canonically two different men (the Bills QB and a DL), and therefore the one target
        # that cannot reach the composite. Every test in this class is about what happens to a
        # claim ONCE IT IS IN the blend, so the fixture picks a target whose key names one pool,
        # and the ambiguous case is pinned on purpose below rather than met by accident here.
        cls.ambiguous_keys = _keys_naming_more_than_one_group(cls.baseline.projections)
        unambiguous = [row for _, row in priced.iterrows()
                       if dm.name_key(row["norm_name"]) not in cls.ambiguous_keys]
        assert unambiguous, "no priced player has an unambiguous name key; re-read this fixture"
        cls.target = unambiguous[0]["name"]
        cls.ambiguous_target = next(
            (row["name"] for _, row in priced.iterrows()
             if dm.name_key(row["norm_name"]) in cls.ambiguous_keys), None)

    def test_a_claim_about_an_ambiguously_keyed_player_is_ranked_in_neither_pool(self):
        """The consequence of the segmentation, pinned where it can be seen.

        A name_key that names two position groups names no pool, so bot_research rows under it
        get no percentile and contribute no weight -- deliberately: ranking an offensive player
        against defenders is the error the segmentation exists to prevent, and picking one pool
        by coin flip is that error with a tidier face. But the cost is real and was invisible:
        a confirmed, allowlisted, rank-bearing finding about one of these players silently does
        not count. Measured on the committed baseline: 19 of 745 keys, 40 players.

        This test exists so that the day someone decides those players should be rankable --
        by carrying the finding's own position, or by ranking in both pools and letting the
        query pick -- the change is visible here instead of surprising someone.
        """
        if self.ambiguous_target is None:
            self.skipTest("no priced player has an ambiguous name key on this baseline")
        self._plant(self.ambiguous_target, "ESPN", "ESPN has him #1 overall", 1)
        after = dm.DataMerger().composite_player_score(self.ambiguous_target)
        sources = [c["source"] for c in (after or {}).get("components", [])]
        self.assertNotIn("bot_research", sources)
        # Non-vacuity: the SAME planted claim does reach the composite for an unambiguous name,
        # so this is the key's ambiguity and not the plant failing to land.
        self._plant(self.target, "ESPN", "ESPN has him #1 overall", 1)
        reached = dm.DataMerger().composite_player_score(self.target)
        self.assertIn("bot_research", [c["source"] for c in (reached or {}).get("components", [])])

    def setUp(self):
        self._real = bot_research.FINDINGS_PATH
        self._tmp = tempfile.TemporaryDirectory()
        bot_research.FINDINGS_PATH = Path(self._tmp.name) / "bot_research.json"

    def tearDown(self):
        bot_research.FINDINGS_PATH = self._real
        self._tmp.cleanup()

    def _plant(self, name, source, claim, rank):
        """Plant a claim that actually reaches the composite.

        7.4 and 6.2a now gate a finding's NUMBER on an allowlisted cited source plus a second
        adjudication. Every test in this class is about what happens to a claim ONCE IT IS IN
        the blend -- how it is labelled, how much weight it carries -- so the fixture has to get
        it there, or the class would silently be measuring the gate instead and passing on an
        empty components list.
        """
        finding_id = bot_research.add_finding(name, source, claim, rank=rank)
        bot_research.confirm_finding(finding_id)
        return finding_id

    def test_a_planted_claim_arrives_labelled_as_research_never_as_a_source(self):
        self._plant(self.target, "ESPN", "ESPN has him #1 overall", 1)
        after = dm.DataMerger().composite_player_score(self.target)
        sources = [c["source"] for c in after["components"]]
        self.assertIn("bot_research", sources)
        self.assertNotIn("ESPN", sources)   # the cited outlet never becomes a composite source

    def test_a_planted_claim_carries_far_less_weight_than_any_structured_source(self):
        """THE STANDING FAILURE (`#377`), and `#441` made it say what it needs.

        It failed with `AssertionError: 0.25 not less than 0.169038857561848` -- two numbers,
        neither of them anything a reader can act on, for a condition that is entirely about
        the AGE OF THE COMMITTED EXPORTS and has a date attached to it.

        The guarantee holds while every structured source still outweighs a freshly planted
        claim by ten. Structured weights halve every `COMPOSITE_RECENCY_HALFLIFE_DAYS`; a
        planted claim is dated today and does not decay. So the bar expires, on a day that can
        be computed rather than discovered:

            keeptradecut     base 0.7    clears the bar until  89.1 days old
            dynastyprocess   base 1.0                         120.0
            fantasypros      base 1.0                         120.0
            draftsharks      base 1.3                         142.7

        THE LOWEST-WEIGHTED SOURCE BINDS, so the whole suite goes red once any export passes
        89.1 days. Measured 2026-12-21: the committed exports are 123-129 days old and the
        separation is 6.76x against the 10x bar -- it was 7.1x on 2026-12-17, so it erodes by
        roughly 0.085x a day.

        IT IS GENUINELY OWNER-GATED and `#415`'s diagnosis holds: computing the best case, a
        set of exports dated today gives a weakest structured weight of 0.70 against the 0.25
        this test needs, so a refresh does clear it. It also comes back -- about three months
        after each refresh -- which is worth knowing before treating it as one-off.
        """
        self._plant(self.target, "ESPN", "ESPN has him #1 overall", 1)
        after = dm.DataMerger().composite_player_score(self.target)
        components = {c["source"]: c for c in after["components"]}
        research = components.pop("bot_research")["weight"]
        self.assertTrue(components, "no structured source to compare against")
        weakest = min(components.values(), key=lambda c: c["weight"])
        self.assertLess(
            research * 10, weakest["weight"],
            self._staleness_report(research, weakest))

    @staticmethod
    def _staleness_report(research: float, weakest: dict) -> str:
        """What a reader has to do about it, DERIVED rather than written down (`#441`).

        Every number here comes from `data_merger`'s own constants and the component that
        actually failed, so the message cannot go stale the way a hand-written deadline would.
        """
        import math
        half_life = dm.COMPOSITE_RECENCY_HALFLIFE_DAYS
        base = dm.COMPOSITE_SOURCE_WEIGHTS.get(weakest["source"], 1.0)
        need = research * 10
        limit = half_life * math.log2(base / need) if need and base > need else 0.0
        date = weakest.get("source_date") or "undated"
        age = ""
        try:
            days = (datetime.today().date() - datetime.fromisoformat(str(date)).date()).days
            age = f", dated {date} -- {days} days ago"
        except (TypeError, ValueError):
            age = f", {date}"
        return (
            f"the {weakest['source']} export is too old for this guarantee to hold{age}. A "
            f"planted claim weighs {research:.4f}, so every structured source has to weigh "
            f"more than {need:.4f}; {weakest['source']} weighs {weakest['weight']:.4f}. Its "
            f"weight is base {base} halving every {half_life} days, so it clears the bar only "
            f"while it is under {limit:.1f} days old. REFRESH THE PROVIDER EXPORTS -- this "
            f"needs the owner's own accounts and no change here can substitute for it. "
            f"Expect it back roughly {limit:.0f} days after each refresh.")

    def test_the_record_states_the_claims_own_impact_rather_than_leaving_it_inferable(self):
        """The property is that the record SAYS what its impact is, never that a reader has to
        infer it from whether `rank` happens to be null. 6.2a widened that from two answers to
        four, and each one still names its own reason -- which is the point, not an exception
        to it: "not counting because nobody has confirmed it" and "not counting because it has
        no number" are different facts about a row."""
        unconfirmed = bot_research.add_finding(self.target, "ESPN", "ranked #1", rank=1)
        confirmed = self._plant("A Other", "ESPN", "ranked #2", 2)
        unlisted = bot_research.add_finding("C Third", "some blog", "ranked #3", rank=3)
        qualitative = bot_research.add_finding("B Backup", "ESPN", "likes the usage trend")
        by_id = {f["id"]: f for f in bot_research.load_findings()}
        self.assertEqual(by_id[confirmed]["composite_impact"], "low-weight input")
        self.assertEqual(by_id[unconfirmed]["composite_impact"],
                         "none -- awaiting a second adjudication")
        self.assertEqual(by_id[unlisted]["composite_impact"],
                         "none -- cited source is not on the composite allowlist")
        self.assertEqual(by_id[qualitative]["composite_impact"], "none")

    def test_a_qualitative_claim_never_reaches_the_composite_at_all(self):
        bot_research.add_finding(self.target, "ESPN", "looks like a breakout", rank=None)
        after = dm.DataMerger().composite_player_score(self.target)
        self.assertNotIn("bot_research", [c["source"] for c in after["components"]])

    def test_a_relative_comparison_is_structurally_barred_from_the_composite(self):
        self.assertNotIn(
            "bot_comparisons",
            {source for source, _ in dm._EXTERNAL_PERCENTILE_RULES},
        )

    def test_every_composite_component_keeps_origin_time_and_trust(self):
        c = None
        for name in self.baseline.projections["name"].dropna().unique()[:300]:
            c = self.baseline.composite_player_score(name)
            if c and len(c["components"]) > 1:
                break
        self.assertIsNotNone(c, "no multi-source composite in the baseline to check")
        for component in c["components"]:
            for field in ("source", "percentile", "source_date", "pool_size", "weight"):
                self.assertIn(field, component)

    def test_no_opinion_at_all_returns_absence_rather_than_a_fabricated_score(self):
        self.assertIsNone(self.baseline.composite_player_score("Nobody Whatsoever Xyz"))


class KindOfAbsenceStopsAtTheBoardTests(unittest.TestCase):
    def test_CHARACTERIZATION_the_board_says_which_anchor_but_never_why_an_input_was_missing(self):
        """#112. compute_draft_board emits bpa_source (which of four anchors produced the
        value) and confidence (derived from it), so a candidate can say where its number came
        from. It emits no reason for anything it did NOT have -- proj_3yr_state included -- so
        the kind-of-absence distinction R16 carried as far as the roster context does not reach
        the decision boundary or the Draft Room debate.

        Pinned, not endorsed: adding it changes the PickSnapshot candidate schema, the same
        frozen boundary #107 is parked on. Delete this test when #112 is settled; do not loosen
        it.
        """
        # dr.board_emitted_columns(), not an AST walk for a `results[[...]]` literal (#52 phase
        # 6.3). That pattern was the board's column list until the two inline lists were given
        # one home as BALANCED_BOARD_COLUMNS / UPSIDE_BOARD_COLUMNS -- at which point the slice
        # became a Name, the walk matched nothing, and `emitted` came back as an empty set. The
        # non-vacuity guard below is what caught that, doing exactly the job it was put there
        # for. Reading the names the board actually emits is both simpler and stronger than
        # re-deriving them from the syntax that happens to spell them today.
        emitted = draft_room.board_emitted_columns()
        self.assertIn("bpa_source", emitted)      # non-vacuity: this really is the column list
        self.assertIn("confidence", emitted)
        self.assertNotIn("proj_3yr_state", emitted)
        self.assertNotIn("proj_3yr_reason", emitted)

    def test_the_anchor_label_is_always_one_of_the_four_it_scores(self):
        # _confidence falls back to 35.0 for an unrecognised label; that branch is unreachable
        # only while every assignment stays inside the known set. Checked rather than assumed.
        source = Path(__file__).with_name("draft_room.py").read_text()
        assigned = set()
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant) \
                    and isinstance(node.value.value, str) and node.value.value.startswith(
                        ("points_vor", "position_relative")):
                assigned.add(node.value.value)
        self.assertTrue(assigned)
        self.assertTrue(assigned <= set(draft_room.CONFIDENCE_BY_SOURCE))

    def test_CHARACTERIZATION_unchecked_has_no_representation_anywhere(self):
        """#112. Of the eight states §18 names, "never checked" is the one with no
        representation at all: unknown, not-applicable, unavailable, stale and intentionally
        omitted each have at least one implementation, and disputed is resolved or excluded
        rather than carried. Nothing anywhere can say "nobody has looked for this yet".

        Pinned, not endorsed -- introducing it means deciding what would ever set it.
        Delete this test when #112 is settled.
        """
        here = Path(__file__).parent
        hits = []
        for path in sorted(here.glob("*.py")):
            if path.name.startswith(("test_", "run_", "compare_", "verify_", "cdme_")):
                continue
            for node in ast.walk(ast.parse(path.read_text())):
                if isinstance(node, ast.Constant) and isinstance(node.value, str) \
                        and node.value.strip().lower() in ("unchecked", "not_checked", "never_checked"):
                    hits.append(f"{path.name}:{node.lineno}")
        self.assertEqual(hits, [], f"an 'unchecked' state now exists -- settle #112: {hits}")


class AbsenceLabelsThatDoReachAConsumerTests(unittest.TestCase):
    """Five of the six absence-naming mechanisms in this codebase reach a consumer. Pinned so
    the ones that work keep working."""

    def test_a_failed_chair_report_is_relabelled_as_missing_for_the_next_chair(self):
        self.assertIn("MISSING information", llm_engine.UNAVAILABLE_REPORT)
        self.assertEqual(llm_engine._report_for_handoff("⚠️ boom"), llm_engine.UNAVAILABLE_REPORT)
        self.assertEqual(llm_engine._report_for_handoff("a real report"), "a real report")

    def test_a_position_with_no_starter_demand_is_omitted_rather_than_zeroed(self):
        doc = draft_room.replacement_levels.__doc__ or ""
        self.assertIn("OMITTED", doc)
        self.assertIn("never as zero", doc)

    def test_an_unmeasurable_waiting_cost_is_absent_rather_than_free(self):
        doc = draft_room._attach_waiting_cost.__doc__ or ""
        self.assertIn("None (not zero)", doc)

    def test_the_incomplete_profile_marker_is_a_named_constant_not_an_inline_blank(self):
        self.assertIn('INCOMPLETE_PLAYER_PROFILE = "Incomplete Player Profile"', _APP_SOURCE)
        self.assertIn("INCOMPLETE_PLAYER_PROFILE", _app_function("build_context"))


class TheCompositeWeightFormulaIsWhatItSaysItIsTests(unittest.TestCase):
    """`#415`: the corrected mechanism behind `#377`'s standing failure, pinned.

    `#377` recorded that the structured weights are "re-normalized across whichever sources have
    an opinion about that particular player", and concluded that its threshold "holds only when
    FEW ENOUGH sources happen to cover whatever player lands at index 0". That was a misreading
    of `composite_player_score`'s docstring, which says each source's VALUES become a percentile
    within its own pool -- nothing there renormalizes a WEIGHT.

    These tests exist so the correction cannot rot back. They compare production against the
    formula using THE SAME CLOCK on both sides, so neither is date-dependent (`#414`'s lesson:
    a test written against today's numbers is stale tomorrow by construction).
    """

    @classmethod
    def setUpClass(cls):
        merger = dm.DataMerger()
        cls.scored = []
        for name in list(merger.projections["name"].dropna().astype(str))[:400]:
            out = merger.composite_player_score(name)
            if out and out.get("components"):
                cls.scored.append((name, out["components"]))
        assert cls.scored, "no player priced; the baseline did not load"

    def test_every_component_weight_is_base_times_recency_times_pool_factor(self):
        """The formula, asserted against the production value rather than restated. A weight
        that did not factor this way would mean some fifth term entered it."""
        checked = 0
        for name, comps in self.scored:
            for c in comps:
                base = dm.COMPOSITE_SOURCE_WEIGHTS.get(c["source"], 1.0)
                pool = min(1.0, (c["pool_size"] or 0) / dm.COMPOSITE_MIN_TRUSTED_POOL_SIZE)
                expected = base * dm._recency_weight(c["source_date"]) * pool
                with self.subTest(player=name, source=c["source"]):
                    self.assertEqual(expected, c["weight"])
                checked += 1
        self.assertGreater(checked, 50, "too few components to have measured anything")

    def test_a_sources_weight_does_not_depend_on_how_many_sources_cover_the_player(self):
        """THE CLAIM `#377` GOT WRONG, tested directly. If weights were renormalized across
        covering sources, one source's weight would differ between a player covered by one and
        a player covered by four."""
        # GROUPED BY THE SOURCE'S OWN INPUTS, which is the correction this test needed itself.
        # A first version grouped by source alone and failed on `draftsharks`, which carries a
        # PER-PLAYER `source_date` (2026-08-19 and 2026-08-25 both appear) -- two legitimate
        # weights from two legitimate dates, not a dependence on anybody else's opinion. The
        # invariant is that holding a source's OWN date and pool fixed, the weight does not move
        # with the component count.
        groups = {}
        for _name, comps in self.scored:
            for c in comps:
                key = (c["source"], c["source_date"], c["pool_size"])
                groups.setdefault(key, {}).setdefault(len(comps), set()).add(c["weight"])

        spanning = [k for k, per_count in groups.items() if len(per_count) > 1]
        self.assertTrue(spanning,
                        "no (source, date, pool) group appears at more than one component "
                        "count, so this test could not have detected a dependence either way")
        for key, per_count in groups.items():
            distinct = set().union(*per_count.values())
            with self.subTest(source=key[0], as_of=key[1], pool=key[2]):
                self.assertEqual(
                    1, len(distinct),
                    f"{key[0]} (as of {key[1]}, pool {key[2]}) carries {len(distinct)} different "
                    f"weights across component counts {sorted(per_count)}; its weight depends on "
                    "who else has an opinion about the player")

    def test_only_the_structured_side_of_the_research_comparison_decays(self):
        """WHY `#377` FAILS, and why it must keep failing until the baseline is refreshed.

        `bot_research.add_finding` stamps `datetime.now()` and takes no date parameter, so a
        planted claim is always dated today and always carries recency 1.0. The structured
        baseline is not. Recency therefore penalises one side of the comparison only, and the
        separation the engine delivers shrinks as the data ages -- which is a real erosion of a
        safety property, not an unstable threshold.
        """
        import inspect
        sig = inspect.signature(bot_research.add_finding)
        self.assertNotIn("date", sig.parameters,
                         "add_finding grew a date parameter; a planted claim can now be dated, "
                         "so re-derive whether this comparison still has only one decaying side")
        # The separation is a pure function of the baseline's age. Asserted as a RELATION, with
        # no today-dependent number in it.
        weakest = min(dm.COMPOSITE_SOURCE_WEIGHTS[s] for s in
                      ("draftsharks", "dynastyprocess", "fantasypros", "keeptradecut"))
        fresh = weakest * dm._recency_weight(datetime.now().date().isoformat())
        aged = weakest * dm._recency_weight(
            (datetime.now().date() - timedelta(days=dm.COMPOSITE_RECENCY_HALFLIFE_DAYS)).isoformat())
        self.assertAlmostEqual(fresh / 2, aged, places=9,
                               msg="one half-life must halve a structured source's weight")
        self.assertLess(aged, fresh,
                        "a structured source does not decay, so nothing erodes the separation "
                        "and `#377`'s diagnosis would need re-deriving")




class THESTANDINGFAILURESaysWhatToDoAboutIt(unittest.TestCase):
    """`#441`. `#377` has been red for the whole of this chain and failed with:

        AssertionError: 0.25 not less than 0.169038857561848

    Two numbers, neither of them anything a reader can act on, for a condition that is entirely
    about the AGE of the committed exports and has a date attached to it.

    THE DEADLINE IS COMPUTABLE AND NOBODY HAD COMPUTED IT. Structured weights halve every
    `COMPOSITE_RECENCY_HALFLIFE_DAYS`; a planted claim is dated today and does not decay. So the
    lowest-weighted source binds, and the whole suite goes red the day it passes that age:

        keeptradecut   base 0.7   89.1 days      dynastyprocess  base 1.0   120.0 days
        fantasypros    base 1.0   120.0 days     draftsharks     base 1.3   142.7 days

    Measured 2026-12-21: the exports are 123-129 days old, separation 6.76x against a 10x bar,
    eroding about 0.085x a day from the 7.1x recorded on 2026-12-17.

    AND IT IS GENUINELY OWNER-GATED, which this item CHECKED rather than assumed: computing the
    best case, exports dated today give a weakest structured weight of 0.70 against the 0.25
    needed, so a refresh does clear it. `#415`'s diagnosis holds.
    """

    #: The failing test's own report builder, reached without running the failure itself.
    REPORT = staticmethod(
        lambda research, weakest:
        AiClaimsCannotSilentlyBecomeAuthoritativeTests._staleness_report(research, weakest))

    @staticmethod
    def _weakest(source="keeptradecut", weight=0.169, date="2026-08-20"):
        return {"source": source, "weight": weight, "source_date": date}

    def test_the_report_names_the_source_the_owner_has_to_refresh(self):
        text = self.REPORT(0.025, self._weakest())
        self.assertIn("keeptradecut", text)
        self.assertIn("2026-08-20", text)
        self.assertIn("REFRESH THE PROVIDER EXPORTS", text)

    def test_the_deadline_MOVES_with_the_half_life(self):
        """Derived, not written down. A hand-typed "89 days" would be a second home for a
        number `data_merger` owns, and the first constant change would make it a lie."""
        import math
        base = dm.COMPOSITE_SOURCE_WEIGHTS["keeptradecut"]
        half = dm.COMPOSITE_RECENCY_HALFLIFE_DAYS
        expected = half * math.log2(base / 0.25)
        self.assertIn(f"under {expected:.1f} days old", self.REPORT(0.025, self._weakest()))

        saved = dm.COMPOSITE_RECENCY_HALFLIFE_DAYS
        try:
            dm.COMPOSITE_RECENCY_HALFLIFE_DAYS = saved * 2
            doubled = self.REPORT(0.025, self._weakest())
        finally:
            dm.COMPOSITE_RECENCY_HALFLIFE_DAYS = saved
        self.assertIn(f"under {expected * 2:.1f} days old", doubled,
                      "the deadline did not follow the half-life, so it is written down "
                      "somewhere rather than derived")

    def test_the_deadline_MOVES_with_the_sources_own_weight(self):
        """The binding source is whichever weighs least, so the deadline is a property of that
        source and not a constant of the suite."""
        import math
        half = dm.COMPOSITE_RECENCY_HALFLIFE_DAYS
        for name in ("keeptradecut", "draftsharks"):
            with self.subTest(source=name):
                base = dm.COMPOSITE_SOURCE_WEIGHTS[name]
                expected = half * math.log2(base / 0.25)
                self.assertIn(f"under {expected:.1f} days old",
                              self.REPORT(0.025, self._weakest(source=name)))

    def test_an_undated_export_still_gets_a_report_rather_than_a_traceback(self):
        """`#187` one level in: a message that raised while explaining a failure would replace
        an actionable report with a stack trace about the report."""
        for date in (None, "", "not-a-date", 17):
            with self.subTest(source_date=date):
                text = self.REPORT(0.025, self._weakest(date=date))
                self.assertIn("REFRESH THE PROVIDER EXPORTS", text)

    def test_the_report_is_useless_if_it_cannot_say_how_long_is_left(self):
        """Non-vacuity. If the separation is already impossible -- a base weight at or below
        the bar -- there is no age that clears it, and saying "under 0.0 days" would be worse
        than saying nothing. It reports 0.0, which reads as the true "no age clears this"."""
        text = self.REPORT(0.25, self._weakest(weight=0.1))
        self.assertIn("under 0.0 days old", text,
                      "a bar nothing can clear is reported as if some age would")


if __name__ == "__main__":
    unittest.main()
