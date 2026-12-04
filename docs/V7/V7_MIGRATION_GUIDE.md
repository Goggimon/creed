# CREED V7 — Migration Guide (V6 → V7)

Upgrading from CREED V6 to V7 is **non-destructive**: all existing databases (`creed.db`, `data/creed_v4.db`), `.env` settings, projects, memories, workflows, and research sessions continue working with zero manual schema migration.

## 1. Navigation Changes (12 Tabs → 5 Destinations)
| Old V6 Tab | New V7 Location |
| :--- | :--- |
| `00 HUB` | **Home (`⌘1`)** |
| `01 CHAT` | **Chat (`⌘2`)** |
| `02 MEMORY` | **Settings (`⌘5`) → Memory & History** (and History button in Chat) |
| `03 TASKS` | **Automations (`⌘4`) → Active Tasks & Approvals** |
| `04 MACHINE` | **Settings (`⌘5`) → Diagnostics** |
| `05 TOOLS` | **Settings (`⌘5`) → Capabilities** |
| `06 MODELS` | **Settings (`⌘5`) → Models & Inference** |
| `07 CONFIG` | **Settings (`⌘5`) → General & Privacy** |
| `08 PROJECTS` | **Workspace (`⌘3`) → Projects & Code** |
| `09 WORKFLOWS` | **Automations (`⌘4`) → Routines** & **Advanced Workflows** |
| `10 RESEARCH` | **Workspace (`⌘3`) → Research** |
| `11 MONITOR` | **Settings (`⌘5`) → System Monitor** |

## 2. Optional V7 Additions
- **Study Assistant & Planner:** Open **Workspace (`⌘3`) → Study Assistant & Planner** to analyze PDFs/notes or build a revision schedule.
- **Native Apple Silicon MLX (Optional):** Run `uv pip install mlx-lm` if you want native MLX inference alongside Ollama.
- **Secret Hygiene:** Review `.gitignore` (now excludes `data/`, `backups/`, `*.db-wal`, `*.db-shm`, `plugins/plugins_trust.json`) before committing or pushing to GitHub.
