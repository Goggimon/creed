from __future__ import annotations

import json
import re
import uuid
from dataclasses import dataclass, field
from typing import Any, Optional

from core.ports.tasks import TaskStep
from core.tools import ToolRegistry

_MAX_PLAN_STEPS = 12

_NON_REVERSIBLE_ACTIONS = frozenset({"mac_close_app", "run_python_file"})


@dataclass
class ExecutionPlan:
    plan_id: str
    objective: str
    steps: list[TaskStep]
    source: str = "planner"
    notes: list[str] = field(default_factory=list)


class PlanValidationError(ValueError):
    """Raised when a generated or submitted execution plan violates DAG or step limits."""


class PlanningEngine:
    """
    Constrained Multi-Step Planning Engine (V4 Cross-Domain DAG Planner).
    Produces bounded, dependency-validated TaskStep DAGs and separates
    read-only discovery (which can run concurrently) from approval-gated modifications.
    """

    def __init__(self, tools: Optional[ToolRegistry] = None, max_steps: int = _MAX_PLAN_STEPS):
        self.tools = tools
        self.max_steps = max(1, int(max_steps))

    def validate_and_normalize(
        self,
        raw_steps: list[dict[str, Any]],
        objective: str,
        *,
        source: str = "planner",
    ) -> ExecutionPlan:
        if not raw_steps:
            raise PlanValidationError("Execution plan must contain at least one step.")
        if len(raw_steps) > self.max_steps:
            raise PlanValidationError(
                f"Execution plan exceeds maximum step limit ({len(raw_steps)} > {self.max_steps})."
            )

        steps: list[TaskStep] = []
        for idx, item in enumerate(raw_steps):
            name = str(item.get("name") or f"step_{idx}").strip()
            action = str(item.get("action") or "").strip()
            args = dict(item.get("args") or {})
            if not action:
                raise PlanValidationError(f"Step {idx} ('{name}') is missing an action.")

            if action != "agent_turn" and self.tools is not None and self.tools.get_tool(action) is None:
                raise PlanValidationError(f"Step {idx} references unknown tool '{action}'.")

            deps_raw = item.get("depends_on", [])
            deps = [int(d) for d in deps_raw] if isinstance(deps_raw, list) else []
            for d in deps:
                if d < 0 or d >= idx:
                    raise PlanValidationError(
                        f"Step {idx} has invalid dependency {d} (must be 0 <= dep < {idx})."
                    )

            requires_approval = bool(item.get("requires_approval", False))
            if action != "agent_turn" and self.tools is not None:
                dec = self.tools.authorize(action, args)
                if dec.requires_approval:
                    requires_approval = True

            reversible = bool(item.get("reversible", action not in _NON_REVERSIBLE_ACTIONS))
            steps.append(
                TaskStep(
                    step_index=idx,
                    name=name,
                    action=action,
                    args=args,
                    requires_approval=requires_approval,
                    idempotent=bool(item.get("idempotent", False)),
                    max_attempts=max(1, int(item.get("max_attempts", 1))),
                    depends_on=deps,
                    reversible=reversible,
                )
            )

        return ExecutionPlan(
            plan_id=f"plan-{uuid.uuid4().hex[:8]}",
            objective=objective.strip(),
            steps=steps,
            source=source,
        )

    def parse_llm_plan(self, raw_text: str, objective: str) -> ExecutionPlan:
        cleaned = (raw_text or "").strip()
        m = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned)
        if m:
            cleaned = m.group(1).strip()
        data = json.loads(cleaned)
        if isinstance(data, dict):
            raw_steps = data.get("steps", [])
        elif isinstance(data, list):
            raw_steps = data
        else:
            raise PlanValidationError("LLM plan must be a JSON object with 'steps' or a JSON list.")
        return self.validate_and_normalize(raw_steps, objective, source="llm")

    def build_plan(
        self,
        objective: str,
        *,
        session_id: str = "default",
        model: str = "",
        origin_tier: str = "local",
        privacy_classification: str = "public",
        privacy_flags: Optional[dict[str, Any]] = None,
        context_memories: str = "",
        work_context: str = "",
    ) -> ExecutionPlan:
        text = (objective or "").strip()
        lower = text.lower()
        target_dir = "~/Downloads" if "download" in lower else "~/Documents"
        agent_args: dict[str, Any] = {
            "prompt": text,
            "session_id": session_id,
            "model": "" if origin_tier == "cloud" else model,
            "origin_tier": origin_tier,
            "privacy_classification": privacy_classification,
            "privacy_flags": dict(privacy_flags or {}),
            "context_memories": context_memories,
            "work_context": work_context,
        }

        is_code_audit = any(
            kw in lower
            for kw in ("audit codebase", "codebase audit", "check syntax", "inspect repository", "analyze repo", "project summary")
        )
        if (
            is_code_audit
            and self.tools is not None
            and self.tools.get_tool("code_project_summary") is not None
            and self.tools.get_tool("code_check_syntax") is not None
        ):
            raw_steps: list[dict[str, Any]] = [
                {
                    "name": "summarize_project_structure",
                    "action": "code_project_summary",
                    "args": {"path": target_dir},
                    "depends_on": [],
                    "idempotent": True,
                    "reversible": True,
                },
                {
                    "name": "verify_python_syntax",
                    "action": "code_check_syntax",
                    "args": {"path": target_dir},
                    "depends_on": [],
                    "idempotent": True,
                    "reversible": True,
                },
                {
                    "name": "synthesize_codebase_audit",
                    "action": "agent_turn",
                    "args": agent_args,
                    "depends_on": [0, 1],
                    "reversible": True,
                },
            ]
            return self.validate_and_normalize(raw_steps, text, source="structured_code_audit_plan")

        is_research_report = (
            any(kw in lower for kw in ("research", "compare", "benchmark"))
            and any(kw in lower for kw in ("report", "comparison document", "save it", "workspace"))
        )
        if (
            is_research_report
            and self.tools is not None
            and self.tools.get_tool("research_create_session") is not None
        ):
            raw_steps = [
                {
                    "name": "initialize_research_session",
                    "action": "research_create_session",
                    "args": {"title": text[:60], "topic": text[:160]},
                    "depends_on": [],
                    "idempotent": False,
                    "reversible": True,
                },
                {
                    "name": "gather_and_synthesize_research",
                    "action": "agent_turn",
                    "args": agent_args,
                    "depends_on": [0],
                    "reversible": True,
                },
            ]
            return self.validate_and_normalize(raw_steps, text, source="structured_research_plan")

        is_file_or_org = any(
            kw in lower
            for kw in (
                "download",
                "document",
                "folder",
                "organise",
                "organize",
                "notes",
                "pdf",
                "file",
                "summarize",
                "summarise",
            )
        )

        if is_file_or_org and (self.tools is None or self.tools.get_tool("fs_list_dir") is not None):
            raw_steps = [
                {
                    "name": "inspect_authorized_directory",
                    "action": "fs_list_dir",
                    "args": {"path": target_dir},
                    "depends_on": [],
                    "idempotent": True,
                    "reversible": True,
                },
                {
                    "name": "classify_available_files",
                    "action": "fs_classify_files",
                    "args": {"path": target_dir},
                    "depends_on": [0],
                    "idempotent": True,
                    "reversible": True,
                },
                {
                    "name": "execute_objective_with_tools",
                    "action": "agent_turn",
                    "args": agent_args,
                    "depends_on": [1],
                    "reversible": True,
                },
            ]
            return self.validate_and_normalize(raw_steps, text, source="structured_file_plan")

        return self.validate_and_normalize(
            [
                {
                    "name": "execute_objective",
                    "action": "agent_turn",
                    "args": agent_args,
                    "depends_on": [],
                    "reversible": True,
                }
            ],
            text,
            source="single_objective_plan",
        )
