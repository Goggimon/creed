"""CREED V7 Apple Silicon MLX-LM Provider, 16 GB Memory Guard, Model Orchestrator & Benchmark Suite."""

from __future__ import annotations

import asyncio
import gc
import importlib.util
import json
import platform
import resource
import sys
import time
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, AsyncGenerator, Optional

from modules.base_ai import (
    BaseAIProvider,
    ProviderEvent,
    ProviderUnavailableError,
)


@dataclass(frozen=True)
class ModelMemoryProfile:
    model_id: str
    estimated_ram_gb: float
    quantization: str
    best_for: tuple[str, ...]
    backend: str  # "mlx" | "ollama" | "cloud"


# Curated 16 GB Apple Silicon unified-memory profiles (leave >= 6 GB headroom for macOS + GUI)
APPLE_SILICON_16GB_CATALOG: tuple[ModelMemoryProfile, ...] = (
    ModelMemoryProfile("mlx-community/Qwen2.5-3B-Instruct-4bit", 2.3, "4-bit", ("lightweight_chat", "quick_summary"), "mlx"),
    ModelMemoryProfile("mlx-community/Qwen2.5-7B-Instruct-4bit", 4.8, "4-bit", ("document_analysis", "tool_execution", "complex_reasoning"), "mlx"),
    ModelMemoryProfile("mlx-community/Qwen2.5-Coder-7B-Instruct-4bit", 4.9, "4-bit", ("coding", "tool_execution"), "mlx"),
    ModelMemoryProfile("qwen2.5:3b", 2.4, "Q4_K_M", ("lightweight_chat", "quick_summary"), "ollama"),
    ModelMemoryProfile("qwen2.5:7b", 5.2, "Q4_K_M", ("document_analysis", "tool_execution"), "ollama"),
    ModelMemoryProfile("qwen2.5-coder:7b", 5.2, "Q4_K_M", ("coding", "tool_execution"), "ollama"),
    ModelMemoryProfile("qwen3:8b", 5.8, "Q4_K_M", ("complex_reasoning", "document_analysis"), "ollama"),
)


def is_apple_silicon() -> bool:
    return sys.platform == "darwin" and platform.machine().lower() in ("arm64", "aarch64")


def is_mlx_lm_installed() -> bool:
    return importlib.util.find_spec("mlx_lm") is not None


