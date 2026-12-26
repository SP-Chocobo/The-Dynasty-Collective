"""`#451b`. WHICH position stands in for rookie picks, and what the next one is worth.

`#450` stopped the wrong answer: it stripped the placeholder slots out of the board so no
kicker would be priced into them. It did not produce the right one, and it could only ever
express ONE league -- a constant named `K_AS_PICKS` carrying a sentence about kickers. The
owner's ruling is wider:

> "ask up front, is any position actually a replacement placeholder for rookies, and replacing
> that pool's values with rookies. in case it's team defenses, or kickers, or an idp player in
> a league that doesn't use idp players, or anything else. clean replacement, and what is being
> replaced with the rookies"

So the stored value is the SLOT LABEL, the options are the league's own `roster_positions`,
and the sentence is a template.

AND THE QUEUE REACHES A SURFACE. `rookie_picks` (landed at `#451`) knows what the Nth pick is
worth; `placeholders_taken` counts how many of this league's placeholder selections the draft
already holds; `live_source.placeholder_queue` joins them into one fact a page places.

WHAT WAS MEASURED AND REFUSED, because the owner asked for the pick to be valued "in the
context of player value" and the obvious reading does not work. Both arms built against the
real universe, one process, the owner's 16-team league, nothing drafted, production inputs:

    one synthetic row (the queue head alone, priced 83)
        row 301 of 1862, bpa 0.0 -- a one-row position IS its own replacement level
    the whole remaining ladder (64 rows, 48 priced 83..2)
        row 88 of 1925, bpa 81.0 -- the VOR is right and the RANK is not, because 81 points of
        trade value is not 81 projected points (`#152`, in `draft_room`'s own docstring)

`draft_room` has already measured the conversion between those scales and rejected it (mean
|bpa - trade_value| 11.7, max divergence 63.0), and `#56` forbids inventing the magnitude that
would close it. A pick has no points projection -- not a missing one, a nonexistent one. So
the comparison the page places is the one already in a single unit: the chart prices named
players too, and 5 of its 157 price above the 1.01.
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
import rookie_picks as rp  # noqa: E402

R7 = ROOT / "ui_explore" / "round7"

#: The owner's league, as its `roster_positions` really are.
ROSTER = (["QB", "RB", "RB", "WR", "WR", "TE", "FLEX", "FLEX", "FLEX", "SUPER_FLEX",
           "DL", "DL", "LB", "LB", "DB", "DB", "IDP_FLEX", "IDP_FLEX", "IDP_FLEX", "IDP_FLEX",
           "K", "K", "K"] + ["BN"] * 10)


def _league_builder():
    import importlib.util
    spec = importlib.util.spec_from_file_location("r7_league_t451b", R7 / "build_league.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


LG = _league_builder()


class FakeChart:
    """A trade-value frame with the columns `rookie_picks` reads, and nothing else.

    A REAL `DataMerger` IS NOT USED HERE on purpose: it loads four committed frames and the
    whole point of most of these cases is a chart that is WRONG in one specific way -- two
    source dates, no player rows, a shallower depth than the league drafts. A fixture that can
    only be the committed baseline cannot express any of them.
    """

    def __init__(self, rows, **meta):
        import pandas as pd
        recs = []
        for name, value, asset in rows:
            rec = {"name": name, "value": value, "asset_type": asset,
                   "norm_name": name.lower().strip()}
            rec.update(meta)
            recs.append(rec)
        self.trade_values = pd.DataFrame(recs)

    def pick_value(self, label):
        import pandas as pd
        if self.trade_values.empty:
            return None
        hit = self.trade_values[self.trade_values["norm_name"] == str(label).lower().strip()]
        return int(hit.iloc[0]["value"]) if not hit.empty else None


def chart(depth=12, players=(), dates=("2026-08-20",), years=(2027, 2028)):
    rows = []
    for rnd in (1, 2, 3):
        for slot in range(1, depth + 1):
            rows.append((f"{rnd}.{slot:02d}", max(1, 90 - (rnd - 1) * 30 - slot * 4), "rookie_pick_slot"))
    for y in years:
        rows.append((f"{y} Random Rd 1", 29, "future_pick"))
    for name, value in players:
        rows.append((name, value, "player"))
    c = FakeChart(rows)
    # one source_date per row, so a chart with two dates can be built
    c.trade_values["source_date"] = [dates[i % len(dates)] for i in range(len(c.trade_values))]
    c.trade_values["source_file"] = "fake_chart.csv"
    c.trade_values["source_league_type"] = "Dynasty"
    c.trade_values["source_scoring"] = "PPR"
    return c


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
# the arrangement names a SLOT


class TheArrangementNamesASlotNotAFixedPair(Redirected):

    def test_any_position_this_league_has_can_stand_in(self):
        """The owner named three different ones in one sentence: "team defenses, or kickers, or
        an idp player in a league that doesn't use idp players"."""
        for slot in ("K", "DEF", "DL", "TE"):
            lf.set_placeholder_arrangement("L1", slot)
            self.assertEqual(lf.get_placeholder_arrangement("L1"), slot)
            self.assertEqual(list(lf.placeholder_slots("L1")), [slot])

    def test_the_reason_carries_THAT_SLOTS_NAME(self):
        lf.set_placeholder_arrangement("L1", "DEF")
        why = lf.placeholder_reason("L1", "DEF")
        self.assertIn("DEF slots", why)
        self.assertIn("not a missing DEF", why)
        self.assertNotIn("kicker", why.lower())

    def test_one_template_rather_than_one_constant_per_position(self):
        """`#126`. Nine positions would be nine copies of one sentence, and the ninth would
        have drifted from the first. The source carries ONE."""
        src = (ROOT / "league_format.py").read_text()
        self.assertEqual(src.count("is a missing PICK, not a missing"), 1)

    def test_a_slot_that_is_not_a_position_is_REFUSED(self):
        for bad in ("FLEX", "SUPER_FLEX", "IDP_FLEX", "BN", "IR", "TAXI", "k_as_sandwiches"):
            with self.assertRaises(ValueError, msg=bad):
                lf.set_placeholder_arrangement("L1", bad)
        self.assertEqual(self.raw(), {})

    def test_a_flex_slot_carries_a_REASON_for_being_refused(self):
        """`#187`: the refusal says why rather than silently offering fewer options. A flex
        holds several positions, so "the Nth one taken" is not a sequence anyone drafts."""
        self.assertIn("several positions", lf.WHY_FLEX_CANNOT_STAND_IN)
        self.assertIn("Nth one taken", lf.WHY_FLEX_CANNOT_STAND_IN)

    def test_a_value_the_API_refuses_is_also_refused_ON_THE_WAY_BACK(self):
        """The store is hand-editable and shared with `app.py`, so an unreadable value can get
        in another way. Read back unvalidated it is a TRUTHY NAME."""
        lf.FORMATS_PATH.write_text(json.dumps({"L1": {"placeholders": "SUPER_FLEX"}}))
        self.assertIsNone(lf.get_placeholder_arrangement("L1"))
        self.assertEqual(lf.placeholder_slots("L1"), {})


