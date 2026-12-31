"""`#446`. Which leagues are hidden had TWO homes, and neither surface could see the other.

MEASURED BEFORE THE COLLAPSE, on two leagues called Alpha and Bravo:

    the owner archives Bravo in Streamlit
       app.py sees   visible=[Alpha]  archived=[Bravo]
       server sees   archived=[]                        <- never looks at that store

    the owner archives Alpha on the server
       server sees   archived=[A]
       app.py sees   visible=[Alpha]  archived=[Bravo]  <- reports the opposite, both ways

Two files, two shapes, one fact:

    league_prefs   data/league_prefs.json      prefs[user]["archived"], AND an order
    live_source    data/archived_leagues.json  a flat set, no user, no order

`app.py` was the only importer of `league_prefs`; `server.py` wrote the other through
`live_source.save_archived`. `#126` says a fact lives in exactly one place and that most
defects here are a second copy that drifted. This one had drifted completely, by construction,
from the day the second store was written.

`league_prefs` wins because it is a SUPERSET -- it carries the display ORDER the server has no
field for -- not because it is older. The order half is NOT served yet and is recorded as the
next item rather than half-built.
"""
import json
import pathlib
import shutil
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import league_prefs as lp  # noqa: E402
import live_source as ls  # noqa: E402

LEAGUES = [{"league_id": "A", "name": "Alpha"}, {"league_id": "B", "name": "Bravo"}]


class Redirected(unittest.TestCase):
    """Every store under a throwaway directory. `#432` is why this matters: a probe that wrote
    into the real tree once left four failures in two unrelated modules."""

    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self._prefs, self._arch, self._ident = lp.PREFS_PATH, ls.ARCHIVED, ls.IDENTITY
        lp.PREFS_PATH = self.tmp / "league_prefs.json"
        ls.ARCHIVED = self.tmp / "archived_leagues.json"
        ls.IDENTITY = self.tmp / "identity.json"
        self.addCleanup(lambda: shutil.rmtree(self.tmp, ignore_errors=True))
        self.addCleanup(setattr, lp, "PREFS_PATH", self._prefs)
        self.addCleanup(setattr, ls, "ARCHIVED", self._arch)
        self.addCleanup(setattr, ls, "IDENTITY", self._ident)

    def archived_in_app(self, user=None):
        user = lp.NO_IDENTITY if user is None else user
        return [lg["name"] for lg in lp.sorted_leagues(user, LEAGUES)[1]]


class TheTwoSurfacesNowAgree(Redirected):
    """THE FINDING ITSELF, pinned in both directions so it cannot quietly come back."""

    def test_archiving_on_the_server_is_visible_to_the_streamlit_app(self):
        ls.save_archived({"B"})
        self.assertEqual(self.archived_in_app(), ["Bravo"])

    def test_archiving_in_the_streamlit_app_is_visible_to_the_server(self):
        lp.toggle_archive(lp.NO_IDENTITY, "A")
        self.assertEqual(ls.load_archived(), {"A"})

    def test_unarchiving_on_either_side_reaches_the_other(self):
        lp.toggle_archive(lp.NO_IDENTITY, "A")
        self.assertEqual(ls.load_archived(), {"A"})
        ls.save_archived(set())
        self.assertEqual(self.archived_in_app(), [])

    def test_the_server_no_longer_writes_the_retired_flat_file(self):
        """Writing BOTH would have been the worst outcome: a third state to reconcile and a
        second thing to keep in step. The legacy file must stay exactly as it was found."""
        self.assertFalse(ls.ARCHIVED.exists())
        ls.save_archived({"A", "B"})
        self.assertFalse(ls.ARCHIVED.exists(),
                         "the server recreated the store this item collapsed")
        self.assertTrue(lp.PREFS_PATH.exists())

    def test_the_order_the_owner_set_is_still_only_in_one_store(self):
        """The half this item did NOT serve, asserted so the claim is checkable rather than
        remembered: `league_prefs` holds an order, and nothing in the hull reads it yet."""
        lp.move_league(lp.NO_IDENTITY, LEAGUES, "B", -1)
        self.assertEqual(lp.get_prefs(lp.NO_IDENTITY).get("order"), ["B", "A"])
        self.assertNotIn("order", json.dumps(sorted(ls.load_archived())))


