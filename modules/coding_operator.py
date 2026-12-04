from __future__ import annotations

import ast
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Optional

from modules.file_intelligence import resolve_authorized_path

_SKIP_DIRS = {".git", ".venv", "venv", "node_modules", "__pycache__", ".mypy_cache", ".pytest_cache", "dist", "build"}
_CODE_EXTS = {".py", ".js", ".ts", ".tsx", ".jsx", ".swift", ".rs", ".go", ".c", ".cpp", ".h", ".java", ".sh", ".sql", ".html", ".css", ".json", ".yaml", ".yml", ".toml", ".md"}


def code_project_summary(
    path: str,
    allowed_roots: Optional[list[Path]] = None,
) -> str:
    """Summarize a software project directory inside authorized roots (languages, file counts, key entrypoints)."""
    try:
        root = resolve_authorized_path(path, allowed_roots=allowed_roots)
        if not root.exists() or not root.is_dir():
            return f"Error: project directory not found: {root}"

        ext_counts: Counter[str] = Counter()
        total_files = 0
        total_lines = 0
        entrypoints: list[str] = []
        top_dirs: list[str] = []

        for child in sorted(root.iterdir(), key=lambda p: p.name.lower()):
            if child.name in _SKIP_DIRS or child.name.startswith("."):
                continue
            if child.is_dir():
                top_dirs.append(child.name)
            elif child.name in ("main.py", "app.py", "runcreed.py", "pyproject.toml", "package.json", "Makefile", "README.md"):
                entrypoints.append(child.name)

        for p in root.rglob("*"):
            if any(part in _SKIP_DIRS for part in p.parts):
                continue
            if not p.is_file():
                continue
            total_files += 1
            ext = p.suffix.lower() or "(no ext)"
            ext_counts[ext] += 1
            if p.suffix.lower() in _CODE_EXTS and p.stat().st_size <= 250_000:
                try:
                    total_lines += len(p.read_text(encoding="utf-8", errors="ignore").splitlines())
                except Exception:
                    pass
            if total_files >= 2000:
                break

        top_exts = ", ".join(f"{ext}: {cnt}" for ext, cnt in ext_counts.most_common(8))
        lines = [
            f"Project Summary: {root}",
            f"- Files scanned: {total_files} (~{total_lines} code/doc lines)",
            f"- Top-level directories: {', '.join(top_dirs[:15]) or '(none)'}",
            f"- Detected entrypoints/manifests: {', '.join(entrypoints) or '(none)'}",
            f"- File extensions: {top_exts or '(none)'}",
        ]
        return "\n".join(lines)
    except Exception as exc:
        return f"Failed to summarize project: {exc}"


def code_search(
    path: str,
    query: str,
    extension: str = "",
    max_matches: int = 30,
    allowed_roots: Optional[list[Path]] = None,
) -> str:
    """Search for a literal string across source files in an authorized project directory."""
    try:
        root = resolve_authorized_path(path, allowed_roots=allowed_roots)
        needle = (query or "").strip()
        if not needle:
            return "Error: search query cannot be empty."
        if not root.exists():
            return f"Error: path not found: {root}"

        ext_filter = extension.strip().lower()
        if ext_filter and not ext_filter.startswith("."):
            ext_filter = f".{ext_filter}"

        needle_low = needle.lower()
        matches: list[str] = []
        limit = max(1, min(int(max_matches), 100))

        files = [root] if root.is_file() else root.rglob("*")
        for p in files:
            if any(part in _SKIP_DIRS for part in p.parts):
                continue
            if not p.is_file():
                continue
            if ext_filter and p.suffix.lower() != ext_filter:
                continue
            if not ext_filter and p.suffix.lower() not in _CODE_EXTS:
                continue
            if p.stat().st_size > 512_000:
                continue
            try:
                content = p.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                continue
            for lineno, line in enumerate(content.splitlines(), start=1):
                if needle_low in line.lower():
                    rel = p.relative_to(root) if root.is_dir() else p.name
                    matches.append(f"- {rel}:{lineno}: {line.strip()[:140]}")
                    if len(matches) >= limit:
                        break
            if len(matches) >= limit:
                break

        if not matches:
            return f"No code matches for '{needle}' in {root}."
        return f"Code search matches for '{needle}' ({len(matches)}):\n" + "\n".join(matches)
    except Exception as exc:
        return f"Code search failed: {exc}"


