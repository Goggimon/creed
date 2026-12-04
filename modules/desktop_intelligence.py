from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

SUPPORTED_APP_CAPABILITIES: dict[str, dict[str, Any]] = {
    "Safari": {
        "supported": ["open_app", "open_url", "inspect_frontmost"],
        "unsupported": ["arbitrary_dom_injection", "password_autofill"],
        "notes": "URL opening via macOS LaunchServices; window title requires Automation permission.",
    },
    "Visual Studio Code": {
        "supported": ["open_app", "open_file_in_editor", "inspect_frontmost"],
        "unsupported": ["debugger_step_control", "extension_install"],
        "notes": "File opening supported via `open -a` inside authorized roots.",
    },
    "Terminal": {
        "supported": ["open_app", "inspect_frontmost"],
        "unsupported": ["silent_unapproved_shell_execution"],
        "notes": "Code/test execution goes through CREED's approval-gated operators.",
    },
    "Finder": {
        "supported": ["open_app", "inspect_frontmost", "authorized_filesystem_ops"],
        "unsupported": ["system_directory_modification"],
        "notes": "Filesystem actions strictly scoped to authorized roots.",
    },
    "Shortcuts": {
        "supported": ["list_shortcuts"],
        "unsupported": ["unapproved_shortcut_execution"],
        "notes": "Uses native macOS `shortcuts list` CLI.",
    },
}


def _run_cmd(cmd: list[str], timeout: int = 6) -> tuple[int, str, str]:
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        return proc.returncode, (proc.stdout or "").strip(), (proc.stderr or "").strip()
    except subprocess.TimeoutExpired:
        return 124, "", "Command timed out."
    except Exception as exc:
        return 1, "", str(exc)


def mac_list_installed_apps(filter_text: str = "") -> str:
    """List installed macOS .app bundles in /Applications and ~/Applications."""
    if sys.platform != "darwin":
        return "mac_list_installed_apps is only supported on macOS."

    search_dirs = [Path("/Applications"), Path.home() / "Applications"]
    needle = (filter_text or "").strip().lower()
    apps: list[str] = []
    for base in search_dirs:
        if not base.exists():
            continue
        try:
            for item in sorted(base.iterdir(), key=lambda p: p.name.lower()):
                if item.suffix == ".app":
                    name = item.stem
                    if not needle or needle in name.lower():
                        apps.append(name)
        except PermissionError:
            continue

    unique = sorted(set(apps), key=str.lower)
    if not unique:
        return (
            f"No installed applications matching '{filter_text}' found."
            if needle
            else "No installed applications found in /Applications."
        )
    return f"Installed macOS applications ({len(unique)}):\n" + "\n".join(f"- {a}" for a in unique[:60])


def mac_desktop_context() -> str:
    """Inspect frontmost macOS application and active window title via AppleScript with honest permission reporting."""
    if sys.platform != "darwin" or not shutil.which("osascript"):
        return "mac_desktop_context is only supported on macOS with osascript."

    app_script = 'tell application "System Events" to get name of first application process whose frontmost is true'
    code, app_name, err = _run_cmd(["osascript", "-e", app_script], timeout=5)
    if code != 0:
        return (
            "Desktop context unavailable: macOS Automation/Accessibility permission may be required "
            f"for System Events ({err or 'permission denied'})."
        )

    win_script = (
        'tell application "System Events" to tell (first application process whose frontmost is true) '
        'to get name of front window'
    )
    w_code, win_title, _ = _run_cmd(["osascript", "-e", win_script], timeout=5)
    if w_code == 0 and win_title:
        return f"Frontmost App: {app_name}\nActive Window: {win_title}"
    return f"Frontmost App: {app_name}\nActive Window: (unavailable or requires Accessibility permission)"


def mac_list_shortcuts(filter_text: str = "") -> str:
    """List available Apple Shortcuts via the native macOS `shortcuts` CLI."""
    if sys.platform != "darwin" or not shutil.which("shortcuts"):
        return "mac_list_shortcuts requires macOS with the `shortcuts` CLI."

    code, out, err = _run_cmd(["shortcuts", "list"], timeout=8)
    if code != 0:
        return f"Unable to list macOS Shortcuts: {err or 'permission denied or unavailable'}."

    needle = (filter_text or "").strip().lower()
    names = [ln.strip() for ln in out.splitlines() if ln.strip()]
    if needle:
        names = [n for n in names if needle in n.lower()]
    if not names:
        return (
            f"No macOS Shortcuts matching '{filter_text}'."
            if needle
            else "No macOS Shortcuts found."
        )
    return f"macOS Shortcuts ({len(names)}):\n" + "\n".join(f"- {n}" for n in names[:40])


def mac_app_capabilities(app_name: str = "") -> str:
    """Return CREED's explicit registry of supported vs unsupported macOS application capabilities."""
    key = (app_name or "").strip().lower()
    if key:
        for name, info in SUPPORTED_APP_CAPABILITIES.items():
            if name.lower() == key or key in name.lower():
                return (
                    f"Application Capability Registry — {name}:\n"
                    f"- Supported: {', '.join(info['supported'])}\n"
                    f"- Unsupported: {', '.join(info['unsupported'])}\n"
                    f"- Notes: {info['notes']}"
                )
        return (
            f"Application '{app_name}' is not in CREED's specialized capability registry. "
            "Supported generic operations: open_app (via LaunchServices) and read-only process listing. "
            "Arbitrary UI scripting is explicitly unsupported."
        )
    lines = ["CREED Supported macOS Application Capabilities:"]
    for name, info in SUPPORTED_APP_CAPABILITIES.items():
        lines.append(f"- {name}: supported=[{', '.join(info['supported'])}] | unsupported=[{', '.join(info['unsupported'])}]")
    return "\n".join(lines)


