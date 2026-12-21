#!/usr/bin/env python3
"""THE SIXTH ROOM -- THE DECISION LOG: every verdict this league has been given, and whether
anyone has said yet how it turned out.

`#440`. The last reference surface that lived only inside `app.py`. The STORE was already a
clean producer -- `decision_log` has `load_decisions`, `set_outcome` and a search -- but WHICH
COLUMNS a reader sees, in what ORDER, and NEWEST FIRST were a dict comprehension inside a
Streamlit render path, unreachable without importing Streamlit. That is the shape the
retirement direction names and `#411` set the pattern for: lift the decision to a producer,
let the page place it.

IT GAINED A COLUMN BY MOVING, and that is the finding rather than a side effect. `dissent` has
been stored by `log_decision` since it was written, is asked for by `llm_engine`'s own prompt
("DISSENT: <only if CONVICTION is Majority -- which analyst dissented and why, one line>"), and
is read by `pick_debate`. The Streamlit table dropped it, so the only place it had ever been
drawn is a file under `mockups/`. A panel's disagreement is exactly what the owner's standing
rule asks a surface to keep: "there are going to be multiple valid options".

THIS ROOM READS. Recording how a call played out is a WRITE and it stays in `app.py` for now,
said plainly at the foot of the page rather than left for a reader to discover -- the same
boundary `#431` drew for a held upload.
"""
from __future__ import annotations

import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "ui_explore" / "round5"))

import design_system as ds
import decision_log


def _by_path(name, path):
    """Load a module BY PATH -- round5 and round7 both hold `build_landing.py` (`#397`)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


_R5_DASH = _by_path("r7d_build_dashboard", ROOT / "ui_explore" / "round5" / "build_dashboard.py")
absent, esc = _R5_DASH.absent, _R5_DASH.esc
LAND = _by_path("r7d_build_landing", HERE / "build_landing.py")

LOUD = ROOT / "ui_explore" / "decisions_fixture.json"
QUIET = ROOT / "ui_explore" / "decisions_none_fixture.json"
OUT = HERE / "decisions.html"
OUT_QUIET = HERE / "decisions_none.html"

TYPE_FLOOR_REM = 0.75

#: Columns a reader scans rather than reads -- short, fixed-width values that line up down the
#: page. Everything else is prose and gets the full width of its row.
NARROW = frozenset({"date", "conviction", "outcome"})

WHERE_OUTCOMES_ARE_RECORDED = (
    "Recording how a call turned out is the one thing this room does not do. It is a write, "
    "and it belongs where the keys are: open the Decision Log in app.py, pick the decision, "
    "and save an outcome there. This page will show it on the next load."
)


def assert_no_class_is_already_claimed(sheet: str):
    """`#381`: scoping under `.dec` does not stop an UNSCOPED shared rule applying here."""
    import re
    mine = set(re.findall(r"\.([A-Za-z][\w-]*)", re.sub(r"/\*.*?\*/", "", sheet, flags=re.S)))
    shared = re.sub(r"/\*.*?\*/", "",
                    LAND.css() + ds.position_pill_css_block() + ds.root_css_block(), flags=re.S)
    clash = sorted((mine - {"dec"}) & set(re.findall(r"\.([A-Za-z][\w-]*)", shared)))
    if clash:
        raise SystemExit(f"{len(clash)} class name(s) this page styles are ALREADY styled by "
                         f"the shared stylesheet: {clash}. Rename them.")


def assert_sheet_ships(page: str, sheet: str):
    """`#381`: a gate on a stylesheet the page does not contain is not a gate."""
    anchors = [l.split("{", 1)[0].strip() for l in sheet.splitlines()
               if l.startswith(".dec") and "{" in l]
    if len(anchors) < 6:
        raise SystemExit(f"only {len(anchors)} `.dec` rules; this gate points at nothing")
    missing = [a for a in anchors if a not in page]
    if missing:
        raise SystemExit(f"{len(missing)} of {len(anchors)} rules are not in the built page -- "
                         f"the stylesheet was gated but never shipped: {missing[:4]}")


def cell(row, field: str) -> str:
    """One value, or the REASON it is empty -- never a bare blank (`#187`).

    The reason is `decision_log.EMPTY_MEANS`', not this page's. An empty `dissent` is a real
    state with a real cause ("no chair dissented, or conviction was not Majority"), and a page
    that drew it as an em dash with nothing behind it would be inviting the reader to guess.
    """
    value = (row.get(field) or "").strip()
    if value:
        return esc(value)
    why = decision_log.EMPTY_MEANS.get(field)
    return absent(why) if why else absent(
        f"this row carries no {field} and this page has no reason on file for that, "
        "which is itself a defect")


def decision_block(row) -> str:
    """One decision, as a definition list rather than a table row.

    NOT A TABLE. Eleven columns of mixed prose and one-word values made a horizontal scroll on
    anything narrower than a desktop -- `#430`'s defect, which this room would otherwise have
    reintroduced on its first commit. A reader scans the head (date, call, conviction, outcome)
    and reads the body; the phone layout stacks instead of scrolling sideways.
    """
    head = "".join(
        f'<span class="dk">{esc(label)}</span><span class="dv">{cell(row, field)}</span>'
        for label, field in decision_log.DECISION_COLUMNS if field in NARROW)
    body = "".join(
        f'<div class="drow"><p class="dlab">{esc(label)}</p>'
        f'<p class="dtxt">{cell(row, field)}</p></div>'
        for label, field in decision_log.DECISION_COLUMNS if field not in NARROW)
    return f'<article class="dcard"><div class="dhead">{head}</div>{body}</article>'


def no_decisions(why) -> str:
    """`#187`: the absence carries the reason the CALLER gave, never one invented here."""
    return ('<section class="dnone"><p class="nhd">No decisions yet</p>'
            f'<p class="nwy">{esc(why) if why else absent("the producer gave no reason, which is itself a defect")}</p>'
            '</section>')


def css() -> str:
    """Decision-Log-only rules, EVERY ONE scoped under `.dec`, with names the shared sheet does
    not already claim (`#381` -- scoping alone does not protect against an unscoped rule)."""
    return """
