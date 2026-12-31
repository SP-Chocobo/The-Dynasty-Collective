"""A format-matched file's ABSENCE is a verdict, and may not be overwritten from elsewhere.

`#477`'s open question was whether a format-matched file's absence is authoritative, or whether
a less-matched file's number is better than nothing. On this baseline it is not a judgment
call, because the premise is computable and this module computes it:

  * all seven offensive ranking files rank the IDENTICAL 394 (name, position) pairs, and
  * every row in every one of them carries a rank.

So a blank `trade_value` is never "this file does not list him". It is the vendor ranking the
player IN THIS FORMAT and pricing him at or below the zero floor, which the rankings provenance
record states in its own words: "The vendor prices part of its own list BELOW ZERO -- 143 to 160
of 394 rows per offensive file ... Those prices are withheld rather than carried". Backfilling
that from a file which LOST on format match replaces a measurement with an answer to a different
question -- `#187` one layer up from the page, where the absence being overwritten is a row's
rather than a cell's.

MEASURED before the repair, with `set_league_format` called for each (the figure `#477`
published, 58, was one format of four):

    1QB PPR           59 rows priced from a file that is not the labelled one
    1QB TE-premium    58
    SF PPR            46
    SF TE-premium     45

and every one of them is internally contradictory -- Matthew Stafford carried `rank` 263 from
the 1QB TE-premium file that WON the format match beside `trade_value` 16.0 from the superflex
file that lost it, i.e. "the 263rd dynasty asset in your format, priced like the 91st".

WHAT THIS DOES NOT DO, and the scoping is the whole of the repair. `projection` and `proj_3yr`
are NOT format-dependent: Stafford reads 262/688 in all seven files. Withholding those too
would re-break `#476`, which exists because `#465c` dropped 147 projected offensive players.
Only `rank` and `trade_value` are governed, which are the two the provenance record itself
names as format-dependent.
"""
import csv
import glob
import json
import os
import unittest

import pandas as pd

import data_merger as dm

#: The nine vendor ranking exports. The two `sleeper_*_projections.csv` files share the
#: directory and are a DIFFERENT measurement basis with their own provenance record, so the
#: premise below is not asserted of them -- and `dynasty_kicker_rankings.csv` /
#: `redraft_dst_rankings.csv` are single-position files that rank nobody these seven do.
OFFENSIVE = sorted(f for f in glob.glob("data/baseline/rankings/*.csv")
                   if not any(t in os.path.basename(f)
                              for t in ("idp", "kicker", "dst", "sleeper")))

FORMATS = {
    "1QB PPR":        {"superflex": False, "te_premium": False, "ppr": 1.0},
    "1QB TE-premium": {"superflex": False, "te_premium": True,  "ppr": 1.0},
    "SF PPR":         {"superflex": True,  "te_premium": False, "ppr": 1.0},
    "SF TE-premium":  {"superflex": True,  "te_premium": True,  "ppr": 1.0},
}


def _absent(value) -> bool:
    """The absence, however the frame spells it. `pd.DataFrame(rows)` turns a `None` into a
    `NaN` in a column that holds any float at all and leaves it a `None` in one that holds
    nothing else, so a test that asks `assertIsNone` is asking about the fixture's dtype
    rather than about the value. Every consumer in `draft_room` asks `.isna()`; so does this.
    """
    return value is None or pd.isna(value)


def _frames(loser_score, winner_score=6.0, loser_values=None):
    """Two production-shaped rankings frames for one player, differing ONLY in format match.

    Built deliberately rather than by blinding a real file (`#466`): the arms this module needs
    -- a tie, and a candidate that is BETTER matched than the winner -- do not occur in the
    committed baseline, so a fixture derived from it could not reach them. The winner is newer
    so recency, not format, decides the row; the format score then decides each FIELD.
    """
    values = {"projection": 262.0, "proj_3yr": 688.0, "trade_value": None, "rank": 263.0}
    winner = pd.DataFrame([{"name": "A One", "position": "QB", "team": "LAR",
                            "source_date": "2026-12-28", "source_file": "matched.csv",
                            "_format_match_score": winner_score, **values}])
    loser = pd.DataFrame([{"name": "A One", "position": "QB", "team": "LAR",
                           "source_date": "2026-08-01", "source_file": "other_format.csv",
                           "_format_match_score": loser_score,
                           **{**values, "trade_value": 16.0, "rank": 91.0},
                           **(loser_values or {})}])
    for frame in (winner, loser):
        frame["norm_name"] = frame["name"].map(dm.normalize_name)
        frame["measurement_basis"] = "draftsharks_vendor"
    return [winner, loser]


