"""A STATE document may not call a register item a current failure once the register says green.

`#480`. `HANDOFF.md` carried FOUR present-tense claims that `#377` was the suite's standing
failure, and one of them was a section heading reading *"report it, never call a suite green"*.
`#473` had taken it green three days earlier. Three sessions certified a full green suite in
between, against a file telling each of them that a green suite was impossible.

**THIS IS THE DANGEROUS DIRECTION OF STALE PROSE.** Every other rot this repo records is a
surface claiming something it cannot support, which a reader discovers by looking. This one
trains the reader to DISMISS a real failure as the expected one -- a session that saw a genuine
regression would have read "one failure, and it is `#377`" and moved on.

The paragraph that predicted its own expiry is the argument for this instrument. It said a run
with no failures means "either someone fixed it and owes an entry, **or the baseline was
refreshed** -- which is a legitimate green". The baseline WAS refreshed, by sessions that wrote
the register entry and left the line standing. A document naming the condition under which it
becomes false, and then outliving it, is `#420`'s case for deriving a claim rather than writing
one.

WHAT THIS CHECKS, AND WHY IT IS NARROW. The register's tail WINS (`#292`), so the only thing
this needs to ask is: does a state document describe as currently-failing an item the register
itself declares GREEN or CLOSED in a heading? That is exact in the one direction that matters --
it can only fire when the register has already settled the question -- and it needs no test
execution, no NLP and no judgement about tense.

WHAT IT DELIBERATELY DOES NOT CHECK. Whether a named test actually passes. That would mean
executing tests named in prose, which is slow and circular; and a looser phrase list would
report the register's own history against itself. `prose_names`' docstring states the governing
trade-off: "a checker with a high false-positive rate is worse than none". So the phrase list is
TIGHT and the escape is the same one `prose_names` uses -- a history marker on the SAME LINE,
because a marker anywhere else in a table would excuse every row of it.

THE REGISTER IS NOT A STATE DOCUMENT AND IS EXEMPT BY CONSTRUCTION. It is append-only, and its
entries correctly describe the moment they were written: `#452b`'s "one failure, and it is
`#377`" was true when `#452b` ran, and rewriting it would destroy the record this repo exists to
keep. The exemption is the whole distinction between a LOG and a STATE document, which is also
why `HANDOFF.md`'s own header says the register holds the reasoning and it holds the state.
"""
import pathlib
import re
import subprocess
import unittest

#: Items the register declares settled, read off its own headings rather than listed here.
#:
#: THREE FAULTS WERE FOUND HERE BY MUTATION, AND THE FIRST TWO SHIPPED GREEN TESTS.
#:
#: 1. A single non-greedy capture took ONE number per heading and it was the wrong one.
#:    `## #473 -- `#377` IS GREEN` means entry 473 took item 377 green; the regex read 473, so
#:    `#377` -- the one item this module exists for -- was never in the settled set and all
#:    three arms SURVIVED. `#405 #382 CLOSED` and `#407 #348 CLOSED` are the same shape.
#:
#: 2. `FIXED` matched `## `#377` -- A STANDING SUITE FAILURE, DIAGNOSED AND DELIBERATELY NOT
#:    FIXED`, a heading declaring the exact OPPOSITE. That alone kept `#377` settled after the
#:    real green heading was removed, which made the derivation probe report a hardcoded gate.
#:    A keyword is not a claim: the negation has to be excluded.
#:
#: 3. The escape was a history-marker word list borrowed from `prose_names`, and it swallowed
#:    exactly the rot. `Until then `#377` keeps failing` is as stale as prose gets and carries
#:    "until"; the stale table row carried "corrected". That idiom works for a NAME, which is
#:    either dead or not. A STATE is described in the same words whether the description is
#:    current or historical, so the word list cannot separate them. See ESCAPE below.
NEGATED = re.compile(r"\bNOT\s+(?:GREEN|CLOSED|FIXED|DONE|REPAIRED)\b")
SETTLED_HEADING = re.compile(
    r"^##\s+.*?\b(?:IS GREEN|CLOSED|IS CLOSED|FIXED|DONE|REPAIRED)\b.*$", re.MULTILINE)
ITEM_IN_HEADING = re.compile(r"#(\d{1,3})[a-z]?\b")

#: Tight on purpose -- each of these asserts a CURRENT failing state rather than describing one.
CURRENT_FAILURE_PHRASES = (
    "standing failure",
    "keeps failing",
    "fails on every run",
    "one failure, and it is",
    "is the standing",
)

#: THE ESCAPE: a line may say any of the above about a settled item **if it cites the entry that
#: settled it**. Not a word list -- a citation. Three properties earn it:
#:
#:   * it cannot be satisfied by accident, the way "until" and "corrected" were;
#:   * it is derived from the register rather than declared here, so it tracks the record;
#:   * it makes the prose better. A correction that names what settled the item sends its reader
#:     somewhere; one that merely sounds past-tense sends them nowhere. `#292` says the
#:     register's tail wins, and this is that rule with a footnote attached.
#:
#: So `#377` may be called the standing failure on a line that also cites `#473`, and nowhere
#: else in a state document.


