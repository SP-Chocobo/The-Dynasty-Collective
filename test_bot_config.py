import shutil
import tempfile
import unittest
from pathlib import Path

import bot_config as bc


class BotConfigTests(unittest.TestCase):
    """Points CONFIG_PATH at a throwaway temp file for the duration of each test, never
    touching real data/bot_config.json."""

    def setUp(self):
        self._tmpdir = tempfile.mkdtemp()
        self._orig_path = bc.CONFIG_PATH
        bc.CONFIG_PATH = Path(self._tmpdir) / "bot_config.json"
        self.addCleanup(lambda: shutil.rmtree(self._tmpdir, ignore_errors=True))
        self.addCleanup(setattr, bc, "CONFIG_PATH", self._orig_path)

    # -- role providers ---------------------------------------------------------------------

    def test_no_config_saved_yet_returns_recommended_defaults(self):
        self.assertEqual(bc.load_role_providers(), bc.DEFAULT_ROLE_PROVIDERS)

    def test_set_role_provider_round_trips(self):
        bc.set_role_provider("beat", "openai")
        self.assertEqual(bc.load_role_providers()["beat"], "openai")

    def test_set_role_provider_leaves_other_roles_at_default(self):
        bc.set_role_provider("beat", "openai")
        providers = bc.load_role_providers()
        self.assertEqual(providers["quant"], bc.DEFAULT_ROLE_PROVIDERS["quant"])
        self.assertEqual(providers["moderator"], bc.DEFAULT_ROLE_PROVIDERS["moderator"])

    def test_set_role_provider_rejects_unknown_role(self):
        self.assertFalse(bc.set_role_provider("not_a_role", "claude"))
        self.assertEqual(bc.load_role_providers(), bc.DEFAULT_ROLE_PROVIDERS)

    def test_set_role_provider_rejects_unknown_provider(self):
        self.assertFalse(bc.set_role_provider("beat", "not_a_provider"))
        self.assertEqual(bc.load_role_providers()["beat"], bc.DEFAULT_ROLE_PROVIDERS["beat"])

    def test_reset_role_providers_clears_back_to_defaults(self):
        bc.set_role_provider("beat", "openai")
        bc.set_role_provider("quant", "gemini")
        bc.reset_role_providers()
        self.assertEqual(bc.load_role_providers(), bc.DEFAULT_ROLE_PROVIDERS)

    def test_the_default_assignment_is_an_openly_arbitrary_deal_not_a_vendor_claim(self):
        """INVERTS a test that asserted DEFAULT_ROLE_PROVIDERS matched ROLE_INFO's per-role
        `recommended` field. That field is gone, and its removal is the point.

        Measured: the four hand-justified picks (quant->claude, beat->gemini,
        contrarian->openai, moderator->claude) are EXACTLY what cycling PROVIDERS in
        declaration order across ROLES produces. They were arbitrary first and rationalised
        afterwards -- which is why three of the four `why` strings argued for something other
        than the vendor attached to them, and why one of them (beat) had its justification
        retracted in place at d871078 while the recommendation it justified stayed put.

        Nothing in this repository has ever measured which family suits which chair. A
        recommendation may come back when it carries the benchmark run that produced it; until
        then the assignment is a stated-arbitrary deal and this test holds it to that."""
        cycled = {role: bc.PROVIDERS[i % len(bc.PROVIDERS)] for i, role in enumerate(bc.ROLES)}
        self.assertEqual(bc.DEFAULT_ROLE_PROVIDERS, cycled)
        for role in bc.ROLES:
            self.assertNotIn("recommended", bc.ROLE_INFO[role],
                             "a per-role vendor recommendation came back -- it may, but only "
                             "with the measurement that supports it (see ASSIGNMENT_RULE)")
            self.assertNotIn("why", bc.ROLE_INFO[role])

    def test_a_single_key_user_gets_every_chair_rather_than_one(self):
        """The defect this replaced, measured against the old hardcoded defaults: a Gemini-only
        or OpenAI-only user got 1 of 4 chairs, and in both cases the dead one was the MODERATOR
        -- the chair that writes the verdict, the action item, the to-do directives and the
        source findings."""
        for only in bc.PROVIDERS:
            with self.subTest(only=only):
                assignment = bc.default_role_providers([only])
                self.assertEqual(set(assignment.values()), {only})
                self.assertEqual(len(assignment), len(bc.ROLES))

    def test_a_three_key_user_sees_exactly_what_they_saw_before(self):
        """The repair is free for anyone already set up: the keys-derived rule reproduces the
        previous shipped assignment when all three keys are present."""
        self.assertEqual(bc.default_role_providers(), 
                         {"quant": "claude", "beat": "gemini",
                          "contrarian": "openai", "moderator": "claude"})

    def test_two_keys_deal_across_both_rather_than_stranding_a_chair(self):
        assignment = bc.default_role_providers(["claude", "openai"])
        self.assertEqual(set(assignment.values()), {"claude", "openai"})

    def test_an_unknown_or_empty_provider_set_falls_back_rather_than_returning_nothing(self):
        """A config screen still has to render a selectable value before any key exists, and an
        empty assignment would be a different kind of lie than an unreachable one."""
        self.assertEqual(bc.default_role_providers([]), bc.DEFAULT_ROLE_PROVIDERS)
        self.assertEqual(bc.default_role_providers(["nosuchvendor"]), bc.DEFAULT_ROLE_PROVIDERS)

    def test_a_saved_choice_still_wins_even_when_its_key_is_missing(self):
        """`available` fills gaps; it does not overrule the user. Someone who deliberately
        pointed a chair at a provider they are about to add a key for should not find the app
        has quietly moved it."""
        bc.set_role_provider("quant", "openai")
        self.assertEqual(bc.load_role_providers(["claude"])["quant"], "openai")
        self.assertEqual(bc.load_role_providers(["claude"])["beat"], "claude")

    def test_no_names_saved_returns_default_labels(self):
        names = bc.load_role_names()
        for role in bc.ROLES:
            self.assertEqual(names[role], bc.ROLE_INFO[role]["default_name"])

    def test_set_role_name_round_trips_and_strips_whitespace(self):
        bc.set_role_name("beat", "  Freddy  ")
        self.assertEqual(bc.load_role_names()["beat"], "Freddy")

    def test_set_role_name_rejects_blank_name(self):
        self.assertFalse(bc.set_role_name("beat", "   "))
        self.assertEqual(bc.load_role_names()["beat"], bc.ROLE_INFO["beat"]["default_name"])

    def test_set_role_name_rejects_unknown_role(self):
        self.assertFalse(bc.set_role_name("not_a_role", "Freddy"))

    def test_reset_role_names_clears_back_to_defaults(self):
        bc.set_role_name("beat", "Freddy")
        bc.reset_role_names()
        self.assertEqual(bc.load_role_names()["beat"], bc.ROLE_INFO["beat"]["default_name"])

    # -- whose decision each chair's provider was (`#402`) ------------------------------------

    def test_a_chair_nobody_chose_reports_dealt_and_a_chosen_one_reports_chosen(self):
        """`load_role_providers` merges a saved choice with a round-robin fallback and returns
        one id, so the surface could not tell whether a provider was the user's decision or
        this app's arbitrary one. They are different facts and only one of them needs
        ASSIGNMENT_RULE printed beside it."""
        self.assertEqual({r: bc.DEALT for r in bc.ROLES}, bc.role_provider_sources())
        bc.set_role_provider("beat", "openai")
        sources = bc.role_provider_sources()
        self.assertEqual(bc.CHOSEN, sources["beat"])
        self.assertEqual([bc.DEALT] * 3, [sources[r] for r in bc.ROLES if r != "beat"])

    def test_the_sources_cover_exactly_the_chairs(self):
        self.assertEqual(set(bc.ROLES), set(bc.role_provider_sources()))

    def test_a_chair_reported_chosen_really_carries_what_was_saved(self):
        """The two functions describe the same merge from opposite sides, so they can disagree.
        If they ever do, the page labels a dealt provider as the user's own choice -- which is
        precisely the claim ASSIGNMENT_RULE exists to avoid making."""
        bc.set_role_provider("contrarian", "gemini")
        providers, sources = bc.load_role_providers(), bc.role_provider_sources()
        self.assertEqual(bc.CHOSEN, sources["contrarian"])
        self.assertEqual("gemini", providers["contrarian"])
        for role in bc.ROLES:
            if sources[role] == bc.DEALT:
                self.assertEqual(bc.DEFAULT_ROLE_PROVIDERS[role], providers[role],
                                 f"{role} is reported DEALT but does not hold the dealt value")

    # -- role models --------------------------------------------------------------------------

    def test_no_models_saved_defaults_to_empty_string_for_every_role(self):
        models = bc.load_role_models()
        for role in bc.ROLES:
            self.assertEqual(models[role], "")

    def test_set_role_model_round_trips_and_strips_whitespace(self):
        bc.set_role_model("quant", "  claude-opus-5  ")
        self.assertEqual(bc.load_role_models()["quant"], "claude-opus-5")

    def test_set_role_model_to_empty_string_is_a_valid_clear(self):
        bc.set_role_model("quant", "claude-opus-5")
        bc.set_role_model("quant", "")
        self.assertEqual(bc.load_role_models()["quant"], "")

    def test_set_role_model_rejects_unknown_role(self):
        self.assertFalse(bc.set_role_model("not_a_role", "claude-opus-5"))

    def test_reset_role_models_clears_every_override(self):
        bc.set_role_model("quant", "claude-opus-5")
        bc.set_role_model("beat", "gemini-2.0-pro")
        bc.reset_role_models()
        models = bc.load_role_models()
        self.assertEqual(models["quant"], "")
        self.assertEqual(models["beat"], "")

    # -- these three settings don't clobber each other -----------------------------------------

    def test_provider_name_and_model_settings_are_independent(self):
        bc.set_role_provider("quant", "gemini")
        bc.set_role_name("quant", "Freddy")
        bc.set_role_model("quant", "gemini-2.0-pro")
        self.assertEqual(bc.load_role_providers()["quant"], "gemini")
        self.assertEqual(bc.load_role_names()["quant"], "Freddy")
        self.assertEqual(bc.load_role_models()["quant"], "gemini-2.0-pro")
        bc.reset_role_providers()
        # Resetting providers shouldn't touch the name/model overrides.
        self.assertEqual(bc.load_role_names()["quant"], "Freddy")
        self.assertEqual(bc.load_role_models()["quant"], "gemini-2.0-pro")

    # -- moderator personality ------------------------------------------------------------------

    def test_no_personality_set_returns_empty_string(self):
        self.assertEqual(bc.load_moderator_personality(), "")

    def test_set_personality_round_trips(self):
        bc.set_moderator_personality("Blunt")
        self.assertEqual(bc.load_moderator_personality(), "Blunt")

    def test_set_personality_rejects_unknown_value(self):
        self.assertFalse(bc.set_moderator_personality("Sarcastic"))
        self.assertEqual(bc.load_moderator_personality(), "")

    def test_clearing_personality_with_empty_string_is_valid(self):
        bc.set_moderator_personality("Blunt")
        ok = bc.set_moderator_personality("")
        self.assertTrue(ok)
        self.assertEqual(bc.load_moderator_personality(), "")



