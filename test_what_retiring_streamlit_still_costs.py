"""`#458`. The retirement inventory was room-shaped, and every room is served.

`server.UNBUILT_ROOMS` has been EMPTY since `#409`, so the one derived half of the inventory
reports the job finished. `CLAUDE.md`'s prose half names three things, one of which is a
settled decision and one of which is a single CONTROL inside a feature it never mentions.
Measured: **12 first-party modules, 3,760 lines, reachable only by starting Streamlit**, plus
a mock draft written inline in the render path where no module measure can see it.

WHAT THIS MODULE DEFENDS is that the inventory cannot drift from the tree again. `#442`'s
guard is the negative half -- it fails when the prose names a room the server serves -- and
its own docstring states the gap it left: *"the remainder is still prose and still rots."*
The ratchet here is two-way, and both directions matter:

- port a module and the declaration is stale -> fails until the line is removed
- add a Streamlit-only module and it is undeclared -> fails until a reason is written

Two tests here are regression guards on the MEASURE rather than on the tree, because both
bugs produced a plausible number about the wrong set of files and neither crashed.
"""
import ast
import pathlib
import unittest

import retirement
import server
import ui_source

ROOT = pathlib.Path(__file__).resolve().parent
SERVED_FILES = ([ROOT / "server.py", ROOT / "live_source.py"]
                + sorted((ROOT / "ui_explore" / "round7").glob("build_*.py")))


class TheDeclarationMatchesTheTree(unittest.TestCase):
    """THE RATCHET. Both halves fail loudly and say which direction drifted."""

    def test_every_orphaned_module_is_declared_with_a_reason(self):
        undeclared = sorted(retirement.orphaned_modules() - set(retirement.STREAMLIT_ONLY))
        self.assertEqual(undeclared, [], f"{undeclared} are reachable only through app.py and "
                                         f"retirement.STREAMLIT_ONLY does not say why")

    def test_every_declared_module_is_still_orphaned(self):
        """The stale direction, and the one that actually bit `#420` and `#442`."""
        stale = sorted(set(retirement.STREAMLIT_ONLY) - retirement.orphaned_modules())
        self.assertEqual(stale, [], f"retirement.STREAMLIT_ONLY still lists {stale}; the "
                                    f"server or a committed builder reaches them now")

    def test_the_measure_actually_finds_something(self):
        """A ratchet comparing two empty sets passes forever (`#352`)."""
        self.assertGreater(len(retirement.orphaned_modules()), 0)
        self.assertGreater(retirement.cost_in_lines(), 0)

    def test_no_declared_module_is_reachable_from_a_served_page(self):
        """`#442`'s guard turned positive: it asserts the prose names no SERVED ROOM. This
        asserts the declared modules are genuinely unreachable, which is the claim itself."""
        served = retirement.served_closure()
        overlap = sorted(set(retirement.STREAMLIT_ONLY) & served)
        self.assertEqual(overlap, [], f"{overlap} are declared Streamlit-only and the served "
                                      f"closure reaches them")

    def test_a_reason_is_never_blank(self):
        """`#187`: an absence carries its reason, and so does a presence nobody has ported."""
        for name, why in retirement.STREAMLIT_ONLY.items():
            with self.subTest(module=name):
                self.assertTrue(why.strip(), f"{name} is declared with no reason")
                self.assertGreater(len(why.strip()), 40, f"{name}'s reason says nothing usable")


class AFeatureWrittenInlineHasNoModuleToOrphan(unittest.TestCase):
    """The half the module measure is blind to, and the reason it is stated rather than left
    to be rediscovered: ~5,900 of `app.py`'s 7,371 lines are top-level script."""

    def test_the_inline_list_is_not_empty(self):
        self.assertTrue(retirement.INLINE_ONLY)

    def test_every_inline_feature_names_a_key_app_py_really_has(self):
        # `ui_source.text()`, never `app.py.read_text()`: `test_ui_source` forbids a test
        # module reading the hull off disk, because the hull is being EXTRACTED and a scan
        # bound to one filename stops seeing the code the day it moves. One home (`#126`),
        # and it caught this module on its first full suite.
        app = ui_source.text()
        for key in retirement.INLINE_ONLY:
            with self.subTest(key=key):
                self.assertIn(key, app, f"{key} is declared inline-only and app.py has no "
                                        f"such session key -- the feature moved or went")

    def test_and_no_served_surface_mentions_it(self):
        for key in retirement.INLINE_ONLY:
            for path in SERVED_FILES:
                with self.subTest(key=key, file=path.name):
                    self.assertNotIn(key, path.read_text(),
                                     f"{path.name} mentions {key}; it is declared unserved")

    def test_the_mock_draft_is_the_one_that_matters(self):
        """Named explicitly because `CLAUDE.md` lists `change a previous pick` -- a CONTROL
        inside it -- and never the mock draft itself."""
        why = " ".join(retirement.INLINE_ONLY.values()).lower()
        self.assertIn("mock draft", why)
        self.assertIn("change a previous pick", why)
        self.assertNotIn("mock", server.app.routes.__class__.__name__.lower())


