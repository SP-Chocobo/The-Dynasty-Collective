#!/usr/bin/env python3
"""THE LANDING PAGE, REBUILT AS WHAT IT ACTUALLY IS (`#347`).

THE OWNER'S CORRECTION, which is the whole reason this file exists and replaces `round5`'s:

    See you're not getting what I'm saying. This again just feels like a rebuild of the
    dashboard. The landing page just needs to say "these leagues need attention." "resync"
    "add league" and the connections options, no?
    ... league management and connections/setups too, maybe
    ... as in setting up new league, deleting leagues, and the like

That was the third miss on this surface, and the first two were the same mistake twice:
`round5/build_dashboard.py` rebuilt the in-league dashboard, and `round5/build_landing.py`
rebuilt the CLAIM BAND at twelve-league arity. Both are analysis. The landing page is not an
analysis surface at all -- it is the ENTRY AND MANAGEMENT page. Claim detail lives inside a
league; this page says which leagues want you and lets you operate the set.

    dashboard   ONE league, many facts   -> panels, a ledger, density
    round5 land MANY leagues, one claim  -> still analysis, just wider
    THIS PAGE   the LEAGUE SET itself    -> a list + the verbs that change it

So the content is: triage, resync, add, delete/archive, connections. Four of those five are
verbs. That is the tell -- a page whose job is mostly verbs is not a dashboard.

EVERY AFFORDANCE HERE WAS READ OUT OF `app.py` BEFORE IT WAS DRAWN. The hard law of this
project is that you may not invent a quantity; the same law applies to an ACTION, and a button
that promises something the engine cannot do is the same defect wearing a different hat. What
was checked, and what it changed about the drawing:

  Add a league     TWO REAL PATHS, not one. `app.py:2498` takes a raw Sleeper LEAGUE ID and
                   calls `client.get_league(id)` -- one league, appended. `app.py:2328`
                   `sync_leagues(username)` takes an account and REPLACES the whole list.
                   An earlier draft of this page had only the account path and would have
                   drawn "Add league" as a lie about what the button does.
  Delete           `app.py:1438 delete_league_completely` is REAL, LOCAL, and CONFIRMED
                   (`pending_delete_league_id`, app.py:3391). It is NOT a departure: its own
                   docstring says it never touches Sleeper, and a league you are still in
                   "will simply reappear, unsynced, next time they click Sync Leagues". The
                   page says that, because a delete button that reads as leaving the league
                   is the most expensive misunderstanding available on this surface.
  Archive/reorder  `league_prefs.toggle_archive` / `move_league` -- local, and Sleeper has no
                   concept of either (its own module docstring says so).
  Leagues you left `sync_leagues` diffs the fresh list against `order + archived` and sets
                   `left_league_ids`. Real, already computed, and currently has no surface.
  Connections      `providers.ids()` resolves to claude/gemini/openai ONLY after `llm_engine`
                   is imported (the registry is populated at its import, not at
                   `providers`'). Labels are read from the registry, never typed here:
                   openai's real label is "ChatGPT", which is not what I would have guessed.

WHAT THIS PAGE MAY STILL NOT DO. The round-6 forbidden list survives intact, and this surface
is where the worst of them is most tempting: N rows plus a summary is a shape that begs for a
portfolio grade. There is no cross-league total, no ranking of leagues by size, no score. The
headline is a COUNT of real things. Ordering is by RUNG (`front_claims.LADDER`), never by
figure, because two leagues' figures are different units wearing one label (`#341`).
"""
from __future__ import annotations

import glob
import importlib.util
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "ui_explore" / "round5"))

import claim_standing as CS
import design_system as ds
import front_claims as fc
import shared_reasons as SR  # `#453`: which reasons are true of a SET
# THE PROVIDER LIST IS READ, NEVER TYPED (`#348`, and the owner's rule that made it):
#
#     api keys need to be agnostic, not tied to specific models, companies, etc. if i wanted
#     to integrate kimi k2 or grok, that should not fight the language used
#
# `providers.py` is already a registry and already agnostic -- a frozen `Provider` dataclass
# with `id`, `label`, `key_field` and an `is_configured` callable. The registry is EMPTY at
# `providers`' own import and is populated at `llm_engine`'s (which is why this import is here
# and not decorative): `providers.ids()` returns `()` until then, and a page that read it too
# early would render an empty connections card and look correct.
#
# So this builder names no provider anywhere. It asks the registry for labels and credential
# names, which is how a provider registered tomorrow appears here with no edit to this file --
# and how I learned that openai's real label is "ChatGPT", which I would not have typed.
import bot_config
import llm_engine  # noqa: F401  -- imported for its registration side effect, not its API
import providers
# ONE HOME (`#126`) for the shared render vocabulary. The escaper, the absence grammar, the
# position pill, the brand mark and both build-time gates live in the dashboard builder.
from build_dashboard import WYRM, absent, esc, pill, reason_notes


def _by_path(name, path):
    """Load a module BY PATH, the same way every other round7 builder does and for the same
    reason: round5 and round7 both hold `build_landing.py` and `build_dashboard.py`, so a plain
    import binds by `sys.path` order.

    `tribal_glyphs` exists only in round7, so a plain import of IT would be unambiguous -- but
    the only way to make one work here is to put this directory on `sys.path`, and that would
    silently re-point the `from build_dashboard import ...` above at round7's copy. That import
    means ROUND5's on purpose (the shared render vocabulary lives there). So the cheap-looking
    fix breaks a binding three lines up, and an explicit path cannot be reordered into a
    different meaning.
    """
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


#: `#401`: the five room tabs wear these. Keyed by room name, so nothing translates (`#126`).
tg = _by_path("r7_tribal_glyphs", HERE / "tribal_glyphs.py")

TYPE_FLOOR_REM = 0.75          # 12px at a 16px root
NON_TEXT_FLOOR = 3.0           # WCAG non-text contrast
#: Every token this page uses as a MARK rather than as text -- the four row rails and the two
#: claim dots. Each must clear the non-text floor against the ground it is drawn on.
MARKS = (("hole rail", "gold-b"), ("bye rail", "gold"), ("thin rail", "tie-b"),
         ("quiet rail", "status-ok"), ("bye dot", "gold"), ("hole dot", "gold-b"))


def assert_marks_are_visible():
    """A rail nobody can see is not a quiet rail, it is a missing one.

    THIS IS NOT `build_dashboard._assert_ramp_is_visible`, AND THAT IS THE POINT. That function
    reads `build_dashboard.SEVERITY` -- its own module global. Imported and called from here it
    would check the dashboard's three tokens, pass unconditionally, and tell me nothing about
    this page's six. A gate that cannot fail on the file it is guarding is the hollow-instrument
    failure this session has now caught six times, so the gate is rewritten against this page's
    own marks rather than imported.
    """
    bad = [(name, token, round(ds.contrast_ratio(token, "bg"), 2))
           for name, token in MARKS if ds.contrast_ratio(token, "bg") < NON_TEXT_FLOOR]
    if bad:
        raise SystemExit(f"marks below the {NON_TEXT_FLOOR}:1 non-text floor: {bad}")


def font_vars() -> str:
    """Define the three face stacks as CSS custom properties, DERIVED from `design_system`.

    `design_system.root_css_block()` defines the colour tokens but NOT the faces -- those are
    Python constants (`FONT_SANS`/`FONT_MONO`/`FONT_DISPLAY`) that `round5` substitutes into its
    stylesheet with `.format()`. This file used `var(--sans)` without defining it, which does
    not fail loudly: an unresolvable `var()` inside a `font:` SHORTHAND makes the whole
    declaration invalid, so every rule that set size and face together was dropped entirely and
    the page rendered at inherited sizes. Measured: the type scale read 12->22px instead of
    12->54px, and the 3.4rem tally rendered at about 14. `assert_vars_resolve` below now fails
    the build on it. Defining them here from the same constants keeps one home (`#126`).
    """
    return (f":root{{--sans:{ds.FONT_SANS};--mono:{ds.FONT_MONO};"
            f"--display:{ds.FONT_DISPLAY}}}")


def assert_vars_resolve(*blocks: str):
    """Every `var(--x)` this page uses must be defined by one of the blocks it ships with.

    This gate exists because the failure it catches is SILENT. A dropped `font:` shorthand
    does not warn, does not appear in the console, and renders a complete, plausible page at
    the wrong size -- the same shape as every measurement error in this repo's history.
    """
    import re
    joined = "".join(blocks)
    defined = set(re.findall(r"(--[a-z0-9-]+)\s*:", joined))
    used = set(re.findall(r"var\((--[a-z0-9-]+)", joined))
    missing = sorted(used - defined)
    if missing:
        raise SystemExit(f"CSS variables used but never defined (a var() inside a font: "
                         f"shorthand silently drops the whole rule): {missing}")


def assert_type_floor(stylesheet: str):
    """No declared size under 12px, checked at build time against THE CSS PASSED IN.

    Same reasoning as above: the dashboard's version closes over its own `CSS` global, so it
    takes no argument and cannot be aimed at another file's stylesheet. This one takes the
    sheet as a parameter, which is what makes it capable of failing here.
    """
    import re
    under = sorted({float(m.group(1))
                    for m in re.finditer(r"font(?:-size)?:[^;}]*?([\d.]+)rem", stylesheet)
                    if float(m.group(1)) < TYPE_FLOOR_REM})
    if under:
        raise SystemExit(f"declared font sizes below the {TYPE_FLOOR_REM}rem floor: {under}")
    ems = [m.group(0) for m in re.finditer(r"font-size:\s*[\d.]+em", stylesheet)]
    if ems:
        raise SystemExit("small type must be declared in rem, not em, so the floor is "
                         f"checkable without a browser: {ems}")

SEATS = str(ROOT / "ui_explore" / "seats" / "seat*.json")
FIXTURE = HERE / "landing_fixture.json"
OUT = HERE / "landing.html"
OUT_EMPTY = HERE / "landing_unsynced.html"

#: THE STAND-IN, STAMPED (`#187`). The league ROWS are real composed claim bands, but they are
#: twelve SEATS of one replayed battery league on one clock standing in for twelve leagues.
#: Real leagues differ in format, scoring and bye schedule; these share all three, so the
#: spread of rungs here is narrower than a real portfolio's.
STANDIN = ("twelve seats of one replayed league standing in for twelve leagues -- they share a "
           "format, a scoring set and a bye schedule, so the spread of rungs is narrower here "
           "than a real portfolio's")

#: WHAT A DELETE COSTS, read off `delete_league_completely`'s own docstring rather than
#: summarised from memory. The last line is the one that matters most to a reader.
DELETE_COSTS = [
    "cached Sleeper snapshots for this league",
    "its own Draft Sharks uploads &mdash; never the shared rankings pool",
    "chat history and compaction backups",
    "decisions, objectives and pinned messages",
    "its format override, and any attachment scoped only to it",
]
DELETE_NOT = ("It never touches Sleeper. If you are still a member the league reappears, "
              "unsynced, the next time you sync the account.")

RUNG_ORDER = {kind: i for i, (kind, _) in enumerate(fc.LADDER)}
RUNG_CLASS = {"hole": "hole", "bye": "bye", "thin": "thin"}


# ---------------------------------------------------------------------------
# the rows


def summary_sentence(s: dict) -> str:
    """`checks_summary` returns a DICT, deliberately (`#338`: the surface never derives counts).

    It must therefore be composed into a sentence, not printed. An earlier draft of this file
    interpolated the dict straight into the row and shipped
    `{'ran': 3, 'clean': ['holes', 'byes', 'depth'], ...}` onto the page -- caught by looking at
    the render, which is the only thing that would have caught it.

    `all_clean` is read, never recomputed: it is False when every check was ABSENT, where
    "nothing fired" is vacuously true and "all clean" would be the most dishonest sentence
    available here.
    """
    ran, absent_names = s["ran"], s["absent"]
    if not ran and absent_names:
        return f"no check ran; {len(absent_names)} could not be measured"
    body = f'{ran} check{"" if ran == 1 else "s"}'
    if s["all_clean"]:
        return f'{body}, all clean &mdash; {", ".join(s["clean"])}'
    parts = []
    if s["fired"]:
        parts.append(f'{", ".join(s["fired"])} raised something')
    if s["clean"]:
        parts.append(f'{", ".join(s["clean"])} clean')
    if absent_names:
        parts.append(f'{", ".join(absent_names)} not measured')
    return f'{body} &mdash; {"; ".join(parts)}'


def league_rows(paths, archived_ids):
    """`front_claims.compose` per seat, split into (attention, quiet, archived).

    A PURE FUNCTION OF THE FIXTURES. The engine decides what is open; this only arranges.
    """
    return league_rows_from(
        [(pathlib.Path(p).stem, json.loads(pathlib.Path(p).read_text())) for p in sorted(paths)],
        archived_ids)


