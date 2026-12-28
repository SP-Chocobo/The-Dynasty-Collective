"""#150's driver: draft every format in draft_battery.league_matrix() and write the report.

Committed as an instrument rather than a test because it is a MEASUREMENT, not an assertion --
a full matrix is thousands of real board builds and takes hours, which belongs in a deliberate
run, not in `python -m unittest`. test_draft_battery.py holds the part that must stay fast: that
every audit actually fires on the defect it names.

    python3 run_draft_battery.py [--out BATTERY_REPORT.json] [--only LABEL,LABEL]

The report separates FINDINGS (structural defects -- the league's own rules were violated) from
DISTRIBUTIONS (numbers for a person to read, where judging them would need a threshold nobody
has argued for). See draft_battery's docstring for why that split is the whole design.
"""

from __future__ import annotations

import argparse
import datetime
import json
import time
from pathlib import Path

import data_merger as dm
import draft_battery
import draft_room as dr
import roster_diagnostics
import player_universe
import resume_join
import store_io

REPORT_PATH = Path("BATTERY_REPORT.json")

#: Every position a format in the matrix can start. Built once and shared, so all 30 formats
#: draft from the SAME pool -- which is what makes the comparative audits legitimate: a
#: difference between two formats has to come from the format, not from a different universe.
BATTERY_POSITIONS = ("QB", "RB", "WR", "TE", "K", "DEF", "DL", "LB", "DB")


CAPTURE_PATH = Path("data/fixtures/sleeper_capture.json")


def build_players_db(merger: dm.DataMerger, positions=BATTERY_POSITIONS, *,
                     recorded_universe: bool = False,
                     capture_path: Path = CAPTURE_PATH) -> dict[str, dict]:
    """Every real baseline player as a Sleeper-SHAPED row, reconstructed from the vendor table.

    CARRIES NO injury_status, AND THAT IS THE POINT OF ITS NAME NOW (#201). The vendor export
    has no health column, so a pool built from it gives every player a status of None and
    `risk_adj` is 0.00 for all of them. The battery ran on this for its entire life, which means
    every arm ever certified described a board with no health signal on it at all -- discovered
    when a four-arm risk_adj ablation returned "0 players moved" in every arm and the reason
    turned out to be an empty status counter, not a null result.

    KEPT, NOT DELETED, and kept as the universe of the measurements that already used it:
    run_demand_reach_audit.py records results against this pool, and silently re-pointing it at
    a different universe would make a recorded experiment describe something else under the same
    name -- the hazard test_measurement_script_boundary now enforces. New work uses
    build_players_db_from_capture below.

    SO IT NOW REFUSES TO BE THE DEFAULT (#222). While a capture exists on disk this RAISES,
    unless the caller passes `recorded_universe=True` -- which means "I am one of the recorded
    measurements whose published results are stated against this pool", not "I checked and it
    is fine". #201 made the battery raise on a MISSING capture and test_battery_universe_boundary
    pins main() statically; neither reaches a hand-written probe, and a probe is what went
    wrong. In #222 the board probe called this function while the draft called the capture
    builder: two populations whose id spaces collide on 373 ids COINCIDENTALLY, so nothing
    crashed and nothing looked empty. It surfaced only when 311 of a draft's 312 picks turned
    out not to be on the board being analysed -- four written findings later. The guard belongs
    at the call, because that is the last place the mistake is visible before it becomes a
    number.
    """
    if not recorded_universe and capture_path.exists():
        raise RuntimeError(
            "build_players_db is the VENDOR RECONSTRUCTION (764 rows, no injury_status, no "
            f"years_exp, id space that only coincidentally overlaps the real one) and "
            f"{capture_path} exists -- new work uses build_players_db_from_capture() together "
            "with season_projections_from_capture() (#201/#204/#222). Pass "
            "recorded_universe=True ONLY to re-run a measurement whose published results are "
            "already stated against the reconstruction.")
    proj = merger.projections
    out: dict[str, dict] = {}
    pid = 0
    for position in positions:
        rows = proj[proj["position"] == position].sort_values("trade_value", ascending=False)
        for _, row in rows.iterrows():
            pid += 1
            parts = str(row["norm_name"]).split()
            out[str(pid)] = {
                "first_name": parts[0].upper(), "last_name": " ".join(parts[1:]).title(),
                "position": position, "fantasy_positions": [position], "team": row.get("team"),
            }
    return out


