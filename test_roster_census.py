#!/usr/bin/env python3
"""`#490`: what a roster holds, and what the page may say about it.

THE DEFECT THIS CLOSES IS AN ABSENCE OF A SURFACE, NOT A WRONG ONE. The Draft Room is the one
route that prices a board, and every league the owner actually owns declines to price one --
`#478` timed six such refusals at 0.19-0.41s and `#482` had to BUILD a seat to get a board at
all. So the room he opens between drafts answered nothing. `live_source.roster_census` answers
the two cheap questions instead, and `build_draft` places the answer BELOW the refusal.

WHAT THESE TESTS DEFEND, in the order the data moves:

  1. The producer's four states. `#479` split "unpriced" from "unmeasured" at the player
     level; this is the same split counted per position, and the fourth state -- a row with no
     `projected` key AT ALL -- is the one no live producer can make and no fixture may fake.
  2. The flex slots are NAMED, never divided. Splitting one across the positions it admits
     would invent a requirement the league never stated (`#56`).
  3. The league's own order, placed and not re-sorted (`#437`).
  4. A partial total says what it covers, and a total over nothing is an absence with its
     reason rather than a `0.0` (`#187`).
  5. The page's placement gate, which is the half a later editor would undo while believing
     they were improving the page.
"""
import importlib.util
import json
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent
R7 = ROOT / "ui_explore" / "round7"

import live_source as ls
import player_universe as pu


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _row(position, *, priced=None, projected=None, value=0.0):
    """A roster row in `price_rows`' shape. `projected=None` OMITS the key, which is the
    pre-`#479` capture this suite has to be able to build and the fixtures must not."""
    row = {"id": "x", "name": "A Player", "position": position, "value": value}
    if priced is not None:
        row["priced"] = priced
    if projected is not None:
        row["projected"] = projected
    return row


SLOTS = ["QB", "RB", "RB", "WR", "WR", "TE", "FLEX", "BN", "BN", "IR"]


class TheCensusCountsFourStatesAndNotTwo(unittest.TestCase):
    """`#479` at the roster level. A player can be unmeasured as an ASSET and measured as a
    PRODUCER at the same time, and a page with one column has to lie about one of them."""

    def test_a_priced_row_is_priced(self):
        got, why = ls.roster_census([_row("QB", priced=True, projected=True, value=40.0)], SLOTS)
        self.assertEqual(why, "")
        self.assertEqual(got["total"]["priced"], 1)
        self.assertEqual(got["total"]["projected_only"], 0)

    def test_an_unpriced_but_projected_row_is_its_own_state(self):
        got, _ = ls.roster_census([_row("RB", priced=False, projected=True)], SLOTS)
        self.assertEqual(got["total"]["projected_only"], 1)
        self.assertEqual(got["total"]["nothing"], 0,
                         "a projected player with no price is not 'nothing on file'")

    def test_a_row_with_neither_is_nothing(self):
        got, _ = ls.roster_census([_row("WR", priced=False, projected=False)], SLOTS)
        self.assertEqual(got["total"]["nothing"], 1)

    def test_a_MISSING_projected_key_is_unknown_and_not_False(self):
        """`#187`'s sharpest edge: a missing key is not a missing value. A capture taken
        before `#479` carries no `projected` flag, and reading absent-as-False would report
        'nothing on file' about a player nobody ever asked about."""
        got, _ = ls.roster_census([_row("TE", priced=False)], SLOTS)
        self.assertEqual(got["total"]["unknown"], 1)
        self.assertEqual(got["total"]["nothing"], 0)

    def test_the_four_states_partition_the_roster(self):
        rows = [_row("QB", priced=True, projected=True, value=10.0),
                _row("RB", priced=False, projected=True),
                _row("WR", priced=False, projected=False),
                _row("TE", priced=False)]
        got, _ = ls.roster_census(rows, SLOTS)
        t = got["total"]
        self.assertEqual(t["priced"] + t["projected_only"] + t["nothing"] + t["unknown"],
                         t["held"])
        self.assertEqual(t["held"], 4)


