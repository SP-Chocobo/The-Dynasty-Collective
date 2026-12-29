"""§7.10: the provenance record is checkable against the files it describes.

WHY THIS EXISTS AT ALL. §7.10's finding was that provenance coverage was INVERTED -- the
secondary sources documented, the primary valuation input not. Writing a record closes that, but
a record nobody checks decays into exactly the thing this repository keeps repairing: prose that
was true once, still sitting there, believed. So the row counts and dates below are read off the
real CSVs and compared, and the coverage set is derived rather than restated.

WHAT IT DOES NOT CHECK, said plainly: nothing here can verify that the numbers in those CSVs are
correct, only that the record describing them still matches them.
"""

import csv
import json
import unittest

from test_source_scan import code_text
from pathlib import Path

import data_merger

_HERE = Path(__file__).parent
_BASELINE = _HERE / "data/baseline"
_RECORD_PATH = _BASELINE / "baseline_provenance.json"


def _record() -> dict:
    return json.loads(_RECORD_PATH.read_text())


def _rows(path: Path) -> int:
    return sum(1 for _ in path.read_text().splitlines()) - 1


class CoverageIsCompleteAndDerivedTests(unittest.TestCase):
    def test_every_ranking_csv_is_covered_by_exactly_one_record(self):
        """The two Sleeper projection files have their own record (they carry the scoring rules
        that make their points meaningful); everything else in the directory belongs here. A file
        in neither is the §7.10 gap reopening, and a file in BOTH is two records that can
        disagree."""
        on_disk = {p.name for p in (_BASELINE / "rankings").glob("*.csv")}
        here = set(_record()["data/baseline/rankings/"]["files"])
        sleeper = set(json.loads((_BASELINE / "sleeper_projection_provenance.json").read_text()))
        sleeper = {name for name in sleeper if name.endswith(".csv")}
        self.assertEqual(here & sleeper, set(), "covered by two records that can disagree")
        self.assertEqual(on_disk - (here | sleeper), set(), "a committed CSV with no provenance")
        self.assertEqual((here | sleeper) - on_disk, set(), "a record for a file that is gone")

    def test_the_trade_value_chart_is_covered(self):
        self.assertIn("data/baseline/trade_value/dynasty_ppr_trade_value_chart.csv", _record())


class TheRecordStillMatchesTheFilesTests(unittest.TestCase):
    def test_every_recorded_row_count_matches_the_csv(self):
        for name, entry in _record()["data/baseline/rankings/"]["files"].items():
            with self.subTest(file=name):
                self.assertEqual(entry["rows"], _rows(_BASELINE / "rankings" / name))

    def test_every_recorded_source_date_matches_the_csv(self):
        """source_date is the date the EXPORT carried, and it is the only thing standing between
        a reader and treating a fixed baseline as current (§19.11.2). If the record and the file
        ever disagree about it, the record is the one that will be believed."""
        for name, entry in _record()["data/baseline/rankings/"]["files"].items():
            with self.subTest(file=name):
                path = _BASELINE / "rankings" / name
                dates = {line.rsplit(",", 1)[-1].strip()
                         for line in path.read_text().splitlines()[1:] if line.strip()}
                self.assertEqual(dates, {entry["source_date"]})

    def test_the_trade_charts_composition_matches(self):
        entry = _record()["data/baseline/trade_value/dynasty_ppr_trade_value_chart.csv"]
        path = _BASELINE / "trade_value" / "dynasty_ppr_trade_value_chart.csv"
        lines = [line for line in path.read_text().splitlines()[1:] if line.strip()]
        counted: dict[str, int] = {}
        for line in lines:
            counted[line.split(",", 1)[0]] = counted.get(line.split(",", 1)[0], 0) + 1
        self.assertEqual(entry["rows"], len(lines))
        self.assertEqual(entry["composition"], counted)

    def test_the_two_idp_files_carry_a_projection_and_the_record_says_so(self):
        """THIS TEST WAS `..._are_recorded_as_carrying_no_projection` AND IT PINNED #51's SUPPLY
        DEFECT. That was the right shape -- "the record is where a future reader learns that
        before re-deriving it" -- and `#474` closed the defect it pinned, so the assertion is
        inverted rather than deleted. The CSV export carries `1yr. Proj` and `3yr. Proj` on 438
        of 438 rows; the old absence was the PDF parse's, not the vendor's.

        What is defended now is the half that can regress: a later refresh that silently drops
        the projection column would put IDP back on the trade_value anchor, which `#474`
        measured at 62 -> 0 rows. A header check alone would not catch a column present and
        empty, so the rows are counted."""
        import csv as _csv
        for name in ("ppr_idp_rankings.corrected.csv", "superflex_idp_rankings.corrected.csv"):
            with self.subTest(file=name):
                path = _BASELINE / "rankings" / name
                with path.open(newline="", encoding="utf-8") as fh:
                    rows = list(_csv.DictReader(fh))
                self.assertIn("projection", rows[0],
                              "the IDP export's point projection stopped reaching the baseline")
                self.assertIn("proj_3yr", rows[0])
                # `#187`/`#465d`: a genuine 0 is a measured value, so count PRESENCE, never
                # truthiness. Two rows in each file legitimately project zero.
                filled = sum(1 for r in rows if (r["projection"] or "").strip() != "")
                self.assertEqual(filled, len(rows),
                                 f"{name}: {len(rows) - filled} rows carry no projection")
                entry = _record()["data/baseline/rankings/"]["files"][name]
                self.assertNotIn("columns_differ", entry,
                                 "the IDP files carry the full eight-column schema now")


