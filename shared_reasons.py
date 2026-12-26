"""A reason true of a SET is stated once for the set.

`#187` says an absence carries its reason. It does not say that every cell restates it, and
restating it asserts something FALSE: that each measurement failed independently. When one fact
covers four cells -- no provider priced any of these players -- four copies of the sentence claim
four findings where there is one.

MEASURED 2026-12-26 at `#453`, across all 16 committed pages that carry one:

    .absent     56 occurrences    23 distinct reasons
    .currency    7 occurrences     1 distinct reason

with **13 within-page repeats on 8 pages**. The worst are not the most numerous but the longest:
`dashboard.html` states the same 327-character currency caveat in FOUR places, and `matchup.html`
the same 192-character unpriced sentence in four 9px value cells.

**THIS CORRECTS A FIGURE I PUBLISHED MYSELF.** An earlier pass reported "63 absences carrying
only 41 distinct reasons". Both halves were wrong: 63 conflated `.absent` with `.currency`, which
are different kinds of fact -- an absence has no value, a currency stamp has a value whose UNIT
needs saying -- and 41 was the sum of each page's distinct count, not the number of distinct
reasons, which is 24 across both classes. The defect was real; the magnitude was not. `#450` has
the same shape and `#451b` corrected it the same way.

WHY THERE IS NO CHARACTER THRESHOLD HERE (`#56`: a bound is not a threshold, and never invent a
magnitude). The obvious design is "lift anything over N characters", and N would be a number
nobody has argued for. The honest rule needs no magnitude: **repetition is itself the defect**,
because the second copy makes a claim about independence that is not true. So a reason appearing
more than once is stated once, whether it is 37 characters or 327.

WHEN THE LIFTED CELLS MUST BE MARKED, AND WHEN A MARKER IS NOISE (`#438`). After this change a
page can hold two kinds of dash: one that carries its own reason, and one that points at a note.
`#438` is the ruling that one rendering must not stand for two facts -- it was written about a
depth badge whose absence meant both "rated, fine" and "could not be rated". An unmarked dash
meaning either "my reason is in my title" or "my reason is in the note below" is that defect
exactly.

But that defect needs TWO kinds present to exist. A region whose every absence shares one reason
has nothing to confuse: the note says so for all of them and a superscript letter beside each is
decoration. So the rule is derived rather than chosen -- **a marker is needed exactly when the
region is ambiguous without one**, which is when there are two or more notes, or when some cell
keeps its own reason alongside them. The dashboard's four currency stamps are the all-one case
and take no marker; `landing.html`'s four pinned-model absences sit beside a fifth of another
kind and do.

That makes "lifted" and "marked" two different facts about a cell, so `marks` keeps them apart
the way `#187` demands: **a reason ABSENT from `marks` was not lifted; a reason present with an
EMPTY marker was lifted and needs none.** A caller that tests truthiness instead of `is None`
collapses the two and renders a lifted cell as though it still carried its own sentence.

WHAT THIS MODULE DOES NOT DO. It produces no markup. `plan` decides WHICH reasons are true of a
set and in what order their notes read; the page places them (`#338`). That split is why one
producer serves both the frozen pages in `ui_explore/round7/` and the rooms `server.py` renders
from those same builders.
"""
from __future__ import annotations

import collections
from typing import NamedTuple, Sequence

#: Markers are LETTERS, not digits. These sit beside figures -- a value column, a hero number,
#: the word "trade value" after a 95 -- and a superscript digit reads as part of the number.
#: `95` with a note marker must not render as something a reader can mistake for `95` raised to
#: a power or for `951`. Twenty-six is far past any region measured here (the largest is four).
MARKERS = "abcdefghijklmnopqrstuvwxyz"

#: `#187`, enforced rather than restated. An absence whose reason is blank is the exact thing
#: that rule forbids, and a producer that quietly skipped it would launder the defect into a
#: page that renders a bare dash. Raising names the rule so the next reader does not have to
#: guess which of the two legitimate blanks this was.
BLANK_REASON = ("`#187`: an absence must carry its reason. `plan` was handed a blank one, so "
                "either a cell has no reason (the defect that rule forbids) or a PRESENT value "
                "was passed in as though it were absent. Filter present values out before "
                "planning; do not pass an empty string for them")


class Note(NamedTuple):
    """One reason, stated once, and what it covers.

    `marker` is EMPTY when the region needs none -- see the module docstring. `cells` is the
    count the note is true of: a page may print it ("4 of 17 unpriced") or not, but the producer
    reports it either way, because a note that cannot say how much it covers cannot be checked
    against the page that places it.
    """

    marker: str
    reason: str
    cells: int


