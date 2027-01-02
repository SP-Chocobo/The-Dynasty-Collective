"""`#347` / `#350` — the round-7 landing page and in-league dashboard.

THE CENTRAL TEST HERE IS `test_no_python_repr_reaches_the_page`, and it exists because the same
defect shipped TWICE in one session from two unrelated causes:

  * `checks_summary` returns a dict BY DESIGN (`#338`: the surface never derives its own counts)
    and a draft interpolated it straight into a league row, printing
    `{'ran': 3, 'clean': ['holes', 'byes', 'depth'], ...}` on the page.
  * `fx["league"]` is the league CONFIG, not a name, and `str(fx.get("league") or "")` printed
    `{'roster_positions': [...], 'starting_slots': 10}` into the dashboard header.

Both were found by LOOKING at a render. Neither would have been caught by any test that asserted
on the composition, because the composition was correct in both cases -- the defect was entirely
in the handoff to the page. A page is a string, so the cheapest possible guard is to read that
string for the fingerprints of a Python value that escaped its formatter, and that guard
generalises to every future one of these.

These tests assert on PAGES THE BUILDERS PRODUCE AT TEST TIME, not on the committed .html files.
A test that reads the committed artifact passes forever once the artifact is committed, however
broken the builder becomes (`#332`'s stale-page defect in miniature).
"""
from __future__ import annotations

import importlib.util
import json
import pathlib
import re
import sys
import unittest

import shared_reasons as _SR   # `#453`: a region's plan

ROOT = pathlib.Path(__file__).resolve().parent
R7 = ROOT / "ui_explore" / "round7"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _pages():
    """Build all four pages in-process, so what is asserted on is what the code makes NOW."""
    landing = _load("r7_landing", R7 / "build_landing.py")
    dash = _load("r7_dashboard", R7 / "build_dashboard.py")
    fx = json.loads(landing.FIXTURE.read_text())
    import glob
    seats = glob.glob(landing.SEATS)
    out = {
        "landing": landing.build(fx, seats),
        "landing_unsynced": landing.build_unsynced(fx),
    }
    for label, fixture in (("dashboard", dash.LOUD), ("dashboard_quiet", dash.QUIET)):
        out[label] = dash.build(json.loads(fixture.read_text()))
    # `#381`: the Roster room joins the sweep in the SAME commit that creates it, so the
    # Python-repr guard and the absence-label guard cover it from its first line rather than
    # from its first defect. A page added to the tree but not to this dict is a page nothing
    # above checks.
    room = _load("r7_roster", R7 / "build_roster.py")
    for label, fixture in (("roster", room.LOUD), ("roster_quiet", room.QUIET)):
        out[label] = room.build(json.loads(pathlib.Path(fixture).read_text()))
    # `#383`. BOTH branches, because the no-opponent page is the design and not an edge: a bye
    # week is the common case for half the league every week, and it is the branch most likely
    # to print a Python value or an unlabelled blank.
    mup = _load("r7_matchup", R7 / "build_matchup.py")
    for label, fixture in (("matchup", mup.LOUD), ("matchup_bye", mup.BYE)):
        out[label] = mup.build(json.loads(pathlib.Path(fixture).read_text()))
    # `#389`. BOTH branches again, and the second one matters for the same reason the bye page
    # does: a snapshot with no won-lost record anywhere is what the preseason looks like, so it
    # is the state the owner sees for months, not an edge case.
    lgu = _load("r7_league", R7 / "build_league.py")
    for label, fixture in (("league", lgu.LOUD), ("league_nogames", lgu.QUIET)):
        out[label] = lgu.build(json.loads(pathlib.Path(fixture).read_text()))
    # `#397`. Both branches: most leagues are not drafting most of the year, so the no-board
    # page is the state the owner sees for months and is the one most likely to render a
    # blank where a reason belongs.
    # `#492`: THROUGH THE BUILDER'S OWN `pages()`, not a second description of its pipeline.
    # This loop called `build(fixture)` while `main` called `build(with_board_mode(fixture))`,
    # so the committed page was correct and this gate reported it stale -- a rebuild gate that
    # builds the page a different way is not checking the page. `draft_placeholders` joins the
    # comparison for the first time as a result (`#445`).
    drf = _load("r7_draft", R7 / "build_draft.py")
    out.update(drf.pages())
    # `#409`, the fifth room. It joins the sweep in the SAME commit that creates it, so the
    # Python-repr guard, the absence-label guard and the rebuild check cover it from its first
    # line rather than from its first defect -- `#381`'s rule. The audit page is the one where
    # an unlabelled blank would be worst, because an absence IS its subject.
    aud = _load("r7_audit", R7 / "build_audit.py")
    for label, fixture in (("audit", aud.LOUD), ("audit_none", aud.QUIET)):
        out[label] = aud.build(json.loads(pathlib.Path(fixture).read_text()))
    # `#497`, the eighth room, joining the sweep in the same commit that creates it -- and
    # through its OWN `pages()`, which is `#492`'s remedy for a gate that built the page a
    # different way from `main()` and then reported the correct page stale.
    trd = _load("r7_trade", R7 / "build_trade.py")
    for path, (fixture, kwargs) in trd.pages().items():
        out[path.stem] = trd.build(json.loads(pathlib.Path(fixture).read_text()), **kwargs)
    return out


class NoPythonValueEscapesItsFormatter(unittest.TestCase):

    #: A Python container's repr has punctuation HTML almost never produces legitimately:
    #: `{'` opens a dict with a quoted key, `['` a list of strings. Both are what a str()'d
    #: container looks like, and neither occurs in prose or in this project's markup.
    REPRS = (("{'", "a dict repr"), ("['", "a list-of-strings repr"),
             ("dict_keys(", "a dict_keys repr"), ("<built-in", "a builtin repr"),
             ("set()", "an empty-set repr"), ("None", "a bare None"))

    @staticmethod
    def _without_legitimate_labels(html: str) -> str:
        """Remove producer LABELS whose own text contains one of the needles above.

        ONE DOES, AND IT IS A REAL COLLISION RATHER THAN AN AWKWARD TEST (`#498`):
        `depth_ratings.NO_PLAYERS_LABEL` is the string "None -- no rostered players here", so
        its first word is indistinguishable from a leaked Python `None` -- to this gate and,
        for the length of one word, to a reader. `trade_unpriced.html` is the first committed
        page ever to render it, which is why the collision surfaced at the eighth room and not
        at the first.

        REMOVED BY NAME, ASKED OF THE PRODUCER. A regex loose enough to cover "None" followed
        by anything would exempt exactly the leak this gate exists to catch; this drops the one
        exact string `depth_ratings` defines and leaves every other `None` on the page visible.
        `test_the_exemption_is_one_label_and_not_a_hole` below mutates a page to prove it.
        """
        import depth_ratings
        return html.replace(depth_ratings.NO_PLAYERS_LABEL, "")

    def test_no_python_repr_reaches_the_page(self):
        """The guard that would have caught both of this session's dict leaks."""
        for name, html in _pages().items():
            # Inline <script>/<style> may legitimately carry braces; the visible page may not.
            visible = re.sub(r"<(script|style)\b.*?</\1>", "", html, flags=re.S | re.I)
            visible = self._without_legitimate_labels(visible)
            for needle, what in self.REPRS:
                self.assertNotIn(
                    needle, visible,
                    f"{name}: {what} reached the page -- a Python value escaped its formatter. "
                    f"Context: {visible[max(0, visible.find(needle) - 90):visible.find(needle) + 90]!r}")

    def test_the_exemption_is_one_label_and_not_a_hole(self):
        """`#352`. An exemption that swallowed a real leak would make the test above green on
        exactly the page it is for."""
        import depth_ratings
        leaked = f'<p>value: None</p>{depth_ratings.NO_PLAYERS_LABEL}'
        cleaned = self._without_legitimate_labels(leaked)
        self.assertIn("None", cleaned, "the exemption swallowed a bare None")
        self.assertNotIn(depth_ratings.NO_PLAYERS_LABEL, cleaned)

    def test_a_committed_page_really_does_carry_that_label(self):
        """Non-vacuity: with no page rendering it, the exemption would be dead code that
        nobody notices has stopped applying."""
        import depth_ratings
        hits = [n for n, html in _pages().items()
                if depth_ratings.NO_PLAYERS_LABEL in html]
        self.assertTrue(hits, "no committed page renders NO_PLAYERS_LABEL any more -- the "
                              "exemption above is covering nothing")

    def test_absences_are_labelled_and_never_bare(self):
        """`#187`: an absence renders as an em dash CARRYING ITS REASON, never blank, never 0.

        An em dash with no reason is indistinguishable from a broken template, which is the
        whole point of the contract.
        """
        for name, html in _pages().items():
            for m in re.finditer(r'<span class="absent"([^>]*)>', html):
                self.assertIn("title=", m.group(1),
                              f"{name}: an absent marker with no reason attached")


class TheChromeIsIntact(unittest.TestCase):

    def test_every_room_tab_is_named_even_when_its_label_is_hidden(self):
        """On phones the labels are hidden and the glyph IS the button (`#350`).

        A button whose text is `font-size:0` is unreachable by a screen reader unless it is
        named another way, so the name must be on the element, not only in the visible text.
        """
        for name, html in _pages().items():
            tabs = re.findall(r'<a class="room[^"]*"([^>]*)>', html)
            self.assertGreaterEqual(len(tabs), 6, f"{name}: expected the full room bar")
            for attrs in tabs:
                self.assertIn("aria-label=", attrs, f"{name}: an unnamed room tab")

    def test_exactly_one_tab_is_current(self):
        for name, html in _pages().items():
            self.assertEqual(len(re.findall(r'class="room on"', html)), 1,
                             f"{name}: a page must mark exactly one room as current")

    def test_the_dashboard_is_in_a_room_and_the_landing_page_is_not(self):
        pages = _pages()
        self.assertIn('aria-label="Matchup"', pages["dashboard"])
        self.assertIn('<a class="room on" title="Matchup"', pages["dashboard"])
        self.assertIn('<a class="room on" title="Home"', pages["landing"])


class TheDashboardComputesNothing(unittest.TestCase):
    """`#338`: every figure on the page is the engine's, arranged but never derived."""

    def test_the_lead_figure_is_the_engines_own(self):
        dash = _load("r7_dashboard_b", R7 / "build_dashboard.py")
        import front_claims as fc
        fx = json.loads(dash.LOUD.read_text())
        band = fc.compose(fx)
        lead = band["shown"][0]
        html = dash.build(fx)
        figure = dash.claim_parts(lead)["figure"]
        self.assertIn(f'<span class="big">{figure}</span>', html,
                      "the page's hero figure is not the one compose produced")

    def test_anything_that_is_not_a_RECORD_renders_as_an_absence(self):
        """`#351` CHANGED THIS TEST'S INPUT SHAPE, and says so rather than quietly editing it.

        It used to read `capture_date("{'captured_at': '2026-09-07T08:14:10+00:00'}")` and
        assert "a WHOLE record must still decode" -- i.e. its subject was the
        `ast.literal_eval` branch that existed because the capture wrote `str(prov)[:200]`. The
        producer is fixed, both producers now emit the dict, and that branch is gone with it
        (`#338`: the render layer decodes nothing). A string is therefore no longer a damaged
        record to be rescued; it is simply not a record.

        EVERY PROPERTY THE OLD TEST DEFENDED IS STILL ASSERTED HERE -- an undecodable input
        renders an absence rather than a guess, None renders an absence, a non-record renders an
        absence, and a whole record yields the date. Only the record's SHAPE moved, from a repr
        to the dict the repr was a repr OF. The string cases are kept, and are now stronger:
        they return None unconditionally instead of depending on a parse.
        """
        dash = _load("r7_dashboard_c", R7 / "build_dashboard.py")
        for not_a_record in ("{'captured_at': '2026-09-07T08:14",            # the old truncation
                             "{'captured_at': '2026-09-07T08:14:10+00:00'}",  # a WHOLE repr
                             "not a dict at all", "2026-09-07", "", None, 0, [], 17.0):
            with self.subTest(given=not_a_record):
                self.assertIsNone(dash.capture_date(not_a_record),
                                  "a non-record was decoded instead of rendering an absence")
        self.assertEqual("2026-09-07",
                         dash.capture_date({"captured_at": "2026-09-07T08:14:10+00:00"}),
                         "a whole record must yield its date")
        self.assertIsNone(dash.capture_date({"season": "2026"}),
                          "a record with no date must render an absence, not invent one")

    def test_the_capture_date_is_a_date_and_never_an_age(self):
        """A built file has no clock, so it must not imply one (`#345d`'s restraint, kept)."""
        dash = _load("r7_dashboard_d", R7 / "build_dashboard.py")
        got = dash.capture_date({"captured_at": "2026-09-07T08:14:10.990206+00:00"})
        self.assertEqual(got, "2026-09-07")
        self.assertNotIn("ago", str(got))

    def test_the_real_fixtures_now_carry_a_date_where_they_used_to_carry_an_absence(self):
        """`#351`'s payoff, asserted on the committed fixtures rather than on a synthetic dict.

        Before the repair every fixture-backed dashboard rendered "Players captured --" with the
        tooltip "the capture carries no date". The capture DID carry one; the fixture writer
        destroyed it. So the surface was giving a WRONG REASON, which `front_page.split_reason`
        already records as the worse failure: "a wrong reason reads as reassurance, which is
        worse than a clumsy one."
        """
        dash = _load("r7_dashboard_e", R7 / "build_dashboard.py")
        for fixture in (dash.LOUD, dash.QUIET):
            fx = json.loads(pathlib.Path(fixture).read_text())
            got = dash.capture_date((fx.get("_provenance") or {}).get("players_db"))
            self.assertIsNotNone(got, f"{pathlib.Path(fixture).name} still yields no date")
            self.assertRegex(got, r"^\d{4}-\d{2}-\d{2}$", "not a bare date")


class TheBuildGatesCanActuallyFail(unittest.TestCase):
    """A gate that cannot fail on the file it guards is the session's recurring defect."""

    def test_type_floor_fires_on_a_sub_floor_size(self):
        landing = _load("r7_landing_b", R7 / "build_landing.py")
        with self.assertRaises(SystemExit):
            landing.assert_type_floor(".x{font-size:.6rem}")

    def test_type_floor_refuses_em(self):
        landing = _load("r7_landing_c", R7 / "build_landing.py")
        with self.assertRaises(SystemExit):
            landing.assert_type_floor(".x{font-size:0.9em}")

    def test_var_gate_fires_on_an_undefined_variable(self):
        """The silent one: an unresolvable var() inside a `font:` shorthand drops the rule."""
        landing = _load("r7_landing_d", R7 / "build_landing.py")
        with self.assertRaises(SystemExit):
            landing.assert_vars_resolve(".x{font:600 1rem/1 var(--nope)}")

    def test_the_real_stylesheets_pass_their_own_gates(self):
        landing = _load("r7_landing_e", R7 / "build_landing.py")
        dash = _load("r7_dashboard_e", R7 / "build_dashboard.py")
        import design_system as ds
        landing.assert_marks_are_visible()
        landing.assert_type_floor(landing.css())
        landing.assert_type_floor(landing.css() + dash.dash_css())
        landing.assert_vars_resolve(ds.root_css_block(), landing.font_vars(),
                                    ds.position_pill_css_block(), landing.css(), dash.dash_css())


class PagesRebuildIdentically(unittest.TestCase):
    """The committed .html must be what the builder makes, or the record is a fiction."""

    def test_every_committed_page_matches_its_builder(self):
        built = _pages()
        for name, html in built.items():
            path = R7 / f"{name}.html"
            self.assertTrue(path.exists(), f"{name}.html is not committed")
            self.assertEqual(path.read_text(), html,
                             f"{name}.html on disk differs from what the builder produces now "
                             f"-- regenerate it, or the page is stale (`#332`)")



class EveryClassTheMarkupEmitsIsStyledByThePageThatEmitsIt(unittest.TestCase):
    """`#374`. Round 7 imports round 5's MARKUP by path -- `bye_ledger`, `expansion`, `pill` --
    and writes its own stylesheet. Round 5's rules did not come with them.

    Measured on the committed dashboard before the repair: 12 `<span class="bar">`, 16 `<s>`,
    one `tr.peak`, one `table.weeks` and two `.pill`, all emitted and none styled. Bars rendered
    0x0 and transparent, 40% of the ledger was an empty reserved column, and every value rendered
    STRUCK THROUGH -- on a panel about value lost, which reads as "does not count".

    The module docstring said the class contract was "checked by grepping the imported functions
    for their class contract rather than by rendering and hoping". That grep looked for
    COLLISIONS and found two. **It could not see ABSENCES.** This test can, because it compares
    what the markup emits against what the stylesheet declares, which is the question that was
    actually being asked.
    """

    #: Emitted deliberately without a rule of their own. Each is either a STATE flag read by a
    #: compound selector elsewhere (`.on`, `.off`, `hot`/`mid`/`recede` are `.bar.hot` etc.) or a
    #: semantic hook with no visual job. A new name here needs a reason, which is the point.
    UNSTYLED_BY_DESIGN = {
        "on", "off", "hot", "mid", "recede", "quiet", "bye", "thin", "hole", "danger",
        "empty", "n", "warn", "bad", "ok", "dim", "sub",
    }

    def _page(self, name):
        return (ROOT / "ui_explore" / "round7" / name).read_text()

    def _classes_emitted(self, html):
        import re
        out = set()
        for attr in re.findall(r'class="([^"]+)"', html):
            out |= {c for c in attr.split() if c}
        return out

    def _classes_styled(self, html):
        """COMMENTS STRIPPED FIRST, and that is not fastidiousness.

        The first version scanned the raw stylesheet, so a CSS comment naming a class counted as
        styling it -- and the comment this repo writes beside every rule explaining WHY it exists
        names the class it is about. A mutation that deleted the `.currency` rule and left its
        comment SURVIVED this test. The guard was defeated by the house style it was written in.
        """
        import re
        style = "\n".join(re.findall(r"<style>(.*?)</style>", html, re.S))
        style = re.sub(r"/\*.*?\*/", "", style, flags=re.S)
        return set(re.findall(r"\.([A-Za-z][\w-]*)", style))

    def test_the_dashboard_styles_every_class_it_emits(self):
        for name in ("dashboard.html", "dashboard_quiet.html"):
            html = self._page(name)
            missing = (self._classes_emitted(html) - self._classes_styled(html)
                       - self.UNSTYLED_BY_DESIGN)
            self.assertEqual(missing, set(),
                             f"{name} emits classes its own stylesheet never declares: "
                             f"{sorted(missing)} -- markup was imported without its style")

    def test_the_landing_pages_style_every_class_they_emit(self):
        for name in ("landing.html", "landing_unsynced.html"):
            html = self._page(name)
            missing = (self._classes_emitted(html) - self._classes_styled(html)
                       - self.UNSTYLED_BY_DESIGN)
            self.assertEqual(missing, set(),
                             f"{name} emits classes its own stylesheet never declares: "
                             f"{sorted(missing)}")

    def test_the_bars_the_ledger_draws_are_actually_drawable(self):
        """THE SPECIFIC REGRESSION, named so it cannot come back quietly. A `.bar` with no
        `display` and no `height` computes 0x0 however many of them the markup emits."""
        html = self._page("dashboard.html")
        self.assertIn('class="bar', html, "the ledger stopped emitting bars")
        style = html[html.index("<style>"):html.index("</style>")]
        self.assertIn(".bar{", style.replace(" ", ""),
                      "the ledger emits bars and the page declares no `.bar` rule")
        self.assertIn("height:9px", style, "the bar rule declares no height, so it draws nothing")

    def test_a_value_on_the_loss_panel_is_not_struck_through(self):
        """`<s>` defaults to line-through. On a panel about value LOST, a crossed-out number
        reads as "does not count" -- the opposite of what it means."""
        import re
        html = self._page("dashboard.html")
        self.assertIn("<s>", html, "the ledger stopped emitting its value chips")
        style = html[html.index("<style>"):html.index("</style>")]
        # SCOPED TO THE RULE, not to the whole sheet. The first version asserted that
        # `text-decoration:none` appeared ANYWHERE, and `.room` declares it too -- so deleting
        # the cancel from `.chip s` left the test green while every value went back to being
        # crossed out.
        rule = re.search(r"\.chip\s+s\s*\{([^}]*)\}", style)
        self.assertIsNotNone(rule, "no `.chip s` rule at all -- <s> renders struck through")
        self.assertIn("text-decoration:none", rule.group(1),
                      "the `.chip s` rule no longer cancels the default strikethrough")




