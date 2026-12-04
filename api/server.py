# api/server.py

import asyncio
import os
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Callable, Literal, Optional

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field

from config.settings import BASE_DIR, config
from core.event_bus import EventBus
from core.ports.tasks import (
    ApprovalConflictError,
    ApprovalExpiredError,
    ApprovalInvalidatedError,
    TaskNotFoundError,
    TaskRecoveryError,
    TaskStateError,
    TaskStatus,
)
from core.router import build_creed_engine


class ConnectionManager:
    def __init__(self):
        self.active_connections: list[WebSocket] = []

    async def connect(self, websocket: WebSocket, engine: Any = None):
        await websocket.accept()
        self.active_connections.append(websocket)

        state = "Idle"
        if engine is not None:
            if getattr(getattr(engine, "stt", None), "recording", False):
                state = "Recording"
            elif getattr(engine, "tts", None) is not None and engine.tts.is_speaking():
                state = "Speaking"
        await websocket.send_json({"type": "status", "state": state})

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, message: dict):
        for connection in list(self.active_connections):
            try:
                await connection.send_json(message)
            except Exception:
                self.disconnect(connection)

    async def close_all(self):
        for connection in list(self.active_connections):
            try:
                await connection.close()
            except Exception:
                pass
            finally:
                self.disconnect(connection)


class TaskStepModel(BaseModel):
    step_index: int
    name: str
    action: str
    args: dict = Field(default_factory=dict)
    requires_approval: bool = False
    outcome: str
    result: Optional[str] = None
    error: Optional[str] = None
    attempts: int = 0
    max_attempts: int = 1
    updated_at: str = ""


class TaskResponse(BaseModel):
    id: str
    conversation_id: str
    title: str
    status: str
    current_step_index: int
    steps: list[TaskStepModel]
    created_at: str
    updated_at: str
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    error: Optional[str] = None


class TaskListResponse(BaseModel):
    conversation_id: str
    tasks: list[TaskResponse]


class TaskEventModel(BaseModel):
    id: Optional[int] = None
    task_id: str
    event_type: str
    status: str
    step_index: Optional[int] = None
    message: str
    data: dict = Field(default_factory=dict)
    timestamp: str


class TaskEventsPageResponse(BaseModel):
    task_id: str
    items: list[TaskEventModel]
    total: int
    offset: int
    limit: int
    has_more: bool


class TaskStepCreateRequest(BaseModel):
    name: str
    action: str
    args: dict = Field(default_factory=dict)
    requires_approval: bool = False


class TaskCreateRequest(BaseModel):
    title: str
    conversation_id: str = "default"
    steps: list[TaskStepCreateRequest]
    timeout_s: Optional[float] = None


class TaskActionResponse(BaseModel):
    status: str
    task: TaskResponse


class ApprovalResponse(BaseModel):
    id: str
    task_id: str
    step_index: int
    action: str
    args: dict = Field(default_factory=dict)
    action_summary: str
    action_payload_hash: str
    reason: str
    status: str
    created_at: str
    expires_at: Optional[str] = None
    resolved_at: Optional[str] = None
    resolved_by: Optional[str] = None


class ApprovalListResponse(BaseModel):
    conversation_id: str
    approvals: list[ApprovalResponse]


class ApprovalResolveRequest(BaseModel):
    decision: Literal["approve", "reject", "mark_completed"]
    resolved_by: str = "user"


class ApprovalResolveResponse(BaseModel):
    status: str
    resolution: str
    approval: ApprovalResponse


def _to_task_response(task) -> TaskResponse:
    return TaskResponse(
        id=task.id,
        conversation_id=task.conversation_id,
        title=task.title,
        status=task.status.value,
        current_step_index=task.current_step_index,
        steps=[
            TaskStepModel(
                step_index=s.step_index,
                name=s.name,
                action=s.action,
                args=dict(s.args),
                requires_approval=s.requires_approval,
                outcome=s.outcome.value,
                result=s.result,
                error=s.error,
                attempts=s.attempts,
                max_attempts=s.max_attempts,
                updated_at=s.updated_at,
            )
            for s in task.steps
        ],
        created_at=task.created_at,
        updated_at=task.updated_at,
        started_at=task.started_at,
        completed_at=task.completed_at,
        error=task.error,
    )


def _to_approval_response(apr) -> ApprovalResponse:
    return ApprovalResponse(
        id=apr.id,
        task_id=apr.task_id,
        step_index=apr.step_index,
        action=apr.action,
        args=dict(apr.args),
        action_summary=apr.action_summary,
        action_payload_hash=apr.action_payload_hash,
        reason=apr.reason,
        status=apr.status,
        created_at=apr.created_at,
        expires_at=apr.expires_at,
        resolved_at=apr.resolved_at,
        resolved_by=apr.resolved_by,
    )


def _get_scoped_task(orch, task_id: str, conversation_id: str):
    task = orch.repo.get_task(task_id)
    if not task or task.conversation_id != conversation_id:
        raise HTTPException(status_code=404, detail="Task not found.")
    return task


def _parse_bool_setting(raw) -> bool:
    if isinstance(raw, bool):
        return raw
    s = str(raw).strip().lower()
    if s in ("true", "1", "yes", "on"):
        return True
    if s in ("false", "0", "no", "off"):
        return False
    raise HTTPException(status_code=422, detail=f"Invalid boolean setting value: {raw!r}")


