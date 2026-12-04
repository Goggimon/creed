from __future__ import annotations

import json
import re
import uuid
from datetime import datetime
from typing import Any, Optional

from infrastructure.v4_store import SQLiteV4Store

_VAR_PATTERN = re.compile(r"\{\{\s*([a-zA-Z0-9_]+)\s*\}\}")

BUILTIN_WORKFLOW_TEMPLATES: list[dict[str, Any]] = [
    {
        "name": "Research & Report",
        "description": "Create a persistent research session and compare collected sources.",
        "tags": ["research", "template"],
        "variables": {"topic": "Apple Silicon Local LLMs", "title": "Research Session"},
        "steps": [
            {"id": "s0", "name": "Create Research Session", "tool": "research_create_session", "args": {"title": "{{title}}", "topic": "{{topic}}"}, "depends_on": []},
            {"id": "s1", "name": "Inspect Desktop Context", "tool": "mac_desktop_context", "args": {}, "depends_on": ["s0"]},
        ],
    },
    {
        "name": "Document Summarization",
        "description": "Inspect file metadata and extract document text from an authorized path.",
        "tags": ["documents", "template"],
        "variables": {"path": "~/Documents"},
        "steps": [
            {"id": "s0", "name": "Inspect File Info", "tool": "fs_file_info", "args": {"path": "{{path}}"}, "depends_on": []},
            {"id": "s1", "name": "Read Document", "tool": "fs_read_file", "args": {"path": "{{path}}"}, "depends_on": ["s0"]},
        ],
    },
    {
        "name": "Codebase Audit",
        "description": "Summarize project structure, check Python syntax via AST, and inspect git status.",
        "tags": ["coding", "template"],
        "variables": {"directory": "~/Documents"},
        "steps": [
            {"id": "s0", "name": "Project Summary", "tool": "code_project_summary", "args": {"path": "{{directory}}"}, "depends_on": []},
            {"id": "s1", "name": "Syntax Check", "tool": "code_check_syntax", "args": {"path": "{{directory}}"}, "depends_on": ["s0"]},
            {"id": "s2", "name": "Git Status", "tool": "code_git_status", "args": {"path": "{{directory}}"}, "depends_on": ["s1"]},
        ],
    },
    {
        "name": "Project Initialization",
        "description": "Create a project directory (approval-gated) and verify its contents.",
        "tags": ["projects", "template"],
        "variables": {"directory": "~/Documents/NewProject"},
        "steps": [
            {"id": "s0", "name": "Create Project Folder", "tool": "fs_mkdir", "args": {"path": "{{directory}}"}, "depends_on": [], "requires_approval": True},
            {"id": "s1", "name": "Verify Directory", "tool": "fs_list_dir", "args": {"path": "{{directory}}"}, "depends_on": ["s0"]},
        ],
    },
    {
        "name": "File Organization",
        "description": "Classify files in a target directory and preview category organization safely.",
        "tags": ["files", "template"],
        "variables": {"directory": "~/Downloads"},
        "steps": [
            {"id": "s0", "name": "Classify Files", "tool": "fs_classify_files", "args": {"path": "{{directory}}"}, "depends_on": []},
            {"id": "s1", "name": "Dry-Run Organize Preview", "tool": "fs_batch_organize_preview", "args": {"path": "{{directory}}"}, "depends_on": ["s0"]},
        ],
    },
    {
        "name": "Meeting Preparation",
        "description": "Check recent notes/snippets and verify Mac system readiness.",
        "tags": ["productivity", "template"],
        "variables": {"topic": "meeting"},
        "steps": [
            {"id": "s0", "name": "Search Snippets", "tool": "clip_search_snippets", "args": {"query": "{{topic}}"}, "depends_on": []},
            {"id": "s1", "name": "System Readiness", "tool": "mac_system_info", "args": {}, "depends_on": []},
        ],
    },
    {
        "name": "Information Extraction",
        "description": "Extract Markdown or CSV/TSV tables from an authorized document.",
        "tags": ["documents", "template"],
        "variables": {"path": "~/Documents/data.md"},
        "steps": [
            {"id": "s0", "name": "Extract Tables", "tool": "doc_extract_tables", "args": {"path": "{{path}}"}, "depends_on": []},
        ],
    },
    {
        "name": "Multi-Document Comparison",
        "description": "Compare two authorized documents and compute similarity + unified diff.",
        "tags": ["documents", "template"],
        "variables": {"path_a": "~/Documents/a.md", "path_b": "~/Documents/b.md"},
        "steps": [
            {"id": "s0", "name": "Compare Documents", "tool": "doc_compare", "args": {"path_a": "{{path_a}}", "path_b": "{{path_b}}"}, "depends_on": []},
        ],
    },
    {
        "name": "Daily Briefing",
        "description": "Collect live read-only system metrics and recently modified files.",
        "tags": ["briefing", "template"],
        "variables": {"directory": "~/Documents"},
        "steps": [
            {"id": "s0", "name": "System Metrics", "tool": "mac_system_metrics", "args": {}, "depends_on": []},
            {"id": "s1", "name": "Recent Files", "tool": "fs_find_recent", "args": {"path": "{{directory}}", "days": 2}, "depends_on": []},
        ],
    },
    {
        "name": "Workspace Cleanup Preview",
        "description": "Scan Downloads for duplicates and preview organization without moving files.",
        "tags": ["files", "template"],
        "variables": {"directory": "~/Downloads"},
        "steps": [
            {"id": "s0", "name": "Scan & Classify", "tool": "fs_classify_files", "args": {"path": "{{directory}}"}, "depends_on": []},
            {"id": "s1", "name": "Cleanup Dry-Run", "tool": "fs_batch_organize_preview", "args": {"path": "{{directory}}"}, "depends_on": ["s0"]},
        ],
    },
]