def league_rows_from(pairs, archived_ids, accepted=None, as_of=None):
    """The same arrangement, over `(id, fixture)` pairs ALREADY IN MEMORY.

    `league_rows` reads fixtures off disk, which is right for the committed page and wrong for a
    server: `live_source.from_snapshot` produces this same shape from a live snapshot without
    ever writing a file, and making it write one so the builder could read it back would be a
    round trip through the filesystem for no reason -- and a second place a fixture could go
    stale (`#332`).

    Split out rather than duplicated: `league_rows` now delegates here, so there is ONE
    arrangement and the committed pages rebuild byte-identically (`#126`).
    """
    rows = []
    for stem, fx in sorted(pairs, key=lambda kv: kv[0]):
        band = fc.compose(fx, accepted=(accepted or {}).get(stem))
        shown, hidden = band["shown"], band["hidden"]
        # `#447`: THE TOP IS THE FIRST CLAIM STILL ASKING. An accepted claim is still shown and
        # still true; it is not what this league WANTS from the owner, so it cannot be what
        # ranks the row. A roster whose every claim is accepted has no top and goes quiet --
        # which is the owner's decision taking effect, not a problem disappearing.
        top = next((c for c in shown if not c.get("accepted")), None)
        rows.append({
            "seat": stem,
            # `#366`: the LEAGUE's name, which is what a list of leagues is a list OF. `team` is
            # the user's own Sleeper display name, identical in every league they are in, so a
            # page titled by it showed nine rows all reading "spchocobo". The committed seat
            # fixtures carry no `league_name`, so they fall through to `team` and those pages
            # rebuild byte-identically.
            "league": str(fx.get("league_name") or "").strip() or None,
            "team": str(fx.get("team") or "").strip() or None,
            # `#376`: `format` WAS READ ONE LEVEL TOO SHALLOW, and the new page-contract
            # ratchet is what named it: the builders ask for `fx["format"]` and no producer has
            # ever written it there. The seat fixtures carry it at `_provenance.format`
            # ("12T_ppr_K_DEF"); the live path writes a composed label to `arm` (`#366`). Same
            # defect as `#366`'s own `fx["league"]` vs `league_name` -- a question asked of the
            # wrong key, answered with silence, rendered as a blank line on twelve rows.
            "arm": (fx.get("arm")
                    or (fx.get("_provenance") or {}).get("format")),
            "shown": shown,
            "hidden": hidden,
            "open": len(shown) + len(hidden),
            "top": top,
            "checks": band["checks"],
            "summary": summary_sentence(fc.checks_summary(band["checks"])),
            "rung": RUNG_ORDER.get(top["kind"], 99) if top else 99,
            "archived": stem in archived_ids,
            # `#447`: WHAT THE OWNER HAS ALREADY RULED ON, so the row can say that its quiet is
            # a DECISION rather than an all-clear. A row with accepted claims and no top is not
            # the same state as a row with nothing open, and printing one as the other is the
            # `#187` failure with the reason removed instead of the value.
            "accepted": [c for c in shown if c.get("accepted")],
            # `#448`: WHEN THIS LEAGUE WAS LAST SYNCED, placed where the verb that fixes it
            # already lives. It arrives as a PHRASE from the server, measured at request time,
            # because a committed page has no clock -- `make_draft_fixture` rendered
            # "pulled 535339m ago" by computing an age against a frozen fixture, and a landing
            # page doing the same would say "847d ago" on twelve example rows.
            "as_of": (as_of or {}).get(stem),
        })

    live = [r for r in rows if not r["archived"]]
    archived = [r for r in rows if r["archived"]]
    attention = sorted([r for r in live if r["top"]],
                       key=lambda r: (r["rung"], -r["open"], r["team"] or ""))
    quiet = sorted([r for r in live if not r["top"]], key=lambda r: r["team"] or "")
    return attention, quiet, archived


# ---------------------------------------------------------------------------
# render helpers


def claim_line(row, *, more=True):
    """One line naming WHAT is open, by kind. Never a size, never a comparison.

    `more=False` drops the `+N more` badge. The badge counts the league's OTHER open claims,
    which is right on the row -- it is the row's whole summary -- and wrong inside the popover
    that offers to accept THIS one, where it reads as the scope of the button sitting under it
    (`#447`). A parameter rather than a second builder, because the sentence is the same
    sentence and two of them would drift (`#126`).
    """
    top = row["top"]
    if top is None:
        acc = row.get("accepted") or []
        if acc:
            # `#447`: NOT "Nothing open". Something IS open; the owner decided it does not need
            # acting on. Those are different states and the page owes the reader the difference.
            n = len(acc)
            return ('<span class="ok">&#10003;</span> <span class="txt">'
                    f'<b>{n}</b> {"call" if n == 1 else "calls"} accepted &mdash; nothing is '
                    f'asking. {row["summary"]}</span>')
        return ('<span class="ok">&#10003;</span> <span class="txt">Nothing open. '
                f'{row["summary"]}</span>')
    kind, label = top["kind"], top.get("label") or top.get("position") or ""
    bits = []
    if kind == "thin" and top.get("position"):
        bits.append(pill(top["position"]))
        count = top.get("count")
        valued = top.get("valued_count")
        # `#379`: NOT `{top["position"]} rates ...`. `pill()` on the line above already
        # renders the position as text in its own colour, so naming it again here printed it
        # twice -- "[WR] WR rates Weak" on 10 of the committed page's 12 rows, on the one line
        # each league row exists to show. The pill is the SUBJECT of this sentence, which is
        # what a colour-coded position chip is for.
        body = f'rates <b>{esc(top.get("label") or "Weak")}</b>'
        if count is not None:
            body += f' &middot; <b>{count}</b> rostered'
        # `#190`: valued_count travels with count and names a DIFFERENT set.
        if valued is not None and count is not None and valued != count:
            body += f', <b>{valued}</b> priced'
        bits.append(f'<span class="txt">{body}</span>')
    elif kind == "bye":
        wk = top.get("week")
        bits.append('<span class="dot bye"></span>')
        bits.append(f'<span class="txt">Bye damage &middot; '
                    f'{"week <b>%s</b>" % esc(wk) if wk is not None else "a measured week"}'
                    f'</span>')
    elif kind == "hole":
        bits.append('<span class="dot hole"></span>')
        bits.append(f'<span class="txt">Unfilled starting slot &middot; '
                    f'<b>{esc(top.get("slot") or top.get("position") or "")}</b></span>')
    elif kind in ("lineup", "watch"):
        # WHO, FIRST. The owner's standing rule opens with "clean who, why" and a lineup claim's
        # subject is a PERSON, not a position -- so the row names him. Falling through to the
        # `else` below would have printed an empty span: these claims carry neither `label` nor
        # `position`, which is `#409`'s em-dash defect with a different cause.
        flags = top.get("flags") or []
        first = flags[0] if flags else {}
        # `#460`: an empty slot has a LABEL, not a name, and reads as a slot.
        empty = first.get("tier") == "empty_slot"
        who = esc(first.get("name") or ("a starting slot" if empty else "a starter"))
        more_n = len(flags) - 1
        bits.append(f'<span class="dot {esc(kind)}"></span>')
        bits.append(f'<span class="txt">'
                    + ((f'<b>{who}</b> is empty' if empty
                        else f'<b>{who}</b> will not play') if kind == "lineup"
                       else f'<b>{who}</b> is a game-time call')
                    + (f' &middot; <b>{more_n}</b> more' if more_n > 0 else "")
                    + '</span>')
    else:
        bits.append(f'<span class="txt">{esc(label)}</span>')
    rest = row["open"] - 1
    if more and rest > 0:
        bits.append(f'<span class="more">+{rest} more</span>')
    return "".join(bits)


def seat_fragment(seat):
    """Where a league row points when nothing better is supplied.

    A FRAGMENT, because the committed page is a standalone file with no server to route to.
    `server.py` passes `seat_route` instead. Measured before this existed: all 18 links on the
    committed landing page were fragments and NONE of them resolved to an id on the page, so
    every one was dead -- fine in a mockup, useless in a product (`#365`).
    """
    return f"#{esc(seat)}"


def seat_route(seat):
    """The server's answer: the dashboard for this league, which `/league/{id}` already serves."""
    return f"/league/{esc(seat)}"


#: `#447`: WHAT ACCEPTING A CALL MEANS AND WHY IT CAN COME BACK -- the producer's words, placed
#: here, not rewritten. The owner's ruling was that deviating from the engine's recommendation is
#: not inherently wrong, so the control that records the deviation has to say what it does and
#: what it does NOT do, or it reads as a way to make a problem disappear.
STANDING_MEANS = CS.ACCEPTING_MEANS
STANDING_RETURNS = CS.WHY_IT_CAN_RETURN


def standing_block(row):
    """The owner's override on this league's claims: accept the one asking, reopen any accepted.

    ONE FORM PER CLAIM, naming the claim's own signature -- composed by `front_claims`, never
    derived here (`#338`). A signature describes the SHAPE of a problem, so a claim that comes
    back in a different shape is a different claim and asks again; that is the producer's rule
    and `STANDING_RETURNS` is the producer's sentence saying so.
    """
    out, top = [], row["top"]
    rest = row["open"] - 1
    # ONE CALL, NOT THE LEAGUE. The row's `+N more` badge is deliberately not repeated here
    # (see `claim_line`), so the scope has to be stated instead of implied by a count.
    scope = ("" if rest < 1 else
             f' This accepts this one call. The other {rest} stay open &mdash; they are '
             'separate decisions.')
    if top is not None and top.get("signature"):
        # NAME THE CALL. A popover covers the row that it opened from, so "Accept this call"
        # with nothing named is a button whose subject is on the screen it just hid. This is
        # the SAME sentence the row shows, from `claim_line` -- one home (`#126`), so the
        # two can never describe the claim differently.
        out.append(f'\n    <p class="lclaim popclaim">{claim_line(row, more=False)}</p>')
        out.append(f"""
    <form method="post" action="/claim-standing">
      <input type="hidden" name="league_id" value="{esc(row['seat'])}">
      <input type="hidden" name="signature" value="{esc(top['signature'])}">
      <input type="hidden" name="action" value="accept">
      <label class="pwhy" for="why-{esc(row['seat'])}">{WHY_YOU_ARE_CARRYING_IT}</label>
      <input class="pwhyin" id="why-{esc(row['seat'])}" type="text" name="note"
             autocomplete="off" placeholder="optional">
      <button class="pact" type="submit">Accept this call</button>
    </form>
    <p class="pcost">{STANDING_MEANS} {STANDING_RETURNS}{scope}</p>""")
    for c in row.get("accepted") or []:
        out.append(f"""
    <form method="post" action="/claim-standing">
      <input type="hidden" name="league_id" value="{esc(row['seat'])}">
      <input type="hidden" name="signature" value="{esc(c['signature'])}">
      <input type="hidden" name="action" value="clear">
      <button class="pact" type="submit">Reopen &ldquo;{esc(c['signature'])}&rdquo;</button>
    </form>
    <p class="pcost">Puts this call back in the queue. It was never hidden &mdash; it is on the
      league&rsquo;s own page either way.</p>""")
    return "".join(out)


#: `#457`: THE OWNER'S OWN WORDS ASKED FOR THIS. The ruling was "a manual override on a
#: decision that it is recommending to let that be cleared out. Or have some CONCESSION TO THE
#: FACT THAT YOU ARE DEVIATING from what it recommends as the most optimal options" -- and the
#: note is that concession. `claim_standing.accept` takes one, `server` reads one off the form,
#: the record keeps one and the league page renders one beside the date. No surface could send
#: one, so every acceptance a real owner made stored `"note": ""`.
#:
#: IT SAYS WHERE THE NOTE LANDS, because a field that does not is a field nobody fills.
WHY_YOU_ARE_CARRYING_IT = ("Why you are carrying it &mdash; shows beside the date on the "
                           "league&rsquo;s own page.")


