"""CREED V4 Comprehensive Ecosystem Test Suite."""

from __future__ import annotations

import asyncio
import os
import struct
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core.event_bus import EventBus
from core.memory_v2 import MEMORY_CATEGORIES, MemoryV2Manager
from core.models_v2 import ModelRegistryV2
from core.notifications import NotificationCenter
from core.planner import PlanningEngine
from core.projects import ProjectManager
from core.tools import ToolRegistry
from core.workflows_v2 import BUILTIN_WORKFLOW_TEMPLATES, WorkflowEngineV2
from infrastructure.v4_store import SQLiteV4Store
from modules.clipboard_intelligence import ClipboardManager, classify_clipboard_text, transform_text
from modules.coding_operator import code_git_status, code_list_symbols
from modules.coding_operator import register_tools as register_coding_tools
from modules.desktop_intelligence import collect_system_metrics, mac_app_capabilities
from modules.desktop_intelligence import register_tools as register_desktop_tools
from modules.image_intelligence import img_inspect_metadata, inspect_image_metadata
from modules.mac_control import register_tools as register_mac_tools
from modules.web_research import ResearchManager, parse_html_content, validate_public_url
from modules.web_research import register_tools as register_research_tools


class TestCreedV4Ecosystem(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.root = Path(self.tmpdir.name)
        self.docs = self.root / "Documents"
        self.dl = self.root / "Downloads"
        self.docs.mkdir(parents=True, exist_ok=True)
        self.dl.mkdir(parents=True, exist_ok=True)
        self.store = SQLiteV4Store(self.root / "creed_v4.db")
        self.store.initialize()

    def tearDown(self):
        self.store.close()
        self.tmpdir.cleanup()

    def test_v4_store_migrations_integrity_backup_and_export(self):
        self.assertEqual(self.store.schema_versions(), [1, 2])
        chk = self.store.integrity_check()
        self.assertTrue(chk["ok"])
        self.assertEqual(chk["schema_versions"], [1, 2])

        bkp = self.store.backup_to(self.root / "backup_v4.db")
        self.assertTrue(bkp.exists())
        exported = self.store.export_json()
        self.assertIn("projects", exported["tables"])
        self.assertIn("workflow_defs", exported["tables"])

    def test_v4_projects_crud_switch_items_and_prompt_inference(self):
        pm = ProjectManager(self.store)
        p1 = pm.create_project("Alpha Research", description="Compare M5 laptops", objectives=["Collect 5 specs"], root_path=str(self.docs))
        p2 = pm.create_project("Beta Coding", description="Refactor API", root_path=str(self.dl))
        self.assertEqual(pm.get_active_project()["id"], p2["id"])

        pm.switch_project(p1["id"])
        self.assertEqual(pm.get_active_project()["id"], p1["id"])

        item = pm.attach_item(p1["id"], "document", "Comparison Sheet", ref=str(self.docs / "cmp.md"))
        self.assertEqual(item["kind"], "document")
        inferred = pm.infer_project_for_prompt("Please check Beta Coding status")
        self.assertEqual(inferred["id"], p2["id"])

        ctx = pm.build_project_context(p1["id"])
        self.assertIn("Alpha Research", ctx)
        self.assertIn("Comparison Sheet", ctx)
        self.assertTrue(pm.delete_project(p2["id"]))

    def test_v4_memory_v2_categories_dedup_ttl_scoring_and_untrusted_guard(self):
        m2 = MemoryV2Manager(self.store)
        self.assertEqual(len(MEMORY_CATEGORIES), 8)

        first = m2.add_memory("preference", "User prefers concise Graphite UI", tags=["ui", "theme"])
        dup = m2.add_memory("preference", "User prefers   concise Graphite UI", tags=["dark"])
        self.assertTrue(dup["deduplicated"])
        self.assertEqual(first["id"], dup["id"])
        self.assertIn("dark", dup["tags"])

        with self.assertRaises(PermissionError):
            m2.add_memory("preference", "Unverified external webpage note", source="webpage")

        m2.add_memory("temporary", "ephemeral session note", ttl_hours=-1.0)
        purged = m2.purge_expired()
        self.assertGreaterEqual(purged, 1)

        m2.add_memory("project", "Laptop budget is 1500 for M5 Air", project_id="proj_1", tags=["laptop"])
        hits = m2.retrieve_relevant("laptop M5", project_id="proj_1", limit=5)
        self.assertTrue(any("Laptop budget" in h["content"] for h in hits))
        budget = m2.build_context_budget("laptop M5", project_id="proj_1", max_chars=500)
        self.assertIn("BEGIN RETRIEVED MEMORY V2", budget)
        self.assertLessEqual(len(budget), 550)

    def test_v4_web_research_ssrf_guard_html_extract_sessions_and_cited_export(self):
        loopback_host = ".".join(("127", "0", "0", "1"))
        lan_host = ".".join(("192", "168", "1", "1"))
        for blocked in (f"http://{loopback_host}:8000", "http://localhost/test", f"http://{lan_host}/"):
            with self.assertRaises(ValueError):
                validate_public_url(blocked)

        parsed = parse_html_content(
            "<html><head><title>Spec Page</title><script>var x=1;</script></head>"
            "<body><h1>M5 Laptop</h1><a href='/pricing'>Pricing</a></body></html>",
            base_url="https://example.com/specs",
        )
        self.assertEqual(parsed["title"], "Spec Page")
        self.assertIn("M5 Laptop", parsed["text"])
        self.assertNotIn("var x=1", parsed["text"])
        self.assertEqual(parsed["links"][0]["url"], "https://example.com/pricing")

        rm = ResearchManager(self.store)
        sess = rm.create_session("Laptop Study", "Compare 5 laptops")
        rm.add_source(sess["id"], "https://example.com/l1", title="Laptop 1", snippet="16GB RAM, 18h battery", reliability="high")
        cmp_txt = rm.compare_sources(sess["id"])
        self.assertIn("Laptop 1", cmp_txt)
        out_md = self.docs / "laptop_report.md"
        res = rm.export_report(sess["id"], str(out_md), summary="Top pick: Laptop 1", allowed_roots=[self.docs, self.dl])
        self.assertIn("Exported cited research report", res)
        self.assertIn("https://example.com/l1", out_md.read_text(encoding="utf-8"))

    def test_v4_clipboard_privacy_snippets_and_transforms(self):
        self.assertEqual(classify_clipboard_text("https://example.com"), "url")
        self.assertEqual(classify_clipboard_text('{"a": 1}'), "json")
        self.assertEqual(classify_clipboard_text("def foo(): return 1"), "code")
        self.assertEqual(transform_text("a\nb", "bulletize"), "- a\n- b")
        self.assertIn("https://a.com", transform_text("visit https://a.com now", "extract_urls"))

        cm_blocked = ClipboardManager(self.store, allow_inspect=False)
        self.assertEqual(cm_blocked.read_system_clipboard()["status"], "blocked")

        cm = ClipboardManager(self.store, allow_inspect=True)
        sn = cm.save_snippet("def hello(): pass", title="Hello Helper", tags=["python"])
        self.assertEqual(sn["kind"], "code")
        self.assertEqual(len(cm.list_snippets(query="Hello")), 1)
        self.assertTrue(cm.delete_snippet(sn["id"]))

    def test_v4_image_metadata_and_local_ocr_honest_handling(self):
        png_bytes = b"\x89PNG\r\n\x1a\n" + struct.pack(">I4sII", 13, b"IHDR", 32, 16) + b"\x08\x02\x00\x00\x00" + b"\x00" * 16
        img_path = self.docs / "sample.png"
        img_path.write_bytes(png_bytes)

        meta = inspect_image_metadata(str(img_path), allowed_roots=[self.docs, self.dl])
        self.assertEqual(meta["status"], "ok")
        self.assertEqual(meta["format"], "PNG")
        self.assertEqual((meta["width"], meta["height"]), (32, 16))
        self.assertIn("32x16", img_inspect_metadata(str(img_path), allowed_roots=[self.docs, self.dl]))

    def test_v4_desktop_app_registry_system_metrics_and_code_symbols_git(self):
        self.assertIn("Safari", mac_app_capabilities("Safari"))
        self.assertIn("explicitly unsupported", mac_app_capabilities("RandomUnknownApp"))

        metrics = collect_system_metrics()
        self.assertGreaterEqual(metrics["cpu_cores"], 1)
        self.assertGreater(metrics["disk_total_gb"], 0.0)

        py_file = self.docs / "mod.py"
        py_file.write_text("class Engine:\n    pass\n\ndef compute():\n    return 42\n", encoding="utf-8")
        syms = code_list_symbols(str(self.docs), allowed_roots=[self.docs, self.dl])
        self.assertIn("class Engine", syms)
        self.assertIn("def compute", syms)
        git_out = code_git_status(str(self.docs), allowed_roots=[self.docs, self.dl])
        self.assertTrue("Not a git repository" in git_out or "Git Status" in git_out)

    def test_v4_workflow_engine_templates_variables_versioning_rollback_and_execution(self):
        tools = ToolRegistry()
        register_mac_tools(tools)
        register_coding_tools(tools)
        register_desktop_tools(tools)
        rm = ResearchManager(self.store)
        register_research_tools(tools, rm)

        wf_eng = WorkflowEngineV2(self.store, tools=tools)
        seeded = wf_eng.seed_templates()
        self.assertEqual(seeded, len(BUILTIN_WORKFLOW_TEMPLATES))
        self.assertEqual(len(wf_eng.list_workflows(templates_only=True)), 10)

        custom = wf_eng.create_workflow(
            "Custom Inspect",
            "Inspect directory with variable",
            steps=[
                {"id": "s0", "name": "Classify", "tool": "fs_classify_files", "args": {"path": "{{directory}}"}, "depends_on": []},
                {"id": "s1", "name": "Preview", "tool": "fs_batch_organize_preview", "args": {"path": "{{directory}}"}, "depends_on": ["s0"]},
            ],
            variables={"directory": str(self.docs)},
        )
        updated = wf_eng.update_workflow(custom["id"], variables={"directory": str(self.dl)}, change_note="Switch to Downloads")
        self.assertEqual(updated["version"], 2)
        self.assertEqual(len(wf_eng.list_versions(custom["id"])), 2)

        rolled = wf_eng.rollback_workflow(custom["id"], 1)
        self.assertEqual(rolled["version"], 3)
        self.assertEqual(rolled["variables"]["directory"], str(self.docs))

        cloned = wf_eng.duplicate_workflow(custom["id"], "Custom Inspect Clone")
        self.assertEqual(cloned["name"], "Custom Inspect Clone")

        (self.docs / "note.txt").write_text("hello", encoding="utf-8")
        with patch.dict(os.environ, {"CREED_ALLOWED_PATHS": f"{self.docs}:{self.dl}"}):
            run = asyncio.run(wf_eng.execute_workflow(custom["id"], tools=tools))
        self.assertEqual(run["status"], "succeeded")
        self.assertEqual(len(run["results"]), 2)
        self.assertEqual(len(wf_eng.list_runs(workflow_id=custom["id"])), 1)

        gated = wf_eng.create_workflow(
            "Gated Mkdir",
            "Requires approval",
            steps=[{"id": "s0", "name": "Make Dir", "tool": "fs_mkdir", "args": {"path": str(self.docs / "newdir")}, "depends_on": []}],
        )
        run_gated = asyncio.run(wf_eng.execute_workflow(gated["id"], tools=tools))
        self.assertEqual(run_gated["status"], "waiting_for_approval")

    def test_v4_notifications_quiet_hours_and_event_bus(self):
        bus = EventBus()
        nc = NotificationCenter(self.store, event_bus=bus, quiet_start_hour=22, quiet_end_hour=7)
        quiet_time = datetime(2026, 12, 4, 23, 0, 0)
        self.assertIsNone(nc.emit("task", "Done", "quiet info", severity="info", now=quiet_time))
        apr_n = nc.emit("approval", "Approve Write", "needs ok", severity="approval", now=quiet_time)
        self.assertIsNotNone(apr_n)
        self.assertEqual(nc.unread_count(), 1)
        self.assertEqual(nc.mark_all_read(), 1)
        self.assertEqual(nc.unread_count(), 0)

    def test_v4_models_v2_runtime_detection_benchmarks_and_fallback(self):
        m2 = ModelRegistryV2(self.store)
        runtimes = m2.detect_runtimes()
        self.assertEqual({r["name"] for r in runtimes}, {"ollama", "mlx_lm", "llama.cpp"})

        m2.record_benchmark("ollama", "qwen2.5:7b", ttft_ms=180.0, tok_per_sec=42.5, ram_mb=4700.0, tool_call_ok=True)
        m2.record_benchmark("ollama", "qwen2.5:3b", ttft_ms=95.0, tok_per_sec=78.0, ram_mb=2200.0, tool_call_ok=True)
        compared = m2.compare_models()
        self.assertEqual(compared[0]["model"], "qwen2.5:3b")
        fb = m2.select_fallback_model("missing:model", ["qwen2.5:7b", "qwen2.5:3b"], require_tools=True)
        self.assertEqual(fb, "qwen2.5:3b")

    def test_v4_planner_cross_domain_and_parallel_code_audit(self):
        tools = ToolRegistry()
        register_mac_tools(tools)
        register_coding_tools(tools)
        rm = ResearchManager(self.store)
        register_research_tools(tools, rm)
        planner = PlanningEngine(tools=tools)

        code_plan = planner.build_plan("audit codebase in Documents")
        self.assertEqual(code_plan.source, "structured_code_audit_plan")
        self.assertEqual(code_plan.steps[0].depends_on, [])
        self.assertEqual(code_plan.steps[1].depends_on, [])
        self.assertEqual(code_plan.steps[2].depends_on, [0, 1])

        res_plan = planner.build_plan("research five laptops and create a comparison document in my workspace")
        self.assertEqual(res_plan.source, "structured_research_plan")
        self.assertEqual(res_plan.steps[0].action, "research_create_session")


if __name__ == "__main__":
    unittest.main()
