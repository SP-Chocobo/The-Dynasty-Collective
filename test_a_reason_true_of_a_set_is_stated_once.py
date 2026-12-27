"""`#453`. A reason stated twice asserts, falsely, that two measurements failed independently.

MEASURED 2026-12-26 across all committed pages, before the repair:

    .absent     56 occurrences    23 distinct reasons    13 within-page repeats on 8 pages
    .currency    7 occurrences     1 distinct reason

The worst were not the most numerous but the longest: `matchup.html` stated the same
192-character unpriced sentence in four 9px value cells, and `dashboard.html` the same
327-character currency caveat in four places.

THIS FILE ALSO PINS THE CORRECTION OF A FIGURE I PUBLISHED MYSELF. An earlier pass reported
"63 absences carrying only 41 distinct reasons". Both halves were wrong -- 63 conflated
`.absent` with `.currency`, which are different kinds of fact, and 41 was the sum of each
page's distinct count rather than the number of distinct reasons, which is 24 across both
classes. `#450`/`#451b` is the same shape: the defect real, the magnitude not.
"""
import pathlib
import re
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "ui_explore" / "round5"))

import shared_reasons as sr  # noqa: E402

PAGES = ROOT / "ui_explore" / "round7"

#: DERIVED FROM THE DIRECTORY, never hand-listed (`#445`: three rendering gates hand-listed
#: eight, fourteen and five pages, so twelve pages were measured by nothing).
def committed_pages():
    return sorted(PAGES.glob("*.html"))


TITLED = re.compile(r'<span class="(absent|currency)" tabindex="0" title="([^"]*)"')
LIFTED = re.compile(r'<span class="(absent|currency) lift"[^>]*>')
NOTE = re.compile(r'<p class="rnote">(.*?)</p>', re.S)


# ---------------------------------------------------------------------------------------------
# the producer


class WhichReasonsAreTrueOfASet(unittest.TestCase):

    def test_a_reason_used_twice_is_lifted_and_one_used_once_is_not(self):
        p = sr.plan(["A", "A", "B"])
        self.assertEqual([(n.reason, n.cells) for n in p.notes], [("A", 2)])
        self.assertIsNotNone(p.mark_for("A"))
        self.assertIsNone(p.mark_for("B"), "a reason true of ONE cell is not a set")

    def test_the_threshold_is_REPETITION_and_not_a_character_count(self):
        """`#56`: a bound is not a threshold, and never invent a magnitude. The obvious design
        is "lift anything over N characters" and N is a number nobody has argued for."""
        self.assertEqual(sr.plan(["xx", "xx"]).notes[0].cells, 2, "37 chars lifts the same as 327")
        self.assertEqual(sr.plan(["y" * 400]).notes, (), "length alone never lifts")
        src = (ROOT / "shared_reasons.py").read_text()
        self.assertNotRegex(src, r"len\(\s*reason\s*\)\s*[<>]",
                            "a character threshold appeared in the producer")

    def test_marker_order_follows_FIRST_APPEARANCE_not_count(self):
        """A reader meets the markers top to bottom. Ordering by count would also make every
        marker move when one cell changes, which is the churn that makes a diff unreadable."""
        p = sr.plan(["rare", "common", "common", "common", "rare", "solo"])
        self.assertEqual([(n.marker, n.reason) for n in p.notes],
                         [("a", "rare"), ("b", "common")])

    def test_lifted_counts_CELLS_and_not_notes(self):
        p = sr.plan(["A", "A", "A", "B", "B", "C"])
        self.assertEqual(len(p.notes), 2)
        self.assertEqual(p.lifted, 5, "`lifted` is what the page stops restating")