class TheWorstWeekSaysWhatTheOtherOptionWasAndWhatItCost(unittest.TestCase):
    """`#375` -- the first thing on any surface here that serves the SECOND half of the owner's
    standing rule: "clean who, why, and other valid options, at what cost".

    Who and why have been served since round 5. Options and cost were served by nothing, and the
    reason was never that the engine could not answer:
    `bye_profile.worst_week_detail` has carried six measured keys the whole time and
    `front_claims.compose` lifts ONE. Round 6 printed all six. Round 7 kept the claim and dropped
    the detail, so this is a RESTORATION.
    """

    def _r5(self):
        import importlib.util as ilu
        spec = ilu.spec_from_file_location(
            "r5_worst", ROOT / "ui_explore" / "round5" / "build_dashboard.py")
        mod = ilu.module_from_spec(spec)
        sys.modules.setdefault("r5_worst", mod)
        spec.loader.exec_module(mod)
        return mod

    def _fx(self, **detail):
        base = {"basis": "measured", "starters_out": 1, "players_out": 1, "bench_used": 0,
                "bench_value_used": 0, "lineup_value": 220.0, "value_lost": 95.0}
        base.update(detail)
        return {"bye_profile": {"worst_week": 6, "worst_week_detail": base}}

    def test_all_six_measured_figures_are_printed(self):
        out = self._r5().worst_week_block(self._fx())
        for label in ("starters out", "players out", "bench promoted", "value promoted",
                      "solved lineup", "value lost"):
            self.assertIn(label, out, f"{label} never reaches the reader")

    def test_no_bench_option_is_stated_as_a_FINDING_not_as_an_empty_state(self):
        """`bench_used: 0` is the hardest half of the rule to say, and the half a surface
        usually fakes by showing nothing at all. It means NOTHING COULD PLAY."""
        out = self._r5().worst_week_block(self._fx(bench_used=0))
        self.assertIn("Nothing on the bench could fill the hole", out)
        self.assertIn("why the whole cost stands", out)

    def test_a_bench_option_that_WAS_taken_says_the_cost_is_what_remained(self):
        """Otherwise a reader takes 68 for the damage before the substitution, not after."""
        out = self._r5().worst_week_block(self._fx(bench_used=2, bench_value_used=25.0,
                                                   lineup_value=335.0, value_lost=68.0))
        self.assertIn("promoted into the hole", out)
        self.assertIn("AFTER", out)
        self.assertNotIn("Nothing on the bench", out)

    def test_nothing_is_derived_from_the_six_figures(self):
        """`#338`. `lineup_value + value_lost` is 315 and is exactly the kind of number a render
        layer invents because it looks like it belongs. It must not appear."""
        out = self._r5().worst_week_block(self._fx())
        self.assertNotIn("315", out, "the page summed two engine figures into a third")

    def test_a_missing_figure_renders_its_absence_rather_than_a_zero(self):
        """`#187`: a key the engine did not emit is not a measured 0."""
        fx = self._fx()
        del fx["bye_profile"]["worst_week_detail"]["bench_value_used"]
        out = self._r5().worst_week_block(fx)
        self.assertIn("not measured", out)

    def test_no_detail_at_all_is_an_absence_carrying_its_reason(self):
        out = self._r5().worst_week_block({"bye_profile": {"worst_week": 6}})
        self.assertIn("measured no detail", out)

    def test_round_five_keeps_its_old_popover_on_the_default(self):
        """Which is why round 5's three committed pages did not move."""
        r5 = self._r5()
        c = {"kind": "bye"}
        fx = {"bye_profile": {"weeks": {"6": {"value_lost": 95.0}}, "worst_week": 6,
                              "worst_week_detail": {"bench_used": 0}}}
        self.assertIn("<table", r5.expansion(c, fx))
        self.assertNotIn("<table", r5.expansion(c, fx, detail=True))

    def test_the_served_popover_no_longer_duplicates_the_panel_below_it(self):
        """It used to hold a week table that was a strict SUBSET of the ledger 400px down, so
        this change spends space that was already being wasted rather than adding any."""
        page = (ROOT / "ui_explore" / "round7" / "dashboard.html").read_text()
        # ANCHORED ON THE BYE POPOVER, not on `exp0`. The popovers are numbered in band order,
        # and `#459` put a claim above `bye` on the ladder -- so `exp0` became the Lineup risk
        # popover, which legitimately holds a table, and this test began policing the wrong
        # box. A positional anchor is a claim about the ladder that this test never meant.
        exps = [page[m.start():] for m in re.finditer(r'id="exp\d+" popover>', page)]
        exp = next((e[:e.index("</div>")] for e in exps if "Bye damage" in e[:e.index("</div>")]),
                   None)
        self.assertIsNotNone(exp, "no bye popover on the page; this test reads nothing")
        self.assertNotIn("<table", exp, "the bye popover is a week table again")
        self.assertIn("bench promoted", exp)



class EveryModuleInRound7IsReachedBySomething(unittest.TestCase):
    """`#400`. `tribal_glyphs.py` sat in this directory imported by nothing, named in no path
    string, styled by no rule -- its own `tg` class appears nowhere else -- and covered by no
    test, while `ART_BRIEF.md` said the 19px nav tabs were "drawn SVG glyphs
    (`tribal_glyphs.py`)". They are drawn by `build_landing.icon()`, out of a GENERIC set
    borrowed one per room: Roster takes `swap`, Import Audit takes `search`, Matchup takes
    `layers`. The unused module holds five marks keyed by the five room names, drawn for
    exactly this nav, in the gold the nav already uses.

    The class was sized rather than guessed: of the seven modules here, it is the ONLY one
    reached by nothing. Every builder is loaded by explicit path, which is how round7 resolves
    the two directories that share these filenames.

    A module may sit here unreached -- but it must SAY WHY (`#187`), and the reason has to be
    one a reader can act on. `UNWIRED` is that register, not a blocklist.

    Reachability is read through `code_text`, which blanks comments and docstrings. A name
    mentioned only in prose is not a reference, and counting it as one is precisely `#399`'s
    defect -- it would make this guard pass over the very thing it exists for.
    """

    #: `#401` emptied this. `tribal_glyphs` was its only entry, and the owner's answer was to
    #: wire the glyphs into the nav, so the exemption went with the reason for it -- which is
    #: what `test_the_register_holds_no_stale_entry` would have insisted on anyway. Empty is the
    #: healthy state: every module here is reached by something.
    UNWIRED: dict[str, str] = {}

    @staticmethod
    def _unreached():
        import ast as _ast

        from test_source_scan import code_text

        modules = sorted(p.stem for p in R7.glob("*.py") if p.stem != "__init__")
        everything = [p for p in ROOT.rglob("*.py") if ".git" not in p.parts]

        imported, named = set(), set()
        for path in everything:
            try:
                body = code_text(path)
            except OSError:
                continue
            try:
                tree = _ast.parse(body)
            except SyntaxError:
                tree = None
            if tree is not None:
                for node in _ast.walk(tree):
                    if isinstance(node, _ast.Import):
                        for alias in node.names:
                            imported.add(alias.name.split(".")[-1])
                    elif isinstance(node, _ast.ImportFrom):
                        if node.module:
                            imported.add(node.module.split(".")[-1])
                        for alias in node.names:
                            imported.add(alias.name)
            for stem in modules:
                if path.stem == stem:
                    continue          # a file naming itself is not a reference to it
                if f'"{stem}.py"' in body or f"'{stem}.py'" in body:
                    named.add(stem)
        return [m for m in modules if m not in imported and m not in named]

    def test_an_unreached_module_says_why_it_is_here(self):
        unreached = self._unreached()
        undeclared = [m for m in unreached if not self.UNWIRED.get(m, "").strip()]
        self.assertEqual(
            undeclared, [],
            f"{undeclared} in ui_explore/round7 are reached by nothing -- not imported, not "
            "loaded by path. Either wire it, delete it, or add it to UNWIRED with the reason "
            "it stays (#187: an absence carries its reason). #400 is what an unwired module "
            "costs: a brief that described the tree wrongly for as long as nobody looked.")

    def test_the_register_holds_no_stale_entry(self):
        """The other side, the way `#398` tested its window from both sides. An exemption that
        outlives its subject is the same defect one level up -- a record that stopped tracking
        what it describes -- so a module that gets wired, or deleted, must leave this dict."""
        unreached = set(self._unreached())
        present = {p.stem for p in R7.glob("*.py")}
        for name in sorted(self.UNWIRED):
            self.assertIn(name, present,
                          f"UNWIRED names {name!r}, which is no longer in round7 at all")
            self.assertIn(name, unreached,
                          f"UNWIRED still exempts {name!r}, but something reaches it now -- "
                          "delete the entry, the exemption has outlived its reason")

class TheRoomTabsWearTheGlyphsDrawnForThem(unittest.TestCase):
    """`#401`, the owner's call on `#400`. The five room tabs took `tribal_glyphs`, which had
    been drawn for exactly these rooms and wired to nothing since `#349`.

    The glyph set is keyed by the ROOM NAME, so there is no lookup table between a room and its
    mark -- `GLYPHS['Draft']` was renamed to `GLYPHS['Draft Room']` rather than a mapping being
    added to carry the difference (`#126`). That makes the two sets one fact, and the first test
    here is what holds them to it: without it, a room added to `ROOMS` raises `KeyError` on a
    RENDERED PAGE, which is the worst place to find out.

    `ROOMS` also lost its icon name in the same change. It was `(icon_name, label)` pairs, and
    the tab loop was the only reader of the first element; once the tabs take glyphs it would
    have been a field nothing reads, which is what `#399` and `#400` were both about.
    """

    @staticmethod
    def _landing():
        return _load("r7_landing_glyphs", R7 / "build_landing.py")

    def test_every_room_has_a_glyph_and_no_glyph_lacks_a_room(self):
        land = self._landing()
        glyphs = _load("r7_tribal", R7 / "tribal_glyphs.py")
        self.assertEqual(
            set(land.ROOMS), set(glyphs.GLYPHS),
            "the rooms and the glyphs drawn for them have drifted apart. They are keyed by the "
            "same strings ON PURPOSE, so that nothing has to translate between them -- a room "
            "with no glyph is a KeyError on a rendered page.")

    def test_the_glyph_inherits_the_tab_colour_except_on_the_active_tab(self):
        """The state machine is the `fill`, and it is the whole reason this could be wired
        without touching a single `.room` rule. `currentColor` lets `.room.off`'s dimming and
        `.room:hover`'s gold reach the mark, so the glyph never restates what the CSS already
        decides (`#338`). The active tab is the one place a fixed value is right, because it is
        the one place the page means a specific gold."""
        room = _load("r7_roster_glyphs", R7 / "build_roster.py")
        _load("r7_landing_for_roster", R7 / "build_landing.py")
        page = room.build(json.loads(pathlib.Path(room.LOUD).read_text()))

        self.assertEqual(1, page.count('fill="url(#tg)"'),
                         "exactly one tab -- the active one -- should carry the gradient")
        self.assertEqual(len(self._landing().ROOMS) - 1, page.count('fill="currentColor"'),
                         "every other room tab should inherit its colour from the tab")

    def test_the_gradient_the_active_tab_points_at_is_on_the_page(self):
        """`url(#tg)` resolves to nothing if `GOLD_DEFS` is absent, and it fails SILENTLY -- the
        glyph renders with no fill at all. So the reference and the definition are checked
        together, on a page built now, rather than trusting that a caller remembered."""
        room = _load("r7_roster_defs", R7 / "build_roster.py")
        _load("r7_landing_for_defs", R7 / "build_landing.py")
        page = room.build(json.loads(pathlib.Path(room.LOUD).read_text()))

        self.assertIn('linearGradient id="tg"', page)
        self.assertEqual(1, page.count('linearGradient id="tg"'),
                         "GOLD_DEFS belongs on the page exactly once; a duplicate id is a "
                         "second definition of the same gradient")
        opens = page.count('<svg width="0" height="0"')
        self.assertEqual(1, opens, "GOLD_DEFS must ship inside an <svg>; a bare <defs> renders "
                                   "nothing and says nothing about it")

class TheAuditRoomSaysWhyAndNotJustWhether(unittest.TestCase):
    """`#409`, the fifth room. Three of these exist because a RENDER showed the defect and
    every gate was green: `#381`'s count of defects found only by looking is now sixteen."""

    @classmethod
    def setUpClass(cls):
        cls.pages = _pages()

    def test_the_empty_page_states_its_reason_in_readable_text(self):
        """THE DEFECT: the first draft used `absent(why)` and rendered an EM DASH, putting the
        reason in a `title` tooltip -- `#368` exactly, on the one page whose entire content IS
        the reason, and on a phone there is no hover to reveal it."""
        page = self.pages["audit_none"]
        self.assertIn("no snapshot has been synced", page,
                      "the empty audit page does not say why it is empty")
        body = page.split('<div class="aud">', 1)[1]
        self.assertNotIn("&mdash;", body,
                         "the empty page renders an em dash; its reason belongs on the page")

    def test_every_reason_the_producer_gave_reaches_the_page(self):
        """`#368`'s shape: the STATE crossed the boundary and the REASON did not."""
        fx = json.loads(pathlib.Path(_load("r7_audit_r", R7 / "build_audit.py").LOUD).read_text())
        page = self.pages["audit"]
        for row in fx["import_audit"]["rows"]:
            if row["why"]:
                with self.subTest(row=row["name"]):
                    head = row["why"][:40]
                    self.assertIn(head, page, f"{row['name']}'s reason never reached the page")

    def test_the_rooms_classes_are_double_quoted_so_the_class_guard_can_see_them(self):
        """THE DEFECT: a nested f-string emitted `class='awhy'`. Valid HTML, and invisible to
        `EveryClassTheMarkupEmitsIsStyledByThePageThatEmitsIt`, whose scan is `class="([^"]+)"`
        -- a room outside the gate written to catch `#374`."""
        for name in ("audit", "audit_none"):
            with self.subTest(page=name):
                self.assertNotIn("class='", self.pages[name],
                                 "a single-quoted class attribute hides this room from the "
                                 "class-styling guard")

    def test_a_row_that_did_not_arrive_renders_no_measurement(self):
        """THE DEFECT: "nothing to show" rendered in the same gold mono as "180 picks made",
        so an absence looked like a value."""
        page = self.pages["audit"]
        self.assertNotIn("nothing to show", page)
        self.assertEqual(page.count('class="apip'), page.count('class="arow"'),
                         "every row must carry exactly one state pill")



class ACommandPointsAtAPanelRatherThanReprintingIt(unittest.TestCase):
    """`#378` — the landing page printed the Connections and On-disk panels TWICE.

    Both sat in the left rail AND were duplicated whole into a popover that the matching
    command button opened. Same markup, same provider table, same source dates, rendered
    twice into one page. Nothing was wrong with either copy, which is why no test caught it
    and why reading the page found it immediately: the second copy is not a defect in any
    value, it is the owner's standing rule broken at the structural level -- the same
    information occupying the screen twice is the opposite of clean dissemination.

    The repair is the cheaper structure anyway: the panel takes an `id`, the command becomes
    an anchor pointing at it, and the duplicate markup is deleted. `test_every_command_...`
    below is the part that generalises, because it fails on ANY command that points at an
    anchor the page does not define -- including a future panel renamed without its link.
    """

    #: One sentence from each panel body, distinctive enough that its count IS the copy count.
    BODIES = (("conn", "Sleeper is where the leagues come from"),
              ("ondisk", "What a resync refreshes, and how old each source is now."))

    @classmethod
    def setUpClass(cls):
        cls.page = _pages()["landing"]

    def test_each_panel_body_is_rendered_exactly_once(self):
        for anchor, sentence in self.BODIES:
            self.assertEqual(
                1, self.page.count(sentence),
                f"the {anchor!r} panel body appears {self.page.count(sentence)} times; it was "
                f"duplicated into a popover before #378 and the whole point is that it is one "
                f"panel with one home (#126)")

    def test_each_panel_carries_the_anchor_its_command_points_at(self):
        for anchor, _ in self.BODIES:
            self.assertIn(f'id="{anchor}"', self.page,
                          f"no element carries id={anchor!r}, so its command scrolls nowhere")
            self.assertIn(f'href="#{anchor}"', self.page,
                          f"nothing links to #{anchor}, so the panel has no command")

    def test_the_two_commands_are_links_and_not_dead_popover_buttons(self):
        """A `popovertarget` on these two commands means the duplicate markup is back."""
        for anchor, _ in self.BODIES:
            i = self.page.find(f'href="#{anchor}"')
            self.assertNotEqual(-1, i, f"#{anchor} command is missing entirely")
            opens = self.page.rfind("<", 0, i)
            self.assertTrue(
                self.page[opens:i].startswith("<a "),
                f"the #{anchor} command is a {self.page[opens:i + 20]!r}, not an anchor")

    def test_every_command_resolves_to_an_id_the_page_defines(self):
        """The generalising guard: no command may point at an anchor that does not exist.

        Scoped to `class="cmd"` elements deliberately. The room tabs and seat rows also carry
        fragment hrefs in the STANDALONE mockup and are dead there BY DESIGN (`#365`: a mockup
        may carry a tab that goes nowhere, and `server.py` passes `seat_route` and `home_href`
        so the served page does not). Widening this test to every href would therefore assert
        the opposite of `#365`'s ruling.
        """
        ids = set(re.findall(r'id="([^"]+)"', self.page))
        cmds = re.findall(r'<a\s[^>]*class="cmd"[^>]*href="#([^"]+)"', self.page)
        self.assertGreaterEqual(len(cmds), 2, "the two rail commands are not being found at all")
        for frag in cmds:
            self.assertIn(frag, ids,
                          f"a command points at #{frag}, which no element on the page defines")


