"""`#448`. "How old is this" had FIVE homes and THREE answers, and the league list had none.

MEASURED BEFORE ANY OF THIS WAS WRITTEN, on the same inputs:

    age     live_chrome   build_audit   build_draft + server.py (byte-identical copies)
    0s      &mdash;       moments ago   0s ago
    45s     0m ago        moments ago   45s ago
    90s     1m ago        1m ago        2m ago      <- one ROUNDS, two TRUNCATE
    3d      72h ago       3d ago        4320m ago
    21d     504h ago      21d ago       30240m ago

Two of those become unreadable at exactly the ages that matter most, and `live_chrome`'s
`&mdash;` for a MEASURED ZERO is `#187` inverted -- the absence mark standing in for a value
that was measured and is simply small.

AND THE LEAGUE LIST ANSWERED THE WRONG QUESTION. Its header took `max()` across every league,
so one league synced a minute ago made eight stale ones look current:

    two leagues, one synced 60s ago and one 4 days ago
      header       "synced 1m ago"          <- the newest
      row "fresh"  carries no time at all
      row "stale"  carries no time at all

"Is my data current?" is answered by the WORST league. Both figures are carried now, the page
leads with the oldest, and each league's own age is in the popover beside the Resync that fixes
it -- not on the row, because twelve repetitions of a fact that matters for one league is the
thing the owner's standing rule singles out.

THE VERB STAYS WITH THE SURFACE. `age_phrase` returns "4d ago"; "synced" and "pulled" belong to
the pages that say them. That is the rule `front_claims` already follows: the engine returns the
label, the surface writes the sentence.
"""
import importlib.util
import json
import pathlib
import re
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "ui_explore" / "round7"))
sys.path.insert(0, str(ROOT / "ui_explore" / "round5"))

import live_source as ls  # noqa: E402
import ui_source  # noqa: E402

R7 = ROOT / "ui_explore" / "round7"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


LAND = _load("r7_landing_t448", R7 / "build_landing.py")

MINUTE, HOUR, DAY = 60, 3600, 86400


def _board(age_seconds):
    """A board in PRODUCTION'S SHAPE, read off the committed fixture rather than invented.

    The engine-measurement skill's whole subject is that a hand-built input missing a field is
    not "the same record with one field absent" -- it is a different record, and the failure is
    a plausible number about something else.
    """
    board = json.loads((ROOT / "ui_explore" / "draft_fixture.json").read_text())["draft_board"]
    return dict(board, picks_age_seconds=age_seconds)


# ---------------------------------------------------------------------------------------------
# the producer


