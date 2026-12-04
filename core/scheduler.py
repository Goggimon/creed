from __future__ import annotations

import asyncio
import json
import threading
import time
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Awaitable, Callable


@dataclass
class ScheduledAutomation:
    id: str
    name: str
    prompt: str
    interval_minutes: int = 60
    workspace: str = "General"
    enabled: bool = True
    created_at: float = field(default_factory=time.time)
    last_run_at: float | None = None
    last_status: str = "never_run"
    last_result: str = ""
    run_count: int = 0
    history: list[dict[str, Any]] = field(default_factory=list)

    def is_due(self, now: float | None = None) -> bool:
        if not self.enabled or self.interval_minutes <= 0:
            return False
        now_ts = time.time() if now is None else now
        if self.last_run_at is None:
            return (now_ts - self.created_at) >= self.interval_minutes * 60.0
        return (now_ts - self.last_run_at) >= self.interval_minutes * 60.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class AutomationScheduler:
    """
    Explicit, user-visible scheduled workflow manager for CREED V3.
    Persists schedules to a JSON file under data/ without altering SQLite schema_version.
    """

    def __init__(self, store_path: str | Path) -> None:
        self.store_path = Path(store_path)
        self._lock = threading.Lock()
        self._items: dict[str, ScheduledAutomation] = {}
        self._task: asyncio.Task | None = None
        self._stop_event: asyncio.Event | None = None
        self._load()

    def _load(self) -> None:
        with self._lock:
            if not self.store_path.exists():
                self._items = {}
                return
            try:
                raw = json.loads(self.store_path.read_text(encoding="utf-8"))
                items = {}
                for entry in raw if isinstance(raw, list) else []:
                    item = ScheduledAutomation(
                        id=str(entry.get("id") or uuid.uuid4().hex[:10]),
                        name=str(entry.get("name") or "Untitled Automation"),
                        prompt=str(entry.get("prompt") or ""),
                        interval_minutes=max(1, int(entry.get("interval_minutes") or 60)),
                        workspace=str(entry.get("workspace") or "General"),
                        enabled=bool(entry.get("enabled", True)),
                        created_at=float(entry.get("created_at") or time.time()),
                        last_run_at=entry.get("last_run_at"),
                        last_status=str(entry.get("last_status") or "never_run"),
                        last_result=str(entry.get("last_result") or ""),
                        run_count=int(entry.get("run_count") or 0),
                        history=list(entry.get("history") or [])[-10:],
                    )
                    items[item.id] = item
                self._items = items
            except Exception:
                self._items = {}

    def _save_locked(self) -> None:
        self.store_path.parent.mkdir(parents=True, exist_ok=True)
        payload = [item.to_dict() for item in self._items.values()]
        tmp = self.store_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        tmp.replace(self.store_path)

    def list_automations(self) -> list[dict[str, Any]]:
        with self._lock:
            return [
                item.to_dict()
                for item in sorted(self._items.values(), key=lambda x: x.created_at, reverse=True)
            ]

    def get_automation(self, automation_id: str) -> dict[str, Any] | None:
        with self._lock:
            item = self._items.get(automation_id)
            return item.to_dict() if item else None

    def create_automation(
        self,
        name: str,
        prompt: str,
        interval_minutes: int = 60,
        workspace: str = "General",
        enabled: bool = True,
    ) -> dict[str, Any]:
        clean_name = (name or "").strip()
        clean_prompt = (prompt or "").strip()
        if not clean_name:
            raise ValueError("Automation name is required.")
        if not clean_prompt:
            raise ValueError("Automation prompt is required.")
        interval = max(1, min(int(interval_minutes), 10080))
        item = ScheduledAutomation(
            id=f"auto_{uuid.uuid4().hex[:10]}",
            name=clean_name,
            prompt=clean_prompt,
            interval_minutes=interval,
            workspace=(workspace or "General").strip() or "General",
            enabled=bool(enabled),
        )
        with self._lock:
            self._items[item.id] = item
            self._save_locked()
            return item.to_dict()

    def delete_automation(self, automation_id: str) -> bool:
        with self._lock:
            if automation_id not in self._items:
                return False
            del self._items[automation_id]
            self._save_locked()
            return True

    def toggle_automation(
        self, automation_id: str, enabled: bool | None = None
    ) -> dict[str, Any] | None:
        with self._lock:
            item = self._items.get(automation_id)
            if not item:
                return None
            item.enabled = (not item.enabled) if enabled is None else bool(enabled)
            self._save_locked()
            return item.to_dict()

    async def run_now(
        self,
        automation_id: str,
        executor: Callable[[ScheduledAutomation], Awaitable[str]],
    ) -> dict[str, Any]:
        with self._lock:
            item = self._items.get(automation_id)
            if not item:
                raise KeyError(f"Automation '{automation_id}' not found.")
            snapshot = ScheduledAutomation(**item.to_dict())

        started = time.time()
        try:
            output = await executor(snapshot)
            status = "succeeded"
            result_text = str(output)[:1200]
        except Exception as exc:
            status = "failed"
            result_text = f"Error: {exc}"

        elapsed_ms = round((time.time() - started) * 1000.0, 2)
        run_ts = time.time()
        record: dict[str, Any] = {
            "timestamp": run_ts,
            "status": status,
            "elapsed_ms": elapsed_ms,
            "result": result_text[:400],
        }
        with self._lock:
            live = self._items.get(automation_id)
            if live:
                live.last_run_at = run_ts
                live.last_status = status
                live.last_result = result_text
                live.run_count += 1
                live.history = (live.history + [record])[-10:]
                self._save_locked()
                return live.to_dict()
        return record

    async def tick(
        self, executor: Callable[[ScheduledAutomation], Awaitable[str]], now: float | None = None
    ) -> list[dict[str, Any]]:
        with self._lock:
            due_ids = [item.id for item in self._items.values() if item.is_due(now=now)]
        results = []
        for aid in due_ids:
            results.append(await self.run_now(aid, executor))
        return results

    def start(
        self,
        executor: Callable[[ScheduledAutomation], Awaitable[str]],
        poll_interval_seconds: float = 30.0,
    ) -> None:
        if self._task is not None and not self._task.done():
            return
        self._stop_event = asyncio.Event()

        async def _loop() -> None:
            assert self._stop_event is not None
            while not self._stop_event.is_set():
                try:
                    await self.tick(executor)
                except Exception:
                    pass
                try:
                    await asyncio.wait_for(
                        self._stop_event.wait(), timeout=max(5.0, poll_interval_seconds)
                    )
                except asyncio.TimeoutError:
                    continue

        self._task = asyncio.create_task(_loop())

    async def stop(self) -> None:
        if self._stop_event is not None:
            self._stop_event.set()
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None
