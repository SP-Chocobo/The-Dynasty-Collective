"""
Live draft pick recommendations -- a zero-LLM, deterministic valuation engine for an
in-progress Sleeper draft, modeled on (not a clone of) Draft Sharks' War Room "3D Value"
concept: a dynamic form of Value-Based Drafting that recalculates as the draft happens,
not a static pre-draft ranking.

This module and pick_synthesis.py together are the Contextual Decision Matrix Engine
(CDME) -- see README.md's "The Draft Engine" section for the canonical definition and
full architectural picture (CDME -> PickSnapshot -> presentation / debate escalation).
This module owns CDME's base valuation layer (universal_value, Team Acquisition Value);
pick_synthesis.py owns the contextual layer built on top of it.

Deliberately has no LLM in its critical path -- a live draft has a pick clock (often
30s-2min), and a multi-role debate with live web search is nowhere near fast enough to be
the primary recommendation there. Everything here is pandas/dict math over data this app
already has (Draft Sharks' own season/3yr projections, Sleeper's native weekly projections,
live picks, and roster settings). The existing Quant/Beat/Contrarian/Moderator panel remains
available for a genuine toss-up between finalists -- see app.py's Draft Room view -- but it
is never the default path for "who do I take right now."

This module went through a real adversarial audit after its first working version (see git
history) that found several genuine bugs in the math itself, not just missing polish -- the
architecture below reflects that second pass, not the first draft. Read the fixes here as
load-bearing, not decoration.

ARCHITECTURE -- additive and layered, not multiplicative (unchanged from the first pass):
several candidate factors partially describe the same underlying "how much does this player
help a lineup" question, so multiplying them stacks correlated effects, and a team's own
need for a position could inflate a mediocre player's score high enough to outrank an
objectively better one -- conflating "how good is this player" (comparable across every team
watching the draft) with "how good is this player FOR THIS ROSTER" (inherently team-
specific). Kept as two explicit numbers:

    universal_value = BPA + time_horizon_adj + risk_adj
    team_acquisition_value = universal_value + need_bonus + eligibility_bonus + depth_exposure
                             + displacement_adj

BPA is Value Over Replacement in raw projected POINTS (never Draft Sharks' trade_value/
composite scale directly). THIS SENTENCE USED TO END "see build_available_pool's docstring
on why IDP's real points have to come from Sleeper's native projection instead", and `#474`
made that false: the vendor's CSV export carries a season projection for every IDP row, so
IDP's real points come from the same place offense's do. It is NOT percentile-ranked, and --
correcting this paragraph's older text -- it is no longer rescaled either: the linear
"scaled against the single largest VOR gap in the pool" step this section used to describe
was removed by the bpa-unit repair (#74-76), and _scale_vor_to_bpa is the identity. The
number on the board is projected points minus the replacement level, signed and unbounded.
Percentile-ranking VOR was the first pass's mistake: it threw away the actual size of the gap
between players, which is the entire reason VOR is the right anchor over a bounded score in
the first place. Confirmed live: a real 60-point VOR gap between the #1 and #8 remaining
players compressed to a 2.8-point percentile gap, while the additive adjustment terms below
it could swing several times that -- the adjustments were deciding the board, not the anchor.

displacement_adj (#216) is the FOURTH team-specific term and the only one that can be
negative. The league anchor prices a player against the free alternative at his position; for
a slot THIS roster has already filled with someone better than that alternative, he has to
displace MY starter to contribute, and the term is exactly the difference: replacement level
minus what he must displace in my own optimal lineup (lineup_optimizer.displacement_level).
Zero wherever a slot he can reach is open. Measured need for it: with the legality backstop
off, the board drafted eleven tight ends and no receiver or quarterback in a one-TE league
(the tight end's league VOR credited him for a slot he could not reach), and no bounded nudge
could span the 43-60 point bias. See displacement_adjustments for the construction and the
derivation of why it needs no constant and no cap.

Replacement level itself is computed against REMAINING roster demand, not static league-wide
demand -- also a first-pass bug, also caught live: with a fixed target of "the Nth-best
remaining player" (N = num_teams x starters-at-position, held constant), draining a position
past its real demand made replacement level collapse toward the bottom of a thinning pool,
which made every remaining player at that position look artificially scarce right when
nobody actually needed one anymore (in a 12-team 1QB league, the engine ranked the 19th QB
drafted as the #9 pick on the whole board). Fixed by subtracting how many roster slots at
that position are ALREADY filled league-wide from the target before ranking the remaining
pool against it -- once demand is met, the target rank collapses to 1 (replacement = the best
player still on the board), correctly driving VOR there to ~0 for everyone left.

A position Draft Sharks has zero real projection data for at all falls back to a VOR
computed from trade_value instead of points, using the exact same remaining-demand
replacement-rank logic -- and lands on the SAME unrescaled number line as every points-
anchored player, not given its own separate range. That separate range was the other
half of the first pass's IDP bug: ranking the fallback WITHIN each position individually gave
every position's own top player bpa=100 regardless of real demand, so three unrelated
positions' best remaining player all tied at the maximum score and landed in the top 25 of
the whole board on a pure normalization artifact, not real value. Sharing one number line
means a position with almost no real roster demand (an IDP_FLEX splitting 0.33 slots across
three positions) can't compete with a well-projected offensive skill player just because
it's "the best of a locally re-normalized handful" -- it has to clear the same bar.

Stated precisely, because the older wording here claimed more than the code delivers (#152):
one number line is NOT one unit. A points VOR is in projected points; a trade_value VOR is in
a 0-100 trade scale that prices IDP lower again (real per-position maxima 30/35/15 against
100 for WR). In a light-IDP league the ceiling that produces is a demand judgment and the
right one. In a heavy-IDP league -- 72 IDP starters against 76 priceable IDP players -- it is
mostly a unit artifact, and IDP is underpriced for a reason that has nothing to do with the
league. The remedy is a real IDP points source (#51 ruled this a SUPPLY defect, #49 is the
input), not different arithmetic here; TradeValueAnchorBranchTests pins what the branch does
guarantee.

**`#474` SUPPLIED THAT SOURCE, SO THIS WHOLE PARAGRAPH IS NOW HISTORY FOR IDP** -- kept
because it is the reason the branch exists and the reason it must not be re-ranked
within-position if it is ever reached again. The parenthetical above used to read "currently
every IDP position when Sleeper's projections aren't wired into a given call"; the vendor's
CSV export carries `1yr. Proj` on 438 of 438 IDP rows, so the old absence was the PDF parse's
and not the vendor's. Measured on a HEAVY_IDP board, same code, only the two IDP pool files
toggled: `position_relative_trade_value_vor` **62 -> 0** rows and `points_vor_draftsharks`
**0 -> 114**. NO CODE CHANGED to achieve that -- the branch is data-driven and stopped firing
on its own, which is why "remove the fallback" (which an expired test in test_draft_room.py
recommended) was the wrong instruction. Whether it is now DEAD is a separate question: it
fires on none of HEAVY_IDP, LIGHT_IDP or 12T_ppr_K_DEF, but three arms do not prove
unreachability and the W2-05 note below records it as already down to two rows beforehand.

bpa_source on every row says which anchor was actually used -- never silently presented as
equivalent precision. **ASK `CONFIDENCE_BY_SOURCE` FOR THE LIST, DO NOT READ IT HERE.** This
sentence said "which of the THREE anchors" and named three; there are six, and the two it
omitted (`points_vor_sleeper_season_scored`, `points_vor_sleeper_seeded`) include the
HIGHEST-confidence one in the engine. A count in prose is the thing that rots (`#126`).

There is no market_adj term. An earlier version folded the composite score back in as a
small corroborating nudge (does the wider market agree with the pure-stats anchor?), but it
turned out to be a systematic bug, not a nudge: comparing a WITHIN-position market percentile
against a CROSS-position VOR percentile meant the adjustment was really just re-measuring how
strong a position is overall, not whether the market disagreed with anything -- confirmed
live, QB (structurally low VOR in a 1QB league) got a mean adjustment 6-8x every other
position's, in the wrong direction (partially UNDOING the real scarcity signal BPA had just
computed correctly). It was also, by a wide margin, the most expensive part of this module
(composite_player_score's cross-source lookup, called once per player in the pool -- ~93% of
this module's total runtime against a full player database, measured directly). Removed
outright rather than patched: a corroboration signal correctly built later would need to
compare like units to like units, which the composite score doesn't currently give this
module without recomputing scarcity itself.

need_bonus was the first team-specific term (there are four now -- see the identity above;
the "ONLY" this sentence used to claim expired with eligibility_bonus and was never
corrected), added on top rather than multiplied in, and split by urgency rather than a flat
per-slot rate -- also a real fix, not a refinement: a flat rate
scaled with how many total roster slots a position has, which meant a team with ZERO QBs
scored a smaller bonus than a team wanting a fourth bench WR, since WR simply has more named/
flex slots than QB does. An unfilled DEDICATED starting slot (a named position, not a flex
share) is weighted well above remaining flex-only capacity -- 4.0 against at most 1.0, so a
single unfilled dedicated slot outweighs the whole of a position's flex demand -- see
dedicated_slot_counts and the need_bonus math in compute_draft_board. Still capped low enough that it nudges a close call without
flipping a large universal-value gap (see NEED_BONUS_MAX and test_draft_room.py's invariant
tests) -- that invariant was true and enforced in the first pass too; only the per-position
distribution of the bonus itself needed fixing.

eligibility_bonus is the other team-specific term, added alongside need_bonus rather than
replacing it -- they answer different questions. need_bonus asks "does this roster lack this
POSITION"; eligibility_bonus asks "does this specific player's multi-position eligibility
(WR/DB, TE/FLEX, whatever this league's own roster_positions and Sleeper's fantasy_positions
actually allow) unlock a genuinely better starting lineup than a single-position player of
identical value could." Computed via lineup_optimizer.py's exact assignment-problem solver
(scipy's linear_sum_assignment, not a greedy heuristic -- see that module's own docstring for
why greedy is a real trap here) against THIS roster's actual drafted players, comparing the
best lineup with the candidate's full eligible-position set against the best lineup with only
his single primary position. A single-position player's bonus is exactly 0 by construction
(both calls solve an identical problem), so this never touches a player the rest of this
module already scores correctly.

CORRECTION (a real third-pass bug, caught by an adversarial audit distinct from the first two
above -- see git history and TRADE_VALUE_SCALE_MAX/ELIGIBILITY_BONUS_MAX's own comment for the
full evidence trail): this section used to say eligibility_bonus was deliberately left
uncapped because it's a self-limiting real economic quantity. That reasoning had a real hole
in it -- "self-limiting" only means bounded by the candidate's own trade_value, a DIFFERENT
0-100 scale than the bpa-anchored universal_value/need_bonus sum it gets added into, and the
two scales are not interchangeable on real data (mean divergence 11.7, max 63.0). Left
unconverted, this was the one contextual term with no bpa-scale bound at all, and it could
override a real universal_value gap outright -- confirmed on the committed baseline, an 82.00
bonus (6.8x NEED_BONUS_MAX) flipping a 30+ point gap, reproduced in both a standard 1QB league
and an IDP league. It IS now rescaled into universal_value's own bpa scale and capped at
ELIGIBILITY_BONUS_MAX, same reasoning and same bound as need_bonus: both terms answer "how
good is this player FOR THIS ROSTER," and that class of question is deliberately capped so it
can inform a close call without ever overriding a real talent gap (see
EligibilityBonusWiringTests in test_draft_room.py, specifically
test_eligibility_bonus_cannot_flip_a_large_universal_value_gap, the missing mirror this bug
exposed of test_need_bonus_cannot_flip_a_large_universal_value_gap). The entire prior test
corpus was structurally blind to this: every fixture anywhere in this project built
single-position fantasy_positions, for which eligibility_bonus is exactly 0.0 by construction
-- a lesson worth remembering the next time a path looks covered because a large test suite
passes.

confidence is a SEPARATE number from value entirely, and now built from bpa_source directly
(cheap -- no extra per-player lookup) rather than composite-score cross-source agreement,
since removing market_adj also removed the only reason this module called
composite_player_score at all: points_vor_draftsharks is Draft Sharks' own trusted season
number; points_vor_sleeper_extrapolated is a real stat-based projection but only a single
week extrapolated to a season, genuinely less certain; position_relative_trade_value_vor
means neither source had anything, the lowest-confidence case. High or low, confidence never
feeds RiskAdj or universal_value -- "we don't know" is not the same claim as "this player has
upside," and upside_score's own docstring covers the exact mistake that conflation caused the
first time around.

UPSIDE MODE (round >= UPSIDE_MODE_DEFAULT_ROUND, or toggled on explicitly): late-round picks
rarely move a roster's outcome -- the real value is finding a league-winner, not optimizing
safe positional value. Scores on growth trajectory (Draft Sharks' own proj_3yr outlook
exceeding this season's projection, a real number Draft Sharks already computes) with
confidence surfaced separately, never folded into the score itself.

None of the weighting constants below are empirically backtested against real draft
outcomes -- they're principled, documented, bounded starting points (the same honesty this
app applies everywhere else to anything that isn't a real number pulled from a real source),
named and isolated here specifically so they're easy to find and retune later. The hard
invariants they're bounded to preserve are enforced as tests in test_draft_room.py, not just
asserted in a docstring.
"""

from __future__ import annotations

import collections
from typing import Optional

import pandas as pd

import content_hash
import league_config as lc
import lineup_optimizer as lo
from data_merger import (NO_NFL_TEAM, TRANSCRIBED_SOURCE_FILES, DataMerger, identity_namespace,
                         name_key, normalize_name)
import player_universe as pu
from player_universe import (FLEX_SLOT_POSITIONS, FANTASY_POSITIONS, league_usable_positions,
                             player_eligible_positions, player_name, player_position,
                             score_projection, availability_factor as player_availability_factor)

# Sleeper's projection endpoint is per-week, not season-long (see sleeper_client.py's
# get_weekly_projections) -- for positions Draft Sharks doesn't project at all (kickers and
# defenses; IDP was on this list until `#474` landed the vendor's own IDP projection), a
# single week's total is
# extrapolated to a rough season-equivalent by this factor purely so it lands on the same
# ORDER OF MAGNITUDE as Draft Sharks' real season projections for offense, which is what
# makes a shared cross-positional VOR meaningful at all. This is a labeled approximation, not
# a real season projection (no bye week, no matchup variance, no injury-game-missed
# adjustment) -- it exists to fix "no real points data at all", not to be mistaken for Draft
# Sharks' own season methodology.
#: How a Sleeper-derived point total was ASSEMBLED. It travels with the number because the two
#: bases are different quantities on different scales, and a consumer that cannot tell them
#: apart will either scale a season total again or leave a weekly one unscaled. Named constants
#: rather than bare strings so a rename cannot silently disagree across a boundary (#186).
SLEEPER_BASIS_SEASON_SUM = "season_sum"      # every week's per-category projection, summed
SLEEPER_BASIS_WEEKLY = "weekly"              # ONE week, scaled by the factor below

#: Applies ONLY to SLEEPER_BASIS_WEEKLY. Retired from the season-sum path, where the number is
#: already a season total -- see _derive_points_and_source. It is also an unvalidated constant
#: in its own right: 17 is a games-played assumption (a player who misses six weeks is still
#: multiplied by 17), which is exactly the error the season sum does not make.
SLEEPER_WEEKLY_TO_SEASON_FACTOR = 17

# Round at which the engine switches from the balanced formula to upside-only scoring,
# absent an explicit override -- matches the "War Room" idea this was modeled on. A deep
# bench/waiver-fringe pick is about finding a league-winning outlier, not filling a need that
# barely matters by then.
#
# CORRECTED (#222). This comment used to end "not filling a need OR RESPECTING POSITIONAL
# SCARCITY that barely matters by then", and the second half was never true of the code. Upside
# mode zeroes the team-specific terms and keeps `universal_value`'s content, and league-wide
# scarcity is IN universal_value by the module docstring's own split -- see this file's opening
# section, and the founding commit's "universal_value (what any manager at the draft would
# compute -- league-wide scarcity, market read, ...)". `upside_score` is `bpa + 0.5 * growth`,
# so the positional anchor is not merely present in upside mode, it is the BASE of the score.
# Dropping roster fit is what this switch does; dropping the anchor is what it never did.
#
# WHAT IS ACTUALLY OPEN, recorded here because this comment is where a reader looks first:
# `displacement_adj` is the fourth team-specific term, so this switch zeroes it -- and that term
# is what makes the positional level CANCEL for a flex-reachable candidate
# (bpa + displacement_adj = points - phantom). Zeroing it therefore does not only remove roster
# awareness; it changes what the retained universal number means. Whether that is intended is an
# open owner decision (see CONTRACT_what_upside_mode_is_meant_to_drop.md); it is NOT a licence
# to move this number, which is a calibration decision in its own right and is pinned by
# test_auto_mode_switches_to_upside_exactly_at_the_documented_round.
UPSIDE_MODE_DEFAULT_ROUND = 15

#: WHICH QUESTION DECIDES THE MODE. "round" is the shipped behaviour and the default, so every
#: existing caller is byte-identical; "crossing" is #261's alternative, measured but NOT ruled.
#: The two differ in what they are a function of: "round" reads the calendar, "crossing" reads
#: the board. A rule keyed on the board needs no invented magnitude, because #261 measured the
#: zero as ATTAINABLE -- candidates-above-replacement reaches exactly 0 in a deep draft and
#: stays there. Carried as an option rather than a switch-over because the behavioural half
#: (what the rosters look like when you draft under it) is the open measurement.
UPSIDE_RULE_ROUND = "round"
UPSIDE_RULE_CROSSING = "crossing"
UPSIDE_RULES = (UPSIDE_RULE_ROUND, UPSIDE_RULE_CROSSING)

# In real competitive superflex play, the SUPER_FLEX slot is filled by a second (or third) QB
# the vast majority of the time -- there isn't enough non-QB flex-caliber value to make
# starting an extra RB/WR/TE correct over a bench-caliber QB once a team already has one
# starter, which is exactly why "superflex" functions as a real QB-scarcity format at all.
# Splitting it EVENLY across QB/RB/WR/TE (this module's original, generic flex-slot logic --
# still correct for every OTHER flex type, where RB/WR/TE genuinely do compete roughly evenly
# for the slot) badly understated real superflex QB demand: confirmed directly, even the
# #1-projected QB by raw season points ranked outside the top 30 overall on a real superflex
# board before this constant existed, nowhere close to the real market's well-known "4-6 QBs
# typically go in round 1 of a 12-team superflex startup" behavior.
#
# DERIVATION OF RECORD (#178). This was 0.85 and said so honestly: "not empirically backtested
# to an exact percentage -- a principled, bounded starting point". It is now DERIVED, and the
# derived answer is 1.0. Method: build the league's entire starting requirement (num_teams
# copies of every starting slot) and assign the projection pool to it with this repo's own
# exact optimizer (lo.optimize_lineup, Hungarian); whatever lands in the
# SUPER_FLEX slots IS the share. Dedicated slots compete for the same players in the same
# solve, so the flex share cannot double-count a player a named slot was always going to take.
# NOT CIRCULAR: only projections and roster_positions enter -- no engine valuation and no
# drafting behaviour that the old 0.85 already shaped, so the constant cannot be fitted to its
# own consequences.
#
#   12T_ppr_SF   SUPER_FLEX  n=12  QB = 1.000
#   10T_ppr_SF   SUPER_FLEX  n=10  QB = 1.000
#
# Identical under BOTH yardsticks (projection and proj_3yr), which is why this is stated as a
# derivation rather than a single-instrument reading. The pool says why: QB13-24 average 293.5
# projected points against 156.0 for the flex-eligible bodies they displace, a 1.9x edge that
# no non-QB closes. The 0.15 the old constant left to RB/WR/TE was demand that position group
# never actually won.
#
# WHAT 1.0 WOULD NOT MEAN. It is the share of the SLOT, not a claim that a roster wants exactly
# two quarterbacks -- a third QB for bye and injury coverage is a BENCH question, and bench
# capacity is not an engine input at all (#115).
#
# WHY THE VALUE IS STILL 0.85 (#184). The derivation above is not withdrawn; it is not
# APPLICABLE, and the reason is a defect in a different constant's interaction with this one.
# 1.0 was committed at 605e0cb under a pre-registered behavioural gate, the gate FAILED, and
# tracing the failure found that this constant is structurally half-dead in the only format
# that reads it.
#
# Measured on 12T_ppr_SF, empty board, one process, both arms, anchor cache cleared between
# them (its key does not include this constant, so an uncleared in-process A/B silently serves
# arm 2 the anchor arm 1 built -- that contamination was checked for and excluded):
#
#            replacement level          board bpa, mean over the position
#   pos    0.85 -> 1.00   moved       0.85 -> 1.00     delta    rows moved
#   QB     200.0  200.0   NO          33.205  33.205   +0.000       0 / 39
#   RB     162.0  165.0   yes         -3.819  -6.819   -3.000      72 / 72
#   TE     143.0  147.0   yes        -22.104 -26.104   -4.000      48 / 48
#   WR     201.0  202.0   yes        -39.676 -40.676   -1.000     105 /105
#
# QB DOES NOT MOVE because compute_draft_board passes startable_floors={"QB": ...} in every
# superflex league (see QB_STARTABLE_ANCHOR_RANK directly below), and that branch of
# replacement_levels sets the QB level from the CLIFF, unconditionally, without consulting
# demand. Two constants answer the same question -- "what is the QB replacement level in a
# superflex league?" -- and the floor wins every time. Raising this share therefore cannot
# make a QB more valuable; its whole realized effect is to REMOVE the 0.15 of demand RB/WR/TE
# were holding, which raises their replacement level and makes all 225 of them cheaper. The
# QB promotion that does appear on the board happens purely by demoting everyone else, and
# the only thing QBs themselves gain is a flat +0.150 need_bonus applied identically to all
# 39 of them -- a uniform shift, so it carries no information about WHICH quarterback.
#
# That one-sidedness is the measured result: across the 12 superflex roster-proof partitions
# the deficit did not close (-1.83% -> -1.97% contiguous/projection, +0.31% -> +0.01%
# contiguous/proj_3yr, and the interleaved family likewise), while QBs held moved only
# 2.319 -> 2.347. So 1.0 is reverted per its own pre-registration. 0.85 is NOT thereby
# vindicated: it feeds RB/WR/TE a share of a slot the optimizer says they never win. Both
# values are wrong in the same place. The repair is to make the floor and the demand model
# compose into one statement instead of overriding each other, and that is an engine change
# held for owner ruling (#184), not something to slip in under a freeze.
#
# The market gap below is a SEPARATE, older limitation and is unaffected by any of this:
# pure points-based VOR
# still likely underrates elite QBs somewhat relative to real superflex market pricing: the
# market's real premium partly reflects a hard structural scarcity (only ~32 real starting-
# caliber NFL QBs exist leaguewide, a ceiling RB/WR/TE don't share) that a single season's
# point projection doesn't fully capture on its own -- worth knowing as a real limitation,
# not silently pretending this fix closes the whole gap.
SUPER_FLEX_QB_SHARE = 0.85

# Cliff-anchored superflex QB replacement (see qb_startable_floor and replacement_levels):
# "startable QB" is defined as projecting at least this FRACTION of the ANCHOR_RANK-th best
# QB's projection in the committed baseline. Chosen by STABILITY BASIN, not by tuning to any
# player's landing spot: real Draft Sharks QB projections are nearly flat from ~QB6 to ~QB24
# and then collapse (QB28 projects ~198, QB29 ~127, QB31 ~56 in the current baseline), so any
# fraction from 0.45 to 0.60 of QB12 lands inside that cliff and identifies the identical
# startable-tier boundary -- measured directly against the committed data, a 48-point-wide
# band of threshold values all producing the same replacement rank. Contrast the flat
# extra-bench-demand constant tried and reverted earlier (see replacement_levels' docstring):
# its plausible parameter range swung QB1's VOR from 132 to 351 because a demand COUNT can
# land on either side of the cliff, which is exactly the fragile magic-number-hunting this
# app's constants are supposed to avoid.
QB_STARTABLE_ANCHOR_RANK = 12
QB_STARTABLE_FLOOR_FRACTION = 0.5

# WHICH AUTHORITY SET THIS ROW'S REPLACEMENT LEVEL -- the vocabulary, with ONE home (#185/#186).
#
# It lived as bare string literals in draft_room and as a hand-written ternary in the board's
# JS, which is two homes for one vocabulary and is how #186 happened: the JS read
#     replacementBasis === 'predraft_anchor' ? 'pre-draft anchor' : 'live starter demand'
# so EVERY value it did not know about -- including the one this file is adding -- rendered as
# "live starter demand". An unrecognised token has to fail toward the WEAKER claim, never the
# stronger one, and the only way to guarantee that across a language boundary is for the
# labels to be derived from this table rather than restated over there.
REPLACEMENT_BASIS_LIVE_DEMAND = "live_starter_demand"
REPLACEMENT_BASIS_PREDRAFT = "predraft_anchor"
REPLACEMENT_BASIS_STARTABLE_FLOOR = "startable_floor"
#: #35 DID NOT ADD A TOKEN HERE, and the attempt is recorded because it was wrong in an
#: instructive way. Capping a level (cap_levels_at_best_remaining) was first disclosed by
#: OVERWRITING this field with "best_remaining", and three tests caught it: `predraft_anchor`
#: became UNREACHABLE on two real fixtures. That is not a fixture artifact -- a position that gets
#: the anchor is one whose demand is exhausted, which is very nearly the same population whose
#: anchor the pool has drained past, so the overwrite retired the token in practice.
#:
#: TWO FACTS, AND BOTH ARE TRUE of a capped anchor row: which authority SELECTED the level, and
#: whether that level was then corrected downward. Collapsing them into one token loses the first,
#: which is the same defect #112 split absence_kind to fix. So this field keeps answering only
#: "which authority selected it", and the correction travels beside it in
#: `replacement_level_capped`.
#: #214/F3. The demand rank fell PAST THE END of the priced list, so the "replacement level" is
#: the worst player the vendor happens to cover rather than the player a real replacement would
#: be. horizon_replacement REFUSES this exact case on the record -- "a floor read off the bottom
#: of a short list would rebuild that same defect one layer up" -- and its sibling here clamped
#: silently and stamped the strongest basis token on the result.
#:
#: LIVE, on the trade_value branch. It was first reported as active in HEAVY_IDP (DL rank 24
#: against 13 priced) under #213's one-key rulebook, where almost no IDP could price at all;
#: on the REAL rulebook 86 DL, 85 LB and 130 DB price on the POINTS branch, and the clamp
#: binds at no position there. It was binding on the other branch the whole time. The
#: trade_value fallback prices the half of the pool with no projection, and it was calling
#: replacement_levels WITHOUT a collector (W2-05) -- so a rank that ran off the end of a
#: two-row list was clamped and the row went out stamped `live_starter_demand`, because
#: nothing recorded that it had been.
#:
#: Measured after the repair, on the real rulebook: in a 1QB league the trade_value branch
#: priced nothing at all, so no rank could run off any list; in a 12-team IDP league it priced
#: exactly two rows, both LB, against a league starter demand of 24 -- so every row that
#: branch priced rested on the bottom of a two-long list, and all of them used to claim this
#: league's starter demand had set the price. **`#474` TOOK THAT TWO TO ZERO**: the refreshed
#: vendor export projects every IDP row it publishes, so the branch prices nothing in EITHER
#: league and the clamp binds nowhere. test_the_measured_census_of_the_clamp_on_the_
#: real_rulebook pins that census; the two tests above it are the invariant and survive a
#: change in it.
REPLACEMENT_BASIS_POOL_TRUNCATED = "pool_truncated"

#: token -> the words a person reads. Absence (None) is deliberately NOT a key: a row with no
#: price has no basis to state, and giving that its own label here would invite a caller to
#: render one.
REPLACEMENT_BASIS_LABELS = {
    REPLACEMENT_BASIS_LIVE_DEMAND: "live starter demand",
    REPLACEMENT_BASIS_PREDRAFT: "pre-draft anchor",
    REPLACEMENT_BASIS_STARTABLE_FLOOR: "the startability floor",
    REPLACEMENT_BASIS_POOL_TRUNCATED: "the bottom of a short priced list",
}

# time_horizon_adj and risk_adj are both small, bounded, additive nudges on the same linear
# 0-100 BPA scale -- deliberately incapable of overriding a real VOR gap on their own (see
# module docstring's ARCHITECTURE section and test_draft_room.py's invariant tests).
TIME_HORIZON_SLOPE = 0.20         # applied, dynasty leagues only, to (3yr-proj percentile -
TIME_HORIZON_CLAMP = (-10.0, 10.0)  # season-proj percentile)

# Current-status discount, not a predictive injury-likelihood model -- see module docstring.
# Additive and one-directional: an injury can only ever subtract from universal_value, never
# add (a hard invariant -- see test_draft_room.py), so a thin-data variance side-effect can
# never turn a health flag into a value boost.
#
# Full-word keys, matching Sleeper's own real injury_status vocabulary and every other
# injury_status literal already in this codebase (app.py's INJURY_OK_STATUSES, every test
# fixture in test_lineup_readiness.py/test_screen_context.py). Previously kept single-letter
# codes ("O"/"D"/"Q") for everything but "IR" -- since player_universe.py and this module's
# own players_db construction both pass injury_status straight through from Sleeper's raw
# payload with zero transformation, those abbreviated keys never matched a real value, so
# Out/Doubtful/Questionable players silently got NO discount at all (confirmed directly: a
# real player set to injury_status="Out" lost exactly 0.0 universal_value pre-fix). "IR" was
# the one status this went unnoticed for, since it's already an abbreviation in Sleeper's own
# real vocabulary too -- see test_risk_adj_vocabulary_mismatch... in test_draft_room.py for
# the full evidence trail.
#: "Questionable" was here, at -1.5, and was REMOVED by owner ruling (#191). It is not really
#: an injury status -- anything can inspire it -- and the measurement agreed: Sleeper projects
#: Questionable players for a full season (95 of 100 at gp=17), and the penalty moved 99 of
#: 2084 board rows by at most six ranks, never touching the top 50. See
#: player_universe.IMMATERIAL_INJURY_STATUSES for the ruling and the condition for its return.
#: NOT a statement that the remaining magnitudes are right -- see #202: NA, Sus and DNR occur in
#: the real feed and have no entry here at all, while "Doubtful" never occurs once.
#:
#: MANDATE 4 / `#126`: PUP WAS IN THAT LIST AND IS NOT ANY MORE, because its number did not have to
#: be chosen. This dict and `player_universe.GAMES_MISSED_FLOOR` are two hand-listed injury
#: vocabularies with DIFFERENT membership -- {IR, Out, Doubtful} against {IR: 4, PUP: 4, Out: 1} --
#: and the gap had a measured consequence at exactly one input, a player with a season line and no
#: games-played:
#:
#:     status   gp=17                      gp=None (the factor is not computable)
#:     IR       0.765 haircut, penalty 0   factor 1.0, penalty -18.0
#:     PUP      0.765 haircut, penalty 0   factor 1.0, penalty   0.0   <- priced FULLY FIT
#:     Out      0.941 haircut, penalty 0   factor 1.0, penalty -10.0
#:
#: With `gp` present the two agree, because `availability_factor` applies the rule floor and
#: `health_penalty` stands down to avoid double-counting (`#191`). With `gp` absent the haircut
#: cannot be computed and this dict is the whole discount -- so PUP fell through both.
#:
#: DERIVED, NOT CHOSEN (`#56`). PUP is not given a new magnitude: it takes IR's, because
#: GAMES_MISSED_FLOOR gives them the SAME four-game floor on the same reading of the same NFL rule.
#: Two designations the engine already treats as identically severe cannot carry different
#: penalties for the same player, and the invariant that says so is pinned by a test rather than
#: left to this comment -- see test_one_injury_vocabulary_not_two.py.
#: D8 -- RE-DERIVED, AND RENAMED BECAUSE THE UNIT CHANGED.
#:
#: RISK_ADJ WAS HERE, holding {IR: -18.0, PUP: -18.0, Out: -10.0, Doubtful: -5.0} -- flat POINTS.
#: Those magnitudes were sized against a `bpa` that was `clip(vor / max(vor) * 100, 0, 100)`, where
#: -18 meant 18% of a bounded scale. `_scale_vor_to_bpa` is now the identity, so -18 means 18
#: PROJECTED POINTS, and the same designation charges unequally:
#:
#:     a 173-point player   -18 is 10.4% of him
#:     a 400-point player   -18 is  4.5% of him
#:
#: The health discount became REGRESSIVE IN THE PLAYER'S OWN VALUE while nothing in the code said
#: so -- a constant whose meaning changed underneath it rather than whose size was merely inherited.
#: Measured on the real capture, the flat table charged two IR players with 0.0 projected points a
#: full -18.0 each: an infinite proportional penalty on a man projected to score nothing.
#:
#: THE DERIVATION WAS ALREADY IN THE TREE. `availability_factor` converts a rule floor into a
#: discount -- `playable / projected_games` -- and `health_penalty` exists only for the rows where
#: that cannot be computed because the feed reports no games-played. It was substituting an invented
#: flat number where it could compute the same proportion. So the rate is
#: `games_missed / SEASON_GAMES`, from the one priced-games vocabulary, and NO NEW NUMBER EXISTS
#: (`#56`) beyond the single `Doubtful` assumption that table names as chosen.
#:
#: AND THE TWO PATHS AGREE EXACTLY AT A FULL SLATE (`gp == SEASON_GAMES`), which is the check that
#: says the derivation is the right one rather than merely a tidier one. STATED WITH ITS CONDITION
#: SINCE A-F1: this read "NOW AGREE EXACTLY", unqualified, while the feed reports `gp=16` for most
#: IR players and 0 of the 13 rule-floor IR rows on the real capture satisfy the equality. The
#: agreement is real and it is the right check; the claim was scoped to the minority `gp` value and
#: written as though it covered every row.
#:
#: BELOW A FULL SLATE THEY DIVERGE, AND MUST. `availability_factor` is anchored to the season and
#: divided by `gp` so the cut is SELF-LIMITING -- once Sleeper zeroes the weeks already missed, a
#: naive `(gp - missed) / gp` would charge that absence twice. The penalty path fires only when
#: `gp` is absent and cannot see any of that, so at `gp < 17` the haircut path holds strictly more
#: information and the readings are not supposed to match. Measured worst case on the capture:
#: 2.25 points (Jordyn Tyson, -31.30 against -33.55). What is pinned is the direction and the
#: bound, in `test_below_a_full_slate_THEY_DIVERGE_AND_MUST`.
#:
#: For an IR player with a full slate reported:
#:
#:     gp known    points cut to 13/17 before bpa, penalty 0.0 (#191 stand-down)
#:                 universal_value = 0.765*points - replacement + time_horizon_adj
#:     gp absent   points uncut, penalty = -(4/17)*points
#:                 universal_value = points - replacement + th - 0.235*points  ... the SAME
#:
#: Before this, those two readings of one fact differed by (0.235*points - 18) -- 22.6 points of
#: disagreement for a 173-point player. `#126` one concept, one answer.
#:
#: RENAMED rather than repurposed: a name that says RISK_ADJ while holding a FRACTION is precisely
#: the trap this item is about. Deleted, not aliased, on Tier 4's precedent.
HEALTH_DISCOUNT_RATE = {
    designation: -(games / pu.SEASON_GAMES)
    for designation, games in pu.GAMES_MISSED_PRICED.items()
}

#: WHY A HEALTH PENALTY IS ZERO -- the companion `health_penalty` never had (`#166`, `#174`).
#:
#: `health_penalty` returns 0.0 from FOUR causes and only ONE of them means the designation was
#: not priced. `pick_debate` branched on `risk_adj == 0.0` and therefore told the chair "this
#: engine does not price this designation" about rows it discounts at HEALTH_DISCOUNT_RATE --
#: measured on a HEAVY_IDP board built without season projections: DeShon Elliott (IR, bpa 15.0)
#: and Harold Landry (PUP, bpa 2.0), both priced on the trade-value fallback, both told the
#: engine ignores their designation. Two repairs that were each correct alone produced that
#: sentence together: one made the absent-projection branch return 0.0 instead of NaN, the other
#: gave 0.0 the meaning "unpriced".
#:
#: THE NUMBER TRAVELS WITH THE RULE THAT PRODUCED IT, which is this repo's answer everywhere
#: else -- `replacement_basis`, `depth_basis`, `horizon_basis`, `denial_basis`. A consumer asks
#: which basis fired instead of inferring one from a float that four paths can produce.
HEALTH_BASIS_IN_PROJECTION = "already_in_projection"   #: the rule floor already removed the games
HEALTH_BASIS_UNPRICED = "designation_not_priced"       #: no rate exists -- the only unpriced case
HEALTH_BASIS_NO_PROJECTION = "no_projection_to_scale"  #: priced off trade value; no share to take
HEALTH_BASIS_CHARGED = "charged"                       #: a real, non-zero discount was applied


def health_basis(status, availability_basis, projected_points) -> str:
    """Which of `health_penalty`'s four paths produced its number.

    DERIVED BY ASKING THE SAME QUESTIONS IN THE SAME ORDER, not by re-deciding them: every
    branch here mirrors one in `health_penalty` below, and `test_a_zero_discount_has_four_causes`
    pins the pairing over the whole of HEALTH_DISCOUNT_RATE so the two cannot drift. A second
    function that re-expresses the rule would be a second source of truth (`#126`) -- which is
    the defect class this companion exists to close.
    """
    if availability_basis == pu.RULE_FLOOR:
        return HEALTH_BASIS_IN_PROJECTION
    if HEALTH_DISCOUNT_RATE.get(status) is None:
        return HEALTH_BASIS_UNPRICED
    if projected_points is None or projected_points != projected_points:
        return HEALTH_BASIS_NO_PROJECTION
    return HEALTH_BASIS_CHARGED


