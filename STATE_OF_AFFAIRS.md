# State of affairs — the road to "done for my use"

**Measured 2026-12-31 04:40 UTC — which is 2026-12-30 23:40 US Eastern — at `28e801f`.**
An outside reader flagged this as future-dated against their own calendar, and they were right
to: the original line said "2026-12-31" with no zone, and the two dates disagree for five more
hours. A document whose second paragraph warns about stale status has no business being
ambiguous about when it was written. **Every date below is UTC.** Scope: what stands between today and *you* using this
comfortably, on your own leagues, by yourself. Accounts, other people, hosting and security are
deliberately **out of scope here** and have their own section at the end so they do not quietly
creep into the critical path.

**How to read this, and what supersedes it.** `POST_AUDIT_PLAN.md`'s tail WINS over every status
line in this file (`#292`). This repository has recorded a status document going stale **six
times**, so: every figure below carries the date it was measured on, every room list and count
is DERIVED from the code rather than typed here, and anything I could not verify says so in the
same sentence. If the date above is older than your question, re-measure before trusting a number.

---

## WHAT CHANGED SINCE THIS WAS WRITTEN — read this before the verdict below

**2027-01-02, `#491`/`#492`. FIVE OF THE SIX DECISIONS IN §5 ARE NOW YOURS AND ANSWERED.**
You ruled on four of them in a picker (`#491`) and §2's third option was already chosen:

| §5 item | ruling | state |
|---|---|---|
| 1. `Questionable` discount | does **not** dock value | CLOSED — the code was already right (`#490c`) |
| 2. Snapshot staleness bar | **6 hours** | ruled, not yet built |
| 3. `QB_STARTABLE_FLOOR_FRACTION` | — | **still open**, the only one left |

**AND THE 2027 REFRESH YOU ASKED FOR TURNED OUT NOT TO BE NEEDED FOR THE REASON I GAVE YOU.**
I told you the baseline prices the 2027 class as a vague future pick instead of slot by slot.
It does not: there are 48 exact slot prices, which is exactly what your 16-team league drafting
three rookie rounds needs, and your pick queue reads those. `#494` has the measurement and the
withdrawal. The chart IS old — dated 2026-08-20, before a single game of the 2026 season — so
refreshing it is still worth doing, but for that reason and not the one I published.
| 4. Draft Room off-season | option (c) | BUILT (`#490`) |
| 5. IDP's objective | **drafting** | ruled; it is a valuation change and needs `#452`'s harness first |
| 6. Team-level objective | build it | **BUILT** (`#492`) — one setting per league, in the League room |

And the build order you gave is C, D, A, B: the team plan (done), then the trade calculator,
then the injury-cause note, then the mock draft.

**2027-01-01, `#490`/`#490c`.** Two things in this document are now out of date in the
reader's favour. §2's finding — "the Draft Room prices nothing you own" — is still true, and
the room is no longer EMPTY because of it: it now shows what the roster holds against what the
league makes you field, and how much of that the engine has actually priced. And §5.1, called
"the largest single gap in this document", is **closed by your own ruling** rather than by a
number: Questionable does not dock value.

**Updated 2026-12-31, later the same day (UTC). Ten register items landed, `#479` through `#488`,
each one certified by a full green suite before it was pushed.** The verdict paragraph below is
kept word for word, because a status document that silently rewrites its own history is the
failure this file was written to stop. Two of its sentences are now out of date and this block
says which.

| what the verdict said | where it stands now |
|---|---|
| *"'priced' now means two different things ... the roster pages report the stricter one, so they understate what the engine actually knows"* | **FIXED** (`#479`). 11 of the 17 players your Matchup room called unmeasured carry a point projection, and the page now says so instead of reporting them as having nothing on file. |
| *"the Draft Room ... currently prices nothing on any league you own"* | **STILL TRUE, and still correct.** `#482` built a seat in a synthetic 16-team league to prove the room prices a real board when there is one — pick 5.01, Jahmyr Gibbs MUST TAKE, alternatives at 12.8 / 23.8 / 40.8. Your leagues are between drafts; the refusal is the right answer. |

