"""`#459`. `VOICE.md` asked for five checks and the band ran three.

`front_claims.CHECKS` has carried the reason in a comment since it was written: *"`starters`
and `record` are NOT checked here: readiness and standings never reach `compose`"*. `record`
is off the page by `#341`'s ruling. `starters` was simply unbuilt -- and the fact it needed
was never missing. `player_universe` has held the injury vocabulary, the NFL rule floors and
`score_projection` the whole time; `live_source` dropped `injury_status` on the floor when it
built a roster row, and no served page said the word.

THE OWNER'S RULING IS WHY THIS IS GRADED AND NOT A BOOLEAN. 2026-12-27:

> "doubtful and questionable tags should hold appropriate levels of caution as well in
> flagging. and if a projection says 0 even if they arent ruled fully out yet, worth an eye"

Both halves are load-bearing and this module defends both:

  APPROPRIATE LEVELS  measured on the twelve committed seats, 25 of the 27 real designations
                      in that capture are game-time calls and 10 of 12 rosters carry nothing
                      worse. One rung would have led the triage band with "4 starters need a
                      look" on ten rosters where nobody is ruled out. Two rungs: `lineup` for
                      a man who will not play, above `bye`; `watch` for a game-time call, at
                      the BOTTOM of the ladder.
  WORTH AN EYE        a measured zero under this league's own scoring is its own tier, because
                      no designation surfaces it. A player with NO projection line is NOT that
                      -- he was not measured -- and keeping those apart is `#187`.
"""
import json
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent

import claim_standing as CS  # noqa: E402
import front_claims as fc  # noqa: E402
import player_universe as pu  # noqa: E402

R7 = ROOT / "ui_explore" / "round7"


#: A sentinel, because `scoring or DEFAULT` turns an EXPLICIT empty rulebook back into the
#: default -- and "this league's scoring did not reach the page" is one of the two absences
#: this module has to tell apart. The helper that erases the case under test is its own small
#: instance of the `#187` family.
_DEFAULT_SCORING = object()


def cautions(starters, db, projections=None, scoring=_DEFAULT_SCORING):
    rules = {"rec": 1.0} if scoring is _DEFAULT_SCORING else scoring
    return pu.lineup_cautions(starters, db, projections, rules)


DB = {
    "ir": {"full_name": "On IR", "position": "RB", "injury_status": "IR"},
    "out": {"full_name": "Ruled Out", "position": "WR", "injury_status": "Out"},
    "pup": {"full_name": "On PUP", "position": "TE", "injury_status": "PUP"},
    "dou": {"full_name": "Doubtful Man", "position": "WR", "injury_status": "Doubtful"},
    "que": {"full_name": "Questionable Man", "position": "WR", "injury_status": "Questionable"},
    "sus": {"full_name": "Suspended", "position": "DL", "injury_status": "Sus"},
    "fine": {"full_name": "Perfectly Fine", "position": "QB"},
}


class TheGradesAreReadOffTheVocabularyNotInvented(unittest.TestCase):
    """`#56`. A severity ladder chosen to look tidy is a magnitude nobody argued for. Every
    tier below is decided by a table `player_universe` already had for other reasons."""

    def test_a_rule_floor_means_ruled_out(self):
        for status in pu.GAMES_MISSED_FLOOR:
            with self.subTest(status=status):
                self.assertEqual(pu.CAUTION_RULED_OUT, pu.caution_for_status(status))

    def test_a_game_time_call_is_its_own_tier(self):
        for status in pu.GAME_TIME_CALL_DESIGNATIONS:
            with self.subTest(status=status):
                self.assertEqual(pu.CAUTION_GAME_TIME, pu.caution_for_status(status))

    def test_both_of_the_owners_named_designations_are_in_it(self):
        """The ruling names Doubtful and Questionable by name, so neither may quietly leave."""
        self.assertIn("Doubtful", pu.GAME_TIME_CALL_DESIGNATIONS)
        self.assertIn("Questionable", pu.GAME_TIME_CALL_DESIGNATIONS)

    def test_anything_else_is_UNRECOGNISED_never_playable(self):
        """`#187`'s rule applied to a vocabulary: a designation nobody has ruled on must not
        come out of this as 'fine'. `GAME_TIME_CALL_DESIGNATIONS` is LISTED rather than derived
        as 'not in the floor table' for exactly this reason, and this is the consequence."""
        for status in ("Sus", "NA", "DNR", "Whatever-The-Feed-Invents-Next"):
            with self.subTest(status=status):
                self.assertEqual(pu.CAUTION_UNRECOGNISED, pu.caution_for_status(status))

    def test_no_designation_is_not_a_tier(self):
        """A man nobody flagged is not a caution. `None` here, never a 'fine' grade: "nothing
        is known about him" and "he is fine" are different states and only one is measured."""
        for status in (None, ""):
            with self.subTest(status=status):
                self.assertIsNone(pu.caution_for_status(status))

    def test_every_tier_in_the_ladder_carries_its_reason(self):
        for tier, why in pu.CAUTION_LADDER:
            with self.subTest(tier=tier):
                self.assertTrue(why.strip())
                self.assertGreater(len(why), 30, f"{tier}'s reason explains nothing")

    def test_the_ladder_covers_every_tier_exactly_once(self):
        tiers = [t for t, _why in pu.CAUTION_LADDER]
        self.assertEqual(len(tiers), len(set(tiers)))
        self.assertEqual(set(tiers), {pu.CAUTION_RULED_OUT, pu.CAUTION_UNRECOGNISED,
                                      pu.CAUTION_GAME_TIME, pu.CAUTION_PROJECTED_ZERO})


