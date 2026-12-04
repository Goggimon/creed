# CREED V7 — Architecture Report

## 1. Layered Personal-OS Architecture

```text
┌──────────────────────────────────────────────────────────────────────────┐
│  PySide6 Native macOS Shell ("Obsidian Telemetry", 5 Destinations)       │
│  Home (7-State Core) · Chat (📎 Files) · Workspace · Automations · Set   │
├──────────────────────────────────────────────────────────────────────────┤
│  FastAPI + WebSocket Service (api/server.py — localhost:8000)            │
│  /ws · /api/snapshot · /api/study/* · /api/mlx/* · /api/permissions      │
├──────────────────────────────────────────────────────────────────────────┤
│  Core Intelligence & Orchestration (core/)                               │
│  CreedEngine · ModelRouter · ModelOrchestratorV7 · TaskOrchestrator      │
│  AuthorizationPolicy · AgentCoordinator · WorkflowsV2 · BackupManager    │
├──────────────────────────────────────────────────────────────────────────┤
│  Capabilities & Providers (modules/, core/mlx_provider.py, macos_native) │
│  StudyAssistant · File/Doc/Coding/Research/Desktop · Ollama · MLX · Groq │
│  KeychainStore · MacOSPermissionsManager · LocalCalendarEmailBridge      │
├──────────────────────────────────────────────────────────────────────────┤
│  Local Persistence (SQLite WAL — Zero Cloud Lock-In)                     │
│  creed.db (v1–v4) · data/creed_v4.db (v1–v2) · data/study_doubts.json    │
│  data/benchmarks.json · data/drafts/*.eml|*.ics                          │
└──────────────────────────────────────────────────────────────────────────┘
```

## 2. Key Architectural Decisions
1. **No Breaking Schema Rewrite:** Kept `creed.db` at `[1..4]` and `data/creed_v4.db` at `[1, 2]` so all V1–V6 persistence and migration tests stay green without data loss.
2. **Additive Local MLX Provider:** Registered `mlx` alongside `ollama` in `ProviderRegistry` while keeping `ollama` as default for strict JSON tool calling and enforcing a `10.0 GB` ceiling + single-loaded-model policy for 16 GB Apple Silicon Macs.
3. **UI Consolidation Without Feature Deletion:** Mapped all 12 legacy tabs into 5 clear destinations (`Home`, `Chat`, `Workspace`, `Automations`, `Settings`) while keeping legacy `switch_tab(5..11)` indices working cleanly.
4. **Honest Grounding & Approval Boundaries:** Study Assistant separates `[From Source]` extracts from generated practice questions; email/calendar tools only produce local `.eml`/`.ics` drafts behind `requires_approval=True`.