def weekly_projections_from_capture(path: Path = CAPTURE_PATH) -> dict[str, dict]:
    """The per-week projection lines behind the capture's season sums (`#30`), or {} if the
    capture predates them.

    WHY {} AND NOT A RAISE, unlike its season-sum sibling. A capture without weekly lines is
    OLD, not broken: `sleeper_import_report --fixture` only began storing them once the board
    had a use for them. Passing {} down means no streaming floor is derived and every
    replacement level is exactly what it was, which is the honest behaviour for a fixture that
    cannot answer the question -- and it is a different failure from `season_projections`
    missing, where the board would silently price nothing under the league's own scoring.

    THE CONSEQUENCE WHEN NEITHER SOURCE HAS THEM, stated so nobody reads more into a battery run
    than it carries: a battery then certifies the board WITHOUT #30's streaming floor, which is
    #204's defect one layer up, and the evidence for the floor is the backtest
    (`evidence/kdst_streaming/`) rather than the battery.

    THE FALLBACK, AND WHY IT IS NOT A RE-CAPTURE. This docstring used to end "Re-capture closes
    it", and that was the only remedy it named -- which was wrong, and the cost of being wrong was
    a 36-arm battery launched against an engine missing its own K/DST repair. `#30`'s floor needs
    per-week projection lines for the capture's season, and `capture_weekly_lines` already stores
    exactly those on disk: the committed capture declares `season` 2026 and the local store holds
    18 weeks for 2026. So the lines were present the whole time, one directory away, and the gap
    was WIRING rather than data. Re-capture would also have needed the Sleeper API, which this
    environment's network policy denies.

    VINTAGE-MATCHED, WHICH IS THE WHOLE SAFETY ARGUMENT. The season is read from the capture's own
    `season` field and never chosen (`#126`): pairing a 2026 player universe with another season's
    weekly lines would derive a wire baseline from a league that did not exist, which is the
    anachronism class `period_correct_pool` was written to remove. A mismatch is not silently
    tolerated -- there is nothing to fall back TO, so {} travels and the caller reports
    `streaming_floor_exercised: False` as before.
    """
    if not path.exists():
        raise FileNotFoundError(
            f"{path} is missing -- same contract as season_projections_from_capture")
    import json
    captured = json.loads(path.read_text())
    stored = captured.get("weekly_projections") or {}
    if stored:
        return stored
    season = captured.get("season")
    if season is None:
        return {}
    import capture_weekly_lines as cwl
    return cwl.load_season(str(season), "projections") or {}


def scoring_settings_from_capture(path: Path = CAPTURE_PATH) -> dict:
    """The REAL league's scoring_settings, from the captured league shape.

    #213. Every arm that prices from stat lines must score them against a real rulebook. The
    synthetic league builder emits a ONE-KEY dict, and an arm built on that measures a league in
    which quarterbacks score nothing and receivers are paid one point per catch. Measured on the
    committed capture: 835 players price under these settings, 431 under `{"rec": 1.0}` (all of
    them RB/WR/TE, in reception counts), and 0 under `{"rec": 0.0}`.

    Raises rather than defaulting. A silent `{}` here would restore exactly the defect this
    exists to close, and it would do it invisibly."""
    shape = (json.loads(path.read_text(encoding="utf-8")).get("league_shape") or {})
    scoring = shape.get("scoring_settings") or {}
    if not scoring:
        raise ValueError(f"{path} carries no league_shape.scoring_settings -- an arm built on "
                         "a synthetic one-key rulebook is not evidence (#213)")
    return dict(scoring)


