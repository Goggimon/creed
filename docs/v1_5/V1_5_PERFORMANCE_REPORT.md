# CREED V1.5 — Performance Benchmark Report

**Overall Status:** `PASS` (Local Core & Orchestration) | Live Ollama Inference: `BLOCKED`  
**Environment:** macOS (`arm64`), Python `3.9.6`, Peak RSS: `27.25 MB`

| Operation | Samples (`n`) | p50 (ms) | p95 (ms) | p99 (ms) | Max (ms) | Status |
| :--- | :---: | ---: | ---: | ---: | ---: | :--- |
| `PlanningEngine.build_plan` | 50 | 0.010 | 0.012 | 0.028 | 0.028 | `PASS` |
| `VerificationEngine.verify` | 50 | 0.141 | 0.163 | 0.189 | 0.189 | `PASS` |
| `ToolRegistry.execute` (`fs_file_info`) | 50 | 0.461 | 0.510 | 0.628 | 0.628 | `PASS` |
| `CreedEngine.process_text` (scripted) | 30 | 0.322 | 0.339 | 0.509 | 0.509 | `PASS` |
| Live Ollama model response latency | — | — | — | — | — | `BLOCKED` |

*Notes:* Sub-millisecond orchestration overhead (`<1 ms` p99 across planning, verification, and local tool dispatch) with `27.25 MB` peak RSS. Live LLM token-generation latency was not measured because `/usr/local/bin/ollama` is sandbox-blocked (`Operation not permitted`).