def _write_env_atomic(env_path: Path, updates: dict[str, str]) -> None:
    orig_lines = env_path.read_text(encoding="utf-8").splitlines() if env_path.exists() else []
    remaining = dict(updates)
    new_lines: list[str] = []
    for line in orig_lines:
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and "=" in line:
            k, _ = line.split("=", 1)
            key = k.strip()
            if key in remaining:
                new_lines.append(f"{key}={remaining.pop(key)}")
                continue
        new_lines.append(line)
    for key, val in remaining.items():
        new_lines.append(f"{key}={val}")

    content = "\n".join(new_lines) + ("\n" if new_lines else "")
    env_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".env.tmp.", dir=str(env_path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(content)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_name, env_path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def create_app(engine_factory: Optional[Callable[[], Any]] = None) -> FastAPI:
    ws_manager = ConnectionManager()
    active_ws_tasks: set[asyncio.Task] = set()

    async def on_status_change(state):
        await ws_manager.broadcast({"type": "status", "state": state})

    async def on_llm_token(token):
        await ws_manager.broadcast({"type": "token", "text": token})

    async def on_llm_done():
        await ws_manager.broadcast({"type": "done"})

    async def on_speech_transcribed(text):
        await ws_manager.broadcast({"type": "user_transcription", "text": text})

    async def on_error(msg):
        await ws_manager.broadcast({"type": "error", "message": msg})

    async def on_activity(entry):
        await ws_manager.broadcast({"type": "activity", "entry": entry})

    async def on_tool_event(event):
        await ws_manager.broadcast({"type": "tool_event", "event": event})

    async def on_node_pulse(node):
        await ws_manager.broadcast({"type": "node_pulse", "node": node})

    async def on_voice_level(level):
        await ws_manager.broadcast({"type": "voice_level", "level": level})

    async def on_task_update(payload):
        await ws_manager.broadcast({"type": "task_update", "payload": payload})

    async def on_route_update(payload):
        await ws_manager.broadcast({"type": "route_update", "payload": payload})

    async def on_approval_required(payload):
        await ws_manager.broadcast({"type": "approval_required", "payload": payload})

    event_subscriptions = (
        ("status_change", on_status_change),
        ("llm_token", on_llm_token),
        ("llm_done", on_llm_done),
        ("speech_transcribed", on_speech_transcribed),
        ("error", on_error),
        ("activity", on_activity),
        ("tool_event", on_tool_event),
        ("node_pulse", on_node_pulse),
        ("voice_level", on_voice_level),
        ("task_update", on_task_update),
        ("route_update", on_route_update),
        ("approval_required", on_approval_required),
    )

    def _unsubscribe_events(bus: Optional[EventBus]) -> None:
        if bus is None:
            return
        for ev_name, cb in event_subscriptions:
            try:
                bus.unsubscribe(ev_name, cb)
            except Exception:
                pass

    async def _shutdown_app_state(app_inst: FastAPI) -> None:
        eng = getattr(app_inst.state, "engine", None)
        bus = getattr(app_inst.state, "event_bus", None)
        try:
            try:
                tasks = list(active_ws_tasks)
                for t in tasks:
                    t.cancel()
                if tasks:
                    try:
                        await asyncio.wait_for(
                            asyncio.gather(*tasks, return_exceptions=True),
                            timeout=1.0,
                        )
                    except Exception:
                        pass
                active_ws_tasks.clear()
            except Exception:
                pass

            _unsubscribe_events(bus)

            try:
                await ws_manager.close_all()
            except Exception:
                pass

            if eng is not None:
                try:
                    eng.shutdown()
                except Exception:
                    pass
        finally:
            app_inst.state.engine = None
            app_inst.state.event_bus = None

    @asynccontextmanager
    async def lifespan(app_inst: FastAPI):
        loop = asyncio.get_running_loop()
        if getattr(app_inst.state, "engine", None) is not None:
            yield
            return

        app_bus = EventBus()
        eng = None
        try:
            if engine_factory is not None:
                eng = engine_factory()
                bus = getattr(eng, "event_bus", None) or app_bus
                if getattr(eng, "event_bus", None) is None:
                    eng.event_bus = bus
            else:
                eng = build_creed_engine(event_bus=app_bus)
                bus = getattr(eng, "event_bus", app_bus)

            app_inst.state.event_bus = bus
            for ev_name, cb in event_subscriptions:
                bus.subscribe(ev_name, cb)

            eng.initialize(loop)
            app_inst.state.engine = eng
        except Exception:
            if eng is not None:
                app_inst.state.engine = eng
            await _shutdown_app_state(app_inst)
            raise

        try:
            yield
        finally:
            await _shutdown_app_state(app_inst)

    app_inst = FastAPI(lifespan=lifespan)
    app_inst.state.engine = None
    app_inst.state.event_bus = None
    app_inst.state.ws_manager = ws_manager
    app_inst.state.active_ws_tasks = active_ws_tasks

    def _get_engine():
        eng = getattr(app_inst.state, "engine", None)
        if eng is None:
            raise HTTPException(status_code=503, detail="CREED engine unavailable.")
        return eng

    def _require_orchestrator():
        orch = getattr(_get_engine(), "task_orchestrator", None)
        if orch is None:
            raise HTTPException(status_code=503, detail="Task orchestrator unavailable.")
        return orch

    @app_inst.get("/")
    def health_check():
        return {"status": "CREED backend online", "version": config.version}

    @app_inst.get("/visualizer")
    def serve_visualizer():
        return FileResponse(Path(BASE_DIR) / "gui" / "web" / "visualizer.html")

    @app_inst.get("/api/snapshot")
    def get_snapshot():
        return _get_engine().get_system_snapshot()

    @app_inst.get("/api/metrics")
    def get_metrics():
        from monitoring.latency_tracker import latency_tracker

        eng = _get_engine()
        summary = latency_tracker.get_summary()
        summary["active_tts_backend"] = eng.tts.backend
        summary["active_llm_provider"] = getattr(eng.ai, "provider_name", "unknown")
        return summary

    @app_inst.get("/api/diagnostics/logs")
    def get_diagnostic_logs(turn_id: str = "", limit: int = 40):
        from utils.logger import get_recent_events

        return {
            "turn_id": turn_id,
            "events": get_recent_events(turn_id=turn_id, limit=limit),
        }

    @app_inst.get("/api/tasks", response_model=TaskListResponse)
    def list_tasks(conversation_id: str = "default", status: str = "", limit: int = 50):
        orch = _require_orchestrator()
        statuses = None
        if status.strip():
            try:
                statuses = [TaskStatus(status.strip())]
            except ValueError:
                raise HTTPException(status_code=400, detail=f"Invalid task status: {status}")
        tasks = orch.repo.list_tasks(
            conversation_id=conversation_id,
            statuses=statuses,
            limit=max(1, min(200, limit)),
        )
        return TaskListResponse(
            conversation_id=conversation_id,
            tasks=[_to_task_response(t) for t in tasks],
        )


    @app_inst.post("/api/tasks", response_model=TaskActionResponse)
    def create_task(payload: TaskCreateRequest):
        orch = _require_orchestrator()
        if not payload.title.strip() or not payload.steps:
            raise HTTPException(status_code=400, detail="Task title and steps are required.")
        try:
            task = orch.submit_task(
                title=payload.title.strip(),
                steps=[s.model_dump() for s in payload.steps],
                conversation_id=payload.conversation_id,
                timeout_s=payload.timeout_s,
            )
            return TaskActionResponse(status="ok", task=_to_task_response(task))
        except TaskRecoveryError as exc:
            raise HTTPException(status_code=503, detail=str(exc))


    @app_inst.get("/api/tasks/{task_id}", response_model=TaskResponse)
    def get_task(task_id: str, conversation_id: str = "default"):
        orch = _require_orchestrator()
        task = _get_scoped_task(orch, task_id, conversation_id)
        return _to_task_response(task)


    @app_inst.get("/api/tasks/{task_id}/events", response_model=TaskEventsPageResponse)
    def get_task_events(task_id: str, conversation_id: str = "default", offset: int = 0, limit: int = 50):
        orch = _require_orchestrator()
        _get_scoped_task(orch, task_id, conversation_id)
        safe_offset = max(0, offset)
        safe_limit = max(1, min(200, limit))
        items, total = orch.repo.get_events_page(task_id, offset=safe_offset, limit=safe_limit)
        return TaskEventsPageResponse(
            task_id=task_id,
            items=[
                TaskEventModel(
                    id=e.id,
                    task_id=e.task_id,
                    event_type=e.event_type,
                    status=e.status,
                    step_index=e.step_index,
                    message=e.message,
                    data=dict(e.data),
                    timestamp=e.timestamp,
                )
                for e in items
            ],
            total=total,
            offset=safe_offset,
            limit=safe_limit,
            has_more=(safe_offset + len(items)) < total,
        )


    @app_inst.post("/api/tasks/{task_id}/pause", response_model=TaskActionResponse)
    def pause_task(task_id: str, conversation_id: str = "default"):
        orch = _require_orchestrator()
        _get_scoped_task(orch, task_id, conversation_id)
        try:
            updated = orch.pause_task(task_id)
            return TaskActionResponse(status="ok", task=_to_task_response(updated))
        except TaskStateError as exc:
            raise HTTPException(status_code=409, detail=str(exc))
        except TaskNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc))


    @app_inst.post("/api/tasks/{task_id}/resume", response_model=TaskActionResponse)
    def resume_task(task_id: str, conversation_id: str = "default"):
        orch = _require_orchestrator()
        _get_scoped_task(orch, task_id, conversation_id)
        try:
            updated = orch.resume_task(task_id)
            return TaskActionResponse(status="ok", task=_to_task_response(updated))
        except TaskStateError as exc:
            raise HTTPException(status_code=409, detail=str(exc))
        except TaskNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc))


    @app_inst.post("/api/tasks/{task_id}/cancel", response_model=TaskActionResponse)
    def cancel_task(task_id: str, conversation_id: str = "default"):
        orch = _require_orchestrator()
        _get_scoped_task(orch, task_id, conversation_id)
        try:
            updated = orch.cancel_task(task_id)
            return TaskActionResponse(status="ok", task=_to_task_response(updated))
        except TaskStateError as exc:
            raise HTTPException(status_code=409, detail=str(exc))
        except TaskNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc))


    @app_inst.get("/api/approvals", response_model=ApprovalListResponse)
    def list_pending_approvals(conversation_id: str = "default"):
        orch = _require_orchestrator()
        items = orch.repo.list_pending_approvals(conversation_id=conversation_id)
        return ApprovalListResponse(
            conversation_id=conversation_id,
            approvals=[_to_approval_response(a) for a in items],
        )


    @app_inst.post("/api/approvals/{approval_id}/resolve", response_model=ApprovalResolveResponse)
    def resolve_approval(
        approval_id: str,
        payload: ApprovalResolveRequest,
        conversation_id: str = "default",
    ):
        orch = _require_orchestrator()
        existing = orch.repo.get_approval(approval_id)
        if not existing:
            raise HTTPException(status_code=404, detail="Approval not found.")
        _get_scoped_task(orch, existing.task_id, conversation_id)

        eng = _get_engine()
        has_fg_waiter = hasattr(eng, "has_pending_approval_waiter") and eng.has_pending_approval_waiter(approval_id)
        try:
            if payload.decision == "reject":
                if has_fg_waiter:
                    apr = orch.approvals.reject(approval_id, resolved_by=payload.resolved_by)
                    try:
                        orch.cancel_task(apr.task_id)
                    except Exception:
                        pass
                    eng.notify_approval_resolved(approval_id, "reject", apr)
                else:
                    apr = orch.reject_and_cancel(approval_id, resolved_by=payload.resolved_by)
                return ApprovalResolveResponse(
                    status="ok",
                    resolution="rejected",
                    approval=_to_approval_response(apr),
                )
            mark_done = payload.decision == "mark_completed"
            if has_fg_waiter:
                apr = orch.approvals.approve(approval_id, resolved_by=payload.resolved_by)
                eng.notify_approval_resolved(approval_id, payload.decision, apr)
            else:
                apr = orch.approve_and_resume(
                    approval_id,
                    resolved_by=payload.resolved_by,
                    mark_uncertain_completed=mark_done,
                )
            return ApprovalResolveResponse(
                status="ok",
                resolution="marked_completed" if mark_done else "approved_for_execution",
                approval=_to_approval_response(apr),
            )
        except (ApprovalConflictError, ApprovalExpiredError, ApprovalInvalidatedError, TaskStateError) as exc:
            raise HTTPException(status_code=409, detail=str(exc))
        except TaskNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc))


    @app_inst.post("/api/memory/note")
    def add_memory_note(payload: dict):
        tag = (payload.get("tag") or "general").strip()
        note = (payload.get("note") or "").strip()
        if not note:
            raise HTTPException(status_code=400, detail="Note content is required.")
        memory_mod = _get_engine().modules.get("memory")
        if not memory_mod:
            raise HTTPException(status_code=500, detail="Memory module unavailable.")
        created = memory_mod.add_note(tag, note)
        return {"status": "ok", "note": created}


    @app_inst.delete("/api/memory/note/{note_id}")
    def delete_memory_note(note_id: int):
        memory_mod = _get_engine().modules.get("memory")
        if not memory_mod:
            raise HTTPException(status_code=500, detail="Memory module unavailable.")
        deleted = memory_mod.delete_note_by_id(note_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Note not found.")
        return {"status": "ok"}


    @app_inst.post("/api/conversations")
    def create_conversation(payload: Optional[dict] = None):
        title = ((payload or {}).get("title") or "New Conversation").strip()
        memory_mod = _get_engine().modules.get("memory")
        if not memory_mod:
            raise HTTPException(status_code=500, detail="Memory module unavailable.")
        convo = memory_mod.create_conversation(title=title)
        return {"status": "ok", "conversation": convo}


    @app_inst.get("/api/conversations/{session_id}")
    def get_conversation_messages(session_id: str):
        memory_mod = _get_engine().modules.get("memory")
        if not memory_mod:
            raise HTTPException(status_code=500, detail="Memory module unavailable.")
        return {
            "session_id": session_id,
            "messages": memory_mod.get_messages(session_id, limit=100),
        }


    @app_inst.delete("/api/conversations/{session_id}")
    def delete_conversation(session_id: str):
        memory_mod = _get_engine().modules.get("memory")
        if not memory_mod:
            raise HTTPException(status_code=500, detail="Memory module unavailable.")
        _get_engine().sessions.pop(session_id, None)
        memory_mod.delete_conversation(session_id)
        return {"status": "ok"}


    @app_inst.post("/api/workflows")
    def create_workflow(payload: dict):
        name = (payload.get("name") or "").strip()
        description = (payload.get("description") or "").strip()
        steps = payload.get("steps") or []
        if not name or not isinstance(steps, list) or not steps:
            raise HTTPException(status_code=400, detail="Workflow name and steps are required.")
        memory_mod = _get_engine().modules.get("memory")
        if not memory_mod:
            raise HTTPException(status_code=500, detail="Memory module unavailable.")
        try:
            wf = memory_mod.create_workflow(name, description or f"Custom workflow: {name}", steps)
            return {"status": "ok", "workflow": wf}
        except Exception as e:
            raise HTTPException(status_code=400, detail=str(e))


    @app_inst.post("/api/workflows/{workflow_id}/run")
    async def run_workflow(workflow_id: int):
        res = await _get_engine().run_workflow(workflow_id=workflow_id)
        if res.get("status") != "ok":
            raise HTTPException(status_code=404, detail=res.get("message", "Workflow not found."))
        return res


    @app_inst.delete("/api/workflows/{workflow_id}")
    def delete_workflow(workflow_id: int):
        memory_mod = _get_engine().modules.get("memory")
        if not memory_mod:
            raise HTTPException(status_code=500, detail="Memory module unavailable.")
        if not memory_mod.delete_workflow(workflow_id):
            raise HTTPException(status_code=404, detail="Workflow not found.")
        return {"status": "ok"}


    @app_inst.post("/api/settings")
    def update_settings(payload: dict):
        eng = _get_engine()
        if not isinstance(payload, dict):
            raise HTTPException(status_code=422, detail="Settings payload must be a JSON object.")

        mapping = {
            "ollama_model": "OLLAMA_MODEL",
            "ollama_endpoint": "OLLAMA_ENDPOINT",
            "local_provider": "CREED_LOCAL_PROVIDER",
            "cloud_provider": "CREED_CLOUD_PROVIDER",
            "cloud_model": "CREED_CLOUD_MODEL",
            "allow_cloud_escalation": "CREED_ALLOW_CLOUD_ESCALATION",
            "cloud_privacy_mode": "CREED_CLOUD_PRIVACY_MODE",
            "macos_tts_voice": "CREED_MACOS_VOICE",
            "macos_tts_rate": "CREED_TTS_RATE",
            "phone_adb_target": "CREED_PHONE_ADB_TARGET",
            "autonomy_mode": "CREED_AUTONOMY_MODE",
            "reduced_motion": "CREED_REDUCED_MOTION",
            "default_workspace": "CREED_DEFAULT_WORKSPACE",
            "max_concurrent_steps": "CREED_MAX_CONCURRENT_STEPS",
        }

        staged_env: dict[str, str] = {}
        staged_cfg: dict[str, object] = {}

        for key, env_key in mapping.items():
            if key not in payload:
                continue
            raw_val = payload[key]
            if key in ("allow_cloud_escalation", "reduced_motion"):
                bval = _parse_bool_setting(raw_val)
                staged_cfg[key] = bval
                staged_env[env_key] = "true" if bval else "false"
            elif key == "cloud_privacy_mode":
                sval = str(raw_val).strip().lower()
                if sval not in ("local_on_private", "allow_cloud"):
                    raise HTTPException(
                        status_code=422,
                        detail="cloud_privacy_mode must be 'local_on_private' or 'allow_cloud'.",
                    )
                staged_cfg[key] = sval
                staged_env[env_key] = sval
            elif key == "autonomy_mode":
                sval = str(raw_val).strip().upper()
                if sval not in ("ASSISTED", "SUPERVISED", "RESTRICTED_AUTOMATION"):
                    raise HTTPException(
                        status_code=422,
                        detail="autonomy_mode must be ASSISTED, SUPERVISED, or RESTRICTED_AUTOMATION.",
                    )
                staged_cfg[key] = sval
                staged_env[env_key] = sval
            elif key == "default_workspace":
                sval = str(raw_val).strip()
                if sval not in ("General", "Research", "Coding", "Documents", "Projects"):
                    raise HTTPException(
                        status_code=422,
                        detail="default_workspace must be General, Research, Coding, Documents, or Projects.",
                    )
                staged_cfg[key] = sval
                staged_env[env_key] = sval
            elif key == "max_concurrent_steps":
                try:
                    ival = int(str(raw_val).strip())
                except ValueError as exc:
                    raise HTTPException(status_code=422, detail="max_concurrent_steps must be an integer.") from exc
                if not (1 <= ival <= 8):
                    raise HTTPException(status_code=422, detail="max_concurrent_steps must be between 1 and 8.")
                staged_cfg[key] = ival
                staged_env[env_key] = str(ival)
            elif key == "macos_tts_rate":
                try:
                    ival = int(str(raw_val).strip())
                except ValueError as exc:
                    raise HTTPException(status_code=422, detail="macos_tts_rate must be an integer.") from exc
                if not (50 <= ival <= 500):
                    raise HTTPException(status_code=422, detail="macos_tts_rate must be between 50 and 500.")
                staged_cfg[key] = ival
                staged_env[env_key] = str(ival)
            elif key == "phone_adb_target":
                sval = str(raw_val).strip()
                staged_cfg[key] = sval
                staged_env[env_key] = sval
            else:
                sval = str(raw_val).strip()
                if not sval:
                    raise HTTPException(status_code=422, detail=f"{key} cannot be empty.")
                staged_cfg[key] = sval
                staged_env[env_key] = sval

        env_path = Path(BASE_DIR) / ".env"
        if staged_env:
            try:
                _write_env_atomic(env_path, staged_env)
            except Exception as exc:
                raise HTTPException(status_code=500, detail=f"Failed to persist settings to .env: {exc}") from exc

        for key, val in staged_cfg.items():
            setattr(config, key, val)

        if "autonomy_mode" in staged_cfg and getattr(eng, "tools", None) is not None:
            eng.tools.policy.set_autonomy_mode(str(staged_cfg["autonomy_mode"]))
        if "max_concurrent_steps" in staged_cfg and getattr(eng, "task_orchestrator", None) is not None:
            eng.task_orchestrator.runner.max_concurrent_steps = int(staged_cfg["max_concurrent_steps"])
        if "ollama_model" in staged_cfg:
            eng.ai.model = str(staged_cfg["ollama_model"])
            if getattr(eng, "system_monitor", None) is not None and hasattr(eng.system_monitor, "invalidate_model_cache"):
                eng.system_monitor.invalidate_model_cache()
        if "ollama_endpoint" in staged_cfg:
            eng.ai.endpoint = str(staged_cfg["ollama_endpoint"])
            if getattr(eng, "system_monitor", None) is not None and hasattr(eng.system_monitor, "invalidate_model_cache"):
                eng.system_monitor.invalidate_model_cache()

        return {"status": "saved", "config": eng.get_system_snapshot()["config"]}

    @app_inst.post("/api/backup")
    def create_backup():
        import shutil
        import sqlite3
        from datetime import datetime

        backups_root = Path(config.backups_dir)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        dest_dir = backups_root / f"creed_backup_{stamp}"
        dest_dir.mkdir(parents=True, exist_ok=False)

        backed_up: list[str] = []
        db_path = Path(config.db_file)
        if db_path.exists():
            dst_db = dest_dir / db_path.name
            src_conn = sqlite3.connect(str(db_path))
            dst_conn = sqlite3.connect(str(dst_db))
            try:
                src_conn.backup(dst_conn)
            finally:
                dst_conn.close()
                src_conn.close()
            backed_up.append(db_path.name)

        env_path = Path(BASE_DIR) / ".env"
        if env_path.exists():
            shutil.copy2(str(env_path), str(dest_dir / ".env"))
            backed_up.append(".env")

        auto_path = Path(config.data_dir) / "automations.json"
        if auto_path.exists():
            shutil.copy2(str(auto_path), str(dest_dir / "automations.json"))
            backed_up.append("automations.json")

        v4_store = getattr(_get_engine(), "v4_store", None)
        if v4_store is not None and v4_store.db_path.exists():
            v4_store.backup_to(dest_dir / "creed_v4.db")
            backed_up.append("creed_v4.db")

        return {
            "status": "ok",
            "backup_id": dest_dir.name,
            "path": str(dest_dir),
            "files": backed_up,
        }

    @app_inst.get("/api/backups")
    def list_backups():
        backups_root = Path(config.backups_dir)
        if not backups_root.exists():
            return {"backups": []}
        items = []
        for entry in sorted(backups_root.iterdir(), key=lambda p: p.name, reverse=True):
            if entry.is_dir() and entry.name.startswith("creed_backup_"):
                files = sorted(f.name for f in entry.iterdir() if f.is_file())
                items.append({"backup_id": entry.name, "path": str(entry), "files": files})
        return {"backups": items[:30]}

    @app_inst.get("/api/automations")
    def list_automations():
        sched = getattr(_get_engine(), "scheduler", None)
        if sched is None:
            return {"automations": []}
        return {"automations": sched.list_automations()}

    @app_inst.post("/api/automations")
    def create_automation(payload: dict):
        sched = getattr(_get_engine(), "scheduler", None)
        if sched is None:
            raise HTTPException(status_code=503, detail="Automation scheduler unavailable.")
        try:
            item = sched.create_automation(
                name=str(payload.get("name") or ""),
                prompt=str(payload.get("prompt") or ""),
                interval_minutes=int(payload.get("interval_minutes") or 60),
                workspace=str(payload.get("workspace") or "General"),
                enabled=bool(payload.get("enabled", True)),
            )
            return {"status": "ok", "automation": item}
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app_inst.post("/api/automations/{automation_id}/toggle")
    def toggle_automation(automation_id: str, payload: Optional[dict] = None):
        sched = getattr(_get_engine(), "scheduler", None)
        if sched is None:
            raise HTTPException(status_code=503, detail="Automation scheduler unavailable.")
        enabled = None if payload is None or "enabled" not in payload else bool(payload["enabled"])
        updated = sched.toggle_automation(automation_id, enabled=enabled)
        if not updated:
            raise HTTPException(status_code=404, detail="Automation not found.")
        return {"status": "ok", "automation": updated}

    @app_inst.post("/api/automations/{automation_id}/run")
    async def run_automation(automation_id: str):
        eng = _get_engine()
        sched = getattr(eng, "scheduler", None)
        if sched is None:
            raise HTTPException(status_code=503, detail="Automation scheduler unavailable.")

        async def _exec(auto_item):
            await eng.process_text(auto_item.prompt, session_id=f"auto_{auto_item.id}")
            return f"Executed '{auto_item.name}' in workspace {auto_item.workspace}"

        try:
            updated = await sched.run_now(automation_id, _exec)
            return {"status": "ok", "automation": updated}
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app_inst.delete("/api/automations/{automation_id}")
    def delete_automation(automation_id: str):
        sched = getattr(_get_engine(), "scheduler", None)
        if sched is None:
            raise HTTPException(status_code=503, detail="Automation scheduler unavailable.")
        if not sched.delete_automation(automation_id):
            raise HTTPException(status_code=404, detail="Automation not found.")
        return {"status": "ok"}

    # ---- CREED V4 Ecosystem APIs ----

    @app_inst.get("/api/projects")
    def list_projects():
        pm = getattr(_get_engine(), "projects", None)
        if pm is None:
            return {"projects": [], "active_project": None}
        return {"projects": pm.list_projects(), "active_project": pm.get_active_project()}

    @app_inst.post("/api/projects")
    def create_project(payload: dict):
        pm = getattr(_get_engine(), "projects", None)
        if pm is None:
            raise HTTPException(status_code=503, detail="Project manager unavailable.")
        try:
            proj = pm.create_project(
                name=str(payload.get("name") or ""),
                description=str(payload.get("description") or ""),
                objectives=payload.get("objectives"),
                root_path=str(payload.get("root_path") or ""),
                workspace=str(payload.get("workspace") or "Projects"),
                config=payload.get("config"),
            )
            return {"status": "ok", "project": proj}
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app_inst.post("/api/projects/{project_id}/switch")
    def switch_project(project_id: str):
        pm = getattr(_get_engine(), "projects", None)
        if pm is None:
            raise HTTPException(status_code=503, detail="Project manager unavailable.")
        try:
            return {"status": "ok", "project": pm.switch_project(project_id)}
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app_inst.post("/api/projects/{project_id}/items")
    def attach_project_item(project_id: str, payload: dict):
        pm = getattr(_get_engine(), "projects", None)
        if pm is None:
            raise HTTPException(status_code=503, detail="Project manager unavailable.")
        try:
            item = pm.attach_item(
                project_id,
                kind=str(payload.get("kind") or "note"),
                title=str(payload.get("title") or ""),
                ref=str(payload.get("ref") or ""),
                metadata=payload.get("metadata"),
            )
            return {"status": "ok", "item": item}
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app_inst.delete("/api/projects/{project_id}")
    def delete_project(project_id: str):
        pm = getattr(_get_engine(), "projects", None)
        if pm is None or not pm.delete_project(project_id):
            raise HTTPException(status_code=404, detail="Project not found.")
        return {"status": "ok"}

    @app_inst.get("/api/workflows/v2")
    def list_workflows_v2(templates_only: bool = False):
        wf = getattr(_get_engine(), "workflows_v2", None)
        if wf is None:
            return {"workflows": []}
        return {"workflows": wf.list_workflows(templates_only=templates_only)}

    @app_inst.post("/api/workflows/v2")
    def create_workflow_v2(payload: dict):
        wf = getattr(_get_engine(), "workflows_v2", None)
        if wf is None:
            raise HTTPException(status_code=503, detail="Workflow V2 engine unavailable.")
        try:
            created = wf.create_workflow(
                name=str(payload.get("name") or ""),
                description=str(payload.get("description") or ""),
                steps=list(payload.get("steps") or []),
                variables=dict(payload.get("variables") or {}),
                tags=list(payload.get("tags") or []),
            )
            return {"status": "ok", "workflow": created}
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app_inst.post("/api/workflows/v2/{workflow_id}/run")
    async def run_workflow_v2(workflow_id: str, payload: Optional[dict] = None):
        eng = _get_engine()
        wf = getattr(eng, "workflows_v2", None)
        if wf is None:
            raise HTTPException(status_code=503, detail="Workflow V2 engine unavailable.")
        try:
            run = await wf.execute_workflow(
                workflow_id,
                variables=(payload or {}).get("variables"),
                project_id=str((payload or {}).get("project_id") or ""),
                tools=eng.tools,
            )
            return {"status": "ok", "run": run}
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app_inst.post("/api/workflows/v2/{workflow_id}/duplicate")
    def duplicate_workflow_v2(workflow_id: str, payload: dict):
        wf = getattr(_get_engine(), "workflows_v2", None)
        if wf is None:
            raise HTTPException(status_code=503, detail="Workflow V2 engine unavailable.")
        try:
            cloned = wf.duplicate_workflow(workflow_id, str(payload.get("new_name") or "")) 
            return {"status": "ok", "workflow": cloned}
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app_inst.post("/api/workflows/v2/{workflow_id}/rollback")
    def rollback_workflow_v2(workflow_id: str, payload: dict):
        wf = getattr(_get_engine(), "workflows_v2", None)
        if wf is None:
            raise HTTPException(status_code=503, detail="Workflow V2 engine unavailable.")
        try:
            restored = wf.rollback_workflow(workflow_id, int(payload.get("version", 1)))
            return {"status": "ok", "workflow": restored}
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app_inst.get("/api/workflows/v2/{workflow_id}/versions")
    def list_workflow_versions(workflow_id: str):
        wf = getattr(_get_engine(), "workflows_v2", None)
        return {"versions": wf.list_versions(workflow_id) if wf else []}

    @app_inst.get("/api/workflows/v2/{workflow_id}/runs")
    def list_workflow_runs(workflow_id: str, limit: int = 20):
        wf = getattr(_get_engine(), "workflows_v2", None)
        return {"runs": wf.list_runs(workflow_id=workflow_id, limit=limit) if wf else []}

    @app_inst.delete("/api/workflows/v2/{workflow_id}")
    def delete_workflow_v2(workflow_id: str):
        wf = getattr(_get_engine(), "workflows_v2", None)
        if wf is None or not wf.delete_workflow(workflow_id):
            raise HTTPException(status_code=404, detail="Workflow not found.")
        return {"status": "ok"}

    @app_inst.get("/api/research/sessions")
    def list_research_sessions(project_id: str = ""):
        rm = getattr(_get_engine(), "research", None)
        return {"sessions": rm.list_sessions(project_id=project_id) if rm else []}

    @app_inst.post("/api/research/sessions")
    def create_research_session(payload: dict):
        rm = getattr(_get_engine(), "research", None)
        if rm is None:
            raise HTTPException(status_code=503, detail="Research manager unavailable.")
        try:
            sess = rm.create_session(
                title=str(payload.get("title") or ""),
                topic=str(payload.get("topic") or ""),
                project_id=str(payload.get("project_id") or ""),
            )
            return {"status": "ok", "session": sess}
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app_inst.get("/api/research/sessions/{session_id}")
    def get_research_session(session_id: str):
        rm = getattr(_get_engine(), "research", None)
        sess = rm.get_session(session_id) if rm else None
        if not sess:
            raise HTTPException(status_code=404, detail="Research session not found.")
        return sess

    @app_inst.post("/api/research/sessions/{session_id}/sources")
    def add_research_source(session_id: str, payload: dict):
        rm = getattr(_get_engine(), "research", None)
        if rm is None:
            raise HTTPException(status_code=503, detail="Research manager unavailable.")
        try:
            src = rm.add_source(
                session_id,
                url=str(payload.get("url") or ""),
                title=str(payload.get("title") or ""),
                snippet=str(payload.get("snippet") or ""),
                content=str(payload.get("content") or ""),
                reliability=str(payload.get("reliability") or "unverified"),
            )
            return {"status": "ok", "source": src}
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app_inst.get("/api/memory/v2")
    def list_memory_v2(category: str = "", project_id: str = "", limit: int = 100):
        m2 = getattr(_get_engine(), "memory_v2", None)
        return {"items": m2.list_memories(category=category, project_id=project_id, limit=limit) if m2 else []}

    @app_inst.post("/api/memory/v2")
    def add_memory_v2(payload: dict):
        m2 = getattr(_get_engine(), "memory_v2", None)
        if m2 is None:
            raise HTTPException(status_code=503, detail="Memory V2 unavailable.")
        try:
            item = m2.add_memory(
                category=str(payload.get("category") or "fact"),
                content=str(payload.get("content") or ""),
                project_id=str(payload.get("project_id") or ""),
                source=str(payload.get("source") or "user"),
                confidence=float(payload.get("confidence", 1.0)),
                tags=payload.get("tags"),
                ttl_hours=payload.get("ttl_hours"),
            )
            return {"status": "ok", "item": item}
        except (ValueError, PermissionError) as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app_inst.delete("/api/memory/v2/{memory_id}")
    def delete_memory_v2(memory_id: str):
        m2 = getattr(_get_engine(), "memory_v2", None)
        if m2 is None or not m2.delete_memory(memory_id):
            raise HTTPException(status_code=404, detail="Memory item not found.")
        return {"status": "ok"}

    @app_inst.get("/api/memory/v2/search")
    def search_memory_v2(q: str = "", project_id: str = "", limit: int = 10):
        m2 = getattr(_get_engine(), "memory_v2", None)
        return {"items": m2.retrieve_relevant(q, project_id=project_id, limit=limit) if m2 else []}

    @app_inst.get("/api/clipboard/snippets")
    def list_clipboard_snippets(q: str = "", limit: int = 50):
        cm = getattr(_get_engine(), "clipboard", None)
        return {"snippets": cm.list_snippets(query=q, limit=limit) if cm else []}

    @app_inst.post("/api/clipboard/snippets")
    def save_clipboard_snippet(payload: dict):
        cm = getattr(_get_engine(), "clipboard", None)
        if cm is None:
            raise HTTPException(status_code=503, detail="Clipboard manager unavailable.")
        try:
            sn = cm.save_snippet(
                content=str(payload.get("content") or ""),
                title=str(payload.get("title") or ""),
                tags=payload.get("tags"),
            )
            return {"status": "ok", "snippet": sn}
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app_inst.delete("/api/clipboard/snippets/{snippet_id}")
    def delete_clipboard_snippet(snippet_id: str):
        cm = getattr(_get_engine(), "clipboard", None)
        if cm is None or not cm.delete_snippet(snippet_id):
            raise HTTPException(status_code=404, detail="Snippet not found.")
        return {"status": "ok"}

    @app_inst.get("/api/notifications")
    def list_notifications(unread_only: bool = False, category: str = "", limit: int = 50):
        nc = getattr(_get_engine(), "notifications", None)
        if nc is None:
            return {"notifications": [], "unread": 0}
        return {
            "notifications": nc.list_notifications(unread_only=unread_only, category=category, limit=limit),
            "unread": nc.unread_count(),
        }

    @app_inst.post("/api/notifications/read-all")
    def mark_all_notifications_read():
        nc = getattr(_get_engine(), "notifications", None)
        return {"status": "ok", "marked": nc.mark_all_read() if nc else 0}

    @app_inst.post("/api/notifications/{notification_id}/read")
    def mark_notification_read(notification_id: str):
        nc = getattr(_get_engine(), "notifications", None)
        if nc is None or not nc.mark_read(notification_id):
            raise HTTPException(status_code=404, detail="Notification not found.")
        return {"status": "ok"}

    @app_inst.get("/api/system/metrics")
    def get_system_metrics():
        from modules.desktop_intelligence import collect_system_metrics

        return collect_system_metrics()

    @app_inst.get("/api/models/v2")
    def get_models_v2():
        eng = _get_engine()
        m2 = getattr(eng, "models_v2", None)
        return m2.get_snapshot(eng.installed_model_names) if m2 else {}

    @app_inst.post("/api/models/v2/benchmarks")
    def record_model_benchmark(payload: dict):
        m2 = getattr(_get_engine(), "models_v2", None)
        if m2 is None:
            raise HTTPException(status_code=503, detail="Model registry V2 unavailable.")
        try:
            rec = m2.record_benchmark(
                runtime=str(payload.get("runtime") or "ollama"),
                model=str(payload.get("model") or ""),
                prompt_tokens=int(payload.get("prompt_tokens", 0)),
                output_tokens=int(payload.get("output_tokens", 0)),
                ttft_ms=float(payload.get("ttft_ms", 0.0)),
                tok_per_sec=float(payload.get("tok_per_sec", 0.0)),
                ram_mb=float(payload.get("ram_mb", 0.0)),
                tool_call_ok=bool(payload.get("tool_call_ok", False)),
            )
            return {"status": "ok", "benchmark": rec}
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app_inst.get("/api/plugins")
    def list_plugins():
        pm = getattr(_get_engine(), "plugin_manager", None)
        return {"plugins": pm.get_snapshot() if pm else []}

    @app_inst.post("/api/plugins/{name}/toggle")
    def toggle_plugin(name: str, payload: dict):
        pm = getattr(_get_engine(), "plugin_manager", None)
        if pm is None:
            raise HTTPException(status_code=503, detail="Plugin manager unavailable.")
        if "trusted" in payload:
            pm.set_trust(name, bool(payload["trusted"]))
        if "enabled" in payload:
            pm.set_enabled(name, bool(payload["enabled"]))
        return {"status": "ok", "plugins": pm.get_snapshot()}

    @app_inst.get("/api/diagnostics/integrity")
    def diagnostics_integrity():
        v4 = getattr(_get_engine(), "v4_store", None)
        return v4.integrity_check() if v4 else {"ok": False, "detail": "v4_store unavailable"}

    # ---- CREED V5 + V6 Platform APIs ----

    @app_inst.get("/api/search")
    def unified_search(q: str = "", limit: int = 30):
        se = getattr(_get_engine(), "unified_search", None)
        return {"query": q, "results": se.search(q, limit=limit) if se else []}

    @app_inst.get("/api/profiles")
    def list_reasoning_profiles():
        from core.intelligence_v5 import REASONING_PROFILES

        return {
            "default": config.default_reasoning_profile,
            "profiles": [p.to_dict() for p in REASONING_PROFILES.values()],
        }

    @app_inst.get("/api/briefing")
    def get_daily_briefing():
        from modules.desktop_intelligence import collect_system_metrics

        eng = _get_engine()
        wm = getattr(eng, "work_manager", None)
        if wm is None:
            raise HTTPException(status_code=503, detail="Work manager unavailable.")
        return wm.build_daily_briefing(
            projects=getattr(eng, "projects", None),
            notifications=getattr(eng, "notifications", None),
            metrics=collect_system_metrics(),
        )

    @app_inst.get("/api/work/tasks")
    def list_work_tasks(project_id: str = "", status: str = "", limit: int = 100):
        wm = getattr(_get_engine(), "work_manager", None)
        return {"tasks": wm.list_tasks(project_id=project_id, status=status, limit=limit) if wm else []}

    @app_inst.post("/api/work/tasks")
    def create_work_task(payload: dict):
        wm = getattr(_get_engine(), "work_manager", None)
        if wm is None:
            raise HTTPException(status_code=503, detail="Work manager unavailable.")
        try:
            t = wm.create_task(
                title=str(payload.get("title") or ""),
                description=str(payload.get("description") or ""),
                project_id=str(payload.get("project_id") or ""),
                priority=str(payload.get("priority") or "medium"),
                deadline=payload.get("deadline"),
                origin=str(payload.get("origin") or "user"),
                depends_on=payload.get("depends_on"),
                related_files=payload.get("related_files"),
                completion_criteria=str(payload.get("completion_criteria") or ""),
            )
            return {"status": "ok", "task": t}
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app_inst.get("/api/work/tasks/summary")
    def summarize_work_tasks(project_id: str = ""):
        wm = getattr(_get_engine(), "work_manager", None)
        return wm.summarize_tasks(project_id=project_id) if wm else {}

    @app_inst.patch("/api/work/tasks/{task_id}")
    def update_work_task(task_id: str, payload: dict):
        wm = getattr(_get_engine(), "work_manager", None)
        if wm is None:
            raise HTTPException(status_code=503, detail="Work manager unavailable.")
        try:
            t = wm.update_task(
                task_id,
                status=payload.get("status"),
                priority=payload.get("priority"),
                notes=payload.get("notes"),
                deadline=payload.get("deadline"),
            )
            if not t:
                raise HTTPException(status_code=404, detail="Work task not found.")
            return {"status": "ok", "task": t}
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app_inst.delete("/api/work/tasks/{task_id}")
    def delete_work_task(task_id: str):
        wm = getattr(_get_engine(), "work_manager", None)
        if wm is None or not wm.delete_task(task_id):
            raise HTTPException(status_code=404, detail="Work task not found.")
        return {"status": "ok"}

    @app_inst.get("/api/dev/sessions")
    def list_dev_sessions(project_id: str = ""):
        wm = getattr(_get_engine(), "work_manager", None)
        return {"sessions": wm.list_dev_sessions(project_id=project_id) if wm else []}

    @app_inst.post("/api/dev/sessions")
    def create_dev_session(payload: dict):
        wm = getattr(_get_engine(), "work_manager", None)
        if wm is None:
            raise HTTPException(status_code=503, detail="Work manager unavailable.")
        try:
            sess = wm.create_dev_session(
                repo_path=str(payload.get("repo_path") or ""),
                objective=str(payload.get("objective") or ""),
                project_id=str(payload.get("project_id") or ""),
                plan=payload.get("plan"),
            )
            return {"status": "ok", "session": sess}
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app_inst.post("/api/memory/v3/consolidate")
    def consolidate_memory_v3():
        m2 = getattr(_get_engine(), "memory_v2", None)
        if m2 is None:
            raise HTTPException(status_code=503, detail="Memory V3 unavailable.")
        return m2.consolidate_memories()

    @app_inst.post("/api/memory/v3/relations")
    def link_memory_entities(payload: dict):
        m2 = getattr(_get_engine(), "memory_v2", None)
        if m2 is None:
            raise HTTPException(status_code=503, detail="Memory V3 unavailable.")
        rel = m2.link_entities(
            source_id=str(payload.get("source_id") or ""),
            source_type=str(payload.get("source_type") or "memory"),
            relation=str(payload.get("relation") or "related_to"),
            target_id=str(payload.get("target_id") or ""),
            target_type=str(payload.get("target_type") or "project"),
            metadata=payload.get("metadata"),
        )
        return {"status": "ok", "relation": rel}

    @app_inst.get("/api/memory/v3/relations/{entity_id}")
    def get_entity_relations(entity_id: str):
        m2 = getattr(_get_engine(), "memory_v2", None)
        return {"entity_id": entity_id, "relations": m2.get_related(entity_id) if m2 else []}

    @app_inst.post("/api/projects/{project_id}/analyze")
    def analyze_project(project_id: str):
        pm = getattr(_get_engine(), "projects", None)
        if pm is None:
            raise HTTPException(status_code=503, detail="Project manager unavailable.")
        try:
            return {"status": "ok", "analysis": pm.analyze_project(project_id)}
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app_inst.get("/api/projects/cross-query")
    def cross_project_query(q: str = ""):
        pm = getattr(_get_engine(), "projects", None)
        return {"query": q, "matches": pm.cross_project_query(q) if pm else []}

    @app_inst.post("/api/research/sessions/{session_id}/claims")
    def add_research_claim(session_id: str, payload: dict):
        rm = getattr(_get_engine(), "research", None)
        if rm is None:
            raise HTTPException(status_code=503, detail="Research manager unavailable.")
        try:
            clm = rm.add_claim(
                session_id,
                claim=str(payload.get("claim") or ""),
                claim_type=str(payload.get("claim_type") or "source_claim"),
                source_id=str(payload.get("source_id") or ""),
                evidence=str(payload.get("evidence") or ""),
                contradicts_id=str(payload.get("contradicts_id") or ""),
            )
            return {"status": "ok", "claim": clm}
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app_inst.get("/api/research/sessions/{session_id}/claims")
    def list_research_claims(session_id: str):
        rm = getattr(_get_engine(), "research", None)
        if rm is None:
            return {"claims": [], "contradictions": []}
        return {
            "claims": rm.list_claims(session_id),
            "contradictions": rm.detect_contradictions(session_id),
        }

    @app_inst.get("/api/agents/roles")
    def list_agent_roles():
        ac = getattr(_get_engine(), "agent_coordinator", None)
        return {"roles": ac.list_roles() if ac else []}

    @app_inst.post("/api/agents/collaborate")
    async def run_agent_collaboration(payload: dict):
        ac = getattr(_get_engine(), "agent_coordinator", None)
        if ac is None:
            raise HTTPException(status_code=503, detail="Agent coordinator unavailable.")
        steps = list(payload.get("steps") or [])
        if not steps:
            raise HTTPException(status_code=400, detail="steps list is required.")
        return await ac.collaborate(steps, task_id=str(payload.get("task_id") or ""))

    @app_inst.get("/api/events")
    def list_events(event_type: str = "", entity_id: str = "", limit: int = 50):
        es = getattr(_get_engine(), "event_store", None)
        return {"events": es.list_events(event_type=event_type, entity_id=entity_id, limit=limit) if es else []}

    @app_inst.get("/api/apps/profiles")
    def list_app_profiles():
        ap = getattr(_get_engine(), "app_profiles", None)
        return {"profiles": ap.list_profiles() if ap else []}

    @app_inst.post("/api/apps/profiles")
    def upsert_app_profile(payload: dict):
        ap = getattr(_get_engine(), "app_profiles", None)
        if ap is None:
            raise HTTPException(status_code=503, detail="App profile manager unavailable.")
        try:
            prof = ap.upsert_profile(
                app_name=str(payload.get("app_name") or ""),
                preferred_method=str(payload.get("preferred_method") or "scripting"),
                allowed_actions=payload.get("allowed_actions"),
                directories=payload.get("directories"),
                constraints=payload.get("constraints"),
            )
            return {"status": "ok", "profile": prof}
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app_inst.get("/api/capabilities")
    def get_unified_capabilities():
        cr = getattr(_get_engine(), "capability_registry", None)
        return cr.get_snapshot() if cr else {}

    @app_inst.get("/api/backup/{backup_id}/verify")
    def verify_backup_endpoint(backup_id: str):
        bm = getattr(_get_engine(), "backup_manager", None)
        if bm is None:
            raise HTTPException(status_code=503, detail="Backup manager unavailable.")
        try:
            return bm.verify_backup(backup_id)
        except (ValueError, FileNotFoundError) as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app_inst.get("/api/backup/{backup_id}/preview")
    def preview_restore_endpoint(backup_id: str):
        bm = getattr(_get_engine(), "backup_manager", None)
        if bm is None:
            raise HTTPException(status_code=503, detail="Backup manager unavailable.")
        try:
            return bm.preview_restore(backup_id)
        except (ValueError, FileNotFoundError) as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app_inst.post("/api/backup/{backup_id}/restore")
    def restore_backup_endpoint(backup_id: str, payload: dict):
        bm = getattr(_get_engine(), "backup_manager", None)
        if bm is None:
            raise HTTPException(status_code=503, detail="Backup manager unavailable.")
        try:
            return bm.restore_backup(backup_id, confirm=bool(payload.get("confirm", False)))
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc))
        except (ValueError, FileNotFoundError) as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app_inst.get("/api/setup/readiness")
    def setup_readiness():
        eng = _get_engine()
        v4 = getattr(eng, "v4_store", None)
        m2 = getattr(eng, "models_v2", None)
        return {
            "version": config.version,
            "autonomy_mode": config.autonomy_mode,
            "default_reasoning_profile": config.default_reasoning_profile,
            "local_only_mode": bool(config.local_only_mode),
            "v4_store": v4.integrity_check() if v4 else {"ok": False},
            "runtimes": m2.detect_runtimes() if m2 else [],
            "tools_registered": len(eng.tools.list_tools()) if getattr(eng, "tools", None) else 0,
            "plugins_discovered": len(eng.plugin_manager.get_snapshot()) if getattr(eng, "plugin_manager", None) else 0,
        }

    # ---- CREED V7 Student-First, Apple Silicon MLX & Native macOS APIs ----

    @app_inst.post("/api/study/analyze")
    def study_analyze(payload: dict):
        sa = getattr(_get_engine(), "study_assistant", None)
        if sa is None:
            raise HTTPException(status_code=503, detail="Study assistant unavailable.")
        return sa.analyze_document(str(payload.get("path") or ""))

    @app_inst.post("/api/study/revision-sheet")
    def study_revision_sheet(payload: dict):
        sa = getattr(_get_engine(), "study_assistant", None)
        if sa is None:
            raise HTTPException(status_code=503, detail="Study assistant unavailable.")
        return sa.generate_revision_sheet(
            str(payload.get("path") or ""),
            title=payload.get("title"),
        )

    @app_inst.post("/api/study/plan")
    def study_plan(payload: dict):
        sa = getattr(_get_engine(), "study_assistant", None)
        if sa is None:
            raise HTTPException(status_code=503, detail="Study assistant unavailable.")
        return sa.plan_revision(
            chapters=payload.get("chapters") or [],
            days_available=int(payload.get("days_available") or 3),
            daily_hours=float(payload.get("daily_hours") or 3.0),
            start_date=payload.get("start_date"),
            exam_date=payload.get("exam_date"),
        )

    @app_inst.post("/api/study/check-attempt")
    def study_check_attempt(payload: dict):
        sa = getattr(_get_engine(), "study_assistant", None)
        if sa is None:
            raise HTTPException(status_code=503, detail="Study assistant unavailable.")
        return sa.analyze_attempted_solution(
            problem=str(payload.get("problem") or ""),
            student_attempt=str(payload.get("student_attempt") or ""),
            expected_answer=payload.get("expected_answer"),
            expected_formula=payload.get("expected_formula"),
        )

    @app_inst.get("/api/study/doubts")
    def study_list_doubts(status: str = ""):
        sa = getattr(_get_engine(), "study_assistant", None)
        return {"doubts": sa.list_doubts(status=status or None) if sa else []}

    @app_inst.post("/api/study/doubts")
    def study_add_doubt(payload: dict):
        sa = getattr(_get_engine(), "study_assistant", None)
        if sa is None:
            raise HTTPException(status_code=503, detail="Study assistant unavailable.")
        q = str(payload.get("question") or "").strip()
        if not q:
            raise HTTPException(status_code=400, detail="Doubt question is required.")
        return {
            "status": "ok",
            "doubt": sa.add_doubt(
                subject=str(payload.get("subject") or "General"),
                question=q,
                source_file=str(payload.get("source_file") or ""),
            ),
        }

    @app_inst.get("/api/mlx/status")
    async def mlx_status():
        from core.mlx_provider import MLXProvider

        prov = MLXProvider()
        return await prov.health_check()

    @app_inst.post("/api/mlx/recommend")
    def mlx_recommend(payload: dict):
        eng = _get_engine()
        orch = getattr(eng, "mlx_orchestrator", None)
        if orch is None:
            raise HTTPException(status_code=503, detail="Model orchestrator unavailable.")
        from core.mlx_provider import MLXProvider, is_apple_silicon, is_mlx_lm_installed

        mlx_models = [m["model_id"] for m in MLXProvider().discover_local_models()]
        return orch.recommend(
            str(payload.get("prompt") or ""),
            available_ollama_models=list(getattr(eng, "installed_model_names", []) or []),
            mlx_available=is_apple_silicon() and is_mlx_lm_installed(),
            mlx_models=mlx_models,
            has_tools=bool(payload.get("has_tools", False)),
            has_document=bool(payload.get("has_document", False)),
        )

    @app_inst.get("/api/benchmarks")
    def list_benchmarks():
        bs = getattr(_get_engine(), "benchmark_suite", None)
        return {"benchmarks": bs.load_history() if bs else []}

    @app_inst.get("/api/permissions")
    def get_macos_permissions():
        pm = getattr(_get_engine(), "permissions_manager", None)
        return {"permissions": pm.inspect_permissions() if pm else []}

    @app_inst.post("/api/drafts/email")
    def create_email_draft_endpoint(payload: dict):
        br = getattr(_get_engine(), "calendar_email_bridge", None)
        if br is None:
            raise HTTPException(status_code=503, detail="Email/Calendar bridge unavailable.")
        return br.create_email_draft(
            to=str(payload.get("to") or ""),
            subject=str(payload.get("subject") or ""),
            body=str(payload.get("body") or ""),
        )

    @app_inst.post("/api/drafts/calendar")
    def create_calendar_draft_endpoint(payload: dict):
        br = getattr(_get_engine(), "calendar_email_bridge", None)
        if br is None:
            raise HTTPException(status_code=503, detail="Email/Calendar bridge unavailable.")
        return br.create_calendar_event_draft(
            title=str(payload.get("title") or ""),
            start_iso=str(payload.get("start_iso") or ""),
            end_iso=str(payload.get("end_iso") or ""),
            notes=str(payload.get("notes") or ""),
        )


    @app_inst.post("/api/models/select")
    async def select_model(payload: dict):
        model = (payload.get("model") or "").strip()
        if not model:
            raise HTTPException(status_code=400, detail="Model name is required.")
        update_settings({"ollama_model": model})
        await _get_engine()._emit_activity("LLM", f"Active model set to {model}")
        return {"status": "ok", "model": model}


    @app_inst.post("/api/models/pull")
    async def pull_model(payload: dict):
        model = (payload.get("model") or "").strip()
        if not model:
            raise HTTPException(status_code=400, detail="Model name is required.")
        if _get_engine().model_pull_status.get("active"):
            raise HTTPException(
                status_code=409,
                detail=f"Already pulling {_get_engine().model_pull_status.get('model')}.",
            )
        asyncio.create_task(_get_engine().pull_ollama_model(model))
        return {"status": "started", "model": model}


    @app_inst.post("/api/models/delete")
    async def delete_model(payload: dict):
        model = (payload.get("model") or "").strip()
        if not model:
            raise HTTPException(status_code=400, detail="Model name is required.")
        eng = _get_engine()
        if model == eng.ai.model:
            raise HTTPException(status_code=400, detail="Cannot delete the currently active model.")
        try:
            return await eng.delete_ollama_model(model)
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))


    @app_inst.post("/chat")
    async def chat(payload: dict):
        """Legacy HTTP endpoint for compatibility."""
        message = payload.get("message", "")
        session_id = payload.get("session_id", "default")

        async def generator():
            async for token in _get_engine().stream_response(message, session_id=session_id):
                yield token

        return StreamingResponse(
            generator(),
            media_type="text/plain; charset=utf-8",
            headers={"Transfer-Encoding": "chunked"},
        )


    @app_inst.websocket("/ws")
    async def websocket_endpoint(websocket: WebSocket):
        eng = getattr(app_inst.state, "engine", None)
        if eng is None:
            await websocket.close(code=1013)
            return

        bus = getattr(app_inst.state, "event_bus", None) or getattr(eng, "event_bus", None)
        conn_tasks: set[asyncio.Task] = set()
        await ws_manager.connect(websocket, engine=eng)
        try:
            while True:
                data = await websocket.receive_json()
                msg_type = data.get("type")
                session_id = data.get("session_id") or "default"
                mode = data.get("mode") or "default"

                if msg_type == "chat":
                    text = data.get("text", "")
                    task = asyncio.create_task(
                        eng.process_text(
                            text,
                            session_id=session_id,
                            mode=mode,
                            allow_private_cloud=bool(data.get("allow_private_cloud", False)),
                            selected_provider=data.get("provider"),
                            selected_model=data.get("model"),
                            inline_approval=True,
                        )
                    )
                    conn_tasks.add(task)
                    active_ws_tasks.add(task)

                    def _cleanup_task(done_task: asyncio.Task) -> None:
                        conn_tasks.discard(done_task)
                        active_ws_tasks.discard(done_task)

                    task.add_done_callback(_cleanup_task)
                elif msg_type == "approval_resolve":
                    aid = str(data.get("approval_id") or "").strip()
                    dec = str(data.get("decision") or "reject").strip().lower()
                    orch = getattr(eng, "task_orchestrator", None)
                    if aid and orch is not None:
                        try:
                            if dec == "reject":
                                apr = orch.approvals.reject(aid, resolved_by="user")
                                try:
                                    orch.cancel_task(apr.task_id)
                                except Exception:
                                    pass
                            else:
                                apr = orch.approvals.approve(aid, resolved_by="user")
                            if hasattr(eng, "notify_approval_resolved"):
                                eng.notify_approval_resolved(aid, dec, apr)
                        except Exception as exc:
                            if bus is not None:
                                await bus.publish("error", f"Approval error: {exc}")
                elif msg_type == "stop":
                    eng.stop_all()
                    if bus is not None:
                        await bus.publish("status_change", "Idle")
                elif msg_type == "voice_toggle":
                    if eng.stt.recording:
                        eng.stt.stop_listening()
                        if bus is not None:
                            await bus.publish("status_change", "Idle")
                    else:
                        eng.wake.stop()
                        eng.tts.stop()
                        eng.stt.start_listening(asyncio.get_running_loop())
                        if bus is not None:
                            await bus.publish("status_change", "Listening")
        except WebSocketDisconnect:
            pass
        except Exception:
            pass
        finally:
            ws_manager.disconnect(websocket)
            for t in list(conn_tasks):
                t.cancel()
            if conn_tasks:
                await asyncio.gather(*conn_tasks, return_exceptions=True)

    return app_inst


app = create_app()
