"""The committed front pages must be what their builders produce RIGHT NOW.

WHY THIS FILE EXISTS. `ui_explore/round3/` carries three generated pages -- `front.html`,
`front_empty.html` and `front_quiet.html` -- committed to the tree as artifacts a reader opens. Thirty-four tests
already cover them, and every one of those tests calls `build()` IN MEMORY and compares the
string it returns. Not one reads the file on disk. So the builders were tested and the artifacts
were not, and the two drifted apart without a single failure.

HOW FAR APART. Measured when this guard was written: 27 of the 29 colour tokens on the committed
`front.html` were the pre-`#312` palette. `#312` adopted the prototype's token values into
`design_system.TOKENS` -- the one home the page derives its colours from, by calling
`root_css_block()` -- and nothing rebuilt the page. Its headline was "one palette, 27 names 0
disagreeing", and a committed page painted entirely in the abandoned one sat in the tree while
4,373 tests passed. Every colour on the certified front page was wrong and the suite was green.

WHY THE OTHER GUARDS DO NOT COVER IT. The render gate (`ui_explore/round2/fableA/_shoot.py`)
hashes round 2's built pages and has no knowledge of `round3` -- checked, not assumed. So these
two files were held by nothing: not the suite, not the gate.

THIS IS `#328`'S DEFECT IN A SECOND PLACE. That item found 28 stale committed mockup pages and
shipped `test_mockups_palette.py` beside the emitter so the next drift would fail loudly. The
same shape existed here and nobody grepped for the other generator. A guard written for one
emitter is not a guard on the practice.

WHERE IT LIVES, AND WHY NOT BESIDE ITS SUBJECT. The other two front-page test files sit in
`ui_explore/round3/`, and `#308` found that directory had been INVISIBLE to the certification
suite for its whole life -- 34 tests that passed when run by hand and were never once reached by
`unittest discover`, because neither `ui_explore/` nor `ui_explore/round3/` had an `__init__.py`.
Both exist now and `#308` closed that. But a guard whose entire purpose is to catch an unguarded
artifact should not sit in the directory that was recently unreachable, so this one is top level,
where the suite has always reached and where `#328` put the equivalent.
"""
import json
import pathlib
import re
import sys
import unittest
from datetime import datetime, timedelta

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

#: (name, builder module, fixture path, committed page) -- every generated page in `round3`.
#: A TABLE RATHER THAN TWO TEST METHODS, so a third page added later is one row and arrives with
#: its guard, which is the half `#328` got right and the half missing here.
PAGES = [
    ("front", "ui_explore.round3.build_front",
     "ui_explore/front_fixture.json", "ui_explore/round3/front.html"),
    ("empty", "ui_explore.round3.build_empty",
     "ui_explore/empty_fixture.json", "ui_explore/round3/front_empty.html"),
    # THE QUIET STATE, which had no committed page until `checks_run` gave it something true to
    # say. The brief calls this the most frequent state and the feature; it is also the state
    # whose ENTIRE content is the checks line, so a page that goes stale here goes stale in the
    # one place a reader has nothing else to read. Same builder as `front`, a different seat and
    # a clock: seat 11 of the replayed league has 0 holes and 0 thin, and week 15 puts every one
    # of its byes behind us.
    #
    # IT IS NO LONGER SILENT, AND THAT IS THE FEATURE (`#459`). This line called seat 11
    # "measurably quiet"; four of its ten submitted starters carry a real `Questionable` from
    # the capture, so the starters check now raises the `watch` rung -- the LOWEST on the
    # ladder, an eye rather than a problem. A page that still read "Nothing open this week"
    # over four flagged starters would be the quiet state lying, which is the one thing this
    # row exists to catch.
    ("quiet", "ui_explore.round3.build_front",
     "ui_explore/seats/seat11.json", "ui_explore/round3/front_quiet.html"),
]