class AClaimNamesItsPositionOnceNotTwice(unittest.TestCase):
    """`#379` — every "thin" claim row printed its position twice, and read as a stutter.

    `claim_line` emitted `pill(top["position"])`, which renders the position as TEXT in its own
    colour, and then opened the body with that same position again:

        rendered:  [WR] WR rates Weak · 3 rostered
        source:    bits.append(pill(top["position"]))              # "WR"
                   body = f'{top["position"]} rates <b>...</b>'    # "WR" again

    10 of the committed page's 12 league rows -- every row whose top claim is `kind == "thin"`.
    It is the one line each league row exists to show, so it was the most-read string on the
    surface. `pill()` carries no aria-hidden and no aria-label, so the duplication was also
    read aloud.

    The pill is the subject of the sentence, which is what a colour-coded position chip is for,
    so the body drops its copy and the line reads "[WR] rates Weak". Nothing is lost even for an
    unknown position: `position_pill_color` falls back to a muted colour but `pill()` still
    renders `esc(position)`, so the pill's copy is never the absent one.

    Same family as `#378` one layer in: a fact rendered twice, both copies correct.
    """

    @classmethod
    def setUpClass(cls):
        cls.landing = _load("r7_landing_dbl", R7 / "build_landing.py")
        cls.page = _pages()["landing"]

    @staticmethod
    def _text(html_fragment):
        return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html_fragment)).strip()

    def test_a_thin_claim_names_its_position_exactly_once(self):
        """Unit-level, on a synthetic row, so it fails even if no fixture happens to be thin."""
        row = {"top": {"kind": "thin", "position": "WR", "label": "Weak", "count": 3,
                       "valued_count": 3}, "open": 1, "summary": "x"}
        text = self._text(self.landing.claim_line(row))
        self.assertEqual(1, text.count("WR"),
                         f"the position is named {text.count('WR')} times in {text!r}")

    def test_no_row_on_the_page_stutters_its_position(self):
        """Page-level sweep: the real fixtures, every row, every position."""
        seen = 0
        for m in re.finditer(r'<div class="lclaim">(.*?)</div>', self.page, re.S):
            frag = m.group(1)
            pill = re.search(r'<span class="pill"[^>]*>([^<]+)</span>', frag)
            if not pill:
                continue          # the `top is None` / bye / hole branches carry no pill
            seen += 1
            pos = pill.group(1).strip()
            text = self._text(frag)
            self.assertEqual(
                1, text.count(pos),
                f"{pos} appears {text.count(pos)}x in one claim line: {text!r}")
        self.assertGreaterEqual(seen, 8, f"only {seen} pill-bearing rows found; the sweep is "
                                         f"not reaching the rows it is meant to check")

    def test_the_other_branches_still_say_what_is_open(self):
        """Removing the body's copy must not empty the line for the non-thin kinds."""
        for top, want in (({"kind": "bye", "week": 6}, "Bye damage"),
                          ({"kind": "hole", "slot": "FLEX"}, "Unfilled starting slot"),
                          (None, "Nothing open")):
            row = {"top": top, "open": 1, "summary": "3 checks, all clean"}
            self.assertIn(want, self._text(self.landing.claim_line(row)))


class NoPythonValueIsSTORED_AsDataEither(unittest.TestCase):
    """`#351` — `NoPythonValueEscapesItsFormatter` above, applied to the DATA instead of the page.

    That class reads a rendered page for the fingerprints of a Python value that escaped its
    formatter. This one reads the committed FIXTURES for the same fingerprints, because that is
    where the identical defect lived for months without a page ever showing it:

        roster[].eligible        "{'RB'}"                       224 values, json.dumps(default=str)
        _provenance.players_db   200-char fragment ending "['"   14 values, str(prov)[:200]

    238 corrupted values across 14 fixtures. **Zero reached a page**, which is exactly why no
    page-level guard could find them: nothing rendered `eligible` yet, and `capture_date`
    correctly refused the truncated record and rendered an absence. A defect that is invisible
    on every surface is still a defect -- it was waiting for its first reader.

    A repr stored as data is worse than an absence, which is the whole of `#187`: an absence
    carries its reason and a repr READS AS DATA. The truncated provenance made that concrete in
    the worst way -- the dashboard's absence said "the capture carries no date" when the capture
    carried one all along, so the surface gave a WRONG REASON, which `front_page.split_reason`
    already records as the worse failure: "a wrong reason reads as reassurance, which is worse
    than a clumsy one."

    Note that `page_contract` (`#376`) cannot catch this. It compares top-level `fx` keys READ
    against keys WRITTEN; a nested value whose SHAPE diverges between two producers is invisible
    to it. This class is that hole.
    """

    #: The same needles `NoPythonValueEscapesItsFormatter` uses, anchored to the START of a
    #: value -- a fixture's prose may legitimately contain a brace mid-sentence, but no
    #: legitimate value BEGINS as a container repr.
    FINGERPRINTS = ((re.compile(r"^\{'"), "a set or dict repr"),
                    (re.compile(r"^\['"), "a list-of-strings repr"),
                    (re.compile(r"^set\(\)$"), "an empty-set repr"),
                    (re.compile(r"^<"), "an object repr"),
                    (re.compile(r"^(datetime|Decimal|Timestamp)\("), "a constructor repr"))

    @staticmethod
    def _fixtures():
        import glob
        paths = sorted(glob.glob(str(ROOT / "ui_explore" / "seats" / "seat*.json")))
        paths += [str(ROOT / "ui_explore" / "front_fixture.json"),
                  str(ROOT / "ui_explore" / "seats" / "seat11.json")]
        return [(p, json.loads(pathlib.Path(p).read_text())) for p in paths]

    @classmethod
    def _strings(cls, node, path=""):
        if isinstance(node, dict):
            for k, v in node.items():
                yield from cls._strings(v, f"{path}.{k}" if path else str(k))
        elif isinstance(node, list):
            for i, v in enumerate(node):
                yield from cls._strings(v, f"{path}[{i}]")
        elif isinstance(node, str):
            yield path, node

    def test_no_fixture_stores_a_python_repr_as_a_value(self):
        checked = 0
        for path, fx in self._fixtures():
            for key, value in self._strings(fx):
                checked += 1
                for needle, what in self.FINGERPRINTS:
                    self.assertIsNone(
                        needle.match(value),
                        f"{pathlib.Path(path).name}: {key} holds {what} -- {value[:70]!r}. A "
                        f"Python value was stored as data; normalize it where it is produced "
                        f"(live_source.jsonable_rows).")
        self.assertGreater(checked, 1000,
                           f"only {checked} string values scanned across 14 fixtures; the sweep "
                           f"is not reaching the data it is meant to check")

    def test_eligible_is_a_LIST_in_every_fixture_because_json_has_no_set(self):
        """The specific key the 224 values lived in, pinned by shape rather than by count."""
        rows = 0
        for path, fx in self._fixtures():
            for row in fx.get("roster") or []:
                rows += 1
                self.assertIsInstance(
                    row.get("eligible"), list,
                    f"{pathlib.Path(path).name}: {row.get('name')} has eligible="
                    f"{row.get('eligible')!r}; a set must be serialized as a sorted list")
                self.assertEqual(sorted(row["eligible"]), row["eligible"],
                                 "eligible must be SORTED, so a fixture diff means a data "
                                 "change and not a set-iteration-order change")
        self.assertGreaterEqual(rows, 14 * 16 - 8, f"only {rows} roster rows seen")

    def test_the_capture_provenance_is_a_RECORD_and_not_a_truncated_string(self):
        for path, fx in self._fixtures():
            prov = (fx.get("_provenance") or {}).get("players_db")
            name = pathlib.Path(path).name
            self.assertIsInstance(prov, dict, f"{name}: players_db is {type(prov).__name__}")
            # The fields the 200-character cut destroyed. `injury_statuses_present` was the one
            # it severed mid-list, so its presence is the proof the record arrives whole.
            for field in ("source", "captured_at", "season", "players_in_capture",
                          "players_in_pool", "injury_statuses_present"):
                self.assertIn(field, prov, f"{name}: players_db lost {field}")
            self.assertIsInstance(prov["injury_statuses_present"], list)
            self.assertTrue(prov["injury_statuses_present"],
                            f"{name}: the severed field is present but empty")


class TheRosterRoomPlacesValuesAndDerivesNone(unittest.TestCase):
    """`#381` — the first of the five unbuilt rooms, and a render job by construction.

    Every number on the page is already in `fx` when `build` is called. These tests are mostly
    about what the page REFUSES to do: it does not total anything, it does not decide what
    "thin" means, and it does not render the engine-only fields.
    """

    @classmethod
    def setUpClass(cls):
        cls.room = _load("r7_roster_t", R7 / "build_roster.py")
        cls.fx = json.loads(pathlib.Path(cls.room.LOUD).read_text())
        cls.page = cls.room.build(cls.fx)

    @staticmethod
    def _text(html_str):
        return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html_str))

    def test_position_order_is_the_LEAGUES_not_a_list_in_this_file(self):
        """Mutating the league's own declaration must reorder the page."""
        order = self.room.position_order(self.fx)
        self.assertEqual(["QB", "RB", "WR", "TE", "K", "DEF"], order)
        flipped = json.loads(json.dumps(self.fx))
        flipped["league"]["roster_positions"] = ["DEF", "K", "TE", "WR", "RB", "QB", "BN"]
        self.assertEqual(["DEF", "K", "TE", "WR", "RB", "QB"],
                         self.room.position_order(flipped),
                         "the order is hardcoded somewhere instead of read from the league")

    def test_a_position_the_league_never_declares_is_still_shown(self):
        """A player with nowhere to start must not vanish from a page listing what I hold."""
        odd = json.loads(json.dumps(self.fx))
        odd["roster"].append({"id": "zz", "name": "Odd Man", "position": "LB", "team": "SF",
                              "bye": 9, "value": 3.0, "priced": True, "eligible": ["LB"]})
        self.assertIn("LB", self.room.position_order(odd))
        self.assertIn("Odd Man", self._text(self.room.build(odd)))

    def test_an_unpriced_player_is_an_absence_carrying_its_reason_never_a_zero(self):
        """`#346`'s defect verbatim: the page printed "Dawson Knox 0" one card from a panel
        saying only one of two TEs could be priced."""
        unpriced = [r for r in self.fx["roster"] if not r["priced"]]
        self.assertTrue(unpriced, "the fixture has no unpriced player; this test proves nothing")
        rows = re.findall(r'<tr class="(?:seated|bench)">(.*?)</tr>', self.page, re.S)
        for row in rows:
            name = re.search(r'class="pname">([^<]*)', row)
            if name and name.group(1).strip() in {r["name"] for r in unpriced}:
                val = re.search(r'class="val">(.*?)</td>', row, re.S).group(1)
                self.assertIn("absent", val, f"{name.group(1)}: unpriced but not an absence")
                self.assertNotIn(">0<", val, "an unpriced player was printed as a zero")
                # `#187` AFTER `#453`, AND THIS IS A STRENGTHENING RATHER THAN A RELAXATION.
                # It used to assert `title=` and nothing more, which a cell satisfies by
                # carrying ANY string -- including, before `#428`, one no phone could show.
                # `#453` gave an absence a second honest home for its reason: a note stating
                # it once for the set, in prose, with the cell marked. So the question is no
                # longer "does this cell have a title" but "is this cell's reason actually on
                # the page". The lifted arm is deliberately NOT satisfiable by dropping a
                # title: a cell that simply lost its reason has no `lift` class, no marker and
                # no note, and fails the first arm.
                #
                # INLINE RATHER THAN IN A HELPER, deliberately. `assertion_floors` counts
                # assertions per TEST, so moving these into a method would have hidden them
                # from the ratchet -- the floor would read 2 -> 1 while the guarantee grew,
                # and the next weakening would have had that much less to trip over.
                who = name.group(1)
                if "lift" not in val:
                    self.assertIn("title=", val, f"{who}: the absence carries no reason")
                    continue
                mark = re.search(r'<sup class="rmk">([^<]+)</sup>', val)
                notes = re.findall(r'<p class="rnote">(.*?)</p>', self.page, re.S)
                self.assertTrue(notes, f"{who}: lifted and the page states no reason")
                bearing = ([n for n in notes
                            if f'<sup class="rmk">{mark.group(1)}</sup>' in n]
                           if mark else notes)
                self.assertTrue(bearing, f"{who}: marked and no note bears that marker")
                self.assertGreater(len(self._text(bearing[0]).strip()), 40,
                                   f"{who}: the note covering it states almost nothing")
                self.assertIn("one reason", bearing[0],
                              f"{who}: the note does not read as a reason for a set")

    def test_the_page_totals_nothing(self):
        """Summing values across players whose `priced` flags differ would add measured numbers
        to stand-in zeros and present one figure. `#338` plus `#346`, compounded."""
        # `#453`: THE NOTES ARE EXCLUDED, AND THE REASON MATTERS. A lifted reason is a
        # PRODUCER's sentence the page places verbatim (`#338`), and one of them explains that
        # a room was rated by headcount because "there is no value AVERAGE to rate against".
        # That word appearing inside a sentence saying no average exists is the opposite of
        # the page deriving one -- but it only became visible when `#453` stopped hiding it in
        # a tooltip, so this check never had to tell them apart before. The exclusion cannot
        # be used to smuggle page prose past the check: every note's text is asserted to be a
        # producer constant, verbatim, by
        # `test_the_note_quotes_the_reason_EXACTLY_rather_than_rewording_it`.
        page = re.sub(r'<p class="rnote">.*?</p>', "", self.page, flags=re.S)
        text = self._text(page).lower()
        for word in ("total", "sum of", "average", "roster value", "combined"):
            self.assertNotIn(word, text, f"the page appears to derive a {word!r}")
        # and the arithmetic itself is absent from the source
        src = pathlib.Path(R7 / "build_roster.py").read_text()
        self.assertNotIn("sum(float", src)

    def test_the_depth_label_is_the_ENGINES_and_is_placed_verbatim(self):
        """The page must not look at `len(rows)` and decide a group is thin."""
        claims = {c["position"]: c for c in self.fx["thin_positions"]}
        self.assertTrue(claims, "the fixture carries no thin claim; this test proves nothing")
        for pos, claim in claims.items():
            # ESCAPED, because the page escapes. `value_label` carries ">=23", which the page
            # correctly writes as "&gt;=23"; comparing the raw string to the rendered one is the
            # test's bug, not the page's, and the first draft of this test had it.
            want = self.room.esc(claim["label"] + claim.get("value_label", ""))
            self.assertIn(want, self.page,
                          f"{pos}: the engine's label is not on the page verbatim")
        # a position with NO claim gets no flag, however short its list
        shown = re.findall(r'<span class="flag"[^>]*>([^<]*)</span>', self.page)
        self.assertEqual(len(claims), len(shown),
                         f"{len(shown)} flags for {len(claims)} measured claims -- the page is "
                         f"inventing or dropping one")

    def test_a_seat_tick_appears_exactly_where_starters_says(self):
        seated_ids = {str(s) for s in self.fx["starters"]}
        ticks = self.page.count('class="seat"')
        self.assertEqual(len(seated_ids), ticks,
                         f"{ticks} seat ticks for {len(seated_ids)} starters")
        self.assertEqual(len(seated_ids), self.page.count('<tr class="seated">'))

    def test_no_starters_means_no_seats_and_no_crash(self):
        """A live league with no submitted lineup. `#187`: absent, not an empty assertion."""
        bare = json.loads(json.dumps(self.fx))
        bare["starters"] = None
        page = self.room.build(bare)
        self.assertNotIn('class="seat"', page)
        self.assertIn("0 seated", page, "the count must still be stated, as a measured 0 of N")
        for row in self.fx["roster"]:
            self.assertIn(self.room.esc(row["name"]), page,
                          "a player vanished when starters went")

    def test_the_engine_only_fields_are_not_rendered(self):
        """`eligible` and `id` are the engine's, and the owner's rule rejects every variable.

        THE FIRST VERSION OF THIS TEST WAS VACUOUS AND MUTATION SAID SO. It asserted the word
        "eligible" is absent from the page -- but rendering the field emits its VALUE, `['RB']`,
        never its name, so an arm that printed it survived. Checking the SOURCE for the read is
        the property that actually holds: this builder must not touch the key at all.

        (The system does catch the rendered form independently: `['` is one of
        `NoPythonValueEscapesItsFormatter.REPRS`, so a list reaching any page in `_pages()`
        fails that guard. Two different guards, two different failure modes -- this one fires
        on the read even when the value would render harmlessly.)
        """
        import ast
        src = pathlib.Path(R7 / "build_roster.py").read_text()
        reads = set()
        for node in ast.walk(ast.parse(src)):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and node.func.attr == "get" and node.args
                    and isinstance(node.args[0], ast.Constant)):
                reads.add(node.args[0].value)
            elif (isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Constant)
                    and isinstance(node.slice.value, str)):
                reads.add(node.slice.value)
        self.assertNotIn("eligible", reads,
                         "the Roster room reads `eligible`; it is an engine field (the solvers "
                         "intersect it) and the owner's rule rejects rendering every variable")
        text = self._text(self.page)
        self.assertNotIn("eligible", text.lower())
        checked = 0
        for row in self.fx["roster"]:
            # A DEFENCE'S SLEEPER ID IS ITS TEAM ABBREVIATION -- the Houston Texans are id
            # "HOU" and team "HOU" -- so for those rows `>HOU<` on the page is the TEAM column
            # doing its job, and this assertion cannot tell the two apart. Skipping them keeps
            # the test honest about what it can actually distinguish; the first draft failed
            # here and the page was right.
            if str(row["id"]) == str(row.get("team")):
                continue
            checked += 1
            self.assertNotIn(f">{row['id']}<", self.page,
                             f"player id {row['id']} is being rendered")
        self.assertGreaterEqual(checked, 12,
                                f"only {checked} ids were distinguishable from their team; the "
                                f"sweep is not reaching the rows it is meant to check")

    def test_the_stylesheet_actually_ships_in_the_page(self):
        """The gate that was missing on the first build: 2.6KB of CSS was written, gated and
        never included, because `head()` emitted only the shared sheet."""
        self.room.assert_sheet_ships(self.page, self.room.css())
        with self.assertRaises(SystemExit):
            self.room.assert_sheet_ships("<html></html>", self.room.css())

    def test_no_class_this_page_styles_is_already_claimed_by_the_shared_sheet(self):
        """Five of twenty were, on the first build, and three produced visible defects."""
        self.room.assert_no_class_is_already_claimed(self.room.css())
        with self.assertRaises(SystemExit):
            self.room.assert_no_class_is_already_claimed(".roster .who{color:red}")



class TheQuietFixtureHasOneHome(unittest.TestCase):
    """`#382`, closed at `#405`. `quiet_fixture.json` and `seats/seat11.json` were the same
    bytes -- one capture (`--seat 11 --week 15`), written to two paths. `#382` guarded the
    RISK rather than the duplication: a byte comparison made drift a build failure, cost
    nothing and touched no reader, while the collapse waited on round 6, whose three builders
    were readers of the duplicate.

    `#404` retired round 6 and `#405` did the collapse. `ui_explore/quiet_fixture.json` is
    deleted and its five production readers are two, both pointed at `seats/seat11.json`.

    So this guard changed job rather than being deleted. There is no longer a pair to compare;
    what can still go wrong is the duplicate coming BACK -- a capture run with the old `--out`,
    or a builder re-pointed at a path that no longer exists. Both are caught here, and the
    second is the one that matters, because a fixture path that does not exist fails at BUILD
    time with a FileNotFoundError that names the file, while a resurrected duplicate fails
    silently and only later.

    The record of what the pair WAS stays in this docstring on purpose: `#382` weighed guarding
    against collapsing and chose, and a reader who finds only the outcome cannot tell a decision
    from an oversight.
    """

    GONE = "ui_explore/quiet_fixture.json"
    HOME = "ui_explore/seats/seat11.json"

    def test_the_duplicate_has_not_come_back(self):
        self.assertFalse(
            (ROOT / self.GONE).exists(),
            f"{self.GONE} is back. It was deleted at `#405` because it was a second copy of "
            f"{self.HOME} -- same capture parameters, same bytes, two files that could drift "
            f"apart with no error anywhere. If a capture wrote it again, point that capture's "
            f"--out at {self.HOME}.")

    def test_the_surviving_fixture_is_where_its_readers_look(self):
        """Not merely that the file exists -- that it is the one the BUILDERS resolve to. A
        test asserting a path string would pass while a builder read somewhere else entirely,
        which is the gap between a claim about the repo and a claim about the code (`#222`)."""
        home = ROOT / self.HOME
        self.assertTrue(home.is_file(), f"{self.HOME} is missing; every quiet page reads it")
        dash = _load("r7_dash_quiet", R7 / "build_dashboard.py")
        room = _load("r7_room_quiet", R7 / "build_roster.py")
        for name, mod in (("build_dashboard", dash), ("build_roster", room)):
            self.assertEqual(
                home.resolve(), pathlib.Path(mod.QUIET).resolve(),
                f"{name}.QUIET does not resolve to {self.HOME}")

    def test_the_fixture_is_still_the_capture_it_claims_to_be(self):
        """`#382`'s second test, kept. It checked that the PAIR was one capture rather than two
        files that happened to match; with one file left, the same question is whether the
        survivor is still seat 11 of the replayed league -- the quiet seat every quiet page is
        built to show. A re-capture at a different seat would render a different week and
        nothing else would notice."""
        import json as _json
        fx = _json.loads((ROOT / self.HOME).read_text())
        self.assertEqual("11", str(fx["_provenance"].get("seat")))
        self.assertIsNotNone(fx.get("current_week"))


