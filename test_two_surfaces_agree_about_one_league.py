"""`#456`. The triage row and the league's own page, asked the same question about one league.

THE DEFECT THIS EXISTS FOR, measured on the SERVED routes for two synthetic leagues:

    the `/` row          "Nothing open. 2 checks -- holes, depth clean; byes not measured"
    `/league/{id}`       figure:   "2 of 3 checks ran"
                         headline: "Nothing was checked."

The owner reads the row, clicks it, and the page contradicts the row AND its own figure two
lines above. `front_claims.checks_summary` was right throughout: `all_clean` means "everything
ran AND nothing fired", which it says in its own comment. The dashboard branched TWO ways on
that boolean and treated `not all_clean` as "nothing ran" -- a different claim, false whenever
some check ran. `#438`'s ruling on a headline instead of a badge.

**THE RIGHT IMPLEMENTATION ALREADY EXISTED.** `build_landing.summary_sentence` composes all
four states correctly and has an explicit `if not ran and absent_names` branch. One producer,
two consumers, and only one of them read the producer properly -- so this file asks them the
same question rather than asking either one whether it is happy.

WHY THE STATES ARE BUILT BY DELETING FIXTURE KEYS. `checks_run`'s own docstring sets the
grammar: a missing key or `None` never ran, `[]` is a measured empty result. Driving the states
through that grammar means these are the states production actually produces, not states
invented for a test (`#204`: build production's inputs in production's SHAPE).
"""
import copy
import importlib.util
import json
import pathlib
import re
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "ui_explore" / "round5"))

import front_claims as fc
import player_universe as pu  # noqa: E402

R7 = ROOT / "ui_explore" / "round7"


