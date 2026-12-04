# CREED V1.5 — UI & Tasks Integration

## Updated GUI & Server Wiring
- **`core/engine.py`**: Fixed `"05 TASKS"` -> `"03 TASKS"` label mismatch.
- **`api/server.py`**: Forwarded `approval_required` events over `/ws`, added `approval_resolve` WebSocket message handler, updated `POST /api/approvals/{id}/resolve` to wake foreground waiters without duplicate execution, and enabled `inline_approval=True` on `/ws` `chat`.
- **`gui/worker.py`**: Added `approval_required_received = Signal(dict)` for `msg_type == "approval_required"`.
- **`gui/components/tasks_tab.py`**: Added `+ NEW TASK` natural-language input bar (`create_task_requested = Signal(str)`) and displayed `depends_on`, `verification_status`, and `verification_evidence` in the Task Inspector.
- **`gui/main_window.py`**: Added `inline_approval_banner` in `01 INTELLIGENCE` wired to `approval_required_received` and `POST /api/approvals/{id}/resolve`, and connected `TasksTab.create_task_requested` to WebSocket `chat`.
