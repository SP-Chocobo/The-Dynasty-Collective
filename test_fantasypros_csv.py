"""`#473` -- what `data_merger.parse_fantasypros_csv` must do with the vendor's own export.

Every fixture here is written inline rather than read from `data/`, so these tests say what the
parser GUARANTEES rather than what today's committed file happens to contain. A test that reads
the baseline would go green on a corrupted baseline, which is `#471b`'s whole lesson.
"""
import csv
import tempfile
import unittest
from pathlib import Path

import data_merger


DYNASTY_HEADER = ('"RK",TIERS,"PLAYER NAME",TEAM,"POS","AGE","BEST","WORST","AVG.",'
                  '"STD.DEV","ECR VS. ADP"')
IDP_HEADER = '"RK",TIERS,"PLAYER NAME",TEAM,"POS","BYE WEEK","SOS SEASON","ECR VS. ADP"'


def write(lines):
    handle = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8")
    handle.write("\n".join(lines) + "\n")
    handle.close()
    return Path(handle.name)


class BothExportShapesAreReadFromTheirHeaders(unittest.TestCase):
    """The dynasty sheets carry AGE/BEST/WORST/AVG./STD.DEV; the redraft sheets carry BYE WEEK
    and SOS SEASON. Which one it is must come off the header, not off the filename."""

    def test_a_dynasty_export_yields_the_dynasty_columns(self):
        path = write([DYNASTY_HEADER,
                      '"1",1,"Jaxon Smith-Njigba",SEA,"WR1","24","1","2","1.4","0.5","+4"'])
        df, _ = data_merger.parse_fantasypros_csv(path)
        self.assertEqual(1, len(df))
        for column in ("age", "best", "worst", "avg", "std_dev"):
            self.assertIn(column, df.columns)
        self.assertNotIn("bye_week", df.columns)
        self.assertEqual(1.4, df.iloc[0]["avg"])

    def test_a_redraft_export_yields_bye_week_and_no_dynasty_columns(self):
        path = write([IDP_HEADER,
                      '"1",1,"Jack Campbell",DET,"LB1","6","4 out of 5 stars","-"'])
        df, _ = data_merger.parse_fantasypros_csv(path)
        self.assertIn("bye_week", df.columns)
        self.assertEqual(6.0, df.iloc[0]["bye_week"])
        for column in ("age", "best", "worst", "avg", "std_dev"):
            self.assertNotIn(column, df.columns,
                             f"{column} is not in a redraft export and must not be invented")

    def test_the_star_rating_column_is_not_read_as_a_number(self):
        """SOS SEASON reads "4 out of 5 stars" in the CSV export. A parser that fed that to a
        float would crash; one that coerced it would invent a quantity."""
        path = write([IDP_HEADER,
                      '"1",1,"Jack Campbell",DET,"LB1","6","4 out of 5 stars","-"'])
        df, _ = data_merger.parse_fantasypros_csv(path)
        self.assertNotIn("sos", df.columns)
        self.assertNotIn("SOS SEASON", df.columns)


class ThePositionCellSplits(unittest.TestCase):
    def test_a_two_part_position_becomes_position_and_pos_rank(self):
        path = write([DYNASTY_HEADER,
                      '"14",3,"Brock Bowers",LV,"TE1","24","12","23","15.8","3.9","0"',
                      '"374",13,"Justin Jefferson",CLE,"LB109","27","1","1","1.0","0.0","-"'])
        df, _ = data_merger.parse_fantasypros_csv(path)
        self.assertEqual(["TE", "LB"], list(df["position"]))
        self.assertEqual([1, 109], list(df["pos_rank"]))

    def test_a_three_digit_pos_rank_is_read_whole(self):
        path = write([DYNASTY_HEADER,
                      '"1",1,"Someone",SEA,"WR154","24","1","2","1.4","0.5","-"'])
        df, _ = data_merger.parse_fantasypros_csv(path)
        self.assertEqual(154, df.iloc[0]["pos_rank"])

    def test_an_unreadable_position_keeps_the_raw_cell_rather_than_vanishing(self):
        """`#187`: the row is reported, not dropped in silence."""
        path = write([DYNASTY_HEADER,
                      '"1",1,"Someone",SEA,"???","24","1","2","1.4","0.5","-"'])
        df, _ = data_merger.parse_fantasypros_csv(path)
        self.assertEqual(1, len(df))
        self.assertIsNone(df.iloc[0]["position"])
        self.assertEqual("???", df.iloc[0]["pos_raw"])

    def test_an_export_with_no_POS_column_returns_rows_without_one(self):
        """The per-position sheets omit POS. Guessing it from the filename is not this
        function's job and would be a second source of truth (`#126`)."""
        path = write(['"RK",TIERS,"PLAYER NAME",TEAM,"AGE","BEST","WORST","AVG.","STD.DEV","ECR VS. ADP"',
                      '"1",1,"Josh Allen",BUF,"30","1","4","1.6","1.2","0"'])
        df, _ = data_merger.parse_fantasypros_csv(path)
        self.assertEqual(1, len(df))
        self.assertNotIn("position", df.columns)