def pricing_census(season_projections: dict, players_db: dict, scoring: dict) -> dict[str, dict]:
    """Per position: how many stat lines EXIST, and how many price > 0 under `scoring`.

    This is the check that would have caught #213 on its first run. `season_projections_supplied`
    and even `priceable_projection_count` answer "could anything price this entry"; only this
    answers "does THIS ARM's rulebook price it". A position holding stat lines that all score
    zero is a rulebook missing that position's keys, not a thin player pool."""
    census: dict[str, dict] = {}
    for pid, stats in (season_projections or {}).items():
        pos = (players_db.get(pid) or {}).get("position") or "UNKNOWN"
        row = census.setdefault(pos, {"stat_lines": 0, "priced": 0})
        if not any(not k.startswith(("adp_", "pos_adp_"))
                   for k, x in (stats or {}).items() if isinstance(x, (int, float)) and x):
            continue
        row["stat_lines"] += 1
        value = dr.score_projection(stats, scoring)
        if value and value > 0:
            row["priced"] += 1
    return census


def positions_the_rulebook_cannot_price(census: dict[str, dict]) -> list[str]:
    """Positions that HAVE stat lines and price NONE of them. Derived, never hand-listed."""
    return sorted(p for p, r in census.items() if r["stat_lines"] and not r["priced"])


def _battery_report(universe: dict, results: list, started: float, *, complete: bool,
                    matrix: list[dict]) -> dict:
    """One report shape for the mid-run and end-of-run writes.

    #213b: WRITTEN AFTER EVERY ARM. This run is ~4 hours and wrote only on its last line, so a
    container restart 11 arms in destroyed all 11 -- which is exactly the durability hole
    evidence/batteries/ exists to close, reproduced one layer in. The roster proof already had
    this fix and survived the same restart with 5 of 6 formats intact; the battery did not and
    lost everything. `complete` says which kind of file a reader is holding."""
    dupes = draft_battery.duplicate_arms(results)
    return {
        "universe": universe,
        "complete": complete,
        # #215: `commit` is the commit THIS process ran at. A resumed report is a JOIN ACROSS
        # PROCESSES, so commits_present names every commit that contributed an arm and
        # carried_forward names the arms this process did not run. A reader who sees more than
        # one commit knows to check they agree before quoting the battery as a single result.
        "commit": resume_join.head_commit(),
        "commits_present": resume_join.commits_present(results),
        "carried_forward": [r["label"] for r in results if r.get(resume_join.CARRIED)],
        "formats": len(results),
        "independent_formats": len(results) - len(dupes),
        # #241: WHICH AXES THESE ARMS ACTUALLY EXERCISE. duplicate_arms catches arms that are
        # byte-identical; it cannot catch an axis whose arms differ in scoring VALUE while never
        # varying the export selection that value is supposed to drive. Scoped to the labels in
        # `results`, so a partial or resumed report describes itself rather than a fuller run.
        "format_axes": draft_battery.format_axes_exercised(
            matrix, {r["label"] for r in results}, results=results),
        "duplicate_arms": dupes,
        # A2: WHICH VALUATION PRODUCED THESE PICKS. `picks_by_mode` was recorded on every arm by
        # `simulate_full_draft` and read by no report builder, so a run where half the `auto` arms
        # never entered the upside branch published nothing saying so.
        "valuation_mix": draft_battery.valuation_mix(results),
        "picks": sum(r["picks"] for r in results),
        "total_findings": sum(len(r["findings"]) for r in results),
        "seconds": round(time.time() - started, 1),
        "results": results,
    }


def priceable_projection_count(season_projections: dict) -> int:
    """How many supplied projections carry anything score_projection could actually price.

    ADP is not a stat. An entry holding only `adp_dd_ppr`/`pos_adp_dd_ppr` says where the market
    drafted a player, not what he is projected to DO, and nothing downstream can turn it into
    points. Derived from the keys themselves rather than a hand-listed roster of stat names
    (#126), so a new Sleeper stat counts the day it appears instead of the day someone
    remembers to add it here."""
    return sum(1 for v in (season_projections or {}).values()
               if any(not k.startswith(("adp_", "pos_adp_"))
                      for k, x in (v or {}).items()
                      if isinstance(x, (int, float)) and x))


