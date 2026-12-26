"""`#452`. The Draft Room cost 8-10 seconds a load, and half of it was pure overhead.

MEASURED by booting `server.py` and timing the real route against a 16-team IDP league built
from real capture ids:

    Draft Room, warm      9.3 / 10.6 / 9.3 / 10.1s      cold 20-26s
    every other room      0.02-0.03s
    `CLAUDE.md` claimed   "~2s warm"

This is the one room used under a live pick clock, so it is the single thing that made the app
unusable for its most time-critical job. It is NOT the container: the fast tier had just run at
63.4ms a test, its lowest figure ever recorded.

WHERE THE TIME WENT, profiled on the production call rather than a reconstruction:

    _build_opponent_boards   24.4s of 27.5s   -- 17 full boards, one per intervening roster
      score_row via apply    55% of a board   -- a pd.Series built per input AND output row
      _players_db_fingerprint 103ms a call    -- 35 calls, one unchanging dict

The 17 boards are not waste: survival over 15 intervening picks genuinely needs 15 boards, and
`_build_opponent_boards` already scopes to the intervening rosters rather than the league. What
was waste was the per-board cost.

    before          0.626s a board      8.79s a request
    after score_row 0.395s              4.68s
    after the memo  0.217s              4.14s
                    2.9x                2.1x

AND THE BOARDS ARE BYTE-IDENTICAL. A baseline of three boards was captured at `099f589` and
compared field by field after each change -- every row, every column, NaN included. Neither
change is a valuation change and neither is allowed to become one.
"""
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402

import draft_room as dr  # noqa: E402


class ResetsTheMemo(unittest.TestCase):
    """`_FINGERPRINT_MEMO` is module state. A test that leaves it set is a test that changes
    what the NEXT one measures, which is the `#240` shape with a cache instead of a pycache."""

    def setUp(self):
        self._memo = dr._FINGERPRINT_MEMO
        self.addCleanup(setattr, dr, "_FINGERPRINT_MEMO", self._memo)
        dr._FINGERPRINT_MEMO = (None, None, None)


def db(n=4, **over):
    out = {str(i): {"player_id": str(i), "position": "RB", "team": "DET",
                    "fantasy_positions": ["RB"], "status": "Active",
                    "years_exp": 3, "injury_status": None} for i in range(n)}
    for k, v in over.items():
        out[k].update(v)
    return out


# ---------------------------------------------------------------------------------------------
# the fingerprint memo


