"""The single source of truth for the application's shared visual language: color tokens,
typography, motion, and the handful of CSS snippets that must render identically wherever
they appear -- whether that's app.py's own <style> block for native Streamlit chrome, or a
self-contained HTML document embedded via st.components.v1.html (draft_board_ui.py, and any
future card-based surface built the same way).

This module holds tokens and ready-to-use CSS text only. It has no opinion about which
component uses which token and no Streamlit/HTML-structure code of its own -- that judgment
(which of the three interaction paradigms a given surface should follow: ranked list +
causal explanation, comparison/balance, or conversational verdict) lives in the published
design-language reference, not here.

LEGIBILITY POLICY -- a written design requirement, deliberately not a build gate.

  Every foreground token (each "-b" brightening, plus ink, muted and pure) and every position
  pill colour is held to WCAG 2.x AA for normal text: >= 4.5:1 against THE TONE ITS TEXT
  ACTUALLY SITS ON. For a token that is `surface`. For a position pill it is NOT: the pill
  paints its own `rgba(base, 0.18)` behind its full-strength self, so the tone behind a pill's
  text is that tint composited over `surface` (`legibility_ground`, and `#380` for what
  measuring it on bare `surface` hid). `dim` is the one recede-into-the-page role and is held
  to AA-large instead (>= 3.0:1); it is meant to stay BELOW 4.5:1, because raising it would
  make it indistinguishable from `muted`.

  THIS PARAGRAPH STATES THE POLICY AND DELIBERATELY CARRIES NO MEASUREMENTS. It used to list
  them -- "every -b token >= 6.34:1 (crimson-b is the lowest), ink 13.58, muted 6.25, pure
  12.23, dim 3.39, every pill >= 4.5" -- and by `#380` every one of those six figures was
  stale: crimson-b had become 5.52 (so the floor was wrong AND tie-b at 6.20 made "crimson-b
  is the lowest" wrong too), ink 15.45, muted 7.38, pure 14.76, dim 4.51, and QB 4.06 on the
  ground a reader sees. A palette repaint moved the colours and nothing moved the prose,
  because a number copied into a comment has no way to notice. `legibility_report()` computes
  all of them and `python3 design_system.py` prints every name against its floor, so the
  measurements have ONE home (`#126`) and it is the one that cannot go stale. Ask it.

  Until 2026-09-06 that floor was asserted by test_design_system, so a token dipping under it
  failed the build. RULED by the owner: "Keep the contrast floor as written policy, not a hard
  code ratchet. A documented design requirement, not an immutable code-law ratchet." The bar a
  ratchet has to meet here is that it prevents a DEMONSTRATED class of failure; no contrast
  failure has ever been demonstrated in this palette, so that check encoded a preference in a
  defect ratchet's clothing, and every future visual adjustment would have had to clear it or
  break the build. What survives is the standard (this paragraph), the instrument
  (contrast_ratio, legibility_report) and the visibility: `python3 design_system.py` prints
  every name against its floor, and the suite runs warn_if_out_of_policy() once, uncaught, so
  a shortfall appears in the run's output as a LegibilityWarning without failing it. A palette
  edit that drops below the floor is therefore seen, not stopped, and whoever makes it is
  expected to say why in the commit.
"""

from __future__ import annotations

import decimal
import math
import re
import warnings
from typing import Optional

