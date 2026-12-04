# CHANGELOG

Last updated: 2026-12-04

## CREED V7 — Native Intelligence, Student-First Execution & Obsidian Telemetry UI
- **UI/UX Overhaul ("Obsidian Telemetry"):** Consolidated 12 developer-labeled bottom-dock tabs into a clean 5-destination macOS left navigation rail (`Home`, `Chat`, `Workspace`, `Automations`, `Settings`) with `⌘1`–`⌘5` shortcuts, native macOS menu bar, centralized design tokens (`gui/styles/design_tokens.py`), native `📎` file attachment picker in Chat/Home, and a 7-state Central Intelligence Core (`Idle`, `Listening`, `Thinking`, `Executing`, `Waiting for Approval`, `Responding`, `Error`).
- **Student-First Intelligence (`modules/study_assistant.py`):** Added document-grounded study analysis (headings, definitions, formulas with provenance), Markdown revision sheet generator, practice question generator, attempted-solution mistake classifier (sign, unit/magnitude, formula), doubt tracker, and deadline-aware study planner.
- **Apple Silicon MLX & Model Orchestration (`core/mlx_provider.py`):** Added `MLXProvider` with 16 GB unified memory budgeting (`<= 10.0 GB` ceiling, single-model unload policy), task-aware `ModelOrchestratorV7`, and non-fabricated `InferenceBenchmarkSuite`.
- **Native macOS Integration (`core/macos_native.py`):** Added `KeychainStore` (`/usr/bin/security`), `MacOSPermissionsManager` (point-of-need readiness & System Settings links), and `LocalCalendarEmailBridge` (read-only Apple Calendar inspection + approval-gated local `.eml` and `.ics` drafts).
- **Verification & Release Hygiene:** Added `tests/test_creed_v7.py` (`148/148` total tests passing, `0` regressions), added `scripts/capture_ui_screenshots.py`, updated `.gitignore` and `.env.example`, and published complete `docs/V7/` documentation.

## CREED V3–V6
- 6-path model routing, SQLite WAL persistence (`creed.db` v1–v4, `creed_v4.db` v1–v2), Projects V2, Memory V3 consolidation/relations, Workflows V2 (10 templates), Research sessions & claims, Unified Work/Briefing, V6 Role-Scoped Agent Coordinator, Persistent Event Store, Backup/Verify/Restore, and local Extension support.

## Features (Earlier History)
- test changelog system

## Documentation
- update changelog
- initalize changelog

## Other
- Merge branch 'main' of https://github.com/Goggymon/creed
- patch : fixed changelog
- Revise README for updated project details
- phase : Added FASTAPI Backend and intialized engine on startup
- chore: add dependency txt file
- phase: finalize stability layer
- Initialize README with project details and roadmap
- chore:add gitignore and clean tracking
- Delete path_utils.py
- Delete e.nv
- Add script to generate CHANGELOG from git logs
- PErsonality
- AI FALLBACK + REPO RECOVERED

