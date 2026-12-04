from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime
from pathlib import Path
from typing import Any, Optional


class SQLiteV4Store:
    """
    Transactional WAL SQLite persistence store for CREED V4, V5, and V6 subsystems.
    Stored in data/creed_v4.db so legacy creed.db schema_version [1..4]
    remains 100% backward compatible.

    Schema Migrations:
    - v1 (V4): projects, project_items, memory_v2, workflow_defs, workflow_versions,
               workflow_runs, research_sessions, research_sources, clipboard_snippets,
               notifications, model_benchmarks
    - v2 (V5+V6): memory_relations, project_analyses, unified_tasks, dev_sessions,
                  event_log, research_claims, app_profiles, plan_revisions
    """

    CURRENT_VERSION = 2

    def __init__(self, db_path: str | Path, lock: Optional[threading.RLock] = None) -> None:
        self.db_path = Path(db_path)
        self.lock = lock if lock is not None else threading.RLock()
        self._conn: Optional[sqlite3.Connection] = None

    def connect(self) -> sqlite3.Connection:
        if self._conn is not None:
            try:
                self._conn.execute("SELECT 1")
                return self._conn
            except sqlite3.Error:
                try:
                    self._conn.close()
                except sqlite3.Error:
                    pass
                self._conn = None

        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self.db_path), timeout=30.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA synchronous=NORMAL")
            conn.execute("PRAGMA foreign_keys=ON")
            conn.execute("PRAGMA busy_timeout=30000")
        except sqlite3.Error:
            pass
        self._conn = conn
        return conn

    def initialize(self) -> list[int]:
        with self.lock:
            conn = self.connect()
            with conn:
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS v4_schema_version (
                        version INTEGER PRIMARY KEY,
                        applied_at TEXT NOT NULL
                    )
                    """
                )
                applied = {
                    int(r[0])
                    for r in conn.execute("SELECT version FROM v4_schema_version").fetchall()
                }
                if 1 not in applied:
                    self._apply_v1(conn)
                    conn.execute(
                        "INSERT INTO v4_schema_version (version, applied_at) VALUES (?, ?)",
                        (1, datetime.now().isoformat()),
                    )
                if 2 not in applied:
                    self._apply_v2(conn)
                    conn.execute(
                        "INSERT INTO v4_schema_version (version, applied_at) VALUES (?, ?)",
                        (2, datetime.now().isoformat()),
                    )
            return self.schema_versions()

    @staticmethod
    def _apply_v1(conn: sqlite3.Connection) -> None:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS projects (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL UNIQUE,
                description TEXT NOT NULL DEFAULT '',
                objectives_json TEXT NOT NULL DEFAULT '[]',
                root_path TEXT NOT NULL DEFAULT '',
                workspace TEXT NOT NULL DEFAULT 'Projects',
                config_json TEXT NOT NULL DEFAULT '{}',
                is_active INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS project_items (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL,
                kind TEXT NOT NULL,
                title TEXT NOT NULL,
                ref TEXT NOT NULL DEFAULT '',
                metadata_json TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL,
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
            );
            CREATE INDEX IF NOT EXISTS idx_project_items_pid ON project_items(project_id, kind);

            CREATE TABLE IF NOT EXISTS memory_v2 (
                id TEXT PRIMARY KEY,
                category TEXT NOT NULL,
                project_id TEXT NOT NULL DEFAULT '',
                content TEXT NOT NULL,
                content_hash TEXT NOT NULL,
                source TEXT NOT NULL DEFAULT 'user',
                confidence REAL NOT NULL DEFAULT 1.0,
                tags_json TEXT NOT NULL DEFAULT '[]',
                expires_at TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_memory_v2_cat_proj ON memory_v2(category, project_id);
            CREATE INDEX IF NOT EXISTS idx_memory_v2_hash ON memory_v2(content_hash);

            CREATE TABLE IF NOT EXISTS workflow_defs (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL UNIQUE,
                description TEXT NOT NULL DEFAULT '',
                version INTEGER NOT NULL DEFAULT 1,
                variables_json TEXT NOT NULL DEFAULT '{}',
                steps_json TEXT NOT NULL DEFAULT '[]',
                tags_json TEXT NOT NULL DEFAULT '[]',
                is_template INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS workflow_versions (
                id TEXT PRIMARY KEY,
                workflow_id TEXT NOT NULL,
                version INTEGER NOT NULL,
                variables_json TEXT NOT NULL DEFAULT '{}',
                steps_json TEXT NOT NULL DEFAULT '[]',
                change_note TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                FOREIGN KEY (workflow_id) REFERENCES workflow_defs(id) ON DELETE CASCADE
            );
            CREATE INDEX IF NOT EXISTS idx_workflow_versions_wid ON workflow_versions(workflow_id, version);

            CREATE TABLE IF NOT EXISTS workflow_runs (
                id TEXT PRIMARY KEY,
                workflow_id TEXT NOT NULL,
                workflow_name TEXT NOT NULL,
                version INTEGER NOT NULL,
                project_id TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL,
                variables_json TEXT NOT NULL DEFAULT '{}',
                results_json TEXT NOT NULL DEFAULT '[]',
                error TEXT NOT NULL DEFAULT '',
                started_at TEXT NOT NULL,
                completed_at TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_workflow_runs_wid ON workflow_runs(workflow_id, started_at);

            CREATE TABLE IF NOT EXISTS research_sessions (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                topic TEXT NOT NULL,
                project_id TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'active',
                summary TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS research_sources (
                id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                url TEXT NOT NULL,
                title TEXT NOT NULL DEFAULT '',
                snippet TEXT NOT NULL DEFAULT '',
                content TEXT NOT NULL DEFAULT '',
                reliability TEXT NOT NULL DEFAULT 'unverified',
                fetched_at TEXT NOT NULL,
                FOREIGN KEY (session_id) REFERENCES research_sessions(id) ON DELETE CASCADE
            );
            CREATE INDEX IF NOT EXISTS idx_research_sources_sid ON research_sources(session_id);

            CREATE TABLE IF NOT EXISTS clipboard_snippets (
                id TEXT PRIMARY KEY,
                kind TEXT NOT NULL DEFAULT 'text',
                title TEXT NOT NULL DEFAULT '',
                content TEXT NOT NULL,
                tags_json TEXT NOT NULL DEFAULT '[]',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS notifications (
                id TEXT PRIMARY KEY,
                category TEXT NOT NULL,
                severity TEXT NOT NULL DEFAULT 'info',
                title TEXT NOT NULL,
                message TEXT NOT NULL,
                read INTEGER NOT NULL DEFAULT 0,
                metadata_json TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_notifications_read ON notifications(read, created_at);

            CREATE TABLE IF NOT EXISTS model_benchmarks (
                id TEXT PRIMARY KEY,
                runtime TEXT NOT NULL,
                model TEXT NOT NULL,
                prompt_tokens INTEGER NOT NULL DEFAULT 0,
                output_tokens INTEGER NOT NULL DEFAULT 0,
                ttft_ms REAL NOT NULL DEFAULT 0.0,
                tok_per_sec REAL NOT NULL DEFAULT 0.0,
                ram_mb REAL NOT NULL DEFAULT 0.0,
                tool_call_ok INTEGER NOT NULL DEFAULT 0,
                recorded_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_model_benchmarks_model ON model_benchmarks(runtime, model);
            """
        )

    @staticmethod
    def _apply_v2(conn: sqlite3.Connection) -> None:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS memory_relations (
                id TEXT PRIMARY KEY,
                source_id TEXT NOT NULL,
                source_type TEXT NOT NULL,
                relation TEXT NOT NULL,
                target_id TEXT NOT NULL,
                target_type TEXT NOT NULL,
                metadata_json TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_mem_rel_src ON memory_relations(source_id);
            CREATE INDEX IF NOT EXISTS idx_mem_rel_tgt ON memory_relations(target_id);

            CREATE TABLE IF NOT EXISTS project_analyses (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL,
                summary TEXT NOT NULL,
                languages_json TEXT NOT NULL DEFAULT '{}',
                dependencies_json TEXT NOT NULL DEFAULT '[]',
                git_head TEXT NOT NULL DEFAULT '',
                file_count INTEGER NOT NULL DEFAULT 0,
                analyzed_at TEXT NOT NULL,
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
            );
            CREATE INDEX IF NOT EXISTS idx_proj_analyses_pid ON project_analyses(project_id, analyzed_at);

            CREATE TABLE IF NOT EXISTS unified_tasks (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                project_id TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'open',
                priority TEXT NOT NULL DEFAULT 'medium',
                deadline TEXT,
                origin TEXT NOT NULL DEFAULT 'user',
                depends_on_json TEXT NOT NULL DEFAULT '[]',
                notes TEXT NOT NULL DEFAULT '',
                related_files_json TEXT NOT NULL DEFAULT '[]',
                completion_criteria TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_unified_tasks_proj_stat ON unified_tasks(project_id, status);

            CREATE TABLE IF NOT EXISTS dev_sessions (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL DEFAULT '',
                repo_path TEXT NOT NULL,
                objective TEXT NOT NULL,
                plan_json TEXT NOT NULL DEFAULT '[]',
                changes_json TEXT NOT NULL DEFAULT '[]',
                test_results_json TEXT NOT NULL DEFAULT '[]',
                decisions_json TEXT NOT NULL DEFAULT '[]',
                status TEXT NOT NULL DEFAULT 'active',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS event_log (
                id TEXT PRIMARY KEY,
                event_type TEXT NOT NULL,
                source TEXT NOT NULL,
                entity_id TEXT NOT NULL DEFAULT '',
                correlation_id TEXT NOT NULL DEFAULT '',
                payload_json TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_event_log_type ON event_log(event_type, created_at);

            CREATE TABLE IF NOT EXISTS research_claims (
                id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                claim TEXT NOT NULL,
                claim_type TEXT NOT NULL DEFAULT 'source_claim',
                source_id TEXT NOT NULL DEFAULT '',
                contradicts_id TEXT NOT NULL DEFAULT '',
                evidence TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                FOREIGN KEY (session_id) REFERENCES research_sessions(id) ON DELETE CASCADE
            );
            CREATE INDEX IF NOT EXISTS idx_research_claims_sid ON research_claims(session_id);

            CREATE TABLE IF NOT EXISTS app_profiles (
                id TEXT PRIMARY KEY,
                app_name TEXT NOT NULL UNIQUE,
                preferred_method TEXT NOT NULL DEFAULT 'scripting',
                allowed_actions_json TEXT NOT NULL DEFAULT '[]',
                directories_json TEXT NOT NULL DEFAULT '[]',
                constraints_json TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS plan_revisions (
                id TEXT PRIMARY KEY,
                task_id TEXT NOT NULL,
                version INTEGER NOT NULL,
                reason TEXT NOT NULL,
                steps_json TEXT NOT NULL DEFAULT '[]',
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_plan_revisions_tid ON plan_revisions(task_id, version);
            """
        )

    def schema_versions(self) -> list[int]:
        with self.lock:
            conn = self.connect()
            rows = conn.execute(
                "SELECT version FROM v4_schema_version ORDER BY version ASC"
            ).fetchall()
            return [int(r[0]) for r in rows]

    def integrity_check(self) -> dict[str, Any]:
        with self.lock:
            conn = self.connect()
            res = conn.execute("PRAGMA integrity_check").fetchone()
            ok = bool(res and str(res[0]).lower() == "ok")
            counts = {}
            for tbl in (
                "projects",
                "project_items",
                "project_analyses",
                "memory_v2",
                "memory_relations",
                "workflow_defs",
                "workflow_versions",
                "workflow_runs",
                "research_sessions",
                "research_sources",
                "research_claims",
                "clipboard_snippets",
                "notifications",
                "model_benchmarks",
                "unified_tasks",
                "dev_sessions",
                "event_log",
                "app_profiles",
                "plan_revisions",
            ):
                counts[tbl] = int(conn.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0])
            return {
                "ok": ok,
                "db_path": str(self.db_path),
                "schema_versions": self.schema_versions(),
                "table_counts": counts,
            }

    def backup_to(self, dest_path: str | Path) -> Path:
        dst = Path(dest_path)
        dst.parent.mkdir(parents=True, exist_ok=True)
        with self.lock:
            src_conn = self.connect()
            dst_conn = sqlite3.connect(str(dst))
            try:
                src_conn.backup(dst_conn)
            finally:
                dst_conn.close()
        return dst

    def export_json(self) -> dict[str, Any]:
        with self.lock:
            conn = self.connect()
            out: dict[str, Any] = {
                "exported_at": datetime.now().isoformat(),
                "schema_versions": self.schema_versions(),
                "tables": {},
            }
            for tbl in (
                "projects",
                "project_items",
                "project_analyses",
                "memory_v2",
                "memory_relations",
                "workflow_defs",
                "workflow_versions",
                "research_sessions",
                "research_sources",
                "research_claims",
                "clipboard_snippets",
                "model_benchmarks",
                "unified_tasks",
                "dev_sessions",
                "app_profiles",
            ):
                rows = conn.execute(f"SELECT * FROM {tbl}").fetchall()
                out["tables"][tbl] = [dict(r) for r in rows]
            return out

    def close(self) -> None:
        with self.lock:
            if self._conn is not None:
                try:
                    self._conn.execute("PRAGMA wal_checkpoint(PASSIVE)")
                except sqlite3.Error:
                    pass
                try:
                    self._conn.close()
                except sqlite3.Error:
                    pass
                self._conn = None
