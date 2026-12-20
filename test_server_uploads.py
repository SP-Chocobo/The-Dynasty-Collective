"""The served upload routes: where each file goes, and what the page says about it.

THE WRITE PATHS ARE REDIRECTED IN setUp, AND THAT IS NOT HOUSEKEEPING. `/external-source`
overwrites the EXACT tracked filename `data_merger.external_upload_targets` names -- those are
committed baseline exports -- and this repo's mandated staging is `git add -A`
(`close-register-item` forbids naming files, because naming them produced a broken commit three
times). So a test here that forgot to redirect `BASELINE_DIR` would overwrite a committed
baseline with fixture bytes AND have the next commit carry it. Every redirect is restored in
`tearDown`, and `test_the_committed_baseline_exports_are_untouched` checks the real files
afterwards rather than trusting that.

The PDF fixtures are built the same way `test_upload_routing` builds them, and for the same
reason: three of the producer's five destinations are reachable only through a real PDF, so a
stubbed parser would test the route against a fiction (`#352`).
"""

import json
import shutil
import tempfile
import unittest
from pathlib import Path

import attachments
import data_merger as dm
import upload_batches
import upload_routing as ur
from test_upload_routing import FREE_AGENTS_TABLE, RANKINGS_TABLE, minimal_pdf

ROOT = Path(__file__).resolve().parent

#: The committed exports `/external-source` can overwrite. Read before and after, by content, so
#: a test that escapes its temp directory is caught by the thing it would damage.
TRACKED_EXPORTS = tuple(
    ROOT / "data" / "baseline" / "external" / source / filename
    for source, filename in dm.external_upload_targets().items())


class ServedUploadRouteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from starlette.testclient import TestClient
        import server
        cls.server = server
        cls.client = TestClient(server.app)
        #: Checksums of the real exports, taken ONCE before anything is redirected.
        cls.baseline_bytes = {p: p.read_bytes() for p in TRACKED_EXPORTS if p.exists()}
        assert cls.baseline_bytes, "no tracked external export found; this guard would be vacuous"

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        # TWO ROOTS, AND EVERYTHING UNDER THEM FOLLOWS (`#432`). This used to redirect three
        # names and re-derive one of them by hand -- `dm.GLOBAL_PROJECTIONS_DIR =
        # dm.PROJECTIONS_DIR / "_global"` -- which was a second copy of `data_merger`'s own
        # derivation, in a test, where nothing would hold it to the original.
        self._saved = {
            "PROJECTIONS_DIR": dm.PROJECTIONS_DIR,
            "BASELINE_DIR": dm.BASELINE_DIR,
        }
        dm.PROJECTIONS_DIR = self.tmp / "projections"
        dm.BASELINE_DIR = self.tmp / "baseline"
        self._batches = upload_batches.BATCHES_PATH
        self._att_dir = attachments.ATTACHMENTS_DIR
        upload_batches.BATCHES_PATH = self.tmp / "_uploads.json"
        attachments.ATTACHMENTS_DIR = self.tmp / "attachments"

    def tearDown(self):
        for name, value in self._saved.items():
            setattr(dm, name, value)
        upload_batches.BATCHES_PATH = self._batches
        attachments.ATTACHMENTS_DIR = self._att_dir
        shutil.rmtree(self.tmp, ignore_errors=True)

    # -- helpers ------------------------------------------------------------------------
    def _upload(self, files, token=True, **fields):
        data = dict(fields)
        if token:
            data["csrf"] = self.server.CSRF
        return self.client.post("/upload", data=data, files=files, follow_redirects=False)

    def _external(self, source, body, filename="whatever.csv", token=True):
        data = {"source": source}
        if token:
            data["csrf"] = self.server.CSRF
        return self.client.post("/external-source", data=data,
                                files=[("file", (filename, body, "text/csv"))],
                                follow_redirects=False)

    @staticmethod
    def _dynasty_pdf():
        return minimal_pdf(["DRAFT SHARKS DYNASTY RANKINGS"] + RANKINGS_TABLE)

    @staticmethod
    def _redraft_pdf():
        return minimal_pdf(["DRAFT SHARKS REDRAFT RANKINGS"] + RANKINGS_TABLE)

    @staticmethod
    def _free_agents_pdf():
        return minimal_pdf(["FREE AGENT FINDER"] + FREE_AGENTS_TABLE)

    # -- the token ----------------------------------------------------------------------
    def test_neither_route_accepts_a_form_without_this_servers_token(self):
        for call in (lambda: self._upload([("files", ("r.csv", b"name\nX\n", "text/csv"))], token=False),
                     lambda: self._external("keeptradecut", b"name,value\nA,1\n", token=False)):
            with self.subTest():
                self.assertEqual(403, call().status_code)

    def test_an_upload_with_no_file_is_refused_rather_than_reported_as_done(self):
        self.assertEqual(400, self._upload([]).status_code)

    # -- routing, through the real producer ----------------------------------------------
    def test_a_dynasty_rankings_pdf_lands_in_the_shared_pool(self):
        r = self._upload([("files", ("dynasty.pdf", self._dynasty_pdf(), "application/pdf"))])
        self.assertEqual(200, r.status_code)
        self.assertEqual(["dynasty.pdf"],
                         sorted(p.name for p in dm.global_projections_dir().glob("*")))

    def test_a_free_agent_export_with_no_league_is_reported_not_filed(self):
        """The producer's NEEDS_LEAGUE, surfaced. The file is neither imported into a pool it
        does not belong in nor deleted -- the owner just uploaded it."""
        r = self._upload([("files", ("fa.pdf", self._free_agents_pdf(), "application/pdf"))])
        self.assertEqual(200, r.status_code)
        self.assertIn("not filed", r.text)
        self.assertIn("select a league first", r.text)
        self.assertFalse(list(dm.global_projections_dir().glob("*"))
                         if dm.global_projections_dir().exists() else [])
        self.assertEqual(["fa.pdf"], sorted(p.name for p in ur.staging_dir().glob("*")))

    def test_a_redraft_titled_board_is_HELD_and_never_imported(self):
        """THE ONE THAT MATTERS. A table that parses as Dynasty Rankings while its own first
        page says REDRAFT must not reach the pool on this surface, and must not be guessed at:
        there are no API keys here to ask a Moderator with."""
        r = self._upload([("files", ("redraft.pdf", self._redraft_pdf(), "application/pdf"))])
        self.assertEqual(200, r.status_code)
        self.assertIn("HELD", r.text)
        self.assertIn("REDRAFT", r.text)
        self.assertFalse(list(dm.global_projections_dir().glob("*"))
                         if dm.global_projections_dir().exists() else [],
                         "a redraft-titled board reached the dynasty pool")
        self.assertEqual(["redraft.pdf"], sorted(p.name for p in ur.staging_dir().glob("*")),
                         "the held file was deleted; the judgment it is waiting for is now "
                         "impossible")

    def test_the_held_report_says_what_to_do_and_why_nobody_was_asked(self):
        r = self._upload([("files", ("redraft.pdf", self._redraft_pdf(), "application/pdf"))])
        self.assertIn("what to do about a held file", r.text)
        self.assertIn("app.py", r.text)

    def test_an_unrecognised_file_is_kept_as_reference_material(self):
        r = self._upload([("files", ("shot.png", b"\x89PNG\r\n\x1a\n not really", "image/png"))])
        self.assertEqual(200, r.status_code)
        self.assertIn("reference material", r.text)
        self.assertIn("shot.png", [p.name for p in attachments.ATTACHMENTS_DIR.glob("*")])

    def test_one_post_can_carry_several_files_and_each_gets_its_own_verdict(self):
        """A batch of four, one per destination. The page must not collapse them into a single
        outcome -- `#409`'s empty-state defect in another shape."""
        r = self._upload([
            ("files", ("dynasty.pdf", self._dynasty_pdf(), "application/pdf")),
            ("files", ("redraft.pdf", self._redraft_pdf(), "application/pdf")),
            ("files", ("fa.pdf", self._free_agents_pdf(), "application/pdf")),
            ("files", ("shot.png", b"\x89PNG\r\n\x1a\n nope", "image/png")),
        ])
        self.assertEqual(200, r.status_code)
        for name in ("dynasty.pdf", "redraft.pdf", "fa.pdf", "shot.png"):
            self.assertIn(name, r.text)
        self.assertIn("4 file(s) received", r.text)

    def test_the_page_prints_the_producers_own_reason_for_each_file(self):
        """`#338`: the receipt places `decision.reason`, it does not compose a sentence of its
        own. Checked by taking the producer's reason and finding it on the page."""
        import html as _html
        decided = ur.decide(self._staged("redraft.pdf", self._redraft_pdf()))
        r = self._upload([("files", ("redraft.pdf", self._redraft_pdf(), "application/pdf"))])
        self.assertIn(_html.escape(decided.reason), r.text)

    def _staged(self, name, body):
        path = self.tmp / name
        path.write_bytes(body)
        return path

    def test_only_pooled_files_are_recorded_in_an_upload_batch(self):
        """Reference material and held files do not feed precedence, so a batch naming them
        would claim a scope it does not have."""
        self._upload([
            ("files", ("dynasty.pdf", self._dynasty_pdf(), "application/pdf")),
            ("files", ("redraft.pdf", self._redraft_pdf(), "application/pdf")),
            ("files", ("shot.png", b"\x89PNG\r\n\x1a\n nope", "image/png")),
        ])
        recorded = json.loads(upload_batches.BATCHES_PATH.read_text())
        named = [f for batch in recorded for f in batch.get("files", [])]
        self.assertTrue(any("dynasty.pdf" in f for f in named))
        self.assertFalse(any("redraft.pdf" in f for f in named))
        self.assertFalse(any("shot.png" in f for f in named))

    # -- the external source refresh -------------------------------------------------------
    def test_an_unknown_source_is_refused_by_name(self):
        r = self._external("totally-not-a-source", b"name,value\nA,1\n")
        self.assertEqual(400, r.status_code)
        for known in dm.external_upload_targets():
            self.assertIn(known, r.text)

    def test_a_csv_without_a_name_column_is_refused_with_the_producers_reason(self):
        r = self._external("keeptradecut", b"player,rank\nA,1\n")
        self.assertEqual(400, r.status_code)
        # The page escapes the apostrophe in "name", so the needle is the clause around it
        # rather than the quoted word -- asserting the unescaped form passed nothing and failed
        # on a page that was already correct.
        self.assertIn("column every external source must carry", r.text)
        self.assertIn("player, rank", r.text)   # it names what the file DID carry

    def test_a_good_export_is_saved_under_the_TARGET_filename_not_the_uploaded_one(self):
        """THE WHOLE REASON THE SOURCE IS PICKED FROM A LIST. `load_external_values` never
        dedupes within a source, so a file saved under its own name would sit alongside the
        baseline as a second separately-percentiled (source, file) pair -- counting that
        source's opinion twice instead of refreshing it."""
        r = self._external("keeptradecut", b"name,value\nA,100\nB,90\n", filename="my-export.csv")
        self.assertEqual(303, r.status_code)
        target = dm.external_upload_targets()["keeptradecut"]
        landed = sorted(p.name for p in (dm.external_values_dir() / "keeptradecut").glob("*"))
        self.assertEqual([target], landed)
        self.assertNotIn("my-export.csv", landed)

    # -- the hazard this module exists to avoid --------------------------------------------
    def test_the_committed_baseline_exports_are_untouched(self):
        """Checked by CONTENT, after the routes have run. A redirect that silently stopped
        working would overwrite a tracked export, and `git add -A` would commit it."""
        self._external("keeptradecut", b"name,value\nA,1\n")
        self._upload([("files", ("dynasty.pdf", self._dynasty_pdf(), "application/pdf"))])
        for path, before in self.baseline_bytes.items():
            with self.subTest(path=path.name):
                self.assertEqual(before, path.read_bytes(),
                                 f"{path} was overwritten by a test; the redirect did not hold")