def build_players_db_from_capture(positions=BATTERY_POSITIONS,
                                  path: Path = CAPTURE_PATH) -> tuple[dict[str, dict], dict]:
    """The REAL Sleeper player universe, as the app itself receives it (#201).

    Returns (players_db, provenance). The battery certifies the engine, so it has to draft from
    the universe the engine actually gets: injury_status, fantasy_positions, years_exp, status
    and team, per player, exactly the fields build_available_pool reads. The reconstruction
    above supplies none of them, so every property the battery has ever asserted about health,
    multi-position eligibility or rookie admission was asserted about a pool that could not
    express them.

    NO SILENT FALLBACK. A missing capture raises. Falling back to the vendor reconstruction is
    precisely how this defect stayed invisible for so long: the battery went on producing
    plausible reports about a universe nobody had chosen.

    The provenance dict travels into the report so a reader can tell WHICH capture a run
    drafted from -- a battery is a dated measurement, and #201 exists because one silently
    was not the measurement it claimed.
    """
    if not path.exists():
        raise FileNotFoundError(
            f"{path} is missing -- the battery certifies against the REAL player universe and "
            "must not quietly fall back to the vendor reconstruction (#201)")
    with open(path, encoding="utf-8") as handle:
        capture = json.load(handle)
    players = capture.get("players") or {}
    wanted = set(positions)
    out = {pid: info for pid, info in players.items()
           if player_universe.player_eligible_positions(info) & wanted}
    provenance = {
        "source": str(path),
        "captured_at": capture.get("captured_at"),
        "season": capture.get("season"),
        "players_in_capture": len(players),
        "players_in_pool": len(out),
        # Stated, not assumed: the whole reason this function exists.
        "injury_statuses_present": sorted(
            {info.get("injury_status") for info in out.values() if info.get("injury_status")}),
    }
    return out, provenance


def capture_field_set(path: Path = CAPTURE_PATH) -> tuple[str, ...]:
    """The fields the capture keeps, DERIVED from the capture itself (`#126`).

    `build_players_db_from_live` trims a live payload to exactly this set. Hand-writing the
    list in both places is two homes for one fact, and it drifts the first time Sleeper adds a
    column -- the live record would keep a field the capture never had, and the two universes
    would stop being comparable without anything failing.
    """
    with open(path, encoding="utf-8") as handle:
        players = (json.load(handle).get("players") or {})
    seen: set[str] = set()
    for info in list(players.values())[:500]:
        if isinstance(info, dict):
            seen.update(info)
    return tuple(sorted(seen))


def build_players_db_from_live(payload: dict, positions=BATTERY_POSITIONS,
                               capture_path: Path = CAPTURE_PATH) -> tuple[dict[str, dict], dict]:
    """The SAME contract as `build_players_db_from_capture`, from a live `/players/nfl` payload.

    `#408`/`#464`. The capture is a dated file and the gap is not small: measured 2026-12-28,
    live carries **12,229 players, 9,887 after this same position filter, against the capture's
    6,594** -- so the engine had been reasoning about a little over half the league. Nick Bosa,
    Myles Garrett and Kwity Paye were simply absent, and defenders took it worst.

    TAXONOMY IS NOT A PROBLEM HERE, AND IT LOOKS LIKE ONE. The capture stores `position` already
    bucketed ("DL"); live sends Sleeper's granular value ("DE", "DT", "CB"). Nothing needs
    translating: `player_position` and `player_eligible_positions` both read `fantasy_positions`
    first and fall back to the raw field only when it is missing, which is exactly what their
    docstrings were written for. Live is the MORE faithful payload of the two.

    Trimmed to `capture_field_set()` rather than kept whole -- the engine reads ten fields and
    a full Sleeper record is many times that, across ~10k players.
    """
    wanted = set(positions)
    fields = capture_field_set(capture_path)
    out = {}
    for pid, info in (payload or {}).items():
        if not isinstance(info, dict):
            continue
        if player_universe.player_eligible_positions(info) & wanted:
            out[pid] = {f: info.get(f) for f in fields}
    provenance = {
        "source": "api.sleeper.app/v1/players/nfl",
        "captured_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "season": None,
        "players_in_capture": len(payload or {}),
        "players_in_pool": len(out),
        "injury_statuses_present": sorted(
            {info.get("injury_status") for info in out.values() if info.get("injury_status")}),
    }
    return out, provenance


