"""Where an uploaded file goes, and whether the page still decides it.

THE FIXTURES ARE REAL PDFs, built here rather than mocked. `upload_routing.decide` calls the
production parser, and three of its five destinations are reachable only through a PDF -- so a
test that patched `load_projection_file` out would assert the routing rule against a stub and
tell us nothing about the wiring (`#352`). `minimal_pdf` writes a one-page PDF whose extractable
text is exactly the lines given, and the Draft Sharks table layouts are reproduced from
data_merger's own regexes, so every decision below runs through the real sniffer and the real
parser.

Two things this cost, both recorded because they look like code defects and are not:
  - A team code must be spelled as the PDF spells it. `LVR`, not `LV` -- `TEAM_ALIASES` maps the
    first to the second on the way out, so a fixture written with the OUTPUT spelling fails the
    sniffer and reads exactly like a missing team.
  - A name with an apostrophe comes back from pypdf with a curly one, which is not what the
    parser's name detection sees. The fixtures use plain ASCII names.
"""

import tempfile
import unittest
from pathlib import Path

import data_merger
import ui_source
import upload_routing


def minimal_pdf(lines: list[str]) -> bytes:
    """A one-page PDF whose extractable text is exactly `lines`, one per line.

    Hand-assembled rather than written with a library: pypdf cannot author a content stream,
    and pulling in a PDF writer to test a routing rule would add a dependency to the suite for
    one fixture.
    """
    ops = "BT /F1 10 Tf 12 TL 40 750 Td\n"
    for line in lines:
        escaped = line.replace("\\", r"\\").replace("(", r"\(").replace(")", r"\)")
        ops += f"({escaped}) Tj T*\n"
    ops += "ET"
    stream = ops.encode("latin-1")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"
    xref_at = len(out)
    out += f"xref\n0 {len(objects) + 1}\n".encode() + b"0000000000 65535 f \n"
    for offset in offsets:
        out += f"{offset:010d} 00000 n \n".encode()
    out += (f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref_at}\n%%EOF\n").encode()
    return bytes(out)


# The Dynasty Rankings table, in the non-ADP layout: a block of "RK 1yr 3yr value" stat rows
# followed by a block of name / TEAMPOSn rows, both in the same order. Three rows, because
# _verify_block_alignment compares the two blocks' lengths and a single row would pass that
# check trivially.
RANKINGS_TABLE = [
    "RK PROJ 3YR VALUE",
    "1 285 812 9900", "2 240 700 8800", "3 210 640 7700",
    "Jamarr Chase", "CINWR1",
    "Bijan Robinson", "ATLRB1",
    "Brock Bowers", "LVRTE1",
]

FREE_AGENTS_TABLE = [
    "RK 3D Proj 3D ROS Ceiling 3D Value+",
    "Mine 1 18.4 220.1 26.2 9.5", "2 15.2 190.0 22.1 7.1", "Add 3 12.0 150.5 19.9 5.0",
    "Romeo Doubs", "GBWR",
    "Tyler Allgeier", "ATLRB",
    "Cade Otton", "TBTE",
]


class UploadRoutingFixtureTests(unittest.TestCase):
    """The fixtures themselves, asserted before anything is asserted ON them.

    `#401`'s lesson in miniature: a build is only as complete as the states its fixtures enter.
    If `minimal_pdf` silently stopped producing extractable text, every routing test below
    would still pass -- they would all route a REFERENCE decision and agree with each other --
    so the fixtures are checked against the production parser first.
    """

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def test_the_rankings_fixture_parses_as_rankings_through_the_real_parser(self):
        path = self.tmp / "ds_dynasty.pdf"
        path.write_bytes(minimal_pdf(["DRAFT SHARKS DYNASTY RANKINGS"] + RANKINGS_TABLE))
        frame, kind = data_merger.load_projection_file(path)
        self.assertEqual(kind, "rankings")
        self.assertEqual(len(frame), 3)
        self.assertEqual(list(frame["name"]), ["Jamarr Chase", "Bijan Robinson", "Brock Bowers"])
        # The alias applied on the way out -- the fixture says LVR and the frame says LV.
        self.assertEqual(list(frame["team"]), ["CIN", "ATL", "LV"])

    def test_the_free_agents_fixture_parses_as_free_agents_through_the_real_parser(self):
        path = self.tmp / "ds_fa.pdf"
        path.write_bytes(minimal_pdf(["FREE AGENT FINDER"] + FREE_AGENTS_TABLE))
        frame, kind = data_merger.load_projection_file(path)
        self.assertEqual(kind, "free_agents")
        self.assertEqual(len(frame), 3)


