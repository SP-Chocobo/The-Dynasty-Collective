"""`#451c`. A SECOND ORDERING, on the one scale a draft pick can appear on.

`#451b` measured why the pick cannot join the board's ordering -- the board ranks projected
POINTS, a pick has none, and the conversion between points and trade value has already been
measured and rejected in `draft_room`. The owner ruled on 2026-12-26 to add a second ranking
rather than drop the question.

THE MEASUREMENT THAT SAYS IT IS WORTH DRAWING, on the owner's 16-team league, nothing drafted,
production inputs:

    the chart prices ALL TWELVE of the board's top twelve
    the 1.01 at 83 lands SIXTH of thirteen
    the two orderings DISAGREE ON 33 OF 66 PAIRS -- exactly half

    board #1  Jahmyr Gibbs          313.3 points   chart 95
    board #2  Christian McCaffrey   311.1 points   chart 47   <- the chart's 12th of 12
    board #3  Bijan Robinson        308.6 points   chart 99   <- the chart's first

A panel that merely restated the board in other numbers would deserve to be cut (`#438`). At a
50% pair-flip rate it is a genuine second opinion: the chart is DYNASTY ASSET VALUE and the
board is THIS SEASON'S PROJECTED POINTS under this league's own scoring.

THE UNIT HAZARD THIS ITEM FOUND AND CLOSED. `merge_player` resolves across every loaded frame
and `set_league_format` selects a different rankings export, so a player's resolved
`trade_value` MOVES with the league's format hint -- while a pick's never does, because
`pick_value` reads one committed chart by exact name:

    hint                      Bijan   CMC    1.01   2.01
    none                        99     47      83     18
    standard / superflex        71     30      83     18
    ppr / superflex             99     47      83     18
    standard / 1qb             100     42      83     18

A panel pricing its players through `merge_player` and its pick through `pick_value` would put
two different charts in one column -- `#204`'s shape inside a single table, invisible because
every number looks reasonable. Both sides read the same 157 rows now.
"""
import json
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "ui_explore" / "round7"))
sys.path.insert(0, str(ROOT / "ui_explore" / "round5"))

import live_source as ls  # noqa: E402
import rookie_picks as rp  # noqa: E402

R7 = ROOT / "ui_explore" / "round7"


