"""`#472` -- the three defects that each produced a CLEAN-LOOKING file, pinned.

None of these announced itself. Each one yielded a well-formed CSV with plausible numbers in
every cell, which is the failure mode `engine-measurement` opens with and the reason this
module validates every row instead of trusting the OCR.

No test here renders a PDF or shells out to tesseract: the parsing logic is exercised against
word boxes built by hand, so the suite does not depend on `pdftoppm`, on `tesseract`, or on
the owner's uploads still existing.
"""
import unittest

import keeptradecut_ocr as ocr


def word(x, y, text, conf=96.0, page=1):
    return {"page": page, "x": x, "y": y, "w": 40, "conf": conf, "text": text}


def row_words(y, rank, name, pos, tier, trend, value, page=1):
    """One visual row at the x-positions measured off a real 300dpi render."""
    out = [word(300, y, str(rank), page=page)]
    for i, part in enumerate(str(name).split()):
        out.append(word(443 + i * 90, y, part, page=page))
    out += [word(1306 if len(str(pos)) <= 4 else 1298, y, str(pos), page=page),
            word(1585, y, "Tier", page=page), word(1635, y, str(tier), page=page),
            word(1862, y, str(trend), page=page), word(2260, y, str(value), page=page)]
    return out


class AThreeDigitPositionRankStaysInItsColumn(unittest.TestCase):
    """The defect that made a 186-row file look like a 98-row one."""

    def test_WR100_lands_in_the_position_column_not_the_name(self):
        # "WR98" renders at x=1306; the wider "WR100" starts at 1298. A boundary at 1300 puts
        # the second one in the NAME column and leaves `pos` empty, so the row is rejected.
        lo, hi = ocr.COLUMNS["pos"]
        self.assertLessEqual(
            lo, 1298,
            "the POS column starts after x=1298, so every three-digit position rank "
            "(WR100+, RB100+) reads as a blank position and its row is dropped")
        name_lo, name_hi = ocr.COLUMNS["name"]
        self.assertLessEqual(name_hi, lo, "the name and position columns overlap")

    def test_a_run_past_rank_99_is_kept_whole(self):
        words = []
        for i, rank in enumerate(range(96, 106)):
            words += row_words(1100 + i * 95, rank, f"Player {rank}", f"WR{rank}",
                               18, 0, 3000 - rank)
        kept = ocr.rows_from(words)
        parsed = [r for r in kept if r["pos"].strip()]
        self.assertEqual(10, len(parsed),
                         "rows either side of rank 100 must all carry a position")
        self.assertIn("WR100", [r["pos"] for r in parsed])
        self.assertIn("WR105", [r["pos"] for r in parsed])


class AnAmbiguousGlyphIsResolvedAgainstTheRankColumn(unittest.TestCase):
    """Tesseract reads TE1 as TEL. Brock Bowers, TE1, was being dropped."""

    def test_TEL_normalises_to_TE1(self):
        self.assertEqual("TE1", ocr.normalised_pos("TEL"))
        self.assertEqual("TE1", ocr.normalised_pos("TEl"))
        self.assertEqual("WR9", ocr.normalised_pos("WRQ"))
        self.assertEqual("QB10", ocr.normalised_pos("QBlO"))

    def test_the_position_letters_are_never_translated(self):
        """Only the numeric tail is mapped; "TE" must not become "7E"."""
        for cell in ("TE1", "QB2", "RB3", "WR4"):
            self.assertEqual(cell, ocr.normalised_pos(cell))

    def test_a_normalisation_that_disagrees_with_the_rank_is_rejected(self):
        """This is what makes the correction safe rather than a guess (`#56`)."""
        good = row_words(1100, 1, "Brock Bowers", "TEL", 1, 0, 7928)
        bad = row_words(1200, 2, "Someone Else", "TEL", 1, 0, 7000)   # TEL -> TE1 != rank 2
        result = ocr.validate(ocr.rows_from(good + bad))
        names = [r["name"] for r in result["rows"]]
        self.assertIn("Brock Bowers", names)
        self.assertNotIn("Someone Else", names)
        self.assertTrue(any("disagrees with rank" in b["why"] for b in result["rejected"]))


