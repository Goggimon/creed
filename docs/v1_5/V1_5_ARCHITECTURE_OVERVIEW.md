# CREED V1.5 — Architecture Overview

**Milestone:** CREED V1.5 — Autonomous Agent Core (consolidating V1.3 + V1.4 + V1.5)  
**Target Runtime:** Python >=3.9 (verified on `3.9.6`, `arm64`, macOS)  

## Architectural Separation of Responsibilities

CREED V1.5 separates five distinct agent responsibilities:
1. **Understanding (`core/router.py`, `intelligence/complexity_classifier.py`)**: Tightened `IntentRouter.dispatch()` to handle explicit `/command` and direct short intents without hijacking natural-language tool/file prompts; `classify_complexity()` routes file-organization, PDF, and macOS directives with `needs_tools=True`.
2. **Planning (`core/planner.py`)**: `PlanningEngine` builds bounded (max 12 steps), acyclic (`0 <= dep < idx`) `ExecutionPlan` DAGs with read-only discovery preceding approval-gated modifications.
3. **Execution (`core/engine.py`, `core/tasks.py`)**: Foreground chat turns (`inline_approval=True`) and background tasks share `TaskOrchestrator`, `ToolRegistry`, and `SQLiteTaskRepository`.
4. **Verification (`core/verifier.py`)**: `VerificationEngine` inspects post-action filesystem/app state and records `ExecutionStatus` (`SUCCESS`, `VERIFICATION_FAILED`, `FAILED`, etc.) and concrete evidence on each `TaskStep`.
5. **Reporting (`api/server.py`, `gui/main_window.py`, `gui/components/tasks_tab.py`)**: Honest status reporting over WebSocket and GUI banners/inspectors without confusing generated text with executed actions.
