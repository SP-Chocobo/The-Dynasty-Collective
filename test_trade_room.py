#!/usr/bin/env python3
"""`#497`: the Trade Calculator room -- its producer, its page, and its wiring.

`#496` built and tested the PRICING; this is about the room that shows it. The split matters
because the two fail differently: a ladder defect prices a player wrong, and a room defect
shows a correct price under a heading that makes it mean something else.

THE FOUR THINGS A ROOM CAN GET WRONG, which is what these classes are:

  1. The producer invents a total, a balance or an age it did not measure.
  2. The page derives something instead of placing it (`#338`).
  3. The page renders an absence as a blank, a zero or an unexplained dash (`#187`).
  4. The room exists in one list and not the others, so a tab leads nowhere (`#365`).
"""
import ast
import json
import pathlib
import unittest

import live_source as ls
import server
import trade_fit as tf
import trade_pricing as tp

ROOT = pathlib.Path(__file__).resolve().parent
R7 = ROOT / "ui_explore" / "round7"


def _load(name, path):
    import importlib.util
    import sys
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


TRD = _load("t_trade_builder", R7 / "build_trade.py")
LAND = _load("t_trade_landing", R7 / "build_landing.py")
GLYPHS = _load("t_trade_glyphs", R7 / "tribal_glyphs.py")

ROOM = "Trade Calculator"


class _Merger:
    """A merger with exactly the surface the room's producer asks of it."""

    def __init__(self, *, chart=True, rankings=True):
        self.is_trade_values_loaded = chart
        self.is_loaded = rankings
        self.is_external_values_loaded = False
        self.trade_values = None

    def merge_player(self, label, df=None):
        return {"matched": False}

    def pick_value(self, label):
        return None

    def composite_player_score(self, label):
        return None


class TheProducerMeasuresOrSaysWhyNot(unittest.TestCase):
    def test_an_empty_calculator_is_its_resting_state_not_a_failure(self):
        trade, why = ls.trade_from(_Merger(), "", "")
        self.assertIsNone(trade)
        self.assertIs(why, tp.WHY_NOTHING_ASKED)

    def test_whitespace_is_not_a_trade(self):
        trade, why = ls.trade_from(_Merger(), "   \n\n ", "\t")
        self.assertIsNone(trade)
        self.assertIs(why, tp.WHY_NOTHING_ASKED)

    def test_one_side_alone_IS_a_trade_to_price(self):
        """Half a proposal is still something to price -- it is how a trade gets built."""
        trade, why = ls.trade_from(_Merger(), "Somebody", "")
        self.assertIsNotNone(trade)
        self.assertEqual(why, "")
        self.assertEqual(len(trade["send"]), 1)
        self.assertEqual(trade["receive"], [])

    def test_no_source_loaded_is_a_DIFFERENT_absence_from_nothing_matching(self):
        """`#479`. With nothing loaded, every line reports that it did not match, which is true
        and misleading: the reader is told their spelling failed when there was nothing to spell
        anything against. The whole-surface reason replaces the per-line ones."""
        trade, why = ls.trade_from(_Merger(chart=False, rankings=False), "Ja'Marr Chase", "")
        self.assertIsNone(trade)
        self.assertIs(why, ls.WHY_NO_PRICING_SOURCE)
        self.assertNotIn(tp.WHY_UNMATCHED, why)

    def test_one_source_loaded_is_enough_to_ask(self):
        for chart, rankings in ((True, False), (False, True)):
            with self.subTest(chart=chart, rankings=rankings):
                trade, why = ls.trade_from(_Merger(chart=chart, rankings=rankings), "X", "")
                self.assertIsNotNone(trade, why)

    def test_the_boxes_are_echoed_so_they_survive_the_round_trip(self):
        trade, _ = ls.trade_from(_Merger(), " Alpha \n Beta ", "Gamma")
        self.assertEqual(trade["asked_send"], "Alpha \n Beta")
        self.assertEqual(trade["asked_receive"], "Gamma")

    def test_the_band_travels_with_its_meaning(self):
        trade, _ = ls.trade_from(_Merger(), "X", "Y")
        # Nothing matches in this merger, so there is no band -- and the REASON must be there
        # instead, never an empty string sitting where a meaning would be.
        self.assertIsNone(trade["band"])
        self.assertIsNone(trade["band_means"])
        self.assertTrue(trade["band_why"], "a missing band with no reason is a blank (#187)")

    def test_no_total_is_invented_from_an_unmatched_side(self):
        trade, _ = ls.trade_from(_Merger(), "Nobody", "Nobody Else")
        self.assertIsNone(trade["send_total"])
        self.assertIsNone(trade["receive_total"])
        self.assertTrue(trade["send_total_why"])
        self.assertTrue(trade["receive_total_why"])


