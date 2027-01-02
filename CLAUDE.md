# CLAUDE.md

Orientation for a session that has just started. Two minutes here saves an hour of re-deriving.
This file holds ONLY what does not change often. Current state and next actions are in
`HANDOFF.md`; the reasoning behind every decision is in `POST_AUDIT_PLAN.md`.

## What this is

A local fantasy-football dynasty front office for ONE person. The engine is CDME (Contextual
Decision Matrix Engine): `draft_room.py` is base valuation, `pick_synthesis.py` is the contextual
layer on top of it.

## How to run it

    python3 server.py        # THE APP -> http://127.0.0.1:8765
    streamlit run app.py     # the interface BEING RETIRED -- see below for what is left in it

Or `start.bat` (Windows, double-click) / `./update_and_run.sh`, which pull, install and launch.

**STREAMLIT IS BEING RETIRED. The owner said so on 2026-12-13, and the direction decides
ties.** It is not "the old interface kept around"; it is a surface whose contents are being
moved out one at a time. What that means for a change you are about to make:

- A fact or a decision that lives inside `app.py`'s render path is in the WRONG PLACE, whether
  or not the server needs it yet. Lift it to a producer and have the page place it (`#338`).
  `#411` is the pattern: 300 non-comment lines that chose where an upload goes, unreachable
  without importing Streamlit, became `upload_routing` with the page as a consumer.
- Do NOT write a second implementation for the server. One producer, two consumers, until the
  Streamlit consumer is deleted.
- `app.py` holds no ROOM the server lacks (`#409`). What it still holds EXCLUSIVELY is
  **not written here any more**: run `python3 retirement.py`, which computes it and prints
  the list with a reason apiece. Read its docstring before proposing any retirement work; a
  test holds the declaration to what the tree actually says, in both directions.

  **ROOMS WERE THE WRONG UNIT, AND THAT IS WHY THIS PARAGRAPH ROTTED FIVE TIMES** (`#458`).
  `server.UNBUILT_ROOMS` is legitimately EMPTY, so the one half of this inventory that DERIVED
  reported the retirement finished -- while **12 first-party modules, 3,760 lines, were
  reachable only by starting Streamlit**. The hand-written half named three things, of which
  one was a settled decision and one was a single CONTROL inside a feature this file never
  mentioned at all: the MOCK DRAFT, which the server does not have in any form. The question
  is not "which rooms are missing" but "what breaks if `app.py` is deleted today", and that
  one is computable.

  **BOTH HALVES OF LEAGUE CONTROLS ARE NOW DECISIONS, NOT GAPS.** This line listed
  "reordering and the delete" as unported; the owner ruled the delete out on 2026-12-17 and
  the REORDER out on 2026-12-24 -- *"I don't mind the reordering happening in favor of
  severity as needed... the order of tasks that it presents to you as needing your attention
  needs to update in real-time as you clear them."* Severity ordering wins, so a manual order
  is not a missing feature; what the ruling actually required was a way to CLEAR a call, which
  `#447` built. A retirement inventory that lists a ruled-out item as outstanding is the same
  rot this section keeps recording about itself.

  **AND IT WENT STALE TWICE MORE, WITHIN A WEEK OF `#420` SAYING SO.** It named the Decision
  Log, served by `#440`, and the format override, served by `#442` -- both by the sessions
  that then left this line alone, which is the failure `#420` described happening again to
  the paragraph describing it. A test now forbids exactly the Decision Log half of that:
  `test_a_special_format_reaches_the_rooms` does not police prose, but `#420`'s guard does,
  and `#442` extended it so this sentence may not name anything in `server.SERVED_ROOMS`.
  The format override is NOT a room, so no guard derives it -- that half of this line is
  still prose, and still the kind of prose that rots.

  **THIS LIST WAS STALE AND `#420` CORRECTED IT.** It also named "Data Uploads / External
  Valuation Sources" and the "chair routing" half of Connections & Models -- both SERVED, by
  `#412` and `#416`, by the sessions that then left this line alone. An inventory of what has
  not been ported is exactly the document that goes stale on the day something is ported, which
  is why `#420` made the ROOM half of this claim derive from `server.UNBUILT_ROOMS` instead.

`server.py` has been the thing in use since 2026-11-09. **README.md predates it and still tells
you to run Streamlit** -- that cost a month once (`#372`). Trust this file over README's Setup
and Project-layout sections.

