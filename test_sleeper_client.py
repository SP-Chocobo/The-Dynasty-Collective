import os
import pathlib
import tempfile
import time
import unittest
from unittest import mock

import freshness
import sleeper_client as sc


class ComputePointsFromStatsTests(unittest.TestCase):
    def test_weighted_sum_matches_sleepers_own_math(self):
        stats = {"pass_yd": 300, "pass_td": 2, "rec": 5}
        scoring = {"pass_yd": 0.04, "pass_td": 4, "rec": 1}
        # 300*0.04 + 2*4 + 5*1 = 12 + 8 + 5 = 25
        self.assertAlmostEqual(sc.compute_points_from_stats(stats, scoring), 25.0)

    def test_missing_stat_category_contributes_zero(self):
        stats = {"pass_yd": 100}
        scoring = {"pass_yd": 0.04, "rec": 1}  # no "rec" in stats at all
        self.assertAlmostEqual(sc.compute_points_from_stats(stats, scoring), 4.0)

    def test_zero_stat_value_contributes_nothing(self):
        stats = {"fum_lost": 0, "pass_yd": 100}
        scoring = {"fum_lost": -2, "pass_yd": 0.04}
        self.assertAlmostEqual(sc.compute_points_from_stats(stats, scoring), 4.0)

    def test_none_stats_or_scoring_is_a_safe_zero(self):
        self.assertEqual(sc.compute_points_from_stats(None, {"rec": 1}), 0.0)
        self.assertEqual(sc.compute_points_from_stats({"rec": 5}, None), 0.0)
        self.assertEqual(sc.compute_points_from_stats(None, None), 0.0)

    def test_result_is_rounded_to_two_decimals(self):
        stats = {"rush_yd": 33}
        scoring = {"rush_yd": 0.1}
        self.assertEqual(sc.compute_points_from_stats(stats, scoring), 3.3)


class FindRosterForUserTests(unittest.TestCase):
    def test_finds_the_matching_roster(self):
        rosters = [{"owner_id": "111", "roster_id": 1}, {"owner_id": "222", "roster_id": 2}]
        self.assertEqual(sc.find_roster_for_user(rosters, "222")["roster_id"], 2)

    def test_no_match_returns_none(self):
        rosters = [{"owner_id": "111", "roster_id": 1}]
        self.assertIsNone(sc.find_roster_for_user(rosters, "999"))

    def test_empty_roster_list_returns_none(self):
        self.assertIsNone(sc.find_roster_for_user([], "111"))


class GetMatchupsTests(unittest.TestCase):
    """Unlike the rest of this client's thin HTTP wrappers (none of which are unit-tested --
    see get_rosters/get_traded_picks/etc.), this one gets its own test: it's a brand new,
    previously-unused endpoint, and an off-by-one in the URL path would otherwise be a
    completely silent failure (fails soft to [], same as a genuinely empty week)."""

    def _client(self) -> sc.SleeperClient:
        return sc.SleeperClient(cache_dir=tempfile.mkdtemp())

    def test_calls_the_documented_matchups_path(self):
        client = self._client()
        with mock.patch.object(client, "_get", return_value=[{"roster_id": 1}]) as mock_get:
            result = client.get_matchups("123456", 4)
        mock_get.assert_called_once_with("/league/123456/matchups/4")
        self.assertEqual(result, [{"roster_id": 1}])

    def test_none_response_is_a_safe_empty_list(self):
        client = self._client()
        with mock.patch.object(client, "_get", return_value=None):
            self.assertEqual(client.get_matchups("123456", 4), [])


class FindOpponentRosterIdTests(unittest.TestCase):
    def test_finds_the_paired_roster_on_either_side(self):
        matchups = [
            {"roster_id": 1, "matchup_id": 5}, {"roster_id": 2, "matchup_id": 5},
            {"roster_id": 3, "matchup_id": 6}, {"roster_id": 4, "matchup_id": 6},
        ]
        self.assertEqual(sc.find_opponent_roster_id(matchups, 1), 2)
        self.assertEqual(sc.find_opponent_roster_id(matchups, 4), 3)

    def test_null_matchup_id_reads_as_no_opponent(self):
        # Sleeper's own representation of "no matchup yet" (a bye, or preseason).
        matchups = [{"roster_id": 1, "matchup_id": None}, {"roster_id": 2, "matchup_id": None}]
        self.assertIsNone(sc.find_opponent_roster_id(matchups, 1))

    def test_roster_not_present_reads_as_no_opponent(self):
        matchups = [{"roster_id": 2, "matchup_id": 5}]
        self.assertIsNone(sc.find_opponent_roster_id(matchups, 1))

    def test_empty_matchups_reads_as_no_opponent(self):
        self.assertIsNone(sc.find_opponent_roster_id([], 1))

    def test_more_than_one_other_roster_sharing_a_matchup_id_is_left_unresolved(self):
        # A malformed/unusual payload -- never guess which of several is "the" opponent.
        matchups = [
            {"roster_id": 1, "matchup_id": 5}, {"roster_id": 2, "matchup_id": 5},
            {"roster_id": 3, "matchup_id": 5},
        ]
        self.assertIsNone(sc.find_opponent_roster_id(matchups, 1))


