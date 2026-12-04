from __future__ import annotations

import json
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any, Optional

from core.ports.tasks import ExecutionStatus
from core.verifier import VerificationEngine
from infrastructure.v4_store import SQLiteV4Store


@dataclass
class AgentRoleSpec:
    role: str
    responsibility: str
    allowed_prefixes: tuple[str, ...]
    max_context_chars: int = 2000


AGENT_ROLES: dict[str, AgentRoleSpec] = {
    "research_agent": AgentRoleSpec(
        role="research_agent",
        responsibility="Web retrieval, source collection, claim tracking, and comparison.",
        allowed_prefixes=("web_", "research_"),
        max_context_chars=2400,
    ),
    "coding_agent": AgentRoleSpec(
        role="coding_agent",
        responsibility="Repository inspection, AST symbol indexing, syntax checks, git status, and approved tests.",
        allowed_prefixes=("code_", "fs_read_file", "fs_grep_content", "fs_list_dir"),
        max_context_chars=2600,
    ),
    "document_agent": AgentRoleSpec(
        role="document_agent",
        responsibility="Document extraction, comparison, table parsing, and approved report generation.",
        allowed_prefixes=("doc_", "fs_read_file", "fs_file_info", "img_"),
        max_context_chars=2200,
    ),
    "system_operator_agent": AgentRoleSpec(
        role="system_operator_agent",
        responsibility="Read-only desktop/system telemetry, capability checks, and approved macOS controls.",
        allowed_prefixes=("mac_", "fs_classify_files", "fs_batch_organize_preview", "clip_"),
        max_context_chars=1600,
    ),
    "verification_agent": AgentRoleSpec(
        role="verification_agent",
        responsibility="Independent evidence-based verification of files, syntax, and outputs.",
        allowed_prefixes=("fs_file_info", "fs_list_dir", "code_check_syntax", "mac_system_metrics"),
        max_context_chars=1400,
    ),
}