It serves the league list, each league's dashboard, and **ALL EIGHT in-league rooms**: Roster
(`#381`), Matchup (`#383`), League (`#389`), Draft Room (`#397`), Import Audit (`#409`),
Decision Log (`#440`), Draft History (`#444`) and Trade Calculator (`#497`), at
`/league/{id}/roster`, `/matchup`, `/league`, `/draft-room`, `/import-audit`, `/decision-log`,
`/draft-history` and `/trade-calculator`.
`SERVED_ROOMS` and `UNBUILT_ROOMS` still partition `build_landing.ROOMS` so an unserved room
renders as TEXT rather than a link (`#365`) -- `UNBUILT_ROOMS` is now legitimately EMPTY, and a
test that asserted it was not had to be corrected when the fifth room landed.

**THIS LINE SAID FIVE UNTIL `#440` AND SEVEN UNTIL `#497`, AND A TEST IS WHY IT IS RIGHT NOW.**
`#420` made the count and the names derive from `server.SERVED_ROOMS` rather than be written
here, so each new room fails the fast tier instead of leaving two documents describing the old
number. That is the ratchet doing the job this file keeps asking for: ask the code, do not read
the number.

**THE EIGHTH ROOM IS THE ONLY ONE THAT TAKES INPUT.** `/trade-calculator` prices two sides of a
trade from `?send=` and `?receive=`, which makes it a GET that writes nothing, cannot resubmit
on a reload, and produces a URL you can send to somebody. Measured at `#497`: **0.060-0.065s
warm** for two lines a side, against 0.005s for its resting state. It has no roster browser --
that half stays in `app.py` and `retirement.py` says so.

**THE FIFTH ROOM ASKS A DIFFERENT QUESTION FROM ITS STREAMLIT NAMESAKE**, and that is the
design, not a shortfall. `app.py`'s Import Audit runs six LIVE network probes behind a button;
the served one reports what the last import brought back, off the snapshot, every gap naming
its reason. `#408` measured why: four of those six probes ask about things `sync_league`
already writes down, and the other two need no network call -- only that sync stop discarding
the players payload it is handed.

**THE DRAFT ROOM IS THE ONE ROUTE THAT PRICES A BOARD.** Re-measured 2026-12-31 at `#482`, on
the production route, on a board that ACTUALLY BUILDS: **4.49-4.90s warm** for a 16-team IDP
league and **29-33s COLD**. `from_snapshot` writes `draft_board: None` with a reason and does NOT
build one -- every room shares that call and the other six make no draft claim, which is why they
serve in 0.02-0.03s (measured again at 0.025-0.031s, the control that says the container is not
the cause).

**COLD IS 3x WHAT THIS LINE USED TO SAY, AND THE WARM-UP IS NOT WHERE IT GOES.** The engine
reports its own warm-up at 584ms for 9,887 players, so ~28 of the ~30 cold seconds are the FIRST
BOARD BUILD. `#482` profiled it: `build_available_pool` -> `merge_player` -> `_resolve` ->
**`difflib.get_close_matches`**, 8,320 calls behind **6.1 million** `quick_ratio` comparisons.
Fuzzy name matching IS the cold Draft Room, and it is a first-build cost because `_resolve`'s
results are reused after -- which is the whole of the 30s-to-4.6s gap. **No repair is made:
fuzzy matching decides WHICH PLAYER a row is, so it is valuation-adjacent and needs `#452`'s
byte-identical harness first.**

**A ROOM THAT ANSWERS INSTANTLY IS THE SIGNATURE OF A REFUSAL, NOT OF A FAST BOARD.** All six of
the owner's leagues decline to price one, each for its own good reason, and `#478` timed those
refusals at 0.19-0.41s and nearly published a 17x speedup. `#482` had to BUILD a seat to get a
board, and needed **two** links to do it -- a roster's `owner_id` AND `draft_order`, which is
keyed by user rather than by roster. Fixing only the first produced a refusal in 0.03s that
looked exactly like success. **Before quoting any Draft Room timing, confirm the page priced a
board by READING it.**

**THIS LINE SAID "~2s warm, ~10s on the first request" AND WAS WRONG BY 4x.** `#452` measured
the real route at 9.3-10.6s warm before its repair: the stated "first request" figure was in
fact the WARM one for the owner's league. Two changes took it to 4.14s -- `score_row` on plain
dicts and a one-entry memo on the player-database fingerprint -- on boards verified
byte-identical. `#452` also records why ~4s is the floor without a valuation decision, so
**do not budget a timeout from this line without re-measuring**; it is a figure with a date.

