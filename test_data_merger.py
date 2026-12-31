import shutil
import tempfile
import unittest
from datetime import date
from pathlib import Path
from typing import Optional

import pandas as pd

import bot_research
import data_merger as dm


def _admitted_finding(name, source, claim, rank):
    """A finding that actually reaches the composite.

    7.4 and 6.2a put two gates upstream of `load_bot_research_as_external` (an allowlisted cited
    source, and a second adjudication), and every test in this file that asserts something about
    PERCENTILES or POOL SIZES needs a row that gets past both -- otherwise it is measuring the
    gate rather than the pooling, and would pass with an empty components list.
    """
    finding_id = bot_research.add_finding(name, source, claim, rank=rank)
    bot_research.confirm_finding(finding_id)
    return finding_id


class NormalizeNameTests(unittest.TestCase):
    def test_strips_suffixes_and_punctuation(self):
        self.assertEqual(dm.normalize_name("A.J. Brown Jr."), "aj brown")

    def test_ligature_decomposes_instead_of_vanishing(self):
        # pypdf's Draft Sharks extraction commonly renders "fi" as a single ligature glyph --
        # confirmed this session with a real "Mayﬁeld" row. NFKD normalization must turn that
        # into plain "fi", not silently drop it (which would produce the wrong name "mayeld").
        self.assertIn("fi", dm.normalize_name("Mayﬁeld"))


class NameKeyTests(unittest.TestCase):
    """The exact bug this class exists to prevent regressing: a (first-initial, LAST TOKEN)
    key can't distinguish two different people whose last token happens to collide -- "A.J.
    Brown" ("aj brown") and "Amon-Ra St. Brown" ("amonra st brown") both end in "brown".
    Confirmed live: the Trade Value Chart's exact "aj brown" row (tv=37) was discarded in
    favor of "amonra st brown" (tv=83) for BOTH players. name_key() fixes this by keying on
    everything after the first token, not just the last one."""

    def test_multi_word_last_names_no_longer_collide_with_a_shared_final_token(self):
        self.assertNotEqual(
            dm.name_key(dm.normalize_name("A.J. Brown")),
            dm.name_key(dm.normalize_name("Amon-Ra St. Brown")),
        )

    def test_same_person_different_full_name_forms_still_match(self):
        self.assertEqual(
            dm.name_key(dm.normalize_name("Amon-Ra St. Brown")),
            dm.name_key(dm.normalize_name("A St Brown")),  # Draft Sharks' own abbreviated form
        )

    def test_genuine_same_key_collision_still_recognized(self):
        # Two real people who really do share a (first-initial, last-name) key -- this isn't
        # a false collision, so name_key must still treat them as one key (position/team
        # disambiguation downstream is what actually tells them apart).
        self.assertEqual(dm.name_key("josh allen"), dm.name_key("jaylen allen"))

    def test_single_token_name_does_not_crash(self):
        self.assertEqual(dm.name_key("madonna"), ("m", "madonna"))

    def test_empty_or_non_string_is_neutral(self):
        self.assertEqual(dm.name_key(""), ("", ""))
        self.assertEqual(dm.name_key(None), ("", ""))


class FindMatchExactNameTests(unittest.TestCase):
    """Integration coverage against the real committed baseline for the same bug --
    NameKeyTests covers the key function in isolation, this confirms _find_match's exact-match
    fast path actually resolves the two real, differently-priced players correctly end to end."""

    @classmethod
    def setUpClass(cls):
        cls.merger = dm.DataMerger()

    def test_aj_brown_and_amonra_st_brown_resolve_to_different_trade_value_chart_prices(self):
        tvc_players = self.merger.trade_values[self.merger.trade_values["asset_type"] == "player"]
        aj = self.merger.merge_player("A.J. Brown", df=tvc_players)
        amonra = self.merger.merge_player("Amon-Ra St. Brown", df=tvc_players)
        self.assertTrue(aj.get("matched"))
        self.assertTrue(amonra.get("matched"))
        self.assertNotEqual(aj.get("value"), amonra.get("value"))


class FindMatchKeySingleRowWrongTeamTests(unittest.TestCase):
    """A real bug caught live, not synthetic: Draft Sharks' own first-initial-only export has
    exactly ONE "B Robinson" row (Bijan Robinson, team=ATL) -- there is no second row for the
    real, different Brian Robinson (team=WAS) to narrow against, so the len(key_matches) > 1
    guard never even ran, and a query for Brian Robinson returned Bijan's row completely
    unmodified. Confirmed in a live draft board: Brian Robinson showed Bijan's exact
    universal_value/acquisition_value, silently pricing a bench RB as a top-5 dynasty asset.
    A team that's known on both sides and disagrees is real evidence of a different person --
    even for a lone candidate -- and must reject the match outright rather than guess.

    THE RULE IS THE KEY PATH'S, AND `#465d` IS WHERE THAT STOPPED BEING OBVIOUS. The refreshed
    Draft Sharks exports spell first names out, so there are now TWO rows -- `Bijan Robinson`
    ATL and `Brian Robinson Jr.` ATL -- and Brian reaches his own row by the EXACT path, where
    `_resolve` deliberately does NOT apply the club rule (its comment: a team mismatch on an
    exact full-name match "is more likely stale roster data than a different person"). So the
    old assertion, `merge_player("Brian Robinson", position="RB", team="WAS")` is False,
    stopped holding -- not because the guard broke but because the query no longer reaches the
    path the guard is on. A test for a rule must query the path that rule lives on, so the
    key-only row below is DERIVED from the baseline rather than named."""

    @classmethod
    def setUpClass(cls):
        cls.merger = dm.DataMerger()

    @classmethod
    def _key_only_row(cls):
        """A row that can ONLY be reached by the (first-initial, rest) key, with a club on
        file -- i.e. one whose own name is abbreviated, so no spelled-out query can match it
        exactly. Draft Sharks' IDP export still ships in that form; derived rather than named
        so a future refresh of THAT file moves the test's subject instead of failing it."""
        for _, row in cls.merger.projections.iterrows():
            team = row.get("team")
            if not isinstance(team, str) or not team or team == dm.NO_NFL_TEAM:
                continue
            tokens = str(row.get("norm_name") or "").split()
            if len(tokens) >= 2 and len(tokens[0]) == 1:
                return row
        raise unittest.SkipTest(
            "no baseline row is reachable only by the first-initial key any more, so the "
            "club rule on that path cannot be exercised against real data")

    def test_the_real_bijan_robinson_still_matches_his_own_row(self):
        match = self.merger.merge_player("Bijan Robinson", position="RB", team="ATL")
        self.assertTrue(match.get("matched"))
        self.assertEqual(match.get("team"), "ATL")

    def test_a_different_real_person_sharing_the_key_does_not_steal_his_value(self):
        row = self._key_only_row()
        tokens = str(row["norm_name"]).split()
        # A spelled-out first name on the same initial: keys identically, matches nothing
        # exactly, so it arrives at the key path -- the one this rule lives on.
        query = " ".join([tokens[0] + "amieson"] + tokens[1:])
        other_team = "KC" if row["team"] != "KC" else "SF"
        match = self.merger.merge_player(query, position=row["position"], team=other_team)
        self.assertFalse(
            match.get("matched"),
            f"{query!r} on {other_team} took {row['name']!r}'s {row['team']} row")

    def test_that_same_key_query_matches_when_the_club_agrees(self):
        # NON-VACUITY for the test above: the rejection must come from the club disagreeing,
        # not from the constructed name failing to reach the row at all.
        row = self._key_only_row()
        tokens = str(row["norm_name"]).split()
        query = " ".join([tokens[0] + "amieson"] + tokens[1:])
        match = self.merger.merge_player(query, position=row["position"], team=row["team"])
        self.assertTrue(match.get("matched"),
                        f"{query!r} does not reach {row['name']!r} even on his own club")
        self.assertEqual(match.get("match_path"), "key")

    def test_omitting_team_still_returns_the_only_candidate_on_file(self):
        # No team given means nothing to contradict -- this stays a real, if unconfirmed, match
        # rather than being rejected for no reason.
        match = self.merger.merge_player("Brian Robinson", position="RB")
        self.assertTrue(match.get("matched"))


class AliasSaveLoadRemoveTests(unittest.TestCase):
    """save_alias had no UI counterpart for remove_alias at all -- once set, an alias could
    only be undone by hand-editing data/player_aliases.json. These cover the round-trip the
    UI now exercises (see app.py's Manual Aliases expander)."""

    def setUp(self):
        self._tmpdir = tempfile.mkdtemp()
        self._orig_aliases_path = dm.ALIASES_PATH
        dm.ALIASES_PATH = Path(self._tmpdir) / "player_aliases.json"
        self.addCleanup(lambda: shutil.rmtree(self._tmpdir, ignore_errors=True))
        self.addCleanup(setattr, dm, "ALIASES_PATH", self._orig_aliases_path)

    def test_save_then_load_round_trips(self):
        dm.save_alias("Some Sleeper Name", "S Name")
        self.assertEqual(dm.load_aliases(), {"Some Sleeper Name": "S Name"})

    def test_remove_deletes_just_that_entry(self):
        dm.save_alias("Player A", "P A")
        dm.save_alias("Player B", "P B")
        dm.remove_alias("Player A")
        self.assertEqual(dm.load_aliases(), {"Player B": "P B"})

    def test_remove_nonexistent_alias_is_a_safe_no_op(self):
        dm.save_alias("Player A", "P A")
        dm.remove_alias("Never Saved")
        self.assertEqual(dm.load_aliases(), {"Player A": "P A"})

    def test_dataMerger_picks_up_a_removed_alias_on_reload(self):
        dm.save_alias("Player A", "P A")
        merger = dm.DataMerger()
        self.assertIn("Player A", merger.aliases)
        dm.remove_alias("Player A")
        merger.reload()
        self.assertNotIn("Player A", merger.aliases)


