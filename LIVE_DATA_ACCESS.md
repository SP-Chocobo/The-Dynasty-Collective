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
| KeepTradeCut | `dynasty_superflex_halfppr.csv` | 130d | public site; not yet attempted |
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
- `#377` remains red and refreshing KeepTradeCut is the fix; it has not been attempted yet.