class TheRetiredFileIsAbsorbedExactlyOnce(Redirected):
    """An owner who archived leagues on the server before this item has them in the flat file
    and NOWHERE else. Dropping them would be a silent data loss dressed as a tidy-up.

    THE ABSORB MOVED TWICE WHILE THIS ITEM WAS BUILT, and both moves are findings.
    It started inside `load_archived`, which made a READ write -- and the suite proved it:
    tests redirecting only `ARCHIVED` wrote the real, gitignored `data/league_prefs.json`
    (`#432`'s shape). Moving it to the first WRITE fixed that and left a window where the
    server honoured the legacy file and `app.py` did not, which is the very disagreement this
    item removes. It happens at STARTUP now: one write, before any request, closing the window
    rather than narrowing it.
    """

    def test_reading_the_archive_never_writes_anything(self):
        """The hazard this design exists to avoid, asserted directly: a read with a side
        effect is how an invisible, gitignored store gets written by a test that only looked."""
        ls.ARCHIVED.write_text(json.dumps({"league_ids": ["B"]}))
        self.assertFalse(lp.PREFS_PATH.exists())
        self.assertEqual(ls.load_archived(), {"B"}, "the legacy ids are not honoured")
        self.assertFalse(lp.PREFS_PATH.exists(),
                         "load_archived wrote a store while reading it")

    def test_startup_folds_the_legacy_ids_into_the_one_home(self):
        ls.ARCHIVED.write_text(json.dumps({"league_ids": ["B"]}))
        self.assertTrue(ls.absorb_retired_archive())
        self.assertEqual(self.archived_in_app(), ["Bravo"],
                         "the legacy ids did not reach the one home")
        self.assertEqual(ls.load_archived(), {"B"})

    def test_startup_is_idempotent_and_silent_with_nothing_to_do(self):
        self.assertFalse(ls.absorb_retired_archive(), "wrote with no retired file present")
        self.assertFalse(lp.PREFS_PATH.exists())
        ls.ARCHIVED.write_text(json.dumps({"league_ids": ["B"]}))
        self.assertTrue(ls.absorb_retired_archive())
        self.assertFalse(ls.absorb_retired_archive(), "absorbed the same file twice")

    def test_the_server_absorbs_at_startup(self):
        """Structural, and deliberately so: importing `server` a second time inside a test
        would not re-run module scope, so the behaviour above is tested on the function and
        the WIRING is tested here."""
        self.assertIn("ls.absorb_retired_archive()", (ROOT / "server.py").read_text())

    def test_an_unarchive_after_absorption_sticks(self):
        """THE FAILURE MODE A MERGE WITHOUT A MARKER HAS. Re-reading the legacy file on every
        load would bring back a league the owner had just un-hidden, on the next render."""
        ls.ARCHIVED.write_text(json.dumps({"league_ids": ["B"]}))
        ls.absorb_retired_archive()
        ls.save_archived(set())
        self.assertEqual(ls.load_archived(), set(),
                         "the legacy file re-hid a league the owner unarchived")
        self.assertEqual(ls.load_archived(), set(), "and again on the next render")

    def test_either_surface_saying_what_it_wants_supersedes_the_retired_file(self):
        """Once the owner has stated a preference -- in EITHER surface -- re-merging a store
        they cannot see would overrule them."""
        ls.ARCHIVED.write_text(json.dumps({"league_ids": ["B"]}))
        lp.toggle_archive(lp.NO_IDENTITY, "A")
        self.assertEqual(ls.load_archived(), {"A"},
                         "the retired file overruled a choice made in Streamlit")
        self.assertFalse(ls.absorb_retired_archive(), "startup overruled it on the next boot")

    def test_the_legacy_file_is_read_and_never_deleted(self):
        ls.ARCHIVED.write_text(json.dumps({"league_ids": ["A"]}))
        ls.absorb_retired_archive()
        self.assertTrue(ls.ARCHIVED.exists(),
                        "the owner's data was deleted to tidy up, which is not this "
                        "function's call to make")
        self.assertEqual(ls.legacy_archived(), {"A"})

    def test_an_unreadable_legacy_file_hides_nothing(self):
        """A degraded read must not hide a league the owner can still see -- the rule the
        original docstring stated and this collapse had to keep."""
        ls.ARCHIVED.write_text("{ not json")
        self.assertEqual(ls.legacy_archived(), set())
        self.assertEqual(ls.load_archived(), set())