def sync_sentence(sl) -> str:
    """How fresh the league list is, IN ONE LINE, leading with the worst.

    `#448`. This said `synced {synced_at_human}` over a figure that was the NEWEST of every
    league -- so one league synced a minute ago made nine stale ones look current. "Is my data
    current?" is answered by the worst league, and the producer carries both figures now.

    NO THRESHOLD (`#56`: a bound is not a threshold). The newest is named only when there is
    more than one league AND the two phrases differ, which is a statement of fact rather than a
    magnitude nobody has argued for -- if every league says "1m ago" there is nothing to
    contrast and the second clause would be noise.
    """
    oldest, newest = sl.get("synced_oldest_human"), sl.get("synced_newest_human")
    n = sl.get("synced_count") or 0
    if not oldest or oldest == "&mdash;":
        # NOT a blank and not a zero: the producer's own basis says why (`#187`).
        return absent("no league on this list carries a sync time")
    if n > 1 and newest and newest != oldest:
        # THE SECOND CLAUSE WRAPS AS A UNIT. Right-aligned in a narrow column it otherwise
        # left "ago" alone on its own line -- found by rendering at 390px, which is also where
        # `#445` found the only real clip the desktop pass had ever missed.
        return (f'oldest of {n} synced <b>{esc(oldest)}</b> '
                f'<span class="dimr">&middot;&nbsp;newest&nbsp;{esc(newest).replace(" ", "&nbsp;")}</span>')
    return f'synced <b>{esc(oldest)}</b>'


def row_html(row, idx, link=seat_fragment):
    """One league line: identity, what is open, and the verbs that act on it."""
    kind = RUNG_CLASS.get(row["top"]["kind"], "") if row["top"] else "quiet"
    name = row.get("league") or row["team"] or "this league"
    pop = f'pop-{row["seat"]}'
    href = link(row["seat"])
    team_absent = "" if name != "this league" else absent("no league name in this capture")
    return f"""
<div class="lrow {kind}">
  <span class="rail"></span>
  <a class="lid" href="{href}">
    <p class="lname">{esc(name) if not team_absent else team_absent}</p>
    {f'<p class="lmeta">{esc(row["arm"])}</p>' if row['arm'] else ''}
  </a>
  <div class="lclaim">{claim_line(row)}</div>
  <div class="lacts">
    <button class="act" popovertarget="{pop}" aria-label="Manage {esc(name)}">&middot;&middot;&middot;</button>
    <a class="go" href="{href}" aria-label="Open {esc(name)}">&rsaquo;</a>
  </div>
  <div popover id="{pop}" class="pop">
    <p class="popttl">{esc(name)}</p>
    <p class="popmeta">{(esc(row['arm']) + ' &middot; ') if row['arm'] else ''}{row['summary']}</p>
    <form method="post" action="/resync">
      <input type="hidden" name="league_id" value="{esc(row['seat'])}">
      <button class="pact" type="submit">Resync this league</button>
    </form>
    <p class="pcost">Re-pulls rosters and this week&rsquo;s projections for this league only.</p>
    {f'<p class="asof">{row["as_of"]}</p>' if row.get("as_of") else ""}
    {standing_block(row)}
    <form method="post" action="/archive">
      <input type="hidden" name="league_id" value="{esc(row['seat'])}">
      <input type="hidden" name="action" value="{'unarchive' if row['archived'] else 'archive'}">
      <button class="pact" type="submit">{'Unarchive' if row['archived'] else 'Archive'}</button>
    </form>
    <p class="pcost">Hides it from the list. Local only &mdash; Sleeper has no concept of it,
      nothing is deleted, and unarchiving brings it back exactly as it was.</p>
    <button class="pact danger" disabled title="Not built yet">Delete local data&hellip;</button>
    <p class="pcost">Not built yet &mdash; it would remove {len(DELETE_COSTS)} local stores and
      cannot be undone, so it waits for a hand on the wheel. {DELETE_NOT}</p>
  </div>
</div>"""


def section(title, note, rows, empty=None, link=seat_fragment):
    if not rows:
        return f"""
<section class="band">
  <p class="eyebrow">{esc(title)}</p>
  <p class="bnote">{empty or ''}</p>
</section>"""
    body = "".join(row_html(r, i, link) for i, r in enumerate(rows))
    return f"""
<section class="band">
  <p class="eyebrow">{esc(title)}</p>
  {f'<p class="bnote">{note}</p>' if note else ''}
  <div class="leagues">{body}</div>
</section>"""


def provider_rows(configured_fields):
    """One row per REGISTERED provider, in registration order.

    `configured_fields` is the only part that is fixture data -- whether a given credential
    happens to be set is a property of the environment, not of the registry. The identities
    come from `providers`, so this function contains no vendor name and cannot go stale.

    THE NAME SHOWN IS `env_var`, THE ONE A PERSON CAN ACTUALLY SET, and `#417` is the correction
    that made it so. This said: "The credential name shown is `key_field` ... The full
    environment-variable spelling is NOT reconstructed from it: that mapping lives in a hardcoded
    table in `app.py` that the registry does not reach (`#348`), and guessing it here would be
    inventing a second home for it (`#126`)."

    **All three clauses were false by the time they were read.** `#407` closed `#348` by putting
    `env_var` on the `Provider` registry, and `app.py:772` now DERIVES its table from
    `providers.get(pid).env_var`. So the mapping does not live in `app.py`, the registry owns it,
    and reading it here is not guessing -- it is reading the one home.

    It mattered, not just read oddly. `key_field` is `anthropic`, and nothing accepts that: you
    cannot export it, and `save_parsed_keys_to_env` writes `ANTHROPIC_API_KEY`. `app.py`'s own
    key-entry help already builds its example from `env_var` (`app.py:2430`), so the two surfaces
    named the same credential differently and this was the one a reader could not act on.

    `key_field` is still what `configured_fields` is keyed by -- that is a different question
    (which credential is SET) from what to call it, and the registry answers both.
    """
    ids = providers.ids()
    if not ids:
        return ('<p class="hint">' +
                absent("no provider is registered, so there is nothing to configure") +
                "</p>")
    out = []
    for pid in ids:
        p = providers.get(pid)
        on = p.key_field in configured_fields
        state = ("<span class='ok'>&#10003;</span> configured" if on
                 else "<span class='off'>&mdash;</span> not set")
        # A provider may declare no environment variable at all (`Provider.env_var` defaults to
        # ""), and that is an absence with a consequence -- there is no name to tell a reader to
        # set -- so it says so rather than falling back to a name nothing accepts (`#187`).
        shown = (f'<code class="ckey">{esc(p.env_var)}</code>' if p.env_var
                 else absent("this provider declares no environment variable, so its key cannot "
                             "be set that way"))
        out.append(f"""
    <div class="crow">
      <span class="cname">{esc(p.label)}</span>
      {shown}
      <span class="cstate {'on' if on else 'no'}">{state}</span>
    </div>""")
    return "".join(out)


def source_rows(sources):
    out = []
    for s in sources:
        if s["days"] is None:
            # ONE dash, not two. An absence is stated once; `— · —` reads as a broken template
            # rather than as information, which is the round-6 brief's own rule about absence.
            cell = absent("not loaded, so it has no date and no age to report")
        else:
            cell = f'<code>{esc(s["as_of"])}</code> &middot; <b>{s["days"]}</b>d'
        out.append(f'<div class="srow"><span>{esc(s["label"])}</span>'
                   f'<span class="sage">{cell}</span></div>')
    return "".join(out)




# ---------------------------------------------------------------------------
# ORNAMENT (`#349`). Drawn, not fetched.
#
# The owner's reference mockup carries a gold mountain-and-castle hero band. THAT ART DOES NOT
# EXIST. `assets/header_banner.jpg` is the repo's only banner and it is a BLUE football in
# space -- 1680x260, already embedded by `app.py:3682` as a base64 data URI. Blue beside this
# palette's gold is a clash, so it is used here the way `app.py` uses it: as texture under a
# gradient, at low opacity, never as a photograph.
#
# Everything else in the reference -- the crest, the laurels, the section glyphs, the glowing
# rules -- is INLINE SVG rather than an image. That is not a compromise: a glyph drawn in SVG
# is crisp at any size, takes its colour from the theme tokens, costs no network, and cannot
# ship a hardcoded hex that `#312` would have to find later. An illustration is worth an image;
# an icon is not.

#: Every glyph on the page, in one place. Stroked, not filled, so one `currentColor` drives
#: them all and a theme change cannot leave an icon behind (`#126`).
#: `#401` removed `"search"` here and PUT IT BACK, and the round trip is the useful part.
#: A grep over `icon("...")` said the room tabs were its last caller. Spying on `icon()` through
#: real page builds agreed -- and both were wrong, because `build_dashboard` reaches it as
#: `{"absent": ("search", "off")}[check["state"]]`, a call that only happens when a check is in
#: the `absent` state, which no committed fixture reaches. A name arriving through a variable is
#: invisible to a grep; a name arriving only in a STATE THE FIXTURES NEVER ENTER is invisible to
#: a build as well. The fast tier caught it in five `test_live_source` errors, because that
#: module exercises a failed read, which is what puts a check in `absent`.
ICONS = {
    "crown":   "M3 17h18M4 17 3 7l5 4 4-6 4 6 5-4-1 10",
    "check":   "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18M8 12l3 3 5-6",
    "archive": "M3 7h18v4H3zM5 11v9h14v-9M10 15h4",
    "gear":    "M12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6M12 2v3M12 19v3M2 12h3M19 12h3"
               "M5 5l2 2M17 17l2 2M19 5l-2 2M7 17l-2 2",
    "plus":    "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18M12 8v8M8 12h8",
    "layers":  "M12 3 2 8l10 5 10-5zM2 14l10 5 10-5M2 11l10 5 10-5",
    "link":    "M10 13a5 5 0 0 0 7 0l3-3a5 5 0 0 0-7-7l-2 2M14 11a5 5 0 0 0-7 0l-3 3a5 5 0 0 0 7 7l2-2",
    "search":  "M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14M16 16l5 5",
    "disk":    "M12 3c5 0 9 1.3 9 3s-4 3-9 3-9-1.3-9-3 4-3 9-3M3 6v12c0 1.7 4 3 9 3s9-1.3 9-3V6M3 12c0 1.7 4 3 9 3s9-1.3 9-3",
    "refresh": "M21 12a9 9 0 1 1-2.6-6.4M21 3v6h-6",
    "user":    "M12 3a4 4 0 1 0 0 8 4 4 0 0 0 0-8M4 21a8 8 0 0 1 16 0",
    "chart":   "M4 20V10M10 20V4M16 20v-7M22 20H2",
    "swap":    "M4 8h14l-4-4M20 16H6l4 4",
}


def icon(name: str, size: int = 18, cls: str = "ic") -> str:
    d = ICONS[name]
    return (f'<svg class="{cls}" width="{size}" height="{size}" viewBox="0 0 24 24" '
            f'fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" '
            f'stroke-linejoin="round" aria-hidden="true"><path d="{d}"/></svg>')


def crest(figure: str, of: str) -> str:
    """The tally, set in a shield between two laurel sprigs.

    THE ORNAMENT MAY NOT OUTRANK THE NUMBER. The shield is a container; the figure inside it is
    still the largest type on the page, and the laurels are `--line-2` so they read as a frame
    rather than as a second mark competing with it. `#336b`'s lesson applied to decoration:
    ornament that implies an award -- a medal, a ribbon, a rosette -- would be asserting a
    JUDGEMENT about the number, and this number is a count of open things, not a score.
    """
    laurel = ('M11 4c-4 2-6 6-6 11 0 4 2 7 5 9M11 7c-3 0-5 1-6 3M10 12c-3 0-5 1-6 3'
              'M10 17c-2 0-4 1-5 2')
    return f"""
<div class="crest">
  <svg class="laurel l" width="26" height="62" viewBox="0 0 22 26" fill="none"
       stroke="currentColor" stroke-width="1.1" stroke-linecap="round" aria-hidden="true">
    <path d="{laurel}"/></svg>
  <svg class="shield" width="132" height="146" viewBox="0 0 66 73" aria-hidden="true">
    <defs><linearGradient id="sg" x1="0" y1="0" x2=".35" y2="1">
      <stop offset="0" stop-color="#755024"/><stop offset=".45" stop-color="#ba9561"/>
      <stop offset=".8" stop-color="#f9de99"/><stop offset="1" stop-color="#fff4ce"/>
    </linearGradient></defs>
    <path d="M33 2 62 10v27c0 18-14 29-29 34C19 66 4 55 4 37V10z"
          fill="rgba(117,80,36,.13)" stroke="url(#sg)" stroke-width="2"/>
    <path d="M33 7 57 13v24c0 15-12 25-24 29C21 62 9 52 9 37V13z"
          fill="none" stroke="rgba(186,149,97,.35)" stroke-width="1"/>
  </svg>
  <svg class="laurel r" width="26" height="62" viewBox="0 0 22 26" fill="none"
       stroke="currentColor" stroke-width="1.1" stroke-linecap="round" aria-hidden="true">
    <path d="{laurel}"/></svg>
  <p class="tally">{figure}<s>/{of}</s></p>
</div>"""