def health_penalty(status: Optional[str], availability_basis: Optional[str],
                   projected_points: Optional[float]) -> float:
    """The health term of universal_value -- and ZERO where the input already carries it (#191).

    Extracted so the decision is testable directly rather than only through a full board.
    A test that re-implements this branch in its own body asserts nothing about production;
    that mistake was made once already this session (#195) and is not repeated here.

    WHEN THIS ROW'S POINTS WERE CUT BY THE RULE FLOOR, the games the designation costs are
    already gone from the number, and a penalty on top charges the same fact twice -- the real
    version of a double-count I once claimed existed on different evidence and had to retract.

    IT STAYS EVERYWHERE ELSE, which is why this is a split and not a blanket removal: a row
    priced off the vendor's projection has no games-played figure to cut against, so this is
    still the only place health enters for it.

    D8: PROPORTIONAL TO THE PLAYER'S OWN PROJECTION, not a flat points figure -- see
    HEALTH_DISCOUNT_RATE above for the derivation and for why the flat form had become regressive.
    `projected_points` is required rather than defaulted: a default would let a caller that has no
    projection silently receive 0.0, which is the shape of the PUP hole this vocabulary was
    consolidated to close.

    SCALED AGAINST THE PROJECTION AND NOT AGAINST `bpa`, deliberately. `bpa` is value above
    replacement and goes NEGATIVE for most of the pool, so a proportional penalty on it would turn
    into a BONUS for every below-replacement player -- rewarding an injury. The projection is also
    the quantity `availability_factor` scales, which is what makes the two paths agree.
    """
    if availability_basis == pu.RULE_FLOOR:
        return 0.0
    rate = HEALTH_DISCOUNT_RATE.get(status)
    if rate is None:
        return 0.0
    if projected_points is None or projected_points != projected_points:
        #: No projection, so no proportion of it exists to charge.
        #:
        #: CORRECTED AT THE v4 BLIND PASS (found independently by two lenses). This returned NaN,
        #: on the stated ground that "the one production caller already returns NaN for an unpriced
        #: row, so this is the same verdict reached one layer in rather than a new state." THAT WAS
        #: FALSE, and it made a new state: a row priced on the TRADE-VALUE branch has a real `bpa`
        #: and `_points` of NaN. `score_row`'s gate is `pd.isna(bpa)`, which such a row passes, so
        #: it reached here, took the NaN, and left the board with `bpa` set, `universal_value` and
        #: `final_score` absent, and -- the actual damage -- `absence_kind` NONE. A blank with no
        #: reason beside it is the absence contract's own failure, and `pick_debate` then told a
        #: person "the engine could not value this player at all" about a row it valued at bpa 15.0.
        #: Measured on the real capture: Harold Landry (PUP, bpa 2.0) and DeShon Elliott (IR, bpa
        #: 15.0), reachable from any board built without season projections. At v2 this line was
        #: `RISK_ADJ.get(status, 0.0)` and no priced row could be unpriced by a designation.
        #:
        #: 0.0 IS THE HONEST ANSWER HERE, and the reasoning that rejected it confused two questions.
        #: `#187` forbids reporting an ABSENT MEASUREMENT as a measured zero. This is not that: the
        #: discount is a SHARE of a projection, and where there is no projection the share of it
        #: that this designation costs is genuinely nothing -- there is no quantity for the rate to
        #: reduce. The row is priced off trade value, which the health rate was never a proportion
        #: of. Charging NaN does not express "unknown"; it DELETES a price the engine computed.
        return 0.0
    return rate * projected_points


# Dynasty risk_adj calibration, history preserved for attribution (see
# test_draft_room.py's DynastyRiskAdjSofteningTests/RiskAdjTrajectoryScalingTests and
# run_risk_adj_softening_measurement.py / run_risk_adj_experiment_D_comparison.py /
# run_risk_adj_D_pathology_stress_test.py for the full evidence trail):
#
# Experiment "A" (uniform 0.5x dynasty scaling) shipped first as the safe, minimal fix for a
# real bug: RISK_ADJ was applied UNCONDITIONALLY, the same in dynasty as in redraft, even
# though time_horizon_adj (a few lines up) already gets its own is_dynasty gate for exactly the
# reason that a current-week health flag should matter less against a 3-year horizon. A fixed
# the flagship pathology (a thin-bpa, max-positive-trajectory real player crossing zero purely
# from an injury flag) but, being a uniform scale, could not express the actual claim in
# question: that an injury should matter less for a player whose value is genuinely
# forward-looking than for one whose value is already realized in current production.
#
# Experiment "D" (below) replaces A as the production model: the SAME four RISK_ADJ magnitudes,
# still unchanged, but now scaled by each player's OWN time_horizon_adj rather than by a flat
# dynasty-wide constant. Verified independent of the injury signal by direct inspection before
# use (time_horizon_adj is computed purely from proj_3yr/_points percentiles, entirely before
# injury_status is read anywhere) -- no double-counting loop. Stress-tested on the full real
# offense pool before promotion: zero D-only ordering reversals at any healthy-value-gap size
# (D never flips an order flat/A wouldn't already flip), and D never flips a pair with a 25+
# point healthy-value gap at all -- it only ever reorders genuinely close, contextual decisions,
# never overrides a real value gap. Median realized scale across the real pool is 0.994 (most
# players get no relief at all, since most trajectories aren't positive); even at the floor, a
# real, non-trivial penalty always remains (never "injury doesn't matter").
DYNASTY_RISK_ADJ_MIN_SCALE = 0.3  # floor: even max-positive trajectory keeps 30% of the flat penalty

# The ONLY team-specific term. Added on top of universal_value, never multiplied into it.
# Split by urgency, not a flat per-slot rate -- see module docstring's need_bonus section for
# the real bug this replaced. A dedicated (named, non-flex) unfilled starting slot is weighted
# far above remaining flex-only capacity, so "zero QBs" outweighs "wants a fourth bench-eligible
# WR" the way real draft urgency actually does.
#
# THAT DOMINANCE IS THE WEIGHTING, NOT A GATE (#52 phase 6, W-L09). All three places this was
# explained used to add "and flex demand only counts once dedicated slots are already filled",
# and the formula has never done that: the two terms are ADDITIVE, and both fire on an empty
# roster. Measured there, 12-team PPR: RB 8.67 against a dedicated-only 8.00.
#
# The claim is withdrawn rather than implemented, because the formula is the better of the two
# and the prose was describing a design that was never built. A position with two empty
# dedicated slots AND flex capacity genuinely carries more demand than one with two empty
# dedicated slots and no flex eligibility, and the additive form says so while a gate would
# erase the difference. What the prose was really reaching for is delivered by the RATIO, and
# that IS enforceable: the flex term is capped at one share, so it contributes at most
# NEED_BONUS_PER_FLEX_SHARE (1.0) against a dedicated slot's 4.0 -- one unfilled dedicated slot
# outweighs the entire flex demand of any position, in every format. Pinned as an invariant
# derived from these two constants rather than asserted in prose.
#: THE TEAM-SPECIFIC TERMS, named once (#52 phase 6.3). team_acquisition_value is
#: universal_value plus exactly these, and pick_synthesis.TEAM_SPECIFIC_CAPS bounds the sum of
#: the CAPPED three -- a distinction that cost two shipped constants their premise when #216
#: added the fourth and hand-exempted it. invariant_registry counts this tuple, so a fifth term
#: cannot arrive without the bound being re-examined.
TEAM_SPECIFIC_TERMS = ("need_bonus", "depth_exposure", "displacement_adj")

NEED_BONUS_PER_DEDICATED_SLOT = 4.0
NEED_BONUS_PER_FLEX_SHARE = 1.0
NEED_BONUS_MAX = 12.0

# UNIT CONVERSION for the other team-specific term. lineup_optimizer.eligibility_bonus solves a
# real assignment problem and correctly returns its answer in whatever currency its caller fed
# it -- here that is Draft Sharks' trade_value (see _team_roster_players' docstring on why a
# roster's already-drafted players can only be priced that way). But team_acquisition_value is
# a bpa-scale sum: universal_value is bpa-anchored and need_bonus is a bpa-scale nudge capped
# at NEED_BONUS_MAX. Adding a trade_value-denominated number straight into that sum mixed two
# scales that are NOT interchangeable -- measured on the committed baseline, mean
# |bpa - trade_value| = 11.7 with a max divergence of 63.0 and a correlation of only 0.829
# (M Nabers: bpa 18.0 vs trade_value 81.0; C McCaffrey: bpa 85.6 vs trade_value 47.0). The
# mean units error alone was about the size of the entire NEED_BONUS_MAX cap.
#
# Left unconverted this was the one uncapped contextual term, and it could override real value
# gaps outright: reproduced on real data in BOTH a standard 1QB league (WR/TE dual eligibility,
# a common real Sleeper listing) and an IDP league (WR/DB, the Travis-Hunter case this module
# was built for) -- an 82.00 bonus, 6.8x NEED_BONUS_MAX, flipping a 35-point universal_value
# gap and lifting a #10 board player to #1. Worse, the SAME roster hole was priced ~19-248x
# differently depending on which term happened to price it (a genuine TE filling an empty TE
# slot earned need_bonus 4.33; a dual-eligible WR filling that identical slot earned 82.00).
#
# The conversion is a pure linear rescale by a documented ratio, applied here at the point of
# consumption rather than inside lineup_optimizer (which stays honest in its caller's currency,
# and whose other consumer, roster_diagnostics.py, genuinely wants trade_value units). It is
# dimensionally correct at EVERY magnitude, not just at the tail a clamp would catch, and it
# preserves the term's full within-term ordering. It needs no per-player division (so the 14
# real players with trade_value == 0.0 are not a hazard) and is bounded by construction:
# eligibility_bonus <= candidate trade_value <= TRADE_VALUE_SCALE_MAX, so the converted value
# can never exceed ELIGIBILITY_BONUS_MAX. Bound set equal to NEED_BONUS_MAX deliberately --
# both terms answer "how good is this player FOR THIS ROSTER", and the architecture already
# fixes the bound for that class; a different number would be inventing a magnitude the
# evidence does not support. The explicit min() below is a defensive guard against anomalous
# source data above the documented scale, not the mechanism that does the bounding.
TRADE_VALUE_SCALE_MAX = 100.0  # Draft Sharks' documented trade_value range (verified: real max is exactly 100.0)

# THE THIRD team-specific term (#139). depth_exposure prices what a HOLE would cost: remove a
# starter, re-solve the lineup, and the drop is what one backup at that position would be
# buying. Bounded and converted exactly like eligibility_bonus above, for the same two reasons
# and with no new reasoning of its own:
#
#   UNITS. lineup_optimizer solves in whatever currency its caller supplies, and this caller
#   supplies trade_value (see _team_roster_players). The same rescale applies, and it is
#   bounded by construction for the same structural reason: removing one player can cost the
#   lineup at most that player's own value, so worst_loss <= TRADE_VALUE_SCALE_MAX.
#
#   MAGNITUDE. Set equal to NEED_BONUS_MAX deliberately. All three team-specific terms answer
#   "how good is this player FOR THIS ROSTER", the architecture already fixes the bound for
#   that class, and choosing a different number would be inventing a magnitude no measurement
#   supports (#56: a bound is not a threshold).
#
# WHY IT DOES NOT DOUBLE-COUNT need_bonus, which was measured rather than assumed
# (run_need_bonus_ablation.py): need_bonus is a POSITIONAL GATE with zero within-position
# variance -- it prevents stacking a position the roster does not need, and removing it makes
# the engine draft four QBs in a one-QB league. depth_exposure prices insurance against losing
# a starter you DO need. Different altitudes, and temporally complementary as well: need_bonus
# is strongest rounds 1-8, depth_exposure is only `measured` from round 9, once a bench exists
# for depth to be a meaningful question about.
DEPTH_EXPOSURE_MAX = NEED_BONUS_MAX
#: RETIRED at the 6.1b ruling (#52). `eligibility_bonus` is no longer one of the board's
#: prices, so the bound it needed is gone with it -- and gone rather than kept at 0.0, because a
#: constant nothing reads is a claim about a term nothing charges. TRADE_VALUE_SCALE_MAX stays:
#: depth_exposure uses the same rescale and needs the same documented ratio.
#:
#: WHY THE TERM WENT, in one line, with the rest in evidence/blind_pass/RULINGS_EXECUTION.md:
#: it was pricing the same fact displacement_adj's lift prices, at 0.24% of the magnitude, over
#: a population that is EMPTY -- every offence-only multi-eligible player in the capture is
#: retired. invariant_registry counts that population (census 178) so a vendor refresh that
#: refills it fails loudly instead of leaving this ruling silently out of date.

#: UPSIDE_GROWTH_WEIGHT WAS HERE, at 0.5, and is DELETED rather than aliased (`#126`: a second
#: name for one rate is the defect, not the cure -- the same call Tier 4 made for the duplicated
#: undrafted-slot set). `upside_score` now converts the season-vs-3yr percentile gap at
#: TIME_HORIZON_SLOPE, the rate this engine already applies to THAT EXACT PAIR. See D4 in
#: OWNER_DECISIONS_PENDING.md and upside_score's own comment for the derivation and the measured
#: blast radius.

# confidence is now a direct, cheap encoding of which anchor a row actually used -- see
# module docstring on why this replaced a composite-score cross-source-agreement lookup.
CONFIDENCE_BY_SOURCE = {
    # Highest, and deliberately above the vendor: this is the only anchor that is BOTH season-
    # shaped and scored under the league's own rules. The vendor's number is a real season
    # model but answers a different league's scoring question (#180).
    "points_vor_sleeper_season_scored": 85.0,
    "points_vor_draftsharks": 80.0,
    "points_vor_sleeper_extrapolated": 60.0,
    "points_vor_sleeper_seeded": 50.0,
    "position_relative_trade_value_vor": 35.0,
    # NOT A TIER. This source name means no anchor produced anything, so there is no number
    # to grade and None is the only honest confidence -- see NO_PRICEABLE_INPUT.
    "no_priceable_input": None,
}

#: bpa_source for a row that reached the board with NOTHING to price it: no league-scored
#: projection, no vendor season projection, and no trade value either. It is a legitimate
#: state, not an error -- _admits_to_pool deliberately admits a player on evidence that he is
#: a real, currently relevant footballer (a rookie, or a man on an NFL roster) without
#: requiring that anyone has yet put a number on him.
#:
#: It exists because the alternative was a lie that used to be nearly invisible. Every row
#: without points was labelled position_relative_trade_value_vor unconditionally, including
#: rows with no trade value, which asserts an anchor that produced nothing -- the #166 shape,
#: a name crossing a layer without the quantity it claims to explain. Before the admission
#: widening that mislabel covered 6 rows and was easy to miss; after it, it would have covered
#: 1,257 and become the board's most common source string. Widening the pool without splitting
#: the label would have turned a small false claim into the dominant one.
NO_PRICEABLE_INPUT = "no_priceable_input"

# #112: WHY a row is unpriced, which `NO_PRICEABLE_INPUT` alone cannot say. The register names
# three kinds and gives them DIFFERENT answers to the ordering question, because only one of them
# is evidence of low value:
#
#   ABSENCE_NO_INPUT            no projection and no trade value from any source. A COVERAGE GAP.
#                               Unknown, NOT bad -- the engine never formed an opinion.
#   ABSENCE_BELOW_SOURCE_CUTOFF some source carries the player but none priced him. Weak evidence
#                               of genuinely low value, and the only kind that justifies ORDER
#                               LAST on its own merits.
#   ABSENCE_NO_REPLACEMENT      the position has no replacement level to price against. A
#                               STRUCTURAL absence; unknown, not bad.
#
# Collapsing them is the defect: `unknown` and `known-weak` were the same None, so ORDER LAST
# asserted the strongest of the three about all of them. None of these is a threshold -- each is
# a statement about which inputs EXIST, so #56 is not engaged.
#
# TWO OF THE THREE ARE PRODUCED, IN DIFFERENT PLACES -- a reader who misses that will misread
# every board. ABSENCE_NO_INPUT is assigned in `_derive_points_and_source`, from the pool's own
# source label. ABSENCE_NO_REPLACEMENT cannot be assigned there and is assigned in
# `compute_draft_board`, beside `replacement_basis`'s own nulling, because whether a position has a
# level is decided against the league's demand and not against the pool -- see both sites. It
# reaches a measured 8 to 10 rows on a drained SUPERFLEX board, where `startable_floors` declines
# QB a level and every remaining quarterback carries a projection but no price.
# ABSENCE_BELOW_SOURCE_CUTOFF still has no producer, and still needs evidence this pool does not
# carry.
#
# THE TWO COUNTS BELOW ARE THE NO_INPUT POPULATION and predate the second producer.
# Measured on the real Fourth-and-Forever board: 1,119 rows of which 638 were unpriced
# (2026-09-16), and 970 rows of which 489 are unpriced when re-measured on HEAD after #26
# narrowed pool admission at 264e063. BOTH counts are kept because the second is the live one and
# the first is what every evidence file written before #26 was measured against -- a re-measured
# number that silently replaces its predecessor makes the older evidence look wrong rather than
# dated. On both of those boards ALL of the unpriced rows are ABSENCE_NO_INPUT, and that stays
# true of them: neither is a SUPERFLEX board, so neither can contain a level-declined row.
# ABSENCE_BELOW_SOURCE_CUTOFF is kept rather than deleted because a vocabulary trimmed to its
# current population describes the dataset instead of the domain, and the next league with a
# source that LISTS a player while declining to price him would have nowhere to land.
#
# SO THE FINDING OUTLIVES THE REPAIR: ORDER LAST is applied to a population that is entirely
# "unknown, not bad", containing none of the evidence that would justify it. Whether that is the
# right ordering is a valuation question (#50), not a disclosure one; this vocabulary only makes
# it askable at the surface where it would be answered.
ABSENCE_NO_INPUT = "no_input"
ABSENCE_BELOW_SOURCE_CUTOFF = "below_source_cutoff"
ABSENCE_NO_REPLACEMENT = "no_replacement_level"

#: Priced rows carry None -- there is no absence to classify. Derived, never hand-listed (#126).
ABSENCE_KINDS = (ABSENCE_NO_INPUT, ABSENCE_BELOW_SOURCE_CUTOFF, ABSENCE_NO_REPLACEMENT)

#: What each kind says to a PERSON, in the register `DENIAL_BASIS_LABELS` established: one
#: clause that answers "so what does the blank mean", not a re-spelling of the token. It lives
#: here, beside the vocabulary it labels, for the reason #186 records -- the alternative is a
#: consumer keeping its own copy, and the copy defaults every unrecognised token to the
#: strongest claim available. `pick_synthesis` re-exports both names across the decision
#: boundary; no consumer imports this module (`test_pick_synthesis.DecisionBoundaryIsClosed`).
#:
#: ONLY THE SECOND CLAUSE CALLS THE ABSENCE EVIDENCE. That asymmetry is the whole point of
#: splitting the kinds, so it is written into the prose rather than left for a reader to infer.
ABSENCE_KIND_LABELS = {
    ABSENCE_NO_INPUT:
        "no source carried a projection or a trade value for him -- a COVERAGE GAP, not a low "
        "grade",
    ABSENCE_BELOW_SOURCE_CUTOFF:
        "a source carries him but none priced him -- weak evidence of genuinely low value, and "
        "the only absence here that is evidence at all",
    ABSENCE_NO_REPLACEMENT:
        "his position has no replacement level to price against -- a STRUCTURAL absence, not a "
        "judgment about him",
}

# The committed baseline CSVs whose points are a season total TRANSCRIBED from a specific
# league's own Sleeper display (see sleeper_client.build_baseline_projection_rows and
# data/baseline/sleeper_projection_provenance.json) -- not Draft Sharks' season-long
# modeling, and not this module's own points_vor_sleeper_extrapolated path either (that one
# only ever fires for a LIVE Sleeper feed scored against THIS league's real settings; see
# TheBaselineIsScoringInertTests for the confirmed fact that nothing here re-scores these
# rows for any league). Every row carrying a "projection" used to be labeled
# points_vor_draftsharks unconditionally, which was simply false for these two files' 69
# rows (37 K + 32 DEF on the committed baseline) -- confirmed by cross-referencing every
# board row's bpa_source against the source_file it actually came from.
#
# Given CONFIDENCE_BY_SOURCE's own stated confidence tier: below Draft Sharks (80.0, a
# dedicated cross-league projection methodology) and below sleeper_extrapolated (60.0, which
# at least scores against the ACTUAL league being drafted) -- these are real season
# projections, but fixed to whichever unrelated league's scoring happened to produce them,
# and cannot adapt to the league actually being drafted the way either of those two can.
#
# MANDATE 4 / `#126`: THE SET IS data_merger's, THE NAME IS THIS MODULE'S. These two filenames were
# spelled here and again as data_merger._TRANSCRIBED_SOURCE_FILES, for the same reason in both
# places. One definition now, bound to the local name because that name says what the set means to
# THIS reader -- "the rows whose bpa_source is sleeper_seeded" -- and because the measurement scripts
# in evidence/ cite it by that name. An alias is not a second home; a second literal was.
KDST_SEEDED_SOURCE_FILES = TRANSCRIBED_SOURCE_FILES


#: WHERE A FLEX SLOT'S CAPACITY WENT -- the vocabulary, with ONE home, same discipline as
#: REPLACEMENT_BASIS_* above. A share that was MEASURED and a share that was ASSUMED are
#: different facts, and the assumed one must never be able to pass for the measured one.
SLOT_SHARE_FIELDED = "fielded_flex_share"
SLOT_SHARE_EVEN_SPLIT = "even_flex_split"
SLOT_SHARE_LABELS = {
    SLOT_SHARE_FIELDED: "measured from this pool",
    SLOT_SHARE_EVEN_SPLIT: "assumed even split",
}


#: MEASURED, NOT WIRED -- pending #50, the same standing #84 gives marginal_lineup_value.
#:
#: fielded_flex_occupancy below measures who actually wins each flex slot, and the even split it
#: replaces is FALSE in every format tried (evidence/roster_shape/flex_share). But routing the
#: measurement into the replacement anchor was run against nine pre-registered gates over 18
#: drafts and FAILED FOUR of them, including the two-sided one: it made the owner's league field
#: tight ends for the first time (0 -> 2/4/1 against his own roster's 2) and produced a
#: FOUR-tight-end seat, which the pre-registration named as an over-correction and a failure.
#: It also cost lineup points in 4 of 9 seats and created one new asset reversal.
#:
#: So the board keeps the even split, and the measurement stays an instrument. The reason is not
#: that the even split is right -- it is measurably wrong -- but that what the anchor SHOULD be
#: is #50, and swapping one unvalidated answer for another that fails its own gates is not a
#: repair. Everything needed to wire it is here, tested, and one function away.
#:
#: THIS FUNCTION IS THE SEAM. It returns None, so every board is byte-identical to the even
#: split; run_216_flexshare_draft_probe re-enables the measurement by patching exactly this and
#: nothing else, which is what makes the ablation a single-variable one.
def board_flex_share(
    points_by_id: dict[str, float], players_db: dict[str, dict],
    roster_positions: list[str], num_teams: int,
) -> Optional[dict[str, dict[str, int]]]:
    return None


def fielded_flex_occupancy(
    points_by_id: dict[str, float], players_db: dict[str, dict],
    roster_positions: list[str], num_teams: int,
) -> Optional[dict[str, dict[str, int]]]:
    """Which POSITION actually occupies each starting slot TYPE when this whole league is
    fielded optimally out of this whole pool. {slot_type: {position: slots won}}, or None when
    it cannot be measured.

    WHY THIS EXISTS. starter_slot_counts splits a flex slot's capacity EVENLY across the
    positions it admits, and used to defend that in its own docstring with a claim about the
    world: those slots "genuinely do get filled by whichever eligible position is best roughly
    interchangeably in real drafting behavior". That claim is measured FALSE in every format
    tried (evidence/roster_shape/flex_share). It is not a small error, because those counts are
    the demand that sets every replacement RANK, and the rank picks the LEVEL that bpa
    subtracts -- so the error lands on every price at every position, in a direction the FORMAT
    decides:

      * one dedicated TE slot (12T_ppr): the top 12 tight ends are consumed by those slots and
        TE13 down loses every flex to WR25-WR48. TE wins 0 of 24 flexes. The even split hands
        TE 1.667 slots anyway, pushing its replacement rank from TE12 out to TE20 -- a far worse
        free alternative, a far lower level, and every tight end priced far too high. That is
        #216's ~43.5-point tight-end bias.
      * NO dedicated TE slot (the owner's league, three flexes, a TE premium): nothing consumes
        tight ends, so they are unconsumed inventory and they WIN the flexes, 18 of 24. The even
        split hands TE 0.717 of a slot -- rank 9, the 9th-best tight end as the free alternative
        -- and prices tight ends at nearly nothing while handing RB rank 39 and enough price to
        take all three flexes. That is the zero-tight-ends result.

    ONE DERIVATION MOVES THE ANCHOR IN OPPOSITE DIRECTIONS IN THE TWO FORMATS, each time toward
    the roster a person would actually build. A knob tuned to fix the first would have made the
    second worse.

    WHY IT IS NOT CIRCULAR. Reading occupancy off FINISHED ROSTERS would be worthless: they were
    drafted by the very anchor under test, so a board that prices tight ends high produces
    tight-end-heavy rosters which then "confirm" a high tight-end share. This never looks at a
    drafter. Who wins a flex is a property of the PROJECTION CURVE and the RULEBOOK: num_teams
    copies of every starting slot, one exact maximum-total-points assignment through the lineup
    optimizer this module already uses (#126 -- no second solver), eligibility from
    player_eligible_positions (#172).

    WHAT IT IS NOT. It is not a claim that real managers achieve an optimal league-wide
    fielding. They do not. It is the counterfactual the replacement level is DEFINED against --
    "the freely available alternative for a starting slot" -- stated instead of assumed.

    REFUSES RATHER THAN GUESSES. None when there is no pool, no starting slot, or when the solve
    could not fill every league starting slot. A PARTIAL fielding would under-count exactly the
    positions that ran out, which is the direction that would make a thin position look thinner
    still; the caller falls back to the even split and SAYS SO (SLOT_SHARE_EVEN_SPLIT) rather
    than being handed a number it cannot tell from a measured one.

    STRUCTURAL, NOT LIVE. Callers pass the FULL pool, not the remaining one. The draft's drain is
    already carried by remaining_starter_demand; recomputing the share as the pool empties would
    count the same drain twice."""
    slots = lo.slots_from_roster_positions(roster_positions)
    if not slots:
        return None
    # No separate "is the pool empty" guard: an empty pool produces no ENTRIES, and the entries
    # check below is the one that has to hold anyway, because a pool full of unpositionable rows
    # is just as unfieldable as an empty one. A mutation pass caught the two as duplicates --
    # deleting the pool check changed nothing, which is what a second home for one guard looks
    # like from the outside (#126).
    entries = []
    for player_id, value in points_by_id.items():
        info = players_db.get(str(player_id)) or {}
        eligible = player_eligible_positions(info)
        if not eligible:
            continue
        entries.append({"id": str(player_id), "value": float(value), "eligible": eligible})
    # No "did any player survive" guard either, and for the same reason as the pool check above:
    # with no entries the solve fills no slot, and the completeness check below already refuses
    # a fielding that leaves one empty. Both guards were written, both were measured redundant by
    # the mutation pass, and both are gone -- a guard that cannot fail is not protection, it is a
    # second statement of a rule that already has one home.
    league_slots, slot_type = [], {}
    for team in range(max(int(num_teams), 0)):
        for slot in slots:
            slot_id = f"t{team}:{slot['slot_id']}"
            league_slots.append({"slot_id": slot_id, "eligible": slot["eligible"]})
            slot_type[slot_id] = slot["label"]
    if not league_slots:
        return None
    solved = lo.optimize_lineup(entries, league_slots)
    if len(solved["assignments"]) != len(league_slots):
        return None          # partial fielding -- see this function's docstring
    position_of = {e["id"]: player_position(players_db.get(e["id"]) or {}) for e in entries}
    occupancy: dict[str, dict[str, int]] = {}
    for assignment in solved["assignments"]:
        position = position_of.get(assignment["player_id"])
        if position is None:
            # UNREACHABLE today, and kept deliberately. Only players with non-empty
            # player_eligible_positions reach the solve, and non-empty eligibility implies a
            # non-None player_position (proved directly in test_216_flex_share). It stays a
            # REFUSAL rather than a bucket keyed by None because what it prevents -- a phantom
            # position quietly becoming a share of somebody's starter demand -- is the
            # absence-read-as-a-value defect this module keeps having to repair. Recorded as a
            # mutation survivor rather than left as an untested path nobody noticed.
            return None
        bucket = occupancy.setdefault(slot_type[assignment["slot_id"]], {})
        bucket[position] = bucket.get(position, 0) + 1
    return occupancy


def starter_slot_counts(
    roster_positions: list[str],
    flex_occupancy: Optional[dict[str, dict[str, int]]] = None,
    num_teams: Optional[int] = None,
) -> dict[str, float]:
    """How many starting slots this league's roster_positions actually offers per fantasy
    position, expanding flex slots across whatever they're eligible for rather than ignoring
    flex capacity entirely -- a league heavy on flex slots genuinely has more starting demand at
    those positions than its named slots alone would suggest. This is what makes replacement
    level genuinely league-specific rather than a generic positional constant: a 2-TE league's
    second TE slot inflates TE's count automatically, no per-format branching needed, it falls
    out of actually reading this league's own roster_positions.

    HOW A FLEX SLOT IS SPLIT -- two answers, and the caller decides which it is entitled to.

    MEASURED (flex_occupancy + num_teams supplied, basis SLOT_SHARE_FIELDED). Each flex slot's
    capacity goes to the positions that actually WIN it, read off fielded_flex_occupancy. This
    is the answer whenever a pool exists, and compute_draft_board always supplies it.

    ASSUMED (nothing supplied, basis SLOT_SHARE_EVEN_SPLIT). An even split across the eligible
    positions -- a WR/RB/TE FLEX counting +1/3 toward each. THIS IS A FALLBACK, NOT A MODEL. It
    used to be the only behaviour, and it used to be defended here with a claim about the world:
    that those slots "genuinely do get filled by whichever eligible position is best roughly
    interchangeably in real drafting behavior". Measured, that claim is false in every format
    tried -- 24 FLEX slots go WR 20 / RB 4 / TE 0 in a league with a dedicated TE slot, and
    TE 18 / WR 5 / RB 1 in one without. The even split survives only for callers that have no
    pool to measure from, and it is the reason SLOT_SHARE_EVEN_SPLIT exists to mark them.

    SUPER_FLEX_QB_SHARE is part of the ASSUMED half only. It was the one place this function
    already admitted the even split was wrong, and it admitted it with a hand-set 0.85; the
    measurement returns QB 1.00 of every SUPER_FLEX at every league size from 8 to 16. Under the
    measured branch the constant is not consulted at all -- the same measurement that covers
    every other flex type covers this one. It may lose callers; it must never gain a sibling.

    Positions absent from a measured occupancy get 0.0 THERE, which is a measurement ("nothing
    at this position wins one of these slots"), not an absence. A slot type missing from the
    occupancy entirely is a different thing and falls back to the even split for that slot
    alone, because an unmeasured slot type is not an empty one.

    A slot's share is resolved ONCE, per appearance, by slot_share_by_position -- this function
    is that share summed over every appearance the league declares. It is not the only consumer
    any more (see unfilled_slot_share), and a second statement of the flex split is `#186`'s
    failure exactly."""
    counts: dict[str, float] = {p: 0.0 for p in FANTASY_POSITIONS}
    shares = slot_share_by_position(roster_positions, flex_occupancy, num_teams)
    for slot in roster_positions or []:
        for position, share in shares.get(slot, {}).items():
            counts[position] += share
    return counts


def slot_share_by_position(
    roster_positions: list[str],
    flex_occupancy: Optional[dict[str, dict[str, int]]] = None,
    num_teams: Optional[int] = None,
) -> dict[str, dict[str, float]]:
    """ONE APPEARANCE of each slot label this league declares, resolved into the fantasy
    positions it counts toward: label -> position -> share. A named slot is `{"QB": {"QB": 1.0}}`;
    a flex label is split by the two rules starter_slot_counts documents in full -- measured off
    `flex_occupancy` wherever a pool exists, an even split where none does.

    THE HOME OF THE SPLIT, and it is extracted rather than restated because there are now two
    consumers that must not disagree: starter_slot_counts (every appearance summed) and
    unfilled_slot_share (only the appearances a roster has NOT covered). The summed number cannot
    be divided back into the per-appearance one by a caller -- the measured branch has already
    divided by the appearance count -- so a second consumer had to have the share itself."""
    shares: dict[str, dict[str, float]] = {}
    measured = flex_occupancy if (flex_occupancy and num_teams) else None
    for slot in roster_positions or []:
        if slot in shares:
            continue
        if slot in FANTASY_POSITIONS:
            shares[slot] = {slot: 1.0}
            continue
        if slot not in FLEX_SLOT_POSITIONS:
            continue
        won = (measured or {}).get(slot)
        if won is not None:
            # Per-team share of ONE APPEARANCE of this slot type. The occupancy counts every copy
            # of the slot across the league; this league has one copy per team per appearance in
            # roster_positions, so dividing by num_teams x appearances gives the per-team share of
            # a single appearance -- which is what a per-appearance slot share is.
            appearances = sum(1 for s in roster_positions if s == slot) or 1
            shares[slot] = {pos: n / (num_teams * appearances)
                            for pos, n in won.items() if pos in FANTASY_POSITIONS}
            continue
        eligible = FLEX_SLOT_POSITIONS[slot]
        if slot == "SUPER_FLEX" and "QB" in eligible:
            non_qb = [pos for pos in eligible if pos != "QB"]
            remaining_share = (1.0 - SUPER_FLEX_QB_SHARE) / len(non_qb) if non_qb else 0.0
            shares[slot] = {"QB": SUPER_FLEX_QB_SHARE}
            shares[slot].update({pos: remaining_share for pos in non_qb})
            continue
        shares[slot] = {pos: 1.0 / len(eligible) for pos in eligible}
    return shares


def slot_share_basis(flex_occupancy, num_teams) -> str:
    """Which of starter_slot_counts' two answers a caller with these inputs will get. ONE home,
    so no consumer has to restate the condition and get it subtly different -- the failure #186
    recorded, where a second statement of one vocabulary drifted toward the stronger claim."""
    return SLOT_SHARE_FIELDED if (flex_occupancy and num_teams) else SLOT_SHARE_EVEN_SPLIT


def dedicated_slot_counts(roster_positions: list[str]) -> dict[str, int]:
    """Named (non-flex) starting slots per position only -- e.g. the two literal "WR" slots
    in a roster that also has FLEX/WRRB_FLEX capacity, not the flex share too. This is the
    "must have one of these to start at all" number need_bonus weights heaviest -- see
    module docstring's need_bonus section."""
    counts: dict[str, int] = {p: 0 for p in FANTASY_POSITIONS}
    for slot in roster_positions or []:
        if slot in FANTASY_POSITIONS:
            counts[slot] += 1
    return counts


def _percentile_map(values: pd.Series) -> pd.Series:
    """0-100 percentile within this exact Series, higher-is-better. Used ONLY for the
    season-vs-3yr trajectory comparison feeding time_horizon_adj -- a small, bounded,
    additive nudge where relative ordering is the right comparison. NOT used for bpa itself
    (see module docstring on why percentile-ranking the VOR anchor was a real bug)."""
    return values.rank(pct=True) * 100


def _drafted_counts_by_position(picks: list[dict], players_db: dict[str, dict]) -> dict[str, int]:
    """How many picks, league-wide (every roster, not just one), have landed at each fantasy
    position so far. A plain census -- it is NOT remaining demand and must not be subtracted
    from league-wide slot capacity to produce one (see remaining_starter_demand for why that
    subtraction is wrong). Still the right number for anything that genuinely wants "how many
    of these have gone", e.g. positional-run detection."""
    counts: dict[str, int] = {}
    for pick in picks:
        info = players_db.get(str(pick.get("player_id")))
        if not info:
            continue
        position = player_position(info)
        if position:
            counts[position] = counts.get(position, 0) + 1
    return counts


def team_filled_by_position(
    picks: list[dict], players_db: dict[str, dict],
) -> dict[str, dict[str, int]]:
    """roster_id -> position -> how many that ONE roster has taken there, by PRIMARY LABEL. A
    plain per-team census, and -- like _drafted_counts_by_position, which is its league-wide
    sibling -- it is NOT remaining demand and must not be subtracted from slot capacity to
    produce one.

    IT USED TO BE THE DEMAND MODEL'S INPUT, and that is the defect mandate 2.6 records: counting
    by primary label mis-reads every multi-eligible player, so a DL/LB dual paid down DL demand
    and left LB standing. Demand and need now both read team_slots_filled, which SOLVES which
    slot a pick occupies. This survives because "how many has this team taken at this position"
    is still a real question with a correct answer, and because the before-state of that repair
    has to stay computable for the evidence that sized it -- see
    evidence/multi_eligible_counting/, whose probes are its only callers."""
    filled: dict[str, dict[str, int]] = {}
    for pick in picks:
        info = players_db.get(str(pick.get("player_id")))
        if not info:
            continue
        position = player_position(info)
        if not position:
            continue
        roster = filled.setdefault(str(pick.get("roster_id")), {})
        roster[position] = roster.get(position, 0) + 1
    return filled


