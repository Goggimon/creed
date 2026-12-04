"""CREED V7 Interactive Feature Guide Tab — Search, Select from Dropdown, View Focused Guide."""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)


@dataclass(frozen=True)
class FeatureGuideEntry:
    id: str
    title: str
    category: str
    tab_index: int
    shortcut: str
    keywords: tuple[str, ...]
    summary: str
    steps: tuple[str, ...]
    examples: tuple[str, ...]
    privacy_note: str


GUIDE_ENTRIES: tuple[FeatureGuideEntry, ...] = (
    FeatureGuideEntry(
        id="home_core",
        title="Home & 7-State Intelligence Core",
        category="Core",
        tab_index=0,
        shortcut="⌘1",
        keywords=("home", "core", "hub", "status", "orb", "states", "start"),
        summary=(
            "Home is CREED's central hub. The animated dot-lattice core changes shape and color "
            "to show whether CREED is Idle, Listening, Thinking, Executing tools, Waiting for Approval, Responding, or in Error."
        ),
        steps=(
            "Type any request directly into the command bar below the core, or click 📎 to attach a PDF/code file.",
            "Watch the core halo: emerald rings mean voice listening, cyan ticks mean active tool execution, and amber brackets mean approval is needed.",
            "Use the Quick Actions strip to jump directly into revision planning, PDF analysis, or permissions.",
        ),
        examples=(
            "Prepare my daily study briefing and summarize upcoming tasks.",
            "Check my macOS permissions readiness.",
        ),
        privacy_note="Runs locally by default; zero data leaves your Mac unless you explicitly opt into cloud for a turn.",
    ),
    FeatureGuideEntry(
        id="chat_files",
        title="Chat & File Attachments",
        category="Core",
        tab_index=1,
        shortcut="⌘2",
        keywords=("chat", "conversation", "attach", "file", "pdf", "stream", "cloud", "consent"),
        summary=(
            "Natural streaming conversation with persistent history, native macOS file attachments, "
            "per-turn cloud privacy control, and inline approval banners for sensitive actions."
        ),
        steps=(
            "Click 📎 to attach a PDF, Markdown note, or code file from ~/Documents or ~/Downloads.",
            "Type your question and press Enter (use Shift+Enter for multiple lines).",
            "Keep 'Cloud Privacy: Local Only' off for private files; toggle it only if you want a single turn sent to cloud.",
            "If CREED asks to write a file or run a command, click Approve or Reject directly in the amber banner.",
        ),
        examples=(
            "Explain the key ideas in this attached chapter and list 5 self-check questions.",
            "Summarize what we discussed earlier in this session.",
        ),
        privacy_note="Private context (memories, local files, chat history) is blocked from cloud unless you enable 1-turn consent.",
    ),
    FeatureGuideEntry(
        id="study_assistant",
        title="Study Assistant (PDFs, Formulas & Revision Sheets)",
        category="Study & Work",
        tab_index=2,
        shortcut="⌘3",
        keywords=("study", "pdf", "chapter", "formula", "definition", "revision", "sheet", "notes", "exam"),
        summary=(
            "Reads authorized study PDFs, Markdown, or text notes and extracts grounded headings, definitions, "
            "and formulas—clearly separating [From Source] facts from generated practice questions."
        ),
        steps=(
            "Open the Study tab and click 'Choose File...' to pick a chapter PDF or note from ~/Documents or ~/Downloads.",
            "Click 'Analyze' for a quick breakdown of headings, definitions, and formulas with line references.",
            "Click 'Generate Revision Sheet' to produce a structured Markdown study sheet with self-check questions.",
        ),
        examples=(
            "Analyze ~/Documents/Physics_Ch4.pdf and extract all formulas and definitions.",
            "Generate a structured revision sheet from my Chemistry notes.",
        ),
        privacy_note="Never fabricates citations or pretends to read scanned image-only PDFs without a text layer.",
    ),
    FeatureGuideEntry(
        id="study_planner",
        title="Deadline-Aware Study Planner",
        category="Study & Work",
        tab_index=2,
        shortcut="⌘3",
        keywords=("plan", "planner", "schedule", "timetable", "revision", "deadline", "days", "hours"),
        summary=(
            "Builds realistic day-by-day revision schedules from your actual chapters, available days, "
            "and daily study hours—warning you automatically if your workload exceeds available time."
        ),
        steps=(
            "In the Study tab, enter your comma-separated chapters in the Revision Planner bar.",
            "Set the number of days available and realistic study hours per day.",
            "Click 'Build Plan' (or ask in Chat) to generate a balanced day-by-day schedule with overflow warnings.",
        ),
        examples=(
            "Plan my revision for Electrostatics, Magnetism, and Optics over 3 days with 3 hours per day.",
            "Help me divide 5 remaining Organic Chemistry chapters before Friday.",
        ),
        privacy_note="CREED never invents a timetable if you haven't shared your chapters or available time.",
    ),
    FeatureGuideEntry(
        id="mistake_checker",
        title="Attempted Solution & Mistake Checker",
        category="Study & Work",
        tab_index=1,
        shortcut="⌘2",
        keywords=("mistake", "attempt", "solution", "check", "sign", "unit", "formula", "math", "physics"),
        summary=(
            "Reviews your attempted Physics, Chemistry, or Math working against an expected answer or formula "
            "to flag sign flips, power-of-10/unit slips, and formula mismatches."
        ),
        steps=(
            "Share the problem statement and your working in Chat.",
            "Include the expected answer or governing formula if you have it.",
            "CREED classifies the slip (sign error, unit conversion, formula mismatch) and suggests the next fix.",
        ),
        examples=(
            "Check my attempted solution: I got a = 5 m/s^2 when expected is -5. Where did I slip?",
            "Review my integration steps and tell me if I missed a constant or sign.",
        ),
        privacy_note="Runs locally with deterministic numeric/formula checks—never guesses an unverified answer key.",
    ),
    FeatureGuideEntry(
        id="projects_code",
        title="Projects & Local Code Assistant",
        category="Study & Work",
        tab_index=3,
        shortcut="⌘4",
        keywords=("project", "code", "git", "python", "repo", "bug", "test", "architecture"),
        summary=(
            "Organizes persistent coding or coursework projects with root directories, dependency analysis, "
            "AST symbol inspection, syntax checking, and read-only git status."
        ),
        steps=(
            "Open the Projects tab, enter a project name, objective, and optional local folder path.",
            "Click 'Switch' to make a project active so CREED scopes context to that project.",
            "Ask CREED in Chat to explain the project architecture, inspect git status, or run tests.",
        ),
        examples=(
            "Summarize the architecture and git status of my active code project.",
            "Check syntax errors in ~/Documents/Apps/creed/modules/study_assistant.py.",
        ),
        privacy_note="File modifications and test commands require explicit approval; existing files are never silently overwritten.",
    ),
    FeatureGuideEntry(
        id="research_sessions",
        title="Research Sessions & Source Citations",
        category="Study & Work",
        tab_index=4,
        shortcut="⌘5",
        keywords=("research", "sources", "citations", "web", "compare", "claims", "contradictions"),
        summary=(
            "Organizes multi-source research sessions with SSRF-guarded public webpage fetching, "
            "saved citations, claim tracking, and contradiction detection."
        ),
        steps=(
            "Open the Research tab and create a new session with a clear title and research question.",
            "Ask CREED to fetch and compare public sources for that topic.",
            "Review verified source claims separately from CREED's synthesis and export notes to Markdown.",
        ),
        examples=(
            "Create a research session comparing top undergraduate ECE programs for Fall 2027.",
            "Compare the sources in my active research session and flag any contradictions.",
        ),
        privacy_note="Blocks private/local IP addresses (SSRF protection) and reports JS-only pages honestly.",
    ),
    FeatureGuideEntry(
        id="tasks_approvals",
        title="Tasks & Inline Approval Gates",
        category="Execution",
        tab_index=5,
        shortcut="⌘6",
        keywords=("task", "tasks", "approval", "approve", "reject", "pause", "resume", "cancel", "dag"),
        summary=(
            "Tracks multi-step background tasks in SQLite with pause, resume, cancel, event timelines, "
            "and cryptographic hash-bound approval gates before any sensitive action runs."
        ),
        steps=(
            "Open the Tasks tab to inspect running, paused, completed, or approval-waiting tasks.",
            "Review any pending approval's exact action and reason before clicking Approve or Reject.",
            "Use Pause, Resume, or Cancel at any time without corrupting local state.",
        ),
        examples=(
            "Show my active tasks and any pending approvals.",
            "Pause my current background task.",
        ),
        privacy_note="Every destructive or external action is paused until you explicitly approve it.",
    ),
    FeatureGuideEntry(
        id="routines",
        title="Daily Routines (Plain-English Automations)",
        category="Execution",
        tab_index=6,
        shortcut="⌘7",
        keywords=("routine", "routines", "automation", "briefing", "daily", "weekly", "downloads"),
        summary=(
            "One-click plain-English routines for everyday student productivity—no JSON or developer syntax required."
        ),
        steps=(
            "Open the Routines tab and browse ready-to-run cards like Daily Study Briefing or Downloads Cleanup Preview.",
            "Click 'Run' on any routine to execute it immediately in Chat with live progress feedback.",
            "Approve any write/move step before CREED modifies files.",
        ),
        examples=(
            "Prepare my daily study briefing.",
            "Preview organizing my Downloads folder without moving any files.",
        ),
        privacy_note="Preview routines are strictly read-only until you explicitly approve applying changes.",
    ),
    FeatureGuideEntry(
        id="workflows",
        title="Advanced Workflows (Custom Multi-Step Chains)",
        category="Execution",
        tab_index=7,
        shortcut="",
        keywords=("workflow", "workflows", "template", "chain", "version", "rollback", "studio"),
        summary=(
            "Power-user workflow studio with 10 built-in executable templates, variable interpolation, "
            "version history, cloning, and rollback."
        ),
        steps=(
            "Open the Workflows tab to browse built-in templates or assemble a custom multi-step chain.",
            "Click 'Run' to execute a workflow, or 'Clone' to customize an existing template safely.",
        ),
        examples=(
            "List my saved automation workflows.",
            "Run the System Health Check workflow.",
        ),
        privacy_note="All workflow steps are checked against CREED's AuthorizationPolicy before execution.",
    ),
    FeatureGuideEntry(
        id="models_mlx",
        title="Local Models (Ollama & Apple Silicon MLX)",
        category="System",
        tab_index=8,
        shortcut="",
        keywords=("model", "models", "ollama", "mlx", "apple silicon", "16gb", "ram", "benchmark", "pull"),
        summary=(
            "Manage local Ollama weights (switch, pull, delete) and inspect optional Apple Silicon MLX-LM "
            "inference with a 16 GB unified memory guard (<= 10.0 GB per model)."
        ),
        steps=(
            "Open the Models tab to view installed Ollama models and switch the active default.",
            "Use qwen2.5:3b for fast chat, qwen2.5:7b for study docs/tools, and qwen2.5-coder:7b for coding.",
            "Check Permissions & MLX to verify Apple Silicon MLX-LM status and 16 GB memory headroom.",
        ),
        examples=(
            "Which local model should I use for coding vs quick study summaries?",
            "Show my installed Ollama models.",
        ),
        privacy_note="Single-model unload policy prevents two heavyweight models from saturating 16 GB unified memory.",
    ),
    FeatureGuideEntry(
        id="memory_history",
        title="Memory & Conversation History",
        category="System",
        tab_index=9,
        shortcut="",
        keywords=("memory", "notes", "remember", "history", "sessions", "conversations", "forget"),
        summary=(
            "Stores enduring preferences, study notes, and past conversation threads locally in SQLite "
            "with consolidation, deduplication, and full user control."
        ),
        steps=(
            "Open the Memory tab to browse, add, or delete saved notes and reopen past chat sessions.",
            "In Chat, say 'Remember that...' to store a preference, or delete any item anytime in Memory.",
        ),
        examples=(
            "Remember that my Physics pre-board is on December 18.",
            "List my saved notes.",
        ),
        privacy_note="All memories live locally in SQLite; you can inspect, export, or delete any entry at any time.",
    ),
    FeatureGuideEntry(
        id="permissions_macos",
        title="macOS Permissions, Keychain & Email/Calendar Drafts",
        category="System",
        tab_index=10,
        shortcut="",
        keywords=("permission", "permissions", "macos", "keychain", "email", "calendar", "draft", "privacy"),
        summary=(
            "Explains why each macOS permission is needed, checks readiness, supports macOS Keychain secret storage, "
            "and prepares approval-gated local .eml email and .ics calendar drafts."
        ),
        steps=(
            "Open the Permissions tab to check Files & Folders, Microphone, Automation, Accessibility, and Notifications.",
            "Ask CREED in Chat to draft an email or calendar event—CREED saves a local draft only after approval.",
        ),
        examples=(
            "Check my macOS permissions readiness.",
            "Draft an email to my professor asking about Lab 3.",
        ),
        privacy_note="Never bypasses macOS TCC and never sends emails or modifies Apple Calendar silently.",
    ),
    FeatureGuideEntry(
        id="settings_backups",
        title="Settings, Voice, Monitor & Backups",
        category="System",
        tab_index=14,
        shortcut="",
        keywords=("settings", "config", "backup", "restore", "voice", "whisper", "tts", "monitor", "diagnostics"),
        summary=(
            "Configure autonomy mode, local-only privacy, voice STT/TTS, reduced motion, "
            "and create verified timestamped backups of your databases and config."
        ),
        steps=(
            "Open Settings to adjust autonomy mode (Assisted / Supervised / Restricted) or voice settings.",
            "Click 'Create Backup' anytime (or via ⌘K) to snapshot creed.db, creed_v4.db, and .env safely.",
            "Use Monitor, Diagnostics, and Capabilities tabs whenever you want live CPU/RAM metrics or tool lists.",
        ),
        examples=(
            "Create a timestamped backup now.",
            "Show live CPU, memory, and disk usage.",
        ),
        privacy_note="Backups run PRAGMA integrity_check and require confirmation + pre-restore safety snapshot before restoring.",
    ),
)