class ExternalUploadTargetsTests(unittest.TestCase):
    """external_upload_targets() drives app.py's "refresh an external source" upload UI -- it
    has to name the EXACT filename each source's composite rule expects (_EXTERNAL_PERCENTILE_
    RULES), or an upload would land as an untracked second file and double-count that source."""

    def test_matches_the_percentile_rules_file_for_file_backed_sources(self):
        targets = dm.external_upload_targets()
        for (source, filename), _ in dm._EXTERNAL_PERCENTILE_RULES.items():
            if source == "bot_research":
                continue
            self.assertEqual(targets.get(source), filename, source)

    def test_bot_research_is_excluded_since_its_not_a_file_upload(self):
        self.assertNotIn("bot_research", dm.external_upload_targets())


class DetectRankingsFormatTests(unittest.TestCase):
    """Filename -> (scoring/superflex/te_premium) tagging, verified against the real baseline
    filenames it has to get right (see _detect_rankings_format's own docstring for the
    empirical trade_value comparison that grounded these exact tags)."""

    def test_plain_ppr_file(self):
        self.assertEqual(
            dm._detect_rankings_format("dynasty_ppr_rankings.csv"),
            {"scoring": "ppr", "superflex": False, "te_premium": False},
        )

    def test_ppr_superflex_file(self):
        self.assertEqual(
            dm._detect_rankings_format("dynasty_ppr_superflex_rankings.csv"),
            {"scoring": "ppr", "superflex": True, "te_premium": False},
        )

    def test_standard_superflex_file_has_no_ppr_keyword(self):
        self.assertEqual(
            dm._detect_rankings_format("dynasty_superflex_rankings.csv"),
            {"scoring": "standard", "superflex": True, "te_premium": False},
        )

    def test_te_premium_file_implies_ppr_despite_no_ppr_keyword(self):
        # The one non-obvious rule: Draft Sharks' TE-premium exports are PPR underneath the
        # bonus but never spell "ppr" out in the filename -- naive keyword-only parsing would
        # mistag these as standard scoring.
        self.assertEqual(
            dm._detect_rankings_format("te_premium_dynasty_rankings.csv"),
            {"scoring": "ppr", "superflex": False, "te_premium": True},
        )
        self.assertEqual(
            dm._detect_rankings_format("dynasty_te_premium_superflex_rankings.csv"),
            {"scoring": "ppr", "superflex": True, "te_premium": True},
        )

    def test_generic_filename_with_no_format_keywords_defaults_standard(self):
        self.assertEqual(
            dm._detect_rankings_format("fantasy_football_dynasty_rankings.csv"),
            {"scoring": "standard", "superflex": False, "te_premium": False},
        )


class RankingsFormatMatchScoreTests(unittest.TestCase):
    def test_no_hint_scores_zero_regardless_of_tags(self):
        tags = {"scoring": "ppr", "superflex": True, "te_premium": True}
        self.assertEqual(dm._rankings_format_match_score(tags, {}), 0.0)
        self.assertEqual(dm._rankings_format_match_score(tags, None), 0.0)

    def test_superflex_weighted_above_te_premium_above_scoring(self):
        league = {"scoring": "ppr", "superflex": True, "te_premium": True}
        superflex_only = dm._rankings_format_match_score(
            {"scoring": "standard", "superflex": True, "te_premium": False}, league
        )
        te_premium_only = dm._rankings_format_match_score(
            {"scoring": "standard", "superflex": False, "te_premium": True}, league
        )
        scoring_only = dm._rankings_format_match_score(
            {"scoring": "ppr", "superflex": False, "te_premium": False}, league
        )
        self.assertGreater(superflex_only, te_premium_only)
        self.assertGreater(te_premium_only, scoring_only)

    def test_half_ppr_league_treats_ppr_file_as_a_partial_match(self):
        league = {"scoring": "half_ppr", "superflex": False, "te_premium": False}
        ppr_file = dm._rankings_format_match_score({"scoring": "ppr", "superflex": False, "te_premium": False}, league)
        standard_file = dm._rankings_format_match_score(
            {"scoring": "standard", "superflex": False, "te_premium": False}, league
        )
        self.assertGreater(ppr_file, standard_file)


