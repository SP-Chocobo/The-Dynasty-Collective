"""`#432`: a value derived at import time does not follow a redirect of what it derives from.

THE DEFECT, MEASURED. Every test and probe in this repo sandboxes itself the same way -- it
reassigns a module constant to a temp tree -- and `data_merger` had two names that looked
derived and were not:

    PROJECTIONS_DIR = Path("data/projections")
    GLOBAL_PROJECTIONS_DIR = PROJECTIONS_DIR / "_global"   # evaluated ONCE, at import

So one redirect of `PROJECTIONS_DIR` sandboxed `league_projections_dir()` and did not sandbox
its sibling:

    POOL_LEAGUE  -> /tmp/.../projections/L1       sandboxed=True
    POOL_SHARED  -> data/projections/_global      sandboxed=False

`data/` is gitignored, so `git status` never showed the file that landed in the real repo. The
only thing that caught it was `test_baseline_manifest`, reporting THREE failures in a module
with nothing to do with the cause, plus a fourth in `test_render_trace` -- four failures, one
cause, and nothing pointing at it.

ONE LAYER DOWN IT WAS WORSE. A default argument is bound at import too, so redirecting all four
module constants and THEN constructing a merger sandboxed NOTHING:

    m.global_dir     = data/projections/_global        sandboxed=False
    m.baseline_dir   = data/baseline                   sandboxed=False
    m.external_dir   = data/baseline/external          sandboxed=False

`league_dir` was the one that behaved, because it was already a None sentinel.

THE SCANNER BELOW FOUND ELEVEN MORE of the same shape, in four other modules, including
`data_merger.load_all(projections_dir=PROJECTIONS_DIR)` -- the production load path, defaulting
to the very root everyone redirects.

The rule is DERIVED, not hand-listed: the names it protects are whatever the test suite
actually reassigns. Nothing to keep in step, and a name that becomes redirect-able later is
covered the day a test redirects it.
"""

import ast
import tempfile
import unittest
from pathlib import Path

_HERE = Path(__file__).parent


def _upper_snake(name: str) -> bool:
    return name.isupper() and any(c.isalpha() for c in name)


