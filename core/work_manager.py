from __future__ import annotations

import json
import uuid
from datetime import datetime
from typing import Any, Optional

from infrastructure.v4_store import SQLiteV4Store

VALID_TASK_STATUSES = ("open", "in_progress", "blocked", "completed", "cancelled")
VALID_PRIORITIES = ("low", "medium", "high", "urgent")


class UnifiedWorkManager:
    """
    CREED V5/V6 Personal Work Management, Persistent Dev Sessions & Daily Briefing.
    """

    def __init__(self, store: SQLiteV4Store) -> None:
        self.store = store
        self.store.initialize()

    @staticmethod
    def _row_to_task(row: Any) -> dict[str, Any]:
        d = dict(row)
        d["depends_on"] = json.loads(d.pop("depends_on_json", "[]") or "[]")
        d["related_files"] = json.loads(d.pop("related_files_json", "[]") or "[]")
        return d

    def create_task(
        self,
        title: str,
        *,
        description: str = "",
        project_id: str = "",
        priority: str = "medium",
        deadline: Optional[str] = None,
        origin: str = "user",
        depends_on: Optional[list[str]] = None,
        related_files: Optional[list[str]] = None,
        completion_criteria: str = "",
    ) -> dict[str, Any]:
        clean_title = (title or "").strip()
        if not clean_title:
            raise ValueError("Task title is required.")
        prio = (priority or "medium").strip().lower()
        if prio not in VALID_PRIORITIES:
            prio = "medium"
        tid = f"utask_{uuid.uuid4().hex[:8]}"
        now = datetime.now().isoformat()

        with self.store.lock:
            conn = self.store.connect()
            with conn:
                conn.execute(
                    """
                    INSERT INTO unified_tasks
                        (id, title, description, project_id, status, priority, deadline, origin,
                         depends_on_json, notes, related_files_json, completion_criteria, created_at, updated_at)
                    VALUES (?, ?, ?, ?, 'open', ?, ?, ?, ?, '', ?, ?, ?, ?)
                    """,
                    (
                        tid,
                        clean_title,
                        (description or "").strip(),
                        (project_id or "").strip(),
                        prio,
                        deadline,
                        (origin or "user").strip().lower(),
                        json.dumps(list(depends_on or [])),
                        json.dumps(list(related_files or [])),
                        (completion_criteria or "").strip(),
                        now,
                        now,
                    ),
                )
        return self.get_task(tid)  # type: ignore[return-value]

    def get_task(self, task_id: str) -> Optional[dict[str, Any]]:
        with self.store.lock:
            conn = self.store.connect()
            row = conn.execute("SELECT * FROM unified_tasks WHERE id = ?", (task_id,)).fetchone()
            return self._row_to_task(row) if row else None

    def list_tasks(
        self,
        *,
        project_id: str = "",
        status: str = "",
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        clauses = []
        params: list[Any] = []
        if project_id.strip():
            clauses.append("project_id = ?")
            params.append(project_id.strip())
        if status.strip():
            clauses.append("status = ?")
            params.append(status.strip().lower())
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        params.append(max(1, min(int(limit), 300)))
        with self.store.lock:
            conn = self.store.connect()
            rows = conn.execute(
                f"SELECT * FROM unified_tasks {where} ORDER BY updated_at DESC LIMIT ?",
                params,
            ).fetchall()
            return [self._row_to_task(r) for r in rows]

    def update_task(
        self,
        task_id: str,
        *,
        status: Optional[str] = None,
        priority: Optional[str] = None,
        notes: Optional[str] = None,
        deadline: Optional[str] = None,
    ) -> Optional[dict[str, Any]]:
        existing = self.get_task(task_id)
        if not existing:
            return None
        new_status = existing["status"] if status is None else status.strip().lower()
        if new_status not in VALID_TASK_STATUSES:
            raise ValueError(f"Invalid status '{status}'.")
        new_prio = existing["priority"] if priority is None else priority.strip().lower()
        if new_prio not in VALID_PRIORITIES:
            raise ValueError(f"Invalid priority '{priority}'.")
        new_notes = existing["notes"] if notes is None else notes
        new_deadline = existing["deadline"] if deadline is None else deadline
        now = datetime.now().isoformat()

        with self.store.lock:
            conn = self.store.connect()
            with conn:
                conn.execute(
                    "UPDATE unified_tasks SET status = ?, priority = ?, notes = ?, deadline = ?, updated_at = ? WHERE id = ?",
                    (new_status, new_prio, new_notes, new_deadline, now, task_id),
                )
        return self.get_task(task_id)

    def delete_task(self, task_id: str) -> bool:
        with self.store.lock:
            conn = self.store.connect()
            with conn:
                cur = conn.execute("DELETE FROM unified_tasks WHERE id = ?", (task_id,))
                return cur.rowcount > 0

    def summarize_tasks(self, project_id: str = "", now: Optional[datetime] = None) -> dict[str, Any]:
        tasks = self.list_tasks(project_id=project_id, limit=300)
        by_id = {t["id"]: t for t in tasks}
        now_dt = now or datetime.now()
        overdue = []
        blocked = []
        open_tasks = []
        completed = 0

        for t in tasks:
            if t["status"] == "completed":
                completed += 1
                continue
            if t["status"] == "cancelled":
                continue
            open_tasks.append(t)
            unmet_deps = [
                d for d in t.get("depends_on", [])
                if d in by_id and by_id[d]["status"] != "completed"
            ]
            if t["status"] == "blocked" or unmet_deps:
                blocked.append({"id": t["id"], "title": t["title"], "unmet_dependencies": unmet_deps})
            if t.get("deadline"):
                try:
                    if datetime.fromisoformat(t["deadline"]) < now_dt:
                        overdue.append({"id": t["id"], "title": t["title"], "deadline": t["deadline"]})
                except ValueError:
                    pass

        return {
            "total": len(tasks),
            "open_count": len(open_tasks),
            "completed_count": completed,
            "blocked": blocked,
            "overdue": overdue,
        }

    # ---- Persistent Development Sessions (V6 Coding Lifecycle) ----

    def create_dev_session(
        self,
        repo_path: str,
        objective: str,
        *,
        project_id: str = "",
        plan: Optional[list[str]] = None,
    ) -> dict[str, Any]:
        if not (repo_path or "").strip() or not (objective or "").strip():
            raise ValueError("repo_path and objective are required for a dev session.")
        dsid = f"dev_{uuid.uuid4().hex[:8]}"
        now = datetime.now().isoformat()
        with self.store.lock:
            conn = self.store.connect()
            with conn:
                conn.execute(
                    """
                    INSERT INTO dev_sessions
                        (id, project_id, repo_path, objective, plan_json, changes_json, test_results_json, decisions_json, status, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, '[]', '[]', '[]', 'active', ?, ?)
                    """,
                    (dsid, project_id.strip(), repo_path.strip(), objective.strip(), json.dumps(list(plan or [])), now, now),
                )
        return self.get_dev_session(dsid)  # type: ignore[return-value]

    def get_dev_session(self, session_id: str) -> Optional[dict[str, Any]]:
        with self.store.lock:
            conn = self.store.connect()
            row = conn.execute("SELECT * FROM dev_sessions WHERE id = ?", (session_id,)).fetchone()
            if not row:
                return None
            d = dict(row)
            d["plan"] = json.loads(d.pop("plan_json", "[]") or "[]")
            d["changes"] = json.loads(d.pop("changes_json", "[]") or "[]")
            d["test_results"] = json.loads(d.pop("test_results_json", "[]") or "[]")
            d["decisions"] = json.loads(d.pop("decisions_json", "[]") or "[]")
            return d

    def list_dev_sessions(self, project_id: str = "") -> list[dict[str, Any]]:
        with self.store.lock:
            conn = self.store.connect()
            if project_id.strip():
                rows = conn.execute("SELECT * FROM dev_sessions WHERE project_id = ? ORDER BY updated_at DESC", (project_id.strip(),)).fetchall()
            else:
                rows = conn.execute("SELECT * FROM dev_sessions ORDER BY updated_at DESC LIMIT 30").fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["plan"] = json.loads(d.pop("plan_json", "[]") or "[]")
                d["changes"] = json.loads(d.pop("changes_json", "[]") or "[]")
                d["test_results"] = json.loads(d.pop("test_results_json", "[]") or "[]")
                d["decisions"] = json.loads(d.pop("decisions_json", "[]") or "[]")
                out.append(d)
            return out

    def record_dev_update(
        self,
        session_id: str,
        *,
        change: Optional[dict[str, Any]] = None,
        test_result: Optional[dict[str, Any]] = None,
        decision: Optional[str] = None,
        status: Optional[str] = None,
    ) -> Optional[dict[str, Any]]:
        sess = self.get_dev_session(session_id)
        if not sess:
            return None
        changes = list(sess["changes"])
        tests = list(sess["test_results"])
        decisions = list(sess["decisions"])
        if change:
            changes.append({**change, "timestamp": datetime.now().isoformat()})
        if test_result:
            tests.append({**test_result, "timestamp": datetime.now().isoformat()})
        if decision:
            decisions.append(decision.strip())
        new_status = status or sess["status"]
        now = datetime.now().isoformat()
        with self.store.lock:
            conn = self.store.connect()
            with conn:
                conn.execute(
                    """
                    UPDATE dev_sessions
                    SET changes_json = ?, test_results_json = ?, decisions_json = ?, status = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (json.dumps(changes), json.dumps(tests), json.dumps(decisions), new_status, now, session_id),
                )
        return self.get_dev_session(session_id)

    # ---- Daily Briefing (V5 Personal Organization) ----

    def build_daily_briefing(
        self,
        *,
        projects: Any = None,
        notifications: Any = None,
        metrics: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        task_summary = self.summarize_tasks()
        active_proj = projects.get_active_project() if projects else None
        unread = notifications.list_notifications(unread_only=True, limit=10) if notifications else []
        return {
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "active_project": {
                "id": active_proj["id"],
                "name": active_proj["name"],
                "workspace": active_proj["workspace"],
            } if active_proj else None,
            "tasks": task_summary,
            "unread_notifications": unread,
            "system_metrics": metrics or {},
            "calendar_integration": "Not configured (requires explicit macOS EventKit/Google Calendar authorization).",
        }