class AFlexSlotIsNamedAndNeverDivided(unittest.TestCase):
    """`#56`: a bound is not a threshold, and "0.33 of a FLEX belongs to RB" is a magnitude
    nobody argued for. The league says what a slot admits; it never says how much of one
    belongs to which position."""

    def test_a_flex_slot_raises_no_positions_dedicated_count(self):
        got, _ = ls.roster_census([_row("RB", priced=True, value=1.0)], ["RB", "FLEX"])
        rb = next(p for p in got["positions"] if p["position"] == "RB")
        self.assertEqual(rb["dedicated_slots"], 1, "the FLEX leaked into RB's requirement")

    def test_the_flex_slots_come_back_named_with_what_they_admit(self):
        got, _ = ls.roster_census([_row("RB", priced=True, value=1.0)],
                                  ["RB", "FLEX", "FLEX", "SUPER_FLEX"])
        self.assertEqual(got["flex"], [
            {"slot": "FLEX", "count": 2, "admits": sorted(pu.FLEX_SLOT_POSITIONS["FLEX"])},
            {"slot": "SUPER_FLEX", "count": 1,
             "admits": sorted(pu.FLEX_SLOT_POSITIONS["SUPER_FLEX"])}])

    def test_what_a_flex_admits_comes_from_the_one_home(self):
        """`lineup_optimizer` already reads `FLEX_SLOT_POSITIONS`; a second spelling here is
        the drift `#126` exists to prevent."""
        got, _ = ls.roster_census([_row("RB", priced=True, value=1.0)], ["RB", "IDP_FLEX"])
        self.assertEqual(got["flex"][0]["admits"],
                         sorted(pu.FLEX_SLOT_POSITIONS["IDP_FLEX"]))


class ASlotThatHoldsNoPlayerIsNoRequirement(unittest.TestCase):
    """A bench seat is not a demand for a player, and `#450` is why this is a named set: the
    owner's 16-team league uses K as a PLACEHOLDER for 2027 rookie picks."""

    def test_bench_taxi_and_ir_raise_nothing(self):
        got, _ = ls.roster_census([_row("QB", priced=True, value=1.0)],
                                  ["QB", "BN", "BN", "TAXI", "IR"])
        self.assertEqual(got["total"]["dedicated_slots"], 1)

    def test_every_non_player_slot_is_in_the_named_set(self):
        self.assertEqual(ls.NON_PLAYER_SLOTS, frozenset({"BN", "TAXI", "IR"}))


class ThePositionsComeBackInTheLeaguesOwnOrder(unittest.TestCase):
    """`#437`: the producer ordered this family and the page places it. Sorting alphabetically
    instead put DB and DL above QB on an IDP roster."""

    def test_the_order_is_the_order_roster_positions_lists(self):
        got, _ = ls.roster_census([_row("QB", priced=True, value=1.0)],
                                  ["QB", "RB", "WR", "TE", "DL", "LB", "DB"])
        self.assertEqual([p["position"] for p in got["positions"]],
                         ["QB", "RB", "WR", "TE", "DL", "LB", "DB"])

    def test_a_position_held_with_no_slot_is_a_row_appended_after(self):
        """A K in a league with no K slot is a real holding against a real zero of demand."""
        got, _ = ls.roster_census([_row("QB", priced=True, value=1.0),
                                   _row("K", priced=False, projected=False)],
                                  ["QB", "RB"])
        self.assertEqual([p["position"] for p in got["positions"]], ["QB", "RB", "K"])
        k = got["positions"][-1]
        self.assertEqual((k["dedicated_slots"], k["held"]), (0, 1))


class ATotalSaysWhatItCovers(unittest.TestCase):
    """`#187`. A sum over some of the rows is the partial total `total_row` already records
    for held picks, and a sum over none of them is an absence, never a measured zero."""

    def test_the_value_sums_the_priced_rows_only(self):
        """THE UNPRICED ROW CARRIES A NON-ZERO NUMBER ON PURPOSE, and the first version of
        this test did not -- it gave the unpriced row `value=0.0`, so removing the `priced`
        guard from the sum changed nothing and the mutation SURVIVED. `price_rows` does write
        0.0 there today, which is precisely why a test built from today's data cannot defend
        the guard: what the guard defends is `#346`'s companion-field shape, that the number
        is neutral and the FLAG is the fact. A consumer reading the number without the flag is
        the defect `#196` and `#479` have each found once already."""
        got, _ = ls.roster_census([_row("RB", priced=True, projected=True, value=30.0),
                                   _row("RB", priced=False, projected=True, value=99.0)], SLOTS)
        rb = next(p for p in got["positions"] if p["position"] == "RB")
        self.assertEqual(rb["value"], 30.0, "an unpriced row's number reached the total")
        self.assertEqual(rb["value_covers"], {"priced": 1, "of": 2})

    def test_the_grand_total_sums_priced_rows_only_too(self):
        got, _ = ls.roster_census([_row("QB", priced=True, projected=True, value=10.0),
                                   _row("WR", priced=False, projected=True, value=99.0)], SLOTS)
        self.assertEqual(got["total"]["value"], 10.0)

    def test_a_position_with_no_priced_row_has_no_value_and_says_why(self):
        got, _ = ls.roster_census([_row("TE", priced=False, projected=True)], SLOTS)
        te = next(p for p in got["positions"] if p["position"] == "TE")
        self.assertIsNone(te["value"], "an unpriced position must not total to 0.0")
        self.assertIn("not a total of zero", te["no_value_why"])

    def test_a_roster_with_nothing_priced_has_no_grand_total_and_says_why(self):
        got, _ = ls.roster_census([_row("QB", priced=False, projected=True),
                                   _row("RB", priced=False, projected=False)], SLOTS)
        self.assertIsNone(got["total"]["value"])
        self.assertIn("not a total of zero", got["total"]["no_value_why"])

    def test_a_position_the_league_demands_and_nobody_fills_is_a_row(self):
        got, _ = ls.roster_census([_row("QB", priced=True, value=1.0)], SLOTS)
        rb = next(p for p in got["positions"] if p["position"] == "RB")
        self.assertEqual((rb["dedicated_slots"], rb["held"]), (2, 0))
        self.assertIsNone(rb["value"])