class MLXProvider(BaseAIProvider):
    """
    Native Apple Silicon MLX-LM provider with strict 16 GB unified memory governance.
    - Never keeps multiple heavyweight models loaded simultaneously.
    - Refuses models whose estimated footprint exceeds `max_memory_gb`.
    - Raises ProviderUnavailableError cleanly if `mlx_lm` is not installed.
    """

    provider_name = "mlx"
    tier = "local"
    supports_tools = False  # Native MLX chat templates vary; Ollama remains default for strict JSON tool calls

    def __init__(
        self,
        model: str = "mlx-community/Qwen2.5-3B-Instruct-4bit",
        max_memory_gb: float = 10.0,
        max_tokens: int = 768,
    ):
        self.model = model
        self.endpoint = "mlx://apple-silicon"
        self.max_memory_gb = float(max_memory_gb)
        self.max_tokens = int(max_tokens)
        self._loaded_model_id: Optional[str] = None
        self._loaded_model: Any = None
        self._loaded_tokenizer: Any = None
        self._last_load_ms: float = 0.0

    @staticmethod
    def estimate_memory_gb(model_id: str) -> float:
        low = (model_id or "").lower()
        for prof in APPLE_SILICON_16GB_CATALOG:
            if prof.model_id.lower() == low:
                return prof.estimated_ram_gb
        if "70b" in low or "72b" in low:
            return 42.0
        if "32b" in low or "34b" in low:
            return 20.0
        if "14b" in low:
            return 9.5 if "4bit" in low else 18.0
        if "7b" in low or "8b" in low:
            return 5.0 if "4bit" in low else 10.5
        if "3b" in low or "4b" in low:
            return 2.4 if "4bit" in low else 5.5
        return 4.5

    def check_memory_budget(self, model_id: str) -> tuple[bool, str]:
        est = self.estimate_memory_gb(model_id)
        if est > self.max_memory_gb:
            return (
                False,
                f"Model '{model_id}' (~{est:.1f} GB) exceeds the safe 16 GB Apple Silicon budget ({self.max_memory_gb:.1f} GB).",
            )
        return True, f"Within 16 GB unified memory budget (~{est:.1f} GB <= {self.max_memory_gb:.1f} GB)."

    def discover_local_models(self, cache_dir: Optional[Path] = None) -> list[dict[str, Any]]:
        """Discover already-downloaded MLX models in local Hugging Face cache (zero network I/O)."""
        root = cache_dir or (Path.home() / ".cache" / "huggingface" / "hub")
        found: list[dict[str, Any]] = []
        if not root.exists():
            return found
        for entry in sorted(root.iterdir()):
            if entry.is_dir() and entry.name.startswith("models--") and "mlx" in entry.name.lower():
                repo_id = entry.name[len("models--") :].replace("--", "/")
                ok, reason = self.check_memory_budget(repo_id)
                found.append(
                    {
                        "model_id": repo_id,
                        "estimated_ram_gb": self.estimate_memory_gb(repo_id),
                        "fits_16gb_budget": ok,
                        "budget_note": reason,
                    }
                )
        return found

    def unload_model(self) -> None:
        """Unload active model and release Metal cache so memory is immediately reclaimed."""
        self._loaded_model = None
        self._loaded_tokenizer = None
        self._loaded_model_id = None
        gc.collect()
        try:
            import mlx.core as mx  # type: ignore

            if hasattr(mx, "metal") and hasattr(mx.metal, "clear_cache"):
                mx.metal.clear_cache()
        except Exception:
            pass

    def _ensure_loaded(self, target_model: str) -> None:
        if not is_apple_silicon():
            raise ProviderUnavailableError(
                "MLX provider requires Apple Silicon macOS.", provider="mlx"
            )
        if not is_mlx_lm_installed():
            raise ProviderUnavailableError(
                "mlx-lm is not installed. Install with `uv pip install mlx-lm` to enable native MLX inference.",
                provider="mlx",
            )
        ok, reason = self.check_memory_budget(target_model)
        if not ok:
            raise ProviderUnavailableError(reason, provider="mlx")

        if self._loaded_model_id == target_model and self._loaded_model is not None:
            return

        # Unload any prior model first (single heavyweight model policy for 16 GB RAM)
        if self._loaded_model is not None:
            self.unload_model()

        import mlx_lm  # type: ignore

        t0 = time.perf_counter()
        model, tokenizer = mlx_lm.load(target_model)
        self._last_load_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        self._loaded_model = model
        self._loaded_tokenizer = tokenizer
        self._loaded_model_id = target_model

    async def chat(self, history: list, model_override: Optional[str] = None) -> str:
        tokens: list[str] = []
        async for ev in self.stream_turn(history, model_override=model_override):
            if ev.get("type") == "token":
                tokens.append(ev.get("text", ""))
        return "".join(tokens)

    async def stream_turn(
        self,
        history: list,
        tools: Optional[list] = None,
        model_override: Optional[str] = None,
        cancel_event: Optional[asyncio.Event] = None,
        timeout_s: Optional[float] = None,
    ) -> AsyncGenerator[dict, None]:
        target = model_override or self.model
        await asyncio.to_thread(self._ensure_loaded, target)

        import mlx_lm  # type: ignore

        tokenizer = self._loaded_tokenizer
        if hasattr(tokenizer, "apply_chat_template"):
            prompt = tokenizer.apply_chat_template(
                history, tokenize=False, add_generation_prompt=True
            )
        else:
            prompt = "\n".join(f"{m.get('role', 'user')}: {m.get('content', '')}" for m in history) + "\nassistant:"

        def _generate() -> str:
            return mlx_lm.generate(
                self._loaded_model,
                self._loaded_tokenizer,
                prompt=prompt,
                max_tokens=self.max_tokens,
                verbose=False,
            )

        text = await asyncio.wait_for(asyncio.to_thread(_generate), timeout=timeout_s or 90.0)
        if cancel_event and cancel_event.is_set():
            return
        for i in range(0, len(text), 24):
            if cancel_event and cancel_event.is_set():
                return
            yield ProviderEvent(type="token", text=text[i : i + 24]).to_dict()

    async def health_check(self) -> dict[str, Any]:
        return {
            "provider": "mlx",
            "apple_silicon": is_apple_silicon(),
            "mlx_lm_installed": is_mlx_lm_installed(),
            "ok": is_apple_silicon() and is_mlx_lm_installed(),
            "loaded_model": self._loaded_model_id,
            "max_memory_gb": self.max_memory_gb,
            "local_models": self.discover_local_models(),
        }