class PreferencesSetBeforeSignInFollowTheOwner(Redirected):
    """The second state `NO_IDENTITY` exists for. The landing page renders, and leagues can be
    archived, before `/discover` has ever run."""

    def test_the_sentinel_is_a_key_no_real_user_can_collide_with(self):
        """A Sleeper user_id is a digit string, so the empty string is unreachable as one."""
        self.assertEqual(lp.NO_IDENTITY, "")
        self.assertFalse(str(lp.NO_IDENTITY).isdigit())

    def test_the_server_keys_on_the_identity_once_there_is_one(self):
        ls.IDENTITY.write_text(json.dumps({"user_id": "778899", "username": "owner"}))
        ls.save_archived({"A"})
        self.assertEqual(lp.archived_for("778899"), {"A"})
        self.assertEqual(lp.archived_for(lp.NO_IDENTITY), set())

    def test_adopt_moves_what_was_set_before_sign_in(self):
        lp.set_archived(lp.NO_IDENTITY, {"A", "B"})
        self.assertTrue(lp.adopt_prefs(lp.NO_IDENTITY, "778899"))
        self.assertEqual(lp.archived_for("778899"), {"A", "B"})
        self.assertEqual(lp.archived_for(lp.NO_IDENTITY), set())

    def test_adopting_twice_changes_nothing(self):
        lp.set_archived(lp.NO_IDENTITY, {"A"})
        lp.adopt_prefs(lp.NO_IDENTITY, "778899")
        self.assertFalse(lp.adopt_prefs(lp.NO_IDENTITY, "778899"))
        self.assertEqual(lp.archived_for("778899"), {"A"})

    def test_adopting_never_clobbers_an_order_the_identity_already_chose(self):
        """An identity with an order chose it; a sentinel key never did."""
        lp.move_league("778899", LEAGUES, "B", -1)
        lp.set_archived(lp.NO_IDENTITY, {"A"})
        lp.adopt_prefs(lp.NO_IDENTITY, "778899")
        self.assertEqual(lp.get_prefs("778899").get("order"), ["B", "A"])
        self.assertEqual(lp.archived_for("778899"), {"A"})

    def test_adopting_merges_rather_than_replaces_the_hidden_set(self):
        lp.set_archived("778899", {"A"})
        lp.set_archived(lp.NO_IDENTITY, {"B"})
        lp.adopt_prefs(lp.NO_IDENTITY, "778899")
        self.assertEqual(lp.archived_for("778899"), {"A", "B"})

    def test_adopting_onto_yourself_is_refused(self):
        lp.set_archived("778899", {"A"})
        self.assertFalse(lp.adopt_prefs("778899", "778899"))
        self.assertEqual(lp.archived_for("778899"), {"A"})

    def test_the_discover_route_hands_the_preferences_over(self):
        """THE ROUTE IS RUN, not grepped -- and the first version of this test WAS grepped.

        It asserted the string `league_prefs.adopt_prefs(league_prefs.NO_IDENTITY` appears in
        `server.py`, and mutation walked straight through it: `if False and
        league_prefs.adopt_prefs(...)` keeps the string and kills the behaviour. A text guard
        cannot see a disabled call site, which is `#443`'s finding in a third shape.

        `/discover` is the one place an identity is established, so it is the one place the
        handover can happen; the Sleeper lookup is stubbed so this costs no network.
        """
        from starlette.testclient import TestClient
        import server
        import sleeper_client

        lp.set_archived(lp.NO_IDENTITY, {"A"})

        class StubClient:
            def get_user(self, username):
                return {"user_id": "778899", "username": username}

            def get_user_leagues(self, user_id):
                return []

        real = sleeper_client.SleeperClient
        sleeper_client.SleeperClient = StubClient
        self.addCleanup(setattr, sleeper_client, "SleeperClient", real)
        TestClient(server.app).post("/discover",
                                    data={"username": "owner", "csrf": server.CSRF},
                                    follow_redirects=False)
        self.assertEqual(lp.archived_for("778899"), {"A"},
                         "signing in lost the leagues the owner had already hidden")
        self.assertEqual(lp.archived_for(lp.NO_IDENTITY), set())

    def test_the_streamlit_app_grew_no_second_handover(self):
        """`#126`, and `#390`: read through `ui_source`, never off `app.py` directly."""
        import ui_source
        self.assertNotIn("adopt_prefs", "\n".join(ui_source.units()))


class TheWriteStillReportsWhetherItLanded(Redirected):
    """`/archive` already says so when a write does not land -- "Redirecting to a page that
    still shows the old state would read as 'it did not work' at best and be silently wrong at
    worst". The collapse must not have quietly turned that into an always-true."""

    def test_a_successful_write_reports_true(self):
        self.assertTrue(ls.save_archived({"A"}))

    def test_the_prefs_module_passes_its_stores_verdict_back(self):
        """`#446`. `_save_all` discarded `store_io.write`'s bool, so no caller of this module
        could tell a landed write from a declined one. Asserted on the functions rather than
        through `save_archived`, so the propagation is pinned at the place it was missing."""
        self.assertIs(lp.set_archived(lp.NO_IDENTITY, {"A"}), True)
        self.assertIs(lp._save_all(lp._load_all()), True)

    def test_a_write_that_cannot_land_reports_false(self):
        """THE FIRST VERSION OF THIS TEST HAD THE WRONG PREMISE, and finding that out is why
        the path below is the odd one it is. It pointed `PREFS_PATH` at a missing directory
        and expected False; `store_io.write` CREATES missing parents, so the write landed and
        True was correct. A read-only directory does not work either -- this container runs as
        root, which bypasses the permission.

        A path whose parent is a regular FILE cannot be written by anyone, and there
        `store_io.write` RAISES rather than returning its documented bool. That is what
        `save_archived`'s `except (OSError, ValueError)` is for, and this is what exercises it.
        """
        blocker = self.tmp / "afile"
        blocker.write_text("a regular file, so it can never be a directory")
        lp.PREFS_PATH = blocker / "p.json"
        self.assertFalse(ls.save_archived({"A"}),
                         "a write that could not land reported success, so the route would "
                         "redirect to a page showing the old state")

    def test_the_writes_map_still_names_this_route(self):
        import server
        self.assertIn("/archive", server.WRITES)
        through, _changes = server.WRITES["/archive"]
        self.assertEqual(through, "live_source.save_archived")


