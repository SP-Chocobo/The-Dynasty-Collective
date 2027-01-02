"""`#458`: what retiring `app.py` still costs, DERIVED rather than written down.

THE INVENTORY HAS GONE STALE FIVE TIMES AND `CLAUDE.md` RECORDS EACH ONE IN THE PARAGRAPH
THAT WENT STALE. `#420` found it naming Data Uploads and chair routing after both were served;
`#442` found it naming the Decision Log and the format override after both were served; the
2026-12-24 ruling made the League Controls half wrong too. `#420` fixed the half it could --
the ROOM count derives from `server.SERVED_ROOMS` now -- and `#442`'s guard says plainly what
was left behind: *"the remainder is still prose and still rots."*

**ROOMS WERE THE WRONG UNIT, WHICH IS WHY THE REMAINDER KEPT ROTTING.** `server.UNBUILT_ROOMS`
is legitimately EMPTY and has been since `#409`: every room in the nav is served. So a
room-shaped inventory reports the retirement as done while 3,760 lines of first-party code are
still reachable only by starting Streamlit. The question a retirement inventory has to answer
is not "which rooms are missing" but **"what breaks if `app.py` is deleted today"**, and that
one is computable.

`orphaned_modules()` computes it: the first-party modules in `app.py`'s import closure that are
NOT in the closure of `server.py` and the committed page builders. `STREAMLIT_ONLY` below
declares the same set with a reason apiece, and a test asserts the two agree -- so porting a
module fails the suite until its line here is removed, and a new Streamlit-only module fails it
until one is added. That is the two-way ratchet rooms never gave.

**AND THE MODULE MEASURE CANNOT SEE EVERYTHING, WHICH IS STATED HERE RATHER THAN DISCOVERED
LATER.** A feature written inline in `app.py`'s script body has no module to be orphaned.
~5,900 of `app.py`'s 7,371 lines are top-level script, and the MOCK DRAFT lives entirely in
them. `INLINE_ONLY` carries those, each with a session-state key as its evidence, because a
key is checkable where a prose claim is not.
"""
from __future__ import annotations

import ast
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent

#: The directories whose modules count as first-party for this measure. Round 5 is in the list
#: because round 7's builders load it, and its own builders import modules (`front_page`) that
#: nothing else reaches -- leaving it out reported those as orphaned when a served page uses
#: them.
SOURCE_DIRS = (ROOT, ROOT / "ui_explore" / "round7", ROOT / "ui_explore" / "round5")

#: The surfaces that survive `app.py`. Seeded by PATH and never by module name: round 5 and
#: round 7 each hold a `build_dashboard.py`, and a name-keyed seed silently resolved one of
#: them, which is how the first version of this measure got a plausible number about the wrong
#: set of files.
SERVED_SEEDS = ("server.py", "ui_explore/round7/build_*.py", "ui_explore/round5/build_*.py")

#: Modules only Streamlit reaches, each with WHY it is still here. A reason is not decoration:
#: three of these are settled decisions and will never be ported, and an inventory that cannot
#: tell those from unbuilt work overstates the remaining job exactly as the room count
#: understated it.
STREAMLIT_ONLY: dict[str, str] = {
    # ---- DECIDED. These are not outstanding work. ----
    "sleeper_import_report":
        "the SIX LIVE NETWORK PROBES behind app.py's Import Audit button. DECIDED, not "
        "unbuilt: `#408` measured that four of the six ask about things `sync_league` already "
        "writes down, and the served Import Audit answers off the snapshot by design. It is "
        "retired with `app.py`, not ported.",
    "draft_state":
        "which session values belong to ONE league and what a league switch must drop. "
        "STREAMLIT-ONLY BY CONSTRUCTION: the server holds no cross-request session, so there "
        "is no state for a league switch to invalidate. Nothing to port.",
    "baseline_manifest":
        "the test suite's declared input set (`#113`). NOT A SURFACE at all -- it is reached "
        "only through `corpus_state`, and it stops being orphaned the moment that one is.",

    # ---- THE PRYTANEUM. Named in `CLAUDE.md`, and the largest single item left. ----
    "pick_debate":
        "The Prytaneum's pick debate -- the LLM synthesis layer over a live pick. Needs API "
        "keys, which the owner ruled on 2026-12-17 stay in the environment, so serving it is "
        "a question about keys before it is a question about pages.",
    "screen_context":
        "the one contract every surface uses to hand The Prytaneum what it is looking at. "
        "Ports with `pick_debate` and is meaningless without it.",

    # ---- UNBUILT, AND NOT NAMED ANYWHERE UNTIL `#458`. ----
    "bot_benchmark":
        "empirical model benchmarking for Configure Bots -- which model actually does a chair's "
        "job. `#416` served ROLES AND ROUTING (which chair goes to which provider); it did not "
        "serve the measurement that argues for a choice.",
    "todo_log":
        "the per-league to-do list -- active objectives, not a checklist. `#447`'s accept and "
        "clear give the claim band a verb; this is the owner's own list beside it.",
    "trade_ledger_ui":
        "the Trade Calculator's roster-aware production shaping. No served room asks a trade "
        "question at all.",
    "trade_pricing":
        "what a trade is WORTH -- the source ladder, the consideration category, a side's "
        "total and the balance between two of them (`#496`). It is the one entry here that is "
        "finished rather than unbuilt: it is a producer with no Streamlit in it and its own "
        "tests, orphaned only because the room that would consume it does not exist yet. "
        "`trade_ledger_ui` above is the other half of the same missing room.",
    "lineup_readiness":
        "'is there a problem with my active lineup right now'. The Matchup room answers the "
        "neighbouring question -- who to start and what the alternatives cost -- so this is "
        "the one to check for overlap FIRST, and to collapse rather than duplicate (`#126`).",
    "pinned_messages":
        "the per-league record of chat messages the owner pinned. Tied to the chat surface, "
        "which no served page has.",
    "corpus_state":
        "whether this tree's numbers come from the declared baseline, local additions, or a "
        "DIVERGED set. NOT the server's `_provenance`, which is per-league sync metadata: this "
        "asks a whole-tree question and nothing served asks it.",
    "pick_ledger":
        "who owns which future pick, read off the hull (`#315`/`#137`). `#451d` built "
        "`live_source.held_picks` for MY roster's placeholder slots from the draft's take "
        "order -- a different question, league-wide versus mine, so check before collapsing.",
}

