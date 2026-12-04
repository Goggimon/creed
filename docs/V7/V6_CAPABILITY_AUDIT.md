# CREED V6 — Complete Capability & Understandability Audit

**Date:** December 4, 2026  
**Audited Baseline:** CREED V6 (`/Users/kartiknarain/Documents/Apps/creed`, 142/142 passing automated tests in `.venv` Python 3.12.16)  
**Target User:** Student on macOS Apple Silicon (MacBook Air M5, 16 GB unified memory, 512 GB storage)

---

## 1. Honest Capability Inventory (Code-Traced, Not Aspirational)

### 1.1 Fully Implemented & Operational
- **Core Agent Runtime (`core/engine.py`, `core/tasks.py`, `core/planner.py`, `core/verifier.py`, `core/policy.py`):** Bounded DAG execution (max 12 steps), concurrent read-only steps, hash-bound approval gates (`AuthorizationPolicy`), post-action verification, and crash recovery.
- **Privacy-First Local / Cloud Routing (`intelligence/model_router.py`, `modules/ai.py`, `modules/cloud_disable.py`):** 6-path routing (`FAST`, `STANDARD`, `DEEP`, `RESEARCH`, `EXECUTION`, `RECOVERY`), `local_on_private` privacy guard, 1-turn cloud consent toggle, and pre-stream local fallback.
- **SQLite Persistence & Atomic Backup (`infrastructure/sqlite_memory.py`, `infrastructure/sqlite_tasks.py`, `infrastructure/v4_store.py`, `core/backup_manager.py`):** Dual WAL SQLite stores (`creed.db` schema v1–v4, `data/creed_v4.db` schema v1–v2), `PRAGMA integrity_check`, dry-run restore preview, and confirmation-gated restore with `pre_restore_*` snapshots.
- **File, Document, Coding & System Operators (`modules/file_intelligence.py`, `modules/document_intelligence.py`, `modules/coding_operator.py`, `modules/mac_control.py`, `modules/desktop_intelligence.py`):** Authorized path sandboxing (`~/Documents`, `~/Downloads`), PDF/text reading, Markdown/CSV table extraction, document diffing, AST symbol inspection, read-only git status, app launch, URL opening, and live CPU/RAM/disk/process metrics.
- **Memory V3, Projects V2, Research Sessions & Claims (`core/memory_v2.py`, `core/projects.py`, `modules/web_research.py`):** Deduplicated categorized memory with consolidation and entity links, project analysis (files/languages/deps/git HEAD), SSRF-guarded public HTML fetching, and claim/contradiction tracking.
- **Workflows V2 & Unified Work (`core/workflows_v2.py`, `core/work_manager.py`):** 10 executable workflow templates with `{{var}}` interpolation and versioning, plus unified task tracking, dev sessions, and daily briefing generation.
- **V6 Multi-Agent Coordinator, Event Store & Reference Plugin (`core/agents_v6.py`, `core/events_v6.py`, `core/plugins.py`, `plugins/hello_inspector/`):** 5 role-scoped agents with prefix allowlists, persistent correlated event log, and trusted plugin activation.

### 1.2 Implemented But Requiring Manual Configuration
- **Ollama Local Models (`modules/ai.py`):** Requires Ollama running on `127.0.0.1:11434` and weights pulled locally (`qwen2.5:3b`, `qwen2.5:7b`, `qwen3:8b`).
- **Groq Cloud Escalation (`modules/cloud_disable.py`):** Requires `GROQ_API_KEY` in `.env` and `CREED_ALLOW_CLOUD_ESCALATION=true`.
- **Voice Pipeline (`core/voice/stt.py`, `core/voice/wake.py`, `modules/tts.py`):** Requires macOS Microphone permission; optional Porcupine wake-word requires `PORCUPINE_ACCESS_KEY`; Piper TTS requires local binary + model path.
- **Android ADB (`modules/phone_adb.py`):** Requires `adb` installed and `CREED_PHONE_ADB_TARGET` configured.
- **Bluetooth (`modules/bt_audio.py`):** Requires macOS Bluetooth access and paired devices.

### 1.3 Partially Implemented
- **Web Research (`modules/web_research.py`):** Works cleanly for static public HTML pages with SSRF protection, but cannot render JavaScript-heavy SPAs or perform interactive browser navigation.
- **GUI Integration of V5/V6 Subsystems (`gui/main_window.py`):** V5/V6 added rich backend APIs (Unified Search, Daily Briefing, Reasoning Profiles, Backup Verify/Restore, Agent Coordinator, App Profiles, Memory V3 Consolidation), yet the GUI remained frozen on V4's 12-tab dock and exposed almost none of those V5/V6 workflows cleanly.
- **Native macOS Integration (`gui/app.py`, `gui/main_window.py`):** Frameless Qt window works and launches, but lacks a native macOS menu bar (`QMenuBar`), native permission readiness checker/explainer, and macOS Keychain secret storage.