class ThisIsNotThePricingPredicateAndMustNotBecomeIt(unittest.TestCase):
    """`#191` EXCLUDES Questionable from `is_material_injury_status` ON PURPOSE -- a game-time
    call guarantees no games missed, so it must not move a valuation. The owner's ruling asks
    for the opposite answer to a DIFFERENT question: should they LOOK before lineups lock.

    Merging the two would break one of them, and which one depends on the direction, so this
    class pins both ends. Measured on the real capture at `#459`: 25 of 27 designations across
    the twelve seats are Questionable, so a check built on the pricing predicate would have
    seen two of them."""

    def test_the_pricing_predicate_still_ignores_a_game_time_call(self):
        self.assertFalse(pu.is_material_injury_status("Questionable"))

    def test_but_the_band_still_raises_one(self):
        self.assertEqual(pu.CAUTION_GAME_TIME, pu.caution_for_status("Questionable"))

    def test_and_a_real_roster_shows_the_difference(self):
        got = cautions(["que", "fine"], DB)
        self.assertEqual(1, len(got["flags"]))
        self.assertEqual("Questionable Man", got["flags"][0]["name"])


class AProjectionOfZeroIsNotAMissingProjection(unittest.TestCase):
    """`#187`, on the half of the owner's ruling nothing else could serve."""

    def test_a_measured_zero_earns_its_own_tier(self):
        got = cautions(["fine"], DB, {"fine": {}})
        self.assertEqual(1, len(got["flags"]))
        self.assertEqual(pu.CAUTION_PROJECTED_ZERO, got["flags"][0]["tier"])
        self.assertEqual(0, got["flags"][0]["projected_points"])

    def test_a_player_with_NO_LINE_is_not_flagged_at_all(self):
        """The distinction the whole feature turns on: he was not measured at zero, he was not
        measured. A page that flagged him would be inventing a measurement."""
        got = cautions(["fine"], DB, {"someone_else": {"rec": 1}})
        self.assertEqual([], got["flags"])

    def test_a_scoring_player_is_not_flagged(self):
        self.assertEqual([], cautions(["fine"], DB, {"fine": {"rec": 9}})["flags"])

    def test_with_no_projections_at_all_the_designations_still_run(self):
        got = cautions(["ir", "fine"], DB, None)
        self.assertEqual([pu.CAUTION_RULED_OUT], [f["tier"] for f in got["flags"]])
        self.assertIsNone(got["projection_basis"])
        self.assertIn("no weekly projections", got["no_projection_reason"])

    def test_and_the_missing_half_is_NAMED_rather_than_silently_skipped(self):
        """A count read as the whole answer would be overclaiming: the sweep that ran could
        not have found a `projected_zero` and the page has to be able to say so."""
        no_lines = cautions(["ir"], DB, None)
        no_rules = cautions(["ir"], DB, {"ir": {"rec": 1}}, scoring={})
        self.assertTrue(no_lines["no_projection_reason"])
        self.assertTrue(no_rules["no_projection_reason"])
        self.assertNotEqual(no_lines["no_projection_reason"], no_rules["no_projection_reason"],
                            "two different absences share one sentence")

    def test_a_scored_sweep_says_so(self):
        got = cautions(["ir"], DB, {"ir": {"rec": 1}})
        self.assertIsNone(got["no_projection_reason"])
        self.assertTrue(got["projection_basis"])