def _render_value(val: Any, variables: dict[str, Any]) -> Any:
    if isinstance(val, str):
        def _sub(match: re.Match) -> str:
            key = match.group(1)
            return str(variables.get(key, match.group(0)))
        return _VAR_PATTERN.sub(_sub, val)
    if isinstance(val, list):
        return [_render_value(v, variables) for v in val]
    if isinstance(val, dict):
        return {k: _render_value(v, variables) for k, v in val.items()}
    return val


class WorkflowEngineV2:
    """
    CREED V4 Executable Workflow Ecosystem.
    Supports 10 built-in templates, typed variables, DAG dependencies,
    conditional branches, retries, approval enforcement, versioning,
    duplication, rollback, import/export, and persistent run history.
    """

    def __init__(self, store: SQLiteV4Store, tools: Any = None) -> None:
        self.store = store
        self.tools = tools
        self.store.initialize()

    def seed_templates(self) -> int:
        inserted = 0
        with self.store.lock:
            conn = self.store.connect()
            existing_names = {
                r[0] for r in conn.execute("SELECT name FROM workflow_defs").fetchall()
            }
            now = datetime.now().isoformat()
            with conn:
                for tpl in BUILTIN_WORKFLOW_TEMPLATES:
                    if tpl["name"] in existing_names:
                        continue
                    wid = f"wf_{uuid.uuid4().hex[:8]}"
                    conn.execute(
                        """
                        INSERT INTO workflow_defs
                            (id, name, description, version, variables_json, steps_json, tags_json, is_template, created_at, updated_at)
                        VALUES (?, ?, ?, 1, ?, ?, ?, 1, ?, ?)
                        """,
                        (
                            wid,
                            tpl["name"],
                            tpl["description"],
                            json.dumps(tpl["variables"]),
                            json.dumps(tpl["steps"]),
                            json.dumps(tpl["tags"]),
                            now,
                            now,
                        ),
                    )
                    conn.execute(
                        """
                        INSERT INTO workflow_versions (id, workflow_id, version, variables_json, steps_json, change_note, created_at)
                        VALUES (?, ?, 1, ?, ?, 'Built-in template v1', ?)
                        """,
                        (f"wfv_{uuid.uuid4().hex[:8]}", wid, json.dumps(tpl["variables"]), json.dumps(tpl["steps"]), now),
                    )
                    inserted += 1
        return inserted

    @staticmethod
    def _row_to_wf(row: Any) -> dict[str, Any]:
        d = dict(row)
        d["variables"] = json.loads(d.pop("variables_json", "{}") or "{}")
        d["steps"] = json.loads(d.pop("steps_json", "[]") or "[]")
        d["tags"] = json.loads(d.pop("tags_json", "[]") or "[]")
        d["is_template"] = bool(d.get("is_template", 0))
        return d

    def validate_steps(self, steps: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if not isinstance(steps, list) or not steps:
            raise ValueError("Workflow must contain at least one step.")
        if len(steps) > 20:
            raise ValueError("Workflow cannot exceed 20 steps.")
        seen_ids: set[str] = set()
        normalized: list[dict[str, Any]] = []
        for idx, raw in enumerate(steps):
            if not isinstance(raw, dict):
                raise ValueError(f"Step {idx} must be an object.")
            sid = str(raw.get("id") or f"s{idx}").strip()
            if sid in seen_ids:
                raise ValueError(f"Duplicate step id '{sid}'.")
            tool = str(raw.get("tool") or "").strip()
            if not tool:
                raise ValueError(f"Step '{sid}' is missing a tool name.")
            deps = [str(d).strip() for d in (raw.get("depends_on") or []) if str(d).strip()]
            for d in deps:
                if d not in seen_ids:
                    raise ValueError(f"Step '{sid}' depends on unknown or forward step '{d}'.")
            seen_ids.add(sid)
            normalized.append(
                {
                    "id": sid,
                    "name": str(raw.get("name") or tool).strip(),
                    "tool": tool,
                    "args": dict(raw.get("args") or {}),
                    "depends_on": deps,
                    "condition_contains": str(raw.get("condition_contains") or "").strip(),
                    "max_attempts": max(1, min(int(raw.get("max_attempts") or 1), 3)),
                    "requires_approval": bool(raw.get("requires_approval", False)),
                }
            )
        return normalized

    def list_workflows(self, templates_only: bool = False) -> list[dict[str, Any]]:
        with self.store.lock:
            conn = self.store.connect()
            if templates_only:
                rows = conn.execute("SELECT * FROM workflow_defs WHERE is_template = 1 ORDER BY name ASC").fetchall()
            else:
                rows = conn.execute("SELECT * FROM workflow_defs ORDER BY is_template ASC, updated_at DESC").fetchall()
            return [self._row_to_wf(r) for r in rows]

    def get_workflow(self, workflow_id: str) -> Optional[dict[str, Any]]:
        with self.store.lock:
            conn = self.store.connect()
            row = conn.execute(
                "SELECT * FROM workflow_defs WHERE id = ? OR LOWER(name) = LOWER(?)",
                (workflow_id, workflow_id),
            ).fetchone()
            return self._row_to_wf(row) if row else None

    def create_workflow(
        self,
        name: str,
        description: str,
        steps: list[dict[str, Any]],
        *,
        variables: Optional[dict[str, Any]] = None,
        tags: Optional[list[str]] = None,
        is_template: bool = False,
    ) -> dict[str, Any]:
        clean_name = (name or "").strip()
        if not clean_name:
            raise ValueError("Workflow name is required.")
        norm_steps = self.validate_steps(steps)
        vars_dict = dict(variables or {})
        tag_list = sorted({str(t).strip().lower() for t in (tags or []) if str(t).strip()})
        wid = f"wf_{uuid.uuid4().hex[:8]}"
        now = datetime.now().isoformat()

        with self.store.lock:
            conn = self.store.connect()
            with conn:
                conn.execute(
                    """
                    INSERT INTO workflow_defs
                        (id, name, description, version, variables_json, steps_json, tags_json, is_template, created_at, updated_at)
                    VALUES (?, ?, ?, 1, ?, ?, ?, ?, ?, ?)
                    """,
                    (wid, clean_name, (description or "").strip(), json.dumps(vars_dict), json.dumps(norm_steps), json.dumps(tag_list), 1 if is_template else 0, now, now),
                )
                conn.execute(
                    """
                    INSERT INTO workflow_versions (id, workflow_id, version, variables_json, steps_json, change_note, created_at)
                    VALUES (?, ?, 1, ?, ?, 'Initial version', ?)
                    """,
                    (f"wfv_{uuid.uuid4().hex[:8]}", wid, json.dumps(vars_dict), json.dumps(norm_steps), now),
                )
        return self.get_workflow(wid)  # type: ignore[return-value]

    def update_workflow(
        self,
        workflow_id: str,
        *,
        description: Optional[str] = None,
        steps: Optional[list[dict[str, Any]]] = None,
        variables: Optional[dict[str, Any]] = None,
        change_note: str = "Updated workflow",
    ) -> dict[str, Any]:
        wf = self.get_workflow(workflow_id)
        if not wf:
            raise KeyError(f"Workflow '{workflow_id}' not found.")
        new_desc = wf["description"] if description is None else description.strip()
        new_steps = wf["steps"] if steps is None else self.validate_steps(steps)
        new_vars = wf["variables"] if variables is None else dict(variables)
        new_ver = int(wf["version"]) + 1
        now = datetime.now().isoformat()

        with self.store.lock:
            conn = self.store.connect()
            with conn:
                conn.execute(
                    """
                    UPDATE workflow_defs
                    SET description = ?, version = ?, variables_json = ?, steps_json = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (new_desc, new_ver, json.dumps(new_vars), json.dumps(new_steps), now, wf["id"]),
                )
                conn.execute(
                    """
                    INSERT INTO workflow_versions (id, workflow_id, version, variables_json, steps_json, change_note, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (f"wfv_{uuid.uuid4().hex[:8]}", wf["id"], new_ver, json.dumps(new_vars), json.dumps(new_steps), change_note, now),
                )
        return self.get_workflow(wf["id"])  # type: ignore[return-value]

    def list_versions(self, workflow_id: str) -> list[dict[str, Any]]:
        wf = self.get_workflow(workflow_id)
        if not wf:
            return []
        with self.store.lock:
            conn = self.store.connect()
            rows = conn.execute(
                "SELECT * FROM workflow_versions WHERE workflow_id = ? ORDER BY version DESC",
                (wf["id"],),
            ).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["variables"] = json.loads(d.pop("variables_json", "{}") or "{}")
                d["steps"] = json.loads(d.pop("steps_json", "[]") or "[]")
                out.append(d)
            return out

    def rollback_workflow(self, workflow_id: str, target_version: int) -> dict[str, Any]:
        versions = self.list_versions(workflow_id)
        match = next((v for v in versions if int(v["version"]) == int(target_version)), None)
        if not match:
            raise KeyError(f"Version {target_version} not found for workflow '{workflow_id}'.")
        return self.update_workflow(
            workflow_id,
            steps=match["steps"],
            variables=match["variables"],
            change_note=f"Rolled back to version {target_version}",
        )

    def duplicate_workflow(self, workflow_id: str, new_name: str) -> dict[str, Any]:
        wf = self.get_workflow(workflow_id)
        if not wf:
            raise KeyError(f"Workflow '{workflow_id}' not found.")
        return self.create_workflow(
            name=new_name,
            description=wf["description"],
            steps=wf["steps"],
            variables=wf["variables"],
            tags=[t for t in wf["tags"] if t != "template"],
            is_template=False,
        )

    def export_workflow(self, workflow_id: str) -> dict[str, Any]:
        wf = self.get_workflow(workflow_id)
        if not wf:
            raise KeyError(f"Workflow '{workflow_id}' not found.")
        return {
            "schema": "creed.workflow.v2",
            "name": wf["name"],
            "description": wf["description"],
            "version": wf["version"],
            "variables": wf["variables"],
            "steps": wf["steps"],
            "tags": wf["tags"],
        }

    def import_workflow(self, payload: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(payload, dict) or not payload.get("name") or not payload.get("steps"):
            raise ValueError("Invalid workflow import payload: 'name' and 'steps' are required.")
        return self.create_workflow(
            name=str(payload["name"]),
            description=str(payload.get("description") or ""),
            steps=list(payload["steps"]),
            variables=dict(payload.get("variables") or {}),
            tags=list(payload.get("tags") or []),
            is_template=False,
        )

    def delete_workflow(self, workflow_id: str) -> bool:
        wf = self.get_workflow(workflow_id)
        if not wf:
            return False
        with self.store.lock:
            conn = self.store.connect()
            with conn:
                cur = conn.execute("DELETE FROM workflow_defs WHERE id = ?", (wf["id"],))
                return cur.rowcount > 0

    def list_runs(self, workflow_id: str = "", limit: int = 30) -> list[dict[str, Any]]:
        with self.store.lock:
            conn = self.store.connect()
            if workflow_id.strip():
                rows = conn.execute(
                    "SELECT * FROM workflow_runs WHERE workflow_id = ? ORDER BY started_at DESC LIMIT ?",
                    (workflow_id.strip(), max(1, min(int(limit), 100))),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM workflow_runs ORDER BY started_at DESC LIMIT ?",
                    (max(1, min(int(limit), 100)),),
                ).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["variables"] = json.loads(d.pop("variables_json", "{}") or "{}")
                d["results"] = json.loads(d.pop("results_json", "[]") or "[]")
                out.append(d)
            return out

    async def execute_workflow(
        self,
        workflow_id: str,
        *,
        variables: Optional[dict[str, Any]] = None,
        project_id: str = "",
        tools: Any = None,
    ) -> dict[str, Any]:
        wf = self.get_workflow(workflow_id)
        if not wf:
            raise KeyError(f"Workflow '{workflow_id}' not found.")
        reg = tools if tools is not None else self.tools
        if reg is None:
            raise RuntimeError("ToolRegistry is required to execute workflows.")

        merged_vars = {**wf["variables"], **dict(variables or {})}
        run_id = f"wfrun_{uuid.uuid4().hex[:8]}"
        started_at = datetime.now().isoformat()
        results: list[dict[str, Any]] = []
        step_outputs: dict[str, str] = {}
        status = "succeeded"
        run_error = ""

        for step in wf["steps"]:
            sid = step["id"]
            cond = step.get("condition_contains", "")
            if cond and step.get("depends_on"):
                prev_text = " ".join(step_outputs.get(d, "") for d in step["depends_on"])
                if cond.lower() not in prev_text.lower():
                    results.append({"step_id": sid, "name": step["name"], "tool": step["tool"], "status": "skipped", "result": f"Condition '{cond}' not met."})
                    continue

            resolved_vars = {**merged_vars, **{f"step_{k}": v for k, v in step_outputs.items()}}
            args = _render_value(step.get("args", {}), resolved_vars)

            decision = reg.authorize(step["tool"], args)
            if not decision.allowed:
                status = "failed"
                run_error = f"Step '{step['name']}' denied: {decision.reason}"
                results.append({"step_id": sid, "name": step["name"], "tool": step["tool"], "status": "denied", "result": decision.reason})
                break
            if decision.requires_approval or step.get("requires_approval"):
                status = "waiting_for_approval"
                run_error = f"Step '{step['name']}' ({step['tool']}) requires user approval before execution."
                results.append({"step_id": sid, "name": step["name"], "tool": step["tool"], "status": "approval_required", "result": decision.reason})
                break

            last_out = ""
            ok = False
            for _attempt in range(max(1, int(step.get("max_attempts", 1)))):
                try:
                    last_out = str(await reg.execute(step["tool"], args))
                    ok = True
                    break
                except Exception as exc:
                    last_out = f"Error: {exc}"
            step_outputs[sid] = last_out
            results.append({
                "step_id": sid,
                "name": step["name"],
                "tool": step["tool"],
                "status": "succeeded" if ok else "failed",
                "result": last_out[:800],
            })
            if not ok:
                status = "failed"
                run_error = last_out
                break

        completed_at = datetime.now().isoformat()
        with self.store.lock:
            conn = self.store.connect()
            with conn:
                conn.execute(
                    """
                    INSERT INTO workflow_runs
                        (id, workflow_id, workflow_name, version, project_id, status, variables_json, results_json, error, started_at, completed_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        run_id,
                        wf["id"],
                        wf["name"],
                        wf["version"],
                        project_id,
                        status,
                        json.dumps(merged_vars),
                        json.dumps(results),
                        run_error,
                        started_at,
                        completed_at,
                    ),
                )

        return {
            "id": run_id,
            "workflow_id": wf["id"],
            "workflow_name": wf["name"],
            "version": wf["version"],
            "status": status,
            "results": results,
            "error": run_error,
            "started_at": started_at,
            "completed_at": completed_at,
        }
