# CREED V1.5 — Live Ollama Validation Report

**Overall Status:** `BLOCKED` (Live Environment) / `PASS` (Mocked & Integration Provider Routing)

## 1. Live Environment Evidence
- **Ollama Binary Check:** `/usr/local/bin/ollama -> /Applications/Ollama.app/Contents/Resources/ollama`
- **Command:** `/usr/local/bin/ollama --version`
- **Actual Result:** `/bin/sh: /usr/local/bin/ollama: Operation not permitted` (`ls: /Applications/Ollama.app: Operation not permitted`).
- **Local Socket Check:** Outbound socket access to `127.0.0.1:11434` is blocked by sandbox policy.

## 2. Classification Breakdown
| Check | Scope | Status | Notes |
| :--- | :--- | :--- | :--- |
| Start Ollama & verify models | Live Environment | `BLOCKED` | Sandbox denies access to `/Applications/Ollama.app` |
| Real inference & live tool selection | Live Environment | `BLOCKED` | Depends on live `ollama serve` |
| Multi-step tool calls & malformed args | Integration (`_ScriptedProvider` + `ToolRegistry`) | `PASS` | Verified in `tests/test_v1_5_agent_core.py` & Phase 4 (`S25`) |
| Ollama unavailable fallback | Integration (`_UnavailableProvider`) | `PASS` | Raises `ProviderUnavailableError` cleanly without crash |
| Local/cloud routing & privacy defaults | Integration (`ModelRouter`) | `PASS` | Blocks cloud escalation when `allow_cloud_escalation=False` and `private` context |

## 3. Action Required Outside Sandbox
Run `ollama serve` in an unrestricted macOS terminal and execute a live tool-calling prompt (e.g., `"list files in ~/Documents"`) to promote live Ollama checks from `BLOCKED` to `PASS`.
