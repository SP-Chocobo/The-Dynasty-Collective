"""DOC_INDEX.md is DERIVED. A derived artifact that can go stale is a liability, not an asset.

The index exists so a cold reader can tell live evidence from retracted history without opening
a hundred files. That only works if it matches the tree; a stale index is worse than none,
because it looks authoritative.
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import doc_index


class TheIndexMatchesTheTree(unittest.TestCase):
    def test_doc_index_is_not_stale(self):
        self.assertEqual(doc_index.main(["--check"]), 0,
                         "DOC_INDEX.md is stale -- run `python3 doc_index.py`")


class TheClassifierIsNotVacuous(unittest.TestCase):
    def test_it_finds_the_documents_it_exists_to_find(self):
        """Non-vacuity: if every file landed in one bucket the index would say nothing."""
        buckets = doc_index.index()
        self.assertGreater(len(buckets["WITHDRAWN"]), 0)
        self.assertGreater(len(buckets["SUPERSEDED"]), 0)
        self.assertGreater(len(buckets["UNDECLARED"]), 0)

    def test_it_matches_stems_not_whole_words(self):
        """The defect the first version had: "withdrawn" does not match a file whose own H1 says
        WITHDRAWAL, and "corrected" does not match one that says CORRECTION. Both exist here."""
        buckets = doc_index.index()
        names = {p.name for p in buckets["WITHDRAWN"]} | {p.name for p in buckets["SUPERSEDED"]}
        for expected in ("WITHDRAWAL_18_residual3_detector.md", "CORRECTION_wrong_universe.md"):
            self.assertIn(expected, names,
                          f"{expected} announces its status in its own H1 and must not read as undeclared")

    def test_worktree_checkouts_are_not_counted_as_documents(self):
        """The defect its own staleness guard caught. A git worktree under `.claude/worktrees/`
        is a CHECKOUT of this repository, not documents belonging to it. Walking them counts
        every file two or three times and makes the index depend on where the tool runs from --
        it was built inside a worktree, where they are absent, and went red the first time the
        full suite ran from the main checkout."""
        for path in doc_index.docs():
            self.assertNotIn("worktrees", path.parts,
                             f"{path} is a worktree copy, not a document of this repo")

    def test_the_document_set_is_exactly_what_git_tracks(self):
        """The rule, stated where it can fail. `docs()` asks git rather than walking and
        subtracting a hand-kept skip list -- the list needed a new entry every time a tool
        invented a new cache directory, and the fourth one it missed (pytest's own generated
        `.pytest_cache/README.md`) had been sitting in the UNDECLARED bucket, counted as a
        document of this repository."""
        tracked = subprocess.run(["git", "ls-files", "-z", "*.md"],
                                 capture_output=True, text=True, check=True)
        expected = sorted(Path(name) for name in tracked.stdout.split("\0") if name)
        self.assertEqual(doc_index.docs(), expected)

    def test_an_untracked_markdown_file_is_not_a_document(self):
        """Non-vacuity for the rule above: prove the exclusion by creating the case. Without
        this, `docs()` could return every .md file in the tree and the equality test would still
        pass on a clean checkout that happens to have no untracked ones."""
        intruder = Path(tempfile.mkdtemp(dir=".", prefix=".doc_index_probe_")) / "README.md"
        try:
            intruder.write_text("# not a document of this repository\n", encoding="utf-8")
            self.assertTrue(intruder.exists())
            self.assertNotIn(intruder, doc_index.docs())
        finally:
            shutil.rmtree(intruder.parent, ignore_errors=True)

class TheHeaderIsTheDocumentsOwnProse(unittest.TestCase):
    """Two ways the classifier read something that was not a claim by the document."""

    def test_yaml_frontmatter_is_not_the_documents_opening(self):
        """A skill file's `description:` is one long sentence summarising what the file covers.
        engine-measurement's says it encodes rules "earned by withdrawing published findings in
        #222" -- an accurate description of a LIVE checklist. The classifier read "withdrawing"
        and filed the checklist itself among the retracted claims, while the real opening line,
        "This file is the checklist that would have caught them", sat outside the header budget."""
        skill = Path(".claude/skills/engine-measurement/SKILL.md")
        self.assertTrue(skill.exists(), "the file this guard is about must still be here")
        raw = skill.read_text(encoding="utf-8")
        self.assertIn("withdrawing", raw.split("---")[1],
                      "non-vacuity: the trigger word must still be in the frontmatter")
        self.assertEqual(doc_index.classify(skill), "DECLARED")

    def test_an_unterminated_fence_is_not_frontmatter(self):
        """A document opening with a horizontal rule keeps every line. Dropping the rest of the
        file on a missing closing fence would silently classify it UNDECLARED."""
        text = "---\n# Status: withdrawn\nbody\n"
        self.assertEqual(doc_index.body(text), ["---", "# Status: withdrawn", "body"])

    def test_the_index_does_not_classify_its_own_output(self):
        """A tool classifying its own output is a loop, and this one closed badly: the rendered
        legend ("| WITHDRAWN | 22 | a published claim taken back...") sits inside the first twelve
        lines, so the index read its own vocabulary table as a status banner and listed itself
        among the retracted findings."""
        self.assertIn(doc_index.OUTPUT, doc_index.docs(),
                      "non-vacuity: the file is tracked, so only index() may exclude it")
        self.assertEqual(doc_index.classify(doc_index.OUTPUT), "WITHDRAWN",
                         "non-vacuity: it is exactly the self-match that made the exclusion necessary")
        for bucket in doc_index.index().values():
            self.assertNotIn(doc_index.OUTPUT, bucket)


class TheClassifierIsNotVacuousPart2(unittest.TestCase):
    def test_every_document_lands_in_exactly_one_bucket(self):
        buckets = doc_index.index()
        counted = sum(len(v) for v in buckets.values())
        self.assertEqual(counted, len(doc_index.docs()) - 1,
                         "every tracked document except the index's own output")


class TheREADMENamesTheProgramThatIsActuallyRun(unittest.TestCase):
    """`#388` — `README.md` told a reader to run the wrong program, and one did, for a month.

    `#372` is the cost: `server.py` has been the app in use since 2026-11-09, `README.md`
    mentioned it **zero times**, its only start command was `streamlit run app.py`, and Setup
    sat at line 232 of 1000. `#373` found and recorded that; the README half was never applied.

    THE PROPERTY IS ORDER, NOT PRESENCE. A README that mentions both somewhere is not fixed --
    a reader follows the FIRST instruction they meet. So the assertion is that the real start
    command appears before the older one, which is a thing a future edit can break without
    deleting anything.
    """

    @classmethod
    def setUpClass(cls):
        cls.readme = (Path(__file__).resolve().parent / "README.md").read_text()

    def test_the_current_app_is_named_before_the_older_one(self):
        server_at = self.readme.find("python3 server.py")
        streamlit_at = self.readme.find("streamlit run app.py")
        self.assertNotEqual(-1, server_at,
                            "README never names `python3 server.py`, which is the app in use")
        self.assertNotEqual(-1, streamlit_at,
                            "README no longer mentions the Streamlit interface at all; it still "
                            "holds three rooms the server lacks, so it should be findable")
        self.assertLess(server_at, streamlit_at,
                        "README names `streamlit run app.py` before `python3 server.py`. A "
                        "reader follows the first instruction they meet -- that is #372, which "
                        "cost a month.")

    def test_the_start_block_is_near_the_top(self):
        """Setup at line 232 of 1000 is not a start command, it is a scavenger hunt."""
        line = next((i for i, text in enumerate(self.readme.splitlines(), 1)
                     if "python3 server.py" in text), None)
        self.assertIsNotNone(line)
        self.assertLessEqual(line, 20,
                             f"the start command is at line {line}; a reader who has to scroll "
                             f"for it will run whatever they find first")

    def test_it_agrees_with_CLAUDE_md_about_which_program_is_the_app(self):
        """Two documents, one claim. `#126` applies to prose that steers a person, too."""
        claude = (Path(__file__).resolve().parent / "CLAUDE.md").read_text()
        for doc, name in ((self.readme, "README.md"), (claude, "CLAUDE.md")):
            with self.subTest(doc=name):
                self.assertIn("python3 server.py", doc,
                              f"{name} does not name the program that is actually run")


if __name__ == "__main__":
    unittest.main()


class TheFastTierFigureAgreesWithTheLiveCensus(unittest.TestCase):
    """`#390` — `CLAUDE.md` advertised the fast tier at "~2s" against a measured 214s.

    THE FIGURE WAS A DESCENDANT OF ONE ALREADY RETIRED. `suite_taxonomy.tier_census()` exists,
    by its own docstring, "so prose never has to carry a number that can rot", and it was added
    when the module docstring's "53 fast modules, 845 tests, 1.5 seconds" was found stale. The
    correction that replaced it ("~124 fast, 50 full, ~205s") then rotted too, against a live
    census of 191 and 67 -- in the same docstring, beside the helper built to prevent it.
    `CLAUDE.md` kept a third descendant, and a four-minute gate read as a formality.

    THE COST WAS NOT HYPOTHETICAL. Hand-picking modules instead of running that tier let a
    failure through twice in one session (`#386`, `#390`), and the fast tier contains both of
    the scanners that caught them.

    WHAT IS GUARDED AND WHAT IS NOT. The module count is derivable, so it is checked against
    the census and cannot drift. Wall-clock seconds and a test total are MEASUREMENTS -- they
    cannot be derived and they legitimately move -- so they carry the date and commit they were
    taken at, which is this repo's rule for every measured number, and this test checks that a
    date is present rather than pretending to verify the number.
    """

    CLAUDE_MD = Path(__file__).resolve().parent / "CLAUDE.md"

    def setUp(self):
        self.text = self.CLAUDE_MD.read_text()

    def test_the_stated_module_count_is_the_live_one(self):
        import re
        import suite_taxonomy
        live = suite_taxonomy.tier_census()["fast"]
        stated = re.findall(r"(\d+) modules", self.text)
        self.assertTrue(stated, "CLAUDE.md no longer states a fast-tier module count; if that "
                                "is deliberate, delete this arm rather than leaving it vacuous")
        for value in stated:
            self.assertEqual(live, int(value),
                             f"CLAUDE.md says {value} fast-tier modules and "
                             f"tier_census() reports {live}. The count is derivable -- ask it.")

    def test_the_measured_figures_carry_the_date_they_were_taken(self):
        """A seconds figure cannot be derived, so the only thing that keeps it honest is a date
        a reader can compare against their own work."""
        import re
        block = self.text.split("## Tests", 1)[1].split("##", 1)[0]
        self.assertRegex(block, r"[Mm]easured \d{4}-\d{2}-\d{2}",
                         "the fast-tier cost is stated with no date, which is how '~2s' "
                         "survived for months")
        self.assertRegex(block, r"\d+(\.\d+)?s\b", "no measured cost is stated at all")

    def test_it_says_not_to_hand_pick_modules(self):
        """The instruction is the repair; the numbers are only what makes it credible. Two
        failures in one session came from hand-picking, not from the stale figure."""
        block = self.text.split("## Tests", 1)[1].split("## The rules", 1)[0].lower()
        self.assertIn("do not hand-pick modules", block)
        self.assertIn("no subject", block,
                      "the reason is missing -- a scanner has no subject, so no heuristic "
                      "selects it, which is why this is structural and not carelessness")


class ADocstringThatNamesACallerMustBeRight(unittest.TestCase):
    """`#398` — `sleeper_client.get_draft` said "see draft_room.py, the only current caller",
    and `draft_room.py` does not call it. Nothing does.

    Measured: `get_draft` has ZERO callers in the tree, `draft_room.py` mentions none of the
    three draft endpoints, and the real callers are `app.py`, `render_trace.py` and
    `sleeper_client.sync_league` itself since `#395` -- which made the sentence worse by adding
    them somewhere else. `CLAUDE.md` names this family as nine of the last twelve register
    items: "a document that stopped tracking what it describes".

    THE GUARD IS OVER THE CLASS, NOT THE SENTENCE. One such claim is false today and one is
    true; a guard written for the false one would be the shape `#392` recorded -- "a guard
    listing nine forbidden strings is a guard the tenth is not on". This asks the question of
    every function docstring in the tree and resolves it against the named module's own AST.

    AND IT TOLERATES A RETRACTION, because this repo corrects in full. The replacement
    docstring QUOTES the false sentence verbatim, so a naive scan matches the apology as well
    as the offence -- the trap that has now cost `#351` (twice), `#383`, `#387` (three times),
    `#389` and this item. **A guard over prose must ask whether the claim is ASSERTED.**

    THE WINDOW IS TIGHT ON PURPOSE. `#387` recorded the failure of a loose one: "a citation
    guard then allowed any missing file within 500 characters of a withdrawal marker, so a
    mutation renaming the LIVE citation to a missing file inherited the exemption and
    survived". A withdrawal marker here must sit in the 200 characters immediately before the
    claim, so a new false claim cannot shelter behind an old retraction further up.
    """

    import re as _re
    CLAIM = _re.compile(r"\b([a-z_][a-z0-9_]*\.py)\b[^.]{0,60}?\bcaller\b", _re.I | _re.S)
    #: Words that mark the sentence as WITHDRAWN rather than asserted.
    WITHDRAWN = ("used to", "no caller", "was false", "does not call", "retract",
                 "every clause was false", "not call it either")
    WINDOW = 200

    @classmethod
    def _claims(cls):
        import ast
        root = Path(__file__).resolve().parent
        found = []
        for path in sorted(root.glob("*.py")):
            if path.name.startswith("test_"):
                continue
            try:
                tree = ast.parse(path.read_text())
            except SyntaxError:
                continue
            for node in ast.walk(tree):
                if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                doc = ast.get_docstring(node) or ""
                for m in cls.CLAIM.finditer(doc):
                    before = doc[max(0, m.start() - cls.WINDOW):m.start()].lower()
                    withdrawn = any(w in before for w in cls.WITHDRAWN)
                    found.append((path.name, node.name, m.group(1), withdrawn))
        return found

    def test_the_scan_finds_the_claims_that_are_there(self):
        """Non-vacuity. A regex that matched nothing would pass every assertion below."""
        found = self._claims()
        self.assertTrue(found, "no docstring caller claim was found at all; the scan is broken")
        self.assertTrue(any(w for _f, _n, _m, w in found),
                        "no claim reads as withdrawn, so the retraction arm is untested")

    def test_every_ASSERTED_caller_claim_is_true(self):
        import ast
        root = Path(__file__).resolve().parent
        wrong = []
        for module, func, named, withdrawn in self._claims():
            if withdrawn:
                continue
            target = root / named
            if not target.exists():
                wrong.append(f"{module}.{func} names {named}, which does not exist")
                continue
            calls = {n.func.attr for n in ast.walk(ast.parse(target.read_text()))
                     if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)}
            calls |= {n.func.id for n in ast.walk(ast.parse(target.read_text()))
                      if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
            if func not in calls:
                wrong.append(f"{module}.{func} says {named} calls it; {named} does not")
        self.assertEqual([], wrong,
                         "a docstring points a reader at a module that has nothing to do with "
                         f"the function it documents: {wrong}")

    def test_get_draft_states_that_nothing_calls_it(self):
        """The fact itself, pinned. An uncalled public method on a vendor client is either dead
        or a gap, and either way the reader of that method should learn it there rather than by
        grepping. NOT removed: `sync_league`'s unused `players_db` parameter is kept under the
        same posture -- "It stays in the signature rather than being dropped unilaterally" --
        because deleting a public method is a decision about intent, not a defect repair."""
        import ast
        import inspect
        import sleeper_client
        doc = inspect.getdoc(sleeper_client.SleeperClient.get_draft) or ""
        self.assertIn("NO CALLER", doc.upper())
        root = Path(__file__).resolve().parent
        callers = []
        for path in sorted(root.glob("*.py")):
            if path.name == "sleeper_client.py":
                continue
            try:
                tree = ast.parse(path.read_text())
            except SyntaxError:
                continue
            if any(isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                   and n.func.attr == "get_draft" for n in ast.walk(tree)):
                callers.append(path.name)
        self.assertEqual([], callers,
                         f"get_draft has callers now ({callers}); its docstring says it has "
                         f"none, so one of the two is wrong")