def code_check_syntax(
    path: str,
    allowed_roots: Optional[list[Path]] = None,
) -> str:
    """Parse Python file(s) with AST to verify syntax without executing any code."""
    try:
        target = resolve_authorized_path(path, allowed_roots=allowed_roots)
        if not target.exists():
            return f"Error: path not found: {target}"

        py_files = [target] if target.is_file() else [
            p for p in target.rglob("*.py")
            if not any(part in _SKIP_DIRS for part in p.parts)
        ]
        if not py_files:
            return f"No Python (.py) files found under {target}."

        errors: list[str] = []
        checked = 0
        for p in py_files[:500]:
            checked += 1
            try:
                source = p.read_text(encoding="utf-8", errors="replace")
                ast.parse(source, filename=str(p))
            except SyntaxError as se:
                rel = p.relative_to(target) if target.is_dir() else p.name
                errors.append(f"- {rel}:{se.lineno}: {se.msg}")

        if not errors:
            return f"Syntax check PASS: {checked} Python file(s) parsed cleanly."
        return f"Syntax check FAILED ({len(errors)} error(s) across {checked} file(s)):\n" + "\n".join(errors[:25])
    except Exception as exc:
        return f"Syntax check failed: {exc}"


def code_list_symbols(
    path: str,
    query: str = "",
    allowed_roots: Optional[list[Path]] = None,
) -> str:
    """Index Python classes and functions via AST within an authorized file or project."""
    try:
        target = resolve_authorized_path(path, allowed_roots=allowed_roots)
        if not target.exists():
            return f"Error: path not found: {target}"
        py_files = [target] if target.is_file() else [
            p for p in sorted(target.rglob("*.py"))
            if not any(part in _SKIP_DIRS for part in p.parts)
        ]
        needle = (query or "").strip().lower()
        symbols: list[str] = []
        for p in py_files[:200]:
            try:
                tree = ast.parse(p.read_text(encoding="utf-8", errors="replace"), filename=str(p))
            except SyntaxError:
                continue
            rel = p.relative_to(target) if target.is_dir() else p.name
            for node in ast.walk(tree):
                if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                    kind = "class" if isinstance(node, ast.ClassDef) else "def"
                    if not needle or needle in node.name.lower():
                        symbols.append(f"- {rel}:{node.lineno} {kind} {node.name}")
                        if len(symbols) >= 80:
                            break
            if len(symbols) >= 80:
                break
        if not symbols:
            return f"No Python symbols matching '{query}' under {target}."
        return f"Python Symbols ({len(symbols)}):\n" + "\n".join(symbols)
    except Exception as exc:
        return f"Symbol indexing failed: {exc}"


def code_git_status(
    path: str,
    allowed_roots: Optional[list[Path]] = None,
) -> str:
    """Inspect read-only git branch, short status, and recent commits in an authorized repository."""
    try:
        root = resolve_authorized_path(path, allowed_roots=allowed_roots)
        if not root.exists() or not root.is_dir():
            return f"Error: directory not found: {root}"
        if not shutil.which("git"):
            return "Error: git binary not found."
        st = subprocess.run(["git", "-C", str(root), "status", "-sb"], capture_output=True, text=True, timeout=6, check=False)
        if st.returncode != 0:
            return f"Not a git repository or git error: {(st.stderr or '').strip()}"
        lg = subprocess.run(["git", "-C", str(root), "log", "-n", "5", "--oneline"], capture_output=True, text=True, timeout=6, check=False)
        return (
            f"Git Status ({root}):\n{(st.stdout or '').strip()}\n\n"
            f"Recent Commits:\n{(lg.stdout or '(none)').strip()}"
        )
    except Exception as exc:
        return f"Git inspection failed: {exc}"