def asset_data_uri(name: str, mime: str):
    """Embed an asset, exactly as `app.py:127` embeds the banner.

    ONE HOME for the "asset or nothing" rule (`#126`): a missing file means that element is not
    drawn, never a broken header. Returns None on any read failure, and every caller treats that
    as "draw without it" -- which is also what happens in a checkout without `assets/`.
    """
    import base64
    try:
        return f"data:{mime};base64," + base64.b64encode(
            (ROOT / "assets" / name).read_bytes()).decode("ascii")
    except (FileNotFoundError, OSError):
        return None


def banner_data_uri():
    """The landing page's header art.

    NOT `header_banner.jpg`. That one is the blue football `app.py:3682` still uses for the
    Streamlit header, and it is left alone deliberately -- swapping the app's own banner is a
    change to the running product, not to this mockup, and it is the owner's call.
    `header_wyrm.jpg` is the gold wyrm generated for this page: the FULL 1600x538 frame rather
    than a pre-cropped strip, because the band is now full-bleed and on a wide monitor runs
    past 11:1, where a 6.46:1 strip would have nothing left to crop. `cover` plus
    `background-position` does the framing at render time and survives a layout change without
    a re-export.
    """
    return asset_data_uri("header_wyrm.jpg", "image/jpeg")


def emblem(size: int = 44) -> str:
    """THE REAL EMBLEM, not the stand-in arc.

    `WYRM` is a hand-drawn SVG crescent that stood in while no brand asset was reachable. The
    actual logo was in the tree the whole time at `ui_explore/round4/_ref/wyrm_crop.png` -- a
    510x420 RGB crop of goldwyrm.com's gold dragon. `assets/wyrm_emblem.png` is derived from it:
    alpha keyed from LUMINANCE (the mark is gold, its ground near-black, so the two separate
    without a hand-drawn mask), trimmed to content, and resized to 128px wide.

    WHY THE KEYING MATTERED. The crop has no alpha and its ground is a textured dark grey
    slightly LIGHTER than this page's `--bg`. Dropped in as-is it renders as a visible grey
    plaque behind the dragon, and neither of the lighten/screen blend modes fixes that -- both
    leave the ground showing, because it is brighter than what it sits on. Keying is the only treatment
    that lets the mark antialias against the page instead of carrying its own rectangle.

    Falls back to `WYRM` when the asset is unreadable, per `asset_data_uri`'s rule.
    """
    uri = asset_data_uri("wyrm_emblem.png", "image/png")
    if not uri:
        return WYRM
    return (f'<img class="emblem" src="{uri}" width="{size}" height="{round(size * 108 / 128)}" '
            f'alt="" aria-hidden="true">')


def wyrm_mark():
    """The empty-state wyrm, composited by SCREEN rather than by an alpha channel.

    WHY NO ALPHA. The emblem needed keying because its ground was a textured dark grey
    measurably BRIGHTER than this page's --bg, so a blend mode would have left the ground
    showing. This image's void measures a maximum channel value of 1 -- effectively pure black
    -- and `screen` leaves the backdrop untouched wherever the source is darker than it. So the
    ground composites to nothing on its own, and the file ships with no alpha plane at all.

    That is not a stylistic choice, it is 3-6x the file. Keyed and graded with alpha the same
    art costs 150KB at 560px (and 490KB at 760px): WebP keeps alpha LOSSLESS by default, and the
    alpha plane of a filigree dragon is essentially noise, which is why dropping quality from 72
    to 55 moved the size by 4% and nothing else. Without the alpha plane it is 77KB.

    The rule this generalises to, for every future piece: ask for a PURE BLACK void and the art
    needs no mask. Ask for atmosphere and it needs one, and the mask costs more than the art.
    """
    uri = asset_data_uri("wyrm_coiled.webp", "image/webp")
    if not uri:
        return ""
    return f'<div class="wyrmmark" aria-hidden="true" style="background-image:url({uri})"></div>'


def hero_band(uri):
    """The art layer. A SLOT, so replacing the image is a one-line change.

    The reference mockup's gold hero does not exist yet; when it does it drops in here and
    nothing else moves. Until then the real blue banner runs at 0.22 under a gold gradient --
    enough to read as atmosphere, not enough to fight the palette.
    """
    if not uri:
        return '<div class="band" aria-hidden="true"></div>'
    return (f'<div class="band" aria-hidden="true">'
            f'<div class="bandart" style="background-image:url({uri})"></div></div>')


def sechead(name, label, note=None):
    rule = '<span class="rule"></span>'
    body = f'<p class="snote">{note}</p>' if note else ""
    return (f'<div class="sechead">{icon(name, 19)}'
            f'<p class="eyebrow">{esc(label)}</p>{rule}</div>{body}')


# ---------------------------------------------------------------------------
# CSS


