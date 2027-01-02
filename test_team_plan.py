#!/usr/bin/env python3
"""`#492`: what this team is trying to do, and the one engine input it reaches.

THE OWNER VERIFIED THE GAP RATHER THAN ASSUMING IT. Searching `draft_room`, `pick_synthesis`
and `league_format` for `contend`, `rebuild`, `win_now` or `team_objective` returned nothing,
and what actually steered aggressive-versus-balanced was `UPSIDE_MODE_DEFAULT_ROUND = 15` --
the ROUND NUMBER. Nowhere could he say "I am contending in this league and rebuilding in that
one", and nothing read it. That is a capability he did not have, not a defect.

WHAT MAKES THE MAPPING DEFENSIBLE IS THAT IT INVENTS NO MAGNITUDE (`#56`). `compute_draft_board`
has had three modes since long before anybody asked for a team plan, each argued for on its
own terms, and a team horizon is exactly the question those three answer. `#492` lets the owner
pick one. The tests below defend that the three mode strings are the ENGINE'S -- derived from
`draft_room`'s own source, because it compares `mode` against bare literals and exports no
constants -- so a rename there cannot leave every plan silently pricing identically.

AND THE UNPLANNED CASE IS THE ONE THAT MATTERS MOST. The served Draft Room has passed
`mode="balanced"` since `#397`: a contender's posture, chosen by `live_source` and stated to
nobody. A league with no plan still prices exactly that, byte-identically, and the page now
says so instead of implying somebody chose it.
"""
import ast
import importlib.util
import json
import pathlib
import shutil
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent
R7 = ROOT / "ui_explore" / "round7"

import league_format as lf
import live_source as ls
import server


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class _Store(unittest.TestCase):
    """Every store test runs against a throwaway tree, never the owner's (`#432`)."""

    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self._keep = lf.FORMATS_PATH
        lf.FORMATS_PATH = self.tmp / "league_formats.json"

    def tearDown(self):
        lf.FORMATS_PATH = self._keep
        shutil.rmtree(self.tmp, ignore_errors=True)


class ThePlanIsStoredAndReadBack(_Store):

    def test_an_unset_league_has_no_plan(self):
        self.assertIsNone(lf.get_team_plan("L1"))

    def test_what_is_set_is_what_comes_back(self):
        for plan in lf.TEAM_PLANS:
            lf.set_team_plan("L1", plan)
            self.assertEqual(lf.get_team_plan("L1"), plan)

    def test_none_clears_it(self):
        lf.set_team_plan("L1", lf.REBUILDING)
        lf.set_team_plan("L1", None)
        self.assertIsNone(lf.get_team_plan("L1"))

    def test_an_unknown_plan_is_refused_rather_than_stored(self):
        """`set_format_override`'s own rule: a stored value nothing can interpret reads back as
        None and is indistinguishable from 'nothing set'."""
        with self.assertRaises(ValueError):
            lf.set_team_plan("L1", "Tanking")
        self.assertIsNone(lf.get_team_plan("L1"))

    def test_a_plan_written_by_something_else_that_we_cannot_read_is_None(self):
        lf.FORMATS_PATH.parent.mkdir(parents=True, exist_ok=True)
        lf.FORMATS_PATH.write_text(json.dumps({"L1": {"plan": "Tanking"}}))
        self.assertIsNone(lf.get_team_plan("L1"))

    def test_no_league_id_is_no_plan_and_does_not_raise(self):
        self.assertIsNone(lf.get_team_plan(None))
        self.assertIsNone(lf.get_team_plan(""))


