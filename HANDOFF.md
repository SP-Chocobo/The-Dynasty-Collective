# Session handoff — state and next actions

Orientation for a new session is `CLAUDE.md`. Reasoning is `POST_AUDIT_PLAN.md`, which WINS over
this file (`#292`/`#353`). **This file holds only STATE and NEXT ACTIONS** — the two things a
summary loses.

Derive the branch (`git rev-parse --abbrev-ref HEAD`); never read it out of a document.

## WHERE THINGS STAND — as of `#412`, 2026-12-13

The web app works end to end: the triage page names each league, each row opens that league's
dashboard, each league is managed from its own row menu — **and ALL FIVE in-league ROOMS are
now served**, so the nav is no longer five dead tabs.

**AND STREAMLIT IS NOW BEING RETIRED, NOT MERELY OUTGROWN.** The owner said so on 2026-12-13.
That is a DIRECTION, and it decides ties: a fact or decision sitting inside `app.py`'s render
path is in the wrong place whether or not the server needs it yet, and the repair is to lift it
to a producer with the page as a consumer — never to write a second implementation for the
server. `#411` is the first one and the pattern for the rest.

| item | state |
|---|---|
| `#357` milestone 1 — the local server (it WRITES, `#392`) | **BUILT AND IN USE.** `server.py`; ask `app.routes`, not this line |
| `#358` asset repair (content-addressed images) | **SHIPPED** |
| `#362`–`#371` owner resolution, chrome, routing, absence reasons | **CERTIFIED** |
| `#372` the launcher started the wrong program | **CERTIFIED** 4703 (suite 18) |
| `#373` the documents that onboard a returning reader | **DONE** `cf196ae` |
| `#374` the bye ledger rendered broken (six dead CSS rules) | **DONE** `3e27e1f` |
| `#375` worst-week detail — the first service of "at what cost" | **DONE** `3e27e1f` |
| `#376` **the eleventh ratchet**, `page_contract.py` | **DONE** `c6b8a3e`, 0 dead reads |
| `#377` a planted-claim weight test | **STANDING FAILURE**, cause corrected at `#415` — see below |
| `#378` the landing page printed two panels twice | **DONE** `9da9f3a` |
| `#379` every claim row named its position twice | **DONE** `6af76cd` |
| `#380` the legibility instrument measured pills on the wrong ground | **DONE** `1d2d7e7` |
| `#351` two serialization defects | **CLOSED** `0f8a126` — 238 corrupted values → 0 |
| `#381` **THE ROSTER ROOM** | **BUILT AND SERVED** `b0bf74b` |
| `#382` two fixtures with one content | **GUARDED** — drift is now a build failure |
| `#383` **THE MATCHUP ROOM** | **BUILT AND SERVED** `88e8e5c` |
| `#384` `slot_alternatives` — the cost of every other valid option | **BUILT** `63d3846` |
| `#385` those options RENDERED, and `#383`'s disclaimer deleted | **DONE** `f277501` |
| `#386` a write-only quantity gained a real reader | **DONE** `0f90ba7` |
| `#387` the server's docstring said it writes nothing | **CORRECTED** `2d656f7` |
| `#388` README told a reader to run the wrong program | **DONE** — `#372`'s root cause |
| `#389` **THE LEAGUE ROOM**, plus the `#126` name collapse it needed | **BUILT AND SERVED** |
| `#390` a hand-picked test list missed a scanner, 2nd time this session | **FIXED** — run `--tier fast` |
| `#391` the League room erased a league over a field it never shows | **FIXED** — and `#389`'s claim corrected |
| `#392` "read-only" had **ten** homes; `#387` corrected one | **COLLAPSED** — `server.WRITES` is the home |
| `#393` the owner's Sleeper identity was not gitignored | **FIXED** — and the guard is derived |
| `#394` `#393`'s guard derived from ONE module; five more stores open | **CLOSED** — scan walks the tree |
| `#395` the snapshot never carried a draft, so no Draft Room was buildable | **CAPTURED** — room is next |
| `#396` the pick order had two homes; 3RR read off `type` is the survival model's worst error | **ONE HOME** |
| `#397` **THE DRAFT ROOM** | **BUILT AND SERVED** — four of five rooms |
| `#398` a docstring named a caller that does not call it; the method has none | **CORRECTED** |
| `#399` a reason outlived the absence it explains, 20 lines below its own correction | **REMOVED** — not corrected (`#126`) |
| `#400` the art brief named the module that draws the nav; nothing calls it | **BRIEF CORRECTED, GUARDED** |
| `#401` the room tabs wear the glyphs drawn for them | **WIRED** — owner's call; Home + section heads still stroked |
| `#402` the sentence denying the chair order means anything was printed nowhere | **PLACED** — `app.py` only; no served chair surface |
| `#403` a recorded share had rotted standing still (63% -> 28.6%) | **CORRECTED** — share replaced by the absolute |
| `#404` round 6 retired; a dead round was holding `#382` open | **RETIRED** |
| `#382`/`#405` the duplicate quiet fixture | **COLLAPSED** — one home at `seats/seat11.json` |
| `#406` `#348` undercounted; nothing tested the credential layer | **GUARDED** — drift now fails by name |
| `#341` grading currency | ruled; **conversion unbuilt, 2 owner rulings open** |
| `#348` provider tables in `app.py` — **NINE, not three** | **CLOSED at `#407`** — all nine derive from the registry |
| `#408` the fifth room, scoped from the producer's inputs | **MEASURED** — 4 of 6 probes already on disk |
| `#409` **THE FIFTH ROOM** | **BUILT AND SERVED** — all five rooms, `UNBUILT_ROOMS` empty |
| `#410` the sync stopped discarding the players payload | **CLOSED** — the audit answers that row now |
| the five rooms | **Roster, Matchup, League and Draft Room SERVED.** Import Audit unbuilt |
| the owner's four-part rule | **ALL FOUR SERVED** at `#385`. What remains is breadth |
| the passphrase gate into `app.py` | **CANCELLED** by the owner — ease over security |
| delete-local-data | deliberately disabled; needs the owner present |