class AFormatMatchedAbsenceIsAVerdictTests(unittest.TestCase):
    """The mechanism, on frames built for it."""

    def test_a_less_matched_file_may_not_supply_a_withheld_price(self):
        merged = dm._reconcile_rows(_frames(loser_score=0.0))
        self.assertTrue(_absent(merged.iloc[0]["trade_value"]),
                        "the file that fits this league withholds the price; a file that "
                        "lost the format match may not answer for it")

    def test_rank_is_governed_too_so_the_row_cannot_contradict_itself(self):
        merged = dm._reconcile_rows(_frames(loser_score=0.0))
        self.assertEqual(merged.iloc[0]["rank"], 263.0,
                         "the rank must stay the matched file's, not the donor's 91")

    def test_a_projection_is_not_format_dependent_and_still_backfills(self):
        # The winner lacking a projection is the `#476` case: withholding it here would drop a
        # player the engine can price on points, which is the defect `#476` repaired.
        frames = _frames(loser_score=0.0)
        frames[0].loc[0, "projection"] = None
        merged = dm._reconcile_rows(frames)
        self.assertEqual(merged.iloc[0]["projection"], 262.0,
                         "projection reads the same in every format file and must backfill")

    def test_an_equally_matched_file_may_still_supply_a_value(self):
        # Nothing authoritative is being overridden when the two files fit the league equally.
        merged = dm._reconcile_rows(_frames(loser_score=6.0))
        self.assertEqual(merged.iloc[0]["trade_value"], 16.0)

    def test_a_better_matched_candidate_may_supply_it(self):
        # The winner won on recency or tier, which the precedence docstring puts ABOVE format
        # match deliberately. A better-matched file is then the best format answer available.
        merged = dm._reconcile_rows(_frames(loser_score=9.0, winner_score=3.0))
        self.assertEqual(merged.iloc[0]["trade_value"], 16.0)

    def test_a_frame_carrying_no_format_claim_at_all_is_unaffected(self):
        # `test_reconciliation_boundary`'s frames have no `_format_match_score` column. Absent
        # is not a measured 0.0 anywhere else in this engine, but here both mean "no format
        # claim", so neither row can out-match the other and the backfill proceeds.
        frames = _frames(loser_score=0.0)
        for frame in frames:
            del frame["_format_match_score"]
        merged = dm._reconcile_rows(frames)
        self.assertEqual(merged.iloc[0]["trade_value"], 16.0)