def css():
    return """
*{box-sizing:border-box}
html,body{margin:0;background:var(--bg);color:var(--ink)}
body{font:400 .95rem/1.55 var(--sans);-webkit-text-size-adjust:100%}
.wrap{max-width:94rem;margin:0 auto;padding:0 22px 60px}
a{color:inherit}
.ic{flex:0 0 auto;vertical-align:-3px}

/* ---- top bar: wordmark, rooms, connection ---- */
.top{display:flex;align-items:center;gap:26px;padding:24px 0 16px;flex-wrap:wrap;position:relative;z-index:1}
.crestmark{display:flex;align-items:center;gap:12px}
.emblem{display:block;flex:0 0 auto}
.word{font:600 1.3rem/1 var(--display);letter-spacing:.11em;text-transform:uppercase;margin:0;
  background:linear-gradient(176deg,#755024 0%,#ba9561 38%,#f9de99 68%,#fff4ce 100%);
  -webkit-background-clip:text;background-clip:text;color:transparent}
.word b{display:block;font-size:.75rem;letter-spacing:.42em;font-weight:400;margin-top:5px}
.rooms{display:flex;gap:4px;flex-wrap:wrap;position:relative}
/* The room tabs need the same protection as the connection block, and for the same reason.
   An earlier check on this page sampled only the FIRST inactive tab -- which happens to sit in
   the band's dark left region -- and reported 4.80:1, clean. Measuring EVERY tab showed the
   right-hand ones (Draft Room, League, Import Audit) at 3.34:1 over the lit part of the art.
   A gate that samples one member of a row and reports on the row is the same hollow instrument
   as a mutation whose verdict was piped away: it cannot fail where the failure actually is. */
.rooms::before{content:"";position:absolute;inset:-10px -22px;z-index:-1;pointer-events:none;
  background:radial-gradient(ellipse at 50% 50%,rgba(11,11,13,.97) 0%,rgba(11,11,13,.9) 58%,
    rgba(11,11,13,0) 86%)}
/* --muted, NOT --dim. `--dim` measures 4.82:1 on the flat background -- it clears the 4.5
   floor with 0.3 of headroom, which is fine for de-emphasised metadata and wrong for a
   clickable label, because ANY art behind it spends that headroom immediately. Three rounds of
   scrim-tuning were chasing a symptom: the tabs were at the floor before the band existed.
   `--muted` is 7.89:1, which is the margin a navigation label should have had all along. */
.room{display:flex;flex-direction:column;align-items:center;gap:5px;min-width:72px;
  min-height:44px;padding:9px 13px;border-radius:7px;text-decoration:none;color:var(--muted);
  font:400 .78rem/1 var(--sans);border:1px solid transparent}
.room:hover{color:var(--gold-b);background:rgba(117,80,36,.12)}
.room.on{color:var(--gold-b);border-color:var(--line-2);
  background:linear-gradient(180deg,rgba(117,80,36,.3),rgba(117,80,36,.08))}
/* A ROOM THAT IS NOT BUILT. Dimmed and not hoverable, so the tab reads as "later" rather than
   as "broken" -- `#365`. It is a <span>, not an <a>, so there is nothing to click and nothing
   for a keyboard or a screen reader to land on and then fail at. */
.room.off{color:var(--muted);opacity:.38;cursor:default}
.room.off:hover{background:none;color:var(--muted)}
.conn{margin-left:auto;display:flex;align-items:center;gap:14px;flex-wrap:wrap;z-index:1}
/* A LOCAL SCRIM, because a global overlay cannot solve this one. The band's art is anchored
   `right center`, so the wider the viewport the further the lit subject slides underneath this
   block -- measured on the league band at 4.59:1 at 1280px decaying to 4.40:1 at 2560px, i.e.
   passing the 4.5 floor on the sizes I happened to test and failing on a wide monitor. Darkening
   the whole band enough to fix that erases the art everywhere else; the fix belongs where the
   text is. Soft-edged so it never reads as a box. */
.conn::before{content:"";position:absolute;inset:-14px -10px -14px -26px;z-index:-1;
  background:radial-gradient(ellipse at 62% 50%,rgba(11,11,13,.97) 0%,rgba(11,11,13,.88) 55%,
    rgba(11,11,13,0) 84%);pointer-events:none}
.who{font:400 .82rem/1.45 var(--mono);color:var(--muted);text-align:right}
.who b{color:var(--ink)}
/* `#448`: the NEWEST sync, named only to give the oldest a contrast. Quieter than the
   figure it qualifies, because the figure is the answer and this is the context. */
.who .dimr{color:var(--dim)}
/* `#448`: THIS league's own age, in the popover beside the Resync that fixes it. Not on
   the row: twelve of these would be twelve repetitions of a fact that is only
   interesting for the league you are looking at, which is the owner's standing rule
   about clean dissemination over everything that fits. */
.pop .asof{margin:4px 0 0;font:400 .78rem/1.5 var(--mono);color:var(--dim)}
.btn{display:inline-flex;align-items:center;gap:9px;
  font:600 .78rem/1 var(--display);letter-spacing:.17em;text-transform:uppercase;
  padding:13px 17px;min-height:44px;border-radius:6px;cursor:pointer;
  border:1px solid var(--gold);color:var(--gold-b);
  background:linear-gradient(180deg,rgba(117,80,36,.34),rgba(117,80,36,.12));
  box-shadow:0 0 0 1px rgba(0,0,0,.4),0 2px 14px rgba(117,80,36,.3)}
.btn.ghost{border-style:dashed;border-color:var(--line-2);color:var(--muted);
  background:none;box-shadow:none}
.btn:hover{border-color:var(--gold-b);box-shadow:0 0 0 1px rgba(0,0,0,.4),
  0 2px 20px rgba(249,222,153,.26)}

/* ---- the art band: a SLOT. Real asset at low opacity under a gold wash. ---- */
/* FULL-BLEED, AND BEHIND EVERYTHING. The first cut ran this at 104px, 46% wide and .22
   opacity, and four completely different candidate images rendered INDISTINGUISHABLY in it --
   which is the tell that the slot, not the art, was the constraint. A band that reduces any
   image to warm noise cannot justify the 90KB it costs; CSS would do the same for nothing.
   Widened to the viewport, 215px, .64.
   The z-index is load-bearing: at full height the band covered the room tabs and the first
   panel's heading and washed them out. It sits at 0 and every content block is lifted to 2. */
.band{position:absolute;width:100vw;left:50%;transform:translateX(-50%);
  inset-block:-18px auto;height:215px;overflow:hidden;pointer-events:none;z-index:0}
.bandart{position:absolute;inset:0;background-size:cover;background-position:right center;
  opacity:.64;filter:saturate(.62);
  mask-image:linear-gradient(90deg,transparent 0%,#000 36%,#000)}
.band::after{content:"";position:absolute;inset:0;
  background:linear-gradient(180deg,rgba(11,11,13,.28),rgba(11,11,13,.8) 58%,var(--bg) 97%)}
.wrap{position:relative}
.crestmark,.rooms,.conn,.shell,.hr,.foot,.verdict{position:relative;z-index:2}

/* ---- a fading gold hairline, the brief's own rule ---- */
.hr{height:1px;border:0;margin:10px 0 20px;
  background:linear-gradient(90deg,rgba(117,80,36,.42),rgba(117,80,36,.05))}

/* ---- two rails: standing state on the left, the leagues on the right ---- */
.shell{display:grid;grid-template-columns:21.5rem 1fr;gap:22px;align-items:start}
.panel{border:1px solid var(--line);border-radius:9px;
  background:linear-gradient(180deg,var(--surface),var(--surface-2));overflow:hidden}
.panel+.panel{margin-top:18px}
.phead{display:flex;align-items:center;gap:11px;padding:16px 19px 0;color:var(--gold)}
.phead h2{font:400 1.02rem/1.25 var(--display);letter-spacing:.1em;text-transform:uppercase;
  color:var(--gold-b);margin:0}
.pbody{padding:13px 19px 19px}
.pbody p.sub{margin:0 0 15px;color:var(--dim);font-size:.83rem;line-height:1.55}

/* ---- the verdict: a COUNT in a shield, never a grade ---- */
.verdict{display:grid;grid-template-columns:auto 1fr;gap:24px;align-items:center;
  padding:20px 26px 20px 20px;border:1px solid var(--line-2);border-radius:9px;
  background:linear-gradient(180deg,var(--surface),var(--surface-2));
  overflow:hidden;position:relative}
.verdict::before{content:"";position:absolute;inset:0;pointer-events:none;
  background:repeating-linear-gradient(135deg,transparent 0 5px,rgba(176,162,138,.05) 5px 6px);
  mask-image:linear-gradient(105deg,#000,transparent 62%)}
.crest{position:relative;display:flex;align-items:center;justify-content:center;
  color:var(--line-2)}
.crest .shield{display:block}
/* The empty state's wyrm. `screen` over a near-black ground, so the image's own void
   contributes nothing and no alpha channel is shipped. Sits behind the lede, which is capped
   at 64ch and therefore never reaches it. */
.wyrmmark{position:absolute;right:26px;top:50%;transform:translateY(-50%);
  height:calc(100% - 34px);aspect-ratio:1/.98;background-size:contain;
  background-repeat:no-repeat;background-position:center;mix-blend-mode:screen;
  opacity:.95;pointer-events:none;z-index:0}
/* The verdict card is sized by its text on every other page. The empty state has one short
   lede, so the card collapses to a height that crops the coil in half -- and a coil cropped in
   half stops reading as a dragon and becomes texture. The empty state gets its own floor. */
.verdict.empty{min-height:290px;padding-right:330px}
.verdict.empty .vtext{max-width:46ch}
@media (max-width:980px){.wyrmmark{display:none}.verdict.empty{min-height:0;padding-right:26px}
  .verdict.empty .vtext{max-width:64ch}}
.laurel{position:absolute;top:50%;transform:translateY(-50%)}
.laurel.l{left:-6px}
.laurel.r{right:-6px;transform:translateY(-50%) scaleX(-1)}
.tally{position:absolute;margin:0;font:600 3.4rem/1 var(--mono);color:var(--gold-b);
  letter-spacing:-.03em;font-variant-numeric:tabular-nums;white-space:nowrap;
  text-shadow:0 0 26px rgba(249,222,153,.3)}
.tally s{font-size:1.25rem;color:var(--dim);text-decoration:none;margin-left:2px}
.verdict h1{font:400 1.56rem/1.22 var(--display);color:var(--gold-b);margin:0 0 8px;
  position:relative}
.verdict .vtext p{margin:0;color:var(--muted);font-size:.89rem;position:relative;max-width:64ch}

/* ---- section heads: glyph, label, glowing rule ---- */
.sechead{display:flex;align-items:center;gap:11px;margin:26px 0 7px;color:var(--gold)}
.eyebrow{font:600 .8rem/1 var(--display);letter-spacing:.22em;text-transform:uppercase;
  color:var(--gold);margin:0;white-space:nowrap}
.rule{flex:1;height:1px;background:linear-gradient(90deg,rgba(117,80,36,.5),
  rgba(249,222,153,.14) 30%,rgba(117,80,36,.03))}
.snote{margin:0 0 11px;color:var(--dim);font-size:.84rem;max-width:72ch;line-height:1.55}

/* ---- THE LIST ---- */
.leagues{border:1px solid var(--line);border-radius:9px;overflow:hidden;
  background:linear-gradient(180deg,var(--surface),var(--surface-2))}
.lrow{display:grid;grid-template-columns:4px 12rem 1fr auto;gap:0 16px;align-items:center;
  border-bottom:1px solid var(--line)}
.lrow:last-child{border-bottom:0}
.lrow:hover{background:rgba(117,80,36,.1)}
.rail{align-self:stretch}
.lrow.hole .rail{background:linear-gradient(180deg,var(--gold-b),var(--gold))}
.lrow.bye .rail{background:var(--gold)}
.lrow.thin .rail{background:var(--tie-b)}
/* `#459`: the same two, on the triage row's rail. `watch` carries an opacity for the
   same reason `.quiet` does -- it is the lowest rung on the ladder and must read as
   one at a glance, before any word is read. */
.lrow.lineup .rail{background:var(--crimson)}
.dot.lineup{background:var(--crimson-b)}
.dot.watch{background:var(--amber)}
.lrow.watch .rail{background:var(--amber);opacity:.65}
.lrow.quiet .rail{background:var(--status-ok);opacity:.5}
.lid{padding:13px 0 13px 16px;text-decoration:none;display:block;min-height:44px}
.lname{font:400 1rem/1.25 var(--sans);color:var(--ink);margin:0}
.lmeta{font:400 .76rem/1.4 var(--mono);color:var(--dim);margin:3px 0 0}
.lclaim{padding:13px 0;display:flex;align-items:center;gap:9px;flex-wrap:wrap;min-width:0}
.lclaim .txt{font-size:.9rem;color:var(--muted)}
.lclaim .txt b{color:var(--ink);font-family:var(--mono);font-weight:600;font-size:.85rem}
.more{font:400 .75rem/1 var(--display);letter-spacing:.14em;text-transform:uppercase;
  color:var(--dim)}
.dot{width:9px;height:9px;border-radius:50%;display:inline-block;flex:0 0 auto}
.dot.bye{background:var(--gold)}
.dot.hole{background:var(--gold-b)}
.ok{color:var(--status-ok);display:inline-flex;vertical-align:-3px}
.off{color:var(--dim)}
.lacts{display:flex;align-items:center;gap:3px;padding-right:11px}
.act,.go{min-width:44px;min-height:44px;display:grid;place-items:center;border:0;background:none;
  color:var(--dim);cursor:pointer;font-size:1.05rem;text-decoration:none;border-radius:5px}
.act:hover,.go:hover{color:var(--gold-b);background:rgba(117,80,36,.18)}
.go{font-size:1.35rem}

/* ---- popovers: a popout, never inline disclosure ---- */
/* `#447`: the claim named inside the popover that offers to accept it. Quieter than the
   row's own copy, because here it is the SUBJECT of a control, not the headline. */
/* IT WEARS `.lclaim` TOO, and that is the point: every rule that makes a claim line legible
   -- the flex row, the 9px gap between pill and words, the mono figures, the +N badge --
   hangs off that class. A second set of rules here would be a second home for the layout
   (`#126`), and the first render without them put the position pill ON TOP of its own
   sentence. This resets only the padding the ROW needs and the popover does not. */
.pop .popclaim{margin:14px 0 0;padding:0}
.pop{border:1px solid var(--line-2);border-radius:9px;padding:19px 21px;max-width:28rem;
  background:linear-gradient(180deg,var(--surface),var(--surface-2));color:var(--ink);
  box-shadow:0 18px 60px rgba(0,0,0,.66)}
.pop::backdrop{background:rgba(0,0,0,.64)}
.popttl{font:400 1.1rem/1.2 var(--sans);margin:0 0 3px}
.popmeta{font:400 .76rem/1.45 var(--mono);color:var(--dim);margin:0 0 15px}
/* `#457`: THE NOTE FIELD. `box-sizing` is load-bearing and not a style preference -- the
   popover is `max-width:28rem` with 21px of side padding, so a `width:100%` input that counted
   its own padding OUTSIDE that width would paint past the dialog and trip the clipping gate.
   44px minimum because `#428` is the same page: a control sized for a mouse is a control a
   phone cannot hit. */
/* The SANS face, not `.popmeta`'s mono: this is prose addressed to the owner, and on
   this page mono means a machine fact -- the league id, the check tally. `#426` is the
   same mistake one layer up. Margins group it DOWNWARD, with the field it labels. */
.pwhy{display:block;font:400 .8rem/1.55 var(--sans);color:var(--dim);margin:11px 0 6px}
.pwhyin{display:block;width:100%;box-sizing:border-box;min-height:44px;margin:0 0 11px;
  padding:12px 13px;border-radius:6px;border:1px solid var(--line-2);
  font:400 .86rem/1.4 var(--sans);color:var(--ink);background:var(--surface-2)}
.pwhyin::placeholder{color:var(--dim)}
.pwhyin:focus{outline:none;border-color:var(--gold);box-shadow:0 0 0 3px rgba(117,80,36,.26)}
.pact{display:flex;align-items:center;gap:10px;width:100%;text-align:left;min-height:44px;
  margin:0 0 2px;cursor:pointer;font:600 .76rem/1 var(--display);letter-spacing:.15em;
  text-transform:uppercase;padding:14px 15px;border-radius:6px;border:1px solid var(--line-2);
  color:var(--gold-b);background:linear-gradient(180deg,rgba(117,80,36,.24),rgba(117,80,36,.08))}
.pact.danger{color:var(--tie-b);border-color:rgba(176,80,70,.42)}
.pcost{margin:0 0 14px;font-size:.8rem;color:var(--dim);line-height:1.55}

/* ---- the set-up commands ---- */
.commands{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}
.cmd{display:flex;flex-direction:column;align-items:flex-start;gap:9px;text-align:left;
  min-height:44px;padding:16px 17px;cursor:pointer;border-radius:8px;
  border:1px solid var(--line-2);color:var(--gold-b);
  font:600 .8rem/1.2 var(--display);letter-spacing:.14em;text-transform:uppercase;
  background:linear-gradient(180deg,var(--surface),var(--surface-2))}
.cmd:hover{border-color:var(--gold);box-shadow:0 0 22px rgba(117,80,36,.3)}
.cmd s{display:block;text-decoration:none;color:var(--dim);
  font:400 .78rem/1.35 var(--mono);letter-spacing:0;text-transform:none}

/* ---- field rows ---- */
.field{display:flex;gap:8px;margin:0 0 7px;flex-wrap:wrap}
.field input{flex:1 1 9rem;min-width:0;min-height:44px;padding:11px 13px;border-radius:6px;
  border:1px solid var(--line-2);background:rgba(0,0,0,.34);color:var(--ink);
  font:400 .88rem/1 var(--mono)}
.field input::placeholder{color:var(--dim)}
.hint{margin:0 0 16px;font-size:.79rem;color:var(--dim);line-height:1.55}
.hint:last-child{margin-bottom:0}
.or{display:flex;align-items:center;gap:12px;margin:14px 0;color:var(--dim);
  font:400 .78rem/1 var(--display);letter-spacing:.2em;text-transform:uppercase}
.or::before,.or::after{content:"";flex:1;height:1px;background:var(--line)}

/* `#374`: BOTH round-7 builders import `pill()` from round 5 by path, and neither inherited
   round 5's rule for it, so every position tag rendered as an untinted block hugging its glyphs.
   Declared HERE, in the stylesheet both pages include, rather than in `dash_css` where only one
   of them would get it -- the markup has one home, so its style does too (`#126`). */
.pill{display:inline-flex;align-items:center;padding:0 8px;height:21px;border-radius:3px;
  font:600 .75rem/1 var(--mono);letter-spacing:.06em}
/* Emitted beside `.ckey` and `.cstate`, which are both declared; this one never was. */
/* `#421`: THE NAME COLUMN YIELDS, THE ANSWER COLUMN DOES NOT. This was
   `auto 1fr auto`, so column 1 took its content's full width and column 2 took the remainder --
   and "Moderator / Executive Synthesizer", the longest chair label, left 15px for a value
   needing 44. The provider rendered as a stacked "C...". It is the chair whose provider matters
   most, since the Moderator writes the verdict, on a panel whose whole job is to say who answers
   for each chair. Now the NAME takes the remainder and wraps at its own " / "; the value is
   sized to its content and never truncates. */
.cname{color:var(--ink);font-size:.88rem;min-width:0}
.crow{display:grid;grid-template-columns:minmax(0,1fr) auto auto;gap:11px;align-items:center;
  padding:11px 0;border-bottom:1px solid var(--line);font-size:.88rem}
.crow:last-of-type{border-bottom:0}
/* `white-space:nowrap` is what makes the ellipsis REACHABLE. Without it `text-overflow` is inert
   -- the text wraps and is then clipped by `overflow:hidden`, which is what produced three
   stacked lines rather than one ellipsis. A declaration that cannot take effect is `#374`'s
   family: style that reads as a decision and is not one. */
.ckey{font:400 .76rem/1 var(--mono);color:var(--dim);overflow:hidden;text-overflow:ellipsis;
  white-space:nowrap}
.cstate{font:400 .8rem/1 var(--mono);white-space:nowrap}
.cstate.on{color:var(--status-ok)}
.cstate.no{color:var(--dim)}
.srow{display:grid;grid-template-columns:auto 1fr auto;gap:11px;align-items:center;
  padding:10px 0;border-bottom:1px solid var(--line);font-size:.85rem;color:var(--muted)}
.srow:last-of-type{border-bottom:0}
.sage{font:400 .8rem/1 var(--mono);color:var(--dim);white-space:nowrap}
.sage b{color:var(--ink)}

.absent{color:var(--dim);border-bottom:1px dotted var(--line-2);cursor:help}
/* `#374`: BESIDE `.absent` DELIBERATELY, because they are the same affordance -- a word whose
   reason lives in a `title`. `.currency` carries the single most important caveat the dashboard
   makes, that a figure is dynasty trade value and NOT this league's points, and it shipped with
   no underline, no cursor and nothing to suggest hovering. The caveat was reachable only by
   accident. A gold dot rather than `--line-2`, because this one qualifies a NUMBER rather than
   replacing it. */
.currency{color:var(--muted);border-bottom:1px dotted var(--gold);cursor:help}
/* `#429`: THE REASON, REACHABLE BY THUMB. `.absent` and `.currency` both keep their reason in a
   `title`, and a `title` NEVER fires on touch -- `#428` measured 31 of them across the committed
   pages, none visible as text, none carrying ARIA. `start.bat -Lan` exists so this app can be
   read from a phone, and `#409` wrote the principle: "the answer has to be legible without
   hovering -- on a phone there is no hover at all."

   SCOPED TO `:focus` INSIDE `hover: none`, which is the property that makes it safe: on a
   pointer device nothing changes at all, and on a touch device nothing changes until the owner
   taps. Both elements already carry `tabindex="0"`, so a tap focuses them; this only gives that
   focus something to show. Screen readers already announced these -- `title` supplies the
   accessible name -- so this adds nothing for them and takes nothing away. */
@media (hover: none) {
  .absent:focus, .currency:focus{outline:1px solid var(--gold);outline-offset:2px}
  .absent:focus::after, .currency:focus::after{content:" " attr(title);display:block;
    max-width:100%;white-space:normal;overflow-wrap:anywhere;color:var(--dim);
    font-size:.82rem;line-height:1.5;margin-top:4px}
}
/* `#453`: LIFTED -- the reason is stated ONCE for the set it is true of, as prose below, so
   this cell carries no `title`. THE UNDERLINE AND THE HELP CURSOR GO WITH IT, and dropping
   them is not cosmetic: both mean "there is more here, reach for it", and a lifted cell has
   nothing more to reach -- its reason is already on the screen. Keeping them would leave a
   lifted dash looking IDENTICAL to a titled one while doing nothing when tapped, which is
   `#438`'s ruling exactly (one rendering must not stand for two facts) and would read as a
   broken page rather than as a deliberate one. Found by rendering it, not by a test.
   Nothing here needs a `:focus` rule --
   the rules above key on `attr(title)`, and a lifted cell has none, so `#429`'s reveal is
   inert on it by construction rather than by a second selector. That is also what closes the
   blowout: `matchup.html` went 390px -> 1623px when a tap expanded 192 characters into a value
   cell, and there is now nothing in the cell to expand. */
.absent.lift, .currency.lift{cursor:default;border-bottom:none}
/* The marker. `.75rem` is DECLARED rather than inherited because a browser's own
   `sup{font-size:smaller}` would shrink it below the floor `assert_type_floor` guards, and
   that reduction happens in the UA sheet where the gate cannot see it (`#453`). Letters, not
   digits -- see `shared_reasons.MARKERS`: a superscript digit beside `95` reads as part of
   the number. */
.rmk{font:600 .75rem/1 var(--mono);color:var(--gold);vertical-align:super;margin-left:1px;
  letter-spacing:0}
/* `#426`: the reason, TYPESET, not a tooltip lifted into one. Sized above the floor and set to
   wrap, because this is the sentence the cells stopped carrying and it is the only place it is
   now said. */
.rnote{font:400 .78rem/1.55 var(--sans);color:var(--dim);margin:8px 0 0;max-width:62ch;
  white-space:normal;overflow-wrap:anywhere}
.rnote b{color:var(--ink);font-weight:600}
/* `#455`: a backticked term in a reason becomes a real code span once the reason is
   prose. Sized in rem and at the floor, because it inherits nothing smaller by
   accident the way a bare `code` element would. */
.rnote code{font:400 .75rem/1.4 var(--mono);color:var(--muted)}
.rnote .rmk{margin:0 5px 0 0}
.stamp{display:inline-flex;align-items:center;gap:7px;font:400 .75rem/1 var(--mono);
  letter-spacing:.08em;text-transform:uppercase;color:var(--gold);
  border:1px dashed var(--line-2);border-radius:4px;padding:6px 9px}
.standin{display:flex;gap:13px;align-items:flex-start;margin:11px 0 0;color:var(--dim);
  font-size:.82rem;line-height:1.55}
.foot{margin-top:30px;padding-top:17px;border-top:1px solid var(--line);
  color:var(--dim);font-size:.8rem;line-height:1.65}

/* Below ~1200 the top bar WRAPS: the connection block drops to a second row and lands in the
   band's bright lower half, measured at 3.40:1 where the unwrapped layout reads 5.46-7.63. The
   band is sized for a one-row header, so when the header stops being one row the band stops
   covering it. Found by reading the geometry at 1100 -- .conn at y=106 under a band running
   -18..197 -- rather than by tuning opacity until the number moved. */
@media (max-width:1200px){.band{height:124px}.bandart{opacity:.46}}
@media (max-width:1080px){
  /* `#430`: `minmax(0,1fr)`, NOT `1fr`. A grid track's automatic minimum is `min-content`, so a
     bare `1fr` column is pushed WIDER than its container by anything inside it that will not
     shrink -- which is how the dashboard rendered 393px of content on a 390px screen and the
     whole page scrolled sideways. `#421` is the same mechanism one layer in, where an `auto`
     column starved its neighbour instead of overflowing the page. */
  .shell{grid-template-columns:minmax(0,1fr)}
  /* THE ANSWER FIRST ONCE THE COLUMNS STACK (`#369`). Side by side, a reader takes the verdict
     and the reference panels in at once and the DOM order does not matter. Stacked, DOM order
     IS reading order, and `rail-left` comes first in the markup -- so on a phone the page that
     exists to say WHICH LEAGUE WANTS ME put Connections and On Disk above its own headline, and
     the answer landed about two screens down. Reordered here rather than in the markup, because
     the markup's order is right for the wide layout and for a screen reader either way. */
  .rail-main{order:1}
  .rail-left{order:2}
  /* `#454`: AND WHICH RAIL HOLDS THE ANSWER IS NOT ALWAYS THE SAME ONE. `#369` wrote the rule
     correctly and then fixed the order, which is right on the page it was measured against --
     the SYNCED front door, where `rail-main` is the league list. On the UNSYNCED front door
     the answer is "connect an account", and that panel is in `rail-left`; `rail-main` holds a
     headline saying there are no leagues and a 1186px inventory of what is already on disk.
     So the rule put the inventory first and the one action a new user can take landed at
     y=1977 of a 2458px page -- nearly three screens down, on their first ever screen of this
     app. Measured at 390x844; on desktop the same input sits at y=234.

     The class is the PAGE stating which rail holds its answer, not a second layout rule: the
     rule is still "the answer first once the columns stack", and this is the input it was
     always missing. */
  .shell.answer-left .rail-left{order:1}
  .shell.answer-left .rail-main{order:2}
  .band{width:40%}
  .commands{grid-template-columns:1fr 1fr}
}
@media (max-width:720px){
  /* THE GLYPHS BECOME THE BUTTONS. The owner's call, and the measurements back it: the glyph
     is legible at 19px (`#349h` rendered the set down to it) while the LABEL is what overflows
     a 390px bar -- six labelled tabs cannot fit, six 48px glyph targets can, with room spare.
     The label is not deleted, it moves to `aria-label`/`title`, so the tab is still named for a
     screen reader and on a long press. Targets stay at 48px, over the 44px floor. */
  .room{min-width:48px;width:48px;height:48px;padding:0;place-items:center;display:grid;
    font-size:0;gap:0}
  .room .ic{width:22px;height:22px}
  .rooms{gap:6px;justify-content:space-between;width:100%}
  .rooms::before{inset:-8px -12px}
  .band{display:none}
  .commands{grid-template-columns:1fr}
  .lrow{grid-template-columns:4px 1fr auto;row-gap:0}
  .lclaim{grid-column:2/4;padding:0 0 13px}
  .verdict{grid-template-columns:1fr;gap:14px;justify-items:center;text-align:center}
  .rooms{order:3;width:100%;justify-content:space-between}
  .conn{margin-left:0}
}
"""