class LeagueFormatSummaryTests(unittest.TestCase):
    def _league(self, **overrides):
        base = {
            "name": "Test League",
            "season": "2026",
            "settings": {"type": 2, "num_teams": 12, "taxi_slots": 2},
            "scoring_settings": {"rec": 1.0},
            "roster_positions": ["QB", "RB", "RB", "WR", "WR", "TE", "FLEX", "BN", "BN"],
            "total_rosters": 12,
        }
        base.update(overrides)
        return base

    def test_dynasty_type_detected(self):
        self.assertEqual(sc.league_format_summary(self._league())["type"], "Dynasty")

    def test_keeper_and_redraft_types(self):
        self.assertEqual(sc.league_format_summary(self._league(settings={"type": 1}))["type"], "Keeper")
        self.assertEqual(sc.league_format_summary(self._league(settings={"type": 0}))["type"], "Redraft")

    def _format_with_positions(self, positions):
        return sc.league_format_summary(self._league(roster_positions=positions))

    def test_superflex_detected_from_super_flex_slot(self):
        fmt = self._format_with_positions(["QB", "SUPER_FLEX", "RB", "WR"])
        self.assertTrue(fmt["superflex"])

    def test_superflex_detected_from_two_qb_slots(self):
        fmt = self._format_with_positions(["QB", "QB", "RB", "WR"])
        self.assertTrue(fmt["superflex"])

    def test_single_qb_is_not_superflex(self):
        fmt = self._format_with_positions(["QB", "RB", "WR", "FLEX"])
        self.assertFalse(fmt["superflex"])

    def test_full_ppr_scoring_label(self):
        fmt = sc.league_format_summary(self._league(scoring_settings={"rec": 1.0}))
        self.assertEqual(fmt["scoring"], "Full PPR")

    def test_half_ppr_scoring_label(self):
        fmt = sc.league_format_summary(self._league(scoring_settings={"rec": 0.5}))
        self.assertEqual(fmt["scoring"], "Half PPR")

    def test_standard_scoring_label(self):
        fmt = sc.league_format_summary(self._league(scoring_settings={"rec": 0}))
        self.assertEqual(fmt["scoring"], "Standard")
        fmt2 = sc.league_format_summary(self._league(scoring_settings={}))
        self.assertEqual(fmt2["scoring"], "Standard")

    def test_te_premium_detected_from_bonus_rec_te(self):
        fmt = sc.league_format_summary(self._league(scoring_settings={"rec": 1.0, "bonus_rec_te": 0.5}))
        self.assertTrue(fmt["te_premium"])

    def test_no_te_premium_when_bonus_absent_or_zero(self):
        self.assertFalse(sc.league_format_summary(self._league(scoring_settings={"rec": 1.0}))["te_premium"])
        no_bonus = self._league(scoring_settings={"rec": 1.0, "bonus_rec_te": 0})
        self.assertFalse(sc.league_format_summary(no_bonus)["te_premium"])

    def test_taxi_slots_and_teams_pass_through(self):
        fmt = sc.league_format_summary(self._league())
        self.assertEqual(fmt["taxi_slots"], 2)
        self.assertEqual(fmt["teams"], 12)


