"""CREED V5 + V6 End-to-End Scenarios A–H Verification Suite."""

from __future__ import annotations

import asyncio
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core.agents_v6 import AgentCoordinator
from core.app_profiles import AppProfileManager, CapabilityRegistryV6
from core.backup_manager import BackupManager
from core.event_bus import EventBus
from core.events_v6 import EventStore
from core.intelligence_v5 import (
    REASONING_PROFILES,
    ContextAssembler,
    UnifiedSearchEngine,
    get_reasoning_profile,
)
from core.memory_v2 import MemoryV2Manager
from core.models_v2 import ModelRegistryV2
from core.notifications import NotificationCenter
from core.plugins import PluginManager
from core.projects import ProjectManager
from core.tools import ToolRegistry
from core.work_manager import UnifiedWorkManager
from core.workflows_v2 import WorkflowEngineV2
from infrastructure.v4_store import SQLiteV4Store
from modules.coding_operator import register_tools as register_coding_tools
from modules.desktop_intelligence import register_tools as register_desktop_tools
from modules.document_intelligence import register_tools as register_doc_tools
from modules.mac_control import register_tools as register_mac_tools
from modules.web_research import ResearchManager
from modules.web_research import register_tools as register_research_tools


class TestCreedV5V6Platform(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.root = Path(self.tmpdir.name)
        self.docs = self.root / "Documents"
        self.dl = self.root / "Downloads"
        self.docs.mkdir(parents=True, exist_ok=True)
        self.dl.mkdir(parents=True, exist_ok=True)
        self.v4_db = self.root / "creed_v4.db"
        self.store = SQLiteV4Store(self.v4_db)
        self.store.initialize()

    def tearDown(self):
        self.store.close()
        self.tmpdir.cleanup()

    # Scenario A — Project Understanding, Staleness & Cross-Project Intelligence
    def test_e2e_scenario_a_project_understanding_and_cross_project(self):
        self.assertEqual(self.store.schema_versions(), [1, 2])
        proj_dir = self.docs / "sample_app"
        proj_dir.mkdir()
        (proj_dir / "main.py").write_text("print('ok')\n", encoding="utf-8")
        (proj_dir / "requirements.txt").write_text("fastapi==0.115.0\npydantic>=2.0\n", encoding="utf-8")

        pm = ProjectManager(self.store)
        proj = pm.create_project("SampleApp", description="FastAPI service", root_path=str(proj_dir))
        analysis = pm.analyze_project(proj["id"], allowed_roots=[self.docs, self.dl])
        self.assertIn("fastapi", analysis["dependencies"])
        self.assertEqual(analysis["file_count"], 2)

        stale_before = pm.is_analysis_stale(proj["id"], allowed_roots=[self.docs, self.dl])
        self.assertFalse(stale_before["stale"])

        cross = pm.cross_project_query("fastapi")
        self.assertEqual(len(cross), 1)
        self.assertEqual(cross[0]["name"], "SampleApp")

    # Scenario B — Research Claims, Contradictions & Cited Report
    def test_e2e_scenario_b_research_claims_and_contradictions(self):
        rm = ResearchManager(self.store)
        sess = rm.create_session("Battery Study", "Compare battery life")
        src1 = rm.add_source(sess["id"], "https://example.com/a", title="Source A", snippet="18 hours", reliability="high")
        src2 = rm.add_source(sess["id"], "https://example.com/b", title="Source B", snippet="12 hours", reliability="medium")
        c1 = rm.add_claim(sess["id"], "Model X lasts 18 hours", claim_type="source_claim", source_id=src1["id"], evidence="Lab test")
        c2 = rm.add_claim(sess["id"], "Model X lasts 12 hours", claim_type="source_claim", source_id=src2["id"], contradicts_id=c1["id"], evidence="Real-world test")
        self.assertEqual(len(rm.list_claims(sess["id"])), 2)
        contras = rm.detect_contradictions(sess["id"])
        self.assertEqual(len(contras), 1)
        self.assertEqual(contras[0]["claim_a"]["id"], c2["id"])

    # Scenario C — Reasoning Profiles, Context Assembler & Unified Search
    def test_e2e_scenario_c_profiles_context_and_unified_search(self):
        self.assertEqual(len(REASONING_PROFILES), 8)
        self.assertEqual(get_reasoning_profile("Engineering").verification_level, "strict")

        pm = ProjectManager(self.store)
        m2 = MemoryV2Manager(self.store)
        wm = UnifiedWorkManager(self.store)
        proj = pm.create_project("QuantumNotes", description="Physics study workspace")
        m2.add_memory("project", "Focus on Hamiltonian operators", project_id=proj["id"], tags=["physics"])
        wm.create_task("Solve problem set 4", project_id=proj["id"], priority="high")

        assembler = ContextAssembler(projects=pm, memory_v2=m2, work_manager=wm)
        assembled = assembler.assemble("Review Hamiltonian operators in QuantumNotes", profile_name="Deep")
        self.assertIn("QuantumNotes", assembled["context_text"])
        self.assertIn("Hamiltonian", assembled["context_text"])
        self.assertIn("Solve problem set 4", assembled["context_text"])

        search = UnifiedSearchEngine(self.store)
        hits = search.search("QuantumNotes")
        self.assertTrue(any(h["kind"] == "project" for h in hits))

    # Scenario D — Plan Revisions & Workflow V2
    def test_e2e_scenario_d_plan_revisions_and_workflows(self):
        tools = ToolRegistry()
        register_mac_tools(tools)
        coord = AgentCoordinator(tools=tools, store=self.store)
        rev1 = coord.revisions.record_revision("task-101", "Initial plan", [{"action": "fs_list_dir"}])
        rev2 = coord.revisions.record_revision("task-101", "Target dir missing; switched to ~/Documents", [{"action": "fs_classify_files"}])
        self.assertEqual((rev1["version"], rev2["version"]), (1, 2))
        self.assertEqual(len(coord.revisions.list_revisions("task-101")), 2)

        wf = WorkflowEngineV2(self.store, tools=tools)
        wf.seed_templates()
        self.assertGreaterEqual(len(wf.list_workflows()), 10)

    # Scenario E — Memory V3 Consolidation, Contradiction & Relationship Graph
    def test_e2e_scenario_e_memory_v3_consolidation_and_graph(self):
        m2 = MemoryV2Manager(self.store)
        old_inf = m2.add_memory("preference", "editor: vim", source="inferred", confidence=0.5)
        user_fix = m2.add_memory("preference", "editor: vscode", source="user", confidence=1.0)
        res = m2.consolidate_memories()
        self.assertEqual(res["superseded_inferred"], 1)
        remaining = [x["id"] for x in m2.list_memories(category="preference")]
        self.assertIn(user_fix["id"], remaining)
        self.assertNotIn(old_inf["id"], remaining)

        rel = m2.link_entities(user_fix["id"], "memory", "applies_to", "proj_demo", "project")
        self.assertEqual(rel["relation"], "applies_to")
        self.assertEqual(len(m2.get_related(user_fix["id"])), 1)

    # Scenario F — Unified Work Tasks, Overdue/Blocked Detection, Dev Sessions & Daily Briefing
    def test_e2e_scenario_f_work_tasks_dev_sessions_and_briefing(self):
        wm = UnifiedWorkManager(self.store)
        pm = ProjectManager(self.store)
        nc = NotificationCenter(self.store)
        proj = pm.create_project("CorePlatform", description="V6 release")

        t1 = wm.create_task("Write migration", project_id=proj["id"], priority="high", deadline=(datetime.now() - timedelta(days=1)).isoformat())
        t2 = wm.create_task("Run E2E", project_id=proj["id"], depends_on=[t1["id"]])
        summary = wm.summarize_tasks(project_id=proj["id"])
        self.assertEqual(len(summary["overdue"]), 1)
        self.assertEqual(len(summary["blocked"]), 1)
        self.assertEqual(summary["blocked"][0]["id"], t2["id"])

        ds = wm.create_dev_session(str(self.docs), "Implement V6 coordinator", project_id=proj["id"])
        updated_ds = wm.record_dev_update(ds["id"], change={"file": "agents_v6.py"}, test_result={"passed": 10}, decision="Keep bounded context")
        self.assertEqual(len(updated_ds["changes"]), 1)

        briefing = wm.build_daily_briefing(projects=pm, notifications=nc, metrics={"cpu_cores": 10})
        self.assertEqual(briefing["active_project"]["name"], "CorePlatform")
        self.assertEqual(briefing["tasks"]["open_count"], 2)

    # Scenario G — V6 Agent Collaboration, Role Boundaries & Approval Enforcement
    def test_e2e_scenario_g_agent_collaboration_and_permissions(self):
        tools = ToolRegistry()
        register_mac_tools(tools)
        register_coding_tools(tools)
        register_doc_tools(tools)
        register_desktop_tools(tools)
        rm = ResearchManager(self.store)
        register_research_tools(tools, rm)

        coord = AgentCoordinator(tools=tools, store=self.store)
        (self.docs / "app.py").write_text("def run():\n    return 1\n", encoding="utf-8")

        # Role boundary violation: research_agent cannot call code_check_syntax
        denied = asyncio.run(coord.dispatch("research_agent", "code_check_syntax", {"path": str(self.docs)}))
        self.assertEqual(denied.status, "denied")

        # Approval enforcement: coding_agent calling approval-gated code_run_tests must pause with approval_required
        gated = asyncio.run(coord.dispatch("coding_agent", "code_run_tests", {"path": str(self.docs)}))
        self.assertEqual(gated.status, "approval_required")

        # Valid multi-agent collaboration (coding_agent -> verification_agent)
        with patch.dict(os.environ, {"CREED_ALLOWED_PATHS": f"{self.docs}:{self.dl}"}):
            collab = asyncio.run(
                coord.collaborate([
                    {"role": "coding_agent", "tool": "code_project_summary", "args": {"path": str(self.docs)}},
                    {"role": "verification_agent", "tool": "code_check_syntax", "args": {"path": str(self.docs)}},
                ])
            )
        self.assertEqual(collab["status"], "completed")
        self.assertEqual(len(collab["messages"]), 2)

    # Scenario H — Backup/Verify/Restore, Event Store, App Profiles & Reference Extension
    def test_e2e_scenario_h_backup_restore_events_profiles_and_extension(self):
        env_file = self.root / ".env"
        env_file.write_text("CREED_AUTONOMY_MODE=SUPERVISED\n", encoding="utf-8")
        legacy_db = self.root / "creed.db"
        legacy_db.write_bytes(b"")  # placeholder skipped if not sqlite; test real v4_db
        legacy_db.unlink()

        bm = BackupManager(
            self.root / "backups",
            db_file=legacy_db,
            v4_db_file=self.v4_db,
            env_file=env_file,
            data_dir=self.root,
        )
        created = bm.create_backup()
        bid = created["backup_id"]
        ver = bm.verify_backup(bid)
        self.assertTrue(ver["verified"])
        prev = bm.preview_restore(bid)
        self.assertTrue(prev["verified"])
        with self.assertRaises(PermissionError):
            bm.restore_backup(bid, confirm=False)

        env_file.write_text("CREED_AUTONOMY_MODE=ASSISTED\n", encoding="utf-8")
        restored = bm.restore_backup(bid, confirm=True)
        self.assertEqual(restored["status"], "restored")
        self.assertIn("SUPERVISED", env_file.read_text(encoding="utf-8"))

        # Typed Event Store + duplicate suppression
        bus = EventBus()
        es = EventStore(self.store, event_bus=bus)
        self.assertIsNotNone(es.record("task.created", "test", entity_id="t1", payload={"ok": True}))
        self.assertIsNone(es.record("task.created", "test", entity_id="t1", payload={"ok": True}))
        self.assertEqual(len(es.list_events(event_type="task.created")), 1)

        # App Profiles + Capability Registry + Reference Extension
        ap = AppProfileManager(self.store)
        prof = ap.upsert_profile("Visual Studio Code", preferred_method="cli", allowed_actions=["open_file_in_editor"])
        self.assertEqual(prof["preferred_method"], "cli")

        tools = ToolRegistry()
        pm = PluginManager(
            plugins_dir=REPO_ROOT / "plugins",
            registry=tools,
            trusted_plugins=["hello_inspector"],
            enabled_plugins=["hello_inspector"],
        )
        pm.activate_trusted()
        self.assertIsNotNone(tools.get_tool("ext_creed_health"))
        out = asyncio.run(tools.execute("ext_creed_health", {}))
        self.assertIn("hello_inspector OK", out)

        cap_reg = CapabilityRegistryV6(tools=tools, models_v2=ModelRegistryV2(self.store), plugin_manager=pm, app_profiles=ap)
        snap = cap_reg.get_snapshot()
        self.assertGreaterEqual(snap["tools_count"], 1)
        self.assertEqual(len(snap["app_profiles"]), 1)


if __name__ == "__main__":
    unittest.main()