class TheRookieBadgeIsNotPartOfTheName(unittest.TestCase):
    """It silently renamed 7 of the committed top 100 into absence."""

    def test_a_trailing_R_becomes_a_flag(self):
        words = row_words(1100, 1, "Fernando Mendoza", "QB1", 4, 0, 6222)
        words.append(word(711, 1100, "R"))          # the badge, inside the name column
        result = ocr.validate(ocr.rows_from(words))
        self.assertEqual(1, len(result["rows"]))
        got = result["rows"][0]
        self.assertEqual("Fernando Mendoza", got["name"])
        self.assertTrue(got["rookie"])

    def test_a_player_without_the_badge_is_not_flagged(self):
        result = ocr.validate(ocr.rows_from(row_words(1100, 1, "Josh Allen", "QB1", 1, 0, 9485)))
        self.assertEqual("Josh Allen", result["rows"][0]["name"])
        self.assertFalse(result["rows"][0]["rookie"])

    def test_a_surname_ending_in_R_is_left_alone(self):
        """Only a FREE-STANDING trailing R is the badge."""
        result = ocr.validate(ocr.rows_from(row_words(1100, 1, "Kyler", "QB1", 1, 0, 5000)))
        self.assertEqual("Kyler", result["rows"][0]["name"])
        self.assertFalse(result["rows"][0]["rookie"])


class TheTierLabelIsNotANumber(unittest.TestCase):
    """Running the glyph map over the whole cell turned "Tier" into "71er"; every row in the
    assembled file came out at tier 71 -- uniform enough to look deliberate."""

    def test_tier_reads_the_trailing_digits(self):
        self.assertEqual(1, ocr.tier_of("Tier 1"))
        self.assertEqual(12, ocr.tier_of("Tier 12"))
        self.assertEqual(26, ocr.tier_of("Tier 26"))

    def test_the_word_tier_never_contributes_digits(self):
        self.assertNotEqual(71, ocr.tier_of("Tier 1"),
                            "the glyph map is being applied to the label, not just the number")
        self.assertNotEqual(7, ocr.tier_of("Tier"))

    def test_a_missing_tier_is_absent_not_zero(self):
        for empty in ("", "   ", "Tier", None):
            self.assertEqual("", ocr.tier_of(empty), f"{empty!r} should read as absent (#187)")


class AMissingReadingIsNeverAZero(unittest.TestCase):
    def test_trend_without_a_digit_is_absent(self):
        for empty in ("", "  ", None, "v"):
            self.assertEqual("", ocr.trend_of(empty))

    def test_trend_keeps_the_magnitude_and_drops_the_arrow(self):
        """The committed export carries magnitude only -- 499 of 499 values unsigned."""
        self.assertEqual(3, ocr.trend_of("v3"))
        self.assertEqual(5, ocr.trend_of("a5"))
        self.assertEqual(0, ocr.trend_of("0"))
        self.assertEqual(76, ocr.trend_of("A76"))


class EveryRejectionCarriesItsReason(unittest.TestCase):
    """`#187` at row scope: a dropped row says why it was dropped."""

    def test_a_value_that_rises_down_the_list_is_rejected(self):
        words = (row_words(1100, 1, "First Player", "QB1", 1, 0, 5000)
                 + row_words(1200, 2, "Second Player", "QB2", 1, 0, 9999))
        result = ocr.validate(ocr.rows_from(words))
        self.assertEqual(["First Player"], [r["name"] for r in result["rows"]])
        self.assertTrue(any("rises above" in b["why"] for b in result["rejected"]))

    def test_every_rejected_row_has_a_non_empty_why(self):
        words = (row_words(1100, 1, "Good Row", "QB1", 1, 0, 5000)
                 + row_words(1200, "xx", "Bad Rank", "QB2", 1, 0, 4000)
                 + row_words(1300, 3, "Bad Pos", "ZZ3", 1, 0, 3000))
        result = ocr.validate(ocr.rows_from(words))
        self.assertTrue(result["rejected"])
        for bad in result["rejected"]:
            self.assertTrue(bad["why"].strip(), f"a rejection with no reason: {bad}")

    def test_a_gap_is_recorded_and_the_run_resyncs(self):
        """The owner's print loses ~2 rows per page break; refusing everything after the first
        gap would throw away the file to report one flaw."""
        words = (row_words(1100, 22, "Sam Darnold", "QB22", 8, 2, 3634)
                 + row_words(1200, 25, "Shedeur Sanders", "QB25", 8, 7, 3469))
        result = ocr.validate(ocr.rows_from(words), expected_start=22)
        self.assertEqual(["Sam Darnold", "Shedeur Sanders"], [r["name"] for r in result["rows"]])
        self.assertEqual([23, 24], result["missing_ranks"])


if __name__ == "__main__":
    unittest.main()
