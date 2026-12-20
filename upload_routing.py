"""Where an uploaded file goes, and WHY -- decided once, for every surface that accepts one.

This decision used to live inline in `app.py`'s sidebar: 300 lines of non-comment code that
sniffed a kind, chose a destination pool, noticed an ambiguous dynasty-vs-redraft export, and
filed anything unrecognised as reference material. None of it was reachable without Streamlit,
so a second surface could not accept an upload without copying the reasoning -- and a copied
routing rule is the defect family that nine of the last twelve register items belong to
(`#126`). The reasoning is here; a page places the result (`#338`).

IT DECIDES AND IT DOES NOT WRITE. `decide()` reads a staged file and returns an
`UploadDecision`; `apply()` is the only function here that moves anything, and it moves only
what a decision already named. The split is what lets the decision be tested without a
destination, and it is what lets a page show a user where a file is ABOUT to go before it goes
there.

THE MODERATOR IS NOT CALLED FROM HERE, deliberately. `app.py` asks an LLM to adjudicate the one
ambiguous case (a PDF whose table parses as Dynasty Rankings while its own first page says
REDRAFT); this layer returns `HELD` with the excerpt and a row of the parser's own output, and
the surface decides whether to ask anyone. So the routing rule is testable with no API key, and
a surface with no LLM wired up is not obliged to guess -- `HELD` carries its reason and the file
stays staged (`#187`).

THE FIVE DESTINATIONS ARE EXHAUSTIVE and every one of them carries a reason. There is no sixth
state meaning "nothing happened": a file that cannot be parsed is REFERENCE with the parse error
as its reason, and a Free Agent Finder export with no league to attach to is NEEDS_LEAGUE rather
than a silent drop.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import data_merger

# -- the destinations a decision can name ----------------------------------------------------
#
# Spelled as constants rather than bare strings at the comparison sites: a page that tests
# `decision.destination == "pool_shared"` against a typo gets a silently-false branch, and the
# page-contract gate cannot see a string literal that never matches anything.
POOL_SHARED = "pool_shared"    # format-based: any league on this format reads it
POOL_LEAGUE = "pool_league"    # tied to ONE league's actual roster
REFERENCE = "reference"        # not a recognised export; kept for the panel to read
HELD = "held"                  # parses, but its own text contradicts its table -- needs a call
NEEDS_LEAGUE = "needs_league"  # league-specific data with no league selected

DESTINATIONS = (POOL_SHARED, POOL_LEAGUE, REFERENCE, HELD, NEEDS_LEAGUE)

# The three suffixes `data_merger.load_projection_file` will even attempt. Everything else is
# reference material by shape, before any parse is tried.
PARSEABLE_SUFFIXES = (".pdf", ".csv", ".json")

# A sniffed kind that is tied to one league's roster rather than to a scoring format. Derived
# as a set rather than tested inline, so adding a league-specific tool to data_merger's sniffer
# does not leave this routing rule reading the old list.
LEAGUE_SPECIFIC_KINDS = ("free_agents",)

# What each sniffed kind is CALLED when a page says what it recognised. A page that printed the
# raw kind would say "free_agents", and a page that spelled the label itself would be a second
# home for it (`#126`). An unmapped kind falls back to the raw spelling rather than to a blank.
KIND_LABELS = {
    "rankings": "a Dynasty Rankings export",
    "trade_value_chart": "a Trade Value Chart export",
    "free_agents": "a Free Agent Finder export",
}

# How many characters of a contradicting first page travel with a HELD decision. The excerpt is
# shown to a person and, where a surface has one wired up, handed to a Moderator; it is not
# stored, and it is not what gets parsed.
EXCERPT_CHARS = 1500

REASON_UNSUPPORTED_SUFFIX = "not a .pdf/.csv/.json export, so no parser was tried"
REASON_NO_LEAGUE = (
    "this is a Free Agent Finder export, which is tied to one league's actual roster -- "
    "select a league first, then upload it again"
)
REASON_CONTRADICTS_ITSELF = (
    "its table parses as Dynasty Rankings, but its own first page says REDRAFT and never says "
    "DYNASTY -- importing it as dynasty data would give the wrong signal"
)


@dataclass(frozen=True)
class UploadDecision:
    """One file's destination and the reason for it. Never carries a parsed frame: the only
    path that needs one is the Moderator's corrected-CSV rewrite, which is not this layer's
    to make."""

    destination: str
    reason: str
    kind: Optional[str] = None
    league_id: Optional[str] = None
    excerpt: Optional[str] = None
    example_row: Optional[str] = None

    def __post_init__(self) -> None:
        # `#187` as an assertion rather than as a convention. A blank reason is the exact shape
        # this repo keeps finding on surfaces: a state crossed the boundary and its reason did
        # not (`#368`).
        if self.destination not in DESTINATIONS:
            raise ValueError(f"unknown destination {self.destination!r}; expected one of {DESTINATIONS}")
        if not (self.reason or "").strip():
            raise ValueError(f"a {self.destination} decision was built with no reason")
        if self.destination == POOL_LEAGUE and not self.league_id:
            raise ValueError("a pool_league decision names no league")

    @property
    def lands_in_a_pool(self) -> bool:
        """True when this file becomes valuation data. Reference material and held files do
        not -- which is why neither belongs in an upload batch's file list."""
        return self.destination in (POOL_SHARED, POOL_LEAGUE)