class BaselineProjectionRowsTests(unittest.TestCase):
    """The refresh path that regenerates a committed baseline rankings CSV from a live sync."""

    # One real league's kicking settings, from its own Sleeper scoring_settings.
    # A real league's scoring_settings is one flat map covering every position at once,
    # so the offensive weights sit alongside the kicking ones here too.
    KICKING = {
        "xpm": 1, "xpmiss": -1, "fgmiss": -1,
        "fgm_0_19": 3, "fgm_20_29": 3, "fgm_30_39": 3, "fgm_40_49": 4, "fgm_50p": 5,
        "rec": 1,
    }
    PLAYERS = {
        "1": {"first_name": "Brandon", "last_name": "Aubrey", "team": "DAL", "position": "K"},
        "2": {"first_name": "Cam", "last_name": "Little", "team": "JAC", "position": "K"},
        "3": {"first_name": "Some", "last_name": "Receiver", "team": "SEA", "position": "WR"},
        "4": {"first_name": "Retired", "last_name": "Kicker", "team": "", "position": "K"},
    }
    PROJ = {
        "1": {"xpm": 2.5, "fgm_40_49": 0.6, "fgm_50p": 0.4},
        "2": {"xpm": 2.0, "fgm_30_39": 0.7},
        "3": {"rec": 6.0},
        "4": {"xpm": 0.0},
    }

    def _rows(self, **kwargs):
        return sc.build_baseline_projection_rows(
            self.PROJ, self.PLAYERS, self.KICKING, season_factor=17,
            source_date="2026-08-25", **kwargs)

    def test_points_are_league_scored_and_extrapolated_to_a_season(self):
        row = next(r for r in self._rows(positions=["K"]) if r["name"] == "B Aubrey")
        # 2.5*1 + 0.6*4 + 0.4*5 = 2.5 + 2.4 + 2.0 = 6.9/week -> 117.3 over 17 weeks
        self.assertAlmostEqual(row["projection"], 117.3, places=1)

    def test_position_filter_is_a_plain_filter_not_a_special_case(self):
        # Same call, different filter: nothing about K is privileged in the code path.
        self.assertEqual({r["position"] for r in self._rows(positions=["K"])}, {"K"})
        self.assertEqual({r["position"] for r in self._rows(positions=["WR"])}, {"WR"})
        self.assertEqual({r["position"] for r in self._rows()}, {"K", "WR"})

    def test_nonpositive_projections_are_dropped(self):
        # A 0-point kicker is "no projection at all", not "projected to be bad" -- keeping
        # him would drag the position's replacement rank onto an undraftable player.
        self.assertNotIn("R Kicker", [r["name"] for r in self._rows(positions=["K"])])

    def test_rank_is_dense_and_ordered_by_projection(self):
        rows = self._rows(positions=["K"])
        self.assertEqual([r["rank"] for r in rows], [float(i) for i in range(1, len(rows) + 1)])
        points = [r["projection"] for r in rows]
        self.assertEqual(points, sorted(points, reverse=True))

    def test_multi_year_columns_are_left_empty_not_faked(self):
        # Sleeper supplies no multi-year outlook, and an empty proj_3yr is genuinely
        # neutral downstream -- a stand-in value would manufacture a growth signal.
        for row in self._rows(positions=["K"]):
            self.assertEqual(row["proj_3yr"], "")
            self.assertEqual(row["trade_value"], "")

    def test_name_uses_the_committed_baseline_initial_surname_convention(self):
        self.assertIn("B Aubrey", [r["name"] for r in self._rows(positions=["K"])])

    def test_unknown_player_ids_are_skipped_rather_than_guessed(self):
        rows = sc.build_baseline_projection_rows(
            {"999": {"xpm": 3.0}}, self.PLAYERS, self.KICKING, season_factor=17)
        self.assertEqual(rows, [])

    def test_write_round_trips_into_the_baseline_csv_shape(self):
        import csv as _csv
        from pathlib import Path
        rows = self._rows(positions=["K"])
        with tempfile.TemporaryDirectory() as tmp:
            path = sc.write_baseline_projection_csv(rows, Path(tmp) / "sub" / "k.csv")
            with path.open() as handle:
                back = list(_csv.DictReader(handle))
        self.assertEqual(list(back[0].keys()), sc.BASELINE_RANKINGS_COLUMNS)
        self.assertEqual(back[0]["name"], "B Aubrey")

    def test_empty_rows_refuse_to_truncate_a_committed_baseline(self):
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "k.csv"
            target.write_text("name,team\nB Aubrey,DAL\n")
            with self.assertRaises(ValueError):
                sc.write_baseline_projection_csv([], target)
            # the existing pool survived an unreachable-API day
            self.assertIn("Aubrey", target.read_text())


class PlayersDatabaseFreshnessIsDisclosedTests(unittest.TestCase):
    """#118. The players database decides who exists, what position they play and whether they
    are hurt -- and `build_freshness_manifest` listed four sources, none of them this one.

    The sharp half is not the 24h window; it is `get_players`' SECOND `cache_path.exists()`
    branch, which returns an arbitrarily old cache when a live fetch fails. From every consumer's
    side that is indistinguishable from a healthy daily pull, so nothing anywhere could have told
    a reader that the player universe they were looking at was a week old.
    """

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.cache = pathlib.Path(self.dir) / sc.PLAYERS_CACHE_FILENAME

    def _age(self, seconds):
        self.cache.write_text("{}")
        stamp = time.time() - seconds
        os.utime(self.cache, (stamp, stamp))

    def test_a_cache_that_was_never_written_reports_absence_not_a_zero_age(self):
        """'Never fetched' and 'fetched this instant' are opposite facts. Only one is a
        duration, and reporting 0.0 for the other says the reassuring one."""
        self.assertIsNone(sc.players_cache_age_seconds(self.dir))
        self.assertEqual(sc.players_cache_basis(self.dir), sc.PLAYERS_ABSENT)

    def test_a_fresh_cache_is_within_the_window(self):
        self._age(60)
        self.assertEqual(sc.players_cache_basis(self.dir), sc.PLAYERS_WITHIN_WINDOW)

    def test_a_week_old_cache_is_beyond_the_window(self):
        """The failed-refetch case, which is the one the register item is really about."""
        self._age(7 * 86400)
        self.assertEqual(sc.players_cache_basis(self.dir), sc.PLAYERS_BEYOND_WINDOW)

    def test_the_disclosed_boundary_is_the_SAME_boundary_get_players_refetches_on(self):
        """The whole value of this disclosure is that it agrees with the code it describes. If
        `get_players` refetches at exactly MAX_AGE (it uses `age < MAX_AGE`) but the manifest
        still called that copy fresh, the manifest would be reassuring at the one moment the
        client itself had decided the data was too old."""
        self.cache.write_text("{}")
        mtime = self.cache.stat().st_mtime
        window = sc.PLAYERS_CACHE_MAX_AGE_SECONDS
        # `now` is injected so the age is EXACTLY the window -- setting an mtime and reading the
        # wall clock cannot land there, and the earlier version of this test that tried was
        # vacuous: it survived flipping `<` to `<=`.
        self.assertEqual(sc.players_cache_basis(self.dir, now=mtime + window),
                         sc.PLAYERS_BEYOND_WINDOW, "at the window, get_players refetches")
        self.assertEqual(sc.players_cache_basis(self.dir, now=mtime + window - 0.001),
                         sc.PLAYERS_WITHIN_WINDOW, "a hair inside the window is still fresh")

    def test_the_state_is_derived_every_call_never_remembered(self):
        """A stored state would go stale exactly when it mattered -- after a refresh that the
        thing holding the state did not perform."""
        self._age(7 * 86400)
        self.assertEqual(sc.players_cache_basis(self.dir), sc.PLAYERS_BEYOND_WINDOW)
        self._age(1)
        self.assertEqual(sc.players_cache_basis(self.dir), sc.PLAYERS_WITHIN_WINDOW)

    def test_the_absent_manifest_row_carries_None_date_and_None_days(self):
        """Not zeros. The manifest sorts on `(days is None, days)`, so a None lands last; a 0
        would put 'never fetched' at the top of the list beside the freshest source there is."""
        label, as_of, days = sc.players_freshness_entry(self.dir)
        self.assertIsNone(as_of)
        self.assertIsNone(days)
        self.assertIn("never fetched", label)

    def test_the_beyond_window_row_says_a_failed_refresh_keeps_using_this_copy(self):
        """The label has to name the consequence, because that is the part a reader cannot see.
        An old date alone reads as 'nobody opened the app', not 'a refresh failed and the board
        you are looking at was built from this'."""
        self._age(7 * 86400)
        label, as_of, days = sc.players_freshness_entry(self.dir)
        self.assertIn("failed refresh", label)
        self.assertEqual(days, 7)

    def test_a_fresh_row_does_not_carry_the_warning(self):
        """Non-vacuity for the test above: a label that always warned would prove nothing."""
        self._age(60)
        label, _, days = sc.players_freshness_entry(self.dir)
        self.assertNotIn("failed refresh", label)
        self.assertEqual(days, 0)

    def test_the_row_is_shaped_like_every_other_manifest_row(self):
        """(label, ISO date or None, int days or None) -- it is appended into the same list and
        sorted by the same key, so a differently shaped row would raise inside the sort."""
        self._age(3 * 86400)
        row = sc.players_freshness_entry(self.dir)
        self.assertEqual(len(row), 3)
        rows = [("A", "2026-01-01", 5), row, sc.players_freshness_entry(tempfile.mkdtemp())]
        rows.sort(key=lambda e: (e[2] is None, e[2]))
        self.assertEqual([r[2] for r in rows], [3, 5, None])

    def test_the_client_method_reads_its_OWN_cache_dir_not_the_default(self):
        """Two clients on different directories must not report each other's freshness."""
        self._age(7 * 86400)
        other = tempfile.mkdtemp()
        self.assertEqual(sc.SleeperClient(self.dir).players_cache_basis(),
                         sc.PLAYERS_BEYOND_WINDOW)
        self.assertEqual(sc.SleeperClient(other).players_cache_basis(), sc.PLAYERS_ABSENT)