def code_run_tests(
    path: str,
    test_target: str = "",
    allowed_roots: Optional[list[Path]] = None,
) -> str:
    """Run Python unittest discovery inside an authorized project root (approval-gated)."""
    try:
        root = resolve_authorized_path(path, allowed_roots=allowed_roots)
        if not root.exists() or not root.is_dir():
            return f"Error: project directory not found: {root}"

        if test_target.strip():
            target_file = resolve_authorized_path(str(root / test_target.strip()), allowed_roots=allowed_roots)
            if not target_file.exists():
                return f"Error: test target not found: {target_file}"
            cmd = [sys.executable, "-m", "unittest", str(target_file)]
        else:
            cmd = [sys.executable, "-m", "unittest", "discover", "-s", str(root)]

        proc = subprocess.run(
            cmd,
            cwd=str(root),
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        combined = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
        tail = "\n".join(combined.splitlines()[-30:]) if combined else "(no output)"
        status = "PASS" if proc.returncode == 0 else f"FAIL (exit {proc.returncode})"
        return f"Test run {status} in {root}:\n{tail}"
    except subprocess.TimeoutExpired:
        return "Error: test run timed out after 30s."
    except Exception as exc:
        return f"Failed to run tests: {exc}"


def register_tools(registry) -> None:
    registry.register(
        name="code_project_summary",
        description="Summarize an authorized software project directory (file counts, languages, entrypoints).",
        parameters={
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Project directory path inside authorized roots"}
            },
            "required": ["path"],
        },
        handler=code_project_summary,
        capabilities=["filesystem_read"],
        side_effect="read_only",
    )
    registry.register(
        name="code_search",
        description="Search for text inside source code files within an authorized project directory.",
        parameters={
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Project directory or file path"},
                "query": {"type": "string", "description": "Literal search string"},
                "extension": {"type": "string", "description": "Optional file extension filter (e.g., py, ts)"},
                "max_matches": {"type": "integer", "description": "Maximum matches to return (default 30)"},
            },
            "required": ["path", "query"],
        },
        handler=code_search,
        capabilities=["filesystem_read"],
        side_effect="read_only",
    )
    registry.register(
        name="code_check_syntax",
        description="Check Python syntax across a file or project directory using AST without executing code.",
        parameters={
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Python file or directory path"}
            },
            "required": ["path"],
        },
        handler=code_check_syntax,
        capabilities=["filesystem_read"],
        side_effect="read_only",
    )
    registry.register(
        name="code_list_symbols",
        description="Index Python classes and functions via AST within an authorized file or project.",
        parameters={
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Python file or project directory path"},
                "query": {"type": "string", "description": "Optional symbol name filter"},
            },
            "required": ["path"],
        },
        handler=code_list_symbols,
        capabilities=["filesystem_read"],
        side_effect="read_only",
    )
    registry.register(
        name="code_git_status",
        description="Inspect read-only git branch, working tree status, and recent commits in an authorized repo.",
        parameters={
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Git repository path inside authorized roots"}
            },
            "required": ["path"],
        },
        handler=code_git_status,
        capabilities=["filesystem_read"],
        side_effect="read_only",
    )
    registry.register(
        name="code_run_tests",
        description="Run Python unittest suite inside an authorized project directory (requires user approval).",
        parameters={
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Project directory path"},
                "test_target": {"type": "string", "description": "Optional relative test file path"},
            },
            "required": ["path"],
        },
        handler=code_run_tests,
        capabilities=["shell_exec"],
        side_effect="system_control",
        requires_approval=True,
    )