# One canonical hex value per named token, reused everywhere as a CSS custom property
# (--<key>). Semantic hues carry the SAME meaning on every surface: emerald = value
# surplus/good, amber = attention (a heads-up that is not an error: stale values, a
# Questionable status, thin depth, a legality promotion, the CLOSE CALL tier), crimson =
# risk/injury/negative, violet = highest urgency (must-take), sky = strong secondary signal,
# cliff/block/pure/tie = the four decision-path forces first established in the Draft Room.
# GOLD IS NOT ON THAT LIST. It is the brand's metal -- wordmark, rails, focus ring, gradient
# hairlines, the CONSIDERING star -- and it means nothing; the ruling that took it out of the
# semantic channel, and what that cost, is recorded at `amber` below.
# A "-b" suffix is the identical hue brightened for foreground text/icon use against the dark
# surface tones -- never a different color standing in for the same name.
#
# THE PALETTE IS WARM AND THE ACCENTS ARE GEMSTONES, and the second half of that is the part
# that matters. The ground and chrome are the brand's: a warm near-black under a metallic gold.
# The accents are NOT the brand's, on purpose -- they encode meaning (which chair is speaking,
# how urgent a decision is, which of the four forces is driving a pick), so pulling them toward
# gold for visual unity would destroy information the interface exists to carry. What makes
# both possible at once is that emerald/ruby/amethyst/sapphire/topaz already ARE a hoard: the
# accents can stay maximally distinct from each other and still read as belonging here.
#
# The repaint was measured, not eyeballed, on the two properties that can regress:
#   CONTRAST -- every "-b" foreground token holds >= 6.2:1 on `surface`, all improved or held.
#     `dim` remains AA-large only (3.22:1 -> 3.39:1); it is a deliberate recede-into-the-page
#     role, and it got better rather than worse.
#   SEPARATION -- perceptual distance (CIE Lab dE) between the eight meaning-bearing accents.
#     Worst pair 16.4 -> 35.2. The old palette's tightest collision was crimson vs block
#     (dE 16.4) -- "this player is a risk" against one of the four decision-path forces, two
#     things a user must never confuse. Raw hue-degree separation was tried first and REJECTED
#     as the instrument: it called gold-vs-tie a collision at 2.9 degrees apart, when tie is a
#     near-neutral (saturation 0.28) that no one could mistake for the brand gold. dE accounts
#     for lightness and chroma together and judged the old palette by the same rule.
#
# `#312`: THE 27 SHARED VALUES BELOW ARE THE PROTOTYPE'S. They used to be this file's own, and
# `ui_explore/round2/fableA/_src/shared.css` carried a DIFFERENT value for every one of the 27
# names they share -- `violet` dE 18.4 apart, `sky` 16.2, `emerald` 15.2. Owner ruled the
# direction: design_system adopts the prototype's.
#
# WHY, measured rather than asserted. FOUR defects in one session traced to those two homes, and
# not one of them looked like a palette problem when it was found:
#   * `#321` -- `#318`'s reserved-hue rule bound on ONE of the three pills it was written for,
#     because the breaches were measured against one home and the rule written over the other.
#   * `#324` -- a WCAG comment whose contrast figures matched no ground this repo defines; the
#     closest match was the OTHER palette's border token, so the basis was unrecoverable.
#   * `#327` -- a divergence table `#320` had already made vacuous.
#   * And one of mine: two different WR contrast numbers in consecutive commands, half an hour
#     after writing the rule about exactly this.
# `#321`'s two-home loop now ranges over one home twice, and stays as written: a rule that is
# trivially true costs nothing, and deleting it would have to be undone the next time a value
# is spelled twice.
#
# THE COST, RECORDED RATHER THAN HIDDEN. The prototype's palette is slightly TIGHTER on two
# pairs: the eight-accent worst pair moves 25.8 (gold/amber) -> 23.9 (amber/block), and
# `amber-b` vs `block-b` moves 23.8 -> 20.5. Nothing breaks -- the ACCENT tokens are
# deliberately unfloored (`test_design_system.py:350` records that a floor there "would fail
# five of the six existing pills") and all four ENFORCED rules still clear 25.0: reserved-hue
# 27.85, injury 29.51, quiet-text 31.80, absence 33.61. The separation is genuinely smaller and
# saying so is the point. The deciding argument: these are the values that ACTUALLY RENDER on
# the surface being promoted, and this file's were the ones nobody had seen in a render.
#
# A THIRD HOME, found by this item rather than by the two-home analysis that preceded it:
# `.streamlit/config.toml` spells seven hexes that must be TOKENS values verbatim. It cannot
# import Python -- Streamlit reads it at startup -- so a literal file plus `#173`'s test is the
# right mechanism, and that test is what caught it. Its seven colours were remapped by TOKEN
# IDENTITY (bg -> bg, gold -> gold) rather than by eye.
#
# `status-ok` and `status-bad` keep this file's values: the prototype does not define them.
TOKENS: dict[str, str] = {
    "bg": "#0c0a07", "surface": "#17130d", "surface-2": "#120f0a",
    "line": "#2a2318", "line-2": "#443823",
    "ink": "#f2ead9", "muted": "#b0a28a", "dim": "#897c61",
    "emerald": "#0b8f57", "emerald-b": "#2fd08b",
    "gold": "#c9961a", "gold-b": "#f5c93f",
    "violet": "#6d3fd6", "violet-b": "#b593f5",
    "crimson": "#a60f3a", "crimson-b": "#f2546e",
    "sky": "#1356c9", "sky-b": "#56a0fa",
    # amber was NOT a token before the repaint: BADGE_ROLE_CSS's "notice" badge spelled out
    # #f59e0b/#fbbf24 by hand, a fourth color family with no entry here and nothing keeping it
    # honest. When it was added it was squeezed -- dE 25.8 from gold and 26.2 from block,
    # against 35.2 for every other pair -- because gold was carrying three jobs at once (brand
    # chrome, the Beat chair, and "attention"), and narrowing that load was left to the owner.
    #
    # RULED (2026-09-06): "Gold may remain brand chrome/flourish, but do not ingest it into the
    # semantic UI/data channel where doing so creates a collision. Brand decoration is allowed;
    # semantic ambiguity isn't." Applied by moving every semantic use OFF gold and onto tokens
    # that already exist -- no new hex -- with each move measured in CIE Lab dE, the same
    # instrument the repaint used:
    #   "attention" (the Questionable injury pill, the warn chips, the stale-values pill, the
    #     EST pick badge) -> amber, which already meant "system notice": one hue, one meaning.
    #     amber-b is held 25.0 from every position pill it shares a roster row with, enforced
    #     by test_design_system.test_pills_are_separable_from_the_injury_colours.
    #
    #     `#326` TOOK THE MARGINS OUT OF THIS SENTENCE. It used to read "amber-b sits >= 39.8
    #     from every position pill ... (TE is the nearest; it was 57.2 from gold-b)". Both
    #     halves are false now: the nearest is K at 33.17 and TE is 46.78. The RULE never
    #     broke -- 33.17 clears the enforced 25.0 comfortably -- but the sentence had written an
    #     OBSERVED MARGIN in the grammar of a GUARANTEE, so it read as a contract and went stale
    #     the moment a pill moved. That is `#56` ("a bound is not a threshold") in prose.
    #     `#311` moved K and recorded the breakage at POST_AUDIT_PLAN.md:16948 without changing
    #     this file; `#318` then moved TE, so both surviving figures described a hex that exists
    #     nowhere in the repo. Updating them would only schedule the next rot: the floor is a
    #     constant and belongs here, the margins are measured by the test and belong there.
    #   Beat chair -> cliff. The role family's tightest pair moves from gold/amber 25.8 to
    #     violet/sky 36.7 (base tokens; 22.2 -> 30.8 on the "-b" text colours, and that 30.8
    #     is the pre-existing Contrarian/Summary pair, untouched here). Beat's own nearest
    #     neighbours are cliff/tie 40.2 and cliff/emerald 40.5. The cost, recorded rather than
    #     hidden: a Beat badge in the Prytaneum column and a cliff force tick in a board row
    #     now share a hue on the Draft Room page. They never share a visual unit, which is the
    #     co-occurrence POSITION_PILL_TOKENS' rule below was narrowed to, and User/tie is the
    #     existing precedent for a chair borrowing a force's token.
    #   CLOSE CALL tier -> amber, keeping the ramp's shape (red -> amber -> green -> blue ->
    #     purple; the family's tightest pair stays violet/sky). The cost, also recorded: inside
    #     a board row the pill's nearest tick is now block-b at 23.8 (it was 34.6 from gold-b),
    #     and it shares amber with the FILLS REQUIRED SLOT marker, which pick_synthesis sets on
    #     essentially no rows. Gold would have kept 34.6 from the tick and 22.2 from that
    #     marker -- and a gold pill inside a gold-railed, gold-starred row is exactly the
    #     ambiguity the ruling forbids: the most common tier reading as decoration.
    # Every home for CLOSE CALL collides with something in its own row; this one collides least
    # often. What is left is amber's squeeze against block (26.2), now the tightest pair in the
    # ladder. Re-deriving amber away from block, now that gold no longer hems it in on the
    # other side, is the remaining lever -- a palette decision, not settled here.
    "amber": "#d4700a", "amber-b": "#f8a52a",
    "cliff": "#07837a", "cliff-b": "#2fcfc0",
    "block": "#b53a09", "block-b": "#f79a53",
    "pure": "#efe5cd",
    "tie": "#6f6550", "tie-b": "#a1947b",
    "status-ok": "#4ee08c", "status-bad": "#7b7059",
}

