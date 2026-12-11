# Session handoff — state and next actions

Orientation for a new session is `CLAUDE.md`. Reasoning is `POST_AUDIT_PLAN.md`, which WINS over
this file (`#292`/`#353`). **This file holds only STATE and NEXT ACTIONS** — the two things a
summary loses.

Derive the branch (`git rev-parse --abbrev-ref HEAD`); never read it out of a document.

## WHERE THINGS STAND — as of `#396`, 2026-12-11

The web app works end to end: the triage page names each league, each row opens that league's
dashboard, each league is managed from its own row menu — **and THREE of the five in-league ROOMS are
now served**, so the nav is no longer five dead tabs.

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
| `#377` a planted-claim weight test | **STANDING FAILURE** — see below |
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
| `#341` grading currency | ruled; **conversion unbuilt, 2 owner rulings open** |
| `#348` three provider tables in `app.py` | **RECORDED, NOT FIXED** |
| the five rooms | **Roster, Matchup and League SERVED.** Draft Room, Import Audit unbuilt |
| the owner's four-part rule | **ALL FOUR SERVED** at `#385`. What remains is breadth |
| the passphrase gate into `app.py` | **CANCELLED** by the owner — ease over security |
| delete-local-data | deliberately disabled; needs the owner present |

### `#377` IS A STANDING FAILURE — report it, never call a suite green

`test_a_planted_claim_carries_far_less_weight_than_any_structured_source` fails on every run
with `AssertionError: 0.25 not less than 0.19643085845414027`. **PRE-EXISTING**, proven by
checking out `14395e4` — the commit before any of this session's work — where it fails
identically. Diagnosed in full at its register entry and DELIBERATELY NOT FIXED: both
defensible repairs change which property a safety-adjacent test measures, and choosing between
them under pressure to green one's own push is the move this repo forbids.

So the honest reading of a suite result here is **"one failure, and it is `#377`"**. A run with
two failures is a regression; a run with none means someone fixed it and owes an entry.

### A FRESH CONTAINER IS UNDER-PROVISIONED

`pip install -r requirements.txt` before trusting any suite result on a new machine — without
it, 2 tests fail on missing `streamlit` and 20 browser tests skip.

## THE NEXT ACTIONS, IN THIS ORDER — the order is load-bearing

Items 1–5 of the previous list are all done; what follows is what they unlocked.

1. **THE FOURTH ROOM.** Three are served; `#381`, `#383` and `#389` built the pattern and the
   gates. Two remain and they are not close in cost.

   **MEASURED, not guessed -- and the measurement reversed the first answer written here.**
   This file said "Import Audit is the cheaper". It is not, and the reason is architectural:

   | room | its producer | shape | reaches the network? |
   |---|---|---|---|
   | Draft Room | `compute_draft_board(merger, players_db, picks, my_roster_id, league)` | disk + snapshot | **no** |
   | Import Audit | `build_report(username, league_id, raw)` | **constructs a live `SleeperClient`, six probes** | **yes, every run** |

   **Every served GET room reads a snapshot off disk.** `server.py` reaches Sleeper only on its
   four POST routes. The Streamlit Import Audit is button-driven behind a spinner and keeps the
   result in session state, with a warning when the stored report is about a different league
   than the one selected -- none of which a stateless GET has. Porting it means either a
   long network probe inside a request handler, or **a different room with the same name**:
   auditing what the snapshot on disk CONTAINS rather than probing Sleeper live. The second is
   probably the better room and it is a design question, not a port.

   ~~**Draft Room is heavy but aligned.** `compute_draft_board` takes no client...~~
   **WRONG, AND CORRECTED AT `#395` -- true of the FUNCTION, false of the ROOM.** Its `picks`
   argument had nowhere on disk to come from: the snapshot carried no draft at all. `#395`
   captured it. The full engine-measurement fixture discipline still applies to the board
   itself (capture-backed universe, season projections, `set_league_format` before every
   format): read `.claude/skills/engine-measurement` before writing a line of it. It is also
   the room the owner's rule was originally written about, so it is worth doing slowly.

   **WHAT IS LEFT FOR THE ROOM, now that the data is on disk:** a board producer (NOT in
   `from_snapshot` -- every room shares that call and a board build would tax the three that
   make no draft claim), the `fx` keys that producer writes, `page_contract` run BEFORE any
   markup, and the page. The one non-negotiable on the page: it states when the picks were
   pulled, as a first-class claim. `app.py:5500` records a board that showed round 1 while the
   draft was in round 4, offering every drafted player as a candidate, because nothing said
   the picks were stale.

   **SCOPE A ROOM FROM ITS PRODUCER, AND THIS FILE GOT IT WRONG TWICE IN AN HOUR.** League was
   scoped here as "a pure render job with no producer work at all"; it needed a new producer, a
   new payload key with two absence branches, a three-way `#126` collapse -- and it still
   shipped `#391`. The correction was written into this very paragraph, and the next sentence
   then mis-scoped Import Audit by looking at what existed nearby instead of at what a surface
   would have to be handed. A room's cost is the PRODUCER's cost.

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
4. **ROUND 6's RETIREMENT** is now blocking a `#126` cleanup. `#382` guards the duplicate
   `quiet_fixture.json`/`seats/seat11.json` pair instead of collapsing it, because two of the
   file's five readers are round-6 builders queued for retirement. Settle round 6 and the
   collapse becomes a small diff.

## LATER — RECORDED, NOT URGENT

From three cold audits run 2026-12-08. None of these block anything; they are here so they are
not rediscovered.

- **`sleeper_weekly_2024.json` is 38.4 MB — 63% of the tree.** Verified: gzips to 3.87 MB, is
  tracked, and is the ONLY large input outside `baseline_manifest.DECLARED_INPUT_DIRS`, while
  its four siblings in `data/fixtures/` are already `.gz`. Moving it to
  `data/fixtures/weekly_stats_2024.json.gz` recovers 34.5 MB AND brings it under the ratchet.
  Two path edits in `evidence/w18_instrument/`. Not deletable — two probes read it.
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