class TheManifestActuallyAppendsThePlayersRowTests(unittest.TestCase):
    """Non-vacuity at the consumer. Everything above can pass while the manifest never calls it,
    which is exactly the shape #118 is an instance of: a quantity that exists and reaches nobody.

    THIS CLASS PREDICTED ITS OWN BREAKAGE AND WAS RIGHT. It used to read the manifest's SOURCE
    through `ui_source` (#136), and said why: "the manifest is a candidate for #137's hull
    extraction, and a raw app.py read would stop covering it the moment the view moves --
    silently, with the test still green."

    The extraction happened (`#300`): `build_freshness_manifest` now lives in `freshness.py`.
    `ui_source` searches only modules with a top-level `import streamlit`, and the whole point of
    the move is that freshness is NOT UI -- so the source read did not follow it. It failed
    LOUDLY rather than going green, which is exactly what choosing `ui_source` over a raw app.py
    read bought.

    The fix honours that intent by going one better: the function is now IMPORTABLE, which it was
    not while it sat inside a module whose import runs `st.set_page_config`. So these two
    guarantees are asserted BEHAVIOURALLY instead of read out of source text. A behavioural
    assertion cannot go silently green when the function moves again, from anywhere to anywhere,
    which is a stronger version of the property the docstring was reaching for."""

    class _NothingLoaded:
        """A merger with no vendor file loaded, so only the UNCONDITIONAL rows appear.

        The three vendor rows are each behind an `is_*_loaded` flag; the players row and the
        season-projection row are not. Stubbing the flags False is what isolates the two rows
        #118 and MANDATE 2.1(c) added.
        """
        is_loaded = is_free_agents_loaded = is_trade_values_loaded = False

        #: `#413`: the manifest now asks a merger for its external valuation sources' ages.
        #: Empty here, so this test keeps isolating the two rows `#118` and MANDATE 2.1(c)
        #: added -- those are unconditional, and so are the external rows, so leaving them in
        #: would make this assert about five rows instead of two.
        @staticmethod
        def external_freshness_entries(now=None):
            return []

    def test_the_players_entry_reaches_the_manifest(self):
        entries = freshness.build_freshness_manifest({}, self._NothingLoaded())
        labels = [label for label, _, _ in entries]
        self.assertIn(sc.players_freshness_entry()[0], labels,
                      "the players database is computed but never reaches the manifest")

    def test_an_undated_row_sorts_LAST_not_first(self):
        """The real property the old source-order check was a proxy for. Appending after the sort
        would leave an absent cache's row wherever it landed -- for `None` days, the TOP of the
        list, the exact opposite of what that column asks for."""
        with mock.patch.object(sc, "players_freshness_entry",
                               return_value=("Players (absent)", None, None)), \
             mock.patch.object(sc, "season_projection_freshness_entry",
                               return_value=("Season sums", "2026-11-01", 3)):
            entries = freshness.build_freshness_manifest({}, self._NothingLoaded())
        self.assertEqual([label for label, _, _ in entries], ["Season sums", "Players (absent)"])
        self.assertIsNone(entries[-1][2], "the undated row must be last, not first")