class EveryDestinationIsReachedForItsOwnReasonTests(unittest.TestCase):
    """All five destinations, each through the production parser, each carrying a reason."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def _pdf(self, name: str, lines: list[str]) -> Path:
        path = self.tmp / name
        path.write_bytes(minimal_pdf(lines))
        return path

    def test_a_dynasty_rankings_pdf_goes_to_the_shared_pool(self):
        decision = upload_routing.decide(
            self._pdf("d.pdf", ["DRAFT SHARKS DYNASTY RANKINGS"] + RANKINGS_TABLE))
        self.assertEqual(decision.destination, upload_routing.POOL_SHARED)
        self.assertEqual(decision.kind, "rankings")
        self.assertTrue(decision.lands_in_a_pool)
        self.assertEqual(upload_routing.destination_dir(decision),
                         data_merger.global_projections_dir())
        # The reason says WHY it is shared, not merely that it is.
        self.assertIn("scoring format", decision.reason)

    def test_a_rankings_csv_goes_to_the_shared_pool_without_any_pdf_text_to_read(self):
        """A CSV carries no title text, so the contradiction check cannot run on one -- and it
        must not be treated as a contradiction for lacking the evidence either way."""
        path = self.tmp / "ranks.csv"
        path.write_bytes(Path("data/baseline/rankings/dynasty_ppr_rankings.csv").read_bytes())
        decision = upload_routing.decide(path)
        self.assertEqual(decision.destination, upload_routing.POOL_SHARED)

    def test_a_free_agent_finder_pdf_goes_to_the_selected_leagues_own_pool(self):
        decision = upload_routing.decide(
            self._pdf("fa.pdf", ["FREE AGENT FINDER"] + FREE_AGENTS_TABLE), league_id="L7")
        self.assertEqual(decision.destination, upload_routing.POOL_LEAGUE)
        self.assertEqual(decision.league_id, "L7")
        self.assertEqual(upload_routing.destination_dir(decision),
                         data_merger.PROJECTIONS_DIR / "L7")
        self.assertIn("this league only", decision.reason)

    def test_a_free_agent_finder_pdf_with_no_league_selected_is_not_filed_anywhere(self):
        decision = upload_routing.decide(
            self._pdf("fa.pdf", ["FREE AGENT FINDER"] + FREE_AGENTS_TABLE), league_id=None)
        self.assertEqual(decision.destination, upload_routing.NEEDS_LEAGUE)
        self.assertFalse(decision.lands_in_a_pool)
        self.assertIsNone(upload_routing.destination_dir(decision))
        # It says what to DO, not just what went wrong.
        self.assertIn("select a league first", decision.reason)

    def test_a_rankings_table_whose_own_title_says_redraft_is_held_not_imported(self):
        decision = upload_routing.decide(
            self._pdf("r.pdf", ["DRAFT SHARKS REDRAFT RANKINGS > IDP"] + RANKINGS_TABLE))
        self.assertEqual(decision.destination, upload_routing.HELD)
        self.assertFalse(decision.lands_in_a_pool)
        self.assertIn("REDRAFT", decision.reason)
        # The evidence travels with the decision, both halves of it.
        self.assertIn("REDRAFT", decision.excerpt or "")
        self.assertIn("Jamarr Chase", decision.example_row or "")
        self.assertIn("rank=1", decision.example_row or "")

    def test_a_pdf_that_says_both_redraft_and_dynasty_is_not_held(self):
        """The contradiction is REDRAFT *without* DYNASTY. A page that names both is a dynasty
        export mentioning the other product, which is not evidence against its own table."""
        decision = upload_routing.decide(
            self._pdf("b.pdf", ["DYNASTY RANKINGS (not the REDRAFT board)"] + RANKINGS_TABLE))
        self.assertEqual(decision.destination, upload_routing.POOL_SHARED)

    def test_an_unsupported_suffix_becomes_reference_material_with_no_parse_attempted(self):
        path = self.tmp / "screenshot.png"
        path.write_bytes(b"\x89PNG\r\n\x1a\n not really a png")
        decision = upload_routing.decide(path)
        self.assertEqual(decision.destination, upload_routing.REFERENCE)
        self.assertIn("no parser was tried", decision.reason)

    def test_an_unparsable_file_carries_the_parsers_own_refusal_as_its_reason(self):
        """`#187`: the reason is the parser's own message, which names the format it refused to
        guess at. A generic "could not read that" cannot tell a user whether to re-export."""
        path = self.tmp / "garbage.csv"
        path.write_text("not,a,ranking\n1,2,3\n")
        decision = upload_routing.decide(path)
        self.assertEqual(decision.destination, upload_routing.REFERENCE)
        self.assertIn("no supported export parsed from it", decision.reason)
        self.assertGreater(len(decision.reason), len("no supported export parsed from it: "),
                           "the parser's own message was dropped, leaving a bare prefix")


class ADecisionCannotExistWithoutItsReasonTests(unittest.TestCase):
    """`#187`/`#368`, enforced at construction rather than hoped for at the call sites."""

    def test_a_blank_reason_is_refused(self):
        for blank in ("", "   ", "\n"):
            with self.subTest(blank=blank):
                with self.assertRaises(ValueError):
                    upload_routing.UploadDecision(
                        destination=upload_routing.POOL_SHARED, reason=blank)

    def test_an_unknown_destination_is_refused(self):
        with self.assertRaises(ValueError):
            upload_routing.UploadDecision(destination="somewhere_else", reason="a reason")

    def test_a_league_pool_decision_that_names_no_league_is_refused(self):
        """The one destination whose directory cannot be computed without another field. It
        used to be computable from session state at the call site; here, a decision that cannot
        say which league is not a decision."""
        with self.assertRaises(ValueError):
            upload_routing.UploadDecision(
                destination=upload_routing.POOL_LEAGUE, reason="a reason", league_id=None)

    def test_every_destination_constant_is_in_the_exhaustive_tuple(self):
        named = {value for name, value in vars(upload_routing).items()
                 if name.isupper() and isinstance(value, str)
                 and value in upload_routing.DESTINATIONS}
        self.assertEqual(named, set(upload_routing.DESTINATIONS),
                         "a destination constant exists that DESTINATIONS does not list, so a "
                         "decision could be built that no page branches on")


class DecideReadsAndApplyWritesTests(unittest.TestCase):
    """The split that lets a page show where a file is about to go before it goes there."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.staged = self.tmp / "ds_dynasty.pdf"
        self.staged.write_bytes(minimal_pdf(["DRAFT SHARKS DYNASTY RANKINGS"] + RANKINGS_TABLE))

    def test_decide_moves_nothing(self):
        before = self.staged.read_bytes()
        upload_routing.decide(self.staged)
        self.assertTrue(self.staged.exists(), "decide() consumed the file it was asked about")
        self.assertEqual(self.staged.read_bytes(), before)

    def test_apply_moves_a_pooled_file_and_returns_where_it_landed(self):
        decision = upload_routing.UploadDecision(
            destination=upload_routing.POOL_LEAGUE, reason="a reason", league_id="TESTL",
            kind="free_agents")
        # Routed under the test's own tree, so the repo's real pools are never written to.
        original = data_merger.PROJECTIONS_DIR
        try:
            data_merger.PROJECTIONS_DIR = self.tmp / "pools"
            landed = upload_routing.apply(decision, self.staged)
        finally:
            data_merger.PROJECTIONS_DIR = original
        self.assertIsNotNone(landed)
        self.assertTrue(landed.exists())
        self.assertEqual(landed.parent.name, "TESTL")
        self.assertFalse(self.staged.exists(), "the staged copy was left behind as a duplicate")

    def test_apply_leaves_a_held_file_exactly_where_it_was(self):
        """A held file is waiting for a judgment. Moving it would pre-empt the judgment and
        deleting it would make the judgment impossible."""
        decision = upload_routing.UploadDecision(
            destination=upload_routing.HELD, reason="a reason", kind="rankings")
        self.assertIsNone(upload_routing.apply(decision, self.staged))
        self.assertTrue(self.staged.exists())

    def test_apply_leaves_a_reference_file_for_the_attachment_store_to_take(self):
        decision = upload_routing.UploadDecision(
            destination=upload_routing.REFERENCE, reason="a reason")
        self.assertIsNone(upload_routing.apply(decision, self.staged))
        self.assertTrue(self.staged.exists())


