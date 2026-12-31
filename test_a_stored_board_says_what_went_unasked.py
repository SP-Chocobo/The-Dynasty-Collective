"""`#444`. The seventh room, and the producer gap building it exposed.

THE GAP, MEASURED BEFORE IT WAS FIXED. `pick_synthesis.stamp_is_current` SKIPS a comparison
whose live counterpart is None -- correctly, and its own docstring says so: "a stamp present
with no live value to compare it against is not a comparison, and this function does not
pretend otherwise". It does not pretend. `record_summary` did: it reported `unanswerable` from
the RECORD's side only, so a caller holding no `live_pool_scope` got `current=True` with an
empty `unanswerable` and would print STILL CURRENT over a board that was not.

    one record, pool_scope="rookies_only", everything else identical:

      live_pool_scope="all_players"  ->  current=False, reason names the pool change
      live_pool_scope=None           ->  current=True,  reason=None
      unanswerable                   ->  [] in BOTH cases

`app.py` never saw it because Streamlit keeps a pool scope in session state and always passed
one. `pool_scope` exists NOWHERE in `live_source` or `server` -- grepped, not assumed -- so the
served room cannot pass one, which is what surfaced this.

WHAT THESE TESTS DEFEND:
  1. `stamp_gaps` separates the two causes, because they are not the same absence;
  2. `unanswerable` keeps its old meaning and is DERIVED from the one computation (`#126`);
  3. the room places the surface-side gap ONCE and the record-side gaps per card;
  4. the state line is the engine's own sentence, with no invented "stale" fallback;
  5. the room is wired -- ROOMS, SERVED_ROOMS and a route -- all derived, never spelled.
"""
import importlib.util
import json
import pathlib
import re
import shutil
import sys
import tempfile
import unittest

import shared_reasons as _SR   # `#453`: a region's plan

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import draft_history  # noqa: E402
import draft_history_ui as dhu  # noqa: E402


