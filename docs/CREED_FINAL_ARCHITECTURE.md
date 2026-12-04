# CREED Final Architecture (V5 + V6)

## 1. Layer Responsibilities

- **Presentation (`gui/`):** 12-page PySide6 desktop OS (`00 HUB` through `11 MONITOR`), Graphite/Charcoal/Controlled Red design tokens, Workspace Switcher, `⌘K` Command Palette, reduced-motion accessibility, non-blocking `QThread` API workers, and inline approval banners.
- **API Control Plane (`api/server.py`):** Local FastAPI + WebSocket server exposing unified REST endpoints for chat, tasks, approvals, projects, workflows V2, automations, research, memory V2/V3, clipboard, notifications, system metrics, models V2, agents V6, events, app profiles, capabilities, backups/restore, and readiness diagnostics.
- **Intelligence & Orchestration (`intelligence/`, `core/`):**
  - `ComplexityClassifier` + `ModelRouter`: 6-path routing (`FAST`, `STANDARD`, `DEEP`, `RESEARCH`, `EXECUTION`, `RECOVERY`) with privacy-first local defaults.
  - `REASONING_PROFILES` + `ContextAssembler` (`core/intelligence_v5.py`): bounded context budgeting across active project, Memory V3, and open tasks.
  - `PlanningEngine` (`core/planner.py`) + `PlanRevisionService` (`core/agents_v6.py`): bounded 12-step DAG plans with parallel read-only waves and revision history.
  - `AgentCoordinator` (`core/agents_v6.py`): role-scoped multi-agent collaboration with independent `VerificationEngine` checks.
- **Execution & Safety (`core/tasks.py`, `core/policy.py`, `core/tools.py`, `core/workflows_v2.py`, `core/scheduler.py`):**
  - Concurrent read-only DAG wave execution (`asyncio.gather`) + strictly serialized mutating/approval-gated steps.
  - Centralized `AuthorizationPolicy` enforcing `ASSISTED`, `SUPERVISED`, and `RESTRICTED_AUTOMATION` modes (never bypassing destructive/shell/credential/external gates).
- **Persistence (`infrastructure/`):**
  - `creed.db` (WAL SQLite, `schema_version = [1, 2, 3, 4]`): conversations, legacy notes/reminders, persistent tasks, checkpoints, events, approvals.
  - `data/creed_v4.db` (WAL SQLite, `v4_schema_version = [1, 2]`): 19 relational tables for V4–V6 subsystems.
  - `BackupManager` (`core/backup_manager.py`): atomic SQLite + `.env` snapshots, `PRAGMA integrity_check`, dry-run preview, and pre-restore safety snapshot.