**AND IT WRITES.** `server.WRITES` is the one home for which routes and what -- **ask it rather
than reading a number here**, because this line said "Four POST routes" and `#412` made it six
the same day. So the server is a SECOND WRITER whenever `app.py` is running too. Every write is
atomic, so there is no torn file; the risk is a lost sync. The claim that it was read-only had
TEN homes and `#387` corrected one; `#392` collapsed the rest.

**`/upload` AND `/external-source` TAKE FILES** (`#412`), and the two are not alike. The upload
routes every file by its own CONTENT through `upload_routing` -- the producer `#411` lifted out
of `app.py` -- and a PDF whose table reads as dynasty while its title says REDRAFT is **HELD,
reported, and not imported**: this server has no API keys to ask a Moderator with, and guessing
is the one thing that must not happen there. `/external-source` overwrites the EXACT filename
`data_merger.external_upload_targets` names, because `load_external_values` never dedupes within
a source: saved under any other name a refresh becomes a second opinion from the same source,
counted twice.

**Adding a room: read `#381` first.** It built the gates that make one safe to add, and four of
its defects passed every green gate and were found only by rendering the page. Every room since
has added to that count, including an empty-state page that rendered its entire reason as an em
dash. **The running total is in the register's latest entry, not here** -- `#445` ruled that a
tally in this file is a number in prose, which is the thing that rots, and then left two copies
of the old one behind. `#446` removed them.

## Where current state lives

**The TAIL of `POST_AUDIT_PLAN.md`.** It is an append-only numbered register and it WINS over any
status line in any other document (`#292`). Read the last two or three entries first; they are
almost always the context you need.

- `HANDOFF.md` -- state and next actions, in dependency order.
- Freeze records v1-v4, `ROADMAP.md`, `REPAIR_*.md`, `OWNER_DECISIONS_PENDING.md` are HISTORICAL.
- `DOC_INDEX.md` is derived, not curated, and files the live register as SUPERSEDED. That is a
  known classifier artifact, explained at `POST_AUDIT_PLAN.md:7`. Do not trust its labels.

## Tests

    python -m unittest $(python suite_taxonomy.py --tier fast)    # 218 modules, ~5 min
    python -m unittest discover                                   # ~20 min, licenses a push

unittest only, never pytest. The tier is detected, never hand-listed. Clear `__pycache__` before
a full run (`#240`). A full green suite is what licenses a push -- not a subset, which has let a
failure through before.

**RUN THE FAST TIER WHILE ITERATING. DO NOT HAND-PICK MODULES.** That has now failed twice in one
session: `#386` (a scanner found a failure 40 hand-picked modules missed) and `#390` (the same,
with 20). The reason is structural -- **a whole-codebase scanner has no subject**, so no "which
modules does this touch" heuristic will ever select it, and `suite_taxonomy`'s own docstring says
why such a map must not be built: it "rots SILENTLY: it would skip the test that mattered and
still report green". The fast tier is derived, cannot rot, and **contains both misses**
(`test_ui_source`, `test_quantity_readers`).

**2027-01-01 at `#490`: THREE FULL-SUITE READINGS ON ONE TREE AGREE TO WITHIN 1%, WHICH IS THE
FIRST TIME ANY PAIR IN THIS FILE HAS.** 6066 tests in **1566.1s, 1534.4s and 1522.4s** --
251.6, 253.0 and 251.0ms per test, `__pycache__` cleared before each, nothing else running.
Budget a `timeout` from **1600s** (NO -- see the correction below; budget from 1800s) and stop
treating the spread as noise you cannot see into:
`#482b` measured 189.6-258.0ms across five readings and concluded no trend could be drawn, and
these three say the machine can also be steady. One reading is still a reading; **three on one
tree are a baseline.** The fast tier was not re-measured here.

**TWO MORE READINGS AT `#496`, AND THE SECOND ONE BROKE THE 1600s BUDGET: BUDGET FROM 1800s.**
6181 tests in **1599.6s** (258.8ms per test, five failures), then, on the repaired tree,
**6182 in 1654.2s -- 267.6ms per test, green.** Against `#490`'s 251.0-253.0ms baseline that is
+5.8% on 1.9% more tests, and **267.6ms is the highest per-test figure anywhere in this file**:
it sits OUTSIDE `#482b`'s measured 189.6-258.0ms span rather than inside it, which is what the
first of these two readings was written here claiming before the second one landed.