FONT_SANS = '"Segoe UI", system-ui, sans-serif'
FONT_MONO = '"JetBrains Mono", "DejaVu Sans Mono", monospace'
# The same stack, single-quoted, for the ONE context that cannot take the double-quoted
# form: an inline HTML style="..." attribute, where an inner double quote ends the
# attribute. Derived from FONT_MONO rather than retyped -- the two app.py chip builders
# that need it had each hand-written a shortened `'JetBrains Mono',monospace` and dropped
# the DejaVu fallback in the process, which is exactly the drift a derived constant closes.
FONT_MONO_ATTR = FONT_MONO.replace('"', "'")
# Brand voice, for the wordmark and top-level headings ONLY -- never for data. The fallback
# chain ends at Georgia deliberately: it ships nearly everywhere, so a machine with no webfont
# access still renders a classical serif rather than dropping to the sans and losing the
# brand's one typographic gesture.
FONT_DISPLAY = '"Cinzel", "Trajan Pro", Georgia, "Times New Roman", serif'

# Two speeds only, on purpose (see the design-language reference's motion section). FAST is
# for a state that flips in place (hover, focus, tick lighting); EXPAND is for a size/space
# change (the 0fr->1fr expand panel), always paired with REDUCED_MOTION_CSS below.
TRANSITION_FAST = ".15s ease"
TRANSITION_EXPAND = ".22s ease"

REDUCED_MOTION_CSS = (
    "@media (prefers-reduced-motion: reduce) {\n"
    "  *, *::before, *::after { transition-duration: .001ms !important; animation-duration: .001ms !important; }\n"
    "}"
)

# The one keyboard-focus treatment every interactive row/control on every surface should
# share -- visually distinct from hover, never suppressed. Validated in the Draft Room
# polish pass; every new surface inherits it rather than re-deciding it.
FOCUS_VISIBLE_CSS = (
    ":focus { outline: none; }\n"
    ":focus-visible { outline: 2px solid var(--gold); outline-offset: -1px; }"
)


# ---------------------------------------------------------------------------------------
# DISPLAY CONTRACT (#116). What each number a person is shown IS, and what unit it is in --
# one vocabulary shared by every surface that renders an engine quantity (app.py's metric
# cards, draft_board_ui's prose and focus metrics, screen_context's evidence lines), so the
# unit a card states cannot drift from the unit the board's sentence states.
#
# WHY IT IS NEEDED, measured (test_display_contract_boundary): universal_value and
# team_acquisition_value are SIGNED and UNBOUNDED -- 10.9% of the candidates a user is shown
# carry a negative acquisition value -- while projected_points is a season fantasy total that
# is never negative (0 of 48,708). The cards used to sit the two side by side, identically
# formatted, with only the points card naming its unit, so the value cards borrowed "points"
# in the fantasy sense. The scale is deliberately NOT normalised here (D10 option B waits on
# #58); the repair is to say what the number is, everywhere it appears.
#
# VOCABULARY. The engine's value quantities all live on one scale, universal_value's:
#   BPA (value over replacement, in projected points -- the pool-gap rescale that used to sit
#   here was removed by the bpa-unit repair; draft_room._scale_vor_to_bpa is the identity)
#   + dynasty-horizon and injury-risk adjustments = universal value;
#   + the roster's need, lineup-flexibility and depth-insurance terms, minus the league
#   anchor's over-credit for a slot the roster cannot offer (#216) = acquisition value.
# That scale is called "universal-value points", abbreviated "UV pts" where a label must stay
# short. Season fantasy points are always called that. Nothing here names a data vendor.
# ---------------------------------------------------------------------------------------

#: The long and short spelling of the engine's own value unit. The board's prose already said
#: "universal-value points" in its one fully qualified phrase; the abbreviation is derived from
#: it so a reader who hovers a short label finds the long form in the help text.
#: THE DISPLAY ROUNDING RULE, STATED ONCE (#52 phase 6, #126).
#:
#: Two surfaces render the same engine figures: Streamlit, through Python f-strings, and the
#: Draft Room board, through the browser's `Number.prototype.toFixed`. They round HALF VALUES
#: DIFFERENTLY. Python's `format` is round-half-to-EVEN; `toFixed` is round-half-AWAY-FROM-ZERO.
#: So for a figure landing exactly on .5 with an even floor they disagree by a whole unit, in
#: both signs:
#:
#:      16.5  ->  Python "16"   screen "17"
#:     -16.5  ->  Python "-16"  screen "-17"
#:      13.5  ->  Python "14"   screen "14"      (odd floor: they agree)
#:
#: MEASURED, not hypothesised: Caleb Williams' team_acquisition_value came to exactly 16.5 on
#: the real board, and the shipped app rendered him as 16 in the Streamlit metric row and 17 in
#: the Draft Room -- one number, one session, two answers. It was latent at v1-freeze and became
#: visible when an identity repair moved a value onto the boundary, which is the whole reason it
#: is written down here instead of patched at one call site: the defect is that the rule had no
#: home, so the two surfaces each picked their own.
#:
#: The screen's rule wins, for two reasons that are not preference. It is what the primary
#: decision surface already does at dozens of call sites, and it is what a reader means by
#: rounding. Python is the side that moves.
_HALF_AWAY_FROM_ZERO = decimal.ROUND_HALF_UP   # decimal's name for it; "UP" here means away from 0


