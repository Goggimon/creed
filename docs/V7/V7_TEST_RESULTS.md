# CREED V7 — Test Results & Verification Breakdown

**Verification Command:** `/usr/bin/python3 scripts/verify_creed.py` (Python 3.9.6, SQLite 3.54.0, 2026-12-04)  
**Overall Automated Verdict:** **`PASS WITH LIVE CHECKS PENDING`** (Peak RSS: `40.75 MB`)

## 1. Automated & Passed
- **Compilation (`9` packages):** `PASS` (`6.35 ms`)
- **Full Unit & Regression Suite:** `PASS` — `148` tests run, `0` failed, `0` errors (`20` skipped for `PySide6`/FastAPI outside `.venv`)
- **Agent Integration & Approval Lifecycle:** `PASS` (`38.44 ms`)
- **Runtime Caching (`ToolRegistry` & `SystemMonitor`):** `PASS` (`0.73 ms`)
- **Security Boundaries & Stress:** `PASS` (`25.87 ms`)
- **Database & Schema Integrity (`creed.db` `[1..4]`, `creed_v4.db` `[1, 2]`):** `PASS` (`8.04 ms`)
- **CREED V3 Intelligence, Concurrency & Operators:** `PASS` (`3` tests, `144.08 ms`)
- **CREED V4 Ecosystem:** `PASS` (`11` tests, `107.96 ms`)
- **CREED V5 + V6 Platform (E2E A–H):** `PASS` (`8` tests, `63.38 ms`)
- **CREED V7 Native Intelligence & Student-First Execution (`tests/test_creed_v7.py`):** `PASS` (`5` executed, `1` skipped for PySide6, `0` failed, `4.95 ms`)
- **Performance Regression Checks:** `PASS` (`1.38 ms`)

## 2. Automated & Failed
- **None (`0` failures, `0` errors).**

## 3. Requires Manual / Local `.venv` Verification on macOS
- **PySide6 V7 5-Destination GUI Shell & Legacy Tab Mapping** (`test_v7_five_destination_gui_shell_and_legacy_tab_mapping` + `19` other `.venv` tests): Run `.venv/bin/python scripts/verify_creed.py` locally.
- **Visual Screenshot Audit at `1280×820` & `1040×660`:** Run `.venv/bin/python scripts/capture_ui_screenshots.py` locally.
- **Live Ollama & Optional MLX-LM Inference Benchmarks:** Requires local Ollama on `127.0.0.1:11434` (and optional `mlx-lm` installed).
- **Live Cocoa Desktop Launch & Prolonged Use:** Run `.venv/bin/python runcreed.py` locally.

## 4. Blocked by Missing Credentials or macOS Permissions
- **Apple Calendar Read-Only Inspection (`calendar_upcoming_events`):** Requires macOS *Automation → Calendar* TCC permission on the host Mac.
- **Groq Cloud Escalation:** Disabled by default (`CREED_ALLOW_CLOUD_ESCALATION=false`); requires user-supplied `GROQ_API_KEY` in `.env` or macOS Keychain.
- **Offline Microphone / Push-to-Talk:** Requires macOS *Microphone* permission on the host Mac.
