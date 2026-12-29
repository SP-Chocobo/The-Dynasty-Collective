Source: FantasyPros (fantasypros.com) Expert Consensus Rankings (ECR).

**REFRESHED 2026-12-29 (`#473`) FROM THE SITE'S OWN CSV EXPORTS**, which is a better capture
than the PDFs that preceded them: a tabular download, so no row shape to regex, nothing lost
to pagination, and no OCR. `data_merger.parse_fantasypros_csv` reads them.

| file | was | now |
|---|---|---|
| dynasty_ppr_rankings.csv | 552 rows, 2026-08-20 | **439 rows, 2026-12-29** |
| idp_redraft_rankings.csv | 204 rows, 2026-08-20 | **377 rows, 2026-12-29** |

The dynasty list SHRANK and that is FantasyPros' own editorial decision, not a capture gap. Of
the 129 names no longer carried, 68 are still ranked in a per-position sheet and 61 are gone
from the site entirely; their old ranks ran 71-551 with a median of 476, and exactly one sat
inside the previous top 200. All of the previous top 50 are present, and rank correlates at
r = 0.89 across the 422 shared names.

The IDP list nearly doubled, almost all of it in the secondary: CB 15 -> 102, S 41 -> 80.

**ONE ROW WAS HELD RATHER THAN IMPORTED.** The redraft IDP export carries "Chris Johnson, FA,
RB1" at rank 309 -- a running back in a defensive ranking, which is a vendor error. It is
reported at import and kept out; an IDP source that quietly accepts an RB surfaces later as a
nonsense recommendation with nothing to trace it to.

**THE PER-POSITION DYNASTY SHEETS ARE DELIBERATELY NOT USED, and this is the trap to know
about.** Their `AVG.` is the average expert rank WITHIN that position, so Josh Allen, Jahmyr
Gibbs, Jaxon Smith-Njigba and Brock Bowers all read 1.0-1.6 and none is comparable to another.
Brock Bowers is 1.0 in the TE sheet and 15.8 in the overall one. The composite reads this
source as `("rank", False)` and computes a percentile from that ordering, so stacking the
position sheets would invent the ordering the percentile is derived from (`#56`). The ALL
export carries the real cross-position rank; it is the only one used.

**THE API QUESTION IS NOW MEASURED RATHER THAN SUSPECTED.** This paragraph used to say
FantasyPros "does have an API, but it sits behind a login and possibly a paywall tier." The
owner obtained a free public key on 2026-12-29 (`x-api-key`, personal non-commercial terms,
50 requests/day). Measured against the live endpoint
`/public/v2/json/nfl/{year}/consensus-rankings?type=dynasty&position=ALL&scoring=PPR`:

    "count": 439,  "limit": 10,  "tier": "free"

**The free tier returns 10 rows of 439.** "Truncated" is a hard cap, not a shortened list, and
no amount of paging gets around it. So the API cannot refresh this source and the export above
remains the route; the key is real and works, just not for this job. Premium (500/day, full
responses) would change that and has not been purchased.

Applying the same resolved policy as the sibling vendors rather than re-litigating it:
facts-only extraction (name/team/position/rank/tier and each file's own extra columns), never
the vendor's own page layout or branding. Applying the same resolved
policy here rather than re-litigating it: facts-only extraction (name/team/position/rank/tier
and each file's own extra columns), never the vendor's own PDF or page layout/branding,
committed with clear attribution -- not a re-verified ToS conclusion, just consistent treatment
of the same situation.

Three files, three different products, kept in three separate CSVs and never merged with each
other or with dynastyprocess's/keeptradecut's/espn's data:

- dynasty_ppr_rankings.csv -- "Dynasty Fantasy Football Rankings (Keepers)," a 12-team PPR
  dynasty ECR: rank/tier plus the expert panel's best/worst/avg/std_dev spread behind each
  player's consensus rank.
- best_ball_rankings.csv -- "Overall Best Ball Rankings," a SEASON-LONG (not dynasty) redraft-
  style list with bye_week instead of the dynasty spread columns. Kept firmly separate from the
  dynasty file for the same reason the app already treats Redraft-vs-Dynasty as a real failure
  mode elsewhere (see app.py's upload handler) -- a single-season list has no business being
  read as a dynasty valuation.
- idp_redraft_rankings.csv -- "Individual Defensive Player Fantasy Football Rankings, IDP
  Cheat Sheets, Draft Rankings" -- also SEASON-LONG (its own header says "SOS SEASON ECR," no
  dynasty framing anywhere), same firm separation as best_ball_rankings.csv. Draft Sharks is
  this app's only DYNASTY IDP source; this rides alongside it purely as a second, redraft-scope
  opinion for the bots to weigh, not a dynasty valuation. Position codes here are more granular
  than Draft Sharks' three broad IDP buckets (DE/DT split out from DL, S/CB split out from DB)
  -- kept as-is rather than collapsed, since the extra detail is real information.

Neither file carries a Draft-Sharks-scale trade_value or a DynastyProcess-scale value_1qb --
FantasyPros' own numbers are rank/tier/ECR-shaped, not a comparable point value, so this source
rides alongside the others as its own labeled opinion (see DataMerger.external_player_values),
never blended into any other source's numbers.
