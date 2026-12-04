# CREED — Complete Performance & Architecture Audit (December 2026)

**Repository:** `/Users/kartiknarain/Documents/Apps/creed`  
**Audit Date:** December 4, 2026  
**Codebase Size:** ~16,294 lines across `core/`, `api/`, `modules/`, `intelligence/`, `infrastructure/`, `gui/`

---

## 1. Current Architecture & Critical Execution Paths

### Primary Runtime Flow
```text
User Input (GUI / WebSocket / CLI)
  -> api/server.py (/ws or HTTP)
  -> core/engine.py:CreedEngine.process_text()
       1. core/router.py:IntentRouter.dispatch()        [instant shortcuts]
       2. modules/memory.py:retrieve_relevant()         [SQLite notes RAG]
       3. core/work_context.py:WorkContextBuilder       [recent tasks/notes]
       4. intelligence/model_router.py:ModelRouter      [local-first privacy route]
       5. core/tools.py:ToolRegistry.get_ollama_schemas [tool schema build]
       6. modules/ai.py:stream_turn()                   [Ollama HTTP streaming]
       7. core/tasks.py + core/planner.py               [DAG / inline approval]
       8. core/verifier.py:VerificationEngine           [post-action verification]
  -> EventBus -> WebSocket broadcast -> gui/worker.py -> gui/main_window.py
```

### Background Telemetry Path (Continuous)
```text
MainWindow._snapshot_timer (5s)
  -> ApiWorker (new QThread + new httpx.Client per call)
  -> GET /api/snapshot
  -> CreedEngine.get_system_snapshot()
       -> SystemMonitor.probe() [Bluetooth + subprocess('adb devices') + HTTP /api/tags]
       -> SQLite queries (notes, reminders, conversations, workflows, messages)
       -> ToolRegistry policy evaluation per tool
```

---

## 2. Identified Bottlenecks & Severity Matrix

| # | Component | Bottleneck | Severity | Proposed Fix | Expected Impact | Risk |
|---|---|---|---|---|---|---|
| **B1** | `infrastructure/sqlite_memory.py` & `infrastructure/sqlite_tasks.py` | Every DB method calls `sqlite3.connect()` inside `with self._connect() as conn:` (which commits but **never closes** the connection), causing per-query connection setup overhead and FD/object leaks. `list_tasks()` also runs an **N+1 query** on `task_checkpoints`. | **CRITICAL** | Reuse a persistent thread-safe `sqlite3.Connection` per repository under `self.lock` with WAL + `synchronous=NORMAL` + `temp_store=MEMORY` + `cache_size=-8000`; batch-load checkpoints in `list_tasks()` via `WHERE task_id IN (...)`; close cleanly in `close()`. | 3–10x lower SQLite read/write overhead; zero FD leaks; eliminates N+1 task listing queries. | Low (all access already serialized by `self.lock`; zero schema changes). |
| **B2** | `modules/ai.py` | `chat()` and `stream_turn()` instantiate a brand-new `httpx.AsyncClient` on every request and tool iteration, defeating TCP keep-alive and HTTP connection pooling. | **HIGH** | Maintain a lazily initialized, reusable `httpx.AsyncClient` with `httpx.Limits` and per-request timeouts; close cleanly on shutdown. | Eliminates per-turn connection pool setup and TCP handshake overhead across multi-step tool turns. | Low (gracefully recreates client if closed or loop changes). |
| **B3** | `gui/components/radial_hub.py` | `__init__()` synchronously pre-renders **72 frames × 1,610 dots** (115,920 ellipses) on the Qt main thread, repeats this synchronously on every new state transition, and runs a `QTimer` at **12 ms (~83 FPS)** continuously even when idle. | **CRITICAL (GUI)** | Replace sprite-sheet pre-rendering with a lightweight native `QPainter` architectural intelligence core (adaptive 12–30 FPS, paused on `hideEvent`, zero startup/transition stalls) supporting all 9 agent states (`Idle`, `Listening`, `Thinking`/`Processing`, `Planning`, `Executing`, `Awaiting Approval`, `Verifying`, `Completed`, `Error`). | Eliminates startup freeze, state-switch UI stutters, and idle CPU/VRAM waste. | Low (same `RadialHubWidget` signal/method interface preserved). |
| **B4** | `modules/system.py` (`SystemMonitor.probe`) | Every `/api/snapshot` poll synchronously runs `BluetoothAdapter`, `subprocess.run(["adb", "devices"])`, and `httpx.get("/api/tags")`, blocking the backend thread pool every 5 seconds. | **HIGH** | Add thread-safe TTL caching in `SystemMonitor.probe()` (10s hardware adapters, 5s Ollama tags) with explicit `invalidate_model_cache()` on model pull/select/delete. | Cuts `/api/snapshot` latency from hundreds of ms to <2 ms on cache hits; stops background subprocess storms. | Low (status remains fresh within 5–10s and updates immediately on model mutations). |
| **B5** | `gui/components/chat_view.py` | `ChatBubble.append_text()` re-runs full regex `_markdown_to_html()` on the entire message for every single streamed token (`O(N²)` during long responses). | **HIGH (GUI)** | Coalesce token updates with a `32 ms` `QTimer` (~30 Hz max re-render) and flush immediately on response completion; pre-compile Markdown/LaTeX regexes. | Smooth streaming at high token/sec with minimal main-thread CPU usage. | Low (100% lossless text accumulation). |
| **B6** | `gui/main_window.py` (`ApiWorker`) | Creates a new `httpx.Client` per API call, polls `/api/snapshot` every 5s without deduplicating in-flight snapshot workers, and updates all tabs on every snapshot even when not visible. | **MEDIUM-HIGH** | Share a thread-safe `httpx.Client` pool across `ApiWorker`, deduplicate in-flight `snapshot` requests, tune idle snapshot interval to 8s, and avoid redundant tab refreshes. | Lower thread/socket churn and smoother tab navigation. | Low. |
| **B7** | `core/tools.py` | `get_ollama_schemas()` rebuilds tool schema dicts on every turn; `CreedEngine.get_system_snapshot()` re-evaluates policy for every tool every poll. | **MEDIUM** | Cache compiled Ollama tool schemas in `ToolRegistry` and invalidate only on `register()`. | Zero repeated schema allocations per turn. | Very low. |
| **B8** | `tests/test_v1_5_agent_core.py` | `test_gui_tasks_tab_and_main_window_labels` fails with `ModuleNotFoundError: PySide6` when run under system Python outside `.venv`. | **MEDIUM** | Split GUI widget test under `@unittest.skipUnless(_HAS_PYSIDE6, ...)` while keeping the engine `"03 TASKS"` source assertion unguarded. | Clean system Python test execution without weakening `.venv` GUI coverage. | None. |