# ---------------------------------------------------------------------------
# the page

#: THE FIVE ROOMS AND THE DOCK, from the owner's settled ruling -- NOT the reference mockup's
#: `Home / Leagues / Keep / Tools / Settings`, which is a different information architecture
#: nobody has ruled on. Using the settled names keeps this page honest; whether a landing page
#: should carry room tabs AT ALL is a real open question, because no league is selected here and
#: every room is per-league. Recorded in NOTES rather than decided by a mockup.
#:
#: `#401`: these were `(icon_name, label)` pairs until the rooms took the tribal glyphs. The
#: glyph set is keyed by the ROOM NAME, so the icon name had exactly one reader left -- the tab
#: loop -- and a field nothing reads is what `#399` and `#400` were both about. A test holds
#: `set(tribal_glyphs.GLYPHS) == set(ROOMS)`, so a room added here without a glyph fails loudly
#: rather than raising KeyError on a rendered page.
#: `#440` adds "Decision Log" as the sixth. `server.SERVED_ROOMS` partitions this, so a
#: room listed and not served renders as TEXT rather than a dead link (`#365`).
ROOMS = ("Matchup", "Roster", "Draft Room", "League", "Import Audit", "Decision Log",
         "Draft History", "Trade Calculator")


def room_fragment(label):
    """Where a room tab points when nothing better is supplied: its own fragment.

    `#381`, and the same shape as `seat_fragment`/`seat_route` (`#365`). A committed mockup is a
    standalone file with no server to route to, so its room tabs are dead BY DESIGN and that
    ruling stands. `server.py` passes `room_route` instead, so the served page offers a door it
    actually has. Defaulting here keeps every committed page rebuilding byte-identically.
    """
    return f"#{esc(label.lower().replace(' ', '-'))}"


def room_route(label):
    """A room tab's real URL on the served page. The league id is filled in by the caller."""
    return f"{esc(label.lower().replace(' ', '-'))}"


def topbar(sl=None, uri=None, home=True, active=None, home_href=None, unbuilt=(),
           room_href=room_fragment):
    """The shared top bar. `active` names the ROOM that is current, for the in-league pages.

    Default `None` keeps Home lit, which is what the landing pages want and what this rendered
    before the parameter existed -- so both landing pages still rebuild byte-identically, which
    is how this edit was checked rather than assumed.

    `home_href` and `unbuilt` are `#365`. A MOCKUP may carry a tab that goes nowhere; a served
    page may not. Measured on the committed landing page: 18 fragment links, 0 of which resolved
    to an id that exists -- every one dead, including all five room tabs and Home. `server.py`
    passes a real `home_href` and names the rooms it cannot serve, and an unbuilt room renders
    as TEXT rather than as a link, so the page stops offering a door it has not got. Both
    default to the old behaviour, so the committed pages do not move.
    """
    # `#401`. The ACTIVE tab takes the gold gradient; every other state takes `currentColor`,
    # so `.room.off`'s dimming and `.room:hover`'s gold go on working untouched -- the glyph
    # inherits the tab's colour rather than this loop restating it (`#338`). `cls="ic"` puts the
    # glyph in the slot class the page already styles, including the 22px mobile override.
    rooms = "".join(
        (f'<span class="room off" title="{esc(label)} is not built yet" '
         f'aria-disabled="true">{tg.glyph(label, 19, fill="currentColor", cls="ic")}'
         f'{esc(label)}</span>'
         if label in unbuilt else
         f'<a class="room{" on" if label == active else ""}" title="{esc(label)}" '
         f'aria-label="{esc(label)}" '
         f'href="{room_href(label)}">'
         f'{tg.glyph(label, 19, fill="url(#tg)" if label == active else "currentColor", cls="ic")}'
         f'{esc(label)}</a>')
        for label in ROOMS)
    conn = ""
    if sl:
        conn = (f'<div class="conn"><p class="who">Sleeper <b>{esc(sl["username"])}</b><br>'
                f'{sync_sentence(sl)}</p>'
                f'<form method="post" action="/resync">'
                f'<button class="btn" type="submit">{icon("refresh", 17)}Resync all</button>'
                f'</form></div>')
    return f"""
  <header class="top">
    {tg.GOLD_DEFS}
    {hero_band(uri)}
    <div class="crestmark">{emblem()}<p class="word">Gold Wyrm<b>Dynasty</b></p></div>
    <nav class="rooms">
      <a class="room{' on' if home and not active else ''}" title="Home" aria-label="Home" href="{home_href or '#home'}">{icon("disk", 19)}Home</a>
      {rooms}
    </nav>
    {conn}
  </header>
  <hr class="hr">"""


