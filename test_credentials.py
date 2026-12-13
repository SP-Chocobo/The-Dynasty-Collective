"""`#406` — the credential layer's provider hardcoding, and the guard that makes it loud.

The owner's requirement, verbatim:

    api keys need to be agnostic, not tied to specific models, companies, etc. if i wanted to
    integrate kimi k2 or grok, that should not fight the language used

`providers.py` already is that: a frozen `Provider` carrying `id`, `label`, `key_field` and an
`is_configured` callable. `#348` recorded that `app.py` holds THREE tables hardcoded to the same
three providers anyway. **It is five.** The two `#348` missed are the session-state defaults and
the bare-token prefix sniffer inside `parse_credentials_blob`, and the sniffer is the one that
matters most, for the reason recorded under the ordering test below.

WHY THIS GUARDS RATHER THAN COLLAPSES. The collapse -- deriving all five from the registry -- is
the real repair and it is `#348`'s. It is not done here, because **none of this had a single
test** before this module: refactoring untested credential plumbing is how a paste-a-`.env` flow
stops recognising a key with nothing failing. What a guard can do today is make the hardcoding
SAFE: the defect the owner described is a provider registered in one place and missing from the
other five, and that is exactly what these tests catch, the moment it happens, by name.

Read through `ui_source`, never by opening `app.py` -- `#390` is the test that did the latter
and would have gone on passing after the code it policed moved out of that file.
"""
from __future__ import annotations

import ast
import re
import unittest

import llm_engine  # noqa: F401 -- registers the providers; the registry is EMPTY without it
import providers
import ui_source


def _override_field(provider_id: str) -> str:
    """The session-state key a provider's pasted key lands in. `app.py` builds this name the
    same way, at `st.session_state.get(f"{provider}_api_key_override")`, which is why the shape
    is derived here rather than listed."""
    return f"{providers.get(provider_id).key_field}_api_key_override"


def _literal(needle: str, name: str):
    """A module-level table from the UI surface, as a real Python value."""
    tree = ast.parse(ui_source.unit_containing(needle))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
                getattr(t, "id", None) == name for t in node.targets):
            return ast.literal_eval(node.value)
    raise AssertionError(f"{name} is no longer a module-level table on the UI surface")


class EveryProviderTableAgreesWithTheRegistry(unittest.TestCase):
    """The defect the owner named, made loud. Registering Grok and forgetting one of these is
    the silent half: the paste-a-`.env` flow simply would not recognise its key, with no error
    anywhere. Each test names the table, so the failure says which edit was missed."""

    def expected(self):
        return {_override_field(pid) for pid in providers.ids()}

    def test_the_registry_is_not_empty(self):
        """Without this the whole module passes vacuously. `providers` is EMPTY at its own
        import and populated at `llm_engine`'s, so a dropped import makes every set below the
        empty set and every comparison true."""
        self.assertTrue(providers.ids(), "the provider registry is empty; llm_engine did not "
                                         "register, and every test here would pass on nothing")

    def test_the_env_var_table_covers_exactly_the_registered_providers(self):
        table = _literal("ENV_VAR_FOR_OVERRIDE = {", "ENV_VAR_FOR_OVERRIDE")
        self.assertEqual(self.expected(), set(table),
                         "ENV_VAR_FOR_OVERRIDE and the provider registry disagree. A provider "
                         "missing here has no environment variable, so its key never reaches "
                         "`.env` and is lost on the next launch.")

    def test_the_alias_table_covers_exactly_the_registered_providers(self):
        table = _literal("CREDENTIAL_FIELD_ALIASES = {", "CREDENTIAL_FIELD_ALIASES")
        # `username` is Sleeper's, not a model provider's; it rides this table deliberately.
        self.assertEqual(self.expected(), set(table) - {"username"},
                         "CREDENTIAL_FIELD_ALIASES and the provider registry disagree. A "
                         "provider missing here is unrecognised in a pasted `.env` blob.")

    def test_the_session_defaults_cover_exactly_the_registered_providers(self):
        """`#348` did not record this one. A provider missing here has no session-state slot,
        so the sidebar field that sets its key reads back as absent."""
        src = ui_source.unit_containing('"anthropic_api_key_override": "",')
        found = set(re.findall(r'"(\w+_api_key_override)": ""', src))
        self.assertEqual(self.expected(), found,
                         "the session-state defaults and the provider registry disagree")

    def test_the_bare_token_sniffer_covers_exactly_the_registered_providers(self):
        """`#348` did not record this one either, and it is inside `parse_credentials_blob`."""
        src = ui_source.unit_containing("def parse_credentials_blob(text: str)")
        found = set(re.findall(r'found\["(\w+_api_key_override)"\] = token', src))
        self.assertEqual(self.expected(), found,
                         "the bare-token sniffer and the provider registry disagree. A provider "
                         "missing here cannot be recognised from an unlabelled pasted key.")

    def test_the_missing_keys_panel_names_no_provider_the_registry_does_not(self):
        """The fifth site, and `#348` called it the worst: it calls `is_claude_configured`,
        `is_gemini_configured` and `is_openai_configured` BY NAME instead of the `is_configured`
        callable the `Provider` already carries -- five lines below the same check done
        correctly through `IS_PROVIDER_CONFIGURED`. A registered Grok is invisible to it."""
        src = ui_source.unit_containing("llm_engine.is_claude_configured(")
        named = set(re.findall(r"llm_engine\.is_(\w+)_configured\(", src))
        unknown = named - set(providers.ids())
        self.assertEqual(set(), unknown,
                         f"the missing-keys panel checks {sorted(unknown)}, which the registry "
                         f"does not know about")
        self.assertEqual(
            set(providers.ids()), named,
            "the missing-keys panel and the provider registry disagree. This is the site that "
            "cannot be fixed by adding a row -- it should ask each Provider's own "
            "`is_configured`, the way the loop five lines above it already does.")