class AMarkerIsNeededExactlyWhenTheRegionIsAmbiguous(unittest.TestCase):
    """`#438`: one rendering must not stand for two facts. But that defect needs TWO kinds
    present to exist, so a marker on a region where every absence means the same thing is
    decoration, and the owner's standing rule is clean dissemination over everything that fits.
    """

    def test_one_reason_covering_EVERY_cell_takes_no_marker(self):
        p = sr.plan(["CUR"] * 4)                       # the dashboard's currency case
        self.assertEqual(p.notes[0].marker, "", "nothing in this region to confuse it with")
        self.assertEqual(p.mark_for("CUR"), "", "lifted -- and NOT None")

    def test_a_cell_keeping_its_own_reason_forces_one(self):
        p = sr.plan(["UNPRICED"] * 4 + ["NOTEAM"])     # the matchup side-column case
        self.assertEqual(p.notes[0].marker, "a")
        self.assertIsNone(p.mark_for("NOTEAM"))

    def test_two_notes_force_one_even_with_nothing_else(self):
        p = sr.plan(["UNPRICED"] * 3 + ["DEPTH"] * 2)  # the roster case
        self.assertEqual([n.marker for n in p.notes], ["a", "b"])

    def test_DISTANCE_forces_a_marker_that_ambiguity_alone_would_not(self):
        """FOUND BY MUTATION: dropping `adjacent` from the rule survived everything else.

        Ambiguity is a property of the reasons and this module computes it. DISTANCE is a
        property of the layout and only the page knows it. The matchup room is the case:
        one reason, every cell sharing it, nothing to confuse -- and the note sits below a
        two-column grid, so four unmarked dashes scattered above it are a link a reader has
        to guess at.
        """
        same = ["CUR"] * 4
        self.assertEqual(sr.plan(same).notes[0].marker, "", "adjacent: no marker needed")
        self.assertEqual(sr.plan(same, adjacent=False).notes[0].marker, "a",
                         "a note away from its cells must be tied to them")
        self.assertEqual(sr.plan([], adjacent=False).notes, (),
                         "distance cannot invent a note where nothing repeats")

    def test_the_matchup_note_IS_marked_because_it_sits_below_both_columns(self):
        """The page half of the rule above, on the committed page itself."""
        html = (PAGES / "matchup.html").read_text()
        notes = NOTE.findall(html)
        self.assertTrue(notes, "the matchup page lifts nothing; this test proves nothing")
        for note in notes:
            self.assertIn('<sup class="rmk">', note,
                          "a note below a two-column grid with no marker on it")

    def test_the_three_way_read_is_kept_APART(self):
        """`#187` applied to the plan itself: an absent key and a key holding an empty string
        are different facts, and a caller testing truthiness collapses them -- which renders a
        lifted cell as though it still carried its own sentence, putting back the duplicate
        this module removes."""
        p = sr.plan(["CUR"] * 2 + ["SOLO"])
        self.assertIn("CUR", p.marks)
        self.assertNotIn("SOLO", p.marks)
        self.assertIsNone(p.mark_for("SOLO"))
        self.assertIsNotNone(p.mark_for("CUR"))

    def test_mark_for_is_the_one_home_for_that_read(self):
        """`#126`: so no page spells the `is None` test itself and gets it wrong."""
        self.assertTrue(callable(sr.Plan.mark_for))
        # ITS DOCSTRING IS PART OF THE CONTRACT, and mutation found that nothing said so: the
        # one home for a three-way read is exactly the place a wrong summary of it does damage.
        doc = sr.Plan.mark_for.__doc__
        self.assertIn("None", doc)
        self.assertIn("keeps its own reason", doc)
        for page in ("build_matchup.py", "build_roster.py", "build_landing.py",
                     "build_history.py"):
            src = (PAGES / page).read_text()
            self.assertNotIn(".marks.get(", src,
                             f"{page} reads the mapping directly instead of `mark_for`")


class ItRefusesWhatItCannotStateHonestly(unittest.TestCase):

    def test_a_blank_reason_is_REFUSED_rather_than_skipped(self):
        """`#187`: an absence whose reason is blank is the exact thing that rule forbids, and a
        producer that quietly skipped it would launder the defect into a bare dash."""
        for bad in ("", "   ", None):
            with self.assertRaises(ValueError) as caught:
                sr.plan(["fine", bad])
            self.assertIn("#187", str(caught.exception))

    def test_more_repeated_reasons_than_markers_is_REFUSED(self):
        """`#56` again: inventing a second marker scheme here would be a magnitude nobody has
        argued for. A region needing 27 notes is not a legibility problem a marker fixes."""
        many = [r for i in range(len(sr.MARKERS) + 1) for r in (f"r{i}", f"r{i}")]
        many.append("solo")                      # forces `needs_marker`
        with self.assertRaises(ValueError) as caught:
            sr.plan(many)
        self.assertIn("markers", str(caught.exception))

    def test_markers_are_LETTERS_because_a_digit_reads_as_the_number(self):
        self.assertTrue(sr.MARKERS.isalpha())
        self.assertEqual(sr.MARKERS[0], "a")