class ThePlanSharesOneStoreWithTheOtherTwoAxes(_Store):
    """`#446`: two stores holding facts about one league cannot see each other. This store was
    built to carry more than one axis at `#450`, and the plan is the third."""

    def test_setting_a_plan_keeps_the_format(self):
        lf.set_format_override("L1", lf.CHOPPED)
        lf.set_team_plan("L1", lf.CONTENDING)
        self.assertEqual(lf.get_format_override("L1"), lf.CHOPPED)
        self.assertEqual(lf.get_team_plan("L1"), lf.CONTENDING)

    def test_setting_a_format_keeps_the_plan(self):
        lf.set_team_plan("L1", lf.REBUILDING)
        lf.set_format_override("L1", lf.BEST_BALL)
        self.assertEqual(lf.get_team_plan("L1"), lf.REBUILDING)

    def test_setting_a_plan_keeps_the_placeholder_arrangement(self):
        lf.set_placeholder_arrangement("L1", "K")
        lf.set_team_plan("L1", lf.RETOOLING)
        self.assertEqual(lf.get_placeholder_arrangement("L1"), "K")
        self.assertEqual(lf.get_team_plan("L1"), lf.RETOOLING)

    def test_clearing_the_plan_leaves_the_other_two(self):
        lf.set_format_override("L1", lf.CHOPPED)
        lf.set_placeholder_arrangement("L1", "K")
        lf.set_team_plan("L1", lf.REBUILDING)
        lf.set_team_plan("L1", None)
        self.assertEqual(lf.get_format_override("L1"), lf.CHOPPED)
        self.assertEqual(lf.get_placeholder_arrangement("L1"), "K")

    def test_one_league_does_not_reach_another(self):
        lf.set_team_plan("L1", lf.CONTENDING)
        self.assertIsNone(lf.get_team_plan("L2"))


class EveryModeThisMapsToIsOneTheEngineBranchesOn(unittest.TestCase):
    """THE HALF THAT COULD ROT IN SILENCE. `compute_draft_board` compares `mode` against bare
    string literals and exports no constants for them, so `PLAN_BOARD_MODE` spells them a
    second time. A rename in `draft_room` would leave all three unreachable and every plan
    would price identically with nothing failing -- so the accepted set is DERIVED from that
    module's own source rather than trusted."""

    @classmethod
    def setUpClass(cls):
        cls.tree = ast.parse((ROOT / "draft_room.py").read_text())

    def _branched_on(self):
        """Mode strings `draft_room` COMPARES against. A typo in one of these silently
        changes behaviour, which is what makes them worth deriving."""
        found = set()
        for node in ast.walk(self.tree):
            if not isinstance(node, ast.Compare):
                continue
            names = [node.left] + list(node.comparators)
            if not any(isinstance(n, ast.Name) and n.id == "mode" for n in names):
                continue
            for n in names:
                if isinstance(n, ast.Constant) and isinstance(n.value, str):
                    found.add(n.value)
        return found

    def _reported_as(self):
        """Mode strings `draft_room` WRITES onto its own rows (`scored["mode"] = ...`).

        THE FIRST VERSION OF THIS CLASS HAD ONLY `_branched_on` AND FAILED, correctly, and the
        failure is the finding: `"balanced"` is not a literal the engine tests for. It is the
        implicit else -- `use_upside` is `mode == "upside" or (mode == "auto" and ...)`, so ANY
        other string gives balanced behaviour. The engine's own name for that path comes from
        the line that stamps it onto the frame, which is why the vocabulary is the union of
        the two and not of either alone.
        """
        found = set()
        for node in ast.walk(self.tree):
            if not isinstance(node, ast.Assign) or not isinstance(node.value, ast.Constant):
                continue
            if not isinstance(node.value.value, str):
                continue
            for target in node.targets:
                if (isinstance(target, ast.Subscript)
                        and isinstance(target.slice, ast.Constant)
                        and target.slice.value == "mode"):
                    found.add(node.value.value)
        return found

    def _vocabulary(self):
        return self._branched_on() | self._reported_as()

    def test_both_derivations_find_something(self):
        """Either coming back empty would make every assertion below vacuous."""
        self.assertGreaterEqual(len(self._branched_on()), 2)
        self.assertGreaterEqual(len(self._reported_as()), 1)

    def test_every_planned_mode_is_in_the_engines_own_vocabulary(self):
        known = self._vocabulary()
        for plan, mode in ls.PLAN_BOARD_MODE.items():
            with self.subTest(plan=plan):
                self.assertIn(mode, known, f"{plan} prices in a mode draft_room never names")

    def test_the_unplanned_mode_is_in_it_too(self):
        self.assertIn(ls.UNPLANNED_BOARD_MODE, self._vocabulary())

    def test_the_two_modes_that_CHANGE_behaviour_are_branch_literals(self):
        """The distinction worth pinning: `auto` and `upside` are tested for, so a rename
        there makes a plan silently price balanced. `balanced` cannot break that way."""
        branched = self._branched_on()
        for plan in (lf.RETOOLING, lf.REBUILDING):
            with self.subTest(plan=plan):
                self.assertIn(ls.PLAN_BOARD_MODE[plan], branched)
        self.assertNotIn(ls.UNPLANNED_BOARD_MODE, branched,
                         "balanced became a branch literal; this test's reasoning is stale")

    def test_every_plan_has_a_mode_and_no_mode_has_two_plans(self):
        self.assertEqual(set(ls.PLAN_BOARD_MODE), set(lf.TEAM_PLANS))
        self.assertEqual(len(set(ls.PLAN_BOARD_MODE.values())), len(lf.TEAM_PLANS),
                         "two plans price identically, so choosing between them does nothing")


