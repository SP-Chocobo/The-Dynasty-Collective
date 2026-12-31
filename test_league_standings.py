"""league_standings is a pure read over Sleeper's own roster.settings fields -- these tests
pin that every value is a direct, unmodified read (or an honest zero-default), and that
sorting follows the league's real record, never an invented rating."""

import unittest

from league_standings import (has_displayable_record, has_record, standings_ranks,
                              team_standings)


def _roster(roster_id, **settings_overrides) -> dict:
    settings = {"wins": 0, "losses": 0, "ties": 0, "fpts": 0, "fpts_decimal": 0,
                "fpts_against": 0, "fpts_against_decimal": 0}
    settings.update(settings_overrides)
    return {"roster_id": roster_id, "settings": settings}


class TeamStandingsTests(unittest.TestCase):
    def test_wins_losses_ties_pass_through_unmodified(self):
        rows = team_standings([_roster(1, wins=9, losses=4, ties=1)], {1: "Squad A"})
        self.assertEqual(rows[0]["wins"], 9)
        self.assertEqual(rows[0]["losses"], 4)
        self.assertEqual(rows[0]["ties"], 1)

    def test_team_label_resolved_from_owner_names(self):
        rows = team_standings([_roster(1)], {1: "The Sicko Six"})
        self.assertEqual(rows[0]["team"], "The Sicko Six")

    def test_missing_owner_name_falls_back_to_roster_label(self):
        rows = team_standings([_roster(7)], {})
        self.assertEqual(rows[0]["team"], "Roster 7")

    def test_points_combine_whole_and_decimal_fields(self):
        rows = team_standings([_roster(1, fpts=110, fpts_decimal=42)], {1: "X"})
        self.assertEqual(rows[0]["points_for"], 110.42)

    def test_points_against_also_combines_whole_and_decimal(self):
        rows = team_standings([_roster(1, fpts_against=98, fpts_against_decimal=7)], {1: "X"})
        self.assertEqual(rows[0]["points_against"], 98.07)

    def test_missing_settings_block_reads_as_absent_not_as_a_zero_record(self):
        # Was `assertEqual(rows[0]["wins"], 0)`: a roster Sleeper reported no settings for
        # rendered identically to a team that has played and stands at 0-0-0, and the League
        # view then STATED "no games played yet this season (0-0 across the board)" off it.
        rows = team_standings([{"roster_id": 1}], {1: "X"})
        self.assertIsNone(rows[0]["wins"])
        self.assertIsNone(rows[0]["losses"])
        self.assertIsNone(rows[0]["ties"])
        self.assertIsNone(rows[0]["points_for"])
        self.assertFalse(has_record(rows[0]))

    def test_a_measured_zero_record_is_still_a_zero_not_an_absence(self):
        # The other half of the same contract: 0-0-0 with points reported is a real, measured
        # standing and must keep rendering as the number 0.
        rows = team_standings([_roster(1)], {1: "X"})
        self.assertEqual(rows[0]["wins"], 0)
        self.assertEqual(rows[0]["points_for"], 0.0)
        self.assertTrue(has_record(rows[0]))

    def test_an_explicit_null_field_is_absent_not_zero(self):
        # `.get(k, 0) or 0` collapsed an explicit null the same way it collapsed a missing key.
        rows = team_standings([{"roster_id": 1, "settings": {"wins": None, "losses": 2, "ties": 0}}], {1: "X"})
        self.assertIsNone(rows[0]["wins"])
        self.assertEqual(rows[0]["losses"], 2)
        self.assertFalse(has_record(rows[0]))

    def test_a_reported_whole_with_no_decimal_remainder_keeps_the_total_it_has(self):
        rows = team_standings([{"roster_id": 1, "settings": {"fpts": 88}}], {1: "X"})
        self.assertEqual(rows[0]["points_for"], 88.0)

    def test_teams_with_no_record_order_last_and_never_outrank_a_measured_one(self):
        rows = team_standings(
            [{"roster_id": 1}, _roster(2, wins=0, losses=1), {"roster_id": 3}],
            {1: "Zeta", 2: "Beaten", 3: "Alpha"},
        )
        # The 0-1 team is measured and outranks both unreported ones, which sort last
        # alphabetically among themselves rather than being compared as numbers.
        self.assertEqual([r["team"] for r in rows], ["Beaten", "Alpha", "Zeta"])

    def test_sorted_by_wins_descending_first(self):
        rows = team_standings(
            [_roster(1, wins=5), _roster(2, wins=9), _roster(3, wins=7)], {1: "A", 2: "B", 3: "C"},
        )
        self.assertEqual([r["team"] for r in rows], ["B", "C", "A"])

    def test_points_for_is_the_tiebreak_when_wins_are_equal(self):
        rows = team_standings(
            [_roster(1, wins=6, fpts=1000), _roster(2, wins=6, fpts=1200)], {1: "A", 2: "B"},
        )
        self.assertEqual([r["team"] for r in rows], ["B", "A"])

    def test_never_computes_a_rating_or_score_field(self):
        rows = team_standings([_roster(1, wins=8, fpts=1100)], {1: "X"})
        self.assertEqual(
            set(rows[0].keys()),
            {"roster_id", "team", "wins", "losses", "ties", "points_for", "points_against"},
        )

    def test_empty_roster_list_returns_empty(self):
        self.assertEqual(team_standings([], {}), [])




