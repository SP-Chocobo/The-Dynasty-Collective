"""`#451d`. A roster does not hold three kickers; it holds the 1.04, the 2.01 and the 3.07.

The owner's rule, 2026-12-25: "first kicker represents 1.01, second kicker represents 1.02,
etc". `#451b` built the queue and `#451c` gave the BOARD its head; this is the other half --
which of those picks MY roster already owns, read off the draft's own take order.

ONE WALK, TWO CUTS (`#126`). `placeholder_selections` is the single home for the owner's rule
and returns `{ordinal, player_id, roster_id}` per selection. The QUEUE wants how many have gone
league-wide (`placeholders_taken`, a projection of it); a ROSTER wants which of them are its
own. Walking the picks twice would be two implementations of one rule, and `#52` records what
a second copy of pick arithmetic costs when the copies drift.

THE ORDINAL FOLLOWS THE SELECTION, NOT THE DRAFTER, and that is correct rather than convenient.
If another roster took the 22nd placeholder and later traded that player to me, I hold the
2.06 -- which is exactly how a dynasty pick changes hands.

A SEPARATE FACT, NOT A REWRITE OF `roster_rows`. Those rows feed `optimize_lineup`,
`bye_collision`, `slot_coverage` and the Matchup room, all of which ask "who can fill this
seat" -- a question about PLAYERS. Renaming a row there would change four solvers to fix a
display, and `#450` has already taken these slots out of the lineup arithmetic. The page
suppresses the position's group and places the picks instead.
"""
import json
import pathlib
import shutil
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "ui_explore" / "round7"))
sys.path.insert(0, str(ROOT / "ui_explore" / "round5"))

import league_format as lf  # noqa: E402
import live_source as ls  # noqa: E402
import rookie_picks as rp  # noqa: E402

R7 = ROOT / "ui_explore" / "round7"


