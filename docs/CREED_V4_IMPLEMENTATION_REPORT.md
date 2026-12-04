# CREED V4 Implementation Report & Engineering Audit

**Date:** December 4, 2026

## 1. Capability Implementation Matrix

| Subsystem | Status | Main Files | Key Permissions / Safety | Tests | Known Limitations |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **V4 SQLite Store & Migrations** | Implemented & Tested | `infrastructure/v4_store.py` | WAL mode, FK constraints, integrity check, backup | `test_v4_store_migrations_integrity_backup_and_export` | Single migration `v1`; restore UI planned for V4.1 |
| **Project Intelligence** | Implemented & Tested | `core/projects.py`, `api/server.py`, `gui/components/v4_tabs.py` | Scoped metadata; never duplicates global DB | `test_v4_projects_crud_switch_items_and_prompt_inference` | Prompt inference uses name/root match + active fallback |
| **Cross-Domain DAG Planner** | Implemented & Tested | `core/planner.py` | Max 12 steps, acyclic validation, approval propagation | `test_v4_planner_cross_domain_and_parallel_code_audit` | Dynamic mid-run replanning still relies on agent turn |
| **Memory V2 (8 Categories)** | Implemented & Tested | `core/memory_v2.py` | Rejects untrusted `webpage`/`untrusted_tool` promotion into `preference`/`fact` | `test_v4_memory_v2_categories_dedup_ttl_scoring_and_untrusted_guard` | Lexical + tag + confidence scoring (no dense vector index yet) |
| **Web Research Operator** | Implemented & Tested | `modules/web_research.py`, `gui/components/v4_tabs.py` | SSRF guard (blocks loopback/private/local), untrusted framing, approval-gated export | `test_v4_web_research_ssrf_guard_html_extract_sessions_and_cited_export` | Static HTML fetch; JS-heavy SPAs report low-text warning honestly |
| **Workflow Ecosystem V2** | Implemented & Tested | `core/workflows_v2.py`, `gui/components/v4_tabs.py` | Enforces `AuthorizationPolicy` per step; pauses on approval-gated tools | `test_v4_workflow_engine_templates_variables_versioning_rollback_and_execution` | 10 built-in templates + visual step-chain builder; drag-canvas planned for V4.1 |
| **Clipboard Intelligence** | Implemented & Tested | `modules/clipboard_intelligence.py` | Explicit opt-in inspect (`allow_inspect`); zero silent background polling | `test_v4_clipboard_privacy_snippets_and_transforms` | Text/URL/JSON/code only (no binary image clipboard) |
| **Image & Local OCR** | Implemented & Tested | `modules/image_intelligence.py` | Strictly local (`sips`/header parse + macOS Vision `swift`/tesseract); never uploads | `test_v4_image_metadata_and_local_ocr_honest_handling` | Vision OCR requires host macOS runtime outside sandbox |
| **Desktop & System Intelligence** | Implemented & Tested | `modules/desktop_intelligence.py`, `gui/components/v4_tabs.py` | Read-only CPU/RAM/disk/processes; explicit supported vs unsupported app registry | `test_v4_desktop_app_registry_system_metrics_and_code_symbols_git` | Arbitrary third-party UI scripting explicitly unsupported |
| **Developer Environment Intel** | Implemented & Tested | `modules/coding_operator.py` | Authorized-root scoped; read-only AST symbols & `git status`; approval-gated tests | `test_v4_desktop_app_registry_system_metrics_and_code_symbols_git` | Python AST symbol index; JS/TS symbol index planned for V4.1 |
| **Model Management V2** | Implemented & Tested | `core/models_v2.py` | Real runtime detection (`ollama`/`mlx_lm`/`llama.cpp`); zero fabricated benchmarks | `test_v4_models_v2_runtime_detection_benchmarks_and_fallback` | Live benchmark runs require host Ollama outside sandbox |
| **Notification Center** | Implemented & Tested | `core/notifications.py`, `gui/components/v4_tabs.py` | EventBus-driven, quiet hours (never suppresses approvals/errors), 300-row retention cap | `test_v4_notifications_quiet_hours_and_event_bus` | Desktop OS banner toggle planned for V4.1 |
| **V4 GUI Environments (12 Pages)** | Implemented & Compiled | `gui/components/v4_tabs.py`, `gui/main_window.py`, `gui/components/command_palette.py` | Graphite/Red theme, reduced motion, workspace switcher, `⌘K` palette | Offscreen Qt test in `tests/test_creed_final.py` | Live Cocoa rendering requires local `.venv` execution |