### 1.4 UI-Only or Confusingly Overlapping Functionality
- **Duplicate Workflow Interfaces:** `03 TASKS` contains an embedded legacy `Workflows` sub-tab (`/api/workflows`), while `09 WORKFLOWS` (`WorkflowStudioTab`) is a separate V2 workflow builder (`/api/workflows/v2`) requiring raw JSON variables (`{"directory": "~/Documents"}`) and raw tool names (`fs_batch_organize_preview`). A normal student cannot tell the difference between them.
- **Workspace Selector Dropdown in Title Bar:** `MainWindow.workspace_selector` (`General`, `Research`, `Coding`, `Documents`, `Projects`) only updates a text ticker (`WORKSPACE: RESEARCH // READY`) and does not visibly adapt the screen or filter content.

### 1.5 Broken or Unreliable Functionality
- **Settings Error Feedback (Fixed in Pre-V7 Patch):** `MainWindow._on_api_error` previously collapsed `save_settings` and `backup_now` into `"Action failed:"` instead of specific `"Save failed:"` / `"Backup failed:"` messages (fixed and verified).
- **No Student-Specific Study Flow in Active UI:** `modules/jee_tutor.py` and `gui/components/jee_tab.py` exist in the repo as dormant V1 artifacts, completely disconnected from `MainWindow` and `core/router.py`.

### 1.6 Missing Functionality (V7 Priorities)
- **Student-First Study Assistant & Study Planner:** No dedicated workflow to import chapter PDFs, extract formulas/definitions, build grounded revision sheets (distinguishing document facts vs general knowledge), explain mistakes in attempted solutions, or build deadline-aware revision plans.
- **Apple Silicon MLX-LM Local Inference & Real Benchmarking:** Only Ollama is supported for local inference; no MLX-LM adapter, 16 GB unified memory guard, or reproducible TTFT/TPS/memory benchmark harness.
- **macOS Keychain & Native Permission Diagnostics:** Secrets live only in plaintext `.env`; no native macOS permission status checker or point-of-need explainer.
- **Safe Email / Calendar Local Drafts & Apple Mail/Calendar Integration:** No read-only calendar/deadline inspection or approval-gated email/event draft preparation.

### 1.7 Redundant Functionality
- **12 Navigation Tabs in Bottom Dock:** `00 HUB`, `01 CHAT`, `02 MEMORY`, `03 TASKS`, `04 MACHINE`, `05 TOOLS`, `06 MODELS`, `07 CONFIG`, `08 PROJECTS`, `09 WORKFLOWS`, `10 RESEARCH`, `11 MONITOR` scatter everyday tasks across 12 developer-labeled tabs.
- **Legacy vs V2 Workflows:** Two separate workflow stores (`creed.db` vs `creed_v4.db`) and two separate UIs.
- **Dual System Health Views:** `04 MACHINE` (`SystemsTab`) and `11 MONITOR` (`ActivityMonitorTab`) both display system status/metrics.
- **Dormant Unused Tabs:** `gui/components/jee_tab.py` and `gui/components/vspotify_tab.py` are unreferenced in `MainWindow`.

### 1.8 Architectural Limitations
- **Developer-Centric Information Architecture:** Users must understand internal labels (`UVICORN`, `DAG`, `SYS-08`, `fs_classify_files`, `Workflow Studio V2`) just to navigate.
- **Single-Threaded UI Polling:** `MainWindow` polls `/api/snapshot` every 8 seconds and rebuilds entire tab widget lists on refresh.

---

## 2. Complete Understandability Audit (All 12 Existing Navigation Items)

