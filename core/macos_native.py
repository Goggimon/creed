"""CREED V7 Native macOS Integration — Keychain Secrets, Permission Diagnostics & Safe Email/Calendar Drafts.

Design principles:
- Never bypass macOS TCC protections.
- Explain clearly why each permission is needed and link to the exact System Settings pane.
- Use native macOS Keychain (`security` CLI) so secrets do not require plaintext storage.
- Prepare email and calendar drafts locally with explicit user approval; never send silently.
"""

from __future__ import annotations

import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Optional


KEYCHAIN_SERVICE = "com.creed.assistant"


class KeychainStore:
    """Thin wrapper over native macOS Keychain via `/usr/bin/security`."""

    def __init__(self, service: str = KEYCHAIN_SERVICE):
        self.service = service

    @staticmethod
    def is_supported() -> bool:
        return sys.platform == "darwin" and Path("/usr/bin/security").exists()

    def set_secret(self, account: str, secret: str) -> dict[str, Any]:
        if not self.is_supported():
            return {"status": "unsupported", "error": "macOS Keychain CLI is unavailable on this platform."}
        acct = (account or "").strip()
        if not acct or not secret:
            return {"status": "error", "error": "Account name and secret value are required."}
        try:
            proc = subprocess.run(
                ["/usr/bin/security", "add-generic-password", "-U", "-s", self.service, "-a", acct, "-w", secret],
                capture_output=True,
                text=True,
                timeout=5,
            )
            if proc.returncode == 0:
                return {"status": "ok", "account": acct, "storage": "macos_keychain"}
            return {"status": "error", "error": proc.stderr.strip() or f"exit {proc.returncode}"}
        except Exception as exc:
            return {"status": "error", "error": str(exc)}

    def get_secret(self, account: str) -> Optional[str]:
        if not self.is_supported():
            return None
        acct = (account or "").strip()
        if not acct:
            return None
        try:
            proc = subprocess.run(
                ["/usr/bin/security", "find-generic-password", "-s", self.service, "-a", acct, "-w"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            if proc.returncode == 0:
                return proc.stdout.strip()
        except Exception:
            return None
        return None

    def delete_secret(self, account: str) -> dict[str, Any]:
        if not self.is_supported():
            return {"status": "unsupported"}
        try:
            proc = subprocess.run(
                ["/usr/bin/security", "delete-generic-password", "-s", self.service, "-a", account.strip()],
                capture_output=True,
                text=True,
                timeout=5,
            )
            return {"status": "ok" if proc.returncode == 0 else "not_found"}
        except Exception as exc:
            return {"status": "error", "error": str(exc)}


class MacOSPermissionsManager:
    """Honest, point-of-need macOS permission readiness checker and explainer."""

    PERMISSION_SPECS = [
        {
            "id": "files_and_folders",
            "title": "Files & Folders",
            "why": "Read study PDFs, notes, and code projects strictly inside folders you allow (~/Documents, ~/Downloads).",
            "settings_url": "x-apple.systempreferences:com.apple.preference.security?Privacy_FilesAndFolders",
        },
        {
            "id": "microphone",
            "title": "Microphone",
            "why": "Optional push-to-talk and offline voice commands via local Whisper STT.",
            "settings_url": "x-apple.systempreferences:com.apple.preference.security?Privacy_Microphone",
        },
        {
            "id": "automation",
            "title": "Automation (Apple Events)",
            "why": "Read upcoming Apple Calendar events, prepare Apple Mail drafts, and open selected apps on request.",
            "settings_url": "x-apple.systempreferences:com.apple.preference.security?Privacy_Automation",
        },
        {
            "id": "accessibility",
            "title": "Accessibility",
            "why": "Optional global spotlight hotkey and structured macOS UI inspection when no app API exists.",
            "settings_url": "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility",
        },
        {
            "id": "notifications",
            "title": "Notifications",
            "why": "Deliver study reminders, deadline alerts, and completed background task notices.",
            "settings_url": "x-apple.systempreferences:com.apple.preference.notifications",
        },
    ]

    def inspect_permissions(self) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        for spec in self.PERMISSION_SPECS:
            pid = spec["id"]
            status = "check_on_use"
            detail = "Requested by macOS when you first use this capability."
            if pid == "files_and_folders":
                docs = Path.home() / "Documents"
                try:
                    can_read = docs.exists() and os.access(docs, os.R_OK)
                    status = "granted" if can_read else "not_granted"
                    detail = f"~/Documents readable: {can_read}"
                except Exception as exc:
                    status = "not_granted"
                    detail = str(exc)
            elif pid == "notifications":
                status = "available" if sys.platform == "darwin" else "unsupported"
                detail = "Native macOS Notification Center via osascript/Qt."
            results.append({**spec, "status": status, "detail": detail})
        return results


class LocalCalendarEmailBridge:
    """
    Privacy-first local Email & Calendar draft helper.
    - Reads Apple Calendar events read-only (requires macOS Automation permission).
    - Writes verifiable local `.eml` email drafts and `.ics` calendar event drafts
      inside `data/drafts/` so nothing is ever sent or modified without approval.
    """

    def __init__(self, drafts_dir: str | Path = "data/drafts"):
        self.drafts_dir = Path(drafts_dir)
        self.drafts_dir.mkdir(parents=True, exist_ok=True)

    def list_upcoming_calendar_events(self, days_ahead: int = 7) -> dict[str, Any]:
        """Read-only Apple Calendar lookup via osascript; fails cleanly if Automation permission isn't granted."""
        if sys.platform != "darwin":
            return {"status": "unsupported", "events": [], "note": "Apple Calendar integration requires macOS."}
        days = max(1, min(30, int(days_ahead or 7)))
        script = (
            'set nowDate to current date\n'
            f'set endDate to nowDate + ({days} * days)\n'
            'set outLines to {}\n'
            'tell application "Calendar"\n'
            '  repeat with cal in calendars\n'
            '    set evs to (every event of cal whose start date >= nowDate and start date <= endDate)\n'
            '    repeat with e in evs\n'
            '      set end of outLines to (summary of e) & " | " & ((start date of e) as string)\n'
            '    end repeat\n'
            '  end repeat\n'
            'end tell\n'
            'return outLines as string\n'
        )
        try:
            proc = subprocess.run(
                ["/usr/bin/osascript", "-e", script],
                capture_output=True,
                text=True,
                timeout=6,
            )
            if proc.returncode != 0:
                return {
                    "status": "permission_or_unavailable",
                    "events": [],
                    "note": (
                        "Could not read Apple Calendar (grant Automation permission for Calendar in System Settings, "
                        f"or open Calendar once). Detail: {proc.stderr.strip()[:160]}"
                    ),
                }
            raw = proc.stdout.strip()
            events = [line.strip() for line in raw.splitlines() if line.strip()]
            return {"status": "ok", "days_ahead": days, "events": events}
        except Exception as exc:
            return {"status": "permission_or_unavailable", "events": [], "note": str(exc)}

    def create_email_draft(self, to: str, subject: str, body: str) -> dict[str, Any]:
        """Create a local `.eml` draft file (never sends automatically)."""
        recip = (to or "").strip()
        subj = (subject or "").strip()
        content = (body or "").strip()
        if not recip or not subj or not content:
            return {"status": "error", "error": "Recipient, subject, and body are required for an email draft."}
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        slug = "".join(c if c.isalnum() else "_" for c in subj[:32]).strip("_") or "draft"
        draft_path = self.drafts_dir / f"email_{ts}_{slug}.eml"
        eml = (
            f"To: {recip}\n"
            f"Subject: {subj}\n"
            f"X-Creed-Status: DRAFT_ONLY_NOT_SENT\n"
            f"Content-Type: text/plain; charset=utf-8\n\n"
            f"{content}\n"
        )
        draft_path.write_text(eml, encoding="utf-8")
        return {
            "status": "draft_created",
            "sent": False,
            "path": str(draft_path),
            "to": recip,
            "subject": subj,
        }

    def create_calendar_event_draft(
        self,
        title: str,
        start_iso: str,
        end_iso: str,
        notes: str = "",
    ) -> dict[str, Any]:
        """Create a local `.ics` calendar event draft (never modifies Apple Calendar silently)."""
        t = (title or "").strip()
        if not t or not start_iso or not end_iso:
            return {"status": "error", "error": "Title, start_iso, and end_iso are required."}
        try:
            dt_start = datetime.fromisoformat(start_iso)
            dt_end = datetime.fromisoformat(end_iso)
        except ValueError as exc:
            return {"status": "error", "error": f"Invalid ISO datetime: {exc}"}
        if dt_end <= dt_start:
            return {"status": "error", "error": "end_iso must be after start_iso."}

        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        slug = "".join(c if c.isalnum() else "_" for c in t[:32]).strip("_") or "event"
        ics_path = self.drafts_dir / f"event_{ts}_{slug}.ics"
        ics = (
            "BEGIN:VCALENDAR\n"
            "VERSION:2.0\n"
            "PRODID:-//CREED V7//Local Student Assistant//EN\n"
            "BEGIN:VEVENT\n"
            f"UID:creed-{ts}@local\n"
            f"DTSTART:{dt_start.strftime('%Y%m%dT%H%M%S')}\n"
            f"DTEND:{dt_end.strftime('%Y%m%dT%H%M%S')}\n"
            f"SUMMARY:{t}\n"
            f"DESCRIPTION:{(notes or '').replace(chr(10), ' ')}\n"
            "END:VEVENT\n"
            "END:VCALENDAR\n"
        )
        ics_path.write_text(ics, encoding="utf-8")
        return {
            "status": "draft_created",
            "imported": False,
            "path": str(ics_path),
            "title": t,
            "start": dt_start.isoformat(),
            "end": dt_end.isoformat(),
        }


def register_tools(
    registry,
    permissions_mgr: MacOSPermissionsManager,
    bridge: LocalCalendarEmailBridge,
) -> None:
    def _check_perms() -> str:
        items = permissions_mgr.inspect_permissions()
        return "\n".join(f"- {p['title']}: {p['status']} — {p['why']}" for p in items)

    def _upcoming(days_ahead: int = 7) -> str:
        res = bridge.list_upcoming_calendar_events(days_ahead=days_ahead)
        if res.get("status") != "ok":
            return res.get("note", "Calendar unavailable.")
        if not res["events"]:
            return f"No upcoming Apple Calendar events found in the next {days_ahead} days."
        return "Upcoming Calendar Events:\n" + "\n".join(f"- {e}" for e in res["events"])

    def _draft_email(to: str, subject: str, body: str) -> str:
        res = bridge.create_email_draft(to, subject, body)
        if res.get("status") != "draft_created":
            return f"Error: {res.get('error', 'Failed to create draft')}"
        return f"Created local email draft (not sent) at {res['path']} for {res['to']}."

    def _draft_event(title: str, start_iso: str, end_iso: str, notes: str = "") -> str:
        res = bridge.create_calendar_event_draft(title, start_iso, end_iso, notes)
        if res.get("status") != "draft_created":
            return f"Error: {res.get('error', 'Failed to create event draft')}"
        return f"Created local calendar event draft (.ics) at {res['path']} for '{res['title']}'."

    registry.register(
        name="mac_check_permissions",
        description="Check macOS permission readiness (Files & Folders, Microphone, Automation, Accessibility, Notifications).",
        parameters={"type": "object", "properties": {}},
        handler=_check_perms,
        capabilities=["system_diagnostics"],
        side_effect="read_only",
    )
    registry.register(
        name="calendar_upcoming_events",
        description="Read upcoming Apple Calendar events for the next N days (read-only; requires macOS Automation permission).",
        parameters={
            "type": "object",
            "properties": {"days_ahead": {"type": "integer", "description": "Days ahead to inspect (default 7)"}},
        },
        handler=_upcoming,
        capabilities=["calendar_read"],
        side_effect="read_only",
    )
    registry.register(
        name="draft_email",
        description="Prepare a local .eml email draft (never sends automatically; requires user approval).",
        parameters={
            "type": "object",
            "properties": {
                "to": {"type": "string"},
                "subject": {"type": "string"},
                "body": {"type": "string"},
            },
            "required": ["to", "subject", "body"],
        },
        handler=_draft_email,
        capabilities=["email_draft"],
        side_effect="local_write",
        requires_approval=True,
    )
    registry.register(
        name="draft_calendar_event",
        description="Prepare a local .ics calendar event draft (never modifies Apple Calendar silently; requires user approval).",
        parameters={
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "start_iso": {"type": "string", "description": "ISO start datetime (YYYY-MM-DDTHH:MM:SS)"},
                "end_iso": {"type": "string", "description": "ISO end datetime (YYYY-MM-DDTHH:MM:SS)"},
                "notes": {"type": "string"},
            },
            "required": ["title", "start_iso", "end_iso"],
        },
        handler=_draft_event,
        capabilities=["calendar_draft"],
        side_effect="local_write",
        requires_approval=True,
    )