**NO CAUSE IS ATTRIBUTED, AND THE CONTROL THAT WOULD ATTRIBUTE ONE WAS NOT RUN.** The fast tier
was not re-measured at either reading, so the tier subtraction that made `#452b` attributable
is unavailable here, and two readings in one direction on one tree is not the two-agreeing-pairs
test this file keeps applying. The honest reading is: the budget was set from a baseline that a
later run on the same machine exceeded by 54 seconds, so **the budget was too tight, whatever
the cause.** Re-measure both tiers before calling any of this a trend.

**AND `#498` BROKE 1800s TOO: 6263 tests in 2059.98s, green. BUDGET FROM 2400s.** That is
**328.9ms per test**, against 267.6ms one item earlier on 1.3% more tests -- a 23% jump with no
code cause anyone has isolated, and the fourth reading in a row to exceed the budget written
from the one before it. Its sibling reading the same session was 1650.4s/6259 tests (263.7ms),
**so the two differ by 25% on trees one commit apart.** That spread is `#482b`'s lesson
restated: a single reading cannot set a budget on this machine. Budget from the worst and stop
raising it by the last overrun.

**A ZOMBIE PROCESS READS AS ALIVE TO `kill -0`.** The 2060s run finished and was not reaped, so
a `kill -0 $pid` wait loop went on sleeping for seven minutes after the suite was done -- `ps`
showed `Z` and `<defunct>` at 90% CPU, which is the accounting of a dead process rather than a
working one. **Check the output file, not just the pid.**

**A SUITE RUN WITH ONE KNOWN FAILURE LICENSED TWO PUSHES, AND THEN `#494` FOUND THE FAILURE
WAS REAL AND THE DIAGNOSIS WAS NOT.** `test_rookie_draft`'s reachability pin did fail on the
unmodified tree in a detached worktree -- that part held -- but `#490d` read it as a DATA
defect ("the baseline still prices the 2027 class as a future one rather than slot by slot")
and that is false. The chart prices 48 exact slots for it (1.01=83 ... 4.12=2). What broke was
a false dichotomy inside the assertion, which had been tracking the calendar by accident.
**Verifying a failure is pre-existing is not the same as diagnosing it**, and `#490d` did the
first and published the second. `#494` carries the correction and the repair; `#495` replaces
the calendar with an arrival condition so the class cannot recur.

Re-measured 2026-12-31 at `#482`, `__pycache__` cleared first: the fast tier is **4341 tests in
276.1s**. The full suite was run **FIVE** times this session, on trees differing by at most two
tests: **5982/1362.1s, 6001/1396.8s, 6015/1445.1s, 6017/1552.4s, 6017/1141.0s and 6017/1153.2s**
(a sixth was taken at `#483`).

**THE FULL SUITE'S PER-TEST COST CANNOT BE COMPARED WITH `#467`'s AT ALL, AND `#482b` IS THE
CORRECTION THAT SAYS SO.** Those five readings span **189.6ms to 258.0ms per test -- a 36%
spread with no code cause between them** -- and `#467`'s 228.9ms sits INSIDE that span. There is
no measured movement here to explain.

| | tests | seconds | per test |
|---|---|---|---|
| full suite at `#467` | 5866 | 1342.5 | 228.9ms |
| `#482`'s five readings | 5982-6017 | **1141.0 - 1552.4** | **189.6 - 258.0ms** |
| fast tier at `#467` | 4220 | 309.7 | 73.4ms |
| fast tier at `#482` | 4341 | 276.1 | 63.6ms (ONE reading) |

**`#482` PUBLISHED "THE TIERS MOVED IN OPPOSITE DIRECTIONS" OFF THE 1552.4s READING AND THAT WAS
WRONG.** It picked the slowest of four, derived +12.7% from it, and called the result `#452b`'s
attributable-cause signature. A fifth run on the SAME TREE then came back at 1141.0s, which
would have given -17% from the same arithmetic. **The entry even carried the caveat that said
not to do this** -- "the four figures span 14%... nothing here pins the slow tier to a number" --
and then drew a direction from them anyway. A caveat you write and then walk past is not a
caveat.

**SO: the fast tier's single reading may be the same variance, and there is no slow-tier trend
in this data.** If you need a `timeout`, budget from the WORST reading (1552.4s) and not from a
mean of five that disagree by a third. One of them (1396.8s) also had a probe of mine competing
for CPU; it is listed for completeness and must not be used at all.

Previously, 2026-12-28 at `#467`: the fast tier was **4220 tests
in 309.7s** and the full suite was **5866 in 1342.5s**.

