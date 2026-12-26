"""`#450`. A league whose kicker slots hold 2027 rookie picks, and an engine that priced kickers.

THE OWNER'S NEW LEAGUE, 16 teams: QB / 2 RB / 2 WR / TE / 3 FLEX / SF / 2 DL / 2 LB / 2 DB /
4 IDP FLEX, plus kicker slots used as placeholders for 2027 rookie picks IN THE TAKE ORDER.
Sleeper has no field for that -- the slot code is `K` and the API is telling the truth about
what the league was built with -- so it is a manual per-league fact. The owner ruled on
2026-12-25 that it belongs in `league_format` beside Best Ball and Chopped rather than in a new
pseudo-position.

WHAT IT COST. This docstring stated "top 40: QB 20, K 18, TE 2; best kicker row 18 of 1908"
and **`#451b` CORRECTED IT: that figure is this item's own probe, not the board's behaviour.**
The probe passed SEASON projections while leaving `sleeper_basis` at its WEEKLY default, and
`_derive_points_and_source`'s weekly branch multiplies by 17 at exactly the positions Draft
Sharks does not project -- kickers among them. Cam Little priced at **1989.95**. That is
`#204`'s shape and the `engine-measurement` skill's own rule, broken by the item that cites it.

Re-measured on production inputs, same fixture, same process:

    balanced, SEASON_SUM:   1912 rows, best kicker row 46, top 40 RB 22 / TE 6 / WR 6 / QB 6
    upside,   SEASON_SUM:   1912 rows, best kicker row 51
    balanced, no projections: 1900 rows, best kicker row 58

NO KICKER IS IN THE TOP 40 ON ANY OF THEM. What survives the correction is the reason this
item exists: `fills_required_slot` still sees three K slots that only kickers are eligible for
and ranks them as unopposed, the VALUE behind every one of those rows is still a kicker's, and
`holes_from` still reported the empty slot as a structural hole -- which renders as "No K on
the roster" when what is missing is a pick. The magnitude was wrong; the defect was not.

THE SAME ABLATION WITH THE ARRANGEMENT SET removes every kicker from the board -- 1912 rows
become 1861, exactly the 51 kickers in the current universe.

NOT A FOURTH `FORMAT_OPTIONS` ENTRY, and that is the design rather than a shortcut: that list
is single-choice and these axes are INDEPENDENT. A Chopped league can also run kicker slots as
pick placeholders, and one list would make the owner choose which truth to record.
"""
import json
import pathlib
import shutil
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "ui_explore" / "round7"))
sys.path.insert(0, str(ROOT / "ui_explore" / "round5"))

import league_format as lf  # noqa: E402
import live_source as ls  # noqa: E402

R7 = ROOT / "ui_explore" / "round7"