class TheFingerprintIsComputedOncePerDatabase(ResetsTheMemo):

    def test_the_same_object_twice_is_the_same_answer(self):
        one = db()
        self.assertEqual(dr._players_db_fingerprint(one), dr._players_db_fingerprint(one))

    def test_and_it_really_is_CACHED_not_recomputed(self):
        """The guard that makes this a performance test rather than a tautology: a second call
        on the same object must not touch the hash at all."""
        one = db()
        first = dr._players_db_fingerprint(one)
        calls = []
        real = dr.content_hash.fingerprint
        dr.content_hash.fingerprint = lambda *a, **k: (calls.append(1), real(*a, **k))[1]
        try:
            again = dr._players_db_fingerprint(one)
        finally:
            dr.content_hash.fingerprint = real
        self.assertEqual(again, first)
        self.assertEqual(calls, [], "the second call recomputed the hash")

    def test_a_DIFFERENT_object_gets_its_own_answer(self):
        """The memo holds ONE entry. A cache that answered for the wrong database would serve
        a stale replacement anchor with the staleness stamp beside it saying current, which is
        the whole of what this fingerprint exists to prevent."""
        a, b = db(), db(4, **{"0": {"position": "WR"}})
        self.assertNotEqual(dr._players_db_fingerprint(a), dr._players_db_fingerprint(b))
        # ...and going back gets the first answer again, not the cached second
        self.assertEqual(dr._players_db_fingerprint(a), dr._players_db_fingerprint(db()))

    def test_adding_a_player_to_the_SAME_object_invalidates_it(self):
        """`len()` is checked beside identity, so the memo cannot answer for a database that
        has grown or shrunk under it."""
        one = db()
        before = dr._players_db_fingerprint(one)
        one["99"] = {"player_id": "99", "position": "QB"}
        self.assertNotEqual(dr._players_db_fingerprint(one), before)

    def test_it_holds_a_STRONG_reference_so_identity_cannot_be_reused(self):
        """Keying by `id()` is unsafe: a freed object's id is handed to the next one. Holding
        the dict means it cannot be freed while the memo lives, so `is` identifies exactly the
        object that was hashed."""
        one = db()
        dr._players_db_fingerprint(one)
        held, size, _fp = dr._FINGERPRINT_MEMO
        self.assertIs(held, one)
        self.assertEqual(size, len(one))

    def test_the_guard_COMPARES_BY_IDENTITY_and_never_by_value(self):
        """FOUND BY MUTATION, and it is the arm that survived the first harness. Swapping
        `held is players_db` for `held == players_db` leaves every assertion above green,
        because a deep-equal database genuinely HAS the same fingerprint -- the answer stays
        correct. What it destroys is the only reason the memo exists: `==` walks all 6,595
        rows on every call, which is the work the hash was costing. A cache whose guard costs
        what it saves is not a cache, and no correctness assertion can see that.

        So this measures the guard instead of the answer: a dict that counts its own
        comparisons must be compared ZERO times on a cache hit."""
        class CountsEquality(dict):
            compares = 0

            def __eq__(self, other):
                type(self).compares += 1
                return dict.__eq__(self, other)

            __hash__ = None

        one = CountsEquality(db())
        dr._players_db_fingerprint(one)
        CountsEquality.compares = 0
        dr._players_db_fingerprint(one)          # the cache hit
        self.assertEqual(CountsEquality.compares, 0,
                         "the memo's guard compared the database BY VALUE; `is` is what makes "
                         "a hit free, and == costs the whole scan the hash was costing")

    def test_the_hazard_it_CANNOT_catch_is_stated_and_real(self):
        """An in-place edit of a row on the SAME object keeps the length and the identity, so
        the memo answers with the old hash. That is recorded in the docstring rather than
        discovered later, and the test below is what keeps it harmless."""
        one = db()
        before = dr._players_db_fingerprint(one)
        one["0"]["position"] = "WR"
        self.assertEqual(dr._players_db_fingerprint(one), before)   # stale, by construction
        dr._FINGERPRINT_MEMO = (None, None, None)
        self.assertNotEqual(dr._players_db_fingerprint(one), before)  # the truth, uncached

    def test_the_docstring_states_that_hazard(self):
        doc = dr._players_db_fingerprint.__doc__
        self.assertIn("WHAT IT CANNOT CATCH", doc)
        self.assertIn("edited in", doc)
        self.assertIn("test_the_board_does_not_mutate_the_player_database", doc)


class TheBoardDoesNotMutateThePlayerDatabase(unittest.TestCase):
    """THE MEMO'S WHOLE SAFETY ARGUMENT, pinned. An identity-keyed cache is correct exactly
    while nothing edits a row of the object it holds. Measured before the memo was added -- a
    full Draft Room request left `players_db` fingerprint-identical and deep-equal -- and this
    is what says so the day something starts writing."""

    ENGINE = ("draft_room.py", "pick_synthesis.py", "draft_strategy.py", "live_source.py")

    def test_the_board_does_not_mutate_the_player_database(self):
        import re
        writes = {}
        for name in self.ENGINE:
            src = (ROOT / name).read_text()
            hits = [l.strip()[:90] for l in src.splitlines()
                    if re.search(r"players_db\[[^\]]+\]\s*=(?!=)"
                                 r"|players_db\.(update|pop|clear|setdefault)\(", l)]
            if hits:
                writes[name] = hits
        self.assertEqual(writes, {},
                         "something now writes to a players_db row; `_players_db_fingerprint`'s "
                         "memo is keyed on object identity and cannot see an in-place edit")

    def test_the_guard_can_FIND_a_write_when_there_is_one(self):
        """`#352`: a scan that matches nothing proves nothing. This feeds it a line that IS a
        write, so a pattern that stopped matching would fail here rather than read as clean."""
        import re
        pattern = (r"players_db\[[^\]]+\]\s*=(?!=)"
                   r"|players_db\.(update|pop|clear|setdefault)\(")
        for planted in ('    players_db[pid] = {"position": "RB"}',
                        "    players_db.update(other)",
                        "        players_db.pop(pid, None)"):
            self.assertTrue(re.search(pattern, planted), planted)
        for innocent in ("    info = players_db.get(pid) or {}",
                         "    for pid in sorted(players_db):",
                         "    if players_db[pid] == other:"):
            self.assertFalse(re.search(pattern, innocent), innocent)


