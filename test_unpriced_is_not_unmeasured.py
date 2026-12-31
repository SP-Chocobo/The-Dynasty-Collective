"""`#479` — "unpriced" and "unmeasured" stopped being the same word, and three surfaces said so.

`#474b` and `#476` withhold a dynasty `trade_value` wherever the vendor prices below its own
zero, and KEEP the row's point projection. 307 IDP rows and ~150 offensive rows per file now
carry production with no asset price. On the owner's own roster that read as 17 players with
"no price on file" -- Jaquan Brisker at 136 projected points among them, Julian Love at 126,
Xavier Hutchinson at 123 -- which understates his own squad in the figure he reads most.

They are UNMEASURED AS ASSETS and MEASURED AS PRODUCERS, both at once. That is `#438`'s shape:
one label meaning both "rated, fine" and "could not be rated". What this module pins is that
the two facts travel separately from the producer that sets them to the page that places them.

WHAT IS *NOT* CLAIMED HERE. The Roster room's Value column still shows an em dash for these
players, and that is CORRECT -- the column is asset value and they have none. The repair is the
REASON beside the dash, not the number in it. A test asserting a projection appears in that
column would be asserting a defect.
"""
import unittest

import live_source as ls
import lineup_optimizer as lo
import sys
sys.path.insert(0, "ui_explore/round7")
import build_roster as BR


class _Merger:
    """A stand-in that answers `merge_player` from a table, so the three states are REACHED
    rather than hoped for (`#466`): the committed baseline supplies all three today, and a
    fixture that depends on it going on doing so is the shape that keeps going vacuous here."""

    def __init__(self, table):
        self.table = table

    def merge_player(self, name, position=None, team=None):
        return dict(self.table.get(name, {"matched": False}))


TABLE = {
    # both measured
    "Both": {"trade_value": 44.2, "projection": 363.0},
    # asset withheld, production real -- the population #474b/#476 created
    "ProducerOnly": {"trade_value": None, "projection": 136.0},
    # a GENUINE zero projection: projected, and the owner ruled it is worth an eye
    "ZeroProjection": {"trade_value": None, "projection": 0.0},
    # nothing at all
    "Neither": {"trade_value": None, "projection": None},
    # a contested identity -- neither number may be borrowed (`#196`)
    "Contested": {"trade_value": 90.0, "projection": 200.0,
                  "match_canonical_key": ("contested", "key")},
}
ROWS = [{"name": n, "position": "DB", "team": "CHI"} for n in TABLE]


class PriceRowsCarriesBothMeasurementsTests(unittest.TestCase):
    def setUp(self):
        self.out = {r["name"]: r for r in
                    ls.price_rows(ROWS, _Merger(TABLE), contested={("contested", "key")})}

    def test_a_row_with_both_carries_both(self):
        r = self.out["Both"]
        self.assertTrue(r["priced"]); self.assertTrue(r["projected"])
        self.assertAlmostEqual(r["value"], 44.2)
        self.assertAlmostEqual(r["projection"], 363.0)

    def test_the_population_this_item_exists_for(self):
        """Asset absent, production present -- and the two flags must disagree, which is the
        whole point. If they ever agree for this row the distinction has collapsed again."""
        r = self.out["ProducerOnly"]
        self.assertFalse(r["priced"], "a withheld dynasty price read as priced")
        self.assertTrue(r["projected"], "a real 136-point projection read as unmeasured")
        self.assertAlmostEqual(r["projection"], 136.0)
        self.assertNotEqual(r["priced"], r["projected"])

    def test_a_genuine_zero_projection_is_still_projected(self):
        """`#465d`, one layer over. `is not None`, never truthiness -- and this is the owner's
        own 2026-12-27 ruling: "if a projection says 0 even if they arent ruled fully out yet,
        worth an eye". Truthiness would file him under "nothing on file" and hide him."""
        r = self.out["ZeroProjection"]
        self.assertTrue(r["projected"], "a measured zero projection read as no projection")
        self.assertEqual(r["projection"], 0.0)

    def test_a_row_with_neither_carries_neither(self):
        r = self.out["Neither"]
        self.assertFalse(r["priced"]); self.assertFalse(r["projected"])

    def test_a_contested_identity_loses_BOTH_numbers(self):
        """`#196` refuses the PRICE of a contested resolution, never the player. `#479` added a
        second number to refuse, and handing that one over while withholding the other is the
        same borrowed record wearing the other hat."""
        r = self.out["Contested"]
        self.assertFalse(r["priced"], "a contested row kept its asset price")
        self.assertFalse(r["projected"], "a contested row kept its projection")
        self.assertEqual(r["value"], 0.0)
        self.assertEqual(r["projection"], 0.0)