**WAVE 1 IS CLOSED** — `#479`, `#477`, `#475a`, `#481` — with its benchmark honestly qualified:
one player still carries another's price (`#474d`), which is a judgement call rather than an
oversight and is yours to make.

**WAVE 2 and WAVE 4 are substantially done.** `#482`/`#482b` re-timed the Draft Room on a board
that actually builds (**4.5-4.9s warm, 29-33s COLD**, against 4.1s/~10s on record) and `#488`
found where the cold time goes: **9,122 of 10,051 name resolutions are discovering a player is
not in the baseline at all.** `#483` closed the trade-value question — it was never untested.
`#485` stopped the README's module map naming the retired interface, `#486` re-ran the falloff
probe, and `#487` collapsed a duplicate that the dashboard had been running instead of the
original.

**AND ONE THING WAS FOUND THAT WAS ON NO LIST.** `#484`: **583 test methods were invisible to a
direct run of their own module** — a `unittest.main()` sitting mid-file means `python3 test_x.py`
runs what is above it and prints `OK`. The suite was never affected, but a session checking its
own work on one module was getting a green that meant 90% of what it looked like.

**WHAT IS LEFT IS MOSTLY YOURS.** Wave 0 — the Windows clone-and-launch — still gates everything
and I cannot do it. The six `#56` decisions in §5 still need magnitudes nobody should invent.
Wave 3's mock draft, Trade Calculator and Prytaneum are builds, and the Draft Room's off-season
shape is a decision before it is a build.

---

## The verdict, in one paragraph

**Three of the seven rooms are genuinely usable today on a league where you have players, and I
have the rendered pages to show it.** The Roster room prices your Playbook squad (Josh Allen 100,
Bijan Robinson 77, Nico Collins 44) and the Matchup room carries your own standing rule verbatim
beside a ranked cost list. What is NOT true is the headline the engineering log implies: **the
Draft Room — the one room that prices a board, and the thing most of the last month's work went
into — currently prices nothing on any league you own.** Not because it is broken; because all
three of your real leagues are between drafts and it correctly refuses. The second thing is
subtler and newer: **"priced" now means two different things** in this app, and the roster pages
report the stricter one, so they understate what the engine actually knows about your roster.
Neither is a crisis. Both are the difference between "the pieces work" and "it is done for you".

---

## 1. What works today, measured rather than asserted

**FOUR CONDITIONS, NOT ONE.** "Served" and "usable" are different claims and this table used to
blur them. A room can be (1) SERVED — the route exists and answers; (2) FUNCTIONALLY CORRECT —
what it says is true, including when it correctly says nothing; (3) USEFUL WITH THE DATA YOU
HAVE TODAY; and (4) COMPLETE FOR ITS INTENDED WORKFLOW. The Draft Room is 1 and 2 and neither 3
nor 4, and collapsing those into a green tick is how "all seven rooms are served" becomes a
claim it cannot support.

Timings are from `curl` against the real server on this machine, cold then warm:

| room | Die-hards (16T) | Playbook (12T IDP) | what it actually shows |
|---|---|---|---|
| Roster | 0.23s | 0.26s | **WORKS** — per-slot table, values, seated ticks, em dash + reason for absences |
| Matchup | 0.19s | 0.41s | **WORKS on Playbook**; correctly says "no opponent this week" on Die-hards |
| League | 0.20s | 0.23s | **WORKS** — full 16-team standings, your rank by wins and by points |
| Draft Room | 0.23s | 0.26s | **NO BOARD** — see §2 |
| Import Audit | 0.23s | 0.25s | **WORKS** — reports the last import off the snapshot |
| Decision Log | 0.23s | 0.28s | **WORKS** |
| Draft History | 0.24s | 0.30s | **WORKS** |

`server.UNBUILT_ROOMS` is **empty** — every room in `build_landing.ROOMS` is served. That is real
and it is derived, not claimed.

