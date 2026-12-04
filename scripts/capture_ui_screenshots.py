"""Capture offscreen PNG screenshots of all 5 CREED V7 screens at desktop & compact sizes.

Run locally with:
    .venv/bin/python scripts/capture_ui_screenshots.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parent.parent
GUI_DIR = REPO_ROOT / "gui"
for p in (str(REPO_ROOT), str(GUI_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)


def main() -> int:
    from main_window import MacGlobalHotkey, MainWindow, WebSocketWorker
    from PySide6.QtWidgets import QApplication

    out_dir = REPO_ROOT / "docs" / "V7" / "screenshots"
    out_dir.mkdir(parents=True, exist_ok=True)

    app = QApplication.instance() or QApplication([])
    with patch.object(WebSocketWorker, "start", return_value=None), patch.object(
        MacGlobalHotkey, "start", return_value=None
    ):
        win = MainWindow()

    win._reduced_motion = True
    screens = ["home", "chat", "workspace", "automations", "settings"]
    sizes = [("1280x820", 1280, 820), ("1040x660", 1040, 660)]

    for size_lbl, w, h in sizes:
        win.resize(w, h)
        for idx, name in enumerate(screens):
            win.switch_tab(idx)
            app.processEvents()
            pix = win.grab()
            dest = out_dir / f"v7_{name}_{size_lbl}.png"
            pix.save(str(dest))
            print(f"Saved {dest}")

    win.close()
    app.processEvents()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
