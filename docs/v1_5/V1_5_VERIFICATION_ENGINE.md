# CREED V1.5 — Post-Action Verification Engine

**File:** `core/verifier.py`

## Verification Coverage
`VerificationEngine.verify(action, args, result)` inspects system state after tool execution and returns a `VerificationResult(status, evidence)`:
- **`fs_mkdir`**: Confirms authorized directory exists (`is_dir()`) -> `SUCCESS`, else `VERIFICATION_FAILED`.
- **`fs_write_file`**: Confirms authorized file exists (`is_file()`) and records byte size -> `SUCCESS`, else `VERIFICATION_FAILED`.
- **`fs_move_file`**: Confirms destination exists (`is_file()`) and source was moved -> `SUCCESS`, else `VERIFICATION_FAILED`.
- **`fs_rename_file`**: Confirms renamed target exists (`is_file()`) -> `SUCCESS`, else `VERIFICATION_FAILED`.
- **`mac_open_app` / `mac_close_app`**: Checks running process state (`pgrep`) -> `SUCCESS` or `VERIFICATION_FAILED`.
- **Read-only / informational tools**: Verifies non-error execution -> `SUCCESS` / `FAILED`.

Verification status and evidence are persisted on `TaskStep` (`verification_status`, `verification_evidence`) and surfaced in the GUI Task Inspector.
