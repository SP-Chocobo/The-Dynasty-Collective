# The raw Draft Sharks exports, kept because the baseline schema drops most of them

These are the files as downloaded on 2026-12-28, before conversion. The engine's baseline
schema keeps eight columns:

    name, team, position, rank, projection, proj_3yr, trade_value, source_date

The export carries thirteen. **ADP, Bye, Age, 5yr. Proj, 10yr. Proj and the written DS
Analysis are dropped on import** -- not because they are worthless but because nothing
consumes them yet. They are kept here so that work does not start with a re-download, and so
a later reader can see exactly what the conversion discarded.

`time_horizon_adj` already consumes `proj_3yr` as a bounded nudge (`TIME_HORIZON_SLOPE = 0.20`,
dynasty leagues only), so 5yr and 10yr would extend a mechanism that exists rather than needing
a new one. What they should WEIGH is an owner decision, not a wiring one (`#56`).

## TWO THINGS THAT WILL BITE A FUTURE READER

**The `Rank` column in the IDP export is NOT a global rank.** It is a positional-block
ordering -- all DL descending, then LB restarting at the top, then DB. Importing it makes every
LB outrank every DL by block position alone. **Derive rank from `3D Value +`**, which
reproduces Draft Sharks' own site exactly. `#465` has the measurement.

**Offensive scoring does not change IDP numbers**, so one IDP export serves all four offensive
formats. The four OFFENSIVE exports do differ, and substantially: TE-premium moves Brock Bowers
from 47th to 11th, and 361-384 rank rows differ between every pair.

## Source

Draft Sharks (draftsharks.com) Dynasty Rankings, CSV export. The same tool `data_merger`'s
`parse_draftsharks_pdf()` reads as a PDF -- that parser reconstructs rows by trusting two
interleaved PDF text columns stay in order, so a layout change attaches the wrong player's
numbers to a name, silently. The CSV removes that risk.
