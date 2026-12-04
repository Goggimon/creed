# CREED V1.5 — Multi-Step Planning & DAG Validation

**File:** `core/planner.py`

## Key Capabilities
- **`ExecutionPlan` & `PlanValidationError`**: Bounded DAG container (`max_steps = 12`).
- **`validate_and_normalize(raw_steps, objective)`**:
  - Rejects empty plans or plans exceeding `max_steps`.
  - Validates tool existence in `ToolRegistry` (allowing `agent_turn`).
  - Enforces strict topological ordering (`0 <= dep < idx`) to prevent cycles and forward dependencies.
  - Propagates `requires_approval` from `ToolRegistry.authorize()` and sets `reversible` metadata.
- **`parse_llm_plan(raw_text, objective)`**: Extracts fenced or raw JSON plans from LLM output and validates them through `validate_and_normalize`.
- **`build_plan(objective, ...)`**: Generates structured multi-step plans (e.g., `fs_list_dir` -> `fs_classify_files` -> dependent `agent_turn` for Downloads/Documents directives) rather than single-step opaque promotion.