**BOTH TIERS MOVED TOGETHER AGAIN, WHICH IS THE MACHINE'S SIGNATURE -- EXCEPT THE SLOW TIER
MOVED MOST, AND THERE IS A CODE-SHAPED CANDIDATE FOR WHY.** Against `#452b`: fast tier per-test
67.3ms -> **73.4ms** (+9.1%), full suite 203.1ms -> **228.9ms** (+12.7%), on 4.5% and 3.5% more
tests. Subtracting one from the other:

| | tests | seconds | per test |
|---|---|---|---|
| slow tier at `#452b` | 1631 | 879.6 | 539.3ms |
| slow tier at `#467` | 1646 | **1032.9** | **627.5ms** |

+16.4% per test on 0.9% more tests. The candidate is `#465`: the refreshed baseline carries
**783 projection rows**, and every board build reads all of them, so a bigger baseline makes
the slow tier -- which is where the board-building tests live -- more expensive without adding
a single test. That is the mirror of `#452`, which made a board 2.9x cheaper and cut the slow
tier by 22.9%.

**IT IS A CANDIDATE AND NOT A MEASUREMENT, BECAUSE NO CONTROL WAS RUN.** `#452` had one and
`#445` had one; this does not. Both tiers rising together is equally consistent with a slower
container, and the fast tier builds boards too, which is why it rose as well. **Re-measure
before treating either figure as a trend.** The honest version is useful and a guess is not.

**AND THE RATIO WENT BACK.** At `#482` the fast tier is **72.1% of the tests for 17.8% of the
time**. `#467` read 71.9% / 23.1% and said the 23% was `#452`'s doing and was the new normal --
two measurements later it is 17.8%, which is the 18% every pair BEFORE `#452` held. So the share
of time is not a property of the tree; it tracks whichever tier the machine or the baseline is
currently punishing, and a ratio quoted from one pair is a reading rather than a fact.

Previously, 2026-12-26 at `#452b`: the fast tier was **4039 tests in 271.7s** and the full suite
**5670 in 1151.3s**.

**THE TWO TIERS MOVED IN OPPOSITE DIRECTIONS, FOR THE FIRST TIME IN THIS LIST, AND THAT IS WHAT
MAKES A CAUSE ATTRIBUTABLE.** Every earlier swing recorded below moved both tiers together,
which is the machine's signature. Against `#451d`: fast tier per-test 64.1ms -> **67.3ms**
(+5.0%, SLOWER), full suite 247.5ms -> **203.1ms** (-18.0%). Subtract one from the other and the
slow tier is the whole of it, on an **IDENTICAL test count**:

| | tests | seconds | per test |
|---|---|---|---|
| slow tier at `#451d` | 1631 | 1140.3 | 699.1ms |
| slow tier at `#452b` | 1631 | **879.6** | **539.3ms** |

**Same tests, same count, 260.7 seconds less (-22.9%)** -- and the fast tier, which builds few
boards, got marginally slower over the same interval, so the container was not faster. The slow
tier is where the board-building tests live and `#452` made a board **2.9x** cheaper. This is
the first figure in this whole list attributable to a CODE change rather than to the machine,
and the fast tier moving the other way is the control that says so. **Budget the slow tier from
879.6s now, not 1140.3s** -- but re-measure, as always; one pair is a reading, two agreeing are
a baseline.

Previously, 2026-12-26 at `#451d`: the fast tier was **4018 tests in 257.7s** and the full suite
**5649 in 1398.0s**.

**TWO PAIRS IN A ROW NOW AGREE, WHICH IS WHAT MAKES THE FIGURES ABOVE A BASELINE RATHER THAN A
READING.** Per-test cost: fast tier 64.1ms against `#451c`'s 63.4ms (+1.1%), full suite 247.5ms
against 232.0ms (+6.7%), on 1.2% and 0.9% more tests. Both tiers moved a little and in the same
direction, which is what growth looks like; `#451b`'s 27% and 24% moved together and in one
hop, which is what a container looks like. The fast tier is 71% of the tests for 18% of the
time, the ratio every pair in this list has held.

Previously, 2026-12-26 at `#451c`: the fast tier was **3970 tests in 251.5s** and the full
suite **5601 in 1299.3s**.

**AND THAT SETTLES `#451b`'s PARAGRAPH IN ONE HOP, ON THE SAME TREE PLUS ONE ITEM.** `#451b`
measured the fast tier at 96.6ms per test and could only infer the cause; three hours later it
is **63.4ms**, with 1.1% MORE tests. A test that had become slower would not un-slow itself,
so `#451b`'s figures were the container, exactly as the shape of the move suggested. This is
also the lowest per-test cost in this whole list -- 64.2ms at `#411` was the previous floor --
so **do not budget from any single reading here; re-measure.** The full suite moved with it,
as it has every time the cause was the machine: 357.4ms per test at `#451b` against **232.0ms**
here, on 0.8% more tests. The fast tier is 71% of the tests for 19% of the time, which is the
ratio every pair in this list has held.