class TheLegacyTokenStillReads(Redirected):

    def test_a_league_saved_under_the_old_token_reads_as_K(self):
        """`#446`: a migration only one of two writers knows about is how two stores stop being
        able to see each other. `#450` stored `k_as_picks`; it still means K."""
        lf.FORMATS_PATH.write_text(json.dumps({"L1": {"placeholders": lf.K_AS_PICKS}}))
        self.assertEqual(lf.get_placeholder_arrangement("L1"), "K")
        self.assertIn("K slots", lf.placeholder_reason("L1", "K"))

    def test_writing_the_old_token_NORMALISES_it(self):
        lf.set_placeholder_arrangement("L1", lf.K_AS_PICKS)
        self.assertEqual(self.raw(), {"L1": {"placeholders": "K"}})

    def test_the_old_token_still_strips_the_slot_from_the_board(self):
        """The whole point of `#450` must survive the vocabulary change."""
        lf.FORMATS_PATH.write_text(json.dumps({"L1": {"placeholders": lf.K_AS_PICKS}}))
        kept = lf.without_placeholder_slots("L1", ROSTER)
        self.assertNotIn("K", kept)
        self.assertEqual(len(kept), len(ROSTER) - 3)


class TheOptionsComeFromTheLeague(unittest.TestCase):

    def test_it_offers_the_leagues_own_position_slots_in_roster_order(self):
        self.assertEqual(lf.eligible_placeholder_slots(ROSTER),
                         ["QB", "RB", "WR", "TE", "DL", "LB", "DB", "K"])

    def test_it_offers_no_flex_and_no_bench(self):
        got = lf.eligible_placeholder_slots(ROSTER)
        for bad in ("FLEX", "SUPER_FLEX", "IDP_FLEX", "BN", "IR", "TAXI"):
            self.assertNotIn(bad, got)

    def test_a_league_with_no_position_slot_offers_NOTHING(self):
        self.assertEqual(lf.eligible_placeholder_slots(["FLEX", "BN", "BN"]), [])
        self.assertEqual(lf.eligible_placeholder_slots([]), [])
        self.assertEqual(lf.eligible_placeholder_slots(None), [])

    def test_a_slot_listed_twice_is_offered_once(self):
        self.assertEqual(lf.eligible_placeholder_slots(["K", "K", "K"]), ["K"])

    def test_it_is_DERIVED_and_the_module_hand_lists_no_option_set(self):
        """`#420`: a hand-listed set of options is a second home for a fact the league states,
        and it is wrong the first time a league is built differently."""
        src = (ROOT / "league_format.py").read_text()
        self.assertNotIn("PLACEHOLDER_OPTIONS", src)
        self.assertIn("pu.FANTASY_POSITIONS", src)


