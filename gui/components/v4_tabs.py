# gui/components/v4_tabs.py
from __future__ import annotations

import json

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)


def _v4_header(title: str, subtitle: str, tag: str, accent: str = "#E5484D") -> QWidget:
    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 6)
    lay.setSpacing(2)
    t_lbl = QLabel(tag)
    t_lbl.setStyleSheet(
        f"color: {accent}; font-family: 'Menlo', monospace; font-size: 10px; font-weight: 700; letter-spacing: 1px;"
    )
    lay.addWidget(t_lbl)
    h = QLabel(title)
    h.setObjectName("tab_title")
    lay.addWidget(h)
    s = QLabel(subtitle)
    s.setObjectName("meta_label")
    lay.addWidget(s)
    return box


class ProjectsTab(QWidget):
    """CREED V4 Project Centre — create, switch, and attach items to persistent projects."""

    create_project_requested = Signal(dict)
    switch_project_requested = Signal(str)
    delete_project_requested = Signal(str)
    attach_item_requested = Signal(str, dict)
    refresh_requested = Signal()

    def __init__(self):
        super().__init__()
        self._projects: list[dict] = []
        self._active_project_id = ""

        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 14, 18, 14)
        lay.setSpacing(10)

        top = QHBoxLayout()
        top.addWidget(
            _v4_header(
                "Project Centre",
                "Persistent projects with objectives, linked files, notes, tasks, and scoped context",
                "CREED V4 / SYS-08 • PROJECTS",
            )
        )
        top.addStretch()
        ref_btn = QPushButton("REFRESH")
        ref_btn.setObjectName("secondary_btn")
        ref_btn.clicked.connect(self.refresh_requested.emit)
        top.addWidget(ref_btn)
        lay.addLayout(top)

        create_card = QFrame()
        create_card.setObjectName("panel_card")
        c_lay = QHBoxLayout(create_card)
        c_lay.setContentsMargins(12, 10, 12, 10)
        c_lay.setSpacing(8)
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Project name (e.g. Q1 Research)")
        self.desc_input = QLineEdit()
        self.desc_input.setPlaceholderText("Description / objective...")
        self.root_input = QLineEdit()
        self.root_input.setPlaceholderText("Root path (optional, e.g. ~/Documents/Apps)")
        create_btn = QPushButton("+ CREATE PROJECT")
        create_btn.setObjectName("primary_btn")
        create_btn.clicked.connect(self._emit_create)
        c_lay.addWidget(self.name_input, 2)
        c_lay.addWidget(self.desc_input, 3)
        c_lay.addWidget(self.root_input, 2)
        c_lay.addWidget(create_btn)
        lay.addWidget(create_card)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setObjectName("chat_area")
        self.list_container = QWidget()
        self.list_layout = QVBoxLayout(self.list_container)
        self.list_layout.setSpacing(8)
        self.list_layout.addStretch()
        scroll.setWidget(self.list_container)
        lay.addWidget(scroll, 1)

    def _emit_create(self):
        name = self.name_input.text().strip()
        if not name:
            return
        self.create_project_requested.emit(
            {
                "name": name,
                "description": self.desc_input.text().strip(),
                "root_path": self.root_input.text().strip(),
            }
        )
        self.name_input.clear()
        self.desc_input.clear()
        self.root_input.clear()

    def update_data(self, projects: list[dict]):
        self._projects = list(projects or [])
        while self.list_layout.count() > 1:
            it = self.list_layout.takeAt(0)
            if it.widget():
                it.widget().deleteLater()

        if not self._projects:
            lbl = QLabel("No projects created yet. Create a project above to organize files, tasks, and research.")
            lbl.setObjectName("meta_label")
            self.list_layout.insertWidget(0, lbl)
            return

        for p in self._projects:
            card = QFrame()
            card.setObjectName("panel_card")
            row = QHBoxLayout(card)
            row.setContentsMargins(12, 10, 12, 10)
            info = QVBoxLayout()
            badge = "● ACTIVE  " if p.get("is_active") else ""
            title = QLabel(f"{badge}{p.get('name', '')}  [{p.get('workspace', 'Projects')}]")
            title.setObjectName("accent_label")
            meta = QLabel(
                f"{p.get('description') or 'No description'}  •  "
                f"Items: {p.get('item_count', 0)}  •  Root: {p.get('root_path') or '—'}"
            )
            meta.setObjectName("meta_label")
            meta.setWordWrap(True)
            info.addWidget(title)
            info.addWidget(meta)

            pid = p["id"]
            act_btn = QPushButton("ACTIVE" if p.get("is_active") else "SWITCH")
            act_btn.setObjectName("secondary_btn" if p.get("is_active") else "primary_btn")
            act_btn.setEnabled(not p.get("is_active"))
            act_btn.clicked.connect(lambda checked=False, i=pid: self.switch_project_requested.emit(i))

            del_btn = QPushButton("✕")
            del_btn.setObjectName("secondary_btn")
            del_btn.setFixedSize(28, 28)
            del_btn.clicked.connect(lambda checked=False, i=pid: self.delete_project_requested.emit(i))

            row.addLayout(info, 1)
            row.addWidget(act_btn)
            row.addWidget(del_btn)
            self.list_layout.insertWidget(self.list_layout.count() - 1, card)


