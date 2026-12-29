# What this session can reach, and what that is not

Written 2026-12-28 so the next session does not re-derive it. **THIS FILE IS PUBLIC** --
`SP-Chocobo/The-Dynasty-Collective` is a public repository, so nothing identifying goes in it.
The owner's Sleeper identity lives in `data/sleeper_identity.json`, which `.gitignore` protects
for that reason; `/discover` writes it. Ask the store, never this file.

## The thing most likely to be misunderstood

**The network allowlist is a property of the CLOUD SANDBOX, not of the app.** A Claude session
runs in a container whose outbound access is restricted to named hosts. `server.py` running on
the owner's own machine, or on a VPS, has no such restriction and never did. So:

- "Claude could not reach Sleeper" was never "the app cannot reach Sleeper".
- Nothing below is a capability the app gained. It is a capability the SANDBOX gained.
- **Auto-refresh is therefore a FEATURE TO BUILD, not an access to request.** Wherever the app
  runs for real, it can already fetch every host below with nobody's permission.

## Hosts allowed on the `Stonelock` environment (2026-12-28)

| host | what it serves | state before |
|---|---|---|
| `api.sleeper.app` | leagues, rosters, matchups, drafts, projections | proxy 403 |
| `raw.githubusercontent.com` | DynastyProcess open-data CSVs | proxy 403 |
| `keeptradecut.com` | KTC crowdsourced dynasty values | proxy 403 |

**THE KTC ROW IS ALLOWED AND STILL DOES NOT WORK, AND THAT IS NOT A CONTRADICTION.**
The host answers 200; KTC's own data endpoint answers 403 and `robots.txt` disallows it.
See the fetchability table below -- allowlisting a host says nothing about whether the
site serves a given path to an automated client.

Added by `update_environment` on the owner's approval. They persist for future sessions on this
environment. `mcp.spritecook.ai`, `cellcog.ai`, `mcp.icons8.com` were already allowed and are
unrelated to this app.

## Sleeper: measured, not assumed

The live sync had **never been verified against a real league** before this date; every prior
claim about it rested on synthetic snapshots. It works.

- `get_user(username)` -> `get_user_leagues(user_id)`. **`get_user_leagues` defaults to the
  CURRENT season.** The owner's 2027 startup is invisible unless `season="2027"` is passed --
  which is how a league can exist, matter, and not appear.
- `sync_league(league_id)` returned in **1.1s** (16-team pre-draft) and **3.5s** (12-team
  in-season), writing a ~20MB snapshot plus the shared season-projection cache.
- A sync carries: league, rosters, users, traded_picks, nfl_state, ~9,420 season projections,
  weekly projections, matchups, drafts, draft_picks.
- **`players_summary` comes back `None` every time.** That is `#408`'s gap, still open: sync
  discards the players payload it is handed, and the served Import Audit reports the absence.

## The valuation sources, and which can refresh themselves

Measured 2026-12-28, against `data/baseline/baseline_provenance.json`:

| source | target file (`data_merger.external_upload_targets`) | age | fetchable? |
|---|---|---|---|
| DynastyProcess | `players.csv` | 132d | **YES** -- open data, no account |
| KeepTradeCut | `dynasty_superflex_halfppr.csv` | 130d | **NO** -- 403 + `robots.txt` (`#471`) |
| FantasyPros | `dynasty_ppr_rankings.csv` | 132d | NO -- account/subscription |
| ESPN | (not an upload target) | 125d | NO -- staff article |

Live DynastyProcess at `raw.githubusercontent.com/dynastyprocess/data/master/files/`:
`values-players.csv` (**574 players, scrape_date 2026-12-25**) and `values-picks.csv` (85 picks).
Columns do NOT match the committed copy and need mapping -- live is
`player,pos,team,age,draft_year,ecr_1qb,ecr_2qb,ecr_pos,value_1qb,value_2qb,scrape_date,fp_id`
against our `name,position,team,ecr_1qb,ecr_2qb,value_1qb,value_2qb,source_date`.

**FRESH DATA DOES NOT CLOSE THE 16-TEAM PICK GAP.** The live pick chart is rounds 1-5 at slots
**1-12 only** -- the same twelve-slot shape as the stale copy. So 1.13-1.16 are unpriced in a
16-team league whether the export is 130 days old or three. That gap is a VALUATION decision,
not a staleness problem, and refreshing will not touch it.

## Open at the time of writing

- **The league dashboard 500s on a real league.** `live_source.py:1088` unpacks four values from
  `priced_claims`, which returned three. Survives a `__pycache__` clear, so it is not `#240`.
  All four visible return paths return four values. 5,848 tests pass and the real league does
  not -- the defect family this repo keeps finding.
- `#377` remains red and refreshing KeepTradeCut is the fix. **ATTEMPTED 2026-12-29 (`#471`)
  AND IT CANNOT BE DONE AUTOMATICALLY.** This line previously said "it has not been attempted
  yet", which read as a task nobody had got to; it is a closed door. The host is reachable, the
  rankings HTML is deliberately value-free, and the endpoint that holds the values returns 403
  with `robots.txt` naming that exact path. So the fix for `#377` is an owner-exported PDF
  refresh, on the owner's own schedule -- not a fetcher anyone can build.