class TheServerDeclaresWhatItWritesTests(unittest.TestCase):
    """`#392`'s family: the structure is derived, so it cannot drift from the prose."""

    @classmethod
    def setUpClass(cls):
        import server
        cls.server = server

    def test_both_new_routes_are_named_in_WRITES(self):
        for route in ("/upload", "/external-source"):
            self.assertIn(route, self.server.WRITES)

    def test_the_module_docstring_carries_no_count_of_its_post_routes(self):
        """It said "FOUR POST ROUTES" and `#412` made that six. The paragraph now names the
        routes and refers to `WRITES` for the number, so there is nothing left to go stale."""
        doc = self.server.__doc__ or ""
        self.assertIn("THE POST ROUTES", doc)
        for stale in ("FOUR POST ROUTES,", "SIX POST ROUTES,"):
            self.assertNotIn(stale, doc)

    def test_the_sleeper_reach_claim_names_routes_rather_than_counting_them(self):
        """`#412`: that sentence read "reaches Sleeper only on its four POST routes", and the
        two new routes make no network call at all -- so the count went stale AND the claim
        stopped being true of every route it pointed at."""
        doc = self.server.import_audit.__doc__ or ""
        self.assertIn("/add", doc)
        self.assertIn("/resync", doc)
        # SCOPED TO THE CLAIM, not to the whole docstring. A first version asserted the old
        # phrasing was absent anywhere -- and failed, because the correction note QUOTES it on
        # purpose ("this read ... "). That is the ninth-plus occurrence of this repo's house
        # style tripping a text assertion: a removal note names what it removed, so the
        # assertion fires on the CORRECTED file (`#399` recorded the same shape). The claim is
        # everything before the correction marker; only that half must be current.
        claim, _, history = doc.partition("NAMED RATHER THAN COUNTED")
        self.assertTrue(history, "the correction note is gone; re-read what this guards")
        self.assertNotIn("four POST", claim)
        self.assertIn("/add", claim)

    def test_every_post_form_on_the_landing_pages_carries_a_token(self):
        """`_with_csrf` injects the hidden input by REGEX, and the upload forms are the first on
        this page to carry `enctype`. If the pattern missed them the forms would render fine and
        every upload would 403 -- a failure that looks like a server bug and is a markup one.
        Counted rather than spot-checked: one token per POST form, on both landing pages."""
        import json
        import re
        fx = json.loads((ROOT / "ui_explore" / "round7" / "landing_fixture.json").read_text())
        pages = {
            "unsynced": self.server.LAND.build_unsynced(fx, unbuilt=self.server.UNBUILT_ROOMS),
            "synced": (ROOT / "ui_explore" / "round7" / "landing.html").read_text(),
        }
        for name, page in pages.items():
            with self.subTest(page=name):
                live = self.server._with_csrf(page)
                posts = len(re.findall(r'<form[^>]*method="post"', live))
                self.assertGreaterEqual(posts, 4, "the upload forms are missing from this page")
                self.assertEqual(posts, live.count('name="csrf"'),
                                 "a POST form on this page has no token, so it would be refused")
                for action in ("/upload", "/external-source"):
                    self.assertIn(f'action="{action}"', live)

    def test_every_destination_the_producer_can_name_has_a_receipt_label(self):
        """A destination with no entry here would raise a KeyError mid-upload -- the `#401`
        failure, which no fixture reached because it needs a state the fixtures never entered."""
        self.assertEqual(set(ur.DESTINATIONS), set(self.server.UPLOAD_OUTCOMES))


if __name__ == "__main__":
    unittest.main()