def team_slots_filled(
    picks: list[dict], players_db: dict[str, dict], roster_positions: list[str],
) -> dict[str, dict[str, int]]:
    """roster_id -> slot label -> how many appearances of that slot ONE roster's picks actually
    occupy. SOLVED, not counted: each roster's players are assigned to this league's real starting
    slots by lineup_optimizer.slot_coverage, reading eligibility from `fantasy_positions` through
    the one reader `#172` puts it behind.

    MANDATE 2.6, THE OWNER'S RULING. The census this displaces (team_filled_by_position, which
    survives for the questions that genuinely want a census) counted each pick under its PRIMARY
    LABEL, so a DL/LB dual reduced demand at DL alone and left LB demand standing. Counting him at
    BOTH positions is the other wrong answer, and a worse one: it claims a single player fills two
    slots. Only an assignment can say which slot he occupies.

    MEASURED, ON HEAVY_IDP, one round of a 12-team draft at a time: nil at round 5 (one dual held),
    and at round 10 LB demand 10.0 -> 9.0 while DB demand goes the OTHER WAY, 12.0 -> 13.0, because
    a DB/LB dual had been paying down a DB slot he does not occupy. Every LB in the top 40 loses
    1.00 of final_score and every DB gains 1.15, through the replacement anchor. The 20.0 -> 13.0
    figure that sized this item was the BY-ELIGIBILITY reading, which is the one the ruling rejected
    -- see evidence/multi_eligible_counting/RULING.md, and note that the same repair corrects a
    SECOND and larger defect that has nothing to do with eligibility (unfilled_slot_share).

    A pick whose eligibility is EMPTY is skipped, exactly as the census skipped a pick with no
    primary position -- he cannot occupy a slot, so he cannot fill one. See
    player_eligible_positions on why an empty set is an answer here and not missing data."""
    slots = lo.slots_from_roster_positions(roster_positions)
    rows: dict[str, list[dict]] = {}
    for pick in picks:
        info = players_db.get(str(pick.get("player_id")))
        if not info:
            continue
        eligible = player_eligible_positions(info)
        if not eligible:
            continue
        # A PICK WITH NO ROSTER BELONGS TO NO ROSTER (B-F6). `str(None)` is the string "None",
        # which is a perfectly good dict key, so one such pick added a phantom roster here while
        # `team_count` filtered the same pick out -- making `len(filled)` exceed `num_teams` and
        # raising the foreign-roster-universe error on a history that was not foreign at all.
        # ONE RULE about what a rosterless pick means, in both places (`#126`).
        if pick.get("roster_id") is None:
            continue
        rows.setdefault(str(pick.get("roster_id")), []).append(
            {"id": str(pick.get("player_id")), "eligible": eligible})
    return {roster: lo.slot_coverage(players, slots)["filled_labels"]
            for roster, players in rows.items()}


def unfilled_slot_share(
    roster_positions: list[str], filled_labels: dict[str, int],
    flex_occupancy: Optional[dict[str, dict[str, int]]] = None,
    num_teams: Optional[int] = None,
) -> dict[str, float]:
    """ONE roster's starting demand still open, by position: every slot appearance this league
    declares that the roster's own assignment did NOT cover, resolved through the same
    slot_share_by_position that starter_slot_counts sums. `filled_labels` is that roster's row out
    of team_slots_filled.

    THE SINGLE PER-ROSTER TERM behind both consumers of 2.6's ruling -- summed over every team it
    is remaining_starter_demand; read for MY OWN roster alone it is need_bonus's flex component.
    Those two ask the same question of different populations and now compute it once.

    `unfilled <= 0` cannot bind for a `filled_labels` that came from team_slots_filled over these
    same roster_positions: the assignment can only occupy slots the league declares. It is here so
    a MISMATCHED pair yields no demand at that slot rather than a negative one."""
    shares = slot_share_by_position(roster_positions, flex_occupancy, num_teams)
    appearances: dict[str, int] = {}
    for slot in roster_positions or []:
        if slot in shares:
            appearances[slot] = appearances.get(slot, 0) + 1
    demand = {p: 0.0 for p in FANTASY_POSITIONS}
    for label, declared in appearances.items():
        unfilled = declared - (filled_labels or {}).get(label, 0)
        if unfilled <= 0:
            continue
        for position, share in shares[label].items():
            demand[position] += unfilled * share
    return demand


def remaining_starter_demand(
    roster_positions: list[str], num_teams: int, picks: list[dict], players_db: dict[str, dict],
    flex_occupancy: Optional[dict[str, dict[str, int]]] = None,
) -> dict[str, float]:
    """How many starting slots at each position are STILL UNFILLED across the league --
    summed per team, never subtracted league-wide.

        sum over teams of unfilled_slot_share(this team's solved assignment)

    EXACT and BOUNDED. It is computed entirely from roster_positions and the observed picks;
    it carries no prior, no estimate and no behavioural claim. It is bounded in
    [0, num_teams x slots], reaches exactly zero when every team has filled its slots, and is
    invariant to the ORDER the picks arrived in (team_slots_filled sorts each roster by player
    id, so it is a function of the SET of picks). Those properties are what make it usable as
    the domain test for a valuation anchor -- see replacement_levels.

    WHAT 2.6'S RULING COST THIS DOCSTRING. It used to say "monotone non-increasing as picks
    accumulate" of every position, and that claim belonged to the subtraction. A solved
    assignment keeps it for the TOTAL -- a maximum matching cannot shrink when a player is added,
    so total unfilled slots never rises -- and loses it PER POSITION at one shape only: a
    dual-eligible player whose slot was decided by a tie can be re-routed by a later pick, moving
    demand from one of his two positions to the other while the total falls. That is a real
    weakening of a stated property, not a wording change, and it is pinned as such rather than
    quietly dropped. Measured on the battery's IDP boards it does not occur; see
    evidence/multi_eligible_counting/.

    WHY THE SUBTRACTION HAD TO GO. `slot_counts[position] - that team's picks at position` counts
    a pick under its PRIMARY LABEL, so a DL/LB dual paid down DL demand and left LB demand at full
    height. On HEAVY_IDP that overstated LB demand by 7.0 of 20 slots after round five -- LBs
    priced as though more LB slots needed filling than did. The alternative of counting him at
    both positions is worse: it pays down two slots with one player. See team_slots_filled.

    WHY PER TEAM. The previous model computed `num_teams x slots - drafted_league_wide`, and
    that is not the same quantity, because max(., 0) does not distribute over a sum: one team
    hoarding at a position silently cancelled another team's unmet need at the same position.
    Measured on six completed 240-pick boards, the league-wide form declared a position
    exhausted 2.0 rounds early on average, ran as far as -71 (a "demand" that cannot exist),
    and for four board-positions declared exhaustion for a position that never satisfied its
    starter demand at all. The pathological case states it plainest: one team taking twelve
    quarterbacks reads as 12 - 12 = 0, "QB satisfied", while eleven teams still have none.

    TEAMS WITH NO PICKS YET count as needing all of their starters, which is correct for the
    case this actually runs in -- a live draft where a team simply has not reached its first
    selection. It is also exactly what the league-wide form implied, so nothing changes for a
    draft observed from its own beginning.

    ROSTER UNIVERSE. Because this makes a per-team claim, it is only meaningful when the pick
    history belongs to the league being modelled. A history carrying more distinct rosters
    than the league has teams did not come from this league, and is refused rather than
    modelled -- the league-wide form could not detect that at all, since it only ever summed a
    count. See compute_draft_board's `demand_picks` for the one caller that supplies a
    separate history, and why an EMPTY one is well defined while a foreign one is not."""
    filled = team_slots_filled(picks, players_db, roster_positions)
    if len(filled) > max(num_teams, 0):
        raise ValueError(
            f"demand history covers {len(filled)} rosters but the league has {num_teams} teams; "
            "per-team starter demand cannot be computed from a foreign roster universe"
        )
    rosters = list(filled.values()) + [{}] * (num_teams - len(filled))
    demand = {position: 0.0 for position in FANTASY_POSITIONS}
    for roster in rosters:
        for position, share in unfilled_slot_share(
                roster_positions, roster, flex_occupancy, num_teams).items():
            demand[position] += share
    return demand


def remaining_draft_capacity(
    roster_positions: list[str], num_teams: int, picks: list[dict],
) -> float:
    """How many draft picks the league still has to spend, summed per team:

        sum over teams of max(draftable_slots_per_team - that team's picks so far, 0)

    EXACT and BOUNDED, reaching exactly zero when every roster is full. Counts EVERY pick a
    team has made, including one spent on a position this league cannot start -- that pick
    still consumed a roster spot, and excluding it would assert it never happened. (The
    previous accounting excluded exactly those picks from the count while still counting their
    slots in the total, so it believed the league had more picks left than it did.)"""
    per_team = draftable_slots_per_team(roster_positions)
    made: dict[str, int] = {}
    for pick in picks:
        roster = str(pick.get("roster_id"))
        made[roster] = made.get(roster, 0) + 1
    counts = list(made.values()) + [0] * max(num_teams - len(made), 0)
    return float(sum(max(per_team - n, 0) for n in counts))


def _rookie_lookup(merger: DataMerger) -> dict[tuple[str, str], bool]:
    """name_key -> is this player flagged a rookie, straight from KeepTradeCut's own export
    (its rankings visually tag current-class rookies, which its parser already captures --
    see parse_keeptradecut_pdf's "rookie" column). This is real, already-collected source
    data, not a guess: it's what lets pool_scope filter to "rookies only" or "veterans only"
    by DETECTING who's actually a rookie this season, rather than a manual per-player list
    that goes stale the moment a new class debuts.

    CDME's ingestion trust boundary, made explicit: merger.external_values also carries
    bot_research.json's own LLM-originated findings (source_name == "bot_research", see
    data_merger.load_bot_research_as_external), sharing this same DataFrame. The
    source_name == "keeptradecut" filter below is what keeps that data out of CDME's own
    computation -- proven, not just asserted, by test_cdme_ingestion_boundary.py's adversarial
    injection tests. Loosening this filter (or reading any other column off an unfiltered
    `ev`) would reopen that boundary."""
    ev = merger.external_values
    if ev.empty or "rookie" not in ev.columns:
        return {}
    ktc = ev[(ev["source_name"] == "keeptradecut") & ev["rookie"].notna()]
    if ktc.empty:
        return {}

    # KEYED ON IDENTITY, AND SILENT WHERE IDENTITY IS STILL CONTESTED.
    #
    # This was `dict(zip(ktc["_name_key"], ktc["rookie"]))` -- a bare first-initial name key,
    # last row wins. `_name_key` is ("j", "love") for BOTH Jordan Love (QB, veteran) and
    # Jeremiyah Love (RB, rookie), so one of them inherited the other's rookie status
    # depending on row order. Measured on the capture: 788 pool players hit this lookup and
    # **58 got the wrong answer**, including Keon Coleman (years_exp 2) flagged a rookie and
    # Bryce Brown (years_exp 8) flagged a rookie.
    #
    # That is worse than the deletion K-01 caused, because nothing is missing to notice: the
    # wrong surviving player inherits the other's metadata and reads as a normal row.
    #
    # Two changes, and the second matters as much as the first:
    #
    #   1. the key carries `identity_namespace`, the same namespace the merger's own
    #      dedup and reconciliation use -- not a second identity mechanism invented here;
    #   2. a key whose rows still DISAGREE after that is dropped rather than resolved by row
    #      order. Jonathan Taylor and Jmari Taylor are both RB, so no namespace separates
    #      them, and picking one is a coin flip wearing a data source's authority. An absent
    #      key falls through to this function's documented contract for a player KTC does not
    #      cover, which is a stated rule rather than an accident.
    #
    # NOT CHANGED HERE, deliberately: `_admits_to_pool` answers the same question from
    # `years_exp == ROOKIE_YEARS_EXP`, which is per-player and cannot collide at all. Two
    # definitions of "rookie" is a real finding, but preferring that one moves 654 players
    # into the rookie pool and 31 out of it -- a sevenfold change in what a rookie draft
    # contains. That is an engine-design decision, not a defect repair, and it is recorded
    # for the owner rather than smuggled in beside a collision fix.
    grouped: dict[tuple, set] = {}
    for key, position, flag in zip(ktc["_name_key"], ktc.get("position", ""), ktc["rookie"]):
        grouped.setdefault((key, identity_namespace(position)), set()).add(bool(flag))
    return {key: next(iter(flags)) for key, flags in grouped.items() if len(flags) == 1}


#: A player with zero completed NFL seasons -- this year's rookie class. Sleeper reports it
#: as an int; 42 of the 6,595 players in the captured universe carry None, which is "not
#: reported", not "rookie", and is read as neither below.
ROOKIE_YEARS_EXP = 0


#: Sleeper statuses that assert the player is not on an NFL roster right now. Deliberately
#: NOT a list of "hurt" statuses: Injured Reserve, Physically Unable to Perform and Practice
#: Squad all describe a player a team still holds, and in a DYNASTY league a player who is
#: hurt this month is still an asset -- see #191 on why an injury is already inside the
#: projected number rather than a separate penalty.
#:
#: Sleeper does not actually send "Retired" in the captured universe (the observed vocabulary
#: is Inactive / Active / Injured Reserve / Physically Unable to Perform / Practice Squad /
#: None). It is kept because the feed is not promised to be closed, and an unrecognised
#: status must not silently mean "playing" -- see #110 on unrecognised statuses as a
#: silent-meaning-change path.
NOT_CURRENTLY_PLAYING = ("Inactive", "Retired")

#: SLEEPER'S OWN PLACEHOLDER, rejected before any admission clause can claim it (#273).
#:
#: The captured universe contains 59 rows whose first and last name are literally
#: "Player Invalid" -- Sleeper's sentinel for an id it will not resolve. They carry
#: status=Inactive, team=None, age=None and no season projection at all, and 53 of them
#: reached the draft board, because `_admits_to_pool` checks ROOKIE (years_exp == 0) BEFORE
#: it checks status, and 56 of the 59 carry years_exp == 0. The rookie clause is an
#: unconditional early return by design -- "a rookie cut to a practice squad has no NFL team
#: listed and no projection, and in a dynasty league he is one of the most taxi-relevant
#: players on the board" -- so a placeholder that happens to look like a rookie walks
#: straight past the status gate that would otherwise have caught it.
#:
#: WHY A NAME AND NOT A STRUCTURAL RULE, since this repo prefers derived tests to literals.
#: There is no structural discriminator in this capture, and that was measured rather than
#: assumed: `active` and `search_rank` are None on ALL 6,595 rows, so neither separates
#: anything; and "years_exp == 0 AND Inactive AND no team AND no projection" -- the obvious
#: derived rule -- matches 146 rows of which 90 are ordinarily-named players like
#: "Tony Johnson (K), age 25". A rule that removes 90 real rows to catch 56 placeholders is
#: worse than the defect.
#:
#: So this reads the FEED'S OWN VOCABULARY, which is the same thing `#202` did for
#: PUP/NA/Sus/DNR: the sentinel is Sleeper's, present verbatim in the raw capture, not a
#: list of players this engine has decided it dislikes. If Sleeper changes the sentinel the
#: rows come back and the guard test says so, which is the correct failure direction --
#: admitting a placeholder is visible, silently dropping real players would not be.
PLACEHOLDER_NAME = ("Player", "Invalid")


def _admits_to_pool(info: dict, sleeper_points, match: dict) -> bool:
    """Does this player get a row in the draft pool at all? Owner-ruled 2026-09-07.

    Admit on ANY of five independent signals that this is a real, currently relevant
    football player. It is a UNION on purpose: each clause covers a case the others miss,
    and a player only has to be interesting once.

      1. A NON-ZERO PROJECTION UNDER THIS LEAGUE'S SCORING (sleeper_points). The zero guard
         in the caller has already collapsed a 0.0 to None, so reaching here non-None means
         a real measured number, not an empty stat line.
      2. A ROOKIE -- years_exp == 0, admitted unconditionally. Clauses 1 and 3 together
         still miss the case the owner named: a rookie cut to a practice squad has no NFL
         team listed and no projection, and in a dynasty league he is one of the most
         taxi-relevant players on the board. years_exp ABSENT fails this clause without
         being read as "veteran" either -- absence is not a value here any more than
         anywhere else; the other four clauses simply decide on their own.
      3. LISTED ON AN NFL TEAM. Measured against the captured universe: of the players
         carrying no 2026 projection at all, only 14.6% are on a team, and essentially
         every player with any non-zero projection is rostered -- so team membership and
         projection are largely non-overlapping evidence of the same thing, which is what
         makes the union worth taking.
      4. 2025 PRODUCTION. THIS CLAUSE IS THE RULE AND IS NOT YET IMPLEMENTED, deliberately
         and on the record: the owner ruled "measure first" on fetching last season's
         actuals, so this app holds no 2025 stat line to test against. It is written here
         rather than quietly dropped so the gap is a NAMED MISSING INPUT rather than a
         clause that evaporated between the decision and the code. When actuals land, this
         function is where they attach, and nothing else has to move.
      5. A VENDOR PUBLISHED A REAL NUMBER FOR HIM -- the OLD RULE, demoted from gate to
         clause. Retained so this change is purely WIDENING: every player admitted before
         is still admitted, and no existing replacement level moves because a player it was
         computed over vanished. This is the ONE clause a not-currently-playing status
         vetoes, for the reason given below.

    STATUS IS A FRESHNESS RULE, NOT A GATE. A NOT_CURRENTLY_PLAYING status used to remove a
    player in the caller, before any of the five clauses was tested. That ordering is the
    #180 defect one layer up: a gate standing in front of the evidence, settling the
    question on the strength of the staler fact. Measured against the captured universe, it
    was vetoing 304 players who carried a positive signal -- 199 rookies, 131 players listed
    on an NFL team, and 18 with a real non-zero projection under this league's own scoring,
    including a Philadelphia tight end projected for 32.92 points while marked Inactive.

    So the precedence now follows FRESHNESS, which is the only principled ordering available
    when two fields from the same feed contradict each other. Clauses 1-3 are read from the
    live Sleeper feed in the same fetch that produced the status, and a projection generated
    for the SEASON AHEAD is the more specific and more recent statement about whether this
    person is going to play football. They win. Clause 5 is a paid vendor's file, cut weeks
    earlier, and it loses -- otherwise a genuinely retired player would sit in the pool
    forever on the strength of a trade value nobody has revisited.

    THIS IS THE RE-ENTRY MECHANISM (owner's case: a retired player un-retires). Nothing here
    is a remembered exclusion. The pool is rebuilt from the live players_db on every board
    build, so the moment Sleeper puts a returning player back on a team -- or simply starts
    publishing a projection for him -- clause 1 or clause 3 fires and he is in, with no list
    to edit, no cache to bust and no code change. That is the whole point of expressing
    admission as a union over live fields instead of a maintained roster of who counts:
    the same property that lets a rookie appear mid-August lets a comeback appear mid-season.

    WHY THE OLD GATE HAD TO STOP BEING A GATE. It admitted a player only when a ranking
    vendor had both matched him and published a number, which made a paid third party's
    coverage decision the outer boundary of this app's player universe -- not a pricing
    limit, an EXISTENCE limit. Measured against the captured Sleeper universe, it dropped
    451-466 players who carried a real league-scored projection: Jordan Love (317.4),
    Aaron Rodgers (262.5), Javonte Williams (260.0), Keenan Allen (167.2), Cooper Kupp
    (149.1). Those are not obscure players; they are overwhelmingly players whose SITUATION
    CHANGED after the vendor file was cut, which is exactly the population a dynasty engine
    exists to have an opinion about. The vendor is a PRICING SOURCE now. A player it does
    not cover is admitted and simply carries no vendor price, and the absence contract
    already knows what to do with that: propagate None, never 0.0, and order him last.

    Note what this function deliberately does NOT do: it never looks at position. There is
    no K/DST/IDP special case here, and there must not be one -- a position with thin
    vendor coverage is admitted by the same five clauses as every other position.
    """
    # BEFORE every admission clause, including the unconditional rookie one: a placeholder is
    # not a player, and no signal about it can be evidence that it is (see PLACEHOLDER_NAME).
    if (info.get("first_name"), info.get("last_name")) == PLACEHOLDER_NAME:
        return False
    if sleeper_points is not None:
        return True
    # W4-01, RULED: A STALE `years_exp` GETS THE STALE-VENDOR TREATMENT. This was an
    # unconditional early return -- the same structure `#273` closed one clause above for
    # placeholders, where a row that merely LOOKED like a rookie walked past the check that
    # would have rejected it.
    #
    # `years_exp == 0` does NOT mean "this year's rookie class", which is what
    # ROOKIE_YEARS_EXP's own comment asserts. It means the feed carries no accrued-seasons
    # value, and Sleeper's historical rows for long-retired players carry exactly that.
    # Measured on the capture: 241 board rows were admitted ONLY by this clause -- no
    # projection, no team -- 96 carrying status Inactive, 15 aged 27 or older, topping out at
    # **Kurt Warner, age 47**, on the live board of a 12-team PPR dynasty league.
    #
    # THIS REVERSES `#193`'s RE-ENTRY CASE FOR THIS ONE CLAUSE, which is why it is an owner
    # ruling and not a repair. The freshness rule was not applied evenly: a retired running back
    # with `years_exp 11` and a vendor `trade_value` is REJECTED below, on the stated reasoning
    # that "without it losing here, a genuinely retired player would sit in the pool forever on
    # the strength of a trade value nobody has revisited" -- while a stale `years_exp` let one
    # sit there forever on a field nobody has revisited either. Ruled: same treatment.
    #
    # RE-ENTRY STILL WORKS, and does not need this clause. A player who un-retires gets signed,
    # which sets `team`, which the clause below admits on its own.
    #
    # WHAT THE CLAUSE IS FOR IS PRESERVED EXACTLY. Its documented purpose is the rookie cut to a
    # practice squad, who "has no NFL team listed and no projection, and in a dynasty league is
    # one of the most taxi-relevant players on the board". Practice Squad is deliberately NOT in
    # NOT_CURRENTLY_PLAYING -- see that tuple's own comment on why IR/PUP/PS describe a player a
    # team still holds -- so that population is untouched.
    #
    # MINIMAL BLAST RADIUS: the two clauses below are unchanged, so a rookie who is Inactive but
    # still carries a team is admitted by the `team` clause exactly as before. Only "rookie AND
    # not currently playing AND no team" changes. Measured: board 1065 -> 969, the 96 removed
    # rows all Inactive, the 145 rows still admitted by this clause all Active, max age 34.
    if (info.get("years_exp") == ROOKIE_YEARS_EXP
            and info.get("status") not in NOT_CURRENTLY_PLAYING):
        return True
    if info.get("team"):
        return True
    # Clause 4 (2025 production) belongs here. See the docstring: the input does not exist yet.
    if info.get("status") in NOT_CURRENTLY_PLAYING:
        return False
    return bool(match.get("matched")) and (
        match.get("trade_value") is not None or match.get("projection") is not None
    )


def _merge_across_eligibility(merger: DataMerger, name: str, eligible: set[str],
                              primary: Optional[str], team: Optional[str]) -> dict:
    """Resolve one player against the vendor table at ANY position he can actually be started
    at, not only the single bucket player_position() picks for grouping (#172).

    WHY THIS IS NOT "TRY UNTIL SOMETHING MATCHES". Every attempt is a full, unweakened
    merge_player call with every rejection rule live -- the club disagreement, the identity
    namespace, the offence-position rule (#196). Nothing is loosened. What widens is the
    QUESTION: for a player Sleeper says is eligible at DB and at WR, "is he the wide receiver
    in that row?" is a legitimate question about a real man, and asking only about his
    first-listed bucket answers a narrower one.

    Measured on the committed capture: 178 players in the fantasy universe carry more than one
    eligible position, 39 of them resolve to a vendor row, and exactly ONE gains a match he did
    not have -- Travis Hunter (JAX), whose fantasy_positions are ["DB", "WR"]. player_position
    takes the first, so the engine called him a defensive back and the coarse namespace
    rejection then correctly refused his wide receiver row: a season projection of 94 and a
    trade value of 8, discarded, on a two-way player nobody would accept an engine having no
    number for. The population is one because two-way players are close to nonexistent; the
    defect is that the engine could not REPRESENT one at all.

    THE PRIMARY IS TRIED FIRST AND WINS TIES, so every single-position player and every
    multi-position player whose own bucket already resolved is bit-identical to before. Only
    "the primary missed and another eligible position hit" is new.

    AMBIGUITY DECLINES, and this branch is built despite measuring zero. If two eligible
    positions resolve to two DIFFERENT canonical rows, at most one of them is this player and
    nothing here can say which, so the honest answer is no match -- the same rule
    _drop_contested_identities applies one layer down. Zero occurrences today is a measurement
    of this capture, not a property of the vendor's export, and a rule that silently took
    whichever position sorted first would be a coin flip presented as a resolution.
    """
    first = merger.merge_player(name, position=primary, team=team)
    others = sorted(p for p in (eligible or ()) if p and p != primary)
    if not others:
        return first
    found: dict = {}
    if first.get("matched"):
        found[first.get("match_canonical_key")] = first
    for position in others:
        got = merger.merge_player(name, position=position, team=team)
        if got.get("matched"):
            found.setdefault(got.get("match_canonical_key"), got)
    if len(found) > 1:
        # Reported as a miss with the count that produced it, so a reader can tell an
        # ambiguity decline from "nothing in the table looked like him at all".
        return {"matched": False, "match_path": None,
                "match_candidates": len(found), "match_verified": False}
    return next(iter(found.values())) if found else first


def _pool_position(primary: Optional[str], eligible: set[str], match: dict) -> Optional[str]:
    """Which position this player is VALUED at -- which must be the one his number was earned
    at (#172).

    The bucket is not cosmetic. It selects the replacement level the player's points are
    measured against, so a projection earned as a wide receiver and compared to a defensive
    back's replacement is the #166 defect in its purest form: a quantity crossing a layer
    without the companion that gives it meaning. Travis Hunter is the live case -- a season
    projection of 94 filed under DB would have made him the best defensive back in football
    by a distance, off a number that describes a receiver.

    So when the vendor row that priced him names a position he is genuinely eligible at, THAT
    is the bucket, because the price and the bucket then agree. Otherwise his primary, and if
    this league cannot start his primary at all, the first eligible slot it can -- sorted, so
    a player's bucket never depends on dict ordering.

    `eligible` has already been intersected with the league's usable positions by the caller,
    so every branch below returns something this league can actually start.
    """
    # ...and only when that row actually SUPPLIES one. The justification for taking the
    # vendor's label is that the price and the bucket then agree, so a row with no price has
    # nothing to make agree, and deferring to it anyway would move a player between positions
    # on a vendor's labelling preference alone. Measured: without this condition, five IDP
    # players (Ezeiruaku, Reese, Barnes, Bailey, Chaisson) moved DL -> LB -- the known
    # DL/LB vocabulary split, changing which replacement level they are measured against, on
    # the strength of a match that carried no number at all.
    priced = any(match.get(field) is not None
                 for field in ("trade_value", "projection", "proj_3yr"))
    matched = match.get("position") if match.get("matched") and priced else None
    if matched in eligible:
        return matched
    if primary in eligible:
        return primary
    return next(iter(sorted(eligible)), None)


def build_available_pool(
    merger: DataMerger,
    players_db: dict[str, dict],
    drafted_player_ids: set[str],
    usable_positions: set[str],
    sleeper_projections: Optional[dict[str, dict]] = None,
    scoring_settings: Optional[dict] = None,
    pool_scope: str = "all",
    sleeper_basis: str = SLEEPER_BASIS_WEEKLY,
) -> pd.DataFrame:
    """One row per undrafted, currently relevant football player -- joined from Sleeper's
    player_id-keyed database (drafts speak player_id, the ranking sources speak name) the
    same way player_universe.py already bridges the two elsewhere in this app.

    WHO GETS A ROW is _admits_to_pool's five-clause union; read that docstring first, it is
    the owner's ruling and the reason this function no longer stops at a vendor's coverage.
    WHAT A ROW IS WORTH is a separate question answered further down the pipe, and a row
    admitted with no price at all is legitimate: it carries None, never 0.0, and
    _derive_points_and_source orders it last. Those two questions used to be one question,
    and collapsing them let a paid vendor's roster decisions define this app's universe.

    A not-currently-playing status no longer removes a player before the evidence is read.
    It used to, and that ordering was the same defect as #180 one layer up: a gate placed in
    front of the facts, deciding on the strength of the staler one. See _admits_to_pool.

    The prior rule -- admit only on "a season points projection OR a trade value" -- survives
    as clause 5, so this widening removes nobody. That rule had itself already been widened
    once, from trade value alone, and the history is worth keeping because it is the same
    defect one layer in: measured at the time, the trade-value-only form was doing real
    damage at K/DEF:
      - Supply capped at 13 of 37 kickers and 13 of 32 defenses, with NO backfill: those
        13 were a permanent allowlist, so drafting them emptied the position to zero
        while real, projected players sat unused. A 12-team league where two managers
        take a second defense for bye/matchup coverage exhausts the position outright.
      - The admitted 13 were not the TOP 13 -- they were a vendor subset scattered
        through the field (Sleeper's K4 and DEF8 were both excluded while lower-projected
        players were admitted), so replacement level was computed on a distorted set and
        overstated the best K/DEF's VOR by ~45%.
    Widening the rule adds ZERO players at QB/RB/WR/TE (measured): Draft Sharks publishes
    a trade value for every offensive player it projects, so the two conditions are still
    equivalent there. The whole effect is confined to positions where points now arrive
    independently of a trade-value chart.

    sleeper_projections (player_id -> raw stat category -> projected value, from
    SleeperClient.get_weekly_projections) and scoring_settings (this league's real Sleeper
    scoring rules), when both given, are scored into sleeper_points via
    player_universe.score_projection -- NEVER a pre-computed point total handed over by an
    external site. That distinction matters here specifically: this app can then answer
    "this DB is projected for 7 sacks, and this league gives 8 points per sack" instead of
    blindly trusting someone else's number, which is what actually lets an unusual scoring
    rule (a big sack bonus, IDP tackle premiums, whatever this league's own settings say)
    change which players matter -- see compute_draft_board's docstring for where this feeds
    the VOR anchor for positions Draft Sharks doesn't project at all. THAT LINE SAID
    "(currently IDP)" until `#474`, which landed the vendor's own IDP season projection on
    438 of 438 rows; the positions left are kickers and defenses.

    pool_scope: "all" (default -- a startup/veteran draft, where a rookie who's already on
    an NFL roster is just as legitimately draftable as anyone else), "rookies_only" (this
    season's annual rookie draft), or "veterans_only" (a redraft/keeper league that excludes
    rookies entirely). Which players actually count as rookies comes from KeepTradeCut's own
    export (see _rookie_lookup) -- real source data, not a maintained list that goes stale
    every draft class. A player KTC doesn't cover at all is treated as "not a rookie" for
    veterans_only/all (the common case; excluding them by default would silently shrink the
    veteran pool for no real reason) and excluded from rookies_only (no positive evidence
    they belong there).

    No composite/cross-source lookup happens here -- an earlier version called
    composite_player_score per player to feed a market-corroboration adjustment that turned
    out to be both wrong (see module docstring) and, by a wide margin, this module's most
    expensive operation. Only merge_player's own (cheap) lookup remains.
    """
    rookie_by_key = _rookie_lookup(merger) if pool_scope in ("rookies_only", "veterans_only") else {}
    rows = []
    for player_id, info in players_db.items():
        if player_id in drafted_player_ids:
            continue
        # ELIGIBILITY, not the single grouping bucket (#172). player_position picks
        # fantasy_positions[0] for grouping, and filtering on that alone excludes a player
        # this league can actually start: Travis Hunter's list is ["DB", "WR"], so an
        # offence-only league dropped a wide receiver for being a defensive back. Measured on
        # the capture: 6 players in an offence-only league, 0 in a full IDP one.
        eligible = player_eligible_positions(info) & usable_positions
        if not eligible:
            continue
        primary = player_position(info)
        name = player_name(info, player_id)
        if pool_scope != "all":
            # The lookup is keyed on (name, position group) since #52 phase 1.2; passing the
            # bare name key again would miss every entry and silently empty a rookie draft.
            is_rookie = rookie_by_key.get(
                (name_key(normalize_name(name)), identity_namespace(primary)), False)
            if pool_scope == "rookies_only" and not is_rookie:
                continue
            if pool_scope == "veterans_only" and is_rookie:
                continue
        sleeper_points = None
        if sleeper_projections is not None and scoring_settings is not None:
            raw_stats = sleeper_projections.get(player_id)
            if raw_stats:
                scored = score_projection(raw_stats, scoring_settings)
                # THE ZERO GUARD, AND WHY IT STILL APPLIES TO BOTH BASES (#180).
                # Written for the weekly basis, where a 0 is indistinguishable from an empty or
                # stale stat line -- IDP had a known history of gaps. A SEASON SUM changes the
                # arithmetic but not the conclusion: the sum is taken over whatever weeks
                # answered, so a total of exactly 0.0 means every answering week scored zero
                # under this league's rules, which for a real fantasy-relevant player does not
                # happen and for an empty stat line happens every time. It remains far likelier
                # to be absence than a measurement, and the contract is that absence is not a
                # value. A player who genuinely projects to zero is therefore reported as
                # unpriced and ordered last, never as a measured 0.0 competing on the number
                # line -- the conservative direction, and the same one taken everywhere else.
                sleeper_points = scored if scored != 0 else None
                # THE AVAILABILITY HAIRCUT (#191). Sleeper projects a man on injured reserve
                # for a FULL SEASON -- measured on the capture, 20 of 23 IR players with a
                # games-played figure carry gp=16 and 3 carry gp=17, indistinguishable from
                # the healthy population. So the projection is a number for a season he will
                # not play, and the board ranked James Conner 32nd off one.
                #
                # Corrected HERE, at the input, rather than by growing a penalty downstream:
                # a wrong number penalised by a hand-set constant is still a wrong number, and
                # everything that reads projected_points directly (the board's own "who scores
                # most" column) would go on showing the full season.
                #
                # The factor comes from the NFL's own roster rules, never from fitting a
                # sample, and its BASIS travels with it -- see availability_factor.
                availability, availability_basis = player_availability_factor(
                    info.get("injury_status"), (raw_stats or {}).get("gp"))
                if sleeper_points is not None and availability != 1.0:
                    sleeper_points = round(sleeper_points * availability, 2)
        # PRICING FIRST, ADMISSION SECOND -- and they are no longer the same question (#193).
        # merge_player still runs for every candidate because a vendor price is worth having;
        # what changed is that failing to find one no longer removes the player.
        # NO_NFL_TEAM, not None, when Sleeper reports no club. The merger distinguishes "on no
        # roster" from "unspecified" and only the first is evidence of a different person; a
        # pool row always knows which it has, so it always says (#196).
        match = _merge_across_eligibility(merger, name, eligible, primary,
                                          info.get("team") or NO_NFL_TEAM)
        if not _admits_to_pool(info, sleeper_points, match):
            continue
        position = _pool_position(primary, eligible, match)
        rows.append({
            "player_id": player_id,
            "name": name,
            "position": position,
            "team": info.get("team"),
            "injury_status": info.get("injury_status"),
            "trade_value": match.get("trade_value"),
            "projection": match.get("projection"),
            "proj_3yr": match.get("proj_3yr"),
            "sleeper_points": sleeper_points,
            # The companion that makes sleeper_points readable. Never inferred downstream: a
            # season total and a weekly one are different quantities, and _derive_points_and_source
            # reads this to decide BOTH the scale factor and the precedence. None whenever
            # sleeper_points is None, so the pair is always consistent (#166's lesson: a
            # quantity must not cross a layer without the companion that gives it meaning).
            "sleeper_basis": (sleeper_basis if sleeper_points is not None else None),
            # WHY this player's points are what they are, carried beside them (#166/#191).
            # None whenever there are no points to explain, so the pair is always consistent.
            "availability_basis": (availability_basis if sleeper_points is not None else None),
            # Which committed file this row's projection actually came from -- not used for
            # anything about the player's VALUE, only so compute_draft_board can label bpa_source
            # honestly instead of assuming every non-live-sync "projection" came from Draft
            # Sharks (see KDST_SEEDED_SOURCE_FILES).
            "source_file": match.get("source_file"),
            # Which canonical row this player's numbers came from. Not a value, not displayed --
            # it exists so the pool can assert it never prices two different players off one
            # row (see the injectivity pass below), and so a caller can trace a pool row back
            # to the record it was joined from.
            "_canonical_key": match.get("match_canonical_key"),
            "_match_path": match.get("match_path"),
            "_match_verified": match.get("match_verified"),
        })
    if not rows:
        return pd.DataFrame(columns=[
            "player_id", "name", "position", "team", "injury_status", "trade_value",
            "projection", "proj_3yr", "sleeper_points", "sleeper_basis",
            "availability_basis", "source_file", "bpa",
            "_canonical_key", "_match_path", "_match_verified", "_contested_key",
        ])
    return _drop_contested_identities(
        pd.DataFrame(rows),
        drafted_identity_claims(merger, players_db, drafted_player_ids, usable_positions),
    )


#: Columns on a pool row that came from the VENDOR record the row was matched to, rather than
#: from the player's own live feed. These are exactly what a contested identity puts in doubt:
#: two people cannot both own one vendor row's numbers, but they each own their own projection.
VENDOR_DERIVED_COLUMNS = ("trade_value", "projection", "proj_3yr", "source_file")


