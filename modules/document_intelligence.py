from __future__ import annotations

import difflib
import re
from pathlib import Path
from typing import Optional

from modules.file_intelligence import read_document_text, resolve_authorized_path


def doc_compare(
    path_a: str,
    path_b: str,
    max_diff_lines: int = 80,
    allowed_roots: Optional[list[Path]] = None,
) -> str:
    """Compare two authorized documents and return a structured summary + unified diff excerpt."""
    try:
        file_a = resolve_authorized_path(path_a, allowed_roots=allowed_roots)
        file_b = resolve_authorized_path(path_b, allowed_roots=allowed_roots)
        if not file_a.exists() or not file_a.is_file():
            return f"Error: document not found: {file_a}"
        if not file_b.exists() or not file_b.is_file():
            return f"Error: document not found: {file_b}"

        text_a = read_document_text(str(file_a), max_chars=20000, allowed_roots=allowed_roots)
        text_b = read_document_text(str(file_b), max_chars=20000, allowed_roots=allowed_roots)
        lines_a = text_a.splitlines()
        lines_b = text_b.splitlines()
        ratio = difflib.SequenceMatcher(None, text_a, text_b).ratio()

        diff = list(
            difflib.unified_diff(
                lines_a,
                lines_b,
                fromfile=file_a.name,
                tofile=file_b.name,
                lineterm="",
                n=2,
            )
        )
        added = sum(1 for ln in diff if ln.startswith("+") and not ln.startswith("+++"))
        removed = sum(1 for ln in diff if ln.startswith("-") and not ln.startswith("---"))

        header = (
            f"Document Comparison:\n"
            f"- A: {file_a.name} ({len(lines_a)} lines, {len(text_a)} chars)\n"
            f"- B: {file_b.name} ({len(lines_b)} lines, {len(text_b)} chars)\n"
            f"- Similarity: {ratio * 100:.1f}% | +{added} added / -{removed} removed lines"
        )
        if not diff:
            return f"{header}\nNo textual differences detected."
        excerpt = "\n".join(diff[: max(10, min(int(max_diff_lines), 200))])
        truncated = "\n... (diff truncated)" if len(diff) > max_diff_lines else ""
        return f"{header}\n\nDiff excerpt:\n{excerpt}{truncated}"
    except Exception as exc:
        return f"Failed to compare documents: {exc}"


def doc_extract_tables(
    path: str,
    max_rows: int = 40,
    allowed_roots: Optional[list[Path]] = None,
) -> str:
    """Extract Markdown pipe tables or CSV/TSV tabular blocks from an authorized document."""
    try:
        target = resolve_authorized_path(path, allowed_roots=allowed_roots)
        if not target.exists() or not target.is_file():
            return f"Error: document not found: {target}"

        text = read_document_text(str(target), max_chars=25000, allowed_roots=allowed_roots)
        ext = target.suffix.lower()

        if ext in (".csv", ".tsv"):
            sep = "\t" if ext == ".tsv" else ","
            rows = [ln.split(sep) for ln in text.splitlines() if ln.strip()]
            if not rows:
                return f"No rows found in {target.name}."
            preview = [" | ".join(c.strip() for c in row) for row in rows[: max(5, max_rows)]]
            return f"Extracted {len(rows)} rows from {target.name} (showing {len(preview)}):\n" + "\n".join(preview)

        # Markdown pipe tables
        lines = text.splitlines()
        tables: list[list[str]] = []
        current: list[str] = []
        for ln in lines:
            if "|" in ln and re.search(r"\|.*\|", ln):
                current.append(ln.strip())
            else:
                if len(current) >= 2:
                    tables.append(current)
                current = []
        if len(current) >= 2:
            tables.append(current)

        if not tables:
            return f"No Markdown or CSV/TSV tables found in {target.name}."

        out = [f"Found {len(tables)} table(s) in {target.name}:"]
        for idx, tbl in enumerate(tables[:5], start=1):
            out.append(f"\nTable {idx} ({len(tbl)} rows):")
            out.extend(tbl[: max(5, max_rows)])
        return "\n".join(out)
    except Exception as exc:
        return f"Failed to extract tables: {exc}"


def doc_write_report(
    path: str,
    title: str,
    sections: str,
    overwrite: bool = False,
    allowed_roots: Optional[list[Path]] = None,
) -> str:
    """Write a structured Markdown report inside an authorized directory."""
    try:
        target = resolve_authorized_path(path, allowed_roots=allowed_roots)
        if target.exists() and not overwrite:
            return f"Error: report already exists at '{target}' (set overwrite=true to replace)."
        clean_title = (title or "CREED Report").strip()
        body = (sections or "").strip()
        if not body:
            return "Error: report content/sections cannot be empty."
        content = f"# {clean_title}\n\n{body}\n"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        return f"Wrote Markdown report '{clean_title}' ({len(content)} chars) to {target}"
    except Exception as exc:
        return f"Failed to write report: {exc}"


def register_tools(registry) -> None:
    registry.register(
        name="doc_compare",
        description="Compare two authorized documents (TXT, Markdown, code, PDF) and report similarity and unified diff.",
        parameters={
            "type": "object",
            "properties": {
                "path_a": {"type": "string", "description": "First document path"},
                "path_b": {"type": "string", "description": "Second document path"},
                "max_diff_lines": {"type": "integer", "description": "Maximum diff lines to return (default 80)"},
            },
            "required": ["path_a", "path_b"],
        },
        handler=doc_compare,
        capabilities=["filesystem_read"],
        side_effect="read_only",
    )
    registry.register(
        name="doc_extract_tables",
        description="Extract Markdown pipe tables or CSV/TSV rows from an authorized document.",
        parameters={
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Document path"},
                "max_rows": {"type": "integer", "description": "Maximum rows per table (default 40)"},
            },
            "required": ["path"],
        },
        handler=doc_extract_tables,
        capabilities=["filesystem_read"],
        side_effect="read_only",
    )
    registry.register(
        name="doc_write_report",
        description="Write a structured Markdown report inside an authorized directory (~/Documents or ~/Downloads).",
        parameters={
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Destination .md file path"},
                "title": {"type": "string", "description": "Report title"},
                "sections": {"type": "string", "description": "Markdown body content"},
                "overwrite": {"type": "boolean", "description": "Overwrite existing report (default false)"},
            },
            "required": ["path", "title", "sections"],
        },
        handler=doc_write_report,
        capabilities=["filesystem_write"],
        side_effect="local_write",
        requires_approval=True,
    )