class StagingAnUploadedFileTests(unittest.TestCase):
    """`#412`: a multipart filename is whatever the client sends, and `stage` is the only thing
    standing between it and the filesystem.

    TESTED HERE, NOT AT THE ROUTE, and the reason is worth recording. A first version of this
    lived in `test_server_uploads` and POSTed hostile filenames through the real route -- and it
    SURVIVED the mutation that removed the protection. The escape happened, and then `apply()`
    moved the escaped file into the pool, so by the time the assertion looked for it at the
    escaped path there was nothing there. The route could not observe its own vulnerability;
    the function that holds the guard can.
    """

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self._saved = data_merger.PROJECTIONS_DIR
        data_merger.PROJECTIONS_DIR = self.tmp / "projections"

    def tearDown(self):
        data_merger.PROJECTIONS_DIR = self._saved

    def test_a_staged_file_always_lands_inside_the_staging_directory(self):
        """The hostile names arrive INTACT -- verified against Starlette's own parser, which does
        not sanitise them -- so this is the only place they are stopped. `/etc/...` is in the set
        because `Path(a) / "/abs"` discards the left side entirely, and this container runs as
        root: without the basename reduction that write succeeds."""
        staging = upload_routing.staging_dir().resolve()
        for hostile in ("../../escaped.csv", "/etc/escaped.csv", "../escaped.csv",
                        "a/b/escaped.csv", "..\\escaped.csv"):
            with self.subTest(filename=hostile):
                landed = upload_routing.stage(hostile, b"name,rank\nA,1\n").resolve()
                self.assertEqual(staging, landed.parent,
                                 f"{hostile!r} staged to {landed}, outside {staging}")
                self.assertTrue(landed.exists())

    def test_staging_keeps_an_ordinary_name_exactly(self):
        """The reduction must not mangle a normal filename -- a guard that broke the common case
        to stop the hostile one would be traded, not won."""
        landed = upload_routing.stage("Dynasty Rankings (PPR).pdf", b"%PDF-1.4")
        self.assertEqual("Dynasty Rankings (PPR).pdf", landed.name)

    def test_discard_removes_a_staged_file(self):
        landed = upload_routing.stage("gone.csv", b"name\nA\n")
        self.assertTrue(landed.exists())
        upload_routing.discard(landed)
        self.assertFalse(landed.exists())


class ResolvingAHeldFileTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.staged = self.tmp / "ds_redraft.pdf"
        self.staged.write_bytes(minimal_pdf(["DRAFT SHARKS REDRAFT RANKINGS"] + RANKINGS_TABLE))
        self.held = upload_routing.decide(self.staged)
        self.assertEqual(self.held.destination, upload_routing.HELD)

    def test_accepting_a_held_file_records_who_decided(self):
        """The two resolutions are not equivalent evidence. A page that reported only
        "imported" could not afterwards tell a person's judgment from a Moderator's."""
        by_person = upload_routing.accept_held(self.held, decided_by="you")
        by_model = upload_routing.accept_held(self.held, decided_by="the Moderator")
        self.assertEqual(by_person.destination, upload_routing.POOL_SHARED)
        self.assertIn("you", by_person.reason)
        self.assertIn("the Moderator", by_model.reason)
        self.assertNotEqual(by_person.reason, by_model.reason)

    def test_an_accepted_file_stops_carrying_the_evidence_for_a_question_it_answered(self):
        accepted = upload_routing.accept_held(self.held, decided_by="you")
        self.assertIsNone(accepted.excerpt)
        self.assertIsNone(accepted.example_row)

    def test_only_a_held_decision_can_be_accepted_or_corrected(self):
        pooled = upload_routing.UploadDecision(
            destination=upload_routing.POOL_SHARED, reason="a reason")
        with self.assertRaises(ValueError):
            upload_routing.accept_held(pooled, decided_by="you")
        with self.assertRaises(ValueError):
            upload_routing.apply_corrected(pooled, self.staged, decided_by="you")

    def test_a_corrected_file_keeps_the_identity_columns_and_drops_the_projections(self):
        # ONE REDIRECT, and the shared pool follows it now (`#432`).
        original = data_merger.PROJECTIONS_DIR
        try:
            data_merger.PROJECTIONS_DIR = self.tmp / "pools"
            landed = upload_routing.apply_corrected(
                self.held, self.staged, decided_by="the Moderator")
        finally:
            data_merger.PROJECTIONS_DIR = original
        self.assertTrue(str(landed).startswith(str(self.tmp)),
                        f"the corrected file landed outside the test's tree, at {landed}")
        self.assertTrue(landed.name.endswith(upload_routing.CORRECTED_SUFFIX))
        import pandas as pd
        frame = pd.read_csv(landed)
        self.assertIn("name", frame.columns)
        self.assertIn("trade_value", frame.columns)
        # The columns whose MEANING was in question are gone, and nothing stands in for them.
        self.assertNotIn("projection", frame.columns)
        self.assertNotIn("proj_3yr", frame.columns)
        self.assertFalse(self.staged.exists(),
                         "the original PDF survived, so a reload would re-derive the labels "
                         "this correction just rejected")

    def test_a_held_record_rebuilds_with_this_modules_reason_not_a_stored_one(self):
        """A surface parks plain data while it waits. If the stored record carried the reason,
        a rule change would leave old records explaining themselves by the old rule."""
        record = {"kind": "rankings", "excerpt": "...REDRAFT...", "example_row": "someone (X Y)",
                  "reason": "a reason from six months ago"}
        rebuilt = upload_routing.held_from_record(record)
        self.assertEqual(rebuilt.destination, upload_routing.HELD)
        self.assertEqual(rebuilt.reason, upload_routing.REASON_CONTRADICTS_ITSELF)
        self.assertNotIn("six months ago", rebuilt.reason)
        self.assertEqual(rebuilt.kind, "rankings")


