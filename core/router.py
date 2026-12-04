from __future__ import annotations

import re
import threading
from pathlib import Path


class IntentRouter:
    def __init__(self):
        self.routes = {}

    def register(self, keyword, module):
        self.routes[keyword.lower()] = module

    def dispatch(self, text):
        text_lower = (text or "").lower().strip()
        if not text_lower:
            return None, None

        if text_lower.startswith("/"):
            cmd = text_lower[1:].split(None, 1)[0]
            if cmd in self.routes:
                return cmd, self.routes[cmd]
            return None, None

        if "hello" in self.routes and re.fullmatch(r"(?:hello|hi|hey)(?:\s+creed)?[!.\s]*", text_lower):
            return "hello", self.routes["hello"]

        if "time" in self.routes and re.fullmatch(r"(?:what(?:'s| is) the )?(?:current )?time(?:\s+is it)?[?\s]*", text_lower):
            return "time", self.routes["time"]

        if "date" in self.routes and re.fullmatch(r"(?:what(?:'s| is) )?(?:today'?s )?date(?:\s+today)?[?\s]*", text_lower):
            return "date", self.routes["date"]

        if "recall" in self.routes and re.fullmatch(r"(?:recall|list\s+notes|show\s+notes)[!.\s]*", text_lower):
            return "recall", self.routes["recall"]

        if "remember" in self.routes and re.match(r"^remember\s+(?:that\s+)?[^:]+:.+", text_lower):
            return "remember", self.routes["remember"]

        if "remind" in self.routes and re.match(r"^remind\s+(?:me\s+)?in\s+\d+\s+(?:second|seconds|minute|minutes|hour|hours)\b", text_lower):
            return "remind", self.routes["remind"]

        if "delete" in self.routes and re.match(r"^delete\s+note\s+\S+", text_lower):
            return "delete", self.routes["delete"]

        return None, None


