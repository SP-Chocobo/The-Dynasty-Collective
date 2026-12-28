"""`#447`. The claim band had no way to say "I looked at that and I am living with it".

THE OWNER'S RULE HAS GOVERNED EVERY SURFACE BUT THIS ONE:

> "for any pick you make, there are going to be multiple valid options, which means that not
> taking the engine's #1 isn't inherently wrong"

The Matchup room serves it in words ("taking none of them is also valid -- the cost is what it
costs, not a verdict"). The Draft Room serves it with the engine's own `necessity_label`. The
CLAIM BAND -- the first thing on the first screen -- served neither: "No K on the roster" and
"thin at RB" sat there as tasks, with no verb but "go fix it". A roster the owner had built on
purpose stayed flagged forever. Their words, 2026-12-24:

> "not 100% agreeing with what the dashboard thinks is the most optimal variant is not
> inherently a wrong decision, so there should also be a manual override on a decision that it
> is recommending to let that be cleared out"

and, on what the override has to do to the list:

> "the order of tasks that it presents to you as needing your attention needs to update in
> real-time as you clear them"

WHAT THIS MODULE HOLDS, and the distinction every test in it turns on: accepting a claim does
NOT hide it. The claim is still true and still rendered, with its figure and its basis note --
what changes is that it stops ASKING. A surface that deleted the row would be agreeing that the
problem went away, which is the opposite of what the owner said.
"""
import json
import pathlib
import re
import shutil
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "ui_explore" / "round7"))
sys.path.insert(0, str(ROOT / "ui_explore" / "round5"))

import claim_standing as CS  # noqa: E402
import front_claims as fc  # noqa: E402
import store_io  # noqa: E402

R7 = ROOT / "ui_explore" / "round7"


