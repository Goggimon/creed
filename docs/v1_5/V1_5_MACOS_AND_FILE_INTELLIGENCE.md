# CREED V1.5 — macOS Control & File Intelligence

**Files:** `modules/file_intelligence.py`, `modules/mac_control.py`

## Authorized Scope & Safety
- **`get_allowed_roots()`**: Defaults to `~/Documents` and `~/Downloads`, overridable via `CREED_ALLOWED_PATHS`.
- **`resolve_authorized_path()`**: Resolves symlinks (`Path.resolve()`) and rejects any path traversal (`../`) or symlink escape outside authorized roots.
- **Overwrite Protection**: `fs_write_file` and `fs_move_file` default to `overwrite=False` and `open_in_vscode=False`.

## Expanded Toolset (18 Tools in `modules/mac_control.py`)
- Added `mac_notify`, `fs_list_dir`, `fs_mkdir` (approval), `fs_move_file` (approval), `fs_rename_file` (approval), `fs_file_info`, `fs_classify_files` (with SHA-256 prefix duplicate detection), plus updated `fs_search_files`, `fs_read_file`, and `fs_write_file`.

## PDF & Document Extraction
- Pure-Python `extract_pdf_text()` decodes `/FlateDecode` streams across pages with `mdls` metadata fallback.
- **Honest Reporting**: Explicitly reports `status="image_only_or_unreadable"` when `/Subtype /Image` is present without extractable text, and `status="empty"` when no extractable text exists—never fabricating OCR output.