def head(title, extra_css=""):
    """`extra_css` is a page's OWN stylesheet, appended after the shared one.

    `#381`: without it a new room could only be styled by editing `css()` here, which is how
    the Roster room's entire stylesheet came to be written, gated at build time, and never
    shipped -- `head()` emitted this module's `css()` and nothing else, so the page rendered
    with the shared chrome and none of its own rules, and the two gates aimed at that sheet
    passed on text the page did not contain. Defaults to empty, so every committed page that
    calls `head(title)` rebuilds byte-identically.
    """
    return f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Cinzel:wght@400;600&family=JetBrains+Mono:wght@400;600&display=swap">
<style>{ds.root_css_block()}{font_vars()}{ds.position_pill_css_block()}{css()}{extra_css}</style>
</head><body>
<div class="wrap">"""


def panel(ic, title, body, anchor=""):
    """`anchor` gives the panel an id so a command can point AT it instead of reprinting it."""
    at = f' id="{esc(anchor)}"' if anchor else ""
    return (f'<section class="panel"{at}><div class="phead">{icon(ic, 19)}<h2>{esc(title)}</h2>'
            f'</div><div class="pbody">{body}</div></section>')


#: `#453`: NAMED so a plan can be keyed on it, rather than re-typed where it is asked about.
NO_MODEL_REASON = "no model pinned, so this chair runs the provider's own default"


def routing_rows(table) -> str:
    """Which provider answers for each chair, from `bot_config.routing_table` (`#416`).

    PLACES, DOES NOT DECIDE. Every judgement here -- how many distinct voices there are, which
    of three independence captions applies, whether naming the dealt chairs tells a reader
    anything -- is the producer's, because each is a RULE and `app.py` used to spell all of them
    inline (`#338`, `#126`). This function chooses markup and nothing else.

    Reuses the provider panel's own `crow`/`cname`/`ckey`/`cstate` shape: a chair row is the same
    three columns as a credential row -- a name, a machine-readable value, a state -- so it needs
    no class of its own and cannot clash with one.
    """
    if not table["chairs"]:
        return f'<p class="hint">{absent("no chair is registered, so there is nothing to route")}</p>'
    # `#453`: THE REGION IS THE CHAIR TABLE. Four chairs with no model pinned repeated the same
    # 62-character sentence four times, once per row, in a rail panel whose whole design brief
    # is "clean dissemination over everything that fits".
    return SR.two_pass(lambda marks: _routing_rows(table, marks))


def _routing_rows(table, marks) -> str:
    rows = []
    for chair in table["chairs"]:
        # THE MODEL IS AN ABSENCE WITH A CONSEQUENCE WHEN UNSET, not a blank: an empty model runs
        # the provider's own default, which is a different fact from a chair pinned to one.
        model = (f'<code class="ckey">{esc(chair["model"])}</code>' if chair["model"]
                 else absent(NO_MODEL_REASON, marks.mark_for(NO_MODEL_REASON)))
        # THREE STATES, AND THE MIDDLE ONE IS NOT A TICK. Found by reading the rendered page: a
        # dealt chair first came out in `cstate on`, the same green check a configured credential
        # wears -- and `ASSIGNMENT_RULE`, printed directly below it, exists to say that assignment
        # is ARBITRARY and "not a claim that any family suits any chair better". Styling it as
        # approval contradicts the sentence it sits beside, which is `#368` in CSS: the state
        # crossed the boundary and its meaning did not.
        #
        #   chosen, reachable   -> `on`    the owner decided this; a tick is honest
        #   dealt, reachable    -> neutral we dealt it; `dealt_note` says why, and that is all
        #   not reachable       -> `no`    there is no key for it, so the chair cannot answer
        if not chair["reachable"]:
            state, cls = "no key for this provider", "no"
        elif chair["source"] == "dealt":
            state, cls = "dealt", ""
        else:
            state, cls = "chosen", "on"
        rows.append(f"""
    <div class="crow">
      <span class="cname">{esc(chair['label'])}</span>
      <span class="ckey">{esc(chair['provider_label'])} &middot; {model}</span>
      <span class="cstate {cls}">{esc(state)}</span>
    </div>""")
    return "".join(rows) + reason_notes(marks.notes)


def routing_form(table) -> str:
    """One chair at a time, deliberately.

    Four chairs times three fields is twelve inputs in a rail panel, and the owner's standing
    rule is clean dissemination over everything that fits. Changing a chair is also a task rather
    than a glance, so the form asks WHICH chair and then the two things about it -- three fields,
    not twelve. The table above is the glance.

    No token is emitted here; `server._with_csrf` injects it into every POST form on the way out.
    """
    chairs = "".join(f'<option value="{esc(c["role"])}">{esc(c["label"])}</option>'
                     for c in table["chairs"])
    seen, provider_opts = set(), []
    for c in table["chairs"]:
        if c["provider"] and c["provider"] not in seen:
            seen.add(c["provider"])
            provider_opts.append(
                f'<option value="{esc(c["provider"])}">{esc(c["provider_label"])}</option>')
    return f"""
  <form class="field" method="post" action="/routing">
    <select name="role" aria-label="Which chair to change">{chairs}</select>
    <select name="provider" aria-label="Which provider answers for it">{"".join(provider_opts)}</select>
    <input type="text" name="model" placeholder="model (optional)" aria-label="Model for this chair">
    <button class="btn ghost" type="submit">{icon('swap', 17)}Assign</button>
  </form>
  <p class="hint">{esc(table['model_basis'])}</p>"""


def measured_on(fx) -> str:
    """When the ages in `fx["sources"]` were measured, or that they are current.

    THE ABSENCE MEANS THE OPPOSITE OF `build_empty`'s (`#414`). This page has TWO producers: a
    committed fixture, whose `days` were a difference against a clock on the day it was captured,
    and `live_source.live_chrome`, which the server calls per request where the ages ARE now.
    `live_chrome` deliberately does not set `captured_on`, so "no capture date" means "live" by
    construction rather than by convention -- and a built page that forgot one would say
    "measured just now" wrongly, which is why the fixture carries it and the live path does not.

    `build_empty` cannot share this: it renders a fixture only, so a missing date there is a
    defect and says so. Two different absences, two different sentences, neither delegating to
    the other.
    """
    captured = (fx or {}).get("captured_on")
    if not captured:
        return ('<p class="hint">Ages are measured at the moment this page is served, against '
                'each source&rsquo;s own as-of date.</p>')
    return (f'<p class="hint">Ages measured <code>{esc(captured)}</code>. The as-of dates are '
            f'the sources&rsquo; own and do not change; the <b>days</b> beside them were a '
            f'difference against that date, not against today.</p>')


def staged_block(rows) -> str:
    """What is still waiting in staging, each row saying why (`#431`).

    PLACES, DOES NOT DECIDE. Every name, destination and reason comes from
    `upload_routing.staged_rows` by way of the payload; this chooses markup (`#338`).

    EMPTY IS NOT RENDERED AT ALL, and that is the owner's rule rather than an oversight: "I
    dont need all the variables, i dont need every everything." A panel that says "0 files
    waiting" every day teaches a reader to stop looking at it, which is the one thing this block
    must not do -- it exists for the HELD file, the single outcome this project refuses to guess
    at and the one a person has to act on.
    """
    if not rows:
        return ""
    held = [r for r in rows if r.get("destination") == "held"]
    # SHORT LABEL, COUNT IN THE NOTE, which is the shape `sechead` was built for and what its
    # siblings do. A first version put the whole sentence in the eyebrow: measured at 462px
    # inside a 304px panel, against 168 for "Model providers" and 288 for "Who answers for each
    # chair". Small caps with letter-spacing is a LABEL face, and it does not hold a sentence.
    def _files(n):
        """`1 file` / `3 files`, AND the verb forms that have to agree with it.

        One home for the count and its agreement, because keeping them apart is what produced
        "1 file are held back for other reasons" in the first version of this note -- the
        plural was derived and the verb beside it was a literal.
        """
        return ("1 file", "is", "was") if n == 1 else (f"{n} files", "are", "were")

    tail = " Each says why below." if len(rows) > 1 else " It says why below."
    if held:
        extra = ""
        rest = len(rows) - len(held)
        if rest:
            rest_name, rest_is, _ = _files(rest)
            extra = f", and {rest_name} {rest_is} held back for other reasons"
        note = f"{_files(len(held))[0]} cannot be imported without a judgement from you{extra}.{tail}"
    else:
        all_name, _, all_was = _files(len(rows))
        note = f"{all_name} {all_was} uploaded and not imported.{tail}"
    # THE SAME HEAD ITS SIBLINGS WEAR. A first version used a bare `<h2>`, which the sheet
    # styles as a page title -- it rendered twice the size of "Model providers" beside it and
    # took two lines of a 304px sidebar. `sechead` is the one home for this (`#126`).
    out = [sechead("layers", "Waiting on you", esc(note))]
    for row in rows:
        held = row.get("destination") == "held"
        # NAME AND STATE, NOT NAME AND STATE AND STATE. The first version put the destination
        # in the middle column and the word again in the state column, so every held row read
        # "held  held" -- `#379`'s defect exactly, found the same way, by looking at it.
        out.append(
            '<div class="crow">'
            f'<span class="cname">{esc(row.get("name") or "")}</span>'
            f'<span class="cstate {"no" if held else ""}">{"held" if held else "waiting"}</span>'
            "</div>"
            f'<p class="hint" style="margin:2px 0 10px">{esc(row.get("reason") or "")}</p>')
    return "".join(out)


def upload_forms(leagues=()) -> str:
    """The two upload forms for the data panel: provider files, and one external source.

    NO TOKEN IS EMITTED HERE. `server._with_csrf` injects the hidden input into every
    `<form ... method="post" ...>` on the way out, which is what lets this builder stay
    server-agnostic and the committed page stay a standalone file.

    `leagues` is `[(id, name)]` for the league select, and an EMPTY sequence is a real state
    rather than a missing one: before a sync there are no leagues, and a Free Agent Finder export
    uploaded then is reported as needing one rather than guessed at. So the select is omitted
    entirely instead of being rendered empty and disabled.

    The source list is DERIVED from `data_merger.external_upload_targets()`, which is already the
    one home for which filename each source overwrites (`#126`). A page that listed the three
    sources itself would be a second copy, and the one that matters: saving under any other name
    double-counts that source in the composite instead of refreshing it.
    """
    import data_merger

    targets = data_merger.external_upload_targets()
    options = "".join(
        f'<option value="{esc(s)}">{esc(data_merger.external_source_label(s))}'
        f' &mdash; {esc(targets[s])}</option>' for s in sorted(targets))
    league_field = ""
    if leagues:
        # SORTED BY NAME, not by the page's attention order. The league LIST is ordered by what
        # needs attention first, which is information; a dropdown is not a priority list, and a
        # person scanning it for one league expects a predictable order. Found by reading the
        # rendered page -- the options came out seat02, seat04, seat05, seat01, ...
        picks = "".join(f'<option value="{esc(i)}">{esc(n)}</option>'
                        for i, n in sorted(leagues, key=lambda pair: str(pair[1]).lower()))
        league_field = (
            '<select name="league_id" aria-label="League for a roster-specific export">'
            f'<option value="">not league-specific</option>{picks}</select>')
    return f"""
  <form class="field" method="post" action="/upload" enctype="multipart/form-data">
    <input type="file" name="files" multiple
           accept=".pdf,.csv,.json,.png,.jpg,.jpeg,.webp,.gif,.txt"
           aria-label="Provider files to upload" required>
    {league_field}
    <button class="btn" type="submit">{icon('plus', 17)}Upload</button>
  </form>
  <p class="hint">Each file is routed by its own CONTENT, not its name: Dynasty Rankings and a
     Trade Value Chart are keyed to a scoring format and go to the shared pool; a Free Agent
     Finder export reads one league&rsquo;s roster and needs that league named above. Anything
     unrecognised is kept as reference material rather than discarded. A PDF whose table reads
     as dynasty while its own title says REDRAFT is <b>held, not imported</b> &mdash; this server
     will not guess at that one, and says so per file.</p>
  <form class="field" method="post" action="/external-source" enctype="multipart/form-data">
    <select name="source" aria-label="Which external source to refresh">{options}</select>
    <input type="file" name="file" accept=".csv" aria-label="Replacement CSV" required>
    <button class="btn ghost" type="submit">{icon('refresh', 17)}Replace</button>
  </form>
  <p class="hint">Replaces that source&rsquo;s export outright, under the exact filename shown
     &mdash; a fresher copy in the same column shape. Saved under any other name it would sit
     beside the old one as a second opinion from the same source, counting twice.</p>"""


def build(fx, seat_paths=None, *, seat_pairs=None, standin=STANDIN,
          link=seat_fragment, unbuilt=(), accepted=None, as_of=None) -> str:
    """`seat_pairs` is the in-memory form, for a server rendering live snapshots.

    Exactly one of the two is supplied. The committed page passes paths and rebuilds
    byte-identically; `server.py` passes `(league_id, fixture)` pairs built by
    `live_source.from_snapshot`, which never touch disk.

    `link` decides where a league row points. It defaults to a fragment so the committed page
    stays a standalone file; `server.py` passes `seat_route` so each row opens that league's own
    dashboard (`#365`). A parameter rather than a mode flag, because a builder reading global
    state from a threaded server is the thing `#358` already refused to do.
    """
    arch = set(fx.get("archived_seats") or [])
    if (seat_paths is None) == (seat_pairs is None):
        raise ValueError("pass exactly one of seat_paths / seat_pairs")
    attention, quiet, archived = (league_rows(seat_paths, arch) if seat_pairs is None
                                  else league_rows_from(seat_pairs, arch, accepted, as_of))
    total = len(attention) + len(quiet)
    sl, left = fx["sleeper"], (fx.get("left_leagues") or [])
    uri = banner_data_uri()

    configured = set(fx.get("configured_credentials") or [])
    # `#416`: the routing picture, composed by `bot_config` and placed below. The two
    # vocabularies have to be crossed here and only here: `configured_credentials` is a list of
    # `key_field`s (what a credential is called) and `routing_table` wants provider IDS (who
    # answers), and the registry is the one thing that knows both.
    routing = bot_config.routing_table(
        [pid for pid in providers.ids() if providers.get(pid).key_field in configured])
    n_prov = len(providers.ids())
    n_on = sum(1 for pid in providers.ids() if providers.get(pid).key_field in configured)
    dated = [s["days"] for s in fx["sources"] if s["days"] is not None]
    oldest = f"{max(dated)}d" if dated else "&mdash;"

    add_body = f"""
  <p class="sub">Two different things, so they are two different fields.</p>
  <form class="field" method="post" action="/add">
    <input type="text" name="league_id" placeholder="Sleeper league ID"
           aria-label="Sleeper league ID" required>
    <button class="btn" type="submit">{icon('plus', 17)}Add</button>
  </form>
  <p class="hint">Adds <b>one</b> league by its Sleeper ID and leaves the rest of the list
     alone. For a league the account lookup does not return.</p>
  <div class="or">or</div>
  <form class="field" method="post" action="/discover">
    <input type="text" name="username" placeholder="Sleeper username"
           aria-label="Sleeper username" value="{esc(sl['username'])}" required>
    <button class="btn ghost" type="submit">{icon('user', 17)}Find leagues</button>
  </form>
  <p class="hint">Looks up the account and shows what it returns: leagues you do not have yet,
     offered to add, and leagues you track that it no longer lists &mdash; which is how a league
     you have left is detected. It REPLACES nothing; you choose. No password: Sleeper does not
     use one.</p>"""

    manage_body = f"""
  <p class="sub">Archiving and ordering are local conveniences. Sleeper has no concept of
     either, so nothing here changes anything on Sleeper.</p>
  <div class="crow">{icon('archive', 17)}<span>Archived <span class="ckey">hidden from the
     list</span></span><span class="cstate {'on' if archived else 'no'}">{len(archived)}</span></div>
  <div class="crow">{icon('swap', 17)}<span>You left <span class="ckey">{esc(left[0]['name'])
     if left else 'none detected'}</span></span>
     <span class="cstate {'on' if left else 'no'}">{len(left)}</span></div>
  <p class="hint" style="margin-top:15px">Detected by diffing Sleeper&rsquo;s league list
     against the leagues this app was tracking &mdash; left, removed, or deleted.</p>
  <button class="btn ghost" popovertarget="pop-delete">What deleting removes</button>
  <div popover id="pop-delete" class="pop">
    <p class="popttl">Deleting a league</p>
    <p class="popmeta">local purge &middot; asks first</p>
    <p class="pcost">It removes, for that league only:</p>
    <ul class="pcost" style="padding-left:18px;margin-bottom:14px">
      {''.join(f'<li>{c}</li>' for c in DELETE_COSTS)}</ul>
    <p class="pcost"><b>{DELETE_NOT}</b></p>
  </div>"""

    conn_body = f"""
  <p class="sub">Sleeper is where the leagues come from. Everything on this page is computed
     without a model provider &mdash; they are optional, and only the assistant uses them.</p>
  <div class="crow">{icon('user', 17)}<span>Sleeper <span class="ckey">{esc(sl['username'])}
     </span></span><span class="cstate on">{icon('check', 15, 'ok')} connected</span></div>
  <div class="sechead" style="margin:17px 0 2px">{icon('link', 17)}
    <p class="eyebrow">Model providers</p><span class="rule"></span></div>
  <p class="sub" style="margin-bottom:6px">Listed from the registry, not written into this
     page. A provider registered in the app appears here on its own.</p>
  {provider_rows(configured)}
  <p class="hint" style="margin-top:15px">Keys are read from the environment or pasted as a
     <code>.env</code> block. This page never shows a key&rsquo;s value, only whether one is
     set &mdash; and the name beside each is the environment variable to set it under.</p>
  <div class="sechead" style="margin:17px 0 2px">{icon('swap', 17)}
    <p class="eyebrow">Who answers for each chair</p><span class="rule"></span></div>
  {routing_rows(routing)}
  <p class="hint" style="margin-top:12px">{esc(routing['voices_note'])}</p>
  {f'<p class="hint">{esc(routing["dealt_note"])}</p>' if routing['dealt_note'] else ''}
  {routing_form(routing)}"""

    data_body = f"""
  <p class="sub">What a resync refreshes, and how old each source is now.</p>
  {source_rows(fx['sources'])}
  <p class="hint" style="margin-top:15px">A source with no date is not loaded. It renders as an
     em dash carrying its reason, never as a zero.</p>
{measured_on(fx)}
{staged_block(fx.get("staged_uploads") or [])}{upload_forms([(r["seat"], r["league"] or r["seat"]) for r in (attention + quiet + archived)])}"""

    quiet_note = ("These were checked and nothing came back. They are listed, not hidden &mdash; "
                  "a league missing from the page would read as an error, not as calm.")

    return f"""{head('Your Leagues')}
{topbar(sl, uri, unbuilt=unbuilt)}

  <div class="shell">
    <div class="rail-left">
      {panel('link', 'Connections', conn_body, anchor='conn')}
      {panel('disk', 'On disk', data_body, anchor='ondisk')}
    </div>

    <div class="rail-main">
      <section class="verdict">
        {crest(str(len(attention)), str(total))}
        <div class="vtext">
          <h1>{len(attention)} of your {total} leagues want something.</h1>
          <p>Ordered by what KIND of thing is open, never by its size &mdash; a hole is a hole
             in any league, but two leagues&rsquo; figures are different units wearing one
             label. Open a league for the detail; this page only says which.</p>
        </div>
      </section>
      {f'''<p class="standin"><span class="stamp">{icon('layers', 14)}Constructed</span>
         <span>{standin}.</span></p>''' if standin else ''}

      {sechead('crown', 'Needs you')}
      <div class="leagues">{''.join(row_html(r, i, link) for i, r in enumerate(attention))}</div>

      {sechead('check', 'Nothing open', quiet_note)}
      <div class="leagues">{''.join(row_html(r, i, link) for i, r in enumerate(quiet))}</div>

      {sechead('archive', 'Archived', 'Hidden from the list above. Still synced.') if archived else ''}
      {'<div class="leagues">' + ''.join(row_html(r, i, link) for i, r in enumerate(archived)) + '</div>' if archived else ''}

      {sechead('gear', 'Set up')}
      <div class="commands">
        <button class="cmd" popovertarget="pop-add">{icon('plus', 21)}Add a league
          <s>one by ID, or a whole account</s></button>
        <button class="cmd" popovertarget="pop-manage">{icon('layers', 21)}Manage
          <s>{len(archived)} archived &middot; {len(left)} left</s></button>
        <a class="cmd" href="#conn">{icon('link', 21)}Connections
          <s>Sleeper &middot; {n_on} of {n_prov} providers</s></a>
        <a class="cmd" href="#ondisk">{icon('disk', 21)}Data
          <s>oldest source {oldest}</s></a>
      </div>
      <div popover id="pop-add" class="pop">{add_body}</div>
      <div popover id="pop-manage" class="pop">{manage_body}</div>
    </div>
  </div>

  <p class="foot">
    Claim detail lives inside a league, not here. This page answers one question &mdash; which
    league wants me &mdash; and carries the verbs that change the set.<br>
    A count of real things, never a score. No portfolio grade, no worst-league ranking and no
    cross-league total exists to show.
  </p>