**The Matchup room is the one that earns its keep.** Verbatim from the live page:

> Other valid options — What each would cost against the best legal lineup (457). **Taking none
> of them is also valid — the cost is what it costs, not a verdict.** Rico Dowdle at RB −1 …
> Ty Simpson at QB −28. Also on the bench, with no price on file: [17 names]. Not listed above
> because an unpriced player is **unmeasured, not free**.

That is your standing rule — who, why, other valid options, at what cost — served, with the
load-bearing clause intact.

---

## 2. THE headline finding: the Draft Room prices nothing you own

Six leagues on this machine, **zero priced boards**, three distinct and correct refusals:

| league | the page's own words |
|---|---|
| Die-hards (16T, yours, new) | "this draft's pick order and round count are not set on Sleeper's side yet, so there is no sequence to read" |
| Playbook (12T IDP) | "this draft's 44 picks are all made — there is no next pick to recommend" |
| Champions Series (12T) | "your seat has no pick left in this 84-pick draft" |
| SYNTH12 / SYNTH16 / SYNTHOLE | "no roster in this league belongs to '…'" — synthetic fixtures, not yours |

**Every one of those is the engine being honest.** The Draft Room answers exactly one question —
*what should I take with my next pick* — and you do not currently have a next pick anywhere.

**But read what that means.** `#474` and `#476`, the last two items, took priced defenders from
114 to 295 and priced quarterbacks from 39 to 53. **You cannot see either improvement**, because
the only surface that consumes them refuses to render. The engine got materially better at the
thing you cannot currently look at.

**This is the single biggest decision in this document** and it is yours, not mine:

- **(a) Leave it.** The Draft Room is a draft-day tool. It will light up in the 2027 rookie draft
  and be excellent. Between drafts it stays a correct empty page. **Cost: nothing to build; you
  have no board to look at for ~8 months.**
- **(b) Give it an off-season mode** — price the board as though your next pick were the 1.01 of
  your next rookie draft, labelled as a hypothetical. **Cost: real work, and a new way to be
  wrong (a hypothetical board that reads as a real one is exactly the kind of thing this repo
  keeps catching).**
- **(c) Build the question you actually have between drafts** — not "who do I take" but "what is
  my roster worth and where is it thin". **That is closer to a new room than a fix**, and it
  overlaps the Roster room's depth labels.

**My recommendation: (c), scoped small, and not yet** — it is Wave 3 below, after the data is
trustworthy. Doing it now would mean building a surface on top of numbers §3 shows are
misreported.

---

## 3. The second finding: "priced" means two different things now

On Playbook the Matchup footer reads **"31 of 48 priced"**, and 17 of your rostered players are
listed as having "no price on file". Measured against the engine, five of the seven I checked
**do** now carry a real point projection:

| player | matched | projection | trade_value |
|---|---|---|---|
| Xavier Hutchinson | yes, exact | **123** | absent |
| Jaquan Brisker | yes, exact | **136** | absent |
| Julian Love | yes, exact | **126** | absent |
| Derwin James Jr. | yes, exact | 73 | absent |
| Trey Hendrickson | yes, exact | 51 | absent |
| Jadeveon Clowney | **no match** | — | — |
| Mason Rudolph | **no match** | — | — |

**This is not a regression** — I checked. None of those players was in the pre-`#474` file at all,
and `trade_value` coverage went UP (75 of 417 → 130 of 438). It is a **divergence**: `#474b` and
`#476` deliberately withhold a dynasty `trade_value` where the vendor prices below zero, while
keeping the row and its points. The board prices on points. **The roster pages report on
`trade_value`.** After two items' worth of that, the gap is 307 IDP rows and ~150 offensive rows
per file.

So a player projected for 123 points reads as "unmeasured" on your roster page. He is unmeasured
**as an asset** and measured **as a producer**, and the page has one column for two questions.

**That is the `#438` shape** — "no depth badge" once meant both "rated, fine" and "could not be
rated" — and it is the highest-value repair in this document, because it is the number you will
look at most and it currently understates your own squad.