class TheMatchupRoomComparesHoldingsAndSaysSo(unittest.TestCase):
    """`#383` — two priced rosters on one page, and an honest account of what that is not."""

    @classmethod
    def setUpClass(cls):
        cls.mup = _load("r7_matchup_t", R7 / "build_matchup.py")
        cls.fx = json.loads(pathlib.Path(cls.mup.LOUD).read_text())
        cls.page = cls.mup.build(cls.fx)
        cls.bye_fx = json.loads(pathlib.Path(cls.mup.BYE).read_text())
        cls.bye = cls.mup.build(cls.bye_fx)

    @staticmethod
    def _sides(page):
        return re.split(r'<section class="side ', page)[1:]

    def test_both_sides_use_the_LEAGUES_position_order_not_the_alphabet(self):
        """The defect a screenshot found: the first build passed an EMPTY league to
        `position_order`, so every group fell through to the alphabetical fallback and the page
        read DEF, K, QB, RB, TE, WR. No error, no gate, a page that looked deliberate."""
        want = self.mup.ROOM.position_order(self.fx)
        self.assertEqual(["QB", "RB", "WR", "TE", "K", "DEF"], want,
                         "the fixture's league no longer declares the order this pins")
        sides = self._sides(self.page)
        self.assertEqual(2, len(sides))
        for side in sides:
            got = re.findall(r'<span class="pill"[^>]*>([A-Z]{1,3})<', side)
            self.assertEqual(want, got, "a column is not in the league's own order")

    def test_each_side_states_its_OWN_coverage_and_they_differ(self):
        """`#190`: a coverage count travels beside the thing it qualifies. The two sides are
        measured to different depths, and a reader must see that before comparing."""
        counts = re.findall(r'class="scov"><b>(\d+)</b> of <b>(\d+)</b>', self.page)
        self.assertEqual(2, len(counts), "a side is not stating its coverage")
        self.assertNotEqual(counts[0], counts[1],
                            "both sides report identical coverage; this fixture no longer "
                            "demonstrates the asymmetry the page exists to disclose")
        for priced, total in counts:
            self.assertLessEqual(int(priced), int(total))

    def test_the_page_totals_nothing(self):
        """Worse here than on one roster: a total per side would compare a 15-of-16
        measurement against a 13-of-16 one and present the result as a single number.

        ASSERTED ON THE AST, AND THE FIRST DRAFT WAS NOT. It scanned the rendered page for the
        word "total" -- and failed, on this page's own footer, which uses the word while
        EXPLAINING why there is no total. That is the third time this session a text guard has
        been defeated by this repo's house style of documenting what it removes (`#351` twice,
        `#374` before that). The lesson has a shape: **in a codebase that names what it forbids,
        a guard must read structure, not prose.**

        `sum()` over roster values is the derivation this page must not do. `coverage()` counts
        PRICED FLAGS, which is a different thing -- it qualifies a measurement rather than
        combining measurements -- so it is allowed and is the one permitted `sum`.
        """
        import ast
        tree = ast.parse(pathlib.Path(R7 / "build_matchup.py").read_text())
        sums = [n for n in ast.walk(tree)
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
                and n.func.id == "sum"]
        for call in sums:
            src = ast.unparse(call)
            self.assertIn("priced", src,
                          f"a sum that is not a coverage count: {src[:70]!r}. Summing `value` "
                          f"across rows whose `priced` flags differ adds measured numbers to "
                          f"stand-in zeros (#346).")
        self.assertLessEqual(len(sums), 2, f"{len(sums)} sums in this builder; each one needs "
                                           f"a reason and this test only knows about coverage")

    def test_the_page_SERVES_other_valid_options_at_what_cost(self):
        """`#385` REPLACED THE TEST THAT USED TO BE HERE, and the replacement is the close.

        `#383` shipped this room printing "it does NOT compare lineups: ... the engine has no
        per-slot alternatives helper yet", and `test_the_page_says_what_it_does_NOT_compare`
        asserted that sentence was present. `#384` built the helper, so the sentence became
        false and the test became a guard holding a lie in place.

        **Deleting that disclaimer is the test that `#383` was built honestly** -- a page that
        states a limit and then quietly keeps stating it after the limit is gone has learned to
        say a reassuring thing rather than a true one. So the assertion is inverted: the
        disclaimer must be ABSENT, and the costs it stood in for must be PRESENT.
        """
        self.assertNotIn("does <b>not</b> compare lineups", self.page,
                         "the disclaimer outlived the limitation it described")
        self.assertIn("Other valid options", self.page)
        bench = self.fx["lineup_options"]["bench_options"]
        self.assertTrue(bench, "the fixture offers no bench option, so this proves nothing")
        name = {r["id"]: r["name"] for r in self.fx["roster"]}
        for option in bench:
            with self.subTest(player=option["player_id"]):
                self.assertIn(self.mup.esc(name[option["player_id"]]), self.page)
                self.assertIn("&minus;" + f"{option['cost']:.0f}", self.page,
                              "an option is named without its cost, which is half the rule")

    def test_the_page_says_that_declining_every_option_is_also_valid(self):
        """The owner's rule in full: "not taking the engine's #1 isn't inherently wrong". A
        page that lists costs without saying that reads as a scolding."""
        self.assertIn("Taking none of them is also valid", self.page)
        self.assertIn("not a verdict", self.page)

    def test_an_unpriced_bench_player_is_named_but_never_costed(self):
        """`#346`/`#190`: his row carries 0.0 as a stand-in, so printing a cost would make him
        the cheapest option on the page. Named so he is not hidden, uncosted so he is not a lie."""
        unmeasured = self.fx["lineup_options"]["bench_unmeasured"]
        self.assertTrue(unmeasured, "the fixture has no unpriced bench player")
        name = {r["id"]: r["name"] for r in self.fx["roster"]}
        costed = {o["player_id"] for o in self.fx["lineup_options"]["bench_options"]}
        for pid in unmeasured:
            self.assertNotIn(pid, costed, "an unpriced player reached the costed list")
            self.assertIn(self.mup.esc(name[pid]), self.page, "an unpriced player was hidden")
        self.assertIn("unmeasured</b>, not free", self.page,
                      "the page does not say WHY they are listed separately")

    def test_an_unpriced_roster_renders_an_absence_rather_than_free_options(self):
        """`lineup_options` is None when nothing priced the roster. Every option would then
        cost 0.0 against an optimum of 0.0 -- not a cheap decision, no measurement at all."""
        page = self.mup.build(dict(self.fx, lineup_options=None))
        self.assertIn("Other valid options", page)
        self.assertIn("absent", page)
        self.assertNotIn('class="olist"', page, "a cost table was drawn with nothing priced")

    def test_no_opponent_renders_the_PRODUCERS_reason_not_an_invented_one(self):
        why = self.bye_fx["opponent_why"]
        self.assertTrue(why, "the bye fixture carries no reason, so this proves nothing")
        self.assertIn(self.mup.esc(why), self.bye)
        self.assertNotIn('class="pair"', self.bye, "a comparison was drawn with no opponent")
        self.assertIn("No opponent this week", self.bye)

    def test_a_present_opponent_and_a_reason_never_appear_together(self):
        """They are mutually exclusive by construction; a page showing both would be
        contradicting itself the way `#346`'s dashboard did."""
        self.assertNotIn("No opponent this week", self.page)
        self.assertEqual("", self.fx["opponent_why"])

    def test_the_opponents_rows_are_PRICED_not_raw(self):
        """The whole point of resolving the opponent in the producer: both sides come out of
        one `price_rows` call with one contested set."""
        priced = [r for r in self.fx["opponent"]["roster"] if r.get("priced")]
        self.assertGreaterEqual(len(priced), 10,
                                f"only {len(priced)} opponent rows are priced; the opponent is "
                                f"arriving unpriced and the comparison is hollow")


class TheLeagueRoomStatesTwoOrderingsAndNoVerdict(unittest.TestCase):
    """`#389` — the standings room, and the reason it is not a standings table.

    `#383` rejected a League room because "a standings table serves none of the owner's rule".
    What makes this one worth a click is the pair of orderings: a team can be 8th by wins and
    1st by points scored, and Sleeper's own screen never says so. These tests guard the pair
    and guard the silence around it -- the page must state both numbers and must not grade
    them, because grading needs a magnitude nobody has argued for (`#56`).
    """

    @classmethod
    def setUpClass(cls):
        cls.lgu = _load("r7_league_t", R7 / "build_league.py")
        cls.fx = json.loads(pathlib.Path(cls.lgu.LOUD).read_text())
        cls.page = cls.lgu.build(cls.fx)
        cls.quiet_fx = json.loads(pathlib.Path(cls.lgu.QUIET).read_text())
        cls.quiet = cls.lgu.build(cls.quiet_fx)

    @staticmethod
    def _rows(page):
        return re.findall(r'<tr class="trow( me)?">(.*?)</tr>', page, flags=re.S)

    def test_my_row_states_BOTH_orderings_in_words(self):
        """The one claim this room adds. A sentence, not two more columns to decode."""
        mine = next(r for r in self.fx["standings"] if r["mine"])
        self.assertNotEqual(mine["rank_by_wins"], mine["rank_by_points"],
                            "the fixture's own row no longer diverges, so this page would "
                            "demonstrate nothing -- see make_league_fixture.py's guard")
        want = (f'You are <b>{self.lgu.ordinal(mine["rank_by_wins"])} by wins</b> and '
                f'<b>{self.lgu.ordinal(mine["rank_by_points"])} by points scored</b>.')
        self.assertIn(want, self.page)

    #: Words that would turn a measurement into a grade. The page may place the two ranks; it
    #: may not tell the owner what they mean about a team.
    VERDICTS = ("unlucky", "lucky", "deserved", "overachiev", "underachiev", "overperform",
                "underperform", "better team", "worse team")

    def test_the_page_grades_nobody(self):
        """`#56`: a bound is not a threshold, and "how many places apart is unlucky" is exactly
        the magnitude this project refuses to invent. The two ranks sit side by side and the
        reader draws the conclusion.

        IF A LEGITIMATE MENTION IS EVER NEEDED -- a footnote explaining that the page declines
        to judge -- restructure the claim rather than weakening this guard. A page that can say
        "unlucky" once can say it about a team.
        """
        for name, page in (("league", self.page), ("league_nogames", self.quiet)):
            visible = re.sub(r"<(script|style)\b.*?</\1>", "", page, flags=re.S | re.I)
            for word in self.VERDICTS:
                self.assertNotIn(word, visible.lower(),
                                 f"{name} grades a team with {word!r}; this room states two "
                                 f"orderings and draws no conclusion from them")

    def test_teams_level_on_wins_SHARE_a_rank_while_the_table_separates_them(self):
        """The case a reader would otherwise read as an off-by-one, and the case that proves
        `rank_by_wins` is not quietly the table's own order."""
        rows = self._rows(self.page)
        self.assertGreater(len(rows), 2)
        by_wins = [re.findall(r'<td class="rk">([^<]*)</td>', body) for _me, body in rows]
        ranks = [cells[0] for cells in by_wins if len(cells) == 2]
        dupes = [r for r in set(ranks) if ranks.count(r) > 1]
        self.assertTrue(dupes, "no two rows share a `By wins` rank, so the shared-rank case "
                               "this page's footer explains is not on the page")
        # ...and the two tied rows are NOT adjacent-equal in the table's own ordering: the
        # table separated them by points, which is the whole reason the column is needed.
        tied = [i for i, r in enumerate(ranks) if r == dupes[0]]
        pts = [re.findall(r'<td class="pts">([^<]*)</td>', rows[i][1])[0] for i in tied]
        self.assertNotEqual(pts[0], pts[1], "the tied rows also carry identical points, so the "
                                            "table's own tiebreak is not demonstrated")

    def test_a_roster_with_no_record_is_neither_ranked_nor_zeroed(self):
        """`#187`'s central case, and the one `team_standings`' own docstring records shipping:
        a league whose rosters carried no settings rendered the confident claim "No games played
        yet this season (0-0 across the board)" out of data that was never there."""
        blank = [r for r in self.fx["standings"] if r["wins"] is None]
        self.assertTrue(blank, "the fixture no longer contains a roster with no record")
        self.assertIn("No record reported", self.page)
        for row in self._rows(self.page):
            if "No record reported" in row[1]:
                self.assertIn('class="absent"', row[1],
                              "the absence does not carry its reason")
                # THE TITLE IS STRIPPED BEFORE THE CHECK, and the first draft did not strip
                # it, so it failed on the reason's own sentence -- "which is not the same fact
                # as a team that has played and stands at 0-0-0". That is now the SIXTH time a
                # text guard here has been defeated by this repo's style of naming what it
                # refuses (`#351` twice, `#383`, `#387` three times). The rule it keeps
                # teaching: ask whether the claim is ASSERTED, not whether the words occur. A
                # title attribute is the explanation; the cell's visible text is the claim.
                visible = re.sub(r'\stitle="[^"]*"', "", row[1])
                self.assertNotIn("0-0", visible,
                                 "the row states a record of zeroes for a roster that reports "
                                 "no record at all")
                break
        else:
            self.fail("no row carries the no-record statement")

    def test_the_absence_says_a_missing_record_is_NOT_a_record_of_zero(self):
        """The reason itself has to make the distinction, or the words are decoration."""
        self.assertIn("0-0-0", self.lgu.NO_RECORD_REASON)
        self.assertIn("not the same fact", self.lgu.NO_RECORD_REASON)

    def test_the_footer_travels_with_the_table_it_describes(self):
        """Found by looking at the second page. The footer explains the two rank columns and
        names the measured field they leave out; on the no-standings page there were no columns
        for it to be about -- prose describing a surface that is not rendered, which is `#366`'s
        family with the arrow reversed. Every gate was green on it."""
        self.assertIn('<p class="lfoot">', self.page)
        self.assertNotIn('<p class="lfoot">', self.quiet)

    def test_the_no_standings_page_carries_the_PRODUCERS_reason_verbatim(self):
        """`#187`: the reason is the producer's, never one the page invents. And it must keep
        the two causes apart rather than picking the cheerful one."""
        why = self.quiet_fx["standings_why"]
        self.assertTrue(why)
        self.assertIn("before the season scored a game", why)
        self.assertIn("dropped the settings block", why)
        self.assertIn(why, self.quiet)

    def test_points_against_is_measured_and_deliberately_not_a_column(self):
        """The owner's rule: "I dont need all the variables". `team_standings` returns points
        against and this page leaves it out -- so no row may carry one."""
        pa = [r["points_against"] for r in self.fx["standings"]
              if r.get("points_against") is not None]
        pf = {f'{r["points_for"]:.1f}' for r in self.fx["standings"]
              if r.get("points_for") is not None}
        self.assertTrue(pa, "the fixture reports no points against, so this guard is vacuous")
        shown = {f"{v:.1f}" for v in pa} - pf      # a PA that equals some PF proves nothing
        self.assertTrue(shown, "every points-against value coincides with a points-for value; "
                               "this fixture cannot distinguish the two columns")
        body = self.page.split("<tbody>", 1)[1]
        for value in sorted(shown):
            self.assertNotIn(value, body, f"points against ({value}) reached the table")

    def test_the_marked_row_FOLLOWS_the_producers_flag(self):
        """`#338`/`#126`: the page does not decide which row is the reader's. Moving the flag
        moves the mark, which is the only way to tell "reads the flag" from "happens to agree
        with it" on a fixture where one row is already correct."""
        rows = self.fx["standings"]
        moved = [dict(r, mine=(i == len(rows) - 1)) for i, r in enumerate(rows)]
        page = self.lgu.build(dict(self.fx, standings=moved))
        marked = re.findall(r'<tr class="trow me"><th scope="row">([^<]*)</th>', page)
        self.assertEqual([moved[-1]["team"]], marked)

    def test_an_unflagged_table_still_renders_and_says_why(self):
        """`#389`'s asymmetry, on the page: who is top of the league is a fact about the
        league, so an unresolved owner costs this room one highlight, not the table."""
        none_mine = [dict(r, mine=False) for r in self.fx["standings"]]
        why = "this server does not know which Sleeper user you are"
        page = self.lgu.build(dict(self.fx, standings=none_mine,
                                   _provenance={"why": {"whose_roster": why}}))
        self.assertIn("<tbody>", page, "the table vanished with the flag")
        self.assertNotIn('class="trow me"', page)
        self.assertIn(why, page)

    def test_the_ordinal_gets_the_teens_right(self):
        """11th, not 11st. The case a naive `n % 10` fails, and a twelve-team league reaches
        it on its last three rows."""
        got = [self.lgu.ordinal(n) for n in (1, 2, 3, 4, 11, 12, 13, 21, 22, 23, 111, 112)]
        self.assertEqual(["1st", "2nd", "3rd", "4th", "11th", "12th", "13th",
                          "21st", "22nd", "23rd", "111th", "112th"], got)

    def test_the_stylesheet_actually_ships_in_the_page(self):
        """`#381`: the Roster room's entire sheet was gated and never shipped."""
        self.lgu.assert_sheet_ships(self.page, self.lgu.css())
        self.lgu.assert_sheet_ships(self.quiet, self.lgu.css())

    def test_no_class_this_page_styles_is_already_claimed_by_the_shared_sheet(self):
        """`#381`: five of the Roster room's names collided with UNSCOPED shared rules."""
        self.lgu.assert_no_class_is_already_claimed(self.lgu.css())


class TheServerOffersTheLeagueRoomItActuallyHas(unittest.TestCase):
    """`#365`: a mockup may carry a tab that goes nowhere, a served page may not."""

    @classmethod
    def setUpClass(cls):
        import server
        cls.server = server

    def test_league_is_served_and_is_not_marked_unbuilt(self):
        self.assertIn("League", self.server.SERVED_ROOMS)
        self.assertNotIn("League", self.server.UNBUILT_ROOMS)

    def test_the_tab_points_at_a_route_this_server_has(self):
        """The partition is derived, so the real risk is the other half: a room named as served
        with no route behind it, which renders a lit tab leading to a 404."""
        paths = {r.path for r in self.server.app.routes}
        for label in self.server.SERVED_ROOMS:
            href = self.server._room_href("{league_id}")(label)
            self.assertIn(href, paths, f"{label} is marked served and has no route")

    def test_the_league_room_handler_did_not_shadow_the_dashboard(self):
        """`league_room`, not `league`. Rebinding the name would have replaced the route at
        `/league/{league_id}` with the room, and nothing imports-clean would have said so."""
        import starlette.routing as _r
        by_path = {rt.path: rt for rt in self.server.app.routes if isinstance(rt, _r.Route)}
        self.assertIs(by_path["/league/{league_id}"].endpoint, self.server.league)
        self.assertIs(by_path["/league/{league_id}/league"].endpoint, self.server.league_room)


