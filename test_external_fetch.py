"""`#471` -- what a source that can refresh itself must do, and what the others must SAY.

NOTHING HERE TOUCHES THE NETWORK. Every test injects an `opener`, because a test that reached
`raw.githubusercontent.com` would be measuring GitHub's uptime and DynastyProcess's commit
schedule rather than this module -- and would then go red on a plane. The one live fetch this
module's finding rests on is recorded in `POST_AUDIT_PLAN.md` with its date, which is where a
measurement belongs (`#414`).
"""
import csv
import io
import unittest
import urllib.error
from unittest import mock

import data_merger
import external_fetch as ef


VENDOR_HEADER = ("player,pos,team,age,draft_year,ecr_1qb,ecr_2qb,ecr_pos,value_1qb,value_2qb,"
                 "scrape_date,fp_id")


def vendor_csv(rows=2, header=VENDOR_HEADER):
    """A stand-in for DynastyProcess's own export, in ITS column order, not ours."""
    out = [header]
    for i in range(rows):
        out.append(f"Player {i},WR,SEA,24.{i},2023,1.{i},7.{i},1.{i},{10000 - i},{8800 - i},"
                   f"2026-12-25,2307{i}")
    return ("\n".join(out) + "\n").encode("utf-8")


class WriteGuard(unittest.TestCase):
    """NO TEST IN THIS FILE MAY REACH THE TRACKED TREE, and that is not a precaution.

    `#471b`: two tests here called `fetch_source`/`refresh_all` with a stub opener but the REAL
    `replace_external_export`, so every run wrote synthetic `Player 0` rows over
    `data/baseline/external/dynastyprocess/players.csv`. Eleven mutation runs and one full
    suite later, a 2-row baseline had been committed and SIX suite failures followed from it.

    The irony is the point: `#471` was written criticising a baseline replaced as a test side
    effect, and shipped a test module that did it on every single run. A per-test `mock.patch`
    was never enough, because the hole is a test that FORGETS to add one -- so the guard belongs
    at the base class, where forgetting is not possible. Tests that assert on the writer's
    arguments override it with their own patch, which still goes through this stand-in.
    """

    def setUp(self):
        super().setUp()
        self._writes = []

        def _refuse(source, raw):
            self._writes.append((source, raw))
            return f"/dev/null/{source}-would-have-been-written"

        patcher = mock.patch.object(data_merger, "replace_external_export", _refuse)
        patcher.start()
        self.addCleanup(patcher.stop)

        tracked = (data_merger.external_values_dir() / "dynastyprocess"
                   / data_merger.external_upload_targets()["dynastyprocess"])
        self._fingerprint = tracked.read_bytes() if tracked.exists() else None
        self._tracked = tracked
        self.addCleanup(self._assert_tree_untouched)

    def _assert_tree_untouched(self):
        now = self._tracked.read_bytes() if self._tracked.exists() else None
        if now != self._fingerprint:
            # Put it back before failing, so one escape does not poison the whole run.
            if self._fingerprint is not None:
                self._tracked.write_bytes(self._fingerprint)
            raise AssertionError(
                f"{self._tracked} was modified by a test. Every write must go through the "
                f"patched replace_external_export; a real one here corrupts the baseline the "
                f"rest of the suite measures against (`#471b`)")


class _Response:
    def __init__(self, raw):
        self._raw = raw

    def read(self):
        return self._raw

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def opener_for(raw):
    def _open(request, timeout=None):
        return _Response(raw)
    return _open


def opener_raising(exc):
    def _open(request, timeout=None):
        raise exc
    return _open