class TheUnplannedBoardIsEXACTLYWhatItWasBefore(_Store):
    """`#452`'s rule applied to a behaviour change: a league nobody has set a plan for must
    price byte-identically to the way it did before this item existed. The literal
    `mode="balanced"` that `draft_board_from` carried since `#397` is the thing to match."""

    def test_no_plan_gives_the_mode_the_room_has_always_used(self):
        mode, why, plan = ls.board_mode_for("L1")
        self.assertEqual(mode, "balanced")
        self.assertIsNone(plan)
        self.assertIn("no plan is set", why)

    def test_the_call_site_passes_a_NAME_and_not_a_literal(self):
        """A second spelling of the default at the call site would drift from this one.

        ASKED OF THE CODE, NOT OF THE TEXT (`#387`). The first version searched the function's
        source for `mode="balanced"` and failed on the DOCSTRING, which quotes that exact call
        to explain why the two layers' defaults disagree. That is the fourth time in two
        sessions a check has been defeated by prose naming what it forbids -- `#475a`, `#487`,
        `#490` -- and the answer is the same every time: parse it.
        """
        tree = ast.parse((ROOT / "live_source.py").read_text())
        fn = next(n for n in ast.walk(tree)
                  if isinstance(n, ast.FunctionDef) and n.name == "draft_board_from")
        calls = [n for n in ast.walk(fn)
                 if isinstance(n, ast.Call) and any(
                     k.arg == "mode" for k in n.keywords)]
        self.assertEqual(len(calls), 1, "draft_board_from no longer makes exactly one "
                                        "mode-carrying call; this test is aimed at nothing")
        passed = next(k.value for k in calls[0].keywords if k.arg == "mode")
        self.assertIsInstance(passed, ast.Name,
                              "the board mode is a literal at the call site again")
        self.assertEqual(passed.id, "board_mode")

    def test_contending_gives_the_same_mode_but_is_not_the_same_answer(self):
        """`#190`: the plan travels beside the mode precisely because it is not derivable from
        it. Contending and 'nobody has said' price identically and mean different things."""
        lf.set_team_plan("L1", lf.CONTENDING)
        mode, why, plan = ls.board_mode_for("L1")
        self.assertEqual(mode, "balanced")
        self.assertEqual(plan, lf.CONTENDING)
        self.assertNotIn("no plan is set", why)

    def test_rebuilding_changes_the_mode(self):
        lf.set_team_plan("L1", lf.REBUILDING)
        mode, _why, plan = ls.board_mode_for("L1")
        self.assertEqual(plan, lf.REBUILDING)
        self.assertNotEqual(mode, ls.UNPLANNED_BOARD_MODE)

    def test_a_planned_reason_is_the_plans_MEANING_and_not_a_restatement(self):
        """`#453`. The strip already reads "Priced for: Rebuilding [upside]", so a sentence
        under it saying "you set this league to Rebuilding and the board is priced upside" is
        one fact twice. What a reader lacks is what that plan MEANS."""
        for plan in lf.TEAM_PLANS:
            lf.set_team_plan("L1", plan)
            mode, why, _p = ls.board_mode_for("L1")
            with self.subTest(plan=plan):
                self.assertEqual(why, lf.PLAN_MEANS[plan])
                self.assertNotIn(plan, why, "the reason restates the plan the strip shows")
                self.assertNotIn(mode, why, "the reason restates the mode the strip shows")


