# CREED V4.1 Prioritized Roadmap

1. **Host Acceptance & Live Benchmarking (Immediate):**
   - Run `.venv/bin/python scripts/verify_creed.py` locally to verify all `134+` tests including `PySide6` offscreen GUI across all 12 tabs.
   - Start `ollama serve`, run `.venv/bin/python runcreed.py`, and record real TTFT / tok/s / RAM benchmarks into `POST /api/models/v2/benchmarks`.
2. **MLX Native Apple Silicon Backend:**
   - Install `mlx-lm` on the M5 Mac and add a `MLXProvider` implementing `BaseAIProvider` behind `modules/base_ai.py`.
3. **Compiled Swift Native macOS Bridge (`creed-mac-helper`):**
   - Compile a small Swift binary via `/usr/bin/swiftc` for EventKit (Calendar/Reminders), Contacts, and Spotlight (`NSMetadataQuery`) with explicit macOS TCC permission prompts.
4. **Visual Workflow Canvas & Scheduled Trigger Wiring:**
   - Upgrade `WorkflowStudioTab` from linear/DAG step-chain builder to a node-edge canvas and wire `AutomationScheduler` to execute Workflow V2 IDs on file/time triggers.
5. **Guarded One-Click Backup Restore & Local Semantic Embeddings:**
   - Add `POST /api/backup/{backup_id}/restore` with confirmation + pre-restore safety snapshot, and optional local embedding index for Memory V2 + Research sources.
