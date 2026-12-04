from __future__ import annotations

import json
import uuid
from datetime import datetime
from typing import Any, Optional

from infrastructure.v4_store import SQLiteV4Store


class NotificationCenter:
    """
    Centralized event-driven notification and operational history center for CREED V4.
    Supports quiet hours, severity levels, unread counts, and event-bus integration
    without overwhelming the UI.
    """

    def __init__(
        self,
        store: SQLiteV4Store,
        event_bus: Any = None,
        *,
        quiet_start_hour: Optional[int] = None,
        quiet_end_hour: Optional[int] = None,
    ) -> None:
        self.store = store
        self.store.initialize()
        self.event_bus = event_bus
        self.quiet_start_hour = quiet_start_hour
        self.quiet_end_hour = quiet_end_hour
        self._subscribed = False

    def is_quiet_hours(self, now: Optional[datetime] = None) -> bool:
        if self.quiet_start_hour is None or self.quiet_end_hour is None:
            return False
        hr = (now or datetime.now()).hour
        s, e = int(self.quiet_start_hour) % 24, int(self.quiet_end_hour) % 24
        if s == e:
            return False
        if s < e:
            return s <= hr < e
        return hr >= s or hr < e

    def emit(
        self,
        category: str,
        title: str,
        message: str,
        *,
        severity: str = "info",
        metadata: Optional[dict[str, Any]] = None,
        now: Optional[datetime] = None,
    ) -> Optional[dict[str, Any]]:
        sev = (severity or "info").strip().lower()
        if sev not in ("info", "success", "warning", "error", "approval"):
            sev = "info"
        # Quiet hours suppress low-priority info/success noise, never approvals or errors
        if sev in ("info", "success") and self.is_quiet_hours(now=now):
            return None

        nid = f"notif_{uuid.uuid4().hex[:8]}"
        ts = (now or datetime.now()).isoformat()
        clean_cat = (category or "system").strip().lower()
        clean_title = (title or "Notification").strip()[:120]
        clean_msg = (message or "").strip()[:500]
        meta = dict(metadata or {})

        with self.store.lock:
            conn = self.store.connect()
            with conn:
                conn.execute(
                    """
                    INSERT INTO notifications (id, category, severity, title, message, read, metadata_json, created_at)
                    VALUES (?, ?, ?, ?, ?, 0, ?, ?)
                    """,
                    (nid, clean_cat, sev, clean_title, clean_msg, json.dumps(meta), ts),
                )
                # Retention cap: keep latest 300 notifications
                conn.execute(
                    """
                    DELETE FROM notifications
                    WHERE id NOT IN (SELECT id FROM notifications ORDER BY created_at DESC LIMIT 300)
                    """
                )

        return {
            "id": nid,
            "category": clean_cat,
            "severity": sev,
            "title": clean_title,
            "message": clean_msg,
            "read": False,
            "metadata": meta,
            "created_at": ts,
        }

    def list_notifications(
        self,
        *,
        unread_only: bool = False,
        category: str = "",
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        clauses = []
        params: list[Any] = []
        if unread_only:
            clauses.append("read = 0")
        if category.strip():
            clauses.append("category = ?")
            params.append(category.strip().lower())
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        params.append(max(1, min(int(limit), 200)))

        with self.store.lock:
            conn = self.store.connect()
            rows = conn.execute(
                f"SELECT * FROM notifications {where} ORDER BY created_at DESC LIMIT ?",
                params,
            ).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["read"] = bool(d.get("read", 0))
                d["metadata"] = json.loads(d.pop("metadata_json", "{}") or "{}")
                out.append(d)
            return out

    def unread_count(self) -> int:
        with self.store.lock:
            conn = self.store.connect()
            return int(conn.execute("SELECT COUNT(*) FROM notifications WHERE read = 0").fetchone()[0])

    def mark_read(self, notification_id: str) -> bool:
        with self.store.lock:
            conn = self.store.connect()
            with conn:
                cur = conn.execute(
                    "UPDATE notifications SET read = 1 WHERE id = ?",
                    (notification_id,),
                )
                return cur.rowcount > 0

    def mark_all_read(self) -> int:
        with self.store.lock:
            conn = self.store.connect()
            with conn:
                cur = conn.execute("UPDATE notifications SET read = 1 WHERE read = 0")
                return int(cur.rowcount)

    def attach_to_event_bus(self, bus: Any = None) -> None:
        target = bus or self.event_bus
        if target is None or self._subscribed:
            return
        self.event_bus = target

        def _on_task_update(payload: Any) -> None:
            if not isinstance(payload, dict):
                return
            ev = payload.get("event_type", "")
            tid = payload.get("task_id", "")
            if ev == "task_completed":
                self.emit("task", "Task Completed", f"Task {tid} finished successfully.", severity="success", metadata=payload)
            elif ev == "task_failed":
                self.emit("task", "Task Failed", f"Task {tid} failed.", severity="error", metadata=payload)

        def _on_approval(payload: Any) -> None:
            if not isinstance(payload, dict):
                return
            act = payload.get("action", "action")
            self.emit("approval", "Approval Required", f"Action '{act}' requires your approval.", severity="approval", metadata=payload)

        def _on_error(msg: Any) -> None:
            self.emit("system", "Runtime Error", str(msg)[:300], severity="error")

        target.subscribe("task_update", _on_task_update)
        target.subscribe("approval_required", _on_approval)
        target.subscribe("error", _on_error)
        self._subscribed = True
