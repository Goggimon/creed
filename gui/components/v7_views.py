"""CREED V7 Dedicated Un-grouped Views — Home, Study Assistant & Planner, Routines, Permissions & MLX.

Each major capability is its own clean top-level tab in the left navigation rail—no cluttered nested tabs.
"""

from __future__ import annotations

import os

from components.input_bar import InputBar
from components.radial_hub import RadialHubWidget
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)


def _page_header(title: str, subtitle: str) -> QWidget:
    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 6)
    lay.setSpacing(2)
    h = QLabel(title)
    h.setObjectName("tab_title")
    s = QLabel(subtitle)
    s.setObjectName("meta_label")
    s.setWordWrap(True)
    lay.addWidget(h)
    lay.addWidget(s)
    return box


class HomeView(QWidget):
    """V7 HOME — Central 7-State Intelligence Core, Command Bar, Status & Student Quick Actions."""

    prompt_submitted = Signal(str)
    voice_clicked = Signal()
    stop_clicked = Signal()
    open_destination = Signal(int)
    open_conversation = Signal(str, str)

    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 16, 24, 16)
        lay.setSpacing(14)

        self.radial_hub = RadialHubWidget(compact=True)
        lay.addWidget(self.radial_hub, 3)

        self.overview_input = InputBar(
            "Ask CREED anything, attach a chapter PDF, or plan your revision...",
            enable_cloud_consent=False,
            enable_attachments=True,
        )
        self.overview_input.submitted.connect(self.prompt_submitted.emit)
        self.overview_input.voice_clicked.connect(self.voice_clicked.emit)
        self.overview_input.stop_clicked.connect(self.stop_clicked.emit)
        lay.addWidget(self.overview_input)

        bottom = QHBoxLayout()
        bottom.setSpacing(14)

        brief_card = QFrame()
        brief_card.setObjectName("panel_card")
        b_lay = QVBoxLayout(brief_card)
        b_lay.setContentsMargins(14, 12, 14, 12)
        b_lay.setSpacing(6)
        bh = QLabel("TODAY'S STATUS & ACTIVITY")
        bh.setObjectName("section_header")
        self.briefing_label = QLabel("Local intelligence ready. Ask a question or open Study to analyze notes.")
        self.briefing_label.setObjectName("meta_label")
        self.briefing_label.setWordWrap(True)
        self.recent_convos_label = QLabel("Recent conversations will appear here.")
        self.recent_convos_label.setObjectName("mono_badge")
        self.recent_convos_label.setWordWrap(True)
        b_lay.addWidget(bh)
        b_lay.addWidget(self.briefing_label)
        b_lay.addWidget(self.recent_convos_label)
        b_lay.addStretch()

        actions_card = QFrame()
        actions_card.setObjectName("panel_card")
        a_lay = QVBoxLayout(actions_card)
        a_lay.setContentsMargins(14, 12, 14, 12)
        a_lay.setSpacing(6)
        ah = QLabel("QUICK ACTIONS")
        ah.setObjectName("section_header")
        a_lay.addWidget(ah)

        shortcuts = [
            ("Summarize a chapter PDF & extract formulas", lambda: self.open_destination.emit(2)),
            ("Plan my revision for the next 3 days", lambda: self.prompt_submitted.emit("Help me plan my revision for the next three days.")),
            ("Open Interactive Feature Guide", lambda: self.open_destination.emit(15)),
            ("Check macOS permissions & MLX status", lambda: self.open_destination.emit(10)),
        ]
        for text, cb in shortcuts:
            btn = QPushButton(text)
            btn.setObjectName("quick_action_chip")
            btn.clicked.connect(cb)
            a_lay.addWidget(btn)

        bottom.addWidget(brief_card, 3)
        bottom.addWidget(actions_card, 2)
        lay.addLayout(bottom, 2)

    def update_summary(self, data: dict):
        model = data.get("model", "local")
        ollama_ok = data.get("ollama_online", False)
        projects = data.get("projects") or []
        activity = data.get("activity") or []
        convos = data.get("conversations") or []

        status_line = (
            f"Active model: {model} ({'Local Online' if ollama_ok else 'Local Offline'})  ·  "
            f"Projects: {len(projects)}"
        )
        self.radial_hub.set_status_detail(status_line)

        if activity:
            latest = activity[0]
            self.briefing_label.setText(
                f"{status_line}\nLatest: [{latest.get('timestamp', '')}] {latest.get('message', '')}"
            )
        else:
            self.briefing_label.setText(status_line)

        if convos:
            titles = [c.get("title", "Session") for c in convos[:3]]
            self.recent_convos_label.setText("Recent chats: " + "  ·  ".join(titles))