class ARecordHasTHREEStatesOnThePageNotTwo(unittest.TestCase):
    """`#391` — reported whole, reported without ties, and not reported at all.

    `#389`'s fixture had two of these because two were the branches I thought of, and that is
    precisely why nothing caught the defect: the room used `has_record` (which demands `ties`)
    as its display gate, so a league reporting no ties had its entire table refused. A fixture
    built from the branches you enumerated cannot find the one you did not.
    """

    @classmethod
    def setUpClass(cls):
        cls.lgu = _load("r7_league_t3", R7 / "build_league.py")
        cls.fx = json.loads(pathlib.Path(cls.lgu.LOUD).read_text())
        cls.page = cls.lgu.build(cls.fx)

    def _row_for(self, team):
        for m in re.finditer(r'<tr class="trow( me)?">(.*?)</tr>', self.page, flags=re.S):
            if f'scope="row">{team}<' in m.group(2):
                return m.group(2)
        self.fail(f"no row for {team}")

    def test_the_fixture_carries_all_three_states(self):
        """Non-vacuity. Without this, every assertion below passes on a fixture that stopped
        containing the case -- `#352`'s rule, and the exact way this defect hid."""
        import league_standings as L
        rows = self.fx["standings"]
        whole = [r for r in rows if L.has_record(r)]
        partial = [r for r in rows if L.has_displayable_record(r) and not L.has_record(r)]
        none = [r for r in rows if not L.has_displayable_record(r)]
        self.assertTrue(whole and partial and none,
                        f"states present: whole={len(whole)} partial={len(partial)} "
                        f"none={len(none)} -- all three are required")

    def test_a_record_without_ties_STAYS_in_the_table_and_is_ranked(self):
        import league_standings as L
        partial = next(r for r in self.fx["standings"]
                       if L.has_displayable_record(r) and not L.has_record(r))
        row = self._row_for(partial["team"])
        self.assertNotIn("No record reported", row,
                         "a roster reporting wins and losses was written off as having none")
        self.assertIn('class="rk"', row, "it was shown but not ranked")
        self.assertIn(f'{partial["wins"]}-{partial["losses"]}', row)

    def test_an_unreported_tie_count_is_an_absence_not_a_zero(self):
        """`#187`, and the repair's own trap: fixing "refused the table" by printing `-0`
        would trade one fabrication for another."""
        import league_standings as L
        partial = next(r for r in self.fx["standings"]
                       if L.has_displayable_record(r) and not L.has_record(r))
        row = self._row_for(partial["team"])
        rec = re.search(r'<td class="rec">(.*?)</td>', row, flags=re.S).group(1)
        self.assertIn('class="absent"', rec, "the missing tie count carries no reason")
        self.assertNotIn(f'{partial["wins"]}-{partial["losses"]}-0', rec,
                         "a tie count nobody reported was printed as 0")
        self.assertIn("different facts", self.lgu.NO_TIES_REASON)

    def test_the_record_spelling_has_ONE_home(self):
        """The card and the table both state my record; two spellings is how they come to
        disagree about one roster (`#126`)."""
        mine = next(r for r in self.fx["standings"] if r["mine"])
        spelled = self.lgu.record_text(mine)
        self.assertIn(f'<span class="myrec">{spelled}</span>', self.page)
        self.assertIn(f'<td class="rec">{spelled}</td>', self._row_for(mine["team"]))


class TheDraftRoomPlacesTheEnginesVerdictAndWithholdsWhatIsWithheld(unittest.TestCase):
    """`#397` — the fourth room, and the one the owner's standing rule was written about.

    The rule asks for "clean who, why, and other valid options, at what cost ... not taking the
    engine's #1 isn't inherently wrong". **The engine already computes that last clause**:
    `pick_synthesis.NECESSITY_BASELINE` is 50.0 under the comment `"close call" / multiple
    legitimate paths`, and `_necessity_label` bands it as CLOSE CALL. So unlike the Matchup
    room, which has to say the clause in prose beside a list of costs, this page PLACES a
    measured verdict per candidate (`#338`).
    """

    @classmethod
    def setUpClass(cls):
        cls.drf = _load("r7_draft_t", R7 / "build_draft.py")
        cls.fx = json.loads(pathlib.Path(cls.drf.LOUD).read_text())
        cls.page = cls.drf.build(cls.fx)
        cls.none_fx = json.loads(pathlib.Path(cls.drf.QUIET).read_text())
        cls.none = cls.drf.build(cls.none_fx)
        cls.board = cls.fx["draft_board"]

    # ---- the non-negotiable --------------------------------------------------------------
    def test_the_page_says_WHEN_the_picks_were_pulled(self):
        """`app.py:5500` records the cost of not saying it: "Opening a draft already in round 4
        showed round 1, with every drafted player still on the board as a candidate ... Nothing
        said the picks had not been pulled; the board said the opposite." A stale draft board is
        worse than no draft board, because it offers players who are gone."""
        self.assertIn("picks made,", self.page)
        self.assertRegex(self.page, r"pulled \d+[ms] ago")

    def test_the_age_is_the_PRODUCERS_not_the_renders(self):
        """`#338`, and this one shipped a visible defect before it was caught: the builder
        called `age_seconds(pulled_at)` itself, and against the fixture's fixed clock the page
        rendered **"pulled 535339m ago"** -- a year, on picks ninety seconds old."""
        import ast
        src = pathlib.Path(R7 / "build_draft.py").read_text()
        called = {n.func.attr for n in ast.walk(ast.parse(src))
                  if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)}
        self.assertNotIn("age_seconds", called,
                         "the page derives the age again; it is the producer's measurement")
        self.assertIsNotNone(self.board.get("picks_age_seconds"),
                             "the producer no longer measures the age")

    def test_picks_with_no_age_say_so_rather_than_rendering_nothing(self):
        page = self.drf.build(dict(self.fx, draft_board=dict(self.board,
                                                             picks_age_seconds=None)))
        self.assertIn('class="absent"', page.split('class="cage"')[1][:400])
        self.assertNotIn("pulled  ago", page)

    # ---- the withholding rule ------------------------------------------------------------
    def test_no_withheld_quantity_reaches_the_page(self):
        """`pick_synthesis.withheld_fields()` currently holds `survival_probability`,
        `opportunity_cost` and `expected_value_of_waiting`: the estimate "lost to a constant
        predictor on two independent arms". The rule is that such a quantity must not reach a
        person "as itself or as a delta of itself", and four surfaces have already leaked the
        family -- one printed the deltas directly beneath the block saying it was withheld."""
        self.drf.assert_no_withheld_quantity_is_on_the_page(self.page, self.board)
        self.drf.assert_no_withheld_quantity_is_on_the_page(self.none, None)

    def test_the_page_names_what_it_withholds_in_the_ENGINES_words(self):
        """`WITHHELD_REASON` exists so four surfaces do not keep hand-copied sentences that go
        stale the day `SURVIVAL_IS_CALIBRATED` flips (`#126`).

        BOTH STATES ASSERT SOMETHING. The first draft skipped when nothing was withheld, and
        `skip_gates` was right to fire on it: a skip is a test that does not run, and the
        calibrated case has a real claim available -- there is then no block at all, because a
        page explaining an omission it is not making would be prose about nothing (`#389`).
        """
        import pick_synthesis as ps
        fields = ps.withheld_fields()
        if not fields:
            self.assertNotIn('class="wheld"', self.page,
                             "survival is calibrated and the page still says it is withheld")
            return
        self.assertIn(esc_text(ps.WITHHELD_REASON), self.page)
        for field in fields:
            self.assertIn(field, self.page, "the page hides a field without naming it")

    def test_the_withheld_block_is_absent_from_a_page_with_no_board(self):
        """`#389`'s lesson, applied before it could repeat: prose describing a surface that is
        not rendered. There are no candidates to withhold anything about."""
        self.assertNotIn('class="wheld"', self.none)
        self.assertNotIn('class="dfoot"', self.none)

    # ---- the owner's rule ----------------------------------------------------------------
    def test_every_option_carries_the_ENGINES_OWN_verdict_verbatim(self):
        labels = {c["necessity_label"] for c in self.board["candidates"]}
        self.assertGreater(len(labels), 1,
                           "this fixture's candidates all share one label, so the page cannot "
                           "demonstrate that the engine distinguishes them")
        shown = set(re.findall(r'<td class="overdict">([^<]*)</td>', self.page))
        self.assertTrue(shown <= labels, f"the page invented a verdict: {shown - labels}")
        self.assertIn(self.board["candidates"][0]["necessity_label"], self.page)

    def test_the_page_shows_a_HANDFUL_of_options_not_the_whole_board(self):
        """"I dont need all the variables, i dont need every everything." Forty-seven priced
        candidates; the rule asks for other valid OPTIONS, not for the board."""
        rows = re.findall(r'<td class="ocost">', self.page)
        self.assertEqual(self.drf.ALTERNATIVES, len(rows))
        self.assertGreater(len(self.board["candidates"]), len(rows) * 3,
                           "the fixture is too small to show that the page narrows")

    def test_a_cost_is_a_difference_in_the_value_the_board_RANKS_by(self):
        cands = self.board["candidates"]
        leader, second = cands[0], cands[1]
        want = leader["team_acquisition_value"] - second["team_acquisition_value"]
        self.assertAlmostEqual(want, self.drf.cost_of(leader, second), places=9)
        self.assertIn(f'{want:.1f}', self.page)

    def test_an_unpriced_option_has_NO_cost_rather_than_a_cost_of_zero(self):
        """`#346`: an unpriced player is not worth zero. Costed at 0 he would read as the
        cheapest option on the page -- free, and therefore the obvious alternative."""
        leader = dict(self.board["candidates"][0])
        self.assertIsNone(self.drf.cost_of(leader, {"team_acquisition_value": None}))
        rigged = [leader] + [dict(c, team_acquisition_value=None)
                             for c in self.board["candidates"][1:3]]
        page = self.drf.build(dict(self.fx, draft_board=dict(self.board, candidates=rigged)))
        cells = re.findall(r'<td class="ocost">(.*?)</td>', page, flags=re.S)
        self.assertTrue(all('class="absent"' in c for c in cells), cells)
        self.assertNotIn(">0.0<", page)

    # ---- absences ------------------------------------------------------------------------
    def test_no_board_renders_the_PRODUCERS_reason_not_an_invented_one(self):
        why = self.none_fx["draft_board_why"]
        self.assertTrue(why)
        self.assertIn(esc_text(why), self.none)

    def test_a_short_pick_order_is_stated_rather_than_silently_used(self):
        """`#396`'s third state. Some drafter maps to no roster, so every wait on the page is
        shorter than the real one, and a board that used it silently would be confidently
        wrong about whose turn comes when."""
        caveat = "3 of this draft's 12 drafters map to no roster in this league"
        page = self.drf.build(dict(self.fx, draft_board=dict(self.board, order_caveat=caveat)))
        self.assertIn(caveat, page)
        self.assertNotIn(caveat, self.page, "the clean fixture carries a caveat")


class TheConnectionsPanelNamesWhatAReaderCanActuallySet(unittest.TestCase):
    """`#417` and `#416`, which are one defect at two sites: a panel naming things by a spelling
    nobody outside the code can act on, and a chair state styled as an approval it did not earn.

    NEITHER WAS FOUND BY A GATE. Both came from reading the rendered page, which is now sixteen
    of sixteen for the rooms and holds for the panels too.
    """

    @classmethod
    def setUpClass(cls):
        cls.page = _pages()["landing"]
        cls.landing = _load("r7_landing", R7 / "build_landing.py")

    def _one_provider_table(self):
        """One key configured, no saved choice: every chair is DEALT and every chair is
        reachable, which is the state the three-way distinction has to survive."""
        import bot_config
        import providers
        table = bot_config.routing_table([providers.ids()[0]])
        dealt = [c for c in table["chairs"] if c["source"] == "dealt"]
        self.assertEqual(len(table["chairs"]), len(dealt),
                         "no chair was dealt, so this fixture cannot show the middle state")
        return table

    def test_every_provider_is_named_by_the_variable_a_person_can_export(self):
        """`#417`. `key_field` is `anthropic` and nothing accepts it: you cannot export it, and
        `save_parsed_keys_to_env` writes `ANTHROPIC_API_KEY`. The panel printed the former while
        `app.py`'s own key-entry help built its example from the latter -- two surfaces naming one
        credential differently, and this was the one a reader could not act on."""
        import providers
        self.assertTrue(providers.ids(), "no provider is registered, so this proves nothing")
        for pid in providers.ids():
            p = providers.get(pid)
            if not p.env_var:
                continue
            with self.subTest(provider=pid):
                self.assertIn(f'<code class="ckey">{p.env_var}</code>', self.page)
                self.assertNotIn(f'<code class="ckey">{p.key_field}</code>', self.page,
                                 f"{pid} is named by its key_field, which nothing accepts")

    def test_a_dealt_chair_does_not_wear_the_tick_a_chosen_chair_wears(self):
        """`#416`, found by reading the page: a dealt chair first came out in `cstate on`, the
        same green check a CONFIGURED CREDENTIAL wears -- directly above `ASSIGNMENT_RULE`, whose
        whole job is to say the assignment is arbitrary and "not a claim that any family suits any
        chair better". That is `#368` in CSS: the state crossed the boundary and its meaning did
        not. All three states are asserted by count, so collapsing any two fails here."""
        table = self._one_provider_table()
        n = len(table["chairs"])
        dealt = self.landing.routing_rows(table)
        self.assertEqual(0, dealt.count("cstate on"),
                         "a dealt chair wears the tick that means the owner chose it")
        self.assertEqual(0, dealt.count("cstate no"),
                         "a reachable chair is shown as having no key")

        chosen = self.landing.routing_rows(
            dict(table, chairs=[dict(c, source="chosen") for c in table["chairs"]]))
        self.assertEqual(n, chosen.count("cstate on"),
                         "a chosen chair does not wear the tick, so the distinction is lost the "
                         "other way and nothing on the page says the owner decided it")

        unreachable = self.landing.routing_rows(
            dict(table, chairs=[dict(c, reachable=False) for c in table["chairs"]]))
        self.assertEqual(n, unreachable.count("cstate no"))
        self.assertEqual(0, unreachable.count("cstate on"))

    def test_the_rule_and_the_independence_caption_are_both_on_the_page(self):
        """`#402` reopened at a second consumer. The served panel has to print both producer
        notes, or the chairs render as a bare "Provider - Model" on THIS surface while the
        Streamlit one is honest -- the exact silence `#402` closed.

        Asked as a RELATION -- exactly one of the three captions the producer can emit is on the
        page -- rather than against the caption for one `available` set. The first draft asserted
        the one-provider caption and passed only because the fixture happens to configure exactly
        one credential; it stated no such dependency, so a second credential in the fixture would
        have failed it for a reason the message could not explain. This form needs no copy of the
        page's credential-to-provider crossing, and it fails on BOTH sides: a page printing none
        of them, and a page printing a second hardcoded one.
        """
        import bot_config
        import providers
        ids = list(providers.ids())
        captions = {bot_config.routing_table(av)["voices_note"]
                    for av in (ids[:1], ids[:2], ids)}
        self.assertEqual(3, len(captions), "the producer no longer distinguishes three states, "
                                           "so this test cannot tell them apart either")
        present = sorted(c for c in captions if esc_text(c) in self.page)
        self.assertEqual(1, len(present),
                         f"the page carries {len(present)} of the three independence captions, "
                         f"not exactly one: {present}")
        self.assertIn(esc_text(bot_config.ASSIGNMENT_RULE), self.page,
                      "the rule itself is not on the served panel, so the chairs are shown with "
                      "no statement that the order is arbitrary (`#402`)")


def _has_browser() -> bool:
    """Both halves. `playwright` importable is not the same question as a browser existing, and
    this container has had each without the other (`#299`)."""
    import browser_binary
    if not browser_binary.find_chromium():
        return False
    try:
        import playwright  # noqa: F401
    except ImportError:
        return False
    return True


def _committed_pages():
    """Every committed round-7 page, DERIVED (`#445`).

    THE TWO GEOMETRY GATES BELOW USED TO HAND-LIST THESE. `NoPageCLIPSAFactItChoseToShow`
    named eight and `ATHUMBCanReachEveryReason` five, against TWENTY on disk -- so twelve
    pages, every empty-state variant among them, were never measured. An empty-state page is
    exactly where `#409` found a defect ("an empty-state page that rendered its entire reason
    as an em dash"), and `#440`, `#444` and `#444b` each added pages that no geometry gate
    looked at. A list of places to check is the thing this repo keeps finding rotted; the
    directory cannot rot.

    Sorted so a subTest name is stable, and the empty list is a failure rather than a pass --
    a gate that measured nothing would report green.
    """
    names = sorted(path.stem for path in R7.glob("*.html"))
    assert names, f"no committed pages under {R7}; the gates below would measure nothing"
    return tuple(names)