class TheVendorsOwnBlankRowsAreDropped(unittest.TestCase):
    """Every FantasyPros CSV carries a `"",<tier>` line where the page had an advert."""

    def test_a_rankless_row_never_reaches_the_frame(self):
        path = write([DYNASTY_HEADER,
                      '"26",4,"Nico Collins",HOU,"WR15","27","16","38","27.6","8.6","+2"',
                      '"",4',
                      '"27",4,"Drake Maye",NE,"QB2","24","24","38","27.8","5.3","-1"'])
        df, _ = data_merger.parse_fantasypros_csv(path)
        self.assertEqual(2, len(df))
        self.assertEqual(["Nico Collins", "Drake Maye"], list(df["name"]))
        self.assertFalse(df["name"].eq("").any(), "a nameless row reached a valuation source")

    def test_a_row_with_a_rank_but_no_name_is_also_dropped(self):
        path = write([DYNASTY_HEADER,
                      '"1",1,"Real Player",SEA,"WR1","24","1","2","1.4","0.5","-"',
                      '"2",1,"",SEA,"WR2","24","1","2","1.4","0.5","-"'])
        df, _ = data_merger.parse_fantasypros_csv(path)
        self.assertEqual(["Real Player"], list(df["name"]))


class AnAbsentValueIsNeverAZero(unittest.TestCase):
    """`#187`. A DST has no age; a free agent has no bye week."""

    def test_a_blank_age_is_None(self):
        path = write([DYNASTY_HEADER,
                      '"222",12,"Houston Texans",HOU,"DST1","-","185","230","214.0","20.5","-43"'])
        df, _ = data_merger.parse_fantasypros_csv(path)
        self.assertIsNone(df.iloc[0]["age"])

    def test_a_dash_bye_week_is_None(self):
        path = write([IDP_HEADER,
                      '"234",10,"Christian Harris",FA,"LB84","-","-","-"'])
        df, _ = data_merger.parse_fantasypros_csv(path)
        self.assertIsNone(df.iloc[0]["bye_week"])

    def test_a_BLANK_cell_is_absent_too_not_just_a_dash(self):
        """MUTATION FOUND THIS ONE. Every fixture used "-", so reverting `_fp_num` to the
        version that raises on "" passed every test. The CSV exports print both spellings and
        a reader that crashes on one of them imports nothing at all."""
        path = write([DYNASTY_HEADER,
                      '"1",1,"Someone",SEA,"WR1",,"1","2","1.4","0.5","-"'])
        df, _ = data_merger.parse_fantasypros_csv(path)
        self.assertEqual(1, len(df))
        self.assertIsNone(df.iloc[0]["age"])

    def test_a_measured_zero_survives_as_zero(self):
        """The other half: 0.0 is a reading, not an absence."""
        path = write([DYNASTY_HEADER,
                      '"1",1,"Someone",SEA,"WR1","24","1","1","1.0","0.0","-"'])
        df, _ = data_merger.parse_fantasypros_csv(path)
        self.assertEqual(0.0, df.iloc[0]["std_dev"])
        self.assertIsNotNone(df.iloc[0]["std_dev"])


class TeamSpellingsAreNormalisedOnce(unittest.TestCase):
    def test_JAC_becomes_JAX(self):
        """FantasyPros writes JAC; this repo's one spelling is JAX (`TEAM_ALIASES`)."""
        path = write([DYNASTY_HEADER,
                      '"1",1,"Trevor Lawrence",JAC,"QB1","27","6","8","6.8","0.8","+6"'])
        df, _ = data_merger.parse_fantasypros_csv(path)
        self.assertEqual("JAX", df.iloc[0]["team"])

    def test_the_alias_table_is_the_one_home(self):
        for raw, expected in data_merger.TEAM_ALIASES.items():
            path = write([DYNASTY_HEADER,
                          f'"1",1,"Someone",{raw},"WR1","24","1","2","1.4","0.5","-"'])
            df, _ = data_merger.parse_fantasypros_csv(path)
            self.assertEqual(expected, df.iloc[0]["team"],
                             f"{raw} should normalise to {expected} via TEAM_ALIASES")


class EveryRowCarriesAComparableName(unittest.TestCase):
    def test_norm_name_is_actually_NORMALISED_not_just_copied(self):
        """MUTATION FOUND THIS ONE. The first version of this test only asserted norm_name was
        present and non-empty, which `df["norm_name"] = df["name"]` satisfies perfectly -- and
        a raw name never matches Sleeper's, so the whole source would join to nothing."""
        path = write([DYNASTY_HEADER,
                      '"1",1,"Ja\'Marr Chase",CIN,"WR2","26","1","4","2.6","1.2","+1"',
                      '"2",1,"KC Concepcion Jr.",CLE,"WR24","22","33","57","45.6","8.2","+32"'])
        df, _ = data_merger.parse_fantasypros_csv(path)
        self.assertEqual(["jamarr chase", "kc concepcion"], list(df["norm_name"]),
                         "norm_name must pass through normalize_name -- lowercased, "
                         "punctuation stripped, suffix dropped")
        self.assertNotEqual(list(df["name"]), list(df["norm_name"]))

    def test_an_empty_export_returns_an_empty_frame_not_a_crash(self):
        path = write([DYNASTY_HEADER])
        df, date = data_merger.parse_fantasypros_csv(path)
        self.assertTrue(df.empty)
        self.assertIsNone(date)


if __name__ == "__main__":
    unittest.main()
