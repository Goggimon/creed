# CREED — UI Design System (December 2026)

**Source of Truth:** `gui/styles/design_tokens.py`, `gui/styles/theme.qss`

## 1. Visual Philosophy
CREED is a dedicated personal macOS operating environment built on **dark graphite foundations**, **deep charcoal surfaces**, **crisp hairline borders**, **subtle neutral typography**, and **controlled crimson/red accents**. Generic blue-purple AI gradients, decorative noise, and constant high-FPS idle animations are removed.

## 2. Color Tokens (`gui/styles/design_tokens.py`)
| Role | Token | Value | Usage |
| :--- | :--- | :--- | :--- |
| Obsidian Base | `bg_obsidian` | `#0B0C0E` | Window backdrop, workspace canvas |
| Graphite Chrome | `bg_graphite` | `#111317` | Top telemetry bar, bottom dock, inputs |
| Charcoal Surface | `bg_charcoal` | `#14161B` / `#16191F` | Panel cards, context rail, task cards |
| Hairline Border | `border_subtle` | `rgba(255, 255, 255, 0.07)` | Architectural separation without clutter |
| Controlled Red | `accent_red` | `#DC2626` / `#EF4444` | Primary action, active tab underline, AI border, focus ring |
| Neutral Text | `text_primary` / `text_secondary` / `text_muted` | `#ECEEF2` / `#A1A7B3` / `#6E7582` | Hierarchy across titles, body, and telemetry |
| Semantic Status | `status_ok` / `status_warn` / `status_error` | `#10B981` / `#F59E0B` / `#EF4444` | Verified outcomes, approval gates, errors |

## 3. Central Intelligence State System (`RadialHubWidget`)
The central dot-matrix intelligence field renders natively in `QPainter` (532 precomputed lattice points, zero startup pixmap stalls) with adaptive frame cadence (`80 ms` idle, `50 ms` planning/verifying/approval, `33 ms` active) and automatic pause on `hideEvent`.

Supported states: `Idle`, `Listening`, `Recording`, `Thinking`, `Processing`, `Reasoning`, `Planning`, `Executing`, `Awaiting Approval`, `Verifying`, `Completed`, `Speaking`, `Interrupted`, `Retrying Connection`, `Error`, `Stopped`.

## 4. Interaction & Approval Hierarchy
- **Inline Approval Banner (`QFrame#approval_banner`)**: High-contrast charcoal-amber strip directly above the `01 INTELLIGENCE` input bar displaying `[Reversible / Non-reversible]`, `approval_id`, `what`, and `why`, paired with unambiguous `APPROVE` (`primary_btn`) and `REJECT` (`secondary_btn`) actions.
- **Chat Streaming (`ChatBubble`)**: Borderless editorial blocks (`user_msg` neutral hairline, `ai_msg` crimson left accent) with `32 ms` debounced rich-text updates and immediate flush on completion.
- **Task Inspector (`03 TASKS`)**: Selected task highlighted with a `1px solid #DC2626` border; step dependency (`Depends On`) and emerald verification evidence displayed inline.