class TheRegionIsLearnedByRenderingItNotByASecondWalk(unittest.TestCase):
    """`#126`. A page cannot plan a region until it knows every reason the region uses, and the
    obvious way to get that list -- a helper applying the same `if priced` tests -- is a second
    implementation of "is this cell absent". When the two disagree the page does not crash: it
    renders the SAME reason lifted in one cell and titled in another."""

    def test_two_pass_calls_the_render_twice_and_plans_the_second(self):
        seen = []

        def render(marks):
            seen.append(marks)
            for r in ("A", "A", "B"):
                marks.mark_for(r)
            return f"notes={len(marks.notes)}"

        out = sr.two_pass(render)
        self.assertEqual(len(seen), 2)
        self.assertIsInstance(seen[0], sr.Collector)
        self.assertIsInstance(seen[1], sr.Plan)
        self.assertEqual(out, "notes=1", "the SECOND render is the one returned")

    def test_pass_one_marks_nothing_so_it_renders_as_the_page_did_before(self):
        c = sr.Collector()
        self.assertIsNone(c.mark_for("anything"))
        self.assertEqual(c.notes, ())

    def test_the_collector_records_in_RENDER_order(self):
        c = sr.Collector()
        for r in ("z", "a", "z"):
            c.mark_for(r)
        self.assertEqual(c.seen, ["z", "a", "z"])

    def test_no_page_walks_the_rows_a_second_time_to_collect_reasons(self):
        """The shape this replaced: a comprehension beside the render repeating its `priced`
        test. If one comes back, it is a second source of truth for which cells are absent."""
        for page in ("build_matchup.py", "build_roster.py", "build_history.py",
                     "build_landing.py"):
            src = (PAGES / page).read_text()
            if "SR.plan(" in src:
                self.fail(f"{page} calls `plan` directly; `two_pass` is what keeps the "
                          f"absence test in one place")


# ---------------------------------------------------------------------------------------------
# the markup


class ALiftedCellCarriesNoTooltip(unittest.TestCase):
    """THIS IS THE HALF THAT CLOSES THE PHONE BLOWOUT. `#429`'s touch reveal is
    `content: " " attr(title)`, so a cell with no title has nothing to expand."""

    def setUp(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "r5_dash_453", ROOT / "ui_explore" / "round5" / "build_dashboard.py")
        self.dash = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.dash)

    def test_an_unlifted_cell_is_exactly_what_it_was_before(self):
        out = self.dash.absent("because")
        self.assertIn('title="because"', out)
        self.assertIn('tabindex="0"', out)
        self.assertNotIn("lift", out)

    def test_a_lifted_cell_has_NO_title_and_NO_tabindex(self):
        for mark in ("", "a"):
            out = self.dash.absent("because", mark)
            self.assertNotIn("title=", out, "the reveal would expand this into its cell")
            self.assertNotIn("tabindex", out, "a focus stop that pays a reader nothing")
            self.assertIn("lift", out)

    def test_the_marker_is_drawn_only_when_there_is_one(self):
        self.assertNotIn("<sup", self.dash.absent("x", ""))
        self.assertIn('<sup class="rmk">a</sup>', self.dash.absent("x", "a"))

    def test_mark_is_read_with_IS_NONE_and_not_truthiness(self):
        """An empty marker means LIFTED, and `if mark:` would render it as though it still
        carried its own sentence -- the duplicate this item removes, put back by the caller."""
        src = (ROOT / "ui_explore" / "round5" / "build_dashboard.py").read_text()
        body = src[src.index("def absent("):src.index("def reason_notes(")]
        self.assertIn("if mark is None:", body)
        self.assertNotIn("if mark:", body)

    def test_the_currency_stamp_takes_the_same_three_way_mark(self):
        plain = self.dash.currency_stamp("trade value")
        self.assertIn("title=", plain)
        lifted = self.dash.currency_stamp("trade value", "")
        self.assertNotIn("title=", lifted)
        self.assertIn("trade value", lifted)

    def test_the_note_frame_differs_by_whether_the_region_is_marked(self):
        """Two true things, and one frame vague enough to cover both stops being checkable."""
        marked = self.dash.reason_notes([sr.Note("a", "why", 4)])
        self.assertIn('<sup class="rmk">a</sup>', marked)
        self.assertIn("of these share one reason", marked)
        unmarked = self.dash.reason_notes([sr.Note("", "why", 4)])
        self.assertNotIn("<sup", unmarked)
        self.assertIn("All <b>4</b>", unmarked)

    def test_the_note_quotes_the_reason_EXACTLY_rather_than_rewording_it(self):
        """A set note that reworded the sentence to the plural would be a second copy of it,
        drifting from the one home it was lifted out of (`#126`)."""
        reason = "no provider priced this player, so he has no trade value here"
        self.assertIn(reason, self.dash.reason_notes([sr.Note("a", reason, 3)]))


