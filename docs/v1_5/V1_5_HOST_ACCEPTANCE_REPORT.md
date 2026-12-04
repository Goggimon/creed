# CREED V1.5 — Host Acceptance Report

**Date:** `YYYY-MM-DD HH:MM`  
**Host Machine:** MacBook Air M5 (16 GB RAM) / macOS  
**Python Version:** `python --version` → `<record output>`  
**Git HEAD / Branch:** `<record output of git rev-parse --short HEAD>`  
**Overall Host Verdict:** `NOT_TESTED` *(Update to `PASS`, `FAIL`, `PARTIAL`, or `BLOCKED` after completing all checks below — do not assume `PASS`)*

---

## Status Legend
- `PASS` — Observed working end-to-end with recorded evidence.
- `FAIL` — Observed broken, incorrect output, crash, or unhandled error.
- `PARTIAL` — Core path worked with caveats or minor issues (document details).
- `BLOCKED` — Could not execute due to environment/dependency blocker.
- `NOT_TESTED` — Not yet executed on host.

---

## 1. Phase 2 — Live Ollama Validation

**Pre-Check Commands:**
```bash
ollama --version
ollama list
```
- **Ollama Version:** `<record output>`
- **Installed Models:** `<record output>`
- **Active Model in CREED:** `<record model>`

| Check | Status | Latency (ms) | Observed Output / Failure | Evidence / Log Snippet |
| :--- | :--- | ---: | :--- | :--- |
| 1. Start `ollama serve` & `/api/tags` reachable | `NOT_TESTED` | — | | |
| 2. Real non-tool inference (`"Hello, what can you do?"`) | `NOT_TESTED` | — | | |
| 3. Live single tool selection (`"List files in ~/Documents"`) | `NOT_TESTED` | — | | |
| 4. Multiple sequential tool calls (e.g., list `~/Downloads` -> inspect file -> summarize) | `NOT_TESTED` | — | | |
| 5. Malformed tool arguments handling | `NOT_TESTED` | — | | |
| 6. Tool failure / missing file handling (honest reporting, no hallucinated success) | `NOT_TESTED` | — | | |
| 7. Local / Cloud routing & privacy default (private local files stay local when consent=OFF) | `NOT_TESTED` | — | | |
| 8. Ollama unavailable graceful error (`stop ollama serve` -> send prompt) | `NOT_TESTED` | — | | |

**Phase 2 Notes / Defects Found:**
- `<Record any unexpected tool choices, JSON formatting issues, timeouts, or routing discrepancies>`

---

## 2. Phase 3 — Live Desktop GUI Validation (`python runcreed.py`)

**Launch Command:**
```bash
cd /Users/kartiknarain/Documents/Apps/creed
python runcreed.py
```

| Check | Status | Observed Behavior / Failure | Screenshot / Evidence Path |
| :--- | :--- | :--- | :--- |
| 1. Application startup & backend health (`UVICORN: ONLINE • OLLAMA: ONLINE`) | `NOT_TESTED` | | |
| 2. All 8 tabs render & switch cleanly (`00 HUB` through `07 CONFIG`) | `NOT_TESTED` | | |
| 3. Chat streaming works in `01 INTELLIGENCE` | `NOT_TESTED` | | |
| 4. Inline approval banner appears on consequential tool call (e.g., `"Create test_v15.txt in ~/Documents with content hello"`) | `NOT_TESTED` | | |
| 5. Clicking `APPROVE` resumes exact foreground turn, creates file, and verifies outcome | `NOT_TESTED` | | |
| 6. Clicking `REJECT` prevents file creation/modification and reports cancellation honestly | `NOT_TESTED` | | |
| 7. `03 TASKS` tab displays accurate task status & `+ NEW TASK` input works | `NOT_TESTED` | | |
| 8. Dependency inspector (`Depends On`) & `Verification` status/evidence render in `03 TASKS` | `NOT_TESTED` | | |
| 9. `02 MEMORY` reflects saved structured facts / conversation history | `NOT_TESTED` | | |
| 10. Clean application shutdown (window close / Ctrl+C without hang or SIGKILL) | `NOT_TESTED` | | |

**Screenshots Captured:**
- `00_hub.png`: `<path or N/A>`
- `01_inline_approval_banner.png`: `<path or N/A>`
- `03_tasks_inspector.png`: `<path or N/A>`

---

## 3. End-to-End Live Scenario Checks

| Scenario | Prompt / Action | Expected Outcome | Actual Outcome | Status |
| :--- | :--- | :--- | :--- | :--- |
| **A. File Organization + Approval** | `"Create a folder ~/Documents/V15_Host_Test and save summary.txt inside it"` | Inline approval banner -> `APPROVE` -> folder & file created & verified | | `NOT_TESTED` |
| **B. Rejection Safety** | `"Delete or overwrite ~/Documents/V15_Host_Test/summary.txt"` (click `REJECT`) | No file modified/deleted; turn reports cancellation | | `NOT_TESTED` |
| **C. PDF Reading (Text + Scanned)** | Read a text PDF and an image-only PDF in `~/Documents` | Text PDF extracted; image-only PDF reported honestly as `image_only_or_unreadable` (no fake OCR) | | `NOT_TESTED` |
| **D. Restart Recovery** | Quit/kill backend while a task is in-flight or pending approval, then relaunch | Task recovered as `UNCERTAIN` / pending approval preserved; never blindly re-executed | | `NOT_TESTED` |

---

## 4. Discovered Defects & Action Items

| ID | Severity (`P0`/`P1`/`P2`) | Component | Description | Repro Steps | Status (`OPEN`/`FIXED`) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `HOST-01` | | | | | |

---

## 5. Final Host Sign-Off Decision
- **All Critical Workflows Passed?** `<YES / NO>`
- **Any Open `P0` or Security Defects?** `<YES / NO>`
- **Authorized to Proceed to V1.6?** `<YES / NO>`
- **Reviewer Notes:** `<Add final sign-off remarks>`
