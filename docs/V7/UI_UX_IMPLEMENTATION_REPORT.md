# CREED V7 — UI/UX Implementation Report

**Selected Visual Direction:** Direction 1 — **Obsidian Telemetry** (see `docs/V7/UI_UX_DESIGN_DIRECTIONS.md`)

## 1. Components Redesigned
- **Centralized Design System (`gui/styles/design_tokens.py`, `gui/styles/theme.qss`):** Unified matte obsidian surfaces (`#090A0C` → `#101216` → `#14171D`), controlled crimson accent (`#E03E3E`), high-contrast SF Pro typography (`#F1F3F5`), and SF Mono reserved strictly for badges/telemetry.
- **Main Application Shell (`gui/main_window.py`):** Replaced the cramped 12-button bottom dock with a 196px native macOS-style left navigation rail (`Home ⌘1`, `Chat ⌘2`, `Workspace ⌘3`, `Automations ⌘4`, `Settings ⌘5`), native `QMenuBar`, clean top bar (removed `UVICORN` jargon), and rail inference footer.
- **7-State Central Intelligence Core (`gui/components/radial_hub.py`):** Added distinct visual signatures for `Idle`, `Listening` (concentric acoustic rings), `Thinking` (crimson harmonic wave), `Executing` (cyan/crimson orbital ticks), `Waiting for Approval` (amber double-bracket halo), `Responding` (luminous stream cadence), and `Error` (dashed fracture ring).
- **New Cohesive Views (`gui/components/v7_views.py`):** Built `HomeView`, `WorkspaceView` (with interactive `StudyAssistantPanel`), `AutomationsView` (plain-English routines + Active Tasks/Approvals + Advanced Workflows), and `SettingsView` (with `PermissionsAndMlxPanel`).
- **Input Bar & Command Palette (`gui/components/input_bar.py`, `gui/components/command_palette.py`):** Added native macOS `📎` file attachment picker (`QFileDialog`) and updated `⌘K` commands to student-first destinations.

## 2. Components Retained & Reused
- Lightweight QPainter 3D dot-lattice engine in `RadialHubWidget` (12.5–30 FPS adaptive cadence, pauses when hidden).
- `ChatView`, `TasksTab`, `ProjectsTab`, `ResearchTab`, `WorkflowStudioTab`, `SettingsTab`, `ModelsTab`, `MemoryTab`, `SystemsTab`, `ToolsTab`, `ActivityMonitorTab`, and `WebSocketWorker` / `ApiWorker`.

## 3. Visual Verification & Screenshots
- **Automated Design-System & Offscreen Shell Tests:** Added in `tests/test_creed_v7.py` (verifies all 7 states, 5 destinations, legacy tab mapping, and clean shutdown).
- **Before/After Screenshots:** Because `PySide6` inside `.venv` cannot execute inside the sandbox, run `.venv/bin/python scripts/capture_ui_screenshots.py` locally on macOS to generate PNGs of all 5 screens at `1280×820` and `1040×660` in `docs/V7/screenshots/`.

## 4. Known Visual Limitations
- Light appearance (`Porcelain Studio`) is documented as an alternative direction; V7 ships dark-first (`Obsidian Telemetry`) to match user ergonomics.
- Secondary sub-tabs (`ProjectsTab`, `WorkflowStudioTab`, `ActivityMonitorTab`) inherit V7 QSS styling cleanly while retaining their existing V4 internal layouts.
