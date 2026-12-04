# CREED V3 Architecture

## 1. System Overview

CREED V3 evolves CREED from a single-lane local assistant into a **multi-workspace, autonomy-governed personal AI operating environment** for macOS.

## 2. Core Subsystems

### 2.1 Six-Pathway Intelligence Router (`intelligence/`)
- `ComplexityClassifier` classifies every prompt into both:
  - `strategy`: `FAST` | `STANDARD` | `DEEP` | `RESEARCH` | `EXECUTION` | `RECOVERY`
  - `path`: `instant` | `intelligent` | `background` (preserved for backward compatibility)
- `ModelRouter` maps each strategy to the appropriate local/cloud tier while enforcing privacy defaults and explicit consent rules.

### 2.2 Autonomy-Governed Policy Engine (`core/policy.py`, `config/settings.py`)
- Three explicit autonomy modes:
  - `ASSISTED`: Prompts for approval on all mutating actions and external side effects.
  - `SUPERVISED` (default): Auto-allows safe read-only operations; requires approval for filesystem mutations, shell/test execution, and external actions.
  - `RESTRICTED_AUTOMATION`: Permits low-risk reversible workspace actions within authorized roots while **never** bypassing mandatory gates for destructive actions, path escapes, or unconsented cloud escalation.

### 2.3 Concurrent DAG Task Runner (`core/tasks.py`)
- Respects all `depends_on` edges, 12-step bounds, approval pause/resume, post-action verification, and `UNCERTAIN` crash recovery.
- When multiple ready steps in the same DAG wave are **read-only and non-approval-gated**, `TaskRunner` executes them concurrently (bounded by `max_concurrent_steps`, default `4`), reducing wall-clock latency for multi-source research, file inspection, and coding checks.
- Any mutating or approval-gated step is executed strictly sequentially so approvals, undo ledgers, and verification checkpoints remain deterministic.

### 2.4 Explicit Workflow Scheduler (`core/scheduler.py`)
- `AutomationScheduler` manages user-defined scheduled workflows persisted in `data/automations.json`.
- Supports listing, creation, enable/disable toggle, deletion, manual run-now execution, and bounded run history — with zero silent background mutations.

### 2.5 Capability Operators (`modules/`)
- **Filesystem Operator (`modules/file_intelligence.py`, `modules/mac_control.py`):** `fs_grep_content`, `fs_find_recent`, `fs_batch_organize_preview` (dry-run), `fs_batch_organize_apply` (approval-gated), and `fs_undo_last_batch` (transactional undo ledger).
- **Document Intelligence (`modules/document_intelligence.py`):** `doc_compare`, `doc_extract_tables`, `doc_write_report` (approval-gated).
- **Coding Operator (`modules/coding_operator.py`):** `code_project_summary`, `code_search`, `code_check_syntax`, `code_run_tests` (approval-gated).
- **Desktop Intelligence (`modules/desktop_intelligence.py`):** `mac_list_installed_apps`, `mac_desktop_context`, `mac_list_shortcuts` (with honest macOS permission reporting).

### 2.6 Local Control Plane & Backup (`api/server.py`)
- Exposes REST endpoints for chat, tasks, approvals, automations (`/api/automations`), settings (`/api/settings`), and non-overwriting timestamped backups (`POST /api/backup`, `GET /api/backups`).

### 2.7 Product Interface (`gui/`)
- **Workspace Switcher:** `General`, `Research`, `Coding`, `Documents`, `Projects` — adapts prompt context and quick-action focus without cluttering the window.
- **Categorized Searchable Settings Center (`07 CONFIG`):** Live search filter, Autonomy Mode selector, Reduced Motion toggle, Default Workspace selector, and one-click `Backup Now`.
- **Upgraded `⌘K` Command Palette:** Fast keyboard navigation across workspaces, tabs, backup creation, and operator shortcuts.
