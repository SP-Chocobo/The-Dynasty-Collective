# The raw Draft Sharks exports, kept because the baseline schema drops most of them

These are the files as downloaded, before conversion -- the eight offensive ones and
`dynasty-rankings-IDP-ppr-superflex.csv` on **2026-12-28**, `dynasty-rankings-IDP-ppr.csv`
on **2026-12-29** (`#474`). The engine's baseline schema keeps eight columns:

    name, team, position, rank, projection, proj_3yr, trade_value, source_date

The export carries thirteen. **ADP, Bye, Age, 5yr. Proj, 10yr. Proj and the written DS
Analysis are dropped on import** -- not because they are worthless but because nothing
consumes them yet. They are kept here so that work does not start with a re-download, and so
a later reader can see exactly what the conversion discarded.

`time_horizon_adj` already consumes `proj_3yr` as a bounded nudge (`TIME_HORIZON_SLOPE = 0.20`,
dynasty leagues only), so 5yr and 10yr would extend a mechanism that exists rather than needing
a new one. What they should WEIGH is an owner decision, not a wiring one (`#56`).

## WHAT WILL BITE A FUTURE READER

(This heading said "TWO THINGS" and `#474` added three more without it noticing -- a count in
prose, which is the thing CLAUDE.md keeps recording about itself. There is no count here now.)

**The `Rank` column in the IDP export is NOT a global rank.** It is a positional-block
ordering -- all DL descending, then LB restarting at the top, then DB. Importing it makes every
LB outrank every DL by block position alone. **Derive rank from `3D Value +`**, which
reproduces Draft Sharks' own site exactly. `#465` has the measurement, and `#474` re-confirmed
it on the fresh export: Sonny Styles is Rank 8 in the block ordering and 2nd by value.

**THE IDP EXPORT DOES CARRY POINT PROJECTIONS, AND THE RECORD USED TO DENY IT.**
`baseline_provenance.json` said "the IDP export carries a RANK, not a point projection. That
absence is the supply defect #51 measured". `1yr. Proj` and `3yr. Proj` are populated on
**438 of 438** rows in both IDP exports -- the absence was the old PDF parse's, not the
vendor's. `#474` has the board measurement: IDP anchored on the trade_value fallback went
62 rows -> 0 and on a real points VOR 0 -> 114, with no code change at all.

**Offensive scoring does not change IDP numbers**, so one IDP export serves all four offensive
SCORING formats -- the owner confirmed it on the site ("the offense scoring settings dont seem
to modify these numbers at all"). The four OFFENSIVE exports do differ, and substantially:
TE-premium moves Brock Bowers from 47th to 11th, and 361-384 rank rows differ between every
pair.

**SUPERFLEX IS A DIFFERENT AXIS AND IT DOES MOVE IDP.** `#474` measured **363 of 438 rows**
differing between the 1QB and superflex IDP exports, delta -2.5..+1.1, mean -0.17 -- which is
why there are two IDP exports here and two committed IDP pool files, not one of each. CAVEAT,
stated because it bounds the figure: the two captures are a day apart, so that delta conflates
the superflex toggle with one day of market movement and is an UPPER bound on the toggle.

**THE COMMITTED FILE IS THE POSITIVE PORTION, WHICH IS WHY ITS ROW COUNT IS NOT THE EXPORT'S.**
`3D Value +` goes negative -- 160 of 394 rows in the PPR offense export, 309 of 438 in the IDP
superflex one. `#465c` measured three treatments by FAILURE COUNT (keep them: 21; withhold
the value: 25; **truncate at zero: 22**) and truncation won. **TRUNCATE WHAT, THOUGH -- THE
COLUMN OR THE ROW? `#474` GOT THAT WRONG ONCE AND MEASURED ITS WAY BACK.** The two IDP files
truncate the COLUMN: all 438 rows are kept, `trade_value` is present on the 131 rows priced at
or above zero and ABSENT on the rest -- never 0.0, which would be a measured zero (`#187`).

The seven OFFENSIVE files truncated the ROW until `#476`, **which dropped players carrying a
real points projection**: 147 of the 160 rows cut from the PPR export project non-zero points,
Matthew Stafford at **262** among them, Kirk Cousins at 260, Geno Smith at 234. They are priced
below zero in DYNASTY value because they are old, which is a correct dynasty judgment and not a
reason the pool should be unable to see them -- `build_available_pool` admits on "points OR
trade value" exactly so a player with points and no value still gets a row, and its docstring
records the identical defect at K/DEF, where a vendor subset became "a permanent allowlist".
**All nine vendor files now truncate the column**, and `#476` measured what that bought on a
superflex board: priced quarterbacks **39 -> 53**, all 53 the export publishes, against the 32
a 16-team superflex league starts.

**THE EXPORT'S OWN `Rank` IS USABLE FOR THE OFFENSIVE FILES AND NOT FOR THE IDP ONE** -- checked
on every file rather than assumed. All seven offensive exports carry `Rank` 1..394, contiguous
and monotonic in `3D Value +`, agreeing with the previously committed files on 234 of 234
shared rows. The IDP export does not, for the block-ordering reason above. `#476`'s converter
asserts the monotonicity per file and refuses rather than importing a block ordering by
accident.

What `#465c` actually rejected was WITHHOLDING THE ROW, which at the time left those rows with
nothing at all, because IDP carried no points yet. Its sentence is still worth re-reading --
withholding "CAMOUFLAGED" the gap "by pulling offense down toward IDP's level", because
coverage is a POPULATION property, a reference line other measurements are read against. That
argument is untouched by column-truncation: the same 131 IDP rows carry a trade_value either
way. Nothing recorded any of this until `#474` went looking and found it in a commit message.

## Source

Draft Sharks (draftsharks.com) Dynasty Rankings, CSV export. The same tool `data_merger`'s
`parse_draftsharks_pdf()` reads as a PDF -- that parser reconstructs rows by trusting two
interleaved PDF text columns stay in order, so a layout change attaches the wrong player's
numbers to a name, silently. The CSV removes that risk.