class OneProblemIsOneFlag(unittest.TestCase):
    def test_a_ruled_out_starter_projecting_zero_is_not_reported_twice(self):
        """His zero is the CONSEQUENCE of the IR, not a second finding. `#447` named this
        shape: a band that spends itself enumerating one problem."""
        got = cautions(["ir"], DB, {"ir": {}})
        self.assertEqual(1, len(got["flags"]))
        self.assertEqual(pu.CAUTION_RULED_OUT, got["flags"][0]["tier"])

    def test_the_worst_tier_sorts_first(self):
        got = cautions(["que", "ir", "sus"], DB)
        self.assertEqual([pu.CAUTION_RULED_OUT, pu.CAUTION_UNRECOGNISED, pu.CAUTION_GAME_TIME],
                         [f["tier"] for f in got["flags"]])

    def test_doubtful_sorts_above_questionable_INSIDE_the_game_time_tier(self):
        """On the ordering `ASSUMED_GAMES_MISSED` already states -- half a game against none.
        A reuse of a decision `#191` made, not a second one (`#56`).

        THE NAMES FIGHT THE ALPHABET ON PURPOSE. This read `["Doubtful Man", "Questionable
        Man"]` and passed with the games-missed term deleted, because the tie-break is the
        NAME and D sorts before Q anyway -- a test that could not fail, which `#352` is about.
        Here the Doubtful man sorts LAST alphabetically, so only the real rule puts him first.
        """
        db = {"z": {"full_name": "Zeb Doubtful", "position": "WR", "injury_status": "Doubtful"},
              "a": {"full_name": "Abe Questionable", "position": "WR",
                    "injury_status": "Questionable"}}
        got = pu.lineup_cautions(["a", "z"], db, None, {})
        self.assertEqual(["Zeb Doubtful", "Abe Questionable"], [f["name"] for f in got["flags"]])
        self.assertEqual(0.5, got["flags"][0]["assumed_games_missed"])
        self.assertIsNone(got["flags"][1]["assumed_games_missed"])

    def test_the_cost_travels_with_the_flag_where_a_rule_supplies_one(self):
        got = {f["name"]: f for f in cautions(["ir", "out", "que"], DB)["flags"]}
        self.assertEqual(4, got["On IR"]["games_missed_floor"])
        self.assertEqual(1, got["Ruled Out"]["games_missed_floor"])
        self.assertIsNone(got["Questionable Man"]["games_missed_floor"],
                          "a game-time call has no rule floor; None is not zero")

    def test_the_designation_is_carried_verbatim(self):
        self.assertEqual("Sus", cautions(["sus"], DB)["flags"][0]["status"])


class ItAsksAboutTheLineupTheOwnerActuallySubmitted(unittest.TestCase):
    def test_no_lineup_is_an_absence_not_an_empty_answer(self):
        self.assertIsNone(pu.lineup_cautions(None, DB, None, {}))

    def test_an_empty_lineup_is_a_MEASURED_empty_answer(self):
        got = pu.lineup_cautions([], DB, None, {})
        self.assertEqual([], got["flags"])
        self.assertEqual(0, got["starters_checked"])

    def test_the_bench_is_not_swept(self):
        """It takes the starters array and nothing else, so a hurt bench player -- who is not
        a lineup problem -- cannot reach the band."""
        self.assertEqual([], cautions(["fine"], DB)["flags"])
        self.assertEqual(1, len(cautions(["ir"], DB)["flags"]))

    def test_it_counts_what_it_examined(self):
        self.assertEqual(3, cautions(["ir", "que", "fine"], DB)["starters_checked"])


