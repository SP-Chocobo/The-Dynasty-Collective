#!/usr/bin/env python3
"""THE FIFTH ROOM — IMPORT AUDIT, and it answers a different question from its namesake.

`#409`. `app.py`'s Import Audit runs SIX LIVE NETWORK PROBES behind a button and asks "what
can Sleeper tell me right now". Every served GET room reads a snapshot off disk, and this
server reaches Sleeper only on its four POST routes (`server.WRITES`). `#408` scoped the gap
rather than porting across it: four of those six probes ask about things `sync_league` already
writes down, so the honest room is not a thinner copy. It asks **"what did my last import
bring back, and what is missing from it"** — a question a reader of a snapshot can have
answered truthfully, which the live one cannot be on a stateless GET.

EVERY ROW CARRIES ITS REASON WHEN IT IS NOT `arrived`. That is `#187`, and an audit is where
the rule earns the most: "0" tells a reader nothing about whether the sync failed, the league
has none, or the field was never captured, and those three demand different actions. The
`Player database` row is the sharpest — its absence is PERMANENT until a producer changes, so a
reader who is not told that will re-sync forever.

THE PAGE COMPUTES NOTHING (`#338`). Rows, their states and the snapshot's age all arrive from
`live_source.import_audit_from`. The age especially: `#397`'s builder derived one against the
fixture's frozen clock and rendered "pulled 535339m ago" on picks ninety seconds old.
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
import live_source as ls


def _by_path(name, path):
    """Load a module BY PATH -- round5 and round7 both hold `build_landing.py` and
    `build_dashboard.py`, and a plain import binds by `sys.path` order (`#397`)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


_R5_DASH = _by_path("r5a_build_dashboard", ROOT / "ui_explore" / "round5" / "build_dashboard.py")
absent, esc = _R5_DASH.absent, _R5_DASH.esc
LAND = _by_path("r7a_build_landing", HERE / "build_landing.py")

LOUD = ROOT / "ui_explore" / "audit_fixture.json"
QUIET = ROOT / "ui_explore" / "audit_none_fixture.json"
OUT = HERE / "audit.html"
OUT_QUIET = HERE / "audit_none.html"

#: The four states `live_source` emits, mapped to the one thing the page adds: a colour. The
#: WORDS are the producer's; this only decides how each looks (`#338`).
STATE_CLASS = {"arrived": "aok", "partial": "apart", "missing": "agone",
               "not captured": "anocap"}


def assert_no_class_is_already_claimed(sheet: str):
    """`#381`: scoping under `.aud` does not protect against an UNSCOPED shared rule of the
    same name, which would restyle this page from a sheet it does not own."""
    import re
    mine = set(re.findall(r"\.([a-z][\w-]*)", sheet))
    shared = set(re.findall(r"\.([a-z][\w-]*)", LAND.css()))
    clash = sorted(n for n in mine & shared if n not in {"aud"})
    if clash:
        raise SystemExit(f"audit room claims classes the shared sheet already owns: {clash}")


def assert_sheet_ships(page: str, sheet: str):
    if sheet.strip() not in page:
        raise SystemExit("the audit room's stylesheet did not reach the page")


def age_text(seconds) -> str:
    """The producer measured it; this only spells it. A `None` is an absence with a reason,
    never a 0 (`#187`).

    `#448`: THE BUCKETS MOVED OUT, THE VERB STAYED. This function used to own both, and so did
    four other places, which disagreed -- the same 21-day-old snapshot read "21d ago" here,
    "504h ago" in the league list and "30240m ago" on the draft strip. `age_phrase` is the one
    home for the buckets now; "synced" is this page's word and belongs to this page.
    """
    phrase = ls.age_phrase(seconds)
    return f"synced {phrase}" if phrase else ""


def line(row) -> str:
    """One audited thing.

    A row that did not arrive has NO measurement, and the first draft rendered the placeholder
    "nothing to show" in the same gold mono as "180 picks made" -- an absence dressed as a
    value. Found by LOOKING at the page, which is where every defect since `#362` has been
    found. The state pill and the reason beneath are this row's content, and `#187` is
    satisfied by them rather than by a filler string.

    THE ATTRIBUTES ARE DOUBLE-QUOTED ON PURPOSE. The draft built these with nested f-strings
    and emitted `class='awhy'`, which is valid HTML and invisible to
    `EveryClassTheMarkupEmitsIsStyledByThePageThatEmitsIt`, whose scan is `class="([^"]+)"`. A
    room whose classes the class guard cannot see is a room outside the gate that exists to
    catch exactly `#374`'s defect.
    """
    state = str(row.get("state") or "")
    cls = STATE_CLASS.get(state, "agone")
    parts = [f'<p class="aname">{esc(str(row.get("name") or ""))}</p>']
    detail = str(row.get("detail") or "")
    if detail:
        parts.append(f'<p class="adetail">{esc(detail)}</p>')
    why = str(row.get("why") or "")
    if why:
        parts.append(f'<p class="awhy">{esc(why)}</p>')
    return (f'<div class="arow">'
            f'<span class="apip {cls}">{esc(state)}</span>'
            f'<div class="abody">{"".join(parts)}</div></div>')