class TheAgeOfAPriceIsStatedOrExplained(unittest.TestCase):
    """`#413`, `#414`: a surface that states a price says when it was measured."""

    def test_the_manifest_labels_this_module_names_really_exist(self):
        """THE CROSS-MODULE NAME, RATCHETED. `FRESHNESS_LABELS` matches `freshness`'s labels
        exactly rather than by substring, so a rename over there would silently drop the date
        off this page. This is the test that makes it fail loudly instead."""
        import data_merger as dm
        import freshness
        merger = dm.DataMerger()
        labels = {label for label, _as_of, _days in freshness.build_freshness_manifest({}, merger)}
        for name in tp.FRESHNESS_LABELS:
            with self.subTest(label=name):
                self.assertIn(name, labels,
                              f"`freshness` no longer produces {name!r}; the Trade Calculator "
                              f"would stop stating how old its prices are")

    def test_only_the_sources_a_trade_prices_with(self):
        import data_merger as dm
        rows, why = ls.trade_source_ages(dm.DataMerger())
        self.assertEqual(why, "")
        self.assertTrue(rows)
        self.assertEqual({r["source"] for r in rows},
                         set(tp.FRESHNESS_LABELS.values()) & {r["source"] for r in rows})
        for row in rows:
            with self.subTest(source=row["source"]):
                self.assertIn(row["source"], tp.FRESHNESS_LABELS.values())
                self.assertTrue(row["as_of"] or row["why"],
                                "a source with no date and no reason is a blank (#187)")

    def test_a_source_with_no_date_carries_its_reason(self):
        self.assertTrue(ls.WHY_NO_SOURCE_AGE)