class TheRefusalIsRecordedTests(unittest.TestCase):
    """A merge that silently drops a value has not succeeded -- and one that silently DECLINES
    a value has not either. The refusal is the same class of event as the conflicts the ledger
    already carries, so it goes in the same ledger with its own reason."""

    def setUp(self):
        self.conflicts = []
        dm._reconcile_rows(_frames(loser_score=0.0), conflicts=self.conflicts)
        self.refusals = [c for c in self.conflicts
                         if c.get("reason") == "format_dependent_absence"]

    def test_the_refusal_is_recorded(self):
        self.assertTrue(self.refusals, "a declined backfill must reach the ledger")

    def test_it_names_the_field_the_player_and_both_files(self):
        for refusal in self.refusals:
            for key in ("player", "field", "chosen_source", "chosen_value",
                        "discarded_source", "discarded_value", "reason", "note"):
                self.assertIn(key, refusal)
            self.assertEqual(refusal["chosen_source"], "matched.csv")
            self.assertEqual(refusal["discarded_source"], "other_format.csv")
            self.assertIsNone(refusal["chosen_value"],
                              "the value this row ends up with IS the absence")

    def test_the_note_says_why_rather_than_naming_the_rule(self):
        note = self.refusals[0]["note"].lower()
        self.assertIn("verdict", note)
        self.assertIn("different question", note)

    def test_only_the_withheld_field_is_refused(self):
        """And `rank` is NOT among them, which is the fixture telling the truth.

        The matched file HAS a rank, so ordinary precedence keeps it on the first candidate
        and the guard never runs for that column -- the loser's 91 is recorded as an ordinary
        `format_match` disagreement instead. The guard governs ABSENCES, and the only absence
        here is the price. `rank` is still in `FORMAT_DEPENDENT_FIELDS`, which the arm below
        is what proves; this test is here because the first version of it asserted both fields
        were refused, which the repair does not do and should not.
        """
        self.assertEqual({r["field"] for r in self.refusals}, {"trade_value"})
        ordinary = [c for c in self.conflicts
                    if c.get("field") == "rank" and c.get("reason") == "format_match"]
        self.assertTrue(ordinary, "the donor's rank is a disagreement, not a refusal")

    def test_rank_is_refused_too_when_the_matched_file_withholds_it(self):
        # Does not occur in the committed baseline -- every row of every offensive file carries
        # a rank -- so it is built deliberately (`#466`). It is what makes `rank`'s membership
        # in FORMAT_DEPENDENT_FIELDS a defended claim rather than a decorative one.
        conflicts = []
        frames = _frames(loser_score=0.0)
        frames[0].loc[0, "rank"] = None
        merged = dm._reconcile_rows(frames, conflicts=conflicts)
        self.assertTrue(_absent(merged.iloc[0]["rank"]),
                        "a rank from a file that lost the format match is a rank in a "
                        "different league's ordering")
        self.assertIn("rank", {c["field"] for c in conflicts
                               if c.get("reason") == "format_dependent_absence"})


class ThePremiseIsComputableTests(unittest.TestCase):
    """What makes an absence a verdict rather than ignorance. If a future export breaks either
    of these, the reasoning above stops holding and this is where a session finds that out --
    the rule would then need a third case for 'this file does not list him at all'."""

    def test_there_is_something_to_check(self):
        self.assertEqual(len(OFFENSIVE), 7, f"found {len(OFFENSIVE)}: {OFFENSIVE}")

    def test_every_offensive_file_ranks_the_identical_player_set(self):
        sets = {}
        for path in OFFENSIVE:
            with open(path, encoding="utf-8") as handle:
                sets[os.path.basename(path)] = {
                    (row["name"].strip(), row["position"].strip())
                    for row in csv.DictReader(handle)}
        union = set().union(*sets.values())
        for name, players in sets.items():
            self.assertEqual(players, union,
                             f"{name} differs from the union by "
                             f"{len(union ^ players)} players; a player in one file and not "
                             f"another makes that file's silence ignorance, not a verdict")

    def test_every_row_in_every_offensive_file_carries_a_rank(self):
        for path in OFFENSIVE:
            with open(path, encoding="utf-8") as handle:
                unranked = [row["name"] for row in csv.DictReader(handle)
                            if not (row.get("rank") or "").strip()]
            self.assertEqual(unranked, [], f"{os.path.basename(path)} ranks nobody for "
                                           f"{len(unranked)} rows, so their blank price is "
                                           f"not a priced verdict")

    def test_some_prices_really_are_withheld_so_the_rule_has_work(self):
        for path in OFFENSIVE:
            with open(path, encoding="utf-8") as handle:
                withheld = sum(1 for row in csv.DictReader(handle)
                               if not (row.get("trade_value") or "").strip())
            self.assertGreater(withheld, 100, os.path.basename(path))

    def test_the_provenance_record_states_the_withholding_and_its_reason(self):
        with open("data/baseline/baseline_provenance.json", encoding="utf-8") as handle:
            note = " ".join(json.load(handle)["data/baseline/rankings/"]["_note"]).lower()
        self.assertIn("below zero", note)
        self.assertIn("format-dependent", note,
                      "the contract this repair restores is the record's own sentence")