class ThePlayersSummaryIsRecordedAndMeansWhatItSays(unittest.TestCase):
    """`#410`. `sync_league` was HANDED the players payload and discarded it, in every version
    of this file, while both callers passed it in because the call warms the ~10MB cache. The
    Import Audit room (`#409`) had to print a row explaining that re-syncing would never help.

    These tests exist because the first mutation pass on `#410` caught the producer untested:
    three arms on `_players_summary` and on the snapshot key SURVIVED, since the room's own
    tests exercise only the CONSUMER with hand-built snapshots. A producer tested only through
    its consumer is a producer nothing holds to its contract.
    """

    def test_no_payload_is_None_and_not_an_empty_summary(self):
        """`#187`'s distinction, and the room reads it: `None` means this sync had nothing to
        record, while a summary of zero players means Sleeper answered with none. The row says
        different things about them, so the producer may not collapse the two."""
        self.assertIsNone(sc._players_summary(None))
        self.assertIsNone(sc._players_summary({}))

    def test_a_field_present_and_zero_counts_as_present(self):
        """Presence, not truthiness. A rookie's `years_exp` is 0, and counting truthiness would
        report every rookie as missing the field -- a plausible number about something else."""
        summary = sc._players_summary({
            "1": {"age": 24, "years_exp": 0, "injury_status": None},
            "2": {"age": None, "years_exp": 3},
        })
        self.assertEqual(2, summary["total"])
        self.assertEqual(1, summary["present"]["age"])
        self.assertEqual(2, summary["present"]["years_exp"],
                         "a years_exp of 0 is a REPORTED zero, not an absent field")
        self.assertEqual(0, summary["present"]["injury_status"])

    def test_sync_league_actually_writes_the_summary_into_the_snapshot(self):
        """The arm that survived longest: `_players_summary` can be perfect and never called.
        Asked of the snapshot dict `sync_league` builds, because calling it reaches Sleeper."""
        import ast
        import inspect
        tree = ast.parse(inspect.getsource(sc.SleeperClient.sync_league).lstrip())
        keys = {k.value for node in ast.walk(tree) if isinstance(node, ast.Dict)
                for k in node.keys if isinstance(k, ast.Constant) and isinstance(k.value, str)}
        self.assertIn("players_summary", keys,
                      "sync_league does not write players_summary, so the Import Audit room "
                      "goes back to saying the payload was thrown away")