</div>
</body></html>"""


def build_unsynced(fx, *, unbuilt=()) -> str:
    """THE FIRST SCREEN, and the one a new user actually meets.

    `front_page.compose_unsynced` already composes this state with an `action` and an
    `action_cost`; this draws that shape rather than inventing a second empty state.

    NOTE THE LAYOUT DIFFERS FROM THE SYNCED PAGE ON PURPOSE. The reference mockup put the
    "No leagues yet / Connect to Sleeper" column BESIDE a list of ten synced leagues. As a way
    of showing both pages at once that is fine; as a UI it is a contradiction -- those two
    states are mutually exclusive, and a user who has synced can never see the connect panel.
    So the connect rail exists only here, and the synced page gives that column to standing
    state instead.
    """
    uri = banner_data_uri()
    connect_body = f"""
  <p class="sub">Either route works, and both can be used together later.</p>
  <form class="field" method="post" action="/discover">
    <input type="text" name="username" placeholder="Sleeper username"
           aria-label="Sleeper username" required>
    <button class="btn" type="submit">{icon('user', 17)}Find leagues</button>
  </form>
  <p class="hint">FINDS the leagues on the account and lets you pick which to add &mdash; it
     imports nothing on its own. No password: Sleeper does not use one.</p>
  <div class="or">or</div>
  <form class="field" method="post" action="/add">
    <input type="text" name="league_id" placeholder="Sleeper league ID"
           aria-label="Sleeper league ID" required>
    <button class="btn ghost" type="submit">{icon('plus', 17)}Add one</button>
  </form>
  <p class="hint">For a league the account lookup does not return.</p>"""

    disk_body = f"""
  <p class="sub">Loaded now, before any sync. These price the board; the sync adds your
     league&rsquo;s own rules.</p>
  {source_rows(fx['sources'])}
  <p class="hint" style="margin-top:15px"><b>Until you sync,</b> the board cannot price to a
     league&rsquo;s scoring: the player universe and the league-scored projections both arrive
     with the sync.</p>
{measured_on(fx)}
{staged_block(fx.get("staged_uploads") or [])}{upload_forms()}"""

    return f"""{head('Connect Sleeper')}
{topbar(None, uri, unbuilt=unbuilt)}

  <div class="shell answer-left">
    <div class="rail-left">
      {panel('link', 'Connect to Sleeper', connect_body)}
    </div>
    <div class="rail-main">
      <section class="verdict empty">
        {wyrm_mark()}
        {crest('0', '0')}
        <div class="vtext">
          <h1>No leagues yet.</h1>
          <p>Sleeper needs a username and no password. Syncing an account pulls every league it
             returns; a single league can be added by its ID instead. Nothing on this page is
             computed until one of those happens.</p>
        </div>
      </section>
      {sechead('disk', 'What is already on disk')}
      {panel('chart', 'Sources', disk_body)}
    </div>
  </div>

  <p class="foot">This is the state the app is in before a username is entered &mdash; composed
    from the same freshness rows the synced page reports, so the two cannot disagree.</p>
</div>
</body></html>"""


def main(argv=None):
    fx = json.loads(FIXTURE.read_text())
    seats = glob.glob(SEATS)
    if not seats:
        raise SystemExit(f"no seat fixtures matched {SEATS}")

    # BUILD-TIME GATES. A measured floor that fails the build is worth more than a measured
    # floor in a report nobody re-runs -- but only if it reads THIS page. Each takes its
    # subject as an argument for exactly that reason; see their docstrings.
    assert_marks_are_visible()
    assert_type_floor(css())
    assert_vars_resolve(ds.root_css_block(), font_vars(), ds.position_pill_css_block(), css())

    OUT.write_text(build(fx, seats))
    OUT_EMPTY.write_text(build_unsynced(fx))
    for p in (OUT, OUT_EMPTY):
        print(f"{p}  {len(p.read_text()):,} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