class RankingsFormatSelectionOnRealBaselineTests(unittest.TestCase):
    """The actual bug this fix exists for, confirmed against the real committed baseline:
    Brock Bowers' Draft Sharks trade_value swung ~2.7x purely depending on which of several
    format-specific Dynasty Rankings exports happened to win an arbitrary mtime-order
    tiebreak, with no regard for any league's actual settings.

    THESE TESTS USED TO SPELL ONE LITERAL VALUE APIECE, AND THAT IS WHY SEVEN OF THEM FAILED
    THE DAY THE BASELINE WAS REFRESHED (`#465d`). The literal was never the contract -- the
    provider reprices every player on every update, so a test pinned to `96.0` fails on a
    DATA refresh and says nothing about whether format selection still works. What this
    feature actually promises is two things, and both are refresh-proof:

      1. WHICH FILE WINS is a function of the league's format, not of file mtime. That half
         is OURS, it is what broke, and `source_file` reports it directly.
      2. WHICH DIRECTION a value moves when one format axis flips. That half is the
         provider's, and it is a property of what a dynasty chart MEANS -- a TE-premium
         chart ranks tight ends higher, a superflex chart ranks quarterbacks higher -- so it
         survives a reprice in a way a magnitude does not.

    Direction only, never a magnitude (`#56`)."""

    #: Every format the selector can be asked for. Three scoring flavors x superflex x
    #: te_premium -- derived as a product rather than hand-listed so adding an axis cannot
    #: leave a combination silently untested.
    SCORINGS = ("standard", "half_ppr", "ppr")

    @classmethod
    def _formats(cls):
        for scoring in cls.SCORINGS:
            for superflex in (False, True):
                for te_premium in (False, True):
                    yield {"scoring": scoring, "superflex": superflex, "te_premium": te_premium}

    @staticmethod
    def _row(fmt, name, position):
        return dm.DataMerger(league_format=dict(fmt))._find_match(name, position=position)

    @classmethod
    def _value(cls, fmt, name, position):
        row = cls._row(fmt, name, position)
        assert row is not None, f"{name} is absent from the export {fmt} selects"
        return float(row["trade_value"])

    def test_no_format_hint_keeps_old_undefined_behavior(self):
        # Not asserting a specific value here -- only that it doesn't crash and returns
        # something from one of the real files, since "no hint" deliberately preserves
        # whatever the pre-existing mtime tiebreak already did.
        merger = dm.DataMerger()
        match = merger._find_match("Brock Bowers", position="TE")
        self.assertIsNotNone(match)

    def test_the_selected_file_is_decided_by_the_format_and_not_by_mtime(self):
        # THE DIRECT TEST OF THE FIX. The bug was that one file served every league; the
        # repair was that the format picks the file. So: the formats must not all land on
        # the same export, and each format must land on the SAME export every time it is
        # asked (a tiebreak on mtime is not a function of the format).
        chosen = {}
        for fmt in self._formats():
            key = (fmt["scoring"], fmt["superflex"], fmt["te_premium"])
            chosen[key] = self._row(fmt, "Brock Bowers", position="TE")["source_file"]
        self.assertGreater(
            len(set(chosen.values())), 1,
            f"every format selected the same export -- the mtime tiebreak is back: {chosen}")
        for fmt in self._formats():
            key = (fmt["scoring"], fmt["superflex"], fmt["te_premium"])
            again = self._row(fmt, "Brock Bowers", position="TE")["source_file"]
            self.assertEqual(again, chosen[key], f"{key} selected two different files")

    def test_a_superflex_league_is_served_a_superflex_export(self):
        # The filename carries the format tag `_detect_rankings_format` reads back out of
        # it, so the NAME of the winning file is checkable without knowing any value in it.
        for fmt in self._formats():
            if not fmt["superflex"]:
                continue
            got = self._row(fmt, "Brock Bowers", position="TE")["source_file"]
            self.assertIn("superflex", got.lower(), f"{fmt} was served {got}")

    def test_a_te_premium_league_is_served_a_te_premium_export(self):
        for fmt in self._formats():
            if not fmt["te_premium"]:
                continue
            got = self._row(fmt, "Brock Bowers", position="TE")["source_file"]
            self.assertIn("te_premium", got.lower(), f"{fmt} was served {got}")

    def test_te_premium_values_a_tight_end_above_the_same_league_without_it(self):
        # Six paired comparisons, every scoring x superflex combination, each holding
        # everything but the te_premium flag fixed. Direction, not magnitude.
        pairs = 0
        for fmt in self._formats():
            if fmt["te_premium"]:
                continue
            plain = self._value(fmt, "Brock Bowers", position="TE")
            premium = self._value({**fmt, "te_premium": True}, "Brock Bowers", position="TE")
            self.assertGreater(
                premium, plain,
                f"te_premium did not raise a tight end in {fmt['scoring']} "
                f"superflex={fmt['superflex']}: {plain} -> {premium}")
            pairs += 1
        self.assertEqual(pairs, 6, "a scoring or superflex axis stopped being covered")

    def test_superflex_values_a_quarterback_above_the_same_league_without_it(self):
        pairs = 0
        for fmt in self._formats():
            if fmt["superflex"]:
                continue
            one_qb = self._value(fmt, "Josh Allen", position="QB")
            superflex = self._value({**fmt, "superflex": True}, "Josh Allen", position="QB")
            self.assertGreater(
                superflex, one_qb,
                f"superflex did not raise a quarterback in {fmt['scoring']} "
                f"te_premium={fmt['te_premium']}: {one_qb} -> {superflex}")
            pairs += 1
        self.assertEqual(pairs, 6, "a scoring or te_premium axis stopped being covered")

    def test_superflex_values_a_tight_end_below_the_same_league_without_it(self):
        # The other half of the same mechanism, and the one that proves the superflex axis
        # is doing real work rather than just adding quarterbacks to the bottom: a chart
        # that lifts QBs to the top necessarily pushes everyone else's percentile DOWN.
        pairs = 0
        for fmt in self._formats():
            if fmt["superflex"]:
                continue
            one_qb = self._value(fmt, "Brock Bowers", position="TE")
            superflex = self._value({**fmt, "superflex": True}, "Brock Bowers", position="TE")
            self.assertLess(
                superflex, one_qb,
                f"superflex did not crowd a tight end in {fmt['scoring']} "
                f"te_premium={fmt['te_premium']}: {one_qb} -> {superflex}")
            pairs += 1
        self.assertEqual(pairs, 6, "a scoring or te_premium axis stopped being covered")

    def test_idp_rows_also_respond_to_the_superflex_axis(self):
        # ppr_idp_rankings.csv vs superflex_idp_rankings.csv (was `.corrected.csv`) -- the only
        # two IDP-covering baseline files, disjoint from the offense files above (Draft
        # Sharks' offense and IDP exports never share a position), so this exercises the same
        # reordering mechanism on the other half of the baseline rankings pool.
        one_qb = dm.DataMerger(league_format={"scoring": "ppr", "superflex": False, "te_premium": False})
        superflex = dm.DataMerger(league_format={"scoring": "ppr", "superflex": True, "te_premium": False})
        tv_1qb = one_qb._find_match("Maxx Crosby", position="DL")["trade_value"]
        tv_superflex = superflex._find_match("Maxx Crosby", position="DL")["trade_value"]
        self.assertNotEqual(tv_1qb, tv_superflex)

    def test_set_league_format_reloads_and_is_a_no_op_when_unchanged(self):
        merger = dm.DataMerger(league_format={"scoring": "ppr", "superflex": False, "te_premium": False})
        before = merger._find_match("Brock Bowers", position="TE")["trade_value"]
        before_file = merger._find_match("Brock Bowers", position="TE")["source_file"]
        merger.set_league_format({"scoring": "ppr", "superflex": False, "te_premium": True})
        after = merger._find_match("Brock Bowers", position="TE")["trade_value"]
        after_file = merger._find_match("Brock Bowers", position="TE")["source_file"]
        # The reload happened: a different export is now answering, and the value moved in
        # the direction te_premium means. No literal -- see this class's docstring.
        self.assertNotEqual(before_file, after_file)
        self.assertGreater(float(after), float(before))
        # Calling it again with the identical format should be a cheap no-op, not a second
        # reload -- confirmed by the format sticking rather than erroring or resetting.
        merger.set_league_format({"scoring": "ppr", "superflex": False, "te_premium": True})
        self.assertEqual(merger.league_format, {"scoring": "ppr", "superflex": False, "te_premium": True})
        self.assertEqual(
            merger._find_match("Brock Bowers", position="TE")["source_file"], after_file)


class PositionGroupTests(unittest.TestCase):
    """_position_group is the fix for the real "Josh Allen the Bills QB vs. Josh Allen a DL"
    collision this baseline effort surfaced -- these tests exist to make sure that class of
    bug can't silently come back."""

    def test_the_offensive_skill_positions_share_one_namespace(self):
        # Deliberately ONE group, not four: a genuine same-player re-upload can list him RB in
        # one file and WR in another, and those rows must still collapse onto the newest.
        for pos in ("QB", "RB", "WR", "TE"):
            self.assertEqual(dm._position_group(pos), "offense", pos)

    def test_kickers_and_team_defenses_are_not_offensive_skill_players(self):
        # This assertion previously read ("QB","RB","WR","TE","K","DEF") -> "offense", and
        # that is precisely what the bug was: it pinned K and DST inside the offensive skill
        # namespace, so a kicker and a skill player sharing a normalized name became one
        # dedup key and one of the two real people was dropped. Reproduced on committed
        # baseline data -- J Sanders (TE, CAR) and J Sanders (K, NYJ) collided on
        # "j sanders|offense" and the tight end disappeared from merged projections.
        #
        # Harmless while the kicker pool was 13 vendor rows; reachable once K and DST moved
        # to league-scored Sleeper projections at 37 and 32 rows.
        self.assertEqual(dm._position_group("K"), "k")
        for pos in ("DEF", "DST", "D/ST"):
            self.assertEqual(dm._position_group(pos), "def", pos)

    def test_every_family_that_cannot_be_the_same_person_is_a_separate_namespace(self):
        # The general rule, so a position added later starts out separated rather than
        # silently sharing an identity namespace with a family it can never belong to.
        groups = {
            "offensive skill": {dm._position_group(p) for p in ("QB", "RB", "WR", "TE")},
            "kicker": {dm._position_group("K")},
            "team defense": {dm._position_group(p) for p in ("DEF", "DST")},
            "idp": {dm._position_group(p) for p in ("LB", "DL", "DB", "EDGE")},
        }
        for label, values in groups.items():
            self.assertEqual(len(values), 1, f"{label} must be internally consistent: {values}")
        flat = [next(iter(v)) for v in groups.values()]
        self.assertEqual(len(set(flat)), len(flat), f"two families share a namespace: {flat}")

    def test_broad_and_granular_idp_positions_all_classify_as_idp(self):
        # LB/DL/DB are Draft Sharks' three broad buckets; DE/DT/S/CB are FantasyPros' more
        # granular split of the same real positions -- both schemes must land in "idp" or a
        # same-named offense/IDP collision slips back through undetected.
        for pos in ("LB", "DL", "DB", "DE", "DT", "S", "CB", "EDGE", "SS", "FS"):
            self.assertEqual(dm._position_group(pos), "idp", pos)

    def test_missing_or_non_string_position_is_neutral(self):
        self.assertEqual(dm._position_group(None), "")
        self.assertEqual(dm._position_group(float("nan")), "")
        self.assertEqual(dm._position_group(""), "")


