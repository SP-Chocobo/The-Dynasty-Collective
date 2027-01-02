# Session handoff — state and next actions

Orientation for a new session is `CLAUDE.md`. Reasoning is `POST_AUDIT_PLAN.md`, which WINS over
this file (`#292`/`#353`). **This file holds only STATE and NEXT ACTIONS** — the two things a
summary loses.

Derive the branch (`git rev-parse --abbrev-ref HEAD`); never read it out of a document.

## WHERE THINGS STAND — as of `#480`, 2026-12-31 (everything through `#480` pushed)

**READ `STATE_OF_AFFAIRS.md` FIRST IF YOU WANT THE PLAN.** It is the measured, waved answer to
"what is left before this is usable", written 2026-12-31, and it is where the ORDER of work now
lives. This file holds what that one deliberately does not: the standing failures, the traps,
the owner's settled rulings, and whatever a session left in flight. Where the two disagree about
what to do next, that one wins; where they disagree about a measurement, the register wins over
both (`#292`).

Since it was written: **`#479`** split "unpriced" from "unmeasured" at three surfaces, and
**`#477`** stopped a format-matched file's withheld price being overwritten from a file that
lost the format match (59 / 58 / 46 / 45 rows across the owner's four offensive formats). Both
were Wave 1 and both are pushed. **Wave 1 has two items left**, `#475` and the `.corrected`
rename, both small.

The web app works end to end: the triage page names each league, each row opens that league's
dashboard, each league is managed from its own row menu — **and ALL EIGHT in-league ROOMS are
now served**, so the nav is no longer a row of dead tabs. This line said FIVE until `#449`, four
days after `#444` made it seven, and SEVEN until `#497` added the Trade Calculator; the count is
DERIVED by a test now, which is why each of those was a red suite rather than a stale sentence.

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
| `#377` a planted-claim weight test | **GREEN** at `#473` — it was the standing failure for this repo's whole recorded history; cause corrected at `#415`, deadline computed at `#441`, cleared by `#472` + `#473` refreshing the two weakest sources. This cell read "STANDING FAILURE" for three days after it went green (`#480`) |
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
| `#397` **THE DRAFT ROOM** | **BUILT AND SERVED** — the fourth room |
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
| `#409` **THE FIFTH ROOM** | **BUILT AND SERVED** — `UNBUILT_ROOMS` empty from here |
| `#410` the sync stopped discarding the players payload | **CLOSED** — the audit answers that row now |
| the in-league rooms | **ALL EIGHT SERVED** — `#440`, `#444` and `#497` added the sixth, seventh and eighth. This row said "Import Audit unbuilt" while the `#409` row two lines up said the opposite (corrected 2026-12-17), then said "the five rooms" until `#449` and "seven" until `#497` |
| the owner's four-part rule | **ALL FOUR SERVED** at `#385`. **Breadth is DONE too** (`#409`) |
| the passphrase gate into `app.py` | **CANCELLED** by the owner — ease over security |
| delete-local-data | deliberately disabled; needs the owner present |
| `#416` **ROLES & ROUTING SERVED**, rule collapsed to one home | **DONE** — `render_trace` unchanged (868 calls) across the collapse |
| `#417` the panel named credentials by a spelling nothing accepts | **FIXED** — `env_var`, not `key_field` |
| key ENTRY in the server | **NOT PORTED, owner's ruling 2026-12-17.** Keys stay in the environment |
| the league DELETE in the server | **NOT PORTED, owner's ruling 2026-12-17.** Dry-run producer offered, unbuilt |
| `#418` `server.WRITES` named a function that writes nothing | **CORRECTED** — found by a mutation that SURVIVED |
| the second element of each `WRITES` value ("what it changes") | **AUDITED at `#419`** — three claims were wrong; four semantic ones confirmed by hand, not guarded |
| `#419` `/discover` reaches Sleeper and the docstring said only two routes do | **CORRECTED** — `REACHES_SLEEPER` is derived now |
| a standing probe that observes each route's write set in the suite | **UNBUILT** — would need every store redirected per route |
| `#420` "Streamlit still holds rooms the server lacks" — false in SIX homes since `#409` | **CORRECTED AND DERIVED** from `UNBUILT_ROOMS` |
| `CLAUDE.md`'s what-Streamlit-still-holds inventory | **CORRECTED at `#420`** — `#412` and `#416` had served two of its members |
| `#421` the chair panel clipped its own answer to "C…" | **FIXED** — 18th defect found only by rendering |
| geometry is now TESTED, not only looked at | `NoPageCLIPSAFactItChoseToShow` — 8 pages, clips only where a box clips |
| `#422` a PRESEASON snapshot painted WIRED WRONG on every page | **FIXED** — `record` is out of `EXPECTS`; the absence carries its reason |
| `#423` `page_contract` tolerated a key and never said why | **FIXED** — `written_never_read` is `{key: why}`; `--write` cannot bless one |
| `#424` a STARTUP league added before its draft painted WIRED WRONG | **FIXED** — a list returned empty is no longer a list that failed to arrive |
| an unresolved owner reports SIX failures for ONE cause | **MEASURED, NOT CHANGED** (`#424`) — noisy, not false; collapsing them touches every surface |
| `#425` the suite budget, re-measured | **6 full suites in one session**: 283→338ms per test on +0.6% tests; the container was REPLACED mid-session |
| `#426` six reasons render as fragments (58 terminated vs 6 bare) | **MEASURED AND REJECTED** — the fix was built and reverted; 3 guards refuse it, and the premise for it was false |
| `#427` a fixture's "WORD FOR WORD" copy was held to nothing | **GUARDED** — reword the live reason and the committed page now fails |
| `#428` on a PHONE every absence loses its reason (31 of them) | **MEASURED** — and its diagnosis of the blocker was wrong; see `#429` |
| `#429` the reason is reachable by thumb | **SHIPPED** (owner's call) — tap to reveal, scoped to `:focus` inside `hover:none`; desktop untouched |
| `#430` the dashboard scrolled sideways on a phone | **FIXED** — `1fr` -> `minmax(0,1fr)`; sideways scroll 2/14 -> 0/14 |
| `#431` a HELD upload is reported once and then is only bytes on disk | **BUILT** — `upload_routing.staged_rows` re-derives each reason from the file; the landing panel renders nothing when staging is empty |
| `#432` a value derived at IMPORT TIME does not follow a redirect of its parent | **FIXED** — 13 sites in 5 modules; one redirect now reaches everything under it, and a derived scanner keeps it that way |
| `#433` a guard with two callers, used by one of them | **FIXED** — `app.py` staged uploads itself, without `stage`'s basename reduction; four hostile names escaped, four lines became one |
| `#434` six failures for one cause, and three named the wrong cause | **FIXED** — `Field.because` separates a problem from its fallout; the banner places `Report.verdict` instead of a second copy of it |
| `#435` one sentence, two dash styles | **FIXED** — `#434`'s own banner; twelve gates, a fast tier and a 5,079-test suite all passed over it, and rendering the page caught it |
| `#436` the Matchup footnote stated two coverage numbers that were not the page's | **FIXED** — frozen literals under live counts, in three homes; plus a two-sided claim on the bye page and a buried headline there |
| `#437` the Draft Room spelled a count the engine owns and re-sorted a family it ordered | **FIXED** — "fifty-seven measured fields" is placed from the dataclass now, and the withheld family keeps its headline-first order |
| `#438` a room nothing can rate is not a room that is fine | **PARTLY BUILT** — the `None` branch now carries its reason and the capture's third copy of the walk is gone; measuring it corrected my reading, and the REAL finding (a room rated on headcount with nothing priced looks identical to a fully-priced one) is recorded, not built |
| `#439` a verdict arrived without what it was made on | **FIXED** — a rating made on headcount says so, with how much of the room is priced; and a refactor of mine that had quietly blinded `page_contract` to three reads is undone and ratcheted |
| `#440` the sixth room — the Decision Log, served | **BUILT** — the column list and newest-first lifted out of `app.py` (two homes for the ordering, in one expander); `dissent` reaches a live surface for the first time |
| `#441` the standing failure had a deadline nobody had computed | **MEASURED**, and `#473` then cleared it — `#377` was genuinely owner-gated (fresh exports clear it, verified), binds at **89.1 days** on KeepTradeCut, and the exports are 123–129 days old; the failure now says so |
| `#450` a slot that is not a position — the placeholder override | **BUILT** — and its headline figure was **CORRECTED by `#451b`**: "18 kickers in the top 40" was this item's own probe passing season projections on the WEEKLY basis (17x at every position Draft Sharks does not project). On production inputs no kicker is in the top 40 and the best is row 46 of 1912. The defect was real; the magnitude was not |
| `#451` / `#451a2` the rookie-pick queue as a priced asset | **BUILT** — `rookie_picks`: the Nth placeholder taken IS the Nth pick, priced at its own slot, every price naming its bank and date, the draft class stated as an inference because the chart names none |
| `#451b` the placeholder names a POSITION, and the queue reaches a surface | **BUILT** — the override picks from the league's own `roster_positions`; `placeholder_queue` joins slot + count + price + where it sits among named players; the League room places it. **Putting the pick on the draft board was built, measured and REFUSED** — see the entry |
| `#451c` a SECOND ordering, on the one scale a pick can appear on | **BUILT** — the owner ruled for it on 2026-12-26. The Draft Room re-ranks its own top candidates on the trade-value chart with the pick among them, and **counts the flips**: measured at 33 of 66 pairs in opposite order, so it is a second opinion and not the board restated. Closed a unit hazard on the way — `merge_player` and `pick_value` are two different charts |
| `#451d` a roster holds the 1.04, the 2.01 and the 3.07, not three kickers | **BUILT** — `placeholder_selections` is one walk with two cuts (`#126`); the Roster room suppresses the position's group and lists the picks with what each stands in for, their total, and four absences kept apart by name. Three defects found by rendering, two of them rules this session had just written |
| `#452` the Draft Room cost 9s a load and half was overhead | **BUILT** — `score_row` on plain dicts and a one-entry memo on the player-database fingerprint. **2.9x a board, 2.1x a request** (8.79s → 4.14s), boards verified byte-identical field by field against a baseline captured at `099f589`. Corrected `CLAUDE.md:84`'s "~2s warm", wrong by 4x. The mutation arm that SURVIVED is the one worth reading: `==` for `is` keeps every answer correct and destroys the only reason the cache exists |
| `#461` the falloff is slower than a shallow league's, and the pressure is positional | **MEASURED** — the owner mocked the spring 2027 league and said *"holy crap does value fall off fast"*. Measured against a 12T/7-starter control in one process on one universe: **per round the deep league falls off SLOWER** (81.7% of round-1 surplus still there in round 2, against 62.8%; the control is exhausted by round 7, this one runs to ~19). What the mock surfaced is that the absolute top is bigger — 178 pts over replacement against 116. **315 above replacement for 320 starting slots.** RB is the leverage position by a distance (+316.6 top surplus, replacement only 96.7); ten defensive slots carry about a fifth of the leverage of ten offensive ones. `#450`'s IDP gap and an ASSUMED rulebook are why those three rows are the softest. **AND `#474` REPLACED ONE OF THOSE TWO INPUTS, SO THE DEFENSIVE FIGURE IS NOW STALE** — "about a fifth of the leverage" was measured when IDP carried NO point projection at all and priced on a 0-100 trade scale `draft_room`'s own docstring calls mostly "a unit artifact" in a heavy-IDP league. The Draft Sharks IDP export has since landed with `1yr. Proj` on 438 of 438 rows, taking IDP rows anchored on that fallback from 62 to 0 and onto a real points VOR. ~~**Re-run `run_falloff_probe.py` before quoting the defensive leverage figure**~~ — **DONE at `#486`, and the prediction was wrong.** The ratio barely moved: RB:DL went 4.78x → 4.58x, so "roughly five elite linemen" stands. What moved is the OFFENSIVE top (178 → 201.2) and the falloff (81.7% → 87.1% surviving to round 2), with the control unchanged to the decimal on both — `#476`'s 147 restored offensive players is the candidate with a mechanism. The IDP half has NO control, so its stability is a reading rather than a measurement, and DB falling 10% while DL rose 4.5% is NOT explained. The ASSUMED rulebook is still assumed. `run_falloff_probe.py` is the harness, with `--scoring` for the day the real settings are known. **The first pass read `replacement_level_capped` as points — it is a BOOLEAN**, and a cross-check (`points - bpa` must equal the spy's level) now runs every invocation |
| `#460` the lineup check could not see an empty slot | **FIXED** — `#459` swept the submitted starters and walked past the one problem in it that is CERTAIN. Sleeper writes `"0"` for an unfilled slot, `players_db.get("0")` is `{}`, and with no projection line either it fell out of the sweep entirely. It is the TOP of the ladder now — the only tier there that is not a probability. **It came out of the retirement work**: `#458` flagged `lineup_readiness` as a collapse candidate, and its one unserved fact ("are the starting slots filled") turned out to be inexpressible in the check built one item earlier. The slot is NAMED from the league's own lineup shape, says why when it cannot be, and carries its own `key` — the signature read `player_id`, `None` for every empty slot, so accepting one would have accepted them all. Mutation 11/11; three first-pass survivors were another vacuous test of mine, unguarded slot labels, and a cost cell nothing read |
| `#459` the check `VOICE.md` named and nobody built | **BUILT** — `front_claims` ran three checks while the spec asked for five, and its own comment said `starters` was one of the two missing. The fact was never missing: `players_db` carries **494 of 6,594** injury statuses and **no served page contained the word**. The owner ruled mid-build that Doubtful and Questionable carry *"appropriate levels of caution"* and that a measured zero projection is *"worth an eye"* — so it is GRADED, and the measurement decided the shape: 25 of 27 designations in the capture are game-time calls and only **2 of 12** seats carry anything worse, so one rung would have led the band with "4 starters need a look" on ten clean rosters. Two rungs: `lineup` above `bye`, `watch` at the BOTTOM. This reverses a standing rule (`"questionable"` was a forbidden word) and the supersession is recorded. **Three latent defects made reachable**: accepting a call DELETED its card on a full band (`#447`); four hand-written copies of one key map (`#126`); an empty basis claiming "measured". Plus one of my own from `#455`. Mutation 15/15 — three first-pass survivors were a vacuous test, a producer no test consumed, and an arm that never ran |
| `#458` the retirement inventory was room-shaped, and every room is served | **MEASURED, and the measure is now a ratchet** — `UNBUILT_ROOMS` has been empty since `#409`, so the half of `CLAUDE.md` that DERIVES reported the retirement finished while **12 first-party modules / 3,760 lines** were reachable only by starting Streamlit. Six of them are capabilities the file never named. **And the module measure is blind to the biggest one**: ~5,900 of `app.py`'s 7,371 lines are top-level script, and the MOCK DRAFT lives entirely there — `CLAUDE.md` listed `"change a previous pick"`, a CONTROL inside it, and never the mock draft. `retirement.py` is the one home; a test holds the declaration to the tree in BOTH directions. Two silent bugs in my own instrument corrected (a seed name-collision: 13/3,870 → 12/3,760; a grep missing `from X import`). Mutation 11/11 — both first-pass survivors were ONE defect of mine, a second mechanism for one job |
| `#457` the owner's concession was built into four layers and reachable from none | **FIXED** — `claim_standing.accept` takes a `note`, the record keeps it, the league page renders it, the route reads it off the form, and **no served form could send one**: every acceptance a real owner made stored `"note": ""`, while `dashboard_accepted.html` demonstrated a state nobody could reach. The owner's own ruling asked for it — *"some concession to the fact that you are deviating"*. **Three of the four layers had green tests since `#447`**; each POSTed a hand-written body, so the chain was never walked. The new ratchet derives the route's form keys from `server.py`'s AST and the names from every committed form, and asserts the difference is empty. No `maxlength` (`#56`), no `required` (`#187`). Mutation 11/11. Verified live against a third synthetic league built to raise a claim, because neither existing one does — which is why this flow had never run end to end |
| `#456` the page denied work it had done, under its own count of it | **FIXED** — the `/` row said "Nothing open. 2 checks — holes, depth clean; byes not measured" and the page it links to said **"Nothing was checked."** two lines under its own figure "2 of 3 checks ran". `all_clean` means "everything ran AND nothing fired" and the page branched TWO ways on it (`#438`). False in 2 of 4 states, **exactly the two where work was done** — and both synthetic leagues sit in one. The verdict is classified once and placed four times; `build_landing.summary_sentence` had been right all along. Mutation 11 arms, 10 caught, 1 equivalent — one survivor was a real hole, one a COVERAGE gap (nothing in the fixtures ever *fired*) |
| `#455` the dashboard's unit caveat was 327 chars in a tooltip, x4 | **FIXED** — a unit is not a FINDING, so it is stated once whatever the count: a sibling of `#453`'s rule, not an instance. Titled currency stamps **7 → 0**; each dashboard with value figures states the caveat once as prose; the quiet page states neither (`#366`). Rendering it found `#426`'s other half — the reason carried literal backticks and a source `--` beside the note's own em dash (`#435` verbatim), so `typeset()` now fixes both for BOTH note builders. Round5's pages verified byte-identical. Mutation 13/13 |
| `#454` the phone front door put its one action three screens down | **FIXED** — `#369`'s "answer first once the columns stack" was written as a FIXED order, right for the synced page and wrong for the empty one. On the served `/` with no leagues the username field was at **y=1977** of a 2382px page; it is at **y=343** now, desktop unchanged at 234. Mutation 6/6 — and the first arm, the defect itself, SURVIVED: the new gate asked the page which rail held its answer, so removing the class satisfied it. It derives that from the empty-state block now |
| `#453` a reason true of a SET was restated per cell | **BUILT** — `shared_reasons` decides which reasons are true of a set; the page places the notes (`#338`). Within-page repeats **13 → 7**, titled absences **56 → 39**, 17 cells covered by 6 notes. Collapsed `UNPRICED_REASON`'s two homes into `live_source` (`#126`), and fixed the phone blowout (390 → 1614px) with `min-width:0` — **a SEPARATE defect from the repetition, and my earlier claim that this item was its upstream fix was wrong.** Mutation 25/25; four survivors each bought a repair, including a gate that had stopped watching the cell it was written for |
| `#452b` a guard green only because `data/sleeper_snapshots/` was empty | **FIXED** — `#452`'s suite returned TWO failures, and the second was not `#452`'s doing (timestamps: `#451d` committed 10:53, the synthetic snapshots written 19:05). `writes_html` names `app.py` as a FACT on every page, so the guard's trigger fired always and was satisfied only by the empty-state branch. **The state the owner is permanently in had never been rendered by it once.** Trigger now subtracts the factual mention from its one home; the fixture renders BOTH snapshot states by patching `available_snapshots` instead of reading disk |
| `#462` the launcher promised ~2s for a 4.5-minute gate | **DONE** — 5 homes, 1 guard read 1; the owner found it setting the app up |
| `#463` a misplaced paren served 500 for every room of an undrafted league | **DONE** — found by pointing it at the owner's real Sleeper account for the first time |
| `#464` the engine was reasoning about half the league (6,594 of 12,229) | **DONE** — live `/players/nfl` first, capture as a STATED fallback; all 8 unknown ids on the owner's roster were defenders |
| `#465` the baseline was 132 days old; the provider's own rank column is a trap | **DONE** — 4 format files at 394 rows each, rank DERIVED from 3D Value; unpriced on the owner's roster 23 -> 5 |
| `#465b` the 1QB exports | **DONE** — removed the duplication and exposed a signed scale |
| `#465c` truncate at zero | **DONE** — the owner's call, after my "withhold" recommendation was measured WRONG (21 -> 25 failures) |
| `#465d` 22 failures, only 2 a defect | **DONE** — `_resolve` returned on a namespace rejection instead of falling through; the half-PPR claim had 3 homes |
| `#466` six more the targeted run could not see | **DONE** — nine hand-picked modules, six failures elsewhere; not one was a defect |
| `#467` README told the owner to run the retired interface | **DONE** — Setup is `start.bat` now, no venv, no API keys; NOT verified on Windows |
| `#468` the pre-draft false alarm on the owner's own league | **DONE** — five false claims, one cause: `starters: ['0'] * 20` read as a submitted lineup |
| `#469` + `#469b` one key, two vocabularies | **DONE** — every rung of every room printed `measured · measured`; and I hand-picked a CLASS to certify it |

### `#377` IS GREEN (`#473`) — AND THIS SECTION SAID THE OPPOSITE FOR THREE DAYS

> **CORRECTED 2026-12-31 (`#480`).** This heading read `#377` IS A STANDING FAILURE (`#473`) —
> "report it, never call a suite green" — and `#473` had already taken it green on 2026-12-28. Three full-green
> suites were certified against it in between while this file still told a reader a green suite
> was impossible. **That is the dangerous direction of a stale document**: every other rot
> recorded in this repo has a surface claiming something it cannot support, and this one trained
> the reader to DISMISS a real failure as the expected one. A suite that ends `OK` now means OK.
> The current tail reads `OK (skipped=3, expected failures=1)`, and that one expected failure is
> a `test_downstream_contracts` marker, not this.

What follows is the history, kept because the mechanism is worth having and because `#415`'s
correction of `#377`'s own diagnosis is the reasoning `#441` and `#473` were built on. **Read it
as closed.**

`test_a_planted_claim_carries_far_less_weight_than_any_structured_source` failed on every run
for this repo's entire recorded history. **PRE-EXISTING**, proven by checking out `14395e4` —
the commit before that session's work — where it failed identically. It was DELIBERATELY NOT
FIXED, and what eventually fixed it was the data, not the test: `#472`'s KeepTradeCut refresh
and then `#473`'s, because refreshing the weakest source promoted a different one to weakest.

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
at **89.13 days**, was **7.4x** on 2026-12-13 and is **7.1x** on 2026-12-17, and reaches 1x at about a year. The
figure moves every day the baseline is not refreshed; re-measure rather than quoting it.

**So the test is RIGHT and must not be repaired.** It is reporting a real erosion of a
safety property. Refreshing the baseline (`#413`) is the remedy; deciding how a research claim
should decay is a valuation change and the owner's call. In particular, do NOT date the planted
claim to the baseline's era — recency would cancel from both sides and the test would pass
everywhere by hiding exactly the property at issue.

So the honest reading of a suite result here WAS **"one failure, and it is `#377`"**; `#473`
ended that, and **a run with no failures is now simply a green run.**

**THIS PARAGRAPH PREDICTED ITS OWN RESOLUTION AND NOBODY CAME BACK TO IT.** It said a run with
none means "either someone fixed it and owes an entry, **or the baseline was refreshed** — which
is a legitimate green and worth saying out loud". The baseline WAS refreshed, at `#472` and
`#473`, by sessions that wrote the register entry and left this line standing. A document that
names the condition under which it expires, and then outlives it by three days, is the clearest
possible case for deriving a claim instead of writing it (`#420`) — and three sessions in
between certified a full green suite against a file telling them a green suite was impossible.

### A FRESH CONTAINER IS UNDER-PROVISIONED

`pip install -r requirements.txt` before trusting any suite result on a new machine — without
it, 2 tests fail on missing `streamlit` and 20 browser tests skip.

## THE NEXT ACTIONS — THE ORDER LIVES IN `STATE_OF_AFFAIRS.md` NOW (`#480`)

**THIS SECTION WAS A SECOND HOME FOR THE PLAN AND IT WENT STALE, WHICH IS THE WHOLE ARGUMENT.**
It is headed "in this order — the order is load-bearing", and on 2026-12-31 its first five
numbered items were all CLOSED: the fifth room (`#409`), the second room (`#383`), `#382`
(`#405`), `#348` (`#407`). A list of next actions whose first five entries are finished is not
a plan, it is an archive wearing a plan's heading, and a session following it literally would
have started by building a room that has been served for eighteen days.

`STATE_OF_AFFAIRS.md`'s waves are the plan. They are measured, they carry benchmarks, and they
were written for the owner rather than for a session. **Go there for what to do next.**

What follows is kept because each entry carries a REASON somebody earned, not because it is
outstanding. Read it as the pattern library it became -- `#381`'s gates, `page_contract` before
the render, the chain `#404` -> `#405` -> `#382` -- and check each claim's state against the
register before acting on it.

1. ~~**THE FIFTH ROOM — IMPORT AUDIT.**~~ **BUILT AND SERVED** (`#409`), which is when
   `UNBUILT_ROOMS` went empty for the first time. It asks a DIFFERENT question from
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

7. ~~**`#413` SOURCES PRICE EVERY PLAYER AND NO SURFACE REPORTS THEIR AGE.**~~ **FIXED.**
   `build_freshness_manifest` now carries a row for each of the three external sources that move
   the composite, via `DataMerger.external_freshness_entries(now=None)`. It is a METHOD because
   `freshness` may not import the data layer (its own docstring: `ItCanBeImportedWithoutTheUI`
   fails "if streamlit, app or even data_merger ends up loaded") and already holds a merger; it
   reads the LOADED frame rather than the disk, so a corrupt export reports absent, which is what
   it is to the composite.

   **WHAT IT NOW SHOWS, and why it mattered:** DynastyProcess 121d, FantasyPros 115d,
   KeepTradeCut 115d — all OLDER than the Draft Sharks row that was the only one visible.
   `worst_days` moved 115 → 121. **`#415` is the reason this was urgent**: that staleness is what
   WAS failing `#377`, and refreshing Draft Sharks alone would not have made the page read fresh.
   `#472` and `#473` refreshed KeepTradeCut and FantasyPros, which is what took it green.

   **THE REMEDY IS STILL THE OWNER'S.** Nothing here refreshes a source. The three exports are
   committed baselines dated 2026-08-14 and 2026-08-20, and `/external-source` (`#412`) is the
   route that replaces one — but the fresher CSV has to come from the owner's own accounts.
   **That happened: `#472` and `#473` refreshed KeepTradeCut and FantasyPros from the sites' own
   CSV downloads, and `#473` took `#377` green.** This paragraph said "until then `#377` keeps
   failing" and outlived `#473` by three days (`#480`). The erosion is real and will return as the new
   files age — the remedy is a refresh, and the page shows the age — but it is not failing now.

8. ~~**`#414` A FROZEN PAGE STATES AN AGE AND NEVER SAYS WHEN IT MEASURED IT.**~~ **FIXED**.
   `ui_explore/round3/front_empty.html` said 71d/76d/"Aging"; the same code over the same
   unchanged files says 110d/115d/"Stale". Both affected fixtures now carry `captured_on` and
   both pages state it, so an age is historical rather than false. The generator that crashed
   with a `NameError` before finishing — plausibly why nothing was recaptured since 2026-11-04 —
   completes. A derivable gate (`as_of + days` recovers the capture day) fails any page that
   states an age without saying when, and any stated date that disagrees with the ages it dates.

   **THE DISTINCTION TO PRESERVE:** `build_empty` renders a fixture ONLY, so a missing
   `captured_on` there is a DEFECT and the page says so; `build_landing` is also rendered live by
   the server, where a missing one correctly means "the ages are now". `live_chrome` does not set
   the key, so "absent = live" holds by construction. Do not collapse the two.

9. **THE OTHER HALF OF `#401` IS AN ART COMMISSION, NOT A WIRING JOB.** The owner asked whether
   Home and the section heads should follow the rooms to tribal glyphs. Measured before
   answering: `tribal_glyphs.GLYPHS` holds **5** marks, one per room, and `build_landing.ICONS`
   holds **13** distinct stroked symbols (archive, chart, check, crown, disk, gear, layers,
   link, plus, refresh, search, swap, user). Converting the rest means DRAWING thirteen new
   tribal marks, which is not something a session should invent on the owner's behalf. Left
   unconverted for that reason, and the nav bar does carry two systems meanwhile -- recorded at
   `#401` and visible in the module's own warning.

### WHAT IS LEFT IN STREAMLIT, MEASURED (2026-12-13, after `#412`)

Counted the way `#411` counted the upload sections, because that measurement is what stopped a
mis-scoped port twice. `code` is non-comment, non-blank lines; `LLM` counts lines touching
`llm_engine`, `api_key_for`, `IS_PROVIDER_CONFIGURED`, `load_role_*` or a spinner; `state` counts
`st.session_state`; `net` counts `sleeper_client`/`requests`/`urlopen`; `keys` counts `api_key`,
`PROVIDER_KEY_FIELD` or `.env`.

| section (app.py) | lines | code | LLM | state | net | keys |
|---|---|---|---|---|---|---|
| 🗂 Boards stored for this league | 119 | 83 | 0 | 3 | 0 | 0 |
| ⚙️ League Controls | 147 | 102 | 0 | 18 | 0 | 0 |
| 🔑 Connections & Models | 154 | 137 | 3 | 20 | 2 | 5 |
| 🤖 Roles & Routing | 309 | 218 | 7 | 11 | 0 | 4 | ← **ROUTING PORTED at `#416`**; see below |
| 🗣️ Debate (+ what changed) | 71 | 38 | 0 | 0 | 0 | 0 |
| The Prytaneum (+ full evidence) | 429 | 307 | 11 | 30 | 0 | 6 |
| ✏️ Change a previous pick | 836 | 549 | 6 | 51 | 1 | 6 |

READ FROM THE TABLE RATHER THAN FROM INTUITION:

- **Boards stored for this league is the cheapest port that exists**, and for a better reason
  than its 83 lines: **it is already a consumer.** It calls `draft_history_ui.league_history`,
  `record_summary` and `stored_candidate_rows`, so the `#411`-style lift is DONE — the server
  needs a page, not a producer. Zero LLM, zero network, zero keys, three session-state lines.
- **League Controls is next on size (102 lines, zero of everything hard) BUT IT CARRIES A
  DESTRUCTIVE DELETE**, and that half must not be ported casually. `delete_league_completely`
  sits behind a two-step confirm and purges five local stores with no in-app undo; HANDOFF's own
  table records that the server leaves it "deliberately disabled; needs the owner present". So
  the portable remainder is the FORMAT OVERRIDE and the REORDERING. Deleting a league from an
  HTTP request is the owner's call to make explicitly, and `#391` — where the League room erased
  a league over a field it never displayed — is why that is not pedantry.

  **THE FORMAT OVERRIDE IS DONE (`#442`), AND IT WAS NOT A PORT.** It was a DEFECT: `app.py` was
  the only importer of `league_format`, so the toggle reached no served room at all — the
  Matchup room priced a start/sit decision for Best Ball, which has none, and named an opponent
  for Chopped, which has none. Serving the control was the smaller half. **REORDERING IS WHAT
  IS LEFT HERE**, and the delete stays (owner's ruling).
- **Roles & Routing: the ROUTING half is ported (`#416`), the row above is its PRE-port
  measurement.** What moved was the rule, not the panel: which of three independence captions
  applies, whether naming the dealt chairs informs, and which chairs count as dealt — now
  `bot_config.routing_table`, placed by both consumers. What is still Streamlit-only here is
  the per-chair MODEL CANDIDATE LIST, which is a live per-provider lookup `app.py` performs and
  never persists; `routing_table` reports that absence with its reason (`model_basis`) rather
  than offering an empty picker (`#187`). Its 4 `keys` lines are the ones that stay: the owner
  ruled on 2026-12-17 that key entry remains in the environment.
- **The Prytaneum cannot go first.** Its 11 LLM lines and 6 key lines need Connections & Models
  (keys) and Roles & Routing (which model answers for which chair) in place — 355 lines of code
  between them — and a debate is a minutes-long multi-provider call, which is the same shape
  problem that made a live Import Audit wrong for a stateless GET (`#408`).
- **Change a previous pick is the largest single thing left** at 549 lines of code and 51
  session-state lines. Its size is the finding: a port is a lift of whatever decides a pick
  correction, not a re-render.
- **The Debate expander's 0 LLM lines are not a mistake** — the debate itself runs in The
  Prytaneum; that expander is the surface around it.

THE PATTERN THAT KEEPS PAYING: every one of these ports is a `#411`, i.e. a lift of a decision out
of a render path into a producer, with the Streamlit page left as a consumer until it is deleted.
Do not write a second implementation for the server (`CLAUDE.md`, "How to run it").

### THE TWELVE GATES ARE THE QUICK ONES, NOT ALL OF THEM (checked 2026-12-13, no defect)

`CLAUDE.md` names TWELVE gates to run with `--check`. A scan for modules carrying a `--check`
flag finds SIXTEEN, and the four extras call themselves gates in their own docstrings:

    assertion_execution   "fail if the set grew" -- which tests RUN without executing an assertion
    baseline_manifest     "#113 / §19.4: the suite's input set, declared instead of discovered"
    engine_baseline       "GATE B: what the frozen engine ANSWERS"
    fact_exposure         "Gate C of the post-freeze roadmap" -- what crosses to a model provider

**This was checked as a possible repeat of `#402`** (where CLAUDE.md said ELEVEN, omitted
`render_trace`, and a session was failed by a gate it had never heard of). **It is not one.**
`baseline_manifest`, `engine_baseline` and `fact_exposure` each have their own test module, so
the FULL SUITE covers them; `assertion_execution` is reached by
`test_instruments_check_rather_than_count`. And two of them are far too slow for a pre-commit
list — `assertion_execution --check` did not finish in 120s because it must EXECUTE tests to see
which assertions run, and `engine_baseline --check` re-takes an engine capture.

So the twelve are the gates you can afford to run while iterating, and the suite is what catches
the rest. That is a correct division and nothing needs changing. Recorded only so the next
session does not re-investigate it, and because `CLAUDE.md` does not currently SAY the twelve are
the quick subset — a reader can reasonably take them for the whole set, which is how `#402`
happened in the other direction.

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

Nothing. Working tree clean, everything through `#469b` pushed.

### WHAT THIS SESSION LEFT OPEN — three items, each with its measurement

1. **`stamp_kind` has two implementations and the page uses the copy** (`#469`'s second
   finding, recorded not fixed). `ui_explore/round5/build_dashboard.py` reads
   `fp.stamp_kind(raw) if hasattr(fp, "stamp_kind")` and falls back to an inline
   re-implementation. **`front_page.stamp_kind` does not exist**, so the `hasattr` is always
   False and the copy is the only branch that ever runs — while `build_front.py:72` says the
   rule is "Re-exported from its one home (`#334`)". They agree today, which is exactly the
   state in which a second copy drifts unnoticed.

2. **`HEALTH_DISCOUNT_RATE` has no `Questionable` key at all** (`#466`), so 99 of the 149
   Questionable players on the owner's board price as if healthy. It holds `IR -0.235`,
   `PUP -0.235`, `Out -0.059` and `Doubtful -0.029` — a graded ladder with one rung missing.
   The owner ruled on 2026-12-27 that doubtful and questionable "should hold appropriate levels
   of caution as well in **flagging**", and `#459` served the flagging half, which is what was
   asked for. A PRICING rate is a magnitude nobody has argued for (`#56`). **OWNER QUESTION.**

3. **The threshold band lost its stability basin** (`#465d`). `QB_STARTABLE_FLOOR_FRACTION`'s
   0.45–0.60 plateau is gone — every 0.05 now costs about one quarterback, because the
   projection curve around the startable boundary is a smooth ramp where it used to have a
   cliff. The arithmetic invariant is still asserted; whether 0.5 is still the right constant
   is a decision, not a test. **OWNER/ENGINE QUESTION.**

### THE REFRESH RULING: THE LIVE HALF IS BUILT (`#470`)

`refresh_draft_state` + `/refresh-draft` + a button in the Draft Room header. Measured on the
owner's own league: **0.61s**, 48 picks, 12 rosters, and all 14 valuation-bearing keys
byte-identical -- the separation is an ALLOWLIST (`sleeper_client.LIVE_REFRESH_KEYS`), so a key
added to the snapshot later is carried over by default rather than writable by default.

The verification half is `/resync`, which already existed. What is NOT built, with reasons: the
external valuation sources have **no fetcher** (they arrive by upload through
`/external-source`), and the startup staleness check needs a threshold for LEAGUE SNAPSHOTS
that nobody has argued for -- the 60-day half-life the ruling cites governs VALUATION SOURCES,
which is the half with no fetcher. `#56` forbids inventing one. **OWNER QUESTION.**

A FOURTH ITEM CAME OUT OF BUILDING IT, and it is already fixed: `_with_csrf` was injected only
by `landing`, so every POST form on a ROOM page went out without a token and was refused 403 --
including `#447`'s shipped "Reopen this call". What remains open is that **nothing checks a form
a builder emits still works once served**, which is how a button renders perfectly and does
nothing.


### WHAT `#452` LEFT OPEN — one thing, and it is a VALUATION question

**4.14s is still 4.14s, and the next step is not a performance decision.** The remaining hot
spot is `_records_with_normalized_nan`: 17 calls at 0.147s, one per opponent board, and it is
**not memoisable the way the fingerprint was** — it runs on each board's own results, which
differ per board by construction. Going below ~4s means building FEWER boards, and how many
boards survival needs is `#450`'s model, not a budget. Nobody has argued for a different one,
so this is recorded rather than attempted (`#56`: never invent a magnitude).

**BOTH BLOCKERS THAT PARAGRAPH LISTED ARE NOW CLOSED, AND ITS FIGURES WERE WRONG.** It named
the phone front door at y=1902 and the matchup tap-to-reveal at 1623px, "whose real fix is the
63-absences / 41-distinct-reasons repetition above it". `#453` closed the second and corrected
the count in the same pass -- the real figures are **56 absences across 24 distinct reasons**,
not 63/41, which was the SUM of each page's distinct reasons counted separately. `#454` closed
the first, and measured it at y=1977, not y=1902. Two stale numbers in one sentence, in the
file that exists to hold current state.

### WHAT `#451b` LEFT OPEN, AND WHY EACH IS A QUESTION RATHER THAN A DEFECT

1. ~~**The BOARD still does not show the queue.**~~ **CLOSED BY `#451c`**, on the owner's
   ruling of 2026-12-26. `#450`'s strip still stands — the placeholder slots come out before
   the board is priced, because re-adding them was built twice and measured and both forms are
   wrong (one row makes the position its own replacement level, the 1.01 at bpa **0.0**, row
   301 of 1862; the whole ladder gets the VOR right on a scale the board cannot read, bpa
   **81.0**, row 88 of 1925). What `#451c` added instead is a SECOND, clearly-labelled ordering
   on the chart's own scale, with the flips counted rather than asserted.
2. ~~**The ROSTER half is unbuilt.**~~ **BUILT BY `#451d`**, on the owner's choice of
   2026-12-26. `live_source.held_picks` joins the roster to the draft's take order and the
   Roster room places it; the ordinal follows the SELECTION, not the drafter, so a traded
   placeholder carries its pick. `rookie_picks.held_by` remains for a caller that has ordinals
   and no roster.
3. ~~**The chart is 12 slots deep and this league drafts 16 a round**~~ — **SETTLED BY THE
   OWNER on 2026-12-28, AND IT WAS NEVER A DATA GAP.** This said 1.13–1.16 "carry no price,
   with their reason". **Overall pick number is the key; `round.slot` is only a 12-team way of
   writing it.** 16-team `1.13` is the 13th pick overall, which is `2.01` on the chart. The
   league drafts **3 rookie rounds** (Sleeper's own `draft_rounds: 3`), so 16 x 3 = 48 picks —
   the same 48 a 12-team league takes in 4 rounds. Verified against `values-picks.csv`:
   **48 of 48 map, 12 to spare.** The arithmetic and the standing warning not to "fix" it by
   fetching fresher data are in `LIVE_DATA_ACCESS.md`.