.dec{max-width:62rem;margin:0 auto;padding:0 22px 64px;position:relative;z-index:2}
.dec .dhd{display:flex;align-items:baseline;gap:14px;flex-wrap:wrap;margin:4px 0 6px}
.dec .dhd h1{font:400 1.75rem/1.15 var(--display);color:var(--gold-b);margin:0;
  letter-spacing:.04em}
.dec .dhd p{margin:0;color:var(--muted);font-size:.86rem}
.dec .dintro{margin:0 0 22px;color:var(--muted);font-size:.86rem;max-width:52rem}
.dec .dcard{border:1px solid var(--line);border-radius:8px;background:var(--surface-2);
  padding:14px 16px;margin:0 0 14px}
.dec .dhead{display:flex;flex-wrap:wrap;align-items:baseline;gap:6px 22px;margin:0 0 10px;
  padding:0 0 10px;border-bottom:1px solid var(--line)}
.dec .dk{font:400 .75rem/1 var(--display);letter-spacing:.12em;text-transform:uppercase;
  color:var(--dim)}
.dec .dv{font:400 .92rem/1.2 var(--mono);color:var(--ink);margin-right:8px}
.dec .drow{display:grid;grid-template-columns:8.5rem minmax(0,1fr);gap:4px 16px;
  align-items:baseline;padding:4px 0}
.dec .dlab{margin:0;font:400 .76rem/1.4 var(--display);letter-spacing:.08em;
  text-transform:uppercase;color:var(--dim)}
.dec .dtxt{margin:0;color:var(--ink);font-size:.9rem;overflow-wrap:anywhere}
.dec .dnone{border:1px solid var(--line-2);border-radius:8px;padding:22px 24px;
  background:var(--surface-2)}
.dec .nhd{margin:0;font:400 1.1rem/1.2 var(--display);color:var(--gold-b)}
.dec .nwy{margin:8px 0 0;color:var(--muted);font-size:.9rem;max-width:44rem}
.dec .dfoot{margin:28px 0 0;color:var(--dim);font-size:.82rem;max-width:48rem}
@media (max-width:620px){.dec .drow{grid-template-columns:minmax(0,1fr)}}
"""


def build(fx, home=None, unbuilt=(), room_href=None) -> str:
    rows = fx.get("decisions")
    why = fx.get("decisions_why")
    body = ("".join(decision_block(r) for r in rows) if rows else no_decisions(why))
    count = (f"{len(rows)} recorded" if rows else "")
    return f"""{LAND.head('Decision Log', css())}
{LAND.topbar(None, None, home=bool(home), active='Decision Log', home_href=home,
             unbuilt=unbuilt, room_href=room_href or LAND.room_fragment)}
<div class="dec">
  <div class="dhd"><h1>Decision Log</h1>
    <p>{esc(fx.get("league_name")) if fx.get("league_name") else absent("this capture carries a league CONFIG but no league name")}</p>
    {f'<p>{esc(count)}</p>' if count else ''}
  </div>
  <p class="dintro">Every Moderator verdict this league has been given, newest first &mdash;
    the record to check back against once a pick is made or a trade lands.</p>
  {body}
  <p class="dfoot">{esc(WHERE_OUTCOMES_ARE_RECORDED)}</p>
</div>
</body></html>"""


def main(argv=None):
    assert_no_class_is_already_claimed(css())
    LAND.assert_type_floor(css())
    LAND.assert_vars_resolve(ds.root_css_block(), LAND.font_vars(),
                             ds.position_pill_css_block(), LAND.css(), css())
    for path, fixture in ((OUT, LOUD), (OUT_QUIET, QUIET)):
        page = build(json.loads(fixture.read_text()))
        assert_sheet_ships(page, css())
        path.write_text(page)
        print(f"{path}  {len(page):,} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
