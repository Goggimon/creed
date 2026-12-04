from __future__ import annotations

import shutil
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any


class BackupManager:
    """
    CREED V5/V6 Backup, Verification, Restore Preview & Guarded Restore Manager.
    Never overwrites current data without explicit confirmation and a pre-restore safety snapshot.
    """

    def __init__(
        self,
        backups_dir: str | Path,
        *,
        db_file: str | Path,
        v4_db_file: str | Path,
        env_file: str | Path,
        data_dir: str | Path,
    ) -> None:
        self.backups_dir = Path(backups_dir)
        self.db_file = Path(db_file)
        self.v4_db_file = Path(v4_db_file)
        self.env_file = Path(env_file)
        self.data_dir = Path(data_dir)

    @staticmethod
    def _backup_sqlite(src: Path, dst: Path) -> None:
        src_conn = sqlite3.connect(str(src))
        dst_conn = sqlite3.connect(str(dst))
        try:
            src_conn.backup(dst_conn)
        finally:
            dst_conn.close()
            src_conn.close()

    def create_backup(self, prefix: str = "creed_backup") -> dict[str, Any]:
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        dest_dir = self.backups_dir / f"{prefix}_{stamp}"
        dest_dir.mkdir(parents=True, exist_ok=False)
        files: list[str] = []

        if self.db_file.exists():
            self._backup_sqlite(self.db_file, dest_dir / self.db_file.name)
            files.append(self.db_file.name)
        if self.v4_db_file.exists():
            self._backup_sqlite(self.v4_db_file, dest_dir / self.v4_db_file.name)
            files.append(self.v4_db_file.name)
        if self.env_file.exists():
            shutil.copy2(str(self.env_file), str(dest_dir / ".env"))
            files.append(".env")
        auto_path = self.data_dir / "automations.json"
        if auto_path.exists():
            shutil.copy2(str(auto_path), str(dest_dir / "automations.json"))
            files.append("automations.json")

        return {
            "status": "ok",
            "backup_id": dest_dir.name,
            "path": str(dest_dir),
            "files": files,
        }

    def list_backups(self, limit: int = 30) -> list[dict[str, Any]]:
        if not self.backups_dir.exists():
            return []
        items = []
        for entry in sorted(self.backups_dir.iterdir(), key=lambda p: p.name, reverse=True):
            if entry.is_dir() and (entry.name.startswith("creed_backup_") or entry.name.startswith("pre_restore_")):
                files = sorted(f.name for f in entry.iterdir() if f.is_file())
                items.append({"backup_id": entry.name, "path": str(entry), "files": files})
        return items[:limit]

    def _resolve_backup_dir(self, backup_id: str) -> Path:
        clean = (backup_id or "").strip()
        if not clean or "/" in clean or "\\" in clean or ".." in clean:
            raise ValueError(f"Invalid backup_id: '{backup_id}'")
        bdir = (self.backups_dir / clean).resolve()
        if not bdir.exists() or not bdir.is_dir():
            raise FileNotFoundError(f"Backup '{clean}' not found.")
        return bdir

    def verify_backup(self, backup_id: str) -> dict[str, Any]:
        bdir = self._resolve_backup_dir(backup_id)
        checks: dict[str, str] = {}
        all_ok = True
        for f in sorted(bdir.iterdir()):
            if f.suffix == ".db":
                try:
                    conn = sqlite3.connect(str(f))
                    res = conn.execute("PRAGMA integrity_check").fetchone()
                    conn.close()
                    ok = bool(res and str(res[0]).lower() == "ok")
                    checks[f.name] = "ok" if ok else f"failed: {res}"
                    if not ok:
                        all_ok = False
                except Exception as exc:
                    checks[f.name] = f"error: {exc}"
                    all_ok = False
            elif f.is_file():
                checks[f.name] = f"present ({f.stat().st_size} bytes)"
        return {"backup_id": bdir.name, "verified": all_ok, "checks": checks}

    def preview_restore(self, backup_id: str) -> dict[str, Any]:
        bdir = self._resolve_backup_dir(backup_id)
        ver = self.verify_backup(backup_id)
        plan = []
        for f in sorted(bdir.iterdir()):
            if f.name == self.db_file.name:
                plan.append({"file": f.name, "target": str(self.db_file)})
            elif f.name == self.v4_db_file.name:
                plan.append({"file": f.name, "target": str(self.v4_db_file)})
            elif f.name == ".env":
                plan.append({"file": f.name, "target": str(self.env_file)})
            elif f.name == "automations.json":
                plan.append({"file": f.name, "target": str(self.data_dir / "automations.json")})
        return {
            "backup_id": bdir.name,
            "verified": ver["verified"],
            "restore_plan": plan,
            "note": "Dry-run preview only. Pass confirm=True to execute guarded restore.",
        }

    def restore_backup(self, backup_id: str, *, confirm: bool = False) -> dict[str, Any]:
        if not confirm:
            raise PermissionError("Restore refused: explicit confirm=True is required.")
        bdir = self._resolve_backup_dir(backup_id)
        ver = self.verify_backup(backup_id)
        if not ver["verified"]:
            raise ValueError(f"Backup '{backup_id}' failed integrity verification: {ver['checks']}")

        safety = self.create_backup(prefix="pre_restore")
        restored: list[str] = []
        for f in sorted(bdir.iterdir()):
            if f.name == self.db_file.name:
                self._backup_sqlite(f, self.db_file)
                restored.append(f.name)
            elif f.name == self.v4_db_file.name:
                self._backup_sqlite(f, self.v4_db_file)
                restored.append(f.name)
            elif f.name == ".env":
                shutil.copy2(str(f), str(self.env_file))
                restored.append(f.name)
            elif f.name == "automations.json":
                self.data_dir.mkdir(parents=True, exist_ok=True)
                shutil.copy2(str(f), str(self.data_dir / "automations.json"))
                restored.append(f.name)

        return {
            "status": "restored",
            "backup_id": bdir.name,
            "safety_snapshot_id": safety["backup_id"],
            "restored_files": restored,
        }