class TheTwoRungsEncodeAppropriateLevels(unittest.TestCase):
    """The owner asked for levels, not a switch. This is where that lands on the ladder."""

    def band(self, starters, projections=None):
        return fc.compose({"lineup_cautions": cautions(starters, DB, projections)})

    def test_a_man_who_will_not_play_outranks_a_bye(self):
        order = [r for r, _why in fc.LADDER]
        self.assertLess(order.index("lineup"), order.index("bye"))
        self.assertGreater(order.index("lineup"), order.index("hole"))

    def test_a_game_time_call_is_the_LOWEST_rung_there_is(self):
        self.assertEqual("watch", [r for r, _why in fc.LADDER][-1])

    def test_ruled_out_raises_the_problem_rung(self):
        kinds = [c["kind"] for c in self.band(["ir"])["shown"]]
        self.assertIn("lineup", kinds)
        self.assertNotIn("watch", kinds)

    def test_an_unrecognised_designation_raises_it_too(self):
        self.assertIn("lineup", [c["kind"] for c in self.band(["sus"])["shown"]])

    def test_a_measured_zero_raises_it_too(self):
        band = self.band(["fine"], {"fine": {}})
        self.assertIn("lineup", [c["kind"] for c in band["shown"]])

    def test_a_game_time_call_raises_only_the_watch_rung(self):
        kinds = [c["kind"] for c in self.band(["que", "dou"])["shown"]]
        self.assertIn("watch", kinds)
        self.assertNotIn("lineup", kinds)

    def test_a_roster_with_both_raises_both_separately(self):
        kinds = [c["kind"] for c in self.band(["ir", "que"])["shown"]]
        self.assertEqual(["lineup", "watch"], kinds)

    def test_and_the_problem_card_does_not_carry_the_watch_items(self):
        """Two rungs, two sets. A `lineup` card listing the Questionables would put a
        game-time call under the heading of a man who will not play."""
        shown = {c["kind"]: c for c in self.band(["ir", "que"])["shown"]}
        self.assertEqual(["On IR"], [f["name"] for f in shown["lineup"]["flags"]])
        self.assertEqual(["Questionable Man"], [f["name"] for f in shown["watch"]["flags"]])

    def test_one_check_covers_both_rungs(self):
        """The starters were examined ONCE. Reporting that as two checks would inflate the
        number `checks_summary` prints."""
        names = [n for n, _k, _r in fc.CHECKS]
        self.assertEqual(1, names.count("starters"))
        rung = next(r for n, _k, r in fc.CHECKS if n == "starters")
        self.assertEqual(("lineup", "watch"), rung)

    def test_and_the_check_fires_from_either_rung(self):
        for starters in (["ir"], ["que"]):
            with self.subTest(starters=starters):
                fx = {"lineup_cautions": cautions(starters, DB)}
                band = fc.compose(fx)
                state = {c["name"]: c["state"]
                         for c in fc.checks_run(fx, band["shown"] + band["hidden"])}
                self.assertEqual(fc.CHECK_FIRED, state["starters"])

    def test_a_clean_sweep_reports_CLEAN_not_absent(self):
        fx = {"lineup_cautions": cautions(["fine"], DB, {"fine": {"rec": 9}})}
        state = {c["name"]: c["state"] for c in fc.checks_run(fx, [])}
        self.assertEqual(fc.CHECK_CLEAN, state["starters"])

    def test_and_a_missing_key_reports_ABSENT(self):
        state = {c["name"]: c["state"] for c in fc.checks_run({}, [])}
        self.assertEqual(fc.CHECK_ABSENT, state["starters"])


class AnAcceptedClaimKeepsItsCardEvenOnAFullBand(unittest.TestCase):
    """`#459` found this in `#447`, where it had been latent and unreachable.

    An accepted claim sorts LAST, and `shown` was `claims[:CAP]` -- a flat slice. So on a band
    already at its three, the claim the owner had just accepted was the one the cap threw
    away, and the card vanished. `#447`'s own words: "a surface that deleted the row would be
    agreeing that the problem went away, which is the opposite of what accepting it means."

    It needed a fourth rung to exist before a real fixture could reach four claims."""

    def full_band(self):
        return {"lineup_cautions": cautions(["ir"], DB),
                "structural_holes": ["K"],
                "thin_positions": [{"position": "TE", "label": "Weak", "count": 1,
                                    "valued_count": 1},
                                   {"position": "RB", "label": "Weak", "count": 2,
                                    "valued_count": 2}]}

    def test_the_fixture_really_does_exceed_the_cap(self):
        """Otherwise this class is vacuous (`#352`)."""
        band = fc.compose(self.full_band())
        self.assertGreater(len(band["shown"]) + len(band["hidden"]), fc.CAP)

    def test_accepting_the_top_claim_does_not_delete_its_card(self):
        fx = self.full_band()
        top = fc.compose(fx)["shown"][0]
        sig = top["signature"]
        accepted = {sig: {"standing": CS.ACCEPTED, "kind": top["kind"], "signature": sig,
                          "note": "", "accepted_on": "2026-12-27"}}
        shown = fc.compose(fx, accepted=accepted)["shown"]
        self.assertIn(sig, [c.get("signature") for c in shown],
                      "the accepted claim fell off the band; accepting it deleted its card")

    def test_it_still_sorts_below_everything_still_asking(self):
        fx = self.full_band()
        top = fc.compose(fx)["shown"][0]
        sig = top["signature"]
        accepted = {sig: {"standing": CS.ACCEPTED, "kind": top["kind"], "signature": sig,
                          "note": "", "accepted_on": "2026-12-27"}}
        shown = fc.compose(fx, accepted=accepted)["shown"]
        self.assertTrue(shown[-1].get("accepted"), "an accepted claim must not outrank a live one")

    def test_the_cap_still_caps_what_is_ASKING(self):
        self.assertLessEqual(
            len([c for c in fc.compose(self.full_band())["shown"] if not c.get("accepted")]),
            fc.CAP)


