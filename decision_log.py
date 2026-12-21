"""
Per-league record of every Moderator verdict — a plain audit trail so the
user can look back later and see whether the front office's calls actually
held up, rather than trusting the panel's track record from memory.

Kept dead simple: one JSON list per league, newest entries appended.
"""

from __future__ import annotations

import json
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Optional
import store_io


DECISIONS_DIR = Path("data/decisions")
OUTCOME_LABELS = ("Worked", "Didn't Work", "Mixed", "Too Early To Tell")


def _path(league_id: str) -> Path:
    return DECISIONS_DIR / f"{league_id}.json"


def _load(league_id: str) -> list[dict]:
    # #102: atomic, locked, and no longer able to turn a torn read into an empty store that the
    # next write persists -- see store_io's own docstring for the measurement.
    return store_io.read(_path(league_id), [])


@store_io.atomic(lambda league_id, *a, **k: _path(league_id))
def log_decision(
    league_id: str, question: str, verdict: dict, moderator_text: str,
    provider: str = "", model: str = "",
) -> None:
    """Append one decision. No-op if there's no league selected or no verdict to record
    (e.g. the Moderator errored, or didn't follow the structured format at all).

    provider/model record what actually produced this verdict, by the same rule
    app.append_message already applies to every chat message: a role can be reassigned to a
    different provider or model later, and an old record must keep showing who answered it
    rather than whatever is currently configured. Both default to empty so a caller that
    does not know (and every row written before this existed) stays valid -- absent means
    "not recorded", never "the default model".
    """
    if not league_id or not verdict:
        return
    DECISIONS_DIR.mkdir(parents=True, exist_ok=True)
    entries = _load(league_id)
    entries.append(
        {
            "ts": time.time(),
            "date": datetime.now().strftime("%Y-%m-%d"),
            "question": question,
            "recommendation": verdict.get("recommendation", ""),
            "conviction": verdict.get("conviction", ""),
            "reason": verdict.get("reason", ""),
            "dissent": verdict.get("dissent", ""),
            "risk": verdict.get("risk", ""),
            "recon": verdict.get("recon", ""),
            "price_ceiling": verdict.get("price_ceiling", ""),
            "alternative": verdict.get("alternative", ""),
            "moderator_text": moderator_text,
            "provider": provider,
            "model": model,
            "outcome": "",
            "outcome_note": "",
            "outcome_date": None,
        }
    )
    store_io.write(_path(league_id), entries)


@store_io.atomic(lambda league_id, *a, **k: _path(league_id))
def set_outcome(league_id: str, ts: float, outcome: str, note: str = "") -> bool:
    """Record how a past call actually played out — the missing piece that turns this
    from a pure audit trail into something the bots can learn from. `ts` identifies the
    entry (decisions have no separate int id; timestamp is already unique per entry)."""
    entries = _load(league_id)
    entry = next((e for e in entries if e.get("ts") == ts), None)
    if not entry:
        return False
    entry["outcome"] = outcome
    entry["outcome_note"] = note.strip()
    entry["outcome_date"] = datetime.now().strftime("%Y-%m-%d")
    store_io.write(_path(league_id), entries)
    return True


def search_decisions_with_outcomes(league_id: str, query: str, limit: int = 5) -> list[dict]:
    """Keyword-overlap search over decisions that actually have a recorded outcome — an
    unrated decision has nothing to teach a future one, so it's excluded rather than
    surfaced as if "no outcome yet" were itself informative."""
    if not query or not query.strip():
        return []
    query_words = {w for w in re.findall(r"[a-zA-Z0-9']+", query.lower()) if len(w) > 2}
    if not query_words:
        return []
    scored = []
    for entry in _load(league_id):
        if not entry.get("outcome"):
            continue
        haystack = f"{entry.get('question', '')} {entry.get('reason', '')}".lower()
        entry_words = set(re.findall(r"[a-zA-Z0-9']+", haystack))
        overlap = len(query_words & entry_words)
        if overlap:
            scored.append((overlap, entry))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [entry for _, entry in scored[:limit]]