Previously, 2026-12-26 at `#451b`: the fast tier was **3925 tests in 379.1s** and the full
suite **5558 in 1986.7s**. Both tiers had moved together: against `#447` the fast tier's
per-test cost went 76.0ms -> 96.6ms (+27%) and the full suite's 288.2ms -> 357.4ms (+24%),
which is the machine's signature rather than one slow test.

Previously, 2026-12-24 at `#447`: the fast tier was **3756 tests in 285.5s** and the full suite
**5331 in 1536.5s**.

**THE MACHINE CAME BACK, WHICH CONFIRMS `#445`'s READING.** `#445` measured 541.2s/3227.3s and
attributed it to the container on the strength of a control; this pair, on the same tree plus
one item, is **1.9x and 2.1x faster** with the test counts 2.8% and 2.0% HIGHER. Per-test cost:
fast tier 76.0ms here against 148.2ms at `#445` and 73.5ms at `#442`. A test that had become
slower would not un-slow itself. **`#445`'s figures are a slow container, not a trend; do not
budget from them.**

ONE CAVEAT, STATED BECAUSE IT IS NOT EXPLAINED. The fast tier is back to `#442`'s per-test cost
(+3.4%) but the FULL suite is not: 288.2ms per test here against 257.3ms at `#446`, 12% up for
1.4% more tests. The difference is in the slow tier, and this session did not isolate it.
Re-measure before treating it as a trend.

Previously, 2026-12-23 at `#445`: the fast tier was **3653 tests in 541.2s** and the full suite
**5228 in 3227.3s** -- the fast tier is 70% of the tests for 17% of the time, which is the ratio
every pair in this list has held.

**BOTH TOTALS ARE 2.3x THE PAIR TWO COMMITS EARLIER, AND IT IS THE MACHINE.** At `#444b`:
3647/225.0s and 5222/1416.8s. The test counts moved 0.2%. What makes this attributable, where
`#418`'s 25% was not, is a CONTROL: `#445` roughly tripled one module's work (8 page loads to
40, plus two more gates widened) and that module went from 45.3s to **48.1s** -- 2.8 seconds,
measured on the same machine as the suite. The kernel string moved from `6.18.44-fc-v3140` to
`6.18.44-fc-v5705` mid-session. **Do not set a `timeout` from either figure without
re-measuring first; this container is 2.3x slower than the one three hours before it.**

At `#442` on 2026-12-21: the fast tier was **3592 tests in 264.1s** and the full suite **5167 in
1378.4s**.

**THE PER-TEST COST IS BACK WHERE IT WAS BEFORE `#418`'s JUMP, WHICH SETTLES THAT PARAGRAPH.**
`#418` measured a 25% slowdown it could not attribute and listed three candidates: contention,
a replaced container, or something genuinely slower. Against it the fast tier has since grown
4.5% (3437 -> 3592) and got 6.7% SLOWER (247.6s -> 264.1s) -- so per-test cost has FALLEN back
to roughly 73.5ms, against 72.0ms at `#418` and 64.2ms at `#411`. A single test that had become
slower would not un-slow itself; a container would. **Treat `#418`'s jump as the machine, not a
trend, and do not budget from it.** That is now a measurement rather than the inference `#418`
could only offer.

Previously, 2026-12-17 at `#418`: the fast tier was **3437 tests in 247.6s** and the full suite
**5005 in 1414.7s**.

**THE WALL CLOCK MOVED WITHOUT THE COUNT, FOR THE FIRST TIME IN THIS CHAIN.** The suite grew
0.3% (4989 -> 5005) and got **25% SLOWER** (1128.5s -> 1414.7s); the fast tier grew 1.3% and got
14% slower. Every earlier pair in this list moved together, so per-test cost had been flat or
falling. THREE readings fit and this session cannot separate them: container contention, a
REPLACED CONTAINER (the kernel string changed from `6.18.44-fc-v2771` to `6.18.44-fc-v2836`
mid-session, and `close-register-item`'s table already records one machine change worth 25% in
the other direction), or something genuinely slower. The third candidate was missing from this
paragraph when it was first written and is the one the budget table says to suspect first. It is recorded rather than explained because the honest version is
useful and a guess is not -- **re-measure before treating it as a trend, and do not set a
`timeout` from the old figure.** The direction is the same in both tiers, which leans toward the
machine rather than one slow test, but that is an inference and not a measurement.