class StandingsRanksOrderTwoFieldsAndInventNothing(unittest.TestCase):
    """`#389` — the two orderings the League room puts side by side.

    A rank here is a position in an ordering of a field `team_standings` already returns.
    Nothing is scaled, weighted or combined, and no conclusion is drawn from the pair: this
    module states records and does not rate teams.
    """

    def test_rank_by_wins_IGNORES_points_so_the_two_can_disagree(self):
        """THE LOAD-BEARING CHOICE. `_sort_key` breaks equal wins with `points_for`, which is
        the right tiebreak for DISPLAYING a table and the wrong one for ranking. Reusing it
        would make points partly determine `rank_by_wins`, the two ranks could never diverge
        for the reason the room exists to show, and the page would read as a clean null
        result -- the shape this project has mistaken for a finding before."""
        rows = standings_ranks(team_standings([
            _roster(1, wins=9, losses=4, fpts=1400),
            _roster(2, wins=9, losses=4, fpts=1200),
        ], {1: "A", 2: "B"}))
        self.assertEqual([1, 1], [r["rank_by_wins"] for r in rows],
                         "equal wins did not share a rank -- points leaked into the ordering")
        self.assertEqual([1, 2], [r["rank_by_points"] for r in rows])

    def test_a_shared_rank_SKIPS_the_next_position(self):
        """Standard competition ranking: 1, 2, 2, 4. Two teams tied for 2nd means nobody is
        3rd, and a page that printed 1, 2, 2, 3 would be claiming otherwise."""
        rows = standings_ranks(team_standings([
            _roster(1, wins=10, fpts=900), _roster(2, wins=9, fpts=800),
            _roster(3, wins=9, fpts=700), _roster(4, wins=8, fpts=600),
        ], {}))
        self.assertEqual([1, 2, 2, 4], [r["rank_by_wins"] for r in rows])

    def test_a_roster_with_no_record_is_UNRANKED_not_last(self):
        """`#187`. A rank of 12 is a claim that this team finished behind eleven others; the
        absence of a record is not that claim, and the two must not render alike."""
        rows = standings_ranks(team_standings(
            [_roster(1, wins=5, fpts=1000), {"roster_id": 2}], {1: "A", 2: "B"}))
        by_team = {r["team"]: r for r in rows}
        self.assertEqual(1, by_team["A"]["rank_by_wins"])
        self.assertIsNone(by_team["B"]["rank_by_wins"])
        self.assertIsNone(by_team["B"]["rank_by_points"])

    def test_a_torn_record_is_not_ranked_on_the_half_that_arrived(self):
        """A roster reporting wins but not losses has NO record (`has_record` is the one test
        for that), so ranking it by its wins alone would place a torn row in among whole
        ones -- and it would be placed WELL, which is the dangerous direction."""
        rows = standings_ranks(team_standings([
            {"roster_id": 1, "settings": {"wins": 99, "ties": 0, "fpts": 10}},
            _roster(2, wins=5, losses=1, fpts=900),
        ], {1: "Torn", 2: "Whole"}))
        by_team = {r["team"]: r for r in rows}
        self.assertIsNone(by_team["Torn"]["rank_by_wins"])
        self.assertEqual(1, by_team["Whole"]["rank_by_wins"])

    def test_points_are_ranked_even_where_the_record_is_not(self):
        """The two fields are ranked independently, so a roster that reports points and a torn
        record still has a real points rank. Collapsing them would lose a measured fact to
        keep a rule tidy."""
        rows = standings_ranks(team_standings([
            {"roster_id": 1, "settings": {"wins": 3, "fpts": 1500}},
            _roster(2, wins=5, losses=1, fpts=900),
        ], {1: "Torn", 2: "Whole"}))
        by_team = {r["team"]: r for r in rows}
        self.assertIsNone(by_team["Torn"]["rank_by_wins"])
        self.assertEqual(1, by_team["Torn"]["rank_by_points"])

    def test_the_input_rows_are_not_mutated(self):
        """`team_standings`' output is handed to more than one caller; a rank written back
        into it would reach a surface that never asked for one."""
        rows = team_standings([_roster(1, wins=5, fpts=900)], {1: "A"})
        before = [dict(r) for r in rows]
        standings_ranks(rows)
        self.assertEqual(before, rows)

    def test_an_empty_league_ranks_nothing_and_does_not_raise(self):
        self.assertEqual([], standings_ranks([]))