class EverySourceIsAccountedForEitherWay(WriteGuard):
    """The registry may not have a source it says nothing about -- `#187` at module scope."""

    def test_every_upload_target_is_fetchable_or_carries_a_reason(self):
        targets = set(data_merger.external_upload_targets())
        covered = set(ef.FETCHABLE) | set(ef.WHY_NOT)
        self.assertTrue(
            targets <= covered,
            f"{sorted(targets - covered)} can be uploaded but nothing records whether they can "
            f"refresh themselves. Add them to external_fetch.FETCHABLE or WHY_NOT -- a source "
            f"missing from both is an unanswered question wearing the look of a settled no")

    def test_a_source_in_neither_half_reports_the_question_rather_than_a_blank(self):
        """The derived fall-through must SAY it is unanswered, not return an empty reason."""
        with mock.patch.object(data_merger, "external_upload_targets",
                               return_value={"brandnewvendor": "x.csv"}):
            state = ef.source_states()["brandnewvendor"]
        self.assertFalse(state["fetchable"])
        self.assertTrue(state["why_not"], "an unknown source returned no reason at all")
        self.assertIn("brandnewvendor", state["why_not"])
        self.assertIn("unanswered", state["why_not"].lower())

    def test_no_source_is_both_fetchable_and_excused(self):
        both = set(ef.FETCHABLE) & set(ef.WHY_NOT)
        self.assertEqual(set(), both,
                         f"{sorted(both)} claim both a fetch URL and a reason they cannot fetch")

    def test_every_recorded_reason_is_a_sentence_not_a_shrug(self):
        for source, why in ef.WHY_NOT.items():
            with self.subTest(source=source):
                self.assertGreater(len(why), 60,
                                   f"{source}'s reason is too short to BE a reason: {why!r}")
                self.assertNotIn("TODO", why.upper())


class TheMappingProducesTheShapeTheCompositeAlreadyReads(WriteGuard):
    """A refresh that changed the columns would be a new file, not a fresher one (`#126`)."""

    def test_vendor_columns_are_renamed_to_ours_and_extras_dropped(self):
        rows, columns = ef._rows_in_our_shape("dynastyprocess", vendor_csv(rows=3))
        self.assertEqual(["name", "position", "team", "ecr_1qb", "ecr_2qb",
                          "value_1qb", "value_2qb", "source_date"], columns)
        self.assertEqual(3, len(rows))
        self.assertEqual("Player 0", rows[0]["name"])
        self.assertEqual("WR", rows[0]["position"])
        self.assertEqual("2026-12-25", rows[0]["source_date"],
                         "scrape_date must land as source_date -- the VENDOR's date, which is "
                         "what the recency weight reads, not the date we pulled it")
        for dropped in ("age", "draft_year", "ecr_pos", "fp_id", "pos", "player", "scrape_date"):
            self.assertNotIn(dropped, rows[0])

    def test_the_header_it_writes_matches_the_file_on_disk(self):
        """The committed export is the contract. Writing a different header is a new source."""
        rows, columns = ef._rows_in_our_shape("dynastyprocess", vendor_csv())
        produced = ef._as_csv(rows, columns).splitlines()[0].decode()
        path = (data_merger.external_values_dir() / "dynastyprocess"
                / data_merger.external_upload_targets()["dynastyprocess"])
        with open(path, encoding="utf-8") as handle:
            on_disk = handle.readline().strip()
        self.assertEqual(on_disk, produced,
                         "the fetcher would write a header the composite does not read")

    def test_what_it_writes_reads_back_as_the_same_rows(self):
        rows, columns = ef._rows_in_our_shape("dynastyprocess", vendor_csv(rows=4))
        back = list(csv.DictReader(io.StringIO(ef._as_csv(rows, columns).decode("utf-8"))))
        self.assertEqual([dict(r) for r in rows], [dict(r) for r in back])


class AReshapedExportIsRefusedRatherThanGuessedAt(WriteGuard):
    """`#201`: no silent fallback. A column of blanks reprices everyone against nothing."""

    def test_a_renamed_value_column_refuses_and_names_it(self):
        raw = vendor_csv().replace(b"value_1qb", b"val_1qb", 1)
        with self.assertRaises(ef.SourceFetchError) as caught:
            ef._rows_in_our_shape("dynastyprocess", raw)
        self.assertIn("value_1qb", str(caught.exception))

    def test_an_export_with_no_rows_refuses(self):
        with self.assertRaises(ef.SourceFetchError) as caught:
            ef._rows_in_our_shape("dynastyprocess", vendor_csv(rows=0))
        self.assertIn("zero rows", str(caught.exception))

    def test_bytes_that_are_not_text_refuse(self):
        with self.assertRaises(ef.SourceFetchError):
            ef._rows_in_our_shape("dynastyprocess", b"\xff\xfe\x00not utf-8")

    def test_a_refused_fetch_writes_nothing(self):
        raw = vendor_csv().replace(b"scrape_date", b"when_scraped", 1)
        with mock.patch.object(data_merger, "replace_external_export") as writer:
            report = ef.fetch_source("dynastyprocess", opener=opener_for(raw))
        writer.assert_not_called()
        self.assertFalse(report["ok"])
        self.assertIsNone(report["path"])
        self.assertIn("scrape_date", report["why"])


