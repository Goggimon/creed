# modules/mac_control.py

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path
from typing import Optional

from modules.file_intelligence import (
    batch_organize_apply,
    batch_organize_preview,
    classify_directory_files,
    find_recent_files,
    get_allowed_roots,
    get_file_info,
    grep_content,
    list_directory,
    make_directory,
    move_file,
    read_document_text,
    rename_file,
    resolve_authorized_path,
    undo_last_batch,
)

DOCUMENTS_ROOT = (Path.home() / "Documents").resolve()


def _run(cmd: list[str], input_text: Optional[str] = None, timeout: int = 10) -> tuple[int, str, str]:
    proc = subprocess.run(
        cmd,
        input=input_text,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )
    return proc.returncode, proc.stdout.strip(), proc.stderr.strip()


def _resolve_safe_path(path_str: str) -> Path:
    return resolve_authorized_path(path_str)


def mac_open_app(app_name: str) -> str:
    if sys.platform != "darwin":
        return "mac_open_app is only supported on macOS."
    code, _, err = _run(["open", "-a", app_name])
    if code == 0:
        return f"Opened {app_name}."
    return f"Could not open '{app_name}': {err or 'app not found'}"


def mac_open_url(url: str) -> str:
    u = (url or "").strip()
    if not u:
        return "URL cannot be empty."
    if "://" not in u and "." in u and not u.startswith(("javascript:", "file:", "data:")):
        u = f"https://{u}"
    if not u.startswith(("http://", "https://")):
        return "URL must start with http:// or https://"
    code, _, err = _run(["open", u])
    return f"Opened {u} in browser." if code == 0 else f"Failed to open URL: {err}"


def mac_list_running_apps() -> str:
    code, out, err = _run(["ps", "-Ao", "comm="])
    if code != 0:
        return f"Failed to list apps: {err}"
    apps = sorted({
        Path(line.strip()).name
        for line in out.splitlines()
        if ".app/Contents/MacOS/" in line
    })
    return "Running apps:\n" + ("\n".join(f"- {a}" for a in apps[:25]) if apps else "(none)")


def mac_close_app(app_name: str) -> str:
    name = app_name.strip()
    if not name:
        return "App name is required."
    code, _, _ = _run(["pkill", "-ix", name])
    return f"Closed {name}." if code == 0 else f"No running process matched '{name}'."


def mac_clipboard_read() -> str:
    if not shutil.which("pbpaste"):
        return "pbpaste not available on this OS."
    code, out, err = _run(["pbpaste"])
    if code == 0:
        return out if out else "(Clipboard is empty)"
    return f"Failed to read clipboard: {err}"


def mac_clipboard_write(text: str) -> str:
    if not shutil.which("pbcopy"):
        return "pbcopy not available on this OS."
    code, _, err = _run(["pbcopy"], input_text=text)
    if code == 0:
        return "Copied text to Mac clipboard."
    return f"Failed to write clipboard: {err}"


def mac_notify(title: str, message: str) -> str:
    if sys.platform != "darwin" or not shutil.which("osascript"):
        return "mac_notify is only supported on macOS."
    clean_title = (title or "CREED").replace('"', '\\"').replace("\n", " ")[:80]
    clean_msg = (message or "").replace('"', '\\"').replace("\n", " ")[:240]
    if not clean_msg:
        return "Error: notification message cannot be empty."
    script = f'display notification "{clean_msg}" with title "{clean_title}"'
    code, _, err = _run(["osascript", "-e", script], timeout=5)
    if code == 0:
        return f"Displayed notification '{clean_title}'."
    return f"Failed to display notification: {err}"


def mac_system_info() -> str:
    if sys.platform != "darwin":
        return "mac_system_info is only supported on macOS."
    _, batt, _ = _run(["pmset", "-g", "batt"])
    _, up, _ = _run(["uptime"])
    _, disk, _ = _run(["df", "-h", str(Path.home())])
    disk_line = disk.splitlines()[-1] if disk else ""
    return f"Battery:\n{batt}\n\nUptime:\n{up}\n\nHome Disk:\n{disk_line}"