def drafted_identity_claims(
    merger: DataMerger, players_db: dict[str, dict], drafted_player_ids, usable_positions=None,
) -> dict:
    """{canonical_key: {player_id, ...}} for players already OFF the board (#52 phase 7.1b).

    WHY A DRAFTED PLAYER STILL HAS TO BE COUNTED. A contested identity is two different people
    resolving onto ONE vendor record, and that is a fact about who they are -- it does not stop
    being true when one of them is selected. `_drop_contested_identities` counted claims among
    POOL rows only, and drafting removes a row from the pool, so the contest disappeared the
    moment either player was taken. Measured on the real capture, mid-draft:

        before any pick   Brian Robinson  tv=nan  key=None      both in the pool, guard fires
                          Bijan Robinson  tv=nan  key=None
        after Bijan goes  Brian Robinson  tv=99.0 key=(b robinson, RB)   alone in the pool
                          Bijan Robinson  tv=99.0 (on his roster)

    The one trade value that belongs to exactly one of them ends up claimed by BOTH, and the
    guard that exists to prevent precisely that reports nothing. Availability was deciding an
    identity question, which it cannot.

    Costed before it was added: resolving 300 drafted players is ~709ms against a ~9.1s pool
    build, 7.8%. Scoped to the usable-position universe when one is given, since a player no
    slot admits cannot contend for anything.
    """
    claims: dict = {}
    for player_id in drafted_player_ids or ():
        info = players_db.get(str(player_id))
        if not info:
            continue
        positions = set(info.get("fantasy_positions") or ())
        primary = player_position(info)
        if primary:
            positions.add(primary)
        if usable_positions is not None and not (positions & set(usable_positions)):
            continue
        match = _merge_across_eligibility(
            merger, player_name(info, str(player_id)), positions, primary,
            info.get("team") or NO_NFL_TEAM,
        )
        key = match.get("match_canonical_key")
        if isinstance(key, tuple):
            claims.setdefault(key, set()).add(str(player_id))
    return claims


def _drop_contested_identities(pool: pd.DataFrame, also_claimed: Optional[dict] = None) -> pd.DataFrame:
    """Two different players resolving onto ONE canonical record is a contested identity, and
    at least one of them is a misidentification. Nothing here can tell which, so neither may
    keep that record's numbers -- declining is the only honest outcome, the same rule this
    module applies everywhere else absence turns up.

    WHAT IS DECLINED IS THE BORROWED PRICE, NOT THE PLAYER (#196). This function used to drop
    both ROWS, and that was right when it was written: before #193 a player who lost his vendor
    match had no other source, so keeping his row meant keeping a row with nothing in it. The
    cost was accepted deliberately, because a phantom duplicate is not a local error -- it is a
    second copy of a real player's points at his position, so it moves that position's
    replacement RANK, a league-level quantity every player at that position is measured
    against. Measured then: +1 to +8 points of baseline error, cutting top-of-position VOR by
    2-5%, and unbounded in principle depending where in the curve the duplicate falls.

    That reasoning is unchanged and still enforced. What changed is that the player now has an
    independent price of his own: sleeper_points is scored per player from his own live
    projection under this league's rules, and owes nothing to the vendor. So the contested
    thing is precisely the vendor's fields, and nulling those achieves everything dropping the
    rows achieved -- no two players are priced off one record, so no phantom duplicate can move
    a replacement rank -- while costing nobody his existence.

    Worked case, and the reason this could not be fixed by a better key: Bijan Robinson and
    Brian Robinson are both running backs, both on Atlanta, and the vendor publishes ONE
    'B Robinson RB ATL' row between them. No name, position or team test can split that, and
    the old guard therefore deleted the RB1 in dynasty football from the board entirely. Now
    both keep their rows, Bijan prices off his own 405.2 and Brian off his own 89.4, and the
    one number neither can safely claim -- a trade value of 99 that belongs to exactly one of
    them -- is claimed by neither.

    A row left with no live projection AND no vendor fields is simply unpriced, which is a
    state the board already represents honestly (see NO_PRICEABLE_INPUT).
    """
    if pool.empty or "_canonical_key" not in pool.columns:
        return pool
    keyed = pool["_canonical_key"].map(lambda k: k if isinstance(k, tuple) else None)
    counts = keyed.value_counts()
    # A CLAIM FROM OFF THE BOARD COUNTS (#52 phase 7.1b). `also_claimed` carries the canonical
    # keys already taken by drafted players, so a pair that began contested stays contested
    # after one of them is selected -- see drafted_identity_claims for the measurement. Without
    # it the survivor is alone in the pool, the count falls to one, and he silently inherits the
    # record both of them were refused.
    off_board = also_claimed or {}
    contested = {k for k, n in counts.items() if n > 1}
    contested |= {k for k in counts.index
                  if isinstance(k, tuple) and off_board.get(k)}
    if not contested:
        return pool
    disputed = keyed.isin(contested)
    pool = pool.copy()
    for column in VENDOR_DERIVED_COLUMNS:
        if column in pool.columns:
            pool.loc[disputed, column] = None
    # The whole provenance of the match goes with it, not just the key. _match_path and
    # _match_verified are read TOGETHER by identity_basis, and leaving the path behind while
    # nulling the rest produced a row labelled "ambiguous" -- "automatic, several fit, the
    # first won" -- describing a match that no longer exists at all. That is the #166 defect
    # exactly: a companion outliving the quantity it explains. Measured before this line: 2
    # board rows (both Robinsons) carried identity_basis="ambiguous" with every vendor field
    # already None.
    # THE REFUSAL IS RECORDED, NOT ONLY PERFORMED (#52 phase 7.1b). `_canonical_key` is nulled
    # just below, which is right -- a key that no longer identifies anything must not travel --
    # but it left nothing downstream could read, and one consumer needs to: _team_roster_players
    # re-resolves each rostered player through the MERGER, where the contested price still sits,
    # so a player drafted out of a contested pair kept the very number the pool refused him.
    #
    # This is not #166's shape in reverse. That defect was a companion OUTLIVING its quantity --
    # a `_match_path` still saying "ambiguous" about a match that no longer existed. This column
    # says the opposite thing: it is the record of a refusal, and it exists so the refusal can
    # propagate rather than stopping at the frame it was made on.
    pool["_contested_key"] = keyed.where(disputed)
    pool.loc[disputed, "_canonical_key"] = None
    if "_match_path" in pool.columns:
        pool.loc[disputed, "_match_path"] = None
    if "_match_verified" in pool.columns:
        pool.loc[disputed, "_match_verified"] = False
    return pool.reset_index(drop=True)


def qb_startable_floor(merger: DataMerger) -> Optional[float]:
    """The absolute points threshold below which a QB no longer counts as startable --
    QB_STARTABLE_FLOOR_FRACTION x the QB_STARTABLE_ANCHOR_RANK-th best QB projection in the
    committed baseline (the FULL baseline, deliberately not the remaining draft pool: an
    anchor that drifted as elites were drafted would eventually slide the threshold below the
    cliff and start counting true backups as startable, the exact wrong direction). None when
    the baseline doesn't carry enough projected QBs to anchor against -- the honest "don't
    fabricate a threshold" default, which makes replacement_levels fall back to the
    starter-slot demand model unchanged."""
    proj = merger.projections
    if proj.empty:
        return None
    qb = proj[(proj["position"] == "QB") & proj["projection"].notna()]["projection"].astype(float)
    if len(qb) < QB_STARTABLE_ANCHOR_RANK:
        return None
    anchor = float(qb.nlargest(QB_STARTABLE_ANCHOR_RANK).iloc[-1])
    return QB_STARTABLE_FLOOR_FRACTION * anchor


def replacement_levels(
    pool: pd.DataFrame, value_col: str, roster_positions: list[str], num_teams: int,
    remaining_demand: Optional[dict[str, float]] = None,
    startable_floors: Optional[dict[str, float]] = None,
    #: #214/F3. An OUT-PARAMETER rather than a changed return type, so every existing caller is
    #: untouched and the one caller that wants to label its rows can ask. Positions added here
    #: had their demand rank fall past the end of the priced list.
    truncated_out: Optional[set] = None,
    #: #216. Who actually wins this league's flex slots, from fielded_flex_occupancy. Reaches
    #: only the DEFAULT (nobody-drafted) demand below; a caller supplying remaining_demand has
    #: already applied it there, and applying it twice would be two sources of one truth.
    flex_occupancy: Optional[dict[str, dict[str, int]]] = None,
    #: #30. Per position, the season total a WIRE-STREAMER would have been projected to get --
    #: see streaming_replacement_levels, which derives it. Applied RAISE-ONLY, after the rank
    #: math, because it answers a different question from `startable_floors`: that one changes
    #: WHICH PLAYER is replacement, this one says the free weekly alternative is worth more than
    #: any rostered player at this position and therefore sets the floor under the level itself.
    streaming_floors: Optional[dict[str, float]] = None,
) -> dict[str, float]:
    """Per position, this pool's value_col at the player sitting at replacement rank within
    the REMAINING pool. The rank target is remaining_starter_demand -- how many starting slots
    at that position are still unfilled ACROSS THE LEAGUE, summed per team. remaining_demand
    defaults to "nobody has drafted yet" (full league-wide slot capacity) when omitted, which
    is the right anchor for a caller that wants the pre-draft level rather than a live draft's
    state.

    DOMAIN. This is defined only while a position has at least one whole starting slot still
    unfilled. Below that -- remaining demand under 1, or no remaining player clearing a
    startability floor -- the position's key is OMITTED, and callers must read absence as
    "no starter-demand replacement exists here", never as zero and never as rank 1.

    That omission replaces a clamp, and the clamp was the defect. Ranks used to be floored at
    1, so "no starter slot creates demand here any more" and "one slot still needs filling"
    produced the identical rank and therefore the identical level -- and at rank 1 the level
    resolves to THE BEST PLAYER STILL ON THE BOARD, which asserts that the scarcest thing left
    at that position is the freely available alternative. That is backwards, and it put every
    remaining player at or below replacement by construction: measured on a real 12x20 board,
    pool-wide maximum VOR reached exactly 0.0 at pick 108 and stayed there for the remaining
    55% of the draft, taking bpa with it.

    An earlier docstring here described that collapse as correct ("drain a position past its
    real demand and the target collapses to 1 ... correctly driving everyone left there toward
    ~0 VOR"). It is not correct, and the same audit found the claim of dynamism overstated
    too: while demand stays positive and picks come off the TOP -- starter-filling picks --
    rank shrinkage and pool drain cancel exactly, so the level is algebraically identical to
    the static pre-draft one (measured: identical at 19 of 19 sample points for five of six
    positions across all 240 picks of a roster-sane draft).

    CORRECTED (#216): that cancellation holds ONLY for starter-filling picks, and the earlier
    wording here presented it as the whole behaviour. A BENCH pick at a position drains the
    pool without reducing any team's starter demand, so it moves the level. Measured on the
    real rulebook: the WR-TE level gap opens at 43.6 and WIDENS to 59.3 by round 11 on a seat
    that holds seven tight ends, and SHRINKS to -2.3 on a seat that hoards running backs
    instead -- the level is a fixed anchor while rosters fill from the top, and it moves in
    the hoarder's favour once they stop. The anchor has a domain (below) and a regime
    (starter-filling picks); this docstring used to state only the domain.

    Two further facts about this anchor that the fourth team-specific term (#216,
    displacement_adjustments) exists to correct, recorded here so nobody reads the level as a
    roster-relative price: (1) the rank is LEAGUE demand, so a player is priced against the
    league's free alternative even when the drafter's own slots at his position are already
    held by better players -- the league anchor credits him for a slot that roster cannot
    offer; (2) when the drafter's own unfilled slot is the LAST unfilled slot at a position,
    demand is 1.0 and rank 1 makes the replacement the best remaining player himself, so his
    VOR is exactly 0.00 -- "waiting costs nothing by starter demand" is what this model says,
    and it says it for as long as that slot stays open. The displacement term corrects (1); it
    does not correct (2), which is a property of the starter-demand model itself (the quantity
    that would price it is horizon_replacement's floor, observable-only by #48's ruling).

    An extra flat per-team "bench QB demand" term for superflex leagues was tried and reverted
    here (see git history) -- real Draft Sharks QB projections have a genuine CLIFF around
    rank ~27-30 (a low-end starter still projects ~250 points; the next real backup falls to
    ~30-100), not a smooth gradient, so any fixed extra-demand constant either landed short of
    real market behavior or overshot straight past that cliff into "replacement = a
    non-fantasy-relevant scrub," making an elite QB's VOR swing wildly for a tiny, arbitrary
    change in the constant (confirmed: 0.3 vs 0.4 extra demand moved Josh Allen from 7th to
    4th overall). That's exactly the kind of fragile, magic-number-hunting this app's own
    constants are supposed to avoid.

    startable_floors is the successor that DID survive that scrutiny: for a position it
    covers (currently only QB in a superflex league -- see qb_startable_floor and
    compute_draft_board's wiring), the replacement rank is the count of REMAINING players at
    that position projecting at or above an absolute startability threshold, instead of a
    demand headcount. Keying off the projection curve's own discontinuity is what makes it
    stable where the flat constant wasn't: measured directly against the committed baseline,
    every threshold across a 48-point-wide band identifies the identical boundary (see
    QB_STARTABLE_FLOOR_FRACTION's comment), because the count model's failure mode -- landing
    a rank on the far side of the cliff -- can't happen when the cliff itself defines the
    boundary. The dynamics stay correct for free: drafted startable QBs leave the remaining
    pool, the above-floor count shrinks, replacement rises, and VOR compresses toward 0 once
    the startable tier is exhausted -- the same collapse behavior the remaining-demand model
    has. Positions without a floor (everything else, and every position in a 1QB league)
    keep the remaining-demand model unchanged.

    Recomputed fresh every time this module is asked for a board, never cached across
    picks."""
    demand = (
        remaining_demand if remaining_demand is not None
        else {p: num_teams * starter_slot_counts(
                  roster_positions, flex_occupancy, num_teams).get(p, 0.0)
              for p in FANTASY_POSITIONS}
    )
    levels: dict[str, float] = {}
    # player_id tiebreaker + kind="stable" -- see compute_draft_board's own sort_values calls
    # for the full reasoning (input-order-independent tiebreaking among exact ties). Only
    # added when the column is actually present: this function is also called directly, in
    # tests, against minimal hand-built pools that carry only "position" and value_col --
    # narrower than the real pool compute_draft_board itself always passes.
    sort_cols = [value_col, "player_id"] if "player_id" in pool.columns else [value_col]
    sort_ascending = [False, True] if len(sort_cols) == 2 else [False]
    for position in FANTASY_POSITIONS:
        # ONLY ROWS THAT CARRY value_col. A replacement level is "the value of the player at
        # replacement rank", and a row with no value cannot be that player -- counting it
        # shifts the rank onto a neighbour, or onto absence itself, and then the level IS
        # absence and every price at the position collapses to unpriced.
        #
        # This was inert while a row could not reach the pool without a number: the old
        # admission gate guaranteed every row had one, so filtering changed nothing. The
        # admission widening (#193) breaks that guarantee on purpose -- a rookie or a rostered
        # player is admitted on evidence he is real, not on evidence someone priced him -- and
        # the trade_value branch went from 5 rows at LB, all valued, to 214 of which 5 are.
        # Measured: LB's trade_value replacement level went 0.0 -> nan, taking six genuinely
        # valued IDP rows unpriced with it. Restricting the population restores exactly the
        # pre-widening semantics ("the Nth best PRICED player at this position") rather than
        # inventing a new rule.
        at_pos = pool[(pool["position"] == position) & pool[value_col].notna()].sort_values(
            sort_cols, ascending=sort_ascending, kind="stable",
        )
        if at_pos.empty:
            continue
        floor = (startable_floors or {}).get(position)
        if floor is not None:
            # No remaining player clears the startability threshold -> there is no startable
            # replacement at this position, which is a different fact from "the best one left
            # is the replacement". Declining here closes the second, independent copy of the
            # >= 1 clamp that used to live on this branch.
            rank = int((at_pos[value_col] >= floor).sum()) or None
        else:
            rank = _remaining_demand_rank(position, demand)
        if rank is None:
            continue  # outside the domain -- see this function's docstring
        # #214/F3: the clamp is RECORDED, not removed. Removing it would change a live number
        # in a case that does not occur today; leaving it unrecorded is what let the board
        # present "the worst player anyone priced" as "live starter demand".
        idx = min(rank - 1, len(at_pos) - 1)
        if rank - 1 > len(at_pos) - 1 and truncated_out is not None:
            truncated_out.add(position)
        levels[position] = float(at_pos.iloc[idx][value_col])

    # #30, LAST and RAISE-ONLY. The streaming baseline is what a manager gets for free every
    # week without spending a pick, so it can only ever be a FLOOR under a replacement level --
    # never a reason to price a position as scarcer than the draft already says it is. A
    # position absent from `levels` stays absent: "no starter-demand replacement exists here"
    # is a different fact from "the wire is worth this much", and filling one with the other
    # would be inventing a domain this function just declined.
    for position, floor in (streaming_floors or {}).items():
        if position in levels and floor is not None and floor > levels[position]:
            levels[position] = float(floor)
    return levels


#: WHICH POSITIONS GET A STREAMING FLOOR. This is a SCOPE DECISION with measured evidence, not
#: a derived set and not a tuned one -- it is named here rather than buried in a call site so it
#: can be argued with (`#184`).
#:
#: K and DEF are in it because the streaming alternative is one a manager can actually EXECUTE:
#: you start exactly one, the wire is never exhausted (12 teams against 32 defenses and 52
#: kickers), and dropping last week's for this week's costs you nothing you were going to field.
#: Measured on 2024 realized outcomes, correcting their levels moved the first K/DST pick from
#: round 4 to round 12 and took the engine's seat from losing to winning.
#:
#: RB and WR are OUT, and that was measured rather than assumed. The naive form of this
#: hypothesis -- "apply the streaming baseline everywhere" -- was FALSIFIED: the weekly-max
#: premium came out larger for RB (+98) than for DEF (+31), which would push K/DST EARLIER, the
#: opposite of the defect. The reason is the winner's curse: a maximum over 160 noisy weekly
#: projections is mostly noise, and it is not realizable anyway, because the best wire receiver
#: is a different player every week and no manager churns the position that hard.
#:
#: QB IS AN OPEN QUESTION, deliberately left out. Streaming a quarterback is a real strategy in
#: a 1QB league, but nothing here has measured it, and adding a position to this set on the
#: strength of the argument rather than the measurement is exactly how the first K/DST repair
#: was brute-forced into shape and had to be unwound.
STREAMABLE_POSITIONS = ("K", "DEF")

#: The regular-season week numbers a streaming baseline is summed over. Derived from the
#: schedule, not chosen: a week with no published projection simply contributes nothing, which
#: is what `streaming_replacement_levels` relies on rather than assuming 18 answered.
STREAMING_WEEKS = range(1, 19)


def streaming_replacement_levels(
    weekly_projections: dict, scoring: dict, players_db: dict, positions,
    roster_positions: list[str], num_teams: int,
) -> dict[str, float]:
    """Per position, the season total a WIRE-STREAMER would have been PROJECTED to get (`#30`).

    THE QUESTION THIS ANSWERS, and why the ordinary replacement level answers a different one.
    `replacement_levels` prices a position against the (teams x slots)-th best player HELD ALL
    SEASON, which is the right alternative for a position you must roster to start. It is the
    wrong alternative for a position you can pick up off waivers every Tuesday: there the real
    alternative is the best free player THAT WEEK, and the season's worth of that is strictly
    larger than any single held player's, because it takes a maximum eighteen times instead of
    once.

    THE CONSTRUCTION. Wire = everyone outside the top (teams x slots) by season-sum projection,
    which is exactly what a draft removes. Each week, credit the streamer with the highest
    projection among the wire THAT WEEK, and sum. Every input is a league fact
    (`roster_positions`, `num_teams`) or a published projection. **No constant is selected**
    (`#56`).

    NO HINDSIGHT. Weekly projections are published before the games; nothing here reads an
    outcome. That is what makes the same derivation legitimate in a live draft and in a
    backtest -- the live board computes it from the season it is actually drafting.

    MEASURED WORTH, 2024 `12T_ppr_K_DEF` on realized outcomes: K 121.78 -> 164.50 and
    DEF 107.95 -> 146.05, which moved the first K/DST pick from round 4 to round 12 and took
    the engine's seat from losing to winning. See `evidence/kdst_streaming/`.

    A position with no wire left, or no week that answered, is OMITTED rather than given a
    number -- absence travels (`#187`).
    """
    if not weekly_projections:
        return {}
    weekly_points = {}
    for week in STREAMING_WEEKS:
        lines = weekly_projections.get(str(week)) or weekly_projections.get(week)
        if not lines:
            continue
        weekly_points[str(week)] = {pid: pu.score_projection(stats, scoring)
                                    for pid, stats in lines.items()}
    if not weekly_points:
        return {}

    season_total: dict[str, float] = {}
    for points in weekly_points.values():
        for pid, value in points.items():
            season_total[pid] = season_total.get(pid, 0.0) + value

    starters = starter_slot_counts(roster_positions, None, num_teams)
    out: dict[str, float] = {}
    for position in positions:
        demand = max(1, int(round(num_teams * starters.get(position, 0.0))))
        at_pos = sorted((pid for pid in season_total
                         if pu.player_position(players_db.get(pid) or {}) == position),
                        key=lambda p: -season_total[p])
        wire = set(at_pos[demand:])
        if not wire:
            continue
        total, weeks_seen = 0.0, 0
        for points in weekly_points.values():
            offers = [points[pid] for pid in wire if pid in points]
            if offers:
                total += max(offers)
                weeks_seen += 1
        if not weeks_seen:
            continue
        out[position] = round(total, 2)
    return out


# How far below a whole starting slot a demand may sit and still count as one whole slot.
# Not a tuning knob: remaining demand is a sum of integers and k/num_teams flex shares, so two
# genuinely different demands are at least 1/32 apart even in the largest league, while the
# float error accumulated across those terms is ~1e-15. Any value in that six-orders-of-
# magnitude gap gives the identical answer. See _remaining_demand_rank's own docstring for the
# measurement that made this necessary.
DEMAND_WHOLE_SLOT_TOLERANCE = 1e-9


def _remaining_demand_rank(
    position: str, remaining_demand: dict[str, float],
) -> Optional[int]:
    """How many players deep at `position` still carry unfilled starter demand -- the plain
    (non-startable-floor) half of replacement_levels' rank math, factored out so
    replacement_ranks() below reuses the identical rule rather than restating it.

    None, never 1, when less than one whole starting slot is still unfilled. A demand of 0.7
    is not a demand for one more player, and rounding it up to rank 1 is exactly the
    conflation this returns None to avoid -- see replacement_levels' own docstring.

    The comparison carries a tolerance because remaining_starter_demand accumulates flex
    SHARES -- 1/3 and 2/3 of a slot per team -- so a demand that is mathematically exactly one
    whole slot arrives one ULP below it. Written as the bare `demand < 1`, that put a real,
    unfilled starting slot OUTSIDE the domain. Measured on a real 12x20 mock: TE demand from
    round 11 onward is 0.9999999999999998, and by that point every other position's demand is
    genuinely 0 -- so replacement_levels returned an empty dict and the board could price
    nothing at all. 102 of that mock's 240 auto-drafted picks (42.5%) were made from a top row
    carrying no value, with rounds 11-20 decided entirely on the deterministic player_id
    tiebreak.

    The tolerance is DERIVED, not tuned. Demand is a sum of integers and k/num_teams shares, so
    two genuinely different demands differ by at least 1/num_teams: 0.083 in a 12-team league,
    no smaller than 1/32 = 0.031 in the largest league anyone fields. Accumulated double
    error over a few dozen such terms is ~1e-15. 1e-9 sits about six orders below the smallest
    real distinction and six above the largest plausible error, so every value in that gap
    gives identical answers.

    The `int(round(...))` below is deliberately untouched: its rounding boundary is a separate
    question with its own behaviour, and this repair changes only the domain gate."""
    demand = remaining_demand.get(position, 0.0)
    if demand < 1 - DEMAND_WHOLE_SLOT_TOLERANCE:
        return None
    return int(round(demand))


def replacement_ranks(
    roster_positions: list[str], num_teams: int,
    picks: Optional[list[dict]] = None, players_db: Optional[dict[str, dict]] = None,
) -> dict[str, Optional[int]]:
    """Per position, the same remaining-demand RANK replacement_levels resolves internally --
    exposed directly as an integer (not a value threshold against a scored pool), for callers
    that need "how many players deep at this position still carry real starter-relevant
    demand" without needing a scored pool at all. Used by pick_synthesis.narrow_candidates to
    give a position-filtered board view genuine positional depth instead of just its single
    best player (see that function's own docstring) -- the depth itself is real and
    league-aware (a thin position stays thin, a deep one stays deep, and it shrinks correctly
    as that position gets drafted out), it's simply the DISPLAY-facing sibling of the same
    number replacement_levels already uses for VOR.

    Deliberately does not include the QB startable-floor refinement (see qb_startable_floor/
    replacement_levels) -- that one only ever nudges VOR's own replacement anchor by a few
    ranks and needs an actual points-scored pool to evaluate against a threshold; the plain
    remaining-demand rank alone is already the same real, tested, per-league signal this
    module relies on everywhere else it doesn't apply.

    None for a position whose starter demand is exhausted -- the same domain
    replacement_levels declines on, reported the same way. A consumer that wants a display
    depth for such a position has to choose one deliberately (see
    pick_synthesis.position_view_depth); it cannot inherit "1" from a clamp that meant
    something else."""
    demand = remaining_starter_demand(roster_positions, num_teams, picks or [], players_db or {})
    return {
        position: _remaining_demand_rank(position, demand)
        for position in FANTASY_POSITIONS
    }


def drafted_counts_by_position(picks: list[dict], players_db: dict[str, dict]) -> dict[str, int]:
    """Public wrapper over _drafted_counts_by_position, for callers outside this module that
    want a plain league-wide per-position census of what has already been drafted.

    CORRECTION (two claims, both false, both from the same drift): this docstring previously
    said the counts were "the same … counts replacement_levels itself uses", and named
    pick_synthesis.narrow_candidates, "via replacement_ranks above", as the caller. Neither
    holds. Commit 05a4abb removed the drafted_counts parameter from replacement_levels
    entirely -- it prices replacement off remaining_starter_demand, not off a census -- and
    replacement_ranks reaches its numbers the same way, not through this wrapper. Nothing
    outside this module calls this function at all. The wrapper is
    kept (it is the intended public spelling of a private helper, and a test pins it to that
    helper exactly), but it is currently unconsumed, and this docstring now says so instead of
    asserting a consumer relationship the call graph does not contain -- the same honesty
    data_merger.parse_espn_idp_pdf already applies to itself."""
    return _drafted_counts_by_position(picks, players_db)


# -- draft-horizon consumption: what will still be here when the draft ENDS ---------------
#
# replacement_levels answers "what is this position worth over the guy at starter-demand rank
# RIGHT NOW". That prices replacement at draft day. It is the right question for a position
# you can only acquire by drafting, and the wrong one for a position whose replacement is
# still sitting there when the draft ends -- and the difference is measurable rather than
# rhetorical. Scored under one real league's settings, the best player still undrafted when
# the draft ends delivers 98% of a starting defense and 96% of a starting kicker, against 36%
# of a starting running back. Waiting costs 0.12 pts/week at DEF and 7.53 at RB.
#
# Nothing below knows what a kicker is. Every position goes through the identical arithmetic;
# the split above falls out of each position's own value decay, which is the point.

# HORIZON_UNDRAFTED_SLOTS WAS HERE AND IS DELETED (MANDATE 4 / `#126`). It held ("IR",) -- the
# slots a draft does not fill -- and `league_config.UNDRAFTED_SLOTS` holds the same one for the same
# reason. Measured before removing it: the two sets were equal and
# `draftable_slots_per_team(rp) == len(league_config.draftable_slots(rp))` on the same roster, so
# this was a reimplementation of that function around a second copy of its slot set.
#
# league_config had already done this once for the neighbouring pair -- its own comment records two
# names ("NON_STARTING_SLOTS" and "NON_PLAYING_SLOTS") holding identical sets, now one object with
# an alias. Same treatment, one module along.
# Ranks either side of the horizon to read the floor's error bar across. Sized to the scale
# of miss a real draft produces: a positional run moves consumption by roughly this much, so
# it asks "if this room drafts this position a little harder or softer than expected, how far
# does the floor actually move?" -- which is a question with a very different answer on a
# cliff than on a plateau.
HORIZON_SENSITIVITY_WINDOW = 6


def draftable_slots_per_team(roster_positions: list[str]) -> int:
    """How many roster slots a draft actually fills per team. TAXI counts (rookie picks land
    there); IR does not (nobody drafts onto injured reserve).

    MANDATE 4 / `#126`: this is `len(league_config.draftable_slots(...))` and now says so, rather
    than re-deriving it from a second copy of the slot set. The NAME stays because it says what the
    number is to this module's readers -- draft demand per team -- and because that is the question
    `#52` phase 0.7 found two answers to.
    """
    return len(lc.draftable_slots(roster_positions))


def _bench_appetite_rates(
    pool: pd.DataFrame, value_col: str, roster_positions: list[str], num_teams: int,
) -> tuple[dict[str, int], dict[str, float]]:
    """(league-wide demand per position, measured decay rate per MEASURABLE position).

    Split out so positional_bench_appetite and positional_bench_appetite_basis read the same
    numbers rather than each deriving them -- two computations of one quantity is the
    concept-duplication this module fights everywhere else.
    """
    slot_counts = starter_slot_counts(roster_positions)
    demands, rates = {}, {}
    for position in FANTASY_POSITIONS:
        demand = round(num_teams * slot_counts.get(position, 0))
        demands[position] = demand
        if demand < 1:
            continue
        values = sorted(
            pool.loc[pool["position"] == position, value_col].dropna().astype(float),
            reverse=True,
        )
        if len(values) < 2 * demand or values[demand - 1] <= 0:
            continue  # unmeasurable here; filled in from the mean rate by the caller
        rates[position] = max(0.0, 1.0 - values[2 * demand - 1] / values[demand - 1])
    return demands, rates


APPETITE_MEASURED = "measured"
APPETITE_IMPUTED = "imputed"
APPETITE_UNAVAILABLE = "unavailable"


def positional_bench_appetite_basis(
    pool: pd.DataFrame, value_col: str, roster_positions: list[str], num_teams: int,
) -> dict[str, str]:
    """Which of positional_bench_appetite's three outcomes each position actually got.

    The function returns a float for a MEASURED decay rate and a float for an IMPUTED one --
    the mean of whichever positions could be measured -- and those two are indistinguishable
    to every consumer. The imputation is a deliberate, documented missing-information rule
    ("no evidence this one decays differently from average"), and it is the right rule. But
    unlike time_horizon_adj's neutral 50th-percentile default, which resolves to roughly no
    opinion, an imputed appetite is a POSITIVE NUMBER that competes for bench capacity against
    the measured ones.

    Measured on a real 12-team 1QB draft: a position becomes unmeasurable as soon as its pool
    falls under 2x league demand, which happens to RB by round 3, to DEF by round 7, and to
    four of six positions by round 10. From round 16 nothing is measurable and the existing
    all-None path takes over correctly (#62). So the silent window is rounds 3-15 -- most of
    the draft -- and in its middle two measured positions donate their mean to four others.

    Adversarially bounded: truncating ONLY RB below 2x demand, every other curve identical,
    moved RB's appetite from 20.29 measured to 3.37 imputed (-83%) and its share of bench
    capacity from 63.5% to 22.5%. That is a constructed worst case, not a typical error, but it
    is the size of claim the number can carry with no marker on it.

    OBSERVABLE ONLY. Nothing here changes a value; it reports which kind of number a consumer
    is holding, the same job replacement_basis does for pricing.
    """
    demands, rates = _bench_appetite_rates(pool, value_col, roster_positions, num_teams)
    out: dict[str, str] = {}
    for position in FANTASY_POSITIONS:
        if demands.get(position, 0) < 1:
            out[position] = APPETITE_UNAVAILABLE      # league starts nobody here
        elif position in rates:
            out[position] = APPETITE_MEASURED
        elif rates:
            out[position] = APPETITE_IMPUTED
        else:
            out[position] = APPETITE_UNAVAILABLE      # nothing measurable anywhere -> None
    return out


def positional_bench_appetite(
    pool: pd.DataFrame, value_col: str, roster_positions: list[str], num_teams: int,
) -> dict[str, Optional[float]]:
    """Relative appetite for drafting DEPTH at each position, derived from that position's own
    value decay rather than from any belief about the position.

    The reasoning: a team benches a player because the drop from their starter to the next one
    available is worth owning. Where a position holds its value just past starter demand, its
    backup is nearly free later and stocking one buys little; where it falls away sharply, the
    backup is worth a pick. So appetite tracks how much value is LOST across the tier past
    starter demand -- (1 - retention) -- not how much is retained.

    KNOWN WRONG AT THE TAIL, deliberately left in place. Checked against a real completed
    12-team superflex dynasty startup: ~52 QBs actually went; this says 80.6. It reads a cliff
    as depth-hunger, so superflex QB -- demand 22, QB44 holding 8.5% of QB22 -- scores the
    highest appetite of any position despite having maybe 35 draftable players.

    A replacement was tried and REVERTED: appetite as the share of a position's own total value
    sitting past starter demand. It fixed QB almost exactly (52.3 vs 52) and broke K and DEF,
    which it drove from ~15 and ~14 consumed to ~25 each, because a FLAT position necessarily
    holds a large share of its value past starter demand. Fitting one position's number while
    inverting two others is overfitting, and the existing tests caught it. Whatever replaces
    this has to satisfy both ends -- cliff positions and flat ones -- and that needs more than
    one draft to derive honestly.

    This is a PRIOR either way: expected_positional_consumption hands control to observed picks
    as soon as the draft produces any, which is what limits the damage in a live draft.
    A position whose loaded pool can't reach 2x starter demand has no decay to read. It does
    NOT get 0.0 -- that would assert "this position is never benched", which is a claim, not
    an absence, and it hands that position's bench picks to whichever positions happened to
    load deeper (measured: a 40-deep RB pool zeroed RB and drove TE's consumption to 66 of
    180 picks). Nor does it get a number read off the bottom of the short list, which is the
    original K/DST defect. It gets the mean rate of the positions that COULD be measured --
    "no evidence this one decays differently from average" -- the same missing-information
    rule time_horizon_adj follows for an absent multi-year outlook.
    """
    demands, rates = _bench_appetite_rates(pool, value_col, roster_positions, num_teams)

    # NOTHING measurable is a different state from "measurably flat", and the difference is
    # the whole point of the mean-rate fallback above. With rates empty there is no mean to
    # fall back TO, and the previous 0.0 default asserted "no position is ever benched" --
    # precisely the claim-not-an-absence this function's own reasoning rules out. It fires in
    # exactly the regime that matters: measured, from round 16 on one real 12x20 board and
    # round 18 on two more, no position has 2x its starter demand still on the board.
    if not rates:
        return {
            position: (0.0 if demands[position] < 1 else None)
            for position in FANTASY_POSITIONS
        }

    mean_rate = sum(rates.values()) / len(rates)
    return {
        position: demands[position] * rates.get(position, mean_rate) if demands[position] >= 1 else 0.0
        for position in FANTASY_POSITIONS
    }


def estimated_bench_demand(
    pool: pd.DataFrame, value_col: str, roster_positions: list[str], num_teams: int,
    picks: list[dict], players_db: dict[str, dict],
) -> dict[str, Optional[float]]:
    """How many further picks at each position are expected to go to BENCH spots -- the
    INFERRED half of remaining consumption, and the only half that rests on a claim about how
    rooms draft rather than on what the league's own roster_positions require.

    Bounded above by what the draft can still spend: remaining_draft_capacity minus the
    starting slots still owed (remaining_starter_demand), split across positions by
    positional_bench_appetite. Both bounds are exact and both reach zero, so this reaches zero
    too once rosters fill -- unlike the share-of-remaining-picks model it replaces, which was
    strictly positive for any position ever drafted and therefore could not express "this
    position is finished".

    None, position by position, when there is no bench-appetite evidence to split by. An
    unknown split is not a zero split, and it is not a confident one either; a consumer must
    render it as absence (see horizon_replacement, which stops claiming a floor).

    NEVER REACHES VALUATION. Nothing on the replacement_levels / VOR / bpa path reads this,
    by design and by test -- see the module docstring on why a behavioural prior is allowed to
    inform the debate layer and not the anchor.

    This replaces expected_positional_consumption, which fused this inferred quantity with the
    exact starter half into a single number that was neither exact nor honest about its
    uncertainty. Callers that want the total now add the two halves themselves, and can see
    which one is missing when one is."""
    starter = remaining_starter_demand(roster_positions, num_teams, picks, players_db)
    capacity = remaining_draft_capacity(roster_positions, num_teams, picks)
    bench_capacity = max(capacity - sum(starter.values()), 0.0)

    appetite = positional_bench_appetite(pool, value_col, roster_positions, num_teams)
    # A single unknown makes the SHARE undefined for every position, not just its own: shares
    # are normalised against the total, and a total with a hole in it cannot be normalised
    # against. Reporting the rest as though the split were known would be the same
    # manufactured confidence at one remove.
    if any(value is None for value in appetite.values()):
        return {position: None for position in FANTASY_POSITIONS}

    total = sum(appetite.values())
    if total <= 0:
        # Every position measurably holds its value past starter demand, so no position's
        # decay argues for stocking depth there. A real measured zero, not an absent one.
        return {position: 0.0 for position in FANTASY_POSITIONS}
    return {
        position: bench_capacity * appetite[position] / total
        for position in FANTASY_POSITIONS
    }


