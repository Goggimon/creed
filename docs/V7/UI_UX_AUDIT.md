# CREED V6 — Complete UI/UX Audit

**Date:** December 4, 2026  
**Audited Surface:** `gui/main_window.py`, `gui/styles/theme.qss`, `gui/styles/design_tokens.py`, `gui/components/*.py`  
**Note on Screenshots:** Automated offscreen screenshot capture requires `PySide6` inside `.venv`, which is blocked from executing inside this sandboxed session (`Operation not permitted`). All findings below are traced directly from live QSS, Qt layout code, and widget geometry. A local screenshot verification script (`scripts/capture_ui_screenshots.py`) is provided in V7 so before/after screenshots can be captured cleanly in `.venv` on macOS.

---

## 1. Audit Across All 15 UX Dimensions

| Dimension | Current V6 State | Specific Weaknesses Identified |
| :--- | :--- | :--- |
| **1. Visual Hierarchy** | Weak outside `00 HUB` | Sub-tabs (`08`–`11`) stack flat form bars above uniform `QFrame#panel_card` lists; nothing signals primary vs secondary action. |
| **2. Layout Consistency** | Fragmented | `01 CHAT` has a 220px left rail; `00 HUB` is full-bleed; `08`–`11` use inline CSS overrides (`#E5484D`, `#2A2E37`, `border-radius: 8px`) that clash with `theme.qss` (`#DC2626`, `border-radius: 6px`). |
| **3. Spacing** | Cramped in navigation, uneven in forms | 12 dock buttons in a single 44px bottom bar crowd horizontally at `1040px` minimum width; inconsistent `8px`/`10px`/`14px`/`18px` margins. |
| **4. Typography** | Over-reliant on `Menlo` monospace | Almost every label, button, subtitle, and status string uses uppercase monospace (`Menlo 10px–11px`), making the app feel like a server log viewer instead of a personal assistant. |
| **5. Color System** | Two competing reds & inconsistent grays | `design_tokens.py` uses `#DC2626`, while `v4_tabs.py` and `command_palette.py` hardcode `#E5484D`, `#E2E8F0`, `#CBD5E1`, `#101216`. |
| **6. Navigation** | Overloaded (12 bottom-dock tabs + redundant hub anchors + non-functional workspace dropdown) | A student has to guess whether to click `03 TASKS`, `08 PROJECTS`, `09 WORKFLOWS`, or `10 RESEARCH`. Bottom dock violates macOS left-sidebar conventions. |
| **7. Information Density** | Poor balance | `00 HUB` leaves ~65% empty space with 5 abstract anchors; `01 CHAT` rail dumps 10 technical routing fields (`TIER`, `FALLBACK`, `CONSENT`) next to every conversation. |
| **8. Component Consistency** | Mixed styling | `v4_tabs.py` and `command_palette.py` bypass `theme.qss` with hardcoded inline `setStyleSheet(...)` calls. |
| **9. Responsiveness** | Breaks near min width (`1040x660`) | 12 bottom dock buttons squeeze tightly at `1040px`; long workflow descriptions wrap awkwardly. |
| **10. Animation Quality** | Good core lattice, abrupt page transitions | `RadialHubWidget` is lightweight (12.5–30 FPS, pauses when hidden), but maps 16 overlapping internal states to nearly identical red/gray pulses; lacks crisp visual distinction for `Waiting for Approval` vs `Executing` vs `Responding`. |
| **11. Empty States** | Plain gray single-line labels | Empty Projects, Research, and Notifications show raw muted strings with no guided next action or example prompts. |
| **12. Loading States** | Missing / ambiguous | Actions like `SAVE WORKFLOW`, `REFRESH`, and `RUN` give little immediate visual progress feedback. |
| **13. Error States** | Minimal & inconsistent | Only `SettingsTab` and `TasksTab` show inline errors; `ProjectsTab`, `ResearchTab`, and `WorkflowStudioTab` silently swallow failed API calls. |
| **14. Accessibility** | Low contrast on muted labels (`#6E7582` on `#0B0C0E`) & tiny `10px` fonts | `10px` uppercase monospace labels are hard to scan during long study sessions; no keyboard shortcuts for switching primary destinations (`⌘1`–`⌘5`). |
| **15. Interaction Clarity** | Developer jargon throughout | Terms like `UVICORN: ONLINE`, `DAG`, `SYS // 03`, `fs_classify_files`, `Variables JSON`, and `Local Weights` alienate non-developer users. |

---

## 2. Why V6 Feels Unsatisfactory

1. **Architecture Leaked Into Navigation:** Every engineering release (V1, V3, V4) appended new tabs (`08 PROJECTS`, `09 WORKFLOWS`, `10 RESEARCH`, `11 MONITOR`) instead of reorganizing around how a person actually works.
2. **Developer Telemetry Everywhere:** The top bar advertises `UVICORN: ONLINE`, the chat sidebar exposes raw router internals, and Workflow Studio asks for JSON payloads.
3. **Inconsistent Design Execution:** Half the widgets read `theme.qss` while the other half hardcode conflicting colors and radii.
4. **Disconnected Hub:** `00 HUB` looks cool at first glance, but it doesn't show your daily study briefing, active tasks, pending approvals, or recent chats—forcing you to click away immediately.

---

## 3. What to Retain vs Redesign

**Retain:**
- The lightweight native-Qt `RadialHubWidget` 3D dot-lattice rendering engine (fast, zero startup stall, Apple Silicon friendly).
- The dark, refined graphite + controlled crimson brand DNA (distinct from generic blue/purple AI apps).
- The `⌘K` Command Palette concept and inline approval banner in Chat.
- Clean `closeEvent` bounded shutdown and `ApiWorker` / `WebSocketWorker` architecture.

**Redesign Completely:**
- Replace the 12-tab bottom dock with a **5-destination macOS left navigation rail** (`Home`, `Chat`, `Workspace`, `Automations`, `Settings`) with `⌘1`–`⌘5` shortcuts.
- Centralize 100% of colors, typography, spacing, and radii in a single design system (`gui/styles/design_tokens.py` + generated/synced `gui/styles/theme.qss`).
- Upgrade `HOME` into a real command center combining the 7-state Central Intelligence Core, prominent natural-language input, daily briefing, active tasks/approvals, and student shortcuts.
- Upgrade `CHAT` with file attachment support, collapsible session history, clear tool-usage pills, and uncluttered typography.
- Unify Study Assistant, Study Planner, Documents, Projects, and Research inside `WORKSPACE`.
- Replace raw JSON Workflow Studio + duplicate legacy workflows with plain-English `AUTOMATIONS`.
- Consolidate Models, Providers, Permissions, Memory, Voice, Appearance, and Diagnostics cleanly inside `SETTINGS`.
