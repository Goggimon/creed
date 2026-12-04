# CREED V3 UI & Product Design

## 1. Visual Language

- **Palette:** Graphite / Charcoal (`#0B0C0E` canvas, `#13151A` cards, `#2A2E37` hairlines) with Controlled Red (`#E5484D`) reserved strictly for primary actions, active focus rings, and alert states.
- **Typography:** Clean sans-serif hierarchy for content paired with `Menlo` / `SF Mono` for telemetry, timestamps, routing state, and command indices.

## 2. CREED V3 Product Additions

1. **Workspace Switcher (`gui/main_window.py`):**
   - Compact pill selector in the top telemetry bar (`General`, `Research`, `Coding`, `Documents`, `Projects`).
   - Also switchable via `⌘K` Command Palette (`Workspace: Coding`, etc.) and configurable as a persistent default in `07 CONFIG`.
2. **Categorized Searchable Settings Center (`07 CONFIG` in `gui/components/tabs.py`):**
   - Live search input filters settings across 4 clear categories (`Autonomy & Safety`, `Workspace & Interface`, `Intelligence & Routing`, `Voice & Devices`).
   - Exposes `Autonomy Mode` (`ASSISTED`, `SUPERVISED`, `RESTRICTED_AUTOMATION`), `Max Concurrent Steps (1–8)`, `Default Workspace`, `Reduced Motion`, and a one-click `BACKUP NOW` button that triggers `POST /api/backup` and displays the timestamped backup ID.
3. **Upgraded `⌘K` Command Palette (`gui/components/command_palette.py`):**
   - Restyled to match the Graphite & Controlled Red design system.
   - Adds instant workspace switching, one-click timestamped backup, and quick operator prompts (`Inspect Desktop Context`, `Preview Downloads Organization`).
4. **Reduced Motion Accessibility:**
   - Honors `reduced_motion` from `.env` / Settings to skip `QPropertyAnimation` tab transitions.
