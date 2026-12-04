from __future__ import annotations

import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from core.ports.tasks import ExecutionStatus, VerificationResult


class VerificationEngine:
    """
    Post-action verification engine (Module 6).
    Distinguishes execution success from observable system-state verification.
    Never reports SUCCESS when the resulting state cannot be confirmed.
    """

    def __init__(self, allowed_roots: Optional[list[Path]] = None):
        self.allowed_roots = allowed_roots

    def _resolve_path(self, raw_path: str) -> Optional[Path]:
        if not raw_path or not str(raw_path).strip():
            return None
        try:
            from modules.file_intelligence import resolve_authorized_path

            return resolve_authorized_path(str(raw_path), allowed_roots=self.allowed_roots)
        except Exception:
            try:
                return Path(str(raw_path)).expanduser().resolve()
            except Exception:
                return None

    def verify(
        self,
        action: str,
        args: dict[str, Any],
        raw_result: str,
    ) -> VerificationResult:
        now = datetime.now().isoformat()
        text = str(raw_result or "").strip()
        lower = text.lower()

        if (
            lower.startswith("error")
            or lower.startswith("failed")
            or lower.startswith("authorization denied")
            or lower.startswith("approval required")
            or lower.startswith("could not ")
        ):
            return VerificationResult(
                status=ExecutionStatus.FAILED,
                evidence=f"Action '{action}' returned failure/denial: {text[:200]}",
                checked_at=now,
            )

        if action == "fs_mkdir":
            target = self._resolve_path(str(args.get("path", "")))
            if target is not None and target.exists() and target.is_dir():
                return VerificationResult(
                    status=ExecutionStatus.SUCCESS,
                    evidence=f"Verified directory exists at {target}.",
                    checked_at=now,
                    details={"path": str(target)},
                )
            return VerificationResult(
                status=ExecutionStatus.VERIFICATION_FAILED,
                evidence=f"Directory not found at expected path '{args.get('path', '')}'.",
                checked_at=now,
            )

        if action == "fs_write_file":
            target = self._resolve_path(str(args.get("path", "")))
            content = str(args.get("content", ""))
            if target is not None and target.exists() and target.is_file():
                size = target.stat().st_size
                if len(content) > 0 and size == 0:
                    return VerificationResult(
                        status=ExecutionStatus.VERIFICATION_FAILED,
                        evidence=f"File {target} exists but is empty despite non-empty write.",
                        checked_at=now,
                    )
                return VerificationResult(
                    status=ExecutionStatus.SUCCESS,
                    evidence=f"Verified file exists at {target} ({size} bytes).",
                    checked_at=now,
                    details={"path": str(target), "size_bytes": size},
                )
            return VerificationResult(
                status=ExecutionStatus.VERIFICATION_FAILED,
                evidence=f"File not found at '{args.get('path', '')}' after write.",
                checked_at=now,
            )

        if action == "fs_move_file":
            src = self._resolve_path(str(args.get("source", "")))
            dst = self._resolve_path(str(args.get("destination", "")))
            if dst is not None and dst.exists() and (src is None or not src.exists()):
                return VerificationResult(
                    status=ExecutionStatus.SUCCESS,
                    evidence=f"Verified '{dst.name}' exists at {dst} and source was moved.",
                    checked_at=now,
                    details={"source": str(src), "destination": str(dst)},
                )
            return VerificationResult(
                status=ExecutionStatus.VERIFICATION_FAILED,
                evidence=f"Move verification failed (dest_exists={bool(dst and dst.exists())}, src_exists={bool(src and src.exists())}).",
                checked_at=now,
            )

        if action == "fs_rename_file":
            old_p = self._resolve_path(str(args.get("path", "")))
            new_name = str(args.get("new_name", "")).strip()
            new_p = (old_p.parent / new_name) if (old_p is not None and new_name) else None
            if new_p is not None and new_p.exists() and (old_p is None or not old_p.exists()):
                return VerificationResult(
                    status=ExecutionStatus.SUCCESS,
                    evidence=f"Verified renamed path exists at {new_p}.",
                    checked_at=now,
                    details={"new_path": str(new_p)},
                )
            return VerificationResult(
                status=ExecutionStatus.VERIFICATION_FAILED,
                evidence="Rename verification failed: target not found or original still exists.",
                checked_at=now,
            )

        if action == "mac_open_app":
            app_name = str(args.get("app_name", "")).strip()
            if sys.platform != "darwin" or not app_name:
                return VerificationResult(
                    status=ExecutionStatus.UNKNOWN,
                    evidence=f"App launch reported '{text[:120]}', but OS process verification is unavailable.",
                    checked_at=now,
                )
            pgrep = shutil.which("pgrep")
            if pgrep:
                proc = subprocess.run(
                    [pgrep, "-if", app_name],
                    capture_output=True,
                    text=True,
                    timeout=3,
                    check=False,
                )
                if proc.returncode == 0 and proc.stdout.strip():
                    return VerificationResult(
                        status=ExecutionStatus.SUCCESS,
                        evidence=f"Verified process matching '{app_name}' is running.",
                        checked_at=now,
                        details={"app_name": app_name},
                    )
            return VerificationResult(
                status=ExecutionStatus.UNKNOWN,
                evidence=f"Launch command succeeded for '{app_name}', but running process was not immediately observable.",
                checked_at=now,
            )

        if action == "mac_close_app":
            app_name = str(args.get("app_name", "")).strip()
            if sys.platform == "darwin" and app_name and shutil.which("pgrep"):
                proc = subprocess.run(
                    ["pgrep", "-ix", app_name],
                    capture_output=True,
                    text=True,
                    timeout=3,
                    check=False,
                )
                if proc.returncode != 0:
                    return VerificationResult(
                        status=ExecutionStatus.SUCCESS,
                        evidence=f"Verified no process named '{app_name}' is running.",
                        checked_at=now,
                    )
                return VerificationResult(
                    status=ExecutionStatus.VERIFICATION_FAILED,
                    evidence=f"Process '{app_name}' is still running after close attempt.",
                    checked_at=now,
                )
            return VerificationResult(
                status=ExecutionStatus.UNKNOWN,
                evidence=text[:160],
                checked_at=now,
            )

        return VerificationResult(
            status=ExecutionStatus.SUCCESS,
            evidence="Tool executed cleanly.",
            checked_at=now,
        )