class TheRenderLayerNoLongerDecidesTests(unittest.TestCase):
    """`#338`, as a scan of the whole UI surface rather than of one file (`#390`).

    Every needle here was IN `app.py` before `#411` and is the signature of a decision, not of
    a placement: reading a PDF's own title text, calling the parser, naming a staging path,
    spelling the corrected-CSV suffix. A page may branch on a destination; it may not work one
    out.
    """

    def test_the_ui_does_not_read_a_pdfs_own_title_text_to_route_it(self):
        surface = ui_source.text()
        self.assertNotIn("REDRAFT", surface)
        self.assertNotIn("DYNASTY\"", surface)

    def test_the_ui_does_not_call_the_projection_parser(self):
        self.assertNotIn("load_projection_file", ui_source.text())

    def test_the_ui_does_not_name_the_staging_directory_or_the_corrected_suffix(self):
        surface = ui_source.text()
        self.assertNotIn("_staging", surface)
        self.assertNotIn(upload_routing.CORRECTED_SUFFIX, surface)

    def test_the_upload_page_asks_the_producer_where_each_file_goes(self):
        """The positive direction. `#390`'s own lesson is that an assertNotIn passes forever
        once the code it policed moves away, so the absences above are paired with a presence:
        the page must actually be calling `decide`."""
        unit = ui_source.unit_containing("upload_routing.decide(")
        self.assertIn("upload_routing.decide(", unit)
        for destination in ("NEEDS_LEAGUE", "HELD", "REFERENCE"):
            self.assertIn(f"upload_routing.{destination}", unit,
                          f"the page never branches on {destination}, so files routed there "
                          "fall through to whatever the else arm does")

    def test_the_page_prints_the_producers_reason_rather_than_its_own(self):
        """Tied to the ARM, not to the unit. A first version of this asserted only that
        `decision.reason` appeared somewhere in the unit -- and it survived a mutation that
        replaced the pooled-success message with the page's own prose, because the
        NEEDS_LEAGUE branch mentions `decision.reason` too and kept the assertion green. An
        assertion that any one branch can satisfy for all of them is not a guard (`#352`)."""
        unit = ui_source.unit_containing("upload_routing.decide(")
        anchor = "_landed = upload_routing.apply(decision, staging_path)"
        self.assertIn(anchor, unit, "the deterministic pool arm is gone or was renamed")
        arm = unit[unit.index(anchor):][:500]
        self.assertIn("decision.reason", arm,
                      "the page reports a pooled file without the producer's reason, so it is "
                      "back to spelling the destination itself")

    def test_the_page_does_not_spell_a_destination_in_its_own_words(self):
        """The prose `#411` removed, named so it cannot quietly return. These two strings were
        the page's own answer to "where did this go" -- a second home for a fact the decision
        already carries (`#126`)."""
        surface = ui_source.text()
        self.assertNotIn("the shared pool (applies to any league using this format)", surface)
        self.assertNotIn("this league only (roster-specific)", surface)
        self.assertNotIn("location_label", surface)


