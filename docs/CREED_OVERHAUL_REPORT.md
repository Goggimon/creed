# CREED — Performance, Intelligence & UI Overhaul Report (December 2026)

**Repository:** `/Users/kartiknarain/Documents/Apps/creed`  
**Date:** December 4, 2026  

---

## 1. Executive Summary
This overhaul targeted the primary runtime, database, model-orchestration, and GUI bottlenecks identified in `docs/CREED_PERFORMANCE_AUDIT.md`, redesigned CREED's visual identity around a Graphite / Charcoal / Controlled Red operating environment, fixed the system-Python `PySide6` test guard, and added a single-command final verification suite (`scripts/verify_creed.py`).

## 2. Files Modified & Created

### Created
- `docs/CREED_PERFORMANCE_AUDIT.md` — Phase 0 bottleneck audit and severity matrix.
- `gui/styles/design_tokens.py` — Centralized color, spacing, radius, typography, and 16-state intelligence tokens.
- `tests/test_creed_final.py` — Comprehensive final verification test suite (database, caching, agent/approval/recovery, security, performance bounds, and guarded GUI offscreen checks).
- `scripts/verify_creed.py` — Single-command verification runner generating `docs/CREED_FINAL_VERIFICATION.md` and `docs/creed_final_verification.json`.
- `docs/CREED_UI_DESIGN_SYSTEM.md` — Visual design system specification.
- `docs/CREED_OVERHAUL_REPORT.md` — This engineering report.

### Modified
- `infrastructure/sqlite_memory.py` — Reused a persistent WAL `sqlite3.Connection` under `self.lock` (`synchronous=NORMAL`, `temp_store=MEMORY`, `cache_size=-8000`, `busy_timeout=30000`) and closed it cleanly in `close()`, eliminating per-query connect churn and unclosed FD leaks.
- `infrastructure/sqlite_tasks.py` — Reused a persistent WAL `sqlite3.Connection` under `self.lock` and eliminated the N+1 `task_checkpoints` query in `list_tasks()` via a single batched `WHERE task_id IN (...)` query.
- `modules/ai.py` — Replaced per-request `httpx.AsyncClient` instantiation with a persistent pooled `httpx.AsyncClient` (`max_connections=10`, `max_keepalive_connections=5`) and added `aclose()`.
- `modules/system.py` — Added thread-safe TTL caching to `SystemMonitor.probe()` (`12s` hardware adapters, `5s` Ollama tags) with `invalidate_model_cache()` and `invalidate_all()`, eliminating repeated 5s `adb` / Bluetooth / HTTP probe storms.
- `core/tools.py` — Cached Ollama tool schemas in `ToolRegistry.get_ollama_schemas()` with invalidation on `register()`.
- `core/engine.py` — Scheduled `self.ai.aclose()` on shutdown and invalidated `SystemMonitor` model cache on model pull/delete.
- `api/server.py` — Invalidated `SystemMonitor` model cache when settings update `ollama_model` or `ollama_endpoint`.
- `config/settings.py` — Made `python-dotenv` import gracefully optional outside `.venv`.
- `gui/styles/theme.qss` — Redesigned stylesheet to Dark Graphite (`#0B0C0E`), Deep Charcoal (`#14161B`), Controlled Red (`#DC2626` / `#EF4444`), and clean neutral typography.
- `gui/components/radial_hub.py` — Eliminated 72-frame × 1,610-dot main-thread sprite pre-rendering stalls; replaced with lightweight real-time `QPainter` dot-matrix core (532 points, adaptive 12.5–30 FPS, paused on `hideEvent`, 16 states).
- `gui/components/chat_view.py` — Precompiled Markdown/LaTeX regexes and added `32 ms` debounced token rendering + `flush()` to eliminate `O(N²)` per-token main-thread stalls.
- `gui/components/status_bar.py` — Added `hideEvent` timer pause, adaptive idle/active cadence, and Graphite/Red state colors.
- `gui/main_window.py` — Pooled `httpx.Client` across `ApiWorker`, deduplicated in-flight `snapshot` polls, tuned idle poll interval to `8s`, updated canvas backdrop and inline `approval_banner` (`what`/`why`/`reversible`), flushed chat bubble on completion, and closed shared HTTP client on exit.
- `gui/components/tasks_tab.py` — Aligned selected task border (`#DC2626`) and verification evidence styling (`#10B981`) with the design system.
- `tests/test_v1_5_agent_core.py` — Added `@unittest.skipUnless(_HAS_PYSIDE6, ...)` guard to the GUI widget test while keeping the non-GUI `"03 TASKS"` check always active; added `close()` to `_DummyWake`.

## 3. Measured Verification Results (`python3 scripts/verify_creed.py`)
- **Compilation (`8` packages):** `PASS` (`16.68 ms`)
- **Unit & Regression Suite:** `PASS` (`120` run, `0` failed, `0` errors, `19` skipped under system Python `3.9.6` without `.venv`, `2226.24 ms`)
- **Agent Integration & Approval Lifecycle:** `PASS` (`37.39 ms`)
- **Runtime Caching (`ToolRegistry` & `SystemMonitor`):** `PASS` (`0.65 ms`)
- **Security Stress:** `PASS` (`24.77 ms`)
- **Database & Schema `[1, 2, 3, 4]` Integrity:** `PASS` (`8.15 ms`)
- **Performance Regression Bounds:** `PASS` (`1.68 ms`, Peak RSS `35.12 MB`)
- **GUI Offscreen Verification:** `SKIP` under system Python (`PySide6` installed in `.venv` only); verified ready for `.venv/bin/python scripts/verify_creed.py`.
- **Live Host Acceptance (Ollama + Cocoa Desktop):** `NOT TESTED — REQUIRES LOCAL MAC USER EXECUTION`

## 4. Expected vs. Measured Improvements
- **Measured:** Full 120-test suite executes cleanly in `~2.2s` under system Python `3.9.6` with `0` errors (previously `1` error on `PySide6`); `SystemMonitor.probe()` cache hits avoid redundant hardware/HTTP calls (`1` call instead of `N`); `SQLiteMemoryRepository` and `SQLiteTaskRepository` reuse a single persistent WAL connection with zero FD leaks and batched checkpoint reads.
- **Expected on Live Mac Host:** Eliminated startup and state-switch GUI freezes from `RadialHubWidget`'s removed 72-frame sprite pre-renderer; lower idle CPU from adaptive `12.5 FPS` / pause-on-hide timers and `8s` deduplicated snapshots; lower multi-step Ollama latency from persistent `httpx.AsyncClient` connection pooling; smoother long-response streaming from `32 ms` debounced `ChatBubble` rendering.

## 5. Remaining Host-Only Checks
1. Run `.venv/bin/python scripts/verify_creed.py` on your Mac to execute the guarded `PySide6` offscreen GUI test and verify live Ollama socket detection.
2. Complete `docs/v1_5/V1_5_HOST_ACCEPTANCE_REPORT.md` with live `ollama serve` inference and `python runcreed.py` Cocoa desktop inspection.
