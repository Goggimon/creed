# CREED V1.5 — Test Matrix & Scenarios

**Test Suite:** `tests/test_v1_5_agent_core.py` (12 new V1.5 test methods) + 101 baseline tests = **113 tests passing** (`exit_code=0`, Python `3.9.6`).

## Verified Coverage
- **Inline Approval Pause/Resume & Verification** (`test_inline_approval_pause_resume_and_verification`)
- **Inline Approval Rejection** (`test_inline_approval_reject_prevents_execution`)
- **Approval Expiration, Replay & Hash Binding** (`test_approval_expiration_replay_and_hash_binding`)
- **DAG Planning & Validation** (`test_dag_planning_validation_and_dependent_execution`)
- **Restart Recovery -> `UNCERTAIN`** (`test_restart_recovery_marks_interrupted_running_uncertain`)
- **Bounded Retries & Cancellation** (`test_step_retry_and_cancellation`)
- **File Intelligence, Traversal, Symlink Escape & Overwrite Protection** (`test_file_intelligence_permissions_traversal_symlink_and_overwrite`)
- **PDF Text Extraction + Empty/Image-Only Honest Reporting** (`test_pdf_text_and_image_only_honest_reporting`)
- **Post-Action Verification Engine** (`test_post_action_verification_engine`)
- **Structured Memory CRUD, Contradiction Replacement & Untrusted Delimiters** (`test_structured_memory_crud_contradiction_and_delimiters`)
- **Concurrency, IntentRouter Non-Hijacking & Complexity Classifier** (`test_concurrent_task_submissions_and_intent_routing`)
- **GUI `TasksTab` & `"03 TASKS"` Label Sync** (`test_gui_tasks_tab_and_main_window_labels`)