| # | Current Tab | What It Actually Does | What Happens When Clicked | Underlying Capability | Everyday Student Use | Useful? | Confusing Terms | V7 Recommendation |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 0 | `00 HUB` | Animated dot-sphere + 5 floating anchor links + single-line command bar | Switches to hub; clicking an anchor jumps to a tab; typing sends a chat message | `RadialHubWidget`, `InputBar`, WebSocket `/ws` | Starting point to talk to CREED or check status | Yes, if enriched with active tasks, briefing & quick actions | `SYS // 01`, `DORMANT // READY` | **REDESIGN -> `HOME`** |
| 1 | `01 CHAT` | Chat stream + left telemetry/routing rail + provider/model/consent selectors | Sends prompt over WebSocket; streams tokens; displays inline approval banner | `CreedEngine.process_text`, `ModelRouter`, `ChatView` | Primary daily Q&A, study help, coding, commands | Essential | `ROUTING STATE`, `TIER`, `CONSENT (1-TURN)` | **REDESIGN -> `CHAT`** (add file attachment, cleaner context drawer) |
| 2 | `02 MEMORY` | Lists saved memory notes + conversation session list | Adds/deletes notes; opens/creates/deletes chat sessions | `MemoryModule`, `MemoryV2Manager`, `/api/memory/*`, `/api/conversations/*` | Remembering study preferences & resuming past chats | Useful, but split awkwardly from Chat & Settings | `Knowledge Engine`, `Memory Graph` | **MERGE** (Sessions -> `CHAT` sidebar; Memory management -> `SETTINGS` -> Memory) |
| 3 | `03 TASKS` | Shows background DAG tasks, approval queue, AND legacy Workflows | Refreshes `/api/tasks` & `/api/approvals`; pause/resume/cancel/approve; runs legacy workflows | `TaskOrchestrator`, `AuthorizationPolicy`, legacy workflows | Approving sensitive actions & watching multi-step tasks | Approvals & tasks are essential; duplicate workflows are confusing | `DAG`, `Step Timeline`, duplicate `Workflows` | **MERGE** (Active tasks & approvals -> `HOME` & `AUTOMATIONS`) |
| 4 | `04 MACHINE` | Shows macOS/service status, latency metrics, router summary | Fetches `/api/snapshot` | `SystemMonitor`, `LatencyTracker` | Checking if Ollama/backend are healthy | Diagnostic only — not a primary daily destination | `MACHINE`, `p95`, `UVICORN` | **MERGE -> `SETTINGS` (Diagnostics)** |
| 5 | `05 TOOLS` | Lists all registered tool schemas and recent tool call history | Read-only display from `/api/snapshot` | `ToolRegistry` | Rarely needed by a student; useful for troubleshooting | Developer-oriented | `Tool Registry`, raw tool names | **MERGE -> `SETTINGS` (Diagnostics / Capabilities)** |
| 6 | `06 MODELS` | Lists Ollama models; lets user select, pull, or delete weights | Calls `/api/models/select`, `/pull`, `/delete` | Ollama HTTP API, `ModelRegistryV2` | Picking fast vs deep local model | Useful occasionally | `Local Weights`, raw tags | **MERGE -> `SETTINGS` (Models & Inference)** |
| 7 | `07 CONFIG` | Edits `.env` settings, autonomy mode, voice, backups | Saves to `.env` via `/api/settings`; triggers `/api/backup` | `CreedConfig`, `BackupManager` | Changing preferences, permissions, backups | Essential | `CONFIG`, `Autonomy Mode`, `.env` | **REDESIGN -> `SETTINGS`** |
| 8 | `08 PROJECTS` | Create/switch/delete projects with optional root path | Calls `/api/projects/*` | `ProjectManager` | Organizing coursework or coding repos | Very useful when combined with files & study tools | `SYS-08`, `Root path` | **MERGE -> `WORKSPACE`** |
| 9 | `09 WORKFLOWS` | JSON-based DAG builder (`fs_classify_files`, `{{directory}}`) + 10 templates | Calls `/api/workflows/v2/*` | `WorkflowEngineV2` | Running repeatable routines (daily briefing, study setup) | Useful concept, terrible developer-heavy UX | `DAG`, `Variables JSON`, `fs_batch_organize_preview` | **REDESIGN -> `AUTOMATIONS`** (plain-English cards, one-click run, clear descriptions) |
| 10 | `10 RESEARCH` | Create/list research sessions | Calls `/api/research/sessions` | `ResearchManager` | Researching essays, college options, technical topics | Very useful when integrated with files & study notes | `SSRF-guarded`, `SYS-10` | **MERGE -> `WORKSPACE`** |
| 11 | `11 MONITOR` | Live CPU/RAM/disk metrics, notifications, local plugins list | Calls `/api/system/metrics`, `/api/notifications/read-all` | `desktop_intelligence`, `NotificationCenter`, `PluginManager` | Checking notifications or troubleshooting slow Mac | Diagnostic only | `Extensions`, `Health`, `SYS-11` | **MERGE -> `SETTINGS` (Diagnostics) + Notification bell in header** |

---

## 3. Summary of Navigation Consolidation (12 Tabs -> 5 Clear Destinations)

1. **`HOME`** — Central Intelligence Hub (7-state reactive Core, natural-language command bar, Daily Study Briefing, active tasks/approvals, recent conversations, one-click student shortcuts, model/inference status).
2. **`CHAT`** — Unified Conversational Workspace (collapsible session history, streaming chat, file attachment picker for PDFs/docs/code, inline approval cards, subtle tool execution pills, clean model selector).
3. **`WORKSPACE`** — Student & Project Hub (Study Assistant for PDFs/formulas/revision sheets/practice Qs, Study Planner, Documents & Folder Explorer, Projects & Code Inspector, Research Sessions).
4. **`AUTOMATIONS`** — Plain-English Repeatable Routines & Task Runs (Daily Study Briefing, Organize Upcoming Tasks, Summarize Selected Documents, Weekly Progress Report, Deadline Check, plus active background tasks & approval history — retiring the confusing dual-workflow split).
5. **`SETTINGS`** — Clean Categorized Preferences (Models & Apple Silicon Inference, Providers & Privacy, Permissions & macOS Integration, Memory & Knowledge, Voice, Appearance & Startup, Backups & Diagnostics).