def figure(value: Optional[float], digits: int = 0) -> Optional[str]:
    """`value` as the screen would render it, or None if there is nothing to render.

    None in, None out -- the caller chooses the absence marker (#187). This never substitutes a
    number for an absent one, and it never renders 0.0 as a dash.
    """
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    #: NaN and inf are not figures. Decimal will happily quantize NaN into the STRING "NaN" and
    #: put it on screen, which is the absence-read-as-a-value defect wearing a different hat, so
    #: they are turned away here and the caller's own absence branch renders them (#187).
    if not math.isfinite(number):
        return None
    #: NEGATIVE ZERO carries no sign on screen. `toFixed` prepends "-" only when `x < 0`, and
    #: `-0 < 0` is false, so the browser renders -0.0 as "0" -- while Decimal preserves the sign
    #: and would render "-0". Only exactly +-0 compares equal to 0, so this touches nothing else:
    #: a small negative like -0.004 IS below zero and keeps its sign as "-0.00", same as there.
    if number == 0:
        number = 0.0
    try:
        quantum = decimal.Decimal(1).scaleb(-digits)
        return str(decimal.Decimal(number).quantize(quantum, rounding=_HALF_AWAY_FROM_ZERO))
    except (decimal.InvalidOperation, ValueError, OverflowError):
        return None


VALUE_UNIT = "universal-value points"
VALUE_UNIT_SHORT = "UV pts"
SEASON_POINTS_UNIT = "season fantasy points"

#: {quantity: {"label", "unit", "help"}} for every quantity a metric card renders. `label`
#: names the unit in parentheses so it is readable without a hover; `help` is the sentence a
#: hover shows (st.metric's `help=`), saying what the number is and what it is not.
DISPLAY_CONTRACT: dict[str, dict[str, str]] = {
    "universal_value": {
        "label": f"Universal Value ({VALUE_UNIT_SHORT})",
        "unit": VALUE_UNIT,
        "help": (
            "How good he is for ANY roster: his projected season points minus the replacement "
            "player's at his position (the league's free alternative at that position's "
            "remaining starter demand), plus dynasty-horizon and injury-risk adjustments. "
            "Universal-value points are signed and unbounded and are NOT fantasy points."
        ),
    },
    "displacement_adj": {
        "label": f"Slot Displacement ({VALUE_UNIT_SHORT})",
        "unit": VALUE_UNIT,
        "help": (
            "Never positive, in universal-value points. How much of his universal value YOUR "
            "lineup cannot use: when every starting slot he could fill is held by one of your "
            "own players who out-projects the league's free alternative, he is priced against "
            "that player instead. Zero when a slot he can reach is open; a dash when it was not "
            "measured -- an unmeasured zero is not room for him."
        ),
    },
    "projected_points": {
        "label": "Projected Points (season)",
        "unit": SEASON_POINTS_UNIT,
        "help": (
            "Projected season fantasy points under this league's scoring. Never negative -- a "
            "different unit from the value cards beside it."
        ),
    },
    "team_acquisition_value": {
        "label": f"Your Acquisition Value ({VALUE_UNIT_SHORT})",
        "unit": VALUE_UNIT,
        "help": (
            "Universal value plus what he is worth to YOUR roster specifically: the "
            "unfilled-need, lineup-flexibility and depth-insurance terms, minus the slot "
            "displacement -- credit the league anchor gave him for a slot your lineup cannot "
            "offer (see that card). Same universal-value points as the Universal Value card; "
            "the difference between the two is roster context, and it can be negative."
        ),
    },
    "survival_probability": {
        "label": "Survival to Next Pick (%)",
        "unit": "percent",
        "help": (
            "Chance he is still on the board at your next turn, compounded across every "
            "intervening pick from those rosters' own boards."
        ),
    },
    #: The fact that REPLACES the survival estimate on the card while the family is withheld --
    #: survival_is_presentable()'s docstring has always named it ("intervening_picks, the count of
    #: picks before your next selection"), and until mandate 1.2 no Streamlit surface showed it.
    #: A count, not an estimate: verified against the engine's own value at all 5,567 candidates
    #: of the REAL arm, on a draft with 135 traded seats, zero mismatches.
    "intervening_picks": {
        "label": "Picks Until Your Next Turn",
        "unit": "picks",
        "help": (
            "How many selections other teams make before you pick again. A count of picks, not "
            "an estimate of anything -- it is what this card shows in place of the survival "
            "probability while that estimate is withheld. A dash means the count itself could "
            "not be established; \"no next pick\" means there is no further selection of yours "
            "for him to last until, which is a different fact from a count of zero."
        ),
    },
    "positional_cliff": {
        "label": "Positional Cliff (tier)",
        "unit": "tier",
        "help": (
            "How steep the drop-off in best-player-available value is behind him at his "
            "position, relative to that position's typical gap: HIGH, MEDIUM or LOW. A dash "
            "means no cliff could be measured for him."
        ),
    },
    "position_run": {
        "label": "Run (recent picks)",
        "unit": "detected / none",
        "help": (
            "Whether the last few picks show a run on his position. NONE is a measured "
            "no-run, not a missing value."
        ),
    },
    "opportunity_cost": {
        "label": f"Opportunity Cost of Waiting ({VALUE_UNIT_SHORT})",
        "unit": VALUE_UNIT,
        "help": (
            "Acquisition value you expect to lose by passing: your acquisition value times the "
            "chance he does NOT survive to your next pick. Universal-value points, by your next "
            "turn -- not the whole-draft deferral cost the board states in season points per "
            "week."
        ),
    },
    "expected_value_of_waiting": {
        "label": f"Expected Value If You Wait ({VALUE_UNIT_SHORT})",
        "unit": VALUE_UNIT,
        "help": (
            "Universal value times his chance of surviving to your next pick: what you can "
            "expect to still have available if you pass now. Universal-value points."
        ),
    },
    "denial_value": {
        "label": f"Denial Value ({VALUE_UNIT_SHORT})",
        "unit": VALUE_UNIT,
        "help": (
            "The best acquisition value an intervening rival would have gotten from him, "
            "weighted by how likely that rival was to take him -- what your pick keeps from "
            "someone else. Universal-value points. A 0 is a measurement: either no rival held "
            "a pick before your next turn, or every rival who could be priced would have "
            "gained nothing. Absent (not 0) when no rival's board could price him at all, "
            "because then nothing was measured."
        ),
    },
}