class TheTwoWeeklyEndpointsShareOneImplementationTests(unittest.TestCase):
    """The defect this class exists for: `/stats/nfl/regular/{season}/{week}` 404s.

    `get_weekly_projections` learned years ago that Sleeper wants `season_type` in the QUERY
    STRING and wrote it in a comment. The stats side never got told -- it lived as a hand-rolled
    `_get` inside measure_projection_accuracy, and nothing caught it because that instrument
    needs `api.sleeper.app`, which the sandbox denies, so its actuals path had NEVER ONCE run
    against the real API. Measured on a networked machine, 2024 week 5:

        /stats/nfl/regular/2024/5               404, 0 rows      <- what shipped
        /stats/nfl/2024/5?season_type=regular   200, list, 2074  <- live
        /stats/nfl/2024/5                       400 bad-request

    The network half stays untestable here. The URL SHAPE and the normalisation do not, and they
    are the half that was wrong.
    """

    def _client(self):
        return sc.SleeperClient()

    def test_stats_puts_season_type_in_the_QUERY_STRING_not_the_path(self):
        client = self._client()
        with mock.patch.object(client, "_get", return_value=[]) as mock_get:
            client.get_weekly_stats("2024", 5)
        url = mock_get.call_args[0][0]
        self.assertIn("season_type=regular", url)
        self.assertNotIn("/nfl/regular/", url,
                         "season_type is back in the path -- that URL returns 404")
        self.assertIn("/stats/nfl/2024/5", url)

    def test_projections_keeps_the_same_shape(self):
        client = self._client()
        with mock.patch.object(client, "_get", return_value=[]) as mock_get:
            client.get_weekly_projections("2024", 5)
        url = mock_get.call_args[0][0]
        self.assertIn("season_type=regular", url)
        self.assertNotIn("/nfl/regular/", url)
        self.assertIn("/projections/nfl/2024/5", url)

    def test_the_two_urls_differ_ONLY_by_the_endpoint_name(self):
        """NON-VACUITY, and the property that makes one home worth having: if these ever stop
        being the same shape, one of them is being maintained and the other is not -- which is
        exactly how the stats side got left behind."""
        client = self._client()
        urls = {}
        for kind, call in (("stats", client.get_weekly_stats),
                           ("projections", client.get_weekly_projections)):
            with mock.patch.object(client, "_get", return_value=[]) as mock_get:
                call("2024", 5)
            urls[kind] = mock_get.call_args[0][0]
        self.assertEqual(urls["stats"].replace("/stats/", "/X/"),
                         urls["projections"].replace("/projections/", "/X/"))

    def test_a_LIST_payload_normalises_which_is_what_stats_actually_returns(self):
        """The live stats endpoint returns a list of records, NOT a dict. measure_projection_
        accuracy called `.items()` straight on the raw payload, so this would have raised the
        moment the URL was right -- a second defect hidden behind the first."""
        client = self._client()
        payload = [
            {"player_id": "4034", "stats": {"pts_ppr": 21.5}},
            {"player_id": "6794", "stats": {"pts_ppr": 8.0}},
            {"player_id": "9999"},                      # no stats -> dropped
            "not a record",                             # not a dict -> skipped, not raised
        ]
        with mock.patch.object(client, "_get", return_value=payload):
            out = client.get_weekly_stats("2024", 5)
        self.assertEqual(out, {"4034": {"pts_ppr": 21.5}, "6794": {"pts_ppr": 8.0}})

    def test_a_DICT_payload_still_normalises(self):
        client = self._client()
        with mock.patch.object(client, "_get",
                               return_value={"4034": {"stats": {"pts_ppr": 21.5}}}):
            self.assertEqual(client.get_weekly_stats("2024", 5), {"4034": {"pts_ppr": 21.5}})

    def test_the_two_error_postures_are_NOT_shared_and_that_is_deliberate(self):
        """MY OWN FIRST VERSION OF THIS TEST WAS WRONG, and is corrected rather than deleted.

        It asserted `get_weekly_stats` returns {} on an unreachable API -- the PROJECTIONS
        contract, applied to the stats method. It is the opposite: stats RAISE, because an empty
        result is indistinguishable from "nobody scored" and a validation record built on that
        would report the engine as catastrophically wrong about a week that never downloaded.
        The shared helper therefore shares the URL and the normalisation and NOT the try/except
        -- merging those would have destroyed a documented difference while looking tidier."""
        client = self._client()
        with mock.patch.object(client, "_get", side_effect=sc.SleeperAPIError("boom")):
            with self.assertRaises(sc.SleeperAPIError):
                client.get_weekly_stats("2024", 5)
            self.assertEqual(client.get_weekly_projections("2024", 5), {})

    def test_the_instrument_calls_the_CLIENT_and_never_hand_rolls_the_url(self):
        """Scans the CODE, not the text (#200). The bug was a raw `_get` with a literal URL in
        measure_projection_accuracy; this fails if one comes back.

        DOCSTRINGS ARE EXCLUDED, and the exclusion is the point of "scans the CODE". A docstring
        is not reachable as a URL -- it cannot be passed to `_get` no matter what it says -- so a
        string constant in documentation position is prose about an endpoint, never a call to one.
        This was found by tripping it: the module's docstring now carries a measured table naming
        /projections/nfl, written to retract a false claim about which source the board actually
        prices K and DST from, and the guard flagged the retraction as a hand-rolled URL. A guard
        that forbids DESCRIBING the bug it exists to prevent is one people route around.

        The teeth are unchanged. Every other string literal in the module is still scanned, which
        is where a hand-rolled URL would have to live to be used."""
        import ast
        from pathlib import Path
        tree = ast.parse((Path(__file__).parent / "measure_projection_accuracy.py").read_text())
        documentation = set()
        for node in ast.walk(tree):
            if not isinstance(node, (ast.Module, ast.ClassDef,
                                     ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            first = (node.body or [None])[0]
            if (isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant)
                    and isinstance(first.value.value, str)):
                documentation.add(id(first.value))
        literals = [n.value for n in ast.walk(tree)
                    if isinstance(n, ast.Constant) and isinstance(n.value, str)
                    and id(n) not in documentation]
        offenders = [s for s in literals if "/stats/nfl" in s or "/projections/nfl" in s]
        self.assertEqual(offenders, [],
                         "the instrument is building a Sleeper URL itself again; call "
                         "SleeperClient.get_weekly_stats / get_weekly_projections instead")
        calls = {n.func.attr for n in ast.walk(tree)
                 if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)}
        self.assertIn("get_weekly_stats", calls)
        self.assertIn("get_weekly_projections", calls)


