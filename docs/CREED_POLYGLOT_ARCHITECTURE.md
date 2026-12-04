# CREED V3 Polyglot Architecture

## 1. Architectural Stance

CREED V3 adopts a **pragmatic, minimal-friction polyglot architecture** grounded in the host's actual toolchains and measured bottlenecks — never rewriting working subsystems for aesthetics.

```
┌──────────────────────────────────────────────────────────────────────┐
│                   PySide6 Desktop UI (Python 3.12)                   │
│  Workspaces • Chat • 532-Dot Radial Core • Tasks DAG • Settings • ⌘K │
└───────────────────────────────┬──────────────────────────────────────┘
                                │ Persistent HTTP/1.1 Pool (localhost)
┌───────────────────────────────▼──────────────────────────────────────┐
│              FastAPI Local Control Plane (api/server.py)             │
│  Chat • Tasks • Approvals • Automations • Settings • Backup/Restore  │
└───────────────────────────────┬──────────────────────────────────────┘
                                │
┌───────────────────────────────▼──────────────────────────────────────┐
│                CREED V3 Core Runtime (Python 3.12)                   │
│  6-Path Router • Planner • Concurrent DAG TaskRunner • Verifier •    │
│  Autonomy Policy Gate • AutomationScheduler • SQLite WAL (v1–v4)     │
└───────┬───────────────────────┬──────────────────────────┬───────────┘
        │                       │                          │
┌───────▼────────┐   ┌──────────▼──────────┐    ┌──────────▼──────────┐
│ Python Modules │   │ Native macOS Bridge │    │ Local/Cloud AI      │
│ • File Intel   │   │ • osascript /       │    │ • Ollama (Metal)    │
│ • Doc Intel    │   │   AppleScript       │    │ • Consented Cloud   │
│ • Coding Ops   │   │ • /usr/bin/swift    │    │   (Groq fallback)   │
│ • System Mon   │   │ • Shortcuts CLI     │    │                     │
└────────────────┘   └─────────────────────┘    └─────────────────────┘
```

## 2. Boundary Responsibilities

| Layer | Language / Runtime | Why It Owns This Layer |
|---|---|---|
| Agent Core, Planner, DAG Runner, Policy, API | Python (`3.12` venv, `3.9+` compatible) | Orchestration overhead is `<1 ms` per turn; rich ecosystem for PDF, SQLite, asyncio, FastAPI, and rapid verification |
| Desktop UI | PySide6 (Qt6 native C++ bindings) | Already loads offscreen in `27.52 ms`, native macOS rendering, zero web-view memory tax |
| macOS Desktop Intelligence | AppleScript (`osascript`), `shortcuts` CLI, optional Swift (`/usr/bin/swift`) | Direct access to frontmost app/window state, installed `.app` bundles, and macOS Shortcuts without third-party dependencies |
| Local Inference | Ollama (C++/Metal `llama.cpp` core) | Native Apple Silicon Metal acceleration out-of-process |