#: NOT state documents. The register is a LOG (see the module docstring). The rest are declared
#: HISTORICAL by `CLAUDE.md` itself -- freeze records, repair logs, the derived index -- and a
#: historical document describing the state it was written in is doing its job.
EXEMPT_EXACT = {
    "POST_AUDIT_PLAN.md",   # the append-only register; its tail is the authority here
    "DOC_INDEX.md",         # derived, not curated (CLAUDE.md says not to trust its labels)
    "ROADMAP.md",
    "OWNER_DECISIONS_PENDING.md",
}
EXEMPT_PREFIXES = ("evidence/", "REPAIR_", "FREEZE", "ui_explore/")


def _state_documents() -> list[pathlib.Path]:
    """Every tracked markdown file that is a STATE document. Derived from git, because a
    hand-list is the thing this module exists to catch (`#126`, `#445`)."""
    out = subprocess.run(["git", "ls-files", "*.md"], capture_output=True, text=True, check=True)
    paths = []
    for line in out.stdout.splitlines():
        name = line.strip()
        if not name or name in EXEMPT_EXACT:
            continue
        if any(name.startswith(prefix) or pathlib.Path(name).name.startswith(prefix)
               for prefix in EXEMPT_PREFIXES):
            continue
        paths.append(pathlib.Path(name))
    return paths


def _settled_by() -> dict[int, set[int]]:
    """{item: the other item numbers in the heading that settles it}. Over-inclusive by design:
    an entry heading that closes something is itself a finished item, so both numbers in
    `#473 -- #377 IS GREEN` are treated as settled and each may cite the other."""
    text = pathlib.Path("POST_AUDIT_PLAN.md").read_text(encoding="utf-8")
    out: dict[int, set[int]] = {}
    for heading in SETTLED_HEADING.finditer(text):
        line = heading.group(0)
        if NEGATED.search(line):
            continue
        numbers = {int(n) for n in ITEM_IN_HEADING.findall(line)}
        for number in numbers:
            out.setdefault(number, set()).update(numbers - {number})
    return out


class NoStateDocumentContradictsAGreenRegisterTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.settled = _settled_by()
        cls.green = set(cls.settled)
        cls.documents = _state_documents()

    def test_there_is_something_to_check(self):
        """NON-EMPTY IS NOT ENOUGH, which is how the first version of this module passed every
        test while catching nothing. `_green_items` returned twelve numbers and not one of them
        was `#377`. A vacuity check that only asks whether a set has members cannot tell a right
        set from a wrong one, so this names items the register visibly settles -- `#377` at
        `#473`, `#382` at `#405`, `#348` at `#407`, each of them the SECOND number in its
        heading, which is exactly the case the first regex dropped."""
        self.assertTrue(self.green, "no register heading declares an item green or closed; the "
                                    "heading pattern has drifted and this gate is vacuous")
        for number, closer in ((377, "#473"), (382, "#405"), (348, "#407")):
            self.assertIn(number, self.green,
                          f"the register declares #{number} settled at {closer} and this gate "
                          f"cannot see it")
        self.assertTrue(self.documents, "no state documents found; git ls-files or the "
                                        "exemptions have drifted")
        self.assertIn("HANDOFF.md", [str(p) for p in self.documents],
                      "HANDOFF is THE state document -- if it is exempt, this gate is pointless")

    def test_the_documents_a_reader_actually_opens_are_in_the_corpus(self):
        """A RATIO WAS TRIED HERE FIRST AND REJECTED ON `#56` GROUNDS.

        The first version asserted the corpus held more than 30% of the tree's markdown and
        failed at 22 of 291 -- correctly, because 266 of those live under `evidence/` and
        `ui_explore/` and are design records, not state. The 30% was a magnitude nobody had
        argued for, which is the thing `#56` forbids: a bound is not a threshold. What the test
        actually wanted to say is that the exemptions are PRINCIPLED, and that is checkable by
        naming the four files a reader opens to find out what is true right now.
        """
        covered = {str(path) for path in self.documents}
        for name in ("CLAUDE.md", "HANDOFF.md", "STATE_OF_AFFAIRS.md", "README.md"):
            self.assertIn(name, covered, f"{name} tells a reader what is true NOW and must be "
                                         f"in the corpus")
        self.assertNotIn("POST_AUDIT_PLAN.md", covered,
                         "the register is a LOG; its entries correctly describe the moment "
                         "they were written and must never be rewritten to match the present")

    def test_no_exemption_names_a_file_that_no_longer_exists(self):
        # A stale exemption widens nothing today and is a signal that the list stopped tracking
        # the tree -- the same rot in the instrument that the instrument exists to catch.
        for name in EXEMPT_EXACT:
            self.assertTrue(pathlib.Path(name).exists(),
                            f"{name} is exempted and does not exist")

    def test_no_state_document_calls_a_settled_item_a_current_failure(self):
        offences = []
        for path in self.documents:
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                low = line.lower()
                if not any(phrase in low for phrase in CURRENT_FAILURE_PHRASES):
                    continue
                cited = {int(m) for m in re.findall(r"#(\d{1,3})\b", line)}
                for item in sorted(cited & self.green):
                    if cited & self.settled[item]:
                        continue          # it cites what settled the item -- see ESCAPE above
                    offences.append(
                        f"{path}:{number} calls #{item} a current failure without citing "
                        f"{sorted(self.settled[item]) or 'the entry that settled it'}: "
                        f"{line.strip()[:110]}")
        self.assertEqual(offences, [], "\n".join(["", *offences]))


if __name__ == "__main__":
    unittest.main()
