# CREED V7 — Implementation Report

**Date:** December 4, 2026  
**Baseline:** CREED V6 (`142/142` passing tests) → **CREED V7 (`148/148` passing tests, `0` regressions)**

## 1. Summary of V7 Engineering Changes

1. **Phase 0 Audit Completed First:** Traced all 12 V6 tabs and underlying subsystems in `docs/V7/V6_CAPABILITY_AUDIT.md`, `docs/V7/UI_UX_AUDIT.md`, and `docs/V7/UI_UX_DESIGN_DIRECTIONS.md`.
2. **Student-First Intelligence (`modules/study_assistant.py`):**
   - Document-grounded analysis of authorized PDF/Markdown/text files (`analyze_document`) separating extracted source facts from generated study aids; refuses to fabricate content for missing or unreadable/blank files.
   - Structured Markdown revision sheet generator (`generate_revision_sheet`) with `[From Source]` and `[Generated from Source Concepts]` provenance tags.
   - Practice question generator, attempted-solution error classifier (`sign_error`, `unit_or_magnitude_error`, `formula_mismatch`, `calculation_or_conceptual_error`, `correct`), persistent doubts tracker, and deadline-aware study planner (`plan_revision`) that detects overload and refuses to fabricate unknown timetables.
3. **Apple Silicon MLX-LM, Orchestration & Benchmarking (`core/mlx_provider.py`):**
   - `MLXProvider` implementing `BaseAIProvider` with strict 16 GB unified memory guard (`<= 10.0 GB` safe ceiling), automatic model unload + Metal cache clear, local HF cache discovery, and graceful fallback to Ollama when `mlx_lm` is not installed.
   - `ModelOrchestratorV7` classifying `lightweight_chat`, `complex_reasoning`, `coding`, `document_analysis`, and `tool_execution` across available local models.
   - `InferenceBenchmarkSuite` measuring TTFT, tokens/sec, total latency, reliability, and peak RSS with honest `is_mock` tagging.
4. **Native macOS Integration (`core/macos_native.py`):**
   - `KeychainStore` using macOS `/usr/bin/security` (`com.creed.assistant`).
   - `MacOSPermissionsManager` explaining and checking Files & Folders, Microphone, Automation, Accessibility, and Notifications with System Settings links.
   - `LocalCalendarEmailBridge` providing read-only Apple Calendar inspection and approval-gated local `.eml` / `.ics` draft creation (`sent: False` / `imported: False`).
5. **Complete UI/UX Redesign ("Obsidian Telemetry"):**
   - Consolidated 12 confusing bottom-dock tabs into a 5-destination macOS left navigation rail (`Home`, `Chat`, `Workspace`, `Automations`, `Settings`) with `⌘1`–`⌘5` shortcuts, native `QMenuBar`, `📎` file attachment picker, 7-state `RadialHubWidget`, and full backward compatibility for all existing V6 GUI tests.
6. **Composition Root & APIs (`core/router.py`, `modules/base_ai.py`, `api/server.py`):**
   - Registered `"mlx"` in `ProviderRegistry.create_default()` while keeping `"ollama"` as default.
   - Exposed `/api/study/*`, `/api/mlx/*`, `/api/benchmarks`, `/api/permissions`, and `/api/drafts/*`.