def fs_list_dir(path: str = "") -> str:
    return list_directory(path)


def fs_mkdir(path: str) -> str:
    return make_directory(path)


def fs_move_file(source: str, destination: str, overwrite: bool = False) -> str:
    return move_file(source, destination, overwrite=overwrite)


def fs_rename_file(path: str, new_name: str) -> str:
    return rename_file(path, new_name)


def fs_file_info(path: str) -> str:
    return get_file_info(path)


def fs_classify_files(path: str) -> str:
    return classify_directory_files(path)


def fs_grep_content(query: str, path: str = "", max_results: int = 30) -> str:
    return grep_content(query=query, path=path, max_results=max_results)


def fs_find_recent(path: str = "", days: int = 7, category: str = "", limit: int = 25) -> str:
    return find_recent_files(path=path, days=days, category=category, limit=limit)


def fs_batch_organize_preview(path: str) -> str:
    return batch_organize_preview(path=path)


def fs_batch_organize_apply(path: str) -> str:
    return batch_organize_apply(path=path)


def fs_undo_last_batch() -> str:
    return undo_last_batch()


def fs_search_files(query: str, subfolder: str = "") -> str:
    try:
        roots = [resolve_authorized_path(subfolder)] if subfolder.strip() else get_allowed_roots()
        q = query.strip().lower()
        matches = []
        for root in roots:
            if not root.exists():
                continue
            for p in root.rglob("*"):
                if ".venv" in p.parts or ".git" in p.parts or "node_modules" in p.parts:
                    continue
                if p.is_file() and (not q or q in p.name.lower()):
                    matches.append(f"- {p} ({p.stat().st_size // 1024} KB)")
                    if len(matches) >= 25:
                        break
            if len(matches) >= 25:
                break
        return "\n".join(matches) if matches else f"No files matching '{query}' in authorized directories."
    except Exception as e:
        return f"Search failed: {e}"


def fs_write_file(
    path: str,
    content: str,
    open_in_vscode: bool = False,
    overwrite: bool = False,
) -> str:
    try:
        target = resolve_authorized_path(path)
        if target.exists() and not overwrite:
            return f"Error: file already exists at {target} (set overwrite=true to replace)."
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        if open_in_vscode and sys.platform == "darwin":
            _run(["open", "-a", "Visual Studio Code", str(target)])
        return f"Wrote {len(content)} chars to {target}"
    except Exception as e:
        return f"Failed to write file: {e}"


def fs_read_file(path: str) -> str:
    return read_document_text(path, max_chars=4000)


def run_python_file(path: str) -> str:
    try:
        target = resolve_authorized_path(path)
        if not target.exists():
            return f"Python file not found: {target}"
        code, out, err = _run([sys.executable, str(target)], timeout=15)
        if code == 0:
            return f"Output:\n{out or '(no output)'}"
        return f"Exit {code}:\n{err or out}"
    except Exception as e:
        return f"Failed to run script: {e}"