class RoutingVocabularyHasOneHomeTests(unittest.TestCase):
    """`#126`. The pool paths and the relpath spelling moved out of `app.py`; nothing may keep
    a second copy of either."""

    def test_the_pool_relpath_spelling_lives_only_in_the_producer(self):
        self.assertNotIn("def _pool_relpath", ui_source.text())
        self.assertTrue(callable(upload_routing.pool_relpath))

    def test_the_league_pool_path_lives_only_in_the_producer(self):
        self.assertNotIn("def league_projections_dir", ui_source.text())
        self.assertEqual(upload_routing.league_projections_dir("X"),
                         data_merger.PROJECTIONS_DIR / "X")

    def test_every_kind_the_sniffer_can_return_has_a_label(self):
        """A page says what it recognised, so an unlabeled kind would have it printing
        `free_agents` at a person. Derived from the sniffer's own returns rather than from a
        second list that could fall behind it."""
        import re
        source = Path("data_merger.py").read_text()
        body = source[source.index("def _sniff_pdf_kind_from_text"):]
        body = body[:body.index("\ndef ", 1)]
        returned = set(re.findall(r'return "([a-z_]+)"', body))
        self.assertTrue(returned, "the sniffer's returns could not be read")
        # league_analyzer is sniffed and then REFUSED by the parser, so it never reaches a
        # decision -- it is excluded here deliberately, not forgotten.
        for kind in returned - {"league_analyzer"}:
            with self.subTest(kind=kind):
                self.assertIn(kind, upload_routing.KIND_LABELS,
                              f"the sniffer can return {kind!r} and no page knows what to "
                              "call it")


class WHAT_IS_STILL_WAITING_IsReadOffTheFilesThemselves(unittest.TestCase):
    """`#431`. A held file is reported once, in the response to the upload that produced it, and
    after that it exists only as bytes in a staging directory nothing else reads.

    THE FILE IS THE RECORD. `staged_rows` re-runs `decide` on each staged file rather than
    reading a sidecar written at upload time, and that is the design decision these tests
    defend: a remembered reason is a second home for a fact the file already carries (`#126`),
    and it is the one that goes stale -- a file whose contents changed, or a routing rule that
    changed under it, would leave the note describing a judgement nobody would make today.
    """

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self._saved = data_merger.PROJECTIONS_DIR
        data_merger.PROJECTIONS_DIR = self.tmp / "projections"

    def tearDown(self):
        data_merger.PROJECTIONS_DIR = self._saved

    def _held_pdf(self) -> bytes:
        """A Draft Sharks RANKINGS table under a REDRAFT title: the one outcome this project
        refuses to guess at, and the reason the panel exists at all."""
        return minimal_pdf(["DRAFT SHARKS REDRAFT RANKINGS"] + RANKINGS_TABLE)

    def test_an_empty_staging_directory_reports_nothing_rather_than_failing(self):
        """Including the case where it has never been created. The common state of this
        directory is ABSENT, so a reader that needed it to exist would raise on most machines
        on most days."""
        self.assertFalse(upload_routing.staging_dir().exists())
        self.assertEqual([], upload_routing.staged_rows())
        upload_routing.staging_dir().mkdir(parents=True)
        self.assertEqual([], upload_routing.staged_rows())

    def test_a_held_file_is_reported_with_the_SAME_reason_the_upload_gave(self):
        """Not a paraphrase and not a stored copy: `decide`'s own sentence, which is what the
        upload response printed, so the two surfaces cannot drift (`#126`)."""
        staged = upload_routing.stage("ds_redraft.pdf", self._held_pdf())
        at_upload = upload_routing.decide(staged)
        self.assertEqual(upload_routing.HELD, at_upload.destination)

        rows = upload_routing.staged_rows()
        self.assertEqual(1, len(rows), f"one file is staged and {len(rows)} were reported")
        self.assertEqual("ds_redraft.pdf", rows[0]["name"])
        self.assertEqual(upload_routing.HELD, rows[0]["destination"])
        self.assertEqual(at_upload.reason, rows[0]["reason"])

    def test_the_reason_is_RE_DERIVED_so_a_changed_file_changes_its_answer(self):
        """The claim the whole design rests on. If `staged_rows` ever reads a note written at
        upload time instead of the file, this is what breaks: the same path, different bytes,
        and the panel still reporting the old judgement.

        Nothing in production replaces a staged file in place -- this writes one to OBSERVE the
        re-derivation, because a cached reason and a derived one are identical until the
        source moves under them."""
        path = upload_routing.stage("maybe.pdf", self._held_pdf())
        before = upload_routing.staged_rows()[0]
        self.assertEqual(upload_routing.HELD, before["destination"])

        path.write_bytes(minimal_pdf(["DRAFT SHARKS DYNASTY RANKINGS"] + RANKINGS_TABLE))
        after = upload_routing.staged_rows()[0]
        self.assertEqual("maybe.pdf", after["name"])
        self.assertNotEqual(upload_routing.HELD, after["destination"],
                            "the file no longer says REDRAFT and it is still reported as held, "
                            "so this reason was remembered rather than re-derived")
        self.assertNotEqual(before["reason"], after["reason"])

    def test_a_file_that_cannot_be_PARSED_still_says_why_it_is_there(self):
        """`#187`. A file that defeats every sniffer is the MOST interesting thing in this
        directory, not the least -- dropping it would leave a person with bytes on disk and no
        account of them.

        IT IS REPORTED AS REFERENCE, NOT AS HELD, and that is `decide`'s judgement rather than
        this function's. A first version of this test asserted HELD on the reasoning that an
        unreadable file needs a person; production disagrees and is right: HELD means a file
        whose own contents CONTRADICT each other, which needs a judgement nobody but the owner
        can make, while a file nothing recognises is simply kept as reference material. The
        distinction is on the upload panel in those words, and conflating the two here would
        have made this test the thing that was wrong."""
        upload_routing.stage("truncated.pdf", b"%PDF-1.4\nnot actually a pdf")
        rows = upload_routing.staged_rows()
        self.assertEqual(1, len(rows), "an unreadable file was dropped from the list")
        self.assertEqual("truncated.pdf", rows[0]["name"])
        self.assertTrue(rows[0]["reason"].strip(), "the row carries a blank reason")
        self.assertIn("truncated.pdf", rows[0]["reason"],
                      "the reason does not say which file it is about")

    def test_a_file_that_makes_DECIDE_ITSELF_raise_is_reported_rather_than_lost(self):
        """The branch that exists for the case `decide` does not handle. One unreadable entry
        must not take the whole panel down with it, and it must not vanish quietly either --
        both outcomes end with a person holding bytes nobody will account for.

        `decide` is forced to raise here because nothing in the fixtures can make it: it absorbs
        a broken PDF into REFERENCE (above). A defensive branch with no way to reach it is a
        branch nobody has ever run (`#352`)."""
        upload_routing.stage("fine.pdf", self._held_pdf())
        real = upload_routing.decide

        def boom(path):
            if path.name == "fine.pdf":
                raise RuntimeError("the disk went away")
            return real(path)

        upload_routing.decide = boom
        try:
            rows = upload_routing.staged_rows()
        finally:
            upload_routing.decide = real
        self.assertEqual(1, len(rows), "the row was dropped when decide raised")
        self.assertEqual(upload_routing.HELD, rows[0]["destination"],
                         "a file nothing could read was reported as safe to import")
        self.assertIn("RuntimeError", rows[0]["reason"],
                      f"the reason does not name what went wrong: {rows[0]['reason']!r}")

    def test_rows_arrive_in_a_stable_order_and_skip_what_is_not_a_file(self):
        """A panel that reshuffled between refreshes would make a reader re-read it every time.
        `iterdir` is arbitrary order; the sort is what makes the page stable."""
        for name in ("c.pdf", "a.pdf", "b.pdf"):
            upload_routing.stage(name, self._held_pdf())
        (upload_routing.staging_dir() / "subdir").mkdir()
        self.assertEqual(["a.pdf", "b.pdf", "c.pdf"],
                         [r["name"] for r in upload_routing.staged_rows()])

    def test_a_file_that_routes_cleanly_is_reported_as_waiting_not_as_held(self):
        """Staging holds more than the held case: `apply` moves a POOLED file out and leaves
        REFERENCE material behind, so a row has to be able to say something other than held or
        the panel would mislabel every attachment sitting there."""
        upload_routing.stage("notes.txt", b"just some notes\n")
        rows = upload_routing.staged_rows()
        self.assertEqual(1, len(rows))
        self.assertNotEqual(upload_routing.HELD, rows[0]["destination"],
                            "plain reference material is being reported as held")
        self.assertTrue(rows[0]["reason"].strip())