### `#377` IS A STANDING FAILURE — report it, never call a suite green

`test_a_planted_claim_carries_far_less_weight_than_any_structured_source` fails on every run.
**PRE-EXISTING**, proven by checking out `14395e4` — the commit before any of this session's
work — where it fails identically. It is DELIBERATELY NOT FIXED.

**THE NUMBER IN THE FAILURE MESSAGE MOVES, AND THAT IS THE DIAGNOSIS (`#415`).** It printed
`0.25 not less than 0.19643085845414027` on 2026-12-08 and
`0.25 not less than 0.18540604151287668` on 2026-12-13. Nothing changed in between: the second
operand is KeepTradeCut's composite weight, `0.7 * 0.5 ** (days / 60)`, and `days` is the age of
a baseline file dated 2026-08-20. So **do not treat a changed number as a new failure.**

`#377` diagnosed this as weights being renormalized across however many sources cover a
dynamically-chosen player. **`#415` measured that and it is wrong** — a source's weight is
`base * recency * pool_factor`, is identical across players covered by 1, 2, 3 or 4 sources, and
reads nothing about the component list. The real mechanism is that
`bot_research.add_finding` stamps `datetime.now()`, so a planted claim is always fresh while the
structured baseline decays. The separation was 28x on fresh data, hit the test's 10x threshold
at **89.13 days**, is **7.4x** today, and reaches 1x at about a year.

**So the test is RIGHT and must not be repaired.** It is reporting a real erosion of a
safety property. Refreshing the baseline (`#413`) is the remedy; deciding how a research claim
should decay is a valuation change and the owner's call. In particular, do NOT date the planted
claim to the baseline's era — recency would cancel from both sides and the test would pass
everywhere by hiding exactly the property at issue.

