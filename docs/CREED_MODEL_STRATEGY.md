# CREED V3 Model Strategy

**Hardware Baseline:** Apple M5, 10-core CPU (4P + 6E), 16 GB Unified Memory, 274 Gi free storage.

## 1. Design Principles

1. **Local-first by default:** Private files, system state, coding workspace queries, and routine desktop commands remain strictly local unless cloud escalation is explicitly authorized by policy and user consent.
2. **Right-sized models for 16 GB Unified Memory:** Keep active resident model weights under `6 GB` to avoid macOS memory pressure and swap stalls.
3. **Six-Pathway Routing (`FAST`, `STANDARD`, `DEEP`, `RESEARCH`, `EXECUTION`, `RECOVERY`):** Route by actual task complexity, tool requirement, and failure state rather than sending every prompt through the heaviest model or full tool schema.
4. **Domain-Scoped Tool Schemas:** Pass only relevant tool definitions per turn (cutting prompt token overhead by ~45–55% on local models, directly reducing time-to-first-token).

## 2. Recommended Tier Mapping

| Strategy | Backward-Compatible Path | Target Model Tier (Ollama) | Intended Workload |
|---|---|---|---|
| `FAST` | `instant` | `llama3.2:3b` / `qwen2.5:3b` (Q4_K_M, ~2.2 GB) | Direct greetings, quick definitions, single-shot lookups, short rewrites |
| `STANDARD` | `intelligent` | `qwen2.5:7b` / `llama3.1:8b` (Q4_K_M, ~4.7 GB) | Everyday reasoning, chat, light tool calling, summaries |
| `EXECUTION` | `intelligent` | `qwen2.5:7b-instruct` (tool-tuned) | Multi-step filesystem, desktop, coding, and document tool plans |
| `RESEARCH` | `intelligent` / `background` | Local 7B–8B or consented cloud (`llama-3.3-70b-versatile`) | Multi-document synthesis, deep comparison, structured reports |
| `DEEP` | `background` | `qwen2.5-coder:7b` / `deepseek-r1:8b` or consented cloud | Multi-file coding analysis, architectural planning, complex debugging |
| `RECOVERY` | `intelligent` | Deterministic verifier + structured repair model | Tool failure recovery, schema correction, `UNCERTAIN` crash reconciliation |

## 3. Inference Backend Evaluation

- **Ollama (Active Default):** Already installed at `/Applications/Ollama.app`, exposes an OpenAI/Ollama HTTP API, handles GGUF quantization and Metal GPU offload cleanly, and integrates with CREED's persistent `httpx.AsyncClient` connection pool.
- **Apple MLX (`mlx-lm`):** Strong future candidate on Apple Silicon M5 for lower-overhead unified-memory KV caching and faster Python-native streaming, but `mlx_lm` is not currently installed. Recommended as an optional V3.1 backend adapter behind `modules/ai.py` once installed.
- **llama.cpp (`llama-server`):** Viable if lower-level KV cache pinning or speculative decoding is needed, though Ollama already wraps `llama.cpp` with simpler model lifecycle management.

## 4. Verification Note

Live Ollama inference latency on this host is **NOT TESTED — REQUIRES LOCAL MAC USER EXECUTION** because the sandbox blocks local daemon sockets. All routing, schema scoping, and failover behavior is verified deterministically via unit and integration tests.