class SameNameDifferentFamilyTests(unittest.TestCase):
    """The end-to-end version of the _position_group fix, at the level a user would notice:
    a real player must not vanish from the merged pool because someone in another position
    family happens to normalize to the same name."""

    KICKER = ("name,team,position,rank,projection,proj_3yr,trade_value,source_date\n"
              "J Sanders,NYJ,K,1.0,91.0,,,2026-08-25\n")
    TIGHT_END = ("name,team,position,rank,projection,proj_3yr,trade_value,source_date\n"
                 "J Sanders,CAR,TE,40.0,120.0,300.0,15.0,2026-08-18\n")

    def _load(self, files):
        import os
        tmpdir = tempfile.mkdtemp()
        self.addCleanup(lambda: shutil.rmtree(tmpdir, ignore_errors=True))
        for i, (fname, content) in enumerate(files):
            (Path(tmpdir) / fname).write_text(content)
            os.utime(Path(tmpdir) / fname, (1_700_000_000 + i, 1_700_000_000 + i))
        rankings, _, _ = dm.load_all(Path(tmpdir))
        return rankings

    def test_a_kicker_does_not_delete_a_same_named_tight_end(self):
        # Kicker file written second, so it is unambiguously "newer" and wins any tiebreak it
        # is allowed to enter. It must not be allowed to enter this one: these are two people.
        rankings = self._load([("offense.csv", self.TIGHT_END), ("kickers.csv", self.KICKER)])
        rows = rankings[rankings["norm_name"] == "j sanders"]
        self.assertEqual(len(rows), 2, "one of two different real players was dropped")
        self.assertEqual(set(rows["position"].str.upper()), {"K", "TE"})
        te = rows[rows["position"].str.upper() == "TE"].iloc[0]
        self.assertEqual(te["team"], "CAR")
        self.assertEqual(float(te["projection"]), 120.0)

    def test_the_same_player_re_uploaded_still_collapses_to_the_newest_row(self):
        # The other half -- the fix must not turn every duplicate into two survivors. Same
        # person, same family, newer file wins, exactly as before.
        older = ("name,team,position,rank,projection,proj_3yr,trade_value,source_date\n"
                 "J Sanders,CAR,TE,40.0,120.0,300.0,15.0,2026-08-18\n")
        newer = ("name,team,position,rank,projection,proj_3yr,trade_value,source_date\n"
                 "J Sanders,CAR,TE,22.0,168.0,410.0,31.0,2026-08-25\n")
        rankings = self._load([("a_old.csv", older), ("b_new.csv", newer)])
        rows = rankings[rankings["norm_name"] == "j sanders"]
        self.assertEqual(len(rows), 1, "a genuine re-upload must still collapse")
        self.assertEqual(float(rows.iloc[0]["projection"]), 168.0)

    def test_a_reclassified_player_still_collapses_across_offensive_skill_positions(self):
        # RB in one source, WR in another, same real person -- the reason the four offensive
        # skill positions deliberately share one namespace.
        as_rb = ("name,team,position,rank,projection,proj_3yr,trade_value,source_date\n"
                 "D Hybrid,SF,RB,30.0,150.0,400.0,20.0,2026-08-18\n")
        as_wr = ("name,team,position,rank,projection,proj_3yr,trade_value,source_date\n"
                 "D Hybrid,SF,WR,25.0,175.0,430.0,26.0,2026-08-25\n")
        rankings = self._load([("a_old.csv", as_rb), ("b_new.csv", as_wr)])
        rows = rankings[rankings["norm_name"] == "d hybrid"]
        self.assertEqual(len(rows), 1, "a reclassified player must not become two people")
        self.assertEqual(rows.iloc[0]["position"].upper(), "WR")


class LoadAllDeterminismTests(unittest.TestCase):
    """load_all's file ordering decides same-player dedup tiebreaks ("newest wins"). The
    original version of this fix (M13/A0) kept mtime as the primary key on the theory that a
    genuinely newer upload should still win regardless of filename -- and that held right up
    until the pre-freeze audit reproduced a second, worse failure mode from the same root
    cause: mtime is not part of a file's committed content, so a fresh git checkout can assign
    it in effectively arbitrary order, and a plausible reversed-order checkout turned a
    single-source kicker pool into an unintended MIXTURE of two differently-scored sources
    (vendor Draft Sharks rows beside league-scored Sleeper rows), invisible in the output.

    The fix now reads recency from the file's OWN DECLARED source_date -- part of its
    committed content, so it survives a checkout unchanged -- with filename only breaking
    ties between files that declare the identical date. These tests pin both halves: files
    sharing a date resolve canonically by filename regardless of mtime or write order, and a
    file whose CONTENT declares a genuinely later date still wins regardless of mtime or name.
    """

    CSV_A = "name,team,position,rank,projection,proj_3yr,trade_value,source_date\nT Player,KC,RB,1.0,300.0,900.0,90.0,2026-08-01\n"
    CSV_B = "name,team,position,rank,projection,proj_3yr,trade_value,source_date\nT Player,KC,RB,1.0,250.0,800.0,70.0,2026-08-01\n"
    CSV_NEWER_DATE = "name,team,position,rank,projection,proj_3yr,trade_value,source_date\nT Player,KC,RB,1.0,300.0,900.0,90.0,2026-08-25\n"
    CSV_OLDER_DATE = "name,team,position,rank,projection,proj_3yr,trade_value,source_date\nT Player,KC,RB,1.0,250.0,800.0,70.0,2026-08-01\n"

    def _load_dir(self, write_order):
        import os
        tmpdir = tempfile.mkdtemp()
        self.addCleanup(lambda: shutil.rmtree(tmpdir, ignore_errors=True))
        for fname, content in write_order:
            (Path(tmpdir) / fname).write_text(content)
        # Force IDENTICAL mtimes -- the fresh-checkout condition the fix is for.
        for fname, _ in write_order:
            os.utime(Path(tmpdir) / fname, (1_700_000_000, 1_700_000_000))
        rankings, _, _ = dm.load_all(Path(tmpdir))
        return rankings

    def test_identical_mtimes_resolve_by_filename_not_creation_order(self):
        order_one = self._load_dir([("a_first.csv", self.CSV_A), ("b_second.csv", self.CSV_B)])
        order_two = self._load_dir([("b_second.csv", self.CSV_B), ("a_first.csv", self.CSV_A)])
        row_one = order_one[order_one["name"] == "T Player"].iloc[0]
        row_two = order_two[order_two["name"] == "T Player"].iloc[0]
        # Same winner both times (filename-canonical: b_second sorts last, so its row wins
        # the keep-last dedup), independent of which file was physically written first.
        self.assertEqual(row_one["trade_value"], row_two["trade_value"])
        self.assertEqual(row_one["trade_value"], 70.0)

    def test_a_genuinely_newer_file_still_wins_regardless_of_name_or_mtime(self):
        # Deliberately adversarial on BOTH axes that must NOT decide this: the newer-dated
        # file ("a_new_upload.csv", source_date 2026-08-25) sorts FIRST alphabetically and
        # gets the OLDER filesystem mtime; the older-dated file ("z_old_upload.csv",
        # source_date 2026-08-01) sorts LAST alphabetically and gets the NEWER filesystem
        # mtime. A filename-only fallback would pick z_old_upload (70.0, wrong). An
        # mtime-only fallback -- the exact thing this fix removes -- would also pick
        # z_old_upload (70.0, wrong). Only reading the file's own declared source_date
        # produces the right answer (90.0).
        import os
        tmpdir = tempfile.mkdtemp()
        self.addCleanup(lambda: shutil.rmtree(tmpdir, ignore_errors=True))
        (Path(tmpdir) / "z_old_upload.csv").write_text(self.CSV_OLDER_DATE)
        (Path(tmpdir) / "a_new_upload.csv").write_text(self.CSV_NEWER_DATE)
        os.utime(Path(tmpdir) / "z_old_upload.csv", (1_700_009_999, 1_700_009_999))
        os.utime(Path(tmpdir) / "a_new_upload.csv", (1_700_000_000, 1_700_000_000))
        rankings, _, _ = dm.load_all(Path(tmpdir))
        row = rankings[rankings["name"] == "T Player"].iloc[0]
        self.assertEqual(row["trade_value"], 90.0)

    def test_reversed_checkout_order_no_longer_flips_the_real_kdst_pool(self):
        # The exact reproduction from the pre-freeze audit: a plausible reversed-order
        # checkout assigns mtimes in reverse alphabetical order across the real baseline's
        # rankings directory. Before this fix, that turned the kicker pool into a mixture of
        # two differently-scored sources (13 vendor Draft Sharks rows regained alongside the
        # 37 league-scored Sleeper rows) with zero code difference -- purely from mtime.
        import os, shutil as sh
        real_dir = Path(__file__).parent / "data" / "baseline" / "rankings"
        if not real_dir.exists():
            self.skipTest("real baseline rankings directory not present")
        tmpdir = tempfile.mkdtemp()
        self.addCleanup(lambda: sh.rmtree(tmpdir, ignore_errors=True))
        dst = Path(tmpdir) / "rankings"
        sh.copytree(real_dir, dst)
        names = sorted(p.name for p in dst.iterdir())
        base = 1_700_000_000
        for i, name in enumerate(names):
            t = base - i  # reverse alphabetical order gets the LARGEST mtime
            os.utime(dst / name, (t, t))
        rankings, _, _ = dm.load_all(dst)
        k = rankings[rankings["position"].astype(str).str.upper() == "K"]
        sources = {os.path.basename(str(s)) for s in k["source_file"].unique()}
        self.assertEqual(
            sources, {"sleeper_kicker_projections.csv"},
            f"reversed-order checkout produced a mixed-source kicker pool: {sources}",
        )


class DedupByNameAndPositionTests(unittest.TestCase):
    def _empty(self):
        return pd.DataFrame(columns=["name", "norm_name"])

    def test_same_name_different_position_group_both_survive(self):
        # The real collision: a QB and a DL both named "Josh Allen" must not collapse into one
        # row just because they share a normalized name.
        qb = pd.DataFrame([{"name": "Josh Allen", "norm_name": "josh allen", "position": "QB", "trade_value": 45}])
        dl = pd.DataFrame([{"name": "Josh Allen", "norm_name": "josh allen", "position": "DL", "trade_value": 12}])
        combined = dm._dedup_by_name_and_position([qb, dl], self._empty())
        self.assertEqual(len(combined), 2)
        self.assertEqual(set(combined["position"]), {"QB", "DL"})

    def test_same_player_same_position_collapses_to_newest(self):
        old = pd.DataFrame([{"name": "Ja'Marr Chase", "norm_name": "jamarr chase", "position": "WR", "trade_value": 90}])
        new = pd.DataFrame([{"name": "Ja'Marr Chase", "norm_name": "jamarr chase", "position": "WR", "trade_value": 100}])
        combined = dm._dedup_by_name_and_position([old, new], self._empty())
        self.assertEqual(len(combined), 1)
        self.assertEqual(combined.iloc[0]["trade_value"], 100)

    def test_no_position_column_falls_back_to_name_only(self):
        # Trade Value Chart pick rows (asset_type=pick) carry no "position" column at all --
        # dedup still has to work without one, on name alone.
        old = pd.DataFrame([{"name": "2027 Early 1st", "norm_name": "2027 early 1st", "value": 50}])
        new = pd.DataFrame([{"name": "2027 Early 1st", "norm_name": "2027 early 1st", "value": 60}])
        combined = dm._dedup_by_name_and_position([old, new], self._empty())
        self.assertEqual(len(combined), 1)
        self.assertEqual(combined.iloc[0]["value"], 60)