class ThePagePlacesAndDoesNotDerive(unittest.TestCase):
    """`#338`. Every number, band and reason on the page came off the producer."""

    @classmethod
    def setUpClass(cls):
        cls.src = (R7 / "build_trade.py").read_text()
        cls.tree = ast.parse(cls.src)

    #: The functions that turn `fx` into markup. Arithmetic inside one of these is a second
    #: implementation of a producer; arithmetic at MODULE level is `pathlib`'s `/`, which is
    #: how every builder in this tree spells a path and is not a computation at all. The first
    #: version of this test walked the whole module and failed on `ROOT / "ui_explore"`.
    RENDERERS = ("price", "line_row", "side_block", "balance_block", "fit_row",
                 "fit_block", "synthesis_block", "ages_block", "form", "build")

    def test_the_render_functions_never_sum_or_divide(self):
        """A total or a percentage computed here would be a second implementation of
        `side_total` and `balance`, which is the drift `#126` exists to stop."""
        seen = set()
        for node in ast.walk(self.tree):
            if not isinstance(node, ast.FunctionDef) or node.name not in self.RENDERERS:
                continue
            seen.add(node.name)
            for inner in ast.walk(node):
                if isinstance(inner, ast.Call) and isinstance(inner.func, ast.Name):
                    self.assertNotIn(inner.func.id, {"sum", "min", "max", "len", "round"},
                                     f"{node.name} is deriving a figure")
                if isinstance(inner, ast.BinOp) and isinstance(
                        inner.op, (ast.Div, ast.Mult, ast.Sub)):
                    self.fail(f"{node.name} computes `{ast.unparse(inner)}`")
        # THE GUARD MUST HAVE FOUND ITS SUBJECTS. A renamed function would make every
        # assertion above vacuous and this test would still pass (`#352`).
        self.assertEqual(seen, set(self.RENDERERS),
                         f"these render functions were not found: {set(self.RENDERERS) - seen}")

    def test_the_bands_are_not_respelled_here(self):
        """The four names are `trade_pricing`'s; a literal "slight" in the page would be a
        second home for one of them."""
        for name in tp.BAND_MEANS:
            with self.subTest(band=name):
                self.assertNotIn(f'"{name}"', self.src)
                self.assertNotIn(f"'{name}'", self.src)

    def test_the_pick_spelling_comes_from_the_producer(self):
        """`pick_value` matches EXACTLY, so a placeholder teaching a different spelling would
        invite a silent miss. Four homes in `app.py` became one at `#496`; the page is the
        fifth caller and must not be the fifth home."""
        self.assertNotIn("Random Rd", self.src.replace(
            "`2027 Random Rd 1`", ""))          # prose in a docstring is not a spelling
        self.assertIn("tp.pick_label(", self.src)

    def test_every_band_the_producer_can_return_has_a_sentence(self):
        """`#438`: a band with no meaning renders as a bare category word."""
        TRD.assert_every_band_can_be_said()     # raises SystemExit on a gap

    def test_the_gate_above_can_actually_fail(self):
        """`#352`: a verification that cannot fail is not one."""
        real = dict(tp.BAND_MEANS)
        try:
            tp.BAND_MEANS.pop(tp.SLIGHT)
            with self.assertRaises(SystemExit):
                TRD.assert_every_band_can_be_said()
        finally:
            tp.BAND_MEANS.clear()
            tp.BAND_MEANS.update(real)