#: Features with NO module to be orphaned, because they are written inline in `app.py`'s script
#: body. Each maps to a `st.session_state` key that exists in `app.py` and nowhere served --
#: evidence a test can check, where "the mock draft is not ported" is a sentence that rots.
INLINE_ONLY: dict[str, str] = {
    "mock_draft_editing_index":
        "THE MOCK DRAFT: a simulated draft against the engine with configurable teams, slot "
        "and rounds, auto-drafting opponents, and `change a previous pick`, which truncates "
        "the pick list and re-simulates forward. `CLAUDE.md` lists only that one CONTROL as "
        "outstanding -- naming the handle and not the door. The served Draft Room prices the "
        "board for a REAL league's next pick; it has no mock draft in any form, and "
        "`server.py` does not contain the word.",
}


def _imports_of(path: pathlib.Path, local: set[str]) -> set[str]:
    """First-party modules `path` reaches by import statement.

    THIS FUNCTION ONCE ALSO SCANNED THE SOURCE FOR `"<module>.py"` STRING LITERALS, to follow
    the `spec_from_file_location(..., HERE / "build_dashboard.py")` loads that round 7's
    builders use on round 5 -- and a comment here claimed that scan was why `front_page` reads
    as served. MEASURED, BY ABLATION: removing the scan changes the orphan set by NOTHING, 12
    either way. Every module that `importlib`-loads another is already a seed, and what they
    load -- round 5's builders -- is seeded too. So the scan was a SECOND mechanism for
    "how a reach is found" (`#126`), carrying a reason that was not true, and mutation found
    it by surviving: the arm that deleted it failed no test, because no behaviour depended on
    it. What actually keeps `front_page` out of the orphan set is `SERVED_SEEDS` naming round
    5's builders, and arm 6 of that run proves THAT is defended.
    """
    found = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            found |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            found.add(node.module.split(".")[0])
    return found & local


def _local_modules() -> set[str]:
    return {p.stem for d in SOURCE_DIRS for p in d.glob("*.py")
            if not p.stem.startswith("test_")}


def _closure(seeds: list[pathlib.Path]) -> set[str]:
    local, seen, stack = _local_modules(), set(), []
    for seed in seeds:
        stack += list(_imports_of(seed, local))
        seen.add(seed.stem)
    while stack:
        name = stack.pop()
        if name in seen:
            continue
        seen.add(name)
        for d in SOURCE_DIRS:
            if (d / f"{name}.py").exists():
                stack += list(_imports_of(d / f"{name}.py", local) - seen)
                break
    return seen


def served_closure() -> set[str]:
    """Every first-party module reachable from the server or a committed page builder."""
    seeds: list[pathlib.Path] = []
    for pattern in SERVED_SEEDS:
        seeds += sorted(ROOT.glob(pattern))
    return _closure(seeds)


def orphaned_modules() -> set[str]:
    """What would stop being reachable if `app.py` were deleted today."""
    return _closure([ROOT / "app.py"]) - {"app"} - served_closure()


def cost_in_lines() -> int:
    """Lines of first-party code the orphaned set holds. A size, not a schedule."""
    total = 0
    for name in orphaned_modules():
        for d in SOURCE_DIRS:
            if (d / f"{name}.py").exists():
                total += len((d / f"{name}.py").read_text().splitlines())
                break
    return total


if __name__ == "__main__":  # pragma: no cover -- a reading, not a gate
    orphans = sorted(orphaned_modules())
    print(f"{len(orphans)} modules, {cost_in_lines()} lines reachable only through app.py\n")
    for name in orphans:
        print(f"  {name}\n      {STREAMLIT_ONLY.get(name, '*** NOT DECLARED IN retirement.py ***')}\n")
    print(f"{len(INLINE_ONLY)} feature(s) written inline, with no module to orphan:")
    for key, why in INLINE_ONLY.items():
        print(f"  {key}\n      {why}")