class KeepTradeCutRowRegexTests(unittest.TestCase):
    """The regex half of parse_keeptradecut_pdf -- the digit-splitting itself is exercised
    end-to-end in CompositeScoreOnRealBaselineTests below via the real committed baseline."""

    def test_matches_a_real_player_row_shape(self):
        m = dm._KTC_ROW_RE.match("Jahmyr Gibbs RB1 T1 99981 2")
        self.assertIsNotNone(m)
        name, pos, tier, blob, rookie, trend = m.groups()
        self.assertEqual(name, "Jahmyr Gibbs")
        self.assertEqual(pos, "RB1")
        self.assertEqual(tier, "T1")
        self.assertEqual(blob, "99981")
        self.assertEqual(trend, "2")

    def test_matches_a_pick_row_shape(self):
        m = dm._KTC_ROW_RE.match("2027 Early 1st PICK T6 693822 2")
        self.assertIsNotNone(m)
        name, pos, tier, blob, rookie, trend = m.groups()
        self.assertEqual(name, "2027 Early 1st")
        self.assertEqual(pos, "PICK")

    def test_matches_rookie_flag(self):
        m = dm._KTC_ROW_RE.match("Jeremiyah Love RB4 T4 745714 R 1")
        self.assertIsNotNone(m)
        self.assertTrue(m.group(5))  # the " R" group is present


class EspnIdpRowRegexTests(unittest.TestCase):
    def test_matches_glued_team_and_status_flag(self):
        m = dm._ESPN_IDP_ROW_RE.match("2.\xa0Myles Garrett, LARQ 2 3 2 2.3")
        self.assertIsNotNone(m)
        rank, name, team, status, a1, a2, a3, avg = m.groups()
        self.assertEqual(team, "LAR")
        self.assertEqual(status, "Q")

    def test_matches_space_separated_status_flag(self):
        # Confirmed on a real file: 2 of 120 real rows print "PHI O" with a space instead of
        # the usual glued "PHIO" -- the \s? in the regex exists specifically for this.
        m = dm._ESPN_IDP_ROW_RE.match("15.\xa0Jonathan Greenard, PHI O 15 15 16 15.3")
        self.assertIsNotNone(m)
        rank, name, team, status, a1, a2, a3, avg = m.groups()
        self.assertEqual(team, "PHI")
        self.assertEqual(status, "O")

    def test_matches_no_status_flag(self):
        m = dm._ESPN_IDP_ROW_RE.match("1.\xa0Maxx Crosby, LV 1 1 1 1.0")
        self.assertIsNotNone(m)
        self.assertEqual(m.group(4), "")


class FantasyProsRowRegexTests(unittest.TestCase):
    def test_dynasty_row(self):
        m = dm._FP_DYNASTY_ROW_RE.match("1 Ja'Marr Chase (CIN) WR1 26 1 2 1.0 0.2")
        self.assertIsNotNone(m)

    def test_dynasty_row_dst_with_dash_age(self):
        m = dm._FP_DYNASTY_ROW_RE.match("258 Denver Broncos (DEN) DST1 - 225 248 232.4 6.0")
        self.assertIsNotNone(m)

    def test_seasonal_row(self):
        m = dm._FP_SEASONAL_ROW_RE.match("1 Jahmyr Gibbs (DET) RB1 6")
        self.assertIsNotNone(m)

    def test_idp_row_with_trailing_sos_dash(self):
        m = dm._FP_IDP_ROW_RE.match("1 Jordyn Brooks (MIA) LB1 6 -")
        self.assertIsNotNone(m)


class RecencyWeightTests(unittest.TestCase):
    def test_today_is_full_weight(self):
        from datetime import date
        self.assertAlmostEqual(dm._recency_weight(date.today().isoformat()), 1.0, places=6)

    def test_one_halflife_ago_is_half_weight(self):
        from datetime import date, timedelta
        stale = (date.today() - timedelta(days=dm.COMPOSITE_RECENCY_HALFLIFE_DAYS)).isoformat()
        self.assertAlmostEqual(dm._recency_weight(stale), 0.5, places=6)

    def test_missing_date_gets_middling_weight(self):
        self.assertEqual(dm._recency_weight(None), 0.5)
        self.assertEqual(dm._recency_weight("not-a-date"), 0.5)


class RecencyGradeTests(unittest.TestCase):
    def test_grade_boundaries(self):
        self.assertEqual(dm.recency_grade(0), "Fresh")
        self.assertEqual(dm.recency_grade(7), "Fresh")
        self.assertEqual(dm.recency_grade(8), "Recent")
        self.assertEqual(dm.recency_grade(30), "Recent")
        self.assertEqual(dm.recency_grade(31), "Aging")
        self.assertEqual(dm.recency_grade(90), "Aging")
        self.assertEqual(dm.recency_grade(91), "Stale")

    def test_missing_age_is_unknown(self):
        self.assertEqual(dm.recency_grade(None), "Unknown")


#: `#305`: ONE HOME for the pool fillers, now that two tests in this class grow the same pool.
#: bot_research's percentile pool is segmented by offense/IDP position group (see
#: `_compute_percentiles`), so a filler must land in Crosby's own "idp" group to grow HIS pool --
#: an unpositioned dummy name would just form its own separate one-off group. Each name here
#: shares a (first-initial, last-name) key with a real IDP row in the baseline, because Draft
#: Sharks stores first-initial-only names, and that is how a finding's position resolves at all.
_IDP_POOL_FILLERS = [
    "Cole Schwesinger", "Chase Gray", "Zack Baun", "Robert Spillane", "Jake Campbell",
    "Will Anderson", "Aidan Hutchinson", "Jamie Sherwood", "Brandon Burns",
    "Andrew Van Ginkel", "Devin Lloyd", "Quinn Walker", "Fred Warner", "Eli Cooper",
    "Ben Cashman", "Roman Smith", "Cole Conner", "Nick Bonitto", "Felix Oluokun",
]