def _league_builder():
    import importlib.util
    spec = importlib.util.spec_from_file_location("r7_league_t450", R7 / "build_league.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


LG = _league_builder()

#: The owner's league, as its roster_positions really are.
ROSTER = (["QB", "RB", "RB", "WR", "WR", "TE", "FLEX", "FLEX", "FLEX", "SUPER_FLEX",
           "DL", "DL", "LB", "LB", "DB", "DB", "IDP_FLEX", "IDP_FLEX", "IDP_FLEX", "IDP_FLEX",
           "K", "K", "K"] + ["BN"] * 8)


class Redirected(unittest.TestCase):
    """The store under a throwaway directory (`#432`, `#446`)."""

    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self._path = lf.FORMATS_PATH
        lf.FORMATS_PATH = self.tmp / "league_formats.json"
        self.addCleanup(lambda: shutil.rmtree(self.tmp, ignore_errors=True))
        self.addCleanup(setattr, lf, "FORMATS_PATH", self._path)

    def raw(self):
        return json.loads(lf.FORMATS_PATH.read_text()) if lf.FORMATS_PATH.exists() else {}


# ---------------------------------------------------------------------------------------------
# the store, now carrying two independent axes


class TheStoreHoldsBothAxesWithoutBreakingTheOldShape(Redirected):

    def test_a_format_alone_keeps_the_bare_string_app_py_writes(self):
        """`app.py` shares this file and still writes `{league_id: "Chopped"}`. A migration
        only one of two writers knows about is how `#446` produced two stores that could not
        see each other."""
        lf.set_format_override("L1", lf.CHOPPED)
        self.assertEqual(self.raw(), {"L1": "Chopped"})

    def test_a_legacy_bare_string_is_READ_not_rejected(self):
        lf.FORMATS_PATH.write_text(json.dumps({"L1": "Best Ball"}))
        self.assertEqual(lf.get_format_override("L1"), "Best Ball")
        self.assertIsNone(lf.get_placeholder_arrangement("L1"))

    def test_the_second_axis_widens_the_entry_and_the_first_still_reads(self):
        lf.set_format_override("L1", lf.CHOPPED)
        lf.set_placeholder_arrangement("L1", "K")
        self.assertEqual(self.raw(),
                         {"L1": {"format": "Chopped", "placeholders": "K"}})
        self.assertEqual(lf.get_format_override("L1"), "Chopped")

    def test_the_two_axes_are_INDEPENDENT(self):
        """A Chopped league can also run kicker slots as pick placeholders. Clearing either
        must leave the other standing, or the owner is choosing which truth to record."""
        lf.set_format_override("L1", lf.CHOPPED)
        lf.set_placeholder_arrangement("L1", "K")
        lf.set_format_override("L1", None)
        self.assertIsNone(lf.get_format_override("L1"))
        self.assertEqual(lf.get_placeholder_arrangement("L1"), "K")
        lf.set_format_override("L1", lf.BEST_BALL)
        lf.set_placeholder_arrangement("L1", None)
        self.assertEqual(lf.get_format_override("L1"), "Best Ball")
        self.assertIsNone(lf.get_placeholder_arrangement("L1"))

    def test_clearing_both_leaves_no_empty_husk(self):
        lf.set_format_override("L1", lf.CHOPPED)
        lf.set_placeholder_arrangement("L1", "K")
        lf.set_format_override("L1", None)
        lf.set_placeholder_arrangement("L1", None)
        self.assertEqual(self.raw(), {})

    def test_the_entry_narrows_back_to_a_bare_string(self):
        """So a league that once had placeholders and no longer does is readable by the shape
        `app.py` understands, rather than staying nested forever."""
        lf.set_format_override("L1", lf.CHOPPED)
        lf.set_placeholder_arrangement("L1", "K")
        lf.set_placeholder_arrangement("L1", None)
        self.assertEqual(self.raw(), {"L1": "Chopped"})

    def test_an_unknown_arrangement_is_REFUSED_not_stored(self):
        """A stored value nothing can interpret reaches `placeholder_slots` as a silent no-op
        and looks exactly like "no arrangement set" -- a setting that appears to be on and
        does nothing."""
        with self.assertRaises(ValueError):
            lf.set_placeholder_arrangement("L1", "k_as_sandwiches")
        self.assertEqual(self.raw(), {})

    def test_a_value_the_API_refuses_is_also_refused_ON_THE_WAY_BACK(self):
        """THE ARM THAT SURVIVED THE FIRST MUTATION RUN.

        `set_placeholder_arrangement` refuses an unknown value, so nothing unknown can get in
        through the API -- but this file is hand-editable and shared with `app.py`, so one can
        get in another way. Read back unvalidated it is a TRUTHY NAME, and the next surface
        that prints the arrangement rather than its slots would print it as fact. The same
        argument `format_state` makes for returning "" rather than a label it did not verify.
        """
        lf.FORMATS_PATH.write_text(json.dumps({"L1": {"placeholders": "k_as_sandwiches"}}))
        self.assertIsNone(lf.get_placeholder_arrangement("L1"))
        self.assertEqual(lf.placeholder_slots("L1"), {})

    def test_one_leagues_arrangement_is_not_anothers(self):
        lf.set_placeholder_arrangement("L1", "K")
        self.assertEqual(lf.placeholder_slots("L2"), {})


# ---------------------------------------------------------------------------------------------
# the producer


class WhichSlotsAreNotPositions(Redirected):

    def test_nothing_set_means_every_slot_is_what_sleeper_calls_it(self):
        self.assertEqual(lf.placeholder_slots("L1"), {})
        self.assertIsNone(lf.placeholder_reason("L1", "K"))

    def test_the_kicker_slot_carries_its_reason(self):
        lf.set_placeholder_arrangement("L1", "K")
        why = lf.placeholder_reason("L1", "K")
        self.assertIsNotNone(why)
        # `#451b` DROPPED THE HARDCODED YEAR. Which class these slots are is an inference the
        # CHART makes (`rookie_picks.inferred_class_year`), and a year written into this
        # sentence goes stale the day a newer chart loads -- `#414` and `#448`'s rule.
        self.assertIn("rookie picks", why)
        self.assertNotIn("2027", why)
        # `#451b`: THE SLOT'S OWN LABEL, not the word "kicker". `#450` wrote this sentence
        # once per arrangement; with the slot free to be any of nine positions that would be
        # nine copies of one sentence, and the ninth would have drifted from the first.
        self.assertIn("not a missing K", why)

    def test_a_real_position_is_still_a_real_position(self):
        lf.set_placeholder_arrangement("L1", "K")
        for pos in ("RB", "WR", "DL", "IDP_FLEX"):
            with self.subTest(pos=pos):
                self.assertIsNone(lf.placeholder_reason("L1", pos))

    def test_no_league_at_all_is_not_a_special_case(self):
        self.assertEqual(lf.placeholder_slots(None), {})
        self.assertEqual(lf.without_placeholder_slots(None, ROSTER), ROSTER)

    def test_EVERY_placeholder_slot_comes_out_not_just_one(self):
        lf.set_placeholder_arrangement("L1", "K")
        kept = lf.without_placeholder_slots("L1", ROSTER)
        self.assertNotIn("K", kept)
        self.assertEqual(len(kept), len(ROSTER) - 3)

    def test_and_nothing_else_moves(self):
        lf.set_placeholder_arrangement("L1", "K")
        kept = lf.without_placeholder_slots("L1", ROSTER)
        self.assertEqual(kept, [s for s in ROSTER if s != "K"])

    def test_they_are_REMOVED_not_remapped_onto_the_bench(self):
        """Mapping them onto BN would hand the league three bench seats it does not have,
        trading a wrong valuation for a wrong roster size."""
        lf.set_placeholder_arrangement("L1", "K")
        kept = lf.without_placeholder_slots("L1", ROSTER)
        self.assertEqual(kept.count("BN"), ROSTER.count("BN"))

    def test_with_nothing_set_the_list_comes_back_unchanged(self):
        self.assertEqual(lf.without_placeholder_slots("L1", ROSTER), ROSTER)

    def test_it_does_not_mutate_what_it_was_given(self):
        """The caller's `roster_positions` is the snapshot payload every other room reads;
        stripping it in place would make the Roster room's slot list disagree with the
        snapshot it came from, which is `#391`'s shape."""
        lf.set_placeholder_arrangement("L1", "K")
        before = list(ROSTER)
        lf.without_placeholder_slots("L1", ROSTER)
        self.assertEqual(ROSTER, before)


# ---------------------------------------------------------------------------------------------
# the claim


class AnEmptyPlaceholderSlotIsNotAStructuralHole(Redirected):

    ROWS = [{"id": "1", "eligible": {"QB"}, "priced": True},
            {"id": "2", "eligible": {"RB"}, "priced": True},
            {"id": "3", "eligible": {"WR"}, "priced": True},
            {"id": "4", "eligible": {"TE"}, "priced": True}]
    POSITIONS = ["QB", "RB", "WR", "TE", "K", "BN"]

    def test_without_the_arrangement_the_engine_reports_a_kicker_hole(self):
        """The defect, stated as a measurement rather than asserted away."""
        self.assertIn("K", ls.holes_from(self.ROWS, self.POSITIONS,
                                         lf.placeholder_slots("L1")))

    def test_with_it_the_claim_is_gone(self):
        lf.set_placeholder_arrangement("L1", "K")
        self.assertEqual(ls.holes_from(self.ROWS, self.POSITIONS,
                                       lf.placeholder_slots("L1")), [])

    def test_a_REAL_hole_is_still_reported(self):
        """NON-VACUITY. An override that silenced every claim would pass the test above and be
        useless -- the TE slot is empty here and must still be named."""
        lf.set_placeholder_arrangement("L1", "K")
        rows = [r for r in self.ROWS if r["id"] != "4"]
        self.assertEqual(ls.holes_from(rows, self.POSITIONS,
                                       lf.placeholder_slots("L1")), ["TE"])

    def test_the_default_argument_changes_nothing_for_every_other_caller(self):
        self.assertEqual(ls.holes_from(self.ROWS, self.POSITIONS),
                         ls.holes_from(self.ROWS, self.POSITIONS, {}))


# ---------------------------------------------------------------------------------------------
# the reason, which must outlive the claim


class TheReasonTravelsEvenThoughTheClaimIsGone(unittest.TestCase):

    def test_the_producer_writes_both_fields(self):
        """`#187`. Without this a reader sees a roster with an empty kicker slot and no claim
        about it anywhere, which is a silent absence -- the thing that rule exists to forbid."""
        src = (ROOT / "live_source.py").read_text()
        self.assertIn('fx["placeholder_slots"]', src)
        self.assertIn('fx["placeholder_why_manual"]', src)

    def test_the_sentence_says_why_it_is_typed_in_rather_than_read(self):
        why = lf.WHY_PLACEHOLDERS_ARE_MANUAL
        self.assertIn("Sleeper has no field", why)
        self.assertIn("set by hand", why)

    def test_it_is_NOT_the_same_sentence_as_the_format_one(self):
        """`WHY_MANUAL` is about a format Sleeper encodes unreliably; this is about a fact
        Sleeper cannot encode at all. One sentence doing both jobs would be true of neither."""
        self.assertNotEqual(lf.WHY_PLACEHOLDERS_ARE_MANUAL, lf.WHY_MANUAL)

    def test_the_board_path_strips_placeholders_before_pricing_not_after(self):
        """`fills_required_slot` ranks the only position eligible for a required slot as
        unopposed, so filtering the board afterwards would leave every OTHER row scored against
        a demand that is not real."""
        src = (ROOT / "live_source.py").read_text()
        board_call = src[src.index("def draft_board_from"):]
        strip = board_call.index("without_placeholder_slots")
        price = board_call.index("ps.build_snapshot")
        self.assertLess(strip, price, "the strip must happen before the board is priced")

    def test_the_board_path_copies_the_league_rather_than_mutating_it(self):
        src = (ROOT / "live_source.py").read_text()
        self.assertIn("league = dict(league, roster_positions=_kept)", src)


# ---------------------------------------------------------------------------------------------
# the control


class TheOwnerCanSetItFromTheLeagueRoom(Redirected):

    def panel(self, **fx):
        base = {"league_id": "L9", "special_format": "", "special_format_why": lf.WHY_MANUAL,
                # `#451b`: the options are the LEAGUE'S OWN, produced rather than hand-listed
                # on the form, so a panel fixture carries them like any other produced field.
                "placeholder_options": lf.eligible_placeholder_slots(ROSTER)}
        base.update(fx)
        return LG.format_panel(base) if hasattr(LG, "format_panel") else LG.build(base)

    def test_the_control_is_on_the_page(self):
        html = self.panel()
        self.assertIn('name="placeholders"', html)

    def test_it_offers_THIS_LEAGUES_OWN_SLOTS_and_not_a_fixed_list(self):
        """`#451b`. `#450` shipped one hardcoded tickbox, which can only express the league it
        was written for. The owner's ruling is "is ANY position actually a replacement
        placeholder for rookies... in case it's team defenses, or kickers, or an idp player in
        a league that doesn't use idp players"."""
        html = self.panel()
        for slot in ("K", "DL", "LB", "DB", "QB"):
            self.assertIn(f'<option value="{slot}"', html, slot)
        # ...and NOT the slots that are not positions. A flex holds several, so "the Nth one
        # taken" is not a sequence anyone drafts (`WHY_FLEX_CANNOT_STAND_IN`).
        for slot in ("FLEX", "SUPER_FLEX", "IDP_FLEX", "BN"):
            self.assertNotIn(f'<option value="{slot}"', html, slot)

    def test_a_league_with_no_position_slot_gets_NO_CONTROL_and_a_reason(self):
        """`#365`: no dead doors. A select with only "nothing" in it is a control that cannot
        do anything, which is worse than the sentence saying why."""
        html = self.panel(placeholder_options=[])
        self.assertNotIn('name="placeholders"', html)
        self.assertIn("no position slot", html)

    def test_it_posts_to_the_same_route_as_the_format(self):
        """One write, one panel. The axes are independent in the STORE; they are set together
        because they are the same question being asked of the same league."""
        html = self.panel()
        self.assertEqual(html.count('action="/format"'), 1)
        self.assertIn('name="league_id" value="L9"', html)

    def test_it_selects_NOTHING_when_nothing_is_set(self):
        html = self.panel(placeholder_slots={})
        self.assertIn('<option value="" selected', html)

    def test_the_chosen_slot_is_selected_and_explained(self):
        lf.set_placeholder_arrangement("L9", "K")
        html = self.panel(placeholder_slots=lf.placeholder_slots("L9"))
        self.assertIn('<option value="K" selected', html)
        self.assertIn("rookie picks", html)
        # and the OTHER options are not selected, or the control would claim two answers
        self.assertEqual(html.count("selected"), 1 + html.count('value="Standard" selected'))

    def test_a_page_with_no_league_id_offers_no_control(self):
        """`#365`: a form that cannot name a league is a dead control."""
        html = LG.format_panel({}) if hasattr(LG, "format_panel") else LG.build({})
        self.assertNotIn('name="placeholders"', html)

    def test_the_control_wears_the_palette_and_is_not_a_checkbox(self):
        """`#450` shipped a checkbox and had to set `accent-color`, because a browser-default
        one renders SYSTEM BLUE -- the single control on the page not in the palette. `#451b`
        replaced it with a select, which this stylesheet already colours, so the override went
        with the control it was written for (`#399`)."""
        css = (R7 / "build_league.py").read_text()
        self.assertNotIn("accent-color", css)
        self.assertNotIn('type="checkbox"', css)
        self.assertIn(".lgu .fform select{", css)


class TheRouteCarriesBothAxes(Redirected):

    def setUp(self):
        super().setUp()
        from starlette.testclient import TestClient
        import server
        self.server = server
        self.client = TestClient(server.app)
        # `#451b`: THE ROUTE VALIDATES AGAINST THE LEAGUE'S OWN SLOTS, so a league with no
        # readable snapshot accepts nothing -- deliberately, since a cache miss must not widen
        # what a write accepts. The snapshot dir is redirected into the throwaway tree
        # alongside the store (`#432`), so nothing here touches `data/`.
        self._snapdir = ls.SNAPSHOT_DIR
        ls.SNAPSHOT_DIR = self.tmp / "snaps"
        ls.SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
        self.addCleanup(setattr, ls, "SNAPSHOT_DIR", self._snapdir)
        ls.snapshot_path("L1").write_text(json.dumps(
            {"league": {"league_id": "L1", "roster_positions": list(ROSTER)}}))

    def test_a_league_with_no_readable_snapshot_accepts_NOTHING(self):
        """A cache miss must not widen what a write accepts. The format still saves -- it is
        checked against a fixed list that needs no league -- and the slot does not."""
        r = self.post(league_id="L404", format=lf.CHOPPED, placeholders="K")
        self.assertEqual(r.status_code, 400)
        self.assertIsNone(lf.get_placeholder_arrangement("L404"))
        self.assertEqual(lf.get_format_override("L404"), "Chopped")

    def test_a_slot_THIS_LEAGUE_DOES_NOT_HAVE_is_refused(self):
        """`#451b`. The old route accepted one arrangement token for every league; this one
        asks the league. A league with no DEF slot cannot have DEF stand in for picks."""
        r = self.post(league_id="L1", format=lf.STANDARD, placeholders="DEF")
        self.assertEqual(r.status_code, 400)
        self.assertIn(b"DEF", r.content)
        self.assertIsNone(lf.get_placeholder_arrangement("L1"))

    def post(self, **fields):
        fields.setdefault("csrf", self.server.CSRF)
        return self.client.post("/format", data=fields, follow_redirects=False)

    def test_both_land_in_one_submission(self):
        r = self.post(league_id="L1", format=lf.CHOPPED, placeholders="K")
        self.assertEqual(r.status_code, 303)
        self.assertEqual(lf.get_format_override("L1"), "Chopped")
        self.assertEqual(lf.get_placeholder_arrangement("L1"), "K")

    def test_an_unchecked_box_clears_it(self):
        """A checkbox posts nothing when unchecked, so an absent field must mean OFF -- not
        "leave it as it was", which would make the control one-way."""
        self.post(league_id="L1", format=lf.CHOPPED, placeholders="K")
        self.post(league_id="L1", format=lf.CHOPPED)
        self.assertIsNone(lf.get_placeholder_arrangement("L1"))
        self.assertEqual(lf.get_format_override("L1"), "Chopped")

    def test_an_unknown_arrangement_is_named_and_not_stored(self):
        r = self.post(league_id="L1", format=lf.STANDARD, placeholders="k_as_sandwiches")
        self.assertEqual(r.status_code, 400)
        self.assertIn(b"not a slot this league has", r.content.lower())
        self.assertIsNone(lf.get_placeholder_arrangement("L1"))

    def test_and_the_notice_says_the_format_WAS_saved(self):
        """The format is written before the arrangement is checked, so a reader must not be
        left thinking nothing happened."""
        r = self.post(league_id="L1", format=lf.CHOPPED, placeholders="k_as_sandwiches")
        self.assertIn(b"The format was saved", r.content)
        self.assertEqual(lf.get_format_override("L1"), "Chopped")

    def test_without_the_token_nothing_is_written(self):
        r = self.client.post("/format", data={"csrf": "nope", "league_id": "L1",
                                              "format": lf.CHOPPED,
                                              "placeholders": "K"},
                             follow_redirects=False)
        self.assertEqual(r.status_code, 403)
        self.assertIsNone(lf.get_placeholder_arrangement("L1"))

    def test_the_write_row_names_both(self):
        _through, what = self.server.WRITES["/format"]
        self.assertIn("placeholder", what)
        self.assertIn("Best Ball", what)

    def test_the_write_is_recorded_where_the_owner_can_see_it(self):
        before = self.server.ENGINE.writes
        self.post(league_id="L1", format=lf.STANDARD, placeholders="K")
        self.assertEqual(self.server.ENGINE.writes, before + 1)
        self.assertIn("placeholder slots", self.server.ENGINE.last_write)
