# CREED Technical Debt & Readiness Report (Post-V6)

## 1. Remaining Architectural & Platform Limitations

1. **Dual SQLite Databases (`creed.db` vs `data/creed_v4.db`):** Deliberately kept separate so legacy `schema_version == [1, 2, 3, 4]` tests never break; both are atomically backed up and verified together by `BackupManager`.
2. **Lexical vs. Dense Semantic Retrieval:** Memory V3 and Unified Search use deterministic token-overlap + confidence + project-boost scoring with zero external embedding model dependency. Adding an optional local embedding index (e.g. `nomic-embed-text` via Ollama or MLX) is a clean next step once live Ollama is verified.
3. **Static HTML Web Research:** `modules/web_research.py` fetches public HTML safely with SSRF protection and reports low-text JS-heavy pages honestly rather than pretending to render SPAs. A Playwright/WebKit adapter can be plugged in behind `fetch_public_webpage` if browser automation is installed.
4. **Email / Calendar / Contacts OAuth Connectors:** No third-party OAuth tokens are stored or faked. Native macOS EventKit/Contacts access via a compiled Swift helper (`creed-mac-helper`) or authorized Google OAuth via macOS Keychain remains a V6.1 milestone.
5. **Host Verification Pending:** Live Ollama inference, live `PySide6` offscreen/Cocoa rendering (12 tabs), macOS Automation/Accessibility TCC prompts, and macOS Vision Swift OCR require execution in your local terminal outside the sandbox.

## 2. Next-Stage Readiness Assessment

- **Ready for daily local use (after `.venv` host check):** Core agent runtime, 6-path routing, 8 reasoning profiles, Projects V2, Memory V3, Workflows V2 (10 templates), Research sessions & claims, Filesystem/Document/Coding/Clipboard operators, Backup/Verify/Restore, and local Extension loading.
- **Requires further engineering before release:** Live EventKit/Email OAuth connectors, MLX local inference backend (`mlx-lm`), and drag-and-drop visual workflow canvas.