class CompositePoolSizeDampeningTests(unittest.TestCase):
    """The exact bug this class exists to prevent regressing: with a single bot_research
    finding on the books, EVERY finding read as the 100th percentile regardless of its actual
    rank (confirmed live -- a rank-1 claim and a rank-15 claim were indistinguishable), because
    a pool of one always ranks its only member first. COMPOSITE_MIN_TRUSTED_POOL_SIZE exists to
    stop a source that thin from swinging the composite as if its percentile were fully earned."""

    def setUp(self):
        self._tmpdir = tempfile.mkdtemp()
        self._orig_findings_path = bot_research.FINDINGS_PATH
        bot_research.FINDINGS_PATH = Path(self._tmpdir) / "bot_research.json"
        self.bot_research = bot_research
        self.addCleanup(lambda: shutil.rmtree(self._tmpdir, ignore_errors=True))
        self.addCleanup(setattr, bot_research, "FINDINGS_PATH", self._orig_findings_path)

    def test_a_thin_pool_is_damped_by_the_law_and_moves_the_score_less_than_a_trusted_one(self):
        """`#305`. THIS TEST USED TO ASSERT `move < 3.0`, AND HAD BEEN THE SUITE'S ONE STANDING
        FAILURE: the measured move is 3.3536. Three candidate replacements were rejected first,
        and the reasons are the reason this one looks the way it does.

        REJECTED -- the prose that sat above the old assertion. It defined the bound as "well
        under half of the gap between draftsharks' own reading and a naive 100th percentile
        reading", i.e. 0.5 * (100.0 - 25.0) = 37.5. **That bound is VACUOUS**: with damping
        removed entirely the move is 36.3, which is under 37.5, so a test asserting the prose
        would have passed with the exact bug this class exists to prevent fully restored.

        REJECTED -- the closed form `gap * w_bot / (w_ds + w_bot)`. It evaluates to the measured
        move exactly, which makes it a PIN ON THE FORMULA rather than a bound on behaviour: it
        restates the implementation and would fail on any deliberate reweighting.

        REJECTED -- raising the constant to 3.5 and dating it. That is `#56` precisely: sizing a
        repair to its sample, stale again the moment the weights move, with nothing saying so.

        WHAT THIS ASSERTS INSTEAD, and the point is that NONE of it is a magnitude anybody had to
        invent. The damping law is `base * recency * min(1.0, pool / MIN)`. Two legitimate
        production states bracket it: a pool of 1 (factor `1/MIN`) and a pool of MIN (factor
        1.0). Comparing them IS the ablation -- at pool MIN the damping is inert, so the trusted
        move is the undamped move -- but performed with two real pools rather than by toggling a
        production constant, which is what `#222` asks for.

        MEASURED when this was written, as an OBSERVATION and deliberately not as an assertion
        (`#326`: an observed margin written in the grammar of a guarantee is what goes stale):
        pool 1 -> weight 0.025000, move 3.4000; pool 20 -> weight 0.500000, move 36.5000; weight
        ratio exactly 20.0, move ratio 10.74. The move ratio is NOT asserted because it depends
        on the other sources' weight mix and would rot on any reweighting; the weight ratio is
        asserted because the law fixes it at exactly MIN.
        """
        MIN = dm.COMPOSITE_MIN_TRUSTED_POOL_SIZE
        baseline_only = dm.DataMerger().composite_player_score("Maxx Crosby", position="DL")

        _admitted_finding("Maxx Crosby", "ESPN", "ranked #1 DL", rank=1)
        thin = dm.DataMerger().composite_player_score("Maxx Crosby", position="DL")
        thin_bot = next(c for c in thin["components"] if c["source"] == "bot_research")
        thin_move = thin["score"] - baseline_only["score"]

        for i, name in enumerate(_IDP_POOL_FILLERS):
            _admitted_finding(name, "ESPN", "filler", rank=i + 2)
        trusted = dm.DataMerger().composite_player_score("Maxx Crosby", position="DL")
        trusted_bot = next(c for c in trusted["components"] if c["source"] == "bot_research")
        trusted_move = trusted["score"] - baseline_only["score"]

        # The two states are the ones the law brackets, and the subject stays rank 1 in both --
        # so percentile is held at 100 and the WEIGHT is the only thing that moves. Without this
        # the comparison below would be measuring a percentile change as well.
        self.assertEqual(thin_bot["pool_size"], 1)
        self.assertEqual(trusted_bot["pool_size"], MIN)
        self.assertEqual(thin_bot["percentile"], 100.0)
        self.assertEqual(trusted_bot["percentile"], 100.0)

        # 1. THE LAW AT POOL 1, exactly. The sibling test pins the other end (pool == MIN, where
        #    min() returns 1.0); this pins the damped end, in the same terms, from the same
        #    constants. No invented number.
        self.assertAlmostEqual(
            thin_bot["weight"],
            dm.COMPOSITE_SOURCE_WEIGHTS["bot_research"]
            * dm._recency_weight(thin_bot["source_date"]) / MIN,
            places=6,
            msg="a pool-of-one source is not being damped by exactly 1/MIN")

        # 2. THE RATIO OF TWO PRODUCTION WEIGHTS is exactly MIN. Observed, not reconstructed --
        #    both come off real components. This is the assertion that fails if damping is
        #    WEAKENED rather than removed, because a halved divisor gives a ratio of MIN/2.
        self.assertAlmostEqual(trusted_bot["weight"] / thin_bot["weight"], float(MIN), places=6,
                               msg="the trusted-to-thin weight ratio is not COMPOSITE_MIN_"
                                   "TRUSTED_POOL_SIZE; the damping law has changed")

        # 3. THE END-TO-END CONSEQUENCE, which is what this class's docstring is about and what
        #    option 2 (delete and lean on the sibling) would have lost.
        #
        #    `#305b`: THIS WAS JUST `assertLess(thin_move, trusted_move)` AND THAT WAS A HOLE.
        #    An adversarial review found it and measurement confirmed it: a bare ordering is
        #    monotonicity of a weighted mean, so with the divisor merely HALVED the odds ratio
        #    collapses to 9.99 and the ordering still PASSES. The weight limbs above do catch
        #    that, but they are mechanism -- the only CONSEQUENCE limb was blind to a weakening,
        #    which is the half of the space this class exists to defend.
        #
        #    Adding one component at percentile 100 and weight w to a mean of total weight W
        #    gives (B*W + 100*w)/(W + w), so move / (gap - move) == w / W EXACTLY -- whatever W
        #    is and however many sources compose it. Taking that at both pools recovers the pool
        #    factor from the SCORES ALONE, with the other sources' weight mix CANCELLING. That
        #    cancellation is why this survives the reweighting that disqualified the closed-form
        #    candidate: it pins the SHAPE of the aggregation, not the weights. It would need
        #    rewriting if the aggregator stopped being a weighted arithmetic mean over
        #    percentiles (a median or trimmed mean would break the identity) -- stated here so
        #    that is a decision rather than a surprise.
        gap = 100.0 - baseline_only["score"]
        thin_odds = thin_move / (gap - thin_move)
        trusted_odds = trusted_move / (gap - trusted_move)

        #    The tolerance is the ENGINE'S OWN REPORTING PRECISION, not a sample. `score` is
        #    `round(score, 1)` (data_merger.py:2860), so each of the three scores carries +/-0.05;
        #    propagated through the ratio that is a band of 19.3558..20.6110, worst deviation
        #    0.6442. The nearest mutant (divisor halved) sits at 9.9910, i.e. 10.009 away, so any
        #    tolerance in (0.64, 10.0) separates the law from it. 1.0 is the rounding bound
        #    rounded up, and it is derived rather than invented -- which is the whole point of
        #    this item.
        self.assertAlmostEqual(
            trusted_odds / thin_odds, float(MIN), delta=1.0,
            msg=f"the thin/trusted move pair does not recover a 1/MIN pool factor: "
                f"odds ratio {trusted_odds / thin_odds:.4f} against MIN={MIN}")
        self.assertLess(thin_move, trusted_move,
                        f"a thin pool moved the composite by {thin_move:.4f}, a trusted pool by "
                        f"{trusted_move:.4f}; damping is not reducing a thin source's influence")

    def test_weight_ramps_back_up_as_pool_grows_to_the_trusted_threshold(self):
        _admitted_finding("Maxx Crosby", "ESPN", "ranked #1 DL", rank=1)
        # bot_research's percentile pool is segmented by offense/IDP position group (see
        # _compute_percentiles), so fillers need to land in Crosby's own "idp" group to grow
        # HIS pool -- an unpositioned dummy name would just form its own separate one-off group.
        # Each of these shares a (first-initial, last-name) key with a real IDP row in the
        # baseline (Draft Sharks stores first-initial-only names), which is how that grouping
        # resolves a finding's position at all.
        idp_fillers = _IDP_POOL_FILLERS
        self.assertEqual(len(idp_fillers), dm.COMPOSITE_MIN_TRUSTED_POOL_SIZE - 1)
        for i, name in enumerate(idp_fillers):
            _admitted_finding(name, "ESPN", "filler", rank=i + 2)
        result = dm.DataMerger().composite_player_score("Maxx Crosby", position="DL")
        bot_component = next(c for c in result["components"] if c["source"] == "bot_research")
        self.assertEqual(bot_component["pool_size"], dm.COMPOSITE_MIN_TRUSTED_POOL_SIZE)
        self.assertAlmostEqual(
            bot_component["weight"],
            dm.COMPOSITE_SOURCE_WEIGHTS["bot_research"] * dm._recency_weight(bot_component["source_date"]),
            places=4,
        )

    def test_structured_sources_are_unaffected_by_a_thin_bot_research_pool(self):
        # Draft Sharks/DynastyProcess/etc. already have hundreds of rows -- their own weight
        # should be untouched by bot_research separately having only one entry.
        baseline_only = dm.DataMerger().composite_player_score("Ja'Marr Chase", position="WR")
        _admitted_finding("Some Unrelated Player", "ESPN", "unrelated claim", rank=1)
        after = dm.DataMerger().composite_player_score("Ja'Marr Chase", position="WR")
        ds_before = next(c for c in baseline_only["components"] if c["source"] == "draftsharks")
        ds_after = next(c for c in after["components"] if c["source"] == "draftsharks")
        self.assertAlmostEqual(ds_before["weight"], ds_after["weight"], places=6)


