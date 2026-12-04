# CREED V3 Runtime Migration & Evolution Plan

## 1. Migration Philosophy

CREED V3 follows an **incremental, zero-regression evolution strategy**:

- Preserve working V1.5 foundations (bounded 12-step DAG, approval pause/resume, post-action verifier, `UNCERTAIN` crash recovery, SQLite WAL schema v1–v4).
- Never break existing API contracts or test assertions (`schema_version == [1, 2, 3, 4]`, `RouteDecision.path in ("instant", "intelligent", "background")`).
- Store new operational state (scheduled automations, batch-organize undo ledger, timestamped backups) cleanly in structured JSON files under `data/` and `backups/` without destructive database migrations.

## 2. Phased Runtime Roadmap

### Phase A — Executed in V3 (Current Release)
1. **6-Pathway Intelligence Routing:** Add `strategy` (`FAST`, `STANDARD`, `DEEP`, `RESEARCH`, `EXECUTION`, `RECOVERY`) on top of backward-compatible `path`.
2. **Concurrent Read-Only DAG Execution:** Execute independent ready read-only steps concurrently via `asyncio.gather` (bounded by `max_concurrent_steps`), while strictly serializing mutating and approval-gated steps.
3. **Autonomy Modes:** Introduce `ASSISTED`, `SUPERVISED`, and `RESTRICTED_AUTOMATION` in `config/settings.py` and `core/policy.py`, never bypassing mandatory destructive/security/privacy gates.
4. **Explicit Scheduled Workflows:** Add `core/scheduler.py` (`AutomationScheduler`) with JSON persistence, enable/disable toggles, manual runs, and execution history.
5. **Expanded Real Operators:** Filesystem preview/apply/undo + grep/recent, Document Intelligence, Coding Operator, and macOS Desktop Intelligence.
6. **Non-Overwriting Backup & Restore:** Timestamped SQLite + `.env` backups under `backups/`.

### Phase B — Planned V3.1 (Optional Native & Inference Upgrades)
1. **MLX Local Inference Adapter:** Add optional `mlx-lm` backend behind `modules/ai.py` once `mlx_lm` is installed on the M5 Mac.
2. **Swift Native Helper CLI (`creed-mac-helper`):** Compile a tiny Swift binary via `/usr/bin/swiftc` for EventKit (Calendar/Reminders) and Spotlight (`NSMetadataQuery`) without AppleScript latency.
3. **Optional Background Semantic Index:** Lightweight local SQLite FTS5 / embedding index for workspace documents.