def _builder():
    spec = importlib.util.spec_from_file_location(
        "_t444_history", ROOT / "ui_explore" / "round7" / "build_history.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def visible(html: str) -> str:
    html = re.sub(r"<!--.*?-->", " ", html, flags=re.S)
    html = re.sub(r"<(style|script).*?</\1>", " ", html, flags=re.S | re.I)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


class StubMerger:
    freshest_date = "2026-12-01"


FULL = dict(pick_label="2.07", round=2, decision_regime="balanced", candidate_count=9,
            evidence_schema_version=5, picks_consumed=19, data_freshest_date="2026-12-01",
            pool_scope="rookies_only", players_db_stamp="UNIVERSE-A",
            config_ambiguities=[], candidates=[])


def record(**over):
    return {"snapshot_id": "s1", "date": "2026-12-19", "evidence": dict(FULL, **over)}


class TheTwoCausesOfAnUnaskedQuestion(unittest.TestCase):

    def test_a_record_that_predates_a_field_is_the_records_side(self):
        gaps = dhu.stamp_gaps(record(pool_scope=None), live_pool_scope="all_players",
                              live_players_db_stamp="UNIVERSE-A")
        self.assertEqual([g.side for g in gaps], [dhu.SIDE_RECORD])
        self.assertIn("predates", gaps[0].why)

    def test_a_caller_with_no_live_value_is_the_surfaces_side(self):
        gaps = dhu.stamp_gaps(record(), live_pool_scope=None,
                              live_players_db_stamp="UNIVERSE-A")
        self.assertEqual([g.side for g in gaps], [dhu.SIDE_SURFACE])
        self.assertEqual(gaps[0].field, "pool_scope")

    def test_when_both_are_missing_only_the_record_is_named(self):
        """Offering a caller-side fix for a field the record never carried would be a fix that
        cannot help: no live value makes an unwritten stamp askable."""
        gaps = dhu.stamp_gaps(record(pool_scope=None), live_pool_scope=None,
                              live_players_db_stamp="UNIVERSE-A")
        self.assertEqual([g.side for g in gaps], [dhu.SIDE_RECORD])

    def test_only_the_two_fields_with_live_counterparts_can_be_a_surface_gap(self):
        """`picks_consumed` and `data_freshest_date` are compared against arguments EVERY
        caller passes, so they can never go unasked because of who is asking."""
        gaps = dhu.stamp_gaps(record(), live_pool_scope=None, live_players_db_stamp=None)
        self.assertEqual({g.field for g in gaps}, set(dhu.LIVE_COUNTERPARTS))
        for g in gaps:
            self.assertEqual(g.side, dhu.SIDE_SURFACE)

    def test_a_fully_stamped_record_asked_by_a_full_caller_has_no_gaps(self):
        """Non-vacuity: a rule that always found a gap would make every test above pass."""
        self.assertEqual(dhu.stamp_gaps(record(), live_pool_scope="rookies_only",
                                        live_players_db_stamp="UNIVERSE-A"), ())

    def test_every_gap_names_a_question_a_reader_can_understand(self):
        for g in dhu.stamp_gaps(record(pool_scope=None, players_db_stamp=None),
                                live_pool_scope=None, live_players_db_stamp=None):
            self.assertIn(g.question, dhu.STAMP_QUESTIONS.values())
            self.assertGreater(len(g.why), 20, f"too short to explain anything: {g.why!r}")


class TheSummaryReportsBothAndStillMeansWhatItDid(unittest.TestCase):

    def _summary(self, rec, **kw):
        kw.setdefault("live_players_db_stamp", "UNIVERSE-A")
        return dhu.record_summary(rec, [{}] * 19, StubMerger(), **kw)

    def test_THE_MEASUREMENT_the_same_record_reads_differently_to_two_callers(self):
        """The finding itself, pinned so it cannot silently come back."""
        with_live = self._summary(record(), live_pool_scope="all_players")
        without = self._summary(record(), live_pool_scope=None)
        self.assertFalse(with_live["current"])
        self.assertIn("player pool", with_live["reason"])
        self.assertTrue(without["current"], "stamp_is_current changed; this item's premise moved")
        self.assertIsNone(without["reason"])

    def test_the_caller_that_cannot_ask_is_the_one_told_so(self):
        """What makes the reading above safe rather than a lie."""
        without = self._summary(record(), live_pool_scope=None)
        sides = [g["side"] for g in without["stamp_gaps"]]
        self.assertEqual(sides, [dhu.SIDE_SURFACE])
        with_live = self._summary(record(), live_pool_scope="all_players")
        self.assertEqual(with_live["stamp_gaps"], [])

    def test_unanswerable_still_means_what_it_always_meant(self):
        """Record-side only. Existing callers read this and must not start seeing caller gaps."""
        without = self._summary(record(), live_pool_scope=None)
        self.assertEqual(without["unanswerable"], [])
        predates = self._summary(record(pool_scope=None), live_pool_scope="all_players")
        self.assertEqual(predates["unanswerable"],
                         [dhu.STAMP_QUESTIONS["pool_scope"]])

    def test_unanswerable_is_derived_from_the_gaps_and_not_recomputed(self):
        """`#126`: one computation, a filter over it -- the `depth_label`/`depth_rating` shape."""
        summary = self._summary(record(pool_scope=None, players_db_stamp=None),
                                live_pool_scope=None)
        from_gaps = [g["question"] for g in summary["stamp_gaps"]
                     if g["side"] == dhu.SIDE_RECORD]
        self.assertEqual(summary["unanswerable"], from_gaps)


class TheProducerDefersLikeTheDraftRoom(unittest.TestCase):

    def test_from_snapshot_writes_the_key_with_a_reason_rather_than_the_history(self):
        """`#397`'s pattern: a deferred key still has a producer, so no page has a dead read."""
        import live_source
        fx, _report = live_source.from_snapshot(
            {"league": {"league_id": "L1"}, "rosters": [], "users": [], "nfl_state": {}}, {}, {})
        self.assertIsNone(fx["draft_history"])
        self.assertIn("history", fx["draft_history_why"])
        self.assertGreater(len(fx["draft_history_why"]), 40)

    def test_no_draft_means_no_history_and_the_drafts_own_reason(self):
        """`#126`: the absence carries `draft_from`'s reason rather than a second opinion."""
        import live_source
        history, why = live_source.draft_history_from(
            {"league": {"league_id": "L1"}, "drafts": []}, StubMerger())
        self.assertIsNone(history)
        self.assertIn("no draft", why)

    def test_a_snapshot_with_no_league_id_says_so(self):
        import live_source
        history, why = live_source.draft_history_from({"league": {}}, StubMerger())
        self.assertIsNone(history)
        self.assertIn("league id", why)

    def test_the_producer_passes_no_live_pool_scope_and_the_room_can_tell(self):
        """The server has none to pass -- asserted here so a future caller that invents one
        has to come through this test rather than quietly making the page's note a lie."""
        src = (ROOT / "live_source.py").read_text()
        self.assertIn("live_pool_scope=None", src)


class ThePagePlacesEachGapWhereItsCauseLives(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.b = _builder()
        cls.fx = json.loads((ROOT / "ui_explore" / "history_fixture.json").read_text())
        cls.page = cls.b.build(cls.fx)
        cls.text = visible(cls.page)

    def test_a_surface_gap_is_stated_once_for_the_page_not_once_per_board(self):
        """FOUND BY RENDERING. The per-card version was correct and unreadable: four copies of
        one sentence about the server, under four different boards."""
        rows = self.fx["draft_history"]["rows"]
        surface = [g for r in rows for g in r["stamp_gaps"] if g["side"] == dhu.SIDE_SURFACE]
        self.assertGreater(len(surface), 1, "the fixture no longer exercises this")
        self.assertEqual(self.text.count("could not be asked of any board"), 1)
        self.assertEqual(self.page.count('class="hsurf"'), 1)
        # AND THE CARDS STOP CARRYING IT -- which the three lines above do NOT check, as
        # mutation proved: reverting `gap_block` to list every gap left the page-level note
        # in place and this test green while the four copies came straight back. The gap
        # list's side pill is the thing that must not say "surface" anywhere on the page.
        self.assertNotIn(f'<span class="gside">{dhu.SIDE_SURFACE}</span>', self.page,
                         "a surface-side gap is back inside a board's own card")
        self.assertIn(f'<span class="gside">{dhu.SIDE_RECORD}</span>', self.page,
                      "no record-side gap is rendered at all, so the check above is vacuous")

    def test_the_surface_note_says_it_is_a_limit_of_the_page(self):
        self.assertIn("limit of this page, not of the records", self.text)

    def test_a_record_gap_is_stated_on_its_own_card(self):
        self.assertIn("COULD NOT BE ASKED", self.page.upper())
        self.assertIn("predates the field", self.text)

    def test_the_surface_note_is_derived_from_the_rows(self):
        """`#338`: if the server ever gains a live pool scope the paragraph goes by itself."""
        clean = dict(self.fx)
        clean["draft_history"] = dict(self.fx["draft_history"], rows=[
            dict(r, stamp_gaps=[g for g in r["stamp_gaps"] if g["side"] != dhu.SIDE_SURFACE])
            for r in self.fx["draft_history"]["rows"]])
        self.assertNotIn("could not be asked of any board", visible(self.b.build(clean)))


class TheStateIsTheEnginesOwnSentence(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.b = _builder()
        cls.fx = json.loads((ROOT / "ui_explore" / "history_fixture.json").read_text())

    def test_a_stale_board_shows_the_reason_verbatim(self):
        page = visible(self.b.build(self.fx))
        self.assertIn("new pick(s) made since this snapshot was built", page)

    def test_the_page_invents_no_fallback_word_for_a_missing_reason(self):
        """`app.py` carried `reason or "stale"`, and all five not-current branches of
        `stamp_is_current` return a non-empty reason -- so it was unreachable. A page that
        printed "stale" would be answering by omission in the one place the producer
        guarantees it does not have to (`#187`)."""
        row = {"snapshot_id": "x", "pick_label": "1.01", "date": "2026-12-01",
               "current": False, "reason": None, "stamp_gaps": [], "config_ambiguities": []}
        block = self.b.state_block(row)
        self.assertNotIn("stale<", block.lower())
        self.assertNotIn(">stale", block.lower())
        self.assertIn("contract", block, "a missing reason must be reported as a broken "
                                         "contract, not papered over")

    def test_a_current_board_says_so_in_the_pages_own_constant(self):
        self.assertIn(self.b.STILL_CURRENT, visible(self.b.build(self.fx)))

    def test_every_not_current_branch_of_the_engine_returns_a_reason(self):
        """The premise of the test above, asserted rather than assumed -- if a branch ever
        returns `(False, None)` the page's "broken contract" message becomes reachable."""
        import inspect
        import pick_synthesis
        src = inspect.getsource(pick_synthesis.stamp_is_current)
        for line in re.findall(r"return False, (.*)", src):
            self.assertNotIn("None", line, f"a not-current branch returns no reason: {line}")


class TheDamagedRecordIsCountedAndTheSentenceAgrees(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.b = _builder()

    def _note(self, bad, stored):
        return visible(self.b.unreadable_note({"unreadable_count": bad, "stored_count": stored}))

    def test_no_damaged_records_means_no_sentence(self):
        self.assertEqual(self._note(0, 5), "")

    def test_the_noun_agrees_with_the_total_and_the_verb_with_the_count(self):
        """FOUND BY RENDERING, in a function whose comment cites `#431` for this exact bug.
        "1 of 5 stored RECORD is" -- the noun belongs to the total, the verb to the count."""
        self.assertIn("1 of 5 stored records is", self._note(1, 5))
        self.assertIn("2 of 5 stored records are", self._note(2, 5))
        self.assertIn("1 of 1 stored record is", self._note(1, 1))

    def test_the_count_survives_to_the_page(self):
        fx = json.loads((ROOT / "ui_explore" / "history_fixture.json").read_text())
        self.assertEqual(fx["draft_history"]["unreadable_count"], 1)
        self.assertIn("could not be read", visible(self.b.build(fx)))


class TheEmptyStateCarriesItsReason(unittest.TestCase):

    def test_no_history_renders_the_producers_reason_not_an_em_dash(self):
        """`#409`: the fifth room shipped an empty-state page whose entire reason was an em
        dash. This asserts the sentence is on the page."""
        b = _builder()
        fx = json.loads((ROOT / "ui_explore" / "history_none_fixture.json").read_text())
        page = visible(b.build(fx))
        self.assertIn("No stored boards", page)
        self.assertIn("no draft to check against", page)
        self.assertGreater(len(fx["draft_history_why"]), 60)

    def test_an_empty_list_is_not_the_same_absence_as_no_history_at_all(self):
        """`#187`. `draft_history=None` means the read did not happen; `rows=[]` means it did
        and this league has stored nothing. The two get different sentences."""
        b = _builder()
        page = visible(b.build({"league_name": "L", "draft_history":
                                {"rows": [], "stored_count": 0, "unreadable_count": 0}}))
        # LOWERCASE, matching the producer reasons that share this slot. Every `_why` in this
        # codebase is a lowercase fragment -- `no draft to check against: Sleeper lists...` --
        # so capitalising the one sentence the page writes would make the two reasons under
        # one heading look like different kinds of thing when they are not.
        self.assertIn("no board has been stored for this league yet", page)
        self.assertNotIn("no draft to check against", page)


class TheRoomIsWiredAndNothingIsSpelled(unittest.TestCase):

    def test_the_room_is_served_and_partitions_with_the_rest(self):
        import server
        self.assertIn("Draft History", server.SERVED_ROOMS)
        self.assertEqual(set(), set(server.UNBUILT_ROOMS))
        self.assertEqual(set(server.LAND.ROOMS),
                         set(server.SERVED_ROOMS) | set(server.UNBUILT_ROOMS))

    def test_every_served_room_has_a_route_behind_it(self):
        """`#365`: a label in SERVED_ROOMS with no route is a dead door. Derived from the
        label, so the nav and the route cannot drift."""
        import server
        paths = {getattr(r, "path", "") for r in server.app.routes}
        for label in server.SERVED_ROOMS:
            slug = label.lower().replace(" ", "-")
            self.assertIn("/league/{league_id}/" + slug, paths,
                          f"{label!r} is served and has no route")

    def test_the_room_has_a_glyph_drawn_for_it(self):
        """`#401`/`#440`: the tabs wear `tribal_glyphs`, and a missing one is a build-time
        KeyError rather than a quiet blank."""
        spec = importlib.util.spec_from_file_location(
            "_t444_glyphs", ROOT / "ui_explore" / "round7" / "tribal_glyphs.py")
        glyphs = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(glyphs)
        import server
        for label in server.LAND.ROOMS:
            self.assertIn(label, glyphs.GLYPHS, f"{label!r} has no glyph")

    def test_the_page_renders_no_link_to_a_route_that_does_not_exist(self):
        """`#398`. This builder's docstring claimed the candidates were "one click away" at
        `/league/{id}/draft-history/{snapshot_id}` while nothing served it. `build` takes a
        `detail_href` it is never given and must render no link without one."""
        b = _builder()
        fx = json.loads((ROOT / "ui_explore" / "history_fixture.json").read_text())
        self.assertNotIn('class="hmore"', b.build(fx))
        linked = b.build(fx, detail_href=lambda sid: f"/x/{sid}")
        self.assertIn('class="hmore"', linked)

    def test_the_detail_page_is_reachable_rather_than_merely_described(self):
        """`#398`, both halves. `#444` shipped a docstring promising a URL nothing served and
        corrected it to say NOT BUILT; `#444b` built it, so that correction had to move too.
        Asserted against the ROUTE TABLE rather than against prose, which is what neither of
        the two earlier versions of this claim could be checked against."""
        import server
        paths = {getattr(r, "path", "") for r in server.app.routes}
        self.assertIn("/league/{league_id}/draft-history/{snapshot_id}", paths)
        # QUOTE-STRIPPED, per `#420`. This repo corrects in full rather than editing
        # quietly, so the docstring's own retraction QUOTES the phrase it is retracting --
        # and a bare scan is then satisfied by the correction, which is how `#418`'s two
        # docstring guards came to survive mutation. Quoting is the marker of a correction
        # here, so quoted spans are out of scope.
        src = (ROOT / "ui_explore" / "round7" / "build_history.py").read_text()
        unquoted = re.sub(r'"[^"\n]*"', " ", src.replace('\"\"\"', ""))
        self.assertNotIn("NOT BUILT", unquoted,
                         "the docstring still says the detail page does not exist")


class TheHistoryIsReadFromDiskNotFabricated(unittest.TestCase):
    """The fixture is PRODUCER OUTPUT (`#332`/`#351`), so this re-derives it to prove so."""

    def setUp(self):
        self._tmp = pathlib.Path(tempfile.mkdtemp())
        self._orig = draft_history.HISTORY_DIR
        draft_history.HISTORY_DIR = self._tmp
        self.addCleanup(lambda: shutil.rmtree(self._tmp, ignore_errors=True))
        self.addCleanup(setattr, draft_history, "HISTORY_DIR", self._orig)

    def test_a_damaged_file_is_counted_and_not_listed(self):
        lid = "L444"
        directory = draft_history._scope_dir(lid)
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "good.json").write_text(json.dumps(
            {"snapshot_id": "good", "ts": 2, "date": "2026-12-19", "evidence": dict(FULL)}))
        (directory / "bad.json").write_text("{ not json")
        history = dhu.league_history(lid, [{}] * 19, StubMerger(),
                                     live_pool_scope=None, live_players_db_stamp="UNIVERSE-A")
        self.assertEqual(history["stored_count"], 2)
        self.assertEqual(history["unreadable_count"], 1)
        self.assertEqual([r["snapshot_id"] for r in history["rows"]], ["good"])

    def test_rows_come_back_newest_first(self):
        lid = "L444"
        directory = draft_history._scope_dir(lid)
        directory.mkdir(parents=True, exist_ok=True)
        for sid, ts, date in (("old", 1, "2026-11-01"), ("new", 9, "2026-12-19")):
            (directory / f"{sid}.json").write_text(json.dumps(
                {"snapshot_id": sid, "ts": ts, "date": date, "evidence": dict(FULL)}))
        history = dhu.league_history(lid, [{}] * 19, StubMerger())
        self.assertEqual([r["snapshot_id"] for r in history["rows"]], ["new", "old"])




class OneStoredBoardOpensOnItsOwnPage(unittest.TestCase):
    """`#444b`. The per-record page `#444` recorded as NOT BUILT.

    IT LIVES IN THE SAME MODULE as the list, and that is the point: `state_block`,
    `gap_block`, `config_block` and `meta_line` have ONE home and two callers, so a board
    cannot say one thing in the list and another on its own page (`#126`).
    """

    @classmethod
    def setUpClass(cls):
        cls.b = _builder()
        cls.fx = json.loads((ROOT / "ui_explore" / "board_fixture.json").read_text())
        cls.page = cls.b.build_detail(cls.fx)
        cls.text = visible(cls.page)

    def test_every_stored_column_is_drawn_somewhere(self):
        """`#366`. `CANDIDATE_COLUMNS` has grown twice (schema 4 added injury, schema 5 the
        config check); a column added without a home here would simply vanish."""
        self.b.assert_every_column_is_placed()
        placed = set(self.b.IDENTITY) | {c for _h, cols in self.b.GROUPS for c in cols}
        self.assertEqual(placed, {h or f for f, h, _d in dhu.CANDIDATE_COLUMNS})

    def test_the_three_cell_states_stay_three(self):
        """`#187`, and the one this page exists to keep straight: a value, one never measured,
        and one measured but NOT TRUSTED. `presentable_text`'s own docstring is the rule --
        "a reader told 'not measured' about a withheld figure will assume the data was missing
        and reason around the gap"."""
        import pick_synthesis as ps
        rows = self.fx["stored_board"]["rows"]
        seen = {"value": 0, "absent": 0, "withheld": 0}
        for row in rows:
            for column in self.fx["stored_board"]["columns"]:
                v = row.get(column)
                seen["absent" if v == ps.ABSENT_FIGURE else
                     "withheld" if v == ps.WITHHELD_CARD_TEXT else "value"] += 1
        for kind, n in seen.items():
            self.assertGreater(n, 0, f"the fixture no longer exercises a {kind} cell")
        self.assertIn('class="mv withheld', self.page)
        self.assertIn('class="mv noval', self.page)
        self.assertIn(ps.WITHHELD_CARD_TEXT, self.text)

    def test_a_withheld_figure_is_not_drawn_as_an_absence(self):
        import pick_synthesis as ps
        row = {"Survival": ps.WITHHELD_CARD_TEXT}
        # `#453`: `measure` takes its region's plan. A `Collector` marks nothing, which is
        # exactly how this cell rendered before -- so these keep asserting about the
        # UNLIFTED form, which is the one they were written for.
        cell = self.b.measure(row, "Survival", _SR.Collector())
        self.assertIn("withheld", cell)
        self.assertNotIn("noval", cell)

    def test_an_absent_figure_carries_a_reason(self):
        import pick_synthesis as ps
        cell = self.b.measure({"Survival": ps.ABSENT_FIGURE}, "Survival", _SR.Collector())
        self.assertIn("noval", cell)
        self.assertIn("Survival", cell, "the absence does not name what was not stored")
        self.assertIn('tabindex="0"', cell, "the reason is unreachable without a mouse (`#428`)")

    def test_the_engines_word_goes_through_the_same_cell_rule(self):
        """SHIPPED BRIEFLY IN THIS FILE. The verdict was read and escaped directly, which
        looked right because `stored_candidate_rows` turns None into the absence MARK -- a
        truthy string -- so a candidate with no verdict printed a bare em dash carrying no
        reason, in the cell most likely to be read as a judgement."""
        import pick_synthesis as ps
        card = self.b.candidate_card({"Player": "X", "necessity_label": ps.ABSENT_FIGURE}, 1,
                                     _SR.Collector())
        self.assertIn("noval", card)
        self.assertIn("necessity_label", card)

    def test_the_candidates_keep_the_records_own_order(self):
        """`stored_candidate_rows` refuses to re-sort because "it is what was on the screen,
        and re-sorting it would make this a new board rather than a stored one". The index
        shown must therefore be the record's, not a rank this page computed."""
        names = re.findall(r'<span class="cidx">(\d+)</span>([^<]*)', self.page)
        fixture_names = [r["Player"] for r in self.fx["stored_board"]["rows"]]
        self.assertEqual([n for _i, n in names], fixture_names)
        self.assertEqual([i for i, _n in names],
                         [str(i + 1) for i in range(len(fixture_names))])

    def test_the_header_is_the_list_pages_header(self):
        """`#126`: one home for the state, the gaps and the config verdict."""
        summary = self.fx["stored_board"]["summary"]
        self.assertIn(self.b.state_block(summary), self.page)
        self.assertIn(self.b.meta_line(summary), self.page)

    def test_the_surface_note_says_THIS_board_not_any_board(self):
        """`#399`. The sentence was written for the list and reused here; on a one-board page
        "of any board" and "not of the records" describe something it is not showing."""
        self.assertIn("could not be asked of this board", self.text)
        self.assertNotIn("could not be asked of any board", self.text)
        self.assertNotIn("not of the records", self.text)

    def test_the_list_page_still_says_any_board(self):
        """The correction above must not have moved the list's wording, which is right."""
        hist = json.loads((ROOT / "ui_explore" / "history_fixture.json").read_text())
        self.assertIn("could not be asked of any board", visible(self.b.build(hist)))

    def test_a_record_that_is_gone_is_a_page_with_a_reason(self):
        """`#187`: the id travels in the URL, so a stale bookmark is an ordinary outcome. A
        bare 404 is the one response that says nothing about which outcome happened."""
        fx = json.loads((ROOT / "ui_explore" / "board_gone_fixture.json").read_text())
        page = visible(self.b.build_detail(fx))
        self.assertIn("This board could not be opened", page)
        self.assertIn("no stored board with this id", page)
        self.assertIn("back to Draft History", page)

    def test_a_board_that_stored_no_candidates_says_so(self):
        fx = dict(self.fx)
        fx["stored_board"] = dict(self.fx["stored_board"], rows=[])
        self.assertIn("stored no candidate rows", visible(self.b.build_detail(fx)))


class TheBoardPageIsWiredBothWays(unittest.TestCase):

    def test_the_route_exists_under_the_rooms_own_path(self):
        import server
        paths = {getattr(r, "path", "") for r in server.app.routes}
        self.assertIn("/league/{league_id}/draft-history/{snapshot_id}", paths)

    def test_the_list_links_to_each_boards_page(self):
        """`#398` closed: `#444` shipped a docstring promising this URL while nothing served
        it. The link renders only when the server supplies the builder a href to use."""
        b = _builder()
        fx = json.loads((ROOT / "ui_explore" / "history_fixture.json").read_text())
        linked = b.build(fx, detail_href=lambda sid: f"/league/L/draft-history/{sid}")
        for row in fx["draft_history"]["rows"]:
            self.assertIn(f'/league/L/draft-history/{row["snapshot_id"]}', linked)

    def test_the_producer_writes_the_deferred_key_with_a_reason(self):
        import live_source
        fx, _report = live_source.from_snapshot(
            {"league": {"league_id": "L1"}, "rosters": [], "users": [], "nfl_state": {}}, {}, {})
        self.assertIsNone(fx["stored_board"])
        self.assertIn("own id", fx["stored_board_why"])

    def test_a_request_naming_no_board_is_an_absence_with_a_reason(self):
        import live_source
        board, why = live_source.stored_board_from({"league": {}}, StubMerger(), "L1", "")
        self.assertIsNone(board)
        self.assertIn("nothing to open", why)

    def test_the_detail_read_passes_no_live_pool_scope_either(self):
        """The same limit as the list, so the two pages cannot disagree about what was asked."""
        src = (ROOT / "live_source.py").read_text()
        self.assertEqual(src.count("live_pool_scope=None"), 2)


class NoModifierSharesANameWithTheSharedSheet(unittest.TestCase):
    """`#381`'s gate, and the hole `#444b` found in it.

    The gate reads every class name this room scopes under `.hst` and fails if the shared
    sheet already claims one. Its regex captured only the LEADING class of a compound
    selector, so a modifier beside it was never checked -- and one of them shared a name with
    a shared rule that sets `display:grid`, which boxed every engine verdict into a
    one-column grid. The gate was green; the page was wrong.
    """

    def test_the_gate_reads_every_class_in_a_selector(self):
        b = _builder()
        b.assert_no_class_is_already_claimed(b.css())          # the live sheet passes
        planted = b.css() + "\n.hst .mv.verdict{color:red}\n"
        with self.assertRaises(AssertionError) as caught:
            b.assert_no_class_is_already_claimed(planted)
        self.assertIn("verdict", str(caught.exception),
                      "the gate still reads only the leading class of a compound selector")

    def test_the_six_older_rooms_are_clean_under_the_stricter_rule(self):
        """MEASURED when the regex was tightened, and asserted so the claim cannot rot: this
        closed a hole without papering over anything that had already fallen through it."""
        import re as _re
        b = _builder()
        shared = set(_re.findall(r"\.([a-z0-9-]+)\s*\{", b.LAND.css()))
        for name, scope in (("decisions", "dec"), ("draft", "drf"), ("roster", "roster"),
                            ("matchup", "mup"), ("league", "lgu"), ("audit", "aud")):
            spec = importlib.util.spec_from_file_location(
                f"_t444b_{name}", ROOT / "ui_explore" / "round7" / f"build_{name}.py")
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            mine = set()
            for selector in _re.findall(rf"\.{scope} ([^{{]+)\{{", mod.css()):
                mine |= set(_re.findall(r"\.([a-z0-9-]+)", selector))
            with self.subTest(room=name):
                self.assertEqual(mine & shared, set())


if __name__ == "__main__":
    unittest.main()