def build_creed_engine(
    provider_registry=None,
    ai_provider=None,
    tts=None,
    stt=None,
    wake=None,
    memory=None,
    system_monitor=None,
    task_orchestrator=None,
    event_bus=None,
):
    """
    Single Application Composition Root (CREED V5 + V6).
    Wires all V1.5, V3, V4, V5, and V6 subsystems into CreedEngine via DI.
    """
    from config.settings import BASE_DIR, config
    from core.agents_v6 import AgentCoordinator
    from core.app_profiles import AppProfileManager, CapabilityRegistryV6
    from core.backup_manager import BackupManager
    from core.engine import CreedEngine
    from core.event_bus import event_bus as default_event_bus
    from core.events_v6 import EventStore
    from core.intelligence_v5 import ContextAssembler, UnifiedSearchEngine
    from core.memory_v2 import MemoryV2Manager
    from core.models_v2 import ModelRegistryV2
    from core.notifications import NotificationCenter
    from core.plugins import PluginManager
    from core.projects import ProjectManager
    from core.scheduler import AutomationScheduler
    from core.tasks import TaskOrchestrator
    from core.tools import ToolRegistry
    from core.voice.stt import STTEngine
    from core.voice.wake import WakeWordDetector
    from core.work_manager import UnifiedWorkManager
    from core.workflows_v2 import WorkflowEngineV2
    from infrastructure.sqlite_memory import SQLiteMemoryRepository
    from infrastructure.sqlite_tasks import SQLiteTaskRepository
    from infrastructure.v4_store import SQLiteV4Store
    from modules.base_ai import ProviderRegistry
    from modules.bt_audio import register_tools as register_bt_tools
    from modules.clipboard_intelligence import ClipboardManager
    from modules.clipboard_intelligence import register_tools as register_clipboard_tools
    from modules.coding_operator import register_tools as register_coding_tools
    from modules.desktop_intelligence import register_tools as register_desktop_tools
    from modules.document_intelligence import register_tools as register_document_tools
    from modules.image_intelligence import register_tools as register_image_tools
    from modules.mac_control import register_tools as register_mac_tools
    from modules.memory import Module as MemoryModule
    from modules.memory import register_tools as register_memory_tools
    from modules.phone_adb import register_tools as register_phone_tools
    from modules.system import Module as SystemModule
    from modules.system import SystemMonitor
    from modules.tts import TTSModule
    from modules.web_research import ResearchManager
    from modules.web_research import register_tools as register_research_tools

    resolved_bus = event_bus if event_bus is not None else default_event_bus
    lock = threading.Lock()
    router = IntentRouter()
    tools = ToolRegistry()

    try:
        tools.policy.set_autonomy_mode(config.autonomy_mode)
    except ValueError:
        tools.policy.set_autonomy_mode("SUPERVISED")

    v4_db_path = Path(config.data_dir) / "creed_v4.db"
    v4_store = SQLiteV4Store(v4_db_path)
    v4_store.initialize()

    projects = ProjectManager(v4_store)
    memory_v2 = MemoryV2Manager(v4_store)
    notifications = NotificationCenter(v4_store, event_bus=resolved_bus)
    notifications.attach_to_event_bus(resolved_bus)
    event_store = EventStore(v4_store, event_bus=resolved_bus)
    event_store.attach_to_event_bus(resolved_bus)
    research = ResearchManager(v4_store)
    clipboard = ClipboardManager(v4_store)
    workflows_v2 = WorkflowEngineV2(v4_store, tools=tools)
    workflows_v2.seed_templates()
    models_v2 = ModelRegistryV2(v4_store)
    work_manager = UnifiedWorkManager(v4_store)
    context_assembler = ContextAssembler(projects=projects, memory_v2=memory_v2, work_manager=work_manager)
    unified_search = UnifiedSearchEngine(v4_store)
    app_profiles = AppProfileManager(v4_store)
    backup_manager = BackupManager(
        config.backups_dir,
        db_file=config.db_file,
        v4_db_file=v4_db_path,
        env_file=BASE_DIR / ".env",
        data_dir=config.data_dir,
    )

    reg = provider_registry or ProviderRegistry.create_default()
    resolved_stt = stt if stt is not None else STTEngine(resolved_bus)
    resolved_tts = tts if tts is not None else TTSModule(event_bus=resolved_bus)
    resolved_wake = (
        wake
        if wake is not None
        else WakeWordDetector(
            access_key=config.porcupine_access_key,
            keyword=config.wake_keyword,
            event_bus=resolved_bus,
            stt_engine=resolved_stt,
        )
    )
    if memory is not None:
        resolved_memory = memory
    else:
        repo = SQLiteMemoryRepository(config.db_file, lock)
        resolved_memory = MemoryModule(lock, repository=repo, legacy_json=config.data_file)
    system_mod = SystemModule(lock)
    resolved_monitor = system_monitor if system_monitor is not None else SystemMonitor()

    if task_orchestrator is not None:
        resolved_tasks = task_orchestrator
    else:
        task_repo = SQLiteTaskRepository(config.db_file, lock)

        async def _dispatch_task_step(step, cancel_event):
            if step.action == "agent_turn":
                return await engine.run_background_agent_turn(step.args, cancel_event=cancel_event)
            return await tools.execute(step.action, step.args)

        resolved_tasks = TaskOrchestrator(
            task_repo,
            step_handler=_dispatch_task_step,
            authorizer=lambda step: tools.authorize(step.action, step.args),
            event_bus=resolved_bus,
        )

    for mod in (resolved_memory, system_mod):
        for intent in getattr(mod, "intents", []):
            router.register(intent, mod)

    register_mac_tools(tools)
    register_document_tools(tools)
    register_coding_tools(tools)
    register_desktop_tools(tools)
    register_research_tools(tools, research)
    register_clipboard_tools(tools, clipboard)
    register_image_tools(tools)
    register_bt_tools(tools)
    register_phone_tools(tools)
    register_memory_tools(tools, resolved_memory)

    # CREED V7 Student-First, Apple Silicon MLX & Native macOS subsystems
    from core.macos_native import (
        KeychainStore,
        LocalCalendarEmailBridge,
        MacOSPermissionsManager,
    )
    from core.macos_native import register_tools as register_macos_native_tools
    from core.mlx_provider import InferenceBenchmarkSuite, ModelOrchestratorV7
    from modules.study_assistant import StudyAssistant
    from modules.study_assistant import register_tools as register_study_tools

    study_assistant = StudyAssistant(data_dir=config.data_dir)
    permissions_manager = MacOSPermissionsManager()
    keychain_store = KeychainStore()
    calendar_email_bridge = LocalCalendarEmailBridge(drafts_dir=Path(config.data_dir) / "drafts")
    mlx_orchestrator = ModelOrchestratorV7(max_memory_gb=10.0)
    benchmark_suite = InferenceBenchmarkSuite(output_path=Path(config.data_dir) / "benchmarks.json")

    register_study_tools(tools, study_assistant)
    register_macos_native_tools(tools, permissions_manager, calendar_email_bridge)

    trusted_from_env = [p.strip() for p in config.trusted_plugins.split(",") if p.strip()]
    plugin_manager = PluginManager(
        plugins_dir=config.plugins_dir,
        registry=tools,
        trusted_plugins=trusted_from_env,
        enabled_plugins=trusted_from_env,
        trust_file=Path(config.plugins_dir) / "plugins_trust.json",
    )
    plugin_manager.activate_trusted()

    engine = CreedEngine(
        provider_registry=reg,
        ai_provider=ai_provider,
        tts=resolved_tts,
        stt=resolved_stt,
        wake=resolved_wake,
        memory=resolved_memory,
        system_monitor=resolved_monitor,
        router=router,
        tools=tools,
        lock=lock,
        extra_modules={"system": system_mod},
        task_orchestrator=resolved_tasks,
        plugin_manager=plugin_manager,
        event_bus_instance=resolved_bus,
    )
    engine.v4_store = v4_store
    engine.projects = projects
    engine.memory_v2 = memory_v2
    engine.notifications = notifications
    engine.event_store = event_store
    engine.research = research
    engine.clipboard = clipboard
    engine.workflows_v2 = workflows_v2
    engine.models_v2 = models_v2
    engine.work_manager = work_manager
    engine.context_assembler = context_assembler
    engine.unified_search = unified_search
    engine.app_profiles = app_profiles
    engine.backup_manager = backup_manager
    engine.study_assistant = study_assistant
    engine.permissions_manager = permissions_manager
    engine.keychain = keychain_store
    engine.calendar_email_bridge = calendar_email_bridge
    engine.mlx_orchestrator = mlx_orchestrator
    engine.benchmark_suite = benchmark_suite
    engine.agent_coordinator = AgentCoordinator(tools=tools, store=v4_store, verifier=engine.verifier)
    engine.capability_registry = CapabilityRegistryV6(
        tools=tools,
        models_v2=models_v2,
        plugin_manager=plugin_manager,
        app_profiles=app_profiles,
    )
    engine.scheduler = AutomationScheduler(Path(config.data_dir) / "automations.json")

    async def _run_workflow_tool(name: str) -> str:
        res = await engine.run_workflow(name=name)
        if res.get("status") != "ok":
            return res.get("message", "Workflow failed.")
        summary = "; ".join(f"{r['tool']}: {r['result']}" for r in res.get("results", []))
        return f"Executed '{res['workflow']}': {summary}"

    tools.register(
        name="run_workflow",
        description="Execute a saved multi-step CREED automation workflow by name (e.g., Study Mode, System Health Check, Phone Sync).",
        parameters={
            "type": "object",
            "properties": {"name": {"type": "string", "description": "Workflow name"}},
            "required": ["name"],
        },
        handler=_run_workflow_tool,
        capabilities=["workflow_exec"],
        side_effect="system_control",
    )
    return engine