#: The unit that follows a per-field delta in the "What changed?" drawer. The deltas are
#: rendered on one line, so a bare "+3.2" beside a "-0.1" would be two units read as one.
DIFF_UNITS: dict[str, str] = {
    "universal_value": VALUE_UNIT_SHORT, "need_bonus": VALUE_UNIT_SHORT,
    "depth_exposure": VALUE_UNIT_SHORT,
    "displacement_adj": VALUE_UNIT_SHORT,
    "team_acquisition_value": VALUE_UNIT_SHORT,
    "survival_probability": "probability", "opportunity_cost": VALUE_UNIT_SHORT,
    "expected_value_of_waiting": VALUE_UNIT_SHORT, "denial_value": VALUE_UNIT_SHORT,
    "rival_premium": VALUE_UNIT_SHORT, "positional_forfeit": VALUE_UNIT_SHORT,
    "pick_necessity": "/100",
}


def metric_label(quantity: str) -> str:
    """The card label for one DISPLAY_CONTRACT quantity -- the unit is in the label itself."""
    return DISPLAY_CONTRACT[quantity]["label"]


def metric_help(quantity: str) -> str:
    """The hover sentence for one DISPLAY_CONTRACT quantity."""
    return DISPLAY_CONTRACT[quantity]["help"]