So the honest reading of a suite result here is **"one failure, and it is `#377`"**. A run with
two failures is a regression; a run with none means either someone fixed it and owes an entry,
**or the baseline was refreshed** — which is a legitimate green and worth saying out loud.

### A FRESH CONTAINER IS UNDER-PROVISIONED

`pip install -r requirements.txt` before trusting any suite result on a new machine — without
it, 2 tests fail on missing `streamlit` and 20 browser tests skip.

## THE NEXT ACTIONS, IN THIS ORDER — the order is load-bearing

Items 1–5 of the previous list are all done; what follows is what they unlocked.

1. ~~**THE FIFTH ROOM — IMPORT AUDIT.**~~ **BUILT AND SERVED** (`#409`). All five rooms are
   served and `UNBUILT_ROOMS` is empty for the first time. It asks a DIFFERENT question from
   `app.py`'s room of that name, which runs six live network probes: the served one reports
   what the last import brought back, off the snapshot, with every gap naming its reason.
   `#408` is the measurement that made that the obvious shape.

   `#410` then closed the gap `#409` had to print on the page: `sync_league` records a summary
   of the players payload it was already handed, so the room answers the player-database row
   instead of explaining why it cannot. An OLD snapshot still cannot, and says so differently —
   "re-sync and it will be here" rather than "the sync ignores it", which `#410` made false.

2. ~~**THE SECOND ROOM.**~~ **DONE** `#383`. `#381` built the pattern and the gates that make a room safe to add:
   `head(title, extra_css)` ships a room's own sheet, `assert_sheet_ships` proves it arrived,
   `assert_no_class_is_already_claimed` fails the build on a name the shared sheet owns, and
   `SERVED_ROOMS`/`UNBUILT_ROOMS` partition the nav so a tab and its route cannot drift.
   **Read `#381`'s entry before starting one** — four of its defects passed every green gate
   and were found only by rendering the page.
   Which room is the owner's call. **Matchup** is the one his standing rule points at, because
   "other valid options, at what cost" is a COMPARISON and a matchup is where a comparison
   lives; the Roster room deliberately does not attempt it.
3. **`page_contract` BEFORE THE RENDER, NOT AFTER.** `#381`'s most useful half hour: the
   ratchet showed `starters` was written by the fixtures and not by the live producer, so the
   room would have worked on every mockup and shown zero on every real league. Run
   `python3 page_contract.py --check` with the new builder in `READERS` before writing markup.
4. **`#382` IS CLOSED** (`#405`). `quiet_fixture.json` is deleted; the quiet fixture has one
   home at `ui_explore/seats/seat11.json` and its guard now watches for the duplicate coming
   BACK rather than comparing a pair. Nothing is owed here. Kept in this list only so the next
   reader does not re-derive the chain: `#404` retired round 6, which freed `#405` to collapse.

5. **`#348` IS CLOSED** (`#407`). All NINE provider-hardcoded regions in `app.py` -- not the
   three it recorded, nor the five `#406` found -- now derive from the provider registry, which
   gained `env_var`, `credential_aliases` and `key_prefix`. Registering Kimi K2 or Grok is one
   `providers.register(...)` call. The render trace is byte-identical across all six passes,
   with one region the replay cannot reach (the paste-credentials branch), noted at `#407`.

6. ~~**SERVE DATA UPLOADS.**~~ **BUILT AND SERVED** (`#412`). `/upload` and `/external-source`
   are live on the landing page's data panel — NOT a sixth room, because `tribal_glyphs.GLYPHS`
   has exactly five keys and both `glyph()` and `assert_legible_sizes` fail on a sixth, which
   makes a new room an art commission rather than a wiring job. Both routes consume `#411`'s
   producer, so Streamlit and the server cannot disagree about where a file belongs. A HELD file
   is reported with its reason and left staged; this server does not ask a Moderator and says so
   on the page.

   **STILL OPEN from this port:** a held file on the Streamlit side lives in
   `st.session_state["pending_uploads"]`, so it does not survive an `app.py` restart, and the
   served side leaves it in `data/projections/_staging` with no record of why. Neither is
   widened by `#412`; decide whether held files want a real store before the Prytaneum port
   makes resolving them possible on the server.