class TheCensusWasAskedAboutThisAndSaidNo(unittest.TestCase):
    """`#446` considered adding `league_prefs` to `boundary_census.DATA_MODULES` and did not.

    Recorded as a test rather than only a comment because the next person to add a store will
    face the same question, and a decision with no check behind it is one someone re-makes the
    other way. `HULL` is `app.py`: this file measures how far ONE file reaches past the ENGINE,
    and `league_prefs` is per-user app state, like `decision_log` and `draft_history`.
    """

    def test_app_state_stores_are_not_counted_as_data_reaches(self):
        import boundary_census
        for name in ("league_prefs", "decision_log", "draft_history", "todo_log"):
            self.assertNotIn(name, boundary_census.DATA_MODULES)

    def test_the_hull_the_census_measures_is_still_the_streamlit_app(self):
        """The premise of the test above. If `HULL` ever becomes the server, every reasoning
        in that file's comments needs re-reading, including `#442`'s."""
        import boundary_census
        # ON THE NAME, NOT A CONSTRUCTED PATH. `test_ui_source`'s scanner forbids `"app.py"`
        # as an argument to a path builder, and it is right to: that is how a test comes to
        # read the UI surface off disk instead of through `ui_source` (`#390`). This compares
        # a label, which that rule deliberately allows -- and it flagged the first version of
        # this line, which built one.
        self.assertEqual(boundary_census.HULL.name, "app.py")




class ARedirectOfOneStoreReachesTheOther(unittest.TestCase):
    """`#446`, and it exists because this item CAUSED the thing it forbids.

    Collapsing the two stores meant `live_source.ARCHIVED` and `league_prefs.PREFS_PATH` are
    two halves of one path: archiving reads the first and writes the second. A test that
    redirected only `ARCHIVED` -- which every such test did, correctly, before this item --
    began writing the real `data/league_prefs.json`. That file is GITIGNORED, so `git status`
    showed nothing; `#432` is the entry about what an invisible write into the tree costs, and
    `#393` records the same cost for the other file.

    MEASURED, by running each test in isolation and watching the real path: three tests in
    `test_live_source` wrote it. All three now redirect both, and this is what stops the
    fourth. Derived from the modules' own source, so a new test gets the rule for free.
    """

    #: Reading `ARCHIVED` is fine on its own -- `legacy_archived` is a pure read of the retired
    #: file and several tests check exactly that. The pairing matters where a test REDIRECTS it,
    #: because that is a test about where writes land.
    REDIRECT = "ls.ARCHIVED ="
    PARTNER = "PREFS_PATH ="

    def test_every_module_that_redirects_one_redirects_the_other(self):
        offenders = []
        for path in sorted(ROOT.glob("test_*.py")):
            text = path.read_text()
            if self.REDIRECT in text and self.PARTNER not in text:
                offenders.append(path.name)
        self.assertEqual(offenders, [],
                         "a test points the archive store somewhere disposable and leaves the "
                         "one home pointing at the real, gitignored data/league_prefs.json")

    def test_the_rule_is_not_vacuous(self):
        """A guard that matched nothing would pass on anything. At least one module must
        actually redirect, or the check above is reading an empty set."""
        redirecting = [p.name for p in ROOT.glob("test_*.py")
                       if self.REDIRECT in p.read_text()]
        self.assertTrue(redirecting, "no module redirects the archive store any more")

    def test_the_two_paths_are_still_two_halves_of_one_write(self):
        """The premise. If archiving ever stops touching both, this rule is the next thing to
        delete rather than something to keep satisfying."""
        import inspect
        src = inspect.getsource(ls.save_archived) + inspect.getsource(ls.load_archived)
        self.assertIn("league_prefs", src)
        self.assertIn("legacy_archived", inspect.getsource(ls.load_archived))


if __name__ == "__main__":
    unittest.main()