## The pick chart generalizes, and the "16-team gap" was never a data gap

**Settled 2026-12-28 by the owner, verified against the live chart.** The valuation chart is 12
slots wide and their startup is 16 teams, which had been recorded as "1.13-1.16 unpriced". It is
not a gap. **Overall pick number is the key; `round.slot` is only a 12-team way of writing it.**

    overall     = (round - 1) * teams + slot
    chart_round = (overall - 1) // 12 + 1
    chart_slot  = (overall - 1) %  12 + 1

16-team `1.13` is the 13th pick overall, which is `2.01` on the chart; `2.01` is the 17th, which
is `2.05`. The league drafts **3 rookie rounds**, so 16 x 3 = 48 picks -- the same 48 a 12-team
league takes in 4 rounds. Verified against `values-picks.csv`: **48 of 48 map, 12 to spare.**

Generalizes to any `teams x rounds <= 60`. An 18-team 3-round league (54) also fits.

**DO NOT "FIX" THIS BY FETCHING FRESHER DATA.** The live chart has the same twelve-slot shape as
the 132-day-old one. Refreshing changes the values, never the width. It looks like a staleness
problem and is not one, which is the whole reason this is written down.

The same file carries TIER-labeled future picks -- `2027 Early/Mid/Late 1st` (20) and
`2028 1st`-`5th`. Exact slots exist only for the imminent class. For a startup whose kickers
stand in for a FUTURE rookie class, the tiers are probably the right chart. Open question, not a
defect.

## The owner's refresh ruling (2026-12-28)

**TWO BUTTONS, NOT ONE, and the separation is load-bearing.**

| | pulls | measured |
|---|---|---|
| **live-draft refresh** | draft picks + rosters | **0.40s** (0.35 + 0.05) |
| **verification refresh** | full sync + external valuation sources | ~5-10s |

The reason is not speed. **During a draft the only thing that may move is who is gone, never
what anyone is worth.** If both shift at once you cannot tell whether the board reordered
because someone was picked or because a value changed under you. The live button must be
INCAPABLE of touching valuation. A warning would not do; the separation does.

Also ruled:

- Refresh is a BUTTON, never a side effect of a browser reload. Every page load hitting an
  external API would let values shift between two clicks on the same screen.
- Startup checks the AGE of the sources and fetches only if stale, never unconditionally.
  `#377` already computes what stale means (a source clears its weight bar under 89.1 days), so
  the engine knows the threshold without one being invented.
- A failed refresh carries on with what is on disk and says so, never blocks startup --
  `update_and_run.sh`'s existing posture: "being offline, or on a plane, is not a reason to
  refuse to start an app".
- Players belong on the VERIFICATION refresh, not the live one: a new player appearing
  mid-draft would change the board.

**THE LIVE HALF IS BUILT** (`#470`). `SleeperClient.refresh_draft_state` + `/refresh-draft` +
a button in the Draft Room header. Measured on the owner's own league end to end: **0.61s**,
48 picks, 12 rosters, and the only keys that moved were `draft_picks_at` and
`live_refreshed_at` -- all 14 valuation-bearing keys byte-identical. The separation is an
ALLOWLIST (`sleeper_client.LIVE_REFRESH_KEYS`), not a denylist, so a key added to the snapshot
later is carried over untouched by default rather than becoming writable by default.

**THE VERIFICATION HALF IS `/resync`, WHICH ALREADY EXISTED** -- a full `sync_league`. What is
still missing is the EXTERNAL VALUATION SOURCES, and the reason is concrete: they have no
fetcher. They arrive by upload through `/external-source`. There is nothing to call.

**THE STARTUP CHECK IS BLOCKED ON ONE DECISION AND ONE FETCHER, and the ruling's own citation is
right about half of it.** For VALUATION SOURCES the threshold really does exist --
`_recency_weight` halves every `COMPOSITE_RECENCY_HALFLIFE_DAYS` (60) and `#441` computed the
deadline -- but that is the half with no fetcher. For LEAGUE SNAPSHOTS there is no threshold at
all, and a 60-day half-life is plainly wrong for one: a snapshot a week old is stale in a
fantasy season. **How old is too old for a league snapshot is a magnitude nobody has argued
for**, and `#56` forbids inventing one to make a feature land. OWNER QUESTION.

## Findings from this session that live in the register, not here

Deliberately NOT restated -- one home (`#126`). Read the register entries:

- **`#462`** the stale fast-tier figure had five homes and the guard read one.
- **`#463`** a misplaced parenthesis served HTTP 500 for every room of an undrafted league.
- **`#464`** the engine was reasoning about 6,594 of 12,229 players; all eight unknown ids on
  the owner's roster were defenders; most of `#450`'s "IDP pricing gap" is a COVERAGE gap.
- **`#465`** the baseline was 132 days old, and Draft Sharks' own `Rank` column is a positional
  block ordering that would make every LB outrank every DL.

`data/baseline/rankings/_draftsharks_exports/README.md` holds what the eight-column schema drops
(ADP, Bye, Age, 5yr, 10yr, the written analysis) and why.
