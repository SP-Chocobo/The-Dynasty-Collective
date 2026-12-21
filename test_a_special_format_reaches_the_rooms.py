"""`#442`. The Best Ball / Chopped override has to reach the rooms, and say who set it.

WHAT WENT WRONG. `app.py` was the ONLY importer of `league_format`, so the owner's special
format was written by Streamlit, read by Streamlit, and invisible to all six rooms the server
has served since 2026-11-09. Measured on the committed Matchup fixture: the page priced "Other
valid options ... against the best legal lineup" -- a decision Best Ball does not have, since
it picks the highest-scoring eligible lineup automatically -- and named an "Opponent" for
Chopped, which has no 1v1 matchups at all.

WHAT THESE TESTS DEFEND, in the order the fix runs:

  1. the producer answers for all three formats, and an UNSET toggle is "" and not "Standard";
  2. `from_snapshot` writes the claim, so one producer serves every room (`#411`);
  3. each room asks its OWN question rather than matching on a format name (`#338`);
  4. the page says who set it, because every other fact on that line is Sleeper's (`#442`);
  5. the write route accepts exactly the formats the app knows and refuses the rest.

RENDERED, NOT JUST ASSERTED. Two defects in the fix itself were found by reading the page and
neither would have failed a green gate: the Chopped page printed the format's reason under the
bye week's heading ("No opponent THIS WEEK"), and its footnote went on comparing two sides'
coverage beneath a page showing one. Both have a test below because both shipped once.
"""
import importlib.util
import json
import pathlib
import re
import shutil
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import league_format as LF  # noqa: E402
import ui_source  # noqa: E402