def horizon_replacement(
    pool: pd.DataFrame, value_col: str, roster_positions: list[str], num_teams: int,
    picks: Optional[list[dict]] = None, players_db: Optional[dict[str, dict]] = None,
) -> dict[str, dict]:
    """Per position, the best player expected to be STILL UNDRAFTED when the draft ends.

    {position: {"rank", "value", "pool_depth", "certain"}} against the CURRENT (undrafted)
    pool: if this position is expected to lose `n` more players, the best one left is the
    (n+1)th best still on the board.

    `value` is None and `certain` is False when the horizon rank falls past the end of the
    loaded pool, and equally when there is no bench-demand evidence to place the rank with. That case is reported as unknown rather than answered with the worst player
    we happen to have loaded -- the whole reason K/DST were mispriced for so long is that a
    truncated source's last row got treated as though it were a real replacement level, and
    a floor read off the bottom of a short list would rebuild that same defect one layer up.
    Callers must treat value=None as "no opinion", never as zero.

    `sensitivity` is the error bar the floor is worth stating with: how far the floor moves
    across +/-HORIZON_SENSITIVITY_WINDOW ranks around it. A point estimate is only as good as
    the curve it sits on, and positions do not share a curve -- measured on real data, +/-6
    ranks moves DEF by 12 points and QB by 63, because QB falls off a cliff a few ranks past
    its horizon while DEF is flat all the way down. Consumption is exactly the quantity a
    positional run shifts by that much, so a floor sitting on a cliff edge is a far weaker
    claim than one sitting on a plateau, even though both are single numbers. Callers that
    render a floor should say so when sensitivity is large next to the quantity being claimed
    (see draft_board_ui._waiting_note).

    The flat positions this whole mechanism was built for are the ones it estimates best,
    which is not a coincidence: flatness is simultaneously what makes waiting cheap and what
    makes the cost of waiting precisely measurable.
    """
    picks = picks or []
    players_db = players_db or {}
    starter = remaining_starter_demand(roster_positions, num_teams, picks, players_db)
    bench = estimated_bench_demand(pool, value_col, roster_positions, num_teams, picks, players_db)

    out: dict[str, dict] = {}
    for position in FANTASY_POSITIONS:
        values = sorted(
            pool.loc[pool["position"] == position, value_col].dropna().astype(float),
            reverse=True,
        )
        # The exact half alone is a LOWER BOUND on how many more will go: those starting slots
        # have to be filled, and bench picks land on top of them. rank is reported from that
        # bound because it is real information, but a floor read off a lower bound would be a
        # point estimate resting on a number we do not have, so `value` is withheld and
        # `certain` says so. Absent bench evidence used to resolve to still_to_go = 0, rank 1
        # and certain=True -- "this position is finished, and here is a confident floor",
        # neither of which was earned.
        bench_here = bench.get(position)
        still_to_go = starter.get(position, 0.0) + (bench_here or 0.0)
        rank = int(round(still_to_go)) + 1
        certain = bench_here is not None and 1 <= rank <= len(values)
        sensitivity = None
        if certain and values:
            window = HORIZON_SENSITIVITY_WINDOW
            high = values[max(rank - window, 1) - 1]
            low = values[min(rank + window, len(values)) - 1]
            sensitivity = round(high - low, 2)
        out[position] = {
            "rank": rank,
            "value": values[rank - 1] if certain else None,
            "pool_depth": len(values),
            "certain": certain,
            "sensitivity": sensitivity,
        }
    return out


def _team_starters_filled(
    picks: list[dict], players_db: dict[str, dict], roster_id, roster_positions: list[str],
) -> dict[str, int]:
    """Which of THIS roster's own starting slots its picks occupy, by slot label -- the solved
    count, so a DL/LB dual is credited to the one slot he actually fills rather than to his
    primary label (mandate 2.6).

    One roster's row out of team_slots_filled -- the same assignment remaining_starter_demand
    solves for every team, deliberately not a second implementation of "what has this team
    covered". LABELS, not positions: the keys include this league's flex labels, because a flex
    appearance a roster has filled is a filled slot and need_bonus has to see it as one.

    IT USED TO BE A RAW PICK COUNT, and it defended that on the grounds that bench-vs-starter
    "isn't distinguishable mid-draft (nothing's been assigned to a lineup slot yet)". The
    distinction being made is not about a real lineup being fielded; it is about which slots this
    roster's holdings could cover, which is answerable at any point in a draft and is the question
    need_bonus was already asking with `max(dedicated - filled, 0)`."""
    return dict(team_slots_filled(picks, players_db, roster_positions).get(str(roster_id), {}))


def _team_roster_players(
    picks: list[dict], players_db: dict[str, dict], roster_id, merger: DataMerger,
    contested_keys: frozenset = frozenset(),
    unpriced: Optional[list] = None,
) -> list[dict]:
    """This roster's own drafted players as lineup_optimizer rows ({"id","value","eligible"})
    -- what eligibility_bonus needs to solve "best lineup with/without this candidate" for a
    REAL roster, not a hypothetical one. Value here is Draft Sharks' own trade_value (already
    a 0-100, scarcity-adjusted scale -- see data_merger.py's merge_player docstring), not bpa/
    VOR: bpa only exists for the currently AVAILABLE pool this call is scoring, and a roster's
    already-drafted players aren't in it. trade_value is real source data this module already
    trusts elsewhere (the IDP fallback VOR path), not a new number invented for this purpose --
    and using it for both the roster and the pool candidate (see compute_draft_board) keeps
    the assignment problem's units consistent on both sides."""
    players = []
    for pick in picks:
        if str(pick.get("roster_id")) != str(roster_id):
            continue
        player_id = str(pick.get("player_id"))
        info = players_db.get(player_id)
        if not info:
            continue
        name = player_name(info, player_id)
        # #214/F5: THE SAME RESOLUTION THE POOL USED. This called merge_player directly --
        # primary bucket only, and `team=None` where the pool says NO_NFL_TEAM -- so the two
        # layers could disagree about whether a player is priceable AT ALL. Measured on the
        # capture: 3 of 181 dual-eligible players diverged, Travis Hunter (DB/WR) among them.
        # The pool prices him; this path did not, so once he was DRAFTED he vanished from his
        # own roster's eligibility_bonus and depth_exposure -- the roster solved against a
        # team one player emptier than it really was. #172 repaired the pool side and stopped
        # there, which is the pattern rather than the incident.
        #
        # The two players who move the OTHER way (the roster priced them, the pool declined)
        # lose their roster price here, and that is the point: a player the pool will not
        # price is one this engine has decided it cannot identify, and the roster does not get
        # a second, looser opinion about who he is.
        match = _merge_across_eligibility(
            merger, name,
            set(info.get("fantasy_positions") or ([player_position(info)]
                                                  if player_position(info) else [])),
            player_position(info),
            info.get("team") or NO_NFL_TEAM,
        )
        value = match.get("trade_value")
        # A PRICE THE POOL REFUSED IS REFUSED HERE TOO (#52 phase 7.1b). The paragraph above
        # already states the principle -- "the roster does not get a second, looser opinion
        # about who he is" -- and this is the case where it was stated and not enforced. The
        # contested-identity guard withholds the one trade value two same-named, same-position
        # players cannot both claim; it withholds it from the POOL, and this path went back to
        # the merger and got it. Measured on the real capture: Bijan Robinson, drafted out of a
        # contested pair, carried 99.0 into his own roster's lineup solve while the board showed
        # Brian nothing. He falls through to the unpriced branch below, which is the branch that
        # already knows how to hold a slot without claiming a value.
        if isinstance(match.get("match_canonical_key"), tuple) \
                and match["match_canonical_key"] in contested_keys:
            value = None
        if value is None:
            # He is on the roster and he occupies a slot; we simply cannot PRICE him. Those
            # are different facts, and dropping him conflates them -- the lineup CONSTRAINT
            # goes out with the missing value, so eligibility_bonus solves against a roster
            # one player emptier than it really is.
            #
            # ATTEMPTED AND REVERTED: admitting him at value 0.0. It reads like the right
            # separation -- no value claimed, slot still held -- and it does not work.
            # optimize_lineup maximises total value, so a zero-value player is always the
            # first benched and never holds a slot against contention, which is the only
            # regime where occupancy matters. Measured: a dual DL/LB candidate's
            # eligibility_bonus was 25.0 with him dropped and 25.0 with him at 0.0, and the
            # roster-only lineup value was 58.0 either way. Behaviourally identical to
            # dropping him, so it would have bought nothing but false confidence.
            #
            # Converting his projection into trade_value units is the other tempting repair
            # and is worse: that is precisely the scale contamination ELIGIBILITY_BONUS_MAX
            # exists to prevent (mean |bpa - trade_value| = 11.7, max divergence 63.0).
            #
            # A real repair has to model occupancy INDEPENDENTLY of value, which means
            # lineup_optimizer, not here. Two viable shapes, neither chosen yet:
            #   (a) pre-occupied slots -- remove the slot he holds from the assignment rather
            #       than adding him as a player. Expresses the constraint exactly and invents
            #       no value, but needs a rule for which slot a dual-eligible player holds.
            #   (b) decline to answer -- when the roster contains a player who cannot be
            #       priced, eligibility_bonus has no honest marginal to report, so return no
            #       opinion instead of a confidently wrong number. Matches the
            #       missing-information rule this engine follows everywhere else.
            #
            # Exposure if left as-is: 339 of 415 IDP rows in the baseline carry no trade
            # value, and IDP has no offline projections at all, so a live Sleeper feed sends
            # most of an IDP pool down this path. DL/LB dual listings are graded on the same
            # rubric, so flexibility is the ONLY thing that dual listing conveys -- and it is
            # exactly what gets discarded. Pinned by ProjectionOnlyRosterVisibilityTests.
            #
            # MANDATE 3.4: HE LEAVES A RECORD NOW. The repair above is still unchosen, but the
            # CONSEQUENCE no longer travels silently -- `unpriced` collects the eligibility of
            # every man dropped here, and depth_exposure stamps EXPOSURE_ROSTER_PARTIAL on any
            # position he could have covered, exactly as _team_roster_points_players already does
            # for displacement. An out-parameter rather than a second return value, the same shape
            # `data_merger.load_all` uses for `skipped` (MANDATE 2.4), because this function has
            # callers that want only the players and a changed return shape would touch all of
            # them. Measured over a complete 216-pick HEAVY_IDP draft: 48 of 216 rostered players
            # are dropped here, every one of them IDP (DL 10, LB 18, DB 20).
            if unpriced is not None:
                # Asked of ELIGIBILITY, not the primary bucket (`#172`): a dual DL/LB man could
                # have covered a slot at either, so both positions' answers describe a roster
                # missing him.
                unpriced.append(set(player_eligible_positions(info)))
            continue
        players.append({"id": player_id, "value": float(value), "eligible": player_eligible_positions(info)})
    return players


def _confidence(bpa_source: str) -> Optional[float]:
    """0-100: how much to trust this player's value, separate from the value itself -- a
    direct encoding of which anchor actually produced bpa (see CONFIDENCE_BY_SOURCE and the
    module docstring on why this no longer calls composite_player_score).

    None, not a number, when the source is NO_PRICEABLE_INPUT: confidence grades a value, and
    grading a value that was never produced is the absence contract broken at the exact point
    a person reads it (the #187 shape). An UNRECOGNISED source still falls back to the lowest
    real tier rather than to None -- that is a different situation ("a source this function
    has not been taught about") and must not be quietly reported as "nothing was measured"."""
    if bpa_source == NO_PRICEABLE_INPUT:
        return None
    return CONFIDENCE_BY_SOURCE.get(bpa_source) or 35.0


def upside_score(row: pd.Series) -> dict:
    """Late-round scoring: growth trajectory (Draft Sharks' own proj_3yr outlook exceeding
    this season's, a number Draft Sharks already computes -- not an invented one) is the
    value driver. Cross-source disagreement is surfaced as confidence, a SEPARATE number,
    not added to the score -- an earlier version of this module added raw variance directly
    to the upside score, which rewards "we don't know" exactly as if it were "this player
    has tremendous upside." Those are different claims; only growth trajectory backs the
    second one. Deliberately does NOT use floor/ceiling data -- this app's Dynasty Rankings
    baseline has no such column (only Free Agent Finder does, which doesn't cover a full
    draft pool) -- see module docstring for why this proxy was chosen instead."""
    bpa = row.get("bpa") or 0.0
    growth = 0.0
    season_pct = row.get("_season_proj_pct")
    proj3yr_pct = row.get("_proj3yr_pct")
    # _has_3yr, exactly as time_horizon_adj gates on it -- the two are the only readers of
    # this percentile pair and they must agree on what an absent 3yr outlook means. Without
    # it, a row with real points and no proj_3yr keeps the neutral 50.0 default on the 3yr
    # side while the season side is a real (and, for such a row, usually LOW) percentile, so
    # this subtraction returns 50 - season_pct: a growth signal manufactured entirely out of
    # the missing half, and one that is LARGEST for the worst-projected player.
    #
    # Measured on a real 20-round board before this guard: mean growth 24.22 for K and 20.11
    # for DEF -- neither of which has a 3yr outlook from any committed source -- against
    # 0.57-1.63 for every position that carries both numbers. Because bpa collapses to 0.00
    # board-wide once positional demand is exhausted (every position, not just offense),
    # growth becomes the SOLE ranking term at that point, and the artifact took over the
    # board outright: rounds 16 and 17 of a 12x20 draft went 100% K/DEF, and the 22-point
    # kicker sitting last in the remaining pool ranked first overall.
    #
    # time_horizon_adj already had this guard (see its own comment for the +6.5 average it
    # was measured to remove). This function reads the same two columns and did not, which
    # is the entire defect -- the trigger arrived when K and DST moved onto league-scored
    # Sleeper projections, which publish points but no multi-year outlook.
    if row.get("_has_3yr", False) and season_pct is not None and proj3yr_pct is not None:
        growth = max(0.0, proj3yr_pct - season_pct)
    # ONE PERCENTILE PAIR, ONE CONVERSION RATE (#52 phase 5; completed at D4).
    #
    # `growth` is a difference of two percentiles -- 0 to 100 -- and `bpa` is raw projected
    # points, whose span on the owner's league is 446. This line added the former to the latter
    # at 0.5 per percentile point and UNCLAMPED, so the growth term could move a candidate by up
    # to 50 points. `time_horizon_adj` reads THE SAME TWO COLUMNS (`_season_proj_pct` and
    # `_proj3yr_pct`) and clamps their contribution to TIME_HORIZON_CLAMP, +/-10.
    #
    # THE FIRST REPAIR TOOK THE BOUND AND LEFT THE SLOPE, and its own comment shows it knew the
    # argument covered both: "not invented here -- it is the rate this engine already applies to
    # this exact quantity." It then kept converting at 0.5 against time_horizon_adj's
    # TIME_HORIZON_SLOPE of 0.20, so one input pair still had two conversion rates 2.5x apart --
    # `#126` with the clamp bolted on, and the remaining half of what `#184` asked for.
    #
    # DERIVED, NOT CHOSEN (`#56`). The rate is not calibrated here and no new number is
    # introduced: growth is converted at the slope this engine already applies to this exact
    # percentile gap. That is the whole of the change, and it is what makes `#184`'s
    # "percentile-to-points conversion" answerable without a calibration campaign.
    #
    # WHY NOT PRICE IT AT ZERO, which is what D4(c) ruled and what this deliberately does not do.
    # (c) rested on my own claim that the term was never decisive, measured at "5 of 672 picks".
    # That figure is real but is about mode="auto", which enters upside scoring on 672 of 9336
    # battery picks and mostly on players carrying no 3yr outlook at all. In EXPLICIT upside mode
    # -- what a person gets when they choose it -- growth is positive on 37.9% of 4584 rows and
    # CHANGES THE TOP-1 PICK on 5 of 39 boards across three league shapes, rounds 10-22. So (c)
    # would have removed working behaviour on the strength of a measurement about a different
    # population. Adopting the slope instead moves the pick on 2 of those 39 boards: the
    # conversion becomes derived, and the term keeps doing the work it demonstrably does.
    growth_points = max(TIME_HORIZON_CLAMP[0],
                        min(TIME_HORIZON_SLOPE * growth, TIME_HORIZON_CLAMP[1]))
    value = round(bpa + growth_points, 2)
    return {"final_score": value, "growth_signal": round(growth, 1), "confidence": _confidence(row.get("bpa_source"))}


def _scale_vor_to_bpa(vor: pd.Series) -> pd.Series:
    """bpa IS vor: real projected points above this position's replacement level. No
    reference, no rescale, no clip.

    It used to be `clip(vor / max(vor) * 100, 0, 100)`, and both halves of that were defects.

    THE UNIT MOVED. The reference was the largest VOR in the LIVE pool, so it shrank as the
    pool drained -- 97 -> 72 -> 27 -> 16 -> 1 -> 0 across a real 12x20 draft. Decomposing
    every player's bpa change into "his own value moved" and "the ruler moved under him", the
    ruler carried 94.6% of ALL bpa movement. Isaiah Likely, 186 projected points in every
    single round, read 0.0 -> 50.0 -> 61.5 -> 88.9 -> 0.0. bpa is a player property, and a
    player property may not move because a DIFFERENT player was drafted.

    THE MEASUREMENT WAS DESTROYED. Clipping at 0 flattened every below-replacement player into
    the same value as a genuine boundary zero and a degenerate anchor: 141 distinguishable
    states became 20 at round 4, and 95%+ of all zeros board-wide were real, measured negative
    VOR. A signed measurement is evidence; a floor is an assertion that the evidence does not
    exist.

    Why removing the scale rather than choosing a better reference: any max is a property of
    ONE row (the invariant that forbids it), and measured across every consumer, none requires
    bpa <= 100 while five read magnitude and need a stable unit. A bounded range is a
    presentation concern, so the underlying quantity keeps its own unit -- real points, which
    is what production margin and VOR already speak and what makes the number checkable
    against a projection by hand.

    NaN still passes through untouched. "His position has no replacement level" (see
    replacement_levels' domain) is a different statement from "he is below it", and collapsing
    the two is what let an absent anchor read as a confident zero."""
    return vor.astype(float)


#: WHAT THE BOARD HANDS BACK, named once (#126, #52 phase 6.3). These were two inline lists at
#: the two return sites, and "the columns the board emits" is a real vocabulary with real
#: consumers: the absence contract ranges over exactly this set, and was once enforced over a
#: hand-picked subset of it while the set grew. invariant_registry counts it, so a column added
#: here announces itself instead of silently widening a claim.
BALANCED_BOARD_COLUMNS = [
    "player_id", "name", "position", "team", "injury_status", "bpa", "bpa_source",
    "growth_signal", "universal_value", "confidence", "final_score", "mode",
    "projected_points", "horizon_floor", "horizon_sensitivity", "waiting_cost",
    "replacement_basis", "horizon_basis", "identity_basis", "availability_basis",
    # #112: the KIND of absence travels with the row, on BOTH serializations. A
    # companion that reaches only the balanced board would be exactly the #174 defect
    # (the number crossed the boundary, its basis did not).
    "absence_kind",
    "fills_required_slot",
    # The second backstop's flag, on BOTH serializations for the same reason absence_kind is:
    # a companion that reaches only one board is the #174 defect (the number crossed the
    # boundary, its basis did not). See unfieldable_last.
    "cannot_be_fielded",
    # #35, on BOTH serializations for that same reason. `replacement_basis` says which authority
    # SELECTED this row's level; this says whether the level was then capped at the best player
    # left at the position (cap_levels_at_best_remaining). Two facts, two fields -- the first
    # attempt overwrote the basis and made `predraft_anchor` unreachable, which is the #112 shape.
    "replacement_level_capped",
]

UPSIDE_BOARD_COLUMNS = [
    "player_id", "name", "position", "team", "injury_status", "bpa", "bpa_source",
    "time_horizon_adj", "risk_adj", "risk_basis", "universal_value",
    "need_bonus", "depth_exposure", "depth_basis",
    "displacement_adj", "displacement_basis",
    "confidence", "final_score", "mode", "projected_points",
    "horizon_floor", "horizon_sensitivity", "waiting_cost", "replacement_basis",
    "horizon_basis", "identity_basis", "availability_basis", "absence_kind",
    "fills_required_slot", "cannot_be_fielded",
    # #35. On this list too -- see the note beside it in BALANCED_BOARD_COLUMNS. Worth knowing
    # while reading either list: the two NAMES are inverted relative to the branches that use
    # them (the upside branch returns BALANCED_BOARD_COLUMNS and the balanced path returns this
    # one), which is pre-existing and is exactly why "on BOTH serializations" is the rule rather
    # than "on the one this change affects".
    "replacement_level_capped",
]


def board_emitted_columns() -> set:
    """Every column a caller can see on a board, in either mode."""
    return set(BALANCED_BOARD_COLUMNS) | set(UPSIDE_BOARD_COLUMNS)


def _records_with_normalized_nan(df: pd.DataFrame, *columns: str) -> list[dict]:
    """.to_dict("records") with missing values normalized to real None -- pandas leaves a
    missing float as NaN (a non-None float, `nan is not None`) and a missing entry in a `str`
    column as pd.NA, neither of which is the "missing" convention every consumer of this board
    (pick_synthesis.py, the Draft Room UI) actually expects. Fixed here, once, at the source,
    rather than every downstream caller re-guarding on its own.

    EVERY COLUMN, NOT A NAMED LIST (#126, repaired in #52 phase 6). This took `*columns` and
    normalized only those, and the two callers between them selected 29 columns while naming 11.
    `identity_basis` was one of the eighteen left out: it returns a real None for a row whose
    provenance was never recorded -- deliberately, as its own docstring insists -- and the
    column then handed that None back as `nan`, so the FOURTH state arrived downstream as a
    float. Measured on the committed baseline: 6 of 160 board rows. `displacement_adj` and
    `time_horizon_adj` were left out the same way.

    A hand-list of "the columns that can be absent" is a second, quieter claim about which
    quantities are optional, maintained by hand and consulted by nobody -- and every quantity
    added since has been added to the selection and forgotten here. Absence is a property of
    the VALUE, so it is read off the value. `columns` is still accepted and still narrows, for
    a caller that wants it; no caller does.
    """
    records = df.to_dict("records")
    for record in records:
        for column in (columns or record.keys()):
            value = record.get(column)
            # pd.isna over a list/array/dict cell returns an array, whose truth is ambiguous.
            # Those are never absent anyway -- a container that exists is a value.
            if isinstance(value, (list, tuple, set, dict, pd.Series)) or hasattr(value, "shape"):
                continue
            if pd.isna(value):
                record[column] = None
    return records


def _attach_waiting_cost(
    scored: pd.DataFrame, pool: pd.DataFrame, roster_positions: list[str], num_teams: int,
    picks: list[dict], players_db: dict[str, dict],
) -> None:
    """Attach horizon_floor and waiting_cost to a scored board, in place.

    waiting_cost = this player's own projected points MINUS the points of the best player at
    his position expected to still be undrafted when the draft ends (see horizon_replacement).
    It answers "what does deferring this position actually cost me", in season points, on the
    same footing for every position.

    OBSERVABLE ONLY. Nothing here feeds universal_value, team_acquisition_value, bpa, or
    necessity -- team_acquisition_value is computed and rounded before this runs and is
    byte-identical with these columns present or absent. That separation is deliberate: the
    raw quantity gets to be measured and argued with before it is allowed to move a decision.

    None (not zero) when horizon_replacement has no confident floor for that position. A
    position whose loaded pool ends before the horizon has an UNKNOWN waiting cost, and zero
    would read as "waiting is free" -- the most dangerous possible wrong answer here.
    """
    horizon = horizon_replacement(pool, "_points", roster_positions, num_teams, picks, players_db)
    floors = {position: data["value"] for position, data in horizon.items()}
    scored["horizon_floor"] = scored["position"].map(floors)
    scored["horizon_sensitivity"] = scored["position"].map(
        {position: data["sensitivity"] for position, data in horizon.items()}
    )
    # Which KIND of bench-appetite number placed this floor. A measured decay rate and an
    # imputed one (the mean of whatever could be measured) are the same type and the same
    # magnitude order, so without this a consumer cannot tell an estimate from an assumption --
    # and the assumption covers most of a real draft (see positional_bench_appetite_basis).
    #
    # #166: CONDITIONED ON THE FLOOR EXISTING, because a basis explains how a number was
    # PLACED and cannot speak where nothing was placed. positional_bench_appetite_basis and
    # horizon_replacement are different functions with different coverage: the first asks "could
    # this position's decay rate be measured" (IDP: no, so impute from the offensive mean), the
    # second asks "is there a horizon floor here at all" (IDP: no value whatsoever). Attaching
    # the first as an explanation of the second's output let the label outlive the number.
    #
    # Measured on HEAVY_IDP and LIGHT_IDP opening boards: 76 of 340 rows (LB 29, DL 24, DB 23)
    # carried "imputed" beside horizon_floor=None and waiting_cost=None -- and draft_board_ui
    # renders "That floor is an estimate: ... the average of the positions that still can be
    # measured is assumed for it" on exactly that value, describing the production of a number
    # that was never produced. Zero of the 76 carried APPETITE_UNAVAILABLE, which already
    # existed and is precisely the honest answer.
    #
    # Invisible in every offensive-only format, where all 264 rows are measured AND floored, so
    # the pairing holds vacuously. It takes an IDP board to make the two coverage domains
    # diverge -- which is why test_draft_horizon, having no IDP arm, never saw it.
    _appetite = positional_bench_appetite_basis(pool, "_points", roster_positions, num_teams)
    scored["horizon_basis"] = scored["position"].map(
        lambda position: (_appetite.get(position, APPETITE_UNAVAILABLE)
                          if floors.get(position) is not None else APPETITE_UNAVAILABLE)
    )
    scored["waiting_cost"] = (
        scored["projected_points"].astype(float) - scored["horizon_floor"].astype(float)
    ).round(2)


def _derive_points_and_source(pool: pd.DataFrame) -> pd.Series:
    """Fill _points and bpa_source on a pool frame; returns the has_proj mask.

    Extracted verbatim from compute_draft_board so the pre-draft replacement anchor below can
    build an IDENTICALLY derived frame instead of a second, drifting copy of this logic --
    two representations of one concept is exactly the defect class this module already fights.
    """
    pool["_points"] = pool["projection"].astype(float)
    pool["bpa_source"] = "points_vor_draftsharks"
    # Correct the default for rows whose "projection" didn't come from Draft Sharks at all --
    # see KDST_SEEDED_SOURCE_FILES for why this exists and what it does and doesn't affect
    # (a label and a confidence NUMBER, never bpa/universal_value/final_score).
    if "source_file" in pool.columns:
        pool.loc[pool["source_file"].isin(KDST_SEEDED_SOURCE_FILES), "bpa_source"] = "points_vor_sleeper_seeded"
    # #180 -- THE PRECEDENCE, AND WHY IT CHANGED.
    #
    # This branch used to read `no_ds_proj & has_sleeper`: the league-scored number was used
    # ONLY where the vendor had nothing. The vendor projects every offensive player, so that
    # condition was False for all of them, and a number computed correctly under this league's
    # own 64 scoring keys was thrown away one line later. IDP/K/DST appeared to "route through
    # scoring" only because the vendor does not cover them. Measured against the owner's real
    # league: 390 of 391 offensive players priced from a total that its scoring cannot express,
    # with 57 of 64 keys unreachable.
    #
    # The rule now is basis-first, not coverage-first: a SEASON-SUMMED, LEAGUE-SCORED total
    # beats a static vendor total for every position, because it is the only number that is
    # both season-shaped and scored under the rules actually in force. Where no such total
    # exists the vendor still wins, unchanged.
    #
    # WHY sleeper_basis GATES THIS RATHER THAN sleeper_points ALONE. A weekly figure and a
    # season sum are different quantities, and the old code multiplied whatever it got by
    # SLEEPER_WEEKLY_TO_SEASON_FACTOR. Promoting a season total through that same line would
    # multiply an already-seasonal number by 17. So the basis travels WITH the number and
    # decides both the scale factor and the precedence -- a quantity and the companion that
    # gives it meaning, together, which is the #166/#174 lesson applied before it can bite.
    has_sleeper = pool["sleeper_points"].notna()
    if "sleeper_basis" in pool.columns:
        season_basis = pool["sleeper_basis"].eq(SLEEPER_BASIS_SEASON_SUM)
    else:
        season_basis = pd.Series(False, index=pool.index)
    no_ds_proj = pool["_points"].isna()
    # A season-summed league-scored total takes precedence everywhere; a weekly one keeps the
    # old, narrower role of filling in only where the vendor is silent.
    use_season = has_sleeper & season_basis
    use_weekly = has_sleeper & ~season_basis & no_ds_proj
    # Guarded rather than assigned unconditionally: when sleeper_points is entirely absent
    # (no live sync passed one in), the mask is all-False and the right-hand side
    # collapses to an empty object-dtype Series, which pandas refuses to assign into an
    # existing float64 column even though there's nothing to assign -- a real pandas gotcha.
    if use_season.any():
        # NO SCALE FACTOR. The number is already a season total; multiplying it by 17 here
        # would inflate every price by 17x, and the bug would look like a calibration problem.
        pool.loc[use_season, "_points"] = pool.loc[use_season, "sleeper_points"]
        pool.loc[use_season, "bpa_source"] = "points_vor_sleeper_season_scored"
    if use_weekly.any():
        pool.loc[use_weekly, "_points"] = pool.loc[use_weekly, "sleeper_points"] * SLEEPER_WEEKLY_TO_SEASON_FACTOR
        pool.loc[use_weekly, "bpa_source"] = "points_vor_sleeper_extrapolated"

    has_proj = pool["_points"].notna()
    # The trade-value fallback only EXPLAINS a row it can actually price. A row with neither
    # points nor a trade value is labelled for what it is -- see NO_PRICEABLE_INPUT.
    no_points = ~has_proj
    pool.loc[no_points & pool["trade_value"].notna(), "bpa_source"] = "position_relative_trade_value_vor"
    pool.loc[no_points & pool["trade_value"].isna(), "bpa_source"] = NO_PRICEABLE_INPUT

    # #112: the KIND of absence -- DERIVED FROM THE SOURCE LABEL, not from a second reading of
    # the same two columns. A row is unpriced exactly when its source is NO_PRICEABLE_INPUT;
    # every other source in CONFIDENCE_BY_SOURCE carries a confidence NUMBER, which is what
    # "this anchor produced something" means here. Keying off the label rather than restating
    # `no_points & trade_value.isna()` keeps one home for the question (#126) and makes the
    # invariant checkable in one line: a kind is present iff the row has no price.
    #
    # MY FIRST VERSION OF THIS GOT IT WRONG, and it is recorded rather than quietly fixed. It
    # assigned ABSENCE_BELOW_SOURCE_CUTOFF on `no_points & trade_value.notna()` -- which is the
    # TRADE-VALUE FALLBACK branch, `position_relative_trade_value_vor`, confidence 35.0. Those
    # rows ARE priced. The field would have carried an absence kind on a row that has a number,
    # contradicting its own contract, and the error was invisible on every board measured
    # because that branch currently has zero rows (0 of 1,119). A latent breach, not a live one
    # -- which is exactly the kind that survives a green suite.
    #
    # SO ONLY ONE KIND IS PRODUCED HERE -- a statement about THIS FUNCTION, not about the board.
    # ABSENCE_NO_REPLACEMENT is assigned in `compute_draft_board`, at the point where the second
    # question below actually gets answered. The reason it cannot be answered HERE is the reason
    # given here, and it stands.
    #   ABSENCE_BELOW_SOURCE_CUTOFF needs evidence this pool does not carry -- that a source
    #     LISTS the player while declining to price him. Admission (#193) and pricing are
    #     separate questions here, but the pool records only the outcome, not which sources
    #     were consulted, so the two cannot be told apart from a board row.
    #   ABSENCE_NO_REPLACEMENT is not a property of this pool at all: whether a position has a
    #     replacement level is decided later against the league's own demand.
    # Guessing either from what is available here would be precisely the substitution this
    # field exists to prevent, so neither is guessed.
    pool["absence_kind"] = None
    pool.loc[pool["bpa_source"].eq(NO_PRICEABLE_INPUT), "absence_kind"] = ABSENCE_NO_INPUT
    return has_proj



# The pre-draft anchor is a PURE FUNCTION of (player universe, league settings) -- it takes no
# picks argument and cannot vary with draft state. Building it costs a second full pool
# construction, measured at ~544ms, which roughly doubled board-build time (0.52s -> 0.98s).
#
# So it is cached BY CONTENT, never by identity and never by call order. That distinction is
# the whole safety argument: the memo rejected during this repair's design returned the FIRST
# level a position was seen with, so its answer depended on which boards had been built before
# it. This returns the same value for the same inputs and nothing else, which is a
# pure-function cache rather than state.
#
# The danger is a key that MISSES an input: it would serve a stale anchor after the underlying
# data changed and silently mis-price everything at that position. The key therefore covers
# every input the anchor can read -- all four merger frames, the players_db content, and every
# league/valuation argument -- and test_replacement_anchor_boundary asserts, input by input,
# that changing each one changes the key. Cost measured at ~17ms against a ~544ms build.
_ANCHOR_FRAMES = ("projections", "trade_values", "external_values", "free_agents")
ANCHOR_CACHE_ENTRIES = 8
_ANCHOR_CACHE: "collections.OrderedDict[str, dict[str, float]]" = collections.OrderedDict()


def _merger_content_fingerprint(merger) -> str:
    """Content of every merger frame the pool build can reach, not just the obvious one.

    merge_player resolves against trade_values and external_values as well as projections, so
    hashing projections alone would leave two inputs able to change under a stable key.
    """
    parts = []
    for name in _ANCHOR_FRAMES:
        frame = getattr(merger, name, None)
        if frame is None or len(frame) == 0:
            parts.append(f"{name}=empty")
        else:
            parts.append(f"{name}={int(pd.util.hash_pandas_object(frame, index=True).sum())}")
    return content_hash.fingerprint(*parts)


#: `(the dict object, its length, its fingerprint)`. ONE entry, holding a STRONG reference to
#: the dict so `is` cannot be fooled by a reused id -- see `_players_db_fingerprint`.
_FINGERPRINT_MEMO: tuple = (None, None, None)


def _players_db_fingerprint(players_db: dict[str, dict]) -> str:
    """EVERY field of every player row, whether or not this module reads it today.

    THE DEFECT THIS REPLACES (mandate 1.7). The docstring said "every player field the pool build
    reads" and named four: id, position, eligibility, team. The pool build and the board also read
    `status`, `years_exp` and `injury_status`, at four sites in this file:

        build_available_pool  rookie admission   `years_exp == ROOKIE_YEARS_EXP`
        build_available_pool  exclusion          `status in NOT_CURRENTLY_PLAYING`
        the availability term                    `injury_status`, with games played
        risk_adj                                 `health_penalty(injury_status, ...)`

    MEASURED, on the capture universe with season sums, and stated at the strength the measurement
    actually supports rather than the strength the finding was filed at:

      * `injury_status` ALONE changes the board. Setting the leader's to "Out" with nothing else
        touched moves him from first to third and his final score from 232.88 to 208.77 -- a
        24.11-point swing, through `health_penalty`, under a key that could not see it.
      * `years_exp` and `status` change the POOL, but only together: flipping one teamless player to
        `years_exp=0` AND `status="Active"` admits him through the rookie clause, 970 rows to 971.
        Neither alone did so in the capture, because the clauses reading them sit behind
        `if info.get("team")` -- and `team` was already in the key. So their hole is narrower than
        the docstring's claim was, and it is real: a rookie's status flip is exactly the sync a
        dynasty drafter cares about, and it keyed identically.

    Both consumers of this function are caches. `anchor_cache_key` would serve the old replacement
    level and `snapshot_input_key` the old board, with the staleness stamp beside them saying
    current -- which is the whole of 1.7: what the person is looking at can be older than what the
    label says, and nothing in the apparatus can tell.

    A HASH OF EVERYTHING RATHER THAN A LONGER LIST, and that is the point. A maintained list of
    "fields the board reads" is a second source of truth about this module's own behaviour, and this
    one had already drifted from it -- the four-field version was written when four were read, and
    three more arrived without it being told. Adding those three would leave the same mechanism in
    place for the fourth. Hashing the whole row makes the docstring's claim true by construction:
    the next field the board learns to read is in the key the day it is read, with no second place
    to remember. `#126`, applied to a cache key.

    THE COST, measured on the capture universe (6,595 players, 10 fields per row): a median 30.5 ms
    over five runs (24.3 to 36.1) against 2.7 ms for the four-field version, on a snapshot key that
    cost 60 ms in total, against a board build of 870 ms warm and 9.8 s cold. ~3% of the warm case,
    and the figure is the measured spread rather than the best run. The other side of the trade is a
    cache that misses when an unread field churns -- which costs one rebuild and cannot produce a
    wrong answer, while the version it replaces could only ever produce one.

    Sorted at both levels so the key is a function of content and not of dict insertion order.

    MEMOISED ON THE OBJECT ITSELF (`#452`), because the Draft Room pays this 35 times for one
    unchanging dict. Measured on a 16-team IDP league: 103ms a call -- itself 3.4x the 30.5ms
    this docstring recorded, which is a figure that went stale -- and 3.59s of a 13.1s profiled
    request, the single largest line once `score_row` stopped building Series.

    THE KEY IS `is`, NOT A HASH, AND THAT IS THE WHOLE SAFETY ARGUMENT. Keying a cache by
    `id()` is unsafe because a freed object's id is reused; keying it by the fingerprint would
    be circular. Holding a STRONG REFERENCE to the dict means it cannot be freed while the memo
    lives, so `is` identifies exactly the object that was hashed and nothing else can take its
    place. One entry, replaced whenever a different dict arrives -- in production `players_db`
    is built once per process, so the memo holds the dict the engine already holds and costs no
    additional memory.

    WHAT IT CANNOT CATCH, stated rather than discovered: a row of THAT SAME dict edited in
    place. `len()` is checked as well, so adding or removing a player misses the memo, but a
    changed field on an existing row does not. Measured before this was added -- a full Draft
    Room request leaves `players_db` fingerprint-identical and deep-equal, and no assignment to
    `players_db[...]` exists anywhere in `draft_room`, `pick_synthesis`, `draft_strategy` or
    `live_source`. `test_the_board_does_not_mutate_the_player_database` pins that, so the day
    something starts writing to a row the suite says so rather than this cache going quietly
    stale.
    """
    global _FINGERPRINT_MEMO
    held, size, cached = _FINGERPRINT_MEMO
    if held is players_db and size == len(players_db):
        return cached
    computed = content_hash.fingerprint(*(
        f"{pid}|" + ",".join(
            f"{field}={_canonical_player_value((players_db[pid] or {})[field])}"
            for field in sorted(players_db[pid] or {}))
        for pid in sorted(players_db)
    ))
    _FINGERPRINT_MEMO = (players_db, len(players_db), computed)
    return computed


