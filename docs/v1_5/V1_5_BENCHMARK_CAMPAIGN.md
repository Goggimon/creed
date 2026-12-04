# CREED V1.5 — 5-Round Benchmark Campaign

**Environment:** macOS (`arm64`), Python `3.9.6` (`/tmp/creed_clean_test/.venv/bin/python`)  
**Note:** Live Ollama inference was not benchmarked because `ollama serve` was offline during sandboxed execution; all local core, SQLite, planning, file-intelligence, PDF, and verification stages were measured end-to-end.

| Round | SQLite Init (ms) | Structured Memory CRUD (ms) | DAG Planning (ms) | FS + PDF + Verify (ms) | Total (ms) | Facts | Plan Steps | PDF Status | Verify Status |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- | :--- |
| Round 1 | 5.11 | 1.57 | 0.03 | 0.67 | 8.15 | 1 | 3 | `ok` | `SUCCESS` |
| Round 2 | 3.64 | 1.75 | 0.02 | 0.44 | 6.25 | 1 | 3 | `ok` | `SUCCESS` |
| Round 3 | 2.91 | 1.36 | 0.02 | 0.43 | 5.09 | 1 | 3 | `ok` | `SUCCESS` |
| Round 4 | 3.04 | 1.31 | 0.02 | 0.39 | 5.13 | 1 | 3 | `ok` | `SUCCESS` |
| Round 5 | 2.84 | 1.28 | 0.02 | 0.41 | 4.90 | 1 | 3 | `ok` | `SUCCESS` |

**Summary:** Sub-10 ms end-to-end local orchestration overhead across all 5 rounds with deterministic `SUCCESS` verification and zero SQLite lock contention.