def season_projections_from_capture(path: Path = CAPTURE_PATH) -> dict[str, dict]:
    """The per-category SEASON SUMS the app itself prices from (#204).

    Production (app.py's Draft Room) passes these into build_snapshot alongside
    SLEEPER_BASIS_SEASON_SUM on every rerun, and #180/#192 is what happens when they are
    missing: score_projection never runs, so the league's own scoring reaches no price. The
    battery omitted them entirely, which meant the final gate certified a vendor-only board
    while production shipped a vendor-plus-Sleeper one.

    Same file, same raise-on-missing contract as build_players_db_from_capture -- the two
    halves of one universe must never come from different captures.
    """
    if not path.exists():
        raise FileNotFoundError(
            f"{path} is missing -- the battery prices from the REAL season projections and "
            "must not quietly fall back to vendor-only points (#204)")
    with open(path, encoding="utf-8") as handle:
        capture = json.load(handle)
    return capture.get("season_projections") or {}


#: Named in front of the coverage sentence so it cannot be read as a claim about the board at
#: the pick. See strength_coverage's docstring and #170.
PREDRAFT_RULER = "against the pre-draft ruler"


def decision_coverage(at_decision: dict | None) -> str:
    """The companion clause: what the board looked like AT THE PICK, not before the draft.

    Absence keeps its own sentence here too -- a record from before draft_battery carried this
    block is unmeasured, never zero."""
    if not at_decision:
        return "absence at the pick not measured"
    examined = at_decision.get("picks_examined")
    if not examined:
        return "no picks carried a candidate set, so nothing at the pick was measurable"
    contended = at_decision.get("picks_with_an_unpriced_candidate", 0)
    took = at_decision.get("picks_that_took_an_unpriced_candidate", 0)
    if not contended:
        return f"no unpriced candidate reached any of the {examined} decisions"
    return (f"an unpriced candidate reached {contended} of {examined} decisions "
            f"and won {took}")


def _forced_clause(strength: dict) -> str:
    """#211's companion, in the console line. A lineup total that includes below-replacement
    players the optimizer was FORCED to start is not the same number as one that does not, and
    without this clause the two are indistinguishable -- which is how a -205.4 got printed as
    though it described a roster's quality. Absence and zero stay separate: a missing count says
    so, a measured zero says the lineup was clean."""
    n = strength.get("forced_negative_starters")
    if n is None:
        return " [forced-negative starters not measured]"
    return "" if n == 0 else f" [{n} started below replacement, forced -- see #211]"