class ModelOrchestratorV7:
    """Task-aware model selection respecting 16 GB unified memory and local-first privacy."""

    TASK_TYPES = (
        "lightweight_chat",
        "complex_reasoning",
        "coding",
        "document_analysis",
        "tool_execution",
    )

    def __init__(self, max_memory_gb: float = 10.0):
        self.max_memory_gb = float(max_memory_gb)

    def classify_task(self, prompt: str, has_tools: bool = False, has_document: bool = False) -> str:
        low = (prompt or "").lower()
        if has_tools or any(k in low for k in ("open ", "launch ", "run ", "create file", "organize", "check disk", "schedule")):
            return "tool_execution"
        if has_document or any(k in low for k in ("pdf", "chapter", "summarize document", "revision sheet", "extract formulas")):
            return "document_analysis"
        if any(k in low for k in ("code", "python", "bug", "refactor", "pytest", "unittest", "function", "git ")):
            return "coding"
        if len(low) > 160 or any(k in low for k in ("derive", "prove", "compare", "analyze", "plan my revision", "explain why")):
            return "complex_reasoning"
        return "lightweight_chat"

    def recommend(
        self,
        prompt: str,
        *,
        available_ollama_models: Optional[list[str]] = None,
        mlx_available: bool = False,
        mlx_models: Optional[list[str]] = None,
        has_tools: bool = False,
        has_document: bool = False,
    ) -> dict[str, Any]:
        task_type = self.classify_task(prompt, has_tools=has_tools, has_document=has_document)
        ollama_set = {m.strip(): m.strip() for m in (available_ollama_models or []) if m.strip()}
        mlx_list = [m.strip() for m in (mlx_models or []) if m.strip()]

        # Prefer MLX for non-tool Apple Silicon workloads when installed & locally cached
        if mlx_available and mlx_list and task_type != "tool_execution":
            for m in mlx_list:
                if MLXProvider.estimate_memory_gb(m) <= self.max_memory_gb:
                    if task_type == "coding" and "coder" in m.lower():
                        return {"provider": "mlx", "model": m, "task_type": task_type, "reason": "apple_silicon_mlx_coding"}
                    if task_type == "lightweight_chat" and "3b" in m.lower():
                        return {"provider": "mlx", "model": m, "task_type": task_type, "reason": "apple_silicon_mlx_fast"}
            return {"provider": "mlx", "model": mlx_list[0], "task_type": task_type, "reason": "apple_silicon_mlx_available"}

        # Ollama preference matrix by task type
        preferred_by_task = {
            "lightweight_chat": ["qwen2.5:3b", "qwen2.5:7b", "qwen3:8b"],
            "coding": ["qwen2.5-coder:7b", "qwen2.5:7b", "qwen3:8b"],
            "complex_reasoning": ["qwen3:8b", "qwen2.5:7b", "qwen2.5-coder:7b"],
            "document_analysis": ["qwen2.5:7b", "qwen3:8b", "qwen2.5:3b"],
            "tool_execution": ["qwen2.5:7b", "qwen2.5-coder:7b", "qwen3:8b", "qwen2.5:3b"],
        }
        for candidate in preferred_by_task.get(task_type, []):
            if candidate in ollama_set:
                return {
                    "provider": "ollama",
                    "model": candidate,
                    "task_type": task_type,
                    "reason": f"ollama_{task_type}_match",
                }

        if ollama_set:
            first = next(iter(ollama_set.values()))
            return {"provider": "ollama", "model": first, "task_type": task_type, "reason": "ollama_available_fallback"}

        return {
            "provider": "ollama",
            "model": "qwen2.5:7b",
            "task_type": task_type,
            "reason": "no_local_models_detected_default",
            "warning": "No local Ollama or MLX models were detected; pull a model or start Ollama.",
        }