def _canonical_player_value(value) -> str:
    """One players_db field as text a hash can take.

    A list renders by its ORDER, deliberately: `fantasy_positions` is a list and its order is
    Sleeper's own, so a reordering is a change in what the vendor said. Everything in a
    players_db row is a scalar, a string or a list of strings -- a nested dict would render
    through repr and that is stated here rather than discovered, since repr on an arbitrary
    object is a memory address that stays stable while the contents change (the same trap
    `snapshot_input_key._refuse_uncanonicalizable` exists for)."""
    if isinstance(value, (list, tuple)):
        return "[" + ",".join(str(v) for v in value) + "]"
    return repr(value)


def anchor_cache_key(
    merger, players_db, usable_positions, roster_positions, num_teams, value_col,
    sleeper_projections, scoring_settings, pool_scope, startable_floors,
    sleeper_basis=SLEEPER_BASIS_WEEKLY, streaming_floors=None,
) -> str:
    """Every input predraft_replacement_anchor can read, in one fingerprint.

    sleeper_basis is in the key because it changes the ANSWER: it decides whether a Sleeper
    total is used as-is or multiplied by 17, and whether it outranks the vendor at all. #184
    is the cautionary case -- SUPER_FLEX_QB_SHARE moves this anchor and is NOT in this key,
    because it is a module constant rather than an argument, which silently served one arm the
    other's anchor during an in-process A/B. An argument has no such excuse."""
    return content_hash.fingerprint(
        _merger_content_fingerprint(merger),
        _players_db_fingerprint(players_db),
        repr(sorted(usable_positions or ())),
        repr(list(roster_positions or ())),
        repr(num_teams),
        repr(value_col),
        repr(sorted((sleeper_projections or {}).items())) if sleeper_projections else "none",
        repr(sorted((scoring_settings or {}).items())) if scoring_settings else "none",
        repr(pool_scope),
        repr(sorted((startable_floors or {}).items())) if startable_floors else "none",
        # #30. In the key because it changes the ANSWER: a raise-only floor moves a position's
        # level, and two boards differing only in it would otherwise collide on one cached
        # anchor -- precisely the SUPER_FLEX_QB_SHARE failure this docstring records.
        repr(sorted((streaming_floors or {}).items())) if streaming_floors else "none",
        repr(sleeper_basis),
    )


def predraft_replacement_anchor(
    merger: DataMerger, players_db: dict[str, dict], usable_positions, roster_positions: list[str],
    num_teams: int, value_col: str, *, sleeper_projections=None, scoring_settings=None,
    pool_scope: str = "all", startable_floors: Optional[dict[str, float]] = None,
    sleeper_basis: str = SLEEPER_BASIS_WEEKLY,
    streaming_floors: Optional[dict[str, float]] = None,
) -> dict[str, float]:
    """This league's replacement level per position as it stood with NOBODY drafted.

    Why this exists. replacement_levels is defined only while a position still has a whole
    starting slot unfilled, and correctly OMITS the position below that. compute_draft_board
    turned that omission into final_score=None, and _board_order sorts None last -- so once a
    position's league-wide starter demand was satisfied, EVERY remaining player at it fell
    below every priced row. Kickers and defenses are drafted last, so they are the last
    positions still carrying demand, which made the ordering inversion structural rather than
    incidental: measured on a 12-team 1QB board at round 15, K and DEF were 100% priced (37/37
    and 32/32) while QB/RB/TE/WR were 100% UNPRICED (0 of 15/36/24/9), and the top five
    candidates were four defenses and a kicker ahead of every remaining skill player.

    The board is not entitled to read "this position has no live starter demand" as "these
    players are worth less than every kicker." It is entitled to keep pricing them against the
    anchor they were already being priced against, which is what this returns.

    Why the PRE-DRAFT level is the right anchor, and why it is computed rather than
    remembered. replacement_levels' own docstring records that while demand stays positive,
    rank shrinkage and pool drain cancel exactly, so the live level is algebraically identical
    to the static pre-draft one. The last live level is therefore the pre-draft level --
    verified directly here, not assumed: across 1QB-12, superflex-12 and 1QB-14 full drafts,
    every position's first observed live level equals its pre-draft level to within 1e-9.
    That equality is what lets this be a pure function of (player universe, league settings)
    instead of a memo of earlier calls, preserving replacement_levels' own contract that
    nothing is cached across picks -- a memo would have made a board depend on which boards
    were built before it.

    NOT a fallback for the startable_floors branch. That branch declines for a different
    reason -- no remaining player clears the startability threshold -- and reviving a stale
    anchor there would assert a startable replacement exists where the measurement says none
    does. Callers must not fill those positions from here; compute_draft_board doesn't.
    """
    key = anchor_cache_key(
        merger, players_db, usable_positions, roster_positions, num_teams, value_col,
        sleeper_projections, scoring_settings, pool_scope, startable_floors, sleeper_basis,
        streaming_floors=streaming_floors,
    )
    cached = _ANCHOR_CACHE.get(key)
    if cached is not None:
        _ANCHOR_CACHE.move_to_end(key)
        return dict(cached)          # a copy: callers fill omitted positions into their own dict

    full_pool = build_available_pool(
        merger, players_db, set(), usable_positions,
        sleeper_projections=sleeper_projections, scoring_settings=scoring_settings,
        pool_scope=pool_scope, sleeper_basis=sleeper_basis,
    )
    if full_pool.empty:
        return _remember_anchor(key, {})
    has_proj = _derive_points_and_source(full_pool)
    group = full_pool[has_proj] if value_col == "_points" else full_pool[~has_proj]
    if group.empty:
        return _remember_anchor(key, {})
    # #216: the same measured flex share the live board uses, from THIS full pool, so the
    # pre-draft anchor and the live level are two readings of one model rather than two models.
    # Measured off the PRICED rows for the same reason replacement_levels ranks over them: a row
    # with no number cannot occupy a slot in a points-maximising fielding.
    priced = full_pool[has_proj]
    flex_occupancy = board_flex_share(
        {str(pid): float(v) for pid, v in zip(priced["player_id"], priced["_points"])},
        players_db, roster_positions, num_teams,
    )
    # #30. THE FLOOR MUST REACH HERE TOO, and this is the path where it matters most. This
    # docstring's own measurement says why: "Kickers and defenses are drafted last, so they are
    # the last positions still carrying demand" -- so it is exactly late in the draft, once K
    # and DEF demand is exhausted, that their price comes from this anchor rather than the live
    # level. A floor applied only at the live call site would be silently dropped in the rounds
    # the fix exists for. (The measurement that established #30 patched replacement_levels
    # GLOBALLY, so it reached both paths; wiring only one of them would have shipped something
    # other than what was measured.)
    return _remember_anchor(key, replacement_levels(
        group, value_col, roster_positions, num_teams, None, startable_floors=startable_floors,
        flex_occupancy=flex_occupancy, streaming_floors=streaming_floors,
    ))


def reset_anchor_caches() -> None:
    """Drop both fingerprinted caches. FOR INSTRUMENTS THAT ABLATE, and for nothing else.

    Both caches are keyed on `anchor_cache_key`, which names every INPUT the levels depend on --
    which is why a board never depends on which boards came before it in production. An
    ABLATION breaks that guarantee from outside: patching `fielded_flex_occupancy` or
    `displacement_adjustments` changes the answer without changing any input the key names, so
    an arm that runs second silently reads the first arm's cached levels.

    That is not hypothetical. The first attribution run for #216's flex share reported the
    even-split arm at max rival_premium 9.25 when the same code at the same commit gives 14.29;
    the whole 5-point gap was one board built before the patch went on. An ablation that has to
    be right about which half caused what cannot afford that, so every arm boundary calls this."""
    _ANCHOR_CACHE.clear()
    _ROSTER_POINTS_CACHE.clear()


def _remember_anchor(key: str, levels: dict[str, float]) -> dict[str, float]:
    """Bounded, so a long-lived process cannot accumulate one entry per data reload."""
    _ANCHOR_CACHE[key] = dict(levels)
    while len(_ANCHOR_CACHE) > ANCHOR_CACHE_ENTRIES:
        _ANCHOR_CACHE.popitem(last=False)
    return dict(levels)


def cap_levels_at_best_remaining(levels, priced_pool, streaming_floors=None) -> set:
    """#35. No position's replacement level may exceed the best player actually left at it.

    Returns the positions capped, so the board can label them; `levels` is corrected in place,
    the same shape `_fill_omitted_from_anchor` has.

    WHY. A replacement level is a price the board asserts a free player at this position still
    commands. Once the pool has drained past that price the assertion is simply false, and the
    level that is most often false is the PRE-DRAFT ANCHOR, which `_fill_omitted_from_anchor`
    installs for a position whose starter demand is used up and which by construction knows
    nothing about what is left. Measured on a real round-14 board: WR's level was 216.25 while the
    best receiver remaining projected 173.00 -- a 43.25-point fiction, which then priced both FLEX
    slots and drove `displacement_adj` to exactly 0.00 on all 145 WR rows.

    WHAT IT DOES NOT DO, and this is the whole reason this correction lives HERE rather than in
    the displacement term. Capping the SLOT ALTERNATIVE instead (the other obvious site) prices
    every row identically -- the level cancels between `bpa` and `displacement_adj` -- but it files
    a UNIVERSAL correction in a TEAM-SPECIFIC column: it makes `displacement_adj` positive for a
    single-position candidate, which inverts a registered invariant, and it pushes
    `team_acquisition_value - universal_value` past the bound `pick_synthesis.TEAM_SPECIFIC_CAPS`
    asserts, whose saturation constant has no re-derivation available (the lift is bounded by the
    anchor's staleness, which has no supremum, and #56 forbids choosing a number). Capping the
    ANCHOR keeps every price the same and keeps the invariant and the caps intact. Both forms were
    measured over two seasons and 12 seats: identical rosters, pick for pick, at every seat.
    See evidence/design_35/.

    THE EXEMPTION IS DERIVED. A level may be capped only where it is a claim about a PLAYER. #30's
    streaming floor is not: it is the season sum of each week's best WIRE option, larger than any
    individual's season projection on purpose, because a manager streams. Capping it does not
    correct a stale anchor, it REVERTS #30 -- measured on the 2024 opening board before a single
    pick, DEF 146.05 -> 121.49 and K 164.50 -> 159.88, costing 53 to 54 points a seat and pulling
    the first K/DST pick to round 6-7 at every seat.

    The general rule, which is what to apply to any level added later: **exempt exactly those
    levels that are ASSIGNED a value, never those SELECTED as a rank within the remaining pool.**
    A rank selection cannot exceed the pool's own best; only an assignment can.

    `startable_floors` therefore needs NO exemption and is deliberately not given one.
    `replacement_levels`' floor branch counts the remaining players clearing the threshold and
    returns `at_pos.iloc[rank - 1]` -- a remaining player's OWN points -- so `L(p) <= b(p)` always
    and this function is a no-op there by construction, not by special case. Measured draining QB
    on a 12T_ppr_SF board: the level held at 207.50 while the best remaining QB fell 372.46 ->
    207.50, touching it exactly and never passing it, and one pick later the branch declined
    entirely. `test_35_anchor_cap` pins that property so a future change to that branch fails a
    test instead of silently mis-pricing.
    """
    if priced_pool is None or priced_pool.empty:
        return set()
    best = priced_pool.groupby("position")["_points"].max()
    floors = streaming_floors or {}
    capped = set()
    for position, level in list(levels.items()):
        if level is None or pd.isna(level):
            continue
        floor = floors.get(position)
        if floor is not None and float(level) == float(floor):
            continue          # an ASSIGNED level -- see the exemption above
        bound = best.get(position)
        if bound is None or pd.isna(bound) or float(bound) >= float(level):
            continue
        levels[position] = float(bound)
        capped.add(position)
    return capped


def _fill_omitted_from_anchor(levels, present_positions, startable_floors, build_anchor):
    """Fill positions replacement_levels omitted for EXHAUSTED DEMAND from the pre-draft
    anchor, never those the startable_floors branch declined. Returns the positions filled, so
    the board can record that their price rests on the pre-draft anchor rather than a live one
    (see the replacement_basis column) instead of presenting both as the same kind of claim."""
    missing = [
        p for p in present_positions
        if p not in levels and (startable_floors or {}).get(p) is None
    ]
    if not missing:
        return set()          # nothing needs an anchor, so none is built -- see build_anchor
    anchor = build_anchor()
    filled = set()
    for position in missing:
        if position in anchor:
            levels[position] = anchor[position]
            filled.add(position)
    return filled


#: #216. The roster side of the displacement term needs every DRAFTED player's projected points
#: on the same basis the pool prices the undrafted ones, and the live pool has dropped them by
#: construction. Built once per (player universe, league inputs) from a full pool with nobody
#: excluded -- the same construction predraft_replacement_anchor uses -- and remembered under
#: the same fingerprint discipline, so a board never depends on which boards came before it.
_ROSTER_POINTS_CACHE: "collections.OrderedDict[str, dict[str, float]]" = collections.OrderedDict()
_ROSTER_POINTS_KEY_COL = "_points:roster_lookup"


def roster_points_lookup(
    merger: DataMerger, players_db: dict[str, dict], usable_positions, roster_positions: list[str],
    num_teams: int, *, sleeper_projections=None, scoring_settings=None, pool_scope: str = "all",
    sleeper_basis: str = SLEEPER_BASIS_WEEKLY,
) -> dict[str, float]:
    """{player_id: projected points} for every player the pool CAN price, drafted or not.

    Why a separate lookup. eligibility_bonus and depth_exposure price a roster in trade_value
    (see _team_roster_players) because bpa only exists for the undrafted pool. The
    displacement term (#216) compares a rostered starter against a replacement LEVEL, and the
    level is in projected points, so the roster has to be priced in projected points -- the
    other currency is the scale contamination ELIGIBILITY_BONUS_MAX exists to keep out. #84's
    contract measured that the data exists (the season projections cover every drafted
    player); what was missing was this lookup.

    Same fingerprint key as the pre-draft anchor, under a column name of its own, so the two
    caches can never hand each other the wrong shape."""
    key = anchor_cache_key(
        merger, players_db, usable_positions, roster_positions, num_teams, _ROSTER_POINTS_KEY_COL,
        sleeper_projections, scoring_settings, pool_scope, None, sleeper_basis,
    )
    cached = _ROSTER_POINTS_CACHE.get(key)
    if cached is not None:
        _ROSTER_POINTS_CACHE.move_to_end(key)
        return cached
    full_pool = build_available_pool(
        merger, players_db, set(), usable_positions,
        sleeper_projections=sleeper_projections, scoring_settings=scoring_settings,
        pool_scope=pool_scope, sleeper_basis=sleeper_basis,
    )
    points: dict[str, float] = {}
    if not full_pool.empty:
        has_proj = _derive_points_and_source(full_pool)
        priced = full_pool[has_proj]
        points = {str(pid): float(v) for pid, v in zip(priced["player_id"], priced["_points"])}
    _ROSTER_POINTS_CACHE[key] = points
    while len(_ROSTER_POINTS_CACHE) > ANCHOR_CACHE_ENTRIES:
        _ROSTER_POINTS_CACHE.popitem(last=False)
    return points


def _team_roster_points_players(
    picks: list[dict], players_db: dict[str, dict], roster_id, points: dict[str, float],
) -> tuple[list[dict], list[set[str]]]:
    """This roster's drafted players as lineup rows valued in PROJECTED POINTS, plus the
    eligibility sets of the ones the lookup could not price.

    The second return value is not decoration: a rostered player without a price still holds a
    slot, and leaving him out solves against a roster one body emptier than it is (the same
    hole _team_roster_players records for trade_value). Here the consequence is stated on the
    answer instead of silently absorbed -- displacement_adjustments marks every position such
    a player could have blocked as DISPLACEMENT_ROSTER_PARTIAL."""
    players, unpriced = [], []
    for pick in picks:
        if str(pick.get("roster_id")) != str(roster_id):
            continue
        player_id = str(pick.get("player_id"))
        info = players_db.get(player_id)
        if not info:
            continue
        eligible = player_eligible_positions(info)
        value = points.get(player_id)
        if value is None:
            unpriced.append(set(eligible))
            continue
        players.append({"id": player_id, "value": float(value), "eligible": eligible})
    return players, unpriced


def displacement_adjustments(
    roster_players: list[dict], roster_positions: list[str], levels: dict[str, float],
    unpriced_eligible: Optional[list[set[str]]] = None,
) -> dict[str, dict]:
    """The fourth team-specific term (#216), per POSITION: how much the league replacement
    anchor over-credits a player at that position for THIS roster.

        displacement_adj = replacement_level - displacement_level   (see WHY IT IS NON-POSITIVE)

    where displacement_level (lineup_optimizer) is what he must beat to start here -- the
    league's free alternative where a slot he can reach is open, one of my own starters where
    every slot he can reach is held by someone better than that alternative. Zero on an empty
    roster, zero for every position with an open slot, and a deduction of exactly the surplus
    a bench player at a covered position was being paid for. It is the roster-relative half of
    VOR that the league anchor leaves out, computed with the shipped optimizer and the levels
    the board already has, so it introduces no constant and needs no cap: its magnitude IS the
    over-credit, measured.

    WHY THIS AND NOT A BIGGER need_bonus. The measured bias a surplus tight end is handed in a
    one-TE league is 43-60 universal-value points (level_WR - level_TE, widening as the pool is
    drained); the whole reachable need_bonus is 8.67 and its cap never binds (NEED_BONUS_MAX at
    1e9 is pick-for-pick identical). No bounded nudge can span a bias of that order without a
    scale nobody can derive, and #56 forbids one. The right side of the ledger is the tight
    end's: he is not worth his league VOR to a roster that cannot start him, and this term says
    by how much.

    WHY IT IS NON-POSITIVE *FOR A SINGLE-POSITION CANDIDATE*, which is every row this function
    itself produces. A slot held by someone BELOW the league alternative deducts nothing rather
    than lifting the candidate: the league says a free player at that level is coming, and the
    candidate's VOR already prices him against it. Lifting him again for my own weak starter
    would be paying twice for one fact. Structurally: shared_slot_alternatives prices a slot at
    the MAX level over the positions it admits, so every slot a single-position probe can reach
    is priced at or above his own anchor, and the term can only remove credit.

    AND WHY THAT IS NOT THE WHOLE CLAIM (#52 phase 6, W1-01). The paragraph above used to end
    "-- the reason TEAM_SPECIFIC_CAPS (pick_synthesis) remains an upper bound on the sum of the
    team terms with no fourth cap." That inference does not hold, because the argument above
    does not reach the MULTI-eligible rows compute_draft_board solves separately (see the
    per-position note below). Such a row is anchored on its PRIMARY level but reaches slots
    through a SECOND eligibility that need not admit the primary at all; priced below the
    anchor, those slots LIFT. Measured: Travis Hunter (WR primary, WR/DB) carries +79.44 on the
    owner's IDP board, and his team_acquisition_value - universal_value is 87.82 against a
    claimed ceiling of 36.0. TEAM_SPECIFIC_CAPS now says so at the tuple itself; the exact
    two-population bound lives in lineup_optimizer.displacement_level under THE SIGN.

    The engine's behaviour is UNCHANGED by that correction -- whether the lift is the right
    price is a valuation question under #56, open for the owner, not something to settle by
    editing a constant.

    Per position, not per candidate: every single-position candidate at a position faces the
    same lineup, so the level is a per-position constant at a board state -- the same shape
    replacement_levels has, and what lets a difference of two rows' prices stay a difference
    of anchors. A MULTI-eligible candidate reaches more slots than his primary position does;
    compute_draft_board solves those rows separately, once per (primary, eligibility set),
    with the probe carrying the full set and the anchor staying his primary's level.

    Returns {position: {"adjustment", "displaced", "basis"}} for every position in `levels`;
    positions without a level are absent, and a caller must read absence as "no league anchor
    to correct", never as zero. MODULE-LEVEL AND PATCHABLE ON PURPOSE: an in-process A/B
    (engine-measurement skill) switches the term off by replacing this function with one that
    returns zeros, so both arms run the same code and differ in exactly one thing."""
    alternatives = board_slot_alternatives(levels, roster_positions)
    out: dict[str, dict] = {}
    for position, level in levels.items():
        if level is None or pd.isna(level):
            continue
        out[position] = lo.displacement_level(
            roster_players, roster_positions, position, float(level), unpriced_eligible,
            slot_alternatives=alternatives,
        )
    return out


#: WIRED at #221, after the cost it was stranded for was named. This function is the one home the
#: board asks for per-slot alternatives (#126); it exists as a separate, patchable name so an
#: in-process A/B can switch the construction off and both arms still run the same code
#: (run_216_shared_slot_probe patches exactly this).
#:
#: WHY IT WAS STRANDED, AND WHAT CHANGED. The pre-registered pass over 18 drafts called it the
#: "partial success" case -- RIGHT ABOUT THE SLOT, WRONG ABOUT THE MAGNITUDE -- because lineup
#: points rose in only 2 of 9 seats and "the mechanism of that cost is NOT known". It is now
#: measured, on the live board, at the state where roster shape is decided
#: (evidence/roster_shape/shared_slot/bench/MECHANISM.md):
#:
#:   * WITH this, the anchor CANCELS. A tight end nets bpa 26.7 - 52.4 and a receiver -15.4 + 0.0,
#:     a gap of 10.3 against a raw projection gap of 10.4. The league anchor enters through `bpa`
#:     and leaves through this term, and projection is what remains -- which is what "one slot,
#:     one alternative" means arithmetically.
#:   * WITHOUT it the anchor DOUBLE-COUNTS. The same two candidates sit 70.2 apart for the same
#:     15-point projection gap. `bpa` prices the candidate against his own positional level, and
#:     the per-position phantom then prices the SLOT against that same level again, so a position
#:     whose rostered starters sit far above its own low league level is charged for its own
#:     quality twice. The position whose level is the MAXIMUM escapes this entirely: its phantom
#:     still outranks the players actually rostered, so it is barely deducted at any roster state.
#:
#: That asymmetry is the whole of the shipped bench: 46 of 48 pure-bench picks across three
#: formats are receivers, and in the owner's own league 12 of 12, at all three seats, leaving two
#: dedicated RB slots with no insurance behind them (evidence/.../bench/BENCH_MONOCULTURE.md).
#: With this wired that inverts to 2 of 11. It is #216's own defect -- a position hoarded past any
#: slot that could field it -- with the positions exchanged.
#:
#: WHAT IT COSTS: NOTHING. Measured across all 33 battery formats, 49 format/seat pairs, 98
#: drafts, both arms (evidence/roster_shape/shared_slot/waves/waves_all.txt):
#:
#:                        band breaches   band distance   ordering passes
#:     without this            114            156.0            29/49
#:     with this                92            138.0            45/49
#:
#:     lineup points with - without: +654.3 over 115,748  (+0.57%)
#:     illegal or forced rosters: the same two in BOTH arms (12T_ppr_SHORT_DRAFT, an eight-round
#:     draft that cannot fill its starters -- a property of the format, not of either arm)
#:
#: THIS COMMENT PREVIOUSLY SAID THE OPPOSITE: "injury-free optimal lineup points fall 0.53% in
#: aggregate... recorded as a trade, not as a win." That figure was measured before the two
#: defects below came out, and both were suppressing the result:
#:
#:   * phantoms carried their SLOT's eligibility, so a flex phantom worth the shared alternative
#:     migrated into a dedicated slot and repriced it (see displacement_level's pinning comment);
#:   * score_row's multi-eligible branch called displacement_level WITHOUT slot_alternatives, so
#:     multi-position candidates were priced on the per-position ruler while every single-position
#:     row beside them used the shared one.
#:
#: Repaired, the change is better on shape AND better on points, and it is not a trade. The
#: withdrawal is recorded here rather than left to the diff, because the "0.53% cost" number was
#: quoted in this file, in commit messages, and to the owner.
#:
#: Both rulers still have the limits that made the earlier reading hard to interpret, and those
#: stand: the points ruler solves one season's best lineup with NO ABSENCES, so it cannot see
#: insurance by construction, and the asset ruler cannot arbitrate at all for #211/#155's reason
#: (it sums a per-position VOR LEVEL across a roster, so a roster of low-anchor players scores
#: higher at equal projections -- the exact head start this change exists to stop chasing).
def board_slot_alternatives(
    levels: dict[str, float], roster_positions: list[str],
) -> dict[str, float]:
    return shared_slot_alternatives(levels, roster_positions)


def shared_slot_alternatives(
    levels: dict[str, float], roster_positions: list[str],
) -> dict[str, float]:
    """{slot_id: what a FREE player is worth IN THAT SLOT} (#216, the second half).

    A phantom in `displacement_level` stands for what a slot gets if I pass on the candidate.
    For a DEDICATED slot that is a free player at its one position. For a FLEX it is the best
    free player among every position the slot admits -- ONE SLOT, ONE ALTERNATIVE -- because a
    tight end and a running back competing for the same flex are competing against the same
    thing, and pricing them against two different alternatives is #216 in both of its directions
    (see displacement_level's own docstring for the two measurements).

    So the value of a slot is `max(level(p) for p in slot.eligible)`. `max`, not `min` or a
    blend: the alternative to taking this candidate is the BEST thing still freely available for
    the slot, and any other choice would be a claim about which free player I would settle for.
    Every number here is a replacement level `compute_draft_board` already computed -- nothing is
    derived, chosen or tuned, which is why this introduces no constant.

    A slot whose eligible positions carry NO level is OMITTED rather than given a number.
    `displacement_level` then falls back to the candidate's own `free_alternative` for it, which
    is the pre-#216 behaviour and the only honest answer when nothing at that slot can be
    priced -- an invented value there would be exactly the absence-read-as-a-value defect this
    module keeps repairing. Absence travels; it is not filled in.

    MODULE-LEVEL AND PATCHABLE ON PURPOSE, for the same reason `displacement_adjustments` is: an
    in-process A/B switches the shared alternative off by replacing this with one that returns
    `{}`, so both arms run the same code and differ in exactly one thing."""
    priced = {p: float(v) for p, v in levels.items() if v is not None and not pd.isna(v)}
    out: dict[str, float] = {}
    for slot in lo.slots_from_roster_positions(roster_positions):
        candidates = [priced[p] for p in slot["eligible"] if p in priced]
        if candidates:
            out[slot["slot_id"]] = max(candidates)
    return out


#: How this row's IDENTITY was established -- which is a different question from how its value
#: was computed (`bpa_source`) and from how confident that computation is (`confidence`).
#:
#: §16.3/#107 measured why it has to reach the board. `merge_player` reports `match_path`
#: honestly, `build_available_pool` carries it onto every pool row as `_match_path` -- and both
#: of compute_draft_board's output column lists dropped it, verified by AST over the subscript
#: lists rather than by grep. Both fields were WRITE-ONLY in production: nothing read either
#: one. So a user's own alias could move a row's trade_value 41.0 -> 100.0 and its projection
#: 202.0 -> 339.0, OVER a correct automatic match, and every number downstream of that was
#: indistinguishable from a canonical one.
IDENTITY_USER_OVERRIDE = "user_override"   # an alias the user wrote put this row here
IDENTITY_MATCHED = "matched"               # automatic, and exactly one row fit
IDENTITY_AMBIGUOUS = "ambiguous"           # automatic, several fit, the first won


def identity_basis(match_path, match_verified) -> "str | None":
    """Which of the three ways this row's numbers came to be attached to this player.

    Returns None when the pool row carries no `_match_path` at all -- a FOURTH state, and not a
    synonym for any of the three. A row whose provenance was never recorded must not be labelled
    `matched`: that would claim clean identity for a row nothing checked, which is the shape of
    claim this codebase spends its audit removing. Absence is not a value.

    `ambiguous` is the state nobody has been able to see. `_resolve` already reports that several
    rows fit and the first was taken (`match_verified=False`), and `_find_match` is
    `_resolve(...)[0]` -- the row, with that flag discarded. It is neither "your override" nor "a
    clean match", and collapsing it into either would be inventing a certainty on one side or an
    accusation on the other.
    """
    if match_path is None or (isinstance(match_path, float) and match_path != match_path):
        return None
    if match_path == "alias":
        # Deliberately NOT gated on match_verified. An alias bypasses `_contradicted`'s
        # team/position rejection on purpose -- overriding the guards is what an override IS --
        # so "verified" means something different here and reporting it as a clean match would
        # be exactly the mislabel #107 named.
        return IDENTITY_USER_OVERRIDE
    return IDENTITY_MATCHED if match_verified else IDENTITY_AMBIGUOUS


def feasibility_first(scored, picks, players_db, my_roster_id, roster_positions,
                      draft_rounds=None):
    """#154 tier 3. A sort key: 0 for candidates that fill an unfilled DEDICATED starting slot
    once the roster can no longer afford to miss one, 1 for everyone else. All 1s -- a complete
    no-op on the ordering -- whenever it does not bind, which is almost always.

    THIS IS ARITHMETIC, NOT A VALUATION, and that is the whole reason it is admissible under
    #56. It invents no constant and expresses no opinion about how much a positional hole is
    worth. It says only: this roster has N picks left and M starting slots it cannot fill from
    what it owns, and when N <= M every remaining pick must fill one or the roster finishes
    unable to field a legal lineup. A team in that state is not weighing value against need --
    it has run out of the picks with which to weigh anything.

    Measured need for it (#150's battery, 32 formats, 5244 picks): 13 rosters finished
    unfillable, every one a positional monoculture -- nine RBs and no TE, ten WRs and one RB,
    seven TEs and no QB. need_bonus could not prevent it because it reads roster STATE only:
    a roster with zero TEs applied the identical 4.72 nudge in round 1 and in round 15 with one
    pick left. Nothing in team_acquisition_value knew the draft was ending.

    THE WHOLE STARTING LINEUP, flex included -- and #247 is why that sentence replaced the one
    it used to say. This counted DEDICATED slots only, on the stated premise that "a flex slot
    is fillable from several positions, so it is not at risk in the way a named slot is". True,
    until the roster owns no spare of ANY of those positions. The 2026-09-12 battery reached that
    state twice in 5,340 picks: two chairs finished with an empty FLEX and a full roster, every
    NAMED slot filled -- so `unfilled` was 0 and this function was a no-op for the entire draft.
    One of them had drafted eight quarterbacks in a one-QB league.

    So the question is now asked of the lineup rather than a subset of it: solve the roster into
    its slots exactly as `draft_battery.unfilled_starting_slots` does, and let `unfilled` be
    every slot the solver could not fill. A flex slot is then at risk precisely when the roster
    owns no spare eligible body, which is the real condition and the one the old scope could not
    express.

    THE OLD SCOPE'S WARNING STILL GOVERNS, and it was measured before this changed rather than
    argued away: "counting it would let this bind on a roster that was never actually in danger
    -- turning a backstop into a preference, which is exactly what this must not become."
    Measured over four arms and 644 picks (evidence/flex_feasibility/):

        8T_standard    1 unfillable roster -> 0    binds 2 of 112 picks
        14T_standard   1 unfillable roster -> 0    binds 2 of 196 picks
        12T_standard   0 -> 0                      binds 0 of 168 picks
        12T_ppr        0 -> 0                      binds 0 of 168 picks

    It fires 4 times in 644 picks, NEVER on an arm with nothing wrong, and moves one player when
    it fires. It remains a backstop by the only test that matters -- whether it binds on a roster
    that was not in danger.

    Solved via lineup_optimizer rather than by counting positions, for the same reason the audit
    is: counting gets FLEX chains wrong, because a spare RB legitimately fills a FLEX and frees a
    WR upward. Counting would report a hole where the solver finds none, which is the mirror of
    the defect being fixed.

    Deliberately NOT a value term. Adding it to team_acquisition_value would make a player's
    worth depend on who happens to be drafting, which is the one thing universal_value exists
    to keep separate. It reorders the board's SELECTION and leaves every price untouched.
    """
    default = pd.Series(1, index=scored.index, dtype=int)
    if my_roster_id is None or not roster_positions or scored.empty:
        return default
    slots = lo.slots_from_roster_positions(roster_positions)
    if not slots:
        return default
    mine_ids = [str(pick.get("player_id")) for pick in picks
                if str(pick.get("roster_id")) == str(my_roster_id)]
    roster = []
    for player_id in mine_ids:
        info = players_db.get(str(player_id)) or {}
        roster.append({"id": str(player_id), "value": 1.0,
                       # MANDATE 2.6: the one eligibility reader. `#172`'s rule was restated
                       # inline at eight places in this repository and they did not agree; see
                       # player_eligible_positions for the two that mattered.
                       "eligible": player_eligible_positions(info)})
    solved = lo.optimize_lineup(roster, slots)
    # optimize_lineup returns only the pairs it actually made, so the holes are the DIFFERENCE
    # against the slot list -- never a scan of the assignments for a missing id. Same reading
    # draft_battery.unfilled_starting_slots takes, and it has to stay the same one: this exists
    # to prevent exactly the state that audit reports.
    assigned = {a["slot_id"] for a in solved["assignments"] if a.get("player_id")}
    unfilled_slots = [slot for slot in slots if slot["slot_id"] not in assigned]
    unfilled = len(unfilled_slots)
    if unfilled <= 0:
        return default
    # Every position that could fill ANY still-open slot. A candidate earns priority for being
    # able to close a hole, whichever hole that is.
    needed_positions = set()
    for slot in unfilled_slots:
        needed_positions |= set(slot.get("eligible") or ())
    mine = len(mine_ids)
    # ROSTER SIZE IS NOT ROUND COUNT. A 14-slot roster drafted for 10 rounds leaves 1 pick at
    # 9 made, not 5, and that difference decides whether the backstop binds at all. Use the
    # real count when the caller knows it; otherwise fall back to the old assumption -- but
    # NAME the fallback here rather than hide it in a subtraction. An unnamed assumption is
    # exactly what let this survive a 5,244-pick battery that happened to share it
    # (draft_battery sets rounds = len(roster_positions) by construction).
    total_picks = draft_rounds if draft_rounds else len(roster_positions)
    picks_remaining = total_picks - mine
    # Strictly greater: with MORE picks than holes there is still room to take value now and
    # fill later, which is the whole point of not making this a preference.
    if picks_remaining > unfilled:
        return default
    # ELIGIBILITY, NOT THE PRIMARY BUCKET (B-F4). This read `scored["position"]` -- one label per
    # candidate -- while the ROSTER side above reads `player_eligible_positions`, and this
    # function's own docstring promises to promote whoever can fill the hole "whichever hole that
    # is". With an LB-only slot open, a DL/LB dual labelled DL scored 1 while a pure LB scored 0:
    # the man who could fill the hole was ranked behind the man who could, on the strength of
    # which bucket the feed happened to name first. The roster side was moved to eligibility at
    # MANDATE 2.6 and the candidate side was not, so the two halves of one comparison read two
    # different vocabularies (`#126`, `#172`).
    #
    # The primary bucket remains the FALLBACK, for a candidate the pool has no record of: that is
    # the same degradation `player_eligible_positions` already applies, and an empty eligibility
    # set must not silently promote everybody.
    def _fills_a_hole(player_id, position) -> int:
        #: THROUGH THE ONE HOME (review finding 16). This composed eligibility with a primary-bucket
        #: fallback locally, and its comment claimed to apply "the same degradation
        #: `player_eligible_positions` already applies" -- it applied a different one, falling back
        #: whenever the set was EMPTY rather than whenever the RECORD was missing, which promoted a
        #: startable-nowhere row into the hole its raw label named.
        eligible = pu.eligible_positions_for(player_id, position, players_db)
        return 0 if (eligible & needed_positions) else 1

    # `player_id` IS NOT PART OF THIS FUNCTION'S CONTRACT, which the suite established the hard
    # way: `test_feasibility_backstop` builds frames carrying `position` alone, six of its tests
    # errored on a KeyError, and my adjacent-module run had not included the one module actually
    # about this function. Without an id there is no way to reach `players_db`, so eligibility
    # cannot be read and the primary bucket is the only fact available -- which is exactly the
    # behaviour this function had before B-F4. The repair applies where the data allows it and
    # degrades to the old reading where it does not, rather than requiring a column its callers
    # were never asked to supply.
    if "player_id" not in scored.columns:
        return scored["position"].map(
            lambda position: 0 if position in needed_positions else 1).astype(int)
    return pd.Series(
        [_fills_a_hole(pid, pos)
         for pid, pos in zip(scored["player_id"], scored["position"])],
        index=scored.index, dtype=int)


def fieldable_ceiling(roster_positions: list[str]) -> dict[str, int]:
    """Per position, the most a roster can hold and still field every one of them across a season.

    Derived from two league facts and NOTHING else (`#56`):

      - A position that reaches only slots admitting IT ALONE can start exactly `slots(P)` of
        them in any week. There is no flex chain to absorb a spare.
      - Every team has exactly ONE bye week, so exactly one backup covers the season.

    Ceiling = `slots(P) + 1`. A position reachable through ANY shared slot is ABSENT from the
    result rather than given a large number: a spare RB fills a FLEX and frees a WR upward, so
    its useful depth is a real valuation question and this function has no opinion about it.
    Absence travels; a caller must read it as "no ceiling derivable", never as zero.

    Asked through `lineup_optimizer.slots_from_roster_positions` -- the same slot list the
    optimizer solves and `feasibility_first` counts holes against -- so there is one home for
    which positions have flex reach (`#126`).
    """
    dedicated: dict[str, int] = {}
    flexible: set[str] = set()
    for slot in lo.slots_from_roster_positions(roster_positions or []):
        eligible = set(slot.get("eligible") or ())
        if len(eligible) == 1:
            position = next(iter(eligible))
            dedicated[position] = dedicated.get(position, 0) + 1
        else:
            flexible |= eligible
    return {position: count + 1 for position, count in dedicated.items()
            if position not in flexible}