def _roster_builder():
    import importlib.util
    spec = importlib.util.spec_from_file_location("r7_roster_t451d", R7 / "build_roster.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RB = _roster_builder()


class FakeChart:
    """A chart with pick rows only -- this item never prices a player."""

    def __init__(self, depth=12, rounds=(1, 2, 3)):
        import pandas as pd
        recs = []
        for rnd in rounds:
            for slot in range(1, depth + 1):
                recs.append({"name": f"{rnd}.{slot:02d}",
                             "value": max(1, 90 - (rnd - 1) * 30 - slot * 4),
                             "asset_type": "rookie_pick_slot"})
        recs.append({"name": "2027 Random Rd 1", "value": 29, "asset_type": "future_pick"})
        for r in recs:
            r["norm_name"] = r["name"].lower().strip()
            r["source_date"] = "2026-08-20"
            r["source_file"] = "fake_chart.csv"
        self.trade_values = pd.DataFrame(recs)

    def pick_value(self, label):
        hit = self.trade_values[self.trade_values["norm_name"] == str(label).lower().strip()]
        return int(hit.iloc[0]["value"]) if not hit.empty else None

    def merge_player(self, name, position=None, team=None):
        return {}


TEAMS = 16
LEAGUE = {"league_id": "L1", "roster_positions": ["QB", "RB", "K", "K", "K", "BN"],
          "total_rosters": TEAMS, "settings": {"num_teams": TEAMS}}

#: ids 0..19; every third one is a kicker, so the placeholder selections are 1, 4, 7, 10, ...
PLAYERS = {str(i): {"full_name": f"Player {i}",
                    "fantasy_positions": ["K" if i % 3 == 0 else "RB"]} for i in range(20)}
PICKS = [{"player_id": str(i), "roster_id": 5 if i % 2 else 9} for i in range(20)]


class Redirected(unittest.TestCase):
    """The store under a throwaway directory (`#432`, `#446`)."""

    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self._path = lf.FORMATS_PATH
        lf.FORMATS_PATH = self.tmp / "league_formats.json"
        lf.set_placeholder_arrangement("L1", "K")
        self.addCleanup(lambda: shutil.rmtree(self.tmp, ignore_errors=True))
        self.addCleanup(setattr, lf, "FORMATS_PATH", self._path)

    def held(self, players=None, picks=None, merger=True, league=None):
        mine = {"roster_id": 5, "players": players if players is not None
                else [str(i) for i in (0, 3, 6)]}
        return ls.held_picks(league or LEAGUE, mine,
                             PICKS if picks is None else picks, PLAYERS,
                             FakeChart() if merger is True else merger)


# ---------------------------------------------------------------------------------------------
# one walk


class OneWalkTwoCuts(unittest.TestCase):

    def test_the_selections_carry_the_ordinal_the_player_and_the_roster(self):
        got = lf.placeholder_selections(PICKS, PLAYERS, "K")
        self.assertEqual([s["ordinal"] for s in got[:3]], [1, 4, 7])
        self.assertEqual([s["player_id"] for s in got[:3]], ["0", "3", "6"])
        self.assertEqual(got[0]["roster_id"], 9)

    def test_placeholders_taken_is_a_PROJECTION_of_it(self):
        """`#126`: the queue's cut and the roster's cut must come from one walk, or they can
        disagree about which selection was the Nth."""
        self.assertEqual(lf.placeholders_taken(PICKS, PLAYERS, "K"),
                         [s["ordinal"] for s in lf.placeholder_selections(PICKS, PLAYERS, "K")])

    def test_it_walks_the_picks_ONCE(self):
        src = (ROOT / "league_format.py").read_text()
        body = src[src.index("def placeholder_selections"):]
        self.assertEqual(body.count("for pick in list(picks or []):"), 1)
        self.assertIn("return [s[\"ordinal\"] for s in placeholder_selections(", body)

    def test_no_slot_and_no_picks_are_both_EMPTY_not_a_failure(self):
        self.assertEqual(lf.placeholder_selections(PICKS, PLAYERS, None), [])
        self.assertEqual(lf.placeholder_selections([], PLAYERS, "K"), [])
        self.assertEqual(lf.placeholder_selections(None, PLAYERS, "K"), [])


# ---------------------------------------------------------------------------------------------
# which picks this roster holds


class WhichPicksTheRosterHolds(Redirected):

    def test_a_roster_holds_PICKS_named_by_their_place_in_the_take_order(self):
        got = self.held()
        self.assertEqual([h["label"] for h in got["held"]], ["1.01", "1.04", "1.07"])
        self.assertEqual([h["ordinal"] for h in got["held"]], [1, 4, 7])

    def test_each_pick_names_the_player_standing_in_for_it(self):
        """"Clean replacement, and what is being replaced with the rookies" -- a reader
        comparing this page with Sleeper has to be able to reconcile them."""
        got = self.held()
        self.assertEqual([h["player_name"] for h in got["held"]],
                         ["Player 0", "Player 3", "Player 6"])
        self.assertEqual([h["player_id"] for h in got["held"]], ["0", "3", "6"])

    def test_the_ordinal_follows_the_SELECTION_not_the_drafter(self):
        """Player 0 was taken by roster 9. Holding him now means holding the 1.01, which is
        exactly how a dynasty pick changes hands."""
        self.assertEqual(lf.placeholder_selections(PICKS, PLAYERS, "K")[0]["roster_id"], 9)
        self.assertIn("1.01", [h["label"] for h in self.held(players=["0"])["held"]])

    def test_they_are_in_TAKE_ORDER_not_value_order(self):
        """A list of picks a roster holds is a list of draft positions, not a ranking
        (`#437`). Sorting by value would invert the moment a chart prices a later slot higher.

        THE CHART HERE IS DELIBERATELY NOT MONOTONE, and a mutation is why. The ordinary
        fixture descends 1.01 > 1.04 > 1.07, so take order and value order AGREE and an arm
        that sorted by value survived -- the same hole `#451` found in `priced()`. A guard that
        cannot tell two orderings apart is not guarding the ordering.
        """
        class Inverted(FakeChart):
            def pick_value(self, label):
                return {"1.01": 10, "1.04": 50, "1.07": 90}.get(str(label))
        got = self.held(players=["6", "0", "3"], merger=Inverted())
        self.assertEqual([h["ordinal"] for h in got["held"]], [1, 4, 7])
        self.assertEqual([h["value"] for h in got["held"]], [10, 50, 90])
        # ...and the reverse-sorted reading is a DIFFERENT list, or the case proves nothing
        self.assertNotEqual([h["ordinal"] for h in got["held"]],
                            [h["ordinal"] for h in sorted(got["held"],
                                                          key=lambda r: -r["value"])])

    def test_the_price_falls_with_the_slot(self):
        values = [h["value"] for h in self.held()["held"]]
        self.assertEqual(values, sorted(values, reverse=True))

    def test_a_roster_holding_NO_placeholder_slot_holds_no_picks(self):
        got = self.held(players=["1", "2"])
        self.assertEqual(got["held"], [])
        self.assertEqual(got["unmatched"], [])
        self.assertIsNone(got["total"])

    def test_no_arrangement_produces_NOTHING(self):
        lf.set_placeholder_arrangement("L1", None)
        self.assertIsNone(self.held())

    def test_the_bank_and_its_date_ride_along(self):
        got = self.held()
        self.assertEqual(got["dated"], "2026-08-20")
        self.assertEqual(got["bank"], "fake_chart.csv")
        self.assertTrue(all(h["dated"] == "2026-08-20" for h in got["held"]))


class TheRowsItCannotNameAPickFor(Redirected):

    def test_a_rostered_player_who_was_never_drafted_is_UNMATCHED(self):
        """`#187`: a roster holding four placeholder slots and three pick identities must say
        WHICH one it could not place. Dropped, it would simply be gone."""
        got = self.held(players=["0", "3", "6"], picks=[p for p in PICKS
                                                        if p["player_id"] != "3"])
        self.assertEqual([h["player_id"] for h in got["held"]], ["0", "6"])
        self.assertEqual([u["player_id"] for u in got["unmatched"]], ["3"])
        self.assertEqual(got["unmatched"][0]["why"], ls.WHY_NOT_DRAFTED)

    def test_the_reason_says_the_ordinal_only_indexes_the_DRAFT(self):
        self.assertIn("waiver, trade or import", ls.WHY_NOT_DRAFTED)
        self.assertIn("only indexes the draft", ls.WHY_NOT_DRAFTED)

    def test_NO_DRAFT_AT_ALL_is_a_different_absence(self):
        """One player with no ordinal is not the same fact as no draft captured, and a reader
        deciding whether to re-sync needs to know which they are looking at."""
        got = self.held(picks=[])
        self.assertEqual(got["held"], [])
        self.assertEqual(len(got["unmatched"]), 3)
        self.assertEqual(got["unmatched"][0]["why"], ls.WHY_NO_DRAFT_CAPTURED)
        self.assertNotEqual(ls.WHY_NO_DRAFT_CAPTURED, ls.WHY_NOT_DRAFTED)

    def test_NO_VALUATION_BANK_is_a_third_one(self):
        got = self.held(merger=None)
        self.assertEqual(got["held"], [])
        self.assertIn("no valuation bank", got["unmatched"][0]["why"])

    def test_and_a_FLOORED_team_count_is_a_fourth(self):
        """`team_count` never returns 0 -- it floors at ONE and says so in its basis. Used, a
        floor of one makes every placeholder selection the first of its round."""
        bare = {"league_id": "L1", "roster_positions": ["QB", "K", "K"]}
        got = self.held(league=bare, picks=[{"player_id": str(i)} for i in range(20)])
        self.assertEqual(got["held"], [])
        self.assertIn("team count could not be determined", got["unmatched"][0]["why"])

    def test_an_undrafted_player_keeps_HIS_OWN_reason_even_when_the_bank_is_missing(self):
        """Two things can be wrong at once, and the row says which one is about IT."""
        got = self.held(players=["0", "3"],
                        picks=[p for p in PICKS if p["player_id"] != "3"], merger=None)
        reasons = {u["player_id"]: u["why"] for u in got["unmatched"]}
        self.assertEqual(reasons["3"], ls.WHY_NOT_DRAFTED)
        self.assertIn("no valuation bank", reasons["0"])


class WhatTheHoldingIsWorth(Redirected):

    def test_the_total_is_the_sum_of_the_priced_rows(self):
        got = self.held()
        self.assertEqual(got["total"]["value"],
                         sum(h["value"] for h in got["held"]))

    def test_it_says_HOW_MANY_of_the_picks_it_covers(self):
        """`#187`. A 16-team league drafting against a 12-slot chart holds picks the chart does
        not price, so a bare sum would quietly be a total of some of them."""
        got = self.held()
        self.assertEqual(got["total"]["priced"], 3)
        self.assertEqual(got["total"]["of"], 3)

    def test_an_unpriced_pick_is_counted_in_OF_and_not_in_VALUE(self):
        deep = {"league_id": "L1", "roster_positions": ["K", "K"],
                "total_rosters": 16, "settings": {"num_teams": 16}}
        # ordinal 13 in a 16-team league is 1.13, which a 12-slot chart does not price
        players = {str(i): {"full_name": f"P{i}", "fantasy_positions": ["K"]} for i in range(14)}
        picks = [{"player_id": str(i)} for i in range(14)]
        got = ls.held_picks(deep, {"roster_id": 5, "players": ["0", "12"]},
                            picks, players, FakeChart())
        self.assertEqual(got["total"]["of"], 2)
        self.assertEqual(got["total"]["priced"], 1)
        self.assertIsNone(got["held"][1]["value"])
        self.assertIn("16 slots a round", got["held"][1]["why"])

    def test_the_sum_carries_its_OWN_sentence_not_the_draft_rooms(self):
        """`#399`. The first draft reached for `WHY_NOT_A_BOARD_RANK`, which is written for the
        panel beside a draft board and explains "this is not a board rank" -- on a page that
        shows no board rank at all. A reason borrowed into a context it was not written for
        outlives its own subject."""
        got = self.held()
        self.assertEqual(got["total"]["why"], rp.WHY_PICKS_ADD)
        self.assertNotIn("board rank", got["total"]["why"])
        self.assertIn("same chart", rp.WHY_PICKS_ADD)
        self.assertIn("not this league's points", rp.WHY_PICKS_ADD)


class TheProducerIsWiredIn(unittest.TestCase):

    def test_from_snapshot_writes_it_AFTER_the_draft_is_read(self):
        """The join needs the draft's take order, and `roster_rows` runs well before it."""
        import inspect
        src = inspect.getsource(ls.from_snapshot)
        self.assertLess(src.index("draft_info, draft_why = draft_from(snap)"),
                        src.index('fx["held_picks"]'))

    def test_it_reads_the_drafts_OWN_picks_and_MY_roster(self):
        """ASKED OF THE SYNTAX TREE, NOT OF THE TEXT (`#495`). This matched the call site's
        source LINE FOR LINE, so adding one keyword argument to `held_picks` broke it --
        `#495` added `season`, which the call has to carry and which says nothing about the
        property this test is named for. A pin on formatting fires on every reformat and on
        every honest extension; a pin on the ARGUMENTS fires only when the wiring is wrong.

        The property is unchanged: this roster's picks come from the DRAFT's own take order
        and from MY roster, not from the snapshot at large.
        """
        import ast
        import inspect
        tree = ast.parse(inspect.getsource(ls.from_snapshot).lstrip())
        calls = [n for n in ast.walk(tree)
                 if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
                 and n.func.id == "held_picks"]
        self.assertEqual(1, len(calls), "from_snapshot no longer calls held_picks exactly once")
        args = calls[0].args
        self.assertEqual(["league", "mine"], [a.id for a in args[:2] if isinstance(a, ast.Name)],
                         "held_picks is no longer handed this league and MY roster")
        picks = ast.unparse(args[2])
        self.assertIn("draft_info", picks,
                      "the picks no longer come from the draft's own take order")
        self.assertIn("picks", picks)
        self.assertEqual(["players_db", "merger"],
                         [a.id for a in args[3:5] if isinstance(a, ast.Name)])

    def test_roster_rows_is_NOT_rewritten(self):
        """Those rows feed four solvers that ask "who can fill this seat". Renaming a row there
        would change all of them to fix a display."""
        import inspect
        src = inspect.getsource(ls.roster_rows)
        for spelled in ("held_picks", "rookie_picks", "Rookie Pick", "placeholder"):
            self.assertNotIn(spelled, src, spelled)


# ---------------------------------------------------------------------------------------------
# the page


class TheRosterRoomPlacesIt(Redirected):

    def fx(self, **over):
        base = {"roster": [{"id": str(i), "name": f"Player {i}", "position": "K",
                            "value": 0.0, "priced": False} for i in (0, 3, 6)]
                + [{"id": "1", "name": "Player 1", "position": "RB",
                    "value": 9.0, "priced": True}],
                "starters": [], "league": {"roster_positions": ["RB", "K", "K", "K"]},
                "held_picks": self.held()}
        base.update(over)
        return base

    def test_the_picks_are_on_the_page_with_what_they_stand_in_for(self):
        html = RB.picks_block(self.fx())
        self.assertIn("Rookie Pick 1.01", html)
        self.assertIn("Rookie Pick 1.07", html)
        self.assertIn("Player 3", html)

    def test_EACH_PICKS_PRICE_IS_ON_THE_PAGE(self):
        """A mutation found this missing: the rows named the picks and the test never looked
        at the one column the whole block is about. "At what cost" is half the owner's rule."""
        hp = self.held()
        html = RB.picks_block(self.fx(held_picks=hp))
        for h in hp["held"]:
            self.assertIn(f'<span class="kval">{h["value"]}</span>', html, h["label"])

    def test_an_unpriced_pick_shows_an_absence_and_NOT_a_zero(self):
        """`#187`/`#346`: an unpriced slot rendered as 0 would read as the cheapest thing on
        the page, which is a measurement nobody made."""
        deep = {"league_id": "L1", "roster_positions": ["K", "K"],
                "total_rosters": 16, "settings": {"num_teams": 16}}
        players = {str(i): {"full_name": f"P{i}", "fantasy_positions": ["K"]} for i in range(14)}
        hp = ls.held_picks(deep, {"roster_id": 5, "players": ["12"]},
                           [{"player_id": str(i)} for i in range(14)], players, FakeChart())
        html = RB.picks_block(self.fx(held_picks=hp))
        self.assertIn("&mdash;", html)
        self.assertNotIn('<span class="kval">0</span>', html)
        # ...and the TOTAL is an absence too, which is how this test found the defect: a sum
        # over nothing rendered as "Together / 0 of 1 priced / 0".
        self.assertIsNone(hp["total"]["value"])
        self.assertEqual(hp["total"]["no_value_why"], ls.WHY_NO_TOTAL)
        self.assertIn("0 of 1 priced", html)

    def test_a_total_over_nothing_is_an_ABSENCE_not_a_zero(self):
        """`#187`/`#346`. Arithmetically a sum over an empty set is 0; as a claim, "the picks
        you hold are worth nothing" is false. And it is not the same fact as holding none --
        there IS a holding, and this chart prices none of it, which for a 16-team league
        against a 12-slot chart is the ordinary case at the back of a round."""
        self.assertIn("A sum over nothing is not a value of nothing", ls.WHY_NO_TOTAL)
        self.assertNotEqual(ls.WHY_NO_TOTAL, ls.WHY_NOT_DRAFTED)

    def test_no_arrangement_draws_NOTHING(self):
        self.assertEqual(RB.picks_block({}), "")
        self.assertEqual(RB.picks_block({"held_picks": None}), "")

    def test_THE_POSITIONS_GROUP_IS_SUPPRESSED(self):
        """`#438` with the arrow reversed. Left in, a reader meets the same three roster slots
        twice -- once as kickers priced at an unpriced 0.0 and once as the picks they stand in
        for."""
        self.assertEqual(RB.position_order(self.fx()), ["RB"])

    def test_and_it_is_NOT_suppressed_when_the_league_runs_no_arrangement(self):
        """The guard that makes the test above mean something: with no arrangement the K group
        is an ordinary position group and must stay."""
        self.assertIn("K", RB.position_order(self.fx(held_picks=None)))

    def test_the_suppressed_position_is_the_PRODUCERS_answer(self):
        """`#338`: the page reads which position stands in; it does not decide."""
        import inspect
        src = inspect.getsource(RB.position_order)
        self.assertIn('(fx.get("held_picks") or {}).get("slot")', src)

    def test_AN_UNMATCHED_ROW_IS_LABELLED_IN_WORDS(self):
        """THE DEFECT, found by rendering -- and it is `#451c`'s defect one item later in a
        different room. An em dash under a "Pick" heading says nothing on the page about what
        kind of row it is, and its reason lives in a title no phone reader can reach."""
        html = RB.picks_block(self.fx(
            held_picks=self.held(picks=[p for p in PICKS if p["player_id"] != "3"])))
        head, sep, tail = html.partition("<details")
        self.assertTrue(sep)
        self.assertIn("On the roster, not in the draft", head)
        self.assertIn("Player 3", head)

    def test_and_the_reason_is_TYPESET_in_the_reveal(self):
        """`#428`/`#426`: a tooltip has no reader on a phone."""
        html = RB.picks_block(self.fx(
            held_picks=self.held(picks=[p for p in PICKS if p["player_id"] != "3"])))
        _head, _sep, tail = html.partition("<details")
        self.assertIn("only indexes the draft", tail)

    def test_with_nothing_unmatched_neither_is_printed(self):
        """`#366` with the arrow reversed: prose about an absence that did not happen."""
        html = RB.picks_block(self.fx())
        self.assertNotIn("On the roster, not in the draft", html)
        self.assertNotIn("only indexes the draft", html)

    def test_the_total_is_on_the_page_and_says_what_it_covers(self):
        html = RB.picks_block(self.fx())
        self.assertIn("Together", html)
        self.assertIn("all 3 priced", html)

    def test_a_partial_total_says_so(self):
        deep = {"league_id": "L1", "roster_positions": ["K", "K"],
                "total_rosters": 16, "settings": {"num_teams": 16}}
        players = {str(i): {"full_name": f"P{i}", "fantasy_positions": ["K"]} for i in range(14)}
        hp = ls.held_picks(deep, {"roster_id": 5, "players": ["0", "12"]},
                           [{"player_id": str(i)} for i in range(14)], players, FakeChart())
        self.assertIn("1 of 2 priced", RB.picks_block(self.fx(held_picks=hp)))

    def test_a_roster_with_the_slots_and_no_picks_says_so_rather_than_drawing_a_table(self):
        html = RB.picks_block(self.fx(held_picks=self.held(players=["1", "2"])))
        self.assertIn("holds none of them", html)
        self.assertNotIn("<table", html)

    def test_the_bank_and_date_are_on_the_page_NOT_behind_the_reveal(self):
        html = RB.picks_block(self.fx())
        head, _sep, _tail = html.partition("<details")
        self.assertIn("2026-08-20", head)
        self.assertIn("fake_chart.csv", head)

    def test_the_reveal_carries_a_DISCLOSURE_MARKER(self):
        css = (R7 / "build_roster.py").read_text()
        self.assertIn('.roster .kmore summary::before{content:""', css)
        self.assertIn(".roster .kmore[open] summary::before{transform:rotate(90deg)}", css)

    def test_the_page_DERIVES_none_of_it(self):
        """`#338`. The picks, the prices, the total and its coverage are all the producer's."""
        import inspect
        src = inspect.getsource(RB.picks_block) + inspect.getsource(RB.total_row)
        for spelled in ("asset_for", "pick_value", "sum(", "sorted(", "ordinal_to_slot"):
            self.assertNotIn(spelled, src, spelled)


class TheCommittedPageShowsIt(unittest.TestCase):
    """`#445`: a state with no committed page is a state no rendering gate ever measures."""

    PAGE = R7 / "roster_placeholders.html"

    def test_the_page_is_committed(self):
        self.assertTrue(self.PAGE.exists(), f"{self.PAGE} was never built")

    def test_it_shows_the_picks_the_other_roster_pages_do_not(self):
        html = self.PAGE.read_text()
        self.assertIn('class="kpk"', html)
        self.assertIn("Rookie Pick 1.0", html)
        self.assertIn("Together", html)
        for other in ("roster.html", "roster_quiet.html"):
            self.assertNotIn('class="kpk"', (R7 / other).read_text(), other)

    def test_it_shows_BOTH_arms_so_a_gate_measures_both(self):
        html = self.PAGE.read_text()
        self.assertIn("On the roster, not in the draft", html)

    def test_the_suppressed_group_really_is_gone_from_it(self):
        """The page is the proof: no position pill for the placeholder slot anywhere on it."""
        html = self.PAGE.read_text()
        self.assertNotIn('>K<', html)

    def test_its_numbers_come_from_the_PRODUCER(self):
        import inspect
        src = inspect.getsource(RB.placeholder_fixture)
        self.assertIn("live_source.held_picks(", src)
        self.assertIn("data_merger.DataMerger()", src)

    def test_building_it_does_not_write_to_the_real_store(self):
        import inspect
        src = inspect.getsource(RB.placeholder_fixture)
        self.assertIn("league_format.FORMATS_PATH = tmp", src)
        self.assertIn("league_format.FORMATS_PATH = keep", src)


if __name__ == "__main__":
    unittest.main()