class BotResearchPercentilePositionSegmentationTests(unittest.TestCase):
    """bot_research findings carry whatever rank the source itself used, which is very often
    POSITION-RELATIVE ("#1 DL", "#1 RB") rather than a cross-position overall rank. Confirmed
    live: an offense "#1" claim and an IDP "#1" claim landed on the identical percentile
    (75.0) when pooled together, even though a #1 RB is worth far more than a #1 DL in real
    dynasty terms -- the same scarcity gap Draft Sharks' own trade_value already reflects.
    _compute_percentiles segments bot_research's pool by offense/IDP group to fix that."""

    def setUp(self):
        self._tmpdir = tempfile.mkdtemp()
        self._orig_findings_path = bot_research.FINDINGS_PATH
        bot_research.FINDINGS_PATH = Path(self._tmpdir) / "bot_research.json"
        self.bot_research = bot_research
        self.addCleanup(lambda: shutil.rmtree(self._tmpdir, ignore_errors=True))
        self.addCleanup(setattr, bot_research, "FINDINGS_PATH", self._orig_findings_path)

    def test_number_one_offense_and_number_one_idp_claims_stay_in_separate_pools(self):
        _admitted_finding("Bijan Robinson", "FantasyPros", "ranked #1 RB", rank=1)
        _admitted_finding("Maxx Crosby", "ESPN", "ranked #1 DL", rank=1)
        merger = dm.DataMerger()
        bijan = merger.composite_player_score("Bijan Robinson", position="RB")
        crosby = merger.composite_player_score("Maxx Crosby", position="DL")
        bijan_bot = next(c for c in bijan["components"] if c["source"] == "bot_research")
        crosby_bot = next(c for c in crosby["components"] if c["source"] == "bot_research")
        # Each is alone in its own offense/IDP group now, not pooled together as a group of two.
        self.assertEqual(bijan_bot["pool_size"], 1)
        self.assertEqual(crosby_bot["pool_size"], 1)

    def test_a_weak_offense_claim_does_not_borrow_an_idp_players_percentile(self):
        # A #1 IDP claim shouldn't inflate/deflate based on an unrelated offense player's rank,
        # and vice versa -- confirms the two groups' percentiles are computed independently.
        _admitted_finding("Maxx Crosby", "ESPN", "ranked #1 DL", rank=1)
        _admitted_finding("Some Bench WR", "ESPN", "ranked #40 WR", rank=40)
        merger = dm.DataMerger()
        crosby = merger.composite_player_score("Maxx Crosby", position="DL")
        crosby_bot = next(c for c in crosby["components"] if c["source"] == "bot_research")
        self.assertEqual(crosby_bot["percentile"], 100.0)
        self.assertEqual(crosby_bot["pool_size"], 1)


class CompositeScoreOnRealBaselineTests(unittest.TestCase):
    """Exercises the real committed baseline data (data/baseline/**) end to end -- this is
    the actual fixture data the app ships with, so these tests double as a regression check
    that a future edit to any baseline CSV or parser doesn't silently break matching."""

    @classmethod
    def setUpClass(cls):
        cls.merger = dm.DataMerger()

    def test_baseline_loads_nonempty(self):
        self.assertTrue(self.merger.is_loaded)
        self.assertTrue(self.merger.is_external_values_loaded)

    def test_known_qb_and_dl_sharing_a_name_resolve_independently(self):
        # The exact real-world collision this session's _position_group fix exists for.
        qb = self.merger.merge_player("Josh Allen", position="QB")
        dl = self.merger.merge_player("Josh Allen", position="DL")
        self.assertTrue(qb.get("matched"))
        self.assertTrue(dl.get("matched"))
        self.assertEqual(qb.get("position"), "QB")
        self.assertEqual(dl.get("position"), "DL")
        self.assertNotEqual(qb.get("trade_value"), dl.get("trade_value"))

    def test_composite_score_is_none_for_a_nonexistent_player(self):
        self.assertIsNone(self.merger.composite_player_score("Definitely Not A Real Nfl Player Xyz"))

    def test_composite_score_never_exceeds_100_or_drops_below_0(self):
        for name, pos in (("Ja'Marr Chase", "WR"), ("Josh Allen", "QB"), ("Bijan Robinson", "RB")):
            result = self.merger.composite_player_score(name, position=pos)
            self.assertIsNotNone(result, name)
            self.assertGreaterEqual(result["score"], 0)
            self.assertLessEqual(result["score"], 100)

    def test_draft_sharks_own_scarcity_gap_between_offense_and_idp_survives_the_composite(self):
        # The bug this test exists to prevent regressing: computing a percentile of
        # trade_value against the WHOLE pool (offense and IDP mixed, heavily bottom-loaded
        # with bench/depth players) made a clear NFL QB1 (Joe Burrow) and a solid-but-
        # unspectacular LB (Zack Baun) come out at nearly identical composite scores (83.3 vs
        # 81.1), even though Draft Sharks' own raw trade_value already says they aren't close
        # (32 vs 28 on a scale where elite offense reaches 100 and elite IDP tops out ~35-45).
        # Using trade_value directly (already 0-100, already scarcity-adjusted) instead of
        # re-deriving a percentile from it should keep them clearly separated.
        burrow = self.merger.composite_player_score("Joe Burrow", position="QB")
        baun = self.merger.composite_player_score("Zack Baun", position="LB")
        self.assertIsNotNone(burrow)
        self.assertIsNotNone(baun)
        self.assertGreater(burrow["score"] - baun["score"], 20)

    def test_single_source_idp_composite_equals_its_own_trade_value(self):
        # With only Draft Sharks contributing (no dynasty-scope IDP externals exist), the
        # composite should read as exactly what Draft Sharks itself said -- not a percentile
        # transform of it -- since trade_value is already on the composite's own 0-100 scale.
        crosby = self.merger.merge_player("Maxx Crosby", position="DL")
        composite = self.merger.composite_player_score("Maxx Crosby", position="DL")
        self.assertIsNotNone(composite)
        self.assertEqual(len(composite["components"]), 1)
        self.assertEqual(composite["components"][0]["source"], "draftsharks")
        self.assertAlmostEqual(composite["score"], crosby["trade_value"], places=4)

    def test_composite_capable_source_names_excludes_redraft_only_espn(self):
        # ESPN's only baseline file is redraft-scope and structurally excluded from the
        # composite entirely -- confirmed live, the sidebar's "Composite Sources Loaded" used
        # to count it anyway just because its rows existed in external_values at all.
        names = self.merger.composite_capable_source_names()
        self.assertNotIn("espn", names)
        # FantasyPros' dynasty file DOES feed the composite (only its best-ball/IDP-redraft
        # files are excluded), so the source name itself should still show as capable.
        self.assertIn("fantasypros", names)
        self.assertIn("dynastyprocess", names)
        self.assertIn("keeptradecut", names)

    def test_composite_components_only_drawn_from_dynasty_sources(self):
        # FantasyPros' best_ball_rankings.csv and idp_redraft_rankings.csv, and ESPN's
        # idp_redraft_rankings.csv, are redraft-scope and must never appear as a composite
        # component -- only dynasty-scope sources belong in _EXTERNAL_PERCENTILE_RULES.
        result = self.merger.composite_player_score("Maxx Crosby", position="DL")
        sources = {c["source"] for c in result["components"]} if result else set()
        self.assertTrue(sources.issubset({"draftsharks", "dynastyprocess", "fantasypros", "keeptradecut", "bot_research"}))


class FantasyProsAgeFieldAvailabilityTests(unittest.TestCase):
    """Measurement-only regression from the dynasty-horizon/aging-signal audit (priority 5 of
    the current audit roadmap): confirms exactly what real age data this app already has
    access to today, and exactly how far it currently reaches -- without adding any new
    valuation signal (per the standing "don't add an age bonus just because we found the
    data -- establish the missing-information case first" instruction).

    Real, verified facts this pins down:
      - FantasyPros' committed Dynasty PPR Rankings CSV (data/baseline/external/fantasypros/
        dynasty_ppr_rankings.csv) has a real, populated "age" column -- confirmed directly off
        the committed file's own header and first data rows.
      - DataMerger.external_player_values() has no fixed field whitelist (see its own
        docstring: "every non-null field on the matched row rides along") -- age reaches this
        far, in the raw dict, for any offense player FantasyPros' dynasty list covers.
      - It goes no further: composite_player_score only ever reads FantasyPros' "rank" field
        for this file (see _EXTERNAL_PERCENTILE_RULES), and app.py's own
        describe_external_value only ever renders value_1qb/value_2qb/value/rank/tier -- age
        is silently dropped there, never reaching the LLM panel's rendered text either.
      - FantasyPros' IDP export (parse_fantasypros_idp_pdf) has NO age column at all -- a
        genuinely different, season-long/redraft-shaped export with no dynasty spread columns.
        Combined with the already-known gap that Draft Sharks has no real proj_3yr for IDP
        (see run_scoring_propagation_sweep.py's Experiment C), this confirms IDP dynasty
        valuation has zero forward-looking age-adjacent signal from any currently-ingested
        source -- a genuine data gap, not just an unused field, unlike offense.
    """

    @classmethod
    def setUpClass(cls):
        cls.merger = dm.DataMerger()

    def test_fantasypros_dynasty_csv_has_a_real_populated_age_column(self):
        path = Path("data/baseline/external/fantasypros/dynasty_ppr_rankings.csv")
        df = pd.read_csv(path)
        self.assertIn("age", df.columns)
        self.assertGreater(df["age"].notna().sum(), 50, "expected age populated for most real rows")

    def test_age_rides_along_in_external_player_values_for_a_real_offense_player(self):
        matches = self.merger.external_player_values("Ja'Marr Chase", position="WR")
        fp_rows = [m for m in matches if m.get("source_name") == "fantasypros" and "dynasty" in (m.get("source_file") or "")]
        self.assertTrue(fp_rows, "expected a FantasyPros dynasty match for a real, well-covered player")
        self.assertIn("age", fp_rows[0])
        self.assertIsInstance(fp_rows[0]["age"], float)

    def test_fantasypros_idp_export_has_no_age_column(self):
        path = Path("data/baseline/external/fantasypros/idp_redraft_rankings.csv")
        if not path.exists():
            self.skipTest("no committed FantasyPros IDP baseline to check")
        df = pd.read_csv(path)
        self.assertNotIn("age", df.columns)