def register_tools(registry):
    registry.register(
        name="mac_open_app",
        description="Open an application on the user's Mac (e.g., Spotify, Safari, Terminal, Visual Studio Code).",
        parameters={
            "type": "object",
            "properties": {
                "app_name": {"type": "string", "description": "Application name on macOS"}
            },
            "required": ["app_name"],
        },
        handler=mac_open_app,
        capabilities=["mac_app_control"],
        side_effect="system_control",
    )
    registry.register(
        name="mac_open_url",
        description="Open an http/https URL in the user's default Mac browser.",
        parameters={
            "type": "object",
            "properties": {
                "url": {"type": "string", "description": "Full URL starting with https:// or http://"}
            },
            "required": ["url"],
        },
        handler=mac_open_url,
        capabilities=["browser_open"],
        side_effect="external",
    )
    registry.register(
        name="mac_list_running_apps",
        description="List currently running GUI applications on the user's Mac.",
        parameters={"type": "object", "properties": {}},
        handler=mac_list_running_apps,
        capabilities=["mac_read"],
        side_effect="read_only",
    )
    registry.register(
        name="mac_close_app",
        description="Close a running user application on macOS by process/app name.",
        parameters={
            "type": "object",
            "properties": {
                "app_name": {"type": "string", "description": "Application/process name to close"}
            },
            "required": ["app_name"],
        },
        handler=mac_close_app,
        capabilities=["mac_app_control"],
        side_effect="system_control",
        requires_approval=True,
    )
    registry.register(
        name="mac_clipboard_read",
        description="Read the current text contents of the Mac clipboard.",
        parameters={"type": "object", "properties": {}},
        handler=mac_clipboard_read,
        capabilities=["clipboard_read"],
        side_effect="read_only",
    )
    registry.register(
        name="mac_clipboard_write",
        description="Copy text to the Mac clipboard.",
        parameters={
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "Text to copy to clipboard"}
            },
            "required": ["text"],
        },
        handler=mac_clipboard_write,
        capabilities=["clipboard_write"],
        side_effect="local_write",
    )
    registry.register(
        name="mac_notify",
        description="Display a desktop notification on macOS.",
        parameters={
            "type": "object",
            "properties": {
                "title": {"type": "string", "description": "Notification title"},
                "message": {"type": "string", "description": "Notification body text"},
            },
            "required": ["title", "message"],
        },
        handler=mac_notify,
        capabilities=["mac_notify"],
        side_effect="local_write",
    )
    registry.register(
        name="mac_system_info",
        description="Get Mac battery status, charging state, system uptime, and home disk space.",
        parameters={"type": "object", "properties": {}},
        handler=mac_system_info,
        capabilities=["mac_read"],
        side_effect="read_only",
    )
    registry.register(
        name="fs_list_dir",
        description="List files and subdirectories inside an authorized directory (~/Documents or ~/Downloads).",
        parameters={
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Directory path inside ~/Documents or ~/Downloads (or empty to list authorized roots)"}
            },
        },
        handler=fs_list_dir,
        capabilities=["filesystem_read"],
        side_effect="read_only",
    )
    registry.register(
        name="fs_mkdir",
        description="Create a directory inside ~/Documents or ~/Downloads.",
        parameters={
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Directory path to create inside ~/Documents or ~/Downloads"}
            },
            "required": ["path"],
        },
        handler=fs_mkdir,
        capabilities=["filesystem_write"],
        side_effect="local_write",
        requires_approval=True,
    )
    registry.register(
        name="fs_move_file",
        description="Move a file safely within ~/Documents or ~/Downloads without deleting originals on failure.",
        parameters={
            "type": "object",
            "properties": {
                "source": {"type": "string", "description": "Source file path"},
                "destination": {"type": "string", "description": "Destination file or directory path"},
                "overwrite": {"type": "boolean", "description": "Overwrite if destination exists (default false)"},
            },
            "required": ["source", "destination"],
        },
        handler=fs_move_file,
        capabilities=["filesystem_write"],
        side_effect="local_write",
        requires_approval=True,
    )
    registry.register(
        name="fs_rename_file",
        description="Rename a file or folder within ~/Documents or ~/Downloads.",
        parameters={
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Existing file or directory path"},
                "new_name": {"type": "string", "description": "New filename (no slashes)"},
            },
            "required": ["path", "new_name"],
        },
        handler=fs_rename_file,
        capabilities=["filesystem_write"],
        side_effect="local_write",
        requires_approval=True,
    )
    registry.register(
        name="fs_file_info",
        description="Get metadata, category, size, modified time, and SHA-256 prefix for a file or folder.",
        parameters={
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "File or folder path inside ~/Documents or ~/Downloads"}
            },
            "required": ["path"],
        },
        handler=fs_file_info,
        capabilities=["filesystem_read"],
        side_effect="read_only",
    )
    registry.register(
        name="fs_classify_files",
        description="Classify files in a directory into documents, images, archives, installers, code, and detect duplicates.",
        parameters={
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Directory path inside ~/Documents or ~/Downloads"}
            },
            "required": ["path"],
        },
        handler=fs_classify_files,
        capabilities=["filesystem_read"],
        side_effect="read_only",
    )
    registry.register(
        name="fs_grep_content",
        description="Search text content inside files within ~/Documents or ~/Downloads.",
        parameters={
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Text to search for"},
                "path": {"type": "string", "description": "Optional subfolder or file path"},
                "max_results": {"type": "integer", "description": "Maximum matches (default 30)"},
            },
            "required": ["query"],
        },
        handler=fs_grep_content,
        capabilities=["filesystem_read"],
        side_effect="read_only",
    )
    registry.register(
        name="fs_find_recent",
        description="Find recently modified files in ~/Documents or ~/Downloads, optionally filtered by category.",
        parameters={
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Optional directory path"},
                "days": {"type": "integer", "description": "Lookback window in days (default 7)"},
                "category": {"type": "string", "description": "Optional category (documents, images, code, archives, installers)"},
                "limit": {"type": "integer", "description": "Maximum files to return (default 25)"},
            },
        },
        handler=fs_find_recent,
        capabilities=["filesystem_read"],
        side_effect="read_only",
    )
    registry.register(
        name="fs_batch_organize_preview",
        description="Preview organizing top-level files in an authorized directory into category subfolders without moving any files.",
        parameters={
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Directory path to preview"}
            },
            "required": ["path"],
        },
        handler=fs_batch_organize_preview,
        capabilities=["filesystem_read"],
        side_effect="read_only",
    )
    registry.register(
        name="fs_batch_organize_apply",
        description="Organize top-level files in an authorized directory into category subfolders and record an undo ledger (requires approval).",
        parameters={
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Directory path to organize"}
            },
            "required": ["path"],
        },
        handler=fs_batch_organize_apply,
        capabilities=["filesystem_write"],
        side_effect="local_write",
        requires_approval=True,
    )
    registry.register(
        name="fs_undo_last_batch",
        description="Revert the most recent batch file organization using the recorded undo ledger (requires approval).",
        parameters={"type": "object", "properties": {}},
        handler=fs_undo_last_batch,
        capabilities=["filesystem_write"],
        side_effect="local_write",
        requires_approval=True,
    )
    registry.register(
        name="fs_search_files",
        description="Search for files by filename across ~/Documents and ~/Downloads (or a specific subfolder).",
        parameters={
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Filename keyword"},
                "subfolder": {"type": "string", "description": "Optional directory path inside ~/Documents or ~/Downloads"},
            },
            "required": ["query"],
        },
        handler=fs_search_files,
        capabilities=["filesystem_read"],
        side_effect="read_only",
    )
    registry.register(
        name="fs_write_file",
        description="Create or write a text/markdown/code file inside ~/Documents or ~/Downloads.",
        parameters={
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Target file path inside ~/Documents or ~/Downloads"},
                "content": {"type": "string", "description": "Full file content to write"},
                "open_in_vscode": {"type": "boolean", "description": "Open in Visual Studio Code (default false)"},
                "overwrite": {"type": "boolean", "description": "Overwrite existing file (default false)"},
            },
            "required": ["path", "content"],
        },
        handler=fs_write_file,
        capabilities=["filesystem_write"],
        side_effect="local_write",
        requires_approval=True,
    )
    registry.register(
        name="fs_read_file",
        description="Read text from a TXT, Markdown, code, RTF/DOCX, or PDF document inside ~/Documents or ~/Downloads.",
        parameters={
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "File path inside ~/Documents or ~/Downloads"}
            },
            "required": ["path"],
        },
        handler=fs_read_file,
        capabilities=["filesystem_read"],
        side_effect="read_only",
    )
    registry.register(
        name="run_python_file",
        description="Execute a Python script inside ~/Documents or ~/Downloads and return its stdout/stderr.",
        parameters={
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Path to the .py file"}
            },
            "required": ["path"],
        },
        handler=run_python_file,
        capabilities=["shell_exec"],
        side_effect="system_control",
        requires_approval=True,
    )
