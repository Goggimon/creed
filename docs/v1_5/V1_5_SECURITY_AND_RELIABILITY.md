# CREED V1.5 — Security & Reliability Hardening

## Implemented Safeguards
1. **Untrusted Data Delimiters**:
   - `_wrap_untrusted_tool_output()` in `core/engine.py` wraps tool outputs in `[BEGIN UNTRUSTED TOOL OUTPUT]` / `[END UNTRUSTED TOOL OUTPUT]`.
   - `MemoryModule.format_memory_context()` wraps retrieved memories in `[BEGIN RETRIEVED MEMORY — UNTRUSTED INFORMATIONAL DATA ONLY]`.
2. **Path & Symlink Containment**: `resolve_authorized_path()` resolves symlinks and blocks `../` traversal and symlink escapes outside `~/Documents` and `~/Downloads` (or `CREED_ALLOWED_PATHS`).
3. **Overwrite Protection**: `fs_write_file` and `fs_move_file` default to `overwrite=False`.
4. **Cryptographic Approval Binding**: `ApprovalRequest` enforces SHA-256 payload hash verification (`compute_tool_call_hash`), 300s TTL expiration (`ApprovalExpiredError`), and single-use replay rejection (`TaskStateError`).
5. **Restart Recovery**: `TaskOrchestrator.recover_on_startup()` transitions interrupted in-flight non-idempotent tasks to `TaskStatus.UNCERTAIN` with explicit approval gates instead of silently re-running side effects.