class TheBucketsHaveOneHome(unittest.TestCase):

    def test_an_unmeasured_age_is_None_not_a_zero_and_not_a_blank(self):
        """`#187`. The caller renders its own reason, because why an age is missing differs by
        surface and a producer that guessed the sentence would be answering a question it
        cannot see."""
        self.assertIsNone(ls.age_phrase(None))
        self.assertIsNone(ls.age_phrase(None, finest=ls.AGE_SECONDS))

    def test_a_MEASURED_zero_is_a_value_not_an_absence(self):
        """`live_chrome` printed `&mdash;` here -- the absence mark for a number that was
        measured and is simply small. That is `#187` run backwards."""
        self.assertEqual(ls.age_phrase(0), "moments ago")
        self.assertEqual(ls.age_phrase(0, finest=ls.AGE_SECONDS), "0s ago")

    def test_it_TRUNCATES_and_never_rounds(self):
        """At 90 seconds, "2m ago" says two minutes have passed and they have not. Two of the
        three old homes already truncated; the third is the one this corrects."""
        self.assertEqual(ls.age_phrase(90), "1m ago")
        self.assertEqual(ls.age_phrase(119), "1m ago")
        self.assertEqual(ls.age_phrase(120), "2m ago")

    def test_the_seconds_bucket_only_when_the_caller_asks(self):
        """A board pulled 45 seconds ago is a different thing from one pulled 5 minutes ago; a
        league synced 45 seconds ago is not. One parameter, so the buckets stay in one home."""
        self.assertEqual(ls.age_phrase(45), "moments ago")
        self.assertEqual(ls.age_phrase(45, finest=ls.AGE_SECONDS), "45s ago")

    def test_above_a_minute_the_two_granularities_agree(self):
        for s in (60, 90, 600, 2 * HOUR, 5 * DAY):
            with self.subTest(seconds=s):
                self.assertEqual(ls.age_phrase(s), ls.age_phrase(s, finest=ls.AGE_SECONDS))

    def test_THE_DAY_BUCKET_EXISTS_which_is_the_504h_fix(self):
        self.assertEqual(ls.age_phrase(3 * DAY), "3d ago")
        self.assertEqual(ls.age_phrase(21 * DAY), "21d ago")
        self.assertNotIn("504", ls.age_phrase(21 * DAY))

    def test_the_hour_bucket_runs_to_48_and_then_stops(self):
        self.assertEqual(ls.age_phrase(47 * HOUR), "47h ago")
        self.assertEqual(ls.age_phrase(49 * HOUR), "2d ago")

    def test_the_minute_bucket_runs_to_60_and_then_stops(self):
        self.assertEqual(ls.age_phrase(59 * MINUTE), "59m ago")
        self.assertEqual(ls.age_phrase(60 * MINUTE), "1h ago")

    def test_a_clock_that_ran_backwards_does_not_print_a_negative_age(self):
        """A snapshot stamped in the future is a broken clock, not a negative age. `age_seconds`
        already clamps; this says the words do too, so the two cannot disagree."""
        self.assertEqual(ls.age_phrase(-500), "moments ago")
        self.assertEqual(ls.age_phrase(-500, finest=ls.AGE_SECONDS), "0s ago")

    def test_it_never_ships_the_verb(self):
        """"synced" and "pulled" are the surfaces' words. A producer that shipped one would
        make this page's voice a thing every other surface had to override."""
        for s in (0, 45, 90, 5 * HOUR, 9 * DAY):
            got = ls.age_phrase(s, finest=ls.AGE_SECONDS)
            self.assertNotIn("synced", got)
            self.assertNotIn("pulled", got)


class NoSurfaceSpellsItsOwnBuckets(unittest.TestCase):
    """THE RATCHET THAT STOPS THE FIFTH HOME COMING BACK.

    `#126` says a fact lives in exactly one place and that most defects here are a second copy
    that drifted. This one had drifted four ways. A scanner, not a list of files to remember.
    """

    #: Two files, each with its reason, and a test below that CHECKS the second reason rather
    #: than trusting it. A list of FILES is safe where a list of places to check is not: a new
    #: module is policed by default, which is the failure mode `#393` and `#394` are about.
    EXEMPT = {
        #: the producer itself.
        "live_source.py",
        #: `app.py` formats `merger.staleness_days` and `merger.free_agents_staleness_days` --
        #: already a DAY COUNT from `data_merger`, not a duration this function buckets. A
        #: different quantity with a different producer, so `age_phrase` is not its one home.
        #: Found by this scanner on its first run, which is the scanner working; recorded
        #: rather than collapsed, because `app.py` is being retired and widening this item
        #: into it would be scope it has not earned.
        "app.py",
    }

    def _offenders(self):
        pattern = re.compile(r'["\'][^"\']*\{[^}]*\}\s*[smhd] ago')
        hits = {}
        for path in sorted(ROOT.glob("*.py")) + sorted(R7.glob("*.py")):
            if path.name in self.EXEMPT or path.name.startswith("test_"):
                continue
            for i, line in enumerate(path.read_text().splitlines(), 1):
                if line.lstrip().startswith("#"):
                    continue
                if pattern.search(line):
                    hits.setdefault(path.name, []).append((i, line.strip()[:90]))
        return hits

    def test_nothing_outside_the_producer_formats_an_age(self):
        hits = self._offenders()
        self.assertEqual({}, hits,
                         "these spell their own age buckets instead of placing "
                         f"`live_source.age_phrase`, which is how five of them drifted: {hits}")

    def test_the_app_py_exemption_is_what_it_claims_to_be(self):
        """AN EXEMPTION NOBODY CHECKS IS A HOLE. Every hit in the UI surface must be a DAY
        count off a `*_staleness_days` producer -- if one ever formats seconds into buckets there, this
        fails and the exemption has to be re-argued."""
        # `#390`: NEVER READ `app.py` OFF DISK IN A TEST. `ui_source.text()` is the one home
        # for the UI surface, and an `app.py` read stops covering anything the moment a view is
        # extracted -- which is exactly what this project is doing to that file. Caught by
        # `test_ui_source`'s scanner on this module's first full run, which is the gate working
        # on the session that wrote it.
        pattern = re.compile(r'["\'][^"\']*\{[^}]*\}\s*[smhd] ago')
        lines = ui_source.text().splitlines()
        bad = []
        for i, line in enumerate(lines, 1):
            if line.lstrip().startswith("#") or not pattern.search(line):
                continue
            # The day count is assigned a line or two above the line that spells it, so the
            # window is where the provenance is -- not the formatting line itself.
            window = "\n".join(lines[max(0, i - 4):i])
            if "d ago" not in line or "staleness_days" not in window:
                bad.append((i, line.strip()[:90]))
        self.assertEqual([], bad,
                         f"the UI surface formats an age that is NOT a staleness_days "
                         f"count: {bad}")

    def test_the_scanner_can_actually_see_one(self):
        """`#352`: a verification that cannot fail is not one. This proves the pattern matches
        the shape it is hunting -- the exact expression `build_draft` and `server.py` shared."""
        self.assertRegex('f"pulled {age / 60:.0f}m ago"',
                         r'["\'][^"\']*\{[^}]*\}\s*[smhd] ago')
        self.assertRegex('f"synced {hours}h ago"', r'["\'][^"\']*\{[^}]*\}\s*[smhd] ago')


