# CREED V7 — Technical Debt & Known Limitations

## 1. Known Functional Limitations
1. **MLX Tool Calling:** `MLXProvider` (`core/mlx_provider.py`) supports local Apple Silicon text/reasoning inference with a 16 GB unified memory guard (`<= 10.0 GB`), while Ollama remains the default for strict JSON tool calling.
2. **Scanned / Image-Only PDFs:** `StudyAssistant` extracts text cleanly from text-selectable PDFs, Markdown, and text files, and honestly reports `unreadable` on empty/image-only files rather than fabricating citations.
3. **Static HTML Web Research:** `modules/web_research.py` fetches public HTML safely with SSRF protection; JavaScript-heavy single-page apps are not rendered via a headless browser.
4. **Email & Calendar Scope:** V7 prepares approval-gated local `.eml` email drafts and `.ics` calendar event drafts and reads Apple Calendar via AppleScript when Automation permission is granted. Full OAuth Gmail/Google Calendar sync is deferred to avoid storing OAuth tokens or paid API dependencies without explicit setup.
5. **Dark-First Appearance:** V7 ships with the selected **Obsidian Telemetry** dark design system; a light-mode QSS variant (`Porcelain Studio`) is documented as a future option.

## 2. Remaining Technical Debt
1. **Dual SQLite Databases (`creed.db` vs `data/creed_v4.db`):** Kept intentionally separate to preserve 100% compatibility with V1–V4 schema migration tests; both are backed up and integrity-checked together by `BackupManager`.
2. **Legacy Sub-Tab Internals:** Secondary sub-tabs (`ProjectsTab`, `WorkflowStudioTab`, `ActivityMonitorTab`) still use their V4 internal card layouts inside V7's unified shell; refactoring them to match V7's spacing tokens identically is a clean follow-up.
3. **Dormant V1 Modules:** `modules/jee_tutor.py`, `gui/components/jee_tab.py`, and `gui/components/vspotify_tab.py` remain unused in the repository for archival reference and can be safely removed in a future cleanup PR once confirmed unneeded.
4. **Local `.venv` & Live Host Checks:** Sandbox execution cannot run `.venv/bin/python` or connect to `127.0.0.1:11434`, so final live verification requires running `.venv/bin/python scripts/verify_creed.py` on macOS.