# ---------------------------------------------------------------------------------------------
# score_row


class ScoreRowTakesAndReturnsPlainMappings(unittest.TestCase):

    def source(self):
        src = (ROOT / "draft_room.py").read_text()
        i = src.index("    def score_row(row")
        return src[i:src.index("    scored = pool.join(", i)]

    def test_it_is_typed_for_a_dict_at_both_ends(self):
        self.assertIn("def score_row(row: dict) -> dict:", self.source())

    def test_it_no_longer_builds_a_Series_to_return(self):
        """One Series per input row and one per output row -- 3,782 a board, 64,000 across the
        Draft Room's 17 -- was the profile's single largest line."""
        body = self.source()
        self.assertNotIn("return pd.Series({", body)
        self.assertIn("        return {", body)

    def balanced_join(self):
        """THE BALANCED BRANCH'S join, not the upside one. `src.index` finds the upside call
        first -- it is 300 lines earlier -- so anchoring on `score_row` is what makes this
        test about the line it claims to be about. My first draft did not, and read the wrong
        branch's source while asserting about this one."""
        src = (ROOT / "draft_room.py").read_text()
        after = src.index("    def score_row(row")
        return src[src.index("    scored = pool.join(", after):][:300]

    def test_the_pool_is_fed_as_RECORDS_not_through_apply(self):
        call = self.balanced_join()
        self.assertIn('pool.to_dict("records")', call)
        self.assertNotIn("pool.apply(score_row", call)

    def test_THE_INDEX_IS_CARRIED_or_scores_land_on_the_wrong_players(self):
        """`_drop_contested_identities` leaves the pool with a non-range index. Building the
        scored frame on a fresh RangeIndex and joining would align row 0's score to whichever
        player happens to sit at label 0 -- silently, with every number still plausible."""
        self.assertIn("index=pool.index", self.balanced_join())

    def test_and_that_hazard_is_what_a_join_on_a_gapped_index_really_does(self):
        """`#352`: the assertion above is a text guard, so here is the behaviour it stands for,
        on a pool shaped the way `_drop_contested_identities` leaves one."""
        pool = pd.DataFrame({"player_id": ["a", "b", "c"]}, index=[0, 7, 9])
        rows = [{"final_score": 10.0}, {"final_score": 20.0}, {"final_score": 30.0}]
        right = pool.join(pd.DataFrame(rows, index=pool.index))
        self.assertEqual(list(right["final_score"]), [10.0, 20.0, 30.0])
        wrong = pool.join(pd.DataFrame(rows))          # a fresh RangeIndex
        self.assertNotEqual(list(wrong["final_score"]), [10.0, 20.0, 30.0])
        self.assertTrue(pd.isna(wrong["final_score"].iloc[1]))

    def test_the_upside_branch_already_used_the_dict_shape(self):
        """The two branches disagreed and the slower one was on the path the Draft Room takes.
        This is the house pattern, not a new one."""
        src = (ROOT / "draft_room.py").read_text()
        self.assertIn("pd.DataFrame(list(pool.apply(upside_score, axis=1)))", src)


class TheMeasurementIsRecordedWithItsNumbers(unittest.TestCase):
    """`#346`/`#414`: a figure whose basis is unstated is prose outrunning the function behind
    it, and this file has watched the fingerprint's own documented cost go stale by 3.4x."""

    def test_the_fingerprint_records_what_it_cost_and_what_that_replaced(self):
        doc = dr._players_db_fingerprint.__doc__
        self.assertIn("103ms a call", doc)
        self.assertIn("3.4x the 30.5ms", doc)

    def test_score_row_records_why_the_Series_went(self):
        doc = (ROOT / "draft_room.py").read_text()
        i = doc.index("    def score_row(row")
        body = doc[i:i + 1400]
        self.assertIn("55% OF A BOARD BUILD", body)
        self.assertIn("3,782 Series", body)


if __name__ == "__main__":
    unittest.main()