def _rebuild(module_name, fixture):
    """The builder's own `build()` against the fixture at its own default path.

    `build()`, not `main()`: `main()` WRITES, and a guard that invokes the repair cannot report
    that the repair was needed -- it would make the tree clean and pass, every time, which is the
    failure mode of a check that fixes what it measures. Both builders resolve their fixture
    relative to the CURRENT DIRECTORY (`FIX = pathlib.Path("ui_explore/...")`), so the path is
    passed explicitly here rather than relying on the suite's cwd.
    """
    import importlib
    mod = importlib.import_module(module_name)
    return mod.build(json.loads((ROOT / fixture).read_text()))


class TheCommittedPagesAreWhatTheirBuildersProduceTests(unittest.TestCase):
    def test_every_generated_page_in_round3_matches_its_builder_byte_for_byte(self):
        """The whole point. A page committed in a palette the system of record abandoned is a
        page that lies to whoever opens it, and it is invisible to a test that rebuilds."""
        for name, module, fixture, page in PAGES:
            with self.subTest(page=name):
                committed = (ROOT / page).read_text()
                self.assertEqual(
                    _rebuild(module, fixture), committed,
                    f"{page} is NOT what its builder produces. Rebuild it:\n"
                    f"    python3 -m {module.replace('.', '/')}.py\n"
                    f"  or from the repo root:  python3 {module.replace('.', '/')}.py\n"
                    f"This is how 27 of 29 colour tokens went stale after `#312`.")

    def test_the_palette_on_every_page_is_the_system_of_records_OWN_values(self):
        """The specific drift that happened, asserted against its cause rather than its symptom.

        The test above would also fail on a stale page whose builder changed for some unrelated
        reason, and the message would not say which. This one names the quantity: every colour
        token on a committed page has to be the hex `design_system.TOKENS` spells today. It fires
        on exactly the `#312` defect and says so, and it keeps firing if someone ever rebuilds the
        page from a COPY of the palette instead of from `root_css_block()`.
        """
        import re
        import design_system as ds
        expected = {k: v.lower() for k, v in ds.TOKENS.items()}
        for name, _module, _fixture, page in PAGES:
            with self.subTest(page=name):
                text = (ROOT / page).read_text()
                found = {k: v.lower() for k, v in
                         re.findall(r"--([a-z0-9-]+):\s*(#[0-9a-fA-F]{3,8})", text)}
                shared = sorted(set(found) & set(expected))
                self.assertTrue(shared, f"{page} declares no token design_system also names")
                stale = {k: (found[k], expected[k]) for k in shared if found[k] != expected[k]}
                self.assertEqual(
                    {}, stale,
                    f"{page} carries {len(stale)} of {len(shared)} shared colour tokens at a hex "
                    f"design_system no longer spells: {stale}")


#: Phrases that assert a RANK AMONG PEERS. Nothing in this tree computes one: `depth_label` is a
#: ratio band against the league mean, and `grep -rn "def .*rank"` finds no per-position ranking.
#: "worst week" is deliberately NOT here -- `bye_collision` really does compute which week costs
#: most, so that superlative is earned. These are the ones that are not.
FORBIDDEN_RANK_PROSE = (
    "bottom of this league", "bottom of the league", "last in the league",
    "lowest in the league", "worst in the league", "best in the league",
    "top of the league", "ranked ", "rank of ",
)


class ThePagesDoNotAssertARankTheEngineNeverComputesTests(unittest.TestCase):
    """`#336b`. The guard this defect class did not have.

    `build_front.py` shipped "bottom of this league at the position" for months, inside a page
    held by a byte-identity guard, under 4,393 passing tests. Every one of those tests checks a
    NUMBER. This was PROSE, and nothing in the repo read a sentence and asked whether a function
    returns what it asserts.

    The defect class: PROSE THAT OUTRUNS ITS FUNCTION -- a rank from a band, a cause from a cost,
    a deadline from a season total. Every surface here stamps its FIGURES with a basis. This is
    the first thing that reads a SENTENCE.
    """

    def test_no_built_page_claims_a_rank_among_peers(self):
        for name, _module, _fixture, page in PAGES:
            text = (ROOT / page).read_text().lower()
            for phrase in FORBIDDEN_RANK_PROSE:
                with self.subTest(page=name, phrase=phrase):
                    self.assertNotIn(
                        phrase, text,
                        f"{page} asserts a rank. `depth_label` is a ratio band against the "
                        f"league MEAN and nothing in this tree ranks teams within a position. "
                        f"Say the label the engine returns, or say nothing.")

    def test_the_builder_itself_does_not_spell_a_rank_outside_a_comment(self):
        """The page is generated, so a rank could return the moment the emitter regains one.
        Checked against code lines only -- the comments explaining `#336b` quote the old phrase
        on purpose and must stay quotable."""
        for module in ("ui_explore/round3/build_front.py", "front_claims.py"):
            src = (ROOT / module).read_text()
            code = [ln for ln in src.splitlines()
                    if not ln.lstrip().startswith("#") and not ln.lstrip().startswith('"')]
            body = "\n".join(code).lower()
            for phrase in FORBIDDEN_RANK_PROSE:
                with self.subTest(module=module, phrase=phrase):
                    self.assertNotIn(phrase, body, f"{module} emits a rank in code")