def kind_label(kind: Optional[str]) -> str:
    """What to call a sniffed kind in a sentence. Falls back to the raw spelling for a kind
    nobody has labeled yet -- which reads badly but says something true, where a blank would
    leave a page asserting it recognised nothing."""
    if not kind:
        return "an unrecognised export"
    return KIND_LABELS.get(kind, kind.replace("_", " "))


# The spelling `upload_batches` stores and `data_merger` looks a stated as-of date up by. Both
# ends have to agree on it or the date a user typed silently dates nothing -- so this is the
# reader's own function, not a copy of it that a test would then have to police (`#126`).
pool_relpath = data_merger.relative_to_cwd


def league_projections_dir(league_id: str) -> Path:
    """Draft Sharks data is tied to one league's roster/format -- never share it across
    leagues."""
    return data_merger.PROJECTIONS_DIR / league_id


def staging_dir() -> Path:
    """Where a file sits while its kind is being sniffed. Not a destination: everything here is
    either moved by `apply()` or left behind by a HELD decision for a later call."""
    return data_merger.PROJECTIONS_DIR / "_staging"


def stage(filename: str, data: bytes) -> Path:
    """Put an uploaded file where its kind can be sniffed, and return where it went.

    A SURFACE DOES NOT TOUCH THE FILESYSTEM ITSELF (`#412`). `server.py` is held to that by
    `test_no_handler_writes_directly`, which forbids every write call in a handler so the one
    atomic-write mechanism cannot be bypassed -- and staging an upload is the server's only
    reason to write at all. The name is reduced to its basename here rather than at the call
    site: a multipart filename is attacker-controlled, and `../` in it would otherwise choose
    the directory.
    """
    directory = staging_dir()
    directory.mkdir(parents=True, exist_ok=True)
    landed = directory / Path(str(filename)).name
    landed.write_bytes(data)
    return landed


def staged_rows() -> list[dict]:
    """Every file still sitting in staging, each carrying the reason it is still there.

    `#431`. `apply()` moves a file ONLY when its decision names a pool, so REFERENCE, HELD and
    NEEDS_LEAGUE all stay behind -- OBSERVED, not assumed: a pooled rankings CSV left the
    directory empty, while a reference file and a held PDF both remained. Nothing read this
    directory, so a HELD file -- the one outcome this project refuses to guess at and the one a
    person has to act on -- was reported once on the upload response and then existed only as
    bytes on disk with its reason nowhere.

    THE FILE IS THE RECORD (`#126`). The reason is re-derived by `decide()` rather than written
    into a sidecar or a ledger, so there is no second copy to drift from the rule and no new
    runtime store to decide about (`#394`). `decide` reads only the file, so it answers now what
    it answered when the upload landed.

    A file that cannot be decided at all is still REPORTED, with that as its reason: a staged
    file nobody can explain is exactly what this list exists to surface (`#187`).
    """
    directory = staging_dir()
    if not directory.exists():
        return []
    rows = []
    for path in sorted(directory.iterdir()):
        if not path.is_file():
            continue
        try:
            decision = decide(path)
            destination, reason = decision.destination, decision.reason
        except Exception as exc:                       # noqa: BLE001 -- reported, never hidden
            destination, reason = HELD, (
                f"this file is in staging and cannot be read well enough to say why: "
                f"{type(exc).__name__}")
        rows.append({"name": path.name, "destination": destination, "reason": reason})
    return rows