def _draft_builder():
    import importlib.util
    spec = importlib.util.spec_from_file_location("r7_draft_t451c", R7 / "build_draft.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


DR = _draft_builder()


class FakeChart:
    """A trade-value frame with the columns `rookie_picks` reads, and a `merge_player` that
    deliberately DISAGREES with it.

    THE DISAGREEMENT IS THE POINT. A fixture whose two lookups returned the same number could
    not tell a panel that reads the chart from one that reads `merge_player`, which is the one
    thing this item exists to pin.
    """

    def __init__(self, picks=(), players=(), merge_offset=50):
        import pandas as pd
        recs = []
        for name, value in picks:
            recs.append({"name": name, "value": value, "asset_type": "rookie_pick_slot"})
        for name, value in players:
            recs.append({"name": name, "value": value, "asset_type": "player"})
        for r in recs:
            r["norm_name"] = r["name"].lower().strip()
            r["source_date"] = "2026-08-20"
            r["source_file"] = "fake_chart.csv"
            r["source_league_type"] = "Dynasty"
            r["source_scoring"] = "PPR"
        self.trade_values = pd.DataFrame(recs)
        self._offset = merge_offset

    def pick_value(self, label):
        if self.trade_values.empty:
            return None
        hit = self.trade_values[self.trade_values["norm_name"] == str(label).lower().strip()]
        return int(hit.iloc[0]["value"]) if not hit.empty else None

    def merge_player(self, name, position=None, team=None):
        """What `set_league_format` would make of the same player: a DIFFERENT number."""
        hit = self.trade_values[
            (self.trade_values["norm_name"] == str(name).lower().strip())
            & (self.trade_values["asset_type"] == "player")]
        if hit.empty:
            return {}
        return {"trade_value": int(hit.iloc[0]["value"]) + self._offset}


PICKS = [("1.01", 83), ("1.02", 40), ("1.03", 36)]
PLAYERS = [("Alpha", 99), ("Bravo", 47), ("Charlie", 90), ("Delta", 60)]


def chart(**kw):
    return FakeChart(picks=PICKS, players=PLAYERS, **kw)


def asset(merger, ordinal=1, teams=16):
    return rp.asset_for(merger, ordinal, teams, 2027)


CANDS = [{"name": "Bravo", "position": "RB"},      # board #1, chart 47  -> flipped
         {"name": "Alpha", "position": "WR"},      # board #2, chart 99
         {"name": "Delta", "position": "TE"},      # board #3, chart 60
         {"name": "Charlie", "position": "QB"}]    # board #4, chart 90


# ---------------------------------------------------------------------------------------------
# the one chart


class BothSidesReadOneChart(unittest.TestCase):

    def test_a_players_price_comes_from_TRADE_VALUES_not_merge_player(self):
        """THE HAZARD, PINNED. The fixture's `merge_player` adds 50 to every price, standing in
        for what `set_league_format` really does -- select a different rankings export. A panel
        reading one side through `merge_player` and the other through `pick_value` would be
        comparing two charts in one column."""
        m = chart()
        self.assertEqual(rp.chart_price(m, "Alpha", "WR"), 99)
        self.assertEqual(m.merge_player("Alpha")["trade_value"], 149)

    def test_the_pick_and_the_players_come_from_THE_SAME_ROWS(self):
        m = chart()
        got = rp.alongside(m, CANDS, asset(m))
        values = {r["name"]: r["value"] for r in got["rows"]}
        self.assertEqual(values["Alpha"], 99)
        self.assertEqual(values["Rookie Pick 1.01"], 83)
        # ...and `named_above` agrees, because it reads the same frame the same way (`#126`)
        self.assertEqual(rp.named_above(m, 83)["above"], 2)   # Alpha 99, Charlie 90

    def test_a_pick_row_is_never_mistaken_for_a_player(self):
        """The chart's `1.01` row is `rookie_pick_slot`. Priced as a player it would appear in
        the ranking twice -- once as itself and once as a 'player' named 1.01."""
        m = chart()
        self.assertIsNone(rp.chart_price(m, "1.01"))

    def test_no_chart_prices_nobody(self):
        self.assertIsNone(rp.chart_price(FakeChart(), "Alpha"))

    def test_the_source_is_read_directly_and_the_reason_is_recorded(self):
        src = (ROOT / "rookie_picks.py").read_text()
        head = src[src.index("def chart_price"):src.index("def alongside")]
        self.assertIn("rows[(rows[\"norm_name\"] == want)", head)
        self.assertNotIn("merge_player", head.split('"""')[2])
        # the measurement that forces it is recorded, with its numbers
        self.assertIn("standard / 1qb             100     42      83     18", head)


# ---------------------------------------------------------------------------------------------
# the ranking


class TheSecondRanking(unittest.TestCase):

    def got(self, cands=None, ordinal=1, **kw):
        m = chart(**kw)
        return m, rp.alongside(m, CANDS if cands is None else cands, asset(m, ordinal))

    def test_it_orders_by_the_charts_value_descending(self):
        _m, got = self.got()
        self.assertEqual([r["name"] for r in got["rows"]],
                         ["Alpha", "Charlie", "Rookie Pick 1.01", "Delta", "Bravo"])

    def test_the_pick_carries_its_rank_and_the_total(self):
        _m, got = self.got()
        self.assertEqual(got["pick_rank"], 3)
        self.assertEqual(got["of"], 5)
        self.assertTrue(got["rows"][2]["is_pick"])

    def test_every_player_row_keeps_its_BOARD_rank(self):
        """The whole panel is two orderings of one list; a row without its board rank cannot
        show a flip."""
        _m, got = self.got()
        ranks = {r["name"]: r["board_rank"] for r in got["rows"] if not r["is_pick"]}
        self.assertEqual(ranks, {"Bravo": 1, "Alpha": 2, "Delta": 3, "Charlie": 4})

    def test_the_pick_has_NO_board_rank_and_that_is_not_a_zero(self):
        """`#187`. A 0 there would read as "best on the board", which is the exact confusion
        this panel exists to remove."""
        _m, got = self.got()
        self.assertIsNone(got["rows"][got["pick_rank"] - 1]["board_rank"])

    def test_the_pick_wears_a_position_that_is_NOT_a_real_one(self):
        """A pick rendered as "K" here would be the confusion `#450` and `#451b` spent two
        items removing."""
        import player_universe as pu
        _m, got = self.got()
        self.assertEqual(got["rows"][got["pick_rank"] - 1]["position"], rp.PICK_POSITION)
        self.assertNotIn(rp.PICK_POSITION, pu.FANTASY_POSITIONS)

    def test_the_flips_are_COUNTED_not_asserted(self):
        """`#438`: a panel that ordered the candidates the way the board does would be a second
        rendering of one fact, and the only honest way to know is to count."""
        _m, got = self.got()
        # board 1,2,3,4 -> chart Bravo 47, Alpha 99, Delta 60, Charlie 90
        # pairs: (B,A) flip, (B,D) flip, (B,C) flip, (A,D) ok, (A,C) ok, (D,C) flip
        self.assertEqual(got["pairs"], 6)
        self.assertEqual(got["disagreements"], 4)

    def test_an_ordering_the_chart_AGREES_with_counts_zero_flips(self):
        """The guard that makes the count above mean something: a fixture where the two agree
        must report 0, or the counter is measuring nothing."""
        agreeing = [{"name": "Alpha", "position": "WR"}, {"name": "Charlie", "position": "QB"},
                    {"name": "Delta", "position": "TE"}, {"name": "Bravo", "position": "RB"}]
        _m, got = self.got(cands=agreeing)
        self.assertEqual(got["disagreements"], 0)
        self.assertEqual(got["pairs"], 6)

    def test_the_price_falls_as_the_queue_drains_so_the_rank_falls_with_it(self):
        _m, first = self.got(ordinal=1)
        _m2, third = self.got(ordinal=3)
        self.assertLess(first["pick_rank"], third["pick_rank"])


class WhatItDeclinesToDraw(unittest.TestCase):

    def test_no_pick_means_NO_PANEL(self):
        """A chart ranking of players alone is the board's own job. The panel's entire reason
        for existing is the asset that cannot be ranked any other way."""
        self.assertIsNone(rp.alongside(chart(), CANDS, None))

    def test_an_UNPRICED_pick_means_no_panel_either(self):
        """A 16-team league drafting against a 12-slot chart reaches 1.13 with no price. There
        is then nothing to place, and a panel of players alone would be answering a question
        nobody asked."""
        m = chart()
        self.assertIsNone(rp.alongside(m, CANDS, asset(m, 13)))

    def test_no_candidates_means_no_panel(self):
        m = chart()
        self.assertIsNone(rp.alongside(m, [], asset(m)))
        self.assertIsNone(rp.alongside(m, None, asset(m)))

    def test_a_candidate_with_no_name_is_skipped_not_crashed_on(self):
        m = chart()
        got = rp.alongside(m, [{"position": "RB"}] + CANDS, asset(m))
        self.assertEqual(len(got["rows"]) + len(got["unplaced"]), 5)


class TheRowsTheChartCannotPlace(unittest.TestCase):

    EXTRA = [{"name": "Nobody", "position": "LB"}] + CANDS

    def test_they_are_SEPARATE_from_the_ranking(self):
        """`#346`: sorted into the ranking they would sit at the bottom and read as worth
        least, which is a measurement nobody made."""
        m = chart()
        got = rp.alongside(m, self.EXTRA, asset(m))
        self.assertEqual([u["name"] for u in got["unplaced"]], ["Nobody"])
        self.assertNotIn("Nobody", [r["name"] for r in got["rows"]])

    def test_they_keep_their_BOARD_rank_so_a_reader_sees_WHICH_one_is_missing(self):
        """THE DEFECT THIS EXISTS FOR, found by rendering: on the committed fixture the one
        candidate this chart does not price is the BOARD'S #1."""
        m = chart()
        got = rp.alongside(m, self.EXTRA, asset(m))
        self.assertEqual(got["unplaced"][0]["board_rank"], 1)

    def test_they_are_in_the_BOARDS_order(self):
        m = chart()
        got = rp.alongside(m, CANDS + [{"name": "Zed", "position": "DL"},
                                       {"name": "Yan", "position": "DB"}], asset(m))
        self.assertEqual([u["board_rank"] for u in got["unplaced"]], [5, 6])

    def test_each_carries_its_reason(self):
        m = chart()
        got = rp.alongside(m, self.EXTRA, asset(m))
        self.assertEqual(got["unplaced"][0]["why"], rp.WHY_NO_CHART_PRICE)
        self.assertIn("not a worse answer", rp.WHY_NO_CHART_PRICE)

    def test_a_placed_row_carries_NO_reason(self):
        """`#187` the other way: a reason on a row that has a number is a contradiction."""
        m = chart()
        got = rp.alongside(m, self.EXTRA, asset(m))
        self.assertTrue(all(r["why"] is None for r in got["rows"]))

    def test_the_flip_count_IGNORES_them(self):
        """Pairing an absence with a number is comparing two different kinds of thing."""
        m = chart()
        self.assertEqual(rp.alongside(m, self.EXTRA, asset(m))["pairs"],
                         rp.alongside(m, CANDS, asset(m))["pairs"])

    def test_the_callers_list_is_NOT_reordered(self):
        """`#391`: `candidates` is the board's own list and every other consumer reads it."""
        m = chart()
        mine = list(CANDS)
        rp.alongside(m, mine, asset(m))
        self.assertEqual([c["name"] for c in mine], [c["name"] for c in CANDS])


# ---------------------------------------------------------------------------------------------
# the producer wiring


class TheBoardProducerCarriesIt(unittest.TestCase):

    def test_draft_board_from_reads_the_queue_BEFORE_the_slots_are_stripped(self):
        """`placeholder_queue` counts the placeholder slots to know how deep the queue runs.
        Read after `without_placeholder_slots` it would see none of them and report a queue
        zero rounds deep on exactly the leagues that have one."""
        import inspect
        src = inspect.getsource(ls.draft_board_from)
        before = src.index("queue = placeholder_queue(")
        after = src.index("_kept = league_format.without_placeholder_slots(")
        self.assertLess(before, after)

    def test_the_board_carries_the_ranking_and_the_queue(self):
        import inspect
        src = inspect.getsource(ls.draft_board_from)
        self.assertIn('"second_ranking": rp.alongside(', src)
        self.assertIn('"placeholder_queue": queue,', src)

    def test_the_row_budget_is_a_named_constant_not_a_number_in_the_call(self):
        """`#437`: a count spelled into a call is a number nobody can find again."""
        self.assertIsInstance(ls.SECOND_RANKING_ROWS, int)
        self.assertGreaterEqual(ls.SECOND_RANKING_ROWS, DR.ALTERNATIVES + 1)


# ---------------------------------------------------------------------------------------------
# the page


class TheDraftRoomPlacesIt(unittest.TestCase):

    def board(self, cands=None, ordinal=1):
        m = chart()
        return {"second_ranking": rp.alongside(m, CANDS if cands is None else cands,
                                               asset(m, ordinal))}

    def test_no_ranking_draws_NOTHING(self):
        self.assertEqual(DR.second_ranking_block({}), "")
        self.assertEqual(DR.second_ranking_block({"second_ranking": None}), "")

    def test_the_pick_its_price_and_its_rank_are_on_the_page(self):
        html = DR.second_ranking_block(self.board())
        self.assertIn("Rookie Pick 1.01", html)
        self.assertIn("is worth 83 here", html)
        self.assertIn("3rd of the 5", html)

    def test_the_rank_is_spelled_in_english_including_the_teens(self):
        """A 13-row table reaches 11th/12th/13th, which is what a naive `n % 10` gets wrong."""
        self.assertEqual([DR.ordinal(n) for n in (1, 2, 3, 4, 11, 12, 13, 21, 22)],
                         ["1st", "2nd", "3rd", "4th", "11th", "12th", "13th", "21st", "22nd"])

    def test_every_row_shows_its_board_rank(self):
        html = DR.second_ranking_block(self.board())
        for n in (1, 2, 3, 4):
            self.assertIn(f"board #{n}", html)

    def test_the_flip_count_is_on_the_page_in_PLAIN_WORDS(self):
        html = DR.second_ranking_block(self.board())
        self.assertIn("Of the 6 ways to pair these players", html)
        self.assertIn("<b>4</b> in the opposite order", html)

    def test_AN_UNPLACED_CANDIDATE_IS_A_ROW_not_a_footnote(self):
        """THE DEFECT, found by rendering: the first version listed eleven options and silently
        dropped the twelfth, which was the BOARD'S #1, with the explanation folded into a
        reveal nobody would open. The most consequential absence was the least visible."""
        html = DR.second_ranking_block(
            self.board(cands=[{"name": "Nobody", "position": "LB"}] + CANDS))
        head, sep, _tail = html.partition("<details")
        self.assertTrue(sep)
        self.assertIn("Nobody", head)
        self.assertIn("Not on this chart", head)
        self.assertIn("board #1", head)

    def test_and_its_reason_is_TYPESET_not_only_a_tooltip(self):
        """`#428` measured what a tooltip costs on a phone; `#426` is the ruling that a reason
        lifted out of one is prose, not another tooltip."""
        html = DR.second_ranking_block(
            self.board(cands=[{"name": "Nobody", "position": "LB"}] + CANDS))
        _head, _sep, tail = html.partition("<details")
        self.assertIn("not a worse answer", tail)
        self.assertIn('<p class="srwhy">', tail)

    def test_with_NO_unplaced_row_the_reason_is_not_printed(self):
        """`#366` with the arrow reversed: prose explaining an absence that did not happen."""
        html = DR.second_ranking_block(self.board())
        self.assertNotIn("not a worse answer", html)

    def test_the_caveats_are_BEHIND_the_reveal(self):
        html = DR.second_ranking_block(self.board())
        head, _sep, tail = html.partition("<details")
        for caveat in ("dynasty asset value", "published 2026-08-20"):
            self.assertNotIn(caveat, head, caveat)
            self.assertIn(caveat, tail, caveat)

    def test_ONE_FACT_ONE_RENDERING_in_the_reveal(self):
        """`#126`/`#438`. The first version added a paragraph saying "a draft pick has no
        points projection, so this is the only ordering it can appear in" -- which is the
        closing clause of `WHY_TWO_ORDERINGS` itself. Rendered, the two sat one above the
        other."""
        html = DR.second_ranking_block(self.board())
        self.assertEqual(html.count("no points projection"), 1)

    def test_the_reveal_carries_a_DISCLOSURE_MARKER(self):
        """`display:flex` on a summary removes the browser's own, which `#451b` found by
        rendering the League room's reveal as a heading."""
        css = (R7 / "build_draft.py").read_text()
        self.assertIn('.drf .srmore summary::before{content:""', css)
        self.assertIn("border-left:5px solid currentColor", css)
        self.assertIn(".drf .srmore[open] summary::before{transform:rotate(90deg)}", css)

    def test_the_page_DERIVES_none_of_it(self):
        """`#338`. Every number is the producer's: the prices, the order, the ranks, the flips."""
        import inspect
        src = inspect.getsource(DR.second_ranking_block)
        for spelled in ("chart_price", "merge_player", "sorted(", "trade_values"):
            self.assertNotIn(spelled, src, spelled)


class TheCommittedPageShowsIt(unittest.TestCase):
    """`#445`: a state with no committed page is a state no rendering gate ever measures."""

    PAGE = R7 / "draft_placeholders.html"

    def test_the_page_is_committed(self):
        self.assertTrue(self.PAGE.exists(), f"{self.PAGE} was never built")

    def test_it_shows_the_ranking_the_other_draft_pages_do_not(self):
        html = self.PAGE.read_text()
        self.assertIn('class="srnk"', html)
        self.assertIn("Rookie Pick 1.0", html)
        self.assertIn("in the opposite order", html)
        for other in ("draft.html", "draft_none.html"):
            self.assertNotIn('class="srnk"', (R7 / other).read_text(), other)

    def test_it_shows_the_UNPLACED_row_which_is_the_boards_own_leader(self):
        """The committed fixture's board #1 is the one this chart cannot price, which is how
        the defect was found at all. If that ever stops being true the test says so rather
        than quietly stopping covering the case."""
        html = self.PAGE.read_text()
        self.assertIn("Not on this chart", html)
        self.assertIn("board #1", html)

    def test_its_numbers_come_from_the_PRODUCER(self):
        import inspect
        src = inspect.getsource(DR.placeholder_fixture)
        self.assertIn("rookie_picks.alongside(", src)
        self.assertIn("data_merger.DataMerger()", src)
        self.assertIn("ls.SECOND_RANKING_ROWS", src)




class TheLiveRefreshControlOnlyAppearsWhereItCanPost(unittest.TestCase):
    """`#470`. The owner's live-draft refresh reaches him as a button in the Draft Room header,
    and it must NOT reach a committed standalone page -- `#365`'s rule for links, applied to a
    form: a page with no server behind it gets no control rather than one that posts into the
    void. `live_source` writes `league_id` and the committed fixtures carry none, which is the
    same key the dashboard's claim-standing form already reads the same way.

    IT RENDERS IN THE HEADER, NOT ON THE CLOCK STRIP, for two reasons worth pinning. The strip
    already owns how old the picks are, so putting the age beside the button would be the
    second copy this repo keeps finding (`#126`). And the header renders when there is NO
    BOARD -- the state where a refresh is most likely to be the thing that helps, because a
    draft that had not started when the snapshot was taken has no board at all."""

    @staticmethod
    def _draft():
        import importlib.util
        name = "r7_draft_t470"
        if name not in sys.modules:
            spec = importlib.util.spec_from_file_location(
                name, pathlib.Path(__file__).resolve().parent
                / "ui_explore" / "round7" / "build_draft.py")
            module = importlib.util.module_from_spec(spec)
            sys.modules[name] = module
            spec.loader.exec_module(module)
        return sys.modules[name]

    def test_a_league_gets_the_button(self):
        out = self._draft().build({"league_id": "L9", "league_name": "Mine"})
        self.assertIn('action="/refresh-draft"', out)
        self.assertIn('value="L9"', out, "the form does not carry the league it would refresh")

    def test_a_standalone_page_gets_none(self):
        out = self._draft().build({"league_name": "Committed example"})
        self.assertNotIn("/refresh-draft", out,
                         "a page with no server behind it carries a button that posts nowhere")

    def test_the_committed_fixtures_carry_no_league_so_no_page_can_grow_one(self):
        """THE GUARD THAT MAKES THE ABOVE STRUCTURAL rather than a property of today's
        fixtures. If a fixture ever gains a `league_id`, this fails and whoever added it has
        to decide deliberately whether that page should carry a live control."""
        draft = self._draft()
        self.assertIsNone(draft.placeholder_fixture().get("league_id"),
                          "the placeholder fixture now names a league, so the committed page "
                          "it builds would carry a POST button with no server behind it")

    def test_the_button_renders_even_with_no_board(self):
        # The state where refreshing is most likely to be what helps.
        out = self._draft().build({"league_id": "L9", "draft_board": None,
                                   "draft_board_why": "the draft has not started"})
        self.assertIn('action="/refresh-draft"', out)
        self.assertIn("has not started", out)

    def test_it_says_what_it_will_not_touch(self):
        """The owner's reason for two buttons was never speed, so the page carries the property
        he is relying on while he is making a pick."""
        out = self._draft().build({"league_id": "L9"})
        self.assertIn("every valuation stays exactly as it is", out)

    def test_it_does_not_restate_the_age_the_clock_strip_owns(self):
        # `#126`: "12 picks made, pulled 45s ago" has one home and it is `clock_strip`.
        control = self._draft().refresh_control({"league_id": "L9"})
        for word in ("pulled", "ago", "picks made"):
            with self.subTest(word=word):
                self.assertNotIn(word, control)


if __name__ == "__main__":
    unittest.main()