class TwoQuestionsAboutARecordNotOne(unittest.TestCase):
    """`#391` — `has_record` guards arithmetic; `has_displayable_record` guards showing and
    ordering. `#389` built the League room on the first and erased whole leagues with it.
    """

    @staticmethod
    def _row(**settings):
        return team_standings([{"roster_id": 1, "settings": settings}], {1: "A"})[0]

    def test_the_two_tests_differ_EXACTLY_on_a_missing_ties_field(self):
        """If they ever agree on every shape, one of them is redundant and this whole item was
        a misreading. They must differ here and nowhere else."""
        no_ties = self._row(wins=8, losses=5, fpts=1000)
        self.assertTrue(has_displayable_record(no_ties))
        self.assertFalse(has_record(no_ties), "ties is absent, so this cannot be summed")
        for whole in (self._row(wins=8, losses=5, ties=0, fpts=1000),):
            self.assertTrue(has_record(whole) and has_displayable_record(whole))
        for torn in (self._row(wins=8, fpts=1000), self._row(losses=5, fpts=1000),
                     self._row(fpts=1000)):
            self.assertFalse(has_record(torn) or has_displayable_record(torn))

    def test_a_record_without_ties_is_ORDERED_by_its_wins_not_dumped_last(self):
        """`_sort_key` had it too: a real record sorted as "unranked", alphabetically last,
        among teams it had beaten."""
        rows = team_standings([
            {"roster_id": 1, "settings": {"wins": 2, "losses": 11, "ties": 0, "fpts": 900}},
            {"roster_id": 2, "settings": {"wins": 9, "losses": 4, "fpts": 1400}},
        ], {1: "Zeta weak", 2: "Alpha strong"})
        self.assertEqual(["Alpha strong", "Zeta weak"], [r["team"] for r in rows],
                         "the ties-less row sorted as unranked rather than by its nine wins")

    def test_a_record_without_ties_is_RANKED(self):
        rows = standings_ranks(team_standings([
            {"roster_id": 1, "settings": {"wins": 9, "losses": 4, "fpts": 1400}},
            {"roster_id": 2, "settings": {"wins": 4, "losses": 9, "ties": 0, "fpts": 1500}},
        ], {1: "NoTies", 2: "Whole"}))
        by_team = {r["team"]: r for r in rows}
        self.assertEqual(1, by_team["NoTies"]["rank_by_wins"])
        self.assertEqual(2, by_team["NoTies"]["rank_by_points"])

    def test_ties_is_reported_as_absent_and_never_filled_with_zero(self):
        """`#187`: an unreported tie count and a measured zero are different facts. The repair
        must not trade one fabrication for another."""
        self.assertIsNone(self._row(wins=8, losses=5, fpts=1000)["ties"])
        self.assertEqual(0, self._row(wins=8, losses=5, ties=0, fpts=1000)["ties"])


if __name__ == "__main__":
    unittest.main()