def rows_block(rows) -> str:
    return f'<div class="alist">{"".join(line(r) for r in rows)}</div>'


def no_audit(why) -> str:
    """The page for a league with no snapshot, and it is the one that matters most.

    THE FIRST DRAFT USED `absent(why)` HERE AND RENDERED AN EM DASH. The reason went into a
    `title` tooltip and nothing else appeared on the page -- `#368` exactly, where "the STATE
    crossed this boundary and the REASON did not", on the one page whose entire content IS the
    reason. Found by looking at it; every gate was green.

    `absent()` is right for a cell in a table of values, where an em dash holds a column and a
    tooltip explains it. It is wrong when the absence IS the page. This room is read by someone
    asking why their league looks empty, and the answer has to be legible without hovering --
    on a phone there is no hover at all.
    """
    text = why or ("no audit is available for this league, and no reason was recorded -- "
                   "which is itself a defect worth reporting")
    return '<div class="anone"><p class="anowhy">' + esc(text) + "</p></div>"


def css() -> str:
    """Audit-only rules, EVERY ONE scoped under `.aud`, with names the shared sheet does not
    claim."""
    return """
.aud{max-width:52rem;margin:0 auto;padding:0 22px 64px;position:relative;z-index:2}
.aud .ahead{display:flex;align-items:baseline;gap:14px;flex-wrap:wrap;margin:4px 0 6px}
.aud .ahead h1{font:400 1.75rem/1.15 var(--display);color:var(--gold-b);margin:0;
  letter-spacing:.04em}
.aud .aage{margin:0;color:var(--muted);font-size:.86rem;font-variant-numeric:tabular-nums}
.aud .asub{margin:0 0 22px;color:var(--dim);font-size:.86rem;max-width:44rem}
.aud .alist{display:flex;flex-direction:column;gap:2px}
.aud .arow{display:flex;gap:14px;align-items:flex-start;padding:13px 2px;
  border-bottom:1px solid var(--line)}
.aud .arow:last-child{border-bottom:none}
.aud .apip{flex:0 0 auto;min-width:6.6rem;text-align:center;padding:4px 9px;border-radius:5px;
  font:400 .75rem/1.35 var(--display);letter-spacing:.1em;text-transform:uppercase;
  border:1px solid var(--line-2)}
.aud .apip.aok{color:var(--emerald-b);border-color:var(--emerald)}
.aud .apip.apart{color:var(--amber-b);border-color:var(--amber)}
.aud .apip.agone{color:var(--crimson-b);border-color:var(--crimson)}
.aud .apip.anocap{color:var(--dim)}
.aud .abody{min-width:0}
.aud .aname{margin:0;font:400 1rem/1.3 var(--sans);color:var(--ink)}
.aud .adetail{margin:3px 0 0;font:400 .92rem/1.4 var(--mono);color:var(--gold);
  font-variant-numeric:tabular-nums}
.aud .awhy{margin:7px 0 0;color:var(--muted);font-size:.88rem;line-height:1.5;max-width:42rem}
.aud .anone{margin:18px 0 0;padding:16px 18px;border-radius:8px;
  border:1px solid var(--line-2);border-left:3px solid var(--amber);background:var(--surface-2)}
.aud .anowhy{margin:0;color:var(--ink);font-size:.95rem;line-height:1.55;max-width:44rem}
@media (max-width:620px){
  .aud .arow{flex-direction:column;gap:8px}
  .aud .apip{min-width:0;align-self:flex-start}
}
"""


def build(fx, home=None, unbuilt=(), room_href=None) -> str:
    audit, why = fx.get("import_audit"), fx.get("import_audit_why")
    rows = (audit or {}).get("rows") or []
    age = age_text((audit or {}).get("age_seconds"))
    body = rows_block(rows) if rows else no_audit(why)
    return f"""{LAND.head('Import Audit', css())}
{LAND.topbar(None, None, home=bool(home), active='Import Audit', home_href=home,
             unbuilt=unbuilt, room_href=room_href or LAND.room_fragment)}
<div class="aud">
  <div class="ahead"><h1>Import Audit</h1>
    {f'<p class="aage">{esc(age)}</p>' if age else ''}
  </div>
  <p class="asub">What the last sync brought back for this league, and what it did not. Every
   line that is not <em>arrived</em> says why, because a count of zero and a thing never
   captured are different facts and want different answers.</p>
  {body}
</div>
</body></html>"""


def main(argv=None):
    assert_no_class_is_already_claimed(css())
    LAND.assert_type_floor(css())
    LAND.assert_vars_resolve(ds.root_css_block(), LAND.font_vars(),
                             ds.position_pill_css_block(), LAND.css(), css())
    for path, fixture in ((OUT, LOUD), (OUT_QUIET, QUIET)):
        page = build(json.loads(pathlib.Path(fixture).read_text()))
        assert_sheet_ships(page, css())
        path.write_text(page)
        print(f"{path}  {len(page):,} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
