# gui/components/command_palette.py

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
)

COMMANDS = [
    ("Home  (⌘1) — Central Intelligence Core", "tab", 0),
    ("Chat  (⌘2) — Conversation & File Analysis", "tab", 1),
    ("Study  (⌘3) — PDFs, Formulas & Revision Planner", "tab", 2),
    ("Projects  (⌘4) — Code & Project Inspector", "tab", 3),
    ("Research  (⌘5) — Sources, Claims & Citations", "tab", 4),
    ("Tasks  (⌘6) — Active Tasks & Approvals", "tab", 5),
    ("Routines  (⌘7) — Daily Student Automations", "tab", 6),
    ("Workflows — Custom Multi-Step Chains", "tab", 7),
    ("Models — Ollama & Local Weights", "tab", 8),
    ("Memory — Saved Notes & Chat History", "tab", 9),
    ("Permissions — macOS Permissions & MLX", "tab", 10),
    ("Monitor — Live System Metrics & Notifications", "tab", 11),
    ("Diagnostics — Backend & Routing Telemetry", "tab", 12),
    ("Capabilities — Registered Tools", "tab", 13),
    ("Settings — General, Privacy & Backups", "tab", 14),
    ("Guide — Interactive Feature Guide", "tab", 15),
    ("Action: Create Timestamped Local Backup Now", "action", "backup_now"),
]


class CommandPalette(QDialog):
    """Spotlight-style floating Cmd+K command interface matching CREED V7 Obsidian Telemetry."""

    tab_requested = Signal(int)
    prompt_requested = Signal(str)
    voice_requested = Signal()
    workspace_requested = Signal(str)
    action_requested = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlags(Qt.Popup | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedSize(640, 390)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 12, 16, 20)

        card = QFrame()
        card.setStyleSheet(
            "QFrame { background-color: rgba(16, 18, 22, 248); "
            "border: 1px solid rgba(224, 62, 62, 0.45); border-radius: 12px; }"
        )
        shadow = QGraphicsDropShadowEffect(card)
        shadow.setBlurRadius(30)
        shadow.setOffset(0, 10)
        shadow.setColor(QColor(0, 0, 0, 195))
        card.setGraphicsEffect(shadow)

        lay = QVBoxLayout(card)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(10)

        top_row = QHBoxLayout()
        hdr = QLabel("CREED  ·  QUICK COMMAND")
        hdr.setStyleSheet(
            "color: #F05252; font-family: 'Menlo', monospace; font-size: 10px; font-weight: 700; letter-spacing: 1px; border: none;"
        )
        esc_lbl = QLabel("ESC to close")
        esc_lbl.setStyleSheet(
            "color: #767E8C; font-family: 'Menlo', monospace; font-size: 9.5px; border: none;"
        )
        top_row.addWidget(hdr)
        top_row.addStretch()
        top_row.addWidget(esc_lbl)
        lay.addLayout(top_row)

        input_row = QHBoxLayout()
        input_row.setSpacing(8)
        self.input = QLineEdit()
        self.input.setPlaceholderText("Ask CREED, run a study routine, or jump anywhere...")
        self.input.setStyleSheet(
            "QLineEdit { background: #090A0C; border: 1px solid rgba(255,255,255,0.12); "
            "border-radius: 8px; padding: 10px 14px; font-size: 13.5px; color: #F1F3F5; }"
            "QLineEdit:focus { border: 1px solid #E03E3E; }"
        )
        self.input.textChanged.connect(self._filter)
        self.input.returnPressed.connect(self._execute)

        mic_btn = QPushButton("🎙")
        mic_btn.setFixedSize(40, 40)
        mic_btn.setToolTip("Speak command")
        mic_btn.setStyleSheet(
            "QPushButton { background: rgba(224, 62, 62, 0.14); border: 1px solid rgba(224, 62, 62, 0.45); "
            "border-radius: 20px; font-size: 15px; }"
            "QPushButton:hover { background: rgba(224, 62, 62, 0.28); }"
        )
        mic_btn.clicked.connect(self._trigger_voice)

        input_row.addWidget(self.input, 1)
        input_row.addWidget(mic_btn)
        lay.addLayout(input_row)

        self.list_widget = QListWidget()
        self.list_widget.setStyleSheet(
            "QListWidget { background: #090A0C; border: 1px solid rgba(255,255,255,0.06); "
            "border-radius: 8px; padding: 5px; font-size: 12.5px; }"
            "QListWidget::item { padding: 8px 10px; border-radius: 6px; color: #D5DAE2; }"
            "QListWidget::item:selected { background: rgba(224, 62, 62, 0.20); color: #FFFFFF; }"
        )
        self.list_widget.itemDoubleClicked.connect(lambda _: self._execute())
        lay.addWidget(self.list_widget, 1)

        outer.addWidget(card)
        self._filter("")

    def show_centered(self):
        if self.parent():
            pg = self.parent().geometry()
            self.move(
                pg.x() + (pg.width() - self.width()) // 2,
                pg.y() + 86,
            )
        self.input.clear()
        self._filter("")
        self.show()
        self.input.setFocus()

    def _trigger_voice(self):
        self.close()
        self.voice_requested.emit()

    def _filter(self, text: str):
        q = text.strip().lower()
        self.list_widget.clear()
        if q:
            prompt_item = QListWidgetItem(f'Ask CREED: "{text.strip()}"')
            prompt_item.setData(Qt.UserRole, ("prompt", text.strip()))
            self.list_widget.addItem(prompt_item)
        for label, kind, target in COMMANDS:
            if not q or q in label.lower():
                item = QListWidgetItem(label)
                item.setData(Qt.UserRole, (kind, target))
                self.list_widget.addItem(item)
        if self.list_widget.count() > 0:
            self.list_widget.setCurrentRow(0)

    def _execute(self):
        item = self.list_widget.currentItem()
        if not item:
            txt = self.input.text().strip()
            if txt:
                self.prompt_requested.emit(txt)
            self.close()
            return
        kind, target = item.data(Qt.UserRole)
        self.close()
        if kind == "tab":
            self.tab_requested.emit(int(target))
        elif kind == "prompt":
            self.prompt_requested.emit(str(target))
        elif kind == "workspace":
            self.workspace_requested.emit(str(target))
        elif kind == "action":
            self.action_requested.emit(str(target))
