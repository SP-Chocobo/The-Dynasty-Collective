"""Which external valuation sources can refresh THEMSELVES, and what comes back (`#471`).

THE OWNER ASKED FOR A VERIFICATION REFRESH that pulls "full sync + external valuation sources"
(2026-12-28). `#470` built the live-draft half and recorded that the external half had **no
fetcher at all** -- every one of these sources arrives by upload, through `/external-source`.
This is that fetcher, and it covers exactly ONE source, for a reason this repo had already
resolved before the question was asked again.

WHY ONE. `data/baseline/external/*/ATTRIBUTION.md` is the record, and it is explicit:

  * **DynastyProcess** is "an open-data repository ... licensed GPL-3.0. Pulled directly from
    `files/values-players.csv` ... via GitHub's raw content host -- a public, unauthenticated,
    no-login endpoint the repository itself describes as 'open-data' ... which is why this
    lives in git as-is rather than as a facts-only extraction." An automated pull is the same
    access a person makes by hand.
  * **KeepTradeCut** refuses, on its own authority rather than this sandbox's. Tested at `#471`,
    with the host on the environment's allowlist: keeptradecut.com answers 200 and serves real
    HTML, but `/dynasty-rankings/player-pool` -- the endpoint holding the values -- answers
    **403**, and `robots.txt` disallows that exact path while allowing the rest of the site. The
    rankings page is deliberately value-free (`var playersArray = []`, filled client-side from
    the disallowed endpoint), so `Allow: /` reaches no values either. Two independent signals
    agreeing is a stated policy, not an obstacle: the route this repo RESOLVED is facts-only
    extraction from PDFs the owner exports himself, and that stands.
  * **FantasyPros** needs an account. **ESPN** is a staff article, not an export.

So `WHY_NOT` is not a list of things nobody got round to. Each entry is a decision with a
record behind it, which is why this module states the reason rather than the absence (`#187`)
and why a surface can show the owner why a source will not refresh without anyone having to
re-litigate it.

NOTHING HERE WRITES. `data_merger.replace_external_export` is the one writer, it is atomic, and
it already knows the exact filename each source's composite reads -- saved under any other name
a refresh becomes a SECOND opinion from the same source rather than a fresher one, because
`load_external_values` never dedupes within a source. This module produces bytes in the shape
that function expects and hands them over (`#126`).
"""
from __future__ import annotations

import csv
import io
import urllib.error
import urllib.request
from typing import Optional

import data_merger

#: No identifying anything. A public CSV needs no account, and this app's own rule is that
#: nothing about the owner reaches an outside service -- so the agent string names the program
#: and nothing else.
USER_AGENT = "dynasty-front-office/1.0"

#: Seconds. Generous rather than tight: a slow answer that arrives is worth more than a fast
#: failure, and the caller is a button the owner pressed, not a page load.
TIMEOUT_SECONDS = 60


class SourceFetchError(RuntimeError):
    """A fetch that could not produce a usable export, carrying WHY in its message."""


#: `#471`: EVERY SOURCE THAT CAN REFRESH ITSELF, and how. `columns` maps the vendor's own
#: header to the one `external_upload_targets` reads; anything not named is dropped, which is
#: what the attribution means by "trimmed to the columns this app actually uses".
FETCHABLE: dict[str, dict] = {
    "dynastyprocess": {
        "url": ("https://raw.githubusercontent.com/dynastyprocess/data/master/files/"
                "values-players.csv"),
        # vendor column -> ours. `scrape_date` becomes `source_date` because that is the
        # vendor's OWN date for the data, not the date this copy was pulled -- the
        # distinction the attribution draws and the one `_recency_weight` reads.
        "columns": {
            "player": "name",
            "pos": "position",
            "team": "team",
            "ecr_1qb": "ecr_1qb",
            "ecr_2qb": "ecr_2qb",
            "value_1qb": "value_1qb",
            "value_2qb": "value_2qb",
            "scrape_date": "source_date",
        },
        # DROPPED, named so a reader knows they were seen and not missed: age, draft_year,
        # ecr_pos, fp_id. The committed copy has never carried them.
        "licence": "GPL-3.0 open data (dynastyprocess/data)",
    },
}