class TheStandingStoreKnowsTheNewKinds(unittest.TestCase):
    """`#447`'s override has to reach these claims, or the owner can see them and not clear
    them -- which is the half of the 2026-12-24 ruling `#447` was built for."""

    def claim(self, kind, flags):
        return {"kind": kind, "flags": flags}

    def test_each_kind_gets_its_own_identity(self):
        for kind in ("lineup", "watch"):
            with self.subTest(kind=kind):
                sig = CS.signature(self.claim(kind, [{"player_id": "1", "tier": "ruled_out"}]))
                self.assertTrue(sig.startswith(f"{kind}:"))
                self.assertNotIn("unrecognised", sig)

    def test_the_two_kinds_never_collide(self):
        flags = [{"player_id": "1", "tier": "ruled_out"}]
        self.assertNotEqual(CS.signature(self.claim("lineup", flags)),
                            CS.signature(self.claim("watch", flags)))

    def test_the_feeds_ordering_does_not_make_one_roster_two_problems(self):
        a = [{"player_id": "2", "tier": "game_time"}, {"player_id": "1", "tier": "ruled_out"}]
        b = list(reversed(a))
        self.assertEqual(CS.signature(self.claim("lineup", a)),
                         CS.signature(self.claim("lineup", b)))

    def test_a_starter_getting_worse_asks_again(self):
        was = [{"player_id": "1", "tier": "game_time"}]
        now = [{"player_id": "1", "tier": "ruled_out"}]
        self.assertNotEqual(CS.signature(self.claim("lineup", was)),
                            CS.signature(self.claim("lineup", now)))

    def test_a_different_starter_is_a_different_question(self):
        one = [{"player_id": "1", "tier": "ruled_out"}]
        two = [{"player_id": "2", "tier": "ruled_out"}]
        self.assertNotEqual(CS.signature(self.claim("lineup", one)),
                            CS.signature(self.claim("lineup", two)))


class TheFixtureKeyHasExactlyOneHome(unittest.TestCase):
    """`#126`. Three surfaces each carried a hand-written `{kind: fixture_key}` map, so a new
    rung had to be taught to all three -- and the one it did not reach rendered its basis note
    as an em dash reading "nothing recorded how this was measured". Found by rendering."""

    def test_every_rung_resolves_to_a_fixture_key(self):
        for _name, key, rung in fc.CHECKS:
            for r in (rung if isinstance(rung, tuple) else (rung,)):
                with self.subTest(rung=r):
                    self.assertEqual(key, fc.KEY_FOR_RUNG[r])

    def test_every_check_resolves_to_one_too(self):
        for name, key, _rung in fc.CHECKS:
            with self.subTest(check=name):
                self.assertEqual(key, fc.KEY_FOR_CHECK[name])

    def test_neither_map_is_empty(self):
        self.assertTrue(fc.KEY_FOR_RUNG)
        self.assertTrue(fc.KEY_FOR_CHECK)

    def test_no_surface_spells_the_map_out_again(self):
        """The maps were identical literals in three files. A fourth copy would drift the same
        way, so this forbids the shape rather than the three instances of it."""
        for path in [ROOT / "ui_explore" / "round5" / "build_dashboard.py",
                     R7 / "build_dashboard.py"]:
            with self.subTest(file=path.name):
                src = path.read_text()
                self.assertNotIn('"bye": "bye_profile"', src)
                self.assertNotIn('"byes": "bye_profile"', src)