# ---------------------------------------------------------------------------------------------
# counting the placeholder selections


class CountingWhatHasBeenTaken(unittest.TestCase):

    PLAYERS = {
        "1": {"full_name": "A", "fantasy_positions": ["K"]},
        "2": {"full_name": "B", "fantasy_positions": ["RB"]},
        "3": {"full_name": "C", "fantasy_positions": ["K"]},
        "4": {"full_name": "D", "fantasy_positions": ["WR"]},
        "5": {"full_name": "E", "fantasy_positions": ["K"]},
    }

    def picks(self, *ids):
        return [{"player_id": i} for i in ids]

    def test_it_returns_the_ORDINALS_not_a_count(self):
        """`rookie_picks.held_by` needs to know WHICH of them a roster holds, and a bare count
        cannot say: a roster holding the 1st and 3rd placeholder taken holds the 1.01 and the
        1.03, which is a different pair of assets from the first two."""
        got = lf.placeholders_taken(self.picks("1", "2", "3", "4", "5"), self.PLAYERS, "K")
        self.assertEqual(got, [1, 3, 5])

    def test_the_ordinal_is_LEAGUE_WIDE_in_the_drafts_own_order(self):
        """The owner's rule indexes placeholder selections, not picks -- "first kicker
        represents 1.01, second kicker represents 1.02"."""
        got = lf.placeholders_taken(self.picks("2", "4", "1"), self.PLAYERS, "K")
        self.assertEqual(got, [3])

    def test_a_pick_whose_player_is_unknown_is_SKIPPED_not_counted(self):
        """Nothing can say whether it was a placeholder, so counting it would move every later
        ordinal by one and rename every pick after it."""
        got = lf.placeholders_taken(self.picks("1", "999", "3"), self.PLAYERS, "K")
        self.assertEqual(got, [1, 2])

    def test_no_slot_means_no_queue_at_all(self):
        self.assertEqual(lf.placeholders_taken(self.picks("1", "3"), self.PLAYERS, None), [])
        self.assertEqual(lf.placeholders_taken(self.picks("1"), self.PLAYERS, ""), [])

    def test_no_picks_is_an_EMPTY_LIST_not_a_failure(self):
        self.assertEqual(lf.placeholders_taken([], self.PLAYERS, "K"), [])
        self.assertEqual(lf.placeholders_taken(None, self.PLAYERS, "K"), [])

    def test_the_position_comes_from_the_ONE_HOME(self):
        """`#126`. `pu.player_position` already owns "what position is this player"; a second
        reading of `fantasy_positions[0]` here is a second implementation."""
        src = (ROOT / "league_format.py").read_text()
        self.assertIn("pu.player_position(info)", src)
        self.assertNotIn('fantasy_positions"][0]', src)


# ---------------------------------------------------------------------------------------------
# the chart-unit comparison


class WhereAPickSitsAmongPlayers(unittest.TestCase):

    def test_it_counts_the_charts_own_named_players(self):
        c = chart(players=[("Big", 95), ("Mid", 50), ("Small", 10)])
        self.assertEqual(rp.named_above(c, 50), {"above": 1, "of": 3,
                                                 "why": rp.WHY_NOT_A_BOARD_RANK})

    def test_it_counts_NO_PICKS(self):
        """The chart prices 36 pick slots and 2 future picks in this fixture. Counting them
        would make "5 named players above the 1.01" into a comparison with itself."""
        c = chart(players=[("Big", 95)])
        got = rp.named_above(c, 50)
        self.assertEqual(got["of"], 1)

    def test_none_above_is_a_MEASURED_ZERO_and_not_an_absence(self):
        c = chart(players=[("Small", 10)])
        self.assertEqual(rp.named_above(c, 99)["above"], 0)

    def test_an_unpriced_slot_compares_to_NOTHING(self):
        """`#187`: "no player is priced above it" and "nothing could be compared" are two
        different answers and only the first is a number."""
        self.assertIsNone(rp.named_above(chart(players=[("Big", 95)]), None))

    def test_a_chart_with_no_player_rows_compares_to_NOTHING(self):
        self.assertIsNone(rp.named_above(chart(players=[]), 50))

    def test_no_chart_at_all_compares_to_NOTHING(self):
        self.assertIsNone(rp.named_above(FakeChart([]), 50))

    def test_the_reason_says_it_is_NOT_A_BOARD_RANK(self):
        """The whole hazard of this number is that it reads like one. `#346`: a figure whose
        basis is unstated is prose outrunning the function behind it."""
        self.assertIn("not a draft-board rank", rp.WHY_NOT_A_BOARD_RANK)
        self.assertIn("do not convert", rp.WHY_NOT_A_BOARD_RANK)