def token_rgba(token_name: str, alpha: float) -> str:
    """A TOKENS hex value as an alpha-blended `rgba(r,g,b,a)` string -- for the specific,
    recurring case of an inline `style="background-color: ..."` attribute (pandas Styler
    output, e.g.) where a CSS custom property can't be relied on to resolve, the same reason
    the badge blocks below spell out literal rgb triplets rather than var(--token). This is
    that literal triplet's one source of truth instead of a second hand-copied hex value
    drifting from TOKENS over time -- the exact drift found between the Depth Map's own
    hand-rolled 0.28/0.24 alphas and every other badge surface's shared 0.18 convention
    (BADGE_ROLE_CSS, BADGE_NECESSITY_CSS)."""
    hex_value = TOKENS[token_name].lstrip("#")
    r, g, b = (int(hex_value[i:i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r},{g},{b},{alpha})"


def root_css_block() -> str:
    """Every TOKENS entry rendered as one `:root { --k: v; ... }` block -- the only place
    that ever spells out these hex values. Every consumer (app.py's native <style>
    injection, draft_board_ui.py's self-contained iframe template, and any future embedded
    surface) calls this instead of copying the block, so the palette can only drift by
    editing TOKENS itself, never by two copies quietly diverging."""
    lines = "\n".join(f"  --{k}: {v};" for k, v in TOKENS.items())
    return f":root {{\n{lines}\n}}"


def position_pill_css_block() -> str:
    """Every position pill as a CSS custom property, plus the absence marker.

    THE SECOND HALF OF A PALETTE THAT ONLY EVER HAD ONE EMITTER. `root_css_block()` renders
    `TOKENS` and calls itself "the only place that ever spells out these hex values" -- true of
    the tokens, and the pills are not tokens. So `ui_explore/round2/fableA/_src/shared.css`
    spelled its own ten, they drifted, and by `#320` EIGHT OF THE TEN sat inside a hue reserved
    for a STATE: `--lb` dE 4.6 from the withheld violet, `--db` 6.3 from gold, `--def` and
    `--idp` the same hex, `--k` 9.0 from body text.

    The drift was not the defect so much as its INVISIBILITY. Two palettes existed and nothing
    named which one any given number belonged to, so measurements crossed between them in
    silence -- including a published table in `#313`, and, independently, an adversarial pass
    whose table made the mirror error on the same data. One emitter per half is what ends that;
    diligence had already been applied and did not.

    `--absent` is emitted too, because `#311` gave the absence marker its own token and the
    prototype has no word for it: an unmapped position there still falls back to a POSITION's
    colour, which is the defect `POSITION_PILL_ABSENT` exists to end.
    """
    lines = [f"  --{position.lower()}: {value};"
             for position, value in POSITION_PILL_TOKENS.items()]
    lines.append(f"  --absent: {POSITION_PILL_ABSENT};")
    return ":root {\n" + "\n".join(lines) + "\n}"


# ---------------------------------------------------------------------------------------
# Shared badge vocabulary. Two families: role identity (who's speaking -- Quant/Beat/
# Contrarian/Moderator/User/system messages) and necessity (how urgent a decision is -- the
# Draft Room's own vocabulary, but the color ramp is the app's general low-to-high urgency
# scale, reusable by any future surface that needs to say "how urgent is this"). Both were
# duplicated verbatim across app.py's <style> block and draft_board_ui.py's iframe template
# before this module existed; centralizing them here is what made that impossible.
#
# THEY ARE NOW DERIVED FROM TOKENS RATHER THAN HAND-WRITTEN, because centralizing the text of
# the block never stopped the hex values INSIDE it from drifting, and two had already drifted
# by the time this was checked:
#
#   1. "summary" and "necessity-strong" tinted with #38bdf8 while bordering with #0ea5e9 --
#      two different skies inside one badge, dE 10.6 apart. Neither was the sky token by
#      accident; only the border happened to match.
#   2. "notice" used #f59e0b/#fbbf24, a color family absent from TOKENS entirely, which is
#      how it ended up dE 9.6 from gold-b -- i.e. all but indistinguishable from the "beat"
#      and "close-call" badges it is supposed to contrast with.
#
# Every badge now follows ONE rule, no exceptions: tint = base token at 0.18, text = the
# "-b" brightening of that same token, border = the base token. "user" previously deviated on
# two of the three (tinting with tie-b, texting with pure) and is normalized here; a badge
# family whose whole job is to be told apart at a glance cannot afford per-badge exceptions
# that no rule predicts.
# ---------------------------------------------------------------------------------------

#: Which token carries each badge's meaning, and whether it gets the emphasis glow. The glow
#: is reserved for the two "this is the top of the scale" states (a Moderator VERDICT, and a
#: MUST TAKE necessity) -- it is emphasis, not decoration, and adding a third would dilute it.
_ROLE_BADGES: tuple[tuple[str, str, bool], ...] = (
    ("badge-quant", "emerald", False),
    # Was gold until 2026-09-06; the ruling and the dE it cost are recorded at TOKENS["amber"].
    ("badge-beat", "cliff", False),
    ("badge-contrarian", "violet", False),
    ("badge-moderator", "crimson", False),
    ("badge-moderator-verdict", "crimson", True),
    ("badge-user", "tie", False),
    ("badge-summary", "sky", False),
    ("badge-notice", "amber", False),
)

_NECESSITY_BADGES: tuple[tuple[str, str, bool], ...] = (
    ("badge-necessity-must-take", "violet", True),
    ("badge-necessity-strong", "sky", False),
    ("badge-necessity-preferred", "emerald", False),
    # Was gold until 2026-09-06 -- same ruling, same record at TOKENS["amber"].
    ("badge-necessity-close-call", "amber", False),
    ("badge-necessity-low", "crimson", False),
)


def _badge_rule(selector: str, token: str, glow: bool) -> str:
    """One badge's CSS, built from TOKENS. Literal hex rather than var(--token) so the rule
    stays correct in any context that hasn't injected root_css_block() -- same reasoning as
    token_rgba's. Derivation, not indirection, is what removes the drift."""
    parts = [
        f"background: {token_rgba(token, 0.18)}",
        f"color: {TOKENS[f'{token}-b']}",
        f"border: 1px solid {TOKENS[token]}",
    ]
    if glow:
        parts.append(
            f"box-shadow: 0 0 0 1px {token_rgba(f'{token}-b', 0.35)}, "
            f"0 0 8px {token_rgba(token, 0.45)}"
        )
    return f".{selector} {{ " + "; ".join(parts) + "; }"


BADGE_ROLE_CSS = "\n".join(
    [".badge { display: inline-block; padding: 2px 10px; border-radius: 12px; "
     "font-size: 0.75rem; font-weight: 600; margin-bottom: 6px; letter-spacing: 0.02em; }"]
    + [_badge_rule(sel, tok, glow) for sel, tok, glow in _ROLE_BADGES]
)

BADGE_NECESSITY_CSS = "\n".join(
    _badge_rule(sel, tok, glow) for sel, tok, glow in _NECESSITY_BADGES
)


#: WCAG 2.x AA minimums for normal and for large text. External standards, not numbers fitted
#: to this palette -- the distinction #56 draws between a bound and a threshold. Which names are
#: held to which is legibility_scope(); why nothing FAILS on them is the LEGIBILITY POLICY in
#: the module docstring.
WCAG_AA_NORMAL_TEXT = 4.5
WCAG_AA_LARGE_TEXT = 3.0


class LegibilityWarning(UserWarning):
    """A name in legibility_scope() measured below its written floor. A warning and never an
    error, by ruling -- see LEGIBILITY POLICY."""


def _contrast_hex(hex_a: str, hex_b: str) -> float:
    def _channel(value: int) -> float:
        c = value / 255.0
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    def _luminance(hex_value: str) -> float:
        h = hex_value.lstrip("#")
        r, g, b = (_channel(int(h[i:i + 2], 16)) for i in (0, 2, 4))
        return 0.2126 * r + 0.7152 * g + 0.0722 * b

    la, lb = _luminance(hex_a), _luminance(hex_b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def _composite_hex(rgba: str, hex_bg: str) -> str:
    """An `rgba(r,g,b,a)` string painted over an opaque hex, as the hex a screen shows.

    Source-over compositing, the same arithmetic a browser does. Here because a contrast ratio
    needs the tone that is ACTUALLY behind the text, and a translucent fill is not that tone
    until it has been painted onto something.
    """
    inner = rgba[rgba.index("(") + 1:rgba.rindex(")")]
    parts = [piece.strip() for piece in inner.split(",")]
    r, g, b = (float(piece) for piece in parts[:3])
    alpha = float(parts[3]) if len(parts) > 3 else 1.0
    h = hex_bg.lstrip("#")
    br, bg, bb = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return "#%02x%02x%02x" % tuple(
        round(alpha * fg + (1 - alpha) * back)
        for fg, back in ((r, br), (g, bg), (b, bb)))


def legibility_ground(name: str) -> str:
    """The hex tone a legibility-scope name's text ACTUALLY sits on. One home for that question.

    For every `-b` brightening, and for ink / muted / pure / dim, it is `surface` directly --
    those are text colours painted straight onto the page tone, so `surface` is right.

    A POSITION PILL IS NOT, and `#380` is what that cost. `position_pill_color` returns
    `rgba(base, 0.18)` as the pill's own background behind its full-strength self, which makes a
    pill the one foreground colour in this system that PAINTS ITS OWN GROUND UNDERNEATH ITS
    TEXT. Measuring it on bare `surface` is the correct rule applied to the wrong population:
    the policy's own words are ">= 4.5:1 against `surface`, the tone text actually sits on", and
    for a pill that tone is the composited tint. Measured on bare `surface` every pill cleared
    the floor and the report said "0 of 23"; measured on the tint a reader sees, QB is 4.06:1 --
    so the instrument built to make a shortfall VISIBLE was blind to the only one there was.
    """
    if name.startswith("pill:"):
        return _composite_hex(position_pill_color(name[5:])[0], TOKENS["surface"])
    return TOKENS["surface"]


def contrast_ratio(token_a: str, token_b: str) -> float:
    """WCAG 2.x relative-luminance contrast ratio between two TOKENS entries, 1.0 to 21.0.

    Here so the design system can state its own legibility instead of asserting it in a
    comment. The 4.5:1 floor the LEGIBILITY POLICY holds every foreground token to is WCAG AA
    for normal text -- an external standard, not a number chosen to fit this palette, which is
    the whole distinction #56 draws between a bound and a threshold. A repaint that reads well
    to the person making it and falls short here is a repaint that lost information -- which is
    why the shortfall is REPORTED (legibility_report, warn_if_out_of_policy) rather than
    asserted: the standard stays external, the enforcement stays human."""
    return _contrast_hex(TOKENS[token_a], TOKENS[token_b])


def legibility_scope() -> dict[str, float]:
    """{name: floor} -- exactly what the written policy holds, and to what. Pills are keyed
    "pill:<POS>" so one report covers both families. Computed from TOKENS and
    POSITION_PILL_TOKENS at call time rather than listed once, so a token added later is
    inside the policy the moment it exists, not when somebody remembers to enrol it."""
    scope = {name: WCAG_AA_NORMAL_TEXT for name in TOKENS if name.endswith("-b")}
    scope.update({name: WCAG_AA_NORMAL_TEXT for name in ("ink", "muted", "pure") if name in TOKENS})
    if "dim" in TOKENS:
        scope["dim"] = WCAG_AA_LARGE_TEXT
    scope.update({f"pill:{position}": WCAG_AA_NORMAL_TEXT for position in POSITION_PILL_TOKENS})
    return scope


def legibility_report() -> list[dict]:
    """Every name in legibility_scope() measured on `surface`, the tone text sits on:
    [{"name", "hex", "ratio", "floor", "meets"}]. `ratio` is unrounded, so `meets` is the
    same comparison a reader would make from the row and never disagrees with it by a
    rounding. Measures and reports; never asserts."""
    rows = []
    for name, floor in legibility_scope().items():
        hex_value = POSITION_PILL_TOKENS[name[5:]] if name.startswith("pill:") else TOKENS[name]
        # `#380`: each name's OWN ground, not `surface` for all of them. A pill sits on its tint.
        ratio = _contrast_hex(hex_value, legibility_ground(name))
        rows.append({"name": name, "hex": hex_value, "ratio": ratio, "floor": floor,
                     "meets": ratio >= floor})
    return rows


def legibility_shortfalls() -> list[dict]:
    return [row for row in legibility_report() if not row["meets"]]


def warn_if_out_of_policy() -> list[dict]:
    """The whole of the policy's enforcement: ONE LegibilityWarning naming every shortfall,
    returned as well so a caller can print or log it. Visible in any run that calls this,
    fatal in none. Silent, returning [], when the palette is inside policy."""
    short = legibility_shortfalls()
    if short:
        detail = ", ".join(f"{row['name']} {row['ratio']:.2f}:1 < {row['floor']}:1" for row in short)
        warnings.warn(
            f"design_system LEGIBILITY POLICY: below the written floor on the tone each "
            f"name's text sits on (`surface`, or its own tint for a pill) -- {detail}",
            LegibilityWarning, stacklevel=2,
        )
    return short


# ---------------------------------------------------------------------------------------
# Position identity is a SEPARATE semantic axis from value and urgency, and these colors are
# deliberately not the accents above: a position pill and an injury pill share a table row, so
# an amber TE pill beside an amber Questionable pill would say two different things in one
# color (the Questionable pill was gold until the ruling recorded at TOKENS["amber"]).
#
# THE ORIGINAL CLAIM WAS BROADER THAN THE CODE, AND FALSE. The old hand-written map said its
# colors were "chosen to stay clear of hues this app already uses to MEAN something", while two
# of the six WERE semantic token values copied verbatim -- RB was cliff-b exactly, TE was
# block-b exactly -- and WR was the same drifted #38bdf8 that had leaked into the summary badge.
# Nothing tested the claim, so nothing caught it.
#
# The claim is now narrowed to what actually constrains the design and CAN be checked: a pill
# must be perceptually separable from the two INJURY pill colors it can share a row with, and
# from the other five pills. That is the real co-occurrence; "distinct from every semantic hue
# at once" was never achievable alongside nine accents and was not what the row needed.
#
# `#311`: K MOVED, AND THE MAP GREW BY FOUR. Two defects, found by measuring the rules against
# their own population rather than reading them.
#
# K was "#a09480", which is dE **2.8** from TOKENS["muted"] and 4.2 from TOKENS["tie-b"] -- the
# quiet-text tier. A position pill the colour of body text is not a position pill, and no rule
# here could see it: the four enforced rules govern 8 of the 29 tokens, and `muted` is not one
# of them. `#fab87e` stays in K's own hue family (28 deg against 38) so the pill reads as moved
# rather than replaced, clears every governed distance at >= 32.9, and takes contrast on
# `surface` from 5.80 to 10.07. `#fff6a5` would additionally clear every UNGOVERNED token at
# >= 31.2 and is recorded in the register as the option not taken: it is dE 45.1 from today's K
# and reads loud for what is meant to be the quiet position, and the floor adopted here is the
# text-tier one, not an accent floor nobody has argued for (`#56` -- a bound is not a threshold).
#
# The four IDP entries are what the prototype needed and the app never had. `_palette.py` had
# already written down the consequence: "the app's POSITION_PILL_TOKENS has six entries and
# falls back to K's neutral for anything unmapped, so an IDP league draws DL, LB and DB in one
# colour" -- three positions, one chip, and that chip the colour of body text. Two of the
# fixture's six formats are IDP leagues. Measured against the enforced rules, the worst number
# anywhere in the four is 33.1 (DB against WR) on a 25.0 floor.
#
# `#318`: QB, RB AND TE MOVED OFF THE RESERVED STATE HUES. The prototype's `shared.css` reserves
# four colours for what a thing IS DOING rather than what it IS -- "gold is now/selected/yours,
# amber is caution and assumption, emerald is the slot a pick would fill, violet is withheld" --
# and nothing encoded it, so three pills had drifted into them. Measured against the palette that
# actually renders: QB sat dE 10.9 from the withheld violet, RB 21.4 from emerald, TE 21.7 from
# amber. QB's was visible: a violet `QB` chip and a violet-bordered `WITHHELD` badge appeared in
# one viewport and read as one colour.
#
# Each move stays inside +/-13 degrees of its own hue, so the pill reads as moved rather than
# replaced. The cost, recorded rather than hidden: QB and WR are now two BLUES, and they are
# often adjacent doors. Their dE is 36.3, slightly BETTER than the 35.6 they had -- but the old
# pair crossed the blue/violet boundary and the new one does not, so the metric scores the change
# as an improvement while the eye scores it a regression. Owner looked at the render and took it:
# the collision removed is worse than the adjacency created.
POSITION_PILL_TOKENS: dict[str, str] = {
    "QB": "#2a81fc", "RB": "#0ca89c", "WR": "#4aa8ef",
    "TE": "#ff6042", "K": "#fab87e", "DEF": "#ef7fc0",
    "DL": "#4cec4c", "LB": "#ff45ed", "DB": "#6ad8f0", "IDP": "#99a851",
}

#: Tokens that say what a thing is DOING, not what it IS. A position pill is an IDENTITY, so it
#: must not wear one of these. The vocabulary is the prototype's own sentence, quoted above, and
#: `#318` is where it stopped being prose only.
#:
#: WHAT THIS ADDS BEYOND RULE 1, stated so the rule is not mistaken for a broader claim than it
#: makes -- the error the original pill block records making once already. At 25.0 the injury
#: pair `amber-b`/`crimson-b` is already governed by the injury rule, and `gold-b`/`crimson`
#: never bind for any of the ten. The reservations that actually bite are `violet-b` (QB),
#: `emerald-b` (RB) and `amber` (TE). The rule is still written over all ten, because a rule
#: narrowed to the members that happen to fail today is `#56`'s error in a new costume.
RESERVED_SEMANTIC_HUES: dict[str, str] = {
    "gold": "now / selected / yours", "gold-b": "now / selected / yours",
    "amber": "caution and assumption", "amber-b": "caution and assumption",
    "emerald": "the slot a pick would fill", "emerald-b": "the slot a pick would fill",
    "violet": "withheld", "violet-b": "withheld",
    "crimson": "injury", "crimson-b": "injury",
}

#: The quiet-text tier a pill must not be mistaken for. Named here because `#311` added a rule
#: over it and a rule needs a population with one home (`#126`). These are the tokens text is
#: SET IN, as against the accents a figure is coloured with -- a pill landing on one of them is
#: not "a bit close to an accent", it is indistinguishable from the prose around it.
QUIET_TEXT_TOKENS: tuple[str, ...] = ("ink", "pure", "muted", "dim", "tie", "tie-b")
#: DEF and DST are the same slot under two spellings, never two different things.
POSITION_PILL_ALIASES: dict[str, str] = {"DST": "DEF"}
#: What a pill falls back to for a position with no entry.
#:
#: THIS USED TO BE THE STRING "K", AND ITS OWN COMMENT DESCRIBED THE DEFECT: "the same neutral K
#: uses, so an unmapped position reads as 'no positional claim' rather than borrowing another
#: one's color". But K IS a position -- the kicker's own pill -- so an unmapped position rendered
#: in the kicker's identity, which is exactly the borrowing the comment claimed to avoid. A test
#: pinned it (`assertEqual(position_pill_color("NOT_A_POSITION"), position_pill_color("K"))`),
#: which is why nothing ever complained.
#:
#: It also explains why K was colour-bound. One pill was asked to be IDENTIFIABLE (a position)
#: and UNREMARKABLE (the fallback) at once; it was solved toward unremarkable until it reached
#: dE 2.8 from body text.
#:
#: So the absence marker is now its own thing, derived from `muted` DELIBERATELY: "no position
#: known" is an absence, and the absence contract (`#187`) says an absence must not be rendered
#: as a value. A quiet chip reads as "nothing claimed here"; a kicker-coloured chip claims a
#: kicker. It is NOT in POSITION_PILL_TOKENS and is NOT held to the pill rules -- being close to
#: the quiet-text tier is the point of it, not a violation.
POSITION_PILL_ABSENT = TOKENS["muted"]


def position_pill_color(position: str) -> tuple[str, str]:
    """(tinted background, foreground hex) for a position pill, derived from one map instead of
    a hand-written literal per position. Mirrors the badge convention: the same color at 0.18
    behind its full-strength self."""
    key = POSITION_PILL_ALIASES.get(position, position)
    hex_value = POSITION_PILL_TOKENS.get(key, POSITION_PILL_ABSENT)
    h = hex_value.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r},{g},{b},0.18)", hex_value