def fieldable_ceiling_groups(ceilings: dict[str, int],
                             held_eligibilities) -> list[dict]:
    """MANDATE 3.2. The JOINT bound, over the groups a roster's own players actually span.

    `fieldable_ceiling` answers one position at a time, and that is not enough, because a player
    can be eligible at TWO ceilinged positions and so consume a slot from either. The battery
    measured what that costs. On HEAVY_IDP -- which fields DL/DL, LB/LB, DB/DB as dedicated slots
    and so HAS a per-position ceiling of 3 at each -- ten rosters carried more than the ceiling,
    and every one of them was over by exactly the number of MULTI-eligible players it held:

        roster  2   LB 6 = 3 counted + 3 skipped        roster 11   LB 5 = 3 + 2
        roster  8   LB 5 = 3 + 2, DB 4 = 3 + 1

    The backstop stopped each of them at exactly 3 and was then blind. The skipped players are
    edge rushers eligible at {DL, LB} (plus one safety at {DB, LB}), and HEAVY_IDP has no
    IDP_FLEX, so they reach NO shared slot at all -- `len(eligible) == 1` was standing in for
    "reaches a shared slot" and is not the same question.

    THE BOUND IS DERIVED, NOT CHOSEN (`#56`), and it is the same two league facts one position at
    a time rested on, applied to a set: the players whose eligibility lies entirely inside a group
    can only ever start in slots that admit some member of that group, so at most that many start
    in any week, and one spare covers the one bye every team has.

        held(group) <= |slots admitting any member| + 1

    It REDUCES EXACTLY to the old behaviour for a one-position group -- `slots(P) + 1` is
    `ceilings[P]` -- so this widens the count without moving the bar for anything already counted.

    Groups come from the ROSTER'S OWN eligibility sets, not from a fixed partition: positions are
    joined when one held player is eligible at both. A roster holding no edge rushers has DL and
    LB as separate groups and sees exactly the old bound.

    SCOPED TO POSITIONS THAT HAVE A CEILING AT ALL, which keeps the flex exemption intact and is
    a deliberate limit rather than an oversight -- see the owner decision recorded for the other
    half of 3.2. Applying this same arithmetic to a flex-reachable group is what 3.2 asks for, and
    measured on the battery's own rosters it would flag 12 of 12 seats in 12T_ppr (holding 12-13
    players eligible within RB/WR/TE against `7 slots + 1`) and 9 of 12 in HEAVY_IDP. Those are
    ordinary rosters: a 14-round draft into 7 offensive slots MUST carry about twelve. The `+ 1`
    rests on `#30`'s measured finding that the churn a spare buys is free on the waiver wire,
    which holds for a flat dedicated position and plainly not for RB/WR, where bench depth is the
    point. So the joint bound is sound as arithmetic about ONE WEEK and needs a depth allowance
    before it can be a backstop -- and an allowance is a number somebody chooses, which is the
    line this function does not cross on its own.
    """
    if not ceilings:
        return []
    ceilinged = frozenset(ceilings)
    parent = {position: position for position in ceilinged}

    def find(position):
        while parent[position] != position:
            parent[position] = parent[parent[position]]
            position = parent[position]
        return position

    def union(left, right):
        left, right = find(left), find(right)
        if left != right:
            parent[right] = left

    counted = []
    for eligible in held_eligibilities:
        eligible = frozenset(eligible)
        # A player who reaches ANY position without a ceiling reaches a shared slot somewhere, so
        # he saturates nothing -- the original exemption, kept, and now asked as the right question.
        if not eligible or not eligible <= ceilinged:
            continue
        counted.append(eligible)
        first = next(iter(eligible))
        for position in eligible:
            union(first, position)

    groups: dict[str, set] = {}
    for position in ceilinged:
        groups.setdefault(find(position), set()).add(position)

    out = []
    for members in groups.values():
        members = frozenset(members)
        # `ceilings[P]` is already `slots(P) + 1`, so the slot count is one less. Summed over the
        # group, plus the single bye spare -- not one spare per position.
        slots = sum(ceilings[position] - 1 for position in members)
        out.append({
            "positions": members,
            "slots": slots,
            "ceiling": slots + 1,
            "held": sum(1 for eligible in counted if eligible <= members),
        })
    return out


#: D7 / MANDATE 3.2's second half. The slack a FLEX-reachable group is allowed before its depth
#: counts as unfieldable, as a MULTIPLE of the slots it can reach rather than a constant added to
#: them.
#:
#: WHY NOT THE ADDITIVE ALLOWANCE THE RULING ASKED FOR. D7(b) ruled `slots + 1 + allowance(group)`
#: with the allowance chosen. Swept over the battery's own 53 arms -- 948 seat x group observations,
#: 36 IDP-group and 912 offence-group -- NO CONSTANT WORKS, and the failure is structural rather
#: than a matter of picking better:
#:
#:     allowance   IDP over-accumulations caught   ordinary offence seats flagged
#:             0                26 of 26                        853 of 912
#:             5                26 of 26                         59 of 912
#:             8                23 of 26                         55 of 912
#:            12                 0 of 26                         41 of 912
#:
#: The offence group needs up to 14 of slack (a 26-round draft into 9 reachable slots legitimately
#: carries ~24 bodies), while the IDP_FLEX case must be caught below 5. The two ranges do not just
#: overlap, they INVERT: by the time an additive allowance spares ordinary offence it has silenced
#: the case 3.2 exists to catch. A bench-derived allowance never binds at all.
#:
#: THE RATIO SEPARATES THEM CLEANLY, because the two groups differ in the size of their reach and
#: not only in their depth. Held-to-reach: the offence group tops out at 2.71 (reach 6-10), while
#: the over-accumulations sit at 6.5 median (reach 1-2 -- one IDP_FLEX slot against six or seven
#: bodies). Measured safe window for `held > reach * k + 1`: **k in [2.58, 2.99]** catches all 26
#: over-accumulated seats and flags ZERO of 912 ordinary offence seats.
#:
#: 3.0 AND NOT THE WINDOW'S MIDPOINT, deliberately. At 3.0 the guard catches 25 of 26 and sits 0.45
#: above the offence cutoff, against 0.24 at the midpoint. A backstop that misses one marginal
#: over-accumulation is worth far more than one that fires on a legitimate roster -- which is
#: `unfieldable_last`'s own standing test, "whether it binds on a roster that was never in danger".
#:
#: STILL A CHOSEN NUMBER (`#56`), and stated as one. What measurement provides is the window it has
#: to live in and the shape it has to take; the value inside that window is a convention, the way
#: 1.3's tie-break is. D7(a) -- deriving it from `#30`'s streaming baseline -- remains the end state
#: and is blocked behind `#50`, now written up as D9.
FLEX_GROUP_DEPTH_FACTOR = 3.0


def flex_reachable_ceiling_groups(roster_positions: list[str], held_eligibilities) -> list[dict]:
    """The joint bound for groups joined by a FLEX slot, which `fieldable_ceiling_groups` exempts.

    `fieldable_ceiling` gives no ceiling to a position with flex reach, on the sound ground that a
    spare there can start in a shared slot. That exemption is what lets a roster hold six IDP
    against a single `IDP_FLEX` and be told nothing -- 3.2 measured six of twelve rosters doing it.

    The group's reach is every slot admitting any member: dedicated slots at those positions plus
    every flex slot that admits one of them. The bound is `reach * FLEX_GROUP_DEPTH_FACTOR + 1`, the
    `+ 1` being the same single bye spare the dedicated bound uses. See that constant for why the
    slack is multiplicative and why an additive one was measured to be impossible.

    Returns the same shape `fieldable_ceiling_groups` does, so `unfieldable_last` treats both the
    same way and neither knows which produced a group."""
    slots = collections.Counter(roster_positions)
    flex_slots = {slot: frozenset(eligible) for slot, eligible in FLEX_SLOT_POSITIONS.items()
                  if slots.get(slot)}
    if not flex_slots:
        return []
    out = []
    for members in {frozenset(eligible) for eligible in flex_slots.values()}:
        reach = sum(slots.get(position, 0) for position in members)
        reach += sum(count for slot, admits in flex_slots.items()
                     for count in [slots.get(slot, 0)] if admits & members)
        if not reach:
            continue
        #: Counted on the same rule the dedicated bound uses: a player counts against this group
        #: only when his WHOLE eligibility lies inside it. One who also reaches a position outside
        #: the group can start there instead, so he saturates nothing here.
        held = sum(1 for eligible in held_eligibilities
                   if eligible and frozenset(eligible) <= members)
        out.append({
            "positions": members,
            "slots": reach,
            "ceiling": int(reach * FLEX_GROUP_DEPTH_FACTOR) + 1,
            "held": held,
        })
    return out


def unfieldable_last(scored, picks, players_db, my_roster_id, roster_positions,
                     pool_scope: str = "all"):
    """A sort key, the mirror image of `feasibility_first`: 1 for a candidate at a position this
    roster has already saturated beyond what it can ever field, 0 for everyone else.

    WHAT IT ACTUALLY CLAIMS, stated narrowly because the first draft of this docstring claimed
    more than is true. The arithmetic half is exact: at most `slots(P)` of them can start in any
    given week, and one spare covers the one bye, so beyond `slots(P) + 1` every further body is
    surplus IN EVERY WEEK OF THE SEASON. What that surplus still buys is week-to-week matchup
    churn -- start whichever of them draws the best opponent. That is real, and it is NOT zero.

    The claim is that the churn is worth less than the roster spot, and it rests on one measured
    fact rather than on a constant: for a position with no flex reach and a projection band this
    flat, the same churn is available FREE on the waiver wire, which is precisely what `#30`'s
    derived streaming baseline prices. So this is not pure arithmetic the way `feasibility_first`
    is, and it should not be defended as if it were. It is the roster-count half of the same
    claim `#30` makes about the price, and it stands or falls with the measurement below.

    MEASURED NEED FOR IT, and it is not small. Graded on 2024 REALIZED outcomes
    (`evidence/kdst_streaming/ROOT_CAUSE.md`), the engine finished a 12-team PPR draft with
    **nine defenses and one receiver** in a league with one DEF slot and two WR slots, losing
    0 of 12 seats by a mean of 641 realized points. Eight of the nine defenses could never be
    fielded, and the three starting slots left empty every week are the deficit.

    WHY NO EXISTING TERM STOPS IT. The thirty-two defenses project 109-121 against a replacement
    level of 107.95, so every one of them carries POSITIVE `bpa` while the real tail of a deep
    position prices negative. `displacement_adj` deducts only 6.65 there, because a flat
    position's displacement is as small as its VOR. `need_bonus` is zero once the slot is
    covered. `feasibility_first` never binds, because every starting slot IS filled. Nothing in
    the board knew the ninth defense was unplayable. Raising the replacement level to `#30`'s
    derived streaming baseline moved the hoard from rounds 6-16 to 10-16 and left SEVEN
    defenses, so it is necessary and not sufficient.

    IT IS A BACKSTOP AND MUST STAY ONE, by `feasibility_first`'s own test -- whether it binds on
    a roster that was never in danger. It cannot: the ceiling is the largest count that is not
    PROVABLY wasted, so a roster at or below it is untouched, and one above it is carrying a
    player it cannot play. A position with flex reach has no ceiling here at all.

    Deliberately NOT a value term, for the same reason tier 3 is not: adding it to
    `team_acquisition_value` would make a player's worth depend on who is drafting, which is the
    one thing `universal_value` exists to keep separate. It reorders SELECTION and leaves every
    price untouched.

    THE BOUNDARY THIS DELIBERATELY DOES NOT CROSS, and it is a design commitment rather than a
    limitation:

        The engine does not independently value surplus roster slots for dynasty-specific
        purposes such as insurance, trade liquidity, or developmental stashes unless those
        preferences are explicitly modelled.

    A one-season projected-points ruler contains no information about what a stashed third
    quarterback is worth, so the engine must not pretend to derive it. This is a STRUCTURAL
    constraint -- "the modelled roster depth at this position is full" -- and nothing more. If a
    user wants to carry depth for insurance or liquidity, that belongs in an explicit
    roster-preference layer above the core, set by them, not in a constant chosen here.

    WHY NOT A SOFTER RULE: THE EXPERIMENT AND WHAT IT SETTLED. An "upgrade exemption" was built
    and measured -- demote a surplus body only when he would NOT improve on the worst already
    held, comparing projected points the board already has, no constant invented. It is
    arithmetically clean and SEMANTICALLY WRONG, and one roster showed why. 2023 seat 1 took
    Carr 272.4, then Stafford 264.6, and then the exemption admitted Geno Smith at 267.0 -- an
    "upgrade" of 2.4 points on a quarterback it would never start. Cost: 76 realized points on
    that seat. Nobody designing a dynasty engine means "take a third quarterback whenever he is
    2.4 points better than your second"; that is exploiting the arithmetic definition of
    upgrade, not expressing an intent.

    Making it express the intent needs a notion of MEANINGFULLY better, which is a chosen
    magnitude, which is `#56`. So the exemption was reverted rather than tuned. The full record,
    including the code, is `evidence/kdst_streaming/UPGRADE_EXEMPTION.md` -- kept because the
    machinery to tell "merely another body" from "actually displaces someone" is worth having
    when an explicit roster-preference layer is built.

    MODULE-LEVEL AND PATCHABLE ON PURPOSE: an in-process A/B (engine-measurement skill) switches
    it off by replacing it with one that returns zeros, so both arms run the same code.
    """
    default = pd.Series(0, index=scored.index, dtype=int)
    if my_roster_id is None or not roster_positions or scored.empty:
        return default
    # A ROOKIE DRAFT IS NOT ABOUT THIS SEASON'S LINEUP, so this has no business in one. The
    # whole claim above is that the surplus body cannot be fielded and the churn it buys is free
    # on the wire -- both statements about the CURRENT season. An annual rookie draft acquires
    # future assets against a roster that already exists, and a team holding two quarterbacks
    # has every reason to take a rookie third. Blocking that would be the engine asserting a
    # redraft objective inside the one phase that is explicitly not one.
    #
    # Scoped by pool_scope rather than by is_dynasty: the question is which DRAFT this is, not
    # which league. A dynasty startup is a full draft and the backstop belongs there.
    if pool_scope == "rookies_only":
        return default
    ceilings = fieldable_ceiling(roster_positions)
    if not ceilings:
        return default
    held_eligibilities = []
    for pick in picks:
        if str(pick.get("roster_id")) != str(my_roster_id):
            continue
        info = players_db.get(str(pick.get("player_id"))) or {}
        # #172: eligibility, not the single grouping bucket. MANDATE 2.6: read through the one
        # function that answers this (`#126`).
        #
        # MANDATE 3.2: THE WHOLE SET, not just the single-position case. This used to count a pick
        # only `if len(eligible) == 1`, on the stated grounds that a player reaching a shared slot
        # is not saturating a dedicated one -- true, but that is not what the test asked. An edge
        # rusher eligible at {DL, LB} in a league with dedicated DL and LB slots and no IDP_FLEX
        # reaches no shared slot whatever, and was counted at NO position at all. Measured by the
        # battery on HEAVY_IDP: ten rosters over the ceiling, each by exactly its number of
        # multi-eligible holdings. `fieldable_ceiling_groups` asks the right question -- does this
        # man reach anything WITHOUT a ceiling -- and bounds the group he does reach.
        held_eligibilities.append(player_eligible_positions(info))
    saturated = set()
    #: D7: BOTH bounds, and they are deliberately separate functions rather than one widened. The
    #: dedicated bound is exact arithmetic about slots that admit one position; the flex-reachable
    #: one carries a chosen depth factor. Keeping them apart keeps that difference legible, and
    #: means the certified dedicated half is untouched by the half that needed a convention.
    for group in (fieldable_ceiling_groups(ceilings, held_eligibilities)
                  + flex_reachable_ceiling_groups(roster_positions, held_eligibilities)):
        if group["held"] >= group["ceiling"]:
            saturated |= group["positions"]
    if not saturated:
        return default

    def demoted(player_id) -> int:
        """ASKED OF ELIGIBILITY, NOT OF THE PRIMARY BUCKET (`#172`).

        Reading `scored["position"]` would demote a WR/RB dual on his primary label alone. In a
        league whose RB and WR slots are both dedicated, a roster holding two running backs
        would then sink a player who could still fill an empty WR slot -- the exact defect
        `undraftable_positions` carried until it was repaired to ask the question the pool
        admits on. He is demoted only when EVERY position he reaches is saturated, which for a
        single-position candidate is the same test as before.

        A row whose eligibility cannot be read at all is NOT demoted. Absence is not evidence
        of surplus.
        """
        info = players_db.get(str(player_id)) or {}
        eligible = player_eligible_positions(info)          # MANDATE 2.6: one reader (`#126`)
        if not eligible:
            return 0
        # A flex-reachable position never enters `saturated` (it has no ceiling), so a subset
        # test also guarantees he reaches no position this backstop has no opinion about.
        return 1 if eligible <= saturated else 0

    if "player_id" not in scored.columns:
        # Fall back to the primary bucket rather than returning a wrong answer silently -- and
        # say so, because a board without player_id would be a shape nothing else here expects.
        return scored["position"].map(
            lambda position: 1 if position in saturated else 0).astype(int)
    return scored["player_id"].map(demoted).astype(int)


