# CREED V7 — Personal AI Operating Environment for macOS

**CREED** is a local-first, privacy-conscious personal AI assistant and execution environment designed for students and builders on Apple Silicon macOS.

Instead of scattering tools across developer dashboards, CREED V7 unifies one central intelligence with five clear destinations—**Home**, **Chat**, **Workspace**, **Automations**, and **Settings**—powered by local models (Ollama + optional Apple Silicon MLX-LM), grounded study tools, persistent memory, and approval-gated system actions.

## What CREED Actually Does

* **Study Assistant & Revision Planner (`Workspace`):** Import authorized PDFs, Markdown, or text notes from `~/Documents` or `~/Downloads`; extract source-grounded headings, definitions, and formulas; generate structured Markdown revision sheets with practice questions; inspect attempted solutions for sign, unit, or formula mistakes; and build realistic day-by-day revision schedules from your actual chapters and available hours.
* **Unified Chat & File Analysis (`Chat`):** Stream answers from local models, attach PDFs/notes/code files directly with `📎`, view inline tool usage, and approve or reject sensitive actions in place.
* **Projects, Coding & Research (`Workspace`):** Analyze local codebases (languages, dependencies, AST symbols, read-only git status), manage persistent research sessions with SSRF-guarded public web fetching, and track claims and contradictions.
* **Plain-English Automations & Task Engine (`Automations`):** Run daily study briefings, task organization, weekly progress reviews, and safe Downloads cleanup previews, backed by a crash-recoverable SQLite DAG task engine and hash-bound approval gates.
* **Apple Silicon Model Orchestration (`Settings`):** Route tasks across lightweight chat, coding, reasoning, document analysis, and tool execution with a 16 GB unified memory guard (`<= 10.0 GB` per model for MLX) and a real latency/TPS benchmarking harness.
* **Privacy-First macOS Integration:** Local-only by default, optional macOS Keychain secret storage (`com.creed.assistant`), point-of-need macOS permission diagnostics, and approval-gated local `.eml` email drafts and `.ics` calendar event drafts (never sends or modifies silently).

## Visual Identity ("Obsidian Telemetry")

CREED V7 uses a matte obsidian and graphite interface with controlled crimson status signals, native SF Pro typography, a 5-destination macOS left navigation rail (`⌘1`–`⌘5`), native macOS menu bar, `⌘K` Quick Command Palette, and a lightweight 7-state Central Intelligence Core (`Idle`, `Listening`, `Thinking`, `Executing`, `Waiting for Approval`, `Responding`, `Error`).

Capture local offscreen screenshots of all 5 screens at `1280×820` and `1040×660`:
```bash
.venv/bin/python scripts/capture_ui_screenshots.py
```

## System Requirements

* **OS:** macOS on Apple Silicon (designed for 16 GB unified memory Macs)
* **Python:** 3.11+ (managed via `uv` or `.venv`)
* **Local LLM Runtime:** [Ollama](https://ollama.com) (default) and/or optional `mlx-lm` on Apple Silicon
* **Storage:** ~8–15 GB free disk space for 4-bit quantized local models (3B–8B)

## Quick Setup (macOS)

1. **Install dependencies:**
   ```bash
   uv sync
   # Or with pip:
   python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
   ```

2. **Pull recommended 16 GB Apple Silicon models in Ollama:**
   ```bash
   ollama pull qwen2.5:3b          # Fast everyday chat (~2.4 GB)
   ollama pull qwen2.5:7b          # Study docs & tool calling (~5.2 GB)
   ollama pull qwen2.5-coder:7b    # Coding assistant (~5.2 GB)
   ```
   Optional native MLX support: `uv pip install mlx-lm`.

3. **Configure `.env`:**
   ```bash
   cp .env.example .env
   ```
   Edit `.env` as needed. Never commit `.env`, `creed.db`, `data/`, `backups/`, `logs/`, or `CREED.app/`.

4. **Launch CREED:**
   ```bash
   .venv/bin/python runcreed.py
   ```
   Or separately: `.venv/bin/uvicorn api.server:app --host 127.0.0.1 --port 8000` and `.venv/bin/python gui/app.py`.

## Using Each Major Section

1. **Home (`⌘1`):** Central 7-state Intelligence Core, prominent command bar with file attachment, today's operational status, recent chats, and one-click student shortcuts.
2. **Chat (`⌘2`):** Natural conversation with streaming replies, `📎` file picker, optional per-turn cloud privacy consent, and inline approval banners.
3. **Workspace (`⌘3`):** **Study Assistant & Planner**, **Projects & Code**, and **Research**.
4. **Automations (`⌘4`):** Plain-English **Routines**, **Active Tasks & Approvals**, and **Advanced Workflows**.
5. **Settings (`⌘5`):** **General & Privacy**, **Models & Inference**, **Permissions & MLX**, **Memory & History**, **System Monitor**, **Diagnostics**, and **Capabilities**.

## Five Practical Student Workflows

1. **Chapter Revision Sheet:** Select a PDF/Markdown note in **Workspace → Study Assistant** and click **Generate Revision Sheet** for source-grounded definitions, formulas, and practice questions.
2. **Deadline-Aware Revision Plan:** Ask *"Plan my revision for Electrostatics, Magnetism, and Optics over 3 days with 3 hours per day."*
3. **Attempted Solution Review:** Paste your physics/math steps and expected answer/formula to pinpoint sign flips, unit/power-of-10 slips, or formula mismatches.
4. **Code Project Inspection:** Open a project in **Workspace → Projects & Code** to inspect structure, dependencies, AST symbols, or git status.
5. **Safe Email / Calendar Drafts:** Ask CREED to draft an email or `.ics` exam event—created locally only after approval, never sent silently.

## Verification, Permissions & Known Limitations

* **Run full verification:** `.venv/bin/python scripts/verify_creed.py`
* **Permissions & Privacy:** See [docs/PERMISSIONS.md](docs/PERMISSIONS.md). Local-only by default; file tools stay strictly inside authorized folders.
* **Known Limitations:** MLX-LM is optional and used for text/reasoning (Ollama remains default for strict JSON tool calls); static HTML web research does not render JS-heavy SPAs; email/calendar creates approval-gated local `.eml`/`.ics` drafts rather than live OAuth sync.

## Documentation Index

* [V6 Capability Audit](docs/V7/V6_CAPABILITY_AUDIT.md)
* [UI/UX Audit](docs/V7/UI_UX_AUDIT.md) & [Three Visual Directions](docs/V7/UI_UX_DESIGN_DIRECTIONS.md)
* [V7 Implementation Report](docs/V7/V7_IMPLEMENTATION_REPORT.md)
* [V7 UI/UX Implementation Report](docs/V7/UI_UX_IMPLEMENTATION_REPORT.md)
* [V7 Architecture Report](docs/V7/V7_ARCHITECTURE_REPORT.md)
* [V7 Test Results](docs/V7/V7_TEST_RESULTS.md)
* [V7 Known Limitations & Technical Debt](docs/V7/V7_KNOWN_LIMITATIONS.md)
* [V7 Migration Guide](docs/V7/V7_MIGRATION_GUIDE.md)
* [macOS Permissions Guide](docs/PERMISSIONS.md)
* [User Setup Guide](docs/CREED_USER_SETUP_GUIDE.md)
* [Extension Developer Guide](docs/CREED_EXTENSION_DEV_GUIDE.md)