class TheCommittedPagesShowEveryStateTheRoomHas(unittest.TestCase):
    """BUILT HERE, NOT READ OFF DISK, and that distinction has now cost seven mutation arms.

    `#492` arm K, `#495` arms F/H/I and three arms of this item's own battery all SURVIVED for
    one reason: the test read the committed `.html`, the arm mutated the builder, and a file on
    disk does not change when a function does. A test that reads a committed page pins the
    page; it cannot defend the code that makes it.

    The committed files are not unchecked -- `test_round7_pages_say_only_what_they_can` rebuilds
    every one and diffs it, which is the half that catches a stale commit. This half catches a
    builder that stopped doing its job, and it has to build to do that.
    """

    @classmethod
    def setUpClass(cls):
        cls.fixtures = {path.stem: json.loads(fixture.read_text())
                        for path, (fixture, _kw) in TRD.pages().items()}
        cls.pages = {path.stem: TRD.build(json.loads(fixture.read_text()), **kwargs)
                     for path, (fixture, kwargs) in TRD.pages().items()}

    def test_three_pages_are_committed_and_all_exist(self):
        self.assertEqual(set(self.pages), {"trade", "trade_none", "trade_unpriced"})

    def test_the_owners_clause_is_on_every_page_that_shows_a_gap(self):
        """The standing rule's load-bearing half: a gap is a cost, not a verdict. A page that
        printed a band without it reads as a scolding."""
        for name, html in self.pages.items():
            if name == "trade_none":
                continue
            with self.subTest(page=name):
                self.assertIn("not advice", html)
                self.assertIn("not whether to choose it", html)

    def test_what_this_cannot_see_is_on_every_page(self):
        for name, html in self.pages.items():
            with self.subTest(page=name):
                self.assertIn("rough read, not a verdict", html)

    def test_a_committed_page_offers_no_form_it_cannot_submit(self):
        """`#365`: a served page may not offer a door it has not got, and a committed file has
        no server at all. `#490` is the near miss -- a regenerated fixture grew a live POST
        button because its league id came back."""
        for name, html in self.pages.items():
            with self.subTest(page=name):
                self.assertNotIn("<form", html)
                self.assertNotIn("league_id", self.fixtures[name])

    def test_every_line_state_the_page_draws_is_reached_by_a_fixture(self):
        """ABSOLUTE, not a restatement of the fixture builder's own arms (`#490` arm K). A
        branch no committed page exercises is a branch nothing has ever rendered."""
        rows = [r for fx in self.fixtures.values() for side in ("send", "receive")
                for r in ((fx.get("trade") or {}).get(side) or [])]
        self.assertTrue([r for r in rows if r["value"] is not None], "no priced row")
        self.assertTrue([r for r in rows if r["consideration"]], "no consideration row")
        self.assertTrue([r for r in rows if r["value"] is None and not r["consideration"]
                         and not r["ambiguous"]], "no unmatched row")

    def test_no_row_reaches_the_page_without_a_price_OR_a_reason(self):
        """`#187`, asked of the data rather than of the markup."""
        for name, fx in self.fixtures.items():
            for side in ("send", "receive"):
                for row in (fx.get("trade") or {}).get(side) or []:
                    with self.subTest(page=name, label=row["label"]):
                        self.assertTrue(row["value"] is not None or row.get("why"),
                                        "a line with neither a price nor a reason")

    def test_the_defect_reason_is_never_reached(self):
        """`NO_REASON_GIVEN` reports a producer defect. Every `price_line` branch that withholds
        a value sets a `why`, so no committed page may carry it."""
        for name, html in self.pages.items():
            with self.subTest(page=name):
                self.assertNotIn(TRD.NO_REASON_GIVEN, html)

    def test_a_repeated_reason_is_stated_once(self):
        """`#453`. `trade_unpriced` carries two lines that failed to match for ONE reason;
        printing it twice claims two independent findings."""
        html = self.pages["trade_unpriced"]
        self.assertEqual(1, html.count(tp.WHY_UNMATCHED.split(".")[0]),
                         "the same reason is on this page more than once")
        self.assertIn("share one reason", html)

    def test_the_resting_page_says_why_rather_than_showing_an_empty_frame(self):
        self.assertIn("no trade has been entered yet", self.pages["trade_none"])
        self.assertNotIn("Balance", self.pages["trade_none"].split("<body")[1])