#: `#471`: EVERY OTHER SOURCE, AND WHY IT WILL NOT REFRESH ITSELF. A reason, never a blank
#: (`#187`), and each one is a decision already recorded in that source's own ATTRIBUTION.md
#: rather than a judgement made here.
WHY_NOT: dict[str, str] = {
    "keeptradecut": (
        "keeptradecut.com itself is reachable, but the endpoint that holds the values "
        "(/dynasty-rankings/player-pool) answers 403 and the site's robots.txt names that exact "
        "path as disallowed while allowing the rest of the site. The rankings page is "
        "deliberately value-free, so there is nothing to read from the HTML either. Refresh it "
        "by exporting the PDFs from your own session and uploading them -- which is the route "
        "data/baseline/external/keeptradecut/ATTRIBUTION.md already settled"),
    "fantasypros": (
        "There IS a public API and a free key works, which this entry used to deny -- but the "
        "free tier answers with 10 rows of 439 ('limit': 10, 'count': 439, 'tier': 'free'), a "
        "hard cap rather than a shortened list, so it cannot refresh a 439-row source. "
        "Measured 2026-12-29 at `#473`. Premium (500 requests/day, full responses) would lift "
        "it and has not been purchased. Until then, export the CSV from your own session and "
        "upload it -- that route is exact and needs no key"),
    "espn": (
        "ESPN's dynasty values come from a staff article rather than an export, so there is no "
        "file to fetch. It is carried as a named source without being an upload target"),
}


def source_states() -> dict[str, dict]:
    """Every external source the composite reads from a file -> whether it can refresh itself.

    DERIVED FROM `external_upload_targets`, so a source added there cannot quietly go
    unaccounted for: it will appear here with `fetchable` False and a reason saying nobody has
    recorded one, which is a louder absence than being missing from a hand-written list.
    """
    out: dict[str, dict] = {}
    for source, filename in sorted(data_merger.external_upload_targets().items()):
        spec = FETCHABLE.get(source)
        out[source] = {
            "source": source,
            "label": data_merger.EXTERNAL_SOURCE_LABELS.get(source, source),
            "filename": filename,
            "fetchable": spec is not None,
            "url": (spec or {}).get("url"),
            "why_not": None if spec else WHY_NOT.get(
                source,
                f"nothing records whether {source} can refresh itself. It is an upload target "
                f"with no entry in external_fetch.FETCHABLE or WHY_NOT, so this is an unanswered "
                f"question rather than a settled no"),
        }
    return out


def _rows_in_our_shape(source: str, raw: bytes) -> tuple[list[dict], list[str]]:
    """The vendor's CSV re-read into this app's own columns, or raise with the reason.

    REFUSES A RESHAPED EXPORT RATHER THAN GUESSING AT IT (`#201`: no silent fallback). A vendor
    that renames a column would otherwise produce a file of empty values that `load_external_values`
    accepts and the composite reprices everyone against -- a plausible file about nothing, which
    is the exact failure mode `engine-measurement` opens with.
    """
    spec = FETCHABLE[source]
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise SourceFetchError(
            f"{source}'s export is not UTF-8 text ({exc}), so it is not the CSV this expects") \
            from exc
    reader = csv.DictReader(io.StringIO(text))
    header = list(reader.fieldnames or ())
    missing = [c for c in spec["columns"] if c not in header]
    if missing:
        raise SourceFetchError(
            f"{source}'s export no longer carries {missing}. Its header is {header}, and the "
            f"mapping in external_fetch.FETCHABLE expects {sorted(spec['columns'])} -- the "
            f"vendor reshaped the file, so nothing was written. Mapping it blind would produce "
            f"a column of blanks the composite would reprice against")
    ours = [spec["columns"][c] for c in spec["columns"]]
    rows = [{spec["columns"][c]: row.get(c, "") for c in spec["columns"]} for row in reader]
    if not rows:
        raise SourceFetchError(
            f"{source}'s export parsed to zero rows. An empty file would wipe this source's "
            f"opinion out of the composite, which is not the same as refreshing it")
    return rows, ours


def _as_csv(rows: list[dict], columns: list[str]) -> bytes:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=columns, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue().encode("utf-8")


