"""CREED Final Verification Runner — Single-Command Diagnostic & Regression Gate (V4)."""

from __future__ import annotations

import compileall
import importlib.util
import io
import json
import os
import platform
import resource
import socket
import sqlite3
import sys
import time
import unittest
from datetime import datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
GUI_DIR = REPO_ROOT / "gui"
if str(GUI_DIR) not in sys.path:
    sys.path.insert(0, str(GUI_DIR))


def _check_module(name: str) -> bool:
    return importlib.util.find_spec(name) is not None


def _check_ollama_socket() -> tuple[str, str]:
    try:
        with socket.create_connection(("127.0.0.1", 11434), timeout=0.4):
            return "PASS", "Listening on 127.0.0.1:11434"
    except Exception as exc:
        return "NOT AVAILABLE", f"Unavailable ({type(exc).__name__})"


def _run_unittest_suite(suite: unittest.TestSuite) -> dict:
    buf = io.StringIO()
    runner = unittest.TextTestRunner(stream=buf, verbosity=1)
    t0 = time.perf_counter()
    res = runner.run(suite)
    dur_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    status = "PASS" if res.wasSuccessful() else "FAIL"
    return {
        "status": status,
        "tests_run": res.testsRun,
        "failures": len(res.failures),
        "errors": len(res.errors),
        "skipped": len(res.skipped),
        "duration_ms": dur_ms,
        "failure_details": [
            {"test": str(t), "trace": tb[-400:]}
            for t, tb in (list(res.failures) + list(res.errors))
        ],
    }


def _run_named_tests(module_name: str, test_names: list[str]) -> dict:
    suite = unittest.TestSuite()
    mod = __import__(module_name, fromlist=["TestCreedFinalVerification"])
    cls = getattr(mod, "TestCreedFinalVerification")
    for tn in test_names:
        suite.addTest(cls(tn))
    return _run_unittest_suite(suite)