class TheUrlGuardStillHasTeethTests(unittest.TestCase):
    """Non-vacuity for the docstring exclusion above. An exclusion that swallowed every literal
    would make that guard pass forever while guarding nothing -- which is exactly the failure
    mode #18 was, a check that could not see the thing it was written for."""

    def _offenders(self, source: str) -> list[str]:
        import ast
        tree = ast.parse(source)
        documentation = set()
        for node in ast.walk(tree):
            if not isinstance(node, (ast.Module, ast.ClassDef,
                                     ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            first = (node.body or [None])[0]
            if (isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant)
                    and isinstance(first.value.value, str)):
                documentation.add(id(first.value))
        return [n.value for n in ast.walk(tree)
                if isinstance(n, ast.Constant) and isinstance(n.value, str)
                and id(n) not in documentation
                and ("/stats/nfl" in n.value or "/projections/nfl" in n.value)]

    def test_a_hand_rolled_url_in_real_code_is_still_caught(self):
        """THE BUG ITSELF, in the shape it actually shipped in."""
        source = 'def go(client):\n    return client._get("/stats/nfl/regular/2024/5")\n'
        self.assertEqual(len(self._offenders(source)), 1)

    def test_a_hand_rolled_url_inside_a_function_that_HAS_a_docstring_is_still_caught(self):
        """The exclusion must skip the docstring only, not everything in a documented function."""
        source = ('def go(client):\n    """Fetch a week."""\n'
                  '    return client._get("/projections/nfl/2024/5")\n')
        self.assertEqual(len(self._offenders(source)), 1)

    def test_a_url_in_a_module_docstring_is_not_an_offender(self):
        source = '"""We read /projections/nfl here."""\nX = 1\n'
        self.assertEqual(self._offenders(source), [])

    def test_a_url_in_a_COMMENT_was_never_an_offender_and_still_is_not(self):
        """Comments are not Constant nodes at all -- recorded so nobody 'fixes' this by scanning
        text and reintroduces the thing #200 forbids."""
        source = "# /stats/nfl/regular/2024/5 is what used to ship\nX = 1\n"
        self.assertEqual(self._offenders(source), [])


class TheLiveDraftRefreshCannotTouchValuation(unittest.TestCase):
    """`#470`. THE OWNER RULED TWO BUTTONS, NOT ONE, on 2026-12-28, and the reason was never
    speed:

        "During a draft the only thing that may move is who is gone, never what anyone is
        worth. If both shift at once you cannot tell whether the board reordered because
        someone was picked or because a value changed under you."

    He also ruled that **a warning would not do; the separation does**. So what is asserted
    here is not that `refresh_draft_state` happens to leave valuation alone -- it is that it
    CANNOT reach it, because the only network calls it makes are `get_rosters` and
    `_fetch_draft_state`, and every key outside `LIVE_REFRESH_KEYS` is carried across from the
    snapshot on disk.

    THE KEY TEST IS DERIVED, NOT HAND-LISTED. `test_nothing_outside_the_allowlist_moves` works
    from the snapshot's OWN keys rather than a list of valuation fields someone has to keep
    right, so a key added to the snapshot years from now is protected the day it arrives --
    which is the whole argument for an allowlist over a denylist.
    """

    #: Every valuation-bearing key a real snapshot carries, so the fixture is the production
    #: SHAPE and not a convenient subset (`#204`). Measured off the owner's own capture.
    VALUATION_KEYS = ("projections", "season_projections", "weekly_projections",
                      "season_projection_coverage", "season_projection_regression",
                      "projection_attempts", "projection_request", "players_summary")

    def setUp(self):
        self._dir = tempfile.mkdtemp()
        self.addCleanup(lambda: __import__("shutil").rmtree(self._dir, ignore_errors=True))
        self.client = sc.SleeperClient()
        self.client.cache_dir = pathlib.Path(self._dir)
        self.existing = {
            "synced_at": 1000.0,
            "league": {"league_id": "L", "name": "Fixture"},
            "users": [{"user_id": "u1"}],
            "rosters": [{"owner_id": "u1", "players": ["1"], "starters": ["1"]}],
            "matchups": [], "nfl_state": {"week": 3, "season": "2026"},
            "traded_picks": [],
            "drafts": [{"draft_id": "d1", "status": "drafting"}],
            "draft_picks": [{"pick_no": 1, "player_id": "1"}],
            "draft_picks_for": "d1", "draft_picks_at": 900.0, "draft_error": None,
            "projections": {"1": {"pts": 10.0}},
            "season_projections": {"1": {"rec": 70.0}},
            "weekly_projections": {"3": {"1": {"rec": 4.0}}},
            "season_projection_coverage": {"weeks": [1, 2, 3]},
            "season_projection_regression": None,
            "projection_attempts": 18, "projection_request": {"season": "2026"},
            "players_summary": {"players_in_payload": 12229},
        }
        self.client._write_snapshot("L", self.existing)

    def _refresh(self, rosters=None, picks=None, drafts=None, boom=None):
        rosters = [{"owner_id": "u1", "players": ["1", "2"], "starters": ["1", "2"]}] \
            if rosters is None else rosters
        picks = [{"pick_no": 1, "player_id": "1"}, {"pick_no": 2, "player_id": "2"}] \
            if picks is None else picks
        drafts = [{"draft_id": "d1", "status": "drafting"}] if drafts is None else drafts

        def _rosters(_self, _lid):
            # UNBOUND: `mock.patch.object` on the class replaces the function, so `self`
            # arrives as the first argument here just as it does for the lambdas below.
            if boom:
                raise boom
            return rosters
        with mock.patch.object(sc.SleeperClient, "get_rosters", _rosters), \
             mock.patch.object(sc.SleeperClient, "get_drafts", lambda s, lid: drafts), \
             mock.patch.object(sc.SleeperClient, "get_draft_picks", lambda s, did: picks):
            return self.client.refresh_draft_state("L")

    def _on_disk(self):
        import json
        return json.loads((pathlib.Path(self._dir) / "L_latest.json").read_text())

    def test_the_picks_and_rosters_really_do_move(self):
        # NON-VACUITY FIRST. Every assertion below is about what does NOT change, and all of
        # them would pass on a function that did nothing at all.
        report = self._refresh()
        self.assertTrue(report["ok"], report["why"])
        self.assertEqual(report["picks"], 2)
        self.assertEqual(report["rosters"], 1)
        after = self._on_disk()
        self.assertEqual(len(after["draft_picks"]), 2)
        self.assertEqual(after["rosters"][0]["players"], ["1", "2"])

    def test_nothing_outside_the_allowlist_moves(self):
        """THE GUARANTEE, derived from the snapshot's own keys rather than a hand-list."""
        import json
        before = self._on_disk()
        self._refresh()
        after = self._on_disk()
        self.assertEqual(set(before) - sc.LIVE_REFRESH_KEYS,
                         set(after) - set(sc.LIVE_REFRESH_KEYS) - {"live_refreshed_at"},
                         "a live refresh added or removed a key outside the allowlist")
        for key in sorted(set(before) - sc.LIVE_REFRESH_KEYS):
            with self.subTest(key=key):
                self.assertEqual(
                    json.dumps(before[key], sort_keys=True, default=str),
                    json.dumps(after[key], sort_keys=True, default=str),
                    f"{key} changed under a live-draft refresh. The owner's ruling is that "
                    f"this button must be INCAPABLE of touching valuation; a key outside "
                    f"LIVE_REFRESH_KEYS moving means the carry-over stopped being the default")

    def test_every_valuation_key_is_outside_the_allowlist(self):
        # The other direction, so the allowlist cannot be widened into valuation by accident.
        for key in self.VALUATION_KEYS:
            with self.subTest(key=key):
                self.assertIn(key, self.existing, "the fixture stopped carrying this key")
                self.assertNotIn(key, sc.LIVE_REFRESH_KEYS,
                                 f"{key} is valuation-bearing and the live refresh may write it")

    def test_synced_at_is_not_advanced(self):
        """It dates the WHOLE snapshot and every freshness surface reads it. Advancing it here
        would tell the owner his projections were fetched moments ago (`#414`)."""
        self._refresh()
        after = self._on_disk()
        self.assertEqual(after["synced_at"], 1000.0)
        self.assertGreater(after["live_refreshed_at"], 1000.0,
                           "the refresh left no date of its own, so nothing can say how old "
                           "the picks on screen are")

    def test_no_timestamped_sibling_is_written(self):
        """`_write_snapshot` names the sibling after `synced_at`, which this does not move --
        so calling it would OVERWRITE the file the original sync left, replacing a record of
        what that sync returned with something it did not."""
        self._refresh()
        siblings = sorted(p.name for p in pathlib.Path(self._dir).glob("L_*.json")
                          if not p.name.endswith("_latest.json"))
        self.assertEqual(siblings, ["L_1000.json"],
                         "a live refresh wrote or replaced a timestamped snapshot")
        import json
        original = json.loads((pathlib.Path(self._dir) / "L_1000.json").read_text())
        self.assertEqual(len(original["draft_picks"]), 1,
                         "the original sync's record was overwritten by the refresh")

    def test_a_league_with_no_snapshot_is_refused_by_name(self):
        self.client.cache_dir = pathlib.Path(tempfile.mkdtemp())
        report = self._refresh()
        self.assertFalse(report["ok"])
        self.assertIn("no snapshot on disk", report["why"])
        self.assertIn("full sync wearing this button's name", report["why"],
                      "the refusal does not say WHY a live refresh cannot just fetch it")

    def test_a_failed_fetch_writes_nothing_and_says_so(self):
        """The owner's ruling, same date: a failed refresh carries on with what is on disk and
        says so. Nothing written means the board is still showing what it was showing."""
        import json
        before = json.dumps(self._on_disk(), sort_keys=True)
        report = self._refresh(boom=RuntimeError("Sleeper said no"))
        self.assertFalse(report["ok"])
        self.assertIn("nothing was written", report["why"])
        self.assertIn("Sleeper said no", report["why"], "the cause is not named")
        self.assertEqual(json.dumps(self._on_disk(), sort_keys=True), before,
                         "a failed refresh changed the snapshot")

    def test_a_draft_that_will_not_answer_degrades_rather_than_aborting(self):
        # `_fetch_draft_state` swallows its own failure and reports it, so the ROSTERS still
        # land -- which is the posture `sync_league` has always had.
        with mock.patch.object(sc.SleeperClient, "get_rosters",
                               lambda s, lid: [{"owner_id": "u1", "players": ["9"]}]), \
             mock.patch.object(sc.SleeperClient, "get_drafts",
                               lambda s, lid: (_ for _ in ()).throw(RuntimeError("no draft"))):
            report = self.client.refresh_draft_state("L")
        self.assertTrue(report["ok"], report["why"])
        after = self._on_disk()
        self.assertEqual(after["rosters"][0]["players"], ["9"])
        self.assertIn("no draft", str(after["draft_error"]))

    def test_the_draft_fetch_has_ONE_home(self):
        """`sync_league` and `refresh_draft_state` must not each decide which draft a league's
        picks belong to (`#126`). Mutating the shared helper has to move BOTH."""
        seen = []

        def _spy(self_, lid):
            seen.append(lid)
            return [], None, None, None, "spied"
        with mock.patch.object(sc.SleeperClient, "_fetch_draft_state", _spy), \
             mock.patch.object(sc.SleeperClient, "get_rosters", lambda s, lid: []):
            self.client.refresh_draft_state("L")
        self.assertEqual(seen, ["L"],
                         "refresh_draft_state does not route through the shared draft fetch")
        self.assertEqual(self._on_disk()["draft_error"], "spied")


if __name__ == "__main__":
    unittest.main()