class TheClassYearIsTheCHARTS(unittest.TestCase):

    def test_the_year_is_the_earliest_the_chart_names(self):
        self.assertEqual(rp.inferred_class_year(chart(years=(2027, 2028))), 2027)
        self.assertEqual(rp.inferred_class_year(chart(years=(2031,))), 2031)

    def test_a_chart_that_names_no_year_says_NOTHING(self):
        self.assertIsNone(rp.inferred_class_year(chart(years=())))
        self.assertEqual(rp.chart_years(FakeChart([])), [])

    def test_the_caveat_defaults_to_the_charts_own_year(self):
        """`#414`/`#448`: a year hardcoded by a caller goes stale the day a newer chart loads,
        and the caller cannot then disagree with the data."""
        why = rp.class_caveat(chart(years=(2029, 2030)))
        # ANCHORED TO THE CLAIM, not to the digits. The sentence names the year twice -- once
        # as the class and once as `first_future` -- so `assertIn("2029", why)` passed with a
        # hardcoded default of 2027 still in place. A mutation found it.
        self.assertIn("the 2029 class", why)
        self.assertIn("inference", why)
        self.assertNotIn("2027", why)

    def test_the_years_have_ONE_derivation(self):
        """`#126`: the first version spelled the four-digit scan twice."""
        src = (ROOT / "rookie_picks.py").read_text()
        self.assertEqual(src.count("len(head[0]) == 4") + src.count("len(n.split()[0]) == 4"), 1)


# ---------------------------------------------------------------------------------------------
# the producer


