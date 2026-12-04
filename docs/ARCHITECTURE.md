# CREED Architecture Specification & Conformance Rules

This document defines the canonical module boundaries for **CREED** (Modular Monolith).
Following [Qt Architecture Conformance Checking](https://www.qt.io/quality-assurance/software-architecture) principles, any dependency rule not checked automatically will drift—therefore these boundaries are enforced in CI via `TestArchitectureBoundaryConformance`.

## 1. Domain Boundaries

| Domain | Current Paths | Responsibility |
|---|---|---|
| **Core** | `core/` (`engine.py`, `event_bus.py`, `tools.py`, `router.py`) | Application lifecycle, turn orchestration, composition root (`build_creed_engine`), event dispatch, tool registry |
| **Intelligence** | `intelligence/` (`complexity_classifier.py`, `model_router.py`), `modules/ai.py`, `modules/base_ai.py` | LLM provider interfaces (`BaseAIProvider`, `ProviderRegistry`, `MockLLMProvider`), complexity classification, model routing |
| **Voice** | `core/voice/` (`stt.py`, `wake.py`), `modules/tts.py` | Audio capture, VAD, STT, TTS, barge-in echo mitigation |
| **Memory** | `modules/memory.py` | Persistent conversation history, notes, reminders, workflows, knowledge storage |
| **Tools / System Adapters** | `modules/system.py` (`SystemMonitor`, `BluetoothAdapter`, `ADBAdapter`, `ModelRuntimeMonitor`), `modules/mac_control.py`, `modules/bt_audio.py`, `modules/phone_adb.py`, `modules/vspotify.py`, `modules/jee_tutor.py` | External hardware/system adapters and tool integrations |
| **Interface** | `gui/`, `api/` | PySide6 desktop UI and FastAPI HTTP/WebSocket transport |
| **Infrastructure** | `config/`, `utils/` | Configuration, structured/redacted logging with correlation context, environment loading |
| **Developer** | `monitoring/`, `tests/`, `docs/` | Latency observability, regression tests, benchmarks, architecture docs |

## 2. Allowed & Forbidden Dependencies (Enforced in CI)

1. **`intelligence/`** MUST NOT import `gui`, `api`, `modules.tts`, `modules.memory`, or `core.engine`.
2. **`monitoring/`** MUST NOT import `gui`, `api`, `core.engine`, or `modules`.
3. **`gui/`** MUST NOT import `intelligence`, `modules`, or `core.engine` directly (UI communicates with the backend exclusively via HTTP/WebSocket contracts).
4. **`config/`** and **`utils/`** MUST NOT import `core`, `intelligence`, `modules`, `api`, or `gui`.
5. **`core/engine.py`** MUST NOT import concrete LLM providers (`modules.ai`, `modules.cloud_disable`) OR concrete subsystem implementations (`modules.tts`, `modules.memory`, `modules.system`, `modules.mac_control`, `modules.bt_audio`, `modules.phone_adb`, `modules.vspotify`, `core.voice.stt`, `core.voice.wake`) or `sqlite3`. All subsystems are injected via `core.router.build_creed_engine` (Composition Root).
6. **`modules/memory.py`** MUST NOT import `sqlite3`. Memory logic operates exclusively against the `MemoryRepository` protocol (`InMemoryMemoryRepository` for tests/DB-free runs, `SQLiteMemoryRepository` wired in `core/router.py` for production).

## 3. Provider Contracts, Diagnostics & Observability

- **Provider Contract (`modules/base_ai.py`)**: All LLM providers (`Module`/Ollama, `CloudModule`/Groq, `MockLLMProvider`) implement `BaseAIProvider.stream_turn(history, tools, model_override, cancel_event, timeout_s)`, yielding standardized `ProviderEvent` dicts (`token`, `tool_calls`) and raising `ProviderError` / `ProviderUnavailableError` / `ProviderTimeoutError`.
- **Memory Repository & Migrations (`modules/memory.py`, `core/router.py`, `docs/MEMORY_MIGRATIONS.md`)**: `MemoryModule` depends on `MemoryRepository` (`Protocol`) returning domain dicts and raising domain `MemoryError` (never `sqlite3.Row` or `sqlite3.Error`). `SQLiteMigrator` manages versioned transactional migrations via `schema_version`, creating verified `sqlite3.Connection.backup()` snapshots before migrating existing databases and rejecting unsupported future schema versions.
- **Structured & Redacted Logging (`utils/logger.py`)**: JSON-formatted events carrying `timestamp`, `level`, `module`, `event`, `conversation_id`, `turn_id`, `task_id`, and structured `exception` tracebacks, with automatic redaction of prompt text and secrets, and `spawn_correlated_thread()` for thread-boundary propagation.
- **Separated Metrics & Diagnostics API (`api/server.py`)**:
  - `GET /api/metrics`: Pure pipeline latency and throughput percentiles (`p50`/`p95`/`p99`) grouped by TTS backend and metric type.
  - `GET /api/diagnostics/logs`: Bounded, redacted diagnostic event stream filterable by `turn_id`.
- **Overlapping Interval Timelines (`monitoring/latency_tracker.py`, `gui/components/tabs.py`)**: Per-turn timelines record `start_ms..end_ms` intervals for `STT`, `CLASSIFIER`, `MEMORY RETRIEVAL`, `LLM TTFT`, `LLM GENERATION`, `TTS DISPATCH`/`TTS OUTPUT SUBMIT`, and wall-clock `TOTAL` (never summing overlapping intervals).

## 4. Architectural Success Criteria

CREED's architecture is evaluated against six concrete capabilities:
- Add a new LLM provider without modifying `core/engine.py`.
- Add a new plugin/capability without modifying `gui/`.
- Replace SQLite storage without rewriting memory retrieval logic (completed in Tranche 4 via `MemoryRepository` + `InMemoryMemoryRepository` + `SQLiteMemoryRepository`).
- Instantiate and test `CreedEngine` deterministically with mock providers, mock voice systems, and an in-memory repository without touching real hardware.
- Diagnose turn failures from structured logs (`/api/diagnostics/logs`) and `/api/metrics` without tracing 20 files.
- Survive application restarts without losing ongoing task state (completed in Tranche 5 via `core/ports/tasks.py`, `core/tasks.py`, and `infrastructure/sqlite_tasks.py`).

## 5. Phase 3 — Plugin Trust Boundary, Authorization & Closure (CLOSED)

- **Status:** **CLOSED** (verified against 52 unit tests; 50 executed & passed under system `python3`, 2 `.venv`-only FastAPI/PySide6 tests pending local `.venv/bin/python` run outside this sandbox).
- **In-Process Plugin Trust Boundary (Accepted Limitation):** Plugin discovery (`PluginManager.discover()`) inspects `plugin.json` manifests without executing code and blocks path-traversal / symlink escapes. However, **trusted and enabled plugins execute Python in CREED's own process and are NOT sandboxed**. Only enable plugins whose code you trust; a malicious trusted plugin can bypass `ToolRegistry` by importing Python modules directly.
- **Centralized Authorization & Preserved Decisions:**
  - Unclassified tools default to `side_effect="unknown"` in `ToolRegistry.register()` and require approval via `AuthorizationPolicy`.
  - All 30 built-in tools across `modules/` and `core/router.py` are explicitly classified (`read_only`, `local_write`, `system_control`, `external`).
  - Foreground `_run_tool_turn_loop()`, background `run_background_agent_turn()`, `CreedEngine.run_workflow()`, and `TaskRunner.run()` all enforce `tools.authorize(...)` immediately before execution.
  - Approvals are single-use, expire when `expires_at` passes, and are SHA-256 bound to action name, arguments, `task_id`, and `plugin_name` via `ApprovalManager`.
  - `TaskStatus.UNCERTAIN` (`"uncertain"`) distinguishes post-crash / unconfirmed synchronous-tool-cancellation states from initial approval gates (`waiting_for_approval`) and is never auto-retried on `recover_on_startup()`.
- **Synchronous Tool Cancellation Limitation:** Python cannot forcibly terminate an already-running synchronous OS thread mid-call; `ToolRegistry.execute()` detects unconfirmed thread termination on `asyncio.CancelledError` and transitions the task to `TaskStatus.UNCERTAIN` instead of falsely reporting `CANCELLED`.

## 6. Tranche 4.3 — Local / Cloud Model Routing (COMPLETE)

- **Status:** **COMPLETE** (19/19 focused Tranche 4.3 routing tests passed; full available regression suite under system Python 3.9.6: 74 passed, 0 failed, 2 environment-dependent `.venv` skips; Python 3.12 local verification via `.venv/bin/python -m unittest discover -s tests -v` remains outstanding).

- **Privacy-First Defaults (`config/settings.py`, `intelligence/model_router.py`):** `allow_cloud_escalation=False` and `cloud_privacy_mode="local_on_private"` by default. `ModelRouter` classifies turns using explicit `ContextPrivacyMetadata` from `MemoryModule` (`retrieve_relevant`), `WorkContextBuilder` (`build_with_metadata`), local-file/note flags, and prior conversation history, with keyword heuristics only as a secondary fallback. Private context never reaches cloud providers without explicit per-turn `allow_private_cloud=True`.
- **Manual Overrides & Tool Compatibility (`modules/base_ai.py`, `intelligence/model_router.py`):** `ProviderRegistry` tracks provider `tier` (`"local"` | `"cloud"`) and `supports_tools` capabilities without hardcoding Ollama as the only local backend. Manual provider/model selection respects `local_on_private`, keeps tool-dependent turns on compatible local providers when cloud tool support is unavailable, and reports any fallback or unavailable provider clearly rather than silently switching.
- **Pre-Stream Fallback vs. Mid-Stream Failure (`core/engine.py`):** Cloud `ProviderError` failures before the first streamed token (and before any tool execution) fall back once to a compatible local provider with `cloud_unavailable_fallback` logged. Failures after streaming begins never replay the request, preserve already-confirmed output, and leave `AuthorizationPolicy` invariant.
- **Routing Observability (`monitoring/latency_tracker.py`, `core/engine.py`, `utils/logger.py`):** `RouteDecision`, `CreedEngine._last_route` (`/api/snapshot`), `LatencyTracker` (`/api/metrics`), and structured logs record `provider`, `model`, `tier`, `routing_reason` (`local_default`, `privacy_restriction`, `cloud_complexity_escalation`, `manual_override`, `cloud_unavailable_fallback`), `privacy_classification`, and `fallback_occurred`.
- **Verified Routing Guarantees (Security Audit):**
  - *Privacy aggregation:* `ContextPrivacyMetadata` combines flags conservatively; `explicit_sensitivity="public"` never downgrades private context from retrieved memories, ongoing work, local files, personal notes, or prior conversation history.
  - *Manual override security:* `selected_provider`, `selected_model`, and `allow_cloud_escalation=True` cannot bypass `local_on_private` without explicit per-turn `allow_private_cloud=True`.
  - *Consent lifetime:* `allow_private_cloud=True` is scoped strictly to the authorized turn and never leaks into subsequent turns, other sessions, or promoted background tasks.
  - *Fallback integrity:* Pre-stream cloud fallback never replays after streaming begins or after tool execution, preventing duplicate tool calls or authorization bypasses.
  - *Background task consistency:* `run_background_agent_turn()` re-evaluates `ContextPrivacyMetadata` (including persisted `privacy_flags` and `privacy_classification` from SQLite task arguments) with `allow_private_cloud=False` and `allow_cloud_escalation=False`, strips cloud model identifiers on promotion, fails cleanly with `ProviderUnavailableError` if no local provider is available, and records its routing decision in `_last_route` and `background_turn_routed` logs.
- **Verification Results:**
  - `python3 -m compileall -q config core intelligence modules monitoring api tests`: passed (exit code `0`).
  - `python3 -m unittest tests.test_tranche_4_3_routing -v` (system Python `3.9.6`): **19/19 passed**.
  - `python3 -m unittest discover -s tests` (system Python `3.9.6`): **76 tests total** (57 Tranche 4.2 + 19 Tranche 4.3) — **74 passed**, **2 skipped** (`test_5_api_isolation_pagination_and_atomic_approvals`, `test_7_tasks_tab_ui_destinations_and_error_states`, which require `.venv` FastAPI/PySide6).
  - `test_phase2_conversation_concurrency_and_context_consistency` deadlock root-caused to `ConcurrentAI.stream_turn` matching `"in the background"` inside injected `WorkContextBuilder` text; fixed to inspect only `last_user.rsplit("User:", 1)[-1]` and now passes in `0.027s`.
- **Known Limitations & Environment Notes:**
  - `CloudModule` (`modules/cloud_disable.py`) currently sets `supports_tools=False`; tool-dependent turns remain on local providers unless a tool-capable cloud provider is registered.
  - Background tasks promoted to `TaskOrchestrator` (`run_background_agent_turn`) execute locally and do not escalate to cloud mid-task.
  - `.venv/bin/python` (Python 3.12) symlinks outside this sandbox's connected folders (`Operation not permitted`), and `pytest` (an optional `[project.optional-dependencies] dev` package) is not installed in `.venv`; local Python 3.12 verification via `.venv/bin/python -m unittest discover -s tests -v` remains outstanding for the 2 `.venv`-only FastAPI/PySide6 tests.

## 7. Tranche 4.4 — Cloud Tool Support & Routing UI (COMPLETE)

- **Status:** **COMPLETE** (verified in local Python `3.12.16` `.venv` with `82/82` tests passing, `ruff` clean, and `mypy` clean).
- **Roadmap Terminology:**
  - **Tranche:** Individual implementation milestone (e.g., Tranche 4.3, Tranche 4.4).
  - **CREED V1:** Established only after ALL planned V1 tranches are completed and accepted. Completing Tranche 4.4 does **not** establish CREED V1.
  - **V1 Benchmark:** Comprehensive cold-start evaluation performed after CREED V1 is fully established.
  - **ELARIS / CREED V2:** Next major development phase and product evolution; begins only after CREED V1 and the V1 Benchmark are complete.
- **Model-Specific Cloud Tool Calling (`modules/cloud_disable.py`, `modules/base_ai.py`, `intelligence/model_router.py`):**
  - `CloudModule` maintains an explicit, easily updatable `GROQ_TOOL_CAPABLE_MODELS` allowlist and exposes `is_tool_calling_supported(model)` / `supports_tools_for_model(model)`.
  - `ProviderRegistry.resolve_provider(..., require_tools=True, model=...)` and `ModelRouter` check model-level tool compatibility before selecting a cloud model; incompatible cloud models are rejected or routed to a compatible local provider.
  - `CloudModule.stream_turn()` passes OpenAI-format `tools` (`tool_choice="auto"`), normalizes internal tool-turn history (`_format_messages_for_openai`), assembles fragmented `delta.tool_calls` chunks across multiple parallel tool calls, validates JSON arguments (raising `ProviderError` on malformed/non-object JSON), and preserves `ToolRegistry`, `AuthorizationPolicy`, and `ApprovalManager` unchanged.
- **Per-Turn Cloud Consent & Confirmed Routing UI (`gui/components/input_bar.py`, `gui/main_window.py`, `gui/worker.py`, `api/server.py`, `core/engine.py`):**
  - `01 INTELLIGENCE` `InputBar` provides a default-OFF `☁ CONSENT: OFF` toggle (`allow_private_cloud`) scoped strictly to a single submitted turn and reset in a `finally:` block even if submission fails. Consent never persists across turns, sessions, or background tasks.
  - `CreedEngine` publishes `route_update` on `event_bus` only after confirmed provider resolution, pre-stream fallback, or routing/provider failure—never emitting intended routing as confirmed execution.
  - `01 INTELLIGENCE` displays Active Provider, Active Model, Tier, Routing Reason, Privacy Classification, Cloud Consent Status, and Fallback/Failure status, synchronized via both live `route_update` WebSocket events and `/api/snapshot`.
- **Verification Results:**
  - `python3 -m compileall -q core intelligence modules monitoring api config utils gui tests`: passed (exit code `0`).
  - `.venv/bin/python -m unittest discover -s tests -v` (Python `3.12.16` local environment): **82/82 passed** (including all 6 Tranche 4.4 tests and all FastAPI/PySide6 tests, `0` skipped, `0` failed).
  - `.venv/bin/ruff check intelligence monitoring config utils tests`: **All checks passed** (`0` errors).
  - `.venv/bin/mypy intelligence monitoring config`: **No issues** (`0` errors).

## 8. Tranche 4.5 — Routing Controls, Settings Persistence, Lifecycle & Dormant Isolation (COMPLETE)

- **Status:** **COMPLETE** (accepted & frozen; verified `87/87` passing in local Python `3.12.16` `.venv` with `0` failures and `0` skips, macOS `runcreed.py` lifecycle verified).
- **GUI Routing Controls (`gui/components/input_bar.py`, `gui/main_window.py`, `core/engine.py`):**
  - `01 INTELLIGENCE` `InputBar` exposes independent per-turn `provider` and `model` selectors populated from `get_system_snapshot()["provider_catalog"]` and `ollama_models`, passing `provider` and `model` in `/ws` `"chat"` payloads while keeping provider selection, model selection, cloud escalation, and single-turn private-cloud consent strictly separate.
  - Manual local selection never escalates to cloud; mid-conversation cloud switches continue to treat prior `history` as private under `local_on_private`.
- **Canonical Settings & Atomic `.env` Persistence (`api/server.py`, `gui/components/tabs.py`):**
  - `POST /api/settings` validates `allow_cloud_escalation`, `cloud_privacy_mode`, `local_provider`, `cloud_provider`, `cloud_model`, `ollama_model`, `ollama_endpoint`, `macos_tts_voice`, `macos_tts_rate`, and `phone_adb_target`, performs atomic temp-file + `os.replace()` updates preserving unrelated `.env` keys and comments, and applies live `config` updates only after disk persistence succeeds (returning `HTTP 422`/`500` without mutating live `config` on failure).
  - `SettingsTab` exposes canonical routing/privacy fields and displays explicit save success or failure status.
- **Deterministic Shutdown & Repository Closure (`gui/main_window.py`, `core/engine.py`, `infrastructure/sqlite_memory.py`, `infrastructure/sqlite_tasks.py`):**
  - `MainWindow.closeEvent()` removes `os._exit(0)` and executes a bounded shutdown sequence: disable input (`_shutting_down`), stop timers, signal `MacGlobalHotkey` and `WebSocketWorker` to stop, wait with bounded timeouts (`500 ms` / `800 ms` / `500 ms` per active `ApiWorker`), and call `QApplication.quit()`.
  - `SQLiteMemoryRepository.close()` and `SQLiteTaskRepository.close()` perform passive WAL checkpoints and close connections cleanly during `CreedEngine.shutdown()`.
- **Dormant-Mode Runtime Isolation (`core/engine.py`, `core/router.py`, `api/server.py`, `tests/test_creed_v2_architecture.py`):**
  - Removed active `modules.jee_tutor` imports, `vspotify` queue/tool/snapshot hooks, and `/api/jee/*` + `/api/vspotify/*` routes while keeping dormant source files untouched on disk and preserving `MemoryRepository` legacy DB migration compatibility.
- **Known Limitations:**
  - Live voice STT operation remains unverified in automated tests because `STTEngine` logs `[STT] Failed to load STT model: Server disconnected without sending a response.` when `mlx_whisper` is absent and `tiny.en` is not cached locally; requires separate verification with a locally cached model or `mlx_whisper`.
- **Verification Results:**
  - `.venv/bin/python -m unittest discover -s tests -v` (Python `3.12.16` local environment): **87/87 passed** (`0` failed, `0` skipped).
  - All Tranche 4.5-introduced `ruff` and `mypy` issues resolved without `type: ignore`; pre-existing `core/`/`api/`/`modules/`/`gui/` findings deferred to Tranche 4.6.
  - `runcreed.py` verified locally on macOS (backend startup, UI connection, clean shutdown with zero orphaned `uvicorn` processes).

## 9. Tranche 4.6 — Final Engineering Hardening

- **FastAPI Application Lifecycle & Engine Ownership (`api/server.py`):**
  - `create_app(engine_factory=None) -> FastAPI` constructs an isolated FastAPI application without initializing `CreedEngine`, SQLite connections, STT/wake threads, plugins, or background `asyncio.Task` objects at import time. Module-level `app = create_app()` is exported for ASGI servers (`uvicorn`).
  - `app.state.engine` is the sole canonical runtime engine owner. During FastAPI `lifespan` startup, `engine_factory()` (or `build_creed_engine(event_bus=app_bus)`) is called once, `eng.initialize(loop)` runs, and `app.state.engine` is populated.
  - Requests arriving outside an active lifespan (when `app.state.engine is None`) receive `HTTP 503` (`"CREED engine unavailable."`) from `_get_engine()`; `/ws` closes with WebSocket code `1013`.
- **Per-App `EventBus` Isolation (`api/server.py`, `core/engine.py`, `core/router.py`, `core/tasks.py`, `modules/tts.py`):**
  - Each `create_app()` instance owns its own `EventBus`, `ConnectionManager`, and `active_ws_tasks` set, subscribing 11 WebSocket broadcast forwarders (`status_change`, `llm_token`, `llm_done`, `speech_transcribed`, `error`, `activity`, `tool_event`, `node_pulse`, `voice_level`, `task_update`, `route_update`) strictly for that app's lifespan.
  - `build_creed_engine(event_bus=app_bus)` wires the scoped `EventBus` into `CreedEngine`, `TTSModule`, `STTEngine`, `WakeWordDetector`, `TaskOrchestrator`, `TaskRunner`, and `ApprovalManager`. Multiple concurrent `create_app()` instances do not cross-forward events or share mutable runtime state. (Standalone non-API consumers still default to `core.event_bus.event_bus` when no instance is injected.)
- **Shutdown & Cleanup Behavior (`api/server.py`, `core/engine.py`):**
  - `_shutdown_app_state()` runs both on lifespan exit and on partial startup failure in `try...finally`, executing independent fault-isolated cleanup steps: cancels and awaits `active_ws_tasks` (1.0s timeout), unsubscribes all 11 event forwarders, closes active WebSocket connections (`ws_manager.close_all()`), calls `eng.shutdown()`, and unconditionally resets `app.state.engine = None` and `app.state.event_bus = None`.
  - `CreedEngine.shutdown()` is idempotent and wraps `_reminder_task.cancel()`, 5 `event_bus.unsubscribe()` calls, `tts.stop()`, `stt.stop_listening()`, `wake.close()`, and SQLite repository `.close()` calls in independent `try...except` blocks so partial failures do not block remaining cleanup.
- **WebSocket Task Lifecycle & Cancellation (`api/server.py`):**
  - `/ws` tracks per-connection `"chat"` `asyncio.Task` objects in both `conn_tasks` and `app.state.active_ws_tasks` with a done callback that discards completed/cancelled tasks.
  - `"stop"` invokes `eng.stop_all()` and publishes `status_change("Idle")` on the scoped bus.
  - On client disconnect or exception, `/ws` removes the socket from `ws_manager`, cancels every task in `conn_tasks`, and awaits `asyncio.gather(*conn_tasks, return_exceptions=True)` so no orphaned tasks or subscriptions remain.
- **Configuration Ownership & Loading (`config/settings.py`, `api/server.py`):**
  - `config/settings.py` calls `load_dotenv(BASE_DIR / ".env")` at import time and initializes the `CreedConfig` dataclass singleton (`config`).
  - `POST /api/settings` validates 10 mutable runtime fields, writes updates atomically via `_write_env_atomic()` (`tempfile.mkstemp` + `fsync` + `os.replace`) to `Path(BASE_DIR) / ".env"`, and updates live `config` (plus `eng.ai.model` / `eng.ai.endpoint`) only after disk persistence succeeds.
  - Dormant legacy fields `jee_tutor_model` (`JEE_TUTOR_MODEL`) and `vspotify_dir` (`VSPOTIFY_DIR`) remain preserved in `CreedConfig` and `.env.example`.
- **CI Quality Gates & Test Execution (`.github/workflows/ci.yml`, `pyproject.toml`):**
  - `.github/workflows/ci.yml` (`macos-latest`, Python 3.11) installs `-e ".[dev]"` and enforces hard quality gates:
    - `python3 -m compileall -q core api intelligence modules monitoring config utils gui tests`
    - `python3 -m ruff check core api intelligence monitoring config utils gui tests`
    - `python3 -m mypy core api intelligence monitoring config`
    - `python3 -m unittest discover -s tests -v`