class StudyAssistantPanel(QWidget):
    """Dedicated Study Assistant & Revision Planner Tab."""

    analyze_requested = Signal(str)
    revision_sheet_requested = Signal(str)
    plan_requested = Signal(dict)

    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 16, 24, 16)
        lay.setSpacing(12)

        lay.addWidget(
            _page_header(
                "Study Assistant & Planner",
                "Analyze authorized chapter PDFs/notes for grounded definitions & formulas, or build a realistic revision schedule",
            )
        )

        doc_card = QFrame()
        doc_card.setObjectName("panel_card")
        d_lay = QVBoxLayout(doc_card)
        d_lay.setContentsMargins(14, 12, 14, 12)
        d_lay.setSpacing(8)
        dh = QLabel("CHAPTER & DOCUMENT ANALYSIS")
        dh.setObjectName("section_header")
        d_sub = QLabel(
            "Select a PDF, Markdown, or text file from ~/Documents or ~/Downloads. "
            "CREED strictly separates [From Source] extracts from generated practice questions."
        )
        d_sub.setObjectName("meta_label")
        d_sub.setWordWrap(True)

        row = QHBoxLayout()
        self.file_input = QLineEdit()
        self.file_input.setPlaceholderText("Path to study PDF or notes (e.g. ~/Documents/Physics_Ch4.pdf)")
        browse_btn = QPushButton("Choose File...")
        browse_btn.setObjectName("secondary_btn")
        browse_btn.clicked.connect(self._pick_file)
        analyze_btn = QPushButton("Analyze")
        analyze_btn.setObjectName("secondary_btn")
        analyze_btn.clicked.connect(lambda: self._emit_doc("analyze"))
        sheet_btn = QPushButton("Generate Revision Sheet")
        sheet_btn.setObjectName("primary_btn")
        sheet_btn.clicked.connect(lambda: self._emit_doc("sheet"))
        row.addWidget(self.file_input, 1)
        row.addWidget(browse_btn)
        row.addWidget(analyze_btn)
        row.addWidget(sheet_btn)
        d_lay.addWidget(dh)
        d_lay.addWidget(d_sub)
        d_lay.addLayout(row)
        lay.addWidget(doc_card)

        plan_card = QFrame()
        plan_card.setObjectName("panel_card")
        p_lay = QVBoxLayout(plan_card)
        p_lay.setContentsMargins(14, 12, 14, 12)
        p_lay.setSpacing(8)
        ph = QLabel("DEADLINE-AWARE REVISION PLANNER")
        ph.setObjectName("section_header")
        p_row = QHBoxLayout()
        self.chapters_input = QLineEdit()
        self.chapters_input.setPlaceholderText("Chapters (comma-separated, e.g. Electrostatics, Magnetism, Optics)")
        self.days_spin = QSpinBox()
        self.days_spin.setRange(1, 30)
        self.days_spin.setValue(3)
        self.days_spin.setSuffix(" days")
        self.hours_spin = QSpinBox()
        self.hours_spin.setRange(1, 12)
        self.hours_spin.setValue(3)
        self.hours_spin.setSuffix(" h/day")
        plan_btn = QPushButton("Build Plan")
        plan_btn.setObjectName("primary_btn")
        plan_btn.clicked.connect(self._emit_plan)
        p_row.addWidget(self.chapters_input, 1)
        p_row.addWidget(self.days_spin)
        p_row.addWidget(self.hours_spin)
        p_row.addWidget(plan_btn)
        p_lay.addWidget(ph)
        p_lay.addLayout(p_row)
        lay.addWidget(plan_card)

        self.output_area = QTextEdit()
        self.output_area.setReadOnly(True)
        self.output_area.setPlaceholderText(
            "Grounded definitions, extracted formulas, revision sheets, and your day-by-day study schedule will appear here."
        )
        lay.addWidget(self.output_area, 1)

    def _pick_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Study Material",
            os.path.expanduser("~/Documents"),
            "Study Files (*.pdf *.md *.txt *.docx);;All Files (*)",
        )
        if path:
            self.file_input.setText(path)

    def _emit_doc(self, mode: str):
        path = self.file_input.text().strip()
        if not path:
            self.output_area.setPlainText("Choose a study file first so I can read it directly.")
            return
        if mode == "analyze":
            self.analyze_requested.emit(path)
        else:
            self.revision_sheet_requested.emit(path)

    def _emit_plan(self):
        chapters = [c.strip() for c in self.chapters_input.text().split(",") if c.strip()]
        self.plan_requested.emit(
            {
                "chapters": chapters,
                "days_available": self.days_spin.value(),
                "daily_hours": float(self.hours_spin.value()),
            }
        )

    def show_result(self, text: str):
        self.output_area.setPlainText(text)