Before that, at `#411` on 2026-12-13: the fast tier was **3393 tests in 218.0s**, and the last
full-suite measurement recorded here was **4916 in 1119.5s**, at `#410` the same day. Earlier
that day, at `ec8b532`: 3347/206.1s and 4893/1147.2s; and on 2026-12-08: 3264/214.0s and
4805/1161.2s. So the fast tier has sat at roughly 68% of the suite for 18% of the time across all
three, while both grew about 2% per measurement -- a ratio that still holds in 2026-12-17's
pair (69% of the tests for 17% of the time) even though both totals jumped. This line said "~2s" for months -- a descendant
of a figure `suite_taxonomy` had already retired as stale -- which made a four-minute gate read
as a formality. The module count is checked against `suite_taxonomy.tier_census()` by a test, and
`#406` is what that test caught: adding one module made the stated 191 wrong the same day. **It
then caught the same thing again at `#411` and again at `#412`** -- 192 and then 193 wrong within
hours of being written, by the session that wrote them, three times in two days. That is the ratchet working, and it is the argument for
asking `tier_census()` rather than reading this number: the figure here is a measurement with a
date, not a fact. If that date is older than your work, re-measure.

## The rules that were earned the hard way

- **`#126` ONE HOME.** A fact lives in exactly one place. Most defects here are a second copy
  that drifted. Before adding a helper, look for the one that exists.
- **`#187` AN ABSENCE CARRIES ITS REASON.** Never a 0, never a blank. A missing key is not a
  missing value. If something could not be measured, the page says so and says why.
- **`#338` THE RENDER LAYER COMPUTES NOTHING.** A page places values; it does not derive them.
- **`#352` A VERIFICATION THAT CANNOT FAIL IS NOT ONE.** Mutate the code a test defends and
  confirm the test fires. Record the counts. A mutation that does not APPLY looks identical to
  one that survives -- make every arm fail loudly if its edit misses.
  **AND RUN EVERY ARM WITH `-B` (`#443`).** A mutation that does not LOAD also looks identical
  to one that survives, and that is not hypothetical: two arms editing the same line to the
  same byte length left a `__pycache__` that made the NEXT arm import the previous arm's
  mutated module. It scored a real hole as CAUGHT, and reported a clean tree as a failed
  restore. `#240` is the same cache; this is the half that corrupts a verdict instead of a run.
- **THE FROZEN-TREE RULE.** From suite launch until it returns, do not edit the tree. A commit
  is safe; an edit is not.

## Things that will waste your time if you do not know them

- `data/sleeper_snapshots/` is empty on a fresh clone. **You cannot verify against the owner's
  real league.** Build synthetic snapshots from real capture ids instead.
- Nine of the last twelve register items are ONE family: a surface showing something no producer
  fills, or a document that stopped tracking what it describes. Suspect it first.
- **Screenshots find what tests do not.** Every defect found since `#362` was found by looking at
  a rendered page. 4,600 tests found none of them.
- Branch: derive it with `git rev-parse --abbrev-ref HEAD`. Never read it out of a document.
- Chromium is pre-provisioned at `/opt/pw-browsers/chromium`. Do NOT run `playwright install`.
- Closing a register item has a procedure: `.claude/skills/close-register-item`.
- Before any probe, ablation or measurement: `.claude/skills/engine-measurement`.
- **TWELVE gates are the ones you can afford to run WHILE ITERATING, and they are not all of
  them** -- `assertion_floors`, `boundary_census`, `skip_gates`, `suite_reach`, `api_surface`,
  `doc_index`, `prose_names`, `state_vocabulary`, `register_index`, `invariant_registry`,
  `page_contract` and **`render_trace`**. Run each with `--check`; a bare run also checks,
  deliberately (`#355`).

  **THE TREE HOLDS MORE, AND THIS LINE READ AS THE WHOLE SET UNTIL `#480`.** The extras call
  themselves gates in their own docstrings and are each covered by the FULL SUITE, which is why
  they are not here; at least two could not go in a pre-commit list at all, because one must
  EXECUTE tests to see which assertions run and another re-takes an engine capture. So the
  division is correct and nothing is missing -- but a reader could take the twelve for the whole
  set, which is **how `#402` happened in the other direction**. `HANDOFF.md` worked this out on
  2026-12-13 and said in as many words that this line did not state the division; `#480` is a
  session re-deriving the whole thing from scratch eighteen days later, which is what a finding
  recorded in one file and contradicted by another costs.

  **DO NOT COUNT GATES FROM THIS PARAGRAPH, AND DO NOT ADD THE OTHERS' NAMES TO IT.** The twelve
  are here because they are a WORKFLOW -- what you can afford between edits. The INVENTORY is
  the tree, and `#480` tried to settle the point by writing the extras out here and was failed
  by `test_claude_md_does_not_spell_the_module_list`, correctly: a paragraph telling you not to
  count names from prose, carrying a hand-written list of names. That session's own enumeration
  was wrong as well -- grepping for the literal `"--check"` missed `prose_names` and
  `invariant_registry`, two gates it had just run green. **Scan for the flag; do not read a
  list.**
  This line said ELEVEN and omitted `render_trace` until `#402`, which is how a session runs all
  eleven green, gets a clean fast tier, and is then failed by a twelfth it had never heard of.
  `render_trace` is the one that catches a change to `app.py`'s RENDER PATH: it replays the
  script against a recording stand-in for Streamlit and diffs the call sequence, so it is also
  the only gate that tells you WHERE a UI change landed. Regenerate with
  `python3 render_trace.py --write` when the change was intended, and read the diff first --
  `#402`'s was six added captions and zero removals, which is the evidence the change did one
  thing.

