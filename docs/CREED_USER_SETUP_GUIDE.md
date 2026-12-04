# CREED User Setup & Operations Guide (V5 + V6)

## 1. Launching CREED on Your Mac

```bash
cd /Users/kartiknarain/Documents/Apps/creed
# 1. Start local Ollama in a terminal (or open Ollama.app)
ollama serve

# 2. Verify all 142+ tests including PySide6 offscreen GUI
.venv/bin/python scripts/verify_creed.py

# 3. Launch CREED (FastAPI backend + PySide6 desktop OS)
.venv/bin/python runcreed.py
```

## 2. Configuring Models, Reasoning Profiles & Permissions

- Open **`07 CONFIG`** to search and edit settings atomically in `.env`:
  - **Autonomy Mode:** `ASSISTED` (strictest), `SUPERVISED` (default), or `RESTRICTED_AUTOMATION`.
  - **Model & Privacy:** Select your installed Ollama model (`qwen2.5:7b` or `qwen2.5:3b` recommended on 16 GB unified RAM) and keep `cloud_privacy_mode = local_on_private`.
  - **Backup & Recovery:** Click **`BACKUP NOW`** (or press `⌘K` → `Create Timestamped Backup Now`) to snapshot `creed.db`, `data/creed_v4.db`, `.env`, and `data/automations.json`. Verify or preview restores via `/api/backup/{id}/verify` and `/api/backup/{id}/preview`.

## 3. Using Projects, Workflows, Research & Memory

- **Projects (`08 PROJECTS`):** Create a project with a root directory under `~/Documents` or `~/Downloads`, switch active projects, and run `/api/projects/{id}/analyze` to inspect languages, dependencies, and git HEAD.
- **Workflows (`09 WORKFLOWS`):** Run any of the 10 built-in executable templates (e.g., *Codebase Audit*, *File Organization*, *Daily Briefing*) or build a custom multi-step workflow with `{{directory}}` / `{{topic}}` variables.
- **Research (`10 RESEARCH`):** Create persistent sessions, add cited URL sources and typed claims, detect contradictions, and export cited Markdown reports (approval-gated).
- **Monitor & Extensions (`11 MONITOR`):** Inspect live read-only CPU/RAM/disk/top processes, unread notifications, and local plugins discovered in `plugins/`.
- **Keyboard Shortcuts:** Press **`⌘K`** (or `Ctrl+K`) anywhere to jump to any of the 12 pages, switch workspaces, create a backup, or send a direct directive.

## 4. Troubleshooting

- **Ollama offline:** Run `ollama serve` and confirm `http://localhost:11434/api/tags` responds.
- **macOS Desktop Context permission denied:** Grant Terminal/Python Automation & Accessibility permission in *System Settings → Privacy & Security*.
- **First-run readiness check:** Visit `http://localhost:8000/api/setup/readiness` while CREED is running.