class TheServedFixtureActuallyCarriesIt(unittest.TestCase):
    """`#366`'s family, and the hole mutation found: every test above exercised the producer
    and the band, and none of them asked whether `live_source` puts the value in `fx`. Deleting
    the call that writes it failed nothing -- a producer with no consumer, which is the exact
    shape this repo keeps finding."""

    def snapshot(self):
        return {"league": {"league_id": "L1", "name": "L", "roster_positions": ["QB", "BN"],
                           "scoring_settings": {"rec": 1.0}},
                "rosters": [{"roster_id": 1, "owner_id": "me", "players": ["ir", "fine"],
                             "starters": ["ir"], "settings": {}}],
                "users": [{"user_id": "me", "display_name": "Me"}],
                "nfl_state": {"week": 7}}

    def test_from_snapshot_writes_the_key(self):
        import live_source as ls
        fx, _report = ls.from_snapshot(self.snapshot(), DB, {}, owner_id="me")
        self.assertIn("lineup_cautions", fx)
        self.assertIsNotNone(fx["lineup_cautions"])

    def test_and_it_is_the_producers_own_answer(self):
        import live_source as ls
        fx, _report = ls.from_snapshot(self.snapshot(), DB, {}, owner_id="me")
        self.assertEqual(["On IR"], [f["name"] for f in fx["lineup_cautions"]["flags"]])

    def test_and_it_is_stamped_so_the_page_can_say_where_it_came_from(self):
        import live_source as ls
        fx, _report = ls.from_snapshot(self.snapshot(), DB, {}, owner_id="me")
        self.assertTrue((fx.get("_provenance") or {}).get("basis", {}).get("lineup_cautions"))

    def test_an_unresolvable_owner_leaves_it_absent_with_a_reason(self):
        """`#187`/`#434`: no owner means no roster, so there is no submitted lineup either --
        and that absence must carry the same cause the other five carry, not a blank."""
        import live_source as ls
        fx, report = ls.from_snapshot(self.snapshot(), DB, {}, owner_id="nobody")
        self.assertIsNone(fx["lineup_cautions"])
        field = next(f for f in report.failures if f.name == "lineup_cautions")
        self.assertTrue(field.why)


class EveryTierHasACommittedPage(unittest.TestCase):
    """`#445`: three rendering gates read this directory, and a visual state with no page in
    it is a state nothing measures. The capture supplies two of the four tiers for free;
    `dashboard_lineup.html` carries all four."""

    def page(self):
        return (R7 / "dashboard_lineup.html").read_text()

    def test_the_page_exists(self):
        self.assertTrue((R7 / "dashboard_lineup.html").exists())

    def test_it_shows_both_rungs(self):
        page = self.page()
        self.assertIn('class="claim lineup', page)
        self.assertIn('class="claim watch', page)

    def test_its_fixture_really_carries_all_four_tiers(self):
        got = cautions(["ir", "sus", "dou", "fine"], DB,
                       {"ir": {"rec": 1}, "sus": {"rec": 1}, "dou": {"rec": 1}, "fine": {}})
        self.assertEqual({pu.CAUTION_RULED_OUT, pu.CAUTION_UNRECOGNISED,
                          pu.CAUTION_GAME_TIME, pu.CAUTION_PROJECTED_ZERO},
                         {f["tier"] for f in got["flags"]})

    def test_the_loud_dashboard_shows_the_check_too(self):
        """The busiest committed page must not be the one reporting the check as never run."""
        fx = json.loads((ROOT / "ui_explore" / "front_fixture.json").read_text())
        self.assertIsNotNone(fx.get("lineup_cautions"))
        self.assertTrue((fx.get("lineup_cautions") or {}).get("flags"))

    def test_every_seat_fixture_carries_the_field(self):
        for seat in sorted((ROOT / "ui_explore" / "seats").glob("seat*.json")):
            with self.subTest(seat=seat.name):
                fx = json.loads(seat.read_text())
                self.assertIn("lineup_cautions", fx)
                self.assertIsNotNone(fx["lineup_cautions"])

    def test_and_states_where_it_came_from(self):
        """`#187`: a value with no provenance makes the card claim 'measured' and show
        nothing, which is what the first render of this feature did."""
        for seat in sorted((ROOT / "ui_explore" / "seats").glob("seat*.json")):
            with self.subTest(seat=seat.name):
                basis = (json.loads(seat.read_text()).get("_provenance") or {}).get("basis") or {}
                self.assertTrue(basis.get("lineup_cautions"))


if __name__ == "__main__":
    unittest.main()
