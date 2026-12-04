import asyncio
import json
import subprocess
import sys
import threading
import types
import unittest
from pathlib import Path

for _mod_name in ("dotenv", "numpy", "sounddevice", "faster_whisper", "pvporcupine", "groq", "httpx"):
    if _mod_name not in sys.modules:
        try:
            __import__(_mod_name)
        except ImportError:
            stub = types.ModuleType(_mod_name)
            if _mod_name == "dotenv":
                stub.load_dotenv = lambda *args, **kwargs: False
            elif _mod_name == "numpy":
                stub.ndarray = object
            elif _mod_name == "groq":
                class _DummyAsyncGroq:
                    def __init__(self, *args, **kwargs):
                        pass

                stub.AsyncGroq = _DummyAsyncGroq
            sys.modules[_mod_name] = stub

from core.engine import CreedEngine
from core.event_bus import EventBus
from core.tools import ToolRegistry
from modules.base_ai import MockLLMProvider, ProviderRegistry
from modules.memory import InMemoryMemoryRepository
from modules.memory import Module as MemoryModule

try:
    from fastapi.testclient import TestClient  # noqa: F401

    _HAS_FASTAPI = True
except Exception:
    _HAS_FASTAPI = False


from typing import Optional

ROOT = Path(__file__).resolve().parent.parent


def _make_mock_engine(bus: Optional[EventBus] = None) -> CreedEngine:
    local = MockLLMProvider(model="mock-3b", provider_name="local_custom", tier="local")
    reg = ProviderRegistry()
    reg.register_instance("local_custom", local, default=True, tier="local", supports_tools=True)
    mem = MemoryModule(threading.Lock(), repository=InMemoryMemoryRepository(), legacy_json="__none__.json")
    return CreedEngine(
        provider_registry=reg,
        memory=mem,
        tools=ToolRegistry(),
        event_bus_instance=bus or EventBus(),
    )


