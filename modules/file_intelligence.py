from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import time
import zlib
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

DEFAULT_ALLOWED_ROOTS = (
    (Path.home() / "Documents").resolve(),
    (Path.home() / "Downloads").resolve(),
)

FILE_CATEGORIES: dict[str, set[str]] = {
    "documents": {".pdf", ".txt", ".md", ".rtf", ".doc", ".docx", ".csv", ".tsv", ".json", ".yaml", ".yml", ".pages"},
    "images": {".png", ".jpg", ".jpeg", ".gif", ".webp", ".heic", ".svg", ".bmp", ".tiff"},
    "archives": {".zip", ".tar", ".gz", ".tgz", ".bz2", ".xz", ".7z", ".rar"},
    "installers": {".dmg", ".pkg", ".app", ".ipa", ".iso", ".exe", ".msi"},
    "code": {".py", ".js", ".ts", ".tsx", ".jsx", ".html", ".css", ".sh", ".sql", ".c", ".cpp", ".java"},
    "audio_video": {".mp3", ".wav", ".m4a", ".flac", ".mp4", ".mov", ".mkv", ".avi"},
}

TEXT_EXTENSIONS = {
    ".txt", ".md", ".markdown", ".json", ".csv", ".tsv", ".py", ".js", ".ts",
    ".html", ".css", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".log", ".sh",
}

_DEFAULT_UNDO_LEDGER = Path(__file__).resolve().parent.parent / "data" / "fs_undo_ledger.json"


def get_allowed_roots(allowed_roots: Optional[list[Path]] = None) -> list[Path]:
    if allowed_roots is not None:
        return [Path(r).expanduser().resolve() for r in allowed_roots]
    env_val = os.getenv("CREED_ALLOWED_PATHS", "").strip()
    if env_val:
        roots = []
        for part in env_val.split(":"):
            s = part.strip()
            if s:
                roots.append(Path(s).expanduser().resolve())
        if roots:
            return roots
    return list(DEFAULT_ALLOWED_ROOTS)


def _is_within_roots(resolved: Path, roots: list[Path]) -> bool:
    for root in roots:
        if resolved == root or root in resolved.parents:
            return True
    return False


def resolve_authorized_path(
    path_str: str,
    *,
    allowed_roots: Optional[list[Path]] = None,
    default_root: Optional[Path] = None,
) -> Path:
    """
    Resolve a path strictly inside authorized directory roots.
    Rejects path traversal and symlinks escaping authorized roots.
    """
    raw = (path_str or "").strip()
    if not raw:
        raise ValueError("Path cannot be empty.")
    roots = get_allowed_roots(allowed_roots)
    base = default_root.resolve() if default_root is not None else roots[0]

    candidate = Path(raw).expanduser()
    if not candidate.is_absolute():
        candidate = base / candidate

    resolved = candidate.resolve()
    if not _is_within_roots(resolved, roots):
        allowed_str = ", ".join(str(r) for r in roots)
        raise ValueError(f"Access denied: path '{resolved}' is outside authorized directories ({allowed_str}).")
    if candidate.is_symlink():
        link_target = candidate.resolve()
        if not _is_within_roots(link_target, roots):
            raise ValueError("Access denied: symbolic link points outside authorized directories.")
    return resolved


def classify_extension(path: Path) -> str:
    ext = path.suffix.lower()
    for cat, exts in FILE_CATEGORIES.items():
        if ext in exts:
            return cat
    return "other"


def _sha256_prefix(path: Path, max_bytes: int = 65536) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        h.update(f.read(max_bytes))
    return h.hexdigest()[:16]


def _decode_pdf_literal(raw_bytes: bytes) -> str:
    out = bytearray()
    i = 0
    n = len(raw_bytes)
    while i < n:
        ch = raw_bytes[i]
        if ch == 0x5C and i + 1 < n:
            nxt = raw_bytes[i + 1]
            escapes = {ord("n"): 10, ord("r"): 13, ord("t"): 9, ord("b"): 8, ord("f"): 12, ord("("): 40, ord(")"): 41, ord("\\"): 92}
            if nxt in escapes:
                out.append(escapes[nxt])
                i += 2
                continue
            if 48 <= nxt <= 55:
                oct_digits = raw_bytes[i + 1 : i + 4]
                m = re.match(rb"[0-7]{1,3}", oct_digits)
                if m:
                    out.append(int(m.group(0), 8) & 0xFF)
                    i += 1 + len(m.group(0))
                    continue
        out.append(ch)
        i += 1
    try:
        return out.decode("utf-8")
    except UnicodeDecodeError:
        return out.decode("latin-1", errors="replace")