class WorkflowStudioTab(QWidget):
    """CREED V4 Visual Workflow Builder, Templates, Versioning & Execution History."""

    create_workflow_requested = Signal(dict)
    run_workflow_requested = Signal(str, dict)
    duplicate_workflow_requested = Signal(str, str)
    delete_workflow_requested = Signal(str)
    refresh_requested = Signal()

    def __init__(self):
        super().__init__()
        self._workflows: list[dict] = []
        self._draft_steps: list[dict] = []

        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 14, 18, 14)
        lay.setSpacing(10)

        top = QHBoxLayout()
        top.addWidget(
            _v4_header(
                "Workflow Studio V2",
                "Executable DAG workflows, 10 built-in templates, typed variables, and version history",
                "CREED V4 / SYS-09 • WORKFLOWS",
            )
        )
        top.addStretch()
        ref_btn = QPushButton("REFRESH")
        ref_btn.setObjectName("secondary_btn")
        ref_btn.clicked.connect(self.refresh_requested.emit)
        top.addWidget(ref_btn)
        lay.addLayout(top)

        # Builder card
        builder = QFrame()
        builder.setObjectName("panel_card")
        b_lay = QVBoxLayout(builder)
        b_lay.setContentsMargins(12, 10, 12, 10)
        b_lay.setSpacing(8)

        row1 = QHBoxLayout()
        self.wf_name = QLineEdit()
        self.wf_name.setPlaceholderText("New workflow name...")
        self.wf_desc = QLineEdit()
        self.wf_desc.setPlaceholderText("Description...")
        self.wf_vars = QLineEdit('{"directory": "~/Documents"}')
        self.wf_vars.setPlaceholderText("Variables JSON")
        row1.addWidget(self.wf_name, 2)
        row1.addWidget(self.wf_desc, 3)
        row1.addWidget(self.wf_vars, 2)
        b_lay.addLayout(row1)

        row2 = QHBoxLayout()
        self.step_tool = QComboBox()
        self.step_tool.setEditable(True)
        self.step_tool.addItems([
            "fs_classify_files",
            "fs_batch_organize_preview",
            "code_project_summary",
            "code_check_syntax",
            "code_git_status",
            "mac_system_metrics",
            "research_create_session",
            "doc_extract_tables",
        ])
        self.step_args = QLineEdit('{"path": "{{directory}}"}')
        add_step_btn = QPushButton("+ ADD STEP")
        add_step_btn.setObjectName("secondary_btn")
        add_step_btn.clicked.connect(self._add_draft_step)
        save_wf_btn = QPushButton("SAVE WORKFLOW")
        save_wf_btn.setObjectName("primary_btn")
        save_wf_btn.clicked.connect(self._save_workflow)
        row2.addWidget(self.step_tool, 2)
        row2.addWidget(self.step_args, 3)
        row2.addWidget(add_step_btn)
        row2.addWidget(save_wf_btn)
        b_lay.addLayout(row2)

        self.draft_preview = QLabel("Draft chain: (empty — add steps above)")
        self.draft_preview.setObjectName("meta_label")
        b_lay.addWidget(self.draft_preview)
        lay.addWidget(builder)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setObjectName("chat_area")
        self.wf_container = QWidget()
        self.wf_layout = QVBoxLayout(self.wf_container)
        self.wf_layout.setSpacing(8)
        self.wf_layout.addStretch()
        scroll.setWidget(self.wf_container)
        lay.addWidget(scroll, 1)

        self.run_output = QLabel("Workflow execution output will appear here.")
        self.run_output.setObjectName("meta_label")
        self.run_output.setWordWrap(True)
        lay.addWidget(self.run_output)

    def _add_draft_step(self):
        tool = self.step_tool.currentText().strip()
        if not tool:
            return
        try:
            args = json.loads(self.step_args.text().strip() or "{}")
            if not isinstance(args, dict):
                args = {}
        except Exception:
            args = {}
        idx = len(self._draft_steps)
        deps = [f"s{idx - 1}"] if idx > 0 else []
        self._draft_steps.append({"id": f"s{idx}", "name": tool, "tool": tool, "args": args, "depends_on": deps})
        chain = " -> ".join(f"{s['id']}:{s['tool']}" for s in self._draft_steps)
        self.draft_preview.setText(f"Draft chain: {chain}")

    def _save_workflow(self):
        name = self.wf_name.text().strip()
        if not name or not self._draft_steps:
            return
        try:
            variables = json.loads(self.wf_vars.text().strip() or "{}")
            if not isinstance(variables, dict):
                variables = {}
        except Exception:
            variables = {}
        self.create_workflow_requested.emit(
            {
                "name": name,
                "description": self.wf_desc.text().strip() or f"Custom workflow: {name}",
                "variables": variables,
                "steps": list(self._draft_steps),
            }
        )
        self._draft_steps.clear()
        self.wf_name.clear()
        self.wf_desc.clear()
        self.draft_preview.setText("Draft chain: (empty — add steps above)")

    def show_run_result(self, run: dict):
        status = str(run.get("status", "unknown")).upper()
        name = run.get("workflow_name", "")
        err = run.get("error", "")
        steps_summary = " | ".join(f"{r.get('tool')}: {r.get('status')}" for r in run.get("results", []))
        self.run_output.setText(f"[{status}] {name} — {steps_summary}" + (f" ({err})" if err else ""))

    def update_data(self, workflows: list[dict]):
        self._workflows = list(workflows or [])
        while self.wf_layout.count() > 1:
            it = self.wf_layout.takeAt(0)
            if it.widget():
                it.widget().deleteLater()

        for wf in self._workflows:
            card = QFrame()
            card.setObjectName("panel_card")
            row = QHBoxLayout(card)
            row.setContentsMargins(12, 8, 12, 8)
            info = QVBoxLayout()
            tpl_tag = "[TEMPLATE] " if wf.get("is_template") else ""
            title = QLabel(f"{tpl_tag}{wf.get('name', '')}  (v{wf.get('version', 1)})")
            title.setObjectName("accent_label")
            chain = " -> ".join(s.get("tool", "") for s in wf.get("steps", []))
            desc = QLabel(f"{wf.get('description', '')}  |  Steps: {chain}")
            desc.setObjectName("meta_label")
            desc.setWordWrap(True)
            info.addWidget(title)
            info.addWidget(desc)

            wid = wf["id"]
            run_btn = QPushButton("▶ RUN")
            run_btn.setObjectName("primary_btn")
            run_btn.clicked.connect(lambda checked=False, i=wid: self.run_workflow_requested.emit(i, {}))

            dup_btn = QPushButton("CLONE")
            dup_btn.setObjectName("secondary_btn")
            dup_btn.clicked.connect(
                lambda checked=False, i=wid, n=wf.get("name", "Workflow"): self.duplicate_workflow_requested.emit(i, f"{n} Copy")
            )

            del_btn = QPushButton("✕")
            del_btn.setObjectName("secondary_btn")
            del_btn.setFixedSize(28, 28)
            del_btn.clicked.connect(lambda checked=False, i=wid: self.delete_workflow_requested.emit(i))

            row.addLayout(info, 1)
            row.addWidget(run_btn)
            row.addWidget(dup_btn)
            row.addWidget(del_btn)
            self.wf_layout.insertWidget(self.wf_layout.count() - 1, card)


