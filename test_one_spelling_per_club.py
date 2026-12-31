"""One spelling per club, decided in one place (`#475a`).

`TEAM_ALIASES` had SIX call sites, every one of them inside a PDF or FantasyPros parser, and
the two paths that read the COMMITTED files -- `_normalize_columns`, which every rankings /
free-agent / trade-value file passes through, and `load_external_values` -- did not fold at all.

MEASURED ON THE COMMITTED BASELINE, before the repair:

    rows in the engine's merged frame spelled JAC   1   (C Little, K, from a transcribed file)
    rows spelled JAX                               29   (the same club)
    engine teams with no bye week in `_bye_week_map`  ['JAC']   -- and nothing else

`_bye_week_map` groups by `team`, so two spellings are two clubs to it: Jacksonville's kicker
was the only player in the league whose team had no bye week, and he had one -- week 7, filed
under the other spelling of his own club.

WHY THE FOLD IS AT THE READ BOUNDARY AND NOT IN THE FILE. `sleeper_kicker_projections.csv` is
a transcription record -- `sleeper_projection_provenance.json` calls it "transcribed from
Sleeper app screenshots" -- and a record should keep saying what was transcribed. The real
Sleeper capture spells the club **JAX**, 50 times, and `JAC` never, so the transcribed file
carries the VENDOR's spelling rather than the API's; that is a fact about the transcription and
editing it away would hide it. `#476` folded the nine ranking files in place because it was
converting them anyway. This repair makes that belt-and-braces rather than load-bearing, and
covers every file nobody is converting -- including the 17 `JAC` rows in DynastyProcess's own
download, which are harmless today only because `load_external_values` matches on `norm_name`.

WHAT IS NOT CLOSED HERE. The exact-path club hole (`#474d`): `merge_player("Byron Young", "DL",
"PHI")` returns a Los Angeles Ram's price, because the exact path carries the namespace
rejection and deliberately not the club one. That is a DIFFERENT defect -- a club disagreement
the matcher ignores, not a club spelled two ways -- and it stays pinned by its own test.
"""
import pathlib
import unittest

import data_merger as dm


class FoldTeamTests(unittest.TestCase):
    """The helper. Each arm is a case the six old call sites either handled or did not."""

    def test_each_alias_folds_to_the_engine_spelling(self):
        self.assertEqual(dm.fold_team("JAC"), "JAX")
        self.assertEqual(dm.fold_team("LVR"), "LV")
        self.assertEqual(dm.fold_team("UNS"), "FA")

    def test_a_club_with_no_alias_passes_through_unchanged(self):
        for code in ("PHI", "LAR", "KC", "JAX", "LV"):
            self.assertEqual(dm.fold_team(code), code)

    def test_case_and_whitespace_do_not_defeat_it(self):
        # The old call sites were handed values straight out of a regex group, so they never saw
        # a padded or lower-case cell. A CSV does produce them.
        for raw in (" JAC", "JAC ", "jac", " jAc "):
            self.assertEqual(dm.fold_team(raw), "JAX", repr(raw))

    def test_a_missing_team_is_returned_untouched_rather_than_made_a_free_agent(self):
        """`#187`. `UNS` means the VENDOR said unsigned, which is a measurement. A null team
        means nobody said anything, and this function does not get to turn one into the other --
        `FA` here would be exactly the invented value that rule forbids."""
        for absent in (None, float("nan")):
            self.assertIs(dm.fold_team(absent), absent)


class OneHomeTests(unittest.TestCase):
    """`#126`. The point of the repair is the COUNT, so the count is what is pinned."""

    def test_the_alias_table_is_read_in_exactly_one_place(self):
        source = pathlib.Path("data_merger.py").read_text(encoding="utf-8")
        sites = source.count("TEAM_ALIASES.get(")
        self.assertEqual(sites, 1,
                         f"{sites} places read the alias table; there were six, and the whole "
                         f"of `#475a` is that the two read paths which needed it were not "
                         f"among them. Route a new caller through `fold_team`.")