def _mod(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


DASH = _mod("r7_dash_456", R7 / "build_dashboard.py")
LAND = _mod("r7_land_456", R7 / "build_landing.py")

#: The fixture every committed dashboard is built from, so these states are reachable from a
#: real one rather than from a hand-built dict.
#: THE QUIET SEAT, and that choice is the point. The three sentences this file is about are
#: the ones a page shows when NO claim is open, and `build_dashboard.LOUD` raises three -- so
#: the loud fixture never reaches them however its ladder is cut. Both paths are asked of the
#: builder rather than spelled here, because a second spelling of a path is a second home.
FIXTURE = json.loads(pathlib.Path(DASH.QUIET).read_text())

#: `#459`: SILENCED, BECAUSE THIS MODULE IS ABOUT THE LADDER AND NOT ABOUT ONE CAPTURE.
#:
#: Every state below is reached by dropping check keys from a fixture that starts ALL CLEAN,
#: so the baseline has to be all clean or the states stop meaning what they are named. Seat 11
#: carries four real `Questionable` starters, so its starters check now raises the `watch`
#: rung and the baseline is not clean -- which is the feature working, not a fault in it.
#:
#: Made by the real producer over a roster whose starters carry no designation (seats 03 and
#: 12 prove that occurs), rather than by writing the shape in by hand (`#204`).
FIXTURE["lineup_cautions"] = pu.lineup_cautions(FIXTURE.get("starters") or [], {}, None, {})
LOUD_FIXTURE = json.loads(pathlib.Path(DASH.LOUD).read_text())

#: DERIVED from the producer's own ladder (`#126`), so a fourth check cannot leave this file
#: measuring three.
CHECK_KEYS = [key for _name, key, _rung in fc.CHECKS]


def fixture_missing(*keys):
    """A copy of the committed fixture with these check keys absent.

    `None` rather than deleted, because `checks_run` treats both identically and `None` is what
    a producer that could not measure something actually writes (`#187`).
    """
    fx = copy.deepcopy(FIXTURE)
    for k in keys:
        fx[k] = None
    return fx


def summary_of(fx):
    """THE PRODUCTION PATH. `compose` returns the whole band and has already run the ladder,
    so calling `checks_run` again here would be a second evaluation of the same question
    (`#126`) -- and the first draft of this file did exactly that."""
    return fc.checks_summary(fc.compose(fx)["checks"])


def text(html):
    out = re.sub(r"<script.*?</script>|<style.*?</style>", " ", html, flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", out)).strip()


def lead_text(html):
    """The LEAD section only -- the figure, headline, prose and sub-line together.

    Scoped deliberately: the page also carries a room title in an `<h1>`, and a check that read
    the whole document would pass on a headline that said anything at all as long as some other
    sentence elsewhere was true.
    """
    m = re.search(r'<section class="lead">(.*?)</section>', html, re.S)
    return text(m.group(1)) if m else ""


#: THE THIRD CHECK STATE, which the quiet seat can never produce. `checks_run` distinguishes
#: clean, fired and ABSENT; the quiet fixture raises no claim, so cutting its ladder only ever
#: reaches clean and absent. MUTATION FOUND THAT: dropping the clause that names what RAISED
#: something survived every check here, because nothing in these states ever raised anything.
#: The loud fixture is the one with claims, so it supplies the missing third.
STATES_WITH_A_FIRED_CHECK = {"something raised a claim": LOUD_FIXTURE}

#: EVERY STATE THE LADDER CAN BE IN, named by what is true of it rather than by a flag.
STATES = {
    "all ran, all clean": (),
    "two ran, one absent": (CHECK_KEYS[1],),
    "one ran, two absent": (CHECK_KEYS[1], CHECK_KEYS[2]),
    "nothing ran": tuple(CHECK_KEYS),
}


class EveryStateOfTheLadderIsReachable(unittest.TestCase):
    """Non-vacuity first: if these fixtures did not actually produce four different states,
    every agreement below would hold by measuring one state four times."""

    def test_the_four_states_really_are_four_different_summaries(self):
        seen = {}
        for label, drop in STATES.items():
            s = summary_of(fixture_missing(*drop))
            seen[label] = (s["ran"], len(s["absent"]), s["all_clean"])
        self.assertEqual(len(set(seen.values())), len(STATES),
                         f"the fixtures collapse to fewer states than they claim: {seen}")

    def test_the_ladder_keys_come_from_the_producer(self):
        """`#126`: a fourth check must widen this file rather than leave it measuring three."""
        self.assertEqual(CHECK_KEYS, [key for _n, key, _r in fc.CHECKS])
        self.assertGreaterEqual(len(CHECK_KEYS), 3)

    def test_all_clean_is_TRUE_only_when_everything_ran(self):
        """The producer's own contract, pinned here because the defect was a consumer
        misreading it rather than the producer computing it wrong."""
        self.assertTrue(summary_of(fixture_missing())["all_clean"])
        for label, drop in STATES.items():
            if drop:
                with self.subTest(state=label):
                    self.assertFalse(summary_of(fixture_missing(*drop))["all_clean"])


class ThePageNeverDENIESWorkItDid(unittest.TestCase):
    """THE DEFECT, stated as the invariant it broke."""

    def test_no_state_claims_nothing_was_checked_while_something_ran(self):
        for label, drop in STATES.items():
            fx = fixture_missing(*drop)
            s = summary_of(fx)
            lead = lead_text(DASH.build(fx))
            with self.subTest(state=label):
                if s["ran"]:
                    self.assertNotIn("Nothing was checked", lead,
                                     f"{label}: {s['ran']} check(s) ran and the lead denies it")
                    self.assertNotIn("could not run its checks", lead,
                                     f"{label}: {s['ran']} check(s) ran and the lead denies it")
                else:
                    self.assertIn("Nothing was checked", lead,
                                  f"{label}: nothing ran and the page does not say so")

    def test_the_standing_stamp_does_not_deny_it_either(self):
        """Three sentences carried the same false claim and only the headline was obvious.
        The stamp sits far enough down the page to be missed in a screenshot."""
        for label, drop in STATES.items():
            fx = fixture_missing(*drop)
            s = summary_of(fx)
            if not s["ran"]:
                continue
            with self.subTest(state=label):
                self.assertNotIn("Nothing was examined", text(DASH.build(fx)),
                                 f"{label}: {s['ran']} check(s) ran and the stamp denies it")

    def test_the_figure_and_the_headline_do_not_contradict_each_other(self):
        """What made this visible without any test: the page printed its own count two lines
        above a sentence denying it. The all-clean lead words its figure differently ("3
        checks, all clean"), so this asks the states that share the "N of M ran" figure."""
        for label, drop in STATES.items():
            if not drop:
                continue
            fx = fixture_missing(*drop)
            s = summary_of(fx)
            lead = lead_text(DASH.build(fx))
            with self.subTest(state=label):
                self.assertIn(f"{s['ran']} of {len(fc.CHECKS)} checks ran", lead,
                              f"{label}: the lead does not state how many ran")

    def test_a_league_with_an_OPEN_claim_still_leads_with_the_claim(self):
        """The fourth verdict, from the fixture that has one. Cutting the ladder must not turn
        an open claim into a sentence about checks -- `shown` outranks everything here."""
        lead = lead_text(DASH.build(LOUD_FIXTURE))
        self.assertIn("open.", lead, "the loud fixture no longer leads with its claims")
        for denial in ("Nothing was checked", "Nothing open"):
            self.assertNotIn(denial, lead, f"a page with an open claim says {denial!r}")

    def test_a_partial_result_is_not_rendered_as_an_all_clear(self):
        """The other direction, and the one that would be dangerous: a page that ran two of
        three checks must not borrow the reassuring sentence either."""
        fx = fixture_missing(CHECK_KEYS[1])
        lead = lead_text(DASH.build(fx))
        self.assertNotIn("Nothing open this week", lead)
        self.assertIn("not measured", lead, "the gap is not named in the lead")


class BothSurfacesAgreeAboutTheSameLeague(unittest.TestCase):
    """The row the owner reads first, and the page they open from it."""

    def test_they_agree_on_whether_anything_ran(self):
        for label, drop in STATES.items():
            fx = fixture_missing(*drop)
            s = summary_of(fx)
            row = text(LAND.summary_sentence(s))
            lead = lead_text(DASH.build(fx))
            with self.subTest(state=label):
                row_denies = row.startswith("no check ran")
                page_denies = "Nothing was checked" in lead
                self.assertEqual(row_denies, page_denies,
                                 f"{label}: the row says {row!r} and the page says "
                                 f"{'nothing was checked' if page_denies else 'something ran'}")

    def test_they_agree_on_the_COUNT_that_ran(self):
        """Stronger than agreeing on the boolean: both place the producer's own `ran`."""
        for label, drop in STATES.items():
            fx = fixture_missing(*drop)
            s = summary_of(fx)
            with self.subTest(state=label):
                if not s["ran"]:
                    continue
                self.assertIn(str(s["ran"]), text(LAND.summary_sentence(s)))
                self.assertIn(str(s["ran"]), lead_text(DASH.build(fx)))

    def test_the_row_NAMES_what_RAISED_something(self):
        """The third check state. `#187` again: a row that says "3 checks" without saying one
        of them raised a claim is a row the owner reads as quiet."""
        for label, fx in STATES_WITH_A_FIRED_CHECK.items():
            s = summary_of(fx)
            row = text(LAND.summary_sentence(s))
            with self.subTest(state=label):
                self.assertTrue(s["fired"], f"{label}: no check fired; this proves nothing")
                for name in s["fired"]:
                    self.assertIn(name, row, f"{label}: the row does not name {name!r}")
                self.assertIn("raised something", row,
                              f"{label}: the row names the check and not what it did")

    def test_the_row_NAMES_what_could_not_be_measured(self):
        """`#187`, on the row. FOUND BY MUTATION: dropping the absent clause from
        `summary_sentence` left four still-distinct sentences, so every other check here
        passed while the row stopped saying which check it could not run. "2 checks -- holes,
        depth clean" with no mention of byes is a row that reads as an all-clear."""
        for label, drop in STATES.items():
            s = summary_of(fixture_missing(*drop))
            row = text(LAND.summary_sentence(s))
            with self.subTest(state=label):
                if not s["absent"]:
                    continue
                if s["ran"]:
                    for name in s["absent"]:
                        self.assertIn(name, row, f"{label}: the row does not name {name!r}")
                    self.assertIn("not measured", row,
                                  f"{label}: the row names the check and not the gap")
                else:
                    # NOTHING RAN, so the row states the COUNT rather than three names. That
                    # is the honest distinction rather than a weakening: a triage row listing
                    # every check when none of them ran spends its one line on a list whose
                    # content is "all of them", and `#187` is satisfied by the count plus the
                    # page below, which does name them.
                    self.assertIn(str(len(s["absent"])), row,
                                  f"{label}: the row does not say how many went unmeasured")
                    self.assertIn("could not be measured", row,
                                  f"{label}: the row does not say they went unmeasured")

    def test_the_PAGE_names_them_too(self):
        """The same obligation on the other surface, so neither can drop it alone."""
        for label, drop in STATES.items():
            fx = fixture_missing(*drop)
            s = summary_of(fx)
            lead = lead_text(DASH.build(fx))
            with self.subTest(state=label):
                for name in s["absent"]:
                    self.assertIn(name, lead, f"{label}: the lead does not name {name!r}")

    def test_the_row_states_every_state_without_a_two_way_branch(self):
        """`build_landing.summary_sentence` is the implementation that was right all along.
        Four states, four distinct sentences, so it cannot be the one that drifts next."""
        said = {label: text(LAND.summary_sentence(summary_of(fixture_missing(*drop))))
                for label, drop in STATES.items()}
        self.assertEqual(len(set(said.values())), len(STATES),
                         f"two states read identically on the row: {said}")


class TheVerdictIsClassifiedOnceAndPlacedThreeTimes(unittest.TestCase):
    """`#126`/`#338`. The headline, the prose and the standing stamp were three separate
    two-way branches on one fact, which is how they were all wrong together."""

    SRC = (R7 / "build_dashboard.py").read_text()

    def test_the_page_distinguishes_all_four_states(self):
        leads = {label: lead_text(DASH.build(fixture_missing(*drop)))
                 for label, drop in STATES.items()}
        heads = {label: t.split(".")[0] for label, t in leads.items()}
        self.assertEqual(len(set(heads.values())), len(STATES),
                         f"two states share a headline: {heads}")

    def test_the_three_sentences_branch_on_ONE_classification(self):
        body = self.SRC[self.SRC.index("    verdict = ("):]
        body = body[:body.index("    cards, pops = [], []")]
        self.assertGreaterEqual(body.count('verdict == "partial"'), 2,
                                "the partial state is handled in fewer places than it appears")
        self.assertNotIn('summary["all_clean"]', body.split("verdict = (")[1].split(")", 1)[1],
                         "a sentence still branches on the boolean instead of the verdict")

    def test_the_classification_names_every_state_it_can_be_in(self):
        block = self.SRC[self.SRC.index("    verdict = ("):]
        block = block[:block.index("    headline = (")]
        for name in ("open", "all_clean", "partial", "none_ran"):
            self.assertIn(f'"{name}"', block, f"the verdict cannot be {name}")


if __name__ == "__main__":
    unittest.main()