def _sources(include_tests: bool):
    """Every tracked `.py` in the tree, parsed. Tests are the SOURCE of the protected names;
    everything else is what the rule is applied to."""
    for path in sorted(_HERE.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        is_test = path.name.startswith("test_")
        if is_test != include_tests:
            continue
        try:
            yield path, ast.parse(path.read_text(encoding="utf-8"), path.name)
        except (SyntaxError, UnicodeDecodeError):
            continue


def _redirected_names() -> set:
    """Module attributes that the suite reassigns: `data_merger.PROJECTIONS_DIR = ...`."""
    names = set()
    for _path, tree in _sources(include_tests=True):
        for node in ast.walk(tree):
            if not isinstance(node, ast.Assign):
                continue
            for target in node.targets:
                for part in (target.elts if isinstance(target, ast.Tuple) else [target]):
                    if isinstance(part, ast.Attribute) and _upper_snake(part.attr):
                        names.add(part.attr)
    return names


def _mentions(node, names: set) -> set:
    return {n.id for n in ast.walk(node) if isinstance(n, ast.Name)} & names


ADVICE = (
    "\n\nDerive it AT CALL TIME instead -- a function, or a None sentinel resolved in the body "
    "-- so one redirect reaches it. See `#432`: this shape wrote a file into the real repo "
    "from a sandboxed test, and `data/` is gitignored so nothing saw it for three commits."
)


class NoVALUEIsFrozenAtImportFromSomethingATestRedirects(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.names = _redirected_names()

    def test_the_protected_set_is_not_empty(self):
        """Non-vacuity. If the derivation ever returns nothing -- a rename, a refactor of how
        tests sandbox themselves -- every assertion below passes while checking nothing."""
        self.assertGreaterEqual(
            len(self.names), 10,
            f"only {len(self.names)} redirected name(s) were found; this guard is checking "
            "almost nothing. Re-point the derivation rather than lowering this.")
        self.assertIn("PROJECTIONS_DIR", self.names,
                      "the name this item was found on is no longer detected as redirected")

    def test_no_module_level_value_is_derived_from_one(self):
        """`GLOBAL_PROJECTIONS_DIR = PROJECTIONS_DIR / "_global"` -- the original."""
        frozen = []
        for path, tree in _sources(include_tests=False):
            for node in tree.body:
                value = node.value if isinstance(node, (ast.Assign, ast.AnnAssign)) else None
                if value is None:
                    continue
                target = node.targets[0] if isinstance(node, ast.Assign) else node.target
                own = getattr(target, "id", None)
                used = _mentions(value, self.names)
                # `X = X.something` is a rebinding of the same name, not a frozen derivation.
                if used and own and own not in used:
                    frozen.append(f"{path.name}:{node.lineno}  {own} <- {sorted(used)}")
        self.assertEqual(frozen, [], "these module-level values are computed ONCE at import "
                                     "from a name the suite redirects:\n  " +
                                     "\n  ".join(frozen) + ADVICE)

    def test_no_default_argument_is_one(self):
        """The same freeze one layer down, and the worse half: `def load_all(projections_dir:
        Path = PROJECTIONS_DIR)` reads the real pool however the caller sandboxed itself."""
        frozen = []
        for path, tree in _sources(include_tests=False):
            for node in ast.walk(tree):
                if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                defaults = list(node.args.defaults) + [d for d in node.args.kw_defaults if d]
                for default in defaults:
                    used = _mentions(default, self.names)
                    if used:
                        frozen.append(f"{path.name}:{node.lineno}  "
                                      f"def {node.name}(... = {sorted(used)})")
        self.assertEqual(frozen, [], "these default arguments are bound ONCE at import from a "
                                     "name the suite redirects:\n  " +
                                     "\n  ".join(frozen) + ADVICE)


class ONEREDIRECTReachesEveryDirectoryUnderIt(unittest.TestCase):
    """The behavioural half. The scanner is a ratchet against the SHAPE coming back; this
    fails on the BEHAVIOUR, which is what actually cost the time.

    THE MERGER'S OWN HALF IS IN `test_data_merger`, DELIBERATELY. `suite_taxonomy` puts any
    module that CONSTRUCTS a `DataMerger` in the slow tier, and it is right to -- but the
    scanner above is a whole-codebase scan with no subject, exactly the kind CLAUDE.md says
    must stay in the fast tier because no "which modules does this touch" heuristic will ever
    select it. One `DataMerger()` call here would have taken the scanner down with it.
    """

    def setUp(self):
        import data_merger
        self.dm = data_merger
        self.tmp = Path(tempfile.mkdtemp())
        self._saved = (data_merger.PROJECTIONS_DIR, data_merger.BASELINE_DIR)
        data_merger.PROJECTIONS_DIR = self.tmp / "projections"
        data_merger.BASELINE_DIR = self.tmp / "baseline"

    def tearDown(self):
        self.dm.PROJECTIONS_DIR, self.dm.BASELINE_DIR = self._saved

    def _sandboxed(self, value) -> bool:
        return str(value).startswith(str(self.tmp))

    def test_both_pools_follow_one_redirect_not_just_the_league_one(self):
        """The exact pair that disagreed. `destination_dir` is asked rather than the constants,
        because that is the function production calls to choose where a file lands."""
        import upload_routing
        league = upload_routing.UploadDecision(destination=upload_routing.POOL_LEAGUE,
                                               reason="r", league_id="L1", kind="free_agents")
        shared = upload_routing.UploadDecision(destination=upload_routing.POOL_SHARED,
                                               reason="r", kind="rankings")
        for label, decision in (("league", league), ("shared", shared)):
            with self.subTest(pool=label):
                landed = upload_routing.destination_dir(decision)
                self.assertTrue(self._sandboxed(landed),
                                f"the {label} pool resolved to {landed}, outside the redirect")

    def test_the_captions_file_follows_its_own_directory(self):
        """`attachments` had the same pair, and FOUR test modules each re-derived the captions
        path by hand to work around it -- four copies of one line `attachments` owns."""
        import attachments
        saved = attachments.ATTACHMENTS_DIR
        try:
            attachments.ATTACHMENTS_DIR = self.tmp / "attachments"
            self.assertTrue(self._sandboxed(attachments.captions_path()))
            self.assertEqual(attachments.ATTACHMENTS_DIR, attachments.captions_path().parent)
        finally:
            attachments.ATTACHMENTS_DIR = saved


if __name__ == "__main__":
    unittest.main()
