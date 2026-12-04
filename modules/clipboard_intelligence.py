from __future__ import annotations

import json
import re
import shutil
import subprocess
import uuid
from datetime import datetime
from typing import Any, Optional

from infrastructure.v4_store import SQLiteV4Store

_URL_RE = re.compile(r"https?://[^\s<>\"']+", re.IGNORECASE)


def classify_clipboard_text(text: str) -> str:
    clean = (text or "").strip()
    if not clean:
        return "text"
    if re.fullmatch(r"https?://\S+", clean, re.IGNORECASE):
        return "url"
    if (clean.startswith("{") and clean.endswith("}")) or (clean.startswith("[") and clean.endswith("]")):
        try:
            json.loads(clean)
            return "json"
        except Exception:
            pass
    if any(tok in clean for tok in ("def ", "class ", "import ", "function ", "const ", "SELECT ", "=>")):
        return "code"
    return "text"


def transform_text(text: str, operation: str) -> str:
    op = (operation or "").strip().lower()
    raw = text or ""
    if op == "uppercase":
        return raw.upper()
    if op == "lowercase":
        return raw.lower()
    if op == "title":
        return raw.title()
    if op == "strip_whitespace":
        return re.sub(r"\s+", " ", raw).strip()
    if op == "extract_urls":
        urls = _URL_RE.findall(raw)
        return "\n".join(dict.fromkeys(urls)) if urls else "(no URLs found)"
    if op == "bulletize":
        lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
        return "\n".join(f"- {ln}" for ln in lines)
    raise ValueError(
        f"Unsupported text transform '{operation}'. Valid: uppercase, lowercase, title, strip_whitespace, extract_urls, bulletize."
    )