**THE REPAIR IS THREE DOMAINS, NOT A RECOUNT.** The engine now holds three different questions
under one word, and the fix is to let a surface declare which one it is asking:

| | PRODUCTION — what will he score? | ASSET — what is he worth? | DECISION — does he improve my lineup? |
|---|---|---|---|
| projection present, `trade_value` withheld | **measured** | **unmeasured, with a reason** | measurable |
| no player match | unmeasured | unmeasured | unmeasured |
| `trade_value` present, no projection | unmeasured | measured | depends on format |

Jaquan Brisker at 136 projected points is **measured as a producer and unmeasured as an asset**,
and both halves are true at once. The roster page reports one column and therefore has to lie
about one of them. The table is the shape of the repair, not its implementation — what matters
is that the page stops collapsing three states into one label, which is the same correction
`#438` and `#439` each made one layer down.

---

## 4. Waves, and what gates what

Benchmarks are stated as something you can check yourself, not as "done".

### WAVE 0 — You can start it on your own machine *(gates literally everything)*

| item | state |
|---|---|
| `start.bat` exists and is written for a double-click | **BUILT** |
| `update_and_run.ps1` pulls, installs and launches | **BUILT** |
| README "Setup" points at `start.bat` | **DONE** (`#467`) |
| **The whole path walked on YOUR Windows machine** | **NEVER VERIFIED** |

**This is the real gate and it is not a code problem.** Earlier you ran `dir /s /b
%USERPROFILE%\start.bat` and got `File Not Found`, because the repository had never been cloned
to your PC — you had only ever reached it through me. **Nothing in this document is usable by you
until the clone-and-launch path is walked once, by you, on your machine.**

> **BENCHMARK 0:** you double-click `start.bat`, a browser opens at `127.0.0.1:8765`, and the
> league list shows your leagues. Nothing else in Wave 0.

I cannot verify this and will not claim it. It needs you at a keyboard, and it is ~20 minutes.

### WAVE 1 — The numbers you look at are right *(gates every surface decision)*