def compute_draft_board(
    merger: DataMerger,
    players_db: dict[str, dict],
    picks: list[dict],
    my_roster_id,
    league: dict,
    *,
    mode: str = "auto",
    upside_round: int = UPSIDE_MODE_DEFAULT_ROUND,
    upside_rule: str = UPSIDE_RULE_ROUND,
    sleeper_projections: Optional[dict[str, dict]] = None,
    pool_scope: str = "all",
    demand_picks: Optional[list[dict]] = None,
    sleeper_basis: str = SLEEPER_BASIS_WEEKLY,
    #: #30. {week: {player_id: {stat: projection}}} for the season being drafted, as
    #: SleeperClient already fetches on its way to a season sum. Used for exactly one thing:
    #: deriving the streaming replacement floor for STREAMABLE_POSITIONS. None (the default)
    #: keeps the previous behaviour EXACTLY -- no floor is computed and no level moves -- so
    #: every existing caller and every test is untouched until it passes this.
    weekly_projections: Optional[dict] = None,
) -> list[dict]:
    """The live recommendation board: every undrafted, Draft-Sharks-valued player, ranked
    best pick first, with every scoring layer broken out separately -- universal_value
    (what any manager at this draft would compute), need_bonus, eligibility_bonus,
    depth_exposure and displacement_adj (the four team-specific terms, each paired with the
    basis that produced it where one exists; the last is non-positive, see
    displacement_adjustments), the final team_acquisition_value used to rank, and confidence (never
    folded into either value). See module docstring for why value is split into two numbers
    instead of one. projected_points is the raw season point projection universal_value's own
    VOR anchor is built from (see ARCHITECTURE section) -- exposed directly, independent of the
    scarcity-adjusted score, since "who's simply projected to score the most" is a real,
    separate question a manager may want to weigh on its own terms, not something that should
    only ever be visible after replacement-level math has already been applied to it. None
    when no real points source exists for that player (the trade_value-fallback case) -- never
    fabricated. mode: "auto" switches to upside scoring once the current round reaches
    upside_round, "balanced" or "upside" force one or the other regardless of round.

    THERE IS NO SUCH TOGGLE. This read "the toggle this was built for -- see app.py's Draft Room
    view", and app.py contains no mode toggle at all: it passes no `mode=` to any `build_snapshot`
    call, so the human's board is ALWAYS balanced and the forcing parameters are reachable only
    from the battery and from `simulate_opponent_picks`. A docstring pointing a reader at a control
    that does not exist is worse than silence -- it is the reason `0.5` reads as a surprise rather
    than as a known gap. Whether the toggle SHOULD exist is an owner question (`#184`); that it
    does not is a fact, and this is where a reader of this function finds it out.

    pool_scope: "all" (default),
    "rookies_only" (the annual rookie draft), or "veterans_only" -- see
    build_available_pool's docstring; who counts as a rookie is detected from KeepTradeCut's

    demand_picks: an OPTIONAL separate pick history for replacement_levels' remaining-demand
    accounting (drafted_counts) and upside-mode round detection -- everything else (pool
    filtering via `picks`, and need_bonus/eligibility_bonus via my_filled/my_roster_players,
    both still read from `picks`) is unaffected. None (the default) reuses `picks` for this
    too, identical to every caller's behavior before this parameter existed.

    Exists specifically for a rookie draft run against a team's REAL pre-existing roster: pass
    the team's full history (veteran roster + rookie picks so far) as `picks`, so need_bonus/
    eligibility_bonus see the team's actual roster construction, but pass demand_picks scoped
    to ONLY the current rookie draft's own picks. Without this split, seeding `picks` with a
    real prior-season startup draft's full history collapses replacement_levels' remaining-
    demand model for whichever positions that EARLIER, separate draft phase happened to
    exhaust (WR/RB in a normal startup) while leaving a lightly-drafted position (QB in a 1QB
    league) with artificially high headroom -- confirmed directly: a backup-tier rookie QB
    outranked a legitimate rookie WR, and a real day-one rookie RB scored a negative
    universal_value, purely from this history-scope confusion, not from anything about the
    players themselves. replacement_levels' own remaining-demand math is correct FOR ONE
    CONTINUOUS DRAFT (see its own docstring); it was never built or validated for two separate
    draft phases sharing one drafted_counts tally, which is exactly the shape a real annual
    rookie draft run against a real veteran roster has.
    own source data, not a maintained list."""
    roster_positions = league.get("roster_positions") or []
    # How many picks this draft actually has. Absent for callers that never knew it,
    # in which case feasibility_first says so and falls back explicitly (#161).
    draft_rounds = league.get("draft_rounds")
    usable_positions = league_usable_positions(roster_positions)
    is_dynasty = (league.get("settings") or {}).get("type") == 2

    drafted_ids = {str(p.get("player_id")) for p in picks if p.get("player_id")}
    scoring_settings = league.get("scoring_settings")
    pool = build_available_pool(
        merger, players_db, drafted_ids, usable_positions,
        sleeper_projections=sleeper_projections, scoring_settings=scoring_settings,
        pool_scope=pool_scope, sleeper_basis=sleeper_basis,
    )
    if pool.empty:
        return []

    # MANDATE 4 / `#126`: one derivation, and the order of authority is stated where it lives.
    # This spelled `total_rosters or len({roster_id}) or 1` while the Draft Room spelled
    # `len(round_1_order)` a few lines from a `total_rosters` read of its own.
    num_teams = lc.team_count(league, picks=picks)
    demand_source = picks if demand_picks is None else demand_picks
    # THE ROUND BEING DRAFTED, not the one already finished (#52 phase 6). This was
    # `max(round of completed picks)`, which lags by one at every round boundary: with 168 picks
    # complete in a 12-team draft the next pick is 15.01, and this said 14. That is what decides
    # `use_upside` below, so mode="auto" switched to upside scoring one pick LATE -- the first
    # pick of every round after the switch was valued under the other regime, and
    # draft_simulation._picks_by_mode reported a split (168/132) that the trajectory did not
    # produce (169/131).
    #
    # `n` completed picks means the next is n // teams + 1. num_teams is derived just above from
    # the league itself, and falls back to the old reading if it cannot be determined at all.
    # MANDATE 4 / `#126`: the arithmetic is league_config.round_of's. The FALLBACK stays here,
    # because reading a pick's own recorded round is a different source and belongs to the caller
    # that has one -- round_of returns None rather than guessing.
    current_round = (
        (lc.round_of(len(demand_source), num_teams) if (demand_source and num_teams) else None)
        or (max((p.get("round") or 1) for p in demand_source) if demand_source else 1)
    )
    use_upside = mode == "upside" or (mode == "auto" and current_round >= upside_round)
    # NOTE: a `drafted_counts = _drafted_counts_by_position(demand_source, players_db)` line
    # sat here until an audit sweep for computed-and-discarded locals found it. Commit 05a4abb
    # ("Decompose remaining demand into its exact and inferred halves") removed the
    # drafted_counts parameter from replacement_levels, horizon_replacement and
    # _attach_waiting_cost -- every consumer -- and left the producer standing. The census was
    # recomputed on every board build and read by nothing. Removed; the demand model below is
    # the live path, and the test that used to prove demand_picks reaches the accounting now
    # proves it against that path instead of against the dead one.
    #
    # WHO ACTUALLY WINS THIS LEAGUE'S FLEX SLOTS (#216), measured once per board from the FULL
    # pool -- roster_points_lookup's map, which is every player this pool can price whether
    # drafted or not, remembered under the same fingerprint as the pre-draft anchor. The full
    # pool, not the remaining one, deliberately: the share is a STRUCTURAL property of the
    # league and its player universe, and the draft's drain is already carried by
    # remaining_starter_demand below. Measuring it live would count the same drain twice.
    #
    # None when it cannot be measured; starter_slot_counts then falls back to the even split
    # and slot_share_basis says so, rather than handing anyone a number they cannot tell from
    # a measured one.
    flex_occupancy = board_flex_share(
        roster_points_lookup(
            merger, players_db, usable_positions, roster_positions, num_teams,
            sleeper_projections=sleeper_projections, scoring_settings=scoring_settings,
            pool_scope=pool_scope, sleeper_basis=sleeper_basis,
        ),
        players_db, roster_positions, num_teams,
    )

    # The EXACT half, computed once per board and shared by both replacement anchors below.
    # Per-team, bounded, order-invariant, and able to reach exactly zero -- see
    # remaining_starter_demand. Nothing inferred is mixed in here.
    starter_demand = remaining_starter_demand(
        roster_positions, num_teams, demand_source, players_db, flex_occupancy)

    # bpa anchor -- see module docstring's ARCHITECTURE section in full for why this is VOR
    # in raw projected POINTS (never Draft Sharks' trade_value/composite scale directly),
    # scaled LINEARLY (never percentile-ranked) against the largest VOR gap actually present.
    #
    # Two real points sources, tried in order, both scored under THIS league's actual
    # scoring_settings rather than trusting either vendor's own pre-computed point total:
    #   1. Draft Sharks' own season projection (offense; already the app's trusted number).
    #   2. Sleeper's native weekly projection (covers IDP too), extrapolated to a rough
    #      season-equivalent -- see SLEEPER_WEEKLY_TO_SEASON_FACTOR's own docstring.
    # Only when NEITHER source has anything for a position does this fall back to a VOR
    # computed from trade_value instead of points -- using the exact same remaining-demand
    # replacement-rank logic, and folded into the SAME shared linear scale as the points-
    # anchored group below, not given its own separate range (see module docstring on why a
    # separate per-position range was the other half of the original IDP bug).
    has_proj = _derive_points_and_source(pool)

    # NaN, not 0.0: a row whose position has no starter-demand replacement level has no VOR,
    # and 0.0 would say "exactly at replacement" -- a claim, where there is an absence.
    pool["_vor"] = float("nan")
    # Which anchor each row's price ends up resting on. Live demand is the normal case; a
    # position whose league-wide starter demand is exhausted keeps being priced against its
    # PRE-DRAFT level instead of falling out of the board entirely (see
    # predraft_replacement_anchor for the measured inversion that motivates this). The two are
    # different strengths of claim, so they are recorded as different values rather than
    # collapsed into one indistinguishable price.
    pool["replacement_basis"] = REPLACEMENT_BASIS_LIVE_DEMAND
    _anchored: set = set()
    _anchor_cache: dict = {}

    def _anchor(value_col, floors, streaming=None):
        """Built at most once per board, and only if some position actually needs it -- the
        pre-draft pool is a second full pool construction, not something to do every build.

        `streaming` is passed by the POINTS caller only, for the same reason `floors` is: the
        trade_value branch prices on a vendor composite scale where a points figure means
        nothing (`#30`)."""
        if value_col not in _anchor_cache:
            _anchor_cache[value_col] = predraft_replacement_anchor(
                merger, players_db, usable_positions, roster_positions, num_teams, value_col,
                sleeper_projections=sleeper_projections, scoring_settings=scoring_settings,
                pool_scope=pool_scope, startable_floors=floors, sleeper_basis=sleeper_basis,
                streaming_floors=streaming,
            )
        return _anchor_cache[value_col]
    pool["_season_proj_pct"] = 50.0
    pool["_proj3yr_pct"] = 50.0
    # Does this row carry a REAL multi-year outlook at all? time_horizon_adj is a DIFFERENCE
    # between two percentiles, and a "neutral" 50.0 standing in on one side of a difference is
    # not neutral -- against a genuinely low season percentile it reads as "this player's
    # future is far better than his present," manufacturing a growth signal from missing data.
    # (Measured: team defenses, whose season points sit far below offensive skill players,
    # picked up a spurious +6.5 average from exactly that.) Neutrality has to be expressed on
    # the ADJUSTMENT, not on one of its inputs -- see score_row.
    pool["_has_3yr"] = pool["proj_3yr"].notna()

    # Cliff-anchored QB replacement, superflex only (see qb_startable_floor/replacement_levels)
    # -- applied only to the points-anchored path: the startability threshold is in projected
    # points, so it means nothing against the trade_value fallback's different units.
    startable_floors = None
    if "SUPER_FLEX" in roster_positions:
        qb_floor = qb_startable_floor(merger)
        if qb_floor is not None:
            startable_floors = {"QB": qb_floor}

    # #214/F3: declared OUTSIDE the branch. A board with no projected rows at all skips the
    # branch entirely, and the stamp below would then reference a name that was never bound --
    # an absence-shaped bug inside the fix for an absence-shaped bug.
    _pool_truncated: set = set()
    #: THE SAME RECORDING, ON THE OTHER BRANCH (#52 phase 7.3, W2-05). The trade_value branch
    #: below ranks its own pool for a replacement level exactly as the points branch does, and
    #: the clamp in replacement_levels (`idx = min(rank - 1, len(at_pos) - 1)`) fires there for
    #: the same reason -- but it was called without `truncated_out`, so when the rank ran past
    #: the end of a short priced list nothing recorded it, and the row went out stamped
    #: `live_starter_demand`: the bottom of a two-row list presented as a player this league's
    #: starter demand was measured against.
    #:
    #: A SEPARATE SET, not the one above, because the two branches price DISJOINT rows
    #: (`has_proj` against `~has_proj`). Truncation is a property of the list that was ranked,
    #: so sharing one set would stamp a position truncated in points onto trade-value rows whose
    #: own list was fine, and the reverse.
    _tv_truncated: set = set()
    # Bound outside the branch for the same reason as _pool_truncated: the displacement term
    # (#216) reads the points levels after the branch, and a board with no projected rows has
    # none -- an empty dict, not an unbound name.
    point_replacement: dict[str, float] = {}
    #: #35. Positions whose level was capped at the best player left, bound outside the branch for
    #: the same reason point_replacement is: a board with no projected rows must reach the basis
    #: stamping below with a real value rather than an unbound name.
    _best_remaining_capped: set = set()
    # Bound before the branch for the same reason point_replacement is: a board with no
    # projected rows must reach the code below with a real value, not an unbound name.
    streaming_floors: Optional[dict[str, float]] = None
    if has_proj.any():
        proj_pool = pool[has_proj].copy()
        # #30. Derived from the drafted season's OWN published weekly projections, so the same
        # construction is legitimate live and in a backtest. ONLY on the points branch: a
        # streaming baseline is a season point total, and the trade_value branch below prices
        # on a vendor composite scale where a points figure means nothing -- exactly the
        # reasoning that keeps startable_floors off that branch too.
        streaming_floors = streaming_replacement_levels(
            weekly_projections, scoring_settings or {}, players_db,
            STREAMABLE_POSITIONS, roster_positions, num_teams,
        ) if weekly_projections else None
        point_replacement = replacement_levels(
            proj_pool, "_points", roster_positions, num_teams, starter_demand,
            startable_floors=startable_floors, truncated_out=_pool_truncated,
            streaming_floors=streaming_floors,
        )
        _anchored |= _fill_omitted_from_anchor(
            point_replacement, set(proj_pool["position"].unique()), startable_floors,
            lambda: _anchor("_points", startable_floors, streaming_floors),
        )
        # #35, AFTER the anchor fill and BEFORE `_vor`, and both halves of that matter. After,
        # because the level most often worth capping is the one the anchor just installed; before,
        # because `_vor` is the first thing that spends it. ONLY the points branch: the cap
        # compares a level against a season-points bound, and the trade_value branch below prices
        # on a 0-100 vendor scale where that comparison means nothing -- the same reasoning that
        # keeps startable_floors and streaming_floors off that branch.
        _best_remaining_capped |= cap_levels_at_best_remaining(
            point_replacement, proj_pool, streaming_floors)
        pool.loc[has_proj, "_vor"] = proj_pool.apply(
            lambda r: (r["_points"] - point_replacement[r["position"]])
            if r["position"] in point_replacement else float("nan"),
            axis=1,
        ).values
        # Only rows that ACTUALLY carry a 3yr outlook get a real percentile here; everything
        # else keeps the neutral 50.0 default set above, which makes time_horizon_adj resolve
        # to ~0 (no opinion) rather than to a penalty.
        #
        # This previously fillna'd the missing values with the pool MINIMUM, which
        # percentile-maps to ~0 and therefore applied a systematic NEGATIVE time_horizon_adj
        # in dynasty leagues -- reading "we have no multi-year outlook for this player" as
        # "this player has a bad multi-year outlook." Those are different statements, and the
        # module's own rule everywhere else is that absent data must not be turned into a
        # fabricated signal. The 50.0 default a few lines above is already this module's
        # stated intent for an unknown outlook; the minimum-fill was the accident.
        #
        # MANDATE 3.1: BOTH PERCENTILES OVER ONE POPULATION. The difference of two ranks taken
        # over different populations is not a difference of ranks. `_season_proj_pct` was a
        # percentile over EVERY row carrying a points projection while `_proj3yr_pct` was one over
        # only the rows carrying `proj_3yr` -- a subset of it. So a player's season standing was
        # his rank among 292 and his three-year standing his rank among 259, and time_horizon_adj
        # subtracted one from the other. The extra rows are the ones the vendor publishes with no
        # multi-year outlook and they sit LOW (median 96.0 points), so including them lifted every
        # matched row's season percentile and biased the difference DOWNWARD. Measured on the
        # owner's own league: mean time_horizon_adj -0.6154 against -0.0322 once paired, 254 of
        # 259 rows moving, 70 by more than a point, 27 changing sign.
        #
        # AND THE CLAIM THAT USED TO STAND HERE IS WITHDRAWN. It read: "Provably a no-op for every
        # source committed at the time of this change: zero rows in the real baseline carry a
        # points projection WITHOUT a proj_3yr alongside it", which is what made the mismatch
        # invisible -- with one population the subtraction is sound. Measured across every arm
        # league_matrix builds: 259 of 259 on all of them EXCEPT the two CAPTURE_owner_league
        # arms, which price K and IDP and carry 292 against 259. True when written, false now,
        # most likely falsified by #180 routing K/DEF/IDP through league-scored points.
        #
        # ONE POPULATION RATHER THAN A SECOND COLUMN (#126). The only readers of this pair are
        # time_horizon_adj and upside_score's growth term, and both exist to subtract one from the
        # other -- so "the season percentile among the rows that ALSO carry a three-year number"
        # is what this column is for, and giving it that definition leaves both readers correct
        # without either of them changing a line. A row with points and no `proj_3yr` now keeps
        # the neutral 50.0 on BOTH halves; both readers gate on `_has_3yr` and never look.
        #
        # NOT JUSTIFIED BY A CHANGE IN RECOMMENDATIONS -- 3.1 says so in as many words, and the
        # measurement agrees. Effect on every board today is zero: the only arms whose populations
        # differ are the two owner-league arms, whose capture carries no dynasty flag, so
        # `is_dynasty` is False and time_horizon_adj is never applied there at all; on every other
        # arm the two populations are the same set and this is a provable no-op. It is right
        # because a difference of ranks needs one population, and it begins to matter the moment
        # that capture gains its dynasty flag.
        has_3yr = proj_pool["proj_3yr"].notna()
        if has_3yr.any():
            paired = proj_pool.loc[has_3yr]
            pool.loc[paired.index, "_season_proj_pct"] = _percentile_map(paired["_points"]).values
            pool.loc[paired.index, "_proj3yr_pct"] = _percentile_map(paired["proj_3yr"]).values

    if (~has_proj).any():
        no_proj_pool = pool[~has_proj].copy()
        # `startable_floors` is deliberately NOT passed and that asymmetry is correct: the floors
        # are a startability threshold in PROJECTED POINTS, and this branch ranks a 0-100
        # trade-value scale, where a points threshold means nothing. `truncated_out` is not like
        # that -- it records whether a rank ran off the end of a list, which is a fact about the
        # list and carries no units at all.
        tv_replacement = replacement_levels(
            no_proj_pool, "trade_value", roster_positions, num_teams, starter_demand,
            truncated_out=_tv_truncated,
        )
        # Only positions that actually have a trade value to be priced against can NEED the
        # pre-draft anchor. A position where no remaining row carries one is not "exhausted
        # demand" -- it is a position nothing can price at all, and asking for the anchor there
        # builds a whole second pool (~544ms) to answer a question with no answer, breaking the
        # laziness test_no_anchor_is_built_when_no_position_needs_one pins.
        _anchored |= _fill_omitted_from_anchor(
            tv_replacement,
            set(no_proj_pool.loc[no_proj_pool["trade_value"].notna(), "position"].unique()),
            None,
            lambda: _anchor("trade_value", None),
        )
        pool.loc[~has_proj, "_vor"] = no_proj_pool.apply(
            lambda r: (r["trade_value"] - tv_replacement[r["position"]])
            if r["position"] in tv_replacement else float("nan"),
            axis=1,
        ).values

    # ONE shared number line across both groups -- the actual fix for the cross-positional
    # compression bug (see module docstring). A trade_value-based VOR is numerically much
    # smaller than a points-based one, so a thin-demand IDP fallback can't out-compete a
    # well-projected offensive player just because it locally looked like "the best of its own
    # small group." Read the module docstring's #152 paragraph before treating that ceiling as
    # a demand judgment: these are two different UNITS sharing a line, and in a heavy-IDP
    # league the ceiling is mostly the unit rather than the demand.
    if _anchored:
        pool.loc[pool["position"].isin(_anchored), "replacement_basis"] = REPLACEMENT_BASIS_PREDRAFT
    # #35 BESIDE the basis, never over it. The first version overwrote `replacement_basis` with a
    # "best_remaining" token and three tests caught it: `predraft_anchor` went UNREACHABLE on two
    # real fixtures, because a position that gets the anchor is very nearly the same population
    # whose anchor the pool has drained past. Which authority selected the level and whether it was
    # then corrected are two different facts and both are true; one token can only carry one.
    pool["replacement_level_capped"] = pool["position"].isin(_best_remaining_capped)
    # THE FLOOR IS NOT DEMAND (#185). replacement_levels' startable_floors branch counts how
    # many remaining players clear a projection threshold; it never reads `demand` at all (see
    # the `if floor is not None` arm). Every superflex QB row was nonetheless labelled
    # "live_starter_demand" -- the #166 shape at the point a person reads it, and failing
    # toward the stronger claim, because "this league's starter demand set this price" is a
    # bigger assertion than "a startability threshold did".
    #
    # DERIVED, never hand-listed (#126): a position took the floor branch exactly when it was
    # handed a floor AND came back with a level. One that was handed a floor and declined has
    # no level and therefore no basis to state. Restricted to `has_proj` because the
    # trade_value fallback calls replacement_levels with NO floors at all, so a QB priced
    # there really did get his level from demand and must keep saying so.
    _floor_priced = {p for p in (startable_floors or {}) if p in point_replacement}
    if _floor_priced:
        pool.loc[has_proj & pool["position"].isin(_floor_priced),
                 "replacement_basis"] = REPLACEMENT_BASIS_STARTABLE_FLOOR
    # #214/F3, applied AFTER the floor stamp because it is the WEAKEST claim available and must
    # not be overwritten by a stronger one: this position's replacement is the bottom of a short
    # priced list, not a player anyone measured demand against. Binds at no position on THIS
    # branch on the real rulebook today (86 DL, 85 LB, 130 DB price in an IDP league); the
    # branch below is where it does bind.
    if _pool_truncated:
        pool.loc[has_proj & pool["position"].isin(_pool_truncated),
                 "replacement_basis"] = REPLACEMENT_BASIS_POOL_TRUNCATED
    # ...and the same stamp for the branch that prices the other half of the pool. THIS is the
    # branch the clamp actually binds on (W2-05): the trade_value call above was the one call
    # in this function that never received a collector, so the two LB rows an IDP board prices
    # off a two-long list against a demand of 24 went out claiming live starter demand. The
    # omission was invisible to every behavioural test here, because the branch that HAD the
    # collector produced the evidence and the branch that lacked it produced silence -- which
    # is exactly what a passing absence assertion looks like.
    #
    # Scoped to `~has_proj`, and the two sets kept separate, for the reason the sets exist:
    # each branch may only speak about the rows it priced. Merging them would let a position
    # clamped on trade_value stamp the points-priced rows at the same position, which on an
    # IDP board is 2 rows' fact relabelling 85 rows' price.
    if _tv_truncated:
        pool.loc[(~has_proj) & pool["position"].isin(_tv_truncated),
                 "replacement_basis"] = REPLACEMENT_BASIS_POOL_TRUNCATED
    # replacement_basis EXPLAINS a price. A row that got no price has nothing for it to
    # explain, and saying "live_starter_demand" there asserts that this league's starter
    # demand produced a number it did not produce -- the #166/#185 shape, a label crossing a
    # layer without the quantity that gives it meaning. Absence gets the absence value.
    #
    # This became load-bearing with the admission widening: a row can now reach the board on
    # evidence that the player is real (a rookie, or a man on an NFL roster) while carrying no
    # priceable input at all, so the unpriced case went from a rarity to a routine state.
    pool.loc[pool["_vor"].isna(), "replacement_basis"] = None
    pool["bpa"] = _scale_vor_to_bpa(pool["_vor"])
    # THE MIRROR OF THE LINE ABOVE, and the repair for a REGISTERED INVARIANT THAT WAS FALSE.
    #
    # `replacement_basis` explains a price, so a row with no price must not carry one -- that is
    # the line above. The other half is that the absence must then be STATED, because
    # `absence_kind` is what says why a blank is blank. It was not stated, and test_absence_kind
    # asserts over EVERY row that `absence_kind is not None` iff `bpa is None`.
    #
    # MEASURED BREACH, twice and independently: 8 rows on a drained 12T_ppr_SF board (the top 40
    # QBs by league-scored season projection drafted) and 10 on a drained 10T_ppr_SF final board.
    # All QB, every one `bpa=None` with `absence_kind=None`, and `pick_debate` printed "NOT PRICED"
    # for exactly those rows with no reason beside it. The guard could not see it: its fixture is an
    # OPENING board in a NON-SUPERFLEX league, where `startable_floors` is never produced at all,
    # so the violating population is structurally unreachable there. The test passed by sampling
    # the wrong board -- the #52 shape, with the ratchet built to catch it standing still.
    #
    # WHY `_derive_points_and_source` CANNOT DO IT, and is right not to try: those rows HAVE a
    # projection, so their `bpa_source` is a points source rather than NO_PRICEABLE_INPUT and its
    # one branch correctly skips them. Its own comment gives the reason -- "whether a position has
    # a replacement level is decided later against the league's own demand" -- and that reason
    # stands. This is where it is decided, so this is where it is said.
    #
    # DERIVED, not re-derived (#126): a row that arrives here WITH a priceable input and still has
    # no `_vor` got there for exactly one reason, that its position received no replacement level,
    # which is ABSENCE_NO_REPLACEMENT's own definition. `.isna()` is the same predicate the line
    # above uses, not a second reading of the same two columns.
    #
    # A ROW THAT ALREADY CARRIES A KIND KEEPS IT. `no_input` is the first and stronger fact about a
    # row nothing could price at all; overwriting it here would trade a true statement about
    # coverage for a true statement about levels and lose the one that matters more.
    #
    # DISCLOSURE, NOT VALUATION. Nothing reads `absence_kind` into a score, an ordering or a pick,
    # and `final_score` on these rows is None either way. Whether an anchor should fill a
    # startable-floor decline at all is #50's question, and is untouched.
    pool.loc[pool["_vor"].isna() & pool["absence_kind"].isna(),
             "absence_kind"] = ABSENCE_NO_REPLACEMENT

    if upside_rule == UPSIDE_RULE_CROSSING:
        # #261. Deliberately decided HERE and not beside the round rule at the top: `_vor` does
        # not exist until the line above, and this rule is a function of it.
        #
        # THE TWO ZEROS, and the bug the first draft of this branch shipped. `not (_vor > 0).any()`
        # is True in two different worlds: every measurable candidate priced at or below its
        # replacement level (the board is EXHAUSTED -- what this rule means), and no candidate
        # was measurable at all (the board is UNPRICEABLE -- which says nothing about depth).
        # `> 0` yields False for NaN, so the two collapse. The first draft's own comment named
        # that hazard in as many words and the code underneath it did exactly what the comment
        # forbade, which is how #187's and #203's defects read before they were found.
        #
        # So exhaustion is asserted only where there is something to see. With nothing
        # measurable the round rule's answer stands untouched: an absent measurement may not
        # move the mode, in either direction.
        measurable = pool["_vor"].notna()
        if bool(measurable.any()):
            use_upside = mode == "upside" or (
                mode == "auto" and not bool((pool.loc[measurable, "_vor"] > 0).any()))

    if use_upside:
        scored = pool.join(pd.DataFrame(list(pool.apply(upside_score, axis=1))))
        scored["mode"] = "upside"
        scored["projected_points"] = scored["_points"]
        # universal_value is a ROLE, not a formula: "the team-agnostic value of this player,"
        # which is what every consumer outside this module reads it for (draft_strategy ranks
        # an opponent's remaining pool by it, draft_counterfactual takes its argmax as BPA,
        # roster_diagnostics passes the NAME of this column into replacement_levels,
        # pick_synthesis separates it from team_acquisition_value to detect context
        # elevation). In balanced mode that role is filled by bpa + time_horizon_adj +
        # risk_adj. In upside mode it is filled by final_score directly: upside_score reads
        # nothing off the roster -- it returns only {final_score, growth_signal, confidence}
        # from the row's own bpa and growth -- so there is no need_bonus or eligibility_bonus
        # separated out of it to subtract back off, and the layer identity
        # team_acquisition_value == universal_value + need_bonus + eligibility_bonus +
        # depth_exposure holds with all three team-specific terms at 0.0. depth_exposure is
        # additionally never even COMPUTED on this path (the solve happens below this return),
        # so upside mode pays nothing for a term it does not use. It is deliberately NOT the same NUMBER as a balanced
        # board's universal_value for the same player, and must never be compared across
        # modes -- see this module's docstring on upside mode being a different valuation.
        #
        # Emitted here rather than defaulted at each read site because the two branches used
        # to return two different row schemas with nothing declaring that: five production
        # sites indexed row["universal_value"] unguarded, two guarded it inline with the same
        # reasoning duplicated, and the rest crashed. One owner of the shape is the fix; the
        # per-position decomposition terms (time_horizon_adj, risk_adj) stay absent because
        # upside_score genuinely never computes them and emitting 0.0 would fabricate them.
        scored["universal_value"] = scored["final_score"]
        # #107: the provenance of the row's IDENTITY, carried to the board instead of dropped.
        scored["identity_basis"] = [
            identity_basis(path, verified)
            for path, verified in zip(pool.get("_match_path", pd.Series(None, index=pool.index)),
                                      pool.get("_match_verified", pd.Series(False, index=pool.index)))
        ]
        _attach_waiting_cost(scored, pool, roster_positions, num_teams, demand_source, players_db)
        # kind="stable" + player_id as an explicit tiebreaker: without both, two players
        # landing on the exact same rounded final_score could rank in either relative order
        # depending on players_db's own dict iteration order (pool's own row order traces
        # straight back to that, via build_available_pool's `for player_id, info in
        # players_db.items()`) -- confirmed directly: reversing players_db's key order
        # reordered 37 of ~500 real-baseline rows, all of them exact final_score ties, before
        # this fix. player_id makes the tiebreak itself deterministic and independent of input
        # order; kind="stable" alone (pandas' default is unstable quicksort) only fixes
        # repeat-call determinism on a FIXED input order, not this. Never changes any
        # player's own computed values -- only which of several exactly-tied players a human
        # sees listed first.
        # #154 tier 3 applies in UPSIDE MODE TOO, and here it matters most: upside scoring
        # zeroes every team-specific term (see the layer identity above), so this branch has no
        # roster awareness of any kind -- and mode="auto" enters it at UPSIDE_MODE_DEFAULT_ROUND,
        # which is exactly when the last starting slots are still open. The battery caught two
        # unfillable rosters in explicit upside mode against zero in balanced.
        scored["_feasible"] = feasibility_first(scored, picks, players_db, my_roster_id, roster_positions,
                                              draft_rounds=draft_rounds)
        scored["fills_required_slot"] = scored["_feasible"] == 0
        # The mirror backstop, BELOW feasibility and ABOVE value. See unfieldable_last: a no-op
        # until this roster holds more of a dedicated position than it can ever field, at which
        # point the choice is not between two values -- one of them is a player who cannot play.
        scored["_unfieldable"] = unfieldable_last(scored, picks, players_db, my_roster_id,
                                                  roster_positions, pool_scope=pool_scope)
        scored["cannot_be_fielded"] = scored["_unfieldable"] == 1
        # D5 / task `#37`: A STATED CONVENTION FOR THE FLAT REGIONS, not a discovered one.
        #
        # `bpa` collapses to 0.00 board-wide once positional demand is exhausted (upside_score's
        # own comment measures that), so late upside boards carry large exactly-tied blocks:
        # MEASURED at 116 tied rows of 240 in round 8, 49 of 120 in round 18. The residual order
        # inside a block was `player_id` -- deterministic since the fix described above, and
        # arbitrary, because a Sleeper player id is a registration number. 1.3's precedent is that
        # a residual tie may be settled by a CONVENTION where the convention is stated; this is
        # that statement.
        #
        # THE CONVENTION: among candidates this board cannot distinguish, prefer the one projected
        # to score more this season. `projected_points` is already on the row, already rendered,
        # and is the quantity `bpa` is built from -- so a reader can see why two tied rows are
        # ordered as they are. `player_id` stays LAST, because a convention still needs a
        # deterministic floor under it (two players can tie on both).
        #
        # WHAT WAS MEASURED AND DECLINED. The balanced board's `universal_value` resolves 87.8% of
        # tied rows against `projected_points`' 58.8% (769 tied rows over seven board states). It is
        # not used, and the reason is `#126`: importing it would put a SECOND notion of
        # team-agnostic value on a board whose `universal_value` is already defined as
        # `final_score` itself (see the layer identity above). What that 29 points buys is which of
        # two equal rows a person reads second, and an architectural rule is not worth that.
        # ONE LINE, matching the balanced branch, because `invariant_confirmation`'s anchors are
        # single-line by construction (`apply_mutation` replaces per line to preserve indentation).
        # Wrapped across two lines this sort was unreachable by the harness -- see that file's note.
        results = scored.sort_values(["_feasible", "_unfieldable", "final_score", "projected_points", "player_id"],
                                     ascending=[True, True, False, False, True], kind="stable")
        return _records_with_normalized_nan(results[BALANCED_BOARD_COLUMNS])

    my_filled = _team_starters_filled(picks, players_db, my_roster_id, roster_positions)
    # DELIBERATELY THE EVEN SPLIT, not the measured share the demand model above uses, because
    # this answers a DIFFERENT QUESTION and I got that wrong once already.
    #
    # replacement_levels asks "what does the LEAGUE'S SUPPLY hand me for free at a slot of this
    # kind" -- a question about who wins these slots league-wide, which fielded_flex_occupancy
    # measures. need_bonus asks "how many of MY OWN starting slots can this player fill", and a
    # WR/RB/TE flex genuinely is open to my tight end whatever the rest of the league does with
    # theirs. Feeding the league-wide occupancy in here would tell my roster it has no flex slot
    # for a position that simply tends to lose those slots elsewhere.
    #
    # Measured, not reasoned into place after the fact. Routing the occupancy here moved
    # need_bonus's flex component (TE 0.667 -> 0.0, WR 0.667 -> 1.667 in 12T_ppr) and tripped
    # cliff_protection's reachability guard, whose firing share went 0.42 -> 0.58; asking the
    # own-slots question here brings that back inside its bound. It did NOT explain the other
    # guard that went red in the same run -- rival_premium ceasing to clear one team-term's cap
    # -- which moved the WRONG WAY under this revert (10.04 -> 9.25) and is therefore downstream
    # of the ANCHOR, not of need_bonus. That one is its own finding and is not repaired here.
    #
    # It used to read starter_slot_counts(roster_positions) -- the league's slot CAPACITY, even
    # split -- against a census of my picks. Mandate 2.6 replaces both halves at once: capacity
    # minus a census becomes the slots my own solved assignment leaves open, which is what the
    # subtraction was reaching for. The even split is the part that does NOT change, for exactly
    # the reason above, and unfilled_slot_share takes no occupancy here so it gets it.
    my_open_share = unfilled_slot_share(roster_positions, my_filled)
    dedicated_counts = dedicated_slot_counts(roster_positions)
    # Every key the pool refused, plus any claimed by two players who are BOTH already drafted
    # -- a pair that contested each other does not stop contesting once neither is available.
    contested_keys = frozenset(
        k for k in pool.get("_contested_key", pd.Series(dtype=object)) if isinstance(k, tuple))
    contested_keys |= frozenset(
        k for k, ids in drafted_identity_claims(
            merger, players_db, {str(p.get("player_id")) for p in picks},
            league_usable_positions(roster_positions)).items() if len(ids) > 1)
    # MANDATE 3.4: the dropped men are collected, not just skipped -- see the drop branch in
    # _team_roster_players for why this is an out-parameter, and EXPOSURE_ROSTER_PARTIAL for what
    # the depth answer then says about them.
    my_roster_unpriced: list = []
    my_roster_players = _team_roster_players(picks, players_db, my_roster_id, merger,
                                             contested_keys, unpriced=my_roster_unpriced)
    # Per POSITION, not per candidate -- one lineup solve per rostered starter for the whole
    # board, rather than per row. Computed here beside the roster it reads because that is the
    # only thing it depends on; the candidate does not enter it at all.
    depth_by_position = lo.depth_exposure(my_roster_players, roster_positions,
                                          unpriced_eligibilities=my_roster_unpriced)
    # The fourth team-specific term (#216), also per POSITION and also computed once beside the
    # roster it reads. Priced in PROJECTED POINTS, not trade_value: it compares my starters
    # against the points replacement levels above, and the two currencies do not mix (see
    # roster_points_lookup). Only positions with a points level get an entry; a row at any
    # other position carries 0.0 with a basis that says why.
    _roster_points = roster_points_lookup(
        merger, players_db, usable_positions, roster_positions, num_teams,
        sleeper_projections=sleeper_projections, scoring_settings=scoring_settings,
        pool_scope=pool_scope, sleeper_basis=sleeper_basis,
    ) if my_roster_id is not None else {}
    _my_points_players, _my_unpriced = _team_roster_points_players(
        picks, players_db, my_roster_id, _roster_points)
    displacement_by_position = displacement_adjustments(
        _my_points_players, roster_positions, point_replacement, _my_unpriced)
    # ONE HOME, read by BOTH displacement call sites (#126). score_row solves multi-eligible
    # candidates itself and must use exactly what displacement_adjustments used, so the seam is
    # consulted once here rather than twice with a chance of disagreeing.
    _displacement_alternatives = board_slot_alternatives(point_replacement, roster_positions)
    # Multi-eligible rows solve once per (primary position, eligibility set) -- see score_row.
    _displacement_by_eligibility: dict = {}

    def score_row(row: dict) -> dict:
        """ONE POOL ROW AS A PLAIN MAPPING, and the return is a plain mapping too.

        IT TOOK AND RETURNED A `pd.Series`, AND THAT WAS 55% OF A BOARD BUILD. Measured at
        `#452` on a 16-team IDP league: `pool.apply(score_row, axis=1)` builds one Series for
        every input row and one for every output row, then reassembles them -- 3,782 Series
        per board, 64,000 across the Draft Room's 17 boards, and the profile's single largest
        line. This body reads the row only through `row["..."]` and `row.get(...)`, both of
        which a dict answers, so the Series was pure overhead at both ends.

        The upside branch above has always used the dict shape
        (`pd.DataFrame(list(pool.apply(upside_score, axis=1)))`), so this is the house pattern
        rather than a new one -- the two branches simply disagreed, and the slower one was on
        the path the Draft Room takes.
        """
        position = row["position"]
        bpa = row["bpa"]

        time_horizon_adj = 0.0
        # No real multi-year outlook -> no opinion about the time horizon, which means an
        # adjustment of exactly zero rather than one computed against a stand-in percentile
        # (see _has_3yr above for the measured failure that guards against). A source with no
        # multi-year dimension at all -- Draft Sharks publishes DST only as a redraft table,
        # and a team defense has no career arc to project -- must neither be penalised for
        # the absence nor rewarded by it.
        if is_dynasty and row.get("_has_3yr", False):
            time_horizon_adj = min(max((row["_proj3yr_pct"] - row["_season_proj_pct"]) * TIME_HORIZON_SLOPE, TIME_HORIZON_CLAMP[0]), TIME_HORIZON_CLAMP[1])

        # NO PRICE, NOTHING TO ADJUST (#203). bpa is NaN for a row the pricing layer could not
        # value at all, so universal_value is NaN and every consumer correctly reads it as
        # absent. risk_adj was the one term that went on answering anyway: measured on the
        # production-shaped board, 102 rows carried a confident -18.0 as the health adjustment
        # to a number that was never produced. That is #166's defect exactly -- a quantity
        # crossing a layer without the thing that gives it meaning -- and it fails toward the
        # STRONGER claim, because -18.0 reads as "measured and penalised" rather than
        # "unpriced". Absent here, so the pair is always consistent: no universal_value, no
        # decomposition of it.
        #
        # NOT extended to the other terms, and deliberately. time_horizon_adj's 0.0 is the
        # documented "no multi-year dimension, so neither penalised nor rewarded" ruling above;
        # eligibility_bonus and depth_exposure each decline explicitly with a stated companion;
        # depth_basis reporting "vacant" is that companion doing its job. need_bonus is a real
        # measurement of THIS ROSTER's unfilled slots that happens to land in a sum that is
        # absent -- nulling it would destroy a measurement that was genuinely taken, and
        # whether an unpriced row should carry one is a decision, not a defect.
        if pd.isna(bpa):
            risk_adj = float("nan")
            #: An unpriced row has no health verdict either -- absence, not a measured basis
            #: (`#187`). None, never a string that reads like one of the four.
            risk_basis = None
        else:
            risk_adj = health_penalty(row.get("injury_status"), row.get("availability_basis"),
                                      row.get("_points"))
            #: COMPUTED BESIDE THE NUMBER, FROM THE SAME THREE INPUTS. A consumer that infers
            #: the cause from `risk_adj == 0.0` gets it wrong three times out of four (`#166`).
            risk_basis = health_basis(row.get("injury_status"), row.get("availability_basis"),
                                      row.get("_points"))
        if is_dynasty and not pd.isna(risk_adj):
            # Trajectory-aware scaling (experiment "D" -- see this constant's own docstring
            # above for the full evidence trail): a flat-or-declining trajectory
            # (time_horizon_adj <= 0) keeps the FULL flat penalty -- his value case is already
            # current-production-driven, so a health flag should hit at full strength, same as
            # it always has. Only a genuinely positive trajectory earns relief, scaled linearly
            # up to the floor at the +10 clamp -- never full forgiveness.
            if time_horizon_adj <= 0:
                d_scale = 1.0
            else:
                d_scale = 1.0 - (1.0 - DYNASTY_RISK_ADJ_MIN_SCALE) * (time_horizon_adj / TIME_HORIZON_CLAMP[1])
            risk_adj *= d_scale

        universal_value = round(bpa + time_horizon_adj + risk_adj, 2)

        # Need, split by urgency (see module docstring's need_bonus section for the bug this
        # replaced): an unfilled DEDICATED slot dominates because it is weighted 4:1 and the
        # flex term is capped at one share -- NOT because flex waits for it. The two are
        # additive and both fire on an empty roster; the older wording here said otherwise and
        # was withdrawn at #52 phase 6 (see NEED_BONUS_PER_FLEX_SHARE's own comment).
        # MANDATE 2.6: BOTH TERMS NOW READ A SOLVED ASSIGNMENT, not a pick census. `filled` is
        # how many of my DEDICATED slots at this position are actually occupied -- a DL/LB dual
        # occupies one of them, not both and not neither.
        filled = my_filled.get(position, 0)
        dedicated = dedicated_counts.get(position, 0)
        dedicated_needed = max(dedicated - filled, 0)
        # What is left of my flex capacity at this position: my whole unfilled share here MINUS
        # the dedicated part of it. Both come from one assignment over one set of slots, so this
        # subtraction is an identity rather than an estimate -- my_open_share's dedicated component
        # IS dedicated_needed (see unfilled_slot_share) and the remainder is the flex appearances
        # nothing of mine covers. It reaches exactly zero when they are all covered, which the
        # arithmetic it replaces had to approximate with a separate flex-already-used term
        # (de-backticked deliberately: 0.1's instrument is right that a name in prose should be a
        # name in the tree, and this one is gone) because a census could not say which slot a pick
        # sat in.
        flex_remaining = my_open_share.get(position, 0.0) - dedicated_needed
        need_bonus = round(min(
            NEED_BONUS_PER_DEDICATED_SLOT * dedicated_needed + NEED_BONUS_PER_FLEX_SHARE * min(flex_remaining, 1),
            NEED_BONUS_MAX,
        ), 2)

        # `eligibility_bonus` WAS THE SECOND TERM HERE, and is retired at the 6.1b ruling.
        # It priced what a multi-position optimal lineup says a candidate's flexibility is
        # worth; displacement_adj's lift prices the same fact as an anchor correction, and
        # measured across 46,020 rows it does 99.76% of the charging. The two Hungarian solves
        # per multi-eligible candidate that produced the other 0.24% are gone with it.
        #
        # NOT removed because the function was wrong -- lineup_optimizer.eligibility_bonus is
        # correct and stays, with its own consumer. Removed because on this rulebook its
        # population is empty: every offence-only multi-eligible player in the capture is
        # retired and none reaches a board. See RULINGS_EXECUTION.md, and the registry entry
        # that fails if that ever stops being true.

        # The second remaining team-specific term: what a hole at this position would cost, converted from
        # trade_value into this sum's bpa scale by the same documented ratio eligibility_bonus
        # uses. ONLY when the exposure is actually measured -- the other three basis states
        # (no_surplus / vacant / not_applicable) each return a number that is real arithmetic
        # carrying no depth information, and adding one would be spending an unearned claim.
        # A candidate at a position with no measurement contributes nothing here and says so
        # via depth_basis, rather than being silently scored as if his position were safe.
        depth = depth_by_position.get(position) or {}
        depth_basis = depth.get("basis")
        if depth_basis == lo.EXPOSURE_MEASURED and depth.get("worst_loss") is not None:
            depth_exposure_value = min(
                round(float(depth["worst_loss"]) * (DEPTH_EXPOSURE_MAX / TRADE_VALUE_SCALE_MAX), 2),
                DEPTH_EXPOSURE_MAX,
            )
        else:
            depth_exposure_value = 0.0

        # The fourth team-specific term (#216): the league anchor's over-credit for a slot THIS
        # roster cannot offer him -- see displacement_adjustments. Non-positive by
        # construction. 0.0 with a basis that is not `measured` means "no points anchor to
        # correct at this position", never "this roster has room for him".
        #
        # A multi-eligible candidate reaches every slot his FULL eligibility reaches, and the
        # probe is given that whole set, anchored on his primary position's level (the one his
        # VOR is priced against): a WR/DB with WR, WR, FLEX held and IDP_FLEX open evicts the
        # IDP_FLEX phantom and is not deducted -- the open slot is his, and eligibility_bonus
        # prices what that flexibility GAINS him; this term must not take it away. A position
        # no slot accepts adds nothing to the probe's reach, so a WR/DB in a league without an
        # IDP slot is still priced as the WR he is there. Solved once per (primary, eligibility
        # set) rather than per row: single-position rows share the per-position entry.
        displacement = displacement_by_position.get(position)
        if displacement is None:
            displacement_adj = 0.0
            displacement_basis = lo.DISPLACEMENT_NO_POINTS_ANCHOR
        else:
            eligible = player_eligible_positions(players_db.get(str(row["player_id"])) or {})
            if eligible - {position}:
                key = (position, frozenset(eligible))
                if key not in _displacement_by_eligibility:
                    _displacement_by_eligibility[key] = lo.displacement_level(
                        _my_points_players, roster_positions, eligible | {position},
                        float(point_replacement[position]), _my_unpriced,
                        # #221. THE SAME ALTERNATIVES THE PER-POSITION SOLVE USED. Omitted here
                        # while the shared alternative was stranded, which was harmless then and
                        # a defect the moment it was wired: a multi-eligible candidate would be
                        # priced against his OWN positional level at every slot while every
                        # single-position row beside him was priced against the shared one --
                        # one slot carrying two alternatives, which is #216 itself, reappearing
                        # at the one seam that does not go through displacement_adjustments.
                        slot_alternatives=_displacement_alternatives,
                    )
                displacement = _displacement_by_eligibility[key]
            displacement_adj = float(displacement["adjustment"])
            displacement_basis = displacement["basis"]

        team_acquisition_value = round(
            universal_value + need_bonus + depth_exposure_value + displacement_adj, 2)

        return {
            "time_horizon_adj": round(time_horizon_adj, 2),
            "risk_adj": risk_adj,
            "risk_basis": risk_basis,
            "universal_value": universal_value,
            "need_bonus": need_bonus,
            "depth_exposure": depth_exposure_value,
            # Which of the four states produced that number. Read it before reading the value:
            # 0.0 means "not measured here", never "this position is safe".
            "depth_basis": depth_basis,
            "displacement_adj": displacement_adj,
            "displacement_basis": displacement_basis,
            "final_score": team_acquisition_value,
        }

    # `to_dict("records")` RATHER THAN `apply(axis=1)`: the same rows, as plain dicts, without
    # a Series built per row on the way in. `index=pool.index` is not optional -- the pool's
    # index is not a range after `_drop_contested_identities`, and joining on a fresh
    # RangeIndex would silently align the wrong scores to the wrong players.
    scored = pool.join(pd.DataFrame([score_row(r) for r in pool.to_dict("records")],
                                    index=pool.index))
    scored["confidence"] = pool["bpa_source"].map(_confidence)
    scored["mode"] = "balanced"
    scored["projected_points"] = pool["_points"]
    # #107, same field and same reason as the upside branch. Emitted by BOTH, because the two
    # branches returning two different row schemas with nothing declaring it is the defect this
    # module's own universal_value comment records having already been bitten by once.
    scored["identity_basis"] = [
        identity_basis(path, verified)
        for path, verified in zip(pool.get("_match_path", pd.Series(None, index=pool.index)),
                                  pool.get("_match_verified", pd.Series(False, index=pool.index)))
    ]
    _attach_waiting_cost(scored, pool, roster_positions, num_teams, demand_source, players_db)
    # #154 tier 3, ahead of value. See feasibility_first: a no-op on the ordering until this
    # roster has as few picks left as it has unfillable named slots, at which point the choice
    # is not between two values but between a legal roster and an illegal one.
    scored["_feasible"] = feasibility_first(scored, picks, players_db, my_roster_id, roster_positions,
                                              draft_rounds=draft_rounds)
    # EMITTED, not just sorted on. compute_draft_board's own ordering is NOT authoritative --
    # pick_synthesis.narrow_candidates re-sorts every board it receives through its own
    # `_board_order` key (#155), so a decision expressed only as row order is silently
    # discarded before it reaches a pick. Measured: tier 3 promoted a QB correctly on the
    # board and the chair still took its seventh RB. The flag travels as data so the one
    # authority that decides it stays the one authority, wherever the rows are re-sorted.
    scored["fills_required_slot"] = scored["_feasible"] == 0
    # EMITTED for the same reason fills_required_slot is: narrow_candidates re-sorts every board
    # it receives, so a backstop expressed only as row order never reaches a pick (#155).
    scored["_unfieldable"] = unfieldable_last(scored, picks, players_db, my_roster_id,
                                              roster_positions, pool_scope=pool_scope)
    scored["cannot_be_fielded"] = scored["_unfieldable"] == 1
    # player_id tiebreaker + kind="stable" -- see the identical sort in the upside-mode branch
    # above for the full reasoning (input-order-independent tiebreaking among exact ties).
    results = scored.sort_values(["_feasible", "_unfieldable", "final_score", "player_id"],
                                 ascending=[True, True, False, True], kind="stable")
    return _records_with_normalized_nan(results[UPSIDE_BOARD_COLUMNS])


# -- in-app Mock Draft sandbox (see app.py's Draft Room view) -------------------------------
#
# A practice draft entirely independent of any real Sleeper league/draft -- useful for
# rehearsing strategy under a chosen format before a real draft happens, or one that hasn't
# even been created on Sleeper's side yet. Reuses compute_draft_board/build_snapshot/
# debate_pick completely unchanged: a mock is just a synthetic league dict plus a plain
# picks list built up locally instead of pulled from Sleeper's API, and every deterministic
# module downstream never needed a real Sleeper league to begin with -- it always spoke in
# roster_positions/scoring_settings/picks, never in Sleeper-specific IDs or endpoints.

MOCK_SCORING_REC_VALUES = {"standard": 0.0, "half_ppr": 0.5, "ppr": 1.0}
# A common real-league TE-premium convention (extra points per TE reception on top of the
# base "rec" value above) -- a principled starting point, not empirically backtested, same
# honesty as every other unproven constant in this module.
MOCK_TE_PREMIUM_BONUS = 0.5
MOCK_BENCH_SLOTS = 6


def build_mock_league(*, teams: int, superflex: bool, scoring: str, te_premium: bool,
                      dynasty: bool, base_scoring: Optional[dict] = None) -> dict:
    """A synthetic Sleeper-shaped league dict for the Mock Draft sandbox -- the exact same
    roster_positions/scoring_settings/settings shape compute_draft_board already expects from
    a real league, so nothing downstream (including narrow_candidates, pick_analysis, or
    debate_pick) needs a special case for "this isn't a real Sleeper league." scoring is one
    of MOCK_SCORING_REC_VALUES's keys ("standard"/"half_ppr"/"ppr"); an unrecognized value
    falls back to full PPR rather than silently scoring as standard."""
    starters = ["QB", "RB", "RB", "WR", "WR", "TE", "FLEX", "FLEX"]
    if superflex:
        starters.append("SUPER_FLEX")
    roster_positions = starters + ["BN"] * MOCK_BENCH_SLOTS
    # #213: `base_scoring` IS REQUIRED BY ANYTHING THAT PRICES FROM STAT LINES.
    #
    # Without it this returns a ONE-KEY scoring dict, and `score_projection` scores a stat line
    # against exactly that key. A real Sleeper league carries ~64 keys. Measured against the
    # committed capture, the one-key dict scores Josh Allen at 0.0 (real: 372.46), Christian
    # McCaffrey at 86.22 -- his RECEPTION COUNT -- (real: 413.24), and every LB/DB/DL at 0.0
    # (real: 299 IDP players price). Under `scoring="standard"` the sole key is rec=0.0, so
    # NOTHING prices and every row falls back to the vendor.
    #
    # That is inert wherever nothing scores stat lines -- the Mock Draft sandbox never passes
    # `sleeper_projections`, so the stub never reaches `score_projection` and the sandbox is
    # unaffected. It is NOT inert in any harness that does pass them: there the arm measures a
    # league in which quarterbacks score nothing and receivers are paid one point per catch.
    # Pass the real league's scoring_settings as `base_scoring`; the rec/te-premium overlay is
    # then the ONLY thing that varies between arms, which is what those arms were built to vary.
    scoring_settings = dict(base_scoring or {})
    scoring_settings["rec"] = MOCK_SCORING_REC_VALUES.get(scoring, 1.0)
    if te_premium:
        scoring_settings["bonus_rec_te"] = MOCK_TE_PREMIUM_BONUS
    return {
        "roster_positions": roster_positions,
        "scoring_settings": scoring_settings,
        "total_rosters": teams,
        "settings": {"type": 2 if dynasty else 0},
    }


def simulate_opponent_picks(
    picks: list[dict], pick_order: list, my_roster_id, num_teams: int,
    merger: DataMerger, players_db: dict[str, dict], league: dict, *, pool_scope: str = "all",
    sleeper_projections: Optional[dict[str, dict]] = None,
    sleeper_basis: str = SLEEPER_BASIS_WEEKLY,
    #: #30. THE CALL SITE HAS PASSED THIS SINCE THE FLOOR SHIPPED, AND THE PARAMETER DID NOT
    #: EXIST -- so `app.py`'s Mock Draft raised `TypeError: simulate_opponent_picks() got an
    #: unexpected keyword argument 'weekly_projections'` on every auto-pick, and the one
    #: production path that uses mode="auto" could not execute at all. Adding the parameter
    #: rather than deleting the argument, because the call site's own comment states the intent
    #: and deleting it would silently price the mock's rivals without the streaming floor while
    #: the human's board beside them has one -- the same asymmetry two lines of this function's
    #: own docstring below already call a different ranking rather than a smaller board.
    weekly_projections: Optional[dict] = None,
) -> list[dict]:
    """Auto-draft every pick between the current spot and the user's next turn (or the end of
    the draft) -- each one takes that roster's own top team_acquisition_value board pick, the
    same deterministic engine the user's own recommendation is built from, just pointed at
    whichever other roster is on the clock. Never mutates picks -- returns a new, extended
    list -- so the Mock Draft UI has a plain function to replay against after a Reset rather
    than something with hidden state of its own. Stops early (rather than raising) if the
    available pool ever comes up empty -- a very short mock with more rounds than rosterable
    players is a real, if unlikely, config a user could set up."""
    picks = list(picks)
    while True:
        idx = len(picks)
        if idx >= len(pick_order):
            break
        on_clock = str(pick_order[idx])
        if on_clock == str(my_roster_id):
            break
        # #253: PRICED THE WAY THE PICKER'S OWN BOARD IS. Omitting sleeper_projections here
        # left every auto-drafted rival choosing from a vendor-only board while the human's
        # board beside it was scoring-aware -- 256 priced rows against 481 on the same league,
        # measured. That is not a smaller board, it is a DIFFERENT ranking, so the rivals were
        # drafting against a rulebook nobody in the league plays under. Same reasoning as
        # draft_strategy's rival boards (#214/F2), which already price this way.
        board = compute_draft_board(merger, players_db, picks, on_clock, league,
                                    pool_scope=pool_scope,
                                    sleeper_projections=sleeper_projections,
                                    sleeper_basis=sleeper_basis,
                                    weekly_projections=weekly_projections)
        if not board:
            break
        picks.append({
            # MANDATE 4 / `#126`: same rule, same home.
            "pick_no": idx + 1, "round": lc.round_of(idx, num_teams), "roster_id": on_clock,
            "player_id": board[0]["player_id"],
        })
    return picks
