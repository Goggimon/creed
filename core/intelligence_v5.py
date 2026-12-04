from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Optional

from infrastructure.v4_store import SQLiteV4Store


@dataclass(frozen=True)
class ReasoningProfile:
    name: str
    description: str
    max_plan_steps: int
    memory_limit: int
    context_budget_chars: int
    verification_level: str  # "light" | "standard" | "strict"
    allow_parallel_readonly: bool
    preferred_strategy: str  # "FAST" | "STANDARD" | "DEEP" | "RESEARCH" | "EXECUTION" | "RECOVERY"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


REASONING_PROFILES: dict[str, ReasoningProfile] = {
    "Instant": ReasoningProfile(
        name="Instant",
        description="Minimal planning, fast model tier, short context retrieval.",
        max_plan_steps=2,
        memory_limit=3,
        context_budget_chars=600,
        verification_level="light",
        allow_parallel_readonly=False,
        preferred_strategy="FAST",
    ),
    "Balanced": ReasoningProfile(
        name="Balanced",
        description="Standard planning, relevant memory retrieval, moderate verification.",
        max_plan_steps=6,
        memory_limit=6,
        context_budget_chars=1400,
        verification_level="standard",
        allow_parallel_readonly=True,
        preferred_strategy="STANDARD",
    ),
    "Deep": ReasoningProfile(
        name="Deep",
        description="Multi-stage planning, expanded context, alternative evaluation, strict verification.",
        max_plan_steps=12,
        memory_limit=12,
        context_budget_chars=2800,
        verification_level="strict",
        allow_parallel_readonly=True,
        preferred_strategy="DEEP",
    ),
    "Research": ReasoningProfile(
        name="Research",
        description="Source gathering, claim extraction, contradiction checks, and citation preservation.",
        max_plan_steps=10,
        memory_limit=10,
        context_budget_chars=2400,
        verification_level="strict",
        allow_parallel_readonly=True,
        preferred_strategy="RESEARCH",
    ),
    "Engineering": ReasoningProfile(
        name="Engineering",
        description="Repository understanding, AST symbol checks, safe edits, and regression testing.",
        max_plan_steps=12,
        memory_limit=10,
        context_budget_chars=2600,
        verification_level="strict",
        allow_parallel_readonly=True,
        preferred_strategy="DEEP",
    ),
    "Planning": ReasoningProfile(
        name="Planning",
        description="Hierarchical task decomposition, dependency mapping, and approval previews.",
        max_plan_steps=12,
        memory_limit=8,
        context_budget_chars=2000,
        verification_level="standard",
        allow_parallel_readonly=True,
        preferred_strategy="DEEP",
    ),
    "Execution": ReasoningProfile(
        name="Execution",
        description="Structured tool orchestration with strict approval checks and verification.",
        max_plan_steps=10,
        memory_limit=6,
        context_budget_chars=1500,
        verification_level="strict",
        allow_parallel_readonly=True,
        preferred_strategy="EXECUTION",
    ),
    "Recovery": ReasoningProfile(
        name="Recovery",
        description="Failure diagnosis, state inspection, plan revision, and controlled retry.",
        max_plan_steps=6,
        memory_limit=8,
        context_budget_chars=1800,
        verification_level="strict",
        allow_parallel_readonly=False,
        preferred_strategy="RECOVERY",
    ),
}


def get_reasoning_profile(name: str = "Balanced") -> ReasoningProfile:
    key = (name or "Balanced").strip()
    for pname, prof in REASONING_PROFILES.items():
        if pname.lower() == key.lower():
            return prof
    return REASONING_PROFILES["Balanced"]