def extract_pdf_text(path: Path, max_chars: int = 6000) -> dict[str, Any]:
    raw = path.read_bytes()
    if not raw.startswith(b"%PDF"):
        return {
            "status": "error",
            "pages_estimated": 0,
            "text": "",
            "note": "File does not have a valid %PDF header.",
        }

    pages_est = len(re.findall(rb"/Type\s*/Page\b(?!s)", raw))
    has_images = bool(re.search(rb"/Subtype\s*/Image\b", raw))
    chunks: list[str] = []

    for match in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", raw, re.DOTALL):
        stream_data = match.group(1)
        candidates = [stream_data]
        try:
            candidates.append(zlib.decompress(stream_data))
        except zlib.error:
            pass

        for dec in candidates:
            if b"BT" not in dec and b"Tj" not in dec and b"TJ" not in dec:
                continue
            for block in re.findall(rb"BT\b(.*?)\bET", dec, re.DOTALL):
                for lit in re.findall(rb"\((?:\\.|[^\\()])*\)\s*(?:Tj|'|\"|\])", block):
                    inner = lit[1 : lit.rfind(b")")]
                    txt = _decode_pdf_literal(inner).strip()
                    if txt:
                        chunks.append(txt)
                for arr in re.findall(rb"\[(.*?)\]\s*TJ", block, re.DOTALL):
                    parts = []
                    for lit in re.findall(rb"\((?:\\.|[^\\()])*\)", arr):
                        parts.append(_decode_pdf_literal(lit[1:-1]))
                    joined = "".join(parts).strip()
                    if joined:
                        chunks.append(joined)

    if not chunks and shutil.which("mdls"):
        try:
            proc = subprocess.run(
                ["mdls", "-raw", "-name", "kMDItemTextContent", str(path)],
                capture_output=True,
                text=True,
                timeout=4,
                check=False,
            )
            val = (proc.stdout or "").strip()
            if proc.returncode == 0 and val and val != "(null)":
                chunks.append(val)
        except Exception:
            pass

    extracted = re.sub(r"\s+", " ", " ".join(chunks)).strip()
    if not extracted:
        if has_images:
            return {
                "status": "image_only_or_unreadable",
                "pages_estimated": max(1, pages_est),
                "text": "",
                "note": "No selectable text found (image-only or scanned PDF; OCR was not performed).",
            }
        return {
            "status": "empty",
            "pages_estimated": pages_est,
            "text": "",
            "note": "PDF contains no extractable text.",
        }

    return {
        "status": "ok",
        "pages_estimated": max(1, pages_est),
        "text": extracted[:max_chars],
        "truncated": len(extracted) > max_chars,
        "note": "",
    }


def list_directory(path: str = "", allowed_roots: Optional[list[Path]] = None) -> str:
    try:
        roots = get_allowed_roots(allowed_roots)
        if not path.strip():
            lines = ["Authorized directories:"]
            for r in roots:
                exists_lbl = "exists" if r.exists() else "missing"
                lines.append(f"- {r} ({exists_lbl})")
            return "\n".join(lines)

        target = resolve_authorized_path(path, allowed_roots=roots)
        if not target.exists():
            return f"Directory not found: {target}"
        if not target.is_dir():
            return f"Not a directory: {target}"

        entries = sorted(target.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
        if not entries:
            return f"Directory '{target}' is empty."

        lines = [f"Contents of {target} ({len(entries)} items):"]
        for item in entries[:100]:
            if item.name.startswith("."):
                continue
            if item.is_dir():
                lines.append(f"- [DIR] {item.name}/")
            else:
                kb = max(1, item.stat().st_size // 1024) if item.stat().st_size > 0 else 0
                cat = classify_extension(item)
                sym = " (symlink)" if item.is_symlink() else ""
                lines.append(f"- [FILE/{cat}] {item.name} ({kb} KB){sym}")
        return "\n".join(lines)
    except Exception as exc:
        return f"Error listing directory: {exc}"


def make_directory(path: str, allowed_roots: Optional[list[Path]] = None) -> str:
    try:
        target = resolve_authorized_path(path, allowed_roots=allowed_roots)
        if target.exists() and not target.is_dir():
            return f"Error: '{target}' already exists and is a file."
        target.mkdir(parents=True, exist_ok=True)
        return f"Created directory: {target}"
    except Exception as exc:
        return f"Failed to create directory: {exc}"


def move_file(
    source: str,
    destination: str,
    overwrite: bool = False,
    allowed_roots: Optional[list[Path]] = None,
) -> str:
    try:
        src = resolve_authorized_path(source, allowed_roots=allowed_roots)
        dst = resolve_authorized_path(destination, allowed_roots=allowed_roots)
        if not src.exists():
            return f"Error: source not found: {src}"
        if dst.exists() and dst.is_dir():
            dst = dst / src.name
        if dst.exists() and not overwrite:
            return f"Error: destination already exists at '{dst}' (overwrite=False)."
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dst))
        return f"Moved '{src}' -> '{dst}'"
    except Exception as exc:
        return f"Failed to move file: {exc}"