class AnAbsentCensusCarriesItsOwnReason(unittest.TestCase):
    """Two causes, two sentences, and neither is the board's (`#187`, `#468`)."""

    def test_no_roster_says_so(self):
        got, why = ls.roster_census([], SLOTS)
        self.assertIsNone(got)
        self.assertEqual(why, ls.WHY_NO_CENSUS["no_roster"])

    def test_no_roster_positions_says_something_different(self):
        got, why = ls.roster_census([_row("QB", priced=True, value=1.0)], [])
        self.assertIsNone(got)
        self.assertEqual(why, ls.WHY_NO_CENSUS["no_slots"])
        self.assertNotEqual(ls.WHY_NO_CENSUS["no_slots"], ls.WHY_NO_CENSUS["no_roster"])

    def test_neither_reason_is_empty(self):
        for key, reason in ls.WHY_NO_CENSUS.items():
            self.assertGreater(len(reason), 40, f"{key} carries no usable reason")


class ThePagePlacesTheCensusAndNeverDerivesIt(unittest.TestCase):
    """`#338`. The builder may count nothing the producer already counted."""

    @classmethod
    def setUpClass(cls):
        cls.drf = _load("r7_draft_census", R7 / "build_draft.py")
        cls.quiet = json.loads(pathlib.Path(cls.drf.QUIET).read_text())
        cls.page = cls.drf.build(cls.quiet)
        cls.loud = json.loads(pathlib.Path(cls.drf.LOUD).read_text())
        cls.loud_page = cls.drf.build(cls.loud)

    def test_the_committed_no_board_fixture_actually_carries_a_census(self):
        """The gate this suite leans on. `make_draft_fixture` asserts the same thing, and
        before `#490` gave the no-draft arm a roster the answer was no: every seat was empty,
        so the panel rendered nothing and no rendering test could have seen it."""
        self.assertIsNotNone(self.quiet.get("roster_census"))
        self.assertEqual(self.quiet["roster_census"]["total"]["held"], 9)

    def test_the_panel_is_on_the_no_board_page(self):
        self.assertIn(self.drf.CENSUS_MARK, self.page)

    def test_the_panel_is_NOT_on_a_page_that_prices_a_board(self):
        self.assertNotIn(self.drf.CENSUS_MARK, self.loud_page)

    def test_the_refusal_comes_first(self):
        self.assertLess(self.page.index('class="noboard"'),
                        self.page.index(self.drf.CENSUS_MARK))

    def test_every_figure_on_the_panel_is_the_producers(self):
        t = self.quiet["roster_census"]["total"]
        for figure in (t["held"], t["priced"], t["dedicated_slots"]):
            self.assertIn(f">{figure}<", self.page)
        self.assertIn(str(t["value"]), self.page)

    def test_the_coverage_note_names_only_the_states_that_occurred(self):
        block = self.page[self.page.index('class="rccov"'):]
        block = block[:block.index("</p>")]
        self.assertIn("point projection", block)
        self.assertNotIn("before this app recorded", block,
                         "the committed roster has no unknown rows, so that clause must not "
                         "be on the page")

    def test_a_state_at_zero_gets_no_clause(self):
        total = {"value_covers": {"priced": 3, "of": 3}, "projected_only": 0,
                 "nothing": 0, "unknown": 0}
        note = self.drf.census_coverage_note(total)
        self.assertIn("covers all of them", note)
        self.assertNotIn("0 ", note)

    def test_the_unknown_clause_exists_for_the_state_no_fixture_can_make(self):
        total = {"value_covers": {"priced": 1, "of": 2}, "projected_only": 0,
                 "nothing": 0, "unknown": 1}
        self.assertIn("before this app recorded", self.drf.census_coverage_note(total))

    def test_an_absent_census_renders_its_reason_and_not_a_frame(self):
        out = self.drf.roster_census_block(None, ls.WHY_NO_CENSUS["no_roster"])
        self.assertIn("nothing to take a census of", out)
        self.assertNotIn(self.drf.CENSUS_MARK, out,
                         "an absence must not wear the panel's frame; a second box claims a "
                         "finding where there is only a gap")

    def test_an_absent_census_with_no_reason_renders_nothing_at_all(self):
        self.assertEqual(self.drf.roster_census_block(None, ""), "")

    def test_the_flex_note_spells_the_slot_the_way_the_league_does(self):
        note = self.drf.census_flex_note([{"slot": "SUPER_FLEX", "count": 2,
                                           "admits": ["QB", "RB", "TE", "WR"]}])
        self.assertIn("SUPER FLEX", note)
        self.assertNotIn("Super Flex", note)

    def test_the_page_does_not_recount_what_the_producer_counted(self):
        """`#338` as an AST check, because a sum written in the builder is the defect and a
        sum written in the producer is the design. `sum(` anywhere in the census functions
        means the page started deriving."""
        import ast
        src = pathlib.Path(R7 / "build_draft.py").read_text()
        tree = ast.parse(src)
        names = {"roster_census_block", "census_coverage_note", "census_flex_note"}
        for fn in ast.walk(tree):
            if isinstance(fn, ast.FunctionDef) and fn.name in names:
                calls = {n.func.id for n in ast.walk(fn)
                         if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
                self.assertNotIn("sum", calls, f"{fn.name} derives a total the producer owns")
                self.assertNotIn("len", calls, f"{fn.name} counts what the producer counted")


class TheAgreementHelperIsFormattingAndNotDerivation(unittest.TestCase):
    """The first rendering read "1 carry neither". No test could have caught it and one
    glance did, which is `#362` stated once more."""

    @classmethod
    def setUpClass(cls):
        cls.drf = _load("r7_draft_agree", R7 / "build_draft.py")

    def test_one_takes_the_singular(self):
        self.assertEqual(self.drf.agree(1, "carries", "carry"), "1 carries")

    def test_two_takes_the_plural(self):
        self.assertEqual(self.drf.agree(2, "carries", "carry"), "2 carry")

    def test_zero_takes_the_plural(self):
        self.assertEqual(self.drf.agree(0, "carries", "carry"), "0 carry")


class ThePlacementGateCanActuallyFail(unittest.TestCase):
    """`#352`: a verification that cannot fail is not one. Each arm hands the gate a page it
    must reject, because the three things it holds would each look like an improvement."""

    @classmethod
    def setUpClass(cls):
        cls.drf = _load("r7_draft_gate", R7 / "build_draft.py")

    def test_it_passes_the_page_the_builder_actually_makes(self):
        page = self.drf.build(json.loads(pathlib.Path(self.drf.QUIET).read_text()))
        self.drf.assert_the_census_never_stands_in_for_a_board(page)

    def test_it_refuses_a_census_beside_a_board(self):
        page = f'<section class="clock"></section><section {self.drf.CENSUS_MARK}></section>'
        with self.assertRaises(SystemExit):
            self.drf.assert_the_census_never_stands_in_for_a_board(page)

    def test_it_refuses_a_census_above_the_refusal(self):
        page = f'<section {self.drf.CENSUS_MARK}></section><section class="noboard"></section>'
        with self.assertRaises(SystemExit):
            self.drf.assert_the_census_never_stands_in_for_a_board(page)

    def test_it_refuses_a_census_with_neither_board_nor_refusal(self):
        with self.assertRaises(SystemExit):
            self.drf.assert_the_census_never_stands_in_for_a_board(
                f'<section {self.drf.CENSUS_MARK}></section>')

    def test_it_says_nothing_about_a_page_with_no_census(self):
        self.drf.assert_the_census_never_stands_in_for_a_board('<section class="lead"></section>')

    def test_the_board_marks_are_real_classes_on_a_real_board_page(self):
        """The half that could rot in silence: a renamed section leaves the gate above
        searching for a class no page emits, and passing for that reason."""
        page = self.drf.build(json.loads(pathlib.Path(self.drf.LOUD).read_text()))
        self.drf.assert_the_board_marks_are_real(page)

    def test_the_board_mark_check_can_fail(self):
        with self.assertRaises(SystemExit):
            self.drf.assert_the_board_marks_are_real("<html></html>")


if __name__ == "__main__":
    unittest.main()
