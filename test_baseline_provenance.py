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
        for name in ("ppr_idp_rankings.csv", "superflex_idp_rankings.csv"):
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


class NoCommittedExportClaimsToBeHandRepairedTests(unittest.TestCase):
    """`#481`. `.corrected.csv` is a LIVE convention and that is the whole subtlety:
    `upload_routing.CORRECTED_SUFFIX` names the file a Moderator writes when they repair a HELD
    upload, so the suffix means "a human fixed this parse by hand". A clean CSV import wearing
    it is a false provenance claim -- the strongest kind, because it is in the filename and
    every log line, test and manifest repeats it.

    Two files wore it for weeks after becoming clean imports, and the provenance record said so
    in as many words -- *"the suffix marks the old hand-repaired parse and is now inaccurate ...
    Renaming touches five places and is its own item"* -- which is a document correctly
    describing a defect it could not fix. This is the guard that keeps the fix.

    SCOPED TO THE COMMITTED BASELINE ON PURPOSE. A Moderator-corrected upload is written at
    RUNTIME into the staging area, never committed here, so this cannot collide with the live
    mechanism. If a corrected upload is ever promoted into the baseline it will fail this, and
    that is the right conversation to have at the time: a hand-repaired file in the baseline
    needs its own provenance note, not a suffix.
    """

    def test_no_committed_baseline_file_wears_the_corrected_suffix(self):
        import subprocess
        tracked = subprocess.run(["git", "ls-files", "data/baseline"],
                                 capture_output=True, text=True, check=True).stdout.split()
        self.assertTrue(tracked, "no baseline files are tracked; this would pass vacuously")
        wearing = [name for name in tracked if name.endswith(".corrected.csv")]
        self.assertEqual(wearing, [],
                         f"{wearing} claim a hand-repaired parse by their filename; "
                         f"`.corrected.csv` is `upload_routing`'s runtime convention for a "
                         f"Moderator fix, not a name a clean import may wear")

    def test_the_suffix_itself_is_still_live(self):
        # The point is NOT that `.corrected` is retired. If this ever fails, the guard above
        # stops meaning anything and becomes a rule about a string nobody uses.
        import upload_routing
        self.assertEqual(upload_routing.CORRECTED_SUFFIX, ".corrected.csv",
                         "the suffix is the live convention the guard above is scoped against")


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

    QUALIFYING IS A RULE, NOT A HAND-LIST -- AND THE RULE CHANGED AT `#476`, WHICH IS WHEN IT
    SHOULD HAVE. It read "trade_value is MAJORITY POPULATED", justified by "the dynasty
    rankings carry one on 392 of 394". That stopped being true the moment a file TRUNCATED its
    trade_value column instead of its rows: `#474b` took the IDP files to 131 of 438 (30%) and
    `#476` took the seven offensive files to 234-251 of 394 (74%). A share-based rule read both
    as "mostly absent" and excluded them -- so after `#474b` the guard was covering ONE file,
    `dynasty_kicker_rankings.csv`, and `test_there_is_something_to_check` said so. That guard
    on the guard is the only reason this was noticed at all.

    THE RULE IS NOW ABOUT SHAPE, NOT SHARE, and the shape is what truncation actually produces:
    **the valued rows form a PREFIX of the rank order.** A vendor that prices its top N and
    stops leaves ranks 1..N valued and the rest absent; a genuinely sparse file leaves them
    SCATTERED. Measured across every committed rankings file: all eleven vendor files are
    prefixes (the offensive seven at 1..234-251 of 394, the IDP two at 1..129-130 of 438, the
    two 13-row K/DST rankings at 1..13 of 13), and the two sparse Sleeper projection files are
    not -- `sleeper_dst_projections.csv` has 13 valued of 32 with its first gap at index 7, and
    `sleeper_kicker_projections.csv` 13 of 37 with its first gap at index 3. A two-order
    separation in kind rather than a tuned percentage (`#56`), and it is STRICTLY WIDER than
    the share rule it replaces: the IDP files are covered again, which they were not between
    `#474b` and here.

    AND `_pairs` NO LONGER READS AN ABSENT VALUE AS 0.0. It did -- `float(r["trade_value"] or
    0)` -- which is the `#187` violation this repository exists to forbid, sitting inside the
    guard. On a truncated file it would have fed 101-308 phantom zeros into a monotonicity
    check, and because they sort to the bottom in rank order they would have looked monotonic
    and passed. Absent rows are SKIPPED, so the check runs over the priced prefix only.
    """

    RANKINGS = Path(__file__).resolve().parent / "data" / "baseline" / "rankings"
    MAX_JUMP = 0.15
    #: Below this many priced rows a "jump" is being read off too short a list to mean
    #: anything. The two excluded files carry 13 priced rows each and are excluded by SHAPE,
    #: not by this, so it is a floor against a future near-empty file rather than a divider
    #: between the files that exist.
    MIN_PRICED = 10

    @classmethod
    def _pairs(cls, rows):
        """(rank, trade_value) for the rows that HAVE a trade_value, in rank order.

        An absent value is skipped, never coerced -- see the class docstring on why the `or 0`
        this replaced was a `#187` violation that would have made the check pass vacuously."""
        out = []
        for r in rows:
            raw = (r.get("trade_value") or "").strip()
            if raw == "":
                continue
            try:
                out.append((float(r["rank"]), float(raw)))
            except (ValueError, TypeError, KeyError):
                pass
        out.sort()
        return out

    @classmethod
    def _priced_rows_are_a_rank_prefix(cls, rows):
        """Do the priced rows occupy ranks 1..N with nothing priced below them?"""
        ordered = []
        for r in rows:
            try:
                rank = float(r["rank"])
            except (ValueError, TypeError, KeyError):
                continue
            ordered.append((rank, (r.get("trade_value") or "").strip() != ""))
        ordered.sort()
        priced_at = [i for i, (_, priced) in enumerate(ordered) if priced]
        return bool(priced_at) and priced_at == list(range(len(priced_at)))

    def _qualifying(self):
        for path in sorted(self.RANKINGS.glob("*.csv")):
            with path.open(encoding="utf-8") as fh:
                rows = list(csv.DictReader(fh))
            if not rows or "rank" not in rows[0] or "trade_value" not in rows[0]:
                continue
            priced = sum(1 for r in rows if (r.get("trade_value") or "").strip() != "")
            if priced >= self.MIN_PRICED and self._priced_rows_are_a_rank_prefix(rows):
                yield path, rows

    def test_there_is_something_to_check(self):
        """A rule-based filter that silently matches nothing is a vacuous test (`#352`). This
        is the test that caught the share rule going stale, so the bar is stated as the count
        of vendor rankings files actually committed rather than a round number."""
        names = [p.name for p, _ in self._qualifying()]
        self.assertGreaterEqual(len(names), 11,
                                f"only {len(names)} files qualified: {names}")
        for expected in ("ppr_idp_rankings.csv", "dynasty_ppr_rankings.csv"):
            self.assertIn(expected, names,
                          "a truncated vendor file stopped qualifying -- the shape rule has "
                          "regressed to a share rule")

    #: The longest run of IDENTICAL trade_values a real export produces, in rank order --
    #: MEASURED across every committed rankings file at `#476`, not invented (`#56`): the worst
    #: is 6 (both IDP files), and the offensive seven sit at 3-5. Flattening a file's withheld
    #: rows to 0.0 produces a run of 160. 20 sits an order of magnitude above the observed
    #: noise and an order below the defect, which is how `MAX_JUMP` above was derived too.
    MAX_IDENTICAL_RUN = 20

    def test_a_withheld_price_is_absent_and_never_a_flattened_zero(self):
        """`#187` IN THE DATA, not just in the readers, AND MUTATION IS WHY IT EXISTS -- twice.

        An arm that wrote a literal `0.0` into all 160 withheld rows of
        `dynasty_ppr_rankings.csv` survived the block-ordering checks above. Correctly: a file
        full of phantom zeros is still rank-monotonic, and that is not what those tests are
        about. Nothing else was defending the distinction.

        MY FIRST ATTEMPT AT THIS TEST ALSO SURVIVED THAT ARM. It asserted that SOME file
        carried both a measured zero and a withheld price -- which stayed true when one file
        was flattened, because the others still did. That is the same `.any()`-shaped weakness
        `#474d` caught in `test_draft_room`, written by me, one item later. A per-file signature
        is the fix, and it has to be one the data itself supplies.

        THE SIGNATURE IS A RUN OF IDENTICAL VALUES. The distinction is live in the committed
        data, which is what makes it checkable: the vendor prices Dontayvion Wicks at exactly
        **0.0** and 160 other players BELOW zero, and the truncation keeps the first and
        withholds the rest. A reader cannot tell "worth nothing" from "priced off the bottom of
        the chart" if both arrive as 0.0, and `trade_value` feeds `_pct` through a
        `clip(0, 100)` that makes them numerically identical downstream -- so the file is the
        only place the difference can survive. Flattening leaves a signature no vendor produces:
        a long constant tail."""
        import itertools
        offenders, measured_zero, withheld = [], 0, 0
        for path, rows in self._qualifying():
            pairs = self._pairs(rows)
            runs = [(value, len(list(group)))
                    for value, group in itertools.groupby(v for _, v in pairs)]
            value, length = max(runs, key=lambda t: t[1])
            if length > self.MAX_IDENTICAL_RUN:
                offenders.append(f"{path.name}: {length} consecutive rows priced at {value} "
                                 f"-- a withheld price flattened to a number?")
            measured_zero += sum(1 for _, v in pairs if v == 0.0)
            withheld += sum(1 for r in rows if (r.get("trade_value") or "").strip() == "")
        self.assertEqual([], offenders, "; ".join(offenders))
        # Non-vacuity in both directions: a tree with no withheld rows, or none priced at
        # exactly zero, cannot demonstrate that the two are kept apart at all.
        self.assertGreater(withheld, 0,
                           "no file withholds a price, so nothing here is being checked")
        self.assertGreater(measured_zero, 0,
                           "no file prices anyone at exactly 0.0, so a 0.0 standing in for an "
                           "absence would be indistinguishable and this test is vacuous")

    def test_the_two_sparse_sleeper_files_still_exclude_themselves(self):
        """The other half of the rule, and the half a wider filter would silently break: these
        two price a scattered 13 of 32 and 13 of 37, so a jump in their trade_value measures
        nothing. They must be excluded BY THE RULE, never by name."""
        names = [p.name for p, _ in self._qualifying()]
        for excluded in ("sleeper_dst_projections.csv", "sleeper_kicker_projections.csv"):
            self.assertNotIn(excluded, names)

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


if __name__ == "__main__":
    unittest.main()