class TheSnifferMustTryTheLongestPrefixFirst(unittest.TestCase):
    """THE TRAP ANY COLLAPSE OF `#348` HAS TO SURVIVE, recorded here before anyone attempts it.

    An Anthropic key starts `sk-ant-`; an OpenAI key starts `sk-`. Every Anthropic key is
    therefore ALSO an OpenAI-shaped key, and the sniffer only works because it tests `sk-ant-`
    first. Deriving that loop from the registry would hand the order to whatever
    `providers.ids()` happens to return, and on an unlucky ordering a pasted Anthropic key is
    filed as ChatGPT's -- silently, because both are plausible strings and nothing validates a
    key until it is used.

    So this pins the BEHAVIOUR rather than the source order: whatever the loop is rewritten to
    look like, an `sk-ant-` token must come back as Anthropic's.
    """

    def _parse(self):
        source = ui_source.unit_containing("def parse_credentials_blob(text: str)")
        tree = ast.parse(source)
        fn = next((n for n in tree.body
                   if isinstance(n, ast.FunctionDef) and n.name == "parse_credentials_blob"), None)
        self.assertIsNotNone(fn, "the UI surface no longer defines parse_credentials_blob")
        ns = {"CREDENTIAL_FIELD_ALIASES": _literal("CREDENTIAL_FIELD_ALIASES = {",
                                                   "CREDENTIAL_FIELD_ALIASES")}
        exec(compile(ast.Module(body=[fn], type_ignores=[]), "<ui_source>", "exec"), ns)
        return ns["parse_credentials_blob"]

    def test_an_anthropic_token_is_not_filed_as_chatgpts(self):
        got = self._parse()("sk-ant-api03-EXAMPLEONLY")
        self.assertEqual({"anthropic_api_key_override": "sk-ant-api03-EXAMPLEONLY"}, got,
                         "an `sk-ant-` key was claimed by the `sk-` branch -- every Anthropic "
                         "key is also OpenAI-shaped, so the longest prefix must be tried first")

    def test_a_plain_openai_token_still_lands_with_chatgpt(self):
        got = self._parse()("sk-EXAMPLEONLY")
        self.assertEqual({"openai_api_key_override": "sk-EXAMPLEONLY"}, got)

    def test_a_labelled_key_beats_any_sniffing(self):
        """The labelled path runs first and the sniffer only sees what it left. A blob with
        both must not end up with the bare token overwriting the labelled one."""
        got = self._parse()("ANTHROPIC_API_KEY=sk-ant-LABELLED\nsk-ant-BARE")
        self.assertEqual("sk-ant-LABELLED", got["anthropic_api_key_override"])


if __name__ == "__main__":
    unittest.main()