def discard(path: Path) -> None:
    """Drop a staged file whose decision needs it no longer. Never used on a HELD or
    NEEDS_LEAGUE file: those are waiting for something, and deleting them destroys what they
    are waiting for."""
    Path(path).unlink(missing_ok=True)


def destination_dir(decision: UploadDecision) -> Optional[Path]:
    """The directory a decision names, or None when it names no pool. None is a real answer
    here -- REFERENCE, HELD and NEEDS_LEAGUE all legitimately have no pool -- so callers test
    `lands_in_a_pool`, not truthiness of a path."""
    if decision.destination == POOL_SHARED:
        return data_merger.global_projections_dir()
    if decision.destination == POOL_LEAGUE:
        return league_projections_dir(str(decision.league_id))
    return None


def _contradicting_excerpt(path: Path) -> Optional[str]:
    """The first page of a PDF that says REDRAFT and never says DYNASTY, or None.

    Draft Sharks' own exports self-label in their title text, which is why this is worth
    reading: the rankings sniffer identifies a table by its SHAPE, and a redraft export has the
    same shape as a dynasty one. Confirmed against a real "Redraft > IDP" export that parsed
    without error and silently mislabeled two columns.
    """
    import pypdf

    try:
        first_page = pypdf.PdfReader(str(path)).pages[0].extract_text() or ""
    except Exception:
        # An unreadable first page is not a contradiction. The table already parsed; nothing
        # here is evidence against it.
        return None
    upper = first_page.upper()
    if "REDRAFT" in upper and "DYNASTY" not in upper:
        return first_page[:EXCERPT_CHARS]
    return None


def _example_row(frame) -> Optional[str]:
    """One row of the PARSER'S OWN output, for a person to weigh the labeling against.

    Deterministic on purpose. Where a surface asks a Moderator about a held file, this is what
    gets shown and confirmed -- never an LLM's restatement of the numbers, which it would be
    free to misremember. Only the labeling is ever in question here; the figures are whatever
    the parser already extracted.
    """
    if frame is None or frame.empty:
        return None
    row = frame.iloc[0]
    return (
        f"{row.get('name', '?')} ({row.get('team', '?')} {row.get('position', '?')}): "
        f"parsed as rank={row.get('rank')}, \"1yr projection\"={row.get('projection')}, "
        f"\"3yr projection\"={row.get('proj_3yr')}, trade_value={row.get('trade_value')}"
    )


def decide(path: Path, *, league_id: Optional[str] = None) -> UploadDecision:
    """Where the staged file at `path` belongs, and why. Reads; writes nothing.

    `league_id` is the league a surface currently has selected. It is consulted ONLY for a
    league-specific kind -- a Dynasty Rankings export routes to the shared pool whatever league
    is open, because it is keyed to a scoring format and not to anybody's roster.
    """
    path = Path(path)
    if path.suffix.lower() not in PARSEABLE_SUFFIXES:
        return UploadDecision(destination=REFERENCE, reason=REASON_UNSUPPORTED_SUFFIX)

    try:
        frame, kind = data_merger.load_projection_file(path)
    except Exception as exc:
        # The parser's own message, carried through verbatim. It names the format it refused to
        # guess at, which is the only thing that tells a user whether to re-export or to stop
        # trying -- a generic "could not read that" does not.
        return UploadDecision(destination=REFERENCE, reason=f"no supported export parsed from it: {exc}")

    if kind in LEAGUE_SPECIFIC_KINDS:
        if not league_id:
            return UploadDecision(destination=NEEDS_LEAGUE, reason=REASON_NO_LEAGUE, kind=kind)
        return UploadDecision(
            destination=POOL_LEAGUE, kind=kind, league_id=league_id,
            reason="a Free Agent Finder export reads this league's actual roster, so it applies "
                   "to this league only",
        )

    if kind == "rankings" and path.suffix.lower() == ".pdf":
        excerpt = _contradicting_excerpt(path)
        if excerpt:
            return UploadDecision(
                destination=HELD, kind=kind, reason=REASON_CONTRADICTS_ITSELF,
                excerpt=excerpt, example_row=_example_row(frame),
            )

    return UploadDecision(
        destination=POOL_SHARED, kind=kind,
        reason=f"{kind_label(kind)} is keyed to a scoring format rather than to a roster, so it "
               "goes to the shared pool that every league on that format reads",
    )


