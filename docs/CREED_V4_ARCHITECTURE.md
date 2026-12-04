# CREED V4 Architecture — Operational Intelligence & Ecosystem Expansion

**Date:** December 4, 2026  
**Repository:** `/Users/kartiknarain/Documents/Apps/creed`

## 1. Multi-Subsystem Architecture

CREED V4 evolves CREED into a cohesive, multi-subsystem personal AI operating environment with **12 GUI environments**, **35+ integrated tools**, a dedicated transactional **SQLite V4 Store** (`data/creed_v4.db`), and zero regressions against the V1.5/V3 core (`creed.db` schema `[1..4]`).

```
┌────────────────────────────────────────────────────────────────────────────┐
│                    PySide6 Desktop OS (12 Real Pages)                      │
│ 00 Hub • 01 Chat • 02 Memory • 03 Tasks • 04 Machine • 05 Tools •          │
│ 06 Models • 07 Config • 08 Projects • 09 Workflows • 10 Research •         │
│ 11 Monitor  +  Workspace Switcher  +  ⌘K Command Palette                   │
└────────────────────────────────────┬───────────────────────────────────────┘
                                     │ Persistent HTTP/WS (localhost:8000)
┌────────────────────────────────────▼───────────────────────────────────────┐
│              FastAPI Local Control Plane (api/server.py)                   │
│ Chat • Tasks • Approvals • Projects • Workflows V2 • Research • Memory V2  │
│ Clipboard • Notifications • System Metrics • Models V2 • Plugins • Backups │
└────────────────────────────────────┬───────────────────────────────────────┘
                                     │
┌────────────────────────────────────▼───────────────────────────────────────┐
│                   CREED V4 Core Runtime & Data Layer                       │
│ • 6-Path Router + Cross-Domain DAG Planner + Concurrent Read-Only Runner   │
│ • ProjectManager • WorkflowEngineV2 (10 templates, vars, versioning)       │
│ • MemoryV2Manager (8 categories, dedup, TTL, untrusted-source guard)       │
│ • NotificationCenter (EventBus + quiet hours) • ModelRegistryV2            │
│ • SQLite WAL: creed.db (v1–v4) + data/creed_v4.db (v4_schema_version=[1])  │
└────────────────────────────────────┬───────────────────────────────────────┘
                                     │
┌────────────────────────────────────▼───────────────────────────────────────┐
│                      Integrated Operator Ecosystem                         │
│ Filesystem (grep/recent/preview/apply/undo) • Documents • Coding (AST/git) │
│ Web Research (SSRF-guarded, cited exports) • Clipboard • Local Image/OCR   │
│ Desktop & System Intelligence (capability registry, live CPU/RAM/disk/ps)  │
└────────────────────────────────────────────────────────────────────────────┘
```

## 2. Database & Migration Design

- Legacy `creed.db` retains `schema_version = [1, 2, 3, 4]` untouched for 100% backward compatibility.
- New transactional WAL database `data/creed_v4.db` (`infrastructure/v4_store.py`) manages `v4_schema_version = [1]` across 11 tables:
  `projects`, `project_items`, `memory_v2`, `workflow_defs`, `workflow_versions`, `workflow_runs`, `research_sessions`, `research_sources`, `clipboard_snippets`, `notifications`, `model_benchmarks`.
- Both `creed.db` and `creed_v4.db` (plus `.env` and `automations.json`) are atomically snapshotted by `POST /api/backup`.
