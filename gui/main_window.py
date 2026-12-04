# gui/main_window.py

import os
import re
import sys
from datetime import datetime

import httpx
from components.chat_view import ChatView
from components.command_palette import CommandPalette
from components.global_hotkey import MacGlobalHotkey
from components.guide_tab import GuideTab
from components.input_bar import InputBar
from components.radial_hub import CORE_STATE_THEMES
from components.tabs import (
    MemoryTab,
    ModelsTab,
    SettingsTab,
    SystemsTab,
    ToolsTab,
)
from components.tasks_tab import TasksTab
from components.v4_tabs import (
    ActivityMonitorTab,
    ProjectsTab,
    ResearchTab,
    WorkflowStudioTab,
)
from components.v7_views import (
    HomeView,
    PermissionsAndMlxPanel,
    RoutinesView,
    StudyAssistantPanel,
)
from PySide6.QtCore import (
    QEasingCurve,
    QPoint,
    QPropertyAnimation,
    QRect,
    Qt,
    QThread,
    QTimer,
    Signal,
)
from PySide6.QtGui import (
    QAction,
    QColor,
    QKeySequence,
    QPainter,
    QPixmap,
    QRadialGradient,
    QShortcut,
)
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)
from worker import WebSocketWorker


class SpatialCanvasFrame(QFrame):
    """Cached matte obsidian backdrop for CREED V7 Obsidian Telemetry."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._bg_cache = None
        self._bg_size = (0, 0)

    def _build_bg(self, w: int, h: int) -> QPixmap:
        pix = QPixmap(w, h)
        pix.fill(QColor("#090A0C"))
        p = QPainter()
        if not p.begin(pix):
            return pix
        try:
            g1 = QRadialGradient(w * 0.5, h * 0.22, max(w, h) * 0.55)
            g1.setColorAt(0.0, QColor(224, 62, 62, 10))
            g1.setColorAt(1.0, QColor(9, 10, 12, 0))
            p.fillRect(0, 0, w, h, g1)
        finally:
            p.end()
        return pix

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter()
        if not painter.begin(self):
            return
        try:
            w, h = self.width(), self.height()
            if self._bg_cache is None or self._bg_size != (w, h):
                self._bg_cache = self._build_bg(w, h)
                self._bg_size = (w, h)
            painter.drawPixmap(0, 0, self._bg_cache)
        finally:
            painter.end()


class ConnectionOverlay(QFrame):
    """Translucent overlay displayed when backend connection is lost."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("connection_overlay")
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignCenter)

        card = QFrame()
        card.setObjectName("connection_overlay_card")
        card_lay = QVBoxLayout(card)
        card_lay.setContentsMargins(28, 18, 28, 18)
        card_lay.setSpacing(6)

        title = QLabel("RECONNECTING TO CREED")
        title.setObjectName("connection_overlay_title")
        title.setAlignment(Qt.AlignCenter)

        sub = QLabel("Waiting for local CREED service on localhost:8000")
        sub.setObjectName("meta_label")
        sub.setAlignment(Qt.AlignCenter)

        card_lay.addWidget(title)
        card_lay.addWidget(sub)
        layout.addWidget(card)
        self.hide()


_SHARED_HTTP_CLIENT = None


def _get_shared_http_client() -> httpx.Client:
    global _SHARED_HTTP_CLIENT
    if _SHARED_HTTP_CLIENT is None or getattr(_SHARED_HTTP_CLIENT, "is_closed", False):
        limits_cls = getattr(httpx, "Limits", None)
        kwargs = {"timeout": 10.0}
        if limits_cls is not None:
            kwargs["limits"] = limits_cls(max_connections=10, max_keepalive_connections=5)
        _SHARED_HTTP_CLIENT = httpx.Client(**kwargs)
    return _SHARED_HTTP_CLIENT


class ApiWorker(QThread):
    response_ready = Signal(str, dict)
    api_error = Signal(str, str)

    def __init__(self, method="GET", path="/api/snapshot", payload=None, tag="snapshot"):
        super().__init__()
        self.method = method
        self.path = path
        self.payload = payload
        self.tag = tag

    def run(self):
        base = "http://localhost:8000"
        try:
            client = _get_shared_http_client()
            resp = client.request(self.method, f"{base}{self.path}", json=self.payload)
            if resp.status_code >= 400:
                detail = ""
                try:
                    detail = resp.json().get("detail", "")
                except Exception:
                    detail = resp.text[:200]
                raise RuntimeError(f"HTTP {resp.status_code}: {detail or resp.reason_phrase}")
            data = resp.json()
            self.response_ready.emit(self.tag, data)
            if self.tag not in (
                "snapshot",
                "load_convo",
                "tasks_list",
                "task_detail",
                "task_events",
                "task_events_more",
                "approvals_list",
                "task_mutate",
                "study_result",
                "permissions_info",
                "mlx_info",
            ):
                snap = client.get(f"{base}/api/snapshot")
                snap.raise_for_status()
                self.response_ready.emit("snapshot", snap.json())
        except Exception as e:
            self.api_error.emit(self.tag, str(e))


def scale_qss_fonts(qss: str, scale: float) -> str:
    """Adapt all font-size declarations in QSS smoothly for narrow or wide window resolutions."""
    clamped = max(0.80, min(1.20, float(scale)))

    def _repl(match: re.Match) -> str:
        val = float(match.group(1))
        unit = match.group(2)
        scaled = max(8.5, round(val * clamped, 1))
        return f"font-size: {scaled}{unit}"

    return re.sub(r"font-size:\s*([0-9]+(?:\.[0-9]+)?)(px|pt)", _repl, qss)