class TestTranche46StageALifecycle(unittest.TestCase):
    def test_a1_isolated_subprocess_import_has_zero_side_effects(self):
        probe_code = """
import asyncio
import json
import sqlite3
import sys
import threading
import types

for mod_name in ("dotenv", "sounddevice", "faster_whisper", "pvporcupine", "groq", "httpx"):
    if mod_name not in sys.modules:
        try:
            __import__(mod_name)
        except ImportError:
            stub = types.ModuleType(mod_name)
            if mod_name == "dotenv":
                stub.load_dotenv = lambda *a, **kw: False
            elif mod_name == "groq":
                class _DummyAsyncGroq:
                    def __init__(self, *a, **kw):
                        pass
                stub.AsyncGroq = _DummyAsyncGroq
            sys.modules[mod_name] = stub

counts = {
    "sqlite_connect": 0,
    "thread_start": 0,
    "build_engine": 0,
    "plugin_activate": 0,
    "create_task": 0,
}

orig_connect = sqlite3.connect
def tracked_connect(*a, **kw):
    counts["sqlite_connect"] += 1
    return orig_connect(*a, **kw)
sqlite3.connect = tracked_connect

orig_thread_start = threading.Thread.start
def tracked_thread_start(self, *a, **kw):
    counts["thread_start"] += 1
    return orig_thread_start(self, *a, **kw)
threading.Thread.start = tracked_thread_start

orig_create_task = asyncio.create_task
def tracked_create_task(*a, **kw):
    counts["create_task"] += 1
    return orig_create_task(*a, **kw)
asyncio.create_task = tracked_create_task

import core.router as router_mod
orig_build = router_mod.build_creed_engine
def tracked_build(*a, **kw):
    counts["build_engine"] += 1
    return orig_build(*a, **kw)
router_mod.build_creed_engine = tracked_build

import core.plugins as plugins_mod
orig_activate = plugins_mod.PluginManager.activate_trusted
def tracked_activate(self, *a, **kw):
    counts["plugin_activate"] += 1
    return orig_activate(self, *a, **kw)
plugins_mod.PluginManager.activate_trusted = tracked_activate

import api.server as srv

out = {
    "counts": counts,
    "engine_is_none": getattr(srv.app.state, "engine", "MISSING") is None,
    "has_module_engine_attr": hasattr(srv, "engine"),
}
print(json.dumps(out))
"""
        proc = subprocess.run(
            [sys.executable, "-c", probe_code],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        if proc.returncode != 0 and "No module named 'fastapi'" in proc.stderr:
            self.skipTest("FastAPI not installed in current Python interpreter")
        self.assertEqual(proc.returncode, 0, msg=f"Subprocess failed:\n{proc.stderr}")
        result = json.loads(proc.stdout.strip().splitlines()[-1])
        self.assertEqual(result["counts"], {
            "sqlite_connect": 0,
            "thread_start": 0,
            "build_engine": 0,
            "plugin_activate": 0,
            "create_task": 0,
        })
        self.assertTrue(result["engine_is_none"])
        self.assertFalse(result["has_module_engine_attr"])

    def test_a2_engine_shutdown_is_idempotent_and_survives_partial_failures(self):
        closed = []

        class _ClosableRepo(InMemoryMemoryRepository):
            def close(self):
                closed.append("memory")

        class _BrokenTTS:
            backend = "mock"

            def start_worker(self, loop):
                pass

            def stop(self):
                raise RuntimeError("tts stop boom")

            def is_speaking(self):
                return False

            def speak(self, text, turn_id=""):
                pass

            def get_spoken_text(self, turn_id):
                return ""

        class _BrokenWake:
            mode = "disabled"
            keyword = "creed"

            def set_loop(self, loop):
                pass

            def start(self):
                pass

            def stop(self):
                pass

            def close(self):
                raise RuntimeError("wake close boom")

        eng = CreedEngine(
            ai_provider=MockLLMProvider(),
            tts=_BrokenTTS(),
            wake=_BrokenWake(),
            memory=MemoryModule(threading.Lock(), repository=_ClosableRepo(), legacy_json="__none__.json"),
            tools=ToolRegistry(),
            event_bus_instance=EventBus(),
        )
        # Shutdown twice even with failing TTS and Wake must not raise and must close repo
        eng.shutdown()
        eng.shutdown()
        self.assertEqual(closed, ["memory", "memory"])

    @unittest.skipUnless(_HAS_FASTAPI, "FastAPI TestClient required")
    def test_a3_requests_outside_lifespan_return_503_and_partial_startup_cleans_up(self):
        from api.server import create_app

        app = create_app(engine_factory=lambda: _make_mock_engine())
        # Outside lifespan context -> app.state.engine is None -> 503
        raw_client = TestClient(app, raise_server_exceptions=False)
        self.assertEqual(raw_client.get("/api/snapshot").status_code, 503)
        self.assertEqual(raw_client.get("/api/metrics").status_code, 503)
        self.assertEqual(raw_client.get("/api/tasks").status_code, 503)

        # Startup failure in engine.initialize() must trigger cleanup and leave app.state.engine None
        events = {"shutdown_called": 0}
        failing_eng = _make_mock_engine()
        orig_shutdown = failing_eng.shutdown

        def _fail_init(_loop):
            raise RuntimeError("init boom")

        def _tracked_shutdown():
            events["shutdown_called"] += 1
            orig_shutdown()

        failing_eng.initialize = _fail_init
        failing_eng.shutdown = _tracked_shutdown
        failing_app = create_app(engine_factory=lambda: failing_eng)
        with self.assertRaises(RuntimeError):
            with TestClient(failing_app):
                pass
        self.assertEqual(events["shutdown_called"], 1)
        self.assertIsNone(failing_app.state.engine)
        self.assertEqual(failing_eng.event_bus._listeners.get("status_change", []), [])

    @unittest.skipUnless(_HAS_FASTAPI, "FastAPI TestClient required")
    def test_a4_two_app_instances_isolated_and_repeated_lifespan_clean(self):
        from api.server import create_app

        bus_a = EventBus()
        bus_b = EventBus()
        created = []

        def _factory_a():
            e = _make_mock_engine(bus=bus_a)
            created.append(("a", e))
            return e

        def _factory_b():
            e = _make_mock_engine(bus=bus_b)
            created.append(("b", e))
            return e

        app_a = create_app(engine_factory=_factory_a)
        app_b = create_app(engine_factory=_factory_b)

        with TestClient(app_a) as ca, TestClient(app_b) as cb:
            self.assertIsNot(app_a.state.engine, app_b.state.engine)
            self.assertIsNot(app_a.state.event_bus, app_b.state.event_bus)

            # Event published on bus_a must NOT reach app_b's websocket
            with ca.websocket_connect("/ws") as wsa, cb.websocket_connect("/ws") as wsb:
                self.assertEqual(wsa.receive_json()["type"], "status")
                self.assertEqual(wsb.receive_json()["type"], "status")

                asyncio.run(bus_a.publish("llm_token", "only-for-a"))
                msg_a = wsa.receive_json()
                self.assertEqual(msg_a, {"type": "token", "text": "only-for-a"})

                # Verify app_b receives its own event, not app_a's
                asyncio.run(bus_b.publish("llm_token", "only-for-b"))
                msg_b = wsb.receive_json()
                self.assertEqual(msg_b, {"type": "token", "text": "only-for-b"})

        self.assertIsNone(app_a.state.engine)
        self.assertIsNone(app_b.state.engine)

        # Repeated lifespan on app_a creates a fresh engine and leaves no duplicate listeners
        with TestClient(app_a):
            self.assertEqual(len(bus_a._listeners.get("status_change", [])), 2)  # 1 engine + 1 ws forwarder
        self.assertIsNone(app_a.state.engine)
        self.assertEqual(len(bus_a._listeners.get("status_change", [])), 0)
        self.assertEqual(len([x for x in created if x[0] == "a"]), 2)



    def test_a5_build_creed_engine_wires_scoped_event_bus_to_all_subsystems(self):
        from core.event_bus import event_bus as global_bus
        from core.router import build_creed_engine

        app_bus = EventBus()
        mem = MemoryModule(threading.Lock(), repository=InMemoryMemoryRepository(), legacy_json="__none__.json")

        class _StubSTT:
            backend = "mock"
            recording = False
            def __init__(self, bus): self.event_bus = bus
            def stop_listening(self): pass
            def start_listening(self, loop): pass

        class _StubWake:
            mode = "disabled"
            keyword = "creed"
            def __init__(self, bus): self.event_bus = bus
            def set_loop(self, loop): pass
            def start(self): pass
            def stop(self): pass
            def close(self): pass

        created_loop = None
        try:
            asyncio.get_event_loop()
        except RuntimeError:
            created_loop = asyncio.new_event_loop()
            asyncio.set_event_loop(created_loop)

        try:
            eng = build_creed_engine(
                ai_provider=MockLLMProvider(),
                stt=_StubSTT(app_bus),
                wake=_StubWake(app_bus),
                memory=mem,
                event_bus=app_bus,
            )
            try:
                self.assertIs(eng.event_bus, app_bus)
                self.assertIsNot(eng.event_bus, global_bus)
                self.assertIs(eng.tts.event_bus, app_bus)
                self.assertIs(eng.stt.event_bus, app_bus)
                self.assertIs(eng.wake.event_bus, app_bus)
                self.assertIs(eng.task_orchestrator.event_bus, app_bus)
                self.assertIs(eng.task_orchestrator.runner.event_bus, app_bus)
                self.assertIs(eng.task_orchestrator.approvals.event_bus, app_bus)
            finally:
                eng.shutdown()
        finally:
            if created_loop is not None:
                asyncio.set_event_loop(None)
                created_loop.close()

    @unittest.skipUnless(_HAS_FASTAPI, "FastAPI TestClient required")
    def test_a6_cleanup_failures_still_clear_app_state_engine(self):
        from api.server import create_app

        eng = _make_mock_engine()
        eng.shutdown = lambda: (_ for _ in ()).throw(RuntimeError("shutdown failed"))
        eng.event_bus.unsubscribe = lambda *_a, **_kw: (_ for _ in ()).throw(RuntimeError("unsub failed"))

        app = create_app(engine_factory=lambda: eng)
        with TestClient(app):
            self.assertIs(app.state.engine, eng)
        self.assertIsNone(app.state.engine)
        self.assertIsNone(app.state.event_bus)


@unittest.skipUnless(_HAS_FASTAPI, "FastAPI TestClient required")
class TestTranche46StageBAPIIntegration(unittest.TestCase):
    def _make_integration_engine(
        self,
        *,
        bus: Optional[EventBus] = None,
        default_response: str = "Hello from mock!",
        chunk_size: int = 6,
        chunk_delay_s: float = 0.0,
        fail_with: Optional[BaseException] = None,
    ) -> CreedEngine:
        local = MockLLMProvider(
            model="mock-3b",
            provider_name="local_custom",
            tier="local",
            default_response=default_response,
            chunk_size=chunk_size,
            chunk_delay_s=chunk_delay_s,
            fail_with=fail_with,
        )
        reg = ProviderRegistry()
        reg.register_instance("local_custom", local, default=True, tier="local", supports_tools=True)
        mem = MemoryModule(threading.Lock(), repository=InMemoryMemoryRepository(), legacy_json="__none__.json")
        return CreedEngine(
            provider_registry=reg,
            memory=mem,
            tools=ToolRegistry(),
            event_bus_instance=bus or EventBus(),
        )

    def test_b1_rest_contracts_and_chat_streaming(self):
        import tempfile

        import api.server as srv
        from config.settings import config

        app = srv.create_app(engine_factory=lambda: self._make_integration_engine(default_response="Streamed ok."))
        with TestClient(app) as client:
            r_root = client.get("/")
            self.assertEqual(r_root.status_code, 200)
            root_data = r_root.json()
            self.assertEqual(root_data["status"], "CREED backend online")
            self.assertIn("version", root_data)

            r_snap = client.get("/api/snapshot")
            self.assertEqual(r_snap.status_code, 200)
            snap = r_snap.json()
            for key in (
                "version",
                "model",
                "provider_catalog",
                "router",
                "voice",
                "tools",
                "memory",
                "conversations",
                "workflows",
                "config",
            ):
                self.assertIn(key, snap)

            r_metrics = client.get("/api/metrics")
            self.assertEqual(r_metrics.status_code, 200)
            metrics = r_metrics.json()
            self.assertEqual(metrics["active_tts_backend"], "none")
            self.assertEqual(metrics["active_llm_provider"], "local_custom")

            r_logs = client.get("/api/diagnostics/logs?limit=10")
            self.assertEqual(r_logs.status_code, 200)
            logs_data = r_logs.json()
            self.assertEqual(logs_data["turn_id"], "")
            self.assertIsInstance(logs_data["events"], list)

            orig_base = srv.BASE_DIR
            orig_rate = config.macos_tts_rate
            orig_mode = config.cloud_privacy_mode
            with tempfile.TemporaryDirectory() as tmp_dir:
                srv.BASE_DIR = tmp_dir
                try:
                    r_bad_rate = client.post("/api/settings", json={"macos_tts_rate": 9999})
                    self.assertEqual(r_bad_rate.status_code, 422)

                    r_bad_mode = client.post("/api/settings", json={"cloud_privacy_mode": "invalid_mode"})
                    self.assertEqual(r_bad_mode.status_code, 422)

                    r_ok = client.post(
                        "/api/settings",
                        json={"macos_tts_rate": 210, "cloud_privacy_mode": "local_on_private"},
                    )
                    self.assertEqual(r_ok.status_code, 200)
                    saved = r_ok.json()
                    self.assertEqual(saved["status"], "saved")
                    self.assertEqual(saved["config"]["macos_tts_rate"], 210)
                    self.assertTrue((Path(tmp_dir) / ".env").exists())
                finally:
                    srv.BASE_DIR = orig_base
                    config.macos_tts_rate = orig_rate
                    config.cloud_privacy_mode = orig_mode

            r_chat = client.post("/chat", json={"message": "ping", "session_id": "rest-chat"})
            self.assertEqual(r_chat.status_code, 200)
            self.assertEqual(r_chat.text, "Streamed ok.")

    def test_b2_concurrent_rest_requests_create_single_engine(self):
        from concurrent.futures import ThreadPoolExecutor

        from api.server import create_app

        factory_calls = 0

        def _counting_factory():
            nonlocal factory_calls
            factory_calls += 1
            return self._make_integration_engine()

        app = create_app(engine_factory=_counting_factory)
        with TestClient(app) as client:
            eng = app.state.engine

            def _hit(idx: int):
                ep = "/api/snapshot" if idx % 2 == 0 else "/api/metrics"
                return client.get(ep).status_code

            with ThreadPoolExecutor(max_workers=6) as pool:
                codes = list(pool.map(_hit, range(12)))

            self.assertEqual(codes, [200] * 12)
            self.assertEqual(factory_calls, 1)
            self.assertIs(app.state.engine, eng)

    def test_b3_websocket_normal_streaming_and_event_ordering(self):
        from api.server import create_app

        app = create_app(
            engine_factory=lambda: self._make_integration_engine(
                default_response="Hello from mock!",
                chunk_size=6,
            )
        )
        with TestClient(app) as client:
            with client.websocket_connect("/ws") as ws:
                initial = ws.receive_json()
                self.assertEqual(initial, {"type": "status", "state": "Idle"})

                ws.send_json({"type": "chat", "text": "hello world", "session_id": "ws-normal"})
                events = []
                for _ in range(40):
                    msg = ws.receive_json()
                    events.append(msg)
                    if msg.get("type") == "status" and msg.get("state") == "Idle":
                        break

                types_seq = [e["type"] for e in events]
                self.assertIn("route_update", types_seq)
                self.assertIn("token", types_seq)
                self.assertIn("done", types_seq)
                self.assertEqual(events[-1], {"type": "status", "state": "Idle"})

                route_idx = types_seq.index("route_update")
                first_tok_idx = types_seq.index("token")
                done_idx = types_seq.index("done")
                self.assertLess(route_idx, first_tok_idx)
                self.assertLess(first_tok_idx, done_idx)

                route_payload = events[route_idx]["payload"]
                self.assertEqual(route_payload["status"], "confirmed")
                self.assertEqual(route_payload["provider"], "local_custom")
                self.assertEqual(route_payload["model"], "mock-3b")

                streamed = "".join(e["text"] for e in events if e["type"] == "token")
                self.assertEqual(streamed, "Hello from mock!")

    def test_b4_websocket_provider_error_emits_failed_route_and_error(self):
        from api.server import create_app
        from modules.base_ai import ProviderUnavailableError

        app = create_app(
            engine_factory=lambda: self._make_integration_engine(
                fail_with=ProviderUnavailableError("backend offline", provider="local_custom")
            )
        )
        with TestClient(app) as client:
            with client.websocket_connect("/ws") as ws:
                self.assertEqual(ws.receive_json(), {"type": "status", "state": "Idle"})
                ws.send_json({"type": "chat", "text": "trigger error", "session_id": "ws-err"})
                events = []
                for _ in range(30):
                    msg = ws.receive_json()
                    events.append(msg)
                    if msg.get("type") == "status" and msg.get("state") == "Idle":
                        break

                route_events = [e for e in events if e["type"] == "route_update"]
                err_events = [e for e in events if e["type"] == "error"]
                self.assertTrue(route_events)
                self.assertEqual(route_events[-1]["payload"]["status"], "failed")
                self.assertIn("backend offline", route_events[-1]["payload"]["error"])
                self.assertTrue(err_events)
                self.assertIn("backend offline", err_events[0]["message"])
                self.assertEqual(events[-1], {"type": "status", "state": "Idle"})

    def test_b5_websocket_stop_cancellation_halts_stream(self):
        from api.server import create_app

        class _GatedMockAI(MockLLMProvider):
            def __init__(self):
                super().__init__(model="mock-3b", provider_name="local_custom", tier="local")
                self.gate: Optional[asyncio.Event] = None

            async def stream_turn(self, history, tools=None, model_override=None, cancel_event=None, timeout_s=None):
                yield {"type": "token", "text": "first-chunk "}
                self.gate = asyncio.Event()
                await self.gate.wait()
                yield {"type": "token", "text": "should-never-appear"}

        gated_ai = _GatedMockAI()
        reg = ProviderRegistry()
        reg.register_instance("local_custom", gated_ai, default=True, tier="local", supports_tools=True)
        mem = MemoryModule(threading.Lock(), repository=InMemoryMemoryRepository(), legacy_json="__none__.json")
        eng = CreedEngine(
            provider_registry=reg,
            memory=mem,
            tools=ToolRegistry(),
            event_bus_instance=EventBus(),
        )
        app = create_app(engine_factory=lambda: eng)

        with TestClient(app) as client:
            with client.websocket_connect("/ws") as ws:
                self.assertEqual(ws.receive_json(), {"type": "status", "state": "Idle"})
                ws.send_json({"type": "chat", "text": "stream gated text", "session_id": "ws-stop"})

                received_tokens = []
                for _ in range(25):
                    msg = ws.receive_json()
                    if msg["type"] == "token":
                        received_tokens.append(msg["text"])
                        ws.send_json({"type": "stop"})
                        break

                self.assertEqual(received_tokens, ["first-chunk "])
                for _ in range(25):
                    msg = ws.receive_json()
                    if msg["type"] == "token":
                        received_tokens.append(msg["text"])
                    elif msg["type"] == "status" and msg["state"] == "Idle":
                        break

                streamed = "".join(received_tokens)
                self.assertEqual(streamed, "first-chunk ")
                self.assertNotIn("should-never-appear", streamed)
                self.assertEqual(len(app.state.active_ws_tasks), 0)

    def test_b6_websocket_client_disconnect_leaves_no_orphans_or_leaked_subscriptions(self):
        import time as _time

        from api.server import create_app

        app = create_app(
            engine_factory=lambda: self._make_integration_engine(
                default_response="0123456789" * 12,
                chunk_size=4,
                chunk_delay_s=0.05,
            )
        )
        with TestClient(app) as client:
            bus = app.state.event_bus
            baseline_counts = {k: len(v) for k, v in bus._listeners.items()}

            with client.websocket_connect("/ws") as ws:
                self.assertEqual(ws.receive_json(), {"type": "status", "state": "Idle"})
                ws.send_json({"type": "chat", "text": "disconnect mid stream", "session_id": "ws-disc"})
                for _ in range(15):
                    msg = ws.receive_json()
                    if msg["type"] == "token":
                        break

            deadline = _time.monotonic() + 1.5
            while _time.monotonic() < deadline:
                if len(app.state.active_ws_tasks) == 0 and len(app.state.ws_manager.active_connections) == 0:
                    break
                _time.sleep(0.02)

            self.assertEqual(len(app.state.active_ws_tasks), 0)
            self.assertEqual(len(app.state.ws_manager.active_connections), 0)
            after_counts = {k: len(v) for k, v in bus._listeners.items()}
            self.assertEqual(after_counts, baseline_counts)

        self.assertIsNone(app.state.engine)
        self.assertEqual(sum(len(v) for v in bus._listeners.values()), 0)

    def test_b7_models_delete_endpoint_contracts(self):
        from api.server import create_app

        eng = self._make_integration_engine()
        deleted_models = []

        async def _fake_delete(model_name: str) -> dict:
            deleted_models.append(model_name)
            return {"status": "ok", "deleted": model_name}

        eng.delete_ollama_model = _fake_delete
        app = create_app(engine_factory=lambda: eng)

        raw_client = TestClient(app, raise_server_exceptions=False)
        self.assertEqual(raw_client.post("/api/models/delete", json={"model": "other:7b"}).status_code, 503)

        with TestClient(app) as client:
            r_active = client.post("/api/models/delete", json={"model": "mock-3b"})
            self.assertEqual(r_active.status_code, 400)
            self.assertIn("active model", r_active.json()["detail"].lower())

            r_other = client.post("/api/models/delete", json={"model": "other:7b"})
            self.assertEqual(r_other.status_code, 200)
            self.assertEqual(r_other.json(), {"status": "ok", "deleted": "other:7b"})
            self.assertEqual(deleted_models, ["other:7b"])

    def test_b8_chat_provider_error_streaming(self):
        from api.server import create_app
        from modules.base_ai import ProviderUnavailableError

        app = create_app(
            engine_factory=lambda: self._make_integration_engine(
                fail_with=ProviderUnavailableError("chat provider down", provider="local_custom")
            )
        )
        with TestClient(app) as client:
            r = client.post("/chat", json={"message": "ping", "session_id": "rest-err"})
            self.assertEqual(r.status_code, 200)
            self.assertEqual(r.text, "\n[Error] chat provider down")


if __name__ == "__main__":
    unittest.main()
