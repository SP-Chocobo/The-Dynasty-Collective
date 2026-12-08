# Session handoff — state and next actions

Orientation for a new session is `CLAUDE.md`. Reasoning is `POST_AUDIT_PLAN.md`, which WINS over
this file (`#292`/`#353`). **This file holds only STATE and NEXT ACTIONS** — the two things a
summary loses.

Derive the branch (`git rev-parse --abbrev-ref HEAD`); never read it out of a document.

## WHERE THINGS STAND — as of `#372`, 2026-12-08

The web app works end to end: triage page names each league, each row opens that league's
dashboard, each league is managed from its own row menu.

| item | state |
|---|---|
| `#357` milestone 1 — the read-only server | **BUILT AND IN USE.** `server.py`, 12 routes |
| `#358` asset repair (content-addressed images) | **SHIPPED** |
| `#362`–`#364` owner resolution, derived chrome, entry point | **CERTIFIED** 4624 OK |
| `#365`–`#367` leagues named + routed, nav honest, management wired | **CERTIFIED** 4652 OK |
| `#368`/`#369` absence reasons reach the reader; phone order | **CERTIFIED** 4666 OK |
| `#370` the front door reads its own disk | **CERTIFIED** 4670 OK |
| `#371` the second home of the `rosters[0]` fallback | **CERTIFIED** 4679 OK |
| `#372` the launcher started the wrong program | pushed `86ed713`, suite blocked on environment |
| `#341` grading currency | ruled; **conversion unbuilt, 2 owner rulings open** |
| `#348` three provider tables in `app.py` | **RECORDED, NOT FIXED** |
| `#351` two serialization defects | **RECORDED, NOT FIXED** (needs its own pass) |
| the passphrase gate into `app.py` | **CANCELLED** by the owner, 2026-12-08 — ease over security |
| the five rooms (Matchup, Roster, Draft Room, League, Import Audit) | **UNBUILT** in the server |
| delete-local-data | deliberately disabled; needs the owner present |

**NOT CERTIFIED HERE.** A fresh container lacks dependencies the previous one had: 3 tests fail
(2 on missing `streamlit`, 1 pre-existing at `14395e4`) and 20 browser tests skip. Run
`pip install -r requirements.txt` before trusting a suite result on a new machine.

## THE NEXT ACTIONS, IN THIS ORDER — the order is load-bearing

Each one unlocks or de-risks the next. Do not reorder without a reason.

1. ~~**`#373` THE DOCUMENTS THAT ONBOARD A RETURNING READER.**~~ **DONE** `cf196ae`. Cheapest multiplier in the list,
   because everything after it is done by someone who had to orient first — and the owner just
   lost a month to exactly this. Four verified defects:
   - `server.py:18` says **"THIS SERVER WRITES NOTHING… safe to run beside `app.py`"**. It has
     four POST routes. Four lines above, the same docstring warns that a second process "adds a
     SECOND WRITER to unsynchronised files". Both write `data/sleeper_snapshots/*_latest.json`
     through an atomic replace, so the risk is a LOST SYNC, not a torn file — but the sentence
     licensing the pair is false, and it cites `test_server.py`, which does not exist.
   - `POST_AUDIT_PLAN.md:21235` repeats the same claim and was never retracted.
   - `README.md` mentions `server.py` **zero times**; its only start command is the wrong one,
     and Setup sits at line 232 of 1000. Needs a 15-line `## Start here` above line 1.
   - `HANDOFF.md` — this file — was 18 items stale and said milestone 1 was unbuilt.

2. ~~**`#374` THE BYE LEDGER RENDERS BROKEN.**~~ **DONE** `3e27e1f`. Six CSS rules exist in `round5/build_dashboard.py`
   (lines 333, 341–349, 397–403) and are absent from round 7's `dash_css`, while round 7 imports
   round 5's MARKUP. Verified: round 5 declares `.bar`, `.chip i`, `.chip s`, `.pill`; round 7
   declares none of them, and `dashboard.html` emits 12 bars and 16 `<s>` elements. So bars are
   0×0 and transparent, every value renders struck through, 40% of the table is an empty column,
   and the worst week carries no mark. **This is the panel the owner singled out.** Six copied
   rules, scoped under `.dash`.

3. ~~**`#375`**~~ **DONE** `3e27e1f`. THE FIRST REAL SERVICE OF "OTHER VALID OPTIONS, AT WHAT COST".** Unlocked by 2: the
   `exp0` popover is where it goes, and it should render correctly first. `bye_profile.
   worst_week_detail` already carries six measured keys — `starters_out`, `players_out`,
   `bench_used`, `bench_value_used`, `lineup_value`, `value_lost` — and `front_claims.compose`
   lifts only the first. `exp0` currently shows a strict SUBSET of the panel below it, so this
   replaces dead content rather than adding a section. Print the keys verbatim; derive nothing
   (`#338`). The wording already exists in `round6/ledger/build_ledger.py:275-278`.
   It turns "this costs 95" into "this costs 95 **because nothing on your bench could play**".

4. ~~**`#376` THE ELEVENTH RATCHET**~~ **DONE** — `page_contract.py`, baselined at ZERO dead reads. page reads vs producer writes. Now that the instrument
   exists, lock the family closed. It compares every key a builder reads off `fx` against every
   key `from_snapshot` and `live_chrome` produce. It finds dead reads (`format`, read in two
   builders and produced by nothing) and produced-but-unread keys (`record`). Would have caught
   `#366` on the day it appeared.

5. **THE ROSTER ROOM** — first of the five. The data already exists in `fx["roster"]` as priced
   rows with byes and real names, so it is a render job, not an engine job.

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
- **The landing page prints its Connections and Data panels TWICE** — once in the always-open
  left rail and again inside the `pop-conn`/`pop-data` popovers. On a phone the last ~21% of the
  page repeats what two buttons above it already hold. This is the most direct violation of
  "clean dissemination over as much as you can fit" in the build. Pick one home.
- **The type scale has twelve sizes inside 2.4px** (12 → 14.4). Drift, not hierarchy.
- **The QB position pill measures 4.06:1** — the only sub-4.5 contrast pair in the system.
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
- **Mutation panels go hollow.** Five caught this session: a verdict piped away by
  `tail -3 | head -2`; an identity check on a file a failed patch never wrote; a type-floor
  mutation anchored on a CSS rule two redesigns deleted; and a forbidden-phrase ban that could
  not tell an assertion from its denial. **Anchor mutations on injected probes, not on text a
  redesign can delete**, and always print the `OK`/`FAILED` line.
- **Suite budget: 12 dated measurements in `.claude/skills/close-register-item/SKILL.md`.**
  Latest 4467 / 1549.4s. Size timeouts from the table's WORST total (1976.7s), not the latest;
  two runs of the same tree differ by ~5%.

## IN FLIGHT

- `standing` subagent, writing `ui_explore/round6/standing/`. Untracked on purpose.
- Nothing else. Working tree is otherwise clean and pushed.