@unittest.skipUnless(_has_browser(), "no chromium: a page cannot be RENDERED to measure it")
class NoPageCLIPSAFactItChoseToShow(unittest.TestCase):
    """`#421`, and it is the first test in this repo that measures GEOMETRY rather than markup.

    `CLAUDE.md` says every defect found since `#362` was found by looking at a rendered page and
    that 4,600 tests found none of them. This one was no different: `routing_rows` emitted
    correct markup, every class it uses was styled, the page contract held, all twelve gates were
    green -- and "Moderator / Executive Synthesizer", the longest chair label, starved the value
    column beside it down to 15px for a value needing 44. "Claude - --" wrapped to three lines
    and was clipped to a stacked "C...". The chair whose provider matters most, because the
    Moderator writes the verdict, on a panel whose only job is to say who answers for each chair.

    THE RULE IS DERIVED, NOT A LIST OF PLACES TO CHECK. An element whose content is wider than
    its box is only a DEFECT where the box actually clips -- `overflow-x` of hidden, clip, auto or
    scroll. The same page has five elements wider than their boxes at `overflow-x: visible`: the
    room nav, the header, a section rule, the crest and a form. Nothing is lost in those; the
    content simply paints past the padding box, which is ordinary. Measured before this rule was
    written, so the distinction is an observation rather than an excuse for the exceptions.

    IT TREATS AN HONEST ELLIPSIS AS A DEFECT TOO, deliberately. Measured by lengthening a pinned
    model to 58 characters: with `white-space:nowrap` the value stays on ONE line and is cut at
    243px of the 439 it needs, with an ellipsis to say so; without it, it wraps to two lines and
    `overflow:hidden` deletes the second with nothing to mark the loss. The nowrap is therefore
    doing real work -- it turns a silent truncation into a visible one, which is `#187` at the
    style layer -- and a page in that state would still FAIL here, because on these panels the
    clipped value IS the answer the panel exists to give. The ellipsis protects the reader; this
    test tells the developer.

    THE CSS IS SHARED BY EVERY ROUND-7 PAGE. The one-line grid change that fixed this
    regenerated every committed file, which `PagesRebuildIdentically` caught when only the
    two landing pages had been rebuilt.

    `#445` CORRECTED THREE NUMBERS HERE AND ADDED AN AXIS. This said "all eight are clean"
    and "all FOURTEEN committed files", and hand-listed eight page names -- against TWENTY
    on disk. Twelve went unmeasured, every empty-state variant among them, which is where
    `#409` found a defect. The counts are GONE rather than updated: a number in prose is the
    thing that rots, and `PAGES` is derived now, so there is nothing left to restate.

    AND IT MEASURED ONE VIEWPORT. At 1280 all twenty are clean and were while this ran on
    eight. At 390 the bye ledger clipped 3px, on the dashboard AND on `dashboard_quiet` --
    one page this checked and one it did not -- because `.barcell`'s `min-width:110px` is
    36% of the 306px its padded container leaves. A phone is the width `start.bat -Lan`
    exists to serve (`#428`), so it is measured here too.
    """

    #: DERIVED, never listed (`#445`). See `_committed_pages`.
    PAGES = _committed_pages()

    #: Desktop, and the width `#428` found absences failing at. A page must keep its facts
    #: at both; a fix for one may not clip the other.
    VIEWPORTS = ((1280, 1000), (390, 844))

    PROBE = """() => {
        const out = [];
        document.querySelectorAll('*').forEach(e => {
          const st = getComputedStyle(e);
          if (!['hidden', 'clip', 'auto', 'scroll'].includes(st.overflowX)) return;
          if (e.scrollWidth > e.clientWidth + 1 && e.clientWidth > 0) {
            out.push(`${e.tagName}.${e.className}`.slice(0, 60) +
                     ` needs ${e.scrollWidth} has ${e.clientWidth}: "` +
                     e.textContent.replace(/\\s+/g, ' ').trim().slice(0, 40) + '"');
          }
        });
        return [...new Set(out)];
    }"""

    @classmethod
    def setUpClass(cls):
        import browser_binary
        from playwright.sync_api import sync_playwright
        cls.found = {}
        cls.counted = 0
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=browser_binary.find_chromium(),
                                         args=["--no-sandbox"])
            for width, height in cls.VIEWPORTS:
                page = browser.new_page(viewport={"width": width, "height": height})
                for name in cls.PAGES:
                    path = R7 / f"{name}.html"
                    if not path.exists():
                        cls.found[(name, width)] = [f"{path} does not exist"]
                        continue
                    page.goto(f"file://{path}")
                    cls.found[(name, width)] = page.evaluate(cls.PROBE)
                    cls.counted += page.evaluate("() => document.querySelectorAll('*').length")
                page.close()
            browser.close()

    def test_the_probe_actually_walked_the_pages(self):
        """Non-vacuity: a probe that matched nothing would make the check below pass on anything,
        which is how a rendering test goes quietly green (`#299` skipped six and reported OK)."""
        expected = {(name, w) for name in self.PAGES for w, _h in self.VIEWPORTS}
        self.assertEqual(expected, set(self.found), "a page was not loaded at every width")
        self.assertGreater(self.counted, 1000,
                           f"only {self.counted} elements across {len(self.PAGES)} pages; the "
                           f"probe is reading empty documents")

    def test_it_measures_every_committed_page(self):
        """`#445`. The hand-written list named eight of twenty; this is why it cannot again.

        Asserted against the DIRECTORY, not a count, so adding a page adds coverage with
        nothing to remember, and a page deleted cannot leave a dead name behind.
        """
        on_disk = {path.stem for path in R7.glob("*.html")}
        self.assertEqual(on_disk, set(self.PAGES))
        self.assertGreater(len(on_disk), 8,
                           "fewer pages than the list this replaced; the glob is reading the "
                           "wrong directory")

    def test_no_element_clips_its_own_content(self):
        for (name, width), hits in sorted(self.found.items()):
            with self.subTest(page=name, width=width):
                self.assertEqual([], hits,
                                 f"{name}.html clips content it chose to show at {width}px; the "
                                 f"box hides what overflows it, so a reader loses the value "
                                 f"entirely")


class NoReasonCanWidenThePageItExplains(unittest.TestCase):
    """`#453`. A REASON THAT PUSHES THE PAGE SIDEWAYS WHEN IT APPEARS.

    MEASURED on a phone: tapping one absence in the matchup room took the document from 390px
    to 1614px, and the revealed sentence itself was 1515px wide. `#429`'s reveal is
    `content: " " attr(title)` with `max-width:100%`, and `max-width` resolved against a parent
    that had ALREADY grown -- because a flex item defaults to `min-width:auto`, which forbids
    shrinking below its own content. `.mup .vl` was the one flex item on any committed page
    holding a titled absence without `min-width:0`, and that sheet already knew the rule:
    `.onm`, `.side` and `ul.plist` all carried it.

    THIS IS THE SCAN THAT FOUND IT, KEPT. It is not a list of places to check: it walks every
    absence on every committed page up to the nearest flex container and reports any ancestor
    that both refuses to shrink and has no `min-width` floor. The repair put `min-width:0` on
    one declaration; this is what says so the day another cell grows one.

    IT WALKS EVERY ABSENCE AND NOT ONLY THE TITLED ONES, AND MUTATION IS WHY. The first
    version selected `.absent[title]`, which reads as the tighter rule -- only a titled cell
    has anything to reveal, so only a titled cell can widen the page. Restoring
    `flex:0 0 auto` on `.mup .vl` then SURVIVED: `#453` had just lifted every unpriced cell in
    that column, so none of them carried a title any more and the gate was no longer watching
    the cell it was written for. Whether a cell is titled is a property of THIS fixture --
    lift a reason only when it repeats, and a page where exactly one player is unpriced puts
    the title straight back. A cell that can ever hold a reason must be able to shrink, so the
    gate measures the cell, not today's contents of it.

    WHY IT IS NOT FOLDED INTO THE CLIPPING GATE. That gate measures the page AT REST, and at
    rest nothing here is wrong -- the reveal exists only under `:focus` inside `hover: none`,
    a state no at-rest probe enters. `#453` measured six candidate CSS fixes and the defect
    survived four of them, so a gate that cannot enter the state cannot defend the fix.
    """

    PAGES = _committed_pages()

    PROBE = """() => {
        const out = [];
        for (const e of document.querySelectorAll('.absent, .currency')) {
          for (let n = e.parentElement; n && n !== document.body; n = n.parentElement) {
            const par = n.parentElement;
            if (!par) break;
            const pd = getComputedStyle(par).display;
            if (pd !== 'flex' && pd !== 'inline-flex') continue;
            const cs = getComputedStyle(n);
            if (cs.flexShrink === '0' && cs.minWidth === 'auto') {
              out.push(`${n.tagName}.${n.className}`.slice(0, 48) +
                       ` holds an absence and cannot shrink below its content`);
            }
          }
        }
        return [...new Set(out)];
    }"""

    @classmethod
    def setUpClass(cls):
        import browser_binary
        from playwright.sync_api import sync_playwright
        cls.found, cls.probed = {}, 0
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=browser_binary.find_chromium(),
                                         args=["--no-sandbox"])
            try:
                # A TOUCH CONTEXT, because `hover: none` is where the reveal lives at all.
                page = browser.new_context(**dict(pw.devices["iPhone 13"])).new_page()
                for name in cls.PAGES:
                    page.goto(f"file://{R7 / (name + '.html')}")
                    cls.found[name] = page.evaluate(cls.PROBE)
                    cls.probed += page.evaluate(
                        "() => document.querySelectorAll('.absent,.currency').length")
            finally:
                browser.close()

    def test_the_probe_actually_found_absences_to_walk(self):
        """Non-vacuity: a selector that matched nothing would pass this gate on any page."""
        self.assertEqual(set(self.PAGES), set(self.found))
        self.assertGreater(self.probed, 20,
                           f"only {self.probed} absences across {len(self.PAGES)} pages; the "
                           f"probe is reading the wrong documents")

    def test_no_titled_reason_sits_in_a_cell_that_cannot_shrink(self):
        for name, hits in sorted(self.found.items()):
            with self.subTest(page=name):
                self.assertEqual([], hits,
                                 f"{name}.html: revealing this reason on a phone widens the "
                                 f"page instead of wrapping inside it")


class ThePagesANSWERIsOnTheFirstPhoneScreen(unittest.TestCase):
    """`#454`. `#369` WROTE THE RIGHT RULE AND THEN FIXED THE ORDER.

    Side by side, a reader takes both rails in at once and DOM order does not matter. Stacked,
    DOM order IS reading order, so `#369` reordered them at narrow widths: `rail-main` first,
    `rail-left` second. That is correct on the page it was measured against -- the SYNCED front
    door, where `rail-main` is the league list -- and it is a FIXED order, so it carried over
    to the page where the answer is in the other rail.

    MEASURED on the unsynced front door at 390x844, before the repair: the page is 2458px, and
    the username field -- the only action a new user can take, on their first ever screen of
    this app -- sat at **y=1977**, behind a headline saying there are no leagues and a 1186px
    inventory of what is already on disk. At 1280 the same field is at y=234.

    THE RULE IS NOW THE PAGE'S TO STATE. `.shell.answer-left` says which rail holds the answer;
    the stacking rule reads it. That is one rule with an input, not two layout rules -- and it
    is the page that knows, because the same builder renders both states.

    WHY THIS MEASURES THE ANSWER AND NOT "ANY CONTROL". The first version of this scan compared
    every control's position at 1280 against its position at 390 and failed the SYNCED page: a
    phone screen is shorter than a desktop one and the layout stacks, so content legitimately
    moves down. A rule that forbids that forbids stacking. What must not move down is the thing
    the page exists to let you do.

    AND IT DERIVES WHICH RAIL THAT IS RATHER THAN ASKING THE PAGE. MUTATION IS WHY. The first
    version read `shell.classList.contains('answer-left')` -- the same class the CSS reads --
    so removing that class from the markup, **which is the defect itself**, left the gate
    concluding the answer was in `rail-main`, finding `rail-main` ordered first, and passing
    while the username field went back to y=1977. A gate that asks the page under test which
    answer to expect is satisfied by any consistent lie.

    The independent signal is `.verdict.empty`: the empty-state block, which the builder emits
    for its own reason and which appears on exactly one committed page. **A `rail-main` whose
    content is "there is nothing here yet" is not where the answer is.** The page's own
    `answer-left` class is then an implementation detail the CSS consumes, and this checks the
    outcome instead of the intent.
    """

    #: Derived, and narrowed to the pages that HAVE two rails -- a page without them cannot
    #: have this defect, and including it would pass vacuously (`#445`'s rule for the thumb
    #: gate, applied again).
    PAGES = tuple(name for name in _committed_pages()
                  if 'class="shell' in (R7 / f"{name}.html").read_text())

    #: The phone viewport `#428` established as the one `start.bat -Lan` exists to serve.
    VIEWPORT = (390, 844)

    @classmethod
    def setUpClass(cls):
        import browser_binary
        from playwright.sync_api import sync_playwright
        cls.found = {}
        w, h = cls.VIEWPORT
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=browser_binary.find_chromium(),
                                         args=["--no-sandbox"])
            try:
                page = browser.new_context(viewport={"width": w, "height": h},
                                           has_touch=True, is_mobile=True).new_page()
                for name in cls.PAGES:
                    page.goto(f"file://{R7 / (name + '.html')}")
                    cls.found[name] = page.evaluate("""() => {
                        const shell = document.querySelector('.shell');
                        if (!shell) return null;
                        // DERIVED, NOT ASKED -- see the class docstring. `.verdict.empty`
                        // is the empty-state block, emitted for its own reason: a rail-main
                        // that says there is nothing yet is not where the answer is.
                        const empty = shell.querySelector('.rail-main .verdict.empty');
                        const which = empty ? '.rail-left' : '.rail-main';
                        const rail = shell.querySelector(which);
                        if (!rail) return { which: which, missing: true };
                        const r = rail.getBoundingClientRect();
                        const first = rail.firstElementChild;
                        return { which: which,
                                 railTop: Math.round(r.top + window.scrollY),
                                 firstTop: first
                                   ? Math.round(first.getBoundingClientRect().top + window.scrollY)
                                   : null,
                                 order: getComputedStyle(rail).order,
                                 pageTall: document.documentElement.scrollHeight };
                    }""")
            finally:
                browser.close()

    def test_the_probe_found_a_shell_on_every_page_it_claims(self):
        """Non-vacuity: a selector that matched nothing would pass this on anything."""
        self.assertTrue(self.PAGES, "no committed page has two rails; this gate measures nothing")
        for name, got in self.found.items():
            self.assertIsNotNone(got, f"{name}: claimed a shell and the probe found none")
            self.assertFalse(got.get("missing"), f"{name}: no {got['which']} inside its shell")

    def test_the_answer_rail_begins_on_the_first_screen(self):
        _w, h = self.VIEWPORT
        for name, got in sorted(self.found.items()):
            with self.subTest(page=name):
                self.assertLess(got["firstTop"], h,
                                f"{name}.html: the rail holding this page's answer "
                                f"({got['which']}) begins at y={got['firstTop']} of a "
                                f"{got['pageTall']}px page, below a {h}px screen -- a reader "
                                f"meets everything else first")

    def test_the_answer_rail_is_ordered_FIRST_when_the_columns_stack(self):
        """The structural half, which holds even if a future panel shrinks enough to hide a
        regression from the geometric one."""
        for name, got in sorted(self.found.items()):
            with self.subTest(page=name):
                self.assertEqual("1", got["order"],
                                 f"{name}.html: {got['which']} holds the answer and is not "
                                 f"first in the stacked order")


class EveryGeometryGateCoversEveryPage(unittest.TestCase):
    """`#445`. The coverage of the rendering gates, asserted rather than trusted.

    IT SAID "THE THREE" UNTIL `#453` ADDED A FOURTH, which is the shape this class exists to
    stop: a count in prose next to the thing that makes counting unnecessary. There is no
    number here now -- the checks below name the gates.

    ALL THREE HAND-LISTED THEIR PAGES and all three had rotted: the clipping gate named eight,
    the sideways-scroll gate fourteen, the thumb-reach gate five -- against TWENTY committed.
    Deriving the lists fixed that once; this is what stops it happening again, and it exists
    because MUTATION SAID IT WAS NEEDED. Reverting the clip gate to eight names was caught;
    reverting the SCROLL gate to five was not, and neither was narrowing the clip gate back to
    one viewport. A derived list with nothing asserting it stays derived is one edit from a
    hand-list again.

    NO BROWSER NEEDED. These read the lists, not the pages, so they run in the fast tier where
    the gates themselves cannot.
    """

    @staticmethod
    def _on_disk():
        return {path.stem for path in R7.glob("*.html")}

    def test_the_clipping_gate_reads_every_page(self):
        self.assertEqual(self._on_disk(), set(NoPageCLIPSAFactItChoseToShow.PAGES))

    def test_the_sideways_scroll_gate_reads_every_page(self):
        self.assertEqual(self._on_disk(), set(NoPageSCROLLSSidewaysOnAPhone.PAGES))

    def test_the_answer_gate_reads_every_page_that_has_two_rails(self):
        """`#454`. NARROWED, like the thumb gate, and for the same reason: a page without a
        shell cannot have this defect and would pass vacuously. Asserted in BOTH directions
        against the committed HTML, so a narrowing cannot go quietly short."""
        have = {name for name in self._on_disk()
                if 'class="shell' in (R7 / f"{name}.html").read_text()}
        self.assertEqual(have, set(ThePagesANSWERIsOnTheFirstPhoneScreen.PAGES))
        self.assertTrue(have, "no committed page has two rails; that gate measures nothing")

    def test_the_answer_gate_measures_a_PHONE(self):
        """The defect it exists for is invisible at 1280 -- the rails are side by side there
        and the field it is about sits at y=234. A desktop-width run of this gate would pass
        on the exact page that failed."""
        w, _h = ThePagesANSWERIsOnTheFirstPhoneScreen.VIEWPORT
        self.assertLessEqual(w, 430, f"the answer gate measures {w}px, which is not a phone")

    def test_the_widening_gate_reads_every_page(self):
        """`#453`. Its list is derived like the others, and like the others it is one edit
        from a hand-list with nothing asserting it stays derived."""
        self.assertEqual(self._on_disk(), set(NoReasonCanWidenThePageItExplains.PAGES))

    def test_the_clipping_gate_still_measures_a_phone(self):
        """`#428` is the item that found absences failing at phone width and `#430` the one
        that found the dashboard scrolling there, so a geometry gate that only ever looks at
        1280 is measuring the width the defects were NOT at. `#445` found a 3px clip at 390
        that eight pages' worth of desktop checking had never seen."""
        widths = {w for w, _h in NoPageCLIPSAFactItChoseToShow.VIEWPORTS}
        self.assertTrue(any(w <= 430 for w in widths),
                        f"no phone-width viewport among {sorted(widths)}")
        self.assertTrue(any(w >= 1000 for w in widths),
                        f"no desktop viewport among {sorted(widths)}; a phone-only gate would "
                        f"miss what a wide layout hides")

    def test_the_thumb_gate_covers_every_page_that_has_the_affordance(self):
        """BOTH DIRECTIONS, and the second is the one that matters.

        This gate cannot read every page -- it probes `.absent`, and a page without one would
        pass vacuously. So it is narrowed, and a narrowing is exactly where a list goes quietly
        short again. Asserted against the committed HTML: every page that EMITS the affordance
        is measured, and every page measured emits it.
        """
        have = {name for name in self._on_disk()
                if 'class="absent"' in (R7 / f"{name}.html").read_text()}
        self.assertEqual(have, set(ATHUMBCanReachEveryReason.PAGES))
        self.assertTrue(have, "no committed page emits an absence; this gate measures nothing")

    def test_the_derived_list_is_not_reading_an_empty_directory(self):
        """Non-vacuity for the helper itself: an empty glob would make every check above pass
        on nothing, which is how a coverage test goes green by measuring zero."""
        self.assertGreater(len(_committed_pages()), 8,
                           "fewer pages than the longest list this replaced")
        self.assertEqual(set(_committed_pages()), self._on_disk())