class TheChecksSentenceIsDerivedNotHardcodedTests(unittest.TestCase):
    """`#338` on the one sentence whose job is to be auditable.

    The empty band used to render a HARDCODED list -- "No unfillable slot, no concentrated bye
    week, no position thin against the league" -- unconditionally. Three checks named by the
    renderer, regardless of whether any of them ran. A check that was never measured was
    reported as examined, which is `#187` inverted: not an absence drawn as a zero, an absence
    drawn as a clean bill of health.
    """

    RETIRED = "No unfillable slot, no concentrated bye week, no position thin against the league"

    def test_no_page_carries_the_hardcoded_checks_sentence(self):
        for name, _m, _f, page in PAGES:
            with self.subTest(page=name):
                self.assertNotIn(self.RETIRED, (ROOT / page).read_text())

    def test_the_quiet_page_names_exactly_the_checks_the_engine_ran(self):
        """The count and the names both come from `front_claims.CHECKS`, so this fails if the
        page ever states a number the engine did not produce -- the `VOICE.md` five / designers'
        four / engine's nothing disagreement that `#338` recorded."""
        import front_claims as fc
        text = (ROOT / "ui_explore/round3/front_quiet.html").read_text()
        fx = json.loads((ROOT / "ui_explore/seats/seat11.json").read_text())
        summary = fc.checks_summary(fc.compose(fx)["checks"])
        # `#459`: EVERY CHECK RAN AND ONE OF THEM FOUND SOMETHING. This asserted
        # `all_clean` and the literal "3 checks, all clean" until seat 11's four real
        # `Questionable` starters reached the band on its lowest rung. The CLAIM this test
        # makes is unchanged -- the page names the checks the engine ran and no others -- so
        # both halves derive now, and the page may say "all clean" only when it is.
        self.assertEqual(len(fc.CHECKS), summary["ran"], "a check never ran on this seat")
        self.assertEqual([], summary["absent"])
        self.assertEqual("all clean" in text, summary["all_clean"],
                         "the page's all-clear and the engine's disagree")
        for check_name in summary["clean"]:
            self.assertIn(check_name, text)
        for check_name in summary["fired"]:
            self.assertIn(check_name, text, "a check that FOUND something went unnamed")

    def test_the_quiet_page_does_not_flatter(self):
        """`VOICE.md` rule 3. A clean week is a fact, not a compliment, and `#338`'s own argument
        is that "all systems green" invites inventing systems to be green about."""
        text = (ROOT / "ui_explore/round3/front_quiet.html").read_text().lower()
        for flattery in ("all systems", "you're good", "youre good", "crushing it",
                         "looking great", "well done", "congratulations", "nothing needs you"):
            self.assertNotIn(flattery, text)

    def test_the_quiet_page_stamps_its_clock_as_constructed_not_measured(self):
        """The one chosen value on an otherwise measured page. Week 15 is a clock reading, and a
        replayed draft has no point in a season -- so it must not inherit the measured stamp of
        the roster around it."""
        fx = json.loads((ROOT / "ui_explore/seats/seat11.json").read_text())
        basis = (fx.get("_provenance") or {}).get("basis") or {}
        self.assertIn("CONSTRUCTED", basis.get("current_week", ""),
                      "a chosen clock must not be stamped measured")
        self.assertEqual(15, fx["current_week"])


