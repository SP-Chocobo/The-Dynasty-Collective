"""`#407`, closing `#348` — adding a provider takes one `providers.register()` call.

The owner's requirement, verbatim:

    api keys need to be agnostic, not tied to specific models, companies, etc. if i wanted to
    integrate kimi k2 or grok, that should not fight the language used

`providers.py` was already that registry; `app.py` held NINE regions keyed to
claude/gemini/openai anyway. `#348` recorded three of them, `#406` found five and guarded them,
and scanning every spelling of every provider found the rest: a paste-box placeholder, a
"found these keys" label list, and three `{"claude": api_key_for("anthropic"), ...}` dicts.
`#407` derives all of them from the registry.

So these tests changed job. `#406`'s asked whether five hardcoded tables still AGREED with the
registry. There are no hardcoded tables left, and the question now is whether any came back --
which is the only way the owner's requirement breaks again.

Read through `ui_source`, never by opening `app.py`: `#390` is the test that did the latter and
would have gone on passing after the code it policed moved out of that file.
"""
from __future__ import annotations

import ast
import unittest

import llm_engine  # noqa: F401 -- registers the providers; the registry is EMPTY without it
import providers
import ui_source
from test_source_scan import code_text


class EveryProviderDeclaresItsOwnCredentialFacts(unittest.TestCase):
    """`#187` applied to the registry. A field may be blank -- `Provider` defaults them all so
    that adding one cannot break an existing registration -- but a REGISTERED provider leaving
    one blank is an absence with no reason, and it fails silently: a provider with no `env_var`
    simply never reaches `.env`, and its key is lost on the next launch."""

    def test_the_registry_is_not_empty(self):
        """Without this the whole module passes vacuously. `providers` is EMPTY at its own
        import and populated at `llm_engine`'s, so a dropped import makes every loop below run
        zero times and every assertion hold."""
        self.assertTrue(providers.ids(),
                        "the provider registry is empty; llm_engine did not register, and "
                        "every test in this module would pass on nothing")

    def test_each_provider_declares_an_env_var_and_aliases_and_a_prefix(self):
        for pid in providers.ids():
            p = providers.get(pid)
            with self.subTest(provider=pid):
                self.assertTrue(p.env_var, f"{pid} declares no env_var, so a key pasted for it "
                                           f"is never written to .env and is lost on restart")
                self.assertIn(p.env_var, p.credential_aliases,
                              f"{pid}'s own env_var is not among its accepted spellings, so "
                              f"pasting the canonical name would not be recognised")
                self.assertTrue(p.key_prefix, f"{pid} declares no key_prefix, so an unlabelled "
                                              f"key of its cannot be recognised")

    def test_no_two_providers_claim_the_same_spelling(self):
        """An alias claimed twice is a silent mis-filing: whichever provider the loop reaches
        first takes the key, and `providers.ids()` promises no order."""
        seen: dict[str, str] = {}
        for pid in providers.ids():
            for alias in providers.get(pid).credential_aliases:
                self.assertNotIn(alias, seen,
                                 f"{alias!r} is claimed by both {seen.get(alias)} and {pid}")
                seen[alias] = pid


class TheCredentialLayerNamesNoProvider(unittest.TestCase):
    """The collapse, held in place. Every table that used to spell these out now derives from
    `providers.ids()`, so a credential spelling appearing in UI CODE again means a table came
    back -- and a table that came back is a provider registered in one place and missing from
    another, which is exactly the defect the owner described.

    Asked of code with comments and docstrings blanked (`code_text`), because this repo corrects
    in full and its prose names what it removed. Eight guards have been defeated by missing that
    distinction; `#406`'s own note on it is why this one is written this way.
    """

    def spellings(self):
        out = set()
        for pid in providers.ids():
            p = providers.get(pid)
            out |= {p.env_var, p.key_prefix, f"{p.key_field}_api_key_override"}
            out |= set(p.credential_aliases)
        return {s for s in out if s}

    def test_no_ui_code_literal_spells_a_provider_credential(self):
        tree = ast.parse(code_text(ui_source.text()))
        offenders = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                for spelling in self.spellings():
                    if spelling in node.value:
                        offenders.append((spelling, node.value[:60]))
                        break
        self.assertEqual(
            [], offenders,
            f"the UI surface spells provider credentials again: {offenders}. These are facts "
            f"the Provider declares -- env_var, credential_aliases, key_prefix -- and a copy "
            f"here is a table the registry does not reach (`#348`, `#407`).")