def rename_file(
    path: str,
    new_name: str,
    allowed_roots: Optional[list[Path]] = None,
) -> str:
    try:
        src = resolve_authorized_path(path, allowed_roots=allowed_roots)
        clean_name = (new_name or "").strip()
        if not clean_name or "/" in clean_name or "\\" in clean_name or clean_name in (".", ".."):
            return "Error: new_name must be a valid filename without directory separators."
        if not src.exists():
            return f"Error: path not found: {src}"
        dst = resolve_authorized_path(str(src.parent / clean_name), allowed_roots=allowed_roots)
        if dst.exists():
            return f"Error: target '{dst}' already exists."
        src.rename(dst)
        return f"Renamed '{src.name}' -> '{dst.name}'"
    except Exception as exc:
        return f"Failed to rename file: {exc}"


def get_file_info(path: str, allowed_roots: Optional[list[Path]] = None) -> str:
    try:
        target = resolve_authorized_path(path, allowed_roots=allowed_roots)
        if not target.exists():
            return f"Error: path not found: {target}"
        st = target.stat()
        mtime = datetime.fromtimestamp(st.st_mtime).isoformat(timespec="seconds")
        if target.is_dir():
            count = sum(1 for _ in target.iterdir())
            return f"Directory: {target}\nItems: {count}\nModified: {mtime}"
        cat = classify_extension(target)
        digest = _sha256_prefix(target) if st.st_size > 0 else "empty"
        return (
            f"File: {target}\nCategory: {cat}\nSize: {st.st_size} bytes\n"
            f"Modified: {mtime}\nSHA256-prefix: {digest}"
        )
    except Exception as exc:
        return f"Failed to inspect file: {exc}"


def classify_directory_files(path: str, allowed_roots: Optional[list[Path]] = None) -> str:
    try:
        target = resolve_authorized_path(path, allowed_roots=allowed_roots)
        if not target.exists() or not target.is_dir():
            return f"Error: directory not found: {target}"
        buckets: dict[str, list[str]] = {k: [] for k in (*FILE_CATEGORIES.keys(), "other")}
        seen_hashes: dict[tuple[int, str], str] = {}
        duplicates: list[str] = []

        for item in sorted(target.iterdir(), key=lambda p: p.name.lower()):
            if item.name.startswith(".") or not item.is_file():
                continue
            cat = classify_extension(item)
            buckets[cat].append(item.name)
            st = item.stat()
            if st.st_size > 0:
                sig = (st.st_size, _sha256_prefix(item))
                if sig in seen_hashes:
                    duplicates.append(f"{item.name} == {seen_hashes[sig]}")
                else:
                    seen_hashes[sig] = item.name

        lines = [f"Classification for {target}:"]
        for cat, names in buckets.items():
            if names:
                lines.append(f"- {cat} ({len(names)}): {', '.join(names[:25])}")
        if duplicates:
            lines.append(f"Potential duplicates ({len(duplicates)}): {', '.join(duplicates[:10])}")
        return "\n".join(lines) if len(lines) > 1 else f"No files found in {target}."
    except Exception as exc:
        return f"Failed to classify files: {exc}"