class ARetiredRoundKeepsItsRecordAndNothingElse(unittest.TestCase):
    """`#404`. Round 6 was an exploration, and `#345` discharged it by lifting its surviving
    rulings into round 7. Its three builders stayed on disk anyway, and because each read
    `quiet_fixture.json` they counted as production readers -- so a round nobody ran was what
    held up `#382`'s `#126` collapse. Dead code is not inert when something counts it.

    Measured before anything was deleted: of the four modules under `ui_explore/round6/`, NONE
    was imported, NONE was named in a path string, and NO file outside the directory mentioned
    `round6` in code at all -- comments and docstrings blanked through `code_text`, so a mention
    in prose did not count as a reference (`#399`'s distinction, applied before acting on it).

    What stays is the record: `BRIEF.md` and three `NOTES.md`, carrying the question each page
    asked and the measurements it took. What may not come back is code. A retired round with a
    builder in it is not retired, and the next reader has no way to tell a live round from a
    dead one by looking at it.
    """

    RETIRED = ("round6",)

    #: What a retirement is allowed to leave behind. Not a file list -- a file list goes stale
    #: the moment a note is split in two, and the question here is about KIND, not inventory.
    RECORD_SUFFIXES = {".md"}

    def _round(self, name):
        return ROOT / "ui_explore" / name

    def test_a_retired_round_holds_no_builder_and_no_built_page(self):
        for name in self.RETIRED:
            root = self._round(name)
            self.assertTrue(root.is_dir(),
                            f"ui_explore/{name} is gone entirely. A retirement keeps the "
                            f"record; if the whole round was deleted, that was a different "
                            f"decision and this guard should go with it.")
            live = sorted(str(p.relative_to(root)) for p in root.rglob("*")
                          if p.is_file() and p.suffix not in self.RECORD_SUFFIXES)
            self.assertEqual(
                [], live,
                f"ui_explore/{name} is retired but holds {live}. Its builders were deleted at "
                f"`#404` because, while nothing ran them, they still COUNTED as readers of "
                f"quiet_fixture.json and blocked `#382`. Code here starts that over.")

    def test_the_record_the_round_was_kept_for_is_still_there(self):
        """The other half, and the one a cleanup gets wrong: delete the machinery, then let the
        notes follow it, and the retirement has quietly become a deletion. Round 6 answered
        three questions and measured the answers; that is the part worth keeping, and it is the
        only reason the directory still exists."""
        root = self._round("round6")
        notes = sorted(str(p.relative_to(root)) for p in root.rglob("*.md"))
        self.assertEqual(
            ["BRIEF.md", "dispatch/NOTES.md", "ledger/NOTES.md", "standing/NOTES.md"], notes,
            "round 6 is kept for its record and nothing else. If a note is genuinely being "
            "removed, say so in the register first -- `#345` and `#404` both turned on these "
            "files being the surviving account of what the round found.")

#: (fixture, committed page) for every page built from a fixture that can carry source ages.
#: A SECOND TABLE RATHER THAN A COLUMN ON `PAGES`, because `PAGES` is specifically "every
#: generated page in round3" keyed by its builder MODULE, and these span two rounds and include
#: pages whose builder takes arguments `PAGES`' helper does not pass.
DATED_PAGES = [
    ("ui_explore/front_fixture.json", "ui_explore/round3/front.html"),
    ("ui_explore/empty_fixture.json", "ui_explore/round3/front_empty.html"),
    ("ui_explore/seats/seat11.json", "ui_explore/round3/front_quiet.html"),
    ("ui_explore/round7/landing_fixture.json", "ui_explore/round7/landing.html"),
    ("ui_explore/round7/landing_fixture.json", "ui_explore/round7/landing_unsynced.html"),
]

#: The words `recency_grade` can return. A page showing one is making a claim about NOW.
GRADE_WORDS = ("Fresh", "Recent", "Aging", "Stale")

_AGE_TOKEN = re.compile(r">\s*\d+d\b|\b\d+d\s*<")


