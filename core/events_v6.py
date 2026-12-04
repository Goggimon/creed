from __future__ import annotations

import json
import uuid
from datetime import datetime
from typing import Any, Optional

from infrastructure.v4_store import SQLiteV4Store


class EventStore:
    """
    CREED V6 Typed Persistent Event Architecture.
    Persists significant operational events with correlation IDs,
    duplicate suppression, and a bounded 500-row retention policy.
    """

    RETENTION_LIMIT = 500

    def __init__(self, store: SQLiteV4Store, event_bus: Any = None) -> None:
        self.store = store
        self.store.initialize()
        self.event_bus = event_bus
        self._last_sig: tuple[str, str, str] = ("", "", "")
        self._subscribed = False

    def record(
        self,
        event_type: str,
        source: str,
        *,
        entity_id: str = "",
        correlation_id: str = "",
        payload: Optional[dict[str, Any]] = None,
    ) -> Optional[dict[str, Any]]:
        etype = (event_type or "system").strip().lower()
        src = (source or "core").strip()
        ent = (entity_id or "").strip()
        sig = (etype, src, f"{ent}:{json.dumps(payload or {}, sort_keys=True)[:120]}")
        if sig == self._last_sig:
            return None
        self._last_sig = sig

        eid = f"evt_{uuid.uuid4().hex[:8]}"
        ts = datetime.now().isoformat()
        data = dict(payload or {})
        with self.store.lock:
            conn = self.store.connect()
            with conn:
                conn.execute(
                    """
                    INSERT INTO event_log (id, event_type, source, entity_id, correlation_id, payload_json, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (eid, etype, src, ent, (correlation_id or "").strip(), json.dumps(data), ts),
                )
                conn.execute(
                    f"""
                    DELETE FROM event_log
                    WHERE id NOT IN (SELECT id FROM event_log ORDER BY created_at DESC LIMIT {self.RETENTION_LIMIT})
                    """
                )
        return {
            "id": eid,
            "event_type": etype,
            "source": src,
            "entity_id": ent,
            "correlation_id": (correlation_id or "").strip(),
            "payload": data,
            "created_at": ts,
        }

    def list_events(
        self,
        *,
        event_type: str = "",
        entity_id: str = "",
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        clauses = []
        params: list[Any] = []
        if event_type.strip():
            clauses.append("event_type = ?")
            params.append(event_type.strip().lower())
        if entity_id.strip():
            clauses.append("entity_id = ?")
            params.append(entity_id.strip())
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        params.append(max(1, min(int(limit), 200)))
        with self.store.lock:
            conn = self.store.connect()
            rows = conn.execute(
                f"SELECT * FROM event_log {where} ORDER BY created_at DESC LIMIT ?",
                params,
            ).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["payload"] = json.loads(d.pop("payload_json", "{}") or "{}")
                out.append(d)
            return out

    def attach_to_event_bus(self, bus: Any = None) -> None:
        target = bus or self.event_bus
        if target is None or self._subscribed:
            return
        self.event_bus = target

        def _on_task(payload: Any) -> None:
            if isinstance(payload, dict):
                self.record(
                    f"task.{payload.get('event_type', 'update')}",
                    "TaskOrchestrator",
                    entity_id=str(payload.get("task_id", "")),
                    correlation_id=str(payload.get("conversation_id", "")),
                    payload=payload,
                )

        def _on_approval(payload: Any) -> None:
            if isinstance(payload, dict):
                self.record(
                    "approval.requested",
                    "ApprovalManager",
                    entity_id=str(payload.get("approval_id", "")),
                    correlation_id=str(payload.get("task_id", "")),
                    payload={"action": payload.get("action", ""), "why": payload.get("why", "")},
                )

        def _on_tool(payload: Any) -> None:
            if isinstance(payload, dict) and payload.get("status") in ("done", "denied", "rejected"):
                self.record(
                    f"tool.{payload.get('status')}",
                    "ToolRegistry",
                    entity_id=str(payload.get("name", "")),
                    payload={"name": payload.get("name", ""), "verification": payload.get("verification", "")},
                )

        target.subscribe("task_update", _on_task)
        target.subscribe("approval_required", _on_approval)
        target.subscribe("tool_event", _on_tool)
        self._subscribed = True
