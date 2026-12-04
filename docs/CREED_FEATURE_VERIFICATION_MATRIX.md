# CREED Feature Verification Matrix (V1.5 – V6)

**Legend:** `YES` = verified in code/tests in this session; `NOT LIVE-TESTED` = requires local Mac `.venv` / live Ollama / macOS Cocoa execution outside sandbox.

| Feature / Subsystem | Implemented | Integrated | Automated Test | Live-Tested on Host | Status / Notes |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Bounded 12-Step DAG & Crash Recovery (`UNCERTAIN`) | YES | YES | YES | NOT LIVE-TESTED | Verified in `test_creed_final.py` + `test_v1_5_agent_core.py` |
| 6-Path Routing & Autonomy Modes (`ASSISTED`/`SUPERVISED`/`RESTRICTED_AUTOMATION`) | YES | YES | YES | NOT LIVE-TESTED | Verified in `test_creed_final.py` |
| Concurrent Read-Only DAG Execution | YES | YES | YES | NOT LIVE-TESTED | `peak_concurrency >= 2` verified |
| Reasoning Profiles (8) & Bounded Context Assembler | YES | YES | YES | NOT LIVE-TESTED | Scenario C in `test_creed_v5_v6.py` |
| Unified Search Engine (`/api/search`) | YES | YES | YES | NOT LIVE-TESTED | Scenario C in `test_creed_v5_v6.py` |
| Memory V3 (8 Categories, Consolidation, Contradictions, Graph) | YES | YES | YES | NOT LIVE-TESTED | Scenario E in `test_creed_v5_v6.py` + `test_creed_v4.py` |
| Project Intelligence V2 (Analyze, Staleness, Cross-Project) | YES | YES | YES | NOT LIVE-TESTED | Scenario A in `test_creed_v5_v6.py` |
| Research Operator (SSRF Guard, Claims, Contradictions, Cited Report) | YES | YES | YES | NOT LIVE-TESTED | Scenario B in `test_creed_v5_v6.py` + `test_creed_v4.py` |
| Workflow Ecosystem V2 (10 Templates, Variables, Versioning, Rollback) | YES | YES | YES | NOT LIVE-TESTED | `test_creed_v4.py` + Scenario D |
| Unified Work Tasks, Dev Sessions & Daily Briefing | YES | YES | YES | NOT LIVE-TESTED | Scenario F in `test_creed_v5_v6.py` |
| V6 Specialized Agent Coordinator & Plan Revisions | YES | YES | YES | NOT LIVE-TESTED | Scenarios D & G in `test_creed_v5_v6.py` |
| Typed Persistent Event Store & Notification Center | YES | YES | YES | NOT LIVE-TESTED | Scenario H + `test_creed_v4.py` |
| App Profiles, Capability Registry & Reference Extension | YES | YES | YES | NOT LIVE-TESTED | Scenario H (`plugins/hello_inspector`) |
| Backup, Integrity Verify, Restore Preview & Guarded Restore | YES | YES | YES | NOT LIVE-TESTED | Scenario H in `test_creed_v5_v6.py` |
| Live Email / Calendar OAuth Integrations | PARTIAL | PARTIAL | NO | BLOCKED | No OAuth credentials provisioned; explicitly reported as unconfigured |
| Live Ollama Inference & PySide6 Cocoa Desktop | YES | YES | SKIPPED IN SANDBOX | NOT LIVE-TESTED | Run `.venv/bin/python scripts/verify_creed.py` and `runcreed.py` locally |