| item | effort | why it is here | state |
|---|---|---|---|
| **The two meanings of "priced"** (§3) | medium | the number you read most, and it was understating your roster | **DONE** (`#479`) |
| `#477` cross-format price backfill | medium | a withheld price in YOUR format was replaced by the same player's value in another one | **DONE** (`#477`) |
| `#475a` the club-code fold | small | one home for it, at the read boundary | **DONE** (`#475a`) |
| `#474d` the exact-path club hole — **1 player mispriced** (a Philadelphia DL carries a Ram's price) | small | **UNGATED NOW**: `#475a` folded the codes, which is what comparing them required. Still a judgement call — a blanket club rejection refuses 36 matches to repair 1 | open |
| `.corrected` in two IDP filenames was inaccurate | small | a clean import claiming a hand-repaired parse, in its filename | **DONE** (`#481`) |

**WHAT THE FIRST TWO ACTUALLY MOVED, since both are numbers you will see.** `#479`: 11 of the 17
players your Matchup room called unmeasured carry a point projection, and the page now says so
instead of reporting them as having nothing on file. `#477`: **59 / 58 / 46 / 45** players,
across 1QB PPR / 1QB TE-premium / SF PPR / SF TE-premium respectively, carried a dynasty price
copied out of a DIFFERENT format's file — Matthew Stafford read "263rd in your format" beside a
price belonging to the 91st. They now read as unpriced-but-projected, which `#479` is what made
honest. **The two were a hard dependency in that order**, which the ordering below guessed at for
a different reason and got right by luck.

**NEITHER MOVED A BOARD PRICE.** The vendor `trade_value` only prices a player with no points at
all, and every affected player has a projection. Both were surface defects — which is exactly
where the standing rule puts the cost, because a surface is what you read.

> **BENCHMARK 1:** your Playbook roster page reports a coverage figure you agree with, and no
> player on it carries another player's number.

**WAVE 1 IS CLOSED AND THE BENCHMARK IS NOT FULLY MET — both halves of that are true.** The four
items are done (`#479`, `#477`, `#475a`, `#481`) and the coverage figure is now one you can
check. The second clause still has **exactly one exception**: `#474d`'s Philadelphia defensive
lineman carries a Los Angeles Ram's price, because the exact-match path deliberately does not
reject a club disagreement. It is pinned by its own test and it is a judgement call, not an
oversight — refusing every club disagreement there would reject 36 good matches to repair that
one. `#475a` removed what was BLOCKING that decision; it did not make it. **Your call, and it is
the one open thing standing between Wave 1 and its own benchmark.**

### WAVE 2 — It tells you something between drafts *(gated by Wave 1)*

| item | effort | note | state |
|---|---|---|---|
| The Draft Room off-season decision (§2) — **your call first** | — | do not build until you choose (a), (b) or (c) | **waiting on you** |
| Re-time the Draft Room **with a board that actually builds** | small | it had never been re-measured since the baseline grew twice | **DONE** (`#482`) |
| Is the `trade_value` pricing branch dead? | small | **it was never untested** — `test_replacement_anchor_boundary` exercises it on a deliberately blinded fixture with its own vacuity guard, and `test_absence_kind` already recorded the zero twice. I listed this as open without checking | **DONE** (`#483`) — and the real gap was the other end: **0 of 1,858** committed priced rows can reach it, which nobody had computed |

**WHAT `#482` FOUND, because it changes what Wave 2 is for.** On a board that actually builds:
**4.5-4.9s warm, 29-33s COLD** against the 4.1s/~10s on record. The warm figure is the one that
matters under a pick clock and it moved 12-19%; the COLD one tripled, and it is paid once per
process — the first Draft Room you open after launching the app. Profiling named the mechanism:
fuzzy name matching, 6.1 million string comparisons behind 8,320 `difflib` lookups.
**No repair was made on purpose** — fuzzy matching decides WHICH PLAYER a row is, so it is
valuation-adjacent and needs `#452`'s byte-identical harness before a line moves. That harness
is the real Wave 2 engineering item, and it is bigger than the row above suggested.

> **BENCHMARK 2:** on any day in February, opening the app tells you something true and useful
> about a league of yours.

### WAVE 3 — The things only the old interface has that you will miss *(gated by Wave 1)*

`python3 retirement.py` computes this; it is **12 modules plus one inline feature**. Ranked by
whether *you* would notice:

| what | you would notice | note |
|---|---|---|
| **The MOCK DRAFT** | **YES — before the 2027 rookie draft** | ~550 inline lines in `app.py`; the server does not contain the word. Configurable teams/slots/rounds, auto-drafting opponents, and "change a previous pick" which re-simulates forward. **It must CONSUME the engine, never become a second one** (`#126`): its own draft state and opponent picks are fine, but pricing, format constraints and feasibility stay authoritative in CDME, or the audited complexity gets rebuilt beside itself |
| **The Trade Calculator** (`trade_ledger_ui`) | **YES** — you raised trade values yourself | no served room asks a trade question at all |
| **The Prytaneum** (`pick_debate` + `screen_context`) | yes, on draft day | needs API keys, which you ruled stay in the environment — a keys question before a pages question |
| `todo_log` — your per-league to-do list | maybe | sits beside `#447`'s claim band |
| `bot_benchmark` — which model does a chair's job | no | measurement behind Roles & Routing |
| `lineup_readiness` | probably not | overlaps the Matchup room — **collapse, do not duplicate** (`#126`) |
| `pick_ledger` | probably not | overlaps `#451d`'s held picks; league-wide vs mine |
| `corpus_state`, `baseline_manifest` | no | whole-tree provenance; not a surface |
| `draft_state`, `pinned_messages`, `sleeper_import_report` | **no — decided** | retired WITH `app.py`, not ported. `#408` measured why for the last one |

> **BENCHMARK 3:** you can run a full mock of the 2027 rookie draft without opening Streamlit.

### WAVE 4 — Housekeeping that only matters to the next session

~~Stale suite figures in CLAUDE.md~~ — **DONE** (`#482`, corrected at `#482b`): fast tier
4341/276.1s, full suite measured **five** times at 1141.0s to 1552.4s on trees differing by at
most two tests. That is a **36% spread per test with no code cause**, and `#467`'s figure sits
inside it, so there is no trend to read — `#482` drew one from the slowest reading and `#482b`
retracts it. Budget a timeout from the worst figure, never from a mean. ~~README's `## Project layout` is still the old map~~ — **DONE**
(`#485`): it named `app.py` and never named `server.py`, `start.bat` or any module the server is
built from. It now opens with what you run, says in its own prose that the rest is partial, and
points at three things that derive instead of carrying a count. `#461`'s defensive-leverage
figure still needs re-running (already flagged in `HANDOFF.md`), and **`#484` added one that was
not on this list at all**: 583 test methods were invisible to a direct run of their own module.

---

## 5. Decisions only you can make

These are `#56` cases — a repair needs a magnitude nobody has argued for, so the honest move is
to stop and ask rather than invent one.

1. ~~**`HEALTH_DISCOUNT_RATE` has no `Questionable` key, and this is the largest single gap in
   this document.**~~ **RULED 2027-01-01 — CLOSED, see `#490c`.** The owner:
   *"idk if questionable should dock value. just a note about the nature of the cause if
   possible, but thats more beat territory, not sleeper pull data."* There is no magnitude to
   find: **Questionable does not dock value**, the current code is already right, and a
   recognised-but-unpriced designation is now a decision rather than an absence. What he asked
   for instead is a note about the CAUSE, and his caveat about the pull is wrong in a useful
   direction — `injury_body_part` is populated on **238 of the 329** Questionable rows in
   `players_nfl.json` (Knee 49, Ankle 25, Concussion 19, Shoulder 17, Hamstring 16, …) with 91
   stating "Undisclosed", which is an absence Sleeper names for us. Carrying it to a room is
   the next item. **The original text is kept below because the reasoning about why a number
   could not be invented is still the right reasoning; only its subject is settled.**

   It prices four designations — `IR` and `PUP` at 4 games missed, `Out` at 1,
   `Doubtful` at 0.5 — and the current capture carries **290 Questionable players**, every one of
   whom prices as fully healthy. `Sus` (8), `DNR` (2) and `NA` (46) are unpriced too. You already
   ruled (2026-12-27) that *"doubtful and questionable tags should hold appropriate levels of
   caution… and if a projection says 0 even if they arent ruled fully out yet, worth an eye"* —
   **the ruling exists, the number does not**, and a number is the one thing I must not invent
   (`#56`). Doubtful at 0.5 games is the only anchor there is; Questionable has to sit below it,
   and how far below is a judgment about football, not about code.

   **A SUGGESTED STARTING RANGE IS NOT A DERIVATION, AND I AM NOT ADOPTING ONE.** An outside
   reviewer offered ~0.15–0.25 as a conservative anchor. That is exactly the shape `#56` exists
   to refuse: a magnitude that would size a repair to a plausible guess and then be defended by
   the fact that it is written down. **The METHOD in the same suggestion is right** — tune
   against your own out-of-sample misses — and this repository has no harness for that, so
   building one is the actual work. The other half, zero discount whenever the projection is
   already 0, needs no derivation at all: **that is your own 2026-12-27 ruling**, in your own
   words, and it can land on its own.

   One caution to settle before anyone builds this: a Questionable designation and the vendor's
   projection may already **both** price the same risk, and a discount applied on top of a
   projection that has already been haircut double-counts it. Whatever the number turns out to
   be, establish first what the discount estimates that the projection does not.
2. ~~**How old is too old for a league snapshot**~~ **RULED 2027-01-02 (`#491`): six hours.**
   Not yet built — nothing warns at all today.
3. **`QB_STARTABLE_FLOOR_FRACTION`'s stability basin is gone** — the 0.45–0.60 range it was chosen
   from no longer exists in the data. **THE ONLY ITEM IN THIS SECTION STILL OPEN.** It is a
   valuation constant, so it cannot move on a hunch; what it needs is an out-of-sample check,
   which this repository has no harness for.
4. ~~**The Draft Room off-season question**~~ **RULED: option (c), and BUILT at `#490`.**
5. ~~**IDP's dynasty signal**~~ **RULED 2027-01-02 (`#491`): DRAFTING.** The 3-year dynasty
   view leads and the 1-year projection becomes the sanity check, which is the reverse of what
   a baseline refresh left in place. Not built: it is a valuation change and needs `#452`'s
   byte-identical harness first. The reasoning below stands and is why the ruling was worth
   asking for — `#474c` — **and the prior question was WHICH OBJECTIVE, not how big
   the nudge.** IDP now prices on a 1-year projection where it used to price on a 3-year dynasty
   value, and the 3-year view survives only as a ±10 nudge. CJ Allen is 3rd by dynasty value and
   projects 77 points against Ernest Jones' 194 at 14.4. Raising or lowering the nudge is
   choosing a number; what it should be follows from what the valuation is FOR. **Drafting** in
   dynasty wants production, future production, age, role stability and scarcity. **Weekly
   lineups** want the 1-year number. **Trades** want asset value. Those are three objectives and
   the engine serves them with one score. Decide the objective and the magnitude follows from
   it, instead of being chosen for it.

6. ~~**THE ENGINE HAS NO REPRESENTATION OF WHAT YOUR TEAM IS OPTIMIZING FOR.**~~ **BUILT at
   `#492`**, on your ruling, and it is in the League room as "What you are doing here":
   Contending, Retooling or Rebuilding, per league, or nothing — and nothing is shown as
   nothing rather than as a default. It reaches the Draft Room's board and nothing else yet,
   which the panel says where you set it: every other room could read a team horizon, and
   making one weight a young player over a better one needs a number nobody has argued for.
   **One correction to the text below:** it says the setting "would change what every room
   recommends". It changes one room. The rest show it and do not act on it.

   The original finding, which was right and is why this got built: verified rather
   than assumed: searching `draft_room`, `pick_synthesis` and `league_format` for `contend`,
   `rebuild`, `win_now` or `team_objective` returns nothing but unrelated prose, and what
   actually steers upside-versus-balanced is **`UPSIDE_MODE_DEFAULT_ROUND = 15`** — the ROUND
   NUMBER. Nowhere do you tell it "I am contending in this league and rebuilding in that one",
   and nothing reads it.

   **THIS IS A CAPABILITY YOU DO NOT HAVE, NOT A DEFECT**, and the distinction sets its
   priority: the engine behaves exactly as specified, and the specification has no team horizon
   in it. A missing capability waits behind the things that are WRONG; a defect would not. It
   belongs after Wave 1, and it is probably the most valuable thing available in Wave 2 — one
   setting per league would change what every room recommends, and it is the one input the
   engine cannot infer from Sleeper, because it is a statement about your intentions.

---

## 6. Spinoffs I expect

- **A trade surface.** The Trade Calculator cannot simply be ported — the composite it reads
  changed under it (`#474c`). Expect it to become its own item with its own owner question.
- **An off-season board is a new product, not a port.** Whatever you pick in §2, (b) and (c) both
  end in a surface that does not exist today.
- **Name matching will keep surfacing.** Every committed file now carries FULL names; the
  first-initial bridge that handled 549 cases now handles 0, and five tests found that one at a
  time. Expect one or two more.
- **The IDP anchor change will move a recommendation you disagree with**, and that disagreement
  is the useful signal — it is the `#56` question in §5.5 arriving as a concrete pick.
- **Windows will have its own defects.** Nothing here has ever run on Windows. Expect path,
  console-encoding and browser-launch issues on the first real run, and budget a session for them.

---

## 7. Recommendations

1. **Do Wave 0 first, this week, yourself.** Everything else is theoretical until you have
   launched it once. If it fails, that failure is the most valuable bug report available.
2. **Wave 1 is half done.** `#479` and `#477` are in; `#475` and the `.corrected` rename remain,
   and both are small. Originally: the "priced" divergence first, because it is the number you will
   look at most and it is currently wrong in the direction that makes your roster look worse.
3. **Do not start Wave 2 or 3 until Wave 1 closes.** Both build surfaces on top of the numbers
   Wave 1 repairs. Building on them now means doing it twice.
4. **Answer §5.5 before the 2027 rookie draft, not during it.** It changes which defenders the
   engine recommends, and you have months.
5. **Treat the mock draft as the Wave 3 priority**, not the Trade Calculator — you have a rookie
   draft coming and no way to rehearse it outside Streamlit.
6. **Leave hosting, accounts and security exactly where they are** until Benchmark 2. You asked
   for that order and it is the right one: a single-user tool that works is a prerequisite for a
   multi-user tool that works, and none of the above gets easier behind a login.

---

## 8. What outside review raised, and what survived checking

Two reviewers read the first draft of this document. Their findings are recorded here with the
result of **checking each against the tree**, because a confident claim that turns out to be
stale is the thing this repository has the most scar tissue about, and the next reader deserves
to see which was which.

### Checked and TRUE — adopted above

| raised | verified how | where it landed |
|---|---|---|
| The date is ambiguous and reads as future-dated | `date -u` says **2026-12-31 04:40 UTC**, `TZ=America/New_York` says **2026-12-30 23:40** | the header now states UTC, and says why |
| "Served", "correct", "useful now" and "complete for its workflow" are four conditions, not one | — | §1 opens with them; the Draft Room is 1 and 2 only |
| The "priced" fix is three valuation domains, not a recount | — | §3's table |
| The mock draft must consume the engine, not become a second one | — | Wave 3, with `#126` |
| IDP's question is WHICH OBJECTIVE, not how big the nudge | — | §5.5 |
| **The engine has no team-level objective** | `grep` for `contend`/`rebuild`/`win_now`/`team_objective` across three modules returns nothing; `UPSIDE_MODE_DEFAULT_ROUND = 15` steers by ROUND | **§5.6, as a new owner decision** |

### Checked and NOT TRUE — not adopted, and worth saying why

**"`#216` is still open and blocking the freeze."** The register's own text is
*"FREEZE STATUS — RULED (owner): #216 BLOCKS THE FREEZE"* — and a **later** entry identifies that
sentence's source as `HANDOFF_216.md`, a present-tense status document from 09-08 on a branch
that was never merged, **deliberately not restored** because *"dropping it at the repo root would
put stale current-tense state where a reader would take it as live."* The register predicted
this exact misreading and the reviewer walked into it. **That is not a knock on the reviewer —
it is the append-only register's standing hazard**, and the reason `POST_AUDIT_PLAN.md`'s TAIL
wins rather than its text.

**"`#216`'s quarterback anchor is still 0.00."** Measured on a superflex board today, production's
inputs: **53 priced quarterbacks**, Josh Allen `bpa=226.00`, Burrow 194.00, Prescott 176.00,
Purdy 165.00, Goff 164.00. Exactly **1 of 53** sits at 0.00 and that is the replacement-level
player, which is what replacement level means. The probe is three lines and reproducible —
build a `12T_ppr_SF` board through `compute_draft_board` with season projections and read
`bpa` off the QB rows.

**"`#217` records an unresolved team-objective problem."** **There is no `#217` in the register.**
Zero matches. The underlying observation is correct and is now §5.6; the citation is not.

### The lesson this leaves, which is about this file

A reviewer with the repository in front of them reported two things as current that were stale or
absent, and reached a reasonable conclusion — "the engine still has open blockers" — from them.
**This document is a status document, and it will become that artifact.** Which is why its header
names its commit and its clock, why every count in it derives from a command rather than from
memory, and why the honest instruction is the same one the register gives: **if the date above is
older than your question, re-run the command, do not trust the sentence.**