# ---------------------------------------------------------------------------------------------
# the header


class TheHeaderLeadsWithTheWORSTLeague(unittest.TestCase):

    def chrome(self, *ages):
        import time
        now = time.time()
        pairs = [(f"L{i}", {"_provenance": {"synced_at": now - a}} if a is not None
                  else {"_provenance": {}}) for i, a in enumerate(ages)]
        return ls.live_chrome(pairs, {}, None)["sleeper"]

    def test_the_figure_it_leads_with_is_the_oldest(self):
        sl = self.chrome(MINUTE, 4 * DAY)
        self.assertEqual(sl["synced_oldest_human"], "4d ago")

    def test_and_the_newest_is_carried_beside_it_not_discarded(self):
        sl = self.chrome(MINUTE, 4 * DAY)
        self.assertEqual(sl["synced_newest_human"], "1m ago")

    def test_the_count_is_the_leagues_that_HAVE_a_time(self):
        """A league whose snapshot carries no `synced_at` is not part of "oldest of N" -- it
        was never in the comparison, and counting it would overstate what was measured."""
        self.assertEqual(self.chrome(MINUTE, 4 * DAY, None)["synced_count"], 2)

    def test_the_basis_says_WHICH_figure_leads(self):
        self.assertIn("OLDEST", self.chrome(MINUTE, 4 * DAY)["synced_at_basis"])

    def test_nothing_carrying_a_time_is_an_absence_with_its_reason(self):
        sl = self.chrome(None, None)
        self.assertEqual(sl["synced_oldest_human"], "&mdash;")
        self.assertEqual(sl["synced_count"], 0)
        self.assertIn("ABSENT", sl["synced_at_basis"])
        self.assertNotIn("0m ago", sl["synced_oldest_human"])

    def test_a_three_week_old_league_is_readable(self):
        self.assertEqual(self.chrome(21 * DAY)["synced_oldest_human"], "21d ago")

    def test_one_league_is_its_own_oldest_and_newest(self):
        sl = self.chrome(4 * HOUR)
        self.assertEqual(sl["synced_oldest_human"], sl["synced_newest_human"])
        self.assertEqual(sl["synced_count"], 1)