@dataclass
class AgentMessage:
    id: str
    task_id: str
    agent_role: str
    operation: str
    bounded_context: str = ""
    status: str = "pending"  # pending | completed | approval_required | denied | verification_failed | failed
    output: str = ""
    evidence: str = ""
    error: str = ""
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class PlanRevisionService:
    """Persists explicit plan revisions without overwriting original task history."""

    def __init__(self, store: SQLiteV4Store) -> None:
        self.store = store
        self.store.initialize()

    def record_revision(
        self,
        task_id: str,
        reason: str,
        steps: list[dict[str, Any]],
    ) -> dict[str, Any]:
        clean_tid = (task_id or "").strip()
        clean_reason = (reason or "").strip()
        if not clean_tid or not clean_reason:
            raise ValueError("task_id and reason are required to record a plan revision.")
        rid = f"prev_{uuid.uuid4().hex[:8]}"
        now = datetime.now().isoformat()
        with self.store.lock:
            conn = self.store.connect()
            row = conn.execute(
                "SELECT COALESCE(MAX(version), 0) FROM plan_revisions WHERE task_id = ?",
                (clean_tid,),
            ).fetchone()
            next_ver = int(row[0]) + 1
            with conn:
                conn.execute(
                    """
                    INSERT INTO plan_revisions (id, task_id, version, reason, steps_json, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (rid, clean_tid, next_ver, clean_reason, json.dumps(list(steps or [])), now),
                )
        return {
            "id": rid,
            "task_id": clean_tid,
            "version": next_ver,
            "reason": clean_reason,
            "steps": list(steps or []),
            "created_at": now,
        }

    def list_revisions(self, task_id: str) -> list[dict[str, Any]]:
        with self.store.lock:
            conn = self.store.connect()
            rows = conn.execute(
                "SELECT * FROM plan_revisions WHERE task_id = ? ORDER BY version ASC",
                (task_id,),
            ).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["steps"] = json.loads(d.pop("steps_json", "[]") or "[]")
                out.append(d)
            return out


class AgentCoordinator:
    """
    V6 Central Specialized Agent Coordinator.
    Enforces role capability boundaries, host AuthorizationPolicy, bounded context
    handoffs, and independent evidence-based VerificationEngine checks.
    """

    def __init__(
        self,
        tools: Any,
        store: SQLiteV4Store,
        *,
        verifier: Optional[VerificationEngine] = None,
    ) -> None:
        self.tools = tools
        self.store = store
        self.verifier = verifier or VerificationEngine()
        self.revisions = PlanRevisionService(store)

    @staticmethod
    def list_roles() -> list[dict[str, Any]]:
        return [
            {
                "role": spec.role,
                "responsibility": spec.responsibility,
                "allowed_prefixes": list(spec.allowed_prefixes),
                "max_context_chars": spec.max_context_chars,
            }
            for spec in AGENT_ROLES.values()
        ]

    @staticmethod
    def _role_allows_tool(spec: AgentRoleSpec, tool_name: str) -> bool:
        return any(tool_name == p or tool_name.startswith(p) for p in spec.allowed_prefixes)

    async def dispatch(
        self,
        role: str,
        tool_name: str,
        args: Optional[dict[str, Any]] = None,
        *,
        task_id: str = "",
        context: str = "",
    ) -> AgentMessage:
        tid = task_id or f"collab_{uuid.uuid4().hex[:8]}"
        spec = AGENT_ROLES.get(role)
        if spec is None:
            return AgentMessage(
                id=f"amsg_{uuid.uuid4().hex[:8]}",
                task_id=tid,
                agent_role=role,
                operation=tool_name,
                status="denied",
                error=f"Unknown agent role '{role}'.",
            )

        bounded = (context or "")[: spec.max_context_chars]
        if not self._role_allows_tool(spec, tool_name):
            return AgentMessage(
                id=f"amsg_{uuid.uuid4().hex[:8]}",
                task_id=tid,
                agent_role=role,
                operation=tool_name,
                bounded_context=bounded,
                status="denied",
                error=f"Role '{role}' is not permitted to invoke tool '{tool_name}'.",
            )

        call_args = dict(args or {})
        decision = self.tools.authorize(tool_name, call_args)
        if not decision.allowed:
            return AgentMessage(
                id=f"amsg_{uuid.uuid4().hex[:8]}",
                task_id=tid,
                agent_role=role,
                operation=tool_name,
                bounded_context=bounded,
                status="denied",
                error=decision.reason,
            )
        if decision.requires_approval:
            return AgentMessage(
                id=f"amsg_{uuid.uuid4().hex[:8]}",
                task_id=tid,
                agent_role=role,
                operation=tool_name,
                bounded_context=bounded,
                status="approval_required",
                error=decision.reason,
            )

        try:
            raw_out = str(await self.tools.execute(tool_name, call_args))
            ver = self.verifier.verify(tool_name, call_args, raw_out)
            if ver.status == ExecutionStatus.VERIFICATION_FAILED:
                return AgentMessage(
                    id=f"amsg_{uuid.uuid4().hex[:8]}",
                    task_id=tid,
                    agent_role=role,
                    operation=tool_name,
                    bounded_context=bounded,
                    status="verification_failed",
                    output=raw_out[:1200],
                    evidence=ver.evidence,
                    error=f"Verification failed: {ver.evidence}",
                )
            return AgentMessage(
                id=f"amsg_{uuid.uuid4().hex[:8]}",
                task_id=tid,
                agent_role=role,
                operation=tool_name,
                bounded_context=bounded,
                status="completed",
                output=raw_out[:1200],
                evidence=ver.evidence,
            )
        except Exception as exc:
            return AgentMessage(
                id=f"amsg_{uuid.uuid4().hex[:8]}",
                task_id=tid,
                agent_role=role,
                operation=tool_name,
                bounded_context=bounded,
                status="failed",
                error=str(exc),
            )

    async def collaborate(
        self,
        steps: list[dict[str, Any]],
        *,
        task_id: str = "",
    ) -> dict[str, Any]:
        tid = task_id or f"collab_{uuid.uuid4().hex[:8]}"
        messages: list[dict[str, Any]] = []
        rolling_ctx = ""
        overall = "completed"

        for st in steps:
            role = str(st.get("role") or "")
            tool_name = str(st.get("tool") or "")
            args = dict(st.get("args") or {})
            msg = await self.dispatch(role, tool_name, args, task_id=tid, context=rolling_ctx)
            messages.append(msg.to_dict())
            if msg.status != "completed":
                overall = msg.status
                break
            rolling_ctx = f"{rolling_ctx}\n[{role}:{tool_name}] {msg.output[:400]}".strip()[-1600:]

        return {
            "task_id": tid,
            "status": overall,
            "messages": messages,
        }