class ThePageCarriesTheRuleAndDoesNotRestateIt(unittest.TestCase):
    """`#402`. ASSIGNMENT_RULE denies a claim: that the round-robin order means something. Two
    comments pointed readers at it and no surface printed it, so the chairs rendered as a bare
    "Provider - Model" and the silence made the assignment look deliberate.

    Read through `ui_source`, never by opening `app.py` -- `#390` is the test that did the
    latter and would have gone on passing after the code it policed moved out of that file.

    RE-POINTED AT `#416`, and the reason belongs here rather than in a commit message. All
    three asked whether `app.py` CALLED `role_provider_sources` and compared against `DEALT`,
    because at `#402` the page did both. `#416` moved that derivation into
    `bot_config.routing_table` so a second surface could not spell it again (`#126`), and all
    three then failed with "no UI module contains 'role_provider_sources'" -- a guard noticing
    its subject had moved, which is the `#390` family seen from the other side. What they
    defend is unchanged: the rule has ONE home, every consumer PLACES it, and no consumer
    re-derives dealt-ness. The page's whole involvement is now two captions, so that is what is
    asked of it; the rule's ARRIVAL is asked of the producer by value, because an AST check
    that the note mentions the constant would pass on a note that formatted it away.
    """

    NEEDLE = "routing_table"

    def setUp(self):
        """A throwaway config, because the some-dealt branch needs a SAVED CHOICE and a test
        that wrote one to the real file would change the owner's routing."""
        self.tmp = Path(tempfile.mkdtemp())
        self._real = bc.CONFIG_PATH
        bc.CONFIG_PATH = self.tmp / "bc.json"

    def tearDown(self):
        bc.CONFIG_PATH = self._real
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _tree(self):
        import ast

        import ui_source
        return ast.parse(ui_source.unit_containing(self.NEEDLE))

    def test_the_page_places_the_rule_rather_than_fetching_the_constant(self):
        """Half of what `#402` guarded. The other half is
        `test_the_dealt_note_carries_the_rule_on_every_branch_that_has_one`; neither can go green while a reader sees a bare
        "Provider - Model"."""
        import ast
        placed = [n for n in ast.walk(self._tree())
                  if isinstance(n, ast.Constant) and n.value == "dealt_note"]
        self.assertTrue(placed, "the page never places `dealt_note`, so the chairs are shown "
                                "with no statement that the order is arbitrary")

    def test_the_dealt_note_carries_the_rule_on_every_branch_that_has_one(self):
        """Asked by VALUE: whatever the producer composes, the rule is inside it whenever any
        chair was dealt.

        ALL THREE BRANCHES, and the third is why. `dealt_note` is bare ASSIGNMENT_RULE when every
        chair is dealt, the rule PREFIXED BY THE LABELS when only some are, and None when none
        are. The first version of this test asserted one value against the all-dealt case -- the
        only state reachable without writing a saved choice -- and a mutation that dropped the
        rule from the some-dealt branch SURVIVED it. That branch is the one a reader reaches by
        configuring a second key, i.e. by doing the thing the panel asks for.
        """
        alone = [bc.PROVIDERS[0]]
        every = bc.routing_table(available=alone)
        self.assertEqual(len(bc.ROLES), len(every["dealt_labels"]))
        self.assertEqual(bc.ASSIGNMENT_RULE, every["dealt_note"],
                         "with every chair dealt the note restates the rule and nothing else")

        self.assertTrue(bc.set_role_provider(bc.ROLES[0], bc.PROVIDERS[0]))
        some = bc.routing_table(available=alone)
        self.assertEqual(len(bc.ROLES) - 1, len(some["dealt_labels"]),
                         "the saved choice did not take, so this is still the all-dealt branch")
        self.assertIn(bc.ASSIGNMENT_RULE, some["dealt_note"])
        self.assertNotEqual(bc.ASSIGNMENT_RULE, some["dealt_note"],
                            "the dealt chairs are not named, so a reader cannot tell which of "
                            "them the rule is about")
        for label in some["dealt_labels"]:
            self.assertIn(label, some["dealt_note"])

        for role in bc.ROLES:
            self.assertTrue(bc.set_role_provider(role, bc.PROVIDERS[0]))
        none = bc.routing_table(available=alone)
        self.assertEqual([], none["dealt_labels"])
        self.assertIsNone(none["dealt_note"],
                          "nothing was dealt, so there is no default assignment to explain")

    def test_the_page_never_says_the_rule_in_its_own_words(self):
        """A second copy is how the two drift until the page denies a claim the constant no
        longer makes (`#126`). Asked of string LITERALS in code, not of prose anywhere."""
        import ast
        opening = bc.ASSIGNMENT_RULE.split(".")[0][:34]
        copies = [n.value for n in ast.walk(self._tree())
                  if isinstance(n, ast.Constant) and isinstance(n.value, str)
                  and opening in n.value]
        self.assertEqual([], copies, "the rule is retyped on the page; it has one home")

    def test_the_page_asks_the_producer_and_re_derives_nothing(self):
        """`#338`: the render layer computes nothing. BOTH arms, because the negative one alone
        passes on a page that dropped the panel entirely."""
        import ast
        tree = self._tree()
        asks = [n for n in ast.walk(tree)
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                and n.func.attr == self.NEEDLE]
        self.assertTrue(asks, f"the page never calls {self.NEEDLE}")
        own = sorted({n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)
                      and n.attr in ("role_provider_sources", "DEALT")})
        self.assertEqual([], own, f"the page re-derives dealt-ness itself ({own}); that is the "
                                  "second implementation of a merge")