class RoutinesView(QWidget):
    """Dedicated Plain-English Daily Routines Tab."""

    run_routine_prompt = Signal(str)

    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 16, 24, 16)
        lay.setSpacing(10)

        lay.addWidget(
            _page_header(
                "Daily Routines",
                "Run practical student and productivity automations in one click—no technical setup required",
            )
        )

        routines = [
            (
                "Daily Study Briefing",
                "Summarize today's active tasks, open doubts, and project status.",
                "Prepare my daily study briefing and summarize upcoming tasks.",
            ),
            (
                "Organize Upcoming Tasks",
                "Review open tasks, highlight deadlines, and flag anything overdue or blocked.",
                "Organize my upcoming tasks and tell me what I should focus on first.",
            ),
            (
                "Summarize Selected Documents",
                "Inspect your recent study notes in ~/Documents and produce a concise review.",
                "Help me summarize a document from my Documents folder.",
            ),
            (
                "Weekly Progress Review",
                "Compile completed tasks, resolved doubts, and next week's priorities.",
                "Prepare a weekly progress report based on my tasks and projects.",
            ),
            (
                "Downloads Cleanup Preview",
                "Safely preview how your Downloads folder can be organized without moving files.",
                "Preview organizing my Downloads folder without moving any files.",
            ),
        ]
        for title, desc, prompt in routines:
            card = QFrame()
            card.setObjectName("panel_card")
            row = QHBoxLayout(card)
            row.setContentsMargins(14, 12, 14, 12)
            info = QVBoxLayout()
            t_lbl = QLabel(title)
            t_lbl.setObjectName("card_title")
            d_lbl = QLabel(desc)
            d_lbl.setObjectName("meta_label")
            d_lbl.setWordWrap(True)
            info.addWidget(t_lbl)
            info.addWidget(d_lbl)
            run_btn = QPushButton("Run")
            run_btn.setObjectName("primary_btn")
            run_btn.setFixedWidth(74)
            run_btn.clicked.connect(lambda checked=False, p=prompt: self.run_routine_prompt.emit(p))
            row.addLayout(info, 1)
            row.addWidget(run_btn)
            lay.addWidget(card)
        lay.addStretch()


class PermissionsAndMlxPanel(QWidget):
    """Dedicated macOS Permissions Readiness & Apple Silicon MLX Tab."""

    refresh_requested = Signal()

    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 16, 24, 16)
        lay.setSpacing(10)

        top = QHBoxLayout()
        top.addWidget(
            _page_header(
                "Permissions & Apple Silicon MLX",
                "Check macOS permission readiness and your 16 GB unified memory MLX-LM status",
            )
        )
        top.addStretch()
        ref_btn = QPushButton("Refresh")
        ref_btn.setObjectName("secondary_btn")
        ref_btn.clicked.connect(self.refresh_requested.emit)
        top.addWidget(ref_btn)
        lay.addLayout(top)

        self.mlx_card = QFrame()
        self.mlx_card.setObjectName("panel_card")
        ml = QVBoxLayout(self.mlx_card)
        ml.setContentsMargins(14, 12, 14, 12)
        self.mlx_label = QLabel("Checking Apple Silicon MLX-LM availability and 16 GB memory budget...")
        self.mlx_label.setObjectName("meta_label")
        self.mlx_label.setWordWrap(True)
        ml.addWidget(self.mlx_label)
        lay.addWidget(self.mlx_card)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setObjectName("chat_area")
        self.perm_container = QWidget()
        self.perm_layout = QVBoxLayout(self.perm_container)
        self.perm_layout.setSpacing(8)
        self.perm_layout.addStretch()
        scroll.setWidget(self.perm_container)
        lay.addWidget(scroll, 1)

    def update_mlx(self, data: dict):
        if not data:
            return
        installed = data.get("mlx_lm_installed", False)
        apple_si = data.get("apple_silicon", False)
        budget = data.get("max_memory_gb", 10.0)
        models = data.get("local_models") or []
        state = "Ready" if (apple_si and installed) else "Optional (not installed — Ollama active)"
        self.mlx_label.setText(
            f"Apple Silicon MLX-LM: {state}  ·  16 GB Unified Memory Guard: <= {budget:.1f} GB/model\n"
            f"Cached MLX models found: {len(models)}"
        )

    def update_permissions(self, items: list[dict]):
        while self.perm_layout.count() > 1:
            it = self.perm_layout.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        for p in items or []:
            card = QFrame()
            card.setObjectName("panel_card")
            v = QVBoxLayout(card)
            v.setContentsMargins(14, 10, 14, 10)
            t = QLabel(f"{p.get('title', '')}  —  {str(p.get('status', '')).replace('_', ' ').title()}")
            t.setObjectName("card_title")
            w = QLabel(p.get("why", ""))
            w.setObjectName("meta_label")
            w.setWordWrap(True)
            v.addWidget(t)
            v.addWidget(w)
            self.perm_layout.insertWidget(self.perm_layout.count() - 1, card)
