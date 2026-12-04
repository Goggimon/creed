# CREED V1.5 — Recovery & Reliability Report

**Overall Status:** `PASS` (`7 / 7` failure simulations passed)

| Simulation | Status | Verified Outcome |
| :--- | :--- | :--- |
| Ollama becoming unavailable | `PASS` | `ProviderUnavailableError` handled cleanly without crash |
| Tool timeout (`timeout_s=0.05`) | `PASS` | Task transitioned to `TaskStatus.FAILED` (`Step 'slow' timed out after 0.05s`) |
| Termination during in-flight execution | `PASS` | Non-idempotent `UNCERTAIN` step recovered as `TaskStatus.UNCERTAIN` with `1` pending approval |
| Restart during pending approval | `PASS` | Pending `task_approvals` record persisted across new `TaskOrchestrator` instance |
| Restart before verification | `PASS` | Marked `UNCERTAIN`; requires explicit user confirmation before re-running |
| 10 concurrent tasks + SQLite | `PASS` | `10/10` tasks completed with zero SQLite lock errors |
| Repeated execution claim | `PASS` | `claim_task` granted lease to `worker-a` (`True`) and denied `worker-b` (`False`) |