class ClipboardManager:
    """
    Privacy-first Clipboard Intelligence subsystem.
    Never silently polls the clipboard in the background; inspection happens
    strictly on explicit user/tool invocation when privacy permission allows.
    """

    def __init__(self, store: SQLiteV4Store, *, allow_inspect: bool = True) -> None:
        self.store = store
        self.store.initialize()
        self.allow_inspect = allow_inspect

    def read_system_clipboard(self) -> dict[str, Any]:
        if not self.allow_inspect:
            return {"status": "blocked", "note": "Clipboard inspection is disabled by privacy settings.", "content": "", "kind": "text"}
        if not shutil.which("pbpaste"):
            return {"status": "unavailable", "note": "pbpaste not available on this OS.", "content": "", "kind": "text"}
        try:
            proc = subprocess.run(["pbpaste"], capture_output=True, text=True, timeout=4, check=False)
            if proc.returncode != 0:
                return {"status": "error", "note": proc.stderr.strip() or "Failed to read clipboard.", "content": "", "kind": "text"}
            content = proc.stdout or ""
            return {
                "status": "ok",
                "content": content,
                "kind": classify_clipboard_text(content),
                "length": len(content),
                "urls": _URL_RE.findall(content)[:10],
            }
        except Exception as exc:
            return {"status": "error", "note": str(exc), "content": "", "kind": "text"}

    def save_snippet(
        self,
        content: str,
        *,
        title: str = "",
        tags: Optional[list[str]] = None,
    ) -> dict[str, Any]:
        clean = (content or "").strip()
        if not clean:
            raise ValueError("Snippet content cannot be empty.")
        sid = f"clip_{uuid.uuid4().hex[:8]}"
        kind = classify_clipboard_text(clean)
        clean_title = (title or clean.splitlines()[0][:60]).strip()
        clean_tags = sorted({str(t).strip().lower() for t in (tags or []) if str(t).strip()})
        now = datetime.now().isoformat()

        with self.store.lock:
            conn = self.store.connect()
            with conn:
                conn.execute(
                    """
                    INSERT INTO clipboard_snippets (id, kind, title, content, tags_json, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (sid, kind, clean_title, clean[:10000], json.dumps(clean_tags), now),
                )
        return {
            "id": sid,
            "kind": kind,
            "title": clean_title,
            "content": clean[:10000],
            "tags": clean_tags,
            "created_at": now,
        }

    def list_snippets(self, query: str = "", limit: int = 50) -> list[dict[str, Any]]:
        q = (query or "").strip()
        with self.store.lock:
            conn = self.store.connect()
            if q:
                pat = f"%{q}%"
                rows = conn.execute(
                    """
                    SELECT * FROM clipboard_snippets
                    WHERE title LIKE ? OR content LIKE ? OR tags_json LIKE ?
                    ORDER BY created_at DESC LIMIT ?
                    """,
                    (pat, pat, pat, max(1, min(int(limit), 200))),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM clipboard_snippets ORDER BY created_at DESC LIMIT ?",
                    (max(1, min(int(limit), 200)),),
                ).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["tags"] = json.loads(d.pop("tags_json", "[]") or "[]")
                out.append(d)
            return out

    def delete_snippet(self, snippet_id: str) -> bool:
        with self.store.lock:
            conn = self.store.connect()
            with conn:
                cur = conn.execute("DELETE FROM clipboard_snippets WHERE id = ?", (snippet_id,))
                return cur.rowcount > 0


def register_tools(registry, clipboard_manager: ClipboardManager) -> None:
    def _clip_inspect() -> str:
        res = clipboard_manager.read_system_clipboard()
        if res["status"] != "ok":
            return f"Clipboard inspect ({res['status']}): {res['note']}"
        preview = res["content"][:1500] or "(empty)"
        return f"Clipboard [{res['kind']}, {res['length']} chars]:\n{preview}"

    def _clip_save(content: str, title: str = "", tags: str = "") -> str:
        tag_list = [t.strip() for t in tags.split(",") if t.strip()] if tags else []
        sn = clipboard_manager.save_snippet(content, title=title, tags=tag_list)
        return f"Saved clipboard snippet '{sn['title']}' (id={sn['id']}, kind={sn['kind']})."

    def _clip_search(query: str = "") -> str:
        items = clipboard_manager.list_snippets(query=query, limit=20)
        if not items:
            return f"No saved clipboard snippets matching '{query}'." if query else "No saved clipboard snippets."
        return "Saved snippets:\n" + "\n".join(
            f"- [{it['kind']}] {it['title']} ({it['id']}): {it['content'][:90]}" for it in items
        )

    def _clip_transform(text: str, operation: str) -> str:
        return transform_text(text, operation)

    registry.register(
        name="clip_inspect",
        description="Inspect and classify the current macOS clipboard contents on demand (requires privacy permission).",
        parameters={"type": "object", "properties": {}},
        handler=_clip_inspect,
        capabilities=["clipboard_read"],
        side_effect="read_only",
    )
    registry.register(
        name="clip_save_snippet",
        description="Save a useful text, URL, JSON, or code snippet to CREED's searchable snippet store.",
        parameters={
            "type": "object",
            "properties": {
                "content": {"type": "string", "description": "Snippet text"},
                "title": {"type": "string", "description": "Optional short title"},
                "tags": {"type": "string", "description": "Optional comma-separated tags"},
            },
            "required": ["content"],
        },
        handler=_clip_save,
        capabilities=["clipboard_write"],
        side_effect="local_write",
    )
    registry.register(
        name="clip_search_snippets",
        description="Search saved clipboard snippets by keyword or tag.",
        parameters={
            "type": "object",
            "properties": {"query": {"type": "string", "description": "Optional search query"}},
        },
        handler=_clip_search,
        capabilities=["clipboard_read"],
        side_effect="read_only",
    )
    registry.register(
        name="clip_transform_text",
        description="Transform text locally (uppercase, lowercase, title, strip_whitespace, extract_urls, bulletize).",
        parameters={
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "Input text"},
                "operation": {"type": "string", "description": "Transformation name"},
            },
            "required": ["text", "operation"],
        },
        handler=_clip_transform,
        capabilities=["clipboard_read"],
        side_effect="read_only",
    )