class InferenceBenchmarkSuite:
    """Reproducible inference benchmarking harness (zero fabricated numbers)."""

    def __init__(self, output_path: str | Path = "data/benchmarks.json"):
        self.output_path = Path(output_path)
        self.output_path.parent.mkdir(parents=True, exist_ok=True)

    async def benchmark_provider(
        self,
        provider: BaseAIProvider,
        prompts: Optional[list[str]] = None,
        model_override: Optional[str] = None,
    ) -> dict[str, Any]:
        cases = prompts or [
            "Define Newton's second law in one sentence.",
            "List three steps to debug a failing Python unit test.",
        ]
        runs: list[dict[str, Any]] = []
        successes = 0
        rss_before = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1024 * 1024)

        for prompt in cases:
            history = [{"role": "user", "content": prompt}]
            t0 = time.perf_counter()
            ttft_ms: Optional[float] = None
            chunks: list[str] = []
            error = ""
            try:
                async for ev in provider.stream_turn(history, model_override=model_override, timeout_s=45.0):
                    if ev.get("type") == "token" and ev.get("text"):
                        if ttft_ms is None:
                            ttft_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                        chunks.append(ev["text"])
                successes += 1
            except Exception as exc:
                error = str(exc)

            total_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            full_text = "".join(chunks)
            approx_tokens = max(1, len(full_text.split())) if full_text else 0
            tps = round(approx_tokens / max(0.001, total_ms / 1000.0), 2) if approx_tokens else 0.0
            runs.append(
                {
                    "prompt": prompt,
                    "ok": not bool(error),
                    "error": error,
                    "ttft_ms": ttft_ms,
                    "total_latency_ms": total_ms,
                    "approx_tokens": approx_tokens,
                    "tokens_per_sec": tps,
                }
            )

        rss_after = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1024 * 1024)
        ok_runs = [r for r in runs if r["ok"]]
        avg_ttft = round(sum(r["ttft_ms"] or 0.0 for r in ok_runs) / max(1, len(ok_runs)), 2) if ok_runs else None
        avg_tps = round(sum(r["tokens_per_sec"] for r in ok_runs) / max(1, len(ok_runs)), 2) if ok_runs else 0.0
        avg_lat = round(sum(r["total_latency_ms"] for r in ok_runs) / max(1, len(ok_runs)), 2) if ok_runs else None

        result = {
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "provider": getattr(provider, "provider_name", "unknown"),
            "model": model_override or getattr(provider, "model", ""),
            "is_mock": getattr(provider, "provider_name", "") == "mock",
            "platform": platform.platform(),
            "apple_silicon": is_apple_silicon(),
            "load_time_ms": getattr(provider, "_last_load_ms", 0.0),
            "avg_ttft_ms": avg_ttft,
            "avg_tokens_per_sec": avg_tps,
            "avg_latency_ms": avg_lat,
            "reliability_pct": round((successes / max(1, len(cases))) * 100.0, 1),
            "peak_rss_mb": round(max(rss_before, rss_after), 2),
            "runs": runs,
        }
        self._append_result(result)
        return result

    def _append_result(self, entry: dict[str, Any]) -> None:
        existing = self.load_history()
        existing.append(entry)
        existing = existing[-30:]
        tmp = self.output_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(existing, indent=2) + "\n", encoding="utf-8")
        tmp.replace(self.output_path)

    def load_history(self) -> list[dict[str, Any]]:
        if not self.output_path.exists():
            return []
        try:
            data = json.loads(self.output_path.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except Exception:
            return []
