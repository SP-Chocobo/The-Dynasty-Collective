Source: KeepTradeCut (keeptradecut.com) Dynasty Rankings -- crowdsourced player/pick values
("from 26,622,552+ data points... provided by users like you," per the page's own header),
Superflex / .5 PPR format, TE Premium off. Pulled by the user as 10 PDF exports of the site's
own paginated view (ranks 1-50 through 451-500, in 50-row chunks), captured 2026-08-20 (no
per-row date is printed on the page, just a relative "updated N minutes ago").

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
