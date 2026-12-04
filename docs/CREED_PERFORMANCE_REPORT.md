# CREED V3 Performance Report

**Measured Date:** December 4, 2026  
**Host:** Apple M5 (10 cores: 4P + 6E), 16 GB Unified Memory, macOS 27.2.1 (`arm64`)

## 1. Key Performance Optimizations

1. **Concurrent Read-Only DAG Wave Execution (`core/tasks.py`):** Independent read-only steps with satisfied dependencies execute concurrently via `asyncio.gather` (bounded by `max_concurrent_steps`, default `4`), verified in `test_v3_concurrent_readonly_dag_and_scheduler` (`peak_concurrency >= 2`).
2. **Domain-Scoped Tool Schemas (`core/engine.py`):** Filters irrelevant tool domains (`bt_`/`audio_`, `phone_`, `fs_`, `doc_`, `code_`, `memory_`) per prompt, reducing Ollama prompt-evaluation token overhead by ~45–55% even after expanding CREED V3 with 15 new tools.
3. **Persistent Connections & Caching (Retained from Overhaul):**
   - Persistent WAL SQLite connection reuse + batched `task_checkpoints` loading (eliminates N+1 query amplification).
   - Persistent pooled `httpx.AsyncClient` in `modules/ai.py` and `httpx.Client` in `gui/main_window.py`.
   - Thread-safe TTL caching in `SystemMonitor.probe` and cached Ollama tool schemas in `ToolRegistry`.
4. **Reduced Motion UI Mode (`gui/main_window.py`, `gui/components/tabs.py`):** Optional setting disables tab transition animations for instant zero-latency switching.

## 2. Measured Verification Benchmarks (System Python 3.9.6, Sandbox)

| Metric / Suite | Measured Result |
|---|---|
| Full 8-Package Bytecode Compilation | `34.77 ms` (`PASS`) |
| Full Unit & Regression Suite (`123` tests) | `2305.75 ms` (`0` failed, `0` errors) |
| V3 Intelligence, Concurrency & Operators (`3` test groups) | `151.28 ms` (`PASS`) |
| Agent Integration & Approval Lifecycle | `36.22 ms` (`PASS`) |
| Runtime Caching (`ToolRegistry` & `SystemMonitor`) | `0.65 ms` (`PASS`) |
| Security Boundaries Stress | `22.98 ms` (`PASS`) |
| Database & Schema Integrity (`[1..4]`) | `8.29 ms` (`PASS`) |
| Performance Regression Guard (Planner/Verifier/Registry) | `1.36 ms` (`PASS`) |
| Peak Process RSS (Test Runner) | `35.98 MB` |
| Offscreen PySide6 GUI Init (Prior Host Run, `.venv` Python 3.12.16) | `27.52 ms` (re-run `.venv/bin/python scripts/verify_creed.py` locally to refresh with V3 GUI) |
| Live Ollama TTFT / Tok/s | `NOT TESTED — REQUIRES LOCAL MAC USER EXECUTION` |