class ResearchTab(QWidget):
    """CREED V4 Research Centre — persistent research sessions, cited sources & exports."""

    create_session_requested = Signal(dict)
    add_source_requested = Signal(str, dict)
    refresh_requested = Signal()

    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 14, 18, 14)
        lay.setSpacing(10)

        top = QHBoxLayout()
        top.addWidget(
            _v4_header(
                "Research Centre",
                "Persistent research sessions with SSRF-guarded web fetching, citations, and Markdown exports",
                "CREED V4 / SYS-10 • RESEARCH",
            )
        )
        top.addStretch()
        ref_btn = QPushButton("REFRESH")
        ref_btn.setObjectName("secondary_btn")
        ref_btn.clicked.connect(self.refresh_requested.emit)
        top.addWidget(ref_btn)
        lay.addLayout(top)

        bar = QFrame()
        bar.setObjectName("panel_card")
        b_lay = QHBoxLayout(bar)
        b_lay.setContentsMargins(12, 10, 12, 10)
        self.title_input = QLineEdit()
        self.title_input.setPlaceholderText("Session title (e.g. Laptop Comparison 2026)")
        self.topic_input = QLineEdit()
        self.topic_input.setPlaceholderText("Research question / objective...")
        add_btn = QPushButton("+ NEW SESSION")
        add_btn.setObjectName("primary_btn")
        add_btn.clicked.connect(self._emit_create)
        b_lay.addWidget(self.title_input, 2)
        b_lay.addWidget(self.topic_input, 3)
        b_lay.addWidget(add_btn)
        lay.addWidget(bar)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setObjectName("chat_area")
        self.sess_container = QWidget()
        self.sess_layout = QVBoxLayout(self.sess_container)
        self.sess_layout.setSpacing(8)
        self.sess_layout.addStretch()
        scroll.setWidget(self.sess_container)
        lay.addWidget(scroll, 1)

    def _emit_create(self):
        t = self.title_input.text().strip()
        q = self.topic_input.text().strip()
        if not t or not q:
            return
        self.create_session_requested.emit({"title": t, "topic": q})
        self.title_input.clear()
        self.topic_input.clear()

    def update_data(self, sessions: list[dict]):
        while self.sess_layout.count() > 1:
            it = self.sess_layout.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        if not sessions:
            lbl = QLabel("No research sessions yet. Create one above or ask CREED to research a topic.")
            lbl.setObjectName("meta_label")
            self.sess_layout.insertWidget(0, lbl)
            return
        for s in sessions:
            card = QFrame()
            card.setObjectName("panel_card")
            v = QVBoxLayout(card)
            v.setContentsMargins(12, 8, 12, 8)
            h = QLabel(f"{s.get('title', '')}  ({s.get('source_count', 0)} source(s))")
            h.setObjectName("accent_label")
            m = QLabel(f"Topic: {s.get('topic', '')}  •  ID: {s.get('id', '')}")
            m.setObjectName("meta_label")
            m.setWordWrap(True)
            v.addWidget(h)
            v.addWidget(m)
            self.sess_layout.insertWidget(self.sess_layout.count() - 1, card)