class AFailedFetchCarriesOnAndSaysSo(WriteGuard):
    """The owner's refresh ruling, 2026-12-28: a failed refresh carries on and says so."""

    def test_a_dead_host_reports_without_writing(self):
        for exc in (urllib.error.URLError("unreachable"), OSError("connection reset"),
                    ValueError("unknown url type")):
            with self.subTest(exc=type(exc).__name__):
                with mock.patch.object(data_merger, "replace_external_export") as writer:
                    report = ef.fetch_source("dynastyprocess", opener=opener_raising(exc))
                writer.assert_not_called()
                self.assertFalse(report["ok"])
                self.assertTrue(report["why"])
                self.assertIn("still the copy you had", report["why"])

    def test_a_failure_still_reports_the_coverage_it_has(self):
        """`was` is what is on disk NOW, which is the only honest number after a failure."""
        report = ef.fetch_source("dynastyprocess", opener=opener_raising(OSError("down")))
        self.assertIsInstance(report["was"], int)
        self.assertGreater(report["was"], 0)


class ASourceThatCannotRefreshStillReportsItsCoverage(WriteGuard):
    """`#471`'s own defect: `was: None` read as "there was never anything here"."""

    def test_a_non_fetchable_source_reports_the_rows_it_actually_holds(self):
        report = ef.fetch_source("keeptradecut")
        self.assertFalse(report["ok"])
        self.assertIsNotNone(
            report["was"],
            "keeptradecut holds a committed export, so None here claims there is no copy at "
            "all -- a different fact from a number, and the one `#187` forbids inventing")
        self.assertGreater(report["was"], 0)

    def test_both_entry_points_agree_about_the_same_source(self):
        """`#126`: one fact, one answer. These two disagreed when `#471` was written."""
        offline = opener_raising(OSError("offline"))
        singly = {s: ef.fetch_source(s, opener=offline)["was"]
                  for s in ef.source_states()}
        together = {r["source"]: r["was"] for r in ef.refresh_all(opener=offline)}
        self.assertEqual(singly, together)

    def test_a_source_with_no_file_on_disk_reports_None_not_zero(self):
        """The other half of `#187`: absent is not empty."""
        with mock.patch.object(ef, "_existing_row_count", return_value=None):
            report = ef.fetch_source("keeptradecut")
        self.assertIsNone(report["was"])


class TheReportNamesEverySourceNotOnlyTheOneThatWorks(WriteGuard):
    def test_refresh_all_reports_fetchable_and_not_alike(self):
        reports = ef.refresh_all(opener=opener_for(vendor_csv(rows=2)))
        named = {r["source"] for r in reports}
        self.assertEqual(set(data_merger.external_upload_targets()), named,
                         "a report that held only the sources that refreshed would tell the "
                         "owner his valuation is as fresh as the one line he can see")

    def test_every_row_of_the_report_carries_a_why_or_an_ok(self):
        for report in ef.refresh_all(opener=opener_raising(OSError("offline"))):
            with self.subTest(source=report["source"]):
                if not report["ok"]:
                    self.assertTrue(report["why"], "a failure with no reason")

    def test_a_successful_fetch_carries_an_empty_why_not_a_filler_one(self):
        with mock.patch.object(data_merger, "replace_external_export",
                               return_value="/tmp/x.csv") as writer:
            report = ef.fetch_source("dynastyprocess", opener=opener_for(vendor_csv(rows=5)))
        writer.assert_called_once()
        self.assertTrue(report["ok"])
        self.assertEqual("", report["why"])
        self.assertEqual(5, report["rows"])
        self.assertEqual("2026-12-25", report["source_date"])