def _builder(name):
    """Load a round7 builder by path, the way the server does."""
    spec = importlib.util.spec_from_file_location(
        f"_t442_{name}", ROOT / "ui_explore" / "round7" / f"build_{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def visible(html: str) -> str:
    """The text a reader actually sees -- comments and stylesheets stripped.

    THE DEFECTS THIS FILE DEFENDS WERE BOTH IN PROSE, and both were invisible to a test
    that searched the whole document: `build_matchup.py`'s own comments quote the sentences
    it prints, so a naive `assertIn` passes on the comment while the page says something
    else entirely.
    """
    html = re.sub(r"<!--.*?-->", " ", html, flags=re.S)
    html = re.sub(r"<(style|script).*?</\1>", " ", html, flags=re.S | re.I)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


def with_format(fx: dict, label: str) -> dict:
    """The fixture a room would receive for `label`, written the way `from_snapshot` writes it.

    DERIVED FROM THE PRODUCER, never spelled out here. A hand-written `format_removes` would
    be a second opinion about what Best Ball removes, and the whole item is that there was
    only ever supposed to be one (`#126`).
    """
    state = LF.FormatState(label, LF.USER_SET if label else "", LF.WHY_MANUAL,
                           dict(LF.REMOVED_BY.get(label, {})))
    out = dict(fx)
    out.update(league_id="L442",
               special_format=state.label,
               special_format_why=state.why_manual,
               special_format_provenance=state.provenance,
               format_removes=state.removed)
    return out


class TheProducerAnswersForEveryFormat(unittest.TestCase):

    def setUp(self):
        self._tmp = tempfile.mkdtemp()
        self._orig = LF.FORMATS_PATH
        LF.FORMATS_PATH = pathlib.Path(self._tmp) / "formats.json"
        self.addCleanup(lambda: shutil.rmtree(self._tmp, ignore_errors=True))
        self.addCleanup(setattr, LF, "FORMATS_PATH", self._orig)

    def test_an_unset_toggle_is_empty_and_not_the_word_standard(self):
        """`#187`. "Standard" is a selectbox option, not a measurement.

        The selectbox needs a selected row and turns the absence into STANDARD for that
        purpose. A page reporting what a league IS must not inherit that: nobody has said.
        """
        state = LF.format_state("never-set")
        self.assertEqual(state.label, "")
        self.assertEqual(state.provenance, "")
        self.assertEqual(state.removed, {})
        self.assertNotEqual(state.label, LF.STANDARD)

    def test_a_set_format_carries_the_owner_as_its_source(self):
        LF.set_format_override("L1", LF.BEST_BALL)
        state = LF.format_state("L1")
        self.assertEqual(state.label, LF.BEST_BALL)
        self.assertEqual(state.provenance, LF.USER_SET)
        self.assertNotEqual(state.provenance, LF.DETECTED)

    def test_best_ball_removes_the_lineup_decision_and_chopped_the_opponent(self):
        """The two are NOT the same absence, and conflating them was the original defect.

        Best Ball still has a weekly opponent -- what it lacks is a start/sit decision.
        Chopped has no opponent at all. A fix that suppressed "the format panel" wholesale
        would be wrong in both directions.
        """
        LF.set_format_override("BB", LF.BEST_BALL)
        LF.set_format_override("CH", LF.CHOPPED)
        self.assertTrue(LF.removes("BB", LF.NO_LINEUP_DECISION))
        self.assertIsNone(LF.removes("BB", LF.NO_OPPONENT))
        self.assertTrue(LF.removes("CH", LF.NO_OPPONENT))
        self.assertIsNone(LF.removes("CH", LF.NO_LINEUP_DECISION))

    def test_a_removed_question_answers_with_a_sentence_not_a_flag(self):
        """`#187`: an absence carries its reason, so the page never invents one."""
        LF.set_format_override("BB", LF.BEST_BALL)
        why = LF.removes("BB", LF.NO_LINEUP_DECISION)
        self.assertIsInstance(why, str)
        self.assertGreater(len(why), 40, f"too short to explain anything: {why!r}")
        self.assertIn("automatically", why)

    def test_standard_clears_rather_than_storing_a_third_state(self):
        LF.set_format_override("L1", LF.CHOPPED)
        LF.set_format_override("L1", LF.STANDARD)
        self.assertEqual(LF.format_state("L1").label, "")

    def test_every_option_the_control_offers_is_one_format_state_understands(self):
        """A stored label `REMOVED_BY` does not know reads as "no special format" -- silently.

        So the accepted set and the understood set must be the same set, or the route can
        store something that looks exactly like having set nothing.
        """
        for fmt in LF.FORMAT_OPTIONS:
            LF.set_format_override("X", fmt)
            state = LF.format_state("X")
            if fmt == LF.STANDARD:
                self.assertEqual(state.label, "")
            else:
                self.assertEqual(state.label, fmt)
                self.assertTrue(state.removed, f"{fmt} is offered but removes nothing")


class TheRoomsAskTheirOwnQuestion(unittest.TestCase):
    """`#338`. A room tests its own headline; it never names a format or decides what one means."""

    @classmethod
    def setUpClass(cls):
        cls.bm = _builder("matchup")
        cls.fx = json.loads((ROOT / "ui_explore" / "matchup_fixture.json").read_text())

    def test_best_ball_is_shown_no_lineup_costs_at_all(self):
        """The numbers are real, which is exactly why printing them was wrong.

        A cost against a best legal lineup, in a format that chooses the lineup for you,
        reads as a recommendation for a decision the owner cannot make.
        """
        page = visible(self.bm.build(with_format(self.fx, LF.BEST_BALL)))
        self.assertIn("No lineup decision in this format", page)
        self.assertNotIn("Other valid options", page)
        for name in ("Romeo Doubs", "Chris Godwin", "Quentin Johnston"):
            self.assertNotIn(f"{name} at WR", page,
                             "a costed option is on a page whose format has no lineup decision")

    def test_the_unset_page_still_prices_its_options(self):
        """The guard must not fire on a normal league -- that would delete the owner's rule."""
        page = visible(self.bm.build(with_format(self.fx, "")))
        self.assertIn("Other valid options", page)
        self.assertIn("Romeo Doubs", page)
        self.assertIn("Taking none of them is also valid", page)

    def test_chopped_renders_no_opponent_column(self):
        page = visible(self.bm.build(with_format(self.fx, LF.CHOPPED)))
        self.assertNotIn("Team 7", page, "an opponent roster is on a page whose format has none")
        self.assertIn("No opponent in this format", page)

    def test_the_chopped_heading_does_not_say_this_week(self):
        """SHIPPED ONCE. Reusing the bye branch -- correctly, one home for "no second side" --
        printed the format's own sentence under "No opponent THIS WEEK", which says a bye.
        In Chopped there is no opponent in any week, so the heading contradicted the reason
        directly beneath it (`#399`)."""
        page = visible(self.bm.build(with_format(self.fx, LF.CHOPPED)))
        self.assertNotIn("No opponent this week", page)

    def test_the_bye_page_still_says_this_week(self):
        """The correction above must not have moved the bye wording, which is right as it is."""
        bye = json.loads((ROOT / "ui_explore" / "matchup_bye_fixture.json").read_text())
        page = visible(self.bm.build(with_format(bye, "")))
        self.assertIn("No opponent this week", page)

    def test_the_chopped_footnote_does_not_compare_two_sides(self):
        """SHIPPED ONCE, and it is `#436` in the very paragraph whose docstring records `#436`.

        `build` suppressed the opponent column but `footnote` read the snapshot directly, so
        the page printed "Coverage is stated per side: 13 of 16 here against 15 of 16 there"
        beneath a single column.
        """
        page = visible(self.bm.build(with_format(self.fx, LF.CHOPPED)))
        self.assertNotIn("Both rosters are priced in one pass", page)
        self.assertIn("there is no second side", page)
        self.assertIn("With no opponent in this format", page)

    def test_the_room_never_names_a_format_in_its_own_source(self):
        """`#338`, structurally. The page may place `league_format`'s sentences; it may not
        decide what Best Ball means. If a builder spells the format's name it has taken on
        the producer's job, and the two can then disagree."""
        src = (ROOT / "ui_explore" / "round7" / "build_matchup.py").read_text()
        body = re.sub(r'"""(?:.|\n)*?"""', "", src)          # docstrings explain; they do not run
        body = re.sub(r"^\s*#.*$", "", body, flags=re.M)      # nor do comments
        for name in ("Best Ball", "Chopped"):
            self.assertNotIn(name, body,
                             f"{name} is spelled in the render path; ask league_format instead")


class ThePageSaysWhoSetIt(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.bm = _builder("matchup")
        cls.fx = json.loads((ROOT / "ui_explore" / "matchup_fixture.json").read_text())

    def test_the_label_travels_with_its_provenance(self):
        """`league_format.WHY_PROVENANCE_TRAVELS`: shown as a bare peer of "Dynasty" this
        reads as one more detected fact, which is the one thing it is not."""
        page = visible(self.bm.build(with_format(self.fx, LF.CHOPPED)))
        self.assertIn(LF.CHOPPED, page)
        self.assertIn(LF.USER_SET, page)

    def test_the_reason_it_is_manual_is_reachable_from_the_badge(self):
        html = self.bm.build(with_format(self.fx, LF.BEST_BALL))
        self.assertIn(LF.WHY_MANUAL[:60], html)

    def test_no_badge_and_no_provenance_when_nothing_is_set(self):
        """An unset toggle is not a fact about the league, so the page says nothing."""
        page = visible(self.bm.build(with_format(self.fx, "")))
        self.assertNotIn(LF.USER_SET, page)
        self.assertNotIn(LF.BEST_BALL, page)


class TheControlIsServedNotStreamlitOnly(unittest.TestCase):
    """The retirement half: the fact has to be settable from the surface that is staying."""

    def test_the_league_room_offers_every_format_the_app_knows(self):
        lgu = _builder("league")
        fx = json.loads((ROOT / "ui_explore" / "league_fixture.json").read_text())
        html = lgu.build(with_format(fx, ""))
        self.assertIn('action="/format"', html)
        self.assertIn('name="league_id" value="L442"', html)
        for fmt in LF.FORMAT_OPTIONS:
            self.assertIn(f'<option value="{fmt}"', html,
                          f"{fmt} is a format the app knows and the control does not offer")

    def test_the_control_preselects_what_is_currently_set(self):
        lgu = _builder("league")
        fx = json.loads((ROOT / "ui_explore" / "league_fixture.json").read_text())
        html = lgu.build(with_format(fx, LF.CHOPPED))
        self.assertIn(f'<option value="{LF.CHOPPED}" selected>', html)

    def test_without_a_league_id_the_control_says_why_rather_than_posting_nowhere(self):
        """`#187`. A form that cannot name its league would post and silently do nothing.

        ASSERTED ON THE MARKUP, NOT THE VISIBLE TEXT, and the first version of this test got
        that wrong. `absent()` renders an em dash carrying its reason in a `title` on a
        `tabindex="0"` span -- `#429`'s tap-to-reveal, so the reason is reachable without a
        mouse -- which means a text-only reading sees the dash and calls the reason missing.
        The reason is present; the extraction was not looking where it lives.
        """
        lgu = _builder("league")
        fx = json.loads((ROOT / "ui_explore" / "league_fixture.json").read_text())
        html = lgu.build(dict(fx))          # the committed fixture is a COMPOSED league: no id
        self.assertNotIn('action="/format"', html)
        self.assertIn("no league id", html)
        self.assertIn('class="absent" tabindex="0"', html,
                      "the reason is not reachable without a mouse (`#428`)")

    def test_the_write_route_is_declared_with_what_it_changes(self):
        import server
        self.assertIn("/format", server.WRITES)
        through, changes = server.WRITES["/format"]
        self.assertEqual(through, "league_format.set_format_override")
        self.assertIn("league_formats.json", changes)

    def test_every_post_route_is_in_writes(self):
        """Pinned already, re-asserted here because this item added a route."""
        import server
        posts = {r.path for r in server.app.routes
                 if getattr(r, "methods", None) and "POST" in r.methods}
        self.assertEqual(posts, set(server.WRITES))


class TheWriteRouteRefusesWhatItCannotMean(unittest.TestCase):
    """FOUND BY MUTATION, not by design (`#352`). Removing the route's whole validation
    (`if choice not in FORMAT_OPTIONS` -> `if False`) SURVIVED the first version of this file:
    the route was asserted to exist and to be declared in `WRITES`, and never once called.

    The refusal is the half that matters. `format_state` reads an unrecognised label as
    "no special format", so a stored typo would look EXACTLY like having set nothing -- the
    rooms would price a Best Ball lineup again and nothing would say why.
    """

    def setUp(self):
        from starlette.testclient import TestClient
        import server
        self.server = server
        self.client = TestClient(server.app)
        self._tmp = tempfile.mkdtemp()
        self._orig = LF.FORMATS_PATH
        LF.FORMATS_PATH = pathlib.Path(self._tmp) / "formats.json"
        self.addCleanup(lambda: shutil.rmtree(self._tmp, ignore_errors=True))
        self.addCleanup(setattr, LF, "FORMATS_PATH", self._orig)

    def _post(self, token=True, **fields):
        data = dict(fields)
        if token:
            data["csrf"] = self.server.CSRF
        return self.client.post("/format", data=data, follow_redirects=False)

    def test_a_known_format_is_stored_and_redirects_to_the_room_that_shows_it(self):
        r = self._post(league_id="L9", format=LF.CHOPPED)
        self.assertEqual(r.status_code, 303)
        self.assertEqual(r.headers["location"], "/league/L9/league")
        self.assertEqual(LF.format_state("L9").label, LF.CHOPPED)

    def test_an_unknown_label_is_refused_and_nothing_is_stored(self):
        r = self._post(league_id="L9", format="Survivor")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(LF.format_state("L9").label, "",
                         "a label no room understands was stored; it reads as 'nothing set'")

    def test_standard_clears_through_the_route_too(self):
        LF.set_format_override("L9", LF.BEST_BALL)
        self.assertEqual(self._post(league_id="L9", format=LF.STANDARD).status_code, 303)
        self.assertEqual(LF.format_state("L9").label, "")

    def test_a_post_with_no_league_named_changes_nothing(self):
        self.assertEqual(self._post(league_id="", format=LF.CHOPPED).status_code, 400)

    def test_the_route_refuses_a_form_without_this_servers_token(self):
        r = self._post(token=False, league_id="L9", format=LF.CHOPPED)
        self.assertEqual(r.status_code, 403)
        self.assertEqual(LF.format_state("L9").label, "")


class TheProducerItselfWritesTheClaim(unittest.TestCase):
    """ALSO FOUND BY MUTATION. `fx["format_removes"] = dict(_fmt.removed)` -> `= {}` SURVIVED:
    every room test above builds its fixture with `with_format`, which asks `league_format`
    directly, so nothing exercised `from_snapshot`'s own write. That is `#437`'s finding
    exactly -- the tests read the fixture, so the producer was unguarded -- and it is the
    reason this class calls the producer rather than grepping it.
    """

    def setUp(self):
        self._tmp = tempfile.mkdtemp()
        self._orig = LF.FORMATS_PATH
        LF.FORMATS_PATH = pathlib.Path(self._tmp) / "formats.json"
        self.addCleanup(lambda: shutil.rmtree(self._tmp, ignore_errors=True))
        self.addCleanup(setattr, LF, "FORMATS_PATH", self._orig)

    @staticmethod
    def _snap(league_id):
        return {"league": {"league_id": league_id, "roster_positions": ["QB", "RB", "WR"]},
                "rosters": [], "users": [], "nfl_state": {}}

    def _fx(self, league_id):
        import live_source
        fx, _report = live_source.from_snapshot(self._snap(league_id), {}, {})
        return fx

    def test_from_snapshot_writes_the_removals_the_producer_actually_holds(self):
        LF.set_format_override("BB", LF.BEST_BALL)
        fx = self._fx("BB")
        self.assertEqual(fx["format_removes"], LF.REMOVED_BY[LF.BEST_BALL])
        self.assertTrue(fx["format_removes"], "the claim reached the fixture empty")

    def test_from_snapshot_writes_the_label_and_who_set_it(self):
        LF.set_format_override("CH", LF.CHOPPED)
        fx = self._fx("CH")
        self.assertEqual(fx["special_format"], LF.CHOPPED)
        self.assertEqual(fx["special_format_provenance"], LF.USER_SET)
        self.assertEqual(fx["special_format_why"], LF.WHY_MANUAL)

    def test_from_snapshot_writes_the_league_id_the_control_posts(self):
        self.assertEqual(self._fx("L77")["league_id"], "L77")

    def test_an_unset_league_gets_an_empty_claim_and_still_gets_the_reason(self):
        """`why_manual` travels even with nothing set: a surface offering the choice has to
        say why the choice is the owner's to make whether or not they have made it."""
        fx = self._fx("none")
        self.assertEqual(fx["special_format"], "")
        self.assertEqual(fx["format_removes"], {})
        self.assertEqual(fx["special_format_why"], LF.WHY_MANUAL)


class TheOverrideIsNoLongerStreamlitOnly(unittest.TestCase):
    """The ratchet for the finding itself, so it cannot quietly come back."""

    def test_a_producer_reads_the_override_not_only_the_streamlit_app(self):
        """THE WHOLE DEFECT IN ONE ASSERTION. `app.py` was the only importer of
        `league_format`, which is why a toggle the owner set changed nothing they could see."""
        src = (ROOT / "live_source.py").read_text()
        self.assertIn("league_format", src,
                      "the shared producer does not read the override; the rooms cannot see it")

    def test_the_streamlit_app_holds_no_second_copy_of_the_lifted_sentences(self):
        """`#126`/`#390`. Read through `ui_source`, never off disk -- `#433` failed exactly
        this way, and `test_ui_source` is the gate that caught it."""
        src = "\n".join(ui_source.units())
        self.assertNotIn("aren't reliably auto-detectable", src,
                         "the lifted help= text has grown a second home in the render path")

    def test_the_fixture_carries_the_claim_for_every_room(self):
        """One producer, six consumers. The keys must be on the fixture, not fetched per room."""
        import live_source
        src = (ROOT / "live_source.py").read_text()
        for key in ("special_format", "special_format_why", "special_format_provenance",
                    "format_removes", "league_id"):
            self.assertIn(f'fx["{key}"]', src, f"{key} is not written by the shared producer")
        self.assertTrue(hasattr(live_source, "from_snapshot"))


if __name__ == "__main__":
    unittest.main()