def read_document_text(path: str, max_chars: int = 4000, allowed_roots: Optional[list[Path]] = None) -> str:
    try:
        target = resolve_authorized_path(path, allowed_roots=allowed_roots)
        if not target.exists():
            return f"File not found: {target}"
        if not target.is_file():
            return f"Error: '{target}' is not a file."

        ext = target.suffix.lower()
        if ext == ".pdf":
            res = extract_pdf_text(target, max_chars=max_chars)
            if res["status"] == "ok":
                trunc = " [truncated]" if res.get("truncated") else ""
                return f"PDF ({res['pages_estimated']} page(s){trunc}):\n{res['text']}"
            return f"PDF status ({res['status']}): {res['note']}"

        if ext in (".rtf", ".doc", ".docx") and shutil.which("textutil"):
            proc = subprocess.run(
                ["textutil", "-convert", "txt", "-stdout", str(target)],
                capture_output=True,
                text=True,
                timeout=8,
                check=False,
            )
            if proc.returncode == 0:
                txt = proc.stdout.strip()
                return txt[:max_chars] if txt else "(Document is empty)"

        if ext in TEXT_EXTENSIONS or ext == "":
            raw_bytes = target.read_bytes()
            if b"\x00" in raw_bytes[:512]:
                return f"Error: '{target.name}' appears to be a binary file."
            txt = raw_bytes.decode("utf-8", errors="replace").strip()
            return txt[:max_chars] if txt else "(File is empty)"

        return f"Unsupported binary/document format '{ext}' for '{target.name}'."
    except Exception as exc:
        return f"Failed to read file: {exc}"


def grep_content(
    query: str,
    path: str = "",
    max_results: int = 30,
    allowed_roots: Optional[list[Path]] = None,
) -> str:
    """Search text content inside authorized text/code/markdown files."""
    try:
        needle = (query or "").strip()
        if not needle:
            return "Error: search query cannot be empty."
        roots = [resolve_authorized_path(path, allowed_roots=allowed_roots)] if path.strip() else get_allowed_roots(allowed_roots)
        needle_low = needle.lower()
        limit = max(1, min(int(max_results), 100))
        matches: list[str] = []

        for root in roots:
            if not root.exists():
                continue
            files = [root] if root.is_file() else root.rglob("*")
            for p in files:
                if any(part in {".git", ".venv", "venv", "node_modules", "__pycache__"} for part in p.parts):
                    continue
                if not p.is_file() or p.suffix.lower() not in TEXT_EXTENSIONS:
                    continue
                if p.stat().st_size > 512_000:
                    continue
                try:
                    content = p.read_text(encoding="utf-8", errors="ignore")
                except Exception:
                    continue
                for lineno, line in enumerate(content.splitlines(), start=1):
                    if needle_low in line.lower():
                        matches.append(f"- {p}:{lineno}: {line.strip()[:140]}")
                        if len(matches) >= limit:
                            break
                if len(matches) >= limit:
                    break
            if len(matches) >= limit:
                break

        if not matches:
            return f"No content matches for '{needle}'."
        return f"Content matches for '{needle}' ({len(matches)}):\n" + "\n".join(matches)
    except Exception as exc:
        return f"Content grep failed: {exc}"


def find_recent_files(
    path: str = "",
    days: int = 7,
    category: str = "",
    limit: int = 25,
    allowed_roots: Optional[list[Path]] = None,
) -> str:
    """Find recently modified files within authorized roots, optionally filtered by category."""
    try:
        roots = [resolve_authorized_path(path, allowed_roots=allowed_roots)] if path.strip() else get_allowed_roots(allowed_roots)
        cutoff = time.time() - max(1, int(days)) * 86400.0
        cat_filter = (category or "").strip().lower()
        found: list[tuple[float, Path, str, int]] = []

        for root in roots:
            if not root.exists():
                continue
            for p in root.rglob("*"):
                if any(part in {".git", ".venv", "venv", "node_modules", "__pycache__"} for part in p.parts):
                    continue
                if not p.is_file() or p.name.startswith("."):
                    continue
                try:
                    st = p.stat()
                except OSError:
                    continue
                if st.st_mtime < cutoff:
                    continue
                cat = classify_extension(p)
                if cat_filter and cat != cat_filter:
                    continue
                found.append((st.st_mtime, p, cat, st.st_size))

        found.sort(key=lambda item: item[0], reverse=True)
        if not found:
            return f"No files modified within the last {days} day(s)."

        lines = [f"Recent files (last {days} day(s), showing {min(len(found), limit)} of {len(found)}):"]
        for mtime, p, cat, sz in found[: max(1, min(int(limit), 100))]:
            ts = datetime.fromtimestamp(mtime).isoformat(timespec="minutes")
            lines.append(f"- [{cat}] {p} ({max(1, sz // 1024) if sz else 0} KB, modified {ts})")
        return "\n".join(lines)
    except Exception as exc:
        return f"Recent file search failed: {exc}"