def strength_coverage(strength: dict | None) -> str:
    """The words beside the starter-value range on the per-format line below, so the number
    states its own coverage on the one screen roster strength reaches a person. The phrasing
    is roster_diagnostics.coverage_statement -- the one place it is written -- because the
    battery's starter_value makes the same exclusion that module's starting_lineup_value does
    (an unpriced player contributes nothing, so one anywhere makes the value a floor).

    #170. The sentence NAMES ITS REFERENCE, because without that it claimed more than it knew.
    `reference_values` builds the ruler from the PRE-DRAFT board, which prices every row, and
    every drafted player is necessarily on that board -- so the count behind this sentence is 0
    by construction and was read (by me, in the register) as "the engine priced everyone in this
    draft" when it means "everyone had a pre-draft price". The phrasing is still
    roster_diagnostics.coverage_statement, the one place it is written; the reference is stated
    in front of it. What the engine did at the pick is a DIFFERENT number --
    draft_battery.unpriced_at_decision -- printed separately rather than merged into this one.

    Absence is not a value, and there are three absences here, each its own sentence and none
    of them a zero:
      strength is None       -> audit_trajectory was given no pre-draft values; nothing was
                                measured, so there is no coverage to state.
      per_roster absent      -> a strength record with no rosters in it; unmeasured, not zero.
      per_roster empty       -> measured, and there was nobody to price.
      a roster with no count -> a record from before draft_battery carried unpriced_players;
                                the count is unknown, not zero.
    Otherwise the per-roster counts are summed and stated.
    """
    if strength is None:
        return "strength not measured (no pre-draft values), so coverage is unknown"
    per_roster = strength.get("per_roster")
    if per_roster is None:
        return roster_diagnostics.coverage_statement(None)
    if not per_roster:
        return "no rosters to price"
    counts = [row.get("unpriced_players") for row in per_roster.values()]
    if any(count is None for count in counts):
        return roster_diagnostics.coverage_statement(None)
    return f"{PREDRAFT_RULER}: {roster_diagnostics.coverage_statement(sum(counts))}"