# ---------------------------------------------------------------------------------------------
# the pages


class NoPageRendersOneFactTwoWays(unittest.TestCase):

    def test_a_reason_is_never_both_lifted_and_titled_on_one_page(self):
        """`#438`, and the exact thing a planning bug produces: one dash points at a note and
        another, one row away, hides the same sentence in a tooltip."""
        for page in committed_pages():
            html = page.read_text()
            titled = {r for _k, r in TITLED.findall(html)}
            noted = {re.sub(r"<[^>]+>", "", n).split("share one reason: ", 1)[-1]
                     for n in NOTE.findall(html)}
            for reason in noted:
                for t in titled:
                    self.assertNotEqual(reason.strip(), t.strip(),
                                        f"{page.name} states this reason BOTH ways")

    def test_every_note_has_cells_and_every_lifted_cell_has_a_note(self):
        for page in committed_pages():
            html = page.read_text()
            notes, lifted = NOTE.findall(html), LIFTED.findall(html)
            if notes:
                self.assertTrue(lifted, f"{page.name} typesets a note covering nothing")
            if lifted:
                self.assertTrue(notes, f"{page.name} lifts a cell and states no reason "
                                       f"anywhere -- `#187` with the reason simply deleted")

    def test_every_note_says_WHAT_IT_COVERS_in_one_of_the_two_honest_ways(self):
        """TWO KINDS OF NOTE AND NEITHER MAY BE VAGUE. A `#453` SET note covers a counted
        number of cells and must say the count; a `#455` UNIT note covers every value the page
        prints and names the unit instead. This asserted the count alone until `#455` added the
        second kind -- which is the right failure: a rule written for one kind met another and
        said so, rather than being widened to accept anything."""
        seen = {"set": 0, "unit": 0}
        for page in committed_pages():
            for note in NOTE.findall(page.read_text()):
                with self.subTest(page=page.name):
                    if "share one reason" in note:
                        seen["set"] += 1
                        self.assertRegex(note, r"<b>\d+</b>",
                                         f"{page.name}: a set note that cannot say how many")
                    else:
                        seen["unit"] += 1
                        self.assertIn("Every value on this page is in", note,
                                      f"{page.name}: a note that is neither a counted set nor "
                                      f"a named unit, so it covers nothing a reader can tell")
        self.assertTrue(seen["set"] and seen["unit"],
                        f"both kinds must exist for this to be checking anything: {seen}")

    def test_the_marker_declares_its_own_size_above_the_floor(self):
        """A browser's own `sup{font-size:smaller}` would shrink it below the floor
        `assert_type_floor` guards, and that reduction happens in the UA sheet where the gate
        cannot see it."""
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "r7_land_453", PAGES / "build_landing.py")
        land = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(land)
        sheet = land.CSS if hasattr(land, "CSS") else (PAGES / "build_landing.py").read_text()
        rule = re.search(r"\.rmk\{([^}]*)\}", sheet)
        self.assertIsNotNone(rule, "the marker has no size rule of its own")
        size = re.search(r"([\d.]+)rem", rule.group(1))
        self.assertIsNotNone(size, "the marker's size is not declared in rem")
        self.assertGreaterEqual(float(size.group(1)), land.TYPE_FLOOR_REM)

    def test_a_lifted_cell_does_not_wear_the_reach_for_me_underline(self):
        """Found by rendering it. A lifted dash kept the dotted underline and so looked
        IDENTICAL to a titled one while doing nothing when tapped -- `#438` again, and it
        reads as a broken page rather than a deliberate one."""
        src = (PAGES / "build_landing.py").read_text()
        rule = re.search(r"\.absent\.lift, \.currency\.lift\{([^}]*)\}", src)
        self.assertIsNotNone(rule, "lifted cells have no rule of their own")
        self.assertIn("border-bottom:none", rule.group(1))
        self.assertIn("cursor:default", rule.group(1))


