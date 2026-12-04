# CREED V3 Remaining Work & Host Verification Checklist

## 1. Host-Only Checks Requiring Local Mac Execution

The following checks could not be executed inside the sandbox environment and remain **NOT TESTED — REQUIRES LOCAL MAC USER EXECUTION**:

1. **Full `.venv` Verification (including PySide6 Offscreen GUI):**
   ```bash
   cd /Users/kartiknarain/Documents/Apps/creed
   .venv/bin/python scripts/verify_creed.py
   ```
   Expected result: `123/123` tests `PASS`, `0` skipped, GUI offscreen `PASS`.
2. **Live Ollama Inference Validation:**
   - Start `ollama serve`, launch CREED via `.venv/bin/python runcreed.py`, and test live multi-step tool calling (e.g., `fs_batch_organize_preview`, `doc_compare`, `code_project_summary`, `mac_desktop_context`).
3. **Live Cocoa Desktop Rendering & macOS Permissions:**
   - Verify the Workspace Switcher, categorized searchable `07 CONFIG` Settings Center, `BACKUP NOW` button, and `⌘K` Command Palette render cleanly on macOS Cocoa.
   - Grant macOS Automation / Accessibility permission if prompted when testing `mac_desktop_context`.

## 2. Planned V3.1 Enhancements (Not Implemented in V3)

1. **MLX Local Inference Backend (`mlx-lm`):** Not yet installed on this host; add as an optional local provider behind `modules/base_ai.py` once `mlx_lm` is provisioned.
2. **Compiled Swift Native Helper (`creed-mac-helper`):** Use `/usr/bin/swiftc` to build a lightweight CLI for native EventKit (Calendar/Reminders) and Spotlight (`NSMetadataQuery`) queries.
3. **Dedicated Scheduled Automations Sub-Panel in `03 TASKS`:** Backend REST API (`/api/automations`) and `AutomationScheduler` are complete and tested; a visual schedule editor card can be added inside `TasksTab` in V3.1.
4. **One-Click Restore UI:** Timestamped backups (`POST /api/backup`, `GET /api/backups`) are live; a guarded restore confirmation flow can be added in V3.1.