class TheSnifferMustTryTheLongestPrefixFirst(unittest.TestCase):
    """THE TRAP THE COLLAPSE HAD TO SURVIVE, and the reason `#406` guarded before `#407` moved.

    An Anthropic key starts `sk-ant-`; an OpenAI key starts `sk-`. Every Anthropic key is
    therefore ALSO OpenAI-shaped, and the hardcoded loop was correct only because it happened to
    test `sk-ant-` first. `providers.ids()` offers no order, so the derived loop sorts by prefix
    length descending -- and this pins the BEHAVIOUR rather than that line, so any future
    rewrite has to keep it.

    Without this, the failure is silent: a pasted Anthropic key is filed as ChatGPT's, both are
    plausible strings, and nothing validates a key until it is used.
    """

    def _parse(self, registry=None):
        source = ui_source.unit_containing("def parse_credentials_blob(text: str)")
        tree = ast.parse(source)
        wanted = ("parse_credentials_blob", "_override_field")
        picked = [n for n in tree.body
                  if isinstance(n, ast.FunctionDef) and n.name in wanted]
        self.assertEqual(len(wanted), len(picked),
                         "the UI surface no longer defines parse_credentials_blob and "
                         "_override_field in one module")
        aliases = {f"{providers.get(pid).key_field}_api_key_override":
                   providers.get(pid).credential_aliases for pid in providers.ids()}
        ns = {"providers": registry or providers, "CREDENTIAL_FIELD_ALIASES": aliases}
        exec(compile(ast.Module(body=picked, type_ignores=[]), "<ui_source>", "exec"), ns)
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
        """The labelled pass runs first and the sniffer only sees what it left."""
        got = self._parse()("ANTHROPIC_API_KEY=sk-ant-LABELLED\nsk-ant-BARE")
        self.assertEqual("sk-ant-LABELLED", got["anthropic_api_key_override"])

    def test_the_order_is_prefix_LENGTH_and_not_a_name_that_happens_to_sort_right(self):
        """The arm that caught this: sorting by FIELD NAME instead of prefix length survived
        the mutation harness, because `anthropic` happens to sort before `openai` and so the
        long prefix was still tried first. Correct today, by luck, and silently wrong the day a
        provider whose name sorts earlier declares a shorter prefix.

        So this exercises the loop against a registry built to punish exactly that: `aaa`
        sorts first and carries the SHORT prefix, `zzz` sorts last and carries the long one. A
        name-ordered loop files the token as `aaa`'s; a length-ordered one gets it right. The
        page's own code is what runs -- only the registry it reads is substituted."""
        class _P:
            def __init__(self, key_field, key_prefix):
                self.key_field, self.key_prefix = key_field, key_prefix
                self.credential_aliases = ()

        table = {"aaa": _P("aaa", "sk-"), "zzz": _P("zzz", "sk-ant-")}

        class _Registry:
            @staticmethod
            def ids():
                return tuple(table)

            @staticmethod
            def get(pid):
                return table[pid]

        got = self._parse(_Registry)("sk-ant-EXAMPLEONLY")
        self.assertEqual(
            {"zzz_api_key_override": "sk-ant-EXAMPLEONLY"}, got,
            "the token went to the SHORT-prefix provider. The loop is ordering by something "
            "other than prefix length, and today's three providers only hide it because their "
            "names happen to sort the right way.")

    def test_every_registered_provider_can_be_recognised_unlabelled(self):
        """The whole point of the collapse: this loop now covers whatever is registered, so a
        fourth provider is recognised without an edit to the parser."""
        parse = self._parse()
        for pid in providers.ids():
            p = providers.get(pid)
            with self.subTest(provider=pid):
                got = parse(p.key_prefix + "EXAMPLEONLY")
                self.assertEqual({f"{p.key_field}_api_key_override":
                                  p.key_prefix + "EXAMPLEONLY"}, got)


if __name__ == "__main__":
    unittest.main()