class GuideTab(QWidget):
    """Exceptional interactive Feature Guide: 1) Type about feature -> 2) Select from dropdown -> 3) Focused guide."""

    navigate_to_tab = Signal(int)
    try_prompt_requested = Signal(str)

    def __init__(self):
        super().__init__()
        self._entries: list[FeatureGuideEntry] = list(GUIDE_ENTRIES)
        self._filtered: list[FeatureGuideEntry] = list(GUIDE_ENTRIES)
        self._current: FeatureGuideEntry | None = None

        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 18, 24, 18)
        lay.setSpacing(14)

        # Crisp Header
        hdr_box = QVBoxLayout()
        hdr_box.setSpacing(3)
        kicker = QLabel("INTERACTIVE GUIDE")
        kicker.setObjectName("section_header")
        title = QLabel("Feature Guide")
        title.setObjectName("tab_title")
        subtitle = QLabel("Search what you want to do, pick the matching feature from the dropdown, and view its focused guide.")
        subtitle.setObjectName("meta_label")
        subtitle.setWordWrap(True)
        hdr_box.addWidget(kicker)
        hdr_box.addWidget(title)
        hdr_box.addWidget(subtitle)
        lay.addLayout(hdr_box)

        # Step 1 & Step 2 Selector Bar (Obsidian elevated instrument panel)
        selector_card = QFrame()
        selector_card.setObjectName("guide_selector_card")
        sc_lay = QVBoxLayout(selector_card)
        sc_lay.setContentsMargins(16, 14, 16, 14)
        sc_lay.setSpacing(10)

        step1_lbl = QLabel("1. TYPE ABOUT A FEATURE")
        step1_lbl.setObjectName("section_header")
        self.search_input = QLineEdit()
        self.search_input.setObjectName("guide_search_input")
        self.search_input.setPlaceholderText("Type what you want to learn (e.g. revision sheet, PDF, MLX, approvals, backup, voice)...")
        self.search_input.textChanged.connect(self._on_search_changed)

        step2_row = QHBoxLayout()
        step2_row.setSpacing(10)
        step2_lbl = QLabel("2. SELECT FEATURE")
        step2_lbl.setObjectName("section_header")
        self.match_count_label = QLabel(f"{len(self._entries)} features available")
        self.match_count_label.setObjectName("mono_badge")
        step2_row.addWidget(step2_lbl)
        step2_row.addStretch()
        step2_row.addWidget(self.match_count_label)

        self.feature_combo = QComboBox()
        self.feature_combo.setObjectName("guide_feature_combo")
        self.feature_combo.setMinimumHeight(38)
        self.feature_combo.currentIndexChanged.connect(self._on_feature_selected)

        sc_lay.addWidget(step1_lbl)
        sc_lay.addWidget(self.search_input)
        sc_lay.addLayout(step2_row)
        sc_lay.addWidget(self.feature_combo)
        lay.addWidget(selector_card)

        # Step 3: Focused Feature Guide Surface (only the selected feature is shown!)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setObjectName("chat_area")
        self.detail_container = QWidget()
        self.detail_layout = QVBoxLayout(self.detail_container)
        self.detail_layout.setContentsMargins(0, 2, 0, 8)
        self.detail_layout.setSpacing(12)

        self.detail_card = QFrame()
        self.detail_card.setObjectName("panel_card")
        dc_lay = QVBoxLayout(self.detail_card)
        dc_lay.setContentsMargins(20, 18, 20, 18)
        dc_lay.setSpacing(14)

        # Top row: Category pill + Title + Shortcut + Open Tab button
        top_row = QHBoxLayout()
        top_row.setSpacing(10)
        title_col = QVBoxLayout()
        title_col.setSpacing(3)
        self.cat_badge = QLabel("")
        self.cat_badge.setObjectName("accent_label")
        self.feature_title_label = QLabel("Select a feature above")
        self.feature_title_label.setObjectName("tab_title")
        self.feature_title_label.setWordWrap(True)
        title_col.addWidget(self.cat_badge)
        title_col.addWidget(self.feature_title_label)

        self.open_tab_btn = QPushButton("Open Feature →")
        self.open_tab_btn.setObjectName("primary_btn")
        self.open_tab_btn.clicked.connect(self._open_current_tab)
        top_row.addLayout(title_col, 1)
        top_row.addWidget(self.open_tab_btn, 0, Qt.AlignTop)
        dc_lay.addLayout(top_row)

        # Summary
        self.summary_label = QLabel("")
        self.summary_label.setObjectName("msg_body")
        self.summary_label.setWordWrap(True)
        dc_lay.addWidget(self.summary_label)

        # How to Use
        how_hdr = QLabel("HOW TO USE IT")
        how_hdr.setObjectName("section_header")
        self.steps_label = QLabel("")
        self.steps_label.setObjectName("msg_body")
        self.steps_label.setWordWrap(True)
        dc_lay.addWidget(how_hdr)
        dc_lay.addWidget(self.steps_label)

        # Try an Example (clickable prompt chips)
        ex_hdr = QLabel("TRY AN EXAMPLE")
        ex_hdr.setObjectName("section_header")
        dc_lay.addWidget(ex_hdr)
        self.examples_layout = QVBoxLayout()
        self.examples_layout.setSpacing(6)
        dc_lay.addLayout(self.examples_layout)

        # Privacy / Permissions Footer
        self.privacy_box = QFrame()
        self.privacy_box.setObjectName("guide_privacy_box")
        pb_lay = QVBoxLayout(self.privacy_box)
        pb_lay.setContentsMargins(12, 10, 12, 10)
        pb_lay.setSpacing(2)
        pb_hdr = QLabel("PRIVACY & PERMISSIONS")
        pb_hdr.setObjectName("section_header")
        self.privacy_label = QLabel("")
        self.privacy_label.setObjectName("meta_label")
        self.privacy_label.setWordWrap(True)
        pb_lay.addWidget(pb_hdr)
        pb_lay.addWidget(self.privacy_label)
        dc_lay.addWidget(self.privacy_box)

        self.detail_layout.addWidget(self.detail_card)
        self.detail_layout.addStretch()
        scroll.setWidget(self.detail_container)
        lay.addWidget(scroll, 1)

        self._populate_dropdown(self._entries)

    def _populate_dropdown(self, entries: list[FeatureGuideEntry]):
        self._filtered = list(entries)
        self.feature_combo.blockSignals(True)
        self.feature_combo.clear()
        self.feature_combo.addItem("Choose a feature from the list...", None)
        for e in self._filtered:
            sc = f"  ({e.shortcut})" if e.shortcut else ""
            self.feature_combo.addItem(f"[{e.category}]  {e.title}{sc}", e.id)
        self.feature_combo.blockSignals(False)

        count = len(self._filtered)
        self.match_count_label.setText(
            f"{count} matching feature{'s' if count != 1 else ''}" if self.search_input.text().strip() else f"{count} features available"
        )

        if count == 1:
            self.feature_combo.setCurrentIndex(1)
            self._render_entry(self._filtered[0])
        elif count > 0 and self._current in self._filtered:
            idx = self._filtered.index(self._current) + 1
            self.feature_combo.setCurrentIndex(idx)
            self._render_entry(self._current)
        elif count > 0:
            self.feature_combo.setCurrentIndex(1)
            self._render_entry(self._filtered[0])
        else:
            self._render_empty()

    def _on_search_changed(self, text: str):
        q = (text or "").strip().lower()
        if not q:
            self._populate_dropdown(self._entries)
            return
        tokens = [t for t in q.split() if t]
        matched = []
        for e in self._entries:
            hay = " ".join([e.title, e.category, e.summary, " ".join(e.keywords)]).lower()
            if all(tok in hay for tok in tokens):
                matched.append(e)
        self._populate_dropdown(matched)

    def _on_feature_selected(self, idx: int):
        if idx <= 0:
            return
        fid = self.feature_combo.itemData(idx)
        for e in self._filtered:
            if e.id == fid:
                self._render_entry(e)
                return

    def _clear_examples(self):
        while self.examples_layout.count():
            it = self.examples_layout.takeAt(0)
            if it.widget():
                it.widget().deleteLater()

    def _render_empty(self):
        self._current = None
        self.cat_badge.setText("NO MATCH")
        self.feature_title_label.setText("No matching feature found")
        self.summary_label.setText("Try broader keywords like 'study', 'PDF', 'plan', 'models', 'backup', or 'permissions'.")
        self.steps_label.setText("")
        self.privacy_label.setText("")
        self.open_tab_btn.hide()
        self.privacy_box.hide()
        self._clear_examples()

    def _render_entry(self, entry: FeatureGuideEntry):
        self._current = entry
        sc = f"  ·  Shortcut {entry.shortcut}" if entry.shortcut else ""
        self.cat_badge.setText(f"{entry.category.upper()}{sc}")
        self.feature_title_label.setText(entry.title)
        self.summary_label.setText(entry.summary)
        self.steps_label.setText("\n".join(f"{i}. {s}" for i, s in enumerate(entry.steps, start=1)))
        self.privacy_label.setText(entry.privacy_note)
        self.open_tab_btn.show()
        self.privacy_box.show()

        self._clear_examples()
        for ex in entry.examples:
            btn = QPushButton(f'Try: "{ex}"')
            btn.setObjectName("quick_action_chip")
            btn.clicked.connect(lambda checked=False, p=ex: self.try_prompt_requested.emit(p))
            self.examples_layout.addWidget(btn)

    def _open_current_tab(self):
        if self._current is not None:
            self.navigate_to_tab.emit(self._current.tab_index)