7. **`#413` FOUR SOURCES PRICE EVERY PLAYER AND NO SURFACE REPORTS THEIR AGE.** Scoped and
   measured 2026-12-13, not built. `freshness.build_freshness_manifest` is the one home for "how
   old is each source"; it emits six rows and omits every external valuation source. Those
   sources are pricing right now:

   | source | file | as of | days | weight | recency | effective |
   |---|---|---|---|---|---|---|
   | dynastyprocess | players.csv | 2026-08-14 | 121 | 1.0 | 0.2471 | 0.2471 |
   | fantasypros | dynasty_ppr_rankings.csv | 2026-08-20 | 115 | 1.0 | 0.2649 | 0.2649 |
   | keeptradecut | dynasty_superflex_halfppr.csv | 2026-08-20 | 115 | 0.7 | 0.2649 | 0.1854 |
   | *draftsharks, which DOES have a row* | | 2026-08-25 | 110 | 1.3 | 0.2806 | 0.3648 |

   The page tells the owner Draft Sharks is 110 days old and says nothing about the three
   sources that make up the rest of the composite — which are 5 to 11 days OLDER.
   **`#415` makes this urgent**: that staleness is what fails `#377`, and it keeps worsening.

   Row set = exactly `data_merger.external_upload_targets()`'s three. The other four loaded
   files move nothing in the composite and must NOT get a row (a freshness row implies the age
   has a consequence). Two are excluded by `_EXTERNAL_PERCENTILE_RULES`'s own comment; the two
   IDP ones are excluded by `data/baseline/external/espn/ATTRIBUTION.md` — "never read as a
   dynasty valuation" — which is why they looked like a gap and are not one.

   Build it as `data_merger.external_freshness_entries(now=None)`, following
   `sleeper_client.players_freshness_entry`'s precedent: the module that owns the data owns its
   row, shape `(label, as_of|None, days|None)`, absent carries its reason after an em dash
   (`front_page.split_reason` parses it back out), unconditional rows per the `#118` trend, and
   **it takes `now`** so the test can pin the clock. Also collapse `app.py`'s TWO copies of the
   source-label map (`app.py:3278`, three entries; `app.py:3496`, five) — the `#411` family.

   Downstream, measured not assumed: `compose_unsynced` grades on the oldest source, so
   `worst_days` moves 115 → 121 and the grade stays "Stale" (110, 115 and 121 are all Stale).
   No verdict changes on that commit. It DOES force recapturing two fixtures — see `#414`.

