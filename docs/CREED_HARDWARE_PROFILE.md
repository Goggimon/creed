# CREED Hardware Profile

**Measured Date:** December 4, 2026  
**Host Environment:** Local Apple Silicon macOS workstation

## 1. Measured Hardware Specifications

| Attribute | Measured Value |
|---|---|
| Operating System | macOS 27.2.1 (Build `26B131`) |
| Architecture | `arm64` (Apple Silicon) |
| Processor | Apple M5 (`10` CPU cores: `4` Performance, `6` Efficiency) |
| Unified Memory | `16 GB` (`17,179,869,184` bytes) |
| Root Storage Volume | `/dev/disk3s1s1` (`460 Gi` total, `274 Gi` available) |
| Graphics / Neural Compute | Integrated Apple Silicon GPU + Unified Memory Architecture |

## 2. Measured Local Toolchains & Runtimes

| Toolchain / Binary | Status in Host PATH | Notes |
|---|---|---|
| Python (`.venv/bin/python`) | Installed (`3.12.16`) | Primary CREED runtime (`fastapi`, `uvicorn`, `httpx`, `pydantic`, `PySide6`, `dotenv`, `groq`) |
| System Python (`/usr/bin/python3`) | Installed (`3.9.6`) | Fallback compatibility target (`from __future__ import annotations` enforced) |
| Swift (`/usr/bin/swift`, `/usr/bin/swiftc`) | Installed | Native macOS toolchain available for lightweight desktop bridges |
| AppleScript (`osascript`) | Installed | Native macOS window/app inspection and Shortcuts integration |
| Ollama (`/usr/local/bin/ollama`) | Installed (`/Applications/Ollama.app`) | Local GGUF inference server (requires live user execution outside sandbox) |
| Rust (`rustc` / `cargo`) | Not installed | Would require toolchain installation; not justified for current bottlenecks |
| Node.js (`node` / `npm`) | Not installed | Eliminates low-friction Tauri/Electron migration paths |
| `mlx_lm` / `llama-cli` | Not installed | Candidate future backends; not yet provisioned |

## 3. Memory & Concurrency Envelope

With `16 GB` of unified memory shared across macOS, GUI apps, browser tabs, and the local LLM KV-cache:

- **Safe active LLM memory budget:** `4 GB – 8 GB` (leaves `8 GB – 12 GB` for macOS, browser, and CREED GUI/backend).
- **Recommended quantization:** `Q4_K_M` or `Q4_K_S` for 7B–9B models (~`4.5–5.5 GB` VRAM/RAM), or `Q4_K_M` for 3B–4B fast-tier models (~`2.0–2.8 GB`).
- **Avoided footprint:** Unquantized FP16 7B+ (`~14 GB+`) or 32B models (`>18 GB`), which trigger unified memory swap thrashing on a `16 GB` machine.
- **CPU concurrency:** `4` performance cores + `6` efficiency cores comfortably support concurrent read-only I/O DAG steps (`max_concurrent_steps = 4`) while keeping the PySide6 UI thread smooth.
