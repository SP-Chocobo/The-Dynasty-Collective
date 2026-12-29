Source: KeepTradeCut (keeptradecut.com) Dynasty Rankings -- crowdsourced player/pick values
("from 29,049,714+ data points... provided by users like you," per the page's own header),
Superflex / .5 PPR format, TE Premium off.

**REFRESHED 2026-12-29 (`#472`), AND THE CAPTURE SHAPE CHANGED.** The previous copy was 10 PDF
exports of the paginated All Players view (ranks 1-50 through 451-500), captured 2026-08-20 and
131 days old by the time it was replaced. This one is five exports of the site's POSITION tabs
plus its picks view, captured within minutes of each other:

| export | rows | depth |
|---|---|---|
| QBs | 71 | to QB75 |
| RBs | 113 | to RB124 |
| WRs | 172 | to WR186 |
| TEs | 74 | to TE79 |
| Picks | 34 | 2027 Early 1st (6474) down to 2029 Late 4th (1227) |

**464 rows against the previous 499**, and the shortfall is not a shallower list: it is the
owner's print losing roughly two rows at every page break. Ranks **23, 24, 56 and 57** are
absent from all five files at the same spots, clipped at the paper edge. `missing_ranks` names
them per file; nothing is interpolated.

**THE FORMAT WAS READ OFF THE PAGE'S CHIP ROW, NOT OFF THE FILENAMES, AND NOT OFF THE FORMAT
LINE.** Each of the five carries `CROWDSOURCED SUPERFLEX` with no `TE+`. The format LINE
disagrees with the toggle and must not be trusted: a 1QB capture showed `1QB` chips under a
line reading "Superflex / .5 PPR", and a superflex capture showed the reverse. That line is
what `data_merger._KTC_FORMAT_RE` reads, which is worth knowing before anyone relies on it.
The owner also sent 1QB and TE-premium variants of the same lists; they are deliberately NOT
merged here, because KC Concepcion is 5211 in superflex and 5853 in 1QB and blending them
would be two opinions wearing one name.

**THE PDFs HAVE NO TEXT LAYER, so `parse_keeptradecut_pdf` could not read them.** Measured: 0
text-showing operators against 24,521 path operators, no `/Font` resources -- every glyph is
drawn as Bezier curves. pypdf extracts nothing; poppler's `pdftotext` extracts four characters
from a four-page file. `keeptradecut_ocr.py` renders at 300dpi and OCRs instead, validating
every row against three independent checks. Soundness, measured against the copy it replaced:
**Pearson r = 0.93 across 408 overlapping names**, with 93 of the previous top 100 present (3
of the 7 absent are 2026 picks that no longer exist). An export that does carry text should go
through `parse_keeptradecut_pdf`, which is exact; this module is for the case where that one
is blind.

No per-row date is printed on the page, just a relative "updated N minutes ago", so source_date
is the capture date as before.

**THIS PARAGRAPH SAID "KTC's own API is blocked FROM THIS ENVIRONMENT (confirmed directly:
`CONNECT tunnel failed, 403`)" AND IT BLAMED THE WRONG PARTY.** Re-tested 2026-12-29 at
`#471`, after `keeptradecut.com` was added to the environment's allowlist: the host answers
**200** and serves real HTML (4.58 MB, certificate `CN=keeptradecut.com`, GoDaddy-issued,
verify ok). What refuses is the DATA endpoint, and it refuses on KTC's own authority:

    GET /dynasty-rankings/player-pool?v=<version>&sr=2   ->  403 Forbidden   (9 bytes)

and `robots.txt` names that exact path, while allowing the rest of the site:

    User-agent: *
    Allow: /
    Disallow: /dynasty-rankings/player-pool
    Disallow: /dynasty-rankings/histories

The distinction is the whole point, because the two readings imply OPPOSITE actions. "Our proxy
blocks it" means allowlist the host and the problem is solved -- that was tried, and it was not.
"KTC refuses the endpoint and says so in robots.txt" means no allowlist will ever help, and the
PDF route below is not a workaround for a sandbox limitation but the actual answer. The rankings
HTML is deliberately empty of values (`var playersArray = []`, filled client-side from the
disallowed endpoint), so there is nothing to read from the page that `Allow: /` covers.

KTC, like FantasyPros, sits behind normal site access rather than an open-data license -- same
class of concern already worked through for Draft Sharks/DynastyProcess/FantasyPros earlier
in this effort. Applying that same resolved policy: facts-only extraction (rank/name/asset
type/position/tier/value/trend), never the site's own page/branding, attributed here rather
than re-litigating the question each time a new vendor comes up.

The full ~500-entry list is included, minus one row (rank 500, a deep WR) that couldn't be
parsed unambiguously -- see the parsing note below -- rather than padded out with a guess.
dynasty_superflex_halfppr.csv's value column is
KTC's own 0-9999ish crowdsourced market-value scale, not comparable to Draft Sharks' 0-100,
DynastyProcess's ~0-10000 (different formula, different inputs), or FantasyPros' rank/tier --
rides alongside those as its own labeled opinion (see DataMerger.external_player_values),
never blended into any other source's numbers. asset_type separates named players from
rookie/future pick slots on the same list and scale (same shape as Draft Sharks' own Trade
Value Chart, just KTC's crowd instead of Draft Sharks' own model).

Parsing note: KTC's page renders each row's VALUE and RANK back-to-back with no separating
space in a flat text extraction (e.g. "9998" + "1" -> "99981" for the #1 overall asset).
parse_keeptradecut_pdf in data_merger.py splits these using the fact that the list is
strictly rank-ordered -- confirmed exactly against 499 of 500 real rows pulled here, 0
ambiguous splits among those -- rather than guessing at a fixed digit count that would break
as soon as a value crossed a digit-count boundary (e.g. 999 -> 1000). The one exception: the
very last row (rank 500, "Odell Beckham WR244 T19 357649 28") doesn't end in "500" the way
every other row in that chunk ends in its own expected rank, and no other plausible split of
"357649" makes sense either (a value of 357 fits the tier's declining trend, but no rank near
500 is consistent with the remaining digits) -- left out rather than guessed at.
