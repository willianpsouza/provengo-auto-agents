"""House design brief for generated app frontends.

Ported from the Impeccable skill's quality floor (craft-floor) and Operate-mode depth — the
rules for app UIs / dashboards, which is what the full-stack pipeline generates — plus the real
house visual language (Tailwind 4, the ProvengoManager palette). The agent runtime (codex) has no
access to the skill itself, so the rules travel as data: injected into the frontend generation
prompt, and used as the checklist for an advisory design review.

Operate mode (not Persuade): the tool should disappear into the task. Earned familiarity over
expression; brand lives in precise details. Design is data here — add to it without engine changes.
"""
from __future__ import annotations

DESIGN_BRIEF_VERSION = "1.0.0"

# Injected into the frontend codegen prompt. Dense on purpose; every line is a build constraint.
OPERATE_DESIGN_BRIEF = """\
DESIGN QUALITY FLOOR (Operate mode — this is an app UI, make the tool disappear into the task).
Build to this, do not announce it. Earned familiarity beats novelty; brand lives in precise details.

Typography
- One well-tuned sans for headings, buttons, labels, body and data. No display/body pairing.
- Fixed rem type scale, NOT fluid/clamp. Tight ratio 1.125-1.2 between steps. Tracking floor -0.04em
  (usually -0.02 to -0.03em reads better). Body/prose measure 65-75ch; dense tables may run wider.

Color
- Restrained palette by default. One accent color, used ONLY for primary actions, current selection
  and state indicators — never decoration. Heavy/full-saturation accents never on inactive states.
- A second neutral layer for sidebars/toolbars/panels (slightly cooler or warmer than the content).
- Full state-color vocabulary, standardized: hover, focus, active, disabled, selected, loading,
  error, warning, success, info.
- Secondary text on a colored surface is tinted from that hue, never flat gray.

Contrast & depth
- Body and placeholder text contrast >= 4.5:1; large text >= 3:1.
- Shadows carry a real offset AND a soft blur. No zero-offset colored halos. Declare elevation once:
  border OR shadow, never a 1px border under a wide soft shadow (ghost card). Card radii 12-16px;
  pills only for small controls.

Components — every interactive element ships ALL states
- default, hover, focus (visible keyboard focus ring), active, disabled, loading, error.
- Skeleton states for loading, not a spinner in the middle of content.
- Empty states that teach the interface (what it is, how to add the first item), not "nothing here".
- Consistent affordances across the app: same button shape, same form-control vocabulary, same icon
  style. Icons are drawn from a real icon library or authored SVG in one consistent stroke — never
  emoji or unicode glyphs standing in for icons.
- Overlays (dropdowns, menus, dialogs) must escape clipping ancestors (dialog/popover/fixed/portal).

Browser surfaces (cheapest signal the page was built, not assembled — theme them from the palette)
- Text selection, the caret, custom scrollbars, focus rings, underline offset, and tabular numerals
  in data. Do not ship browser defaults for these.

Motion
- 150-250ms on most transitions. Motion conveys STATE only (change, feedback, loading, reveal).
- No orchestrated page-load choreography — the app loads into a task, not a show.

Layout
- Responsive behavior is structural (collapse sidebar, responsive table, breakpoint columns),
  not fluid typography.

Copy
- The product's own language. Controls name their action; errors name the problem AND the recovery.

Do NOT (category slop — these read as amateur and are banned here)
- Gradient text (emphasis comes from weight/size). Glass/blur as decoration.
- A kicker/eyebrow label above a heading (banned outright — the heading carries its own weight).
- A page built as a grid of same-size icon+heading+text cards; nested cards.
- Section numbers (01/02/03) unless the sequence itself carries needed information.
- A colored border-left/right above 1px on cards/list items/alerts. Hard offset block shadows.
- Sparklines/progress-rings/soft rounded rectangles standing in for real content.
- Monospace as a "technical" costume (use it only for code, data, measurement).
- A modal as the first thought — exhaust inline/progressive alternatives first.
"""

# Checklist for the advisory llama design review of the generated frontend source.
DESIGN_REVIEW_CHECKLIST = """\
Review the frontend source against this Operate-mode quality floor. For each miss, give ONE
build-safe refinement (a specific class/style/structure change) — do not rewrite the app. If a
point is already satisfied, skip it. Keep every suggestion compatible with a passing `next build`.

Check: single tuned sans + fixed rem scale; restrained palette with one accent used only for
actions/selection/state; full component states (hover/focus/active/disabled/loading/error) with a
VISIBLE keyboard focus ring; skeleton (not spinner) loading; an empty state that teaches; themed
browser surfaces (selection, caret, scrollbar, focus ring, tabular numerals); text contrast >=4.5:1;
shadows with offset+blur (no ghost card = never border+wide-shadow together); card radii 12-16px;
150-250ms state-only motion; errors that name problem + recovery; icons from a set (no emoji).
Flag any slop: gradient text, eyebrow/kicker above a heading, same-size-card page scaffold,
section numbers, colored thick border-left, modal-first.

Output: either "No material design issues." or up to 8 bullets, each `file: change` — most impactful
first. Nothing else.
"""