class TheReasonFollowsTheFlagNotTheNumberTests(unittest.TestCase):
    def test_a_projected_row_gets_the_producer_reason(self):
        why = BR.value_absence_reason({"projected": True, "projection": 136.0})
        self.assertEqual(why, BR.UNPRICED_BUT_PROJECTED_REASON)
        self.assertIn("measured as a producer", why)

    def test_a_bare_row_gets_the_plain_reason(self):
        why = BR.value_absence_reason({"projected": False, "projection": 0.0})
        self.assertEqual(why, BR.UNPRICED_REASON)

    def test_a_zero_projection_still_gets_the_producer_reason(self):
        """The falsy-zero trap at the RENDER boundary. Reading `projection` instead of
        `projected` would send this row to the wrong footnote, and the footnote is the only
        place the difference is visible to a reader."""
        self.assertEqual(BR.value_absence_reason({"projected": True, "projection": 0.0}),
                         BR.UNPRICED_BUT_PROJECTED_REASON)

    def test_the_two_reasons_are_not_the_same_sentence(self):
        """`#126`: two markers that render identical text are one marker with a bug."""
        self.assertNotEqual(BR.UNPRICED_REASON, BR.UNPRICED_BUT_PROJECTED_REASON)

    def test_both_reasons_come_from_the_module_that_sets_the_flags(self):
        """`#453`'s rule: a sentence explaining a field lives with the code that sets it. Two
        pages asked this question and the answer had two byte-identical homes once already."""
        self.assertIs(BR.UNPRICED_REASON, ls.WHY_UNPRICED)
        self.assertIs(BR.UNPRICED_BUT_PROJECTED_REASON, ls.WHY_UNPRICED_BUT_PROJECTED)


class TheProducerSplitsTheTwoPopulationsTests(unittest.TestCase):
    """`#338`: the page places the split, it does not compute it."""

    def _options(self):
        # `eligible` is the SCHEMA the optimizer reads, not a nicety: the engine-measurement
        # rule is that a hand-built input must be built in production's shape, and a missing
        # key here is a KeyError rather than a quiet wrong answer, which is the kind one wants.
        players = [
            {"id": "p1", "position": "DB", "eligible": {"DB"}, "value": 20.0, "priced": True,
             "projection": 300.0, "projected": True},
            {"id": "p2", "position": "DB", "eligible": {"DB"}, "value": 0.0, "priced": False,
             "projection": 136.0, "projected": True},
            {"id": "p3", "position": "DB", "eligible": {"DB"}, "value": 0.0, "priced": False,
             "projection": 0.0, "projected": False},
        ]
        return lo.slot_alternatives(players, ["DB", "BN"])

    def test_the_detail_names_every_unmeasured_row(self):
        opts = self._options()
        ids = {d["player_id"] for d in opts["bench_unmeasured_detail"]}
        self.assertEqual(ids, set(opts["bench_unmeasured"]),
                         "the detail and the id list describe different sets")

    def test_the_detail_separates_a_producer_from_a_blank(self):
        detail = {d["player_id"]: d for d in self._options()["bench_unmeasured_detail"]}
        self.assertTrue(detail["p2"]["projected"])
        self.assertAlmostEqual(detail["p2"]["projection"], 136.0)
        self.assertFalse(detail["p3"]["projected"])

    def test_an_absent_flag_is_not_a_known_false(self):
        """`#187` AT THE PAGE BOUNDARY, and the full suite is what caught it. A producer that
        predates `#479` reports no `projected` key at all, and the first version of the page's
        split read absent-as-False and re-described a whole committed fixture's bench as having
        "nothing on file at all". It knows no such thing.

        Pinned on the producer side as the three-way the page needs: `is True`, `is False`, and
        neither. The page keeps the pre-`#479` sentence for the third, which says only what such
        a row supports -- no price -- and makes no claim about production."""
        detail = {d["player_id"]: d for d in self._options()["bench_unmeasured_detail"]}
        for pid, expected in (("p2", True), ("p3", False)):
            with self.subTest(player=pid):
                self.assertIs(detail[pid]["projected"], expected,
                              "the flag must be a real bool, so a page can tell it from absent")

    def test_it_is_not_vacuous(self):
        """Both arms must be populated or the split is untested in one direction."""
        detail = self._options()["bench_unmeasured_detail"]
        self.assertTrue([d for d in detail if d["projected"]], "no projected arm")
        self.assertTrue([d for d in detail if not d["projected"]], "no blank arm")


if __name__ == "__main__":
    unittest.main()