class TheRoutingTableComposesWhatEveryPageUsedToTests(unittest.TestCase):
    """`#416`: `routing_table` is the one home for the chair picture.

    `app.py` decided all of this inline -- which of three independence captions a reader sees,
    and whether naming the dealt chairs tells them anything -- and the served surface would have
    had to spell it again (`#126`). These tests pin the RULES, not the markup, because the rules
    are what moved.
    """

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self._real = bc.CONFIG_PATH
        bc.CONFIG_PATH = self.tmp / "bc.json"

    def tearDown(self):
        bc.CONFIG_PATH = self._real
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_every_chair_appears_exactly_once(self):
        table = bc.routing_table()
        self.assertEqual(list(bc.ROLES), [c["role"] for c in table["chairs"]])

    def test_a_single_key_is_one_voice_and_says_agreement_is_not_corroboration(self):
        """THE BRANCH THAT MATTERS. With one key every chair is dealt to the same provider, and
        "the Contrarian didn't dispute it" then means one model declined to argue with itself.
        The caption has to say that, not merely count."""
        only = bc.PROVIDERS[0]
        table = bc.routing_table(available=[only])
        self.assertEqual(1, table["distinct_voices"])
        self.assertEqual(bc.VOICES_ALONE, table["voices_state"])
        self.assertIn("not corroboration", table["voices_note"])
        self.assertEqual({only}, {c["provider"] for c in table["chairs"]})

    def test_several_keys_report_a_count_rather_than_a_warning(self):
        table = bc.routing_table(available=list(bc.PROVIDERS))
        self.assertGreater(table["distinct_voices"], 1)
        self.assertEqual(bc.VOICES_PLURAL, table["voices_state"])
        self.assertIn(str(table["distinct_voices"]), table["voices_note"])

    def test_a_chair_the_owner_picked_is_chosen_and_the_rest_stay_dealt(self):
        role = bc.ROLES[0]
        bc.set_role_provider(role, bc.PROVIDERS[-1])
        by_role = {c["role"]: c for c in bc.routing_table()["chairs"]}
        self.assertEqual(bc.CHOSEN, by_role[role]["source"])
        for other in bc.ROLES[1:]:
            self.assertEqual(bc.DEALT, by_role[other]["source"])

    def test_the_dealt_chairs_are_named_only_when_naming_them_distinguishes(self):
        """The owner's rule is clean dissemination, not everything that fits. With every chair
        dealt, four labels restate the rule's own first clause; with some chosen, the list is
        the only thing that says WHICH."""
        self.assertEqual(bc.ASSIGNMENT_RULE, bc.routing_table()["dealt_note"],
                         "with every chair dealt the note must be the bare rule")
        bc.set_role_provider(bc.ROLES[0], bc.PROVIDERS[-1])
        mixed = bc.routing_table()["dealt_note"]
        self.assertIn("Assigned by default:", mixed)
        self.assertNotIn(bc.ROLE_INFO[bc.ROLES[0]]["label"], mixed,
                         "a CHOSEN chair was listed among the dealt ones")

    def test_with_no_chair_dealt_there_is_no_note_at_all(self):
        for role in bc.ROLES:
            bc.set_role_provider(role, bc.PROVIDERS[0])
        self.assertIsNone(bc.routing_table()["dealt_note"])

    def test_an_unpinned_model_is_None_rather_than_blank(self):
        """`#187`: a chair with no model runs the provider's own default, which is a different
        fact from a chair pinned to one. A "" would render as an empty cell and say neither."""
        table = bc.routing_table()
        self.assertTrue(all(c["model"] is None for c in table["chairs"]))
        bc.set_role_model(bc.ROLES[0], "some-model")
        by_role = {c["role"]: c for c in bc.routing_table()["chairs"]}
        self.assertEqual("some-model", by_role[bc.ROLES[0]]["model"])
        bc.set_role_model(bc.ROLES[0], "")
        by_role = {c["role"]: c for c in bc.routing_table()["chairs"]}
        self.assertIsNone(by_role[bc.ROLES[0]]["model"],
                          "clearing a pin left an empty string behind")

    def test_a_chair_pointed_at_a_provider_with_no_key_is_marked_unreachable(self):
        """Declines LOUDLY rather than skipping. This needs two registered providers to have one
        without a key, and the first draft called `skipTest` -- which `skip_gates` caught, and
        rightly: a registry that shrank to one provider would have silently stopped running this
        while still reporting green, which is the one thing a skip buys and the thing this repo
        does not want (`#187` -- an absence carries its reason, and nothing hears a skip)."""
        self.assertGreaterEqual(
            len(bc.PROVIDERS), 2,
            "only one provider is registered, so no chair can point at a provider without a key "
            "and this test now covers nothing")
        have, lack = bc.PROVIDERS[0], bc.PROVIDERS[1]
        bc.set_role_provider(bc.ROLES[0], lack)
        by_role = {c["role"]: c for c in
                   bc.routing_table(available=[have])["chairs"]}
        self.assertFalse(by_role[bc.ROLES[0]]["reachable"])

    def test_it_explains_why_it_offers_no_model_candidates(self):
        """The candidate list is a live lookup per provider that only `app.py` performs and
        never persists, so a surface without that cache has none. `#187`: it says so."""
        basis = bc.routing_table()["model_basis"]
        self.assertIn("app.py", basis)
        self.assertIn("default", basis)

    def test_it_reads_no_credential(self):
        """The owner's ruling (2026-12-17): routing is configuration, keys are not. `available`
        is passed IN by a caller that measured the environment, so this module answers a routing
        question and never a credential one.

        Asked of the CODE, with the docstring stripped. This function's own prose has to name
        `is_configured` to say WHO measures the environment, so a substring scan over the whole
        source fired on the corrected file -- `#399`'s shape: a scan that cannot tell a claim
        from the prose explaining it. The strip is asserted to have happened, because a silent
        no-op would leave this passing for the wrong reason.
        """
        import ast
        import inspect
        fn = ast.parse(inspect.getsource(bc.routing_table)).body[0]
        doc = fn.body[0]
        self.assertTrue(isinstance(doc, ast.Expr) and isinstance(doc.value, ast.Constant)
                        and isinstance(doc.value.value, str),
                        "routing_table has no docstring, so this test is stripping something "
                        "else -- re-read it before trusting the result")
        fn.body = fn.body[1:]
        code = ast.unparse(fn)
        for forbidden in ("api_key", "os.environ", "getenv", "is_configured"):
            self.assertNotIn(forbidden, code)


if __name__ == "__main__":
    unittest.main()