class TheVendorStaysUnnamedTests(unittest.TestCase):
    """The §7.10 ruling, enforced rather than merely intended: state origins where not
    pay-locked, and leave the paid vendor unnamed IN THIS RECORD.

    The forbidden token is read out of `data_merger.COMPOSITE_SOURCE_WEIGHTS` rather than typed
    here, so this test never spells the name it is keeping out of that file -- and so it follows
    a rename instead of pinning one.
    """

    def _vendor_key(self) -> str:
        weights = set(data_merger.COMPOSITE_SOURCE_WEIGHTS)
        return max(weights, key=lambda k: data_merger.COMPOSITE_SOURCE_WEIGHTS[k])

    def test_the_record_does_not_name_the_paid_vendor(self):
        key = self._vendor_key()
        text = _RECORD_PATH.read_text().lower()
        self.assertNotIn(key, text)
        # Also the spaced spelling, which the key's own concatenation hides.
        self.assertNotIn(" ".join([key[:5], key[5:]]), text)

    def test_the_record_says_the_omission_is_deliberate(self):
        """An unexplained absence reads as an oversight and gets 'fixed'. The record has to carry
        its own reason, or the next reader copies the name across from README."""
        text = _RECORD_PATH.read_text()
        self.assertIn("deliberately unnamed", text)
        self.assertIn("README", text)

    def test_it_still_states_what_is_not_pay_locked(self):
        """The other half of the ruling. A record that omitted everything would satisfy the
        constraint and defeat the purpose."""
        entry = _record()["data/baseline/rankings/"]["files"]["dynasty_ppr_rankings.csv"]
        self.assertEqual(set(entry), {"rows", "scope", "source_date"})
        common = _record()["_common"]
        self.assertIn("ingest_method", common)
        self.assertIn("known_limitations", common)
        self.assertIs(common["origin_public"], False)


class TheRecordIsDocumentationNotAnInputTests(unittest.TestCase):
    def test_no_production_module_reads_it(self):
        """Same posture as sleeper_projection_provenance.json: nothing consumes this at runtime,
        so a prose edit cannot change a price. Its only reader is this test.

        Scanned over CODE, not raw text (#200). This used to search the whole file, which made
        a docstring EXPLAINING that provenance is documentation indistinguishable from code
        consuming it -- sleeper_import_report.py says exactly that, in prose, and this guard
        called it a violation. Ordinary string literals are still scanned, deliberately: the
        record is a FILE, so a real reader looks like open(".../baseline_provenance.json")."""
        for path in sorted(_HERE.glob("*.py")):
            if path.name.startswith("test_"):
                continue
            with self.subTest(module=path.name):
                self.assertNotIn("baseline_provenance", code_text(path))