8. **`#414` A FROZEN PAGE STATES AN AGE AND NEVER SAYS WHEN IT MEASURED IT.** Scoped 2026-12-13,
   not built. For any fixture row carrying both `as_of` and `days`, `as_of + days` is the date
   the pair implies "today" was. Exactly two tracked fixtures carry such pairs:

       ui_explore/empty_fixture.json           implies 2026-11-04 (= its own commit e454460)
       ui_explore/round7/landing_fixture.json  implies 2026-11-08 (= the round7 build 37cbea3)

   Both implied dates match those files' git dates exactly, so the mechanism is arithmetic, not
   a guess. `empty_fixture` is 39 days stale and **crossed a grade band**: regenerated today it
   reads 110d/115d/"Stale" where it says 71d/76d/"Aging". `ui_explore/round3/front_empty.html`
   renders those stale figures and carries **no build date anywhere**.

   NOTHING FAILED, and cannot: `test_front_pages_match_their_builders` asserts the page matches
   what its builder produces FROM that fixture, so the two stale artifacts agree and the
   consistency test is green. Two artifacts rotting together is what a consistency test cannot
   see. `test_front_page.py` is fine — it tests `compose_unsynced` on synthetic rows.

   NOT AFFECTED: the live server, which derives chrome in both landing branches (`#363`, `#370`
   are this same family already fixed). No live page shows a stale grade — say so when writing
   the entry, or it reads as an app defect and is not one.
   NOT IN THIS CLASS, with reasons: `audit_fixture.age_seconds=540.05` and
   `draft_fixture.picks_age_seconds=100.35` (minute-scale, express no grade, "9 minutes old"
   stays coherent); `players.N.age` (a player's age in years); `evidence/**/mean_age`.

   REPAIR, chosen after rejecting three others. Recapturing rots again tomorrow. A recency bound
   is a hand-picked constant (`#56`). Retiring round3 was MEASURED AND REJECTED — round6 had 0
   imports and 0 path loads, round3 has five live references and `#334` moved its composition
   into production. So: **a frozen page may state an age only if it also states when that age
   was measured** — "71d, measured 2026-11-04" is permanently true and historical rather than
   false. The as-of dates already on the page stay; they are facts. The gate is derivable: for
   every row of `test_front_pages_match_their_builders.PAGES`, a page displaying an age must
   display its fixture's implied capture date. No constant, no threshold, no upkeep.

   SECOND DEFECT, SAME FILE: `ui_explore/capture_empty_fixture.py` `main()` uses `have` and
   `on_sync` at lines 50-55 and binds neither (they are `fx["have"]`/`fx["on_sync"]`; not module
   globals). AST-verified and reproduced by running it to a scratchpad path: it writes the
   fixture, prints state and grade, then raises `NameError` and exits 1. **A generator that
   crashes every run is plausibly why the fixture was never recaptured.** Its docstring is stale
   too ("the manifest returns four rows"; "76 days is Aging"). This is why `#414` must land
   before `#413`: `#413` forces a recapture that currently cannot complete.

9. **THE OTHER HALF OF `#401` IS AN ART COMMISSION, NOT A WIRING JOB.** The owner asked whether
   Home and the section heads should follow the rooms to tribal glyphs. Measured before
   answering: `tribal_glyphs.GLYPHS` holds **5** marks, one per room, and `build_landing.ICONS`
   holds **13** distinct stroked symbols (archive, chart, check, crown, disk, gear, layers,
   link, plus, refresh, search, swap, user). Converting the rest means DRAWING thirteen new
   tribal marks, which is not something a session should invent on the owner's behalf. Left
   unconverted for that reason, and the nav bar does carry two systems meanwhile -- recorded at
   `#401` and visible in the module's own warning.

## LATER — RECORDED, NOT URGENT

- **`assert_no_class_is_already_claimed` has FIVE copies with FIVE distinct behaviours**, one per
  round7 page builder (`build_audit`, `build_draft`, `build_league`, `build_matchup`,
  `build_roster`). Compared with docstrings stripped, no two are the same: `build_audit`'s --
  which I wrote at `#409` -- is lowercase-only and does not strip CSS comments, while the other
  four match uppercase classes, strip comments, and also scan
  `design_system.position_pill_css_block() + root_css_block()`.

  **I suspected that made the audit page less protected, and MEASURED IT TO BE VACUOUS.** Those
  two design-system blocks define **zero** `.class` selectors -- they are custom-property and
  element rules -- so the extra check the other four perform currently finds nothing by
  construction. No page clashes today either: the audit sheet's classes are all `a`-prefixed
  (`aage`, `abody`, `adetail`, `agone`, `ahead`, `alist`, `aname`, `anocap`, `anone`, `anowhy`,
  `aok`, `apart`, `apip`, `arow`, `asub`, `aud`, `awhy`) and intersect neither the shared sheet
  nor the design system.

  So this is a `#126` tidy, not a defect: one guard, five spellings, differing in strictness for
  no reason anybody chose. Collapsing it to one home would make the strictest behaviour apply
  everywhere -- worth doing when a sixth page is built, not before.

From three cold audits run 2026-12-08. None of these block anything; they are here so they are
not rediscovered.

- **`sleeper_weekly_2024.json` is 38.4 MiB**, the single largest tracked file. It is tracked,
  gzips to 3.6 MiB, and is the ONLY large input outside `baseline_manifest.DECLARED_INPUT_DIRS`
  while its four siblings in `data/fixtures/` are already `.gz`. Moving it to
  `data/fixtures/weekly_stats_2024.json.gz` recovers **34.8 MiB** AND brings it under the
  ratchet. Two path edits in `evidence/w18_instrument/` — and NEITHER PROBE IS COVERED BY A
  TEST, so the only verification available is running both before and after. Not deletable —
  those two probes read it.
  This bullet said **"63% of the tree"** until `#403` re-measured it at **28.6%** of tracked
  bytes. The file has not changed since it was written — one blob, never revised — so what
  moved was the denominator. A share is a claim about everything else, wearing the costume of a
  claim about one file; the absolute figure above cannot rot that way.
- **`ui_explore/round6/` is the only dead round.** No module imports it, no test pins it, and
  `#345` already discharged it as an exploration whose surviving rulings were lifted into round
  7. Retire the six built pages and three builders; KEEP `BRIEF.md` and the three `NOTES.md`,
  which are the exploration's own record. Rounds 2, 3, 4, 5 and 7 are all live — round 5 in
  particular is a live dependency of round 7's builders.
- ~~The landing page prints its Connections and Data panels TWICE.~~ **DONE** `#378`.
- **The type scale has twelve sizes inside 2.4px** (12 → 14.4). Drift, not hierarchy.
- **The QB position pill measures 4.06:1** — the only sub-4.5 pair in the system, and now the
  instrument SAYS SO on every run (`#380`; it used to measure pills against bare `surface`, a
  ground their text does not sit on, and report "0 of 23 below the floor"). The repair is the
  OWNER'S: all three candidates cost something measured, and lightening QB drops its separation
  from WR below the adjacent-pair floor. The three options and their costs are tabled at `#380`.
- `sleeper_client.get_draft` claims a caller that does not exist; `roster_diagnostics`
  `AGE_TRAJECTORY_UNAVAILABLE_REASON` is read by nothing.
- Sleeper writes: official `v1` is read-only, no OAuth. An unofficial `sleeper.app/graphql`
  carries ~350 mutations with OPEN introspection, so a token-free schema inventory is possible.
  Recorded as a finding, NOT a direction.

## OPEN, WAITING ON THE OWNER

- **`record`** is computed every request, displayed nowhere, and sits in `EXPECTS["snapshot"]` —
  so its absence pads the red WIRED WRONG banner with a field nothing shows. Drop it from the
  contract, or display it?
- **`#341`** needs two sub-rulings: which weeks a season-points grade sums, and what a
  partial-coverage floor means in the new currency.
- **The bye guard is all-or-nothing** — ONE unpriced bench player refuses the whole profile.
  Needs the owner's real roster to know whether it reads "2 of 26" (loosen the guard) or
  "24 of 26" (fix pricing coverage).
- **delete-local-data** — irreversible, five local stores.
- **Sleeper writes.** Recorded as a finding, not a direction: the official `v1` API is read-only
  with no OAuth; an unofficial `sleeper.app/graphql` carries ~350 mutations with OPEN
  introspection. A read-only schema inventory costs nothing and needs no token. Not started.

## OWNER RULINGS — settled, do not re-litigate

1. **Expansions are POPOVERS**, not inline. "a popout or pop-over, not in-line."
2. **Record is OFF the front page.** The test is not "is it real?" but **"does it ask anything
   of me?"**
3. **`deck` is the in-league dashboard.** The owner prefers it and said so twice. The LANDING
   page is a different surface with a different shape — a list, one line per league. Confusing
   the two cost two rounds.
4. **Grading prices in points under the league's own rules**; trading keeps dynasty trade value.
   Two sub-rulings still OPEN and they are the owner's: which weeks a season-points grade sums,
   and what a partial-coverage floor means in the new currency.
5. **Restraint in INFORMATION, generosity in CRAFT.** Two passes were rejected for cutting the
   craft along with the information. The type scale must span ~12px to ~44px with real jumps;
   the FIGURE is the hero in mono.
6. The chop league eliminates the last-place team weekly, so each Monday is a gate. **The bye
   rung's magnitude ordering is the only one defensible** — risk ordering needs a last-place
   threshold the engine withholds the neighbours of.

## TRAPS THAT COST REAL TIME THIS SESSION

- **The tree is FROZEN from the moment a certifying suite launches until it returns.** Not just
  source: the register and design docs too, because tests read them. A COMMIT is safe (it moves
  the index, not working-tree files); an EDIT is not; **adding a NEW PATH to the index is not**,
  because `doc_index` and `prose_names` enumerate `git ls-files`. One run was voided this way.
- **Each builder has its OWN fixture.** `build_empty.py` defaults to `empty_fixture.json`.
  Handing it `front_fixture.json` silently rewrote the unsynced page's freshness grade — a
  699-byte corruption that `git status` showed only as ` M`. This happened TWICE (`#332`, then
  again this session). Read the diff, do not trust the rebuild.
- **`/usr/bin/python3`, never bare `python3`** — the other interpreter lacks numpy.
- **`build_landing.py` AND `build_dashboard.py` EACH EXIST IN BOTH round5 AND round7.** A plain
  `import build_landing` binds whichever directory is earlier on `sys.path`, which differs
  between a standalone run and `unittest discover`. `build_dashboard` has a paragraph about
  this; `server.py` has another; `#381` hit it anyway and added a third. **Load round-5 and
  round-7 modules by explicit path** (`importlib.util.spec_from_file_location`) — an import
  that resolves by path order cannot be reordered into a different meaning.
- **A WHOLE-CODEBASE SCANNER HAS NO SUBJECT, so no "which modules does this touch?" heuristic
  will ever select it.** `#386`: `#385` was validated on 40 targeted modules, all green, and the
  full suite failed on a 41st -- `test_quantity_readers`, which walks every production file.
  Nothing about the diff said it was in scope, because everything is. Same for
  `test_suite_reach`, `test_baseline_manifest`, `test_corpus_state`, `test_source_policy`,
  `test_three_derivations_of_one_number` and the eleven ratchets. **Targeted runs are for
  iterating; the full suite is what licenses a push, and this is why.**
- **A GATE MUST READ THE PAGE IT GUARDS.** `#381` wrote a full stylesheet, type-floor-checked
  it, variable-checked it — and `head()` never put it in the document. Every gate passed on
  text the page did not contain. Check that the sheet SHIPS, not only that it is well-formed.
- **Mutation panels go hollow.** Five caught this session: a verdict piped away by
  `tail -3 | head -2`; an identity check on a file a failed patch never wrote; a type-floor
  mutation anchored on a CSS rule two redesigns deleted; and a forbidden-phrase ban that could
  not tell an assertion from its denial. **Anchor mutations on injected probes, not on text a
  redesign can delete**, and always print the `OK`/`FAILED` line.
- **Suite budget: dated measurements in `.claude/skills/close-register-item/SKILL.md`.**
  Three taken 2026-12-08 on this container: 4703/1168.4s (`9da9f3a`), 4723/1158.0s (`0f8a126`),
  4734/1223.7s (`b0bf74b`). Size timeouts from the WORST total ever recorded, not the latest;
  two runs of the same tree differ by ~5%, and this container is faster than the one that
  produced the 1549.4s figure — which is exactly why the table keeps every measurement with
  its commit instead of one "current" number.

## IN FLIGHT

Nothing. Working tree clean, everything through `#382` committed and pushed.