def _implied_capture_dates(obj):
    """Every date an `as_of` + `days` pair implies "today" was, found anywhere in a fixture.

    This is the instrument `#414` was diagnosed with and it is the gate's whole arithmetic: an
    age is `today - as_of`, so `as_of + days` recovers the day it was taken. A recapture makes
    the stated `captured_on` agree with it by construction; a hand-written one that is wrong
    disagrees, which is what makes the stated date falsifiable rather than decorative.
    """
    found = set()
    if isinstance(obj, dict):
        as_of, days = obj.get("as_of"), obj.get("days")
        if as_of and isinstance(days, (int, float)):
            try:
                taken = datetime.fromisoformat(str(as_of)).date() + timedelta(days=int(days))
                found.add(taken.isoformat())
            except ValueError:
                pass
        for value in obj.values():
            found |= _implied_capture_dates(value)
    elif isinstance(obj, list):
        for value in obj:
            found |= _implied_capture_dates(value)
    return found


class AFrozenPageThatStatesAnAgeSaysWhenItMeasuredTests(unittest.TestCase):
    """`#414`. A built file has no clock, so an AGE it prints is a claim about a day that has
    passed -- and `ui_explore/round3/front_empty.html` went on claiming "71d" and "Aging" for 39
    days while the same unchanged source files read 110d and "Stale".

    NOTHING COULD SEE IT. `test_every_generated_page_in_round3_matches_its_builder_byte_for_byte`
    above rebuilds each page FROM its fixture, so a stale fixture and a stale page agree with each
    other and the comparison is green. Two artifacts rotting together is exactly what a
    consistency test cannot detect. This is the guard that can.

    NO THRESHOLD AND NO BOUND. It does not ask whether a page is "too old" -- that would need a
    hand-picked number sizing a repair to a sample (`#56`). It asks only whether a page that
    states an age also states WHEN, which is derivable and never needs revisiting.
    """

    def _read(self, fixture, page):
        return (json.loads((ROOT / fixture).read_text()), (ROOT / page).read_text())

    def test_a_page_showing_an_age_or_a_grade_also_shows_its_capture_date(self):
        checked = 0
        for fixture, page in DATED_PAGES:
            fx, text = self._read(fixture, page)
            shows_age = bool(_AGE_TOKEN.search(text))
            shows_grade = any(f">{word}<" in text or f"<b>{word}</b>" in text
                              for word in GRADE_WORDS)
            if not (shows_age or shows_grade):
                continue   # states no claim about now; nothing for a date to qualify
            checked += 1
            with self.subTest(page=page):
                captured = fx.get("captured_on")
                self.assertTrue(
                    captured,
                    f"{page} prints an age or a freshness grade and its fixture records no "
                    "`captured_on`, so the page asserts a difference against a clock it does "
                    "not have")
                self.assertIn(captured, text,
                              f"{page}'s fixture was captured {captured} and the page never "
                              "says so, so a reader cannot tell what the ages are relative to")
        self.assertGreater(checked, 0,
                           "no committed page states an age, so this guard examined nothing -- "
                           "if that is genuinely true now, it should be deleted rather than left "
                           "passing vacuously")

    def test_a_stated_capture_date_agrees_with_the_ages_it_dates(self):
        """The stated date is CHECKED, not trusted. `as_of + days` recovers the day each age was
        taken; every dated row must agree with each other and with `captured_on`."""
        checked = 0
        for fixture, page in DATED_PAGES:
            fx, _text = self._read(fixture, page)
            captured = fx.get("captured_on")
            implied = _implied_capture_dates(fx)
            if not captured or not implied:
                continue
            checked += 1
            with self.subTest(fixture=fixture):
                self.assertEqual(
                    {captured}, implied,
                    f"{fixture} says it was captured {captured} but its own as_of+days pairs "
                    f"imply {sorted(implied)}. Either the date was written by hand and is wrong, "
                    "or a row was edited without recapturing.")
        self.assertGreater(checked, 0, "no fixture carries both a capture date and a dated row")


if __name__ == "__main__":
    unittest.main()