class TheEngineFrameCarriesOneSpellingPerClubTests(unittest.TestCase):
    """The invariant that actually matters, and it is file-agnostic: whatever a source spells,
    the merged frame spells one thing per club."""

    @classmethod
    def setUpClass(cls):
        cls.merger = dm.DataMerger()
        cls.frame = cls.merger.projections

    def test_there_is_something_to_check(self):
        self.assertIsNotNone(self.frame)
        self.assertFalse(self.frame.empty)
        self.assertIn("team", self.frame.columns)

    def test_no_row_carries_a_vendor_alias(self):
        # The mask is built on the WHOLE frame, not on a dropna()'d copy: a boolean Series
        # whose index has holes does not align with `.loc`, and pandas answers that with a
        # bare `assert retval.ndim == self.ndim` rather than anything a reader could use.
        teams = self.frame["team"].astype(str)
        for alias in dm.TEAM_ALIASES:
            offenders = sorted(self.frame.loc[teams == alias, "name"].astype(str))[:6]
            self.assertEqual(offenders, [],
                             f"row(s) still spell a club {alias!r}: {offenders}")

    def test_every_club_in_the_frame_can_be_asked_for_a_bye_week(self):
        """Measured before the repair: exactly one engine team -- `JAC` -- was absent from
        `_bye_week_map`, and it was absent because the map had the same club under `JAX`.
        `FA` is excluded because a free agent has no club and therefore no bye, which is an
        absence with a reason rather than a gap (`#187`)."""
        bye = self.merger._bye_week_map()
        self.assertTrue(bye, "no bye weeks loaded at all; this test would pass vacuously")
        teams = {t for t in self.frame["team"].dropna().astype(str) if t and t != "FA"}
        missing = sorted(teams - set(bye))
        self.assertEqual(missing, [],
                         f"{missing} appear in the frame and have no bye week; before `#475a` "
                         f"this read ['JAC'] and the cause was a second spelling, not a gap")

    def test_the_external_sources_fold_too(self):
        """MUTATION FOUND THIS MISSING. Removing the fold from `load_external_values` changed
        nothing any other test in this module could see, because those rows reach
        `external_values` rather than `projections`, and the one consumer that reads their team
        -- `_bye_week_map` -- never saw a `JAC` key: DynastyProcess's 17 `JAC` rows carry no
        bye week, so the defect was real and invisible at the same time.

        It is guarded here rather than left to the bye map, because the reason it is currently
        harmless (`load_external_values` matches on `norm_name` alone, and nobody compares that
        team to anything) is a fact about today's consumers, not about the data. A column that
        is wrong and unread is one consumer away from being wrong and read."""
        external = self.merger.external_values
        # ASSERTED, NOT SKIPPED. The first draft skipped when no external source carried a team
        # column, and `skip_gates` was right to fire on it: FIVE tracked files under
        # `data/baseline/external/` have one, so the skip could never run in a real checkout --
        # it could only hide a loader that had started returning nothing. A skip that cannot
        # fire for its stated reason is a test that passes for the wrong one.
        self.assertIsNotNone(external, "load_external_values returned nothing at all")
        self.assertFalse(external.empty, "no external source loaded; five are committed")
        self.assertIn("team", external.columns,
                      "no external frame carries a team column; five committed files do")
        teams = external["team"].astype(str)
        for alias in dm.TEAM_ALIASES:
            offenders = sorted(external.loc[teams == alias, "name"].astype(str))[:6]
            self.assertEqual(offenders, [],
                             f"external rows still spell a club {alias!r}: {offenders}")

    def test_the_bye_week_map_is_not_keyed_by_an_alias(self):
        bye = self.merger._bye_week_map()
        for alias in dm.TEAM_ALIASES:
            self.assertNotIn(alias, bye, f"the bye map still has a {alias!r} key, so that club "
                                         f"is two clubs to anything that reads it")


if __name__ == "__main__":
    unittest.main()