@unittest.skipUnless(_has_browser(), "no chromium: touch behaviour cannot be exercised")
class ATHUMBCanReachEveryReason(unittest.TestCase):
    """`#429`, shipping what `#428` measured and declined to build.

    `.absent` and `.currency` keep their reason in a `title`, and a `title` NEVER fires on touch.
    `#428` counted 31 of them across the committed pages, none visible as text, none carrying
    ARIA -- on the device `start.bat -Lan` exists to serve, every one was a bare em dash.

    THE RULE IS SCOPED TO `:focus` INSIDE `@media (hover: none)`, and that scoping is the whole
    safety argument: a pointer device sees no change whatever, and a touch device sees no change
    until the owner taps. Both elements already carried `tabindex="0"`, so the tap already
    focused them; this only gives that focus something to show.
    """

    #: DERIVED, and narrowed to the pages that actually carry the affordance (`#445`). A
    #: hand-list of five stood against twenty committed. It cannot simply be every page: this
    #: probes `.absent`, and a page without one would make the check vacuous rather than
    #: green-on-merit -- so the filter is "does this page emit the thing being tested", read
    #: off the committed HTML, which is a fact about the page and not a list to maintain.
    PAGES = tuple(name for name in _committed_pages()
                  if 'class="absent"' in (R7 / f"{name}.html").read_text())

    @staticmethod
    def _probe(page_name, device, do_tap, selector=".absent"):
        """Asks the AFFORDANCE ITSELF, never `document.activeElement`.

        A first version read `activeElement`, which with nothing tapped is `<body>` -- so it
        could not see an absence revealing at rest, and a mutation dropping `:focus` SURVIVED it.
        The question is always "is THIS element showing its reason", so this returns that.
        """
        import browser_binary
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=browser_binary.find_chromium(),
                                         args=["--no-sandbox"])
            try:
                kwargs = dict(pw.devices[device]) if device else {"viewport": {"width": 1280,
                                                                               "height": 1000}}
                page = browser.new_context(**kwargs).new_page()
                page.goto(f"file://{R7 / (page_name + '.html')}")
                if do_tap:
                    page.locator(selector).first.click()
                return page.evaluate("""(sel) => {
                    const e = document.querySelector(sel);
                    if (!e) return {present: false, revealed: false, after: 'ABSENT FROM PAGE'};
                    const after = getComputedStyle(e, '::after').content;
                    return {present: true, after: after, focused: e === document.activeElement,
                            revealed: !!after && after !== 'none' && after.length > 8};
                }""", selector)
            finally:
                browser.close()

    def test_a_tap_reveals_the_reason_on_a_touch_device(self):
        """`#453` NARROWED THE SELECTOR AND THE REASON IS WORTH STATING.

        This tapped the FIRST `.absent` on the page. After `#453` some absences are LIFTED --
        their reason is stated once for the set, as prose, and the cell deliberately carries no
        `title`, because `#429`'s reveal is `content: " " attr(title)` and a 192-character
        sentence expanding into a 9px value cell is what took `matchup.html` from 390px to
        1614px on a phone. Tapping one of those correctly reveals nothing; there is nothing
        hidden to reveal.

        So this now taps a TITLED absence, which is the population `#429` is about, and
        `test_a_lifted_reason_is_legible_on_a_phone_without_tapping_at_all` covers the other.
        Between them every absence's reason is still legible on a phone with no hover, which is
        the principle `#429` and `#428` actually established.
        """
        got = self._probe("landing", "iPhone 13", do_tap=True, selector=".absent[title]")
        self.assertTrue(got["present"], "the landing page carries no titled absence to tap")
        self.assertTrue(got["revealed"],
                        f"tapping an absence revealed nothing; ::after was {got['after']!r}")

    def test_a_lifted_reason_is_legible_on_a_phone_without_tapping_at_all(self):
        """THE OTHER HALF, and the stronger one: no interaction at all.

        A lifted cell's reason is on the screen as prose before the owner touches anything. It
        is checked by MEASURING the rendered note -- visible, on-screen, and above the type
        floor -- rather than by finding its text in the HTML, because a note set to
        `display:none` or sized at 8px would satisfy a text search and serve no reader.
        """
        import browser_binary
        from playwright.sync_api import sync_playwright
        lifted = [n for n in _committed_pages()
                  if 'class="absent lift"' in (R7 / f"{n}.html").read_text()]
        self.assertTrue(lifted, "no committed page lifts a reason; this test proves nothing")
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=browser_binary.find_chromium(),
                                         args=["--no-sandbox"])
            try:
                page = browser.new_context(**dict(pw.devices["iPhone 13"])).new_page()
                for name in lifted:
                    page.goto(f"file://{R7 / (name + '.html')}")
                    seen = page.evaluate("""() => [...document.querySelectorAll('.rnote')]
                        .map(e => { const r = e.getBoundingClientRect();
                                    return { chars: e.textContent.trim().length,
                                             w: Math.round(r.width), h: Math.round(r.height),
                                             size: parseFloat(getComputedStyle(e).fontSize) }; })""")
                    with self.subTest(page=name):
                        self.assertTrue(seen, f"{name}: lifts a reason and typesets no note")
                        for note in seen:
                            self.assertGreater(note["chars"], 40, f"{name}: a note says nothing")
                            self.assertGreater(note["w"], 80, f"{name}: a note has no width")
                            self.assertGreater(note["h"], 8, f"{name}: a note has no height")
                            self.assertGreaterEqual(note["size"], 12.0,
                                                    f"{name}: a note is below the type floor")
            finally:
                browser.close()

    def test_THE_CURRENCY_CAVEAT_NEEDS_NO_TAP_AT_ALL(self):
        """`#455` REPLACED THE TAP WITH SOMETHING STRONGER, AND THIS RECORDS WHY.

        This used to tap a `.currency` and assert the caveat appeared -- `.currency` carries,
        in `#374`'s words, "the single most important caveat the dashboard makes", and dropping
        it from `#429`'s rule SURVIVED mutation until that test existed.

        `#455` then took it out of the tooltip entirely: a unit is a property of every value
        the page prints, not a finding about one of them, so it is stated once as prose. There
        is now nothing on any committed page to tap, and tapping correctly reveals nothing.
        The obligation did not go away -- it got easier to meet, and this asserts the harder
        half: the caveat is on the screen before the owner touches anything, MEASURED as
        rendered rather than found as a string, because a note at `display:none` or 8px would
        satisfy a text search and serve no reader.
        """
        import browser_binary
        from playwright.sync_api import sync_playwright
        priced = [n for n in _committed_pages()
                  if 'class="currency lift"' in (R7 / f"{n}.html").read_text()]
        self.assertTrue(priced, "no committed page prices in a stamped unit; this proves nothing")
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=browser_binary.find_chromium(),
                                         args=["--no-sandbox"])
            try:
                page = browser.new_context(**dict(pw.devices["iPhone 13"])).new_page()
                for name in priced:
                    page.goto(f"file://{R7 / (name + '.html')}")
                    got = page.evaluate("""() => {
                        const n = [...document.querySelectorAll('.rnote')].find(
                            e => e.textContent.includes('Every value on this page is in'));
                        if (!n) return null;
                        const r = n.getBoundingClientRect();
                        return { chars: n.textContent.trim().length, w: Math.round(r.width),
                                 h: Math.round(r.height),
                                 size: parseFloat(getComputedStyle(n).fontSize),
                                 stamps: document.querySelectorAll('.currency[title]').length };
                    }""")
                    with self.subTest(page=name):
                        self.assertIsNotNone(got, f"{name}: lifts a stamp and states no unit")
                        self.assertGreater(got["chars"], 100, f"{name}: the unit note says little")
                        self.assertGreater(got["w"], 80, f"{name}: the unit note has no width")
                        self.assertGreater(got["h"], 8, f"{name}: the unit note has no height")
                        self.assertGreaterEqual(got["size"], 12.0, f"{name}: below the type floor")
                        self.assertEqual(0, got["stamps"],
                                         f"{name}: a stamp still hides the caveat in a title")
            finally:
                browser.close()

    def test_the_same_tap_reveals_NOTHING_on_a_pointer_device(self):
        """The scoping, asked rather than assumed. If this also revealed, the rule would be
        changing the desktop pages and `#428`'s at-rest argument would be void."""
        got = self._probe("landing", None, do_tap=True)
        self.assertFalse(got["revealed"],
                         "the reveal fired on a hover-capable device, so it is not scoped to "
                         "`hover: none` and every desktop page has changed")

    def test_nothing_is_revealed_before_the_owner_taps(self):
        """The at-rest invariance `#428` rested its whole safety argument on."""
        for selector, page in ((".absent", "landing"), (".currency", "dashboard")):
            with self.subTest(selector=selector):
                got = self._probe(page, "iPhone 13", do_tap=False, selector=selector)
                self.assertTrue(got["present"], f"{page} carries no {selector}")
                self.assertFalse(got["revealed"],
                                 f"{selector} is showing its reason before anything was tapped")

    def test_every_title_only_affordance_can_actually_BE_focused(self):
        """THE PRECONDITION, and the one a future emitter could break silently. A reveal that
        hangs off `:focus` is unreachable on an element a tap cannot focus, so every `.absent`
        and `.currency` must carry `tabindex`. Counted across the committed pages rather than
        asserted of the one helper, because the markup is what a thumb meets."""
        import re
        total, unfocusable = 0, []
        for name in self.PAGES:
            html = (R7 / f"{name}.html").read_text()
            for tag in re.findall(r'<span class="(?:absent|currency)"[^>]*>', html):
                total += 1
                if "tabindex" not in tag:
                    unfocusable.append(f"{name}: {tag[:70]}")
        self.assertGreater(total, 10, f"only {total} affordances found; this test reads nothing")
        self.assertEqual([], unfocusable,
                         "an absence cannot be focused, so on a phone its reason is unreachable")


@unittest.skipUnless(_has_browser(), "no chromium: a page cannot be laid out to measure it")
class NoPageSCROLLSSidewaysOnAPhone(unittest.TestCase):
    """`#430`. `start.bat -Lan` exists so this app can be read from a phone, and until this item
    the dashboard rendered **393px of content on a 390px screen** -- the whole page slid
    sideways, at rest, before anything was touched.

    THE CAUSE IS A GRID TRACK'S AUTOMATIC MINIMUM. `.shell{grid-template-columns:1fr}` looks
    like "one column, the width of its container", and is not: a `1fr` track's automatic minimum
    is `min-content`, so anything inside that will not shrink pushes the track WIDER than the
    container. `minmax(0,1fr)` is the same column with that floor removed. `#421` is the same
    mechanism one layer in, where an `auto` column starved its neighbour rather than overflowing
    the page.

    Horizontal scroll is the one layout failure a phone reader cannot work around: it is not a
    clipped value they can guess at, it is half the page off the side of the screen.
    """

    #: DERIVED (`#445`). This listed FOURTEEN while twenty were committed, so the Decision Log
    #: and both Draft History pages -- six in all -- were never laid out on a phone. Measured
    #: when the list was replaced: all six are clean, so this closes a gap rather than a defect.
    PAGES = _committed_pages()

    @classmethod
    def setUpClass(cls):
        import browser_binary
        from playwright.sync_api import sync_playwright
        cls.measured = {}
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=browser_binary.find_chromium(),
                                         args=["--no-sandbox"])
            try:
                for name in cls.PAGES:
                    page = browser.new_context(**pw.devices["iPhone 13"]).new_page()
                    page.goto(f"file://{R7 / (name + '.html')}")
                    cls.measured[name] = page.evaluate(
                        "() => ({scroll: document.documentElement.scrollWidth,"
                        " client: document.documentElement.clientWidth})")
                    page.close()
            finally:
                browser.close()

    def test_the_probe_laid_every_page_out(self):
        """Non-vacuity: a page that failed to load would report 0/0 and pass silently."""
        self.assertEqual(sorted(self.PAGES), sorted(self.measured))
        for name, m in self.measured.items():
            with self.subTest(page=name):
                self.assertGreater(m["client"], 300, f"{name} laid out at {m['client']}px wide")

    def test_no_page_is_wider_than_the_phone_it_is_read_on(self):
        offenders = [f"{n}: {m['scroll']}px of content in {m['client']}px"
                     for n, m in self.measured.items() if m["scroll"] > m["client"] + 1]
        self.assertEqual([], offenders,
                         "a page scrolls sideways on a phone, and `-Lan` exists so these pages "
                         "are read on one")


class AHELDFILEKeepsSayingWhyUntilSomeoneActsOnIt(unittest.TestCase):
    """`#431`. The block that reports what is still sitting in staging.

    IT PLACES, IT DOES NOT DECIDE (`#338`). Every name, destination and reason comes from
    `upload_routing.staged_rows` by way of the payload. These tests hand it rows directly, so a
    failure here is the PAGE's and not the producer's -- the producer has its own in
    `test_upload_routing`.
    """

    @classmethod
    def setUpClass(cls):
        cls.landing = _load("r7_landing", R7 / "build_landing.py")

    @staticmethod
    def _row(name="ds_redraft.pdf", destination="held", reason="because its own title disagrees"):
        return {"name": name, "destination": destination, "reason": reason}

    def test_an_empty_staging_directory_renders_NOTHING_not_an_empty_panel(self):
        """The owner's rule, applied: "I dont need all the variables, i dont need every
        everything." A panel reporting "0 files waiting" on every ordinary day is a panel a
        reader learns to skip, and the one day it matters they skip it too."""
        self.assertEqual("", self.landing.staged_block([]))
        self.assertEqual("", self.landing.staged_block(None))

    def test_the_reason_reaches_the_page_VERBATIM(self):
        """The producer's sentence, not a paraphrase and not a summary of it. This is the whole
        value of the panel: the file is still there BECAUSE of that sentence."""
        reason = ("its table reads as a Dynasty Rankings export while its own first page says "
                  "REDRAFT, so importing it would merge a redraft board into dynasty rankings")
        html = self.landing.staged_block([self._row(reason=reason)])
        self.assertIn(esc_text(reason), html)

    def test_a_row_prints_its_state_ONCE(self):
        """`#379`'s defect, which this block committed on its first render: the destination went
        in the name column's neighbour AND in the state column, so every held row read
        "held  held". Found by looking at it, like the other eighteen."""
        html = self.landing.staged_block([self._row()])
        self.assertEqual(1, html.count(">held<"),
                         f"the word `held` is printed {html.count('>held<')} times for one row")

    def test_the_count_and_the_words_around_it_AGREE(self):
        """One file is not "1 file are held back", and one file does not "each say why below".
        The first version derived the number and left the verb beside it a literal, which is the
        `#126` shape in miniature -- two homes for one fact, and the copy was wrong."""
        one_held = self.landing.staged_block([self._row()])
        self.assertIn("1 file cannot be imported", one_held)
        self.assertIn("It says why below.", one_held)
        self.assertNotIn("Each says why below.", one_held)

        mixed = self.landing.staged_block([self._row(), self._row("notes.txt", "reference", "r")])
        self.assertIn("1 file is held back for other reasons", mixed)
        self.assertNotIn("1 file are held back", mixed)
        self.assertIn("Each says why below.", mixed)

        two_held = self.landing.staged_block([self._row(), self._row("b.pdf")])
        self.assertIn("2 files cannot be imported", two_held)
        self.assertNotIn("2 files are held back for other reasons", two_held,
                         "every row is held and the note still claims some are held for "
                         "other reasons")

    def test_a_directory_with_no_held_file_does_not_ASK_for_a_judgement(self):
        """Reference material sitting in staging needs nobody. A note that demanded a decision
        for it would train a reader to dismiss the note that matters."""
        html = self.landing.staged_block([self._row("notes.txt", "reference", "kept as reference")])
        self.assertNotIn("judgement", html)
        self.assertIn("was uploaded and not imported", html)

    def test_the_block_SPELLS_no_destination_of_its_own(self):
        """`#338` again, and the trap this family keeps setting: a page that writes its own word
        for a state is a second home for the producer's vocabulary, and it drifts. The page may
        say `held`, which is the producer's own spelling; it may not invent a synonym."""
        import upload_routing
        html = self.landing.staged_block([self._row()])
        for word in ("quarantined", "rejected", "blocked", "skipped", "failed"):
            self.assertNotIn(word, html, f"the block spells a destination as {word!r}")
        self.assertIn(upload_routing.HELD, html)

    def test_the_committed_page_carries_the_fixtures_held_file(self):
        """The other end. A builder that stopped placing the block would leave every assertion
        above green while the owner saw nothing."""
        import json
        fx = json.loads(self.landing.FIXTURE.read_text())
        rows = fx.get("staged_uploads") or []
        self.assertTrue(rows, "the landing fixture carries no staged upload, so the committed "
                              "page cannot show this block at all")
        page = _pages()["landing"]
        for row in rows:
            with self.subTest(file=row["name"]):
                self.assertIn(esc_text(row["name"]), page)
                self.assertIn(esc_text(row["reason"]), page)


class ADEPTHVERDICTOnThePageCarriesWhatItWasMadeOn(unittest.TestCase):
    """`#439`, the page half. `depth_rating` rates on VALUE when every team's cell at a
    position carries one and falls back to HEADCOUNT when any does not, and the Roster room
    drew both the same way: K was `Average` on headcount with ZERO of two kickers priced, and
    looked exactly like QB, which was `Average` on value with both priced.

    Measured on the committed capture at `#438`; see its entry for the table.
    """

    @classmethod
    def setUpClass(cls):
        cls.ros = _load("r7_roster_439", R7 / "build_roster.py")
        cls.fx = json.loads(pathlib.Path(cls.ros.LOUD).read_text())

    def test_the_fixture_has_both_populations_or_this_proves_nothing(self):
        """Non-vacuity, and it has to come first: if the committed capture ever rates every
        room on value, every arm below passes while checking one population."""
        counted = {r["position"] for r in self.fx.get("count_rated_positions") or []}
        self.assertTrue(counted, "no room in the fixture is rated on headcount")
        everything = {r["position"] for r in self.fx.get("roster") or []}
        self.assertTrue(everything - counted, "every room is rated on headcount, so this "
                                              "cannot tell the marker from a constant")

    def test_a_counted_room_says_so_and_a_priced_one_does_not(self):
        counted = {r["position"] for r in self.fx["count_rated_positions"]}
        for position in sorted({r["position"] for r in self.fx["roster"]}):
            with self.subTest(position=position):
                markup = self.ros.depth_claim(self.fx, position, _SR.Collector())
                if position in counted:
                    self.assertIn("by headcount", markup,
                                  f"{position} was rated on headcount and does not say so")
                else:
                    self.assertNotIn("by headcount", markup,
                                     f"{position} was rated on value and claims otherwise")

    def test_the_marker_states_how_much_of_the_room_is_priced(self):
        """The number that separates K from DEF: both counted, one with nothing priced."""
        for claim in self.fx["count_rated_positions"]:
            with self.subTest(position=claim["position"]):
                markup = self.ros.depth_claim(self.fx, claim["position"], _SR.Collector())
                self.assertIn(f"{claim['valued_count']} of {claim['count']} priced", markup)

    def test_a_thin_room_rated_on_headcount_shows_BOTH(self):
        """The decision this item turned on. DEF is `Weak` and `Weak` by headcount; showing
        only the verdict gives a reader the conclusion without what produced it."""
        both = [c["position"] for c in self.fx["count_rated_positions"]
                if c["position"] in {t["position"] for t in self.fx["thin_positions"]}]
        self.assertTrue(both, "no room in the fixture is both thin and counted, so this arm "
                              "cannot see the composition it exists for")
        for position in both:
            with self.subTest(position=position):
                markup = self.ros.depth_claim(self.fx, position, _SR.Collector())
                self.assertIn("flag", markup, "the thin badge was dropped")
                self.assertIn("by headcount", markup, "the basis was dropped")

    def test_the_marker_carries_its_reason_rather_than_asserting_it_bare(self):
        """`#187`/`#429`. "by headcount" without a reason is a reader asking why and finding
        nothing; the reason rides the same affordance every other absence here uses."""
        position = self.fx["count_rated_positions"][0]["position"]
        markup = self.ros.depth_claim(self.fx, position, _SR.Collector())
        self.assertIn("title=", markup, "the basis marker carries no reason")
        self.assertIn("not what they are worth", markup)

    def test_the_page_spells_no_basis_of_its_own(self):
        """`#338`. `headcount` is `depth_ratings.BASIS_COUNT`, not a word this page invented."""
        import depth_ratings as dr
        markup = self.ros.depth_claim(self.fx, self.fx["count_rated_positions"][0]["position"], _SR.Collector())
        self.assertIn(dr.BASIS_COUNT, markup)
        for invented in ("by count", "unpriced rating", "no prices"):
            with self.subTest(phrase=invented):
                self.assertNotIn(invented, markup)


