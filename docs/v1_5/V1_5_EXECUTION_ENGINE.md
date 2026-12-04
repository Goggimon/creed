# CREED V1.5 — Unified Agent Execution Engine

## Core Components
- **`core/ports/tasks.py`**: Added `ExecutionStatus` (`SUCCESS`, `FAILED`, `PARTIALLY_COMPLETED`, `AWAITING_APPROVAL`, `CANCELLED`, `VERIFICATION_FAILED`, `UNKNOWN`), `VerificationResult`, and `TaskStep` fields (`depends_on`, `reversible`, `verification_status`, `verification_evidence`).
- **`infrastructure/sqlite_tasks.py`**: Persists all new `TaskStep` fields inside `steps_json` via `_serialize_steps` / `_deserialize_steps` without breaking the `[1, 2, 3, 4]` SQLite schema contract.
- **`core/tasks.py`**:
  - Enforces `step.depends_on` before executing dependent steps.
  - Passes `prior_step_outputs` into dependent `agent_turn` steps.
  - Runs `VerificationEngine` after each tool step and emits `step_completed` on `EventBus`.
  - Supports `pause_task`, `resume_task`, `cancel_task`, bounded `max_attempts` retries, and `recover_on_startup()` (marking interrupted in-flight non-idempotent steps as `TaskStatus.UNCERTAIN` with an `ApprovalRequest`).
- **`core/engine.py`**: Background promotion uses `PlanningEngine.build_plan()` instead of opaque single-step `agent_turn` promotion.