def load_decisions(league_id: str) -> list[dict]:
    return _load(league_id)


#: WHAT A READER SEES OF A DECISION, in order: the heading and the field under it. ONE HOME
#: (`#126`), because this lived inside `app.py`'s Streamlit render path as a dict comprehension
#: -- so the columns, their order and their labels were unreachable without importing Streamlit,
#: which is the defect the retirement direction names (`#338`, `#411`).
#:
#: `dissent` IS ON THIS LIST AND WAS NOT ON THAT ONE (`#440`). `llm_engine`'s own prompt asks
#: the Moderator for it -- "DISSENT: <only if CONVICTION is Majority -- which analyst
#: dissented and why, one line>" -- `log_decision` has stored it since it was written, and
#: `pick_debate` reads it. The only LIVE surface a person reads dropped it silently; the sole
#: place it was ever drawn is a file under `mockups/`. It is the clearest case of the owner's
#: own rule there is: "other valid options" recorded, kept, and never shown.
DECISION_COLUMNS = (
    ("Date", "date"),
    ("Question", "question"),
    ("Call", "recommendation"),
    ("Conviction", "conviction"),
    ("Reason", "reason"),
    ("Dissent", "dissent"),
    ("Risk", "risk"),
    ("Recon", "recon"),
    ("Price ceiling", "price_ceiling"),
    ("Alternative", "alternative"),
    ("Outcome", "outcome"),
)

#: WHY A CELL IS EMPTY, per field, so a surface can say it rather than print a blank (`#187`).
#: Each of these is a real state with a cause, not a missing measurement: a Moderator that
#: reached consensus has no dissent to report, and a call nobody has judged yet has no outcome.
EMPTY_MEANS = {
    "dissent": ("no chair dissented on this call, or the Moderator did not name one -- "
                "DISSENT is asked for only when conviction is Majority"),
    "outcome": ("nobody has recorded how this call actually played out yet. That is a job for "
                "a person, not a measurement, and the bots weigh it on related questions "
                "once it exists"),
    "recon": "the Moderator named nothing further to check before acting",
    "price_ceiling": "this call put no price on anything, so there is no ceiling to hold to",
    "alternative": "the Moderator offered no second line to take instead",
    "risk": "the Moderator named no risk on this call",
    "reason": "this verdict was recorded without the reasoning behind it",
    "conviction": "this verdict was recorded without how strongly the panel held it",
    "recommendation": "this verdict was recorded without a call",
    "question": "this decision was recorded without the question that prompted it",
    "date": "this decision carries no date, which every record written here does",
}


#: WHY A LEAGUE HAS NO DECISIONS, which is not the same as a read that failed (`#187`). An
#: empty log is the ordinary state of a league nobody has asked the panel about yet, and a
#: surface that drew it as a blank would leave a reader wondering whether the store broke.
NO_DECISIONS_MEANS = (
    "no Moderator verdict has been recorded for this league yet. The log fills itself: every "
    "Full Prytaneum round and every Moderator Review writes one entry here when it returns a "
    "structured verdict"
)


def decision_rows(league_id: str) -> list[dict]:
    """Every decision this league has, NEWEST FIRST, one dict per row keyed by field name.

    NEWEST FIRST IS DECIDED HERE, not by a page. `log_decision` appends, so the store is
    oldest-first; `app.py` called `reversed()` inside its table comprehension, which put the
    ordering of a historical record inside a render path (`#338`).

    Each row carries the raw stored value. A consumer PLACES it and reaches for `EMPTY_MEANS`
    when it is empty -- this function does not substitute a dash, because the mark a surface
    uses for an absence is the surface's business and the REASON for it is this file's.
    """
    rows = []
    for entry in reversed(load_decisions(league_id)):
        rows.append({field: entry.get(field, "") for _label, field in DECISION_COLUMNS}
                    | {"ts": entry.get("ts")})
    return rows


def forget_decisions(league_id: str) -> None:
    """Delete this league's decision log entirely (used by hard league delete)."""
    path = _path(league_id)
    if path.exists():
        path.unlink()