def _plan_batch_organize(target: Path) -> list[tuple[Path, Path]]:
    moves: list[tuple[Path, Path]] = []
    for item in sorted(target.iterdir(), key=lambda p: p.name.lower()):
        if item.name.startswith(".") or not item.is_file():
            continue
        cat = classify_extension(item)
        dst = target / cat / item.name
        if dst != item:
            moves.append((item, dst))
    return moves


def batch_organize_preview(
    path: str,
    allowed_roots: Optional[list[Path]] = None,
) -> str:
    """Dry-run preview of organizing files in an authorized directory into category subfolders."""
    try:
        target = resolve_authorized_path(path, allowed_roots=allowed_roots)
        if not target.exists() or not target.is_dir():
            return f"Error: directory not found: {target}"
        moves = _plan_batch_organize(target)
        if not moves:
            return f"Preview for {target}: no top-level files to organize."
        lines = [f"Dry-Run Batch Organize Preview for {target} ({len(moves)} file(s), no files moved):"]
        for src, dst in moves[:50]:
            collision = " [SKIP: destination exists]" if dst.exists() else ""
            lines.append(f"- {src.name} -> {dst.parent.name}/{dst.name}{collision}")
        return "\n".join(lines)
    except Exception as exc:
        return f"Batch organize preview failed: {exc}"


def batch_organize_apply(
    path: str,
    allowed_roots: Optional[list[Path]] = None,
    ledger_path: Optional[Path] = None,
) -> str:
    """Apply category-based file organization inside an authorized directory and record an undo ledger."""
    try:
        target = resolve_authorized_path(path, allowed_roots=allowed_roots)
        if not target.exists() or not target.is_dir():
            return f"Error: directory not found: {target}"
        moves = _plan_batch_organize(target)
        if not moves:
            return f"No top-level files to organize in {target}."

        executed: list[dict[str, str]] = []
        skipped = 0
        for src, dst in moves:
            if dst.exists():
                skipped += 1
                continue
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dst))
            executed.append({"src": str(src), "dst": str(dst)})

        if executed:
            ledger = Path(ledger_path) if ledger_path is not None else _DEFAULT_UNDO_LEDGER
            ledger.parent.mkdir(parents=True, exist_ok=True)
            history = []
            if ledger.exists():
                try:
                    history = json.loads(ledger.read_text(encoding="utf-8"))
                    if not isinstance(history, list):
                        history = []
                except Exception:
                    history = []
            history.append(
                {
                    "timestamp": datetime.now().isoformat(timespec="seconds"),
                    "directory": str(target),
                    "moves": executed,
                }
            )
            ledger.write_text(json.dumps(history[-20:], indent=2), encoding="utf-8")

        return (
            f"Organized {len(executed)} file(s) in {target} (skipped {skipped} collision(s)). "
            "Use fs_undo_last_batch to revert."
        )
    except Exception as exc:
        return f"Batch organize apply failed: {exc}"


def undo_last_batch(
    allowed_roots: Optional[list[Path]] = None,
    ledger_path: Optional[Path] = None,
) -> str:
    """Revert the most recent recorded batch organization safely within authorized roots."""
    try:
        ledger = Path(ledger_path) if ledger_path is not None else _DEFAULT_UNDO_LEDGER
        if not ledger.exists():
            return "No batch organize history found to undo."
        history = json.loads(ledger.read_text(encoding="utf-8"))
        if not isinstance(history, list) or not history:
            return "Undo ledger is empty."

        last_entry = history.pop()
        restored = 0
        skipped = 0
        for mv in reversed(last_entry.get("moves", [])):
            src = resolve_authorized_path(mv["src"], allowed_roots=allowed_roots)
            dst = resolve_authorized_path(mv["dst"], allowed_roots=allowed_roots)
            if not dst.exists() or src.exists():
                skipped += 1
                continue
            src.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(dst), str(src))
            restored += 1
            try:
                if dst.parent.exists() and not any(dst.parent.iterdir()):
                    dst.parent.rmdir()
            except OSError:
                pass

        ledger.write_text(json.dumps(history, indent=2), encoding="utf-8")
        return f"Undid last batch organize: restored {restored} file(s), skipped {skipped}."
    except Exception as exc:
        return f"Undo last batch failed: {exc}"