class ThePlaceholderQueue(Redirected):

    LEAGUE = {"league_id": "L1", "roster_positions": list(ROSTER),
              "total_rosters": 16, "settings": {"num_teams": 16}}
    PLAYERS = {str(i): {"full_name": f"P{i}", "fantasy_positions": ["K"]} for i in range(6)}

    def picks(self, n):
        return [{"player_id": str(i)} for i in range(n)]

    def queue(self, n=0, merger=None, league=None):
        lf.set_placeholder_arrangement("L1", "K")
        # the players have to cover the picks, or the uncounted ones silently shorten the queue
        players = {str(i): {"full_name": f"P{i}", "fantasy_positions": ["K"]} for i in range(n or 1)}
        return ls.placeholder_queue(league or self.LEAGUE, self.picks(n), players,
                                    chart() if merger is None else merger)

    def test_no_arrangement_produces_NOTHING_not_a_row_of_absences(self):
        """A panel of absences about a setting nobody turned on is noise, not information."""
        self.assertIsNone(ls.placeholder_queue(self.LEAGUE, [], self.PLAYERS, chart()))

    def test_the_next_pick_is_the_one_after_what_is_taken(self):
        self.assertEqual(self.queue(0)["next"]["label"], "1.01")
        self.assertEqual(self.queue(3)["next"]["label"], "1.04")
        self.assertEqual(self.queue(5)["next"]["label"], "1.06")

    def test_the_slot_is_read_against_THIS_LEAGUES_TEAM_COUNT(self):
        """A 16-team league's 17th placeholder selection is the 2.01; a 12-team chart would
        call it the 2.05. Hard-coding twelve prices every slot against the wrong round."""
        small = dict(self.LEAGUE, total_rosters=12, settings={"num_teams": 12})
        lf.set_placeholder_arrangement("L1", "K")
        players = {str(i): {"full_name": f"P{i}", "fantasy_positions": ["K"]} for i in range(16)}
        picks = [{"player_id": str(i)} for i in range(16)]
        self.assertEqual(ls.placeholder_queue(self.LEAGUE, picks, players, chart())
                         ["next"]["label"], "2.01")
        self.assertEqual(ls.placeholder_queue(small, picks, players, chart())
                         ["next"]["label"], "2.05")

    def test_the_price_falls_as_the_queue_drains(self):
        values = [self.queue(n)["next"]["value"] for n in range(4)]
        self.assertEqual(values, sorted(values, reverse=True))
        self.assertGreater(values[0], values[-1])

    def test_a_slot_the_chart_does_not_price_carries_its_REASON(self):
        """The chart is 12 deep and this league drafts 16 a round. The four it leaves out are
        the WORST in the round, so the round's flat price would overstate them (`#187`)."""
        q = self.queue(12)
        self.assertEqual(q["next"]["label"], "1.13")
        self.assertIsNone(q["next"]["value"])
        self.assertIn("16 slots a round", q["next_why"])

    def test_the_unpriced_slots_are_NAMED(self):
        """"1.13 has no price" is a different thing to know from "4 are unpriced"."""
        q = self.queue(0)
        self.assertEqual(q["unpriced"][:4], ["1.13", "1.14", "1.15", "1.16"])
        self.assertEqual(len(q["unpriced"]), 12)

    def test_an_exhausted_queue_is_its_OWN_state(self):
        """Different from a chart that prices nothing. 3 K slots x 16 teams = 48 picks."""
        lf.set_placeholder_arrangement("L1", "K")
        players = {str(i): {"full_name": f"P{i}", "fantasy_positions": ["K"]} for i in range(48)}
        picks = [{"player_id": str(i)} for i in range(48)]
        q = ls.placeholder_queue(self.LEAGUE, picks, players, chart())
        self.assertIsNone(q["next"])
        self.assertEqual(q["next_why"], rp.WHY_QUEUE_EXHAUSTED)
        self.assertEqual(q["taken"], 48)

    def test_the_depth_comes_from_the_LEAGUES_OWN_SLOT_COUNT(self):
        q = self.queue(0)
        self.assertEqual(q["per_team"], 3)
        self.assertIn("3 rounds deep", q["depth_why"])
        self.assertIn("48 picks across 16 teams", q["depth_why"])

    def test_the_depth_says_it_is_a_FLOOR(self):
        """`#56` forbids padding it by a guessed margin; `#187` requires a bound to say what
        kind of bound it is. A team can stash a pick on the bench."""
        self.assertIn("bench", self.queue(0)["depth_why"])

    def test_no_merger_keeps_the_SLOT_and_the_COUNT_and_loses_only_the_PRICES(self):
        lf.set_placeholder_arrangement("L1", "K")
        q = ls.placeholder_queue(self.LEAGUE, self.picks(3), self.PLAYERS, None)
        self.assertEqual(q["slot"], "K")
        self.assertEqual(q["taken"], 3)
        self.assertIsNone(q["next"])
        self.assertIn("no valuation bank", q["next_why"])

    def test_no_team_count_is_a_DIFFERENT_absence_from_no_chart(self):
        """The ordinal maps onto a slot only through the team count, so without one there is no
        pick to name -- and that is not "the chart prices nothing"."""
        lf.set_placeholder_arrangement("L1", "K")
        bare = {"league_id": "L1", "roster_positions": list(ROSTER)}
        q = ls.placeholder_queue(bare, [], {}, chart())
        self.assertIsNone(q["next"])
        self.assertIn("team count could not be determined", q["next_why"])
        self.assertNotEqual(q["next_why"], rp.WHY_QUEUE_EXHAUSTED)

    def test_a_FLOORED_team_count_is_refused_rather_than_used(self):
        """`team_count` never returns 0 -- it floors at ONE and says so in its basis. Used, a
        floor of one makes every placeholder selection the first of its round, so the 17th
        reads "Rookie Pick 17.01" instead of "2.01": plausible-looking and wrong."""
        lf.set_placeholder_arrangement("L1", "K")
        bare = {"league_id": "L1", "roster_positions": list(ROSTER)}
        players = {str(i): {"full_name": f"P{i}", "fantasy_positions": ["K"]} for i in range(17)}
        q = ls.placeholder_queue(bare, [{"player_id": str(i)} for i in range(17)],
                                 players, chart())
        self.assertIsNone(q["next"])
        self.assertEqual(q["taken"], 17)

    def test_a_DECLARED_team_count_is_used(self):
        """The floor refusal must not swallow a league that states its own roster total."""
        lf.set_placeholder_arrangement("L1", "K")
        stated = {"league_id": "L1", "roster_positions": list(ROSTER), "total_rosters": 16}
        self.assertEqual(ls.placeholder_queue(stated, [], {}, chart())["next"]["label"], "1.01")

    def test_the_bank_and_its_date_ride_with_the_price(self):
        """`#414`, `#448`: a figure that does not say when it was measured cannot be judged
        stale, and this one goes stale the day a new chart loads."""
        q = self.queue(0)
        self.assertEqual(q["dated"], "2026-08-20")
        self.assertEqual(q["bank"], "fake_chart.csv")
        self.assertEqual(q["next"]["dated"], "2026-08-20")

    def test_two_banks_that_disagree_report_NO_DATE_with_a_reason(self):
        """Reporting the first would stamp every price with one bank's date while some came
        from another -- `#346`'s defect with a provenance field instead of a figure."""
        q = self.queue(0, merger=chart(dates=("2026-08-20", "2025-01-01")))
        self.assertIsNone(q["dated"])

    def test_the_format_caveat_rides_on_every_queue(self):
        """The chart does not state 1QB vs Superflex, and superflex materially changes what a
        quarterback -- and therefore a pick -- is worth."""
        self.assertIn("Superflex", self.queue(0)["format_why"])
        self.assertIn("Superflex", self.queue(12)["format_why"])

    def test_the_slot_sentence_travels_with_the_queue(self):
        self.assertIn("K slots", self.queue(0)["why"])