def _arm_line(audited: dict) -> str:
    """The console line for one arm.

    One home (#126) so a CARRIED arm prints identically to a freshly drafted one -- with a
    marker, never a different shape. Two console vocabularies for one quantity is how a reader
    ends up believing a resumed run measured something a fresh run did not."""
    findings = len(audited["findings"])
    strength = audited.get("strength") or {}
    # The coverage clause reads the RAW strength, not the `or {}` above, so None stays an
    # absence with its own sentence instead of collapsing into an empty record.
    return (f"{audited['label']:22s} picks={audited['picks']:4d} "
            f"findings={findings:3d} "
            f"worth {strength.get('total_value_min')}-{strength.get('total_value_max')}"
            f" (spread {strength.get('total_value_spread')}; "
            f"lineup {strength.get('starter_value_min')}-{strength.get('starter_value_max')}"
            f"{_forced_clause(strength)}; "
            f"{strength_coverage(audited.get('strength'))}; "
            f"{decision_coverage(audited.get('unpriced_at_decision'))})"
            f" {audited['seconds']:7.1f}s"
            + ("   <-- DEFECTS" if findings else "")
            + (f"   [carried from {audited.get(resume_join.PRODUCED_AT)}]"
               if audited.get(resume_join.CARRIED) else ""))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--out", default=str(REPORT_PATH))
    parser.add_argument("--only", default="", help="comma-separated labels, for a partial run")
    #: #215: reuse the arms already in --out instead of re-drafting them. OFF by default -- a
    #: silent resume would let a stale file masquerade as a fresh measurement. This run is ~3
    #: hours and the container is reclaimed on operator inactivity, so without a resume it
    #: cannot complete in one process no matter how many times it is launched.
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args(argv)

    merger = dm.DataMerger()
    players_db, universe = build_players_db_from_capture()
    season_projections = season_projections_from_capture()
    # #30, and the repair of a hole in #30's own wiring: this loader has existed in THIS FILE
    # since 04bccb5 and only run_vds_battery called it, so the format battery -- "the final
    # acceptance gate" -- certified every arm with the streaming floor INERT while production
    # shipped one that derives it. The K/DEF arm added to close `has_defense` was the arm that
    # needed it most. {} from a capture predating weekly lines, in which case no floor is derived
    # and the run is honestly what it was; the universe block below says which happened, because
    # the reason this went unnoticed for a 36-arm run is that no report field could contradict it.
    weekly_projections = weekly_projections_from_capture()
    # STATED, not assumed -- the report has to say which pricing path produced it, because the
    # two are not comparable and the difference is otherwise invisible (#204).
    # #212: SUPPLIED IS NOT PRICEABLE, and reporting only the first made a coverage claim the
    # data does not support. Of 5,346 supplied entries, 4,506 carry ONLY an ADP field
    # (`adp_dd_ppr`, often the 18000.0 "undrafted" sentinel) and no stat line at all, so
    # score_projection returns None for them and the board correctly says no_priceable_input.
    # Reported alone, "season_projections_supplied: 5346" reads as "5,346 players are priced"
    # and overstates real coverage by 6.4x. Both numbers now travel together.
    universe["season_projections_supplied"] = len(season_projections)
    universe["season_projections_priceable"] = priceable_projection_count(season_projections)
    universe["priced_from"] = "vendor+sleeper" if season_projections else "vendor_only"
    # STATED FOR THE SAME REASON `priced_from` IS. A reader could not tell an arm drafted with
    # #30's floor from one drafted without it, so "0 structural findings on 12T_ppr_K_DEF" read as
    # a statement about the shipped board when it was a statement about a board ranking kickers
    # ~40 slots higher. The VDS report has carried both keys since it was written; this is the
    # same pair, under the same names (#126 -- one spelling for one concept).
    universe["weekly_projection_weeks"] = len(weekly_projections)
    universe["streaming_floor_exercised"] = bool(weekly_projections)
    universe["sleeper_basis"] = dr.SLEEPER_BASIS_SEASON_SUM if season_projections else None
    # #213. THE RULEBOOK IS DERIVED FROM THE CAPTURE AND THE ARMS ARE REFUSED IF IT CANNOT
    # PRICE THEM. Both halves matter: the first stops the synthetic one-key dict reaching a
    # scoring-aware run, the second means a future rulebook gap FAILS THE RUN instead of
    # producing 14,000 seconds of confident numbers about a league nobody plays.
    scoring = scoring_settings_from_capture()
    matrix = draft_battery.league_matrix(scoring)
    census = pricing_census(season_projections, players_db, scoring)
    unpriceable = positions_the_rulebook_cannot_price(census)
    if unpriceable:
        raise SystemExit(
            "REFUSING TO RUN (#213): the rulebook prices no player at "
            + ", ".join(unpriceable)
            + " despite stat lines existing there. That is a missing scoring key, not a thin "
              "pool, and an arm built on it measures a league nobody plays.\n  census: "
            + json.dumps(census, sort_keys=True))
    universe["scoring_keys"] = len(scoring)
    universe["pricing_census"] = census
    if args.only:
        # #215: REFUSED, not silently allowed. --resume rewrites --out from the arms in the
        # current matrix, so filtering the matrix would drop every carried arm outside the
        # filter -- a resume that DESTROYS results is worse than no resume at all. --only is for
        # a deliberate partial run to its own file; --resume is for completing a full one.
        if args.resume:
            raise SystemExit(
                "REFUSING TO RUN (#215): --only with --resume would rewrite "
                f"{args.out} from the filtered matrix and drop every arm outside --only. "
                "Run --only against its own --out, or --resume without --only.")
        wanted = {name.strip() for name in args.only.split(",") if name.strip()}
        matrix = [entry for entry in matrix if entry["label"] in wanted]

    # Keyed by label and consumed IN MATRIX ORDER below, so a resumed report lists its arms in
    # the same order as a fresh one. Appending the carried arms first would silently reorder the
    # document between two runs that measured the same thing.
    carried = {r["label"]: r for r in (
        resume_join.carry_forward(args.out, [e["label"] for e in matrix], units_key="results")
        if args.resume else [])}
    commit = resume_join.head_commit()

    started = time.time()
    results = []
    for entry in matrix:
        if entry["label"] in carried:
            audited = carried[entry["label"]]   # already stamped carried_forward by the join
            results.append(audited)
            print(_arm_line(audited), flush=True)
            continue
        t0 = time.time()
        audited = draft_battery.run_battery(
            merger, players_db, [entry],
            sleeper_projections=season_projections or None,
            sleeper_basis=dr.SLEEPER_BASIS_SEASON_SUM,
            weekly_projections=weekly_projections or None)[0]
        audited["seconds"] = round(time.time() - t0, 1)
        # #215: the commit this arm's numbers were PRODUCED at, carried with the arm itself.
        audited[resume_join.PRODUCED_AT] = commit
        audited[resume_join.CARRIED] = False
        results.append(audited)
        print(_arm_line(audited), flush=True)
        # #213b: every arm, not just the last one. A four-hour run must survive a restart.
        store_io.write(Path(args.out), _battery_report(universe, results, started,
                                                       complete=False, matrix=matrix))

    total_findings = sum(len(r["findings"]) for r in results)
    # The instrument states its own coverage. `formats` is how many arms RAN;
    # `independent_formats` is how many produced evidence nothing else already produced. They
    # differ whenever two arms resolve to the same rankings export -- see duplicate_arms.
    # WHICH UNIVERSE THIS RUN DRAFTED FROM. A battery is a dated measurement against a dated
    # pool, and #201 is what happens when that goes unrecorded: every arm was certified against
    # a reconstruction with no health signal and nothing said so.
    report = _battery_report(universe, results, started, complete=True, matrix=matrix)
    dupes = report["duplicate_arms"]
    store_io.write(Path(args.out), report)
    print(f"\n{report['formats']} formats ({report['independent_formats']} independent), "
          f"{report['picks']} picks, {total_findings} structural findings, "
          f"{report['seconds']}s -> {args.out}")
    for dupe in dupes:
        print(f"  DUPLICATE ARM: {dupe['label']} reproduces {dupe['duplicates']} exactly "
              f"-- same rankings export, so it is not independent evidence")
    # #241: an axis the matrix advertises but never varies is a coverage hole, and it is
    # invisible to duplicate_arms. Say it here, next to the duplicates, for the same reason.
    for axis in report["format_axes"]["constant_axes"]:
        only = ", ".join(report["format_axes"]["axes"][axis])
        print(f"  CONSTANT AXIS: every arm resolves {axis}={only} -- this run varies that axis "
              f"in NAME only, so it is not evidence about the {axis} branch")
    # A3: the configured half, disclosed rather than gated -- see the decision recorded above
    # `draft_battery.roster_shape_axes`. Printed separately from the axes above because they are
    # different populations and one name over two denominators is `#174`.
    for key in (report["format_axes"].get("constant_configured") or []):
        only = ", ".join(report["format_axes"]["configured_axes"][key])
        print(f"  CONSTANT CONFIGURATION: every arm ran {key}={only} -- disclosed, not a coverage "
              f"hole, but this run is not evidence about any other setting of it")
    # A2: an upside branch the arm's own round count puts out of reach is not a measured null.
    mix = report.get("valuation_mix") or {}
    if mix.get("source") == "arms":
        share = mix.get("upside_share")
        print(f"  VALUATION MIX: balanced {mix['picks']['balanced']} / upside "
              f"{mix['picks']['upside']} picks"
              + (f" ({share:.1%} upside)" if share is not None else " (share unknown)")
              + f", {mix['arms_with_any_upside_pick']} of {mix['arms']} arms made any upside pick")
        for label in mix.get("auto_arms_whose_upside_rule_is_UNREACHABLE") or []:
            print(f"  UPSIDE UNREACHABLE: {label} runs mode=auto, but its upside rule triggers "
                  f"after the last round it drafts -- the branch cannot fire, so this arm is not "
                  f"evidence about the upside valuation")
        if mix.get("arms_with_an_unknown_split"):
            print(f"  SPLIT UNKNOWN on {len(mix['arms_with_an_unknown_split'])} arm(s) "
                  f"(crossing rule: nothing records the effective mode per pick) -- excluded from "
                  f"the sums above rather than counted as zero upside")
    return 1 if total_findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