## The owner's standing rule for every surface

> "Emphasize clean dissemination of information over just having as much on the screen as you can
> fit. I dont need all the variables, i dont need every everything. clean who, why, and other
> valid options, at what cost. for any pick you make, there are going to be multiple valid
> options, which means that not taking the engine's #1 isn't inherently wrong"

**ALL FOUR PARTS ARE NOW SERVED** (`#385`, 2026-12-08). WHO and WHY by the Roster and Matchup
rooms; OTHER VALID OPTIONS and AT WHAT COST by `lineup_optimizer.slot_alternatives`, placed in
the Matchup room as "start Romeo Doubs at WR, costs 4" beside "taking none of them is also
valid -- the cost is what it costs, not a verdict".

That last clause is load-bearing and the easiest thing in the build to drop: the rule says
**"not taking the engine's #1 isn't inherently wrong"**, so a list of costs without it reads as
a scolding rather than as options. A test asserts it is on the page.

**AND `#397` SERVES THE RULE WITHOUT SAYING IT.** The Draft Room places
`necessity_label` per option -- `pick_synthesis.NECESSITY_BASELINE` is 50.0 under the comment
`"close call" / multiple legitimate paths` -- so "not taking the engine's #1 isn't inherently
wrong" arrives as a MEASURED verdict rather than as a caveat beside the costs. Where a page can
place the engine's own word, it should, rather than restate the rule (`#338`).

**BREADTH IS DONE** (`#409`, 2026-12-13): every room in `build_landing.ROOMS` is served.
`#440` added a sixth, the Decision Log, and `#444` a seventh, Draft History -- **so the line
that called the Decision Log "the last reference surface that lived only inside `app.py`" was
wrong four days later**, which is the same rot this file keeps recording about itself. Before
adding a surface, read `#381`, `#383`, `#389`, `#397`, `#409`, `#440` and `#444`: between them,
a defect count the register keeps and this file does not passed every green gate and was found
only by rendering the page. That ratio has not improved with practice, which is the argument
for looking every time rather than for looking once.

**AND IT HOLDS FOR PANELS, NOT JUST ROOMS**: `#416` and `#421` each added one, and the running
tally across all surfaces is in the register rather than here -- `#444b` is the latest to move
it. `#421` is the first of these a test can catch: `NoPageCLIPSAFactItChoseToShow` renders
**every committed page** and fails on content wider than a box that CLIPS it (`overflow-x`
hidden/clip/auto/scroll), which is the distinction that separates a lost value from the places
a page paints past a padding box harmlessly. It is a start, not a replacement: it measures
geometry, and says nothing about whether the page is worth reading.

**THAT LINE SAID "ALL EIGHT COMMITTED PAGES" UNTIL `#445`, AND THERE WERE TWENTY.** Three
rendering gates hand-listed the pages they read -- eight, fourteen and five -- so twelve pages,
every empty-state variant among them, were measured by nothing. All three derive the list from
the directory now, and a fourth test asserts they still do, because mutation showed a derived
list with nothing defending it is one edit from a hand-list again. The clipping gate also
measured ONE viewport; at phone width it found a real 3px clip the desktop pass never saw.
**Ask the gate what it covers; do not read a count out of this file.**