class TheUnpricedSentenceHasOneHome(unittest.TestCase):
    """`#126`, collapsed here. It was spelled out in `build_matchup` AND `build_roster`,
    byte-identical on the day it was found -- which is what every second copy in this codebase
    has looked like the day before it drifted."""

    def test_both_rooms_point_at_the_producer_that_sets_priced(self):
        import live_source
        import importlib.util
        mods = {}
        for name in ("build_matchup", "build_roster"):
            spec = importlib.util.spec_from_file_location(f"{name}_453", PAGES / f"{name}.py")
            m = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(m)
            mods[name] = m
        self.assertIs(mods["build_matchup"].UNPRICED_REASON, live_source.WHY_UNPRICED)
        self.assertIs(mods["build_roster"].UNPRICED_REASON, live_source.WHY_UNPRICED)

    def test_neither_room_spells_the_sentence_out_again(self):
        for page in ("build_matchup.py", "build_roster.py"):
            src = (PAGES / page).read_text()
            self.assertNotIn("an unpriced player and a player measured at zero", src,
                             f"{page} spells the sentence instead of naming its home")

    def test_the_roster_footer_no_longer_repeats_the_reason_below_it(self):
        """The footer ended its second sentence with the same clause the note typesets, 300px
        apart -- and the duplicate only became visible once the first stopped hiding in a
        tooltip."""
        html = (PAGES / "roster.html").read_text()
        foot = html[html.index('<p class="rfoot">'):]
        self.assertNotIn("different facts", foot[:600])
        self.assertIn("never a zero", foot[:600], "the page's own POLICY still stands")


# ---------------------------------------------------------------------------------------------
# `#455` -- the page's UNIT, which is a sibling rule rather than an instance of `#453`