class ONLYTheProducerPutsAFileIntoStaging(unittest.TestCase):
    """`#433`. `stage` exists so that a surface does not touch the filesystem itself, and it
    holds one guard: the filename is reduced to its basename, because an uploaded filename is
    whatever the client sends.

    `server.py` went through it. `app.py` did not -- it did the mkdir, the join and the write
    itself, and its join was `staging_dir / uploaded.name` with no reduction. So a guard with
    two callers was used by one of them.

    MEASURED, four hostile names, the Streamlit path reproduced line for line:

        ../../escaped.csv   app.py: ESCAPES -> /tmp/.../escaped.csv       stage(): inside
        /etc/escaped.csv    app.py: ESCAPES -> /etc/escaped.csv           stage(): inside
        ../escaped.csv      app.py: ESCAPES                               stage(): inside
        a/b/escaped.csv     app.py: ESCAPES                               stage(): inside

    WHAT THIS DOES NOT CLAIM: that Streamlit hands `app.py` such a name. That is a property of
    a third-party uploader, it is not checked or pinned anywhere here, and it can change under
    a version bump. `#412` established that Starlette's parser does NOT sanitise; nothing
    establishes the same either way for Streamlit, and a surface whose safety rests on an
    unexamined library behaviour is the defect, whether or not it is reachable today.
    """

    @staticmethod
    def _production_sources():
        """Every production module's source, with the UI surface read through `ui_source`.

        NOT `app.py` OFF DISK (`#390`). A test that reads that file stops covering anything the
        moment a view is extracted from it, and `ui_source.units()` is the one home for "the UI
        surface, per file" -- which is also what this scan needs, since it reports line numbers.
        `test_ui_source` enforces this and caught the first version of this guard doing exactly
        what it forbids.
        """
        import ui_source
        sources = dict(ui_source.units())
        for path in sorted(Path(__file__).parent.glob("*.py")):
            if path.name in sources or path.name == "upload_routing.py":
                continue
            if path.name.startswith(("test_", "run_", "compare_")):
                continue
            try:
                sources[path.name] = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
        return sources

    def _staging_calls_outside_the_producer(self):
        """Every `staging_dir()` call outside the producer, with whether it is BOUND to a name.

        Binding it is the tell. A module that only wants to SHOW the path passes the call
        straight into `str()` or an f-string -- `server.py:1159` does exactly that. A module
        that binds it to a name is about to build a path inside it, which is the producer's job.
        """
        import ast
        bound, shown = [], []
        for name, source in sorted(self._production_sources().items()):
            try:
                tree = ast.parse(source, name)
            except SyntaxError:
                continue
            for node in ast.walk(tree):
                if isinstance(node, ast.Assign):
                    for call in ast.walk(node.value):
                        if (isinstance(call, ast.Call)
                                and isinstance(call.func, ast.Attribute)
                                and call.func.attr == "staging_dir"):
                            bound.append(f"{name}:{node.lineno}")
                if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                        and node.func.attr == "staging_dir"):
                    shown.append(f"{name}:{node.lineno}")
        return bound, shown

    def test_no_surface_binds_the_staging_directory_to_a_name(self):
        bound, shown = self._staging_calls_outside_the_producer()
        self.assertEqual(bound, [],
                         "these surfaces bind the staging directory to a name, which means "
                         "they are about to build a path inside it:\n  " + "\n  ".join(bound) +
                         "\n\nCall `upload_routing.stage(filename, data)` instead -- it holds "
                         "the basename reduction, and a filename from an upload is whatever "
                         "the client sent (`#412`, `#433`).")
        self.assertTrue(shown, "no module outside the producer mentions the staging directory "
                               "at all, so this guard is checking nothing; re-point it rather "
                               "than deleting it")

    def test_the_streamlit_surface_goes_through_the_producer(self):
        """The positive half. Forbidding the old shape proves nothing if the new one is simply
        absent -- the UI could have stopped staging uploads altogether."""
        import ast
        unit = ui_source.unit_containing("upload_routing.decide(")
        staged = [n for n in ast.walk(ast.parse(unit))
                  if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                  and n.func.attr == "stage"
                  and getattr(n.func.value, "id", None) == "upload_routing"]
        self.assertTrue(staged, "the UI surface no longer stages an upload through "
                                "`upload_routing.stage`")

    def test_the_reduction_holds_for_every_name_app_py_used_to_pass_through(self):
        """The behaviour, not the shape. `stage` is asked the same four questions the Streamlit
        path answered wrongly, and the staging directory is the one this test redirects --
        which is only reliable since `#432`."""
        tmp = Path(tempfile.mkdtemp())
        saved = data_merger.PROJECTIONS_DIR
        try:
            data_merger.PROJECTIONS_DIR = tmp / "projections"
            staging = upload_routing.staging_dir().resolve()
            for hostile in ("../../escaped.csv", "/etc/escaped.csv", "../escaped.csv",
                            "a/b/escaped.csv"):
                with self.subTest(filename=hostile):
                    unguarded = (upload_routing.staging_dir() / hostile).resolve()
                    self.assertNotEqual(staging, unguarded.parent,
                                        f"{hostile!r} does not escape an unguarded join, so "
                                        "this arm proves nothing about the guard")
                    landed = upload_routing.stage(hostile, b"name,rank\nA,1\n").resolve()
                    self.assertEqual(staging, landed.parent,
                                     f"{hostile!r} staged to {landed}, outside {staging}")
        finally:
            data_merger.PROJECTIONS_DIR = saved


if __name__ == "__main__":
    unittest.main()