class TheSentenceStatesWhatItIsComparing(unittest.TestCase):

    def test_one_league_claims_no_comparison(self):
        got = LAND.sync_sentence({"synced_oldest_human": "4h ago",
                                  "synced_newest_human": "4h ago", "synced_count": 1})
        self.assertIn("synced", got)
        self.assertNotIn("oldest of", got)

    def test_several_that_agree_claim_no_comparison_either(self):
        """`#56`: a bound is not a threshold. The contrast is named on a difference of FACT --
        the two phrases differ -- never on a magnitude nobody has argued for."""
        got = LAND.sync_sentence({"synced_oldest_human": "1m ago",
                                  "synced_newest_human": "1m ago", "synced_count": 9})
        self.assertNotIn("oldest of", got)
        self.assertNotIn("newest", got)

    def test_several_that_differ_name_both_and_how_many(self):
        got = LAND.sync_sentence({"synced_oldest_human": "21d ago",
                                  "synced_newest_human": "1m ago", "synced_count": 9})
        self.assertIn("oldest of 9", got)
        self.assertIn("21d ago", got)
        self.assertIn("newest", got)

    def test_the_oldest_is_the_emphasised_figure(self):
        got = LAND.sync_sentence({"synced_oldest_human": "21d ago",
                                  "synced_newest_human": "1m ago", "synced_count": 9})
        self.assertIn("<b>21d ago</b>", got)
        self.assertNotIn("<b>1m ago</b>", got)

    def test_the_contrast_clause_does_not_break_across_lines(self):
        """Right-aligned in a narrow column it left "ago" alone on its own line. Found by
        rendering at 390px, which is also where `#445` found the only real clip the desktop
        pass had ever missed."""
        got = LAND.sync_sentence({"synced_oldest_human": "21d ago",
                                  "synced_newest_human": "moments ago", "synced_count": 9})
        tail = got.split('class="dimr"')[1]
        self.assertNotIn(" ", tail.split(">", 1)[1].split("</span")[0])

    def test_no_sync_time_anywhere_is_an_absence_carrying_its_reason(self):
        got = LAND.sync_sentence({"synced_oldest_human": "&mdash;",
                                  "synced_newest_human": "&mdash;", "synced_count": 0})
        self.assertIn('class="absent"', got)
        self.assertIn("no league", got)

    def test_a_chrome_block_missing_the_keys_entirely_does_not_crash(self):
        """The fixture is hand-maintainable and a page that fails to build is strictly worse
        than one that renders an honest absence."""
        self.assertIn('class="absent"', LAND.sync_sentence({}))


# ---------------------------------------------------------------------------------------------
# the row, and the page that has no clock


class EachLeaguesOwnAgeReachesItsPopover(unittest.TestCase):

    FX = {"team": "T", "league_name": "L", "current_week": 3, "structural_holes": ["K"]}

    def rows(self, as_of=None):
        return LAND.league_rows_from([("L1", dict(self.FX))], set(), None, as_of)

    def test_the_row_carries_what_it_was_given(self):
        att, _, _ = self.rows({"L1": "Last synced 4h ago."})
        self.assertEqual(att[0]["as_of"], "Last synced 4h ago.")

    def test_it_is_PER_LEAGUE_not_one_figure_for_all_of_them(self):
        att, quiet, _ = LAND.league_rows_from(
            [("L1", dict(self.FX)), ("L2", dict(self.FX))], set(), None,
            {"L1": "Last synced 1m ago.", "L2": "Last synced 21d ago."})
        got = {r["seat"]: r["as_of"] for r in att + quiet}
        self.assertEqual(got, {"L1": "Last synced 1m ago.", "L2": "Last synced 21d ago."})

    def test_the_popover_places_it(self):
        att, _, _ = self.rows({"L1": "Last synced 4h ago."})
        self.assertIn("Last synced 4h ago.", LAND.row_html(att[0], 0))

    def test_a_page_with_no_clock_renders_no_as_of_AT_ALL(self):
        """NOT an empty element and not a stale date. `make_draft_fixture` rendered
        "pulled 535339m ago" by computing an age against a frozen fixture; a landing page
        doing the same would say "847d ago" on twelve example rows. A standalone file has no
        clock to be stale against, so it makes no claim."""
        att, _, _ = self.rows()
        self.assertIsNone(att[0]["as_of"])
        self.assertNotIn('class="asof"', LAND.row_html(att[0], 0))

    def test_the_COMMITTED_landing_page_makes_no_as_of_claim(self):
        self.assertNotIn('class="asof"', (R7 / "landing.html").read_text())

    def test_and_it_does_not_name_a_key_the_producer_stopped_writing(self):
        """`#448` renamed `synced_at_human` rather than redefining it, so that every consumer
        had to be looked at. This is the committed page agreeing."""
        fixture = json.loads((R7 / "landing_fixture.json").read_text())
        self.assertNotIn("synced_at_human", fixture["sleeper"])
        self.assertIn("synced_oldest_human", fixture["sleeper"])


