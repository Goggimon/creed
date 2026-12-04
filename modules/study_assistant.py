"""CREED V7 Student-First Study Assistant & Revision Planner.

Strictly grounded in authorized local files:
- Never scans outside authorized folders (uses modules.file_intelligence).
- Explicitly separates extracted source facts/formulas from generated study aids.
- Never fabricates citations or pretends to have read unreadable documents.
- Never fabricates user timetables when deadlines/hours are not provided.
"""

from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Optional

from modules.file_intelligence import (
    read_document_text,
    resolve_authorized_path,
)


_FORMULA_PATTERN = re.compile(
    r"(?:^|\s)([A-Za-z][A-Za-z0-9_]{0,6}\s*=\s*[^\n,;]{2,60})"
)
_DEFINITION_PATTERN = re.compile(
    r"^(?:[-*•]\s*)?(?:\*\*)?([A-Z][A-Za-z0-9\s\-/()]{2,48})(?:\*\*)?\s*(?::|—|-|\bis defined as\b|\brefers to\b)\s+(.{12,240})$"
)
_HEADING_PATTERN = re.compile(r"^(#{1,4}\s+.+|[0-9]+(?:\.[0-9]+)*\s+[A-Z][^\n]{2,80})$")


class StudyAssistant:
    """Grounded study document analyzer, revision sheet builder, mistake explainer, and revision planner."""

    def __init__(self, data_dir: str | Path = "data"):
        self._data_dir = Path(data_dir)
        self._data_dir.mkdir(parents=True, exist_ok=True)
        self._doubts_file = self._data_dir / "study_doubts.json"

    def _load_doubts(self) -> list[dict[str, Any]]:
        if not self._doubts_file.exists():
            return []
        try:
            data = json.loads(self._doubts_file.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except Exception:
            return []

    def _save_doubts(self, items: list[dict[str, Any]]) -> None:
        tmp = self._doubts_file.with_suffix(".tmp")
        tmp.write_text(json.dumps(items, indent=2) + "\n", encoding="utf-8")
        tmp.replace(self._doubts_file)

    # ── Document-Grounded Study Analysis ──────────────────────────────────────

    def analyze_document(
        self,
        path: str,
        allowed_roots: Optional[list[Path]] = None,
    ) -> dict[str, Any]:
        """Extract headings, definitions, formulas, and key points strictly from an authorized file."""
        try:
            target = resolve_authorized_path(path, allowed_roots=allowed_roots)
        except Exception as exc:
            return {"status": "error", "error": f"Path not authorized or invalid: {exc}"}

        if not target.exists() or not target.is_file():
            return {"status": "error", "error": f"Study document not found: {target}"}

        if target.stat().st_size == 0:
            return {
                "status": "unreadable",
                "source_file": str(target),
                "error": "File is empty; no study content could be extracted.",
            }
        if target.suffix.lower() in (".txt", ".md", ".csv", ".py", ".json"):
            if len(target.read_text(encoding="utf-8", errors="ignore").strip()) < 15:
                return {
                    "status": "unreadable",
                    "source_file": str(target),
                    "error": "File contains too little readable text to analyze.",
                }
        raw = read_document_text(str(target), max_chars=40000, allowed_roots=allowed_roots)
        if not raw or raw.startswith("Error:") or raw.startswith("Failed to") or len(raw.strip()) < 15:
            return {
                "status": "unreadable",
                "source_file": str(target),
                "error": (
                    "Could not extract readable text from this file. "
                    "If it is a scanned PDF, run OCR first or provide a text-selectable copy."
                ),
            }

        lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
        headings: list[str] = []
        definitions: list[dict[str, str]] = []
        formulas: list[dict[str, str]] = []
        seen_formulas: set[str] = set()
        seen_defs: set[str] = set()

        for idx, ln in enumerate(lines, start=1):
            if _HEADING_PATTERN.match(ln) and len(headings) < 25:
                headings.append(ln.lstrip("# ").strip())

            m_def = _DEFINITION_PATTERN.match(ln)
            if m_def and len(definitions) < 25:
                term = m_def.group(1).strip()
                desc = m_def.group(2).strip()
                key = term.lower()
                if key not in seen_defs and len(term.split()) <= 7:
                    seen_defs.add(key)
                    definitions.append({"term": term, "definition": desc, "line": str(idx)})

            for fm in _FORMULA_PATTERN.findall(ln):
                expr = fm.strip().rstrip(".")
                if (
                    len(expr) >= 5
                    and any(ch in expr for ch in "+-*/^()0123456789")
                    and not expr.lower().startswith(("http", "www", "note", "date"))
                    and expr not in seen_formulas
                    and len(formulas) < 30
                ):
                    seen_formulas.add(expr)
                    formulas.append({"formula": expr, "context": ln[:140], "line": str(idx)})

        word_count = len(raw.split())
        return {
            "status": "ok",
            "source_file": str(target),
            "file_name": target.name,
            "word_count": word_count,
            "line_count": len(lines),
            "grounding": "extracted_from_source_document",
            "headings": headings,
            "definitions": definitions,
            "formulas": formulas,
            "excerpt": raw[:600].strip(),
        }

    def generate_revision_sheet(
        self,
        path: str,
        title: Optional[str] = None,
        allowed_roots: Optional[list[Path]] = None,
    ) -> dict[str, Any]:
        """Produce a structured Markdown revision sheet separating source extracts from generated practice prompts."""
        analysis = self.analyze_document(path, allowed_roots=allowed_roots)
        if analysis.get("status") != "ok":
            return analysis

        sheet_title = (title or f"Revision Sheet — {analysis['file_name']}").strip()
        lines = [
            f"# {sheet_title}",
            "",
            f"**Source Document:** `{analysis['file_name']}` ({analysis['word_count']} words)",
            "**Provenance Rule:** Sections marked `[From Source]` contain only items extracted directly from your file. Practice questions are generated from those extracted items.",
            "",
        ]

        if analysis["headings"]:
            lines.append("## Chapter Structure `[From Source]`")
            for h in analysis["headings"]:
                lines.append(f"- {h}")
            lines.append("")

        if analysis["definitions"]:
            lines.append("## Key Definitions `[From Source]`")
            for d in analysis["definitions"]:
                lines.append(f"- **{d['term']}** (line {d['line']}): {d['definition']}")
            lines.append("")

        if analysis["formulas"]:
            lines.append("## Formulas & Equations `[From Source]`")
            for f in analysis["formulas"]:
                lines.append(f"- `{f['formula']}` — line {f['line']}")
            lines.append("")

        questions = self.generate_practice_questions(analysis, count=5)
        lines.append("## Self-Check Practice Questions `[Generated from Source Concepts]`")
        if questions:
            for i, q in enumerate(questions, start=1):
                lines.append(f"{i}. {q['question']} *(Focus: {q['focus']})*")
        else:
            lines.append("- Add more structured definitions or equations to your notes for targeted practice questions.")

        return {
            "status": "ok",
            "title": sheet_title,
            "source_file": analysis["source_file"],
            "markdown": "\n".join(lines) + "\n",
            "counts": {
                "headings": len(analysis["headings"]),
                "definitions": len(analysis["definitions"]),
                "formulas": len(analysis["formulas"]),
                "questions": len(questions),
            },
        }

    def generate_practice_questions(
        self,
        analysis: dict[str, Any],
        count: int = 5,
    ) -> list[dict[str, str]]:
        """Generate grounded recall & application questions from extracted definitions/formulas/headings."""
        qs: list[dict[str, str]] = []
        for d in analysis.get("definitions", []):
            if len(qs) >= count:
                break
            qs.append(
                {
                    "type": "conceptual_recall",
                    "focus": d["term"],
                    "question": f"Define '{d['term']}' in your own words and state one condition where it applies.",
                    "source_line": d.get("line", ""),
                }
            )
        for f in analysis.get("formulas", []):
            if len(qs) >= count:
                break
            qs.append(
                {
                    "type": "formula_application",
                    "focus": f["formula"],
                    "question": f"State the meaning and SI units of each variable in `{f['formula']}`, and describe what happens if the primary input doubles.",
                    "source_line": f.get("line", ""),
                }
            )
        for h in analysis.get("headings", []):
            if len(qs) >= count:
                break
            qs.append(
                {
                    "type": "synthesis",
                    "focus": h,
                    "question": f"Summarize the core mechanism or principle covered in '{h}' in 3 concise bullet points.",
                    "source_line": "",
                }
            )
        return qs[: max(1, count)]

    def analyze_attempted_solution(
        self,
        problem: str,
        student_attempt: str,
        expected_answer: Optional[str] = None,
        expected_formula: Optional[str] = None,
    ) -> dict[str, Any]:
        """Evaluate a student's attempted solution and classify likely error types honestly."""
        prob = (problem or "").strip()
        attempt = (student_attempt or "").strip()
        if not prob or not attempt:
            return {
                "status": "needs_input",
                "message": "Provide both the problem statement and your attempted solution so I can pinpoint where it diverged.",
            }

        findings: list[str] = []
        error_category = "review_needed"
        matched_expected: Optional[bool] = None

        if expected_formula:
            norm_exp = re.sub(r"\s+", "", expected_formula.lower())
            norm_att = re.sub(r"\s+", "", attempt.lower())
            if norm_exp not in norm_att:
                error_category = "formula_mismatch"
                findings.append(
                    f"Expected formula `{expected_formula}` was not detected in your working."
                )

        if expected_answer:
            clean_exp = re.sub(r"\^[+-]?\d+", "", expected_answer)
            clean_att = re.sub(r"\^[+-]?\d+", "", attempt)
            exp_nums = re.findall(r"-?\d+(?:\.\d+)?", clean_exp)
            att_nums = re.findall(r"-?\d+(?:\.\d+)?", clean_att)
            if expected_answer.strip().lower() in attempt.lower():
                matched_expected = True
                error_category = "correct"
                findings.append("Your final value matches the expected answer.")
            elif exp_nums and att_nums:
                try:
                    e_val = float(exp_nums[-1])
                    a_val = float(att_nums[-1])
                    if abs(e_val + a_val) < 1e-6 and e_val != 0:
                        matched_expected = False
                        error_category = "sign_error"
                        findings.append(
                            f"Sign error detected: your final number ({a_val}) has the opposite sign of the expected value ({e_val})."
                        )
                    elif e_val != 0 and abs(a_val / e_val) in (10.0, 100.0, 1000.0, 0.1, 0.01, 0.001):
                        matched_expected = False
                        error_category = "unit_or_magnitude_error"
                        findings.append(
                            f"Power-of-10 / unit conversion slip detected: got {a_val} vs expected {e_val}."
                        )
                    else:
                        matched_expected = False
                        if error_category == "review_needed":
                            error_category = "calculation_or_conceptual_error"
                        findings.append(
                            f"Numeric mismatch: your working ends with {a_val}, while expected answer is {e_val}."
                        )
                except ValueError:
                    matched_expected = False
            else:
                matched_expected = False
                findings.append("Your attempt does not match the expected answer.")
        else:
            findings.append(
                "No reference answer key was provided; review the steps below or pass an expected answer/formula for exact verification."
            )

        return {
            "status": "ok",
            "error_category": error_category,
            "matched_expected": matched_expected,
            "findings": findings,
            "next_step": (
                "Re-check the sign and unit conversion on the final substitution."
                if error_category in ("sign_error", "unit_or_magnitude_error")
                else "Verify the governing law/formula before substituting values."
            ),
        }

    # ── Doubts & Questions Tracker ────────────────────────────────────────────

    def add_doubt(self, subject: str, question: str, source_file: str = "") -> dict[str, Any]:
        items = self._load_doubts()
        entry = {
            "id": f"doubt_{len(items) + 1}_{int(datetime.now().timestamp())}",
            "subject": (subject or "General").strip(),
            "question": question.strip(),
            "source_file": source_file.strip(),
            "status": "open",
            "created_at": datetime.now().isoformat(timespec="seconds"),
        }
        items.append(entry)
        self._save_doubts(items)
        return entry

    def list_doubts(self, status: Optional[str] = None) -> list[dict[str, Any]]:
        items = self._load_doubts()
        if status:
            return [d for d in items if d.get("status") == status]
        return items

    def resolve_doubt(self, doubt_id: str, resolution: str = "") -> Optional[dict[str, Any]]:
        items = self._load_doubts()
        for item in items:
            if item.get("id") == doubt_id:
                item["status"] = "resolved"
                item["resolution"] = resolution.strip()
                item["resolved_at"] = datetime.now().isoformat(timespec="seconds")
                self._save_doubts(items)
                return item
        return None

    # ── Deadline-Aware Study Planner ──────────────────────────────────────────

    def plan_revision(
        self,
        chapters: list[dict[str, Any]] | list[str],
        days_available: int = 3,
        daily_hours: float = 3.0,
        start_date: Optional[str] = None,
        exam_date: Optional[str] = None,
    ) -> dict[str, Any]:
        """Build a realistic, deadline-aware study plan strictly from user-provided chapters & time."""
        if not chapters:
            return {
                "status": "needs_input",
                "message": (
                    "I don't have your chapter list or timetable yet. Tell me the chapters/topics, "
                    "how many days you have, and how many hours per day you can study."
                ),
            }

        try:
            start = date.fromisoformat(start_date) if start_date else date.today()
        except ValueError:
            start = date.today()

        if exam_date:
            try:
                exam = date.fromisoformat(exam_date)
                computed_days = max(1, (exam - start).days)
                days = min(max(1, int(days_available)), computed_days) if days_available else computed_days
            except ValueError:
                days = max(1, int(days_available or 3))
        else:
            days = max(1, int(days_available or 3))

        hrs_per_day = max(0.5, min(14.0, float(daily_hours or 3.0)))

        normalized: list[dict[str, Any]] = []
        for ch in chapters:
            if isinstance(ch, str):
                name = ch.strip()
                if name:
                    normalized.append({"title": name, "hours": 1.5, "priority": "normal"})
            elif isinstance(ch, dict):
                name = str(ch.get("title") or ch.get("name") or "").strip()
                if name:
                    normalized.append(
                        {
                            "title": name,
                            "hours": max(0.5, float(ch.get("hours", 1.5))),
                            "priority": str(ch.get("priority", "normal")).lower(),
                        }
                    )

        if not normalized:
            return {"status": "needs_input", "message": "No valid chapter names were provided."}

        priority_rank = {"high": 0, "urgent": 0, "normal": 1, "low": 2}
        normalized.sort(key=lambda c: (priority_rank.get(c["priority"], 1), -c["hours"]))

        total_required = round(sum(c["hours"] for c in normalized), 2)
        total_capacity = round(days * hrs_per_day, 2)
        overloaded = total_required > total_capacity

        schedule: list[dict[str, Any]] = []
        day_buckets: list[dict[str, Any]] = [
            {
                "day": i + 1,
                "date": (start + timedelta(days=i)).isoformat(),
                "allocated_hours": 0.0,
                "capacity_hours": hrs_per_day,
                "sessions": [],
            }
            for i in range(days)
        ]

        overflow: list[dict[str, Any]] = []
        for ch in normalized:
            remaining = ch["hours"]
            for bucket in day_buckets:
                free = round(bucket["capacity_hours"] - bucket["allocated_hours"], 2)
                if free >= 0.5 and remaining > 0:
                    alloc = round(min(free, remaining), 2)
                    bucket["sessions"].append(
                        {
                            "chapter": ch["title"],
                            "hours": alloc,
                            "priority": ch["priority"],
                            "focus": "Concept review + practice problems",
                        }
                    )
                    bucket["allocated_hours"] = round(bucket["allocated_hours"] + alloc, 2)
                    remaining = round(remaining - alloc, 2)
            if remaining > 0.01:
                overflow.append({"chapter": ch["title"], "unscheduled_hours": remaining})

        schedule = day_buckets
        return {
            "status": "ok",
            "start_date": start.isoformat(),
            "exam_date": exam_date or "",
            "days": days,
            "daily_hours": hrs_per_day,
            "total_required_hours": total_required,
            "total_capacity_hours": total_capacity,
            "overloaded": overloaded,
            "overflow": overflow,
            "schedule": schedule,
            "warning": (
                f"Required study time ({total_required}h) exceeds available capacity ({total_capacity}h). "
                "Consider increasing daily hours or prioritizing high-weightage chapters."
                if overloaded
                else ""
            ),
        }

    def search_materials(
        self,
        folder: str,
        query: str,
        allowed_roots: Optional[list[Path]] = None,
    ) -> str:
        """Search only inside a user-selected authorized folder for study materials."""
        try:
            target_dir = resolve_authorized_path(folder, allowed_roots=allowed_roots)
        except Exception as exc:
            return f"Folder not authorized or invalid: {exc}"
        if not target_dir.exists() or not target_dir.is_dir():
            return f"Folder not found: {target_dir}"
        q = (query or "").strip().lower()
        matches: list[str] = []
        for item in sorted(target_dir.rglob("*")):
            if item.is_file() and (not q or q in item.name.lower()):
                matches.append(str(item))
                if len(matches) >= 30:
                    break
        if not matches:
            return f"No study materials matching '{query}' found in {target_dir}."
        return "\n".join(matches)


def register_tools(registry, study_assistant: StudyAssistant) -> None:
    def _analyze(path: str) -> str:
        res = study_assistant.analyze_document(path)
        if res.get("status") != "ok":
            return res.get("error", "Unable to analyze study document.")
        return (
            f"Analyzed '{res['file_name']}' ({res['word_count']} words, grounded in source):\n"
            f"- Headings: {len(res['headings'])}\n"
            f"- Definitions extracted: {len(res['definitions'])}\n"
            f"- Formulas extracted: {len(res['formulas'])}\n"
            f"Top headings: {', '.join(res['headings'][:6]) or 'None detected'}"
        )

    def _revision_sheet(path: str, title: str = "") -> str:
        res = study_assistant.generate_revision_sheet(path, title=title or None)
        if res.get("status") != "ok":
            return res.get("error", "Unable to generate revision sheet.")
        return res["markdown"]

    def _plan(chapters_csv: str, days_available: int = 3, daily_hours: float = 3.0, exam_date: str = "") -> str:
        chapters = [c.strip() for c in (chapters_csv or "").split(",") if c.strip()]
        res = study_assistant.plan_revision(
            chapters=chapters,
            days_available=days_available,
            daily_hours=daily_hours,
            exam_date=exam_date or None,
        )
        if res.get("status") != "ok":
            return res.get("message", "Could not build study plan.")
        lines = [f"Revision Plan ({res['days']} days, {res['daily_hours']}h/day):"]
        if res.get("warning"):
            lines.append(f"Warning: {res['warning']}")
        for d in res["schedule"]:
            sess = ", ".join(f"{s['chapter']} ({s['hours']}h)" for s in d["sessions"]) or "Buffer / Review"
            lines.append(f"- Day {d['day']} ({d['date']}): {sess}")
        return "\n".join(lines)

    def _check_attempt(problem: str, student_attempt: str, expected_answer: str = "", expected_formula: str = "") -> str:
        res = study_assistant.analyze_attempted_solution(
            problem=problem,
            student_attempt=student_attempt,
            expected_answer=expected_answer or None,
            expected_formula=expected_formula or None,
        )
        if res.get("status") != "ok":
            return res.get("message", "Unable to evaluate attempt.")
        return (
            f"Attempt Review ({res['error_category']}):\n"
            + "\n".join(f"- {f}" for f in res["findings"])
            + f"\nNext step: {res['next_step']}"
        )

    registry.register(
        name="study_analyze_document",
        description="Analyze an authorized study PDF/Markdown/text file and extract grounded headings, definitions, and formulas.",
        parameters={
            "type": "object",
            "properties": {"path": {"type": "string", "description": "Path to study file inside ~/Documents or ~/Downloads"}},
            "required": ["path"],
        },
        handler=_analyze,
        capabilities=["filesystem_read"],
        side_effect="read_only",
    )
    registry.register(
        name="study_generate_revision_sheet",
        description="Generate a structured Markdown revision sheet with source-grounded definitions, formulas, and practice questions.",
        parameters={
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Path to study file"},
                "title": {"type": "string", "description": "Optional revision sheet title"},
            },
            "required": ["path"],
        },
        handler=_revision_sheet,
        capabilities=["filesystem_read"],
        side_effect="read_only",
    )
    registry.register(
        name="study_plan_revision",
        description="Build a realistic day-by-day revision plan from a comma-separated list of chapters, days available, and daily study hours.",
        parameters={
            "type": "object",
            "properties": {
                "chapters_csv": {"type": "string", "description": "Comma-separated chapter titles"},
                "days_available": {"type": "integer", "description": "Number of study days"},
                "daily_hours": {"type": "number", "description": "Available study hours per day"},
                "exam_date": {"type": "string", "description": "Optional exam date (YYYY-MM-DD)"},
            },
            "required": ["chapters_csv"],
        },
        handler=_plan,
        capabilities=["study_planning"],
        side_effect="read_only",
    )
    registry.register(
        name="study_check_attempt",
        description="Inspect a student's attempted solution for sign, unit, formula, or calculation errors.",
        parameters={
            "type": "object",
            "properties": {
                "problem": {"type": "string"},
                "student_attempt": {"type": "string"},
                "expected_answer": {"type": "string"},
                "expected_formula": {"type": "string"},
            },
            "required": ["problem", "student_attempt"],
        },
        handler=_check_attempt,
        capabilities=["study_tutoring"],
        side_effect="read_only",
    )