class Plan(NamedTuple):
    """What a region does with its reasons.

    `marks` answers TWO questions and keeps them apart (`#187`):

        reason not in marks     this cell was not lifted -- it carries its own sentence
        marks[reason] == ""     lifted, and the region needs no marker to stay unambiguous
        marks[reason] == "a"    lifted, and this is its marker

    So the test a page makes is `marks.get(reason, None) is None`, never truthiness. Truthiness
    collapses the first two, which renders a lifted cell as though it still carried its own
    reason -- the duplicate this module exists to remove, reintroduced by the caller.
    """

    marks: dict[str, str]
    notes: tuple[Note, ...]

    @property
    def lifted(self) -> int:
        """How many CELLS the notes cover, not how many notes there are.

        Two numbers a caller could mean by "how much did this lift", and the useful one is the
        cells: it is what the page stops restating. `len(notes)` is the other and is already
        one `len()` away.
        """
        return sum(n.cells for n in self.notes)

    def mark_for(self, reason: str) -> str | None:
        """The marker for a cell, or `None` when the cell keeps its own reason.

        THE ONE HOME FOR THAT THREE-WAY READ (`#126`), so no page spells the `is None` test
        itself and gets it wrong as a truthiness test. Pass the result straight to `absent`.
        """
        return self.marks.get(reason)


class Collector:
    """Pass one of `two_pass`: answers `None` to everything and writes down what it was asked.

    It is a `Plan` as far as a page is concerned -- same `mark_for`, same `notes` -- so the
    render needs no idea which pass it is in. Answering `None` is what makes pass one render
    exactly as the page did before `#453`, which is also why a page is safe to read at that
    point if a caller ever wants to.
    """

    def __init__(self):
        self.seen: list[str] = []
        self.notes: tuple = ()
        self.marks: dict[str, str] = {}

    def mark_for(self, reason: str) -> None:
        self.seen.append(reason)
        return None


def two_pass(render, *, adjacent: bool = True) -> str:
    """`render(marks) -> str`, called twice: once to learn the region, once to typeset it.

    THE ALTERNATIVE WAS A SECOND PLACE DECIDING WHAT IS ABSENT, and that is the defect this
    codebase keeps finding in new costumes (`#126`). A page cannot plan a region until it knows
    every reason the region will use, and the obvious way to get that list -- a helper that
    walks the same rows applying the same `if priced` tests -- is a second implementation of
    the question "is this cell absent". When the two disagree the page does not crash: it
    renders the SAME reason lifted in one cell and titled in another, which is `#438`'s defect
    with the two renderings one row apart.

    Rendering twice has one implementation and cannot disagree with itself. `mark_for` is
    called only on the branch that renders an absence -- Python evaluates a conditional
    expression lazily -- so what pass one records is exactly what pass two will typeset, in
    exactly the order the markup puts it.

    The cost is one extra render of a page that already renders in milliseconds. `#452` is the
    item that would care, and the Draft Room does not plan a region.
    """
    collector = Collector()
    render(collector)
    return render(plan(collector.seen, adjacent=adjacent))


def plan(reasons: Sequence[str], *, adjacent: bool = True) -> Plan:
    """Decide which of a region's reasons are stated once for the set.

    `reasons` is the reason of every ABSENT cell in the region, in the order the page will
    render them -- present values are not passed at all. A reason appearing more than once is
    lifted to a note; one appearing exactly once stays on its cell.

    MARKER ORDER FOLLOWS FIRST APPEARANCE, not count and not the alphabet. A reader meets the
    markers top to bottom, so the note list must read in that same order or the second note is
    found by searching. Ordering by count instead would make the markers move when a single
    cell changes, which is the kind of churn that makes a diff unreadable.
    """
    seen: list[str] = []
    counts: collections.Counter = collections.Counter()
    for raw in reasons:
        if not raw or not str(raw).strip():
            raise ValueError(BLANK_REASON)
        reason = str(raw)
        if reason not in counts:
            seen.append(reason)
        counts[reason] += 1

    repeated = [r for r in seen if counts[r] > 1]
    keeps_own = any(counts[r] == 1 for r in seen)
    #: THE AMBIGUITY TEST, and the whole of why a marker exists. Two or more notes, or one note
    #: beside a cell that kept its own reason, and a reader cannot tell which dash the note is
    #: about. Neither, and every dash in the region means the same thing.
    #:
    #: `adjacent` IS THE HALF THIS MODULE CANNOT SEE. Ambiguity is a property of the reasons and
    #: is computed here; DISTANCE is a property of the layout and only the page knows it. The
    #: matchup room is the case that proved it needs saying: its region is a two-column grid
    #: whose note sits below both columns, so "All 4 share one reason" with four unmarked dashes
    #: scattered above is a link a reader has to guess at. A page whose note sits directly
    #: beside its cells leaves this true and gets no marker it does not need.
    needs_marker = (not adjacent) or len(repeated) > 1 or (bool(repeated) and keeps_own)
    needs_marker = needs_marker and bool(repeated)

    if needs_marker and len(repeated) > len(MARKERS):
        # Not a silent truncation. A region with 27 distinct REPEATED reasons is not a region
        # whose notes anybody reads, and inventing a marker scheme for it here would be a
        # magnitude nobody has argued for (`#56`). Say so instead.
        raise ValueError(
            f"{len(repeated)} distinct repeated reasons in one region, and there are only "
            f"{len(MARKERS)} markers. A region needing more notes than the alphabet is not a "
            f"legibility problem a marker fixes -- split the region, or ask why one page is "
            f"reporting this many independent failures")

    marks: dict[str, str] = {}
    notes: list[Note] = []
    for reason in repeated:
        marker = MARKERS[len(notes)] if needs_marker else ""
        marks[reason] = marker
        notes.append(Note(marker=marker, reason=reason, cells=counts[reason]))
    return Plan(marks=marks, notes=tuple(notes))
