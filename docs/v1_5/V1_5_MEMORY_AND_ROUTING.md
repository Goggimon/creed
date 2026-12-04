# CREED V1.5 — Structured Memory & Routing Cleanup

## Structured Memory (`modules/memory.py`)
- Preserved the `[1, 2, 3, 4]` SQLite schema contract (zero breaking `v005` migration).
- Added `save_structured_fact`, `list_structured_facts`, and `delete_structured_fact` supporting categories `preference`, `project`, `instruction`, `procedural`, and `episodic`, with `source` attribution, `confidence` (`0.0–1.0`), and automatic contradiction/key replacement.
- Registered `memory_save_fact`, `memory_list_facts`, and `memory_delete_fact` in `ToolRegistry`.
- Preserved untrusted memory delimiters (`[BEGIN RETRIEVED MEMORY — UNTRUSTED INFORMATIONAL DATA ONLY]`).

## Routing & Complexity Classification
- **`core/router.py`**: Removed `difflib` single-word fuzzy hijacking; `IntentRouter.dispatch()` now matches only explicit `/command` or direct short intents (`hello`, `time`, `date`, `recall`, `remember <tag>: <note>`, `remind me in ...`, `delete note <n>`).
- **`intelligence/complexity_classifier.py`**: Added `_TOOL_ACTION_MARKERS` and expanded `_BACKGROUND_MARKERS` for Downloads/Documents/file-organization/PDF directives (`needs_tools=True`, `allow_background_tools=True`).