class TheProducerIsWiredIntoTheSnapshot(unittest.TestCase):

    def test_from_snapshot_writes_the_queue_and_the_options(self):
        """`#366`: a field no producer fills is a surface with nothing behind it; the arrow
        reversed is a surface with no field. Both halves have to exist."""
        import inspect
        src = inspect.getsource(ls.from_snapshot)
        self.assertIn('fx["placeholder_queue"] = placeholder_queue(', src)
        self.assertIn('fx["placeholder_options"] =', src)
        self.assertIn('fx["placeholder_options_why"] =', src)

    def test_the_queue_reads_the_drafts_OWN_picks(self):
        import inspect
        self.assertIn('(draft_info or {}).get("picks")',
                      inspect.getsource(ls.from_snapshot))

    def test_the_options_it_writes_are_THIS_SNAPSHOTS_OWN_SLOTS(self):
        """`#420`, and a mutation is why this is behavioural. The source assertion above is
        satisfied by `fx["placeholder_options"] = ["K", "DEF"]`, which is exactly the hand-list
        the rule forbids. A league with a TE slot and no DEF has to offer TE and not DEF."""
        snap = {"league": {"league_id": "SNAP1", "name": "T",
                           "roster_positions": ["QB", "RB", "TE", "FLEX", "K", "BN"],
                           "total_rosters": 12, "settings": {"num_teams": 12}},
                "rosters": [], "users": [], "nfl_state": {"week": 1}}
        fx, _report = ls.from_snapshot(snap, {}, {}, owner_id=None, merger=None)
        self.assertEqual(fx["placeholder_options"], ["QB", "RB", "TE", "K"])
        self.assertNotIn("DEF", fx["placeholder_options"])
        self.assertIn("flex slot", fx["placeholder_options_why"])

    def test_a_snapshot_with_no_flex_slot_gets_NO_flex_refusal(self):
        """`#366` with the arrow reversed: a sentence explaining an exclusion that did not
        happen is prose about a surface that is not there."""
        snap = {"league": {"league_id": "SNAP2", "name": "T",
                           "roster_positions": ["QB", "RB", "K", "BN"],
                           "total_rosters": 12, "settings": {"num_teams": 12}},
                "rosters": [], "users": [], "nfl_state": {"week": 1}}
        fx, _report = ls.from_snapshot(snap, {}, {}, owner_id=None, merger=None)
        self.assertIsNone(fx["placeholder_options_why"])


# ---------------------------------------------------------------------------------------------
# the page