def expand_rgba_markers(css: str) -> str:
    """Expand `__RGBA_<token>_<percent>__` into a real rgba() string from TOKENS.

    CSS needs alpha-blended tints in places a bare custom property cannot supply one
    (`background: rgba(...)` for a 24%-opacity press state, say). Before this, those were
    hand-written triplets -- which is how four of them were still carrying the OLD palette's
    sky long after the token changed, invisible to any search for the token's name. A marker
    keeps the token as the single source while still emitting a literal."""
    return re.sub(
        r"__RGBA_([a-z0-9-]+)_(\d+)__",
        lambda m: token_rgba(m.group(1), int(m.group(2)) / 100.0),
        css,
    )


def main() -> int:
    """`python3 design_system.py`: the LEGIBILITY POLICY, measured, for a person to read.
    Exit 0 whether or not anything is short -- this is the report, not a gate."""
    for row in legibility_report():
        flag = "" if row["meets"] else "   <-- BELOW THE WRITTEN FLOOR"
        print(f"{row['name']:12s} {row['hex']}  {row['ratio']:6.2f}:1  floor {row['floor']}:1{flag}")
    short = legibility_shortfalls()
    print(f"\n{len(short)} of {len(legibility_scope())} below the written floor on the tone "
          f"each name's text sits on -- `surface`, or its own 0.18 tint for a pill (#380) "
          f"-- advisory by ruling (see LEGIBILITY POLICY), exit 0 either way")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