class TheRosterFitPanelSaysWhatItMeasured(unittest.TestCase):
    """`#498`. The second read, on the page -- and the states that are easy to lose."""

    @classmethod
    def setUpClass(cls):
        cls.fixtures = {path.stem: json.loads(fixture.read_text())
                        for path, (fixture, _kw) in TRD.pages().items()}
        cls.pages = {path.stem: TRD.build(json.loads(fixture.read_text()), **kwargs)
                     for path, (fixture, kwargs) in TRD.pages().items()}

    def test_every_band_the_fit_can_return_has_a_sentence(self):
        """`#438`: a verdict with no meaning renders as a bare category word."""
        for name in (tf.FAVORABLE, tf.UNFAVORABLE, tf.NEUTRAL):
            with self.subTest(verdict=name):
                self.assertIn(name, TRD.FIT_MEANS)

    def test_the_panel_names_every_room_the_trade_touched(self):
        """ASKED OF THE PANEL, NOT OF THE PAGE. The first version looked for
        `>WR</span>` anywhere, which every TRADE LINE's position pill already satisfies --
        so dropping a room from the fit panel left the test green. Mutation found it; reading
        the assertion would not have."""
        for name, fx in self.fixtures.items():
            fit = fx.get("trade_fit")
            if not fit:
                continue
            panel = self.pages[name].split('class="tbal tfit"', 1)
            self.assertEqual(2, len(panel), f"{name} has no roster-fit panel to look in")
            panel = panel[1].split("</section>", 1)[0]
            with self.subTest(page=name):
                for read in fit["positions"]:
                    self.assertIn(f'class="tlab">{read["position"]}</span>', panel,
                                  f"{read['position']} was measured and the panel omits it")

    def test_an_unrateable_room_carries_its_reason_and_no_second_label(self):
        reads = [(n, r) for n, fx in self.fixtures.items() if fx.get("trade_fit")
                 for r in fx["trade_fit"]["positions"] if not r["rateable"]]
        self.assertTrue(reads, "no committed fixture reaches an unrateable room")
        for name, read in reads:
            with self.subTest(page=name, position=read["position"]):
                self.assertIn(read["why"], self.pages[name])

    def test_a_room_that_did_not_move_still_prints_its_counts(self):
        """"Nothing changed" is a measurement and the reader asked about this position."""
        for name, fx in self.fixtures.items():
            fit = fx.get("trade_fit")
            if not fit:
                continue
            for read in fit["positions"]:
                with self.subTest(page=name, position=read["position"]):
                    self.assertIn(f'{read["before_count"]} to {read["after_count"]}',
                                  self.pages[name])

    def test_the_synthesis_is_placed_and_reaches_its_DISAGREEMENT_branch(self):
        """The one sentence that says the two reads are not two halves of one answer. A page
        where they agree renders it as a summary, which is the reading it exists to refuse."""
        said = []
        for name, fx in self.fixtures.items():
            n, sentence = tf.synthesis(
                tf.raw_verdict((fx.get("trade") or {}).get("balance") or {}),
                (fx.get("trade_fit") or {}).get("verdict"))
            if n is None:
                continue
            said.append(n)
            with self.subTest(page=name):
                self.assertIn(sentence, self.pages[name])
        self.assertIn(tf.DIVERGE, said,
                      "no committed page shows the two reads disagreeing")

    def test_the_producers_glyph_does_not_reach_this_page(self):
        """`#338`: one blue emoji beside eight gold glyphs is a second system. The page marks
        the disagreement by weight and a rule instead, which is why `synthesis` hands back a
        NAME."""
        for name, html in self.pages.items():
            with self.subTest(page=name):
                self.assertNotIn(tf.DIVERGE_GLYPH, html)

    def test_no_fit_means_a_reason_and_never_an_empty_panel(self):
        fx = dict(self.fixtures["trade"], trade_fit=None,
                  trade_fit_why=tf.WHY_NO_POSITIONS)
        self.assertIn(tf.WHY_NO_POSITIONS.split(".")[0], TRD.build(fx))

    def test_a_missing_reason_is_reported_as_a_defect_not_drawn_as_a_blank(self):
        fx = dict(self.fixtures["trade"], trade_fit=None, trade_fit_why="")
        self.assertIn("which is", TRD.build(fx))

    def test_the_fit_reaches_the_room_through_the_one_depth_chart(self):
        """`#126`, and the version of this I wrote first was the defect. `trade_fit_from`
        rebuilt the player universe and the depth chart itself -- four steps with four ways to
        disagree with the version every other room is looking at. `priced_claims` already does
        all four, so it hands the chart back and this asks that it really is THAT chart.

        `PricedClaims` is a NamedTuple for `DepthClaims`' reason: `#463` had a misplaced
        parenthesis return three values where a caller unpacked four, and a REAL LEAGUE found
        it rather than the suite."""
        import depth_chart
        import live_source
        import player_universe as pu
        self.assertIn("depth", live_source.PricedClaims._fields)

        seen = {}
        real = depth_chart.positional_depth

        def spy(universe, merger):
            out = real(universe, merger)
            seen.setdefault("charts", []).append(out)
            return out

        snap = {
            "league": {"league_id": "L", "roster_positions": ["QB", "WR", "BN"],
                       "scoring_settings": {}},
            "rosters": [{"roster_id": 1, "owner_id": "u1", "players": ["p1"],
                         "settings": {}},
                        {"roster_id": 2, "owner_id": "u2", "players": ["p2"],
                         "settings": {}}],
            "users": [{"user_id": "u1", "display_name": "Mine"},
                      {"user_id": "u2", "display_name": "Theirs"}],
        }
        players = {"p1": {"player_id": "p1", "full_name": "A B", "position": "WR",
                          "fantasy_positions": ["WR"], "team": "SF"},
                   "p2": {"player_id": "p2", "full_name": "C D", "position": "WR",
                          "fantasy_positions": ["WR"], "team": "KC"}}

        class _M:
            is_trade_values_loaded = is_loaded = True
            is_external_values_loaded = False
            trade_values = None

            def set_league_format(self, hint):
                pass

            def merge_player(self, label, df=None, **kw):
                # `**kw` because `depth_chart` passes `position=` and `team=` while
                # `trade_pricing` passes `df=` -- one stand-in, two callers, and a stub that
                # only knew one of them failed with a TypeError rather than a finding.
                return {"matched": True, "trade_value": 9.0, "position": "WR"}

            def pick_value(self, label):
                return None

            def composite_player_score(self, label):
                return None

        merger = _M()
        trade, _ = ls.trade_from(merger, "A B", "")
        depth_chart.positional_depth = spy
        try:
            ls.trade_fit_from(snap, players, merger, trade, owner_id="u1")
        finally:
            depth_chart.positional_depth = real
        # ONE CHART, NOT TWO. A second call here is the room rebuilding what the producer
        # already made, which is the shape this test exists to forbid.
        self.assertEqual(1, len(seen.get("charts", [])),
                         f"the depth chart was built {len(seen.get('charts', []))} times for "
                         f"one roster-fit read")
        # AND THE FIT MUST HAVE RECEIVED IT. `#222`'s rule, which the first version of this
        # test broke: it checked the chart the SPY captured, which is the producer's output,
        # not what reached the consumer. Emptying what `priced_claims` hands back left the
        # build count at one and the spy's copy non-empty, so the arm survived.
        out, why = ls.trade_fit_from(snap, players, merger, trade, owner_id="u1")
        self.assertIsNotNone(out, f"the fit got no usable chart: {why}")
        self.assertNotEqual(why, __import__("trade_fit").WHY_NO_DEPTH_CHART)


