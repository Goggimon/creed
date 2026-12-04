from __future__ import annotations

import json
import uuid
from datetime import datetime
from typing import Any, Optional

from infrastructure.v4_store import SQLiteV4Store
from modules.desktop_intelligence import SUPPORTED_APP_CAPABILITIES

INTEGRATION_HIERARCHY = (
    "official_api",
    "scripting",
    "shortcuts",
    "applescript",
    "cli",
    "accessibility",
    "gui_automation",
)


class AppProfileManager:
    """Manages user-configured macOS application profiles honoring CREED's integration hierarchy."""

    def __init__(self, store: SQLiteV4Store) -> None:
        self.store = store
        self.store.initialize()

    @staticmethod
    def _row_to_profile(row: Any) -> dict[str, Any]:
        d = dict(row)
        d["allowed_actions"] = json.loads(d.pop("allowed_actions_json", "[]") or "[]")
        d["directories"] = json.loads(d.pop("directories_json", "[]") or "[]")
        d["constraints"] = json.loads(d.pop("constraints_json", "{}") or "{}")
        return d

    def upsert_profile(
        self,
        app_name: str,
        *,
        preferred_method: str = "scripting",
        allowed_actions: Optional[list[str]] = None,
        directories: Optional[list[str]] = None,
        constraints: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        clean_name = (app_name or "").strip()
        if not clean_name:
            raise ValueError("app_name is required.")
        method = (preferred_method or "scripting").strip().lower()
        if method not in INTEGRATION_HIERARCHY:
            raise ValueError(f"Invalid integration method '{method}'. Valid: {', '.join(INTEGRATION_HIERARCHY)}.")
        now = datetime.now().isoformat()
        acts = [str(a).strip() for a in (allowed_actions or []) if str(a).strip()]
        dirs = [str(p).strip() for p in (directories or []) if str(p).strip()]
        cons = dict(constraints or {})

        with self.store.lock:
            conn = self.store.connect()
            existing = conn.execute("SELECT id FROM app_profiles WHERE LOWER(app_name) = LOWER(?)", (clean_name,)).fetchone()
            with conn:
                if existing:
                    pid = existing["id"]
                    conn.execute(
                        """
                        UPDATE app_profiles
                        SET preferred_method = ?, allowed_actions_json = ?, directories_json = ?, constraints_json = ?, updated_at = ?
                        WHERE id = ?
                        """,
                        (method, json.dumps(acts), json.dumps(dirs), json.dumps(cons), now, pid),
                    )
                else:
                    pid = f"app_{uuid.uuid4().hex[:8]}"
                    conn.execute(
                        """
                        INSERT INTO app_profiles
                            (id, app_name, preferred_method, allowed_actions_json, directories_json, constraints_json, created_at, updated_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (pid, clean_name, method, json.dumps(acts), json.dumps(dirs), json.dumps(cons), now, now),
                    )
            row = conn.execute("SELECT * FROM app_profiles WHERE id = ?", (pid,)).fetchone()
            return self._row_to_profile(row)

    def list_profiles(self) -> list[dict[str, Any]]:
        with self.store.lock:
            conn = self.store.connect()
            rows = conn.execute("SELECT * FROM app_profiles ORDER BY app_name ASC").fetchall()
            return [self._row_to_profile(r) for r in rows]

    def delete_profile(self, app_name_or_id: str) -> bool:
        with self.store.lock:
            conn = self.store.connect()
            with conn:
                cur = conn.execute(
                    "DELETE FROM app_profiles WHERE id = ? OR LOWER(app_name) = LOWER(?)",
                    (app_name_or_id, app_name_or_id),
                )
                return cur.rowcount > 0


class CapabilityRegistryV6:
    """Unified V6 Capability Registry spanning tools, runtimes, app capabilities, and extensions."""

    def __init__(
        self,
        *,
        tools: Any = None,
        models_v2: Any = None,
        plugin_manager: Any = None,
        app_profiles: Optional[AppProfileManager] = None,
    ) -> None:
        self.tools = tools
        self.models_v2 = models_v2
        self.plugin_manager = plugin_manager
        self.app_profiles = app_profiles

    def get_snapshot(self) -> dict[str, Any]:
        tool_list = []
        if self.tools is not None:
            for spec in self.tools.list_tools():
                dec = self.tools.policy.evaluate(spec, spec.name, {})
                tool_list.append({
                    "id": spec.name,
                    "kind": "tool",
                    "description": spec.description,
                    "capabilities": list(spec.capabilities),
                    "side_effect": spec.side_effect,
                    "requires_approval": dec.requires_approval,
                    "plugin": spec.plugin_name,
                })
        return {
            "integration_hierarchy": list(INTEGRATION_HIERARCHY),
            "tools_count": len(tool_list),
            "tools": tool_list,
            "model_runtimes": self.models_v2.detect_runtimes() if self.models_v2 else [],
            "supported_apps": SUPPORTED_APP_CAPABILITIES,
            "app_profiles": self.app_profiles.list_profiles() if self.app_profiles else [],
            "extensions": self.plugin_manager.get_snapshot() if self.plugin_manager else [],
        }