class ActivityMonitorTab(QWidget):
    """CREED V4 System Monitor, Notifications Centre & Extensions Diagnostics."""

    refresh_requested = Signal()
    mark_all_read_requested = Signal()

    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 14, 18, 14)
        lay.setSpacing(10)

        top = QHBoxLayout()
        top.addWidget(
            _v4_header(
                "System Monitor & Activity Centre",
                "Live read-only CPU/Memory/Disk metrics, event notifications, and local extensions",
                "CREED V4 / SYS-11 • MONITOR",
            )
        )
        top.addStretch()
        read_btn = QPushButton("MARK ALL READ")
        read_btn.setObjectName("secondary_btn")
        read_btn.clicked.connect(self.mark_all_read_requested.emit)
        ref_btn = QPushButton("REFRESH")
        ref_btn.setObjectName("secondary_btn")
        ref_btn.clicked.connect(self.refresh_requested.emit)
        top.addWidget(read_btn)
        top.addWidget(ref_btn)
        lay.addLayout(top)

        self.metrics_card = QFrame()
        self.metrics_card.setObjectName("panel_card")
        m_lay = QVBoxLayout(self.metrics_card)
        m_lay.setContentsMargins(12, 10, 12, 10)
        self.metrics_label = QLabel("Waiting for live system metrics...")
        self.metrics_label.setStyleSheet("color: #E2E8F0; font-family: 'Menlo', monospace; font-size: 11px;")
        self.metrics_label.setWordWrap(True)
        m_lay.addWidget(self.metrics_label)
        lay.addWidget(self.metrics_card)

        self.notif_text = QTextEdit()
        self.notif_text.setReadOnly(True)
        self.notif_text.setPlaceholderText("No notifications or extension events yet.")
        self.notif_text.setStyleSheet(
            "QTextEdit { background: #101216; border: 1px solid #2A2E37; border-radius: 8px; "
            "color: #CBD5E1; font-family: 'Menlo', monospace; font-size: 11px; padding: 8px; }"
        )
        lay.addWidget(self.notif_text, 1)

    def update_metrics(self, m: dict):
        if not m:
            return
        procs = " | ".join(
            f"{p.get('name')} ({p.get('cpu_pct')}% CPU)"
            for p in (m.get("top_processes") or [])[:5]
        )
        self.metrics_label.setText(
            f"CPU: {m.get('cpu_cores', '?')} cores  •  Load: {m.get('load_1m', 0)}/{m.get('load_5m', 0)}/{m.get('load_15m', 0)}\n"
            f"RAM: {m.get('mem_used_gb', 0)} GB / {m.get('mem_total_gb', 0)} GB  •  "
            f"Disk Free: {m.get('disk_free_gb', 0)} GB ({m.get('disk_used_pct', 0)}% used)\n"
            f"Top Processes: {procs or '—'}"
        )

    def update_notifications(self, notifications: list[dict], plugins: list[dict] = None):
        lines = ["=== NOTIFICATIONS ==="]
        if not notifications:
            lines.append("(no notifications)")
        for n in notifications[:40]:
            mark = " " if n.get("read") else "●"
            lines.append(
                f"{mark} [{str(n.get('severity', 'info')).upper():<8}] [{n.get('category', '')}] "
                f"{n.get('title', '')}: {n.get('message', '')}"
            )
        if plugins is not None:
            lines.append("\n=== LOCAL EXTENSIONS / PLUGINS ===")
            if not plugins:
                lines.append("(no local plugins discovered in plugins/)")
            for p in plugins:
                lines.append(
                    f"- {p.get('name')} v{p.get('version')} | health={p.get('health')} | "
                    f"trusted={p.get('trusted')} | enabled={p.get('enabled')} | tools={p.get('tools')}"
                )
        self.notif_text.setPlainText("\n".join(lines))