class TheLeagueRoomPlacesIt(Redirected):

    def fx(self, n=5, **over):
        lf.set_placeholder_arrangement("L1", "K")
        league = {"league_id": "L1", "roster_positions": list(ROSTER),
                  "total_rosters": 16, "settings": {"num_teams": 16}}
        players = {str(i): {"full_name": f"P{i}", "fantasy_positions": ["K"]} for i in range(n)}
        base = {
            "league_id": "L1", "special_format": "", "special_format_why": lf.WHY_MANUAL,
            "placeholder_slots": lf.placeholder_slots("L1"),
            "placeholder_options": lf.eligible_placeholder_slots(ROSTER),
            "placeholder_options_why": lf.WHY_FLEX_CANNOT_STAND_IN,
            "placeholder_queue": ls.placeholder_queue(
                league, [{"player_id": str(i)} for i in range(n)], players,
                chart(players=[("Big", 95), ("Mid", 50)])),
        }
        base.update(over)
        return base

    def test_the_next_pick_and_its_price_are_on_the_page(self):
        html = LG.format_panel(self.fx())
        self.assertIn("Rookie Pick 1.06", html)
        self.assertIn('class="qval"', html)

    def test_where_it_sits_among_named_players_is_on_the_page(self):
        self.assertIn("named players in that same chart price above it",
                      LG.format_panel(self.fx()))

    def test_the_bank_and_date_are_on_the_page_NOT_behind_the_reveal(self):
        """A price that does not say when it was published cannot be judged stale, so this is
        part of the figure rather than a qualification of it (`#414`, `#448`)."""
        html = LG.format_panel(self.fx())
        head, _, tail = html.partition("<details")
        self.assertIn("2026-08-20", head)
        self.assertIn("fake_chart.csv", head)

    def test_THE_CAVEATS_ARE_BEHIND_THE_REVEAL(self):
        """THE DEFECT THIS SHAPE EXISTS TO PREVENT, found by rendering the first version: six
        consecutive grey caveat paragraphs, ~180 words, under a two-line fact. "I dont need all
        the variables, i dont need every everything"."""
        html = LG.format_panel(self.fx())
        head, sep, tail = html.partition("<details")
        self.assertTrue(sep, "there is no reveal")
        for caveat in ("not a draft-board rank", "Superflex", "inference", "rounds deep",
                       "carry no price in that chart", "flex slot holds several positions"):
            self.assertNotIn(caveat, head, caveat)
            self.assertIn(caveat, tail, caveat)

    def test_the_reveal_carries_a_DISCLOSURE_MARKER(self):
        """`display:flex` on a summary removes the browser's own marker, and the first
        rendering read as a heading rather than a control -- a reader would never have opened
        it. Found by looking at the page; no gate measures whether a control looks like one."""
        css = (R7 / "build_league.py").read_text()
        # ANCHORED TO THE DECLARATION THAT DRAWS IT. `.lgu .qmore summary::before` alone is
        # also the selector of the `prefers-reduced-motion` rule below it, so the bare name
        # matched even after the drawing rule was renamed away -- `#387`'s shape in a test of
        # my own, found by mutation.
        self.assertIn('.lgu .qmore summary::before{content:""', css)
        self.assertIn("border-left:5px solid currentColor", css)
        self.assertIn(".lgu .qmore[open] summary::before{transform:rotate(90deg)}", css)
        # and it must reach the page, not only the builder
        self.assertIn('.lgu .qmore summary::before{content:""',
                      (R7 / "league_placeholders.html").read_text())

    def test_it_is_a_reveal_and_NOT_A_TOOLTIP(self):
        """`#428` measured what a tooltip costs on a phone -- 27 absences lost their reason
        entirely -- and `#426` is the ruling that a reason lifted out of one must be typeset as
        prose rather than re-hidden in another."""
        html = LG.format_panel(self.fx())
        _, _, tail = html.partition("<details")
        self.assertIn("<p", tail)
        self.assertNotIn('title="This counts', tail)

    def test_ALL_the_unpriced_slots_are_named_in_the_reveal(self):
        html = LG.format_panel(self.fx())
        for label in ("1.13", "1.14", "1.15", "1.16", "3.16"):
            self.assertIn(label, html, label)

    def test_the_slot_sentence_is_NOT_rendered_twice(self):
        """`#126`/`#438`: the queue block leads with "K slots hold rookie picks" and carries the
        sentence in its reveal, so running the panel's copy too puts one fact on the page twice
        in two typefaces."""
        html = LG.format_panel(self.fx())
        self.assertEqual(html.count("is a missing PICK, not a missing K"), 1)

    def test_WITHOUT_a_queue_the_sentence_is_still_there(self):
        """An unsynced league, or one with no valuation bank, has no queue -- and then `#450`'s
        sentence is the only thing saying the slot is not a position."""
        html = LG.format_panel(self.fx(placeholder_queue=None))
        self.assertIn("is a missing PICK, not a missing K", html)
        self.assertNotIn('class="qblk"', html)

    def test_an_exhausted_queue_states_its_reason_IN_FULL(self):
        """No figure to qualify, so no reveal -- and the sentence is typeset rather than hidden
        behind one."""
        players = {str(i): {"full_name": f"P{i}", "fantasy_positions": ["K"]} for i in range(48)}
        lf.set_placeholder_arrangement("L1", "K")
        q = ls.placeholder_queue(
            {"league_id": "L1", "roster_positions": list(ROSTER), "total_rosters": 16,
             "settings": {"num_teams": 16}},
            [{"player_id": str(i)} for i in range(48)], players, chart())
        html = LG.format_panel(self.fx(placeholder_queue=q))
        self.assertIn("already been taken", html)
        self.assertNotIn("<details", html)

    def test_the_page_DERIVES_none_of_it(self):
        """`#338`. Every number in this block is the producer's: the slot, the count, the pick,
        the price, the rank among players, the bank, the date."""
        import inspect
        src = inspect.getsource(LG.queue_block)
        for spelled in ("named_above", "placeholders_taken", "ordinal_to_slot", "pick_value",
                        "round_of"):
            self.assertNotIn(spelled, src, spelled)