def collect_system_metrics() -> dict[str, Any]:
    """Collect real read-only macOS CPU, memory, disk, and top-process metrics."""
    load_avg = os.getloadavg() if hasattr(os, "getloadavg") else (0.0, 0.0, 0.0)
    cpu_count = os.cpu_count() or 1

    mem_total_gb = 0.0
    mem_used_gb = 0.0
    if sys.platform == "darwin":
        code, mem_out, _ = _run_cmd(["sysctl", "-n", "hw.memsize"], timeout=3)
        if code == 0 and mem_out.isdigit():
            mem_total_gb = round(int(mem_out) / (1024 ** 3), 2)
        v_code, vm_out, _ = _run_cmd(["vm_stat"], timeout=3)
        if v_code == 0 and vm_out:
            page_sz = 16384
            m_ps = re.search(r"page size of (\d+) bytes", vm_out)
            if m_ps:
                page_sz = int(m_ps.group(1))
            active = wired = compressed = 0
            for ln in vm_out.splitlines():
                if "Pages active:" in ln:
                    active = int(re.sub(r"\D", "", ln.split(":", 1)[1]) or 0)
                elif "Pages wired down:" in ln:
                    wired = int(re.sub(r"\D", "", ln.split(":", 1)[1]) or 0)
                elif "Pages occupied by compressor:" in ln:
                    compressed = int(re.sub(r"\D", "", ln.split(":", 1)[1]) or 0)
            mem_used_gb = round(((active + wired + compressed) * page_sz) / (1024 ** 3), 2)

    usage = shutil.disk_usage(str(Path.home()))
    disk_total_gb = round(usage.total / (1024 ** 3), 1)
    disk_free_gb = round(usage.free / (1024 ** 3), 1)
    disk_used_pct = round(((usage.total - usage.free) / max(1, usage.total)) * 100.0, 1)

    top_procs: list[dict[str, Any]] = []
    p_code, p_out, _ = _run_cmd(["ps", "-Ao", "pid=,pcpu=,pmem=,comm=", "-r"], timeout=4)
    if p_code == 0:
        for ln in p_out.splitlines()[:8]:
            parts = ln.strip().split(None, 3)
            if len(parts) == 4:
                top_procs.append(
                    {
                        "pid": int(parts[0]) if parts[0].isdigit() else 0,
                        "cpu_pct": float(parts[1]) if re.match(r"^\d+(\.\d+)?$", parts[1]) else 0.0,
                        "mem_pct": float(parts[2]) if re.match(r"^\d+(\.\d+)?$", parts[2]) else 0.0,
                        "name": Path(parts[3]).name,
                    }
                )

    return {
        "cpu_cores": cpu_count,
        "load_1m": round(load_avg[0], 2),
        "load_5m": round(load_avg[1], 2),
        "load_15m": round(load_avg[2], 2),
        "mem_total_gb": mem_total_gb,
        "mem_used_gb": mem_used_gb,
        "disk_total_gb": disk_total_gb,
        "disk_free_gb": disk_free_gb,
        "disk_used_pct": disk_used_pct,
        "top_processes": top_procs,
    }


def mac_system_metrics() -> str:
    m = collect_system_metrics()
    proc_lines = "\n".join(
        f"  - {p['name']} (PID {p['pid']}): CPU {p['cpu_pct']}% | MEM {p['mem_pct']}%"
        for p in m["top_processes"][:5]
    )
    return (
        f"System Metrics (Read-Only):\n"
        f"- CPU: {m['cpu_cores']} cores | Load avg: {m['load_1m']} / {m['load_5m']} / {m['load_15m']}\n"
        f"- Memory: {m['mem_used_gb']} GB used / {m['mem_total_gb']} GB total\n"
        f"- Disk (Home): {m['disk_free_gb']} GB free / {m['disk_total_gb']} GB ({m['disk_used_pct']}% used)\n"
        f"- Top Processes:\n{proc_lines or '  (unavailable)'}"
    )


def register_tools(registry) -> None:
    registry.register(
        name="mac_list_installed_apps",
        description="List installed macOS applications in /Applications and ~/Applications.",
        parameters={
            "type": "object",
            "properties": {
                "filter_text": {"type": "string", "description": "Optional substring filter for app names"}
            },
        },
        handler=mac_list_installed_apps,
        capabilities=["mac_read"],
        side_effect="read_only",
    )
    registry.register(
        name="mac_desktop_context",
        description="Inspect the currently frontmost macOS application and active window title.",
        parameters={"type": "object", "properties": {}},
        handler=mac_desktop_context,
        capabilities=["mac_read"],
        side_effect="read_only",
    )
    registry.register(
        name="mac_list_shortcuts",
        description="List available Apple Shortcuts on this Mac.",
        parameters={
            "type": "object",
            "properties": {
                "filter_text": {"type": "string", "description": "Optional substring filter"}
            },
        },
        handler=mac_list_shortcuts,
        capabilities=["mac_read"],
        side_effect="read_only",
    )
    registry.register(
        name="mac_app_capabilities",
        description="Inspect CREED's explicit registry of supported vs unsupported macOS application automations.",
        parameters={
            "type": "object",
            "properties": {"app_name": {"type": "string", "description": "Optional application name"}},
        },
        handler=mac_app_capabilities,
        capabilities=["mac_read"],
        side_effect="read_only",
    )
    registry.register(
        name="mac_system_metrics",
        description="Read live CPU load, memory usage, disk space, and top resource-consuming processes (read-only).",
        parameters={"type": "object", "properties": {}},
        handler=mac_system_metrics,
        capabilities=["mac_read"],
        side_effect="read_only",
    )