class THEDRAFTROOMDoesNotRedecideWhatTheEngineDecided(unittest.TestCase):
    """`#437`. Two things this page settled for itself that the engine had already settled.

    THE COUNT. The footnote read "Each candidate carries fifty-seven measured fields" -- a
    number spelled into a module constant. `test_display_contract_boundary` pins that same
    number against `CandidateSnapshot`, and its own comment records the bump **56 -> 57** when
    `risk_basis` landed. So the count moves, the pin fires, somebody bumps the pin, and this
    page goes on saying fifty-seven. `#436` one room over, with a number that has already
    moved once.

    THE ORDER. `withheld_block` did `sorted(ps.withheld_fields())`, which puts
    `survival_probability` LAST -- and `WITHHELD_REASON` is singular ("this number is
    computed, and it failed its calibration check") because it is about that one. A reader met
    three peers and a sentence about one of them, with no way to tell which.
    `SURVIVAL_DERIVED_FIELDS` is already ordered headline-first, and its own comment gives the
    two derivatives' formulas; sorting it alphabetically threw that away (`#338`, `#434`).
    """

    @classmethod
    def setUpClass(cls):
        cls.drf = _load("r7_draft_437", R7 / "build_draft.py")
        cls.fx = json.loads(pathlib.Path(cls.drf.LOUD).read_text())
        cls.page = cls.drf.build(cls.fx)

    def test_the_field_count_on_the_page_is_the_DATACLASSES_count(self):
        """The arm that fails on the old page: it said the number in words, from a constant."""
        import dataclasses
        import pick_synthesis as ps
        real = len(dataclasses.fields(ps.CandidateSnapshot))
        self.assertGreater(real, 10, "CandidateSnapshot has almost no fields; this is not the "
                                     "class this guard means")
        foot = re.search(r'class="dfoot">(.*?)</p>', self.page, re.S).group(1)
        self.assertIn(f"<b>{real}</b> measured fields", foot,
                      f"the page does not state the engine's own field count ({real})")

    def test_the_count_is_not_spelled_into_the_builder(self):
        """The shape, not the instance. Any spelling of it is a second home that cannot move."""
        source = (R7 / "build_draft.py").read_text()
        import ast
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef,
                                 ast.ClassDef)) and ast.get_docstring(node):
                node.body = node.body[1:] or [ast.Pass()]
        stripped = ast.unparse(ast.fix_missing_locations(tree))
        self.assertIn("def footer", stripped, "docstrings were stripped too aggressively")
        for spelling in ("fifty-seven", "fifty seven", "57 measured"):
            with self.subTest(spelling=spelling):
                self.assertNotIn(spelling, stripped,
                                 f"{spelling!r} is spelled into code that prints")

    def test_a_board_with_no_count_says_so_rather_than_inventing_one(self):
        """`#187`. A board that never carried the key is a real state -- a fixture written
        before `#437`, or a producer that failed -- and the page must not fill it."""
        board = dict(self.fx["draft_board"])
        board.pop("measured_fields", None)
        page = self.drf.build(dict(self.fx, draft_board=board))
        foot = re.search(r'class="dfoot">(.*?)</p>', page, re.S).group(1)
        self.assertNotIn("measured fields.", foot.replace("&mdash;", ""),
                         "the page states a field count it was not given")
        self.assertIn("cannot say how much of the engine", foot)

    def test_the_FIXTURES_copy_of_the_count_is_held_to_the_dataclass(self):
        """`#427`'s shape, and `#437` introduced it while fixing `#437`.

        The committed page is built from a fixture, so the fixture carries `measured_fields`
        too -- a second copy of a number the dataclass owns. Measured: removing the producer's
        line entirely left every other test in this class green, because they all read the
        fixture. A copy nothing holds to the original is the defect `#126` names, and writing
        one while closing one is how it keeps happening.
        """
        import dataclasses
        import pick_synthesis as ps
        stored = (self.fx.get("draft_board") or {}).get("measured_fields")
        self.assertIsNotNone(stored, "the draft fixture carries no `measured_fields`, so the "
                                     "committed page cannot state the count at all")
        self.assertEqual(len(dataclasses.fields(ps.CandidateSnapshot)), stored,
                         "the fixture's field count has drifted from CandidateSnapshot; the "
                         "committed page is showing a number the engine no longer has")

    def test_the_PRODUCER_reads_the_count_off_the_dataclass(self):
        """The other end, structurally, because every test here builds from the fixture and so
        none of them can see the producer at all. Two mutations proved it: deleting the
        producer's line, and replacing it with a literal 56, both left this class green."""
        import ast
        import pathlib
        import live_source as ls
        tree = ast.parse(pathlib.Path(ls.__file__).read_text(encoding="utf-8"))
        emitted = [n for n in ast.walk(tree)
                   if isinstance(n, ast.Constant) and n.value == "measured_fields"]
        self.assertTrue(emitted, "the producer no longer emits `measured_fields`, so the page "
                                 "has nothing to place and only the fixture would carry it")
        derived = [n for n in ast.walk(tree)
                   if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
                   and n.func.id == "len"
                   and any(isinstance(a, ast.Call) and getattr(a.func, "attr", "") == "fields"
                           for a in n.args)]
        self.assertTrue(derived,
                        "the producer states a field count that is not read off a dataclass; "
                        "a hand-written number here is the thing this item removed")

    def test_the_withheld_family_is_in_the_ENGINES_order_not_the_alphabet(self):
        """Headline first, because the sentence underneath is about the headline."""
        import pick_synthesis as ps
        withheld = ps.withheld_fields()
        self.assertTrue(withheld, "nothing is withheld, so this guard is checking nothing; "
                                  "SURVIVAL_IS_CALIBRATED may have flipped")
        expected = [f for f in ps.SURVIVAL_DERIVED_FIELDS if f in withheld]
        self.assertNotEqual(expected, sorted(withheld),
                            "the engine's order and the alphabet agree, so this arm cannot "
                            "tell a page that sorts from a page that places")
        shown = re.findall(r'<code>([a-z_]+)</code>',
                           re.search(r'class="whead">(.*?)</p>', self.page, re.S).group(1))
        self.assertEqual(expected, shown,
                         "the withheld family is not in the order the producer gave it")

    def test_the_singular_reason_sits_under_the_field_it_is_about(self):
        """The point of the order. `WITHHELD_REASON` says "this number" -- one number -- and
        the one it means is the headline the other two are derived from."""
        import pick_synthesis as ps
        self.assertIn("this number", ps.WITHHELD_REASON,
                      "the producer's reason is no longer singular; if it was made plural, "
                      "this guard is the thing to re-point")
        head = re.search(r'class="whead">(.*?)</p>', self.page, re.S).group(1)
        first = re.findall(r'<code>([a-z_]+)</code>', head)[0]
        self.assertEqual(ps.SURVIVAL_DERIVED_FIELDS[0], first,
                         "the first name on the page is not the one the sentence is about")
        self.assertIn(esc_text(ps.WITHHELD_REASON), self.page,
                      "the page does not carry the producer's reason verbatim")


class THEFOOTNOTEDescribesTHISPageAndNotTheOneItWasWrittenOn(unittest.TestCase):
    """`#436`. The Matchup footnote quoted two coverage numbers as LITERALS.

        "Coverage is stated per side because they differ: comparing a 15-of-16 measurement
         against a 13-of-16 one without saying so is how a total becomes a lie."

    They were the loud fixture's numbers, printed directly beneath the two live counts the
    columns derive. Measured: un-pricing three of my own players moved the columns to 10 of 16
    and the paragraph did not move. On the owner's real league it would state two numbers that
    are not theirs, under two that are.

    AND IT CLAIMED TWO SIDES ON A PAGE WITH ONE. The bye page has no opponent, so "comparing X
    against Y" described a comparison the page had not made -- `#399`'s shape.

    AND THE BYE PAGE BURIED ITS OWN HEADLINE. `options_block` rendered above `body`, so a
    reader met a table of costed alternatives before learning there was no game this week.

    All three were found by rendering the page and looking at it. Every gate was green.
    """

    @classmethod
    def setUpClass(cls):
        cls.mup = _load("r7_matchup_foot", R7 / "build_matchup.py")

    def _fresh(self, which):
        return json.loads(pathlib.Path(getattr(self.mup, which)).read_text())

    @staticmethod
    def _coverage_pairs(page):
        """`(priced, total)` for each column head, in page order."""
        return re.findall(r'<b>(\d+)</b> of <b>(\d+)</b> priced', page)

    @staticmethod
    def _footnote(page):
        return re.search(r'class="mfoot">(.*?)</p>', page, re.S).group(1)

    def test_the_footnote_MOVES_when_the_coverage_it_describes_moves(self):
        """The arm that fails on the old behaviour, and the only one that could have.
        Everything else about that paragraph was true of the fixture it was written against."""
        fx = self._fresh("LOUD")
        before = self._coverage_pairs(self.mup.build(fx))
        self.assertTrue(before, "no column states its coverage, so this proves nothing")

        unpriced = 0
        for row in fx["roster"]:
            if unpriced < 3 and row.get("priced"):
                row["priced"], row["value"] = False, None
                unpriced += 1
        self.assertEqual(3, unpriced, "the fixture had fewer than three priced players")

        after_page = self.mup.build(fx)
        after = self._coverage_pairs(after_page)
        self.assertNotEqual(before, after, "un-pricing three players did not move the columns")
        for priced, total in after:
            with self.subTest(column=(priced, total)):
                self.assertIn(f"<b>{priced}</b> of <b>{total}</b>", self._footnote(after_page),
                              "the footnote states a coverage this page does not have")

    def test_the_footnote_and_the_column_heads_cannot_disagree(self):
        """`#126`. Both ask `coverage`; neither counts for itself."""
        page = self.mup.build(self._fresh("LOUD"))
        foot = self._footnote(page)
        pairs = self._coverage_pairs(page)
        self.assertEqual(2, len(pairs), "a two-sided page did not state two coverages")
        for priced, total in pairs:
            self.assertIn(f"<b>{priced}</b> of <b>{total}</b>", foot)

    def test_the_footnote_ASKS_coverage_rather_than_counting_for_itself(self):
        """`#126`, structurally. The behavioural arm above cannot catch this one.

        A mutation that made `footnote` count `r["value"]` truthiness instead of `r["priced"]`
        SURVIVED: on this fixture both give 13, so the page was byte-identical and every
        behavioural assertion was right to pass. A second implementation that agrees today is
        exactly what `#126` is about -- it does not announce itself until the day the two
        answers differ, which here is the first player priced at zero.
        """
        import ast
        tree = ast.parse((R7 / "build_matchup.py").read_text())
        foot = next((n for n in ast.walk(tree)
                     if isinstance(n, ast.FunctionDef) and n.name == "footnote"), None)
        self.assertIsNotNone(foot, "build_matchup no longer defines `footnote`; re-point this "
                                   "guard rather than deleting it")
        calls = {n.func.id for n in ast.walk(foot)
                 if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
        self.assertIn("coverage", calls,
                      "the footnote no longer asks `coverage`; whatever it counts with is a "
                      "second answer to a question the column heads already answer")
        for counting in ("sum", "len"):
            with self.subTest(builtin=counting):
                self.assertNotIn(counting, calls,
                                 f"the footnote calls {counting}() -- it is counting for "
                                 "itself beside a function that already counts")

    def test_no_coverage_number_is_a_LITERAL_in_CODE_THAT_PRINTS(self):
        """The shape itself, not one instance of it. A page may place a count; it may not spell
        one into prose, where nothing will ever move it again (`#414`).

        DOCSTRINGS ARE STRIPPED FIRST, and the first version of this guard did not strip them
        -- so it failed on `footnote`'s own docstring quoting the sentence it replaced. That
        quotation is this repo's practice, not a defect: `close-register-item` says corrections
        are restated in full rather than quietly edited. The rule is about code that PRINTS.
        """
        import ast
        tree = ast.parse((R7 / "build_matchup.py").read_text())
        for node in ast.walk(tree):
            if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef,
                                 ast.ClassDef)) and ast.get_docstring(node):
                node.body = node.body[1:] or [ast.Pass()]
        stripped = ast.unparse(ast.fix_missing_locations(tree))
        self.assertNotIn("Counted, not derived", stripped,
                         "docstrings were not stripped, so this guard is measuring prose it "
                         "is not meant to measure")

        for literal in ("15-of-16", "13-of-16"):
            with self.subTest(literal=literal):
                self.assertNotIn(literal, stripped,
                                 f"{literal} is spelled into code that prints")
        stray = re.findall(r'\b\d+ of \d+\b', stripped)
        self.assertEqual([], stray, f"a coverage count is written into prose: {stray}")

    def test_a_page_with_no_opponent_claims_no_second_side(self):
        bye = self.mup.build(self._fresh("BYE"))
        foot = self._footnote(bye)
        self.assertIn("no second side", foot)
        for two_sided in ("Both rosters", "either side", "against"):
            with self.subTest(phrase=two_sided):
                self.assertNotIn(two_sided, foot,
                                 f"the bye page's footnote says {two_sided!r} with one side")

    def test_the_bye_page_LEADS_with_the_absence(self):
        """What a reader meets first. The costed options are still there and still useful --
        they cost against your own best legal lineup, which a bye does not change -- but the
        answer to "who am I playing" cannot come second to them."""
        bye = self.mup.build(self._fresh("BYE"))
        self.assertLess(bye.index('class="nobody"'), bye.index('class="opts"'),
                        "the bye page renders its costed options above `No opponent this week`")

    def test_the_two_sided_page_still_leads_with_the_options(self):
        """The other half, and the reason this is not a blanket reordering. On a page that HAS
        a matchup the pair is immediately below, and the options panel is the owner's own rule
        rather than a buried state -- so that order is left exactly as it was."""
        page = self.mup.build(self._fresh("LOUD"))
        self.assertLess(page.index('class="opts"'), page.index('class="side ours"'))

    def test_equal_coverage_is_not_reported_as_a_difference(self):
        """The old sentence said the two "differ" unconditionally. Make them equal and the page
        must stop claiming it."""
        fx = self._fresh("LOUD")
        mine = self.mup.coverage(fx["roster"])
        theirs = self.mup.coverage(fx["opponent"]["roster"])
        self.assertNotEqual(mine, theirs, "the fixture already matches; nothing to equalise")
        for row in fx["opponent"]["roster"]:
            row["priced"], row["value"] = True, 1.0
        for row in fx["roster"]:
            row["priced"], row["value"] = True, 1.0
        foot = self._footnote(self.mup.build(fx))
        self.assertIn("happen to match", foot,
                      "both sides now have identical coverage and the page does not say so")


def esc_text(value: str) -> str:
    """The builder's own escaping, so a comparison is against what it actually emits."""
    import html as _html
    return _html.escape(value, quote=False).replace("&#x27;", "'")


class THESIXTHROOMPlacesAVerdictAndJudgesNone(unittest.TestCase):
    """`#440`. The Decision Log, served. Its producer is `decision_log`, not the snapshot --
    the first room here whose facts come from a second store."""

    @classmethod
    def setUpClass(cls):
        cls.dec = _load("r7_decisions", R7 / "build_decisions.py")
        cls.fx = json.loads(pathlib.Path(cls.dec.LOUD).read_text())
        cls.page = cls.dec.build(cls.fx)
        cls.none = cls.dec.build(json.loads(pathlib.Path(cls.dec.QUIET).read_text()))

    def test_every_column_the_producer_names_is_on_the_page(self):
        """`#338`. The page chooses no columns; it places the producer's list.

        ON THE LABEL ELEMENTS, NOT THE WHOLE PAGE. A first version searched the page text for
        each label and a mutation that cut the column list to one entry SURVIVED -- because
        "conviction" and "outcome" also occur in the page's own prose ("DISSENT is asked for
        only when conviction is Majority", "save an outcome there"). This codebase names what
        it forbids, which is the trap `#387` and four items since have fallen into.
        """
        import decision_log
        labels = set(re.findall(r'<span class="dk">([^<]+)</span>', self.page))
        labels |= set(re.findall(r'<p class="dlab">([^<]+)</p>', self.page))
        self.assertTrue(labels, "the page renders no column labels at all")
        for label, _field in decision_log.DECISION_COLUMNS:
            with self.subTest(column=label):
                self.assertIn(esc_text(label), labels,
                              f"the producer names a {label} column and the page omits it")

    def test_DISSENT_reaches_the_page(self):
        """The finding this room was built around: stored since `log_decision` was written,
        asked for by `llm_engine`'s prompt, and drawn only in a mockup until now."""
        dissent = next((r["dissent"] for r in self.fx["decisions"] if r.get("dissent")), "")
        self.assertTrue(dissent, "the fixture has no dissent, so this proves nothing")
        self.assertIn(esc_text(dissent), self.page)

    def test_an_empty_cell_carries_the_PRODUCERS_reason(self):
        """`#187`. The second fixture decision has no recon and no price ceiling; neither may
        render as a bare mark."""
        import decision_log
        for field in ("recon", "price_ceiling", "dissent"):
            with self.subTest(field=field):
                self.assertIn(esc_text(decision_log.EMPTY_MEANS[field]), self.page,
                              f"an empty {field} does not carry its reason")

    def test_a_league_with_no_decisions_says_why_not_nothing(self):
        import decision_log
        self.assertIn("No decisions yet", self.none)
        self.assertIn(esc_text(decision_log.NO_DECISIONS_MEANS), self.none)
        # ON THE MARKUP, NOT THE SHEET. `.dcard` is a CSS rule and the stylesheet ships on
        # every page of this room, empty or not -- so a bare substring check finds it always
        # and would have passed whatever the page drew. The message does not quote the page.
        self.assertEqual(0, self.none.count('<article class="dcard"'),
                         "the empty page drew a decision card")
        self.assertGreater(self.page.count('<article class="dcard"'), 0,
                           "the populated page drew no decision card, so the arm above cannot "
                           "tell an empty page from a broken one")

    def test_the_page_says_where_an_outcome_is_recorded(self):
        """`#431`'s boundary, stated rather than left to be discovered: this room reads, and
        the write lives where the keys are."""
        self.assertIn(esc_text(self.dec.WHERE_OUTCOMES_ARE_RECORDED), self.page)
        self.assertIn(esc_text(self.dec.WHERE_OUTCOMES_ARE_RECORDED), self.none,
                      "the empty page does not say how the log gets filled either")

    def test_the_room_is_in_the_shared_list_and_is_served(self):
        """`#365`: `ROOMS` and `SERVED_ROOMS` partition, so a room listed and not served
        renders as TEXT. A sixth room that was listed and unserved would be a dead tab."""
        import server
        landing = _load("r7_landing_rooms", R7 / "build_landing.py")
        self.assertIn("Decision Log", landing.ROOMS)
        self.assertIn("Decision Log", server.SERVED_ROOMS)
        self.assertEqual((), server.UNBUILT_ROOMS)
        self.assertTrue(any("decision-log" in getattr(r, "path", "") for r in server.app.routes),
                        "the room is advertised as served and has no route")

    def test_the_sixth_room_has_a_glyph_of_its_own(self):
        """`#401` put glyphs on the room tabs, and `tribal_glyphs` raises a KeyError for a room
        it has never been drawn for -- which is how this was caught, at build time."""
        glyphs = _load("r7_glyphs_440", R7 / "tribal_glyphs.py")
        landing = _load("r7_landing_glyphs", R7 / "build_landing.py")
        for room in landing.ROOMS:
            with self.subTest(room=room):
                self.assertIn(room, glyphs.GLYPHS,
                              f"{room} is a room and nothing was drawn for its tab")
        self.assertEqual(set(landing.ROOMS), set(glyphs.GLYPHS),
                         "the glyph set and the room list have drifted apart")


if __name__ == "__main__":
    unittest.main()