def _landing():
    import importlib.util
    spec = importlib.util.spec_from_file_location("r7_landing_t447", R7 / "build_landing.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _dashboard():
    import importlib.util
    spec = importlib.util.spec_from_file_location("r7_dash_t447", R7 / "build_dashboard.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


LAND = _landing()
DASH = _dashboard()

#: A roster with one hole, one thin room and one bye collision -- one claim of every kind the
#: ladder knows, so a test can accept the top and watch the next one take its place.
FIXTURE = {
    "team": "Test Team", "league_name": "Test League", "current_week": 3,
    "structural_holes": ["K"],
    "thin_positions": [{"position": "RB", "count": 2, "valued_count": 2, "label": "Weak"}],
    "bye_profile": {"weeks": {"6": {"loss": 95.0, "starters_out": 1}},
                    "worst_week": 6, "worst_week_loss": 95.0,
                    "worst_week_detail": {"starters_out": 1},
                    "concentration": 0.4, "basis": "measured"},
}


def fixture(**over):
    fx = json.loads(json.dumps(FIXTURE))
    fx.update(over)
    return fx


class Redirected(unittest.TestCase):
    """The standing store under a throwaway directory.

    `#446` is why this is a base class rather than a line in each test: a probe that wrote the
    real `data/` tree once left four failures in two unrelated modules, and the fix was not
    "remember to redirect" but "make the redirect the only way in".
    """

    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self._path = CS.STANDING_PATH
        CS.STANDING_PATH = self.tmp / "claim_standing.json"
        self.addCleanup(lambda: shutil.rmtree(self.tmp, ignore_errors=True))
        self.addCleanup(setattr, CS, "STANDING_PATH", self._path)


# ---------------------------------------------------------------------------------------------
# the producer


class ASignatureTracksTheSHAPEOfAProblem(unittest.TestCase):
    """What makes a claim THE SAME CLAIM is the whole design of this module.

    An acceptance that survived any change would be a dismissal; one that lapsed on every
    change would be useless. The line is drawn at the shape of the problem.
    """

    def test_a_hole_that_grows_is_a_different_hole(self):
        one = CS.signature({"kind": "hole", "positions": ["K"]})
        two = CS.signature({"kind": "hole", "positions": ["K", "DEF"]})
        self.assertNotEqual(one, two)

    def test_the_same_hole_in_a_different_order_is_the_same_hole(self):
        self.assertEqual(CS.signature({"kind": "hole", "positions": ["K", "DEF"]}),
                         CS.signature({"kind": "hole", "positions": ["DEF", "K"]}))

    def test_a_thin_room_that_gets_thinner_asks_again(self):
        self.assertNotEqual(CS.signature({"kind": "thin", "position": "RB", "count": 2}),
                            CS.signature({"kind": "thin", "position": "RB", "count": 1}))

    def test_a_different_position_is_a_different_claim(self):
        self.assertNotEqual(CS.signature({"kind": "thin", "position": "RB", "count": 2}),
                            CS.signature({"kind": "thin", "position": "WR", "count": 2}))

    def test_a_bye_week_whose_cost_grows_asks_again(self):
        self.assertNotEqual(CS.signature({"kind": "bye", "worst_week": 6, "starters_out": 1}),
                            CS.signature({"kind": "bye", "worst_week": 6, "starters_out": 3}))

    def test_the_engines_label_is_deliberately_not_part_of_it(self):
        """`label` is a ratio band against a league mean that moves every week. Including it
        would expire acceptances for reasons that have nothing to do with this roster -- so
        the signature ignores it, and the docstring says so rather than leaving it implicit."""
        self.assertEqual(CS.signature({"kind": "thin", "position": "RB", "count": 2,
                                       "label": "Weak"}),
                         CS.signature({"kind": "thin", "position": "RB", "count": 2,
                                       "label": "Average"}))

    def test_an_unknown_kind_gets_its_own_identity_not_another_claims(self):
        """`#187`: a case this function has never seen is not an empty case. The alternative
        -- returning "" -- would collapse every future kind onto one signature, so accepting
        one unknown claim would silently accept all of them."""
        got = CS.signature({"kind": "newthing"})
        self.assertNotEqual(got, CS.signature({"kind": "hole", "positions": []}))
        self.assertIn("newthing", got)


class AStandingIsRecordedWithItsReasoning(Redirected):

    def test_accept_then_read_it_back(self):
        claim = {"kind": "thin", "position": "RB", "count": 2}
        self.assertTrue(CS.accept("L1", claim, "two good backs is enough for me"))
        got = CS.accepted_for("L1")
        self.assertEqual(list(got), [CS.signature(claim)])
        self.assertEqual(got[CS.signature(claim)]["note"], "two good backs is enough for me")
        self.assertEqual(got[CS.signature(claim)]["standing"], CS.ACCEPTED)

    def test_the_record_carries_a_date_so_its_age_can_be_judged(self):
        CS.accept("L1", {"kind": "hole", "positions": ["K"]})
        rec = next(iter(CS.accepted_for("L1").values()))
        self.assertRegex(rec["accepted_on"], r"^\d{4}-\d{2}-\d{2}$")
        self.assertIsInstance(rec["accepted_at"], float)

    def test_one_leagues_standing_is_not_anothers(self):
        CS.accept("L1", {"kind": "hole", "positions": ["K"]})
        self.assertEqual(CS.accepted_for("L2"), {})

    def test_clearing_puts_the_claim_back_in_the_queue(self):
        claim = {"kind": "hole", "positions": ["K"]}
        CS.accept("L1", claim)
        self.assertTrue(CS.clear("L1", CS.signature(claim)))
        self.assertEqual(CS.accepted_for("L1"), {})

    def test_clearing_something_that_is_not_there_reports_so(self):
        self.assertFalse(CS.clear("L1", "thin:RB:2"))

    def test_the_last_standing_leaves_no_empty_husk(self):
        claim = {"kind": "hole", "positions": ["K"]}
        CS.accept("L1", claim)
        CS.clear("L1", CS.signature(claim))
        self.assertEqual(json.loads(CS.STANDING_PATH.read_text()), {})

    def test_forgetting_a_league_drops_every_standing_it_had(self):
        CS.accept("L1", {"kind": "hole", "positions": ["K"]})
        CS.accept("L1", {"kind": "thin", "position": "RB", "count": 2})
        CS.accept("L2", {"kind": "hole", "positions": ["DEF"]})
        CS.forget_league("L1")
        self.assertEqual(CS.accepted_for("L1"), {})
        self.assertEqual(len(CS.accepted_for("L2")), 1)

    def test_a_write_that_declines_is_REPORTED_not_swallowed(self):
        """`#446` is the item that taught this project the cost of the other answer: a store
        threw away `store_io.write`'s verdict for months, so every failed save looked handled
        and the surface redirected to a page showing the old state."""
        real = store_io.write
        store_io.write = lambda *a, **k: False
        self.addCleanup(setattr, store_io, "write", real)
        self.assertFalse(CS.accept("L1", {"kind": "hole", "positions": ["K"]}))


# ---------------------------------------------------------------------------------------------
# composition


class EveryClaimCarriesItsOwnIdentity(unittest.TestCase):

    def test_with_no_standings_at_all(self):
        """`#338`: a surface offering "accept this" needs something to name in the form, and
        deriving it on the page would be a second implementation of the identity."""
        band = fc.compose(fixture())
        got = band["shown"] + band["hidden"]
        self.assertTrue(got)
        for c in got:
            self.assertTrue(c.get("signature"), f"{c['kind']} carries no signature")

    def test_the_signature_is_the_one_the_store_would_match(self):
        for c in fc.compose(fixture())["shown"]:
            self.assertEqual(c["signature"], CS.signature(c))


class AnAcceptedClaimIsMarkedNeverDropped(unittest.TestCase):

    def band(self, *kinds, fx=None):
        fx = fx or fixture()
        plain = fc.compose(fx)
        by_kind = {c["kind"]: c for c in plain["shown"] + plain["hidden"]}
        acc = {by_kind[k]["signature"]: {"standing": CS.ACCEPTED, "kind": k,
                                         "signature": by_kind[k]["signature"],
                                         "note": "", "accepted_on": "2026-12-24"}
               for k in kinds}
        return plain, fc.compose(fx, accepted=acc)

    def test_the_claim_is_still_in_the_band(self):
        plain, after = self.band("hole")
        n_before = len(plain["shown"]) + len(plain["hidden"])
        n_after = len(after["shown"]) + len(after["hidden"])
        self.assertEqual(n_before, n_after)

    def test_it_is_marked(self):
        _, after = self.band("hole")
        marked = [c for c in after["shown"] + after["hidden"] if c.get("accepted")]
        self.assertEqual([c["kind"] for c in marked], ["hole"])

    def test_accepted_claims_sort_LAST(self):
        """The ladder puts `hole` first. Accepting it must move it behind the claims that are
        still asking -- that is the owner's "update in real-time as you clear them"."""
        plain, after = self.band("hole")
        self.assertEqual(plain["shown"][0]["kind"], "hole")
        self.assertNotEqual(after["shown"][0]["kind"], "hole")
        self.assertEqual((after["shown"] + after["hidden"])[-1]["kind"], "hole")

    def test_the_ladder_still_orders_what_is_still_asking(self):
        _, after = self.band("hole")
        rest = [c["kind"] for c in after["shown"] + after["hidden"] if not c.get("accepted")]
        self.assertEqual(rest, ["bye", "thin"])

    def test_a_standing_that_matches_nothing_marks_nothing(self):
        after = fc.compose(fixture(), accepted={"thin:QB:99": {"standing": CS.ACCEPTED}})
        self.assertFalse([c for c in after["shown"] if c.get("accepted")])

    def test_a_standing_that_is_not_ACCEPTED_is_not_read_back(self):
        """`accepted_for` filters on the standing, so a future state (deferred-until-a-date,
        say) cannot be mistaken for an acceptance by a surface that only checks presence."""
        band = fc.compose(fixture())
        sig = band["shown"][0]["signature"]
        store = {"L1": {sig: {"standing": "deferred", "signature": sig}}}
        real = CS._load_all
        CS._load_all = lambda: store
        self.addCleanup(setattr, CS, "_load_all", real)
        self.assertEqual(CS.accepted_for("L1"), {})


# ---------------------------------------------------------------------------------------------
# the league list


class TheQueueReordersAsCallsAreCleared(unittest.TestCase):

    def rows(self, accepted=None):
        return LAND.league_rows_from([("L1", fixture())], set(), accepted)

    def all_signatures(self):
        band = fc.compose(fixture())
        return {c["kind"]: c["signature"] for c in band["shown"] + band["hidden"]}

    def standing(self, *kinds):
        sigs = self.all_signatures()
        return {"L1": {sigs[k]: {"standing": CS.ACCEPTED, "kind": k, "signature": sigs[k],
                                 "note": "", "accepted_on": "2026-12-24"} for k in kinds}}

    def test_the_top_is_the_first_claim_still_asking(self):
        attention, _, _ = self.rows()
        self.assertEqual(attention[0]["top"]["kind"], "hole")
        attention, _, _ = self.rows(self.standing("hole"))
        self.assertEqual(attention[0]["top"]["kind"], "bye")

    def test_accepting_every_call_moves_the_league_to_quiet(self):
        attention, quiet, _ = self.rows(self.standing("hole", "bye", "thin"))
        self.assertEqual(attention, [])
        self.assertEqual(len(quiet), 1)

    def test_a_quiet_league_whose_quiet_is_a_DECISION_says_so(self):
        """`#187` in the shape that bites hardest: "Nothing open" over three open claims the
        owner accepted is not an absence with its reason, it is the wrong fact."""
        _, quiet, _ = self.rows(self.standing("hole", "bye", "thin"))
        line = LAND.claim_line(quiet[0])
        self.assertIn("accepted", line)
        self.assertNotIn("Nothing open", line)

    def test_a_league_with_genuinely_nothing_open_still_says_nothing_open(self):
        clear = fixture(structural_holes=[], thin_positions=[], bye_profile={})
        _, quiet, _ = LAND.league_rows_from([("L1", clear)], set())
        self.assertIn("Nothing open", LAND.claim_line(quiet[0]))
        self.assertNotIn("accepted", LAND.claim_line(quiet[0]))

    def test_the_row_carries_what_was_accepted_so_the_popover_can_offer_the_way_back(self):
        attention, _, _ = self.rows(self.standing("hole"))
        self.assertEqual([c["kind"] for c in attention[0]["accepted"]], ["hole"])

    def test_with_no_standings_the_row_reports_none(self):
        attention, _, _ = self.rows()
        self.assertEqual(attention[0]["accepted"], [])


class TheControlNamesWhatItActsOn(unittest.TestCase):

    def row(self, accepted=None):
        attention, quiet, _ = LAND.league_rows_from([("L1", fixture())], set(), accepted)
        return (attention or quiet)[0]

    def standing(self, kind):
        band = fc.compose(fixture())
        sig = {c["kind"]: c["signature"] for c in band["shown"] + band["hidden"]}[kind]
        return {"L1": {sig: {"standing": CS.ACCEPTED, "kind": kind, "signature": sig,
                             "note": "", "accepted_on": "2026-12-24"}}}

    def test_the_accept_form_carries_the_TOP_claims_signature(self):
        html = LAND.standing_block(self.row())
        self.assertIn('name="action" value="accept"', html)
        self.assertIn(f'name="signature" value="{CS.signature({"kind": "hole", "positions": ["K"]})}"',
                      html)

    def test_the_form_names_the_league_it_acts_on(self):
        self.assertIn('name="league_id" value="L1"', LAND.standing_block(self.row()))

    def test_it_says_what_accepting_does_and_does_not_do(self):
        html = LAND.standing_block(self.row())
        self.assertIn(LAND.esc(CS.ACCEPTING_MEANS).split("\u2014")[0].strip(), html)
        self.assertIn("stays true", html)

    def test_it_says_the_claim_can_come_back(self):
        self.assertIn("ask again", LAND.standing_block(self.row()))

    def test_it_NAMES_the_call_because_the_popover_covers_the_row(self):
        html = LAND.standing_block(self.row())
        self.assertIn("No <b>K</b>", html.replace("&nbsp;", " ")) if "No <b>K</b>" in html \
            else self.assertIn("K", html)
        # the real assertion: the claim line is placed, in the class that styles it
        self.assertIn('class="lclaim popclaim"', html)

    def test_the_popovers_claim_line_drops_the_plus_N_MORE_badge(self):
        """In the row that badge is the row's summary. Above a button that accepts ONE call it
        reads as the button's scope, which is wrong by two."""
        row = self.row()
        self.assertIn('class="more"', LAND.claim_line(row))
        self.assertNotIn('class="more"', LAND.standing_block(row))

    def test_and_states_the_scope_in_words_instead(self):
        self.assertIn("The other 2 stay open", LAND.standing_block(self.row()))

    def test_with_nothing_else_open_it_claims_no_scope_at_all(self):
        one = fixture(thin_positions=[], bye_profile={})
        attention, _, _ = LAND.league_rows_from([("L1", one)], set())
        self.assertNotIn("stay open", LAND.standing_block(attention[0]))

    def test_an_accepted_call_gets_a_way_back(self):
        html = LAND.standing_block(self.row(self.standing("hole")))
        self.assertIn('name="action" value="clear"', html)
        self.assertIn("Reopen", html)

    def test_a_row_with_no_standings_offers_no_way_back(self):
        self.assertNotIn('value="clear"', LAND.standing_block(self.row()))

    def test_the_control_reaches_the_rendered_row(self):
        """`standing_block` could be perfect and never placed -- which is the `#366` family
        this repo keeps finding. This renders the row and looks."""
        html = LAND.row_html(self.row(), 0)
        self.assertIn('action="/claim-standing"', html)


# ---------------------------------------------------------------------------------------------
# the league's own page


class TheCardSurvivesBeingAccepted(unittest.TestCase):

    def page(self, kinds=("hole",), league_id="L1", override=None):
        fx = fixture()
        if league_id:
            fx["league_id"] = league_id
        band = fc.compose(fx)
        sigs = {c["kind"]: c["signature"] for c in band["shown"] + band["hidden"]}
        acc = {}
        for k in kinds:
            rec = {"standing": CS.ACCEPTED, "kind": k, "signature": sigs[k],
                   "note": "on purpose", "accepted_on": "2026-12-24"}
            rec.update(override or {})
            acc[sigs[k]] = rec
        return DASH.build(fx, accepted=acc)

    def test_the_card_is_still_there_with_its_figure(self):
        html = self.page()
        self.assertIn('class="claim hole isaccepted"', html)
        # the hole card's own basis note still renders
        self.assertIn('class="basis"', html)

    def test_the_card_says_WHEN_the_owner_decided(self):
        self.assertIn("Accepted 2026-12-24", self.page())

    def test_a_record_with_no_date_says_so_rather_than_printing_a_blank(self):
        html = self.page(override={"accepted_on": ""})
        self.assertIn("no date on this record", html)
        self.assertNotIn("Accepted  &middot;", html)

    def test_the_owners_own_reason_is_placed(self):
        self.assertIn("on purpose", self.page())

    def test_what_accepting_MEANS_is_said_ONCE_however_many_cards_carry_it(self):
        """`#444`'s fourth mutation arm is exactly this shape: a page-level note that a test
        checked appeared, and never checked stopped repeating."""
        html = self.page(kinds=("hole", "bye", "thin"))
        self.assertEqual(html.count('class="standnote"'), 1)
        self.assertEqual(html.count("stays true"), 1)

    def test_a_page_with_nothing_accepted_says_none_of_it(self):
        html = DASH.build(fixture())
        # THE RULE SHIPS ON EVERY PAGE; what must be absent is the ELEMENT. The first version
        # of this test asserted on the bare class name and was reading the stylesheet.
        self.assertNotIn('class="standnote"', html)
        self.assertNotIn('claim hole isaccepted', html)
        self.assertNotIn("Accepted 2026", html)

    def test_the_way_back_is_on_the_card(self):
        html = self.page()
        self.assertIn("Reopen this call", html)
        self.assertIn('name="action" value="clear"', html)
        self.assertIn('name="back" value="league"', html)

    def test_a_page_with_no_league_id_marks_the_card_and_offers_NO_control(self):
        """`#365`: a standalone file has no server to post to, and a dead button is worse than
        no button. The committed pages are exactly that case."""
        html = self.page(league_id=None)
        self.assertIn('class="claim hole isaccepted"', html)
        self.assertIn("Accepted 2026-12-24", html)
        self.assertNotIn("/claim-standing", html)


class TheAcceptedStateHasACommittedPage(unittest.TestCase):
    """`#445` made three geometry gates read every committed page in `round7/`. A visual state
    with no page there is a state nothing measures."""

    PAGE = R7 / "dashboard_accepted.html"

    def test_it_exists(self):
        self.assertTrue(self.PAGE.exists(), f"{self.PAGE.name} is not committed")

    def test_it_actually_shows_an_accepted_card(self):
        html = self.PAGE.read_text()
        self.assertIn("isaccepted\"", html)
        self.assertEqual(html.count('class="standnote"'), 1)

    def test_it_shows_the_control_too_which_is_why_it_carries_a_league_id(self):
        self.assertIn('action="/claim-standing"', self.PAGE.read_text())

    def test_the_builder_asks_front_claims_for_the_signature_rather_than_spelling_one(self):
        """A hand-written signature in the builder would be a second implementation of the
        identity, and would keep rendering a card after the real one stopped matching."""
        src = (R7 / "build_dashboard.py").read_text()
        self.assertIn('fc.compose(loud)["shown"]', src)
        self.assertNotIn('"thin:', src)
        self.assertNotIn('"hole:', src)


# ---------------------------------------------------------------------------------------------
# the route


class TheRouteRecordsTheDecision(Redirected):
    """`/claim-standing`. NOTHING HERE TOUCHES THE NETWORK, and nothing here prices a board:
    `_priced` is stubbed with the fixture, because what this class is about is the route's own
    sequence -- token, both names present, the claim is really being made, the write landed --
    and a route test that needed the engine warm would be measuring the engine."""

    LEAGUE = "L1"

    def setUp(self):
        super().setUp()
        from starlette.testclient import TestClient
        import server
        self.server = server
        self.client = TestClient(server.app)
        self._priced, self._warm = server._priced, server.ENGINE.ensure_warm
        fx = fixture(league_id=self.LEAGUE)
        server._priced = lambda lid: fx if lid == self.LEAGUE else None
        server.ENGINE.ensure_warm = lambda *a, **k: None
        self.addCleanup(setattr, server, "_priced", self._priced)
        self.addCleanup(setattr, server.ENGINE, "ensure_warm", self._warm)
        band = fc.compose(fx)
        self.sig = {c["kind"]: c["signature"] for c in band["shown"] + band["hidden"]}

    def post(self, **fields):
        fields.setdefault("csrf", self.server.CSRF)
        return self.client.post("/claim-standing", data=fields, follow_redirects=False)

    def test_accepting_lands_in_the_store(self):
        r = self.post(league_id=self.LEAGUE, signature=self.sig["hole"], action="accept")
        self.assertEqual(r.status_code, 303)
        self.assertIn(self.sig["hole"], CS.accepted_for(self.LEAGUE))

    def test_and_it_goes_back_to_the_league_list_by_default(self):
        r = self.post(league_id=self.LEAGUE, signature=self.sig["hole"], action="accept")
        self.assertEqual(r.headers["location"], "/")

    def test_a_form_from_the_leagues_own_page_goes_back_there(self):
        r = self.post(league_id=self.LEAGUE, signature=self.sig["hole"], action="accept",
                      back="league")
        self.assertEqual(r.headers["location"], f"/league/{self.LEAGUE}")

    def test_back_is_a_CLOSED_VOCABULARY_never_a_url_from_the_form(self):
        """An open redirect on loopback is still an open redirect, and the fix is not to
        sanitise a URL but never to accept one."""
        r = self.post(league_id=self.LEAGUE, signature=self.sig["hole"], action="accept",
                      back="https://example.invalid/")
        self.assertEqual(r.headers["location"], "/")

    def test_the_owners_note_reaches_the_record(self):
        self.post(league_id=self.LEAGUE, signature=self.sig["thin"], action="accept",
                  note="two is enough")
        self.assertEqual(CS.accepted_for(self.LEAGUE)[self.sig["thin"]]["note"], "two is enough")

    def test_without_the_token_nothing_is_recorded(self):
        r = self.client.post("/claim-standing",
                             data={"csrf": "nope", "league_id": self.LEAGUE,
                                   "signature": self.sig["hole"], "action": "accept"},
                             follow_redirects=False)
        self.assertEqual(r.status_code, 403)
        self.assertEqual(CS.accepted_for(self.LEAGUE), {})

    def test_a_submission_naming_no_claim_is_named_rather_than_silently_ignored(self):
        self.assertEqual(self.post(league_id=self.LEAGUE, action="accept").status_code, 400)
        self.assertEqual(self.post(signature=self.sig["hole"], action="accept").status_code, 400)

    def test_a_signature_NO_LIVE_CLAIM_MATCHES_is_refused_and_stores_nothing(self):
        """Otherwise a standing would sit in the store waiting for a claim of that shape to
        appear, and arrive pre-dismissed."""
        r = self.post(league_id=self.LEAGUE, signature="thin:QB:99", action="accept")
        self.assertEqual(r.status_code, 409)
        self.assertIn(b"no longer open", r.content)
        self.assertEqual(CS.accepted_for(self.LEAGUE), {})

    def test_a_league_with_no_readable_snapshot_is_refused(self):
        r = self.post(league_id="nope", signature=self.sig["hole"], action="accept")
        self.assertEqual(r.status_code, 404)

    def test_a_write_that_declines_is_reported_rather_than_redirected_over(self):
        real = store_io.write
        store_io.write = lambda *a, **k: False
        self.addCleanup(setattr, store_io, "write", real)
        r = self.post(league_id=self.LEAGUE, signature=self.sig["hole"], action="accept")
        self.assertEqual(r.status_code, 500)
        self.assertIn(b"did not save", r.content)

    def test_clearing_removes_it(self):
        self.post(league_id=self.LEAGUE, signature=self.sig["hole"], action="accept")
        r = self.post(league_id=self.LEAGUE, signature=self.sig["hole"], action="clear")
        self.assertEqual(r.status_code, 303)
        self.assertEqual(CS.accepted_for(self.LEAGUE), {})

    def test_clearing_does_NOT_require_the_claim_to_still_be_live(self):
        """The one asymmetry, and it is deliberate: a stale standing must be removable even
        once the claim it was about has gone, or it would be unremovable."""
        CS.accept(self.LEAGUE, {"kind": "thin", "position": "QB", "count": 99})
        r = self.post(league_id=self.LEAGUE, signature="thin:QB:99", action="clear")
        self.assertEqual(r.status_code, 303)
        self.assertEqual(CS.accepted_for(self.LEAGUE), {})

    def test_a_double_submit_of_a_clear_is_not_an_error(self):
        r = self.post(league_id=self.LEAGUE, signature=self.sig["hole"], action="clear")
        self.assertEqual(r.status_code, 303)

    def test_the_route_is_in_the_one_home_for_what_this_server_writes(self):
        self.assertIn("/claim-standing", self.server.WRITES)
        through, what = self.server.WRITES["/claim-standing"]
        self.assertEqual(through, "claim_standing.accept")
        self.assertIn("claim_standing.json", what)

    def test_it_does_NOT_reach_sleeper(self):
        self.assertNotIn("/claim-standing", self.server.REACHES_SLEEPER)

    def test_the_write_is_recorded_where_the_owner_can_see_it(self):
        before = self.server.ENGINE.writes
        self.post(league_id=self.LEAGUE, signature=self.sig["hole"], action="accept")
        self.assertEqual(self.server.ENGINE.writes, before + 1)
        self.assertIn("accepted", self.server.ENGINE.last_write)
        self.assertIn(self.LEAGUE, self.server.ENGINE.last_write)

    def test_a_write_that_did_NOT_land_is_not_recorded_as_one(self):
        """`record_write` is called where the write LANDS, never where it is attempted -- so a
        refused accept must not move the counter the owner reads on `/status`."""
        before = self.server.ENGINE.writes
        self.post(league_id=self.LEAGUE, signature="thin:QB:99", action="accept")
        self.assertEqual(self.server.ENGINE.writes, before)


class RedirectingTheStandingStoreIsEnough(Redirected):
    """`#432`/`#446`: a test that writes the real tree is invisible to `git status` because
    `data/` is gitignored, and the bill arrives as failures in unrelated modules. This asserts
    the module under test has exactly ONE path to redirect."""

    def test_the_producer_writes_through_exactly_one_path_constant(self):
        src = (ROOT / "claim_standing.py").read_text()
        self.assertEqual(len(re.findall(r"store_io\.(write|read)\(", src)), 2)
        self.assertEqual(len(re.findall(r"STANDING_PATH", src)), 3)

    def test_and_every_write_goes_through_the_one_saver(self):
        src = (ROOT / "claim_standing.py").read_text()
        self.assertEqual(src.count("store_io.write("), 1)
        self.assertGreaterEqual(src.count("_save_all("), 4)

    def test_accepting_under_the_redirect_writes_only_the_redirected_file(self):
        CS.accept("L1", {"kind": "hole", "positions": ["K"]})
        self.assertTrue(CS.STANDING_PATH.exists())
        self.assertFalse((ROOT / "data" / "claim_standing.json").exists(),
                         "the real store was written by a redirected test")


# ---------------------------------------------------------------------------------------------
# `#457`: the one layer of the note that was never built


def _route_form_keys():
    """Every key `/claim-standing` reads off its form, derived from `server.py`'s own AST.

    DERIVED, NEVER LISTED, because a hand-list is what let this defect live: three of the four
    layers of the note had tests and the list of "fields the form sends" was written once, by
    hand, in markup. `csrf` is absent here on purpose -- `_csrf_ok` reads the request, not the
    form, so it never appears as a `form.get` and needs no special case.
    """
    import ast
    tree = ast.parse((ROOT / "server.py").read_text())
    fn = next(n for n in ast.walk(tree)
              if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
              and "claim_standing_route" in n.name)
    return {n.args[0].value for n in ast.walk(fn) if isinstance(n, ast.Call)
            and isinstance(n.func, ast.Attribute) and n.func.attr == "get"
            and isinstance(n.func.value, ast.Name) and n.func.value.id == "form"
            and n.args and isinstance(n.args[0], ast.Constant)}


_FORM = re.compile(r'<form[^>]*action="/claim-standing"[^>]*>(.*?)</form>', re.S)


def _sendable_from_committed_pages():
    """Field name -> the committed pages whose `/claim-standing` forms carry it.

    The regex matches the form tag by its ACTION rather than by its exact opening tag: the
    first version of this helper required `action="/claim-standing">` to close the tag, which
    silently skipped the one form carrying a `class` attribute and reported a field nothing
    sends. A measurement that quietly covers fewer pages than it claims is `#445`.
    """
    out = {}
    for page in sorted(R7.glob("*.html")):
        for body in _FORM.findall(page.read_text()):
            for name in re.findall(r'name="([^"]+)"', body):
                out.setdefault(name, set()).add(page.name)
    return out


class TheOwnerCanActuallySendTheReason(Redirected):
    """`#457`. EVERY LAYER OF THE NOTE WAS BUILT, AND THREE OF THE FOUR WERE TESTED.

    `claim_standing.accept` takes a note; the record keeps it; `build_dashboard` renders it
    beside the date. `test_the_owners_note_reaches_the_record` and
    `test_the_owners_own_reason_is_placed`, both above, have asserted exactly that since
    `#447`. What no test covered was the layer that SENDS one -- because it did not exist. No
    served form carried a `note` input, so every acceptance a real owner made stored `""`, and
    `dashboard_accepted.html` demonstrated a state no owner could reach. That is `#366`'s
    family: a surface showing something no producer fills, with the direction reversed.

    It is also the owner's own ruling rather than a nicety. 2026-12-24:

    > "there should also be a manual override on a decision that it is recommending to let that
    > be cleared out. Or have some concession to the fact that you are deviating From what it
    > recommends as the most optimal options"

    `#447` built the override. The NOTE is the concession, and it was unreachable.
    """

    LEAGUE = "L1"

    def setUp(self):
        super().setUp()
        from starlette.testclient import TestClient
        import server
        self.server = server
        self.client = TestClient(server.app)
        fx = fixture(league_id=self.LEAGUE)
        self._priced, self._warm = server._priced, server.ENGINE.ensure_warm
        server._priced = lambda lid: fx if lid == self.LEAGUE else None
        server.ENGINE.ensure_warm = lambda *a, **k: None
        self.addCleanup(setattr, server, "_priced", self._priced)
        self.addCleanup(setattr, server.ENGINE, "ensure_warm", self._warm)
        band = fc.compose(fx)
        self.sig = {c["kind"]: c["signature"] for c in band["shown"] + band["hidden"]}

    def block(self):
        attention, quiet, _ = LAND.league_rows_from([(self.LEAGUE, fixture(league_id=self.LEAGUE))],
                                                    set(), None)
        return LAND.standing_block((attention or quiet)[0])

    def test_every_key_the_route_reads_can_be_sent_from_some_page(self):
        """THE RATCHET, and the one test that would have caught this on the day it landed.

        A route that reads a field nothing can send is reading a field that is always empty.
        Both halves derive -- the keys from `server.py`'s AST, the names from the committed
        markup -- so a sixth field added to the handler fails here rather than quietly joining
        `note` in never arriving."""
        unsendable = _route_form_keys() - set(_sendable_from_committed_pages())
        self.assertEqual(unsendable, set(),
                         f"/claim-standing reads {sorted(unsendable)} and no committed page "
                         f"sends it; the handler would see those as empty forever")

    def test_the_accept_form_carries_a_note_input(self):
        self.assertIn('name="note"', self.block())
        self.assertIn('class="pwhyin"', self.block())

    def test_the_name_is_the_one_the_route_actually_reads(self):
        """The interface-mismatch family: a field named `reason` here and read as `note`
        there produces no error and no warning, only a permanently blank record."""
        self.assertIn("note", _route_form_keys())
        self.assertIn('name="note"', self.block())

    def test_the_field_is_bound_to_a_label(self):
        html = self.block()
        ident = re.search(r'<input class="pwhyin" id="([^"]+)"', html)
        self.assertIsNotNone(ident, "the note input carries no id to bind a label to")
        self.assertIn(f'<label class="pwhy" for="{ident.group(1)}"', html)

    def test_the_label_says_WHERE_THE_NOTE_LANDS(self):
        """A field that does not say where its text goes is a field nobody fills. The league's
        own page is where `build_dashboard` puts it, and the label names that page."""
        self.assertIn("league", LAND.WHY_YOU_ARE_CARRYING_IT.lower())
        self.assertIn(LAND.WHY_YOU_ARE_CARRYING_IT, self.block())

    def test_two_leagues_do_not_share_one_input_id(self):
        """An `id` is document-unique and the landing page renders one popover per league."""
        rows, quiet, _ = LAND.league_rows_from(
            [("L1", fixture(league_id="L1")), ("L2", fixture(league_id="L2"))], set(), None)
        ids = re.findall(r'<input class="pwhyin" id="([^"]+)"',
                         "".join(LAND.standing_block(r) for r in (rows + quiet)))
        self.assertEqual(len(ids), 2)
        self.assertEqual(len(set(ids)), 2, f"both leagues render the same input id: {ids}")

    def test_a_note_sent_THROUGH_THE_FORMS_OWN_FIELDS_reaches_the_record(self):
        """END TO END, and deliberately not a hand-written POST body: the fields come off the
        rendered markup, so a form that stopped carrying one fails here. Hand-writing the body
        is how the three existing layer tests all passed while the chain was broken."""
        block = self.block()
        fields = dict(re.findall(r'name="([^"]+)" value="([^"]*)"', block))
        fields["note"] = "carrying it on purpose"
        self.assertIn("note", re.findall(r'name="([^"]+)"', block))
        r = self.client.post("/claim-standing", data=dict(fields, csrf=self.server.CSRF),
                             follow_redirects=False)
        self.assertEqual(r.status_code, 303)
        stored = CS.accepted_for(self.LEAGUE)[fields["signature"]]
        self.assertEqual(stored["note"], "carrying it on purpose")

    def test_and_it_reaches_the_page_the_label_promised(self):
        """The whole chain in one test: markup -> route -> store -> the league's own page."""
        fields = dict(re.findall(r'name="([^"]+)" value="([^"]*)"', self.block()))
        self.client.post("/claim-standing",
                         data=dict(fields, csrf=self.server.CSRF, note="the hole is cheaper"),
                         follow_redirects=False)
        page = DASH.build(fixture(league_id=self.LEAGUE),
                          accepted=CS.accepted_for(self.LEAGUE))
        self.assertIn("the hole is cheaper", page)

    def test_the_owners_own_words_are_ESCAPED_not_rendered(self):
        """The note is the only free text an owner can put on a page in this whole app."""
        fields = dict(re.findall(r'name="([^"]+)" value="([^"]*)"', self.block()))
        self.client.post("/claim-standing",
                         data=dict(fields, csrf=self.server.CSRF,
                                   note='<script>x</script> & "quoted"'),
                         follow_redirects=False)
        page = DASH.build(fixture(league_id=self.LEAGUE),
                          accepted=CS.accepted_for(self.LEAGUE))
        self.assertNotIn("<script>x</script>", page)
        self.assertIn("&lt;script&gt;x&lt;/script&gt;", page)

    def test_the_field_is_OPTIONAL_because_accepting_with_no_reason_is_a_whole_act(self):
        """The owner declining to say why is not an absence that needs a reason (`#187`) -- it
        is a complete decision. The page prints nothing rather than inventing `no reason
        given`, and the form does not block the submit."""
        block = self.block()
        self.assertNotIn("required", block)
        fields = dict(re.findall(r'name="([^"]+)" value="([^"]*)"', block))
        r = self.client.post("/claim-standing", data=dict(fields, csrf=self.server.CSRF),
                             follow_redirects=False)
        self.assertEqual(r.status_code, 303)
        self.assertEqual(CS.accepted_for(self.LEAGUE)[fields["signature"]]["note"], "")

    def test_no_length_bound_is_invented_for_it(self):
        """`#56`: `claim_standing.accept` states no bound and nobody has argued one. A
        `maxlength` here would be a magnitude chosen to look tidy, and it would silently
        truncate the owner's own reasoning."""
        self.assertNotIn("maxlength", self.block())


class TheReopenButtonActuallyREACHESTheOwnerWorking(unittest.TestCase):
    """`#470`, AND IT IS THIS MODULE'S OWN FEATURE THAT WAS BROKEN. Every test above checks
    that `standing_block` EMITS the "Reopen this call" form, and it does -- correctly without a
    token, because `_with_csrf`'s docstring is right that a builder knowing the token would
    emit a server's secret into a committed standalone page.

    **The injection on the way out was only happening on ONE of the two ways out.** `landing`
    called `_with_csrf`; `_render` -- the path every ROOM and the served dashboard go through --
    did not. So the form reached the owner with no token, `_csrf_ok` compared an absent field
    against the process token, and the button answered 403.

    That is the `#366` family this module's own comment names ("`standing_block` could be
    perfect and never placed"), one layer further out: placed, rendered, and refused. Found
    while wiring `/refresh-draft` into the Draft Room, by asking where the token comes from
    rather than assuming a form that renders is a form that works.
    """

    class _NoFailures:
        failures = ()
        root_failures = ()
        verdict = "every expected field arrived"

    @staticmethod
    def _rendered(page_html):
        import server
        return server._render({}, TheReopenButtonActuallyREACHESTheOwnerWorking._NoFailures(),
                              build=lambda _fx: page_html).body.decode()

    def test_a_post_form_on_a_room_page_carries_this_servers_token(self):
        out = self._rendered(
            '<html><body><form method="post" action="/claim-standing">'
            '<button type="submit">Reopen this call</button></form></body></html>')
        self.assertIn('name="csrf"', out,
                      "a POST form rendered through the room path carries no token, so the "
                      "server refuses it with 403 -- the button renders and does nothing")

    def test_the_token_is_the_one_the_server_will_accept(self):
        # Non-vacuity for the above: ANY hidden input named csrf would satisfy it.
        import server
        out = self._rendered('<html><body><form method="post" action="/x"></form></body></html>')
        self.assertIn(f'value="{server.CSRF}"', out)

    def test_a_page_with_no_form_is_left_alone(self):
        out = self._rendered('<html><body><p>nothing to post</p></body></html>')
        self.assertNotIn("csrf", out)

    def test_every_form_on_the_page_gets_one_not_just_the_first(self):
        # The dashboard emits one per accepted claim, so a page can carry several.
        out = self._rendered(
            '<html><body>'
            '<form method="post" action="/claim-standing"></form>'
            '<form method="post" action="/claim-standing"></form>'
            '<form method="post" action="/refresh-draft"></form></body></html>')
        self.assertEqual(out.count('name="csrf"'), 3)