def apply(decision: UploadDecision, path: Path) -> Optional[Path]:
    """Move the staged file to the pool its decision named. Returns where it landed, or None
    when the decision named no pool and the file was left exactly where it was.

    The only writer here, and it decides nothing: a caller that wants a different destination
    changes the decision, not this. A HELD file is deliberately left staged rather than moved
    or deleted -- it is waiting for a judgment, and deleting it would make that judgment
    unavailable.
    """
    if not decision.lands_in_a_pool:
        return None
    dest_dir = destination_dir(decision)
    assert dest_dir is not None, f"{decision.destination} lands in a pool but names no directory"
    dest_dir.mkdir(parents=True, exist_ok=True)
    landed = dest_dir / Path(path).name
    Path(path).replace(landed)
    return landed


# The fields whose meaning survives a confirmed mislabeling. A Trade Value Chart and a Dynasty
# Rankings export put trade_value in the same column position either way, and identity fields
# cannot be mislabeled by a dynasty-vs-redraft mixup at all -- so these are kept and the
# projection columns, whose meaning IS in question, are dropped rather than shown under a label
# they may not have. Nothing is ever substituted for a dropped column (`#187`).
CORRECTED_COLUMNS = ("name", "team", "position", "rank", "trade_value")

CORRECTED_SUFFIX = ".corrected.csv"


def accept_held(decision: UploadDecision, *, decided_by: str) -> UploadDecision:
    """A HELD file judged correctly labeled after all -- the same shared-pool decision it would
    have had, carrying WHO decided rather than dropping the question silently.

    `decided_by` lands in the reason because the two resolutions of a held file are not
    equivalent evidence: a parser's mapping that a person re-confirmed and one a Moderator
    waved through are different facts, and a page that reports only "imported" cannot tell them
    apart afterwards.
    """
    import dataclasses

    if decision.destination != HELD:
        raise ValueError(f"only a held decision can be accepted; this one is {decision.destination}")
    return dataclasses.replace(
        decision, destination=POOL_SHARED, excerpt=None, example_row=None,
        reason=f"its table parsed as Dynasty Rankings and {decided_by} confirmed the labeling "
               "held up despite the contradicting title text",
    )


def apply_corrected(decision: UploadDecision, path: Path, *, decided_by: str) -> Path:
    """A HELD file judged MISLABELED: keep the fields whose meaning is not in question, drop the
    ones that are, and write the result into the shared pool as a CSV.

    A CSV rather than the original PDF, so a future reload parses the already-corrected data
    directly instead of re-deriving the same wrong labels from the PDF's raw text every time.
    The staged original is removed, because leaving it in a pool would reintroduce exactly the
    labeling this call just rejected.
    """
    if decision.destination != HELD:
        raise ValueError(f"only a held decision can be corrected; this one is {decision.destination}")
    path = Path(path)
    frame, _kind = data_merger.load_projection_file(path)
    keep = [c for c in CORRECTED_COLUMNS if c in frame.columns]
    dest_dir = data_merger.global_projections_dir()
    dest_dir.mkdir(parents=True, exist_ok=True)
    landed = dest_dir / (path.stem + CORRECTED_SUFFIX)
    frame[keep].to_csv(landed, index=False)
    path.unlink(missing_ok=True)
    return landed


def held_from_record(record: dict) -> UploadDecision:
    """Rebuild the HELD decision a surface parked while waiting for a judgment.

    A surface that holds a file cannot keep the decision object itself -- Streamlit's session
    state and a JSON queue both store plain data -- so it stores the fields and rebuilds here
    rather than each surface reconstructing a decision its own way. The reason is NOT taken from
    the record: it is this module's constant, so a stored record cannot carry a stale
    explanation of a rule that has since changed.
    """
    return UploadDecision(
        destination=HELD, reason=REASON_CONTRADICTS_ITSELF, kind=record.get("kind"),
        excerpt=record.get("excerpt"), example_row=record.get("example_row"),
    )