if __name__ == "__main__":
    unittest.main()


class NoRankingsFileIsOrderedByPositionBlock(unittest.TestCase):
    """`#465` -- a provider's own `Rank` column is not always a global rank.

    FOUND BY THE OWNER, NOT BY A TEST. They said "nick bosa is 98" while the CSV in hand said
    46. The projections matched exactly, so it was the same data -- but Draft Sharks' IDP export
    is grouped in POSITIONAL BLOCKS, not sorted by value. Its rows 93-96 run

        93 Dexter Lawrence DL  3D=-1.3 | 95 Kwity Paye DL 3D=-1.4 | 96 Nick Bolton LB 3D=+16.4

    -- the LB block restarting at the top. Importing that column as `rank` makes **every
    linebacker outrank every defensive lineman by block position alone**: Bolton at +16.4 and
    Paye at -1.4 would have read as neighbours, and nothing in 5,853 tests would have said so.

    Deriving rank from `3D Value +` instead reproduces the provider's own site exactly --
    93/98/99 for Highsmith/Bosa/Parsons, which is what the owner's screen showed.

    WHERE THE THRESHOLD COMES FROM, rather than being invented (`#56`). Measured 2026-12-28
    across every qualifying committed file: the worst upward jump is **0.000** in all of them,
    and the block-ordered export measures **0.413**. 0.15 sits an order of magnitude above the
    observed noise and well under the defect.

    QUALIFYING IS A RULE, NOT A HAND-LIST. `sleeper_dst_projections.csv` and
    `sleeper_kicker_projections.csv` carry a trade_value on 10 of 32 and 12 of 37 rows -- the
    column is mostly absent there, so a "jump" in it measures nothing. The dynasty rankings
    carry one on 392 of 394. The test reads files whose trade_value is MAJORITY POPULATED, so a
    new sparse file excludes itself and a new dense one cannot.
    """

    RANKINGS = Path(__file__).resolve().parent / "data" / "baseline" / "rankings"
    MAX_JUMP = 0.15

    @staticmethod
    def _pairs(rows):
        out = []
        for r in rows:
            try:
                out.append((float(r["rank"]), float(r["trade_value"] or 0)))
            except (ValueError, TypeError, KeyError):
                pass
        out.sort()
        return out

    def _qualifying(self):
        for path in sorted(self.RANKINGS.glob("*.csv")):
            with path.open(encoding="utf-8") as fh:
                rows = list(csv.DictReader(fh))
            if not rows or "rank" not in rows[0] or "trade_value" not in rows[0]:
                continue
            filled = sum(1 for r in rows
                         if (r.get("trade_value") or "").strip() not in ("", "0", "0.0"))
            if len(rows) >= 10 and filled >= 0.8 * len(rows):
                yield path, rows

    def test_there_is_something_to_check(self):
        """A rule-based filter that silently matches nothing is a vacuous test (`#352`)."""
        names = [p.name for p, _ in self._qualifying()]
        self.assertGreaterEqual(len(names), 6,
                                f"only {len(names)} files qualified: {names}")

    def test_rank_agrees_with_trade_value_in_every_committed_rankings_file(self):
        offenders = []
        for path, rows in self._qualifying():
            v = self._pairs(rows)
            span = (max(x[1] for x in v) - min(x[1] for x in v)) or 1.0
            jump = max((v[i + 1][1] - v[i][1]) / span for i in range(len(v) - 1))
            if jump > self.MAX_JUMP:
                i = max(range(len(v) - 1), key=lambda j: v[j + 1][1] - v[j][1])
                offenders.append(f"{path.name}: jump {jump:.3f} at rank "
                                 f"{v[i][0]:.0f}->{v[i+1][0]:.0f} "
                                 f"(value {v[i][1]} -> {v[i+1][1]})")
        self.assertEqual([], offenders,
                         "a rankings file's rank column disagrees with its own values, which "
                         "is what a POSITIONAL BLOCK ordering looks like:\n  "
                         + "\n  ".join(offenders))