class ContextAssembler:
    """
    Bounded V5 Context Assembler.
    Combines active project context, Memory V3 retrieval, and open tasks
    within the active ReasoningProfile's character budget.
    """

    def __init__(
        self,
        *,
        projects: Any = None,
        memory_v2: Any = None,
        work_manager: Any = None,
    ) -> None:
        self.projects = projects
        self.memory_v2 = memory_v2
        self.work_manager = work_manager

    def assemble(
        self,
        prompt: str,
        *,
        profile_name: str = "Balanced",
        project_id: Optional[str] = None,
    ) -> dict[str, Any]:
        profile = get_reasoning_profile(profile_name)
        budget = profile.context_budget_chars
        blocks: list[str] = []
        used = 0
        resolved_project = None

        if self.projects is not None:
            resolved_project = (
                self.projects.get_project(project_id)
                if project_id
                else self.projects.infer_project_for_prompt(prompt)
            )
            if resolved_project:
                p_ctx = self.projects.build_project_context(resolved_project["id"], max_chars=budget // 2)
                if p_ctx:
                    blocks.append(p_ctx)
                    used += len(p_ctx)

        if self.memory_v2 is not None and used < budget:
            rem = max(200, budget - used)
            pid = resolved_project["id"] if resolved_project else ""
            m_ctx = self.memory_v2.build_context_budget(
                prompt,
                project_id=pid,
                max_chars=rem,
                limit=profile.memory_limit,
            )
            if m_ctx:
                blocks.append(m_ctx)
                used += len(m_ctx)

        if self.work_manager is not None and used + 120 < budget:
            pid = resolved_project["id"] if resolved_project else ""
            open_tasks = self.work_manager.list_tasks(project_id=pid, status="open", limit=5)
            if open_tasks:
                t_lines = ["[OPEN WORK TASKS]"] + [
                    f"- [{t['priority']}] {t['title']}" + (f" (due {t['deadline']})" if t.get("deadline") else "")
                    for t in open_tasks
                ] + ["[END OPEN WORK TASKS]"]
                t_block = "\n".join(t_lines)
                if used + len(t_block) <= budget + 100:
                    blocks.append(t_block)
                    used += len(t_block)

        return {
            "profile": profile.to_dict(),
            "project_id": resolved_project["id"] if resolved_project else "",
            "project_name": resolved_project["name"] if resolved_project else "",
            "context_text": "\n\n".join(blocks),
            "chars_used": used,
        }


class UnifiedSearchEngine:
    """
    CREED V5 Unified Search across Projects, Memory V3, Research Sessions/Sources,
    Workflows V2, Unified Tasks, and Clipboard Snippets with source identity & nav target.
    """

    def __init__(self, store: SQLiteV4Store) -> None:
        self.store = store
        self.store.initialize()

    def search(self, query: str, *, limit: int = 30) -> list[dict[str, Any]]:
        q = (query or "").strip()
        if not q:
            return []
        pat = f"%{q}%"
        cap = max(1, min(int(limit), 100))
        results: list[dict[str, Any]] = []

        with self.store.lock:
            conn = self.store.connect()

            for r in conn.execute(
                "SELECT id, name, description, workspace FROM projects WHERE name LIKE ? OR description LIKE ? LIMIT 10",
                (pat, pat),
            ).fetchall():
                results.append({
                    "kind": "project",
                    "id": r["id"],
                    "title": r["name"],
                    "snippet": r["description"][:160],
                    "nav_tab": 8,
                })

            for r in conn.execute(
                "SELECT id, category, content, project_id FROM memory_v2 WHERE content LIKE ? OR tags_json LIKE ? LIMIT 10",
                (pat, pat),
            ).fetchall():
                results.append({
                    "kind": "memory",
                    "id": r["id"],
                    "title": f"[{r['category']}] {r['content'][:60]}",
                    "snippet": r["content"][:160],
                    "nav_tab": 2,
                })

            for r in conn.execute(
                "SELECT id, title, topic FROM research_sessions WHERE title LIKE ? OR topic LIKE ? LIMIT 10",
                (pat, pat),
            ).fetchall():
                results.append({
                    "kind": "research",
                    "id": r["id"],
                    "title": r["title"],
                    "snippet": r["topic"][:160],
                    "nav_tab": 10,
                })

            for r in conn.execute(
                "SELECT id, name, description, version FROM workflow_defs WHERE name LIKE ? OR description LIKE ? LIMIT 10",
                (pat, pat),
            ).fetchall():
                results.append({
                    "kind": "workflow",
                    "id": r["id"],
                    "title": f"{r['name']} (v{r['version']})",
                    "snippet": r["description"][:160],
                    "nav_tab": 9,
                })

            for r in conn.execute(
                "SELECT id, title, description, status, priority FROM unified_tasks WHERE title LIKE ? OR description LIKE ? LIMIT 10",
                (pat, pat),
            ).fetchall():
                results.append({
                    "kind": "task",
                    "id": r["id"],
                    "title": f"[{r['priority']}/{r['status']}] {r['title']}",
                    "snippet": r["description"][:160],
                    "nav_tab": 3,
                })

            for r in conn.execute(
                "SELECT id, kind, title, content FROM clipboard_snippets WHERE title LIKE ? OR content LIKE ? LIMIT 10",
                (pat, pat),
            ).fetchall():
                results.append({
                    "kind": "clipboard",
                    "id": r["id"],
                    "title": f"[{r['kind']}] {r['title']}",
                    "snippet": r["content"][:160],
                    "nav_tab": 5,
                })

        return results[:cap]