class TheStripSaysWhichPostureAndWhetherAnybodyChoseIt(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.drf = _load("r7_draft_plan", R7 / "build_draft.py")

    def test_a_board_with_no_mode_renders_nothing(self):
        """A fixture written before `#492` must not have a posture asserted about it."""
        self.assertEqual(self.drf.plan_strip({"pick_label": "1.09"}), "")

    def test_the_unplanned_strip_carries_the_producers_reason(self):
        mode, why, plan = ls.board_mode_for(None)
        out = self.drf.plan_strip({"board_mode": mode, "board_mode_why": why,
                                   "team_plan": plan, "team_plan_why": lf.WHY_NO_PLAN})
        self.assertIn(mode, out)
        self.assertIn("unstated default", out)

    def test_the_planned_strip_names_the_plan(self):
        out = self.drf.plan_strip({"board_mode": "upside", "board_mode_why": "because",
                                   "team_plan": lf.REBUILDING})
        self.assertIn(lf.REBUILDING, out)

    def test_no_source_dash_reaches_the_strip(self):
        """`#435`: ` -- ` is how this codebase spells an em dash IN SOURCE, and a page that
        prints it raw shows two dash styles in one paragraph. Found by looking at the rendered
        page, as it was the first time."""
        _m, why, _p = ls.board_mode_for(None)
        self.assertIn(" -- ", why, "the producer sentence no longer carries the case")
        out = self.drf.plan_strip({"board_mode": "balanced", "board_mode_why": why,
                                   "team_plan": None, "team_plan_why": lf.WHY_NO_PLAN})
        self.assertNotIn(" -- ", out)
        self.assertIn("&mdash;", out)


class BothArmsReachACommittedPage(unittest.TestCase):
    """`#445`, and `#490`'s repeat of it: a state no committed page carries is measured by
    nothing. The UNPLANNED arm is what every league the owner owns looks like today; the
    PLANNED arm is the one the setting exists for."""

    @staticmethod
    def _html(name):
        return (R7 / f"{name}.html").read_text()

    def test_the_loud_draft_page_carries_the_unplanned_arm(self):
        html = self._html("draft")
        self.assertIn('class="pstrip"', html)
        self.assertIn("unstated default", html)

    def test_the_placeholder_draft_page_carries_the_planned_arm(self):
        html = self._html("draft_placeholders")
        self.assertIn('class="pstrip"', html)
        self.assertIn(lf.REBUILDING, html)

    def test_the_two_arms_are_not_the_same_page(self):
        self.assertNotIn("unstated default", self._html("draft_placeholders"))

    def test_a_committed_page_offers_the_control(self):
        html = self._html("league_placeholders")
        self.assertIn('action="/team-plan"', html)
        for plan in lf.TEAM_PLANS:
            self.assertIn(f'value="{plan}"', html)

    def test_the_control_shows_nobody_has_said_as_the_chosen_option(self):
        html = self._html("league_placeholders")
        self.assertIn('<option value="" selected>nobody has said</option>', html)

    def test_the_control_says_what_the_plan_does_not_reach(self):
        self.assertIn("Roster and Matchup rooms", self._html("league_placeholders"))


class ThePanelPlacesAndDoesNotCompose(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.lgu = _load("r7_league_plan", R7 / "build_league.py")

    def test_the_options_come_from_the_one_home(self):
        out = self.lgu.plan_panel({"league_id": "L9"})
        for plan in lf.TEAM_PLANS:
            self.assertIn(f'value="{plan}"', out)

    def test_a_set_plan_is_the_selected_option_and_its_meaning_is_shown(self):
        out = self.lgu.plan_panel({"league_id": "L9", "team_plan": lf.REBUILDING,
                                   "team_plan_means": lf.PLAN_MEANS[lf.REBUILDING]})
        self.assertIn(f'value="{lf.REBUILDING}" selected', out)
        self.assertIn("next two", out)

    def test_an_unset_plan_shows_the_reason_and_not_a_meaning(self):
        out = self.lgu.plan_panel({"league_id": "L9"})
        self.assertIn("Nobody has said", out)
        for means in lf.PLAN_MEANS.values():
            self.assertNotIn(means[:40], out)

    def test_no_league_id_draws_no_form(self):
        """`#365`: no dead doors. A form with no league to name posts into the void."""
        out = self.lgu.plan_panel({})
        self.assertNotIn("<form", out)
        self.assertIn("nothing for the form to name", out)

    def test_the_empty_option_is_the_selected_one_until_somebody_picks(self):
        """`#187`: Contending and "nobody has said" price the board identically, so the ONLY
        thing that distinguishes them is that one was chosen. A page that drew Contending as
        selected would destroy that distinction at the point where the owner makes it.

        ASKED OF THE BUILDER, NOT OF THE COMMITTED PAGE, and that is the repair: the first
        version of this check read `league_placeholders.html`, so a mutation of the builder
        left the stale HTML passing and SURVIVED the battery.
        """
        out = self.lgu.plan_panel({"league_id": "L9"})
        self.assertIn('<option value="" selected>', out)
        for plan in lf.TEAM_PLANS:
            self.assertNotIn(f'value="{plan}" selected', out)

    def test_a_chosen_plan_takes_the_selection_off_the_empty_option(self):
        out = self.lgu.plan_panel({"league_id": "L9", "team_plan": lf.CONTENDING})
        self.assertIn('<option value="">', out)
        self.assertNotIn('<option value="" selected>', out)

    def test_the_panel_writes_no_sentence_of_its_own(self):
        """`#338`: the page places the producer's words. Every sentence on it has to be one
        `league_format` owns, or the module has started writing prose about the domain."""
        out = self.lgu.plan_panel({"league_id": "L9"})
        self.assertIn(lf.WHY_NO_PLAN.split(" -- ")[0][:50], out)
        self.assertIn(lf.WHAT_A_PLAN_STEERS.split(" -- ")[0][:50], out)


class TheRouteRefusesWhatTheStoreWouldRefuse(_Store):
    """THE ROUTE'S OWN GUARD, which the first battery left undefended -- arm N removed it and
    SURVIVED, because every test of a bad plan went through the store. A route that passed an
    unknown plan down would turn a clean 400 into a 500 from the exception handler, and the
    owner would see "Could not save / data/ may not be writable" about a typo."""

    def setUp(self):
        super().setUp()
        from starlette.testclient import TestClient
        import server as _server
        self.server = _server
        self.client = TestClient(_server.app)

    def post(self, **fields):
        fields.setdefault("csrf", self.server.CSRF)
        return self.client.post("/team-plan", data=fields, follow_redirects=False)

    def test_a_good_plan_saves_and_redirects(self):
        r = self.post(league_id="L1", plan=lf.REBUILDING)
        self.assertEqual(r.status_code, 303)
        self.assertEqual(lf.get_team_plan("L1"), lf.REBUILDING)

    def test_an_unknown_plan_is_a_400_and_nothing_is_written(self):
        r = self.post(league_id="L1", plan="Tanking")
        self.assertEqual(r.status_code, 400, "an unknown plan did not get a clean refusal")
        self.assertIn(b"Tanking", r.content)
        self.assertIsNone(lf.get_team_plan("L1"))

    def test_an_empty_plan_clears_rather_than_being_refused(self):
        lf.set_team_plan("L1", lf.CONTENDING)
        r = self.post(league_id="L1", plan="")
        self.assertEqual(r.status_code, 303)
        self.assertIsNone(lf.get_team_plan("L1"))

    def test_no_league_id_is_a_400(self):
        r = self.post(plan=lf.CONTENDING)
        self.assertEqual(r.status_code, 400)

    def test_no_token_is_a_403(self):
        r = self.client.post("/team-plan", data={"league_id": "L1", "plan": lf.CONTENDING},
                             follow_redirects=False)
        self.assertEqual(r.status_code, 403)
        self.assertIsNone(lf.get_team_plan("L1"))


class TheRouteIsRegisteredAndDeclared(unittest.TestCase):

    def test_it_is_in_the_one_home_for_what_this_server_writes(self):
        self.assertIn("/team-plan", server.WRITES)
        fn, _what = server.WRITES["/team-plan"]
        self.assertEqual(fn, "league_format.set_team_plan")

    def test_the_route_exists_and_is_a_post(self):
        routes = {r.path: r for r in server.app.routes if hasattr(r, "path")}
        self.assertIn("/team-plan", routes)
        self.assertIn("POST", routes["/team-plan"].methods)

    def test_the_claim_standing_note_no_longer_says_it_is_the_only_opinion(self):
        """It was true when it was written and `#492` made it false. A line nothing derives
        has to be corrected by hand, which is why this test exists rather than a gate."""
        src = (ROOT / "server.py").read_text()
        self.assertNotIn("THE ONLY WRITE HERE THAT IS THE OWNER'S OPINION", src)


if __name__ == "__main__":
    unittest.main()
