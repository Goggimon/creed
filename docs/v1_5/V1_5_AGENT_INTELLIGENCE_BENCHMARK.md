# CREED V1.5 — Agent Intelligence Benchmark (33 Scenarios)

**Overall Status:** `PASS` (Integration / Scripted & Real Tool Execution)  
**Score:** `33 / 33` scenarios passed | Unnecessary approvals: `0` | Incorrect success claims: `0`

## Summary by Category
| Category | Scenarios | Passed | Status | Key Coverage |
| :--- | :---: | :---: | :--- | :--- |
| Simple app control (`S01–S03`) | 3 | 3 | `PASS` | Approval gates on `mac_open_app` / `mac_close_app`; read-only `mac_system_info` |
| File discovery (`S04–S06`) | 3 | 3 | `PASS` | `~/Documents`, `~/Downloads`, SHA-256 metadata inspection |
| File organization (`S07–S09`) | 3 | 3 | `PASS` | Duplicate classification, `fs_mkdir`, `fs_move_file`, `fs_rename_file` + verification |
| PDF reading (`S10–S12`) | 3 | 3 | `PASS` | FlateDecode text extraction; honest `empty` and `image_only_or_unreadable` reporting |
| Multi-step workflows (`S13–S15`) | 3 | 3 | `PASS` | 3-step `PlanningEngine` DAG, dependent execution, LLM JSON plan parsing |
| Ambiguous instructions (`S16–S18`) | 3 | 3 | `PASS` | Non-hijacking `IntentRouter` + `complexity_classifier` routing |
| Missing files (`S19–S21`) | 3 | 3 | `PASS` | Honest error reporting for missing read/move/info targets |
| Invalid paths (`S22–S24`) | 3 | 3 | `PASS` | Outside-root, traversal, and separator rejection |
| Tool failures (`S25–S27`) | 3 | 3 | `PASS` | Malformed JSON args, unknown tool, `VERIFICATION_FAILED` on missing output |
| Partial execution (`S28–S29`) | 2 | 2 | `PASS` | Step 0 preserved when Step 1 rejected; `overwrite=False` protection |
| Recovery (`S30–S31`) | 2 | 2 | `PASS` | In-flight non-idempotent step -> `UNCERTAIN`; unstarted step -> re-queued |
| Replanning / DAG limits (`S32–S33`) | 2 | 2 | `PASS` | Cyclic/self-dependency rejected; >12-step plan rejected |

*Note:* Live LLM-driven tool selection remains `BLOCKED` in the sandbox (see `V1_5_LIVE_OLLAMA_REPORT.md`).