class TheRoomIsWiredEverywhereARoomHasToBe(unittest.TestCase):
    """`#365`: a room in one list and not the others is a tab that leads nowhere."""

    def test_it_is_a_room(self):
        self.assertIn(ROOM, LAND.ROOMS)

    def test_it_is_served(self):
        self.assertIn(ROOM, server.SERVED_ROOMS)
        self.assertNotIn(ROOM, server.UNBUILT_ROOMS)

    def test_the_route_matches_the_label_the_nav_derives(self):
        """The path is NOT chosen in the route table -- `_room_href` derives it from the LABEL,
        so naming the route anything else makes the tab point at a door that does not exist."""
        derived = server._room_href("L")(ROOM)
        self.assertEqual(derived, "/league/L/trade-calculator")
        paths = {getattr(r, "path", None) for r in server.app.routes}
        self.assertIn("/league/{league_id}/trade-calculator", paths)

    def test_it_has_a_glyph_like_every_other_room(self):
        self.assertIn(ROOM, GLYPHS.GLYPHS)
        self.assertTrue(GLYPHS.GLYPHS[ROOM].strip().startswith("<path"))

    def test_pricing_a_trade_is_not_a_write(self):
        """`server.WRITES` is the one home for what this server writes, and a GET route that
        priced into a file would make that list wrong (`#392`, `#419`)."""
        self.assertNotIn("/league/{league_id}/trade-calculator", server.WRITES)
        for path in server.WRITES:
            with self.subTest(write=path):
                self.assertNotIn("trade", path)

    def test_the_route_is_a_GET(self):
        for route in server.app.routes:
            if getattr(route, "path", None) == "/league/{league_id}/trade-calculator":
                self.assertIn("GET", route.methods)
                self.assertNotIn("POST", route.methods)
                break
        else:
            self.fail("the route is not registered")


if __name__ == "__main__":
    unittest.main()