class ExternalSourceFreshnessTests(unittest.TestCase):
    """`#413`: the three sources that move the composite, each reporting its own age.

    EVERY TEST PINS `now`. The whole output is a difference against today, so a test that let
    the real clock in would assert today's numbers and be wrong tomorrow by construction --
    `#414`, and `#305` before it. The method takes `now` for exactly this.

    MERGERS ARE BUILT WITH `external_dir=`, not `baseline_dir=`. Found the hard way while
    drafting: `baseline_dir` does not redirect the external pool, so a "merger with no external
    data" built that way quietly loads the REAL baseline and the absent branch is never entered.
    That is `#332`'s each-builder-its-own-fixture problem wearing a constructor argument.
    """

    PINNED = date(2026, 12, 13)

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def _merger_with(self, body: Optional[str]):
        """A merger over a temp external pool, with every target file written as `body`, or
        over an EMPTY pool when `body` is None."""
        if body is not None:
            for source, filename in dm.external_upload_targets().items():
                p = self.tmp / source / filename
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(body)
        return dm.DataMerger(external_dir=self.tmp)

    def test_a_row_is_produced_for_every_source_that_moves_the_composite(self):
        """Derived from `external_upload_targets`, which derives from the percentile rules. A
        source that feeds the composite and has no row here is invisible on every surface."""
        rows = self._merger_with(None).external_freshness_entries(now=self.PINNED)
        names = sorted(row[0].partition(" — ")[0] for row in rows)
        self.assertEqual(sorted(dm.external_source_label(s)
                                for s in dm.external_upload_targets()), names)

    def test_no_row_is_produced_for_a_source_that_moves_nothing(self):
        """The other direction, and the one that matters: `espn` and the IDP/best-ball exports
        LOAD but feed no percentile rule, so an age for them would imply a consequence they do
        not have."""
        rows = dm.DataMerger().external_freshness_entries(now=self.PINNED)
        names = {row[0].partition(" — ")[0] for row in rows}
        self.assertNotIn("ESPN", names)
        self.assertEqual(len(dm.external_upload_targets()), len(rows))

    def test_a_dated_export_reports_its_own_age_against_the_given_clock(self):
        rows = self._merger_with("name,source_date\nA,2026-08-20\n").external_freshness_entries(
            now=self.PINNED)
        for label, as_of, days in rows:
            with self.subTest(label=label):
                self.assertEqual("2026-08-20", as_of)
                self.assertEqual(115, days)

    def test_the_clock_is_the_only_thing_that_moves_a_dated_row(self):
        """The same file read on two days gives two ages and ONE as-of date. This is `#414`'s
        whole finding stated as a property of the producer."""
        merger = self._merger_with("name,source_date\nA,2026-08-20\n")
        early = dict((r[0], r) for r in merger.external_freshness_entries(now=date(2026, 9, 1)))
        late = dict((r[0], r) for r in merger.external_freshness_entries(now=date(2026, 12, 13)))
        for label in early:
            with self.subTest(label=label):
                self.assertEqual(early[label][1], late[label][1], "the as-of date moved")
                self.assertEqual(12, early[label][2])
                self.assertEqual(115, late[label][2])

    def test_a_source_that_is_not_loaded_is_absent_with_its_reason_never_a_zero(self):
        """`#187`. A source contributing nothing is not "0 days old". The reason names the FILE,
        because that is what a person has to go and get."""
        for label, as_of, days in self._merger_with(None).external_freshness_entries():
            with self.subTest(label=label):
                self.assertIsNone(as_of)
                self.assertIsNone(days)
                self.assertIn("is not loaded", label)
                self.assertIn("nothing from this source reaches the composite", label)

    def test_an_undated_export_says_what_that_costs_it(self):
        """Not merely that it is undated: an undated source loses every precedence tie, which is
        the consequence a reader needs in order to act."""
        for label, as_of, days in self._merger_with(
                "name,value\nA,100\n").external_freshness_entries():
            with self.subTest(label=label):
                self.assertIsNone(as_of)
                self.assertIsNone(days)
                self.assertIn("no source_date", label)
                self.assertIn("precedence tie", label)

    def test_the_freshest_row_wins_when_an_export_carries_several_dates(self):
        """Matching `freshest_date` for the Draft Sharks pools: a file is as fresh as its newest
        row, not as its first."""
        rows = self._merger_with(
            "name,source_date\nA,2026-01-01\nB,2026-08-20\nC,2026-05-05\n"
        ).external_freshness_entries(now=self.PINNED)
        for label, as_of, _days in rows:
            with self.subTest(label=label):
                self.assertEqual("2026-08-20", as_of)

    def test_the_reason_survives_front_pages_own_parser(self):
        """The reason goes after an em dash because `front_page.split_reason` partitions on one
        to show the name and the reason in different places. Asserted THROUGH that function
        rather than against the convention."""
        import front_page
        for label, _as_of, _days in self._merger_with(None).external_freshness_entries():
            name, reason = front_page.split_reason(label)
            with self.subTest(label=label):
                self.assertNotEqual(name, reason, "the em dash did not split name from reason")
                self.assertIn(name, dm.EXTERNAL_SOURCE_LABELS.values())

    def test_the_manifest_carries_these_rows(self):
        """The point of the item. `build_freshness_manifest` is the ONE home for source age and
        these were missing from it, while Draft Sharks -- older than none of them -- had a row."""
        import freshness
        labels = [row[0] for row in freshness.build_freshness_manifest({}, dm.DataMerger())]
        for source in dm.external_upload_targets():
            expected = dm.external_source_label(source)
            with self.subTest(source=source):
                self.assertTrue(any(l.startswith(expected) for l in labels),
                                f"{expected} has no row in the freshness manifest")

    def test_the_manifest_still_imports_without_the_data_layer(self):
        """`freshness`'s own docstring: `ItCanBeImportedWithoutTheUI` fails "if streamlit, app or
        even data_merger ends up loaded". That is WHY these rows are a method asked of the merger
        the function already holds, rather than a module function it would have to import.
        Asserted here as well, structurally, so the reason for the design cannot be refactored
        away without something failing -- `test_freshness` checks the consequence in a
        subprocess, and this checks the cause in the source.
        """
        import ast
        tree = ast.parse(Path("freshness.py").read_text())
        # `tree.body` ONLY -- not `ast.walk`. A first version walked every node and failed on
        # `if TYPE_CHECKING: from data_merger import DataMerger`, which is the very deferral this
        # contract requires: that import never runs. "Top-level import" means literally in the
        # module body, and an annotation-only import is the correct way to have the name without
        # the module.
        imported = set()
        for node in tree.body:
            if isinstance(node, ast.Import):
                imported |= {alias.name.split(".")[0] for alias in node.names}
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                imported.add(node.module.split(".")[0])
        self.assertIn("sleeper_client", imported, "the scan found no imports at all")
        self.assertNotIn("data_merger", imported,
                         "freshness imports data_merger, which breaks the no-data-layer "
                         "contract its own docstring and ItCanBeImportedWithoutTheUI hold it to")


class AMergerBuiltAfterAREDIRECTReadsTheRedirectedTree(unittest.TestCase):
    """`#432`. Three of this class's four directories came from DEFAULT ARGUMENTS, which are
    bound once when this module is imported -- so redirecting every module constant and THEN
    constructing a merger sandboxed nothing at all:

        m.global_dir     = data/projections/_global        sandboxed=False
        m.baseline_dir   = data/baseline                   sandboxed=False
        m.external_dir   = data/baseline/external          sandboxed=False

    `league_dir` was the one that behaved, and the only one that was already a None sentinel.

    The SHAPE half of this guard is in `test_a_redirect_reaches_every_derived_path`, a
    whole-codebase scanner kept out of this module on purpose: constructing a merger is what
    `suite_taxonomy` uses to put a module in the slow tier, and that scanner belongs in the
    fast one.
    """

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self._saved = (dm.PROJECTIONS_DIR, dm.BASELINE_DIR)
        dm.PROJECTIONS_DIR = self.tmp / "projections"
        dm.BASELINE_DIR = self.tmp / "baseline"
        self.addCleanup(lambda: shutil.rmtree(self.tmp, ignore_errors=True))

    def tearDown(self):
        dm.PROJECTIONS_DIR, dm.BASELINE_DIR = self._saved

    def test_every_directory_it_reads_is_under_the_redirect(self):
        merger = dm.DataMerger()
        for attr in ("global_dir", "baseline_dir", "external_dir"):
            with self.subTest(attribute=attr):
                landed = getattr(merger, attr)
                self.assertTrue(str(landed).startswith(str(self.tmp)),
                                f"{attr} is {landed}, outside the redirect")

    def test_an_explicit_directory_still_wins_over_the_module(self):
        """The sentinel must not have turned an argument into a suggestion. None means "ask the
        module now"; a path means that path."""
        chosen = self.tmp / "somewhere" / "else"
        merger = dm.DataMerger(global_dir=chosen, baseline_dir=chosen, external_dir=chosen)
        for attr in ("global_dir", "baseline_dir", "external_dir"):
            with self.subTest(attribute=attr):
                self.assertEqual(chosen, getattr(merger, attr))


if __name__ == "__main__":
    unittest.main()
