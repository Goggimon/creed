# CREED V3 Language & Framework Evaluation

This evaluation is grounded in measured hardware (`Apple M5`, `16 GB` RAM), installed toolchains (`/usr/bin/swift`, Python `3.12` venv, Ollama; no `rustc`/`cargo`, no `node`/`npm`), and measured CREED runtime profiles.

## 1. Language Comparison

| Language | Installed? | Best Fit in CREED | Verdict for V3 |
|---|---|---|---|
| **Python 3.12** | Yes (`.venv`) | Agent runtime, DAG scheduler, policy engine, FastAPI, SQLite, document/file operators | **KEEP AS PRIMARY.** Orchestration latency (`<1 ms`) is 3 orders of magnitude below LLM inference (`500–4000 ms`). |
| **Swift** | Yes (`/usr/bin/swiftc`) | Future native macOS helper (Accessibility API, EventKit, Spotlight, native menu bar agent) | **TARGETED NATIVE BRIDGE.** Use AppleScript/`shortcuts` CLI now; introduce a small Swift CLI helper in V3.1 when deeper AXUIElement/EventKit access is needed. |
| **Rust** | No (`rustc`/`cargo` absent) | High-throughput local vector/full-text indexer or sandboxing daemon | **DEFER.** Installing Rust + maintaining FFI/IPC bindings yields negligible user-perceived latency gain today when `fs_grep_content` and SQLite WAL already execute in milliseconds. |
| **TypeScript** | No (`node`/`npm` absent) | Web/Tauri/Electron frontends | **REJECT FOR V3.** Adds Node build complexity and WebView RAM overhead (`200–400 MB`) on a `16 GB` unified-memory Mac where RAM is better spent on local LLM weights. |

## 2. GUI Framework Evaluation

| Framework | Startup / RAM Impact | Migration Risk | Verdict |
|---|---|---|---|
| **PySide6 (Current)** | `27.52 ms` offscreen init; native Qt6 widgets; low RAM | None (already tested and hardened) | **KEEP & EVOLVE.** Upgrade UX (workspaces, categorized searchable settings, upgraded `⌘K` palette) directly in PySide6. |
| **Tauri (Rust + TS)** | Requires installing `cargo` + `node`; WKWebView memory overhead | High (full rewrite of chat, radial core, approvals, tasks DAG) | **NOT JUSTIFIED.** |
| **Native SwiftUI** | Lowest macOS footprint, native vibrancy | High (duplicates all GUI state and API client logic) | **OPTIONAL LONG-TERM V4** only if a native menu-bar companion is desired. |