class TheCommittedPageShowsIt(unittest.TestCase):
    """`#445`: three rendering gates hand-listed eight of twenty pages, and the twelve they
    missed included every empty-state variant. A state with no committed page is a state no
    rendering gate ever measures."""

    PAGE = R7 / "league_placeholders.html"

    def test_the_page_is_committed(self):
        self.assertTrue(self.PAGE.exists(), f"{self.PAGE} was never built")

    def test_it_shows_the_queue_that_league_py_builds_it_from(self):
        html = self.PAGE.read_text()
        self.assertIn('class="qblk"', html)
        self.assertIn("Rookie Pick 1.0", html)
        self.assertIn("<details", html)

    def test_it_shows_THE_CONTROL_which_no_other_committed_page_does(self):
        """`league_fixture.json` carries `league_id: null`, so `format_panel` takes its "no
        league id" branch on both of the other pages -- which means `#442`'s format select and
        `#450`'s placeholder control have never been measured by a rendering gate."""
        html = self.PAGE.read_text()
        self.assertIn('name="placeholders"', html)
        self.assertIn('action="/format"', html)
        for other in ("league.html", "league_nogames.html"):
            self.assertNotIn('name="placeholders"', (R7 / other).read_text(), other)

    def test_its_numbers_come_from_the_PRODUCER(self):
        """A committed page whose numbers were typed into the builder is a page nobody can be
        wrong about: it would look right whatever `placeholder_queue` did."""
        import inspect
        src = inspect.getsource(LG.placeholder_fixture)
        self.assertIn("live_source.placeholder_queue(", src)
        self.assertIn("data_merger.DataMerger()", src)

    def test_building_it_does_not_write_to_the_real_store(self):
        """A page build must not touch the owner's per-league settings (`#432`)."""
        import inspect
        src = inspect.getsource(LG.placeholder_fixture)
        self.assertIn("LF.FORMATS_PATH = tmp", src)
        self.assertIn("LF.FORMATS_PATH = keep", src)


# ---------------------------------------------------------------------------------------------
# what was measured and refused


class ThePickIsNotPutOnTheBoardsNumberLine(unittest.TestCase):
    """Both pool-injection arms were built and measured; both are wrong, differently. The
    refusal is recorded so nobody rebuilds them, and guarded so nobody half-builds one."""

    def test_the_measurement_is_recorded_with_its_numbers(self):
        src = (ROOT / "rookie_picks.py").read_text()
        for figure in ("row 301 of 1862", "row 88 of 1925", "bpa 0.0", "bpa 81.0"):
            self.assertIn(figure, src, figure)

    def test_it_names_WHY_each_arm_fails(self):
        src = (ROOT / "rookie_picks.py").read_text()
        self.assertIn("one-row position IS its own replacement level", src)
        self.assertIn("one number line is NOT one", src)

    def test_nothing_injects_a_synthetic_row_into_the_pool(self):
        """The guard, not the prose. `build_available_pool` emits one row per Sleeper
        player_id; a `pick:1.01` among them would be a player this app invented, and every
        identity gate in `draft_room` is built on the premise that it does not."""
        for module in ("live_source.py", "rookie_picks.py", "league_format.py",
                       "pick_synthesis.py", "draft_room.py"):
            src = (ROOT / module).read_text()
            self.assertNotIn('"player_id": f"pick:', src, module)
            self.assertNotIn('"player_id": "pick:', src, module)

    def test_the_unwired_estimator_is_still_unwired(self):
        """`rookie_draft.estimate_future_pick_value` is unwired by a recorded ruling: over 400
        simulated seasons its mean absolute slot error is 1.89 of 12, and it placed the
        league's worst team within half a slot of the 1.01 in 0 of 400."""
        src = (ROOT / "rookie_picks.py").read_text()
        self.assertNotIn("import rookie_draft", src)
        self.assertNotIn("estimate_future_pick_value(", src.split('"""', 2)[-1])


if __name__ == "__main__":
    unittest.main()