def _existing_row_count(source: str) -> Optional[int]:
    """How many rows the copy on disk carries, or None if there is none to compare against.

    `#187`: None is "there was nothing here before", which is a different fact from zero and
    must not be reported as a coverage collapse.
    """
    try:
        path = (data_merger.external_values_dir() / source
                / data_merger.external_upload_targets()[source])
        if not path.exists():
            return None
        with open(path, newline="", encoding="utf-8") as handle:
            return sum(1 for _ in csv.DictReader(handle))
    except (KeyError, OSError, UnicodeDecodeError):
        return None


def fetch_source(source: str, *, opener=None) -> dict:
    """Pull one source's export, map it, and replace the tracked file. Returns a report.

    `{"source", "ok", "rows", "was", "source_date", "path", "why"}` -- `rows` and `was` are
    counts so a caller can say what coverage did, `source_date` is the VENDOR's own date, and
    `why` names the cause when `ok` is False and is "" when it is not.

    COVERAGE IS REPORTED, NOT POLICED, and that is `sync_league`'s own precedent (its MANDATE
    2.1(b) block): a refresh that comes back with fewer players than the copy it replaces is
    recorded rather than refused, because which staleness a person would rather have is their
    call. Measured on the first real pull: 698 rows on disk, **574 live** -- a drop of 124,
    because the committed copy is 132 days old and carries players who have since left rosters.
    Refusing it would be this function deciding that 132-day-old breadth beats four-day-old
    accuracy, which nobody has argued for (`#56`).
    """
    if source not in FETCHABLE:
        # `was` IS LOOKED UP HERE TOO, and that is not belt-and-braces. It was hardcoded None
        # when this was written, which reads as "there was never anything here" -- while the
        # KeepTradeCut export it most often describes carries 499 rows. `#187`: None is a
        # different fact from a number, so a path that cannot know must not be the one that
        # answers. `refresh_all` disagreed with this function about the same source, which is
        # the `#126` half of the same mistake.
        return {"source": source, "ok": False, "rows": None,
                "was": _existing_row_count(source),
                "source_date": None, "path": None,
                "why": WHY_NOT.get(source, f"{source} has no fetch recorded either way")}
    url = FETCHABLE[source]["url"]
    was = _existing_row_count(source)
    try:
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        get = opener or urllib.request.urlopen
        with get(request, timeout=TIMEOUT_SECONDS) as response:
            raw = response.read()
    except (urllib.error.URLError, OSError, ValueError) as exc:
        # CARRIES ON WITH WHAT IS ON DISK AND SAYS SO -- the owner's ruling for the refresh,
        # and nothing has been written at this point, so the composite still reads the copy it
        # was already reading.
        return {"source": source, "ok": False, "rows": None, "was": was,
                "source_date": None, "path": None,
                "why": (f"{url} did not answer ({type(exc).__name__}: {exc}), so nothing was "
                        f"written and this source is still the copy you had")}
    try:
        rows, columns = _rows_in_our_shape(source, raw)
    except SourceFetchError as exc:
        return {"source": source, "ok": False, "rows": None, "was": was,
                "source_date": None, "path": None, "why": str(exc)}

    dates = {str(r.get("source_date") or "").strip() for r in rows}
    dates.discard("")
    path = data_merger.replace_external_export(source, _as_csv(rows, columns))
    return {"source": source, "ok": True, "rows": len(rows), "was": was,
            # The vendor's own date, and the NEWEST of them when a file carries several --
            # which is what every freshness surface means by "how old is this source".
            "source_date": max(dates) if dates else None,
            "path": str(path), "why": ""}


def refresh_all(*, opener=None) -> list[dict]:
    """Every fetchable source, pulled. Non-fetchable sources are reported, never skipped.

    A SOURCE THAT CANNOT REFRESH STILL APPEARS IN THE REPORT, carrying its reason. A list that
    silently held only the one source that works would tell the owner his valuation is as fresh
    as the one line he can see, which is the shape of absence this engine refuses everywhere
    else (`#187`).
    """
    # ONE CALL PER SOURCE, fetchable or not. This used to hand-build the non-fetchable record
    # here instead, which is how it came to report a coverage figure `fetch_source` denied
    # having (`#126`): two spellings of one answer, and the shorter one was wrong.
    return [fetch_source(source, opener=opener) for source in source_states()]