class ItWritesThroughTheOneWriter(WriteGuard):
    """`#126` + `#412`: `replace_external_export` is atomic and knows the exact filename."""

    def test_the_fetch_hands_its_bytes_to_replace_external_export(self):
        with mock.patch.object(data_merger, "replace_external_export",
                               return_value="/tmp/x.csv") as writer:
            ef.fetch_source("dynastyprocess", opener=opener_for(vendor_csv(rows=2)))
        source, raw = writer.call_args[0]
        self.assertEqual("dynastyprocess", source)
        self.assertTrue(raw.startswith(b"name,position,team,"))

    def test_nothing_in_this_module_opens_a_file_for_writing(self):
        """The producer may not grow a second writer later (`#126`)."""
        import pathlib
        text = pathlib.Path(ef.__file__).read_text(encoding="utf-8")
        for forbidden in ("write_bytes", "write_text", 'open(', "os.replace"):
            if forbidden == 'open(':
                # reading an existing export is legitimate; writing is not
                for line in text.splitlines():
                    stripped = line.strip()
                    if "open(" in stripped and not stripped.startswith("#"):
                        self.assertNotIn('"w', stripped, f"a write mode in: {stripped}")
                        self.assertNotIn("'w", stripped, f"a write mode in: {stripped}")
                continue
            self.assertNotIn(forbidden, text,
                             f"{forbidden} is a second writer; replace_external_export is the "
                             f"one home, and it is the atomic one")


class TheSourceDateIsTheVendorsNewestNotOurs(WriteGuard):
    def test_a_mixed_date_export_reports_the_newest(self):
        raw = vendor_csv(rows=0).rstrip(b"\n") + (
            b"\nA,WR,SEA,24,2023,1,7,1,100,90,2026-11-01,1"
            b"\nB,RB,KC,25,2022,2,8,2,200,190,2026-12-25,2"
            b"\nC,TE,GB,26,2021,3,9,3,300,290,2026-06-30,3\n")
        with mock.patch.object(data_merger, "replace_external_export", return_value="/tmp/x"):
            report = ef.fetch_source("dynastyprocess", opener=opener_for(raw))
        self.assertEqual("2026-12-25", report["source_date"])

    def test_an_export_with_no_dates_reports_None_rather_than_today(self):
        raw = vendor_csv(rows=0).rstrip(b"\n") + (
            b"\nA,WR,SEA,24,2023,1,7,1,100,90,,1\n")
        with mock.patch.object(data_merger, "replace_external_export", return_value="/tmp/x"):
            report = ef.fetch_source("dynastyprocess", opener=opener_for(raw))
        self.assertIsNone(report["source_date"],
                          "stamping today's date on an undated export would claim a freshness "
                          "the vendor never asserted (`#56`)")


class NothingIdentifyingLeavesThisMachine(WriteGuard):
    """This app's standing rule: nothing about the owner reaches an outside service."""

    def test_the_agent_string_names_the_program_and_nothing_else(self):
        self.assertEqual("dynasty-front-office/1.0", ef.USER_AGENT)
        for leak in ("@", "sleeper", "league", "user", "sp-chocobo", "chocobo"):
            self.assertNotIn(leak, ef.USER_AGENT.lower())

    def test_the_request_carries_no_header_beyond_the_agent(self):
        seen = {}

        def _open(request, timeout=None):
            seen["headers"] = dict(request.headers)
            seen["url"] = request.full_url
            return _Response(vendor_csv(rows=2))

        with mock.patch.object(data_merger, "replace_external_export", return_value="/tmp/x"):
            ef.fetch_source("dynastyprocess", opener=_open)
        self.assertEqual({"User-agent": ef.USER_AGENT}, seen["headers"])
        self.assertTrue(seen["url"].startswith("https://"),
                        "a plaintext fetch of a valuation source is a tamperable one")


class KeepTradeCutsRefusalIsRecordedAsItsOwnNotOurs(WriteGuard):
    """`#471` corrected a claim that blamed this sandbox for KTC's own 403."""

    def test_the_reason_names_the_endpoint_and_robots_not_the_proxy(self):
        why = ef.WHY_NOT["keeptradecut"]
        self.assertIn("robots.txt", why)
        self.assertIn("403", why)
        self.assertNotIn("CONNECT tunnel", why,
                         "that phrasing attributed KTC's refusal to this environment's proxy; "
                         "the host is allowlisted and answers 200")
        self.assertNotIn("blocked from this environment", why)


if __name__ == "__main__":
    unittest.main()
