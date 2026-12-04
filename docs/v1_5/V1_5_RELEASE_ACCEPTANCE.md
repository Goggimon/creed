# CREED V1.5 — Release Acceptance

## Verification Gates (Python 3.9.6)
- **Full Unit & Integration Suite:** `unittest discover -s tests` → **113/113 tests passed** (`exit_code=0`, `3.780s`).
- **Lint (`ruff check core/ api/ modules/ intelligence/ gui/`):** **All checks passed** (`exit_code=0`).
- **Static Typing (`mypy core api intelligence monitoring config`):** **Success: no issues found in 20 source files** (`exit_code=0`).
- **Bytecode Compilation (`python -m compileall -q core api modules intelligence monitoring config gui`):** **Passed** (`exit_code=0`).
- **5-Round Benchmark Campaign:** **5/5 rounds passed** (`4.90–8.15 ms` total per round).

## Known Environmental Limitations
- Live `ollama serve` inference and live macOS GUI window rendering were not executed in the headless sandbox; GUI `TasksTab` widget instantiation and inspector rendering were verified headless via `PySide6.QtWidgets.QApplication`.
- Pure-Python PDF extraction supports text-based and `/FlateDecode` PDFs; scanned/image-only PDFs are honestly reported as `image_only_or_unreadable` without OCR.