class TheServerMeasuresEachLeagueAtRequestTime(unittest.TestCase):

    def phrases(self, *stamps):
        import server
        import time
        now = time.time()
        pairs = [(f"L{i}", {"_provenance": {"synced_at": now - s} if s is not None else {}})
                 for i, s in enumerate(stamps)]
        return server._as_of_phrases(pairs)

    def test_a_known_stamp_becomes_a_labelled_sentence(self):
        got = self.phrases(4 * HOUR)["L0"]
        self.assertEqual(got, "Last synced 4h ago.")

    def test_a_missing_stamp_KEEPS_THE_LABEL(self):
        """FOUND BY RENDERING. `absent()` is an em dash whose reason lives in a `title`, which
        is right beside a named field and wrong on its own: rendered bare it was a dash alone
        on a line under a sentence about resyncing, saying neither what was missing nor why.
        `#409` is the same defect -- an empty-state page that rendered its entire reason as an
        em dash."""
        got = self.phrases(None)["L0"]
        self.assertTrue(got.startswith("Last synced "), got)
        self.assertIn('class="absent"', got)

    def test_and_that_absence_carries_its_reason(self):
        self.assertIn("carries no sync time", self.phrases(None)["L0"])

    def test_one_entry_per_league_each_measured_separately(self):
        got = self.phrases(MINUTE, 21 * DAY, None)
        self.assertEqual(set(got), {"L0", "L1", "L2"})
        self.assertEqual(got["L0"], "Last synced 1m ago.")
        self.assertEqual(got["L1"], "Last synced 21d ago.")

    def test_it_places_the_producers_phrase_rather_than_spelling_one(self):
        src = (ROOT / "server.py").read_text()
        self.assertIn("ls.age_phrase(ls.age_seconds(stamp))", src)


class TheOtherSurfacesPlaceTheSamePhrase(unittest.TestCase):

    def test_the_draft_strip_keeps_its_SECONDS_because_a_board_is_seconds_old(self):
        draft = _load("r7_draft_t448", R7 / "build_draft.py")
        got = draft.clock_strip(_board(45))
        self.assertIn("45s ago", got)

    def test_and_gains_the_buckets_it_never_had(self):
        """It had two: seconds and minutes. A board pulled three hours ago read "180m ago"."""
        draft = _load("r7_draft_t448", R7 / "build_draft.py")
        got = draft.clock_strip(_board(3 * HOUR))
        self.assertIn("3h ago", got)
        self.assertNotIn("180m", got)

    def test_the_audit_row_keeps_its_verb_and_loses_its_buckets(self):
        audit = _load("r7_audit_t448", R7 / "build_audit.py")
        self.assertEqual(audit.age_text(9 * MINUTE), "synced 9m ago")
        self.assertEqual(audit.age_text(21 * DAY), "synced 21d ago")

    def test_an_unmeasured_audit_age_says_nothing_rather_than_zero(self):
        audit = _load("r7_audit_t448", R7 / "build_audit.py")
        self.assertEqual(audit.age_text(None), "")

    def test_the_committed_audit_page_did_not_move(self):
        """The collapse had to be behaviour-preserving where the old answer was already right.
        540s reads "synced 9m ago" before and after."""
        self.assertIn("synced 9m ago", (R7 / "audit.html").read_text())

    def test_the_committed_draft_page_moved_and_this_is_why(self):
        """100.35 seconds. The old expression ROUNDED to "2m ago", which says two minutes have
        passed when they have not. This is the correction, stated rather than hidden."""
        page = (R7 / "draft.html").read_text()
        self.assertIn("pulled 1m ago", page)
        self.assertNotIn("pulled 2m ago", page)
