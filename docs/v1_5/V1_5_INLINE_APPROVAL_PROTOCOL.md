# CREED V1.5 — Inline Foreground Approval Protocol

## Pause & Resume Flow
1. Interactive WebSocket chat (`api/server.py`) invokes `CreedEngine.process_text(..., inline_approval=True)`. (Direct callers default to `inline_approval=False` for backward compatibility.)
2. When `_run_tool_turn_loop` encounters a tool with `decision.requires_approval=True` and no valid pre-approved token:
   - Submits a pending `TaskRecord` (`auto_start=False`) and creates an `ApprovalRequest` bound to the SHA-256 payload hash (`compute_tool_call_hash`) with a 300s TTL.
   - Registers an `asyncio.Future` in `_pending_approval_waiters[approval_id]`.
   - Publishes `approval_required` on `EventBus` with `what`, `why`, `affected_resources`, `reversible`, `on_reject`, `expires_at`, and `action_payload_hash`.
   - Pauses the exact foreground turn awaiting `waiter`.
3. User resolves via WebSocket `approval_resolve` or `POST /api/approvals/{id}/resolve`:
   - `TaskOrchestrator.approve_and_resume` / `reject_and_cancel` validates expiration, replay, and payload hash integrity.
   - `CreedEngine.notify_approval_resolved(approval_id, decision, resolved_apr)` wakes the waiting `Future` without duplicate execution.
   - On approval, the tool executes and is verified; on rejection/timeout, execution is skipped and reported honestly.