def main() -> int:
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print("=" * 64)
    print("  CREED V7 FINAL VERIFICATION")
    print("=" * 64)

    in_venv = sys.prefix != getattr(sys, "base_prefix", sys.prefix)
    deps = {m: _check_module(m) for m in ("fastapi", "uvicorn", "httpx", "pydantic", "PySide6", "dotenv", "groq")}
    ollama_status, ollama_detail = _check_ollama_socket()
    env_info = {
        "timestamp": ts,
        "python_executable": sys.executable,
        "python_version": platform.python_version(),
        "in_virtualenv": in_venv,
        "platform": platform.platform(),
        "sqlite_version": sqlite3.sqlite_version,
        "dependencies": deps,
        "ollama_status": ollama_status,
        "ollama_detail": ollama_detail,
        "display_env": os.environ.get("DISPLAY") or os.environ.get("QT_QPA_PLATFORM") or ("macOS-Cocoa" if sys.platform == "darwin" else "none"),
    }

    print("\nEnvironment")
    print(f"  [PASS] Python {env_info['python_version']} ({sys.executable})")
    print(f"  [{'PASS' if in_venv else 'SKIP'}] Virtualenv active: {in_venv}")
    print(f"  [PASS] SQLite {env_info['sqlite_version']}")
    print(f"  [{'PASS' if deps['PySide6'] else 'NOT AVAILABLE'}] PySide6: {deps['PySide6']}")
    print(f"  [{ollama_status}] Live Ollama: {ollama_detail}")

    compile_dirs = ["core", "api", "modules", "intelligence", "monitoring", "config", "gui", "infrastructure", "tests"]
    compile_ok = True
    t_comp = time.perf_counter()
    for d in compile_dirs:
        p = REPO_ROOT / d
        if p.exists():
            if not compileall.compile_dir(str(p), quiet=1, force=False):
                compile_ok = False
    compile_ms = round((time.perf_counter() - t_comp) * 1000.0, 2)
    comp_status = "PASS" if compile_ok else "FAIL"
    print(f"\nCompilation\n  [{comp_status}] {len(compile_dirs)} packages compiled in {compile_ms} ms")

    loader = unittest.TestLoader()
    full_suite = loader.discover(str(REPO_ROOT / "tests"), pattern="test_*.py")
    unit_res = _run_unittest_suite(full_suite)
    print(
        f"\nUnit & Regression Suite\n  [{unit_res['status']}] "
        f"{unit_res['tests_run']} run, {unit_res['failures']} failed, "
        f"{unit_res['errors']} errors, {unit_res['skipped']} skipped ({unit_res['duration_ms']} ms)"
    )

    agent_res = _run_named_tests("tests.test_creed_final", ["test_agent_dag_approval_verification_and_recovery"])
    cache_res = _run_named_tests("tests.test_creed_final", ["test_tool_registry_schema_cache_and_system_monitor_ttl"])
    sec_res = _run_named_tests("tests.test_creed_final", ["test_security_boundaries_intact"])
    db_res = _run_named_tests("tests.test_creed_final", ["test_sqlite_persistent_connection_schema_and_batch_checkpoints"])
    perf_res = _run_named_tests("tests.test_creed_final", ["test_lightweight_performance_bounds"])
    v3_res = _run_named_tests(
        "tests.test_creed_final",
        [
            "test_v3_six_path_routing_and_autonomy_modes",
            "test_v3_concurrent_readonly_dag_and_scheduler",
            "test_v3_filesystem_doc_coding_desktop_operators",
        ],
    )
    v4_suite = loader.discover(str(REPO_ROOT / "tests"), pattern="test_creed_v4.py")
    v4_res = _run_unittest_suite(v4_suite)
    v56_suite = loader.discover(str(REPO_ROOT / "tests"), pattern="test_creed_v5_v6.py")
    v56_res = _run_unittest_suite(v56_suite)
    v7_suite = loader.discover(str(REPO_ROOT / "tests"), pattern="test_creed_v7.py")
    v7_res = _run_unittest_suite(v7_suite)
    gui_res = _run_named_tests("tests.test_creed_final", ["test_gui_offscreen_overhaul_components_and_clean_shutdown"])
    gui_label = "SKIP" if (gui_res["status"] == "PASS" and gui_res["skipped"] == gui_res["tests_run"]) else gui_res["status"]

    print(f"\nAgent Integration & Approval Lifecycle\n  [{agent_res['status']}] ({agent_res['duration_ms']} ms)")
    print(f"\nRuntime Caching (ToolRegistry & SystemMonitor)\n  [{cache_res['status']}] ({cache_res['duration_ms']} ms)")
    print(f"\nSecurity Stress\n  [{sec_res['status']}] ({sec_res['duration_ms']} ms)")
    print(f"\nDatabase & Schema Integrity\n  [{db_res['status']}] ({db_res['duration_ms']} ms)")
    print(f"\nCREED V3 Intelligence, Concurrency & Operators\n  [{v3_res['status']}] ({v3_res['tests_run']} tests, {v3_res['duration_ms']} ms)")
    print(f"\nCREED V4 Ecosystem (Projects, Workflows V2, Research, Memory V2, Operators)\n  [{v4_res['status']}] ({v4_res['tests_run']} tests, {v4_res['duration_ms']} ms)")
    print(f"\nCREED V5 + V6 Platform (E2E Scenarios A-H, Agents, Memory V3, Backup/Restore)\n  [{v56_res['status']}] ({v56_res['tests_run']} tests, {v56_res['duration_ms']} ms)")
    print(f"\nCREED V7 Native Intelligence & Student-First Execution\n  [{v7_res['status']}] ({v7_res['tests_run']} tests, {v7_res['duration_ms']} ms)")
    print(f"\nPerformance Regression Checks\n  [{perf_res['status']}] ({perf_res['duration_ms']} ms)")
    print(f"\nGUI Offscreen Verification\n  [{gui_label}] ({gui_res['duration_ms']} ms)")
    print("\nLive Host Acceptance (Ollama + Cocoa Desktop)")
    live_status = "NOT TESTED — REQUIRES LOCAL MAC USER EXECUTION"
    print(f"  [{live_status}]")

    rss_mb = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1024 * 1024), 2)

    all_passed = all(
        x == "PASS"
        for x in (comp_status, unit_res["status"], agent_res["status"], cache_res["status"], sec_res["status"], db_res["status"], v3_res["status"], v4_res["status"], v56_res["status"], v7_res["status"], perf_res["status"])
    ) and gui_label in ("PASS", "SKIP")

    final_verdict = "PASS WITH LIVE CHECKS PENDING" if all_passed else "FAIL"
    print("\n" + "=" * 64)
    print(f"  FINAL RESULT: {final_verdict}  (Peak RSS: {rss_mb} MB)")
    print("=" * 64)

    report_data = {
        "final_result": final_verdict,
        "peak_rss_mb": rss_mb,
        "environment": env_info,
        "categories": {
            "compilation": {"status": comp_status, "duration_ms": compile_ms, "packages": compile_dirs},
            "unit_suite": unit_res,
            "agent_integration": agent_res,
            "runtime_caching": cache_res,
            "security": sec_res,
            "database": db_res,
            "v3_capabilities": v3_res,
            "v4_ecosystem": v4_res,
            "v5_v6_platform": v56_res,
            "v7_native_student": v7_res,
            "performance": perf_res,
            "gui_offscreen": {**gui_res, "effective_status": gui_label},
            "live_host_acceptance": {"status": live_status},
        },
    }

    docs_dir = REPO_ROOT / "docs"
    docs_dir.mkdir(parents=True, exist_ok=True)
    json_path = docs_dir / "creed_final_verification.json"
    json_path.write_text(json.dumps(report_data, indent=2) + "\n", encoding="utf-8")

    md_lines = [
        "# CREED — Final Verification Report (V4)",
        "",
        f"**Generated:** `{ts}`  ",
        f"**Python:** `{env_info['python_version']}` (`{sys.executable}`)  ",
        f"**Virtualenv Active:** `{in_venv}` | **Peak RSS:** `{rss_mb} MB`  ",
        f"**Final Result:** **{final_verdict}**",
        "",
        "## Category Results",
        "",
        "| Category | Status | Details |",
        "| :--- | :--- | :--- |",
        f"| Compilation | `{comp_status}` | {len(compile_dirs)} packages compiled in {compile_ms} ms |",
        f"| Unit & Regression Suite | `{unit_res['status']}` | {unit_res['tests_run']} run, {unit_res['failures']} failed, {unit_res['errors']} errors, {unit_res['skipped']} skipped ({unit_res['duration_ms']} ms) |",
        f"| Agent Integration & Approval | `{agent_res['status']}` | {agent_res['duration_ms']} ms |",
        f"| Runtime Caching | `{cache_res['status']}` | {cache_res['duration_ms']} ms |",
        f"| Security Boundaries | `{sec_res['status']}` | {sec_res['duration_ms']} ms |",
        f"| Database & Schema `[1..4]` | `{db_res['status']}` | {db_res['duration_ms']} ms |",
        f"| CREED V3 Intelligence, Concurrency & Operators | `{v3_res['status']}` | {v3_res['tests_run']} tests ({v3_res['duration_ms']} ms) |",
        f"| CREED V4 Ecosystem | `{v4_res['status']}` | {v4_res['tests_run']} tests ({v4_res['duration_ms']} ms) |",
        f"| CREED V5 + V6 Platform (E2E A-H) | `{v56_res['status']}` | {v56_res['tests_run']} tests ({v56_res['duration_ms']} ms) |", 
        f"| Performance Bounds | `{perf_res['status']}` | {perf_res['duration_ms']} ms |",
        f"| GUI Offscreen | `{gui_label}` | PySide6 available: `{deps['PySide6']}` ({gui_res['duration_ms']} ms) |",
        f"| Live Host (Ollama + Cocoa) | `{live_status}` | Live Ollama: `{ollama_detail}` |",
        "",
        "## Machine-Readable Output",
        "- `docs/creed_final_verification.json`",
        "",
    ]
    md_path = docs_dir / "CREED_FINAL_VERIFICATION.md"
    md_path.write_text("\n".join(md_lines), encoding="utf-8")
    return 0 if all_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
