from __future__ import annotations

import json
import re
import shutil
import subprocess
import uuid
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from infrastructure.v4_store import SQLiteV4Store
from modules.file_intelligence import resolve_authorized_path

VALID_PROJECT_ITEM_KINDS = ("file", "note", "task", "research", "document", "workflow")
_SKIP_DIRS = {".git", ".venv", "venv", "node_modules", "__pycache__", ".mypy_cache", ".pytest_cache", "dist", "build"}


class ProjectManager:
    """
    Persistent Project Intelligence V2 subsystem for CREED V4–V6.
    Supports project profiles, timestamped codebase analysis, dependency/git
    detection, staleness checks, item linking, prompt inference, and cross-project queries.
    """

    def __init__(self, store: SQLiteV4Store) -> None:
        self.store = store
        self.store.initialize()

    @staticmethod
    def _row_to_project(row: Any) -> dict[str, Any]:
        d = dict(row)
        d["objectives"] = json.loads(d.pop("objectives_json", "[]") or "[]")
        d["config"] = json.loads(d.pop("config_json", "{}") or "{}")
        d["is_active"] = bool(d.get("is_active", 0))
        return d

    def create_project(
        self,
        name: str,
        description: str = "",
        objectives: Optional[list[str]] = None,
        root_path: str = "",
        workspace: str = "Projects",
        config: Optional[dict[str, Any]] = None,
        activate: bool = True,
    ) -> dict[str, Any]:
        clean_name = (name or "").strip()
        if not clean_name:
            raise ValueError("Project name is required.")
        pid = f"proj_{uuid.uuid4().hex[:8]}"
        now = datetime.now().isoformat()
        objs = [str(o).strip() for o in (objectives or []) if str(o).strip()]
        cfg = dict(config or {})

        with self.store.lock:
            conn = self.store.connect()
            with conn:
                if activate:
                    conn.execute("UPDATE projects SET is_active = 0")
                conn.execute(
                    """
                    INSERT INTO projects
                        (id, name, description, objectives_json, root_path, workspace, config_json, is_active, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        pid,
                        clean_name,
                        (description or "").strip(),
                        json.dumps(objs),
                        (root_path or "").strip(),
                        (workspace or "Projects").strip() or "Projects",
                        json.dumps(cfg),
                        1 if activate else 0,
                        now,
                        now,
                    ),
                )
        return self.get_project(pid)  # type: ignore[return-value]

    def list_projects(self) -> list[dict[str, Any]]:
        with self.store.lock:
            conn = self.store.connect()
            rows = conn.execute(
                "SELECT * FROM projects ORDER BY is_active DESC, updated_at DESC"
            ).fetchall()
            out = []
            for r in rows:
                p = self._row_to_project(r)
                cnt = conn.execute(
                    "SELECT COUNT(*) FROM project_items WHERE project_id = ?",
                    (p["id"],),
                ).fetchone()[0]
                p["item_count"] = int(cnt)
                p["latest_analysis"] = self.get_latest_analysis(p["id"])
                out.append(p)
            return out

    def get_project(self, project_id: str) -> Optional[dict[str, Any]]:
        with self.store.lock:
            conn = self.store.connect()
            row = conn.execute(
                "SELECT * FROM projects WHERE id = ? OR LOWER(name) = LOWER(?)",
                (project_id, project_id),
            ).fetchone()
            if not row:
                return None
            proj = self._row_to_project(row)
            proj["items"] = self.list_items(proj["id"])
            proj["latest_analysis"] = self.get_latest_analysis(proj["id"])
            return proj

    def get_active_project(self) -> Optional[dict[str, Any]]:
        with self.store.lock:
            conn = self.store.connect()
            row = conn.execute(
                "SELECT * FROM projects WHERE is_active = 1 LIMIT 1"
            ).fetchone()
            if not row:
                return None
            proj = self._row_to_project(row)
            proj["items"] = self.list_items(proj["id"])
            proj["latest_analysis"] = self.get_latest_analysis(proj["id"])
            return proj

    def switch_project(self, project_id: str) -> dict[str, Any]:
        proj = self.get_project(project_id)
        if not proj:
            raise KeyError(f"Project '{project_id}' not found.")
        now = datetime.now().isoformat()
        with self.store.lock:
            conn = self.store.connect()
            with conn:
                conn.execute("UPDATE projects SET is_active = 0")
                conn.execute(
                    "UPDATE projects SET is_active = 1, updated_at = ? WHERE id = ?",
                    (now, proj["id"]),
                )
        return self.get_project(proj["id"])  # type: ignore[return-value]

    def update_project(
        self,
        project_id: str,
        *,
        description: Optional[str] = None,
        objectives: Optional[list[str]] = None,
        root_path: Optional[str] = None,
        workspace: Optional[str] = None,
        config: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        proj = self.get_project(project_id)
        if not proj:
            raise KeyError(f"Project '{project_id}' not found.")
        now = datetime.now().isoformat()
        new_desc = proj["description"] if description is None else description.strip()
        new_obj = proj["objectives"] if objectives is None else [str(o).strip() for o in objectives if str(o).strip()]
        new_root = proj["root_path"] if root_path is None else root_path.strip()
        new_ws = proj["workspace"] if workspace is None else (workspace.strip() or "Projects")
        new_cfg = proj["config"] if config is None else dict(config)

        with self.store.lock:
            conn = self.store.connect()
            with conn:
                conn.execute(
                    """
                    UPDATE projects
                    SET description = ?, objectives_json = ?, root_path = ?, workspace = ?, config_json = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (new_desc, json.dumps(new_obj), new_root, new_ws, json.dumps(new_cfg), now, proj["id"]),
                )
        return self.get_project(proj["id"])  # type: ignore[return-value]

    def delete_project(self, project_id: str) -> bool:
        proj = self.get_project(project_id)
        if not proj:
            return False
        with self.store.lock:
            conn = self.store.connect()
            with conn:
                cur = conn.execute("DELETE FROM projects WHERE id = ?", (proj["id"],))
                return cur.rowcount > 0

    def attach_item(
        self,
        project_id: str,
        kind: str,
        title: str,
        ref: str = "",
        metadata: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        proj = self.get_project(project_id)
        if not proj:
            raise KeyError(f"Project '{project_id}' not found.")
        norm_kind = (kind or "note").strip().lower()
        if norm_kind not in VALID_PROJECT_ITEM_KINDS:
            raise ValueError(f"Invalid item kind '{kind}'. Valid: {', '.join(VALID_PROJECT_ITEM_KINDS)}.")
        clean_title = (title or "").strip()
        if not clean_title:
            raise ValueError("Item title is required.")
        item_id = f"pitem_{uuid.uuid4().hex[:8]}"
        now = datetime.now().isoformat()

        with self.store.lock:
            conn = self.store.connect()
            with conn:
                conn.execute(
                    """
                    INSERT INTO project_items (id, project_id, kind, title, ref, metadata_json, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (item_id, proj["id"], norm_kind, clean_title, (ref or "").strip(), json.dumps(metadata or {}), now),
                )
                conn.execute("UPDATE projects SET updated_at = ? WHERE id = ?", (now, proj["id"]))

        return {
            "id": item_id,
            "project_id": proj["id"],
            "kind": norm_kind,
            "title": clean_title,
            "ref": (ref or "").strip(),
            "metadata": dict(metadata or {}),
            "created_at": now,
        }

    def list_items(self, project_id: str, kind: Optional[str] = None) -> list[dict[str, Any]]:
        with self.store.lock:
            conn = self.store.connect()
            if kind:
                rows = conn.execute(
                    "SELECT * FROM project_items WHERE project_id = ? AND kind = ? ORDER BY created_at DESC",
                    (project_id, kind.strip().lower()),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM project_items WHERE project_id = ? ORDER BY created_at DESC",
                    (project_id,),
                ).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["metadata"] = json.loads(d.pop("metadata_json", "{}") or "{}")
                out.append(d)
            return out

    # ---- Project Intelligence V2: Analysis, Staleness & Cross-Project Queries ----

    def analyze_project(
        self,
        project_id: str,
        *,
        allowed_roots: Optional[list[Path]] = None,
    ) -> dict[str, Any]:
        proj = self.get_project(project_id)
        if not proj:
            raise KeyError(f"Project '{project_id}' not found.")
        if not proj["root_path"]:
            raise ValueError(f"Project '{proj['name']}' has no root_path configured for analysis.")

        root = resolve_authorized_path(proj["root_path"], allowed_roots=allowed_roots)
        if not root.exists() or not root.is_dir():
            raise ValueError(f"Project root directory not found: {root}")

        ext_counts: Counter[str] = Counter()
        deps: list[str] = []
        file_count = 0
        for p in root.rglob("*"):
            if any(part in _SKIP_DIRS for part in p.parts):
                continue
            if not p.is_file():
                continue
            file_count += 1
            ext = p.suffix.lower() or "(no ext)"
            ext_counts[ext] += 1
            if file_count >= 2000:
                break

        req_file = root / "requirements.txt"
        if req_file.exists():
            for ln in req_file.read_text(encoding="utf-8", errors="ignore").splitlines():
                s = ln.strip()
                if s and not s.startswith("#"):
                    deps.append(re.split(r"[=<>!~]", s, maxsplit=1)[0].strip())

        pkg_json = root / "package.json"
        if pkg_json.exists():
            try:
                pj = json.loads(pkg_json.read_text(encoding="utf-8", errors="ignore"))
                deps.extend(list((pj.get("dependencies") or {}).keys())[:30])
            except Exception:
                pass

        git_head = ""
        if shutil.which("git") and (root / ".git").exists():
            proc = subprocess.run(
                ["git", "-C", str(root), "rev-parse", "--short", "HEAD"],
                capture_output=True,
                text=True,
                timeout=4,
                check=False,
            )
            if proc.returncode == 0:
                git_head = (proc.stdout or "").strip()

        top_langs = dict(ext_counts.most_common(10))
        unique_deps = sorted(set(d for d in deps if d))[:40]
        summary = (
            f"Analyzed {root.name}: {file_count} files | "
            f"Top types: {', '.join(f'{k}({v})' for k, v in list(top_langs.items())[:5]) or 'none'} | "
            f"Dependencies: {len(unique_deps)} | Git HEAD: {git_head or 'n/a'}"
        )
        aid = f"pana_{uuid.uuid4().hex[:8]}"
        now = datetime.now().isoformat()

        with self.store.lock:
            conn = self.store.connect()
            with conn:
                conn.execute(
                    """
                    INSERT INTO project_analyses
                        (id, project_id, summary, languages_json, dependencies_json, git_head, file_count, analyzed_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (aid, proj["id"], summary, json.dumps(top_langs), json.dumps(unique_deps), git_head, file_count, now),
                )
        return self.get_latest_analysis(proj["id"])  # type: ignore[return-value]

    def get_latest_analysis(self, project_id: str) -> Optional[dict[str, Any]]:
        with self.store.lock:
            conn = self.store.connect()
            row = conn.execute(
                "SELECT * FROM project_analyses WHERE project_id = ? ORDER BY analyzed_at DESC LIMIT 1",
                (project_id,),
            ).fetchone()
            if not row:
                return None
            d = dict(row)
            d["languages"] = json.loads(d.pop("languages_json", "{}") or "{}")
            d["dependencies"] = json.loads(d.pop("dependencies_json", "[]") or "[]")
            return d

    def is_analysis_stale(
        self,
        project_id: str,
        *,
        allowed_roots: Optional[list[Path]] = None,
    ) -> dict[str, Any]:
        proj = self.get_project(project_id)
        if not proj:
            return {"stale": True, "reason": "Project not found."}
        latest = self.get_latest_analysis(proj["id"])
        if not latest:
            return {"stale": True, "reason": "Project has never been analyzed."}
        if not proj["root_path"]:
            return {"stale": False, "reason": "No root_path to check."}
        try:
            root = resolve_authorized_path(proj["root_path"], allowed_roots=allowed_roots)
            analyzed_ts = datetime.fromisoformat(latest["analyzed_at"]).timestamp()
            for p in root.rglob("*"):
                if any(part in _SKIP_DIRS for part in p.parts) or not p.is_file():
                    continue
                if p.stat().st_mtime > analyzed_ts:
                    return {"stale": True, "reason": f"Modified file detected: {p.name}"}
        except Exception as exc:
            return {"stale": True, "reason": str(exc)}
        return {"stale": False, "reason": f"Up to date as of {latest['analyzed_at']}"}

    def cross_project_query(self, technology_or_keyword: str) -> list[dict[str, Any]]:
        needle = (technology_or_keyword or "").strip().lower()
        if not needle:
            return []
        matches = []
        for p in self.list_projects():
            latest = p.get("latest_analysis") or {}
            haystack = " ".join([
                p.get("name", ""),
                p.get("description", ""),
                " ".join(latest.get("dependencies", [])),
                " ".join(latest.get("languages", {}).keys()),
                latest.get("summary", ""),
            ]).lower()
            if needle in haystack:
                matches.append({
                    "project_id": p["id"],
                    "name": p["name"],
                    "workspace": p["workspace"],
                    "summary": latest.get("summary") or p.get("description", ""),
                })
        return matches

    def infer_project_for_prompt(self, prompt: str) -> Optional[dict[str, Any]]:
        low = (prompt or "").lower()
        projects = self.list_projects()
        for p in projects:
            if p["name"].lower() in low:
                return self.get_project(p["id"])
            if p["root_path"] and p["root_path"].lower() in low:
                return self.get_project(p["id"])
        return self.get_active_project()

    def build_project_context(self, project_id: str, max_chars: int = 1600) -> str:
        proj = self.get_project(project_id)
        if not proj:
            return ""
        lines = [
            f"[ACTIVE PROJECT CONTEXT: {proj['name']} ({proj['workspace']})]",
            f"Description: {proj['description'] or 'None'}",
        ]
        if proj["root_path"]:
            lines.append(f"Root Path: {proj['root_path']}")
        if proj["objectives"]:
            lines.append("Objectives: " + "; ".join(proj["objectives"][:6]))
        if proj.get("latest_analysis"):
            la = proj["latest_analysis"]
            lines.append(f"Latest Analysis ({la['analyzed_at'][:19]}): {la['summary']}")
        items = proj.get("items", [])[:10]
        if items:
            lines.append("Linked Items:")
            for it in items:
                ref_part = f" ({it['ref']})" if it.get("ref") else ""
                lines.append(f"- [{it['kind']}] {it['title']}{ref_part}")
        lines.append("[END ACTIVE PROJECT CONTEXT]")
        return "\n".join(lines)[:max_chars]