class MainWindow(QMainWindow):
    """CREED V7 — Un-grouped Dedicated Tabs, Adaptive Typography, Borderless Fullscreen & Interactive Guide."""

    def __init__(self):
        super().__init__()

        self.setWindowFlags(Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)

        self.resize(1280, 820)
        self.setMinimumSize(820, 560)

        self._old_pos = None
        self._is_borderless_fullscreen = False
        self._normal_geometry: QRect | None = None
        self._base_qss = ""
        self._current_font_scale = 1.0
        self.current_ai_bubble = None
        self._active_api_workers = []
        self._snapshot_in_flight = False
        self._uptime_seconds = 0
        self._is_connected = False
        self._history_loaded = False
        self._current_session_id = "default"
        self._active_chat_target = "default"
        self._active_workspace = "General"
        self._reduced_motion = False
        self._shutting_down = False
        self._pending_inline_approval_id = ""

        self._resize_debounce = QTimer(self)
        self._resize_debounce.setSingleShot(True)
        self._resize_debounce.setInterval(55)
        self._resize_debounce.timeout.connect(self._apply_adaptive_layout)

        self.init_ui()
        self._init_native_menubar()
        self.apply_styles()

        self.ws_worker = WebSocketWorker()
        self.ws_worker.status_received.connect(self.on_status_changed)
        self.ws_worker.token_received.connect(self.append_token)
        self.ws_worker.done_received.connect(self.on_response_done)
        self.ws_worker.user_transcription_received.connect(self.handle_transcription)
        self.ws_worker.error_received.connect(self.on_error)
        self.ws_worker.connected_signal.connect(self.on_connected)
        self.ws_worker.disconnected_signal.connect(self.on_disconnected)
        self.ws_worker.task_update_received.connect(self.on_task_update)
        self.ws_worker.route_update_received.connect(self.on_route_update)
        self.ws_worker.approval_required_received.connect(self.on_approval_required)
        self.ws_worker.start()

        self._clock_timer = QTimer(self)
        self._clock_timer.setInterval(1000)
        self._clock_timer.timeout.connect(self._update_clock)
        self._clock_timer.start()
        self._update_clock()

        self._snapshot_timer = QTimer(self)
        self._snapshot_timer.setInterval(8000)
        self._snapshot_timer.timeout.connect(self.fetch_snapshot)
        self._snapshot_timer.start()

        self.global_hotkey = MacGlobalHotkey(self)
        self.global_hotkey.triggered.connect(self.summon_spotlight)
        self.global_hotkey.start()

    def _init_native_menubar(self):
        bar = self.menuBar()
        creed_menu = bar.addMenu("CREED")
        nav_menu = bar.addMenu("Navigate")

        act_cmd = QAction("Quick Command", self)
        act_cmd.setShortcut(QKeySequence("Ctrl+K"))
        act_cmd.triggered.connect(self.open_command_palette)
        creed_menu.addAction(act_cmd)

        act_new = QAction("New Conversation", self)
        act_new.setShortcut(QKeySequence("Ctrl+N"))
        act_new.triggered.connect(self.create_new_conversation)
        creed_menu.addAction(act_new)

        act_fs = QAction("Toggle Borderless Fullscreen", self)
        act_fs.triggered.connect(self.toggle_fullscreen)
        creed_menu.addAction(act_fs)

        for idx, name in enumerate(("Home", "Chat", "Study", "Projects", "Research", "Tasks", "Routines", "Guide")):
            target = 15 if name == "Guide" else idx
            a = QAction(name, self)
            if idx < 7:
                a.setShortcut(QKeySequence(f"Ctrl+{idx + 1}"))
            a.triggered.connect(lambda checked=False, i=target: self.switch_tab(i))
            nav_menu.addAction(a)

    def init_ui(self):
        self.central = QWidget()
        self.central.setObjectName("central_widget")
        self.setCentralWidget(self.central)

        root_layout = QVBoxLayout(self.central)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # 1. Clean Top Bar (Double-click toggles borderless fullscreen)
        self.title_bar = QFrame()
        self.title_bar.setFixedHeight(44)
        self.title_bar.setObjectName("top_telemetry_bar")
        title_layout = QHBoxLayout(self.title_bar)
        title_layout.setContentsMargins(14, 0, 14, 0)
        title_layout.setSpacing(12)

        self.min_btn = QPushButton("—")
        self.max_btn = QPushButton("▢")
        self.close_btn = QPushButton("✕")
        for btn in (self.min_btn, self.max_btn, self.close_btn):
            btn.setObjectName("win_btn")
            btn.setFixedSize(24, 20)
        self.max_btn.setToolTip("Toggle borderless fullscreen")

        self.title_label = QLabel("CREED")
        self.title_label.setObjectName("brand_title")
        self.version_label = QLabel("V7")
        self.version_label.setObjectName("mono_badge")

        self.top_status_pill = QLabel("● CONNECTING")
        self.top_status_pill.setObjectName("mono_badge")

        self.top_model_label = QLabel("Local Model: --")
        self.top_model_label.setObjectName("mono_badge")

        self.cmd_btn = QPushButton("⌘K  Quick Command")
        self.cmd_btn.setObjectName("cmd_btn")
        self.cmd_btn.clicked.connect(self.open_command_palette)
        self._cmd_shortcut = QShortcut(QKeySequence("Ctrl+K"), self)
        self._cmd_shortcut.activated.connect(self.open_command_palette)

        self.command_palette = CommandPalette(self)
        self.command_palette.tab_requested.connect(self.switch_tab)
        self.command_palette.prompt_requested.connect(self.handle_overview_send)
        self.command_palette.voice_requested.connect(self.handle_voice_toggle)
        self.command_palette.workspace_requested.connect(self.set_workspace)
        self.command_palette.action_requested.connect(self._handle_palette_action)

        self.clock_label = QLabel("")
        self.clock_label.setObjectName("mono_badge")

        if sys.platform == "darwin":
            title_layout.addWidget(self.close_btn)
            title_layout.addWidget(self.min_btn)
            title_layout.addWidget(self.max_btn)
            title_layout.addSpacing(8)
        title_layout.addWidget(self.title_label)
        title_layout.addWidget(self.version_label)
        title_layout.addWidget(self.top_status_pill)
        title_layout.addStretch()
        title_layout.addWidget(self.top_model_label)
        title_layout.addWidget(self.cmd_btn)
        title_layout.addWidget(self.clock_label)
        if sys.platform != "darwin":
            title_layout.addWidget(self.min_btn)
            title_layout.addWidget(self.max_btn)
            title_layout.addWidget(self.close_btn)

        root_layout.addWidget(self.title_bar)

        # 2. Body: Scrollable Un-grouped Left Navigation Rail + Dedicated Main Canvas
        body_row = QHBoxLayout()
        body_row.setContentsMargins(0, 0, 0, 0)
        body_row.setSpacing(0)

        self.left_rail = QFrame()
        self.left_rail.setObjectName("left_nav_rail")
        self.left_rail.setFixedWidth(196)
        rail_outer = QVBoxLayout(self.left_rail)
        rail_outer.setContentsMargins(8, 10, 8, 10)
        rail_outer.setSpacing(8)

        rail_scroll = QScrollArea()
        rail_scroll.setWidgetResizable(True)
        rail_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        rail_scroll.setObjectName("chat_area")
        rail_inner = QWidget()
        rail_lay = QVBoxLayout(rail_inner)
        rail_lay.setContentsMargins(2, 2, 2, 4)
        rail_lay.setSpacing(2)

        self.nav_buttons: list[QPushButton] = []
        self._nav_shortcuts = []

        # Every single feature gets its own dedicated top-level tab (no nested tab grouping!)
        nav_spec = [
            ("CORE", [
                ("◉  Home", 0, "Ctrl+1"),
                ("◎  Chat", 1, "Ctrl+2"),
            ]),
            ("STUDY & WORK", [
                ("◈  Study", 2, "Ctrl+3"),
                ("◫  Projects", 3, "Ctrl+4"),
                ("◎  Research", 4, "Ctrl+5"),
            ]),
            ("EXECUTION", [
                ("▤  Tasks", 5, "Ctrl+6"),
                ("⚡  Routines", 6, "Ctrl+7"),
                ("⇶  Workflows", 7, ""),
            ]),
            ("SYSTEM", [
                ("◈  Models", 8, ""),
                ("◪  Memory", 9, ""),
                ("◉  Permissions", 10, ""),
                ("▣  Monitor", 11, ""),
                ("▤  Diagnostics", 12, ""),
                ("◫  Capabilities", 13, ""),
                ("⚙  Settings", 14, ""),
            ]),
            ("HELP", [
                ("?  Guide", 15, ""),
            ]),
        ]

        for sec_idx, (section_name, items) in enumerate(nav_spec):
            if sec_idx > 0:
                rail_lay.addSpacing(6)
            sh = QLabel(section_name)
            sh.setObjectName("section_header")
            sh.setContentsMargins(8, 2, 4, 2)
            rail_lay.addWidget(sh)
            for label, idx, sc in items:
                btn = QPushButton(label)
                btn.setObjectName("rail_nav_btn")
                btn.setProperty("active", "true" if idx == 0 else "false")
                btn.clicked.connect(lambda checked=False, i=idx: self.switch_tab(i))
                rail_lay.addWidget(btn)
                self.nav_buttons.append(btn)
                if sc:
                    shortcut = QShortcut(QKeySequence(sc), self)
                    shortcut.activated.connect(lambda i=idx: self.switch_tab(i))
                    self._nav_shortcuts.append(shortcut)

        rail_lay.addStretch()
        rail_scroll.setWidget(rail_inner)
        rail_outer.addWidget(rail_scroll, 1)

        # Inference status footer in left rail
        self.rail_footer = QFrame()
        self.rail_footer.setObjectName("panel_card")
        rf_lay = QVBoxLayout(self.rail_footer)
        rf_lay.setContentsMargins(10, 8, 10, 8)
        rf_lay.setSpacing(2)
        rf_hdr = QLabel("INFERENCE")
        rf_hdr.setObjectName("section_header")
        self.rail_model_label = QLabel("Local · Starting")
        self.rail_model_label.setObjectName("mono_badge")
        self.rail_model_label.setWordWrap(True)
        self.conv_uptime_meta = QLabel("Session: 00:00:00")
        self.conv_uptime_meta.setObjectName("mono_badge")
        rf_lay.addWidget(rf_hdr)
        rf_lay.addWidget(self.rail_model_label)
        rf_lay.addWidget(self.conv_uptime_meta)
        rail_outer.addWidget(self.rail_footer)

        body_row.addWidget(self.left_rail)

        # Main Canvas Stack (16 Dedicated Un-grouped Tabs)
        self.workspace_frame = SpatialCanvasFrame()
        self.workspace_frame.setObjectName("workspace_frame")
        ws_layout = QVBoxLayout(self.workspace_frame)
        ws_layout.setContentsMargins(0, 0, 0, 0)

        self.stack = QStackedWidget()
        ws_layout.addWidget(self.stack)
        self.connection_overlay = ConnectionOverlay(self.workspace_frame)
        body_row.addWidget(self.workspace_frame, 1)
        root_layout.addLayout(body_row, 1)

        # Tab 0: Home
        self.home_view = HomeView()
        self.radial_hub = self.home_view.radial_hub
        self.overview_input = self.home_view.overview_input
        self.home_view.prompt_submitted.connect(self.handle_overview_send)
        self.home_view.voice_clicked.connect(self.handle_voice_toggle)
        self.home_view.stop_clicked.connect(self.stop_generation)
        self.home_view.open_destination.connect(self.switch_tab)

        # Tab 1: Chat
        conv_page = QWidget()
        conv_root = QHBoxLayout(conv_page)
        conv_root.setContentsMargins(20, 14, 20, 14)
        conv_root.setSpacing(16)

        conv_main = QWidget()
        cm_lay = QVBoxLayout(conv_main)
        cm_lay.setContentsMargins(0, 0, 0, 0)
        cm_lay.setSpacing(10)

        chat_hdr = QHBoxLayout()
        self.conv_title_label = QLabel("Conversation")
        self.conv_title_label.setObjectName("tab_title")
        self.route_summary_label = QLabel("Local · Auto")
        self.route_summary_label.setObjectName("mono_badge")
        # Telemetry labels kept in sync for diagnostics & routing-sync tests
        self.route_provider_label = QLabel("Provider: --")
        self.route_model_label = QLabel("Model: --")
        self.route_tier_label = QLabel("Tier: --")
        self.route_reason_label = QLabel("Reason: --")
        self.route_privacy_label = QLabel("Privacy: --")
        self.route_consent_label = QLabel("Cloud Consent: OFF")
        self.route_fallback_label = QLabel("Fallback: NONE")

        new_chat_btn = QPushButton("+ New Chat")
        new_chat_btn.setObjectName("secondary_btn")
        new_chat_btn.clicked.connect(self.create_new_conversation)
        history_btn = QPushButton("History")
        history_btn.setObjectName("secondary_btn")
        history_btn.clicked.connect(lambda: self.switch_tab(9))
        chat_hdr.addWidget(self.conv_title_label)
        chat_hdr.addSpacing(10)
        chat_hdr.addWidget(self.route_summary_label)
        chat_hdr.addStretch()
        chat_hdr.addWidget(history_btn)
        chat_hdr.addWidget(new_chat_btn)
        cm_lay.addLayout(chat_hdr)

        self.chat_view = ChatView()

        self.inline_approval_banner = QFrame()
        self.inline_approval_banner.setObjectName("approval_banner")
        ap_lay = QHBoxLayout(self.inline_approval_banner)
        ap_lay.setContentsMargins(14, 10, 14, 10)
        ap_lay.setSpacing(10)
        self.inline_approval_label = QLabel("APPROVAL REQUIRED")
        self.inline_approval_label.setStyleSheet(
            "color: #FBBF24; font-family: 'SF Mono', 'Menlo', monospace; font-size: 11px; font-weight: 700;"
        )
        self.inline_approval_label.setWordWrap(True)
        self.inline_approve_btn = QPushButton("Approve")
        self.inline_approve_btn.setObjectName("primary_btn")
        self.inline_approve_btn.clicked.connect(lambda: self._resolve_inline_approval("approve"))
        self.inline_reject_btn = QPushButton("Reject")
        self.inline_reject_btn.setObjectName("secondary_btn")
        self.inline_reject_btn.clicked.connect(lambda: self._resolve_inline_approval("reject"))
        ap_lay.addWidget(self.inline_approval_label, 1)
        ap_lay.addWidget(self.inline_approve_btn)
        ap_lay.addWidget(self.inline_reject_btn)
        self.inline_approval_banner.hide()

        self.input_bar = InputBar(
            "Message CREED... (Shift+Enter for newline, or attach a file)",
            enable_cloud_consent=True,
            enable_attachments=True,
        )
        self.input_bar.submitted.connect(self.handle_send)
        self.input_bar.stop_clicked.connect(self.stop_generation)
        self.input_bar.voice_clicked.connect(self.handle_voice_toggle)
        cm_lay.addWidget(self.chat_view, 1)
        cm_lay.addWidget(self.inline_approval_banner)
        cm_lay.addWidget(self.input_bar)
        conv_root.addWidget(conv_main, 1)

        # Tab 2: Study Assistant & Planner
        self.study_tab = StudyAssistantPanel()
        self.study_tab.analyze_requested.connect(
            lambda p: self._run_api("POST", "/api/study/analyze", {"path": p}, tag="study_result")
        )
        self.study_tab.revision_sheet_requested.connect(
            lambda p: self._run_api("POST", "/api/study/revision-sheet", {"path": p}, tag="study_result")
        )
        self.study_tab.plan_requested.connect(
            lambda payload: self._run_api("POST", "/api/study/plan", payload, tag="study_result")
        )

        # Tab 3: Projects
        self.projects_tab = ProjectsTab()
        self.projects_tab.create_project_requested.connect(lambda p: self._run_api("POST", "/api/projects", p, tag="mutate"))
        self.projects_tab.switch_project_requested.connect(lambda pid: self._run_api("POST", f"/api/projects/{pid}/switch", tag="mutate"))
        self.projects_tab.delete_project_requested.connect(lambda pid: self._run_api("DELETE", f"/api/projects/{pid}", tag="mutate"))
        self.projects_tab.refresh_requested.connect(self.fetch_snapshot)

        # Tab 4: Research
        self.research_tab = ResearchTab()
        self.research_tab.create_session_requested.connect(lambda p: self._run_api("POST", "/api/research/sessions", p, tag="mutate"))
        self.research_tab.refresh_requested.connect(self.fetch_snapshot)

        # Tab 5: Tasks & Approvals
        self.tasks_tab = TasksTab()
        self.tasks_tab.refresh_tasks_requested.connect(self.fetch_tasks)
        self.tasks_tab.select_task_requested.connect(self.fetch_task_detail_and_events)
        self.tasks_tab.load_more_events_requested.connect(self.fetch_more_task_events)
        self.tasks_tab.pause_task_requested.connect(self.pause_task)
        self.tasks_tab.resume_task_requested.connect(self.resume_task)
        self.tasks_tab.cancel_task_requested.connect(self.cancel_task)
        self.tasks_tab.refresh_approvals_requested.connect(self.fetch_approvals)
        self.tasks_tab.resolve_approval_requested.connect(self.resolve_approval)
        self.tasks_tab.create_task_requested.connect(self.handle_create_task_from_tab)

        self.automation_tab = self.tasks_tab.workflows_tab
        self.automation_tab.run_workflow_requested.connect(self.run_workflow)
        self.automation_tab.create_workflow_requested.connect(self.create_workflow)
        self.automation_tab.delete_workflow_requested.connect(self.delete_workflow)

        # Tab 6: Daily Routines
        self.routines_tab = RoutinesView()
        self.routines_tab.run_routine_prompt.connect(self.handle_overview_send)

        # Tab 7: Advanced Workflows
        self.workflow_studio_tab = WorkflowStudioTab()
        self.workflow_studio_tab.create_workflow_requested.connect(lambda p: self._run_api("POST", "/api/workflows/v2", p, tag="mutate"))
        self.workflow_studio_tab.run_workflow_requested.connect(lambda wid, v: self._run_api("POST", f"/api/workflows/v2/{wid}/run", {"variables": v}, tag="wf_v2_run"))
        self.workflow_studio_tab.duplicate_workflow_requested.connect(lambda wid, n: self._run_api("POST", f"/api/workflows/v2/{wid}/duplicate", {"new_name": n}, tag="mutate"))
        self.workflow_studio_tab.delete_workflow_requested.connect(lambda wid: self._run_api("DELETE", f"/api/workflows/v2/{wid}", tag="mutate"))
        self.workflow_studio_tab.refresh_requested.connect(self.fetch_snapshot)

        # Tab 8: Models
        self.models_tab = ModelsTab()
        self.models_tab.select_model_requested.connect(self.select_model)
        self.models_tab.pull_model_requested.connect(self.pull_model)
        self.models_tab.delete_model_requested.connect(self.delete_model)
        self.models_tab.refresh_requested.connect(self.fetch_snapshot)

        # Tab 9: Memory & History
        self.memory_tab = MemoryTab()
        self.memory_tab.add_note_requested.connect(self.add_memory_note)
        self.memory_tab.delete_note_requested.connect(self.delete_memory_note)
        self.memory_tab.conversation_selected.connect(self.open_conversation)
        self.memory_tab.new_conversation_requested.connect(self.create_new_conversation)
        self.memory_tab.delete_conversation_requested.connect(self.delete_conversation)

        # Tab 10: Permissions & MLX
        self.permissions_tab = PermissionsAndMlxPanel()
        self.permissions_tab.refresh_requested.connect(self.fetch_permissions_and_mlx)

        # Tab 11: Monitor
        self.monitor_tab = ActivityMonitorTab()
        self.monitor_tab.refresh_requested.connect(self.fetch_system_metrics)
        self.monitor_tab.mark_all_read_requested.connect(lambda: self._run_api("POST", "/api/notifications/read-all", tag="mutate"))

        # Tab 12: Diagnostics
        self.systems_tab = SystemsTab()
        self.systems_tab.refresh_requested.connect(self.fetch_snapshot)

        # Tab 13: Capabilities (Tools)
        self.tools_tab = ToolsTab()

        # Tab 14: Settings
        self.settings_tab = SettingsTab()
        self.settings_tab.save_requested.connect(self.save_settings)
        self.settings_tab.backup_requested.connect(self.create_backup)
        self.settings_tab.restart_gui_requested.connect(self.restart_gui)

        # Tab 15: Interactive Feature Guide
        self.guide_tab = GuideTab()
        self.guide_tab.navigate_to_tab.connect(self.switch_tab)
        self.guide_tab.try_prompt_requested.connect(self.handle_overview_send)

        for page in (
            self.home_view,          # 0
            conv_page,               # 1
            self.study_tab,          # 2
            self.projects_tab,       # 3
            self.research_tab,       # 4
            self.tasks_tab,          # 5
            self.routines_tab,       # 6
            self.workflow_studio_tab,# 7
            self.models_tab,         # 8
            self.memory_tab,         # 9
            self.permissions_tab,    # 10
            self.monitor_tab,        # 11
            self.systems_tab,        # 12
            self.tools_tab,          # 13
            self.settings_tab,       # 14
            self.guide_tab,          # 15
        ):
            self.stack.addWidget(page)

        self.min_btn.clicked.connect(self.showMinimized)
        self.close_btn.clicked.connect(self.close)
        self.max_btn.clicked.connect(self.toggle_fullscreen)

    def _compute_font_scale(self, w: int, h: int) -> float:
        raw = min(w / 1280.0, h / 820.0)
        return round(max(0.82, min(1.18, raw)), 2)

    def _apply_adaptive_layout(self):
        w, h = self.width(), self.height()
        # Adaptive left rail width
        rail_w = max(156, min(214, int(w * 0.155)))
        if hasattr(self, "left_rail") and self.left_rail.width() != rail_w:
            self.left_rail.setFixedWidth(rail_w)

        # Adaptive font scaling when window narrows or widens
        new_scale = self._compute_font_scale(w, h)
        if self._base_qss and abs(new_scale - self._current_font_scale) >= 0.03:
            self._current_font_scale = new_scale
            self.setStyleSheet(scale_qss_fonts(self._base_qss, new_scale))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "connection_overlay") and hasattr(self, "workspace_frame"):
            self.connection_overlay.setGeometry(self.workspace_frame.rect())
        if hasattr(self, "_resize_debounce"):
            self._resize_debounce.start()

    def summon_spotlight(self):
        if self.isMinimized():
            self.showNormal()
        self.show()
        self.raise_()
        self.activateWindow()
        self.open_command_palette()

    def open_command_palette(self):
        self.command_palette.show_centered()

    def set_workspace(self, workspace: str):
        ws = (workspace or "General").strip() or "General"
        self._active_workspace = ws

    def _handle_palette_action(self, action: str):
        if action == "backup_now":
            self.create_backup()
            self.switch_tab(14)

    def create_backup(self):
        self.settings_tab.set_save_status("Creating timestamped backup...")
        self._run_api("POST", "/api/backup", tag="backup_now")

    def switch_tab(self, index: int):
        target = max(0, min(self.stack.count() - 1, int(index)))
        if self.stack.currentIndex() != target:
            self.stack.setCurrentIndex(target)
            page = self.stack.currentWidget()
            if page is not None and not self._reduced_motion:
                self._page_anim = QPropertyAnimation(page, b"pos", self)
                self._page_anim.setDuration(150)
                self._page_anim.setEasingCurve(QEasingCurve.OutQuart)
                self._page_anim.setStartValue(QPoint(0, 6))
                self._page_anim.setEndValue(QPoint(0, 0))
                self._page_anim.start()
        for idx, btn in enumerate(self.nav_buttons):
            btn.setProperty("active", "true" if idx == target else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        if target == 5 and self._is_connected:
            self.fetch_tasks("")
            self.fetch_approvals()
        if target == 10 and self._is_connected:
            self.fetch_permissions_and_mlx()
        if target == 11 and self._is_connected:
            self.fetch_system_metrics()
        if target in (3, 4, 5, 7, 8, 9, 11, 12, 13, 14) and self._is_connected:
            self.fetch_snapshot()

    def apply_styles(self):
        try:
            current_dir = os.path.dirname(os.path.abspath(__file__))
            qss_path = os.path.join(current_dir, "styles", "theme.qss")
            if os.path.exists(qss_path):
                with open(qss_path, "r", encoding="utf-8") as f:
                    self._base_qss = f.read()
                self._current_font_scale = self._compute_font_scale(self.width(), self.height())
                self.setStyleSheet(scale_qss_fonts(self._base_qss, self._current_font_scale))
        except Exception as e:
            print("Failed to apply stylesheet:", e)

    def _format_uptime(self, secs: int) -> str:
        hrs, rem = divmod(max(0, int(secs)), 3600)
        mins, s = divmod(rem, 60)
        return f"{hrs:02d}:{mins:02d}:{s:02d}"

    def _update_clock(self):
        self.clock_label.setText(datetime.now().strftime("%H:%M"))
        if self._is_connected:
            self._uptime_seconds += 1
            self.conv_uptime_meta.setText(f"Session: {self._format_uptime(self._uptime_seconds)}")

    def _run_api(self, method: str, path: str, payload: dict = None, tag: str = "snapshot"):
        if self._shutting_down:
            return
        if tag == "snapshot":
            if self._snapshot_in_flight:
                return
            self._snapshot_in_flight = True
        worker = ApiWorker(method=method, path=path, payload=payload, tag=tag)
        worker.response_ready.connect(self._on_api_response)
        worker.api_error.connect(self._on_api_error)

        def _on_done(w=worker, t=tag):
            if t == "snapshot":
                self._snapshot_in_flight = False
            if w in self._active_api_workers:
                self._active_api_workers.remove(w)

        worker.finished.connect(_on_done)
        self._active_api_workers.append(worker)
        worker.start()

    def _on_api_error(self, tag: str, err: str):
        if tag == "save_settings":
            self.settings_tab.set_save_status(f"Save failed: {err}", is_error=True)
        elif tag == "backup_now":
            self.settings_tab.set_save_status(f"Backup failed: {err}", is_error=True)
        elif tag == "study_result":
            self.study_tab.show_result(f"Error: {err}")
        elif tag in ("tasks_list", "task_detail", "task_events", "task_events_more", "approvals_list", "task_mutate"):
            self.tasks_tab.show_error(err)
            if tag == "task_mutate":
                self.fetch_approvals()
                self.fetch_tasks("")

    def _on_api_response(self, tag: str, data: dict):
        if tag == "save_settings":
            self.settings_tab.set_save_status("Saved to .env and applied.")
        elif tag == "backup_now":
            bid = data.get("backup_id", "backup")
            files = ", ".join(data.get("files", []))
            self.settings_tab.set_save_status(f"Backup created: {bid} ({files or 'saved'})")
        elif tag == "study_result":
            if "markdown" in data:
                self.study_tab.show_result(data["markdown"])
            elif "schedule" in data:
                lines = [f"Revision Plan ({data.get('days')} days, {data.get('daily_hours')}h/day)"]
                if data.get("warning"):
                    lines.append(f"Warning: {data['warning']}")
                for d in data.get("schedule", []):
                    sess = ", ".join(f"{s['chapter']} ({s['hours']}h)" for s in d.get("sessions", [])) or "Buffer / Review"
                    lines.append(f"Day {d['day']} ({d['date']}): {sess}")
                self.study_tab.show_result("\n".join(lines))
            elif data.get("status") == "ok":
                lines = [
                    f"Source: {data.get('file_name')} ({data.get('word_count')} words)",
                    f"Headings: {len(data.get('headings', []))} | Definitions: {len(data.get('definitions', []))} | Formulas: {len(data.get('formulas', []))}",
                    "",
                ]
                for d in data.get("definitions", [])[:10]:
                    lines.append(f"• {d['term']}: {d['definition']}")
                for f in data.get("formulas", [])[:10]:
                    lines.append(f"• Formula: {f['formula']}")
                self.study_tab.show_result("\n".join(lines))
            else:
                self.study_tab.show_result(
                    data.get("error") or data.get("message") or "No output returned."
                )
        elif tag == "permissions_info":
            self.permissions_tab.update_permissions(data.get("permissions", []))
        elif tag == "mlx_info":
            self.permissions_tab.update_mlx(data)
        elif tag == "wf_v2_run":
            self.workflow_studio_tab.show_run_result(data.get("run", {}))
        elif tag == "sys_metrics":
            self.monitor_tab.update_metrics(data)
        elif tag == "snapshot":
            self.on_snapshot_received(data)
        elif tag == "tasks_list":
            self.tasks_tab.clear_error()
            self.tasks_tab.update_tasks(data.get("tasks", []))
        elif tag == "task_detail":
            self.tasks_tab.clear_error()
            self.tasks_tab.update_selected_task(data)
        elif tag == "task_events":
            self.tasks_tab.update_task_events(data.get("task_id", ""), data, append=False)
        elif tag == "task_events_more":
            self.tasks_tab.update_task_events(data.get("task_id", ""), data, append=True)
        elif tag == "approvals_list":
            self.tasks_tab.update_approvals(data.get("approvals", []))
        elif tag == "task_mutate":
            self.tasks_tab.clear_error()
            self.fetch_tasks("")
            self.fetch_approvals()
            tid = (data.get("task") or {}).get("id") or (data.get("approval") or {}).get("task_id")
            if tid:
                self.fetch_task_detail_and_events(tid)
        elif tag == "load_convo":
            self.chat_view.clear_bubbles()
            self.current_ai_bubble = None
            for msg in data.get("messages", []):
                self.chat_view.add_bubble(msg.get("content", ""), msg.get("role") == "user")
            self.switch_tab(1)
        elif tag == "new_convo":
            convo = data.get("conversation", {})
            sid = convo.get("id", "default")
            self._current_session_id = sid
            self.conv_title_label.setText("New Conversation")
            self.chat_view.clear_bubbles()
            self.current_ai_bubble = None
            self.switch_tab(1)

    def fetch_permissions_and_mlx(self):
        if not self._is_connected:
            return
        self._run_api("GET", "/api/permissions", tag="permissions_info")
        self._run_api("GET", "/api/mlx/status", tag="mlx_info")

    def fetch_tasks(self, status_filter: str = ""):
        if not self._is_connected:
            return
        qs = f"?conversation_id={self._current_session_id}"
        if status_filter:
            qs += f"&status={status_filter}"
        self._run_api("GET", f"/api/tasks{qs}", tag="tasks_list")

    def fetch_task_detail_and_events(self, task_id: str):
        if not self._is_connected or not task_id:
            return
        self._run_api("GET", f"/api/tasks/{task_id}?conversation_id={self._current_session_id}", tag="task_detail")
        self._run_api("GET", f"/api/tasks/{task_id}/events?conversation_id={self._current_session_id}&offset=0&limit=50", tag="task_events")

    def fetch_more_task_events(self, task_id: str, offset: int):
        if not self._is_connected or not task_id:
            return
        self._run_api("GET", f"/api/tasks/{task_id}/events?conversation_id={self._current_session_id}&offset={offset}&limit=50", tag="task_events_more")

    def pause_task(self, task_id: str):
        self._run_api("POST", f"/api/tasks/{task_id}/pause?conversation_id={self._current_session_id}", tag="task_mutate")

    def resume_task(self, task_id: str):
        self._run_api("POST", f"/api/tasks/{task_id}/resume?conversation_id={self._current_session_id}", tag="task_mutate")

    def cancel_task(self, task_id: str):
        self._run_api("POST", f"/api/tasks/{task_id}/cancel?conversation_id={self._current_session_id}", tag="task_mutate")

    def fetch_approvals(self):
        if not self._is_connected:
            return
        self._run_api("GET", f"/api/approvals?conversation_id={self._current_session_id}", tag="approvals_list")

    def resolve_approval(self, approval_id: str, decision: str):
        self._run_api(
            "POST",
            f"/api/approvals/{approval_id}/resolve?conversation_id={self._current_session_id}",
            {"decision": decision, "resolved_by": "user"},
            tag="task_mutate",
        )

    def on_approval_required(self, payload: dict):
        aid = payload.get("approval_id") or payload.get("id") or ""
        if not aid:
            return
        self._pending_inline_approval_id = aid
        what = payload.get("what") or payload.get("action_summary") or payload.get("action") or "Action"
        reason = payload.get("why") or payload.get("reason") or "Approval required before execution."
        rev = "Reversible" if payload.get("reversible", True) else "Non-reversible"
        self.inline_approval_label.setText(f"APPROVAL REQUIRED [{rev}]: {what} — {reason}")
        self.inline_approve_btn.setEnabled(True)
        self.inline_reject_btn.setEnabled(True)
        self.inline_approval_banner.show()
        self.radial_hub.set_core_state("Waiting for Approval")
        self.fetch_approvals()

    def _resolve_inline_approval(self, decision: str):
        aid = self._pending_inline_approval_id
        if not aid:
            return
        self.inline_approve_btn.setEnabled(False)
        self.inline_reject_btn.setEnabled(False)
        self.inline_approval_banner.hide()
        self._pending_inline_approval_id = ""
        self.resolve_approval(aid, decision)

    def handle_create_task_from_tab(self, text: str):
        if self._shutting_down or not text.strip():
            return
        self.chat_view.add_bubble(text, True)
        self.current_ai_bubble = self.chat_view.add_bubble("", False)
        self.ws_worker.send_message({
            "type": "chat",
            "text": text,
            "session_id": self._current_session_id,
            "allow_private_cloud": False,
        })

    def on_task_update(self, payload: dict):
        conv_id = payload.get("conversation_id")
        if conv_id and conv_id != self._current_session_id:
            return
        if payload.get("event_type") in ("approval_granted", "approval_rejected"):
            if payload.get("approval_id") == self._pending_inline_approval_id:
                self.inline_approval_banner.hide()
                self._pending_inline_approval_id = ""
        if self.stack.currentIndex() == 5 or payload.get("event_type") in ("approval_requested", "approval_granted", "approval_rejected"):
            self.fetch_tasks("")
            self.fetch_approvals()
            tid = payload.get("task_id")
            if tid and tid == self.tasks_tab._selected_task_id:
                self.fetch_task_detail_and_events(tid)

    def fetch_snapshot(self):
        if self._is_connected:
            self._run_api("GET", "/api/snapshot", tag="snapshot")

    def fetch_system_metrics(self):
        if self._is_connected:
            self._run_api("GET", "/api/system/metrics", tag="sys_metrics")

    def add_memory_note(self, tag: str, note: str):
        self._run_api("POST", "/api/memory/note", {"tag": tag, "note": note}, tag="mutate")

    def delete_memory_note(self, note_id: int):
        self._run_api("DELETE", f"/api/memory/note/{note_id}", tag="mutate")

    def open_conversation(self, session_id: str, title: str):
        self._current_session_id = session_id
        self.conv_title_label.setText(title)
        self._run_api("GET", f"/api/conversations/{session_id}", tag="load_convo")

    def create_new_conversation(self):
        self._run_api("POST", "/api/conversations", {"title": "New Conversation"}, tag="new_convo")

    def delete_conversation(self, session_id: str):
        if session_id == self._current_session_id:
            self._current_session_id = "default"
            self.conv_title_label.setText("Conversation")
            self.chat_view.clear_bubbles()
        self._run_api("DELETE", f"/api/conversations/{session_id}", tag="mutate")

    def run_workflow(self, workflow_id: int):
        self._run_api("POST", f"/api/workflows/{workflow_id}/run", tag="mutate")

    def create_workflow(self, name: str, description: str, steps: list):
        self._run_api(
            "POST",
            "/api/workflows",
            {"name": name, "description": description, "steps": steps},
            tag="mutate",
        )

    def delete_workflow(self, workflow_id: int):
        self._run_api("DELETE", f"/api/workflows/{workflow_id}", tag="mutate")

    def save_settings(self, cfg: dict):
        self._run_api("POST", "/api/settings", cfg, tag="save_settings")

    def select_model(self, model: str):
        self._run_api("POST", "/api/models/select", {"model": model}, tag="mutate")

    def pull_model(self, model: str):
        self._snapshot_timer.setInterval(1200)
        self._run_api("POST", "/api/models/pull", {"model": model}, tag="mutate")

    def delete_model(self, model: str):
        self._run_api("POST", "/api/models/delete", {"model": model}, tag="mutate")

    def on_snapshot_received(self, data: dict):
        self._uptime_seconds = int(data.get("uptime_seconds", self._uptime_seconds))
        self.conv_uptime_meta.setText(f"Session: {self._format_uptime(self._uptime_seconds)}")

        model = data.get("model", "local")
        ollama_ok = data.get("ollama_online", False)
        self.top_model_label.setText(f"Model: {model}")
        self.rail_model_label.setText(f"{model}\n{'Local · Online' if ollama_ok else 'Local · Offline'}")
        self.home_view.update_summary(data)

        tools = data.get("tools", [])
        ollama_models = data.get("ollama_models", [])
        pull_info = data.get("model_pull", {})
        if pull_info.get("active"):
            if self._snapshot_timer.interval() != 1500:
                self._snapshot_timer.setInterval(1500)
        elif self._snapshot_timer.interval() != 8000:
            self._snapshot_timer.setInterval(8000)

        self.memory_tab.update_data(data.get("memory", {}), data.get("conversations", []))
        router_data = data.get("router", {})
        self.systems_tab.update_data(
            data.get("systems", []),
            data.get("latency", {}),
            router_data,
        )
        self.on_route_update(router_data)
        self.tools_tab.update_data(tools, data.get("tool_history", []))
        self.automation_tab.update_data(data.get("workflows", []), tools)
        cfg_data = data.get("config", {})
        self._reduced_motion = bool(cfg_data.get("reduced_motion", False))
        self.models_tab.update_data(model, ollama_models, pull_info, ollama_ok)
        self.settings_tab.update_data(cfg_data, ollama_models)
        self.projects_tab.update_data(data.get("projects", []))
        self.workflow_studio_tab.update_data(data.get("workflows_v2", []))
        self.research_tab.update_data(data.get("research_sessions", []))
        self.monitor_tab.update_notifications(data.get("notifications", []), data.get("plugins", []))
        self.input_bar.update_routing_options(
            data.get("provider_catalog", {}),
            ollama_models,
            cloud_model=cfg_data.get("cloud_model", ""),
        )

        if not self._history_loaded:
            self._history_loaded = True
            for msg in data.get("chat_history", []):
                self.chat_view.add_bubble(msg.get("content", ""), msg.get("role") == "user")

    # Window Drag (Title Bar Only)
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and event.position().toPoint().y() <= self.title_bar.height() + 6:
            if not self._is_borderless_fullscreen:
                self._old_pos = event.globalPosition().toPoint()

    def mouseMoveEvent(self, event):
        if self._old_pos and not self._is_borderless_fullscreen:
            delta = event.globalPosition().toPoint() - self._old_pos
            self.move(self.x() + delta.x(), self.y() + delta.y())
            self._old_pos = event.globalPosition().toPoint()

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton and event.position().toPoint().y() <= self.title_bar.height() + 10:
            self.toggle_fullscreen()

    def mouseReleaseEvent(self, event):
        self._old_pos = None

    # Chat & Voice Logic
    def handle_overview_send(self, text: str):
        self.switch_tab(1)
        self.handle_send(text)

    def handle_send(self, text: str):
        if self._shutting_down:
            return
        self._active_chat_target = "default"
        allow_private_cloud = False
        try:
            sel_provider, sel_model = self.input_bar.get_routing_selection()
            allow_private_cloud = self.input_bar.consume_cloud_consent()
            self.chat_view.add_bubble(text, True)
            self.current_ai_bubble = self.chat_view.add_bubble("", False)
            self.radial_hub.set_core_state("Thinking")
            msg = {
                "type": "chat",
                "text": text,
                "session_id": self._current_session_id,
                "allow_private_cloud": allow_private_cloud,
            }
            if sel_provider:
                msg["provider"] = sel_provider
            if sel_model:
                msg["model"] = sel_model
            self.ws_worker.send_message(msg)
        finally:
            self.input_bar.reset_cloud_consent()

    def on_route_update(self, route: dict):
        if not route:
            self.route_summary_label.setText("Local · Auto")
            self.route_provider_label.setText("Provider: --")
            self.route_model_label.setText("Model: --")
            self.route_tier_label.setText("Tier: --")
            self.route_reason_label.setText("Reason: --")
            self.route_privacy_label.setText("Privacy: --")
            self.route_consent_label.setText("Cloud Consent: OFF")
            self.route_fallback_label.setText("Fallback: NONE")
            return
        provider = route.get("provider") or "--"
        model = route.get("model") or "--"
        tier = str(route.get("tier") or "--").upper()
        reason = route.get("routing_reason") or "--"
        privacy = str(route.get("privacy_classification") or "--").upper()
        consent_on = bool(route.get("cloud_consent", False))
        fallback_occurred = bool(route.get("fallback_occurred", False))
        fallback_reason = route.get("fallback_reason") or ""
        status = route.get("status") or "confirmed"
        err = route.get("error") or ""

        self.route_summary_label.setText(f"{tier.title()} ({provider}) · {model}")
        self.route_provider_label.setText(f"Provider: {provider}")
        self.route_model_label.setText(f"Model: {model}")
        self.route_tier_label.setText(f"Tier: {tier}")
        self.route_reason_label.setText(f"Reason: {reason}")
        self.route_privacy_label.setText(f"Privacy: {privacy}")
        self.route_consent_label.setText("Cloud Consent: ALLOWED (1-TURN)" if consent_on else "Cloud Consent: OFF")
        if status == "failed" or err:
            self.route_fallback_label.setText(f"Failed: {err or 'provider unavailable'}")
        elif fallback_occurred:
            detail = f" ({fallback_reason})" if fallback_reason else ""
            self.route_fallback_label.setText(f"Fallback: YES{detail}")
        else:
            self.route_fallback_label.setText("Fallback: NONE")

    def handle_voice_toggle(self):
        self.ws_worker.send_message({"type": "voice_toggle"})

    def stop_generation(self):
        self.ws_worker.send_message({"type": "stop"})

    def append_token(self, token: str):
        if self.current_ai_bubble is None:
            self.current_ai_bubble = self.chat_view.add_bubble("", False)
        self.radial_hub.set_core_state("Responding")
        self.current_ai_bubble.append_text(token)
        self.chat_view.scroll_to_bottom()

    def on_response_done(self):
        if self.current_ai_bubble is not None:
            self.current_ai_bubble.flush()
        self.current_ai_bubble = None
        self.radial_hub.set_core_state("Idle")
        self.fetch_snapshot()

    def handle_transcription(self, text: str):
        self.chat_view.add_bubble(text, True)
        self.current_ai_bubble = self.chat_view.add_bubble("", False)

    def restart_gui(self):
        import subprocess
        from pathlib import Path

        app_path = Path(__file__).resolve().parent / "app.py"
        subprocess.Popen([sys.executable, str(app_path)], start_new_session=True)
        self.close()

    def on_status_changed(self, state: str):
        entry = CORE_STATE_THEMES.get(state, CORE_STATE_THEMES["Idle"])
        glow_hex = entry[2]
        human_lbl = entry[3]
        self.radial_hub.set_core_state(state)
        self.top_status_pill.setText(f"● {human_lbl}")
        self.top_status_pill.setStyleSheet(
            f"color: {glow_hex}; font-family: 'Menlo', monospace; font-size: 10.5px; font-weight: 700;"
        )

    def on_connected(self):
        self._is_connected = True
        self.connection_overlay.hide()
        self.tasks_tab.set_connection_state(True)
        self.on_status_changed("Idle")
        self.fetch_snapshot()
        self.fetch_tasks("")
        self.fetch_approvals()

    def on_disconnected(self):
        self._is_connected = False
        self.tasks_tab.set_connection_state(False)
        self.connection_overlay.setGeometry(self.workspace_frame.rect())
        self.connection_overlay.show()
        self.connection_overlay.raise_()
        self.on_status_changed("Retrying Connection")

    def on_error(self, error: str):
        if "Connection lost" in error:
            self.on_disconnected()
            return
        self.current_ai_bubble = None
        self.chat_view.add_bubble(f"System: {error}", False)
        self.on_status_changed("Error")

    def toggle_fullscreen(self):
        """Borderless fullscreen (fills available screen geometry without macOS exclusive Space)."""
        if self._is_borderless_fullscreen:
            self._is_borderless_fullscreen = False
            if self._normal_geometry is not None:
                self.setGeometry(self._normal_geometry)
            else:
                self.resize(1280, 820)
        else:
            self._normal_geometry = QRect(self.geometry())
            self._is_borderless_fullscreen = True
            scr = self.screen() or QApplication.primaryScreen()
            if scr is not None:
                self.setGeometry(scr.availableGeometry())
        self._apply_adaptive_layout()

    def closeEvent(self, event):
        self._shutting_down = True
        self.input_bar.setEnabled(False)
        self._clock_timer.stop()
        self._snapshot_timer.stop()
        self._resize_debounce.stop()
        self.global_hotkey.stop()
        self.ws_worker.stop()
        self.global_hotkey.wait(500)
        self.ws_worker.wait(800)
        for w in list(self._active_api_workers):
            if not w.wait(500) and w.isRunning():
                w.terminate()
                w.wait(200)
        self._active_api_workers.clear()
        global _SHARED_HTTP_CLIENT
        if _SHARED_HTTP_CLIENT is not None:
            try:
                _SHARED_HTTP_CLIENT.close()
            except Exception:
                pass
            _SHARED_HTTP_CLIENT = None
        event.accept()
        QApplication.quit()