class TheMeasureItselfIsDefended(unittest.TestCase):
    """Two bugs, both of which returned a confident number about the wrong files."""

    def test_round5s_own_imports_are_reached_through_the_seeds(self):
        """`front_page` is imported by `ui_explore/round5/build_dashboard.py` and by nothing
        else served. Measuring without round 5 in the seeds called it orphaned while a served
        page uses it.

        THIS TEST USED TO CLAIM a string-scan for `importlib` filenames was what saved it.
        That was wrong and mutation proved it: deleting the scan failed nothing, because every
        module that `importlib`-loads another is itself a seed. The scan is gone; the seeds
        are what this guards."""
        self.assertIn("front_page", retirement.served_closure())
        self.assertNotIn("front_page", retirement.orphaned_modules())

    def test_the_served_seeds_resolve_by_path_not_by_module_name(self):
        """Round 5 and round 7 EACH hold a `build_dashboard.py`. Seeding the walk with module
        names resolved whichever directory came first and silently dropped the other."""
        stems = [p.stem for pat in retirement.SERVED_SEEDS
                 for p in sorted(retirement.ROOT.glob(pat))]
        self.assertGreater(len(stems), len(set(stems)),
                           "no duplicate stem among the seeds, so this guard reads nothing")
        self.assertIn("build_dashboard", [s for s in stems if stems.count(s) > 1])

    def test_round5_is_in_the_source_dirs_because_round7_loads_it(self):
        self.assertIn(retirement.ROOT / "ui_explore" / "round5", retirement.SOURCE_DIRS)

    def test_the_orphan_set_excludes_app_itself(self):
        self.assertNotIn("app", retirement.orphaned_modules())

    def test_every_source_dir_exists(self):
        for d in retirement.SOURCE_DIRS:
            with self.subTest(directory=d.name):
                self.assertTrue(d.is_dir(), f"{d} is declared a source directory and is gone")


class TheDocumentationPointsAtTheCodeInsteadOfRepeatingIt(unittest.TestCase):
    """`#126`. The inventory rotted five times as prose; it has one home now and `CLAUDE.md`
    sends the reader there rather than restating a list that goes stale on the day one lands."""

    def test_claude_md_names_the_one_home(self):
        text = (ROOT / "CLAUDE.md").read_text()
        # THE SENTENCE, NOT THE DOCUMENT. Mutation found this: swapping the pointer in the
        # exclusivity sentence for "ask the register" -- which does NOT compute it -- survived,
        # because a later line also happens to name the file. A document that mentions the home
        # somewhere is not a document that sends you there.
        import re
        m = re.search(r"holds EXCLUSIVELY is(.*?)\n\n", text, re.S)
        self.assertIsNotNone(m, "CLAUDE.md has no exclusivity sentence to check")
        # assertTrue, not assertIn: a failing `assertIn` on a long block prints the whole
        # block, which buries the one sentence the reader needs.
        self.assertTrue("retirement.py" in m.group(1),
                        "CLAUDE.md's exclusivity sentence does not name the inventory's "
                        "one home; it says: " + " ".join(m.group(1).split())[:160])

    def test_claude_md_does_not_spell_the_module_list(self):
        """The whole failure mode: a list written out by hand beside a list that is computed.
        `sleeper_import_report` is the test case -- a DECIDED item nobody should re-propose."""
        text = (ROOT / "CLAUDE.md").read_text()
        spelled = [m for m in retirement.STREAMLIT_ONLY if f"`{m}`" in text]
        self.assertEqual(spelled, [], f"CLAUDE.md spells {spelled} out by hand; "
                                      f"retirement.STREAMLIT_ONLY is the home")

    def test_the_module_is_importable_without_streamlit(self):
        """It describes Streamlit's retirement; needing Streamlit to read it would be a joke
        at the suite's expense (`suite_reach` imports every module in the tree)."""
        tree = ast.parse((ROOT / "retirement.py").read_text())
        names = {a.name.split(".")[0] for n in ast.walk(tree)
                 if isinstance(n, ast.Import) for a in n.names}
        self.assertNotIn("streamlit", names)
        self.assertNotIn("app", names)


if __name__ == "__main__":
    unittest.main()
