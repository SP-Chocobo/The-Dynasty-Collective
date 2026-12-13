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
    """

    NEEDLE = "role_provider_sources"

    def _tree(self):
        import ast

        import ui_source
        return ast.parse(ui_source.unit_containing(self.NEEDLE))

    def test_the_page_prints_the_rule_from_its_one_home(self):
        import ast
        reads = [n for n in ast.walk(self._tree())
                 if isinstance(n, ast.Attribute) and n.attr == "ASSIGNMENT_RULE"]
        self.assertTrue(reads, "the page never reads bot_config.ASSIGNMENT_RULE, so the chairs "
                               "are shown with no statement that the order is arbitrary")

    def test_the_page_never_says_the_rule_in_its_own_words(self):
        """A second copy is how the two drift until the page denies a claim the constant no
        longer makes (`#126`). Asked of string LITERALS in code, not of prose anywhere."""
        import ast
        opening = bc.ASSIGNMENT_RULE.split(".")[0][:34]
        copies = [n.value for n in ast.walk(self._tree())
                  if isinstance(n, ast.Constant) and isinstance(n.value, str)
                  and opening in n.value]
        self.assertEqual([], copies, "the rule is retyped on the page; it has one home")

    def test_the_page_asks_the_producer_which_chairs_were_dealt(self):
        """`#338`: the render layer computes nothing. The page must not re-derive dealt-ness by
        reading the saved config itself, which is the second implementation of a merge."""
        import ast
        tree = self._tree()
        calls = [n for n in ast.walk(tree)
                 if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                 and n.func.attr == self.NEEDLE]
        self.assertTrue(calls, f"the page never calls {self.NEEDLE}")
        self.assertTrue([n for n in ast.walk(tree)
                         if isinstance(n, ast.Attribute) and n.attr == "DEALT"],
                        "the page never compares against bot_config.DEALT, so it is deciding "
                        "for itself what counts as dealt")


if __name__ == "__main__":
    unittest.main()