class TheOwnersFormatsTests(unittest.TestCase):
    """The population, on the real merger. This is the arm that fails loudly before the
    repair: 59 / 58 / 46 / 45 rows across the four formats carried a price their own labelled
    file does not contain."""

    @classmethod
    def setUpClass(cls):
        cls.per_file = {}
        for path in OFFENSIVE:
            with open(path, encoding="utf-8") as handle:
                for row in csv.DictReader(handle):
                    key = (dm.normalize_name(row["name"]), row["position"].strip().upper())
                    cls.per_file.setdefault(key, {})[os.path.basename(path)] = (
                        (row.get("trade_value") or "").strip())

    def _rows_priced_from_elsewhere(self, hint):
        merger = dm.DataMerger()
        merger.set_league_format(hint)
        frame = merger.projections
        self.assertIsNotNone(frame)
        offense = frame[frame["position"].astype(str).str.upper().isin({"QB", "RB", "WR", "TE"})]
        self.assertFalse(offense.empty)
        out = []
        for _, row in offense.iterrows():
            source = str(row.get("source_file") or "")
            key = (str(row.get("norm_name")), str(row.get("position")).strip().upper())
            says = self.per_file.get(key, {}).get(source)
            value = row.get("trade_value")
            if says == "" and value is not None and value == value:
                out.append((str(row.get("name")), value, row.get("rank")))
        return out

    def test_no_row_is_priced_from_a_file_that_is_not_its_own(self):
        for label, hint in FORMATS.items():
            with self.subTest(league_format=label):
                strays = self._rows_priced_from_elsewhere(hint)
                self.assertEqual(
                    strays[:6], [],
                    f"{len(strays)} rows in a {label} league carry a price their labelled "
                    f"file withholds")

    def test_every_affected_row_carries_a_projection_so_no_BOARD_price_moves(self):
        """WHERE THE WRONG NUMBER ACTUALLY REACHED, pinned, because the first answer was wrong.

        `#477` said the overstatement flows "through `_pct`'s `clip(0, 100)` into the
        composite". It does not: `_pct` and `_EXTERNAL_PERCENTILE_RULES` govern the EXTERNAL
        sources (DynastyProcess, FantasyPros, KTC, bot_research), not the vendor baseline's
        `trade_value`. That column reaches valuation at exactly one place --
        `draft_room`'s `no_points & trade_value.notna() -> position_relative_trade_value_vor`
        -- and `no_points` is `~pool["_points"].notna()` where `_points` is
        `pool["projection"].astype(float)`. A projection of 0.0 is NOT NaN.

        So every row with ANY projection, zero included, is priced on points and the trade
        value never prices it. This test pins that premise rather than building a board for
        it: if a future export ever withholds a projection on one of these rows, the repair
        starts moving board prices and this fails, which is the warning a board-timing test
        could not give cheaply.
        """
        merger = dm.DataMerger()
        merger.set_league_format(FORMATS["1QB TE-premium"])
        frame = merger.projections
        offense = frame[frame["position"].astype(str).str.upper().isin({"QB", "RB", "WR", "TE"})]
        missing = offense[offense["projection"].isna()]
        self.assertEqual(
            list(missing["name"])[:6], [],
            f"{len(missing)} offensive rows carry no projection at all; for those the "
            f"trade value IS the price basis and withholding it moves a board")

    def test_the_player_stays_in_the_frame_with_his_projection(self):
        # The repair withholds a PRICE. It must not cost a row, which is `#476`'s whole point.
        merger = dm.DataMerger()
        merger.set_league_format(FORMATS["1QB TE-premium"])
        row = merger.projections[
            merger.projections["norm_name"] == dm.normalize_name("Matthew Stafford")]
        self.assertEqual(len(row), 1)
        self.assertTrue(_absent(row.iloc[0]["trade_value"]))
        self.assertEqual(float(row.iloc[0]["projection"]), 262.0)


if __name__ == "__main__":
    unittest.main()