class AUnitIsStatedOnceForThePage(unittest.TestCase):
    """`#455`. `#453` lifts a reason because REPEATING it claims two findings where there is
    one, so it fires only on repetition. A unit is not a finding at all -- it is a property of
    every value the page prints -- so it is stated once whether the page shows four figures or
    one, and `#426` is the ruling that such a reason is typeset as prose.

    `#374` called `CURRENCY_TRADE_VALUE` "the single most important caveat the dashboard makes".
    It was 327 characters inside a `title`, four times on one page, and `#428` measured that a
    `title` never fires on touch.
    """

    @classmethod
    def setUpClass(cls):
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "r5_dash_455", ROOT / "ui_explore" / "round5" / "build_dashboard.py")
        cls.dash = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.dash)

    def test_no_committed_page_still_hides_the_caveat_in_a_tooltip(self):
        for page in committed_pages():
            stamps = [r for k, r in TITLED.findall(page.read_text()) if k == "currency"]
            self.assertEqual([], stamps,
                             f"{page.name} keeps the unit caveat in a `title`, where `#428` "
                             f"measured it never fires on touch")

    def test_a_page_with_lifted_stamps_states_the_unit_EXACTLY_once(self):
        found = 0
        for page in committed_pages():
            html = page.read_text()
            lifted = len(re.findall(r'class="currency lift"', html))
            notes = len(re.findall(r"Every value on this page is in", html))
            with self.subTest(page=page.name):
                if lifted:
                    found += 1
                    self.assertEqual(1, notes,
                                     f"{page.name} lifts {lifted} stamp(s) and states the unit "
                                     f"{notes} time(s)")
                else:
                    self.assertEqual(0, notes, f"{page.name} states a unit it never prices in "
                                               f"-- `#366`, a surface filled by no producer")
        self.assertTrue(found, "no committed page lifts a stamp; this test proves nothing")

    def test_the_note_names_the_unit_and_carries_the_whole_reason(self):
        out = self.dash.unit_note("trade value", self.dash.CURRENCY_TRADE_VALUE)
        self.assertIn("<b>trade value</b>", out, "the note does not name the unit")
        tail = self.dash.CURRENCY_TRADE_VALUE.split(" -- ")[-1][:40]
        self.assertIn(tail, out, "the note truncates the reason it exists to state")

    def test_round5_keeps_its_tooltip_on_the_default(self):
        """Its committed pages are gated byte-for-byte, so the new parameter must default to
        the old behaviour -- the same discipline `#375` used for `expansion(detail=...)`."""
        self.assertIn("title=", self.dash.currency_stamp("trade value"))
        # DERIVED, not listed: round5's quiet page prices nothing and carries no stamp, exactly
        # as round7's does. Naming both would have asserted a stamp onto a page that never had
        # one -- the test's bug, and it found it by failing.
        r5 = ROOT / "ui_explore" / "round5"
        carry = [f for f in sorted(r5.glob("*.html")) if 'class="currency' in f.read_text()]
        self.assertTrue(carry, "no round5 page carries a stamp; this test proves nothing")
        for f in carry:
            self.assertIn('<span class="currency" tabindex="0" title=', f.read_text(),
                          f"round5/{f.name} moved; its default is no longer the old shape")


class AReasonIsTYPESETAndNotMerelyMoved(unittest.TestCase):
    """`#426`'s other half, which nothing needed until a reason became prose (`#455`)."""

    @classmethod
    def setUpClass(cls):
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "r5_dash_455b", ROOT / "ui_explore" / "round5" / "build_dashboard.py")
        cls.dash = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.dash)

    def test_a_backticked_term_becomes_a_code_span(self):
        self.assertEqual("a <code>fn</code> here", self.dash.typeset("a `fn` here"))

    def test_two_terms_in_one_sentence_do_not_merge(self):
        self.assertEqual("<code>a</code> and <code>b</code>", self.dash.typeset("`a` and `b`"))

    def test_the_source_dash_becomes_an_em_dash(self):
        """`#435`: one sentence, two dash styles. The note's frame prints a real em dash and
        the reason printed a double hyphen one clause away."""
        self.assertEqual("x &mdash; y", self.dash.typeset("x -- y"))

    def test_a_command_line_flag_is_LEFT_ALONE(self):
        """The spaces are required on both sides for exactly this."""
        self.assertIn("--check", self.dash.typeset("run it with --check first"))

    def test_escaping_happens_FIRST_so_only_its_own_markup_survives(self):
        out = self.dash.typeset("<b>x</b> `y`")
        self.assertIn("&lt;b&gt;", out)
        self.assertEqual(1, out.count("<code>"), "a reason could inject markup")

    def test_no_committed_note_renders_a_raw_backtick_or_double_hyphen(self):
        for page in committed_pages():
            for note in NOTE.findall(page.read_text()):
                with self.subTest(page=page.name):
                    self.assertNotIn("`", note, "a note renders literal backticks")
                    self.assertNotIn(" -- ", note, "a note renders a source dash as prose")

    def test_BOTH_note_builders_typeset_rather_than_only_escaping(self):
        """`#126`: one home for the transformation, so a reason that gains a backtick is
        typeset wherever it lands rather than only where somebody remembered."""
        src = (ROOT / "ui_explore" / "round5" / "build_dashboard.py").read_text()
        for fn in ("def unit_note(", "def reason_notes("):
            body = src[src.index(fn):]
            body = body[:body.index("\ndef ", 1)]
            self.assertIn("typeset(", body, f"{fn} escapes without typesetting")


if __name__ == "__main__":
    unittest.main()
